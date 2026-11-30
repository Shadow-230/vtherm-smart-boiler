"""The built-in "heat now" on the Home Assistant side (I14.21, the owner's decision of 2026-11-30).

Where the user picked a writable hot-water setpoint entity and the boiler has a tank, a run —
started from the Boiler page's tile by an administrator, or by the action
``vtherm_smart_boiler.heat_hot_water_now`` — raises the setpoint through that entity, waits for
the charge to start, and puts the setpoint back (``core.heat_now`` holds the rules). Every write
goes through Home Assistant's own action for the entity's domain — ``set_value``,
``water_heater.set_temperature`` or ``climate.set_temperature`` — from the backend, so the
setpoint goes back with no browser open. The hot-water enable and heating control are never
touched.

The setpoint is surely put back: the value is stored in the plugin's own store before the raise;
a run cut short by a restart, a crash or a reload puts it back at the next start — only where it
is still raised; Home Assistant's stop puts it back from a shutdown job, an unload or a removal
of the entry too; a return that fails is tried again every minute, and a repair issue says so
after a few minutes, deleted once it is back.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from homeassistant.core import (
    CALLBACK_TYPE,
    Context,
    Event,
    EventStateChangedData,
    HassJob,
    HomeAssistant,
    callback,
)
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    DHW_SETPOINT_CONTROL,
    DOMAIN,
    HEAT_NOW_STORE_VERSION,
    HISTORY_DAYS,
    heat_now_store_key,
)
from .core import heat_now as law
from .core.daily import DAY
from .core.heat_now import Difference, Readings, Refusal, ReturnStep
from .core.hot_water import charges, start_difference
from .core.installation import DhwType
from .core.signals import Signal
from .transport.entities import shown_step, step_scale, unitless
from .transport.writers import WRITE_TIMEOUT_S, WriteError
from .units import celsius_to, parse_number, temperature_to_celsius

if TYPE_CHECKING:
    from datetime import datetime

    from homeassistant.core import State

    from .coordinator import SmartBoilerCoordinator
    from .core.readings import BoilerSnapshot

_LOGGER = logging.getLogger(__name__)

SERVICE = "heat_hot_water_now"
ISSUE = "heat_now_not_returned"
REMOVAL_ISSUE = "heat_now_not_returned_after_removal"
# Home Assistant gives all shutdown jobs 20 s together (Q3.3), the control unit's hand-back 15 s
# of them: the return at the stop is one write, capped at 5 s.
STOP_WRITE_TIMEOUT_S = 5.0
NUMBER_DOMAINS = frozenset({"number", "input_number"})
TARGET_DOMAINS = frozenset({"water_heater", "climate"})
TARGET_TEMPERATURE = 1  # WaterHeaterEntityFeature and ClimateEntityFeature.TARGET_TEMPERATURE


def heat_now_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, HEAT_NOW_STORE_VERSION, heat_now_store_key(entry_id), atomic_writes=True)


@dataclass(frozen=True, slots=True)
class Control:
    """The user's hot-water setpoint entity as a run reads it: its value, bounds and step in its
    own unit — a number's shown unit, Home Assistant's own for a water heater or a climate;
    ``unit`` ``None`` where not known."""

    entity_id: str
    unit: str | None
    raw: float | None
    low: float | None
    high: float | None
    step: float

    def celsius(self, raw: float | None) -> float | None:
        return None if raw is None else temperature_to_celsius(raw, self.unit, None)

    def own(self, celsius: float) -> float | None:
        return celsius_to(celsius, self.unit, None)

    @property
    def value(self) -> float | None:
        """Its value in °C; ``None`` where its value or unit is not known."""
        return self.celsius(self.raw)

    def raised(self, target: float) -> float | None:
        """The value it takes for a raise to ``target`` °C, in its own unit: up to its grid,
        within its maximum; ``None`` where its bounds or unit are not known."""
        own = self.own(target)
        if own is None or self.low is None or self.high is None or self.low >= self.high:
            return None
        return law.grid_up(max(own, self.low), self.step, self.low, self.high)


def read_control(hass: HomeAssistant, entity_id: str) -> Control | None:
    """The setpoint entity now; ``None`` while it is missing or unavailable, of another domain,
    or a water heater or climate without a target temperature."""
    state = hass.states.get(entity_id)
    if state is None or state.state == "unavailable":
        return None
    attributes = state.attributes
    if state.domain in NUMBER_DOMAINS:
        shown = attributes.get("unit_of_measurement")
        unit = (shown if isinstance(shown, str) else None) if shown else unitless(hass)
        step = shown_step(state, step_scale(hass, state)) or 0.0
        return Control(
            entity_id,
            unit,
            parse_number(state.state),
            parse_number(attributes.get("min")),
            parse_number(attributes.get("max")),
            step,
        )
    if state.domain in TARGET_DOMAINS:
        features = parse_number(attributes.get("supported_features")) or 0
        if not int(features) & TARGET_TEMPERATURE:
            return None
        target_step = parse_number(attributes.get("target_temp_step"))
        return Control(
            entity_id,
            hass.config.units.temperature_unit,
            parse_number(attributes.get("temperature")),
            parse_number(attributes.get("min_temp")),
            parse_number(attributes.get("max_temp")),
            target_step if target_step is not None and target_step > 0 else 0.0,
        )
    return None


async def async_write(
    hass: HomeAssistant, entity_id: str, value: float, timeout_s: float = WRITE_TIMEOUT_S
) -> None:
    """One write of the hot-water setpoint through Home Assistant's own action for the entity's
    domain, ``value`` in the entity's own unit; raises ``WriteError`` for any failure."""
    state = hass.states.get(entity_id)
    if state is None or state.state == "unavailable":
        raise WriteError(f"{entity_id} is unavailable")
    domain = state.domain
    if domain in NUMBER_DOMAINS:
        service, data = "set_value", {"entity_id": entity_id, "value": value}
    elif domain in TARGET_DOMAINS:
        service, data = "set_temperature", {"entity_id": entity_id, "temperature": value}
    else:
        raise WriteError(f"{entity_id}: no setpoint to write")
    try:
        async with asyncio.timeout(timeout_s):
            await hass.services.async_call(domain, service, data, blocking=True, context=Context())
    except asyncio.CancelledError:
        task = asyncio.current_task()
        if task is not None and task.cancelling():
            raise  # a stop cancels the run: not a failed write
        raise WriteError(f"{domain}.{service}: cancelled inside the service") from None
    except Exception as err:  # every failure is a failed write, said to the user
        raise WriteError(f"{domain}.{service}: {err!r}") from err


