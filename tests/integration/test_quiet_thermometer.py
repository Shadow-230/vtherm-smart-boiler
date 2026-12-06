"""I19.5: a warning per room whose last measurement in VT is older than its thermostat's safety
delay (``core.quiet_thermometer``); the room still counts everywhere (the owner's choice of
2026-12-06)."""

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


async def test_a_quiet_thermometer_is_warned_just_past_its_delay_until_measured_again(
    hass: HomeAssistant, zones: FakeZones, freezer
) -> None:
    """At the thermostat's delay, no warning; a second past it, a warning names the room and
    the delay; the room still counts; a new measurement clears it; gone with the entry."""
    living = zones.add("living", current_temperature=19.0, temperature=21.0, hvac_action="heating")
    zones.configure("living", safety_delay_min=30)
    entry = await set_up(hass)
    await look(hass, entry, freezer, MINUTE)
    zones.thermostats["living"].measured = dt_util.utcnow()
    await look(hass, entry, freezer, 30 * MINUTE)
    assert issue(hass, entry, living) is None
    await look(hass, entry, freezer, 1.0)
    found = issue(hass, entry, living)
    assert found is not None
    assert found.severity is ir.IssueSeverity.WARNING
    assert not found.is_fixable
    assert found.translation_placeholders == {"room": "fake living", "minutes": "30"}
    assert not entry.runtime_data.link.zone(living).room_sensor_lost  # a warning only
    zones.thermostats["living"].measured = None  # VT measures it again
    await look(hass, entry, freezer, MINUTE)
    assert issue(hass, entry, living) is None
    zones.thermostats["living"].measured = dt_util.utcnow()
    await look(hass, entry, freezer, 31 * MINUTE)
    assert issue(hass, entry, living) is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert issue(hass, entry, living) is None


@pytest.mark.parametrize(
    "delay", [None, "abc", -1, float("nan")], ids=["missing", "text", "neg", "nan"]
)
async def test_a_delay_not_known_warns_after_vts_default(
    hass: HomeAssistant, zones: FakeZones, freezer, delay: object
) -> None:
    """Wrong and missing: a delay VT does not give, or not a number of minutes from 0, is VT's
    default of 60 minutes — never no warning at all."""
    living = zones.add("living", hvac_action="idle")
    zones.configure("living", safety_delay_min=delay)
    entry = await set_up(hass)
    zones.thermostats["living"].measured = dt_util.utcnow()
    await look(hass, entry, freezer, 60 * MINUTE)
    assert issue(hass, entry, living) is None
    await look(hass, entry, freezer, MINUTE)
    found = issue(hass, entry, living)
    assert found is not None
    assert found.translation_placeholders == {"room": "fake living", "minutes": "60"}


async def test_each_room_by_its_own_delay_and_a_room_gone_takes_its_warning(
    hass: HomeAssistant, zones: FakeZones, freezer
) -> None:
    """Mixed up: two rooms, each judged by its own thermostat's delay — one quiet, one measured
    all the time; the quiet room no longer VT's room (its central boiler no longer counts it):
    its warning goes."""
    living = zones.add("living", hvac_action="idle")
    bedroom = zones.add("bedroom", hvac_action="idle")
    zones.configure("living", safety_delay_min=10)
    zones.configure("bedroom", safety_delay_min=10)
    entry = await set_up(hass)
    zones.thermostats["living"].measured = dt_util.utcnow()
    await look(hass, entry, freezer, 11 * MINUTE)
    assert issue(hass, entry, living) is not None
    assert issue(hass, entry, bedroom) is None
    zones.configure("living", used_by_controls_central_boiler=False)
    await look(hass, entry, freezer, MINUTE)
    assert issue(hass, entry, living) is None


async def test_a_measurement_stamped_far_ahead_is_warned(
    hass: HomeAssistant, zones: FakeZones, freezer
) -> None:
    """Mixed up: the clock set back after VT measured — a measurement further ahead than the
    delay cannot be checked, and is warned."""
    living = zones.add("living", hvac_action="idle")
    zones.configure("living", safety_delay_min=10)
    entry = await set_up(hass)
    zones.thermostats["living"].measured = dt_util.utcnow() + timedelta(hours=1)
    await look(hass, entry, freezer, MINUTE)
    assert issue(hass, entry, living) is not None
