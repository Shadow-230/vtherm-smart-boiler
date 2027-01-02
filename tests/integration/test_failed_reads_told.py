"""W68 (``docs/en/development/plans/plan-w68-failed-reads.md``, W68.3, W68.4): what the assistants'
tools and the diagnostics file say of the reads that failed.

Written from the plan, not from the code. An answer a part of which failed has ``incomplete``, the
places' codes, sorted, and absent where nothing failed; the rest of the answer stands as it is. A
tool that fails whole answers an error, as before, and its place ``tool_<name>`` is in the
diagnostics' ``read_failures``. The diagnostics file has ``read_failures``, empty where nothing
failed, with a failed section the row and the rest of the file, also while the entry does not run;
no entity ID and no name of the house in it. Every answer goes through strict JSON.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import translation
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler import gateway_health
from custom_components.vtherm_smart_boiler import llm as plugin_llm
from custom_components.vtherm_smart_boiler.boiler_decider import BoilerDecider
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control import ControlUnit
from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.failed_reads import count_failed, failed_reads
from custom_components.vtherm_smart_boiler.valve_writer import ValveWriter

from .assistants_audit_support import lifted_house
from .test_control import Rig, rig  # noqa: F401
from .test_ignition_health import FAILED, LOSSES, break_the_rises_of_the_card, counted
from .test_llm import ASSISTANT, NAMES, answer, call, expose, exposure, settings_of, tools

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

SHORT = [name.removeprefix(f"{DOMAIN}__") for name in NAMES]
SECRET_ID, SECRET_NAME = "sensor.fake_secret_boiler", "Fake Secret Living"
ROW_KEYS = {"place", "error", "where", "count", "first", "last"}


# --- what every test uses ------------------------------------------------------------------------


def strict(found: Any) -> Any:
    """Every answer is plain JSON: no NaN, nothing a provider could not take."""
    json.dumps(found, allow_nan=False)
    return found


async def told(rig: Rig, tool: str, **args: Any) -> dict[str, Any]:
    return dict(strict(await answer(rig.hass, tool, **args)))


def places(rig: Rig) -> list[str]:
    return sorted({row["place"] for row in failed_reads(rig.hass).told()})


def broken(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError(f"it is broken: {SECRET_ID} of {SECRET_NAME}")


async def broken_async(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError(f"it is broken: {SECRET_ID} of {SECRET_NAME}")


def failing_texts(monkeypatch: pytest.MonkeyPatch, *categories: str) -> None:
    """Home Assistant's translations cannot be read for these categories (the tool's ``options``
    for the settings, ``issues`` for the repairs, ``entity`` for the entities'); the others are."""
    original = translation.async_get_translations

    async def reads(
        hass: HomeAssistant, language: str, category: str, *more: Any, **kw: Any
    ) -> Any:
        if category in categories:
            raise RuntimeError(f"the {category} texts are broken: {SECRET_ID}")
        return await original(hass, language, category, *more, **kw)

    monkeypatch.setattr(translation, "async_get_translations", reads)


def raise_repair(rig: Rig, key: str, **placeholders: str) -> None:
    assert rig.entry is not None
    ir.async_create_issue(
        rig.hass,
        DOMAIN,
        f"{key}_{rig.entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=key,
        translation_placeholders=placeholders or None,
    )


async def house(rig: Rig, **settings: Any) -> None:
    """A made-up house with control on, its "Control state" and the bathroom exposed, and none of
    the repairs it raised itself."""
    await lifted_house(rig, show_bath=True, **settings)
    registry = ir.async_get(rig.hass)
    for domain, issue_id in [key for key in registry.issues if key[0] == DOMAIN]:
        ir.async_delete_issue(rig.hass, domain, issue_id)


async def repairs_house(rig: Rig) -> None:
    await house(rig)
    raise_repair(rig, "rooms_held_long")
    raise_repair(rig, "room_cannot_call", room="Fake bath")


async def ignition_house(rig: Rig) -> None:
    """A gateway that reports its failed ignitions and flame losses, and a restart indicator,
    control set up; its "Control state" exposed."""
    await counted(rig, {FAILED: "40", LOSSES: "5"}, control=True, restart=True)
    await rig.advance(310)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))


def without(found: dict[str, Any], *keys: str) -> dict[str, Any]:
    return {key: value for key, value in found.items() if key not in keys}