@dataclass(slots=True)
class Pending:
    """A run's setpoint to put back: the user's entity, the value it had and the raise, each in
    the entity's unit then (``unit``) and in °C. ``sure``: this run of the plugin wrote the raise
    (not stored: a record found at a start is never sure). ``returned_at``: when its last return
    write went through in this run of the plugin."""

    entity_id: str
    original: float
    raised: float
    original_c: float
    raised_c: float
    unit: str | None
    started_at: float
    sure: bool = False
    returned_at: float | None = None

    def stored(self) -> dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "original": self.original,
            "raised": self.raised,
            "original_c": self.original_c,
            "raised_c": self.raised_c,
            "unit": self.unit,
            "started_at": self.started_at,
        }

    @classmethod
    def from_stored(cls, data: object) -> Pending | None:
        """The stored record; ``None`` where none is stored or it cannot be read."""
        if not isinstance(data, Mapping):
            return None
        entity = data.get("entity_id")
        numbers = [
            parse_number(data.get(key))
            for key in ("original", "raised", "original_c", "raised_c", "started_at")
        ]
        unit = data.get("unit")
        if not isinstance(entity, str) or not entity or None in numbers:
            return None
        original, raised, original_c, raised_c, started_at = (float(n or 0.0) for n in numbers)
        return cls(
            entity,
            original,
            raised,
            original_c,
            raised_c,
            unit if isinstance(unit, str) else None,
            started_at,
        )

    def value_for(self, control: Control | None) -> float:
        """The original in the entity's unit now — the stored value, converted where the
        entity's unit changed since."""
        if control is None or control.unit == self.unit:
            return self.original
        converted = control.own(self.original_c)
        return self.original if converted is None else round(converted, 6)


