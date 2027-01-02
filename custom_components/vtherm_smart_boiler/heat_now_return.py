"""What the removed built-in "heat now" still owes, on the Home Assistant side (I22.4, the owner's
decisions of 2026-12-08).

The built-in run (I14.21) kept, in its own store, the hot-water setpoint to put back before each
raise. The first start of the new version finishes what that store still owes before the store
goes (``core.heat_now_return`` holds the rules): where the user's entity still shows the raised
value, the stored value is written back once — through Home Assistant's own action for the
entity's domain — and checked against the boiler's confirmed setpoint; if that fails, or no write
is left, a repair issue names the value to set by hand, and goes once the value is seen back. An
entity away at the start is looked at again when it comes back, the issue raised after 5 minutes.
The store goes once nothing is owed — or at once where it owes nothing or cannot be read (a
damaged store, or one of a newer version: nothing can be put back from it, and nothing is
written). Nothing else of the boiler is touched.

The issues an earlier version raised — ``heat_now_not_returned``, and the one it left behind
after a removal — are replaced by this version's, which say the same.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from homeassistant.core import (
    CALLBACK_TYPE,
    Context,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, HEAT_NOW_STORE_VERSION, heat_now_store_key
from .core import heat_now_return as law
from .core.heat_now_return import Owed, Step
from .core.signals import Signal
from .failed_reads import count_failed
from .transport.entities import unitless
from .transport.writers import WRITE_TIMEOUT_S, WriteError
from .units import celsius_to, parse_number, temperature_to_celsius

if TYPE_CHECKING:
    from datetime import datetime

    from .coordinator import SmartBoilerCoordinator

_LOGGER = logging.getLogger(__name__)

# I24.2, live state: a setpoint still owed now; the removal's outlives the entry.
ISSUE = "heat_now_return_owed"
REMOVAL_ISSUE = "heat_now_return_owed_after_removal"
# An earlier version's issues, replaced by this version's.
OLD_ISSUE = "heat_now_not_returned"
OLD_REMOVAL_ISSUE = "heat_now_not_returned_after_removal"
NUMBER_DOMAINS = frozenset({"number", "input_number"})
TARGET_DOMAINS = frozenset({"water_heater", "climate"})
TARGET_TEMPERATURE = 1  # WaterHeaterEntityFeature and ClimateEntityFeature.TARGET_TEMPERATURE


def old_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, HEAT_NOW_STORE_VERSION, heat_now_store_key(entry_id), atomic_writes=True)


@dataclass(frozen=True, slots=True)
class Control:
    """The user's hot-water setpoint entity now: its value in its own unit (``unit``, ``None``
    where not known)."""

    entity_id: str
    unit: str | None
    raw: float | None

    @property
    def value(self) -> float | None:
        """Its value in °C; ``None`` where its value or unit is not known."""
        return None if self.raw is None else temperature_to_celsius(self.raw, self.unit, None)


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
        return Control(entity_id, unit, parse_number(state.state))
    if state.domain in TARGET_DOMAINS:
        features = parse_number(attributes.get("supported_features")) or 0
        if not int(features) & TARGET_TEMPERATURE:
            return None
        return Control(
            entity_id,
            hass.config.units.temperature_unit,
            parse_number(attributes.get("temperature")),
        )
    return None


def value_for(owed: Owed, control: Control) -> float:
    """The original in the entity's unit now — the stored value, converted where the entity's
    unit changed since."""
    if control.unit == owed.unit:
        return owed.original
    converted = celsius_to(owed.original_c, control.unit, None)
    return owed.original if converted is None else round(converted, 6)


async def async_write(hass: HomeAssistant, control: Control, value: float) -> None:
    """One write through Home Assistant's own action for the entity's domain, ``value`` in the
    entity's own unit; raises ``WriteError`` for any failure."""
    domain = control.entity_id.split(".", 1)[0]
    if domain in NUMBER_DOMAINS:
        service, data = "set_value", {"entity_id": control.entity_id, "value": value}
    else:
        service, data = "set_temperature", {"entity_id": control.entity_id, "temperature": value}
    try:
        async with asyncio.timeout(WRITE_TIMEOUT_S):
            await hass.services.async_call(domain, service, data, blocking=True, context=Context())
    except asyncio.CancelledError:
        task = asyncio.current_task()
        if task is not None and task.cancelling():
            raise  # a stop: not a failed write
        raise WriteError(f"{domain}.{service}: cancelled inside the service") from None
    except Exception as err:  # every failure is a failed write, said to the user
        raise WriteError(f"{domain}.{service}: {err!r}") from err


