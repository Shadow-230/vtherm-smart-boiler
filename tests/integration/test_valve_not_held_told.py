"""W68 (``docs/en/development/plans/plan-w68-failed-reads.md``, W68.5): what the assistants' status
tool and the diagnostics file tell of why a valve was not kept open.

Written from the plan, not from the code. The status tool's ``control.hold_last_valves`` has
``not_held_count``, always the whole count, and ``not_held``: each valve VT closed itself with the
room and the valve, each named only where its own entity is exposed to the assistant, the cause's
code and its words in Home Assistant's language (English and Polish), never the bare code, and when.
The diagnostics file has it under ``control.valve_hold.not_held``, redacted, also for a room and a
valve that are gone. Nothing is told while the option is off. Every answer goes through strict JSON.

Everything of the plugin's is real, the writer of valves too; VT is played (``valve_hold_support``).
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import math
from typing import Any

import pytest
from homeassistant.helpers.json import json_bytes

from custom_components.vtherm_smart_boiler.core.valve_hold import Cause
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.failed_reads import failed_reads
from custom_components.vtherm_smart_boiler.panel import page_texts
from custom_components.vtherm_smart_boiler.valve_writer import NotHeld, ValveWriter

from .test_control import Rig, rig  # noqa: F401
from .test_llm import call, expose
from .test_valve_hold_told import (
    GONE_ROOM,
    GONE_VALVE,
    a_time,
    assisted,
    dumped,
    nothing_personal,
    told,
)
from .test_valve_not_held import NOT_BEGUN
from .valve_hold_support import (
    ROOM,
    SWITCH,
    VALVE,
    heats,
    regulated,
    running,
    vt14,  # noqa: F401
    vt_asks,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "vt14")

NOT_HELD_KEYS = {"room", "valve", "cause", "cause_text", "at"}
DUMPED_KEYS = {"room", "valve", "cause", "at"}
WINDOW = "binary_sensor.fake_living_window"


async def window_closing(rig: Rig) -> None:
    """The option on, the boiler burning for the room, its window opened, and VT closes its valve:
    the plugin does not keep it open."""
    await heats(rig, **{SWITCH: True})
    rig.hass.states.async_set(WINDOW, "on")
    await rig.advance(10)
    assert await vt_asks(rig, 0) is None  # VT writes it
    assert rig.entry is not None
    assert [kept.cause for kept in rig.entry.runtime_data.valve_writer.not_held] == [Cause.WINDOW]


def reasons(monkeypatch: pytest.MonkeyPatch, *found: NotHeld) -> None:
    """The writer's reasons, as the test gives them."""
    monkeypatch.setattr(ValveWriter, "not_held", property(lambda _writer: tuple(found)))


def dump_of(result: dict[str, Any]) -> dict[str, Any]:
    found = result["control"]["valve_hold"]
    assert isinstance(found, dict)
    return found


# --- the status tool ---------------------------------------------------------------------------


async def test_a_house_with_no_closing_of_vt_to_tell_has_none_and_a_count_of_nought(
    rig: Rig,
) -> None:
    await heats(rig, **{SWITCH: True})
    await assisted(rig)
    found = await told(rig)
    assert (found["not_held_count"], found["not_held"]) == (0, [])


@pytest.mark.parametrize("valve_exposed", [False, True])
@pytest.mark.parametrize("room_exposed", [False, True])
async def test_a_closing_of_vt_is_told_with_the_cause_in_words_and_each_name_only_where_exposed(
    rig: Rig, room_exposed: bool, valve_exposed: bool
) -> None:
    await window_closing(rig)
    await assisted(rig)
    expose(rig.hass, ROOM, room_exposed)
    expose(rig.hass, VALVE, valve_exposed)
    found = await told(rig)
    assert found["not_held_count"] == 1
    [one] = found["not_held"]
    assert set(one) == NOT_HELD_KEYS
    assert bool(one["room"]) is room_exposed
    assert bool(one["valve"]) is valve_exposed
    if not room_exposed:
        assert one["room"] is None
        assert ROOM not in json.dumps(found)
    if not valve_exposed:
        assert one["valve"] is None
        assert VALVE not in json.dumps(found)
    assert one["cause"] == "window"
    assert one["cause_text"] == page_texts("en")["journal.valve_hold_end_window"]
    assert a_time(one["at"])
    assert found["held_count"] == 0  # not held: it is not in the list of the held


async def test_the_words_come_in_the_language_of_home_assistant(rig: Rig) -> None:
    await window_closing(rig)
    await assisted(rig)
    english = (await told(rig))["not_held"][0]["cause_text"]
    rig.hass.config.language = "pl"
    polish = (await told(rig))["not_held"][0]["cause_text"]
    assert english
    assert polish
    assert polish != english
    assert polish == page_texts("pl")["journal.valve_hold_end_window"]