def read_stored(data: object) -> tuple[list[float], Pending | None]:
    """The runs and the pending return as stored; what cannot be read is nothing stored — the
    runs then count from now, which allows no more than the limit from here."""
    if not isinstance(data, Mapping):
        return [], None
    raw = data.get("runs")
    runs = [float(t) for t in raw if parse_number(t) is not None] if isinstance(raw, list) else []
    pending = data.get("pending")
    found = Pending.from_stored(pending)
    if pending is not None and found is None:
        _LOGGER.warning("The stored hot-water setpoint to put back cannot be read: %r", pending)
    return runs, found


class Phase(StrEnum):
    """Where a run stands."""

    IDLE = "idle"
    RAISING = "raising"
    WAITING = "waiting"  # for the charge to start, at most ``WAIT_FOR_CHARGE_S``
    STARTED = "started"  # the charge started: ``PAUSE_S`` more
    RETURNING = "returning"  # putting the setpoint back, the boiler's confirmation awaited
    RETRYING = "retrying"  # the return failed: tried again every minute
    DONE = "done"


class Attempt(StrEnum):
    DONE = "done"
    LEFT = "left"
    WRITTEN = "written"  # written, its confirmation not waited for (a stop)
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Outcome:
    """How the last run ended. ``started``: the charge started (``None`` for a run found at a
    start); ``raise_confirmed``: the boiler confirmed the raise; ``left``: the user changed the
    setpoint meanwhile, left as they set it; ``recovered``: a run cut short, finished at this
    start; ``original``: the value put back, in the entity's ``unit``."""

    at: float
    started: bool | None
    raise_confirmed: bool | None
    left: bool
    recovered: bool
    original: float
    unit: str | None

    def view(self) -> dict[str, Any]:
        return {
            "at": self.at,
            "started": self.started,
            "raise_confirmed": self.raise_confirmed,
            "left": self.left,
            "recovered": self.recovered,
            "original": self.original,
            "unit": self.unit,
        }


@dataclass(frozen=True, slots=True)
class Plan:
    """The raise a run makes now: the entity's value and the raise, in its unit and in °C."""

    control: Control
    original: float
    raised: float
    original_c: float
    raised_c: float
    difference: Difference