def without_in_rooms(found: dict[str, Any], *keys: str) -> dict[str, Any]:
    return found | {"rooms": [without(room, *keys) for room in found["rooms"]]}


def worked_out(found: dict[str, Any]) -> dict[str, Any]:
    """What the settings tool tells of the values the plugin works out, by key."""
    return {row["key"]: row for row in found["worked_out"]}


# --- each part of an answer that has a guard of its own -----------------------------------------


@dataclass(frozen=True)
class Part:
    """One part of a tool's answer with its own guard: the tool and its arguments, the house, what
    makes the part fail (patched), and what the rest of the answer is without the part."""

    place: str
    tool: str
    house: Callable[[Rig], Awaitable[None]]
    breaks: Callable[[pytest.MonkeyPatch], None]
    rest: Callable[[dict[str, Any]], dict[str, Any]]
    args: dict[str, Any] | None = None


def _no_issue_registry(patched: pytest.MonkeyPatch) -> None:
    patched.setattr(plugin_llm.ir, "async_get", broken)


def _no_title_for_a_room_that_cannot_call(patched: pytest.MonkeyPatch) -> None:
    original = plugin_llm._repair_title

    def title(ask: Any, key: str, placeholders: Any) -> Any:
        if key == "room_cannot_call":
            raise KeyError(SECRET_NAME)
        return original(ask, key, placeholders)

    patched.setattr(plugin_llm, "_repair_title", title)


def _no_thresholds_to_call_from(patched: pytest.MonkeyPatch) -> None:
    patched.setattr(plugin_llm, "picked_vt_thresholds", broken)


def _no_valves_shown(patched: pytest.MonkeyPatch) -> None:
    patched.setattr(ValveWriter, "shown", property(broken))


def _no_vt_thresholds(patched: pytest.MonkeyPatch) -> None:
    patched.setattr(plugin_llm, "read_vt_thresholds", broken)


def _no_control_values(patched: pytest.MonkeyPatch) -> None:
    patched.setattr(SmartBoilerCoordinator, "control_now", broken)


def _no_restarts(patched: pytest.MonkeyPatch) -> None:
    patched.setattr(gateway_health, "totals", broken)


PARTS = [
    pytest.param(
        Part(
            "repairs",
            "alarms",
            repairs_house,
            _no_issue_registry,
            lambda found: without(found, "repairs"),
        ),
        id="repairs",
    ),
    pytest.param(
        Part(
            "repair_titles",
            "alarms",
            repairs_house,
            _no_title_for_a_room_that_cannot_call,
            lambda found: without(found, "repairs"),
        ),
        id="repair_titles",
    ),
    pytest.param(
        Part(
            "rooms_call_alone",
            "rooms",
            house,
            _no_thresholds_to_call_from,
            lambda found: without_in_rooms(found, "can_call_alone", "can_call_alone_from_percent"),
        ),
        id="rooms_call_alone",
    ),
    pytest.param(
        Part(
            "held_valves_shown",
            "rooms",
            house,
            _no_valves_shown,
            lambda found: without_in_rooms(found, "held_open"),
        ),
        id="held_valves_shown",
    ),
    pytest.param(
        Part(
            "vt_thresholds",
            "settings",
            house,
            _no_vt_thresholds,
            lambda found: without(found, "worked_out"),
            {"group": "worked_out"},
        ),
        id="vt_thresholds",
    ),
    pytest.param(
        Part(
            "control_values",
            "settings",
            house,
            _no_control_values,
            lambda found: without(found, "worked_out"),
            {"group": "worked_out"},
        ),
        id="control_values",
    ),
    pytest.param(
        Part(
            "interface_restarts",
            "boiler_status",
            ignition_house,
            _no_restarts,
            lambda found: without(found, "gateway_health"),
        ),
        id="interface_restarts",
    ),
    pytest.param(
        Part(
            "ignition_counts",
            "boiler_status",
            ignition_house,
            break_the_rises_of_the_card,
            lambda found: without(found, "ignition_health"),
        ),
        id="ignition_counts",
    ),
]


