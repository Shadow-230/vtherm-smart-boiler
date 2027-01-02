"""W32 (R6.3): the circuit the boiler mixes itself, in Home Assistant — reading its entities and
writing what the pure rules in ``core.second_circuit`` decide.

Beside the boiler's own control, as the mixing valves' drives are (``mixing_drive``). While control
holds the boiler, each step writes the circuit's water and then its switch: over ESPHome the second
circuit's setpoint and enable, on EMS-ESP the mixing module's set flow temperature and its pump. In
the recognition period only what was held is repeated; a step without a decision writes nothing;
giving the circuit back waits for neither. Control no longer holding the boiler — switched off,
blocked, stopped, reloaded, failed — hands the circuit back once: a write that fails is tried again
at the next step, and a module whose pump cannot go on yet is owed (``owes``) and followed until it
can, or until its lowest water was written as often as allowed (``core.second_circuit``): it is
then the user's to set, and told until that is seen or confirmed (``gave_up``, ``settle``). A hold
is stored with the control state, with the entities it went through and what it is handed back
with: a run that finds one its own settings no longer name hands it back through those, and drops
one whose entities Home Assistant no longer has. Nothing here stops the first circuit: a write
that fails is told and made again, a fault gives this circuit back alone, a circuit the boiler has
not said it has is not taken yet, and the first circuit's control goes on.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from homeassistant.core import Context, CoreState, HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .control_config import ControlOptions, HandBack, SecondOptions
from .core.guards import (
    CONFIRM_TIMEOUT_S,
    HELD_REFRESH_S,
    TOLERANCE_K,
    GuardConfig,
    WriteType,
)
from .core.installation import SecondDevice
from .core.limits import Grid
from .core.second_circuit import (
    GIVE_BACK_WRITES,
    PUMP_WRITES,
    BackOutcome,
    SecondConfig,
    SecondFault,
    SecondInputs,
    SecondPhase,
    SecondState,
    SecondStep,
    back_write_failed,
    follow_second,
    hand_back_module,
    hand_back_pump,
    hand_back_writes,
    lowest_taken,
    module_set,
    released_second,
    restored_second,
    second_write_failed,
    unfinished,
)
from .failed_reads import count_failed
from .transport.entities import read_grid, read_on_off, read_temperature, unitless
from .transport.writers import WRITE_TIMEOUT_S
from .units import celsius_to, parse_number, temperature_unit_known

if TYPE_CHECKING:
    from .core.controller import SecondNeed

_LOGGER = logging.getLogger(__name__)

_NOTHING = Grid(1.0, 1.0, 0.0)  # an entity in no temperature unit takes no water
# A hand-back that only takes its time, or a circuit out of reach, is told once it has lasted this
# long: a module confirms in two minutes and a step, a device may connect a minute late.
SECOND_OWED_S = 180.0
# A hold through entities of its own, out of reach: after so many tries that failed the next ones
# wait ``HELD_REFRESH_S``, before that ``CONFIRM_TIMEOUT_S``.
LEFT_QUICK_TRIES = 3


def second_config(options: SecondOptions, control: ControlOptions) -> SecondConfig:
    """The rules' settings from the options: repeated as the first circuit's values are for the
    same device; given back with the lowest water, never above this circuit's highest. A module's
    pump is a value it holds, sent again every ``HELD_REFRESH_S``."""
    loop = control.loop
    lowest = loop.control.limits.hard_min
    if options.maximum is not None:
        lowest = min(lowest, options.maximum)
    release = None
    if options.device is SecondDevice.ESPHOME and control.hand_back is HandBack.VALUE:
        release = control.hand_back_value
    switch = GuardConfig(write_type=WriteType.HELD, two_valued=True, refresh_s=HELD_REFRESH_S)
    if options.device is SecondDevice.ESPHOME and loop.switch_guard.writable:
        switch = replace(loop.switch_guard, read_back=True, two_valued=True)
    return SecondConfig(
        device=options.device,
        lowest=lowest,
        setpoint_guard=replace(loop.setpoint_guard, probe=False),
        switch_guard=switch,
        maximum=options.maximum,
        pump_with_setpoint=options.pump_with_setpoint,
        release=release,
    )


def second_services(options: SecondOptions | None) -> set[tuple[str, str]]:
    """The services the circuit's writes may call, from the options alone."""
    if options is None:
        return set()
    switch = _domain(options.switch)
    return {(_domain(options.setpoint), "set_value"), (switch, "turn_on"), (switch, "turn_off")}