class HeatNow:
    """The built-in "heat now" of one entry: its runs, and the setpoint each must put back."""

    def __init__(self, hass: HomeAssistant, coordinator: SmartBoilerCoordinator) -> None:
        self._hass = hass
        self._coordinator = coordinator
        self._entry_id = coordinator.config_entry.entry_id
        self._store = heat_now_store(hass, self._entry_id)
        self._runs: list[float] = []
        self._pending: Pending | None = None
        self.phase = Phase.IDLE
        self.outcome: Outcome | None = None
        self._charge_started: bool | None = None
        self._raise_confirmed: bool | None = None
        self._task: asyncio.Task[None] | None = None
        self._retry_unsub: CALLBACK_TYPE | None = None
        self._stop_unsub: CALLBACK_TYPE | None = None
        self._failed_since: float | None = None
        self._stopped = False
        self._lock = asyncio.Lock()

    @property
    def pending(self) -> Pending | None:
        return self._pending

    async def async_load(self) -> None:
        """What the last run left: the runs of the last 24 hours, and a setpoint to put back."""
        try:
            data = await self._store.async_load()
        except Exception:
            _LOGGER.exception("The heat-now store cannot be read; no run is counted from it")
            data = None
        self._runs, self._pending = read_stored(data)

    @callback
    def async_start(self) -> None:
        """Follow Home Assistant's stop, and put back the setpoint a run cut short left."""
        self._stop_unsub = self._hass.async_add_shutdown_job(
            HassJob(self._async_at_stop, f"{DOMAIN} heat-now return")
        )
        if self._pending is not None:
            _LOGGER.info(
                "A heat-now run was cut short: putting %s back to %s where it is still raised",
                self._pending.entity_id,
                self._pending.original,
            )
            self.phase = Phase.RETURNING
            self._spawn(self._async_return(recovered=True), "return")

    # -- what a run is judged by --------------------------------------------------------------

    def _control_id(self) -> str | None:
        return self._coordinator.config.hot_water_controls.get(DHW_SETPOINT_CONTROL)

    def _tank(self) -> bool:
        return self._coordinator.config.installation.boiler.dhw is DhwType.STORAGE

    def _reading(self, snapshot: BoilerSnapshot, signal: Signal) -> float | None:
        """A boiler reading, ``None`` where not mapped, not known or not fresh."""
        if not snapshot.is_mapped(signal):
            return None
        return snapshot.number(signal, self._coordinator.max_age(signal))

    def _observed(self, now: float) -> float | None:
        """The start difference the last charges show (I14.20's, as the tile shows it)."""
        history = self._coordinator.history
        if not history.is_mapped(Signal.DHW_ACTIVE) or not history.is_mapped(Signal.DHW_SETPOINT):
            return None
        temperature = (
            history.signal(Signal.DHW_TEMPERATURE)
            if history.is_mapped(Signal.DHW_TEMPERATURE)
            else None
        )
        found = charges(
            history.signal(Signal.DHW_ACTIVE), temperature, now - HISTORY_DAYS * DAY, now
        )
        seen = start_difference(found, history.signal(Signal.DHW_SETPOINT))
        return None if seen is None else seen.kelvin

    def _judge(self, now: float) -> tuple[Readings, Plan | None, Difference]:
        coordinator = self._coordinator
        snapshot = coordinator.transport.snapshot(now)
        age = coordinator.max_age
        control_id = self._control_id()
        control = read_control(self._hass, control_id) if control_id else None
        setpoint = self._reading(snapshot, Signal.DHW_SETPOINT)
        entity = self._reading(snapshot, Signal.DHW_HYSTERESIS)
        difference = law.switch_on_difference(
            entity, None if entity is not None else self._observed(now)
        )
        plan = None
        if control is not None and control.raw is not None and setpoint is not None:
            raised = control.raised(law.raise_target(setpoint, difference.kelvin))
            original_c, raised_c = control.value, control.celsius(raised)
            if raised is not None and original_c is not None and raised_c is not None:
                plan = Plan(control, control.raw, raised, original_c, raised_c, difference)
        enabled_mapped = snapshot.is_mapped(Signal.DHW_ENABLED)
        readings = Readings(
            control=None if control is None else control.value,
            raised=None if plan is None else plan.raised_c,
            setpoint=setpoint,
            temperature=self._reading(snapshot, Signal.DHW_TEMPERATURE),
            charging=coordinator.dhw_now(snapshot),
            enabled=(
                snapshot.flag(Signal.DHW_ENABLED, age(Signal.DHW_ENABLED))
                if enabled_mapped
                else None
            ),
            enabled_mapped=enabled_mapped,
        )
        return readings, plan, difference

    def _busy(self) -> bool:
        task = self._task
        return self._stopped or self._pending is not None or (task is not None and not task.done())

    def offer(self, now: float) -> tuple[Refusal | None, Plan | None, Difference]:
        """Why a run cannot start now (``None``: it may), and the raise it would make."""
        readings, plan, difference = self._judge(now)
        refused = law.refusal(
            readings,
            tank=self._tank(),
            has_control=self._control_id() is not None,
            busy=self._busy(),
            runs=self._runs,
            now=now,
            difference=difference.kelvin,
        )
        return refused, plan, difference

    def view(self, now: float) -> dict[str, Any]:
        """What the Boiler page's tile shows."""
        refused, plan, difference = self.offer(now)
        pending = self._pending
        return {
            "available": self._tank() and self._control_id() is not None,
            "refusal": None if refused is None else refused.value,
            "phase": self.phase.value,
            "runs_left": law.runs_left(self._runs, now),
            "runs_max": law.RUNS_PER_DAY,
            "wait_s": law.WAIT_FOR_CHARGE_S,
            "pause_s": law.PAUSE_S,
            "difference": {"kelvin": difference.kelvin, "source": difference.source.value},
            "plan": None
            if plan is None
            else {"original": plan.original, "raised": plan.raised, "unit": plan.control.unit},
            "run": None
            if pending is None
            else {
                "original": pending.original,
                "raised": pending.raised,
                "unit": pending.unit,
                "started_at": pending.started_at,
            },
            "failed_since": self._failed_since,
            "outcome": None if self.outcome is None else self.outcome.view(),
        }

    # -- a run --------------------------------------------------------------------------------

    async def async_request(self) -> Refusal | None:
        """Start a run, when one may start: the value to put back stored first, then the run in
        the background. The reason it may not, otherwise."""
        async with self._lock:
            now = dt_util.utcnow().timestamp()
            refused, plan, _difference = self.offer(now)
            if refused is not None:
                return refused
            assert plan is not None  # an offered run has its raise
            runs = self._runs
            self._runs = [*law.recent_runs(runs, now), now]
            self._pending = Pending(
                plan.control.entity_id,
                plan.original,
                plan.raised,
                plan.original_c,
                plan.raised_c,
                plan.control.unit,
                now,
            )
            try:
                await self._async_save()
            except Exception:
                _LOGGER.exception("The heat-now store cannot be written: no run without it")
                self._runs, self._pending = runs, None
                return Refusal.NOT_SAVED
            if self._stopped:
                return None  # stopping meanwhile: nothing raised, the stop clears the record
            self.phase = Phase.RAISING
            self.outcome = None
            self._charge_started = self._raise_confirmed = None
            self._failed_since = None
            _LOGGER.info(
                "Heat now: raising %s from %s to %s (switch-on difference %.1f K, %s)",
                plan.control.entity_id,
                plan.original,
                plan.raised,
                plan.difference.kelvin,
                plan.difference.source.value,
            )
            self._spawn(self._async_run(self._pending), "run")
        return None

    def _spawn(self, coro: Coroutine[Any, Any, None], name: str) -> None:
        self._task = self._coordinator.config_entry.async_create_background_task(
            self._hass, coro, f"{DOMAIN} heat-now {name}"
        )

    def _watched(self) -> list[str]:
        """The entities whose changes a run's waits look at."""
        signals = self._coordinator.config.signals
        found = [
            signals[s]
            for s in (Signal.DHW_ACTIVE, Signal.FLAME, Signal.CH_ACTIVE, Signal.DHW_SETPOINT)
            if s in signals
        ]
        if self._pending is not None:
            found.append(self._pending.entity_id)
        return list(dict.fromkeys(found))

    async def _until(self, check: Callable[[], bool], timeout_s: float) -> bool:
        """Wait until ``check`` holds, looked at whenever a watched entity changes, at most
        ``timeout_s``."""
        if check():
            return True
        done = asyncio.Event()

        @callback
        def changed(_event: Event[EventStateChangedData]) -> None:
            if check():
                done.set()

        unsub = async_track_state_change_event(self._hass, self._watched(), changed)
        try:
            async with asyncio.timeout(timeout_s):
                await done.wait()
        except TimeoutError:
            return check()
        finally:
            unsub()
        return True

    def _confirmed(self) -> tuple[float | None, bool]:
        """The boiler's confirmed setpoint, fresh, and whether it is picked at all."""
        snapshot = self._coordinator.transport.snapshot(dt_util.utcnow().timestamp())
        return self._reading(snapshot, Signal.DHW_SETPOINT), snapshot.is_mapped(Signal.DHW_SETPOINT)

    def _note_raise(self, pending: Pending) -> None:
        """Whether the boiler confirmed the raise, noted once it has."""
        confirmed, _mapped = self._confirmed()
        if law.shows(confirmed, pending.original_c, pending.raised_c) is law.Shown.RAISED:
            self._raise_confirmed = True

    def _charge_seen(self, pending: Pending) -> bool:
        """Whether the charge runs now; notes on the way whether the boiler confirmed the raise."""
        self._note_raise(pending)
        snapshot = self._coordinator.transport.snapshot(dt_util.utcnow().timestamp())
        return self._coordinator.dhw_now(snapshot) is True

    async def _async_run(self, pending: Pending) -> None:
        # From here the raise may reach the boiler, even where its write fails.
        pending.sure = True
        try:
            await async_write(self._hass, pending.entity_id, pending.raised)
        except WriteError as err:
            _LOGGER.warning("Heat now: the raise failed (%s); the setpoint is put back", err)
        else:
            self.phase = Phase.WAITING
            self._raise_confirmed = False
            started = await self._until(lambda: self._charge_seen(pending), law.WAIT_FOR_CHARGE_S)
            self._charge_started = started
            if started:
                self.phase = Phase.STARTED
                await asyncio.sleep(law.PAUSE_S)
                self._note_raise(pending)
            else:
                _LOGGER.info("Heat now: no charge started within %.0f s", law.WAIT_FOR_CHARGE_S)
        await self._async_return(recovered=False)

    # -- the return ---------------------------------------------------------------------------

    async def _async_attempt(self, pending: Pending, *, confirm: bool, timeout_s: float) -> Attempt:
        """One return: write the original where it is still raised (``core.heat_now``), then,
        with ``confirm``, wait for the boiler to confirm it."""
        control = read_control(self._hass, pending.entity_id)
        confirmed, _mapped = self._confirmed()
        step = law.return_step(
            None if control is None else control.value,
            confirmed,
            pending.original_c,
            pending.raised_c,
            sure=pending.sure,
        )
        if step is ReturnStep.DONE:
            return Attempt.DONE
        if step is ReturnStep.LEFT:
            return Attempt.LEFT
        if step is ReturnStep.WAIT:
            _LOGGER.debug("Heat now: %s not known now; tried again", pending.entity_id)
            return Attempt.FAILED
        try:
            await async_write(self._hass, pending.entity_id, pending.value_for(control), timeout_s)
        except WriteError as err:
            _LOGGER.warning("Heat now: putting the setpoint back failed (%s)", err)
            return Attempt.FAILED
        pending.returned_at = dt_util.utcnow().timestamp()
        if not confirm:
            return Attempt.WRITTEN

        def is_back() -> bool:
            seen = read_control(self._hass, pending.entity_id)
            confirmed, mapped = self._confirmed()
            return law.back(
                None if seen is None else seen.value,
                confirmed,
                pending.original_c,
                confirmed_mapped=mapped,
            )

        if await self._until(is_back, law.CONFIRM_WAIT_S):
            return Attempt.DONE
        _LOGGER.warning(
            "Heat now: the boiler has not confirmed %s back at %s within %.0f s",
            pending.entity_id,
            pending.original,
            law.CONFIRM_WAIT_S,
        )
        return Attempt.FAILED

    async def _async_return(self, *, recovered: bool) -> None:
        """One return in the entry's one task — the run's, the start's or a retry's; the stop
        cancels it before its own."""
        pending = self._pending
        if pending is None or self._stopped:
            return
        self.phase = Phase.RETURNING
        attempt = await self._async_attempt(pending, confirm=True, timeout_s=WRITE_TIMEOUT_S)
        await self._async_settle(pending, attempt, recovered=recovered)

    async def _async_settle(self, pending: Pending, attempt: Attempt, *, recovered: bool) -> None:
        now = dt_util.utcnow().timestamp()
        if attempt in (Attempt.DONE, Attempt.LEFT):
            if attempt is Attempt.LEFT:
                _LOGGER.warning(
                    "Heat now: %s was changed since the raise; it is left as it is",
                    pending.entity_id,
                )
            else:
                _LOGGER.info("Heat now: %s is back at %s", pending.entity_id, pending.original)
            self._pending = None
            self._failed_since = None
            self._delete_issue()
            self.phase = Phase.DONE
            self.outcome = Outcome(
                now,
                None if recovered else self._charge_started,
                None if recovered else self._raise_confirmed,
                attempt is Attempt.LEFT,
                recovered,
                pending.original,
                pending.unit,
            )
            try:
                await self._async_save()
            except Exception:  # the next start finds the record and sees the value back
                _LOGGER.exception("The heat-now store cannot be written after the return")
            return
        if self._failed_since is None:
            self._failed_since = now
        if now - self._failed_since >= law.ISSUE_AFTER_S:
            self._raise_issue(pending)
        self.phase = Phase.RETRYING
        self._schedule_retry(recovered)

    def _schedule_retry(self, recovered: bool) -> None:
        """The next return a minute from now; the stop cancels it."""
        if self._stopped:
            return

        @callback
        def retry(_now: datetime) -> None:
            self._retry_unsub = None
            self._spawn(self._async_return(recovered=recovered), "retry")

        self._retry_unsub = async_call_later(self._hass, law.RETRY_S, retry)

    async def _async_save(self) -> None:
        await self._store.async_save(
            {
                "runs": list(law.recent_runs(self._runs, dt_util.utcnow().timestamp())),
                "pending": None if self._pending is None else self._pending.stored(),
            }
        )

    def _issue_id(self) -> str:
        return f"{ISSUE}_{self._entry_id}"

    def _raise_issue(self, pending: Pending) -> None:
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            self._issue_id(),
            is_fixable=False,
            is_persistent=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE,
            translation_placeholders=_placeholders(self._hass, pending),
        )

    def _delete_issue(self) -> None:
        ir.async_delete_issue(self._hass, DOMAIN, self._issue_id())

    # -- the stop -----------------------------------------------------------------------------

    async def _async_at_stop(self) -> None:
        # Home Assistant is going through its list of shutdown jobs: removing this one from it
        # now would make it skip the next job, so it stays.
        self._stop_unsub = None
        await self.async_stop(timeout_s=STOP_WRITE_TIMEOUT_S)

    async def async_stop(self, *, timeout_s: float = WRITE_TIMEOUT_S) -> None:
        """The entry unloads, or Home Assistant stops: the run stops and its setpoint goes back
        at once — one write, its confirmation left to the next start, which finds the record
        and checks. Never raises."""
        if self._stopped:
            return
        self._stopped = True
        if self._retry_unsub is not None:
            self._retry_unsub()
            self._retry_unsub = None
        try:
            # After a start asked meanwhile has stored its record: it spawns nothing now.
            async with self._lock:
                task = self._task
                if task is not None and not task.done():
                    task.cancel()
                    await asyncio.wait([task])
                await self._async_return_at_stop(timeout_s)
        except Exception:
            _LOGGER.exception("Heat now: the setpoint could not be put back at the stop")
        if self._stop_unsub is not None:  # not from the shutdown job itself, which keeps it
            self._stop_unsub()
            self._stop_unsub = None

    async def _async_return_at_stop(self, timeout_s: float) -> None:
        pending = self._pending
        if pending is None:
            return
        now = dt_util.utcnow().timestamp()
        if pending.returned_at is not None and now - pending.returned_at < law.CONFIRM_WAIT_S:
            return  # written moments ago, awaiting the boiler: the next start checks it
        attempt = await self._async_attempt(pending, confirm=False, timeout_s=timeout_s)
        if attempt in (Attempt.DONE, Attempt.LEFT):
            self._pending = None
            self._delete_issue()
            await self._async_save()
        elif attempt is Attempt.FAILED:
            # Nothing tries again in this run of Home Assistant: the issue says so at once, and
            # the next start puts it back.
            self._raise_issue(pending)


