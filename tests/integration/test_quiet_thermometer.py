"""I19.5, I20.7: a room whose last measurement in VT is older than its thermostat's safety delay
(``core.quiet_thermometer``) is named where the plugin judges it — the long burn's why
(``test_long_run.py``) —, never in a repair issue of its own; the room still counts everywhere
(the owner's choices of 2026-12-06)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import FakeBoiler, FakeZones

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

MINUTE = 60.0


async def set_up(hass: HomeAssistant) -> Any:
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": boiler.mapping()}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def look(hass: HomeAssistant, entry: Any, freezer: Any, seconds: float) -> None:
    """Time passes, and the coordinator takes one look."""
    freezer.tick(timedelta(seconds=seconds))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


def issue(hass: HomeAssistant, entry: Any, room: str) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"thermometer_quiet_{entry.entry_id}_{room}")


async def test_a_quiet_thermometer_raises_no_issue_and_still_counts(
    hass: HomeAssistant, zones: FakeZones, freezer
) -> None:
    """Long past the thermostat's delay, no repair issue: the room is named only where the
    plugin judges it; it still counts."""
    living = zones.add("living", current_temperature=19.0, temperature=21.0, hvac_action="heating")
    zones.configure("living", safety_delay_min=30)
    entry = await set_up(hass)
    await look(hass, entry, freezer, MINUTE)
    zones.thermostats["living"].measured = dt_util.utcnow()
    await look(hass, entry, freezer, 3 * 3600.0)
    assert issue(hass, entry, living) is None
    assert not entry.runtime_data.link.zone(living).room_sensor_lost


async def test_an_open_issue_an_earlier_version_left_goes_at_the_start(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """The issue an earlier version left open goes as the entry starts — each of its rooms; an
    issue of another entry, or another of this entry's issues, stays."""
    living = zones.add("living", hvac_action="idle")
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": boiler.mapping()}
    )
    entry.add_to_hass(hass)
    left = (
        f"thermometer_quiet_{entry.entry_id}_{living}",
        f"thermometer_quiet_{entry.entry_id}_climate.gone",
    )
    kept = (f"thermometer_quiet_other_{living}", f"boiler_power_limit_{entry.entry_id}")
    for issue_id in (*left, *kept):
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=issue_id.split(f"_{entry.entry_id}")[0],
        )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = ir.async_get(hass)
    assert [i for i in left if registry.async_get_issue(DOMAIN, i) is not None] == []
    assert [i for i in kept if registry.async_get_issue(DOMAIN, i) is not None] == list(kept)
