"""W67 (``docs/en/development/plans/plan-w67-limits-near-freezing.md``, "The assistants' tools"):
the audit of ``llm.py`` against the whole of 0.4, row by row of the plan's table, each with a
thermostat and a valve exposed to the assistant and not.

Written from the plan, not from the code. No tool changes anything and none is added. Names as
ever only where exposed; numbers of rooms and valves always. A key of an answer the plan does not
name is looked for wherever the answer holds it (``found_in``) and only its presence and kind are
asserted. Where the plan leaves a name open it is said in the test.
"""

# The fixtures are imported by name: each test's parameter of that name is the fixture pytest
# injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import dataclasses
import json
import logging
from datetime import datetime
from typing import Any

import pytest
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler import llm as plugin_llm
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.journal import Change, Entry, Kind, ValvesCause
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardStatus
from custom_components.vtherm_smart_boiler.panel import page_texts

from . import control_chain
from .assistants_audit_support import (
    BATH,
    found_in,
    guard_of,
    lifted_house,
    status_of,
)
from .guard_support import abort_open, asks_decider, choice, open_mode
from .harness import restart_entry
from .held_valves_support import stand_in, vt14, vt_holds, writer  # noqa: F401
from .room_limits_support import FROST_KEPT, SMALL_ROOMS
from .test_control import STRAIGHT_CIRCUIT, Rig, rig  # noqa: F401
from .test_held_valves_shown import open_rooms
from .test_llm import ASSISTANT, answer, expose, exposure, settings_of, tools
from .valve_guard_house import MINUTE, asking, open_house, relay_room, valve_room

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

LANGUAGES = ("en", "pl")


def described(rig: Rig, name: str) -> str:
    """A tool's description, lower case."""
    found = tools(rig.hass)
    [text] = [(tool.description or "").lower() for key, tool in found.items() if key.endswith(name)]
    return text


# --- "Boiler status", valve_guard ----------------------------------------------------------------


async def test_the_limit_tells_who_lifts_it_by_name_only_where_exposed_and_always_counts(
    rig: Rig,
) -> None:
    house = await lifted_house(rig, show_bath=False)
    await house.run(5 * MINUTE)
    found = await guard_of(rig)
    assert (found["limits_lifted_by"], found["limits_lifted_by_count"]) == ([], 1)
    assert "bath" not in json.dumps(await status_of(rig)).lower()
    expose(rig.hass, rig.zones.entities["bath"])
    found = await guard_of(rig)
    assert found["limits_lifted_by_count"] == 1
    [name] = found["limits_lifted_by"]
    assert "bath" in name.lower()


async def test_nobody_lifting_is_an_empty_list_and_none_while_the_limit_is_off(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=True, guard=True)
    asking(rig, "bath", 1.0, current_temperature=12.0, temperature=20.0)
    await house.run(5 * MINUTE)
    found = await guard_of(rig)
    assert (found["limits_lifted_by"], found["limits_lifted_by_count"]) == ([], 0)


async def test_with_the_limit_off_nothing_is_told_as_lifted(rig: Rig) -> None:
    await lifted_house(rig, show_bath=True, guard=False)
    found = await guard_of(rig)
    assert found["on"] is False
    assert (found["limits_lifted_by"], found["limits_lifted_by_count"]) == (None, None)
    assert isinstance(found["alarm_cannot_come_because"], list)  # the one guard, told all the same


async def test_the_status_of_the_limit_is_described_in_every_word_it_can_say(rig: Rig) -> None:
    """The settings tool's ``valve_guard_status`` says one of seven words: "small rooms" was
    left out of its description."""
    await lifted_house(rig, show_bath=False)
    text = described(rig, "settings")
    for word in GuardStatus:
        assert word.value in text, word
    boiler = described(rig, "boiler_status")
    for word in ("problem", "limits_lifted_by", "alarm_cannot_come_because", "small_rooms"):
        assert word in boiler, word


async def test_what_keeps_the_low_flow_alarm_from_ever_coming_is_told_as_a_list(
    rig: Rig,
) -> None:
    """A bypass, no signal of the pump, no signal of hot water: whatever of it holds in this
    installation, in codes (which the plan leaves open), never None while control is on."""
    await lifted_house(rig, show_bath=False)
    plain = (await guard_of(rig))["alarm_cannot_come_because"]
    assert isinstance(plain, list)
    assert all(isinstance(code, str) and code for code in plain)
    assert len(set(plain)) == len(plain)


async def test_a_bypass_is_among_what_keeps_the_low_flow_alarm_away(rig: Rig) -> None:
    await lifted_house(rig, show_bath=False, bypass=True)
    told = (await guard_of(rig))["alarm_cannot_come_because"]
    assert told
    assert all(isinstance(code, str) and code for code in told)


# --- "Boiler status", hold_last_valves -----------------------------------------------------------