def placeholders(hass: HomeAssistant, owed: Owed) -> dict[str, str]:
    """What the repair issue names: the entity, and the value to set in its unit then."""
    state = hass.states.get(owed.entity_id)
    name = state.name if state is not None else owed.entity_id
    unit = f" {owed.unit}" if owed.unit else ""
    return {"entity": name, "value": f"{owed.original:g}{unit}"}


async def _async_read(
    hass: HomeAssistant, store: Store[dict[str, Any]]
) -> tuple[Owed | None, bool, bool]:
    """The return the old store owes, whether it could be read, and whether it is there."""
    try:
        data = await store.async_load()
    except Exception:  # damaged, or of a newer version: nothing can be put back from it
        count_failed(hass, "heat_now_return")
        _LOGGER.warning(
            "The old heat-now store cannot be read; nothing is written from it", exc_info=True
        )
        return None, False, True
    if data is None:
        return None, True, False
    owed, readable = law.read_owed(data)
    if not readable:
        _LOGGER.warning(
            "The old heat-now store cannot be read; nothing is written from it: %r", data
        )
    return owed, readable, True


class HeatNowReturn:
    """What the removed built-in "heat now" of one entry still owes, finished at its first
    start."""

    def __init__(self, hass: HomeAssistant, coordinator: SmartBoilerCoordinator) -> None:
        self._hass = hass
        self._coordinator = coordinator
        self._entry_id = coordinator.config_entry.entry_id
        self._store = old_store(hass, self._entry_id)
        self.owed: Owed | None = None
        self._there = False
        self._unsubs: list[CALLBACK_TYPE] = []
        self._issue_unsub: CALLBACK_TYPE | None = None
        self._task: asyncio.Task[None] | None = None
        self._looking = False
        self._again = False
        self._stopped = False

    async def async_load(self) -> None:
        self.owed, _readable, self._there = await _async_read(self._hass, self._store)

    @callback
    def async_start(self) -> None:
        """An earlier version's issue goes; what the store owes is looked at, or a store that
        owes nothing goes."""
        ir.async_delete_issue(self._hass, DOMAIN, f"{OLD_ISSUE}_{self._entry_id}")
        if self.owed is not None:
            owed = self.owed
            _LOGGER.info(
                "The built-in heat now is gone: putting %s back to %s where it is still raised",
                owed.entity_id,
                owed.original,
            )
            self._watch(owed)
            self._spawn()
        elif self._there:
            self._spawn_finish()

    def _spawn(self) -> None:
        """One look at a time; a change meanwhile looks again once it ends."""
        if self._stopped:
            return
        if self._looking:
            self._again = True
            return
        self._looking = True
        self._task = self._coordinator.config_entry.async_create_background_task(
            self._hass, self._async_looks(), f"{DOMAIN} heat-now return"
        )

    def _spawn_finish(self) -> None:
        self._task = self._coordinator.config_entry.async_create_background_task(
            self._hass, self._async_finish(), f"{DOMAIN} heat-now store"
        )

    async def _async_looks(self) -> None:
        try:
            while True:
                self._again = False
                await self._async_look()
                if not self._again or self._stopped or self.owed is None:
                    return
        finally:
            self._looking = False

    def _confirmed(self) -> tuple[float | None, bool]:
        """The boiler's confirmed hot-water setpoint, fresh, and whether it is picked at all."""
        coordinator = self._coordinator
        snapshot = coordinator.transport.snapshot(dt_util.utcnow().timestamp())
        if not snapshot.is_mapped(Signal.DHW_SETPOINT):
            return None, False
        return snapshot.number(Signal.DHW_SETPOINT, coordinator.max_age(Signal.DHW_SETPOINT)), True

    async def _async_look(self) -> None:
        owed = self.owed
        if owed is None or self._stopped:
            return
        control = read_control(self._hass, owed.entity_id)
        confirmed, mapped = self._confirmed()
        found = law.step(None if control is None else control.value, confirmed, owed)
        if found is Step.DONE or found is Step.LEFT:
            if found is Step.LEFT:
                _LOGGER.warning(
                    "%s was set otherwise since the old heat now raised it; it is left as set",
                    owed.entity_id,
                )
            else:
                _LOGGER.info("%s is back at %s", owed.entity_id, owed.original)
            await self._async_finish()
            return
        if found is Step.WAIT:
            if self._issue_unsub is None:
                self._issue_unsub = async_call_later(
                    self._hass, law.ISSUE_AFTER_S, self._raise_issue_later
                )
            return
        if found is Step.NAME:
            self._raise_issue(owed)
            return
        # Only the named step writes to the boiler, and only to an entity that is there.
        # Anything else writes nothing and changes nothing: the watch looks again later.
        if found is not Step.WRITE or control is None:
            _LOGGER.warning(
                "%s: unexpected step %r for the old heat now; nothing is written",
                owed.entity_id,
                found,
            )
            return
        # Counted first: nothing is written twice, whatever happens next.
        owed = replace(owed, written=True)
        self.owed = owed
        await self._async_save(owed)
        value = value_for(owed, control)
        _LOGGER.info("Putting %s back to %s, once", owed.entity_id, value)
        try:
            await async_write(self._hass, control, value)
        except WriteError as err:
            _LOGGER.warning("Putting the hot-water setpoint back failed: %s", err)
            self._raise_issue(owed)
            return
        if await self._until_back(owed, mapped):
            await self._async_finish()
            return
        _LOGGER.warning(
            "The boiler has not confirmed %s back at %s within %.0f s",
            owed.entity_id,
            owed.original,
            law.CONFIRM_WAIT_S,
        )
        self._raise_issue(owed)

    async def _until_back(self, owed: Owed, mapped: bool) -> bool:
        """Wait, at most ``CONFIRM_WAIT_S``, for the boiler to confirm the value back."""

        def is_back() -> bool:
            seen = read_control(self._hass, owed.entity_id)
            confirmed, picked = self._confirmed()
            return law.back(
                None if seen is None else seen.value,
                confirmed,
                owed.original_c,
                confirmed_mapped=picked,
            )

        if is_back():
            return True
        done = asyncio.Event()

        @callback
        def changed(_event: Event[EventStateChangedData]) -> None:
            if is_back():
                done.set()

        unsub = async_track_state_change_event(self._hass, self._watched(owed), changed)
        try:
            async with asyncio.timeout(law.CONFIRM_WAIT_S):
                await done.wait()
        except TimeoutError:
            return is_back()
        finally:
            unsub()
        return True

    def _watched(self, owed: Owed) -> list[str]:
        """The user's entity and the boiler's confirmed setpoint."""
        found = [owed.entity_id]
        confirmed = self._coordinator.config.signals.get(Signal.DHW_SETPOINT)
        if confirmed is not None:
            found.append(confirmed)
        return list(dict.fromkeys(found))

    def _watch(self, owed: Owed) -> None:
        """Look again whenever the user's entity or the boiler's confirmed setpoint changes: an
        entity coming back, a value seen back."""

        @callback
        def changed(_event: Event[EventStateChangedData]) -> None:
            if self.owed is not None and not self._stopped:
                self._spawn()

        self._unsubs.append(
            async_track_state_change_event(self._hass, self._watched(owed), changed)
        )

    @callback
    def _raise_issue_later(self, _now: datetime) -> None:
        self._issue_unsub = None
        if self.owed is not None and not self._stopped:
            self._raise_issue(self.owed)

    def _raise_issue(self, owed: Owed) -> None:
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            f"{ISSUE}_{self._entry_id}",
            is_fixable=False,
            is_persistent=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE,
            translation_placeholders=placeholders(self._hass, owed),
        )

    async def _async_save(self, owed: Owed) -> None:
        try:
            await self._store.async_save({"pending": law.owed_to_stored(owed)})
        except Exception:  # written once all the same: the count is kept in memory
            count_failed(self._hass, "heat_now_return")
            _LOGGER.exception("The old heat-now store cannot be written before its one write")

    async def _async_finish(self) -> None:
        """Nothing is owed any more: the issue and the store go."""
        self.owed = None
        self._unwatch()
        ir.async_delete_issue(self._hass, DOMAIN, f"{ISSUE}_{self._entry_id}")
        try:
            await self._store.async_remove()
        except Exception:
            count_failed(self._hass, "heat_now_return")
            _LOGGER.exception("The old heat-now store cannot be removed")

    def _unwatch(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs = []
        if self._issue_unsub is not None:
            self._issue_unsub()
            self._issue_unsub = None

    async def async_stop(self) -> None:
        """The entry unloads: nothing more is looked at or written; what is still owed stays in
        the store for the next start. Never raises."""
        self._stopped = True
        self._unwatch()
        task = self._task
        if task is not None and not task.done():
            task.cancel()
            try:
                await asyncio.wait([task])
            except Exception:
                count_failed(self._hass, "heat_now_return")
                _LOGGER.exception("The old heat-now return could not be stopped")


@callback
def carry_over_issues(hass: HomeAssistant) -> None:
    """An earlier version's issue left behind after a removal names a value to set by hand: it is
    raised again as this version's, with the same names, so its text stays."""
    registry = ir.async_get(hass)
    prefix = f"{OLD_REMOVAL_ISSUE}_"
    for domain, issue_id in list(registry.issues):
        if domain != DOMAIN or not issue_id.startswith(prefix):
            continue
        old = registry.issues[(domain, issue_id)]
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"{REMOVAL_ISSUE}_{issue_id.removeprefix(prefix)}",
            is_fixable=False,
            is_persistent=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=REMOVAL_ISSUE,
            translation_placeholders=dict(old.translation_placeholders or {}),
        )
        ir.async_delete_issue(hass, DOMAIN, issue_id)


