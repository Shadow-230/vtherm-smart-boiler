"""W32 (R6.3): the circuit the boiler mixes itself, in Home Assistant — reading its entities and
writing what the pure rules in ``core.second_circuit`` decide.

Beside the boiler's own control, as the mixing valves' drives are (``mixing_drive``). While control
holds the boiler, each step writes the circuit's water and then its switch: over ESPHome the second
circuit's setpoint and enable, on EMS-ESP the mixing module's set flow temperature and its pump. In
the recognition period only what was held is repeated; a step without a decision writes nothing;
giving the circuit back waits for neither. Control no longer holding the boiler — switched off,
blocked, stopped, reloaded, failed — hands the circuit back once: a write that fails is tried again
at the next step. A hold is stored with the control state, with the entities it went through and
what it is handed back with: a run that finds one its own settings no longer name hands it back
through those. Nothing here stops the first circuit: a write that fails is told and made again, a
fault gives this circuit back alone, and the first circuit's control goes on.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from homeassistant.core import Context, HomeAssistant, State

from .control_config import ControlOptions, HandBack, SecondOptions
from .core.guards import HELD_REFRESH_S, GuardConfig, WriteType
from .core.installation import SecondDevice
from .core.limits import Grid
from .core.second_circuit import (
    SecondConfig,
    SecondFault,
    SecondInputs,
    SecondPhase,
    SecondState,
    SecondStep,
    follow_second,
    hand_back_writes,
    released_second,
    restored_second,
    second_write_failed,
)
from .transport.entities import read_grid, read_on_off, read_temperature, unitless
from .transport.writers import WRITE_TIMEOUT_S
from .units import celsius_to, parse_number, temperature_unit_known

if TYPE_CHECKING:
    from .core.controller import SecondNeed

_LOGGER = logging.getLogger(__name__)

_NOTHING = Grid(1.0, 1.0, 0.0)  # an entity in no temperature unit takes no water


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


def second_says_present(hass: HomeAssistant, options: SecondOptions | None) -> bool:
    """Whether the boiler says it has the circuit (ESPHome, OpenTherm ID 3); where nothing says it
    — EMS-ESP, no such circuit — nothing is asked."""
    if options is None or options.device is not SecondDevice.ESPHOME or options.present is None:
        return True
    return read_on_off(hass, options.present) is True


def stored_hold(stored_control: object) -> bool:
    """Whether the control state says that the last run still held such a circuit."""
    second = stored_control.get("second_circuit") if isinstance(stored_control, Mapping) else None
    return isinstance(second, Mapping) and bool(second.get("held") or second.get("left"))


def _domain(entity_id: str) -> str:
    return entity_id.split(".", 1)[0]


@dataclass(frozen=True, slots=True)
class _Left:
    """A hold of the last run through entities this run's settings no longer name: handed back
    through them."""

    options: SecondOptions
    config: SecondConfig


class SecondDrive:
    """The circuit the boiler mixes itself, as one control unit runs it. ``settings``: the entry's
    settings as a digest (``settings_key``), by which a stored fault still counts."""

    def __init__(
        self,
        hass: HomeAssistant,
        control: ControlOptions,
        settings: str,
        *,
        active: bool = True,
    ) -> None:
        self._hass = hass
        self._options = control.second if active else None
        self._config = None if self._options is None else second_config(self._options, control)
        self._settings = settings
        self._state = SecondState()
        self._phase = SecondPhase.NOT_HELD
        self._left: _Left | None = None
        self.holding = False  # its entities may hold a value of the plugin's
        self.took = False  # they were taken at this step: the store saves at once
        self.write_failed = False  # the last write failed: made again at the next step
        self._read_back: float | None = None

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
        return self.holding or self._left is not None

    @property
    def fault(self) -> SecondFault | None:
        return self._state.fault

    @property
    def heating(self) -> float | None:
        """The water the boiler is asked for by this circuit now; ``None`` while it is not to
        heat, or was given back."""
        state = self._state
        return state.target if self.holding and state.heats and state.fault is None else None

    @property
    def closed(self) -> frozenset[str]:
        """EMS-ESP: given back, it asks the boiler for no water any more
        (``ControlInputs.mixing_closed``)."""
        options = self._options
        if options is None or options.device is not SecondDevice.EMS_ESP or self.fault is None:
            return frozenset()
        return frozenset({options.circuit_id})

    @property
    def capped(self) -> dict[str, float]:
        """EMS-ESP: given back, and its module has not reported the lowest water yet: the boiler's
        water stays at or below the circuit's highest (``ControlInputs.mixing_capped``)."""
        options = self._options
        if options is None or not self.closed or self._state.lowest_shown:
            return {}
        return {} if options.maximum is None else {options.circuit_id: options.maximum}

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
            "fault": None if self.fault is None else self.fault.value,
            "write_failed": self.write_failed,
        }

    def new_session(self) -> None:
        """Control switched off: a fault goes, and the next session tries the circuit again."""
        self._state = SecondState()
        if not self.holding:
            self._phase = SecondPhase.NOT_HELD

    # --- one step ------------------------------------------------------------------------

    async def async_step(
        self,
        now: float,
        need: SecondNeed | None,
        *,
        controlling: bool,
        recognition: bool,
        dhw: bool | None,
    ) -> None:
        """One step. ``need``: what the controller decided for the circuit, ``None`` where it
        decided nothing new. ``controlling``: control holds the boiler and may write — else the
        circuit is handed back; ``recognition``: only what was held is repeated. An error here is
        this circuit's own: logged, the circuit given back, the boiler's control going on."""
        self.took = False
        try:
            await self._async_follow(
                now, need, controlling=controlling, recognition=recognition, dhw=dhw
            )
        except Exception:
            if self.fault is SecondFault.INTERNAL_ERROR:
                _LOGGER.debug(
                    "The step of the circuit the boiler mixes failed again", exc_info=True
                )
            else:
                _LOGGER.exception(
                    "The step of the circuit the boiler mixes failed: that circuit alone is given "
                    "back"
                )
            self._state = SecondState(fault=SecondFault.INTERNAL_ERROR)
            await self.async_hand_back()

    async def _async_follow(
        self,
        now: float,
        need: SecondNeed | None,
        *,
        controlling: bool,
        recognition: bool,
        dhw: bool | None,
    ) -> None:
        await self._async_hand_back_left()
        if self._options is None or self._config is None:
            return
        inputs = self._read(self._options, self._config, now)
        self._read_back = inputs.read_back
        if not controlling:
            await self._async_hand_back()
            return
        if recognition or self._state.fault is not None:
            if not self.holding and self._state.fault is None:
                return  # nothing new in the recognition period
            # What was held goes on; giving back waits for no decision.
            inputs = replace(inputs, boiler_wanted=self._state.heats)
        elif need is None:
            return
        else:
            inputs = replace(
                inputs,
                boiler_wanted=need.boiler,
                claims=need.claims,
                target=need.water,
                boiler_max=need.boiler_max,
            )
        self._state, step = follow_second(self._state, replace(inputs, dhw=dhw), self._config)
        await self._async_write_step(self._options, step)
        self._phase = step.phase
        if step.phase is SecondPhase.GIVEN_BACK:
            self.holding = False

    async def _async_write_step(self, options: SecondOptions, step: SecondStep) -> None:
        """The step's writes: the water, then the switch — never switched on where the water did
        not go out, as the circuit would run with the one from before."""
        if step.setpoint is None and step.switch is None:
            return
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

    def _read(self, options: SecondOptions, config: SecondConfig, now: float) -> SecondInputs:
        """What the circuit's entities show now."""
        state = self._entity(options.setpoint)
        read_back = options.read_back or options.setpoint
        shown = self._entity(read_back)
        present = None if options.present is None else read_on_off(self._hass, options.present)
        return SecondInputs(
            now=now,
            boiler_wanted=False,
            claims=None,
            target=None,
            read_back=read_temperature(self._hass, read_back).value,
            switch_on=read_on_off(self._hass, options.switch),
            present=present,
            active=None if options.active is None else read_on_off(self._hass, options.active),
            available=_reachable(state),
            grid=self._grid(options.setpoint, state),
            reported_at=None if shown is None else shown.last_changed.timestamp(),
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

    async def async_hand_back(self, timeout_s: float = WRITE_TIMEOUT_S) -> None:
        """The circuit handed back (control stopping, or an error), each write within
        ``timeout_s``; never raises. The first one that fails ends the attempt: it stays held, and
        the next step, or the next start, tries again."""
        try:
            await self._async_hand_back_left(timeout_s)
            await self._async_hand_back(timeout_s)
        except Exception:  # whatever follows — the unload, the boiler's own checks — goes on
            _LOGGER.exception("Handing the circuit the boiler mixes back failed")

    async def _async_hand_back(self, timeout_s: float = WRITE_TIMEOUT_S) -> None:
        self._phase = SecondPhase.NOT_HELD
        if not self.holding or self._options is None or self._config is None:
            return
        if await self._async_give_back(self._options, self._config, timeout_s):
            self.holding = False
            self._state = released_second(self._state)

    async def _async_hand_back_left(self, timeout_s: float = WRITE_TIMEOUT_S) -> None:
        """What the last run held through entities the settings no longer name."""
        left = self._left
        if left is not None and await self._async_give_back(left.options, left.config, timeout_s):
            _LOGGER.info("The circuit held through its earlier entities is handed back")
            self._left = None

    async def _async_give_back(
        self, options: SecondOptions, config: SecondConfig, timeout_s: float
    ) -> bool:
        for step in hand_back_writes(config, self._read(options, config, 0.0)):
            if step.setpoint is not None and not await self._async_set(
                options, step.setpoint, timeout_s
            ):
                return False
            if step.switch is not None and not await self._async_switch(
                options, step.switch, timeout_s
            ):
                return False
        return True

    # --- the writes ----------------------------------------------------------------------

    async def _async_set(
        self, options: SecondOptions, celsius: float, timeout_s: float = WRITE_TIMEOUT_S
    ) -> bool:
        """The circuit's water written, in the entity's own unit; it lies on its steps already."""
        entity = options.setpoint
        state = self._entity(entity)
        unit = None if state is None else state.attributes.get("unit_of_measurement")
        shown = unit if isinstance(unit, str) else None
        value = celsius_to(celsius, shown, unitless(self._hass))
        data = {} if value is None else {"value": round(value, 6)}
        return await self._async_call(entity, "set_value", data, timeout_s, ready=value is not None)

    async def _async_switch(
        self, options: SecondOptions, on: bool, timeout_s: float = WRITE_TIMEOUT_S
    ) -> bool:
        return await self._async_call(
            options.switch, "turn_on" if on else "turn_off", {}, timeout_s
        )

    async def _async_call(
        self,
        entity: str,
        service: str,
        data: Mapping[str, Any],
        timeout_s: float,
        *,
        ready: bool = True,
    ) -> bool:
        """One write, within ``timeout_s``; whether it went through. A failure is logged once
        until a write gets through again, and shown."""
        try:
            if not ready or not _reachable(self._entity(entity)):
                raise ValueError(f"{entity} cannot be written now")
            async with asyncio.timeout(timeout_s):
                await self._hass.services.async_call(
                    _domain(entity), service, {"entity_id": entity, **data}, blocking=True,
                    context=Context(),
                )  # fmt: skip
        except Exception as err:  # a cancellation (no Exception) passes: a stop's own
            if not self.write_failed:
                _LOGGER.warning("Writing the circuit the boiler mixes (%s) failed: %r", entity, err)
            self.write_failed = True
            return False
        self.write_failed = False
        return True

    # --- the store -----------------------------------------------------------------------

    def rename_entity(self, old: str, new: str) -> bool:
        """Home Assistant renamed an entity: the circuit goes on through the new name, and a hold
        is stored — and handed back — under it. Whether one of its entities was."""
        changed = False
        if self._options is not None and old in self._options.entities:
            self._options = _renamed(self._options, old, new)
            changed = True
        if self._left is not None and old in self._left.options.entities:
            self._left = replace(self._left, options=_renamed(self._left.options, old, new))
            changed = True
        return changed

    def stored(self) -> dict[str, Any]:
        """What a restart must know: a hold with its entities, its water, and what it is handed
        back with; a fault with the settings it was found with; and a hold of an earlier run not
        handed back yet. Empty without any."""
        found: dict[str, Any] = {}
        if self.holding and self._options is not None and self._config is not None:
            found["held"] = _record(self._options, self._config) | {
                "target": self._state.target,
                "heats": self._state.heats,
            }
        if self._left is not None:
            found["left"] = _record(self._left.options, self._left.config)
        if self._state.fault is not None and self._options is not None:
            found["fault"] = {
                "reason": self._state.fault.value,
                "circuit": self._options.circuit_id,
                "settings": self._settings,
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
        fault = self._stored_fault(raw.get("fault"))
        self._state = replace(self._state, fault=fault)
        self._left = _left_from(raw.get("left"))
        held = raw.get("held")
        if held is None:
            return
        earlier = _left_from(held)
        if earlier is None or not isinstance(held, Mapping):
            return
        ours = self._options
        if ours is None or not _same_way(earlier.options, ours):
            self._left = earlier
            return
        self.holding = True
        self._state = restored_second(
            target=parse_number(held.get("target")), heats=held.get("heats") is True, fault=fault
        )

    def _stored_fault(self, raw: object) -> SecondFault | None:
        if not isinstance(raw, Mapping) or raw.get("settings") != self._settings:
            return None
        if raw.get("circuit") != self.circuit_id:
            return None
        try:
            return SecondFault(str(raw.get("reason")))
        except ValueError:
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


def _record(options: SecondOptions, config: SecondConfig) -> dict[str, Any]:
    return {
        "circuit": options.circuit_id,
        "device": options.device.value,
        "setpoint": options.setpoint,
        "switch": options.switch,
        "read_back": options.read_back,
        "lowest": config.lowest,
        "maximum": config.maximum,
        "release": config.release,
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
                    release=parse_number(raw.get("release")),
                ),
            )
    _LOGGER.warning(
        "A stored hold of the circuit the boiler mixes cannot be read: check that circuit's water "
        "on the boiler"
    )
    return None