@pytest.mark.usefixtures("stand_in")
async def test_a_valve_a_late_command_may_have_shut_is_counted_and_named_only_where_exposed(
    rig: Rig, vt14: None
) -> None:
    house = await open_rooms(rig)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    valve = rig.zones.thermostats["bath"].settings["opening_degree_entity_ids"][0]
    held = (await status_of(rig))["control"]["hold_last_valves"]
    assert (held["shut_late_count"], held["shut_late"]) == (0, [])
    writer(rig).shut_by_us = ((rig.zones.entities["bath"], valve),)
    await house.run(10)
    held = (await status_of(rig))["control"]["hold_last_valves"]
    assert held["shut_late_count"] == 1
    # neither the room nor the valve is exposed: counted, with no name of either
    assert all(set(item.values()) == {None} for item in held["shut_late"])
    assert "bath" not in json.dumps(held["shut_late"]).lower()
    expose(rig.hass, valve)
    expose(rig.hass, rig.zones.entities["bath"])
    held = (await status_of(rig))["control"]["hold_last_valves"]
    assert held["shut_late_count"] == 1
    assert json.dumps(held["shut_late"]).lower().count("bath") >= 1


# --- "Boiler status": what it left out -----------------------------------------------------------


async def test_the_boiler_status_describes_what_it_left_out_of_0_4(rig: Rig) -> None:
    await lifted_house(rig, show_bath=False)
    text = described(rig, "boiler_status")
    for word in ("rooms_calling", "no_heat", "no_heat_reason", "boiler_pauses", "start_due_at"):
        assert word in text, word
    found = await status_of(rig)
    for key in ("rooms_calling", "no_heat", "no_heat_reason", "boiler_pauses"):
        assert found_in(found, key), key
    assert found_in(found, "start_due_at")  # present, empty where no delay is pending