async def async_return_at_removal(hass: HomeAssistant, entry_id: str) -> None:
    """The entry is removed: a setpoint the old run still leaves raised is put back once where a
    write is left; otherwise, or where that fails, an issue that outlives the entry names the
    value to set by hand. Then the old store goes."""
    store = old_store(hass, entry_id)
    owed, _readable, there = await _async_read(hass, store)
    ir.async_delete_issue(hass, DOMAIN, f"{ISSUE}_{entry_id}")
    ir.async_delete_issue(hass, DOMAIN, f"{OLD_ISSUE}_{entry_id}")
    if owed is not None:
        control = read_control(hass, owed.entity_id)
        # The boiler's confirmation is not followed any more: the entity tells.
        found = law.step(None if control is None else control.value, None, owed)
        if found is Step.DONE or found is Step.LEFT:
            failed = False
        elif found is Step.WAIT or found is Step.NAME:
            failed = True
        elif found is Step.WRITE and control is not None:
            failed = False
            try:
                await async_write(hass, control, value_for(owed, control))
            except WriteError as err:
                _LOGGER.warning(
                    "Putting the hot-water setpoint back failed at the removal: %s", err
                )
                failed = True
        else:
            # At a removal nothing looks again later: what cannot be judged is told to the user.
            _LOGGER.warning(
                "%s: unexpected step %r for the old heat now at the removal; nothing is "
                "written, the value is named in a repair",
                owed.entity_id,
                found,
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
                translation_placeholders=placeholders(hass, owed),
            )
    if there:
        await store.async_remove()