def _placeholders(hass: HomeAssistant, pending: Pending) -> dict[str, str]:
    state: State | None = hass.states.get(pending.entity_id)
    name = state.name if state is not None else pending.entity_id
    unit = f" {pending.unit}" if pending.unit else ""
    return {"entity": name, "value": f"{pending.original:g}{unit}"}


async def async_return_at_removal(hass: HomeAssistant, entry_id: str) -> None:
    """The entry is removed (its unload has tried already): a setpoint still raised is put back
    once more; where that fails, a repair issue that outlives the entry says which value to set
    by hand. Then the store goes."""
    store = heat_now_store(hass, entry_id)
    try:
        data = await store.async_load()
    except Exception:
        _LOGGER.exception("The heat-now store cannot be read at the removal")
        data = None
    _runs, pending = read_stored(data)
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE}_{entry_id}")
    if pending is not None:
        control = read_control(hass, pending.entity_id)
        step = law.return_step(
            None if control is None else control.value,
            None,
            pending.original_c,
            pending.raised_c,
            sure=False,
        )
        failed = step is ReturnStep.WAIT
        if step is ReturnStep.WRITE:
            try:
                await async_write(hass, pending.entity_id, pending.value_for(control))
            except WriteError as err:
                _LOGGER.warning(
                    "Heat now: putting the setpoint back failed at the removal: %s", err
                )
                failed = True
        if failed:
            ir.async_create_issue(
                hass,
                DOMAIN,
                f"{REMOVAL_ISSUE}_{entry_id}",
                is_fixable=False,
                is_persistent=True,
                severity=ir.IssueSeverity.WARNING,
                translation_key=REMOVAL_ISSUE,
                translation_placeholders=_placeholders(hass, pending),
            )
    await store.async_remove()