async def test_with_the_option_off_nothing_is_told(rig: Rig) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: False})
    await rig.advance(120)
    rig.hass.states.async_set(WINDOW, "on")
    await rig.advance(10)
    assert await vt_asks(rig, 60) is None
    assert await vt_asks(rig, 0) is None
    await assisted(rig)
    found = await told(rig)
    assert (found["on"], found["not_held_count"], found["not_held"]) == (False, 0, [])


async def test_a_reason_told_is_gone_once_the_option_goes_off_in_the_setting(rig: Rig) -> None:
    await window_closing(rig)
    assert rig.entry is not None
    rig.hass.config_entries.async_update_entry(
        rig.entry,
        options=rig.entry.options | {"control": rig.entry.options["control"] | {SWITCH: False}},
    )
    await rig.hass.async_block_till_done()
    await assisted(rig)
    found = await told(rig)
    assert (found["on"], found["not_held_count"], found["not_held"]) == (False, 0, [])


async def test_the_count_is_the_whole_count_and_each_entry_has_its_own_names(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: True})
    await assisted(rig)
    expose(rig.hass, ROOM)
    expose(rig.hass, VALVE)
    stored = (
        NotHeld(ROOM, VALVE, Cause.TOO_WARM, 1_800_000_000.0),
        NotHeld(GONE_ROOM, GONE_VALVE, Cause.ROOM_OFF, 1_800_000_100.0),
        NotHeld(ROOM, "number.another_valve", Cause.NO_RUN, 1_800_000_200.0),
    )
    reasons(monkeypatch, *stored)
    found = await told(rig)
    assert found["not_held_count"] == 3
    assert [one["cause"] for one in found["not_held"]] == ["too_warm", "room_off", "no_run"]
    assert len(found["not_held"]) == found["not_held_count"]
    first, gone, last = found["not_held"]
    assert first["room"]
    assert first["valve"]
    assert (gone["room"], gone["valve"]) == (None, None)  # not exposed, and not in the house
    assert last["room"]
    assert last["valve"] is None  # the room is exposed, this valve is not
    assert GONE_ROOM not in json.dumps(found)
    assert GONE_VALVE not in json.dumps(found)


@pytest.mark.parametrize("language", ["en", "pl"])
async def test_every_cause_that_can_keep_a_hold_from_beginning_has_words_and_never_the_bare_code(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, language: str
) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: True})
    await assisted(rig)
    reasons(monkeypatch, *(NotHeld(ROOM, VALVE, cause, 1.0) for cause in NOT_BEGUN))
    rig.hass.config.language = language
    found = await told(rig)
    assert found["not_held_count"] == len(NOT_BEGUN)
    for cause, one in zip(NOT_BEGUN, found["not_held"], strict=True):
        assert one["cause"] == cause.value
        words = one["cause_text"]
        assert isinstance(words, str), cause
        assert len(words.split()) >= 3, (cause, words)
        assert words != cause.value, (cause, words)  # no bare code in place of words
        assert "_" not in words, (cause, words)
    assert len({one["cause_text"] for one in found["not_held"]}) == len(NOT_BEGUN)  # each its own


def test_the_words_of_the_two_languages_have_the_same_causes_and_differ() -> None:
    english, polish = page_texts("en"), page_texts("pl")
    for cause in NOT_BEGUN:
        keys = [
            key
            for key in (
                f"journal.valve_not_held_{cause.value}",
                f"journal.valve_hold_end_{cause.value}",
            )
            if key in english
        ]
        assert keys, cause
        assert keys[0] in polish, cause
        assert english[keys[0]].strip() != polish[keys[0]].strip(), cause
        assert polish[keys[0]].strip(), cause


@pytest.mark.parametrize("at", [math.nan, math.inf, -math.inf, -1.0, 0.0])
async def test_a_moment_that_is_no_moment_is_told_as_none_and_the_answer_stays_strict_json(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, at: float
) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: True})
    await assisted(rig)
    reasons(monkeypatch, NotHeld(ROOM, VALVE, Cause.WINDOW, at))
    found = await told(rig)  # strict JSON inside
    [one] = found["not_held"]
    assert one["at"] is None or a_time(one["at"])
    if not math.isfinite(at):
        assert one["at"] is None


async def test_a_reason_of_a_room_and_a_valve_gone_is_counted_and_names_neither(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: True})
    await assisted(rig)
    expose(rig.hass, GONE_ROOM)  # exposed, though it is in no state and no registry
    expose(rig.hass, GONE_VALVE)
    reasons(monkeypatch, NotHeld(GONE_ROOM, GONE_VALVE, Cause.ROOM_OFF, 1_800_000_000.0))
    found = await told(rig)
    assert found["not_held_count"] == 1
    [one] = found["not_held"]
    assert set(one) == NOT_HELD_KEYS
    assert one["cause"] == "room_off"
    assert one["cause_text"]