@pytest.mark.parametrize("part", PARTS)
async def test_a_part_that_failed_is_named_and_the_rest_of_the_answer_stands(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, part: Part
) -> None:
    await part.house(rig)
    args = part.args or {}
    healthy = await told(rig, part.tool, **args)
    assert "incomplete" not in healthy
    assert await told(rig, part.tool, **args) == healthy  # the same again: nothing else moves
    with monkeypatch.context() as patched:
        part.breaks(patched)
        hurt = await told(rig, part.tool, **args)
        assert hurt.pop("incomplete") == [part.place]
        assert part.rest(hurt) == part.rest(healthy)
        assert set(hurt) == set(healthy)
        again = await told(rig, part.tool, **args)  # still failing: named again, not once only
        assert again.pop("incomplete") == [part.place]
        assert places(rig) == [part.place]
    healed = await told(rig, part.tool, **args)  # it works again: the next answer has none
    assert healed == healthy
    assert "incomplete" not in healed


@pytest.mark.parametrize("part", PARTS)
async def test_a_part_that_failed_is_in_the_diagnostics_with_no_name_and_no_text(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, part: Part
) -> None:
    await part.house(rig)
    assert rig.entry is not None
    args = part.args or {}
    before = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert before["read_failures"] == []
    with monkeypatch.context() as patched:
        part.breaks(patched)
        await told(rig, part.tool, **args)
        await told(rig, part.tool, **args)
    found = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    json.dumps(found, allow_nan=False)
    mine = [row for row in found["read_failures"] if row["place"] == part.place]
    assert mine, found["read_failures"]
    assert sum(row["count"] for row in mine) >= 2, [row["where"] for row in mine]
    for row in mine:
        assert set(row) == ROW_KEYS
        assert row["where"] is None or row["where"].split(":")[0].endswith(".py")
    text = json.dumps(found["read_failures"])
    for secret in (SECRET_ID, SECRET_NAME, "fake_bath", "Fake bath", "broken"):
        assert secret not in text, secret


# --- the words: the codes stand in their place -------------------------------------------------


async def test_settings_words_that_cannot_be_read_are_named_in_the_settings_and_the_journal_tools(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig)
    healthy = {name: await told(rig, name) for name in ("settings", "journal")}
    with monkeypatch.context() as patched:
        failing_texts(patched, "options")
        hurt = {name: await told(rig, name) for name in ("settings", "journal")}
        # The tools that do not name a setting do not ask for the settings' words.
        others = [await told(rig, name) for name in ("alarms", "rooms", "burner", "hot_water")]
    assert {name: found.pop("incomplete") for name, found in hurt.items()} == {
        "settings": ["settings_texts"],
        "journal": ["settings_texts"],
    }
    assert all("incomplete" not in found for found in others)
    assert set(hurt["settings"]) == set(healthy["settings"])
    assert [g["group"] for g in hurt["settings"]["groups"]] == [
        g["group"] for g in healthy["settings"]["groups"]
    ]
    assert {name: await told(rig, name) for name in ("settings", "journal")} == healthy


DEFAULT_FIELD = "control.curve.shift"  # a setting not stored, told at its default


def applies_fails_for(patched: pytest.MonkeyPatch, *fields: str) -> None:
    """Whether the setting is in force cannot be read for these fields (the others are)."""
    original = plugin_llm._applies

    def applies(options: Any, setting: Any, view: Any = None) -> bool:
        if setting.field in fields:
            raise KeyError(f"{SECRET_ID} of {SECRET_NAME}")
        return bool(original(options, setting, view))

    patched.setattr(plugin_llm, "_applies", applies)