def settings_key(options: Mapping[str, Any]) -> str:
    """What a fault is kept for: the settings as they are, as a digest. Any save that changes them
    tries the circuit again."""
    text = json.dumps(options, sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def stored_hold(stored_control: object) -> bool:
    """Whether the control state says that the last run still held such a circuit."""
    second = stored_control.get("second_circuit") if isinstance(stored_control, Mapping) else None
    return isinstance(second, Mapping) and bool(second.get("held") or second.get("left"))


def _stored_holds(second: Mapping[str, Any]) -> list[tuple[str, object]]:
    """The holds of a stored circuit, each with where it stands: ``held``, or ``left``, a list."""
    left = second.get("left")
    listed = left if isinstance(left, list) else [left]
    found: list[tuple[str, object]] = [("held", second.get("held"))]
    found += [("left", one) for one in listed]
    return [(key, one) for key, one in found if one]


def _setpoint_named(hold: object) -> str | None:
    setpoint = hold.get("setpoint") if isinstance(hold, Mapping) else None
    return setpoint if isinstance(setpoint, str) and setpoint else None


def stored_debts(stored_control: Mapping[str, Any]) -> tuple[str, ...]:
    """What a notice of the holds the control state keeps speaks of, as ``SecondDrive.debts``."""
    second = stored_control.get("second_circuit")
    holds = _stored_holds(second) if isinstance(second, Mapping) else []
    return tuple(dict.fromkeys(name for _key, one in holds if (name := _setpoint_named(one))))


def without_holds(stored_control: Mapping[str, Any], shown: Collection[str]) -> dict[str, Any]:
    """The stored circuit, for its place in the control state, once the user set by hand the
    devices a notice spoke of (``shown``): without their holds, nor one that names no entity, which
    nothing could hand back. Nothing where none is stored."""
    second = stored_control.get("second_circuit")
    if not isinstance(second, Mapping):
        return {}
    kept: dict[str, Any] = {k: v for k, v in second.items() if k not in ("held", "left")}
    left: list[object] = []
    for key, one in _stored_holds(second):
        name = _setpoint_named(one)
        if name is None or name in shown:
            continue
        if key == "held":
            kept[key] = one
        else:
            left.append(one)
    return {"second_circuit": kept | ({"left": left} if left else {})}


def _domain(entity_id: str) -> str:
    return entity_id.split(".", 1)[0]


@dataclass(slots=True)
class _Left:
    """A hold through entities of its own, handed back through them: the last run's, where this
    run's settings no longer name them; or one whose hand-back ended without its module taking
    the lowest water (``gave_up``) — nothing is written for it any more, and it stays to be told
    until the module is seen set, or the user says so. ``state``: how far its hand-back is;
    ``tried_at``: when a write of it last failed; ``tries``: how many did in this run."""

    options: SecondOptions
    config: SecondConfig
    state: SecondState = field(default_factory=SecondState)
    gave_up: bool = False
    tried_at: float | None = None
    tries: int = 0
    away_logged: bool = False  # a module's setpoint out of reach: nothing is tried, logged once

    def waits(self, now: float) -> bool:
        """Whether its next try is still to wait, after one that failed."""
        if self.tried_at is None:
            return False
        wait = CONFIRM_TIMEOUT_S if self.tries < LEFT_QUICK_TRIES else HELD_REFRESH_S
        return 0 <= now - self.tried_at < wait

    def failed(self, now: float) -> None:
        self.tried_at = now
        self.tries += 1


class SecondDrive:
    """The circuit the boiler mixes itself, as one control unit runs it. ``settings``: the entry's
    settings as a digest (``settings_key``), by which a stored fault still counts. ``draw_now``:
    hot water at a time, as control judges a draw, for a hand-back outside control's step."""

    def __init__(
        self,
        hass: HomeAssistant,
        control: ControlOptions,
        settings: str,
        draw_now: Callable[[float], bool | None],
        *,
        active: bool = True,
    ) -> None:
        self._hass = hass
        self._draw_now = draw_now
        self._dhw: bool | None = None  # hot water now, as control judges a draw
        # What control sets of the boiler's own: never an old hold's to write (``_in_use``).
        self._main = tuple(e for e in (control.setpoint_entity, control.ch_entity) if e)
        self._options = control.second if active else None
        self._config = None if self._options is None else second_config(self._options, control)
        self._settings = settings
        self._state = SecondState()
        self._phase = SecondPhase.NOT_HELD
        self._left: list[_Left] = []
        self.holding = False  # its entities may hold a value of the plugin's
        self.took = False  # they were taken at this step: the store saves at once
        # The last write to its entities failed: made again at the next step. Of a hold through
        # entities of its own nothing is said here (``left_failed``).
        self.write_failed = False
        self._read_back: float | None = None
        self._switch_on: bool | None = None
        self._out_since: float | None = None  # out of reach while it is to heat (``_away``)
        self._out_told = False  # ... for ``SECOND_OWED_S``, and not back since

    # --- what it is now ------------------------------------------------------------------

    @property
    def configured(self) -> bool:
        return self._options is not None

    @property
    def circuit_id(self) -> str | None:
        return None if self._options is None else self._options.circuit_id

    @property
    def device(self) -> SecondDevice | None:
        return None if self._options is None else self._options.device

    @property
    def owes(self) -> bool:
        """Something of the plugin's is still to be handed back, its settings gone or not."""
        return self.holding or any(not left.gave_up for left in self._left)

    @property
    def gave_up(self) -> bool:
        """A module never took the lowest water, or its pump could not be left on: nothing is
        written for it any more, and the user has to set it (``settle``)."""
        return any(left.gave_up for left in self._left)

    @property
    def left_owed(self) -> bool:
        """A hold through entities of its own is still to be handed back, whoever control sets
        now."""
        return any(not left.gave_up for left in self._left)

    @property
    def left_failed(self) -> bool:
        """... and a write of it failed."""
        return any(left.tried_at is not None and not left.gave_up for left in self._left)

    def debts(self, *, controlling: bool) -> tuple[str, ...]:
        """What a notice of its hand-back speaks of now: the setpoints' entities of every hold not
        handed back, but for the one control goes on holding (``controlling``)."""
        found = [left.options.setpoint for left in self._left]
        if self.holding and not controlling and self._options is not None:
            found.append(self._options.setpoint)
        return tuple(dict.fromkeys(found))

    @property
    def unsettled(self) -> bool:
        """A device may not be as a hand-back leaves it: still owed, or given up."""
        return self.holding or bool(self._left)

    @property
    def fault(self) -> SecondFault | None:
        return self._state.fault

    @property
    def lost(self) -> SecondFault | None:
        """What is told of the circuit: the fault it was given back for, or that it was out of
        reach for ``SECOND_OWED_S`` while it was to heat — one of its two entities, or the boiler's
        word that it has the circuit —, which gives nothing back, and ends by itself."""
        if self._state.fault is None and self._out_told:
            return SecondFault.OUT_OF_REACH
        return self._state.fault

    @property
    def never_taken(self) -> bool:
        """What is told of it is no give-back: it is out of reach; or the boiler says it has none,
        and nothing of the plugin's is on it."""
        if self.lost is SecondFault.OUT_OF_REACH:
            return True
        unheld = not self.holding and self._phase is SecondPhase.NOT_HELD
        return self.lost is SecondFault.NOT_PRESENT and unheld

    @property
    def confirmed_back(self) -> bool:
        """EMS-ESP, given back alone: its module reports the lowest water and its pump on, now."""
        options, config = self._options, self._config
        if options is None or config is None or not self._state.lowest_shown:
            return False
        lowest = lowest_taken(config, self._grid(options.setpoint, self._entity(options.setpoint)))
        shown = self._read_back
        at_lowest = lowest is not None and shown is not None and abs(shown - lowest) <= TOLERANCE_K
        return at_lowest and self._switch_on is True

    @property
    def fault_at_zero(self) -> bool:
        """Its water was never shown while the module reported 0, its pump command said, or not
        known, to carry the water: the other answer may be the right one."""
        return self._state.fault is SecondFault.NOT_SHOWN and self._state.fault_at_zero

    @property
    def heating(self) -> float | None:
        """The water the boiler is asked for by this circuit now; ``None`` while it is not to
        heat, was never written its water, or was given back."""
        state = self._state
        return state.target if self._taken and state.heats and state.fault is None else None

    @property
    def _taken(self) -> bool:
        """Control holds it with a water of the plugin's: this run's, or the last one's. Its "off"
        alone, which goes out while it is out of reach, is no such hold."""
        state = self._state
        return self.holding and (
            state.last_command is not None or state.setpoint.written is not None
        )

    @property
    def _unsaid(self) -> bool:
        """ESPHome: the boiler has not said in this session that it has the circuit, nor does it
        now: nothing but its "off" is written."""
        options = self._options
        if options is None or options.device is not SecondDevice.ESPHOME:
            return False
        if options.present is None or self._state.said_present:
            return False
        return read_on_off(self._hass, options.present) is not True

    @property
    def closed(self) -> frozenset[str]:
        """It asks the boiler for nothing (``ControlInputs.mixing_closed``): a module given back;
        over ESPHome a circuit the boiler says it does not have, or has not said that it has —
        one the last run held only after ``SECOND_OWED_S``, as it still runs so. The first circuit
        then decides as if this one had not called."""
        options = self._options
        if options is None:
            return frozenset()
        if options.device is SecondDevice.EMS_ESP:
            closed = self.fault is not None
        elif self.fault is not None:
            closed = self.fault is SecondFault.NOT_PRESENT
        else:
            closed = self._unsaid and (self._out_told or not self._taken)
        return frozenset({options.circuit_id}) if closed else frozenset()

    @property
    def capped(self) -> dict[str, float]:
        """EMS-ESP: given back, and its module has not reported the lowest water yet: the boiler's
        water stays at or below the circuit's highest (``ControlInputs.mixing_capped``)."""
        options = self._options
        if options is None or options.device is not SecondDevice.EMS_ESP:
            return {}
        if self.fault is None or self._state.lowest_shown or options.maximum is None:
            return {}
        return {options.circuit_id: options.maximum}

    def status(self) -> dict[str, Any] | None:
        """The circuit as Control state shows it; ``None`` without one."""
        options = self._options
        if options is None:
            return None
        target = self._state.target
        return {
            "circuit": options.circuit_id,
            "phase": self._phase.value,
            "target": None if target is None or not self.holding else round(target, 1),
            "read_back": None if self._read_back is None else round(self._read_back, 1),
            "fault": None if self.lost is None else self.lost.value,
            "write_failed": self.write_failed,
        }

    def new_session(self) -> None:
        """Control switched off: a fault goes, and the next session tries the circuit again. A
        hand-back not done yet goes on from where it is."""
        self._state = unfinished(self._state) if self.holding else SecondState()
        self._in_reach()
        if not self.holding:
            self._phase = SecondPhase.NOT_HELD

    def _in_reach(self) -> None:
        self._out_since, self._out_told = None, False

    def settle(self, shown: Collection[str], *, controlling: bool) -> None:
        """The user set by hand the devices a notice spoke of (``shown``, as ``debts`` gave them):
        those are owed no more, nor told; any other is. What control holds now (``controlling``)
        it goes on holding."""
        self._left = [left for left in self._left if left.options.setpoint not in shown]
        options = self._options
        if self.holding and not controlling and options is not None and options.setpoint in shown:
            self.holding = False
            self._state = released_second(self._state)
        self.write_failed = self.write_failed and self.holding

    # --- one step ------------------------------------------------------------------------

    async def async_step(
        self,
        now: float,
        need: SecondNeed | None,
        *,
        controlling: bool,
        recognition: bool,
        dhw: bool | None,
        boiler_fault: bool = False,
        guard_off: bool = False,
    ) -> None:
        """One step. ``need``: what the controller decided for the circuit, ``None`` where it
        decided nothing new. ``controlling``: control holds the boiler and may write — else the
        circuit is handed back; ``recognition``: only what was held is repeated — as "off" while
        the boiler reports a fault that stops it (``boiler_fault``), as the first circuit's
        command, or while the rooms' valves are too closed or not known (``guard_off``, W61). An
        error here is this circuit's own: logged, the circuit given back, the boiler's control
        going on."""
        self.took, self._dhw = False, dhw
        try:
            await self._async_follow(
                now,
                need,
                controlling=controlling,
                recognition=recognition,
                kept_off=boiler_fault or guard_off,
            )
        except Exception:
            count_failed(self._hass, "second_circuit")
            if self.fault is SecondFault.INTERNAL_ERROR:
                _LOGGER.debug(
                    "The step of the circuit the boiler mixes failed again", exc_info=True
                )
            else:
                _LOGGER.exception(
                    "The step of the circuit the boiler mixes failed: that circuit alone is given "
                    "back"
                )
            # How far its hand-back is stays: an error at every step is no new count of its writes.
            self._state = replace(unfinished(self._state), fault=SecondFault.INTERNAL_ERROR)
            await self.async_hand_back(now=now)

    async def _async_follow(
        self,
        now: float,
        need: SecondNeed | None,
        *,
        controlling: bool,
        recognition: bool,
        kept_off: bool,
    ) -> None:
        await self._async_hand_back_left(now, controlling=controlling)
        if self._options is None or self._config is None:
            return
        inputs = self._read(self._options, self._config, now)
        self._read_back, self._switch_on = inputs.read_back, inputs.switch_on
        if not controlling:
            self._in_reach()
            await self._async_hand_back(now)
            return
        if recognition or self._state.fault is not None:
            if not self.holding and self._state.fault is None:
                return  # nothing new in the recognition period
            # What was held goes on; giving back waits for no decision.
            inputs = replace(inputs, boiler_wanted=self._state.heats and not kept_off)
        elif need is None:
            return
        else:
            # Decided as if it had not called while it is out of reach (``closed``): one of its
            # rooms calling, it is to heat all the same, and is not switched off.
            unseen = need.calling and self.fault is None and bool(self.closed)
            inputs = replace(
                inputs,
                boiler_wanted=need.boiler,
                claims=True if unseen else need.claims,
                target=need.water,
                boiler_max=need.boiler_max,
            )
        self._take_up_given_up(self._options)
        self._state, step = follow_second(self._state, inputs, self._config)
        went = await self._async_write_step(self._options, step)
        self._phase = step.phase
        if step.phase is SecondPhase.GIVEN_BACK and went:
            self.holding = False
        away = self._unsaid or not (inputs.available and inputs.switch_available)
        if self._state.fault is not None or not away:
            self._in_reach()
            return
        if not self._state.heats:
            self._out_since = None  # nobody misses it: counted once it is to heat
            return
        if self._out_since is None or self._out_since > now:  # the clock set back
            self._out_since = now
        self._out_told = self._out_told or now - self._out_since >= SECOND_OWED_S

    def _take_up_given_up(self, options: SecondOptions) -> None:
        """Control sets the circuit again whose hand-back was given up: it holds it from now on."""
        ours = [left for left in self._left if left.gave_up and _same_way(left.options, options)]
        if ours:
            self._left = [left for left in self._left if left not in ours]
            self.holding = True

    async def _async_write_step(self, options: SecondOptions, step: SecondStep) -> bool:
        """The step's writes: the water, then the switch — never switched on where the water did
        not go out, as the circuit would run with the one from before. Whether all went out."""
        if step.setpoint is None and step.switch is None:
            return True
        # Held before the attempt: a write reported as failed may still reach the device.
        self.took = self.took or not self.holding
        self.holding = True
        unsent = step.setpoint is not None and not await self._async_set(options, step.setpoint)
        unswitched = step.switch is not None and (
            (unsent and step.switch) or not await self._async_switch(options, step.switch)
        )
        if unsent or unswitched:
            self.write_failed = True
            self._state = second_write_failed(self._state, setpoint=unsent, switch=unswitched)
        return not (unsent or unswitched)

    def _read(self, options: SecondOptions, config: SecondConfig, now: float) -> SecondInputs:
        """What the circuit's entities show now."""
        state = self._entity(options.setpoint)
        read_back = options.read_back or options.setpoint
        shown = self._entity(read_back)
        # Without an entity for it nobody is asked: the circuit counts as there.
        present = True if options.present is None else read_on_off(self._hass, options.present)
        return SecondInputs(
            now=now,
            boiler_wanted=False,
            claims=None,
            target=None,
            read_back=read_temperature(self._hass, read_back).value,
            switch_on=read_on_off(self._hass, options.switch),
            present=present,
            active=None if options.active is None else read_on_off(self._hass, options.active),
            dhw=self._dhw,
            available=_reachable(state),
            switch_available=_reachable(self._entity(options.switch)),
            grid=self._grid(options.setpoint, state),
            reported_at=None if shown is None else shown.last_changed.timestamp(),
            held=self.holding,
        )

    def _entity(self, entity: str) -> State | None:
        return self._hass.states.get(entity)

    def _grid(self, entity: str, state: State | None) -> Grid | None:
        """The values the setpoint's entity takes: none in a unit that is no temperature."""
        if state is not None and _reachable(state):
            unit = state.attributes.get("unit_of_measurement")
            shown = unit if isinstance(unit, str) else None
            if not temperature_unit_known(shown, unitless(self._hass)):
                return _NOTHING
        return read_grid(self._hass, entity)

    # --- handed back ---------------------------------------------------------------------

    async def async_hand_back(
        self,
        timeout_s: float = WRITE_TIMEOUT_S,
        *,
        now: float | None = None,
        last: bool = False,
    ) -> None:
        """The circuit handed back (control stopping, or an error), each write within
        ``timeout_s``; never raises. The first one that fails ends the attempt: it stays held, and
        the next step, or the next start, tries again. ``last``: this run makes no later one."""
        now = dt_util.utcnow().timestamp() if now is None else now
        if not self.unsettled:
            self._phase = SecondPhase.NOT_HELD
            return
        try:
            self._dhw = self._draw_now(now)
        except Exception:  # the hand-back goes on all the same, as with hot water not known
            count_failed(self._hass, "second_circuit")
            self._dhw = None
            _LOGGER.exception("Reading the hot water for a hand-back failed")
        try:
            await self._async_hand_back_left(now, timeout_s, last=last)
            await self._async_hand_back(now, timeout_s)
        except Exception:  # whatever follows — the unload, the boiler's own checks — goes on
            count_failed(self._hass, "second_circuit")
            _LOGGER.exception("Handing the circuit the boiler mixes back failed")

    async def _async_hand_back(self, now: float, timeout_s: float = WRITE_TIMEOUT_S) -> None:
        self._phase = SecondPhase.NOT_HELD
        if not self.holding or self._options is None or self._config is None:
            return
        for _pass in range(GIVE_BACK_WRITES + 1):  # each writes, or ends the attempt
            self._state, outcome, went = await self._async_back_pass(
                self._options, self._config, self._state, now, timeout_s
            )
            if outcome is not BackOutcome.OWED or not went:
                break
        if outcome is BackOutcome.OWED:
            return
        if outcome is BackOutcome.FAILED:
            state = unfinished(self._state)
            self._left.append(_Left(self._options, self._config, state, gave_up=True))
            _tell_given_up(self._options)
        self.holding = False
        self._state = released_second(self._state)

    async def _async_hand_back_left(
        self,
        now: float,
        timeout_s: float = WRITE_TIMEOUT_S,
        *,
        last: bool = False,
        controlling: bool = False,
    ) -> None:
        """What is held through entities of its own (``_Left``), each until it is done."""
        in_use = self._in_use(controlling)
        for left in tuple(self._left):
            if await self._async_left_done(left, now, timeout_s, last=last, in_use=in_use):
                self._left.remove(left)

    def _in_use(self, controlling: bool) -> frozenset[str]:
        """The entities control sets now, this circuit's and, while it holds the boiler
        (``controlling``), the boiler's own: they are its to write and to hand back, never an old
        hold's."""
        used = set(self._main) if controlling else set()
        if self._options is not None and (controlling or self.holding):
            used |= {self._options.setpoint, self._options.switch}
        return frozenset(used)

    async def _async_left_done(
        self,
        left: _Left,
        now: float,
        timeout_s: float,
        *,
        last: bool,
        in_use: frozenset[str],
    ) -> bool:
        """One hold's hand-back through its own entities; whether nothing of it is left to follow.
        One control sets now (``in_use``) is no longer its own: it is not written, and with none
        left of its own the hold is done — but one given up that control takes up itself
        (``_take_up_given_up``). One whose two entities Home Assistant no longer has cannot be
        written any more: told once, and dropped; what is done where only its setpoint's is gone,
        or in use: ``_async_without_setpoint``. After a write that failed the next attempt waits
        (``_Left.waits``)."""
        options, config = left.options, left.config
        setpoint_used, switch_used = options.setpoint in in_use, options.switch in in_use
        setpoint_gone = not setpoint_used and self._gone(options.setpoint)
        switch_gone = not switch_used and self._gone(options.switch)
        if setpoint_used and (switch_used or switch_gone):
            ours = self._options
            return not (left.gave_up and ours is not None and _same_way(options, ours))
        if setpoint_gone and (switch_used or switch_gone):
            _LOGGER.warning(
                "The circuit the boiler mixes was held through %s, which Home Assistant no longer "
                "has: it cannot be handed back any more. Check that circuit's water and its pump "
                "on the device",
                options.setpoint,
            )
            return True
        if left.gave_up:
            if not module_set(self._read(options, config, now), config):
                return False
            _LOGGER.info("The module of the circuit the boiler mixes is set again")
            return True
        if not last and left.waits(now):
            return False
        if setpoint_gone or setpoint_used:
            return await self._async_without_setpoint(left, now, timeout_s, in_use=setpoint_used)
        for _pass in range(GIVE_BACK_WRITES + 1):
            left.state, outcome, went = await self._async_back_pass(
                options,
                config,
                left.state,
                now,
                timeout_s,
                left=left,
                switch_gone=switch_gone,
                switch_used=switch_used,
            )
            if outcome is not BackOutcome.OWED or not went:
                break
        if went is False:
            left.failed(now)
        else:
            left.tried_at = None
        # A module's writes wait for its setpoint: no try of theirs fails, so none is logged.
        if went is None and not left.away_logged and not _reachable(self._entity(options.setpoint)):
            left.away_logged = True
            _LOGGER.warning(
                "Handing back the circuit the boiler mixes through its earlier entities waits: %s "
                "is out of reach",
                options.setpoint,
            )
        if outcome is BackOutcome.DONE:
            _LOGGER.info("The circuit held through its earlier entities is handed back")
            return True
        if outcome is BackOutcome.FAILED:
            left.gave_up = True
            _tell_given_up(options)
        return False

    async def _async_without_setpoint(
        self, left: _Left, now: float, timeout_s: float, *, in_use: bool
    ) -> bool:
        """A hold whose setpoint Home Assistant no longer has, or control sets now (``in_use``), its
        switch still its own: no water can be written, so what the switch alone can do is done.
        Over ESPHome the circuit is switched off — or, its water control's, left on, as any
        hand-back leaves it. A module whose pump command carries no water has its pump left on,
        until that is reported; one whose command may carry a water nobody knows, or in the place
        of control's, is not touched: the user sets it, and is told until then (``gave_up``)."""
        options, config = left.options, left.config
        if config.device is not SecondDevice.EMS_ESP:
            if not await self._async_switch(options, in_use, timeout_s, left=left):
                left.failed(now)
                return False
            if in_use:
                _LOGGER.info("The circuit held through its earlier switch is handed back")
                return True
            _LOGGER.warning(
                "The circuit the boiler mixes was held through %s, which Home Assistant no longer "
                "has: its water cannot be handed back any more, and the circuit is switched off. "
                "Check that circuit's water on the device",
                options.setpoint,
            )
            return True
        outcome = BackOutcome.FAILED
        if not config.pump_with_setpoint:
            for _pass in range(PUMP_WRITES):  # once more to read what the command did
                inputs = self._read(options, config, now)
                left.state, tell, outcome = hand_back_pump(left.state, inputs)
                if not tell:
                    break
                if not await self._async_switch(options, True, timeout_s, left=left):
                    left.state = back_write_failed(left.state, switch=True)
                    left.failed(now)
                    return False
        left.tried_at = None
        if outcome is BackOutcome.DONE and in_use:
            _LOGGER.info("The circuit held through its earlier switch is handed back")
            return True
        if outcome is BackOutcome.DONE:
            _LOGGER.warning(
                "The mixing module was held through %s, which Home Assistant no longer has: its "
                "pump is on, its water cannot be set any more. Set it on the device",
                options.setpoint,
            )
            return True
        if outcome is BackOutcome.FAILED:
            left.gave_up = True
            _tell_given_up(options)
        return False

    async def _async_back_pass(
        self,
        options: SecondOptions,
        config: SecondConfig,
        state: SecondState,
        now: float,
        timeout_s: float,
        *,
        left: _Left | None = None,
        switch_gone: bool = False,
        switch_used: bool = False,
    ) -> tuple[SecondState, BackOutcome, bool | None]:
        """What a hand-back writes now, read afresh: the state after it, how it stands, and
        whether its writes went out — ``None`` where there was none, so nothing more follows now.
        ``left``: the hold through entities of its own it is of. ``switch_gone``: there is no
        switch any more, so nothing is written to it; a module's pump then never reports on.
        ``switch_used``: control sets it now: not written either, nor is a pump waited for."""
        inputs = self._read(options, config, now)
        if switch_used:
            inputs, state = replace(inputs, switch_on=True), replace(state, pump_off=False)
            switch_gone = True
        if config.device is not SecondDevice.EMS_ESP:
            for step in hand_back_writes(config, inputs):
                if any(await self._async_back_writes(options, step, timeout_s, left, switch_gone)):
                    return state, BackOutcome.OWED, False
            return state, BackOutcome.DONE, True
        state, step, outcome = hand_back_module(state, inputs, config)
        unsent, unswitched = await self._async_back_writes(
            options, step, timeout_s, left, switch_gone
        )
        if unsent or unswitched:
            state = back_write_failed(state, setpoint=unsent, switch=unswitched)
            return state, BackOutcome.OWED, False
        return state, outcome, None if step.setpoint is None and step.switch is None else True

    async def _async_back_writes(
        self,
        options: SecondOptions,
        step: SecondStep,
        timeout_s: float,
        left: _Left | None,
        switch_gone: bool,
    ) -> tuple[bool, bool]:
        """A hand-back step's writes, the water then the switch, the first that fails ending them:
        whether the water, and whether the switch, did not go out. ``switch_gone``: no switch to
        write."""
        if step.setpoint is not None and not await self._async_set(
            options, step.setpoint, timeout_s, left=left
        ):
            return True, step.switch is not None
        if step.switch is None or switch_gone:
            return False, False
        return False, not await self._async_switch(options, step.switch, timeout_s, left=left)

    def _gone(self, entity: str) -> bool:
        """Home Assistant runs, and has neither a state nor a registry entry of ``entity``: it was
        deleted. One only unavailable, disabled or not set up yet still has one of them."""
        return (
            self._hass.state is CoreState.running
            and self._entity(entity) is None
            and er.async_get(self._hass).async_get(entity) is None
        )

    # --- the writes ----------------------------------------------------------------------

    async def _async_set(
        self,
        options: SecondOptions,
        celsius: float,
        timeout_s: float = WRITE_TIMEOUT_S,
        *,
        left: _Left | None = None,
    ) -> bool:
        """The circuit's water written, in the entity's own unit; it lies on its steps already."""
        entity = options.setpoint
        state = self._entity(entity)
        unit = None if state is None else state.attributes.get("unit_of_measurement")
        shown = unit if isinstance(unit, str) else None
        value = celsius_to(celsius, shown, unitless(self._hass))
        data = {} if value is None else {"value": round(value, 6)}
        return await self._async_call(
            entity, "set_value", data, timeout_s, ready=value is not None, left=left
        )

    async def _async_switch(
        self,
        options: SecondOptions,
        on: bool,
        timeout_s: float = WRITE_TIMEOUT_S,
        *,
        left: _Left | None = None,
    ) -> bool:
        return await self._async_call(
            options.switch, "turn_on" if on else "turn_off", {}, timeout_s, left=left
        )

    async def _async_call(
        self,
        entity: str,
        service: str,
        data: Mapping[str, Any],
        timeout_s: float,
        *,
        ready: bool = True,
        left: _Left | None = None,
    ) -> bool:
        """One write, within ``timeout_s``; whether it went through. A failure is logged once
        until a write gets through again, and shown; one of a hold through entities of its own
        (``left``) only at its first try, and never as control's own."""
        try:
            if not ready or not _reachable(self._entity(entity)):
                raise ValueError(f"{entity} cannot be written now")
            async with asyncio.timeout(timeout_s):
                await self._hass.services.async_call(
                    _domain(entity), service, {"entity_id": entity, **data}, blocking=True,
                    context=Context(),
                )  # fmt: skip
        except Exception as err:  # a cancellation (no Exception) passes: a stop's own
            if left is not None:
                _LOGGER.log(
                    logging.DEBUG if left.tries else logging.WARNING,
                    "Handing back the circuit the boiler mixes through its earlier entities "
                    "(%s) failed, and is tried again: %r",
                    entity,
                    err,
                )
                return False
            if not self.write_failed:
                _LOGGER.warning("Writing the circuit the boiler mixes (%s) failed: %r", entity, err)
            self.write_failed = True
            return False
        if left is None:
            self.write_failed = False
        return True

    # --- the store -----------------------------------------------------------------------

    def named_entities(self) -> dict[str, tuple[str, ...]]:
        """The entities of the holds through entities of their own, each with its fields: a rename
        of one is followed as those the settings name are."""
        found: dict[str, tuple[str, ...]] = {}
        for left in self._left:
            options = left.options
            for name, entity in (
                ("second_setpoint", options.setpoint),
                ("second_switch", options.switch),
                ("second_read_back", options.read_back),
            ):
                if entity:
                    found.setdefault(entity, (f"circuits.{options.circuit_id}.{name}",))
        return found

    def rename_entity(self, old: str, new: str) -> bool:
        """Home Assistant renamed an entity: the circuit goes on through the new name, and a hold
        is stored — and handed back — under it. Whether one of its entities was."""
        changed = False
        self._main = tuple(new if entity == old else entity for entity in self._main)
        if self._options is not None and old in self._options.entities:
            self._options = _renamed(self._options, old, new)
            changed = True
        for left in self._left:
            if old in left.options.entities:
                left.options = _renamed(left.options, old, new)
                left.tried_at, left.tries = None, 0  # through the new name at the next step
                changed = True
        return changed

    def stored(self) -> dict[str, Any]:
        """What a restart must know: a hold with its entities, its water, and what it is handed
        back with; a fault with the settings it was found with; and the holds of an earlier run not
        handed back yet, or given up — each with how far a module's hand-back is. Empty without
        any."""
        found: dict[str, Any] = {}
        if self.holding and self._options is not None and self._config is not None:
            found["held"] = _record(self._options, self._config, self._state) | {
                "target": self._state.target,
                "heats": self._state.heats,
            }
        if self._left:
            found["left"] = [
                _record(left.options, left.config, left.state) | {"gave_up": left.gave_up}
                for left in self._left
            ]
        if self._state.fault is not None and self._options is not None:
            found["fault"] = {
                "reason": self._state.fault.value,
                "circuit": self._options.circuit_id,
                "settings": self._settings,
                "at_zero": self._state.fault_at_zero,
                **_progress(self._options, self._state),
            }
        return found

    def restore(self, raw: object) -> None:
        """What the last run stored: a hold through the same entities is held again — repeated
        while control goes on, handed back once it does not; another is handed back through its
        own entities; a fault counts only with the settings unchanged. What cannot be read is
        logged and left."""
        if raw is None:
            return
        if not isinstance(raw, Mapping):
            _LOGGER.warning("Ignoring a stored circuit of the boiler's that is not a mapping")
            return
        stored_fault, stored_left = raw.get("fault"), raw.get("left")
        fault = self._stored_fault(stored_fault)
        at_zero = isinstance(stored_fault, Mapping) and stored_fault.get("at_zero") is True
        self._state = replace(
            _progress_from(None if fault is None else stored_fault),
            fault=fault,
            fault_at_zero=fault is not None and at_zero,
        )
        listed = stored_left if isinstance(stored_left, list) else [stored_left]
        self._left = [left for one in listed if (left := _left_from(one)) is not None]
        held = raw.get("held")
        if held is None:
            return
        earlier = _left_from(held)
        if earlier is None or not isinstance(held, Mapping):
            return
        ours = self._options
        if ours is None or not _same_way(earlier.options, ours):
            self._left.append(earlier)
            return
        self.holding = True
        self._state = replace(
            restored_second(
                target=parse_number(held.get("target")),
                heats=held.get("heats") is True,
                fault=fault,
                back=earlier.state,
            ),
            fault_at_zero=self._state.fault_at_zero,
        )

    def _stored_fault(self, raw: object) -> SecondFault | None:
        if not isinstance(raw, Mapping) or raw.get("settings") != self._settings:
            return None
        if raw.get("circuit") != self.circuit_id:
            return None
        reason = raw.get("reason")
        for fault in SecondFault:
            # Out of reach is only told, never kept: no circuit was given back for it.
            if fault.value == reason and fault is not SecondFault.OUT_OF_REACH:
                return fault
        _LOGGER.warning("Ignoring an unknown stored fault of the circuit the boiler mixes")
        return None


def _reachable(state: State | None) -> bool:
    """An entity Home Assistant can write: there, and not unavailable; one without a value yet
    is."""
    return state is not None and state.state != "unavailable"


def _renamed(options: SecondOptions, old: str, new: str) -> SecondOptions:
    def name(entity: str) -> str:
        return new if entity == old else entity

    return replace(
        options,
        setpoint=name(options.setpoint),
        switch=name(options.switch),
        present=None if options.present is None else name(options.present),
        active=None if options.active is None else name(options.active),
        read_back=None if options.read_back is None else name(options.read_back),
    )


def _same_way(one: SecondOptions, other: SecondOptions) -> bool:
    """The same circuit, set through the same two entities of the same device."""
    return (one.circuit_id, one.device, one.setpoint, one.switch) == (
        other.circuit_id,
        other.device,
        other.setpoint,
        other.switch,
    )


def _tell_given_up(options: SecondOptions) -> None:
    _LOGGER.error(
        "The mixing module set through %s cannot be left with the lowest water temperature and its "
        "pump on, or does not report so: nothing more is written to it; set it by hand",
        options.setpoint,
    )


def _progress(options: SecondOptions, state: SecondState) -> dict[str, Any]:
    """How far a module's give-back or hand-back is, as a restart must know it; over ESPHome one
    begins afresh."""
    if options.device is not SecondDevice.EMS_ESP:
        return {}
    back = unfinished(state)
    return {
        "given": back.given,
        "given_at": back.given_at,
        "pump_on": back.pump_left_on,
        "pump_sends": back.pump_sends,
        "pump_at": back.pump_at,
        "pump_off": back.pump_off,
        "again": back.lowest_again,
    }


def _progress_from(raw: object) -> SecondState:
    """``_progress`` as stored; what is missing or cannot be read counts as not done yet."""
    if not isinstance(raw, Mapping):
        return SecondState()
    given = parse_number(raw.get("given"))
    given = 0.0 if given is None else min(max(given, 0.0), GIVE_BACK_WRITES)
    told = raw.get("pump_off")
    pump_on = raw.get("pump_on") is True
    sends = parse_number(raw.get("pump_sends"))
    sends = 1.0 if sends is None else min(max(sends, 1.0), PUMP_WRITES)
    return SecondState(
        given=int(given),
        given_at=parse_number(raw.get("given_at")) if given >= 1 else None,
        pump_left_on=pump_on,
        pump_sends=int(sends) if pump_on else 0,
        pump_at=parse_number(raw.get("pump_at")) if pump_on else None,
        # Not stored: a circuit that was not to heat had its pump off.
        pump_off=told if isinstance(told, bool) else raw.get("heats") is False,
        lowest_again=raw.get("again") is True,
    )


def _record(options: SecondOptions, config: SecondConfig, state: SecondState) -> dict[str, Any]:
    return _progress(options, state) | {
        "circuit": options.circuit_id,
        "device": options.device.value,
        "setpoint": options.setpoint,
        "switch": options.switch,
        "read_back": options.read_back,
        "lowest": config.lowest,
        "maximum": config.maximum,
        "release": config.release,
        "pump_with_setpoint": config.pump_with_setpoint,
    }


def _left_from(raw: object) -> _Left | None:
    """A stored hold, read as far as it hands the circuit back; ``None`` for none, or one that
    names no entity, no known device or no lowest water, which is logged."""
    if raw is None:
        return None
    if isinstance(raw, Mapping):
        setpoint, switch, read_back = (raw.get(k) for k in ("setpoint", "switch", "read_back"))
        lowest = parse_number(raw.get("lowest"))
        device = next((d for d in SecondDevice if d.value == raw.get("device")), None)
        if (
            isinstance(setpoint, str)
            and isinstance(switch, str)
            and setpoint
            and switch
            and lowest is not None
            and device is not None
        ):
            maximum = parse_number(raw.get("maximum"))
            if maximum is not None:
                lowest = min(lowest, maximum)
            options = SecondOptions(
                str(raw.get("circuit")),
                device,
                setpoint,
                switch,
                read_back=read_back if isinstance(read_back, str) and read_back else None,
                maximum=maximum,
                pump_with_setpoint=raw.get("pump_with_setpoint") is not False,
            )
            held = GuardConfig(write_type=WriteType.HELD)
            return _Left(
                options,
                SecondConfig(
                    device,
                    lowest,
                    held,
                    replace(held, two_valued=True),
                    maximum=maximum,
                    pump_with_setpoint=options.pump_with_setpoint,
                    release=parse_number(raw.get("release")),
                ),
                _progress_from(raw),
                gave_up=raw.get("gave_up") is True,
            )
    _LOGGER.warning(
        "A stored hold of the circuit the boiler mixes cannot be read: check that circuit's water "
        "on the boiler"
    )
    return None