async def test_a_writer_that_cannot_tell_its_reasons_leaves_the_rest_of_the_answer(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The reasons are not known, and ``incomplete`` says so; the rest of the answer stands."""

    def broken(_writer: ValveWriter) -> tuple[NotHeld, ...]:
        raise RuntimeError("the reasons cannot be read")

    regulated(rig)
    await running(rig, **{SWITCH: True})
    await assisted(rig)
    before = await call(rig.hass, "boiler_status")
    assert before.data["control"]["hold_last_valves"]["not_held_count"] == 0
    assert "incomplete" not in before.data
    with monkeypatch.context() as patch:
        patch.setattr(ValveWriter, "not_held", property(broken))
        result = await call(rig.hass, "boiler_status")
    assert not result.error
    assert result.data["incomplete"] == ["valves_not_held"]
    held = result.data["control"]["hold_last_valves"]
    assert (held["not_held_count"], held["not_held"]) == (None, None)
    assert (held["on"], held["held_count"]) == (True, 0)
    assert result.data.keys() - {"incomplete"} == before.data.keys()
    assert "valves_not_held" in {row["place"] for row in failed_reads(rig.hass).told()}
    after = await call(rig.hass, "boiler_status")
    assert "incomplete" not in after.data


async def test_the_rooms_tool_and_the_others_do_not_tell_reasons_they_have_no_use_for(
    rig: Rig,
) -> None:
    await window_closing(rig)
    await assisted(rig)
    expose(rig.hass, ROOM)
    from .test_llm import answer

    for name in ("rooms", "alarms", "journal"):
        text = json.dumps(await answer(rig.hass, name))
        assert "not_held" not in text, name


# --- the diagnostics file ----------------------------------------------------------------------


async def test_the_diagnostics_tell_a_closing_of_vt_redacted(rig: Rig) -> None:
    await window_closing(rig)
    result = await dumped(rig)
    rows = dump_of(result)["not_held"]
    [one] = rows
    assert set(one) == DUMPED_KEYS
    assert one["room"].startswith("entity_")
    assert one["valve"].startswith("entity_")
    assert one["room"] != one["valve"]
    assert one["cause"] == "window"
    assert a_time(one["at"])
    nothing_personal(result)


async def test_the_diagnostics_tell_nothing_of_it_with_no_closing_and_with_the_option_off(
    rig: Rig,
) -> None:
    await heats(rig, **{SWITCH: True})
    assert dump_of(await dumped(rig))["not_held"] == []


async def test_a_reason_of_a_room_and_a_valve_gone_is_redacted_in_the_whole_file(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: True})
    await rig.advance(20)
    reasons(
        monkeypatch,
        NotHeld(GONE_ROOM, GONE_VALVE, Cause.ROOM_OFF, 1_800_000_000.0),
        NotHeld(ROOM, VALVE, Cause.TOO_WARM, 1_800_000_100.0),
    )
    result = await dumped(rig)
    rows = dump_of(result)["not_held"]
    assert [row["cause"] for row in rows] == ["room_off", "too_warm"]
    for row in rows:
        assert row["room"].startswith("entity_")
        assert row["valve"].startswith("entity_")
    assert len({row["room"] for row in rows}) == 2
    nothing_personal(result)


@pytest.mark.parametrize("at", [math.nan, math.inf, -math.inf])
async def test_a_moment_that_is_no_moment_is_dumped_as_none_and_the_file_is_encoded(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, at: float
) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: True})
    await rig.advance(20)
    reasons(monkeypatch, NotHeld(ROOM, VALVE, Cause.WINDOW, at))
    result = await dumped(rig)
    [one] = dump_of(result)["not_held"]
    assert one["at"] is None
    json_bytes(result)


@pytest.mark.parametrize("cause", NOT_BEGUN, ids=lambda cause: cause.value)
async def test_each_cause_is_dumped_as_its_code(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, cause: Cause
) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: True})
    await rig.advance(20)
    reasons(monkeypatch, NotHeld(ROOM, VALVE, cause, 1_800_000_000.0))
    [one] = dump_of(await dumped(rig))["not_held"]
    assert one["cause"] == cause.value


async def test_a_writer_that_cannot_tell_its_reasons_fails_the_section_and_never_the_file(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A part that cannot be read says ``failed``; the rest of the file stands, and the failure
    has its row."""

    def broken(_writer: ValveWriter) -> tuple[NotHeld, ...]:
        raise RuntimeError(f"the reasons cannot be read: {ROOM}")

    regulated(rig)
    await running(rig, **{SWITCH: True})
    await rig.advance(20)
    healthy = await dumped(rig)
    monkeypatch.setattr(ValveWriter, "not_held", property(broken))
    result = await dumped(rig)
    assert dump_of(result) == {"failed": True}
    assert result.keys() == healthy.keys()
    assert result["control"].keys() == healthy["control"].keys()
    assert result["control"]["enabled"] == healthy["control"]["enabled"]
    assert ROOM not in json.dumps(result)
    assert "diagnostics_held_valves" in {row["place"] for row in result["read_failures"]}
    nothing_personal(result)


async def test_a_file_without_control_has_no_reasons_and_no_crash(rig: Rig) -> None:
    from .test_control import add_entry, options, set_up

    entry_options = options(rig.zones)
    del entry_options["control"]
    await set_up(rig, add_entry(rig, entry_options))
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    json_bytes(result)
    assert result["control"] is None
