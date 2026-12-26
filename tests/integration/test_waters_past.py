"""W32, step 1b (R8, points 3 to 5) through the coordinator: whose water the boiler gave is kept in
the history beside the rooms and through a restart; the lowest water's suggestion, a long burn and
the circuit alarm say whose water they speak of; the diagnostics keep the circuits' names out.

A house with the main curve's water alone keeps none of it: no record, no store entry, no
attribute, every text as it was. Written from the plan (R8) and the interface sheet, not from the
code. The two-circuit house is the one of ``test_own_water``: "Radiators" on the main curve,
"Floor" fixed at 33 °C.
"""

# ruff: noqa: F811

from __future__ import annotations

import json
import logging
from dataclasses import replace
from typing import Any

import pytest
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.history import water_from_stored
from custom_components.vtherm_smart_boiler.core.journal import Entry, Kind
from custom_components.vtherm_smart_boiler.core.long_run import LongRun, LongRunClass
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.water_source import DEVICE_WATER, MAIN_GROUP
from custom_components.vtherm_smart_boiler.core.why import (
    MAIN_CURVE,
    WATER_OF,
    Fact,
    Row,
    Unit,
    Why,
)
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.journal import observed

from .harness import analyse_now
from .test_control import (
    LOWEST,
    LOWEST_BAND,
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
    short_burns,
)
from .test_llm import answer, expose, exposure
from .test_own_water import call, run_house

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DAY = 86400.0
FLOOR = "floor"
WARMER = (LOWEST + 10.0, 620.0, 20)  # twenty long burns, a band that is not mostly short


def rooms_key(rig: Rig) -> str:
    assert rig.entry is not None
    return f"{DOMAIN}.{rig.entry.entry_id}.rooms"


def whose(rig: Rig) -> Any:
    assert rig.entry is not None
    last = rig.entry.runtime_data.history.water.last
    return None if last is None else last.value


async def stop_and_start(rig: Rig) -> None:
    """Unload the entry (the rooms' store is written) and set it up again: a restart."""
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    rig.live()
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)


# --- a house with one water keeps none of it ------------------------------------------------------


async def test_a_house_with_one_water_keeps_no_record_of_whose_water(rig: Rig) -> None:
    await set_up(rig, add_entry(rig, options(rig.zones)))
    await rig.switch(True)
    await rig.advance(180)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    assert not coordinator.waters.several
    assert len(coordinator.history.water) == 0
    assert coordinator.circuits_too_hot is None
    await rig.switch(False)
    await rig.advance(60)
    assert len(coordinator.history.water) == 0  # not even the device's hours
    await stop_and_start(rig)
    assert "water" not in rig.storage[rooms_key(rig)]["data"]


async def test_a_house_with_one_water_tells_none_of_it_in_its_sensors(rig: Rig) -> None:
    await set_up(rig, add_entry(rig, options(rig.zones)))
    await rig.switch(True)
    await rig.advance(60)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    # W53: with a warmer band that is not mostly short beside it (a lone one is "short everywhere").
    short_burns(coordinator, dt_util.utcnow().timestamp(), LOWEST, read_back=False, then=WARMER)
    await analyse_now(coordinator)
    state = rig.state("sensor", "lowest_water_suggestion")
    assert state.attributes["state"] == "suggestion"
    assert "water_of" not in state.attributes
    found = ir.async_get(rig.hass).async_get_issue(
        DOMAIN, f"lowest_water_suggestion_{rig.entry.entry_id}"
    )
    assert found is not None
    assert found.translation_key == "lowest_water_suggestion"  # the older text, as it was
    burn = rig.state("binary_sensor", "long_burn")
    assert "water_of" not in burn.attributes


# --- a house with two waters records whose it was -------------------------------------------------


async def test_the_history_keeps_whose_water_the_boiler_gave(rig: Rig) -> None:
    await run_house(rig, living=False, bath=True)
    assert whose(rig) == (FLOOR,)  # only the floor calls: its water
    call(rig, "living", True)
    await rig.advance(60)
    assert whose(rig) == (MAIN_GROUP,)  # the radiators call too: the warmer water is theirs
    call(rig, "living", False)
    call(rig, "bath", False)
    await rig.advance(20 * 60)
    assert whose(rig) == ()  # nobody calls, the hold is over: nobody's water
    await rig.switch(False)
    await rig.advance(60)
    assert whose(rig) == (DEVICE_WATER,)  # control does not hold the boiler: the device's own


