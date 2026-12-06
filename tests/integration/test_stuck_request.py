"""I19.5: a circuit's request entity read on for over 24 h without a break gives a warning naming
the circuit and its entity, until it reads off; control is not changed (``core.stuck_request``)."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.stuck_request import STUCK_REQUEST_S

from .harness import FakeBoiler

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ISSUE = "circuit_request_stuck"
MINUTE = 60.0
FLOOR = "binary_sensor.floor_asks"
COIL = "input_boolean.coil_asks"
# As the warning shows them: each circuit's name, then its entity's — Home Assistant's from the
# entity ID where it has no friendly name — and the entity ID.
FLOOR_SHOWN = f"Floor: floor asks ({FLOOR})"
COIL_SHOWN = f"Coil: coil asks ({COIL})"


def circuit(circuit_id: str, name: str, request: str) -> dict[str, Any]:
    return {"id": circuit_id, "name": name, "control": "separate", "request_entity": request}


async def set_up(hass: HomeAssistant, *circuits: dict[str, Any]) -> Any:
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={
            "signals": boiler.mapping(),
            "circuits": [
                {"id": "main", "name": "Radiators", "control": "unmixed_shared"},
                *circuits,
            ],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def look(hass: HomeAssistant, entry: Any, freezer: Any, seconds: float) -> None:
    """Time passes, and the coordinator takes one look."""
    freezer.tick(seconds)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


def issue(hass: HomeAssistant, entry: Any) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{ISSUE}_{entry.entry_id}")


def named(hass: HomeAssistant, entry: Any) -> str:
    found = issue(hass, entry)
    assert found is not None
    assert found.translation_placeholders is not None
    return found.translation_placeholders["circuits"]


async def test_a_request_on_for_over_a_day_is_named_until_it_goes_off(
    hass: HomeAssistant, freezer
) -> None:
    """On for 23 h 59: nothing; past 24 h a warning names the circuit and its entity; off once,
    it goes, and the next run counts from its new "on"; gone with the entry."""
    hass.states.async_set(FLOOR, "on", {"friendly_name": "Floor asks"})
    entry = await set_up(hass, circuit("floor", "Floor", FLOOR))
    await look(hass, entry, freezer, STUCK_REQUEST_S - MINUTE)
    assert issue(hass, entry) is None
    await look(hass, entry, freezer, 2 * MINUTE)
    found = issue(hass, entry)
    assert found is not None
    assert found.severity is ir.IssueSeverity.WARNING
    assert not found.is_fixable
    assert found.translation_placeholders == {
        "circuits": f"Floor: Floor asks ({FLOOR})",
        "hours": "24",
    }
    hass.states.async_set(FLOOR, "off")
    await look(hass, entry, freezer, MINUTE)
    assert issue(hass, entry) is None
    hass.states.async_set(FLOOR, "on")
    await look(hass, entry, freezer, STUCK_REQUEST_S - MINUTE)
    assert issue(hass, entry) is None  # a new run
    await look(hass, entry, freezer, 2 * MINUTE)
    assert issue(hass, entry) is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert issue(hass, entry) is None


@pytest.mark.parametrize("gap", ["unavailable", "unknown", "abc"])
async def test_a_stretch_unreadable_is_no_break_and_keeps_the_warning(
    hass: HomeAssistant, freezer, gap: str
) -> None:
    """Missing and wrong: a request that drops out now and then is still caught; unreadable
    now, no warning rises — it asks nothing then (I8) —, and one raised stays until it reads
    off."""
    hass.states.async_set(FLOOR, "on")
    entry = await set_up(hass, circuit("floor", "Floor", FLOOR))
    await look(hass, entry, freezer, 10 * 3600)
    hass.states.async_set(FLOOR, gap)
    await look(hass, entry, freezer, 15 * 3600)
    assert issue(hass, entry) is None  # past a day, but unreadable now
    hass.states.async_set(FLOOR, "on")
    await look(hass, entry, freezer, MINUTE)
    assert named(hass, entry) == FLOOR_SHOWN  # the gap was no break
    hass.states.async_set(FLOOR, gap)
    await look(hass, entry, freezer, MINUTE)
    assert issue(hass, entry) is not None  # kept while unreadable
    hass.states.async_remove(FLOOR)
    await look(hass, entry, freezer, MINUTE)
    assert issue(hass, entry) is not None  # gone: kept too
    hass.states.async_set(FLOOR, "off")
    await look(hass, entry, freezer, MINUTE)
    assert issue(hass, entry) is None


async def test_a_request_entity_that_never_existed_gives_no_warning(
    hass: HomeAssistant, freezer
) -> None:
    """Missing: an entity that does not exist asks nothing, and nothing is warned."""
    entry = await set_up(hass, circuit("floor", "Floor", FLOOR))
    await look(hass, entry, freezer, 2 * STUCK_REQUEST_S)
    assert issue(hass, entry) is None


async def test_each_circuit_is_judged_by_its_own_entity(hass: HomeAssistant, freezer) -> None:
    """Mixed up: two circuits — one stuck, one that goes off now and then — the warning names
    only the stuck one; both stuck, both; the first off, the other alone."""
    hass.states.async_set(FLOOR, "on")
    hass.states.async_set(COIL, "on")
    entry = await set_up(hass, circuit("floor", "Floor", FLOOR), circuit("coil", "Coil", COIL))
    await look(hass, entry, freezer, 12 * 3600)
    hass.states.async_set(COIL, "off")
    await look(hass, entry, freezer, MINUTE)
    hass.states.async_set(COIL, "on")
    await look(hass, entry, freezer, 12 * 3600)
    assert named(hass, entry) == FLOOR_SHOWN
    await look(hass, entry, freezer, 12 * 3600)
    assert named(hass, entry) == FLOOR_SHOWN  # the coil on for exactly a day: not longer
    await look(hass, entry, freezer, MINUTE)
    assert named(hass, entry) == f"{FLOOR_SHOWN}; {COIL_SHOWN}"
    hass.states.async_set(FLOOR, "off")
    await look(hass, entry, freezer, MINUTE)
    assert named(hass, entry) == COIL_SHOWN
    hass.states.async_set(COIL, "off")
    await look(hass, entry, freezer, MINUTE)
    assert issue(hass, entry) is None