async def test_a_setting_whose_default_cannot_be_told_is_named_and_the_others_stand(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    await house(rig)
    healthy = await told(rig, "settings")
    assert "incomplete" not in healthy
    rows = settings_of(healthy)
    assert rows[DEFAULT_FIELD]["source"] == "default"
    caplog.set_level(logging.DEBUG)
    with monkeypatch.context() as patched:
        applies_fails_for(patched, DEFAULT_FIELD)
        hurt = await told(rig, "settings")
        again = await told(rig, "settings")
    assert hurt["incomplete"] == ["settings_defaults"]
    assert again["incomplete"] == ["settings_defaults"]
    left = settings_of(hurt)
    assert DEFAULT_FIELD not in left  # not claimed as in force
    assert left == {name: row for name, row in rows.items() if name != DEFAULT_FIELD}
    assert without(hurt, "incomplete", "groups") == without(healthy, "groups")
    assert SECRET_ID not in json.dumps(hurt)
    logged = [r for r in caplog.records if "is in force could not be read" in r.getMessage()]
    assert [r.levelno for r in logged] == [logging.ERROR, logging.DEBUG]  # told once, with trace
    assert logged[0].exc_info is not None
    assert logged[0].exc_info[0] is KeyError
    assert places(rig) == ["settings_defaults"]
    healed = await told(rig, "settings")  # the next good answer has none
    assert healed == healthy
    assert not failed_reads(rig.hass).failing("settings_defaults")


async def test_several_settings_that_cannot_be_read_are_one_code_and_each_is_counted(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig)
    healthy = await told(rig, "settings")
    rows = settings_of(healthy)
    by_default = [
        name
        for name, row in rows.items()
        if row.get("source") == "default" and not name.startswith("circuits.")
    ]  # a circuit's default is worked out by a rule of its own
    assert len(by_default) >= 3
    broken_ones = tuple(by_default[:3])
    with monkeypatch.context() as patched:
        applies_fails_for(patched, *broken_ones)
        hurt = await told(rig, "settings")
    assert hurt["incomplete"] == ["settings_defaults"]
    assert set(rows) - set(settings_of(hurt)) == set(broken_ones)
    [row] = [r for r in failed_reads(rig.hass).told() if r["place"] == "settings_defaults"]
    assert row["count"] == 3
    assert row["error"] == "KeyError"


async def test_settings_stored_are_still_told_where_no_default_can_be_read(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whether a default is in force cannot be read for any setting: the stored ones stand, no
    default is made up, and the answer says so."""
    await house(rig)
    healthy = await told(rig, "settings")
    rows = settings_of(healthy)
    yours = {name for name, row in rows.items() if row.get("source") == "yours"}
    assert yours
    with monkeypatch.context() as patched:
        applies_fails_for(patched, *plugin_llm.SETTING_BY_FIELD)
        hurt = await told(rig, "settings")
    assert hurt["incomplete"] == ["settings_defaults"]
    left = settings_of(hurt)
    assert yours <= {name for name, row in left.items() if row.get("source") == "yours"}
    # A default of a circuit is worked out by its own rule, not by this one: it stands; none of
    # the others is made up.
    assert {name for name, row in left.items() if row.get("source") == "default"} <= {
        name for name in rows if name.startswith("circuits.")
    }


async def test_only_the_settings_tool_reads_the_defaults_and_names_the_code(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig)
    with monkeypatch.context() as patched:
        applies_fails_for(patched, DEFAULT_FIELD)
        for name in SHORT:
            if name == "settings":
                continue
            assert "settings_defaults" not in (await told(rig, name)).get("incomplete", []), name


async def test_stored_options_of_a_shape_that_makes_the_rule_raise_are_named_not_a_crash(
    rig: Rig, caplog: pytest.LogCaptureFixture
) -> None:
    """A control path stored as a list (unhashable) is a shape the forms' rules cannot read: the
    answer is still made, says ``settings_defaults`` could not be read, and no default of a
    setting that depends on the path is told as in force."""
    from custom_components.vtherm_smart_boiler.panel import page_texts

    await house(rig)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts("en"), "°C", ASSISTANT)
    options = {
        **coordinator.config_entry.options,
        "control": {"write_path": [], "control_path": {}},
    }
    groups = plugin_llm._setting_groups(ask, options)  # no exception
    json.dumps(groups, allow_nan=False)
    assert failed_reads(rig.hass).failing("settings_defaults")
    rows = settings_of({"groups": groups})
    assert rows["control.write_path"]["source"] == "yours"  # what is stored is told as it is
    errors = [
        r
        for r in caplog.records
        if r.levelno == logging.ERROR and "in force could not" in r.message
    ]
    assert len(errors) == 1  # told once, however many settings hit it


async def test_repair_words_that_cannot_be_read_are_named_and_each_repair_is_told_by_its_key(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await repairs_house(rig)
    healthy = await told(rig, "alarms")
    with monkeypatch.context() as patched:
        failing_texts(patched, "issues")
        hurt = await told(rig, "alarms")
    assert hurt.pop("incomplete") == ["repairs_texts"]
    assert sorted(item["key"] for item in hurt["repairs"]) == [
        "room_cannot_call",
        "rooms_held_long",
    ]
    assert sorted(item["key"] for item in healthy["repairs"]) == sorted(
        item["key"] for item in hurt["repairs"]
    )
    assert "bath" not in json.dumps(hurt["repairs"]).lower()
    assert without(hurt, "repairs") == without(healthy, "repairs")
    assert "incomplete" not in await told(rig, "alarms")


async def test_entity_words_not_read_at_the_start_are_named_by_every_tool_until_they_are(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as patched:
        failing_texts(patched, "entity")
        await house(rig)
    assert places(rig) == ["entity_texts"]
    for name in SHORT:
        found = await told(rig, name)
        assert found["incomplete"] == ["entity_texts"], name
    # The plugin reloaded with its words readable again: every answer is whole.
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert not failed_reads(rig.hass).failing("entity_texts")
    for name in SHORT:
        assert "incomplete" not in await told(rig, name), name
    diagnostics = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert [row["place"] for row in diagnostics["read_failures"]] == ["entity_texts"]  # the history


async def test_two_parts_that_failed_are_both_named_sorted_by_their_codes(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig)
    healthy = await told(rig, "rooms")
    with monkeypatch.context() as patched:
        _no_thresholds_to_call_from(patched)
        _no_valves_shown(patched)
        hurt = await told(rig, "rooms")
    assert hurt.pop("incomplete") == ["held_valves_shown", "rooms_call_alone"]
    assert hurt == without_in_rooms(healthy, "held_open") | {
        "rooms": [room | {"held_open": None} for room in hurt["rooms"]]
    }
    assert all(room["held_open"] is None for room in hurt["rooms"])


# --- W68: what went wrong in control's own steps, told by the status tool only --------------------


def broken_step(patched: pytest.MonkeyPatch) -> None:
    """Control's step fails from now on (the unit hands back and reports it)."""
    patched.setattr(control_module, "loop_step", broken)


def no_valve_following(patched: pytest.MonkeyPatch) -> None:
    """The valve writer cannot be followed: control goes on, the valves it holds are not known."""
    patched.setattr(ValveWriter, "follow", broken)


def others_than_status() -> list[str]:
    return [name for name in SHORT if name != "boiler_status"]


async def codes_in(rig: Rig, names: list[str]) -> dict[str, list[str]]:
    """What ``incomplete`` holds in each tool's answer (empty where it has none)."""
    return {name: (await told(rig, name)).get("incomplete", []) for name in names}


async def test_a_failed_control_step_makes_only_the_status_answer_incomplete_until_a_step_works(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig)
    await rig.advance(60)
    assert "incomplete" not in await told(rig, "boiler_status")
    with monkeypatch.context() as patched:
        broken_step(patched)
        await rig.advance(60)
        found = await told(rig, "boiler_status")
        assert found["incomplete"] == ["control_step"]  # one code, however often it failed
        await rig.advance(60)
        assert (await told(rig, "boiler_status"))["incomplete"] == ["control_step"]
        # The other tools' answers do not get it, whatever else they say.
        for name, codes in (await codes_in(rig, others_than_status())).items():
            assert "control_step" not in codes, name
    assert failed_reads(rig.hass).failing("control_step")
    # A step that works again: the next answer is whole (the error's latch is a matter of its own).
    await rig.advance(60)
    assert not failed_reads(rig.hass).failing("control_step")
    assert "incomplete" not in await told(rig, "boiler_status")
    rows = [row for row in failed_reads(rig.hass).told() if row["place"] == "control_step"]
    assert rows
    assert rows[0]["count"] >= 2  # what happened stays in the list


async def test_a_control_step_that_works_never_makes_the_status_answer_incomplete(
    rig: Rig,
) -> None:
    await house(rig)
    for _ in range(3):
        await rig.advance(60)
        assert "incomplete" not in await told(rig, "boiler_status")
    assert places(rig) == []


async def test_a_valve_writer_that_cannot_be_followed_makes_only_the_status_answer_incomplete(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig)
    await rig.advance(60)
    with monkeypatch.context() as patched:
        no_valve_following(patched)
        await rig.advance(60)
        found = await told(rig, "boiler_status")
        assert found["incomplete"] == ["held_valves"]
        blockers = rig.state("sensor", "control_state").attributes["blockers"]
        assert "control_error" not in blockers  # control itself goes on
        for name, codes in (await codes_in(rig, others_than_status())).items():
            assert "held_valves" not in codes, name
    await rig.advance(60)  # it can be followed again
    assert not failed_reads(rig.hass).failing("held_valves")
    assert "incomplete" not in await told(rig, "boiler_status")


async def test_both_in_the_status_answer_come_sorted_together_with_a_failure_inside_it(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await ignition_house(rig)
    healthy = await told(rig, "boiler_status")
    assert "incomplete" not in healthy
    with monkeypatch.context() as patched:
        broken_step(patched)
        no_valve_following(patched)
        await rig.advance(60)
        break_the_rises_of_the_card(patched)  # a part of the answer itself fails too
        found = await told(rig, "boiler_status")
        assert found["incomplete"] == ["control_step", "held_valves", "ignition_counts"]
        assert found["incomplete"] == sorted(found["incomplete"])
        assert SECRET_ID not in json.dumps(found)
    await rig.advance(120)
    after = await told(rig, "boiler_status")
    assert "incomplete" not in after


# --- nothing failing, and what is not of this answer -------------------------------------------


@pytest.mark.parametrize("name", SHORT)
async def test_with_nothing_failing_no_tool_has_incomplete(rig: Rig, name: str) -> None:
    await house(rig)
    assert failed_reads(rig.hass).told() == []
    found = await told(rig, name)
    assert "incomplete" not in found


async def test_every_tool_says_in_its_description_that_an_answer_may_be_incomplete(
    rig: Rig,
) -> None:
    await house(rig)
    found = tools(rig.hass)
    assert sorted(found) == sorted(NAMES)
    for name, tool in found.items():
        assert "incomplete" in (tool.description or ""), name
        assert "read_failures" in (tool.description or ""), name


async def test_a_failure_earlier_and_outside_this_answer_is_not_in_its_incomplete(
    rig: Rig,
) -> None:
    await house(rig)
    try:
        raise OSError(SECRET_ID)
    except OSError:
        count_failed(rig.hass, "journal")  # the journal failed, some time before
        count_failed(rig.hass, "advice")
    assert failed_reads(rig.hass).failing("journal")  # and still does: that is no matter here
    for name in SHORT:
        assert "incomplete" not in await told(rig, name), name
    assert places(rig) == ["advice", "journal"]


async def test_a_failure_in_another_tools_answer_is_not_told_by_the_next_tool(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig)
    with monkeypatch.context() as patched:
        _no_valves_shown(patched)
        assert (await told(rig, "rooms"))["incomplete"] == ["held_valves_shown"]
        assert "incomplete" not in await told(rig, "alarms")
        assert "incomplete" not in await told(rig, "boiler_status")
        assert (await told(rig, "rooms"))["incomplete"] == ["held_valves_shown"]


async def test_incomplete_is_a_list_of_the_places_codes_and_nothing_else(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig)
    with monkeypatch.context() as patched:
        _no_valves_shown(patched)
        found = await told(rig, "rooms")
    assert isinstance(found["incomplete"], list)
    assert all(isinstance(code, str) and code.isidentifier() for code in found["incomplete"])
    assert SECRET_ID not in json.dumps(found)
    assert "broken" not in json.dumps(found)


# --- a tool that fails whole ----------------------------------------------------------------------


@pytest.mark.parametrize("name", SHORT)
async def test_a_tool_that_fails_whole_answers_its_error_and_its_place_is_in_the_diagnostics(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, name: str, caplog: pytest.LogCaptureFixture
) -> None:
    await house(rig)
    tool = tools(rig.hass)[f"{DOMAIN}__{name}"]
    caplog.set_level(logging.DEBUG)
    with monkeypatch.context() as patched:
        patched.setattr(type(tool), "answer", broken)
        first = await call(rig.hass, name)
        second = await call(rig.hass, name)
    for result in (first, second):
        assert result.error is True
        assert result.data["error"] == plugin_llm.FAILED
        assert "incomplete" not in result.data
        assert SECRET_ID not in json.dumps(result.data)
        assert SECRET_NAME not in json.dumps(result.data)
    assert places(rig) == [f"tool_{name}"]
    assert rig.entry is not None
    found = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    [row] = found["read_failures"]
    assert (row["place"], row["error"], row["count"]) == (f"tool_{name}", "RuntimeError", 2)
    assert SECRET_ID not in json.dumps(found["read_failures"])
    # Logged as an error with its trace once, then for debugging.
    ours = [r for r in caplog.records if r.name == plugin_llm.__name__ and "failed" in r.message]
    assert [r.levelno for r in ours] == [logging.ERROR, logging.DEBUG]
    assert all(r.exc_info is not None for r in ours)
    # Whole again: the next answer is as it was, with no incomplete.
    assert "incomplete" not in await told(rig, name)
    assert not failed_reads(rig.hass).failing(f"tool_{name}")


async def test_a_tool_that_fails_whole_after_a_part_failed_tells_the_error_only(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig)
    tool = tools(rig.hass)[f"{DOMAIN}__rooms"]
    with monkeypatch.context() as patched:
        _no_valves_shown(patched)
        assert "incomplete" in await told(rig, "rooms")
    with monkeypatch.context() as patched:
        patched.setattr(type(tool), "answer", broken)
        result = await call(rig.hass, "rooms")
    assert result.error is True
    assert set(result.data) == {"error", "message"}


@pytest.mark.parametrize("name", SHORT)
async def test_a_tool_of_an_entry_that_stopped_answers_as_before_and_counts_no_failure(
    rig: Rig, name: str
) -> None:
    """Not running is no failed read: the answer is the error it always was."""
    await house(rig)
    found = tools(rig.hass)[f"{DOMAIN}__{name}"]
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    result = await found.async_call(
        rig.hass,
        plugin_llm.ha_llm.ToolInput(tool_name=found.name, tool_args={}),
        plugin_llm.ha_llm.LLMContext(
            platform="test", context=None, language="en", assistant="conversation", device_id=None
        ),
    )
    assert result.error is True
    assert result.data["error"] == plugin_llm.NOT_RUNNING
    assert failed_reads(rig.hass).told() == []


# --- the diagnostics file -----------------------------------------------------------------------


async def test_a_healthy_house_has_an_empty_list_of_read_failures(rig: Rig) -> None:
    await house(rig)
    assert rig.entry is not None
    found = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert found["read_failures"] == []
    json.dumps(found, allow_nan=False)


def _no_outdoor_watch(patched: pytest.MonkeyPatch) -> None:
    patched.setattr(SmartBoilerCoordinator, "outdoor_finding", property(broken), raising=False)


def _no_valve_guard(patched: pytest.MonkeyPatch) -> None:
    patched.setattr(ControlUnit, "lock_told", property(broken))


def _no_decider(patched: pytest.MonkeyPatch) -> None:
    patched.setattr(BoilerDecider, "would_call", property(broken))


SECTIONS = [
    pytest.param(
        "diagnostics_outdoor_sensor", _no_outdoor_watch, ("outdoor_silence",), id="outdoor_sensor"
    ),
    pytest.param(
        "diagnostics_valve_guard", _no_valve_guard, ("control", "valve_guard"), id="guard"
    ),
    pytest.param(
        "diagnostics_decider", _no_decider, ("control", "valve_guard", "decider"), id="decider"
    ),
    pytest.param(
        "diagnostics_held_valves", _no_valves_shown, ("control", "valve_hold"), id="held_valves"
    ),
]


def at(found: dict[str, Any], path: tuple[str, ...]) -> Any:
    for key in path:
        found = found[key]
    return found


@pytest.mark.parametrize(("place", "breaks", "path"), SECTIONS)
async def test_a_section_that_failed_says_so_has_its_row_and_leaves_the_rest_of_the_file(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, place: str, breaks: Callable[..., None], path: Any
) -> None:
    await house(rig)
    assert rig.entry is not None
    healthy = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert healthy["read_failures"] == []
    with monkeypatch.context() as patched:
        breaks(patched)
        hurt = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
        again = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    json.dumps(hurt, allow_nan=False)
    assert "failed" in json.dumps(at(hurt, path)) or at(hurt, path) is None
    [row] = hurt["read_failures"]
    assert row["place"] == place
    assert set(row) == ROW_KEYS
    assert row["count"] == 1
    assert again["read_failures"][0]["count"] == 2
    assert SECRET_ID not in json.dumps(hurt)  # the error's text is nowhere in the file
    assert set(hurt) == set(healthy)  # the rest of the file is there
    assert at(hurt, ("options",)) == at(healthy, ("options",))
    assert hurt["zones"].keys() == healthy["zones"].keys()
    healed = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert healed["read_failures"][0]["count"] == 2  # what happened stays told
    assert at(healed, path) == at(healthy, path)  # and the section is whole again


async def test_a_file_of_an_entry_that_does_not_run_has_the_list_too(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", options={"signals": {}})
    entry.add_to_hass(hass)
    found = await async_get_config_entry_diagnostics(hass, entry)
    assert found["state"] == "not_loaded"
    assert found["read_failures"] == []
    try:
        raise OSError(SECRET_ID)
    except OSError:
        count_failed(hass, "stored_data")
    found = await async_get_config_entry_diagnostics(hass, entry)
    [row] = found["read_failures"]
    assert (row["place"], row["error"], row["count"]) == ("stored_data", "OSError", 1)
    assert SECRET_ID not in json.dumps(found)


async def test_a_file_of_an_entry_that_does_not_run_and_cannot_read_its_store_says_so_in_a_row(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    from custom_components.vtherm_smart_boiler import diagnostics

    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", options={"signals": {}})
    entry.add_to_hass(hass)
    monkeypatch.setattr(diagnostics, "async_read_control_state", broken_async)
    found = await async_get_config_entry_diagnostics(hass, entry)
    json.dumps(found, allow_nan=False)
    assert found["control_readable"] is False
    assert found["control_state"] == {}
    [row] = found["read_failures"]
    assert row["place"] == "diagnostics_control_state"
    assert SECRET_ID not in json.dumps(found)
    again = await async_get_config_entry_diagnostics(hass, entry)
    assert again["read_failures"][0]["count"] == 2


async def test_a_file_of_an_entry_that_does_not_run_logs_an_error_again_after_its_store_was_read(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """``diagnostics_control_state`` is marked as worked once the store was read: a later failure
    is logged at ERROR with its trace again, not for debugging only."""
    from custom_components.vtherm_smart_boiler import diagnostics

    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", options={"signals": {}})
    entry.add_to_hass(hass)
    caplog.set_level(logging.DEBUG)

    def levels() -> list[int]:
        return [
            record.levelno
            for record in caplog.records
            if "stored control state for the diagnostics" in record.getMessage()
        ]

    with monkeypatch.context() as patched:
        patched.setattr(diagnostics, "async_read_control_state", broken_async)
        await async_get_config_entry_diagnostics(hass, entry)
        await async_get_config_entry_diagnostics(hass, entry)
    assert levels() == [logging.ERROR, logging.DEBUG]
    assert failed_reads(hass).failing("diagnostics_control_state")
    found = await async_get_config_entry_diagnostics(hass, entry)  # the store reads again
    assert found["control_readable"] is not None
    assert not failed_reads(hass).failing("diagnostics_control_state")
    with monkeypatch.context() as patched:
        patched.setattr(diagnostics, "async_read_control_state", broken_async)
        again = await async_get_config_entry_diagnostics(hass, entry)
    assert levels() == [logging.ERROR, logging.DEBUG, logging.ERROR]
    error = [r for r in caplog.records if r.levelno == logging.ERROR and r.exc_info]
    assert len(error) == 2  # each with its trace
    assert again["read_failures"][0]["count"] == 3  # the history of the run stays told
    assert SECRET_ID not in json.dumps(again)


async def test_the_failures_of_the_run_are_in_the_file_of_an_entry_that_stopped_running(
    rig: Rig,
) -> None:
    """A failure of the run stays told after the entry is unloaded: the list is the run's."""
    await house(rig)
    assert rig.entry is not None
    try:
        raise OSError(SECRET_ID)
    except OSError:
        count_failed(rig.hass, "journal")
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    found = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert [row["place"] for row in found["read_failures"]] == ["journal"]
    assert SECRET_ID not in json.dumps(found)


async def test_no_entity_id_and_no_name_of_the_house_is_anywhere_in_the_failures(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The errors' texts hold the entity's ID and a name: the file's ``read_failures`` holds
    neither, whichever part failed, and its codes are the plan's."""
    await repairs_house(rig)
    assert rig.entry is not None
    with monkeypatch.context() as patched:
        _no_issue_registry(patched)
        _no_valves_shown(patched)
        _no_valve_guard(patched)
        failing_texts(patched, "options")
        for name in SHORT:
            await call(rig.hass, name)
        await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    found = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    failures = found["read_failures"]
    assert len(failures) >= 4
    text = json.dumps(failures).lower()
    for needle in (
        SECRET_ID,
        SECRET_NAME,
        "fake",
        "climate.",
        "sensor.",
        "binary_sensor.",
        "number.",
    ):
        assert needle.lower() not in text, needle
    assert all(set(row) == ROW_KEYS for row in failures)
    assert all(row["place"].replace("_", "").isalpha() for row in failures)
