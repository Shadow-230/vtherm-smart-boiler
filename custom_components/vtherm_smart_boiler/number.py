"""The hot-water setpoint (I14.18): a number entity, created only where the user switched it on
in the options ("Hot water"), the boiler heats hot water and the connection can write it.

A ``number`` rather than a ``water_heater``: the plugin sets one value and nothing else — no
operation mode, no on/off (the hot-water enable is never sent), no tank temperature — and a
number is shown with its bounds and set by any automation with ``number.set_value``.

It writes only when it is set — by a person or an automation — and never at a start: its value
after a restart is the boiler's read-back where there is one, else the one last written, as
stored. At most ``WRITES_PER_DAY`` writes in 24 hours, counted through restarts; one over that is
refused with a message. Its bounds are the boiler's own (ID 48) where their sensors are picked,
a writable entity's own minimum and maximum, else ``FALLBACK_BOUNDS``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import SmartBoilerConfigEntry, SmartBoilerCoordinator
from .core.hot_water import (
    WRITES_PER_DAY,
    confirmed,
    recent_writes,
    setpoint_bounds,
    writes_left,
)
from .entity import SmartBoilerEntity
from .hot_water import (
    HotWaterTarget,
    async_write,
    boiler_bounds,
    device_bounds,
    hot_water_target,
    shown_setpoint,
)
from .transport.writers import WriteError
from .units import parse_number

PARALLEL_UPDATES = 1  # one write at a time

KEY = "hot_water_setpoint"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmartBoilerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    target = hot_water_target(coordinator.config, entry.options)
    entities: list[NumberEntity] = [] if target is None else [HotWaterSetpoint(coordinator, target)]
    coordinator.expect_entities("number", entities)
    async_add_entities(entities)


@dataclass
class _Stored(ExtraStoredData):
    """What a restart keeps: the value last written, and the writes that count for the limit."""

    written: float | None
    writes: list[float]

    def as_dict(self) -> dict[str, Any]:
        return {"written": self.written, "writes": list(self.writes)}

    @classmethod
    def from_dict(cls, data: object) -> _Stored:
        """Stored data as read; anything this version cannot read is nothing stored — the
        writes then count from now, which allows no more than the limit from here."""
        if not isinstance(data, dict):
            return cls(None, [])
        writes = data.get("writes")
        times = (
            [t for t in writes if parse_number(t) is not None] if isinstance(writes, list) else []
        )
        return cls(parse_number(data.get("written")), [float(t) for t in times])


class HotWaterSetpoint(SmartBoilerEntity, NumberEntity, RestoreEntity):
    """The boiler's hot-water setpoint, written only when set (I14.18)."""

    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_mode = NumberMode.BOX
    _attr_native_step = 0.5
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: SmartBoilerCoordinator, target: HotWaterTarget) -> None:
        super().__init__(coordinator, KEY)
        self.target = target
        self._written: float | None = None
        self._written_at: float | None = None  # in this run only: the read-back's wait
        self._writes: list[float] = []

    @property
    def available(self) -> bool:
        """Its writes do not depend on the monitor's refresh; a failed one says so itself."""
        return True

    def _bounds(self) -> tuple[float, float]:
        return setpoint_bounds(
            boiler_bounds(self.hass, self.target), device_bounds(self.hass, self.target)
        )

    @property
    def native_min_value(self) -> float:
        return self._bounds()[0]

    @property
    def native_max_value(self) -> float:
        return self._bounds()[1]

    @property
    def native_value(self) -> float | None:
        """The boiler's side as read back, else the value last written."""
        shown = shown_setpoint(self.hass, self.target)
        return self._written if shown is None else shown

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        now = dt_util.utcnow().timestamp()
        shown = shown_setpoint(self.hass, self.target)
        return {
            "confirmed": confirmed(shown, self._written, self._written_at, now),
            "writes_left": writes_left(self._writes, now),
        }

    @property
    def extra_restore_state_data(self) -> _Stored:
        return _Stored(self._written, self._writes)

    async def async_added_to_hass(self) -> None:
        """What a restart kept comes back; nothing is written (I14.18)."""
        await super().async_added_to_hass()
        stored = await self.async_get_last_extra_data()
        if stored is not None:
            kept = _Stored.from_dict(stored.as_dict())
            self._written = kept.written
            self._writes = kept.writes
        if self.target.watched:
            self.async_on_remove(
                async_track_state_change_event(self.hass, self.target.watched, self._on_change)
            )

    @callback
    def _on_change(self, _event: Event[EventStateChangedData]) -> None:
        self.async_write_ha_state()

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """The user renamed the entity's ID: Home Assistant 2026.11 onward changes it in place.
        Nothing here is kept under its own ID — it watches the boiler's entities, and what a
        restart keeps goes with the entity — so nothing moves."""
        changed = getattr(super(), "async_entity_id_changed", None)
        if changed is not None:
            changed(old_entity_id)

    async def async_set_native_value(self, value: float) -> None:
        """One write, set by a person or an automation: refused over the limit or outside the
        bounds; counted before it goes, as it may reach the boiler even where it fails."""
        now = dt_util.utcnow().timestamp()
        if writes_left(self._writes, now) == 0:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="hot_water_rate_limited",
                translation_placeholders={"limit": str(WRITES_PER_DAY)},
            )
        low, high = self._bounds()
        if not low <= value <= high:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="hot_water_outside_bounds",
                translation_placeholders={"low": f"{low:g}", "high": f"{high:g}"},
            )
        self._writes = [*recent_writes(self._writes, now), now]
        try:
            await async_write(self.hass, self.target, value)
        except WriteError as err:
            self.async_write_ha_state()
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="hot_water_write_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        self._written = value
        self._written_at = now
        self.async_write_ha_state()