async def test_what_was_kept_is_stored_and_comes_back_after_a_restart(rig: Rig) -> None:
    await run_house(rig, living=False, bath=True)
    main_since = await main_stretch(rig)
    assert await_given(rig, main_since)
    await stop_and_start(rig)
    stored = rig.storage[rooms_key(rig)]["data"]
    assert "water" in stored
    assert isinstance(stored["water"]["at"], str)
    back = water_from_stored(stored["water"], 0.0, 1e12)
    assert back is not None
    assert {s.value for s in back if s.value} >= {(FLOOR,), (MAIN_GROUP,)}
    assert rig.entry is not None
    kept = [s.value for s in rig.entry.runtime_data.history.water]
    assert (FLOOR,) in kept
    assert (MAIN_GROUP,) in kept
    assert await_given(rig, main_since)  # the main curve's hours are still the main curve's


async def main_stretch(rig: Rig) -> tuple[float, float]:
    """The radiators call too: the main curve's water, from its first record to now."""
    call(rig, "living", True)
    await rig.advance(60)
    assert rig.entry is not None
    last = rig.entry.runtime_data.history.water.last
    assert last is not None
    assert last.value == (MAIN_GROUP,)
    return last.t, dt_util.utcnow().timestamp()


def await_given(rig: Rig, stretch: tuple[float, float]) -> bool:
    """Whether the history says the main curve's water was given throughout the stretch."""
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    return coordinator.waters.given(coordinator.history.water, MAIN_GROUP, *stretch)


@pytest.mark.parametrize(
    "damaged",
    [
        "water",
        7,
        None,
        [],
        {},
        {"groups": 7, "at": "1:0"},
        {"groups": [["floor"]], "at": "1:nan"},
        {"groups": [["floor"]], "at": 5},
        {"groups": [[1, 2]], "at": "1:0"},
        {"groups": [["floor"]], "at": "100:0,-5:0"},
    ],
    ids=[
        "text",
        "number",
        "none",
        "list",
        "empty",
        "groups_wrong_type",
        "not_finite",
        "at_wrong_type",
        "ids_wrong_type",
        "back_in_time",
    ],
)
async def test_a_damaged_water_in_the_store_leaves_those_hours_out_and_breaks_nothing(
    rig: Rig, damaged: object, caplog: pytest.LogCaptureFixture
) -> None:
    """Negative: the rooms' own history is restored whatever the water's record says; the hours the
    record would have named are left out — nobody's, so no advice or cause takes them for the
    main curve's."""
    await run_house(rig, living=True, bath=True)
    await rig.advance(120)
    stretch = await main_stretch(rig)
    assert await_given(rig, stretch)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    data = rig.storage[rooms_key(rig)]["data"]
    data["water"] = damaged
    zones_before = set(data["zones"])
    with caplog.at_level(logging.WARNING):
        assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
        await rig.hass.async_block_till_done(wait_background_tasks=True)
    coordinator = rig.entry.runtime_data
    assert set(coordinator.history.zones) >= zones_before
    assert not await_given(rig, stretch)  # nobody's: not taken for the main curve's


async def test_an_older_store_without_the_water_leaves_the_hours_out_in_a_house_with_several(
    rig: Rig,
) -> None:
    await run_house(rig, living=True, bath=True)
    stretch = await main_stretch(rig)
    assert await_given(rig, stretch)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    rig.storage[rooms_key(rig)]["data"].pop("water", None)  # as an older version stored it
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry.runtime_data.waters.several
    assert not await_given(rig, stretch)  # the record is missing: those hours are left out