async def test_start_due_at_is_when_vts_activation_delay_ends_as_heat_call_shows_it(
    rig: Rig,
) -> None:
    from homeassistant.util import dt as dt_util

    await lifted_house(rig, show_bath=False, guard=False)
    await rig.switch(True)
    rig.zones.set_helper("off")
    await rig.advance(130)
    sent = dt_util.utcnow().timestamp()
    rig.hass.bus.async_fire(
        "versatile_thermostat_central_boiler_event", {"delayed_activation_sec": 120}
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(10)
    [due] = found_in(await status_of(rig), "start_due_at")
    assert datetime.fromisoformat(due).timestamp() == pytest.approx(sent + 120.0, abs=2)
    rig.hass.bus.async_fire("versatile_thermostat_central_boiler_event", {"central_boiler": False})
    await rig.advance(10)
    assert found_in(await status_of(rig), "start_due_at") == [None]


# --- "Rooms" -------------------------------------------------------------------------------------


async def room_of(rig: Rig) -> dict[str, Any]:
    found = await answer(rig.hass, "rooms")
    [room] = [room for room in found["rooms"] if room["entity_id"] == BATH]
    return dict(room)


async def test_a_room_tells_its_marks_its_tick_and_whether_it_is_near_freezing(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=True, **{SMALL_ROOMS: [BATH]})
    await house.run(5 * MINUTE)
    room = await room_of(rig)
    assert room["too_small_to_heat_alone"] is True
    assert room["limits_ignored_near_freezing"] is True  # every room at first
    assert room["near_freezing"] is True  # 5 degrees, read
    asking(rig, "bath", 1.0, current_temperature=12.0, temperature=20.0)
    await house.run(2 * MINUTE)
    assert (await room_of(rig))["near_freezing"] is False


async def test_a_room_that_keeps_the_limits_says_its_tick_is_off(rig: Rig) -> None:
    house = await lifted_house(rig, show_bath=True, **{FROST_KEPT: [BATH]})
    await house.run(5 * MINUTE)
    room = await room_of(rig)
    assert room["limits_ignored_near_freezing"] is False
    assert room["too_small_to_heat_alone"] is False
    assert room["near_freezing"] is True  # it is cold whatever its setting says


async def test_a_room_with_no_reading_keeps_its_old_value_for_an_hour_and_then_none(
    rig: Rig,
) -> None:
    """F: with no reading the old value stays for at most one hour; after it no reading is no
    frost: never "true", and never a crash."""
    house = await lifted_house(rig, show_bath=True)
    await house.run(5 * MINUTE)
    assert (await room_of(rig))["near_freezing"] is True
    rig.hass.states.async_set("sensor.fake_bath_temperature", "unavailable")
    asking(rig, "bath", 1.0, current_temperature=None, temperature=20.0)
    await house.run(5 * MINUTE)
    assert (await room_of(rig))["near_freezing"] is True  # the old value, within the hour
    await house.run(70 * MINUTE)
    # no real reading for over an hour: it may be cold, the plugin does not say it is not
    assert (await room_of(rig))["near_freezing"] is None


async def test_a_room_never_read_since_the_start_is_told_null_not_warm(rig: Rig) -> None:
    """A cold room whose thermometer has never given a reading since the plugin started: null
    (not known), never false and never true."""
    house = await lifted_house(rig, show_bath=True, cold=None)
    await house.run(5 * MINUTE)
    assert (await room_of(rig))["near_freezing"] is None


async def test_with_the_limit_off_the_rooms_tell_nothing_of_the_settings_of_the_limit(
    rig: Rig,
) -> None:
    """Only "while the limit holds heating": nothing of a hidden list is told as if it acted."""
    await lifted_house(rig, show_bath=True, guard=False, **{SMALL_ROOMS: [BATH]})
    room = await room_of(rig)
    assert room.get("too_small_to_heat_alone") in (None, False)
    assert room.get("limits_ignored_near_freezing") in (None, False)


async def test_a_room_not_exposed_is_not_told_at_all(rig: Rig) -> None:
    await lifted_house(rig, show_bath=False, **{SMALL_ROOMS: [BATH]})
    found = await answer(rig.hass, "rooms")
    assert found["rooms"] == []
    assert "bath" not in json.dumps(found).lower()


async def test_the_rooms_tool_describes_its_new_keys(rig: Rig) -> None:
    await lifted_house(rig, show_bath=True)
    text = described(rig, "rooms")
    for word in ("too_small_to_heat_alone", "limits_ignored_near_freezing", "near_freezing"):
        assert word in text, word


# --- "Alarms", repairs ---------------------------------------------------------------------------


def raise_repair(
    rig: Rig, key: str, severity: ir.IssueSeverity = ir.IssueSeverity.WARNING, **placeholders: str
) -> str:
    assert rig.entry is not None
    issue_id = f"{key}_{rig.entry.entry_id}"
    ir.async_create_issue(
        rig.hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=severity,
        translation_key=key,
        translation_placeholders=placeholders or None,
    )
    return issue_id


def clear_repairs(rig: Rig) -> None:
    """The plugin's own repairs the house itself raised at its set-up are deleted, so a test
    counts only those it raises."""
    registry = ir.async_get(rig.hass)
    for domain, issue_id in [key for key in registry.issues if key[0] == DOMAIN]:
        ir.async_delete_issue(rig.hass, domain, issue_id)


async def repairs_house(rig: Rig, **settings: Any) -> None:
    """``lifted_house`` with no repair of its own left, for the tests of the repairs."""
    await lifted_house(rig, **settings)
    clear_repairs(rig)


async def repairs_told(rig: Rig) -> list[dict[str, Any]]:
    found = await answer(rig.hass, "alarms")
    json.dumps(found, allow_nan=False)
    told = found["repairs"]
    assert isinstance(told, list)
    return [dict(item) for item in told]


async def test_the_plugins_open_repairs_are_told_with_key_title_severity_and_since(
    rig: Rig,
) -> None:
    await repairs_house(rig, show_bath=False)
    assert await repairs_told(rig) == []
    raise_repair(rig, "rooms_held_long", ir.IssueSeverity.WARNING)
    [told] = await repairs_told(rig)
    assert told["key"] == "rooms_held_long"
    assert told["title"] == "Rooms have waited an hour for heat: too few valves open"
    assert told["severity"] == "warning"
    assert told["since"]


@pytest.mark.parametrize("show_room", [False, True])
@pytest.mark.parametrize(
    ("key", "placeholder", "title"),
    [
        ("room_cannot_call", "room", "… can never start the boiler alone"),
        (
            "vt_thermostats_not_counted",
            "zone",
            "Versatile Thermostat's central boiler leaves out …",
        ),
        ("installation_empty_circuit", "circuit", "The heating circuit … has no rooms"),
        ("esphome_no_repeats", "entity", "The ESPHome sensor … does not repeat unchanged values"),
        ("curve_too_low", "zones", "The heating curve looks too low for …"),
    ],
)
async def test_a_title_that_names_a_room_zone_circuit_or_entity_shows_no_name(
    rig: Rig, show_room: bool, key: str, placeholder: str, title: str
) -> None:
    await repairs_house(rig, show_bath=show_room)
    raise_repair(rig, key, **{placeholder: "Fake bath"})
    [told] = await repairs_told(rig)
    assert told["title"] == title
    assert "bath" not in json.dumps(told).lower()
    assert "{" not in told["title"]


async def test_a_repair_the_user_dismissed_is_left_out(rig: Rig) -> None:
    await repairs_house(rig, show_bath=False)
    shown = raise_repair(rig, "rooms_held_long")
    other = raise_repair(rig, "room_cannot_call", room="Fake bath")
    assert len(await repairs_told(rig)) == 2
    ir.async_ignore_issue(rig.hass, DOMAIN, shown, True)
    assert [item["key"] for item in await repairs_told(rig)] == ["room_cannot_call"]
    ir.async_ignore_issue(rig.hass, DOMAIN, other, True)
    assert await repairs_told(rig) == []
    ir.async_ignore_issue(rig.hass, DOMAIN, shown, False)
    assert [item["key"] for item in await repairs_told(rig)] == ["rooms_held_long"]


async def test_a_repair_of_another_integration_is_never_told(rig: Rig) -> None:
    await repairs_house(rig, show_bath=False)
    ir.async_create_issue(
        rig.hass,
        "some_other_integration",
        "theirs",
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="theirs",
    )
    assert await repairs_told(rig) == []


@pytest.mark.parametrize(
    ("key", "placeholders"),
    [
        ("room_cannot_call", {}),  # its placeholder missing
        ("room_cannot_call", {"room": ""}),
        ("a_repair_no_text_knows", {}),  # a key the plugin has no text for
        ("rooms_held_long", {"unused": "x"}),
    ],
)
async def test_a_repair_with_a_missing_placeholder_or_no_text_never_crashes_the_tool(
    rig: Rig, key: str, placeholders: dict[str, str]
) -> None:
    await repairs_house(rig, show_bath=False)
    raise_repair(rig, key, **placeholders)
    [told] = await repairs_told(rig)
    assert told["key"] == key
    # a key the plugin has no text for has no title (the plan leaves it open): never a crash
    assert told["title"] is None or isinstance(told["title"], str)
    assert "{" not in str(told["title"])


async def test_repairs_whose_texts_cannot_be_read_are_told_by_their_keys_with_no_title(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The translation call raises: no crash, each repair told by its key, its title null."""
    from homeassistant.helpers import translation

    await repairs_house(rig, show_bath=False)
    raise_repair(rig, "rooms_held_long")
    raise_repair(rig, "room_cannot_call", room="Fake bath")

    async def broken(*_args: Any, **_kwargs: Any) -> dict[str, str]:
        raise RuntimeError("no texts")

    monkeypatch.setattr(translation, "async_get_translations", broken)
    told = await repairs_told(rig)
    assert sorted(item["key"] for item in told) == ["room_cannot_call", "rooms_held_long"]
    assert all(item["title"] is None for item in told)
    assert all(item["severity"] == "warning" and item["since"] for item in told)
    assert "bath" not in json.dumps(told).lower()


async def test_an_issue_registry_that_cannot_be_read_leaves_repairs_null_and_the_rest_standing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await repairs_house(rig, show_bath=False)
    before = await answer(rig.hass, "alarms")
    assert isinstance(before["repairs"], list)

    def broken(_hass: Any) -> Any:
        raise RuntimeError("the registry is gone")

    with monkeypatch.context() as patched:  # undone before the house is torn down
        patched.setattr(plugin_llm.ir, "async_get", broken)
        after = await answer(rig.hass, "alarms")
    assert after["repairs"] is None
    assert after.pop("incomplete") == ["repairs"]  # W68: not "none", a fault
    assert set(after) == set(before)
    assert {key: value for key, value in after.items() if key != "repairs"} == {
        key: value for key, value in before.items() if key != "repairs"
    }


async def test_the_alarms_tool_describes_the_repairs(rig: Rig) -> None:
    await lifted_house(rig, show_bath=False)
    assert "repairs" in described(rig, "alarms")


@pytest.mark.parametrize(
    "severity", [ir.IssueSeverity.WARNING, ir.IssueSeverity.ERROR, ir.IssueSeverity.CRITICAL]
)
async def test_each_severity_is_told_as_its_word(rig: Rig, severity: ir.IssueSeverity) -> None:
    await repairs_house(rig, show_bath=False)
    raise_repair(rig, "rooms_held_long", severity)
    [told] = await repairs_told(rig)
    assert told["severity"] == severity.value


async def restarted(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """Home Assistant's issue registry as it stands after a restart: what it writes to its store,
    read back by its own reader, before the plugin has raised anything again."""
    registry = ir.async_get(rig.hass)
    stored = json.loads(json.dumps(registry._data_to_save()))

    async def kept() -> Any:
        return stored

    with monkeypatch.context() as patched:
        patched.setattr(registry._store, "async_load", kept)
        await registry._async_load()


def raise_lasting(
    rig: Rig, key: str, severity: ir.IssueSeverity = ir.IssueSeverity.WARNING, **placeholders: Any
) -> str:
    """A repair that outlives a restart (``is_persistent``)."""
    assert rig.entry is not None
    issue_id = f"{key}_{rig.entry.entry_id}"
    ir.async_create_issue(
        rig.hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        is_persistent=True,
        severity=severity,
        translation_key=key,
        translation_placeholders=placeholders or None,
    )
    return issue_id


@pytest.mark.parametrize("severity", list(ir.IssueSeverity))
async def test_a_lasting_repair_is_told_alike_before_and_after_a_restart(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    severity: ir.IssueSeverity,
) -> None:
    """Home Assistant gives its severity back as plain text: the whole list was ``null`` then."""
    await repairs_house(rig, show_bath=False)
    issue_id = raise_lasting(rig, "vt_thermostats_not_counted", severity, zone="Fake bath")
    raise_repair(rig, "rooms_held_long")  # one that does not outlive it
    before = {item["key"]: item for item in await repairs_told(rig)}
    await restarted(rig, monkeypatch)
    restored = ir.async_get(rig.hass).async_get_issue(DOMAIN, issue_id)
    assert restored is not None
    assert not isinstance(restored.severity, ir.IssueSeverity)  # the case the test is about
    assert await repairs_told(rig) == [before["vt_thermostats_not_counted"]]
    assert before["vt_thermostats_not_counted"]["severity"] == severity.value
    raise_lasting(rig, "vt_thermostats_not_counted", severity, zone="Fake bath")  # raised again
    assert await repairs_told(rig) == [before["vt_thermostats_not_counted"]]
    assert "repairs could not be read" not in caplog.text


async def test_a_repair_whose_title_cannot_be_put_together_hides_no_other(
    rig: Rig, caplog: pytest.LogCaptureFixture
) -> None:
    """A repair whose title has a value placeholder (``{threshold}``) and whose stored
    placeholders are of the wrong shape: its title is ``None``, the other repair is told whole,
    and the answer says ``repair_titles`` could not be read. Put right, it is whole again."""
    from custom_components.vtherm_smart_boiler.failed_reads import failed_reads

    caplog.set_level(logging.DEBUG)
    await repairs_house(rig, show_bath=False)
    issue_id = raise_repair(rig, "outdoor_cutoff_on", threshold="5 °C")
    raise_repair(rig, "rooms_held_long")
    registry = ir.async_get(rig.hass)
    whole = registry.issues[(DOMAIN, issue_id)]
    healthy = {item["key"]: item for item in await repairs_told(rig)}
    assert healthy["outdoor_cutoff_on"]["title"] == "The outdoor cut-off is on at 5 °C"
    registry.issues[(DOMAIN, issue_id)] = dataclasses.replace(
        whole,
        translation_placeholders=["no mapping"],  # type: ignore[arg-type]
    )
    found = await answer(rig.hass, "alarms")
    json.dumps(found, allow_nan=False)
    assert found["incomplete"] == ["repair_titles"]
    told = {item["key"]: item for item in found["repairs"]}
    assert set(told) == {"outdoor_cutoff_on", "rooms_held_long"}
    assert told["outdoor_cutoff_on"]["title"] is None
    assert told["outdoor_cutoff_on"]["severity"] == "warning"  # the rest of that repair stands
    assert told["rooms_held_long"] == healthy["rooms_held_long"]  # the other one whole
    assert "bath" not in json.dumps(told).lower()
    assert failed_reads(rig.hass).failing("repair_titles")
    assert [r.levelno for r in caplog.records if "repair outdoor_cutoff_on" in r.getMessage()] == [
        logging.ERROR
    ]
    registry.issues[(DOMAIN, issue_id)] = whole  # put right
    again = await answer(rig.hass, "alarms")
    assert "incomplete" not in again
    assert {item["key"]: item for item in again["repairs"]} == healthy
    assert not failed_reads(rig.hass).failing("repair_titles")


async def test_a_title_that_fails_again_after_the_titles_worked_is_logged_as_an_error_again(
    rig: Rig, caplog: pytest.LogCaptureFixture
) -> None:
    """``repair_titles`` is marked as worked once every title of an answer was put together."""
    caplog.set_level(logging.DEBUG)
    await repairs_house(rig, show_bath=False)
    issue_id = raise_repair(rig, "outdoor_cutoff_on", threshold="5 °C")
    registry = ir.async_get(rig.hass)
    whole = registry.issues[(DOMAIN, issue_id)]
    bad = dataclasses.replace(
        whole,
        translation_placeholders=["no mapping"],  # type: ignore[arg-type]
    )

    def levels() -> list[int]:
        return [r.levelno for r in caplog.records if "repair outdoor_cutoff_on" in r.getMessage()]

    registry.issues[(DOMAIN, issue_id)] = bad
    await repairs_told(rig)
    await repairs_told(rig)
    assert levels() == [logging.ERROR, logging.DEBUG]  # once in the log, then for debugging
    registry.issues[(DOMAIN, issue_id)] = whole
    await repairs_told(rig)  # every title put together: worked
    registry.issues[(DOMAIN, issue_id)] = bad
    await repairs_told(rig)
    assert levels() == [logging.ERROR, logging.DEBUG, logging.ERROR]
    for record in caplog.records:
        if "repair outdoor_cutoff_on" in record.getMessage() and record.levelno == logging.ERROR:
            assert record.exc_info is not None  # with its trace


async def test_a_title_that_failed_stays_failing_while_another_repair_is_told_whole(
    rig: Rig, caplog: pytest.LogCaptureFixture
) -> None:
    """A list with one title missing is no list of titles that worked: no reset, so the same
    failure is not told as an error again."""
    caplog.set_level(logging.DEBUG)
    await repairs_house(rig, show_bath=False)
    issue_id = raise_repair(rig, "outdoor_cutoff_on", threshold="5 °C")
    raise_repair(rig, "rooms_held_long")
    registry = ir.async_get(rig.hass)
    registry.issues[(DOMAIN, issue_id)] = dataclasses.replace(
        registry.issues[(DOMAIN, issue_id)],
        translation_placeholders=["no mapping"],  # type: ignore[arg-type]
    )
    for _ in range(3):
        await repairs_told(rig)
    errors = [
        r
        for r in caplog.records
        if "repair outdoor_cutoff_on" in r.getMessage() and r.levelno == logging.ERROR
    ]
    assert len(errors) == 1


# --- "Settings" ----------------------------------------------------------------------------------


async def test_the_two_lists_of_the_tab_are_told_under_their_labels_naming_only_exposed_rooms(
    rig: Rig,
) -> None:
    await lifted_house(rig, show_bath=False, **{SMALL_ROOMS: [BATH], FROST_KEPT: [BATH]})
    rows = settings_of(await answer(rig.hass, "settings"))
    small = rows[f"control.{SMALL_ROOMS}"]
    kept = rows[f"control.{FROST_KEPT}"]
    assert small["name"] == "Rooms too small to heat alone"
    assert kept["name"] == "Rooms that keep the limits near freezing"
    assert (small["source"], kept["source"]) == ("yours", "yours")
    assert "fake_bath" not in json.dumps([small, kept])  # not exposed: not named
    assert "valve_guard_small_frost" not in " ".join(rows)  # the tick is gone
    expose(rig.hass, BATH)
    rows = settings_of(await answer(rig.hass, "settings"))
    assert "bath" in json.dumps(rows[f"control.{FROST_KEPT}"]["value"]).lower()
    assert "bath" in json.dumps(rows[f"control.{SMALL_ROOMS}"]["value"]).lower()


async def test_with_nothing_stored_the_exception_list_is_empty_and_from_the_default(
    rig: Rig,
) -> None:
    await lifted_house(rig, show_bath=True)
    rows = settings_of(await answer(rig.hass, "settings"))
    kept = rows.get(f"control.{FROST_KEPT}")
    assert kept is None or (kept["source"] == "default" and not kept["value"])


async def test_the_limit_its_numbers_and_the_least_pause_are_left_out_where_vt_is_older_than_14(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not offered there, and nothing stored: nothing to tell. Stored, they are told."""
    asks_decider(monkeypatch, False)
    vt_holds(monkeypatch, False)
    await lifted_house(rig, show_bath=False, guard=None)
    rows = settings_of(await answer(rig.hass, "settings"))
    told = [field for field in rows if "valve_guard" in field or "least_pause" in field]
    assert told == []


async def test_a_stored_limit_is_told_though_vt_is_older_than_14(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, False)
    vt_holds(monkeypatch, False)
    await lifted_house(rig, show_bath=False)
    rows = settings_of(await answer(rig.hass, "settings"))
    assert "control.valve_guard" in rows


async def test_with_vt_14_the_limit_is_told_even_when_nothing_is_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    vt_holds(monkeypatch, True)
    await lifted_house(rig, show_bath=False, guard=None)
    rows = settings_of(await answer(rig.hass, "settings"))
    assert "control.valve_guard" in rows


@pytest.mark.parametrize(
    ("relay", "start"),
    [(None, 2), ("living", 10), ("outside", 10)],
    ids=["valves_only", "a_room_on_a_relay", "a_relay_outside_the_boiler_on_purpose"],
)
@pytest.mark.parametrize("stored", [None, 2, 10, 7])
async def test_the_wait_of_the_limit_has_the_default_its_form_starts_from(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, relay: str | None, start: int, stored: int | None
) -> None:
    """10 minutes where a room has a relay, else 2: 10 stored beside a relay does not differ."""
    asks_decider(monkeypatch, True)
    vt_holds(monkeypatch, True)
    valve_room(rig, "bath", 40)
    valve_room(rig, "living", 40)
    if relay is not None:
        relay_room(rig, relay, "off", asks=False)

    def change(entry_options: dict[str, Any]) -> None:
        if relay == "outside":
            aside = rig.zones.entities["outside"]
            entry_options["circuits"] = [STRAIGHT_CIRCUIT | {"outside_boiler": [aside]}]

    settings = {"guard": None} if stored is None else {"wait": stored}
    await open_house(rig, "water", None, change=change, **settings)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    told = settings_of(await answer(rig.hass, "settings"))["control.valve_guard_wait_min"]
    assert told["default"] == start
    assert told["value"] == (start if stored is None else stored)
    assert told["differs"] is (stored is not None and stored != start)
    assert told["source"] == ("default" if stored is None else "yours")
    if stored is None:  # the form itself, opened with the limit chosen
        assert rig.entry is not None
        shown = await open_mode(rig)
        answers = control_chain.form_values(shown) | {"valve_guard": choice(True)}
        manager = rig.hass.config_entries.options
        opened = await manager.async_configure(shown["flow_id"], answers)
        assert control_chain.form_values(opened)["valve_guard_wait_min"] == start
        abort_open(rig)


async def form_wait(rig: Rig) -> Any:
    """The wait the settings' form of "Control mode" starts from with the limit chosen."""
    shown = await open_mode(rig)
    answers = control_chain.form_values(shown) | {"valve_guard": choice(True)}
    opened = await rig.hass.config_entries.options.async_configure(shown["flow_id"], answers)
    found = control_chain.form_values(opened)["valve_guard_wait_min"]
    abort_open(rig)
    return found


async def tool_wait(rig: Rig) -> dict[str, Any]:
    """The settings tool's row of the limit's wait."""
    return dict(settings_of(await answer(rig.hass, "settings"))["control.valve_guard_wait_min"])


async def agree(rig: Rig, start: int | None = None) -> int:
    """The tool's default of the wait is the form's start value — ``start`` where given."""
    told = await tool_wait(rig)
    assert told["default"] == await form_wait(rig)
    assert told["value"] == told["default"]  # nothing stored
    assert told["source"] == "default"
    if start is not None:
        assert told["default"] == start
    return int(told["default"])


async def test_the_default_wait_follows_the_rooms_vt_holds_now_as_the_form_does(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Testbed round 2: the only room with a relay disabled in VT while Home Assistant ran — its
    climate stays in the registry, VT holds no thermostat for it —, then the plugin reloaded. The
    tool gave 10 minutes where the form starts from 2. The tool and the form agree each time: 10
    with the relay room held, 2 once VT has stopped it, also after the plugin's own reload, 10
    again once VT hands it over."""
    asks_decider(monkeypatch, True)
    vt_holds(monkeypatch, True)
    valve_room(rig, "bath", 40)
    relay_room(rig, "kitchen", "off", asks=False)
    await open_house(rig, "water", None, guard=None)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    assert rig.entry is not None
    await agree(rig, 10)
    rig.zones.stop("kitchen")  # disabled in VT: its climate is still in the registry
    assert rig.zones.entities["kitchen"] in rig.entry.runtime_data.link.rooms()  # remembered
    await agree(rig, 2)
    await restart_entry(rig.hass, rig.entry)
    await agree(rig, 2)
    rig.zones.hand("kitchen")
    await agree(rig, 10)
    await restart_entry(rig.hass, rig.entry)
    await agree(rig, 10)


async def test_while_vt_reloads_all_its_thermostats_the_tool_and_the_form_still_agree(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing input: VT holds no thermostat at all for a while — the tool and the form tell the
    same start, 2, and once VT hands them over again it is the relay's 10."""
    asks_decider(monkeypatch, True)
    vt_holds(monkeypatch, True)
    valve_room(rig, "bath", 40)
    relay_room(rig, "kitchen", "off", asks=False)
    await open_house(rig, "water", None, guard=None)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    await agree(rig, 10)
    rig.zones.withdraw()
    await agree(rig, 2)
    rig.zones.hand_over()
    await agree(rig, 10)


async def test_control_keeps_reading_the_stored_wait_whatever_vt_holds_now(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Control's side is unchanged: with the limit on and a wait stored, neither VT disabling the
    relay room nor the plugin's reload changes the wait control uses (the stored number), nor the
    stored options; the tool tells the stored number too."""
    asks_decider(monkeypatch, True)
    vt_holds(monkeypatch, True)
    valve_room(rig, "bath", 40)
    relay_room(rig, "kitchen", "off", asks=False)
    await open_house(rig, "water", None, wait=5)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    assert rig.entry is not None
    stored = copy.deepcopy(dict(rig.entry.options))

    def control_wait() -> Any:
        assert rig.entry is not None
        guard = rig.entry.runtime_data.control.options.loop.control.valve_guard
        return None if guard is None else guard.wait_min

    assert control_wait() == 5
    rig.zones.stop("kitchen")
    await rig.advance(60)
    assert control_wait() == 5
    assert dict(rig.entry.options) == stored
    assert (await tool_wait(rig))["value"] == 5
    await restart_entry(rig.hass, rig.entry)
    assert control_wait() == 5
    assert dict(rig.entry.options) == stored
    told = await tool_wait(rig)
    assert (told["value"], told["default"], told["source"]) == (5, 2, "yours")
    rig.zones.hand("kitchen")
    await rig.advance(60)
    assert control_wait() == 5
    assert dict(rig.entry.options) == stored


async def test_lists_of_rooms_come_with_the_rooms_names_and_none_for_one_not_exposed(
    rig: Rig,
) -> None:
    living = "climate.fake_living"
    await lifted_house(rig, show_bath=True, **{SMALL_ROOMS: [living, BATH], FROST_KEPT: [BATH]})
    rows = settings_of(await answer(rig.hass, "settings"))
    assert rows[f"control.{SMALL_ROOMS}"]["value"] == ["set, not exposed", BATH]
    [nobody, bath] = rows[f"control.{SMALL_ROOMS}"]["value_names"]
    assert nobody is None
    assert "bath" in bath.lower()
    assert bath != BATH  # the room's name, not its ID once more
    assert rows[f"control.{FROST_KEPT}"]["value_names"] == [bath]
    assert "living" not in json.dumps(rows).lower()
    lists = {
        field.rsplit(".", 1)[-1]: row["value_names"]
        for field, row in rows.items()
        if "value_names" in row
    }
    assert set(lists) <= {
        "zones", "underfloor_zones", "convector_zones", "outside_boiler", SMALL_ROOMS, FROST_KEPT
    }  # fmt: skip
    assert "value_names" not in rows["control.valve_guard"]  # no list of rooms


@pytest.mark.parametrize(
    ("stored", "names"),
    [(None, None), ("climate.fake_bath", None), ([], []), ([7, None, ""], [None, None, None])],
)
async def test_a_list_of_rooms_of_another_shape_never_crashes_the_settings_tool(
    rig: Rig, stored: Any, names: Any
) -> None:
    await lifted_house(rig, show_bath=True)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    assert plugin_llm._rooms_named(ask, f"control.{SMALL_ROOMS}", value_names=stored) == {
        "value_names": names
    }


# --- "Journal" -----------------------------------------------------------------------------------


@pytest.mark.parametrize("language", LANGUAGES)
async def test_each_cause_of_valves_held_end_is_told_in_words_never_as_its_code(
    rig: Rig, language: str
) -> None:
    """Today the raw code comes out, as no text has that key."""
    await lifted_house(rig, show_bath=False)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts(language), "°C", ASSISTANT)
    seen = {}
    for cause in ValvesCause:
        stored = {
            "at": 1.0,
            "kind": Kind.VALVES_HELD_END.value,
            "cause": cause.value,
            "duration": 400,
            "value": 35.0,
            "threshold": 50.0,
        }
        told = plugin_llm._entry(ask, stored)
        words = told["cause_text"]
        assert words, cause
        assert words != cause.value, cause
        assert "_" not in words, (cause, words)
        assert "{" not in words, (cause, words)
        assert told["cause"] == cause.value
        seen[cause] = words
    assert len(set(seen.values())) == len(seen)  # each cause in words of its own
    for kind in (Kind.VALVES_HELD, Kind.VALVES_HELD_END):
        told = plugin_llm._entry(
            ask, {"at": 1.0, "kind": kind.value, "cause": "gremlins", "duration": 1}
        )
        assert isinstance(told["cause_text"], str)  # a cause nobody knows: no crash


async def test_the_journal_tool_says_the_least_pause_is_never_told_there(rig: Rig) -> None:
    await lifted_house(rig, show_bath=False)
    text = described(rig, "journal")
    assert "least pause" in text
    assert "never" in text[text.index("least pause") - 120 : text.index("least pause") + 160]


async def test_no_new_journal_entry_or_reason_comes_of_lifting_the_limits(rig: Rig) -> None:
    """The plan: no new reason code, no new journal entry."""
    house = await lifted_house(rig, show_bath=True)
    await house.run(10 * MINUTE)
    found = await answer(rig.hass, "journal", hours=2)
    kinds = {entry["kind"] for entry in found["entries"]}
    assert kinds <= {kind.value for kind in Kind}
    assert not [entry for entry in found["entries"] if entry["kind"].startswith("valves_held")]
    text = json.dumps(found).lower()
    for word in ("lifted", "near freezing", "frost"):
        assert word not in text, word


async def test_a_save_of_a_list_of_rooms_is_told_with_the_rooms_names_before_and_after(
    rig: Rig,
) -> None:
    living = "climate.fake_living"
    await lifted_house(rig, show_bath=True)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    assert coordinator.journal is not None
    coordinator.journal._entries.append(
        Entry(
            coordinator.data.now,
            Kind.SETTINGS,
            ("control",),
            subject="settings",
            changes=(
                Change(f"control.{SMALL_ROOMS}", None, (BATH,)),
                Change(f"control.{FROST_KEPT}", (BATH, living), (living,)),
                Change("circuits.1.outside_boiler", (), (BATH,)),
                Change("control.valve_guard", False, True),
            ),
        )
    )
    found = await answer(rig.hass, "journal", hours=1)
    [saved] = [entry for entry in found["entries"] if len(entry.get("changes", ())) == 4]
    small, kept, outside, guard = saved["changes"]
    [bath] = small["after_names"]
    assert "bath" in bath.lower()
    assert bath != BATH
    assert (small["before"], small["before_names"], small["after"]) == (None, None, [BATH])
    assert kept["before"] == [BATH, "an entity, not exposed"]
    assert (kept["before_names"], kept["after_names"]) == ([bath, None], [None])
    assert (outside["before_names"], outside["after_names"]) == ([], [bath])
    assert "before_names" not in guard
    assert "after_names" not in guard
    assert "living" not in json.dumps(found).lower()


async def test_the_names_beside_the_lists_of_rooms_are_described(rig: Rig) -> None:
    await lifted_house(rig, show_bath=False)
    assert "value_names" in described(rig, "settings")
    assert "before_names" in described(rig, "journal")
    assert "after_names" in described(rig, "journal")