async def test_hours_of_a_circuit_since_removed_are_left_out_of_a_house_with_one_water(
    rig: Rig,
) -> None:
    """The store names the floor's water, the settings now have no such circuit: those hours are
    not the main curve's — and, the house having one water now, nothing is recorded any more."""
    await set_up(rig, add_entry(rig, options(rig.zones)))
    await rig.switch(True)
    await rig.advance(60)
    assert rig.entry is not None
    now = dt_util.utcnow().timestamp()
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    key = rooms_key(rig)
    data = rig.storage.setdefault(key, {"version": 1, "key": key, "data": {}})["data"]
    data["saved_at"] = now
    data["zones"] = data.get("zones", {})
    data["water"] = {"groups": [["gone"], ["main"]], "at": f"{round(now - 7200)}:0,3600:1"}
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    coordinator = rig.entry.runtime_data
    assert not coordinator.waters.several
    kept = coordinator.history.water
    assert not coordinator.waters.given(
        kept, MAIN_GROUP, now - 7000, now - 6000
    )  # the removed one's
    assert coordinator.waters.given(kept, MAIN_GROUP, now - 3500, now - 3000)  # the main curve's
    assert len(coordinator.history.water) >= 2
    after = coordinator.history.water.last
    assert after is not None
    assert (
        after.value is None
    )  # the house has one water now: nothing is said of the hours from here


# --- the lowest water's suggestion ----------------------------------------------------------------


async def two_water_house(rig: Rig) -> Any:
    await run_house(rig, living=True, bath=True)
    assert rig.entry is not None
    return rig.entry.runtime_data


def label(coordinator: Any, *spells: tuple[float, tuple[str, ...] | None]) -> None:
    water: Series = Series()
    for t, value in spells:
        water.append(t, value)
    coordinator.history.water = water


async def test_the_suggestion_of_a_house_with_two_waters_speaks_of_the_main_curve(rig: Rig) -> None:
    coordinator = await two_water_house(rig)
    now = dt_util.utcnow().timestamp()
    short_burns(coordinator, now, LOWEST, read_back=False, then=WARMER)
    label(coordinator, (now - DAY, (MAIN_GROUP,)))
    await analyse_now(coordinator)
    state = rig.state("sensor", "lowest_water_suggestion")
    assert state.attributes["state"] == "suggestion"
    assert state.attributes["water_of"] == "main_curve"
    assert float(state.state) == LOWEST_BAND + 2.0  # the judged band's upper edge
    assert state.attributes["counted_burns"] == 30
    assert rig.entry is not None
    found = ir.async_get(rig.hass).async_get_issue(
        DOMAIN, f"lowest_water_suggestion_{rig.entry.entry_id}"
    )
    assert found is not None
    assert found.translation_key == "lowest_water_suggestion_main_curve"
    assert found.translation_placeholders is not None
    assert found.translation_placeholders["value"] == f"{LOWEST_BAND + 2.0:g} °C"


async def test_burns_on_the_floor_s_water_make_no_suggestion_for_the_main_curve(rig: Rig) -> None:
    coordinator = await two_water_house(rig)
    now = dt_util.utcnow().timestamp()
    short_burns(coordinator, now, LOWEST, read_back=False)
    label(coordinator, (now - DAY, (FLOOR,)))
    await analyse_now(coordinator)
    state = rig.state("sensor", "lowest_water_suggestion")
    assert state.attributes["counted_burns"] == 0
    assert state.attributes["state"] == "no_data"
    assert rig.entry is not None
    assert (
        ir.async_get(rig.hass).async_get_issue(
            DOMAIN, f"lowest_water_suggestion_{rig.entry.entry_id}"
        )
        is None
    )


@pytest.mark.parametrize("record", ["none", "unknown", "nobody"])
async def test_without_a_record_of_whose_water_nothing_is_suggested(rig: Rig, record: str) -> None:
    """Negative: a history without the water (an older one, a damaged store), unknown or nobody's:
    too few hours of the main curve — nothing is said, no repair raised."""
    coordinator = await two_water_house(rig)
    now = dt_util.utcnow().timestamp()
    short_burns(coordinator, now, LOWEST, read_back=False)
    if record == "none":
        coordinator.history.water = Series()
    elif record == "unknown":
        label(coordinator, (now - DAY, None))
    else:
        label(coordinator, (now - DAY, ()))
    await analyse_now(coordinator)
    state = rig.state("sensor", "lowest_water_suggestion")
    assert state.attributes["counted_burns"] == 0
    assert state.attributes["state"] == "no_data"
    assert rig.entry is not None
    assert (
        ir.async_get(rig.hass).async_get_issue(
            DOMAIN, f"lowest_water_suggestion_{rig.entry.entry_id}"
        )
        is None
    )


# --- a long burn ----------------------------------------------------------------------------------


async def inject_burn(rig: Rig, group: str | None) -> dict[str, Any]:
    coordinator = await two_water_house(rig)
    coordinator.long_run = replace(
        LongRun(), found=LongRunClass.WATER_TOO_COOL, burning_since=0.0, group=group
    )
    coordinator.async_update_listeners()
    await rig.hass.async_block_till_done()
    return dict(rig.state("binary_sensor", "long_burn").attributes)


async def test_a_long_burn_says_the_main_curve_s_water(rig: Rig) -> None:
    assert (await inject_burn(rig, MAIN_GROUP))["water_of"] == "main_curve"


async def test_a_long_burn_says_the_circuit_by_its_name(rig: Rig) -> None:
    shown = await inject_burn(rig, FLOOR)
    assert shown["water_of"] == "Floor"


@pytest.mark.parametrize("group", ["", DEVICE_WATER, None])
async def test_a_long_burn_of_nobody_s_or_the_device_s_water_names_no_circuit(
    rig: Rig, group: str | None
) -> None:
    shown = await inject_burn(rig, group)
    assert shown.get("water_of") is None
    assert "Floor" not in json.dumps(shown, default=str)


async def test_a_circuit_since_removed_does_not_break_the_name_of_a_burn(rig: Rig) -> None:
    shown = await inject_burn(rig, "gone_circuit")
    assert isinstance(shown.get("water_of"), str | None)


# --- the alarm "circuit's water too hot" ----------------------------------------------------------


def passive(circuit_id: str, name: str, sensor: str) -> dict[str, Any]:
    return {
        "id": circuit_id,
        "name": name,
        "control": "passive_fixed",
        "fixed_temperature": 35,
        "max_flow": 40,
        "flow_entity": sensor,
    }


def flow_of(rig: Rig, sensor: str, degrees: float | str) -> None:
    rig.hass.states.async_set(
        sensor, str(degrees), {"unit_of_measurement": "°C", "device_class": "temperature"}
    )


FLOOR_FLOW, BATH_FLOW = "sensor.floor_flow", "sensor.bath_flow"


async def two_hot(rig: Rig) -> Any:
    found = options(rig.zones) | {
        "circuits": [
            passive("floor", "Floor loop", FLOOR_FLOW),
            passive("bath", "Bath loop", BATH_FLOW),
        ]
    }
    flow_of(rig, FLOOR_FLOW, 46.0)
    flow_of(rig, BATH_FLOW, 46.0)
    await set_up(rig, add_entry(rig, found))
    await rig.advance(660, step=30)
    assert rig.entry is not None
    return rig.entry.runtime_data


async def test_two_circuits_too_hot_are_both_named(rig: Rig) -> None:
    coordinator = await two_hot(rig)
    alarm = rig.state("binary_sensor", "alarm_circuit_too_hot")
    assert alarm.state == "on"
    assert alarm.attributes["circuits"] == ["Floor loop", "Bath loop"]
    assert coordinator.circuits_too_hot == ["Floor loop", "Bath loop"]
    assert observed(coordinator).findings["alarm_circuit_too_hot"] == "Floor loop, Bath loop"


async def test_the_alarm_ends_for_one_circuit_while_the_other_lasts(rig: Rig) -> None:
    await two_hot(rig)
    flow_of(rig, FLOOR_FLOW, 40.0)  # below the alarm's own release (44)
    await rig.advance(120, step=30)
    alarm = rig.state("binary_sensor", "alarm_circuit_too_hot")
    assert alarm.state == "on"
    assert alarm.attributes["circuits"] == ["Bath loop"]
    flow_of(rig, BATH_FLOW, 40.0)
    await rig.advance(120, step=30)
    alarm = rig.state("binary_sensor", "alarm_circuit_too_hot")
    assert alarm.state == "off"
    assert alarm.attributes["circuits"] == []


async def test_a_circuit_that_is_not_too_hot_is_not_named(rig: Rig) -> None:
    found = options(rig.zones) | {
        "circuits": [
            passive("floor", "Floor loop", FLOOR_FLOW),
            passive("bath", "Bath loop", BATH_FLOW),
        ]
    }
    flow_of(rig, FLOOR_FLOW, 46.0)
    flow_of(rig, BATH_FLOW, 38.0)
    await set_up(rig, add_entry(rig, found))
    await rig.advance(660, step=30)
    alarm = rig.state("binary_sensor", "alarm_circuit_too_hot")
    assert alarm.state == "on"
    assert alarm.attributes["circuits"] == ["Floor loop"]


@pytest.mark.parametrize("reading", ["unavailable", "unknown", "warm", "nan"])
async def test_a_circuit_whose_flow_cannot_be_read_is_not_named_too_hot(
    rig: Rig, reading: str
) -> None:
    """Negative: a flow sensor with nothing usable says nothing — the circuit is not "too hot" by
    a guess — while the other circuit that is, is named."""
    found = options(rig.zones) | {
        "circuits": [
            passive("floor", "Floor loop", FLOOR_FLOW),
            passive("bath", "Bath loop", BATH_FLOW),
        ]
    }
    flow_of(rig, FLOOR_FLOW, reading)
    flow_of(rig, BATH_FLOW, 46.0)
    await set_up(rig, add_entry(rig, found))
    await rig.advance(660, step=30)
    alarm = rig.state("binary_sensor", "alarm_circuit_too_hot")
    assert alarm.state == "on"
    assert alarm.attributes["circuits"] == ["Bath loop"]


async def test_one_circuit_too_hot_needs_no_name(rig: Rig) -> None:
    """A house with one circuit: the alarm is as before, no list of circuits, no finding."""
    found = options(rig.zones) | {"circuits": [passive("floor", "Floor loop", FLOOR_FLOW)]}
    flow_of(rig, FLOOR_FLOW, 46.0)
    await set_up(rig, add_entry(rig, found))
    await rig.advance(660, step=30)
    alarm = rig.state("binary_sensor", "alarm_circuit_too_hot")
    assert alarm.state == "on"
    assert "circuits" not in alarm.attributes
    assert rig.entry is not None
    assert "alarm_circuit_too_hot" not in observed(rig.entry.runtime_data).findings
    assert rig.entry.runtime_data.circuits_too_hot is None


async def test_the_diagnostics_keep_the_circuits_names_out_of_what_the_journal_found(
    rig: Rig,
) -> None:
    """A long burn's evidence says whose water it was; in the diagnostics the circuit's name (the
    user's) is left out, as the rooms' names are, while the main curve — no name — stays."""
    coordinator = await two_water_house(rig)
    assert rig.entry is not None
    journal = coordinator.journal
    assert journal is not None
    for water, subject in (("Floor loop", "long_burn"), (MAIN_CURVE, "long_burn_main")):
        evidence = Why(
            facts=(
                Fact("finding", "water_too_cool", Unit.CODE),
                Fact(WATER_OF, water, Unit.CODE),
            ),
            rows=(Row("climate.fake_bath", "Bathroom", ()),),
        )
        entry = Entry(
            dt_util.utcnow().timestamp(),
            Kind.ALARM_ON,
            ("water_too_cool",),
            subject=subject,
            why=evidence,
        )
        journal._add([entry])
    found = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    told = found["why"]
    text = json.dumps(told)
    assert "Floor loop" not in text
    assert "Bathroom" not in text
    assert MAIN_CURVE in json.dumps(told["long_burn_main"])  # no name: kept
    emptied = ["water_of", None, "code"]  # a name: its value left out, the fact kept
    assert emptied in told["long_burn"]["facts"]


async def test_the_assistant_s_answer_names_the_circuits_too_hot(rig: Rig) -> None:
    await two_hot(rig)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    found = await answer(rig.hass, "alarms")
    (hot,) = [alarm for alarm in found["alarms"] if alarm["key"] == "alarm_circuit_too_hot"]
    assert hot["finding"] == "Floor loop, Bath loop"
    assert hot["level"] in ("warning", "alarm")
    lone = await answer(rig.hass, "alarms")
    assert lone["alarms"][0]["name"]
