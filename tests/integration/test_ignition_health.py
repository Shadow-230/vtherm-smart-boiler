"""W29.8 (``docs/en/development/plans/plan-w29-gateway-health.md``): the boiler's own counts of
failed ignitions (OpenTherm ID 113) and flame losses (ID 114) on the card "The boiler and its
interface" — the second group ``ignition`` in the base's form of a group
(``plan-w26-boiler-counters.md``, B3), put together once and given to the Boiler page's command
``gateway`` (any signed-in user, read only), the diagnostics (key ``ignition_health``) and the
assistants' status tool (``ignition_health``).

The group is ``None`` unless at least one of the two signals is mapped, whether or not a control
unit runs and whether or not a restart indicator is followed. ``readings``: one per mapped signal,
failed ignitions first. ``facts``: the rises of the last 24 hours and 7 days as the alarm counts
them, ``None`` where the signal is not mapped, its state is not ``ok`` or no value is known — never
0 for unknown. ``notes`` (each with its signal): ``counted_since``, ``zero``. ``state`` is ``None``.
Reading and showing only: no write, no alarm, no entity, and "unstable ignition" is judged as
before.

Negative: a counter unavailable, unknown, gone, stale, a text, negative, NaN, above its range; a
count reset to 0 and read back, started again, Home Assistant's off time, known for a day only; an
error in putting the group together (state and facts ``None``, readings stay, one line in the log,
the restarts beside untouched); and at control's level the same commands and the same verdict on
unstable ignition whether the card is not asked, asked or raises."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811
from __future__ import annotations

import json
import logging
import sys
from typing import Any

import pytest
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler import gateway_health
from custom_components.vtherm_smart_boiler.core import alarms
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.gateway_health import gateway_view, ignition_view

from .harness import analyse_now
from .test_control import (  # the rig fixture comes with them
    EXPECTED,
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
    unit_of,
)
from .test_interface_restart import INDICATOR, facts_of, logged, show
from .test_llm import answer, expose, exposure
from .test_websocket import Client, connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

FAILED = "failed_ignitions"
LOSSES = "flame_losses"
ENTITY = {FAILED: "sensor.fake_boiler_failed_starts", LOSSES: "sensor.fake_boiler_flame_losses"}
HOUR = 3600.0
DAY = 86400.0
FACT_KEYS = {
    "failed_ignitions_24h",
    "failed_ignitions_7d",
    "flame_losses_24h",
    "flame_losses_7d",
}
READING_KEYS = {"signal", "state", "value", "unit", "reported_at", "feeds"}


# --- helpers ---


async def counted(
    rig: Rig,
    values: dict[str, str | None],
    *,
    control: bool = False,
    restart: bool = False,
) -> None:
    """The entry set up with the counters mapped to ``values`` (``None``: mapped, the entity
    never there); with a control unit (``control``) and a restart indicator (``restart``) or
    with neither: the monitoring entry."""
    entry_options = options(rig.zones, **({"restart_entity": INDICATOR} if restart else {}))
    if not control:
        del entry_options["control"]
    for signal, value in values.items():
        entry_options["signals"][signal] = ENTITY[signal]
        if value is not None:
            rig.hass.states.async_set(ENTITY[signal], value)
    if restart:
        rig.hass.states.async_set(INDICATOR, "3")
    await set_up(rig, add_entry(rig, entry_options))


def now_of() -> float:
    return dt_util.utcnow().timestamp()


async def put(rig: Rig, **values: str | None) -> None:
    """The counters report ``values`` now (``None``: the entity is gone)."""
    for signal, value in values.items():
        if value is None:
            rig.hass.states.async_remove(ENTITY[signal])
        else:
            rig.hass.states.async_set(ENTITY[signal], value)
    await rig.hass.async_block_till_done()


async def later(rig: Rig, seconds: float) -> None:
    rig.freezer.tick(seconds)
    await rig.hass.async_block_till_done()


async def refresh(rig: Rig) -> None:
    """The coordinator's next run, which reads the signals' state."""
    assert rig.entry is not None
    await rig.entry.runtime_data.async_refresh()
    await rig.hass.async_block_till_done()


def peek(rig: Rig, now: float | None = None) -> dict[str, Any] | None:
    """The group as the command, the diagnostics and the tool put it together, as of ``now``: a
    second after the last report where none is given — the clock stands still here, and a count
    is known only from the moment after its report on."""
    assert rig.entry is not None
    return ignition_view(rig.hass, rig.entry.runtime_data, now_of() + 1 if now is None else now)


async def view(rig: Rig, now: float | None = None) -> dict[str, Any]:
    """The coordinator's run first, then the group (never ``None`` here)."""
    await refresh(rig)
    found = peek(rig, now)
    assert found is not None
    return found


def reading_of(found: dict[str, Any], signal: str) -> dict[str, Any]:
    [only] = [item for item in found["readings"] if item["signal"] == signal]
    return only


def notes_of(found: dict[str, Any], signal: str) -> dict[str, dict[str, Any]]:
    """The notes that belong to ``signal``, by their code."""
    return {note["code"]: note for note in found["notes"] if note["signal"] == signal}


def rises(found: dict[str, Any], signal: str) -> tuple[int | None, int | None]:
    facts = found["facts"]
    return facts[f"{signal}_24h"], facts[f"{signal}_7d"]


def break_the_rises_of_the_card(monkeypatch: pytest.MonkeyPatch) -> None:
    """The count of rises raises for the card's own calls and for none other: the alarm and the
    analyses keep the one they have. Whichever name the card calls it by, the call is stopped
    where the caller is the card's module."""

    def guarded(original: Any) -> Any:
        def call(*args: Any, **kwargs: Any) -> Any:
            if sys._getframe(1).f_globals.get("__name__", "").endswith("gateway_health"):
                raise RuntimeError("the rises are broken")
            return original(*args, **kwargs)

        return call

    for name in ("counter_rises", "_rises"):
        monkeypatch.setattr(alarms, name, guarded(getattr(alarms, name)))
    if hasattr(gateway_health, "counter_rises"):
        monkeypatch.setattr(
            gateway_health, "counter_rises", guarded(gateway_health.counter_rises), raising=False
        )


def says_nothing_known(found: dict[str, Any]) -> None:
    """An error in putting the group together: no state, no facts, no notes; the readings stay."""
    assert (found["state"], found["facts"], found["notes"]) == (None, None, [])
    assert found["lists"] == {}


# --- the group's form ---


async def test_the_group_is_none_where_neither_count_is_mapped(rig: Rig) -> None:
    await counted(rig, {})
    assert peek(rig) is None


async def test_the_group_does_not_ask_for_a_control_unit_nor_for_a_restart_indicator(
    rig: Rig,
) -> None:
    """A monitoring entry — no control — has it; a control unit without an indicator has it; and
    the restarts' group is ``None`` where no indicator is followed."""
    await counted(rig, {FAILED: "40"})
    assert peek(rig) is not None
    assert rig.entry is not None
    assert gateway_view(rig.hass, rig.entry.runtime_data, now_of()) is None


async def test_a_restart_indicator_alone_leaves_the_counts_group_none(rig: Rig) -> None:
    await counted(rig, {}, control=True, restart=True)
    await rig.advance(60)
    assert peek(rig) is None
    assert rig.entry is not None
    assert gateway_view(rig.hass, rig.entry.runtime_data, now_of()) is not None


@pytest.mark.parametrize(
    "values",
    [{FAILED: "40"}, {LOSSES: "5"}, {FAILED: "40", LOSSES: "5"}],
    ids=lambda v: "+".join(v),
)
async def test_the_group_has_the_base_form_with_a_reading_per_mapped_signal(
    rig: Rig, values: dict[str, str | None]
) -> None:
    await counted(rig, values)
    found = await view(rig)
    assert set(found) == {"state", "readings", "facts", "lists", "notes"}
    assert found["state"] is None  # the group has no state of its own
    assert found["lists"] == {}
    assert [item["signal"] for item in found["readings"]] == [
        signal for signal in (FAILED, LOSSES) if signal in values
    ]  # failed ignitions first
    for item in found["readings"]:
        assert set(item) == READING_KEYS
        assert item["state"] == "ok"
        assert item["value"] == int(values[item["signal"]] or 0)
        assert isinstance(item["value"], int)
        assert not isinstance(item["value"], bool)
        assert item["unit"] is None
        assert item["feeds"] is None
        assert isinstance(item["reported_at"], float | int)
    facts = found["facts"]
    assert set(facts) == FACT_KEYS
    for signal in (FAILED, LOSSES):
        mapped = signal in values
        assert (rises(found, signal) == (0, 0)) is mapped  # known, none rose
        if not mapped:
            assert rises(found, signal) == (None, None)  # never 0 for what is not mapped
    for note in found["notes"]:
        assert set(note) == {"code", "signal", "values"}
        assert note["signal"] in values  # each note is of a mapped signal
        assert note["code"] in {"counted_since", "zero"}


async def test_a_reading_is_the_value_the_boiler_reports_with_its_moment(rig: Rig) -> None:
    await counted(rig, {FAILED: "40"})
    at = now_of()
    await later(rig, 30)
    await put(rig, failed_ignitions="41")
    found = await view(rig)
    item = reading_of(found, FAILED)
    assert item["value"] == 41
    assert item["reported_at"] == pytest.approx(at + 30, abs=5)


# --- what the facts say ---

# (name, [(seconds before the report, the report)], the rise): the counter starts at 40.
SEQUENCES = [
    ("none", [], 0),
    ("the same again", [(HOUR, "40"), (HOUR, "40")], 0),
    ("rises", [(HOUR, "41"), (HOUR, "44")], 4),
    ("a step down and back", [(HOUR, "38"), (HOUR, "40")], 0),
    ("reset to 0 and read back", [(HOUR, "43"), (HOUR, "0"), (HOUR, "43")], 3),
    ("reset to 0 and read back above the mark", [(HOUR, "43"), (HOUR, "0"), (HOUR, "45")], 5),
    ("started again", [(HOUR, "0"), (HOUR, "5")], 5),
    ("unavailable while it rose", [(HOUR, "unavailable"), (HOUR, "45")], 5),
    ("unknown while it rose", [(HOUR, "unknown"), (HOUR, "45")], 5),
    ("a text while it rose", [(HOUR, "many"), (HOUR, "45")], 5),
    ("the entity gone while it rose", [(HOUR, None), (HOUR, "45")], 5),
]


@pytest.mark.parametrize("signal", [FAILED, LOSSES])
@pytest.mark.parametrize(
    ("steps", "expected"), [s[1:] for s in SEQUENCES], ids=[s[0] for s in SEQUENCES]
)
async def test_the_rises_are_counted_as_the_alarm_counts_them(
    rig: Rig, signal: str, steps: list[tuple[float, str | None]], expected: int
) -> None:
    """Home Assistant off, a reset to 0 and read back, a count started again: each as
    ``core.alarms.counter_rises`` counts it. The other counter, driven by nothing, rose 0."""
    await counted(rig, {FAILED: "40", LOSSES: "40"})
    for seconds, value in steps:
        await later(rig, seconds)
        await put(rig, **{signal: value})
    found = await view(rig)
    assert rises(found, signal) == (expected, expected)
    other = LOSSES if signal == FAILED else FAILED
    assert rises(found, other) == (0, 0)


async def test_the_card_counts_what_the_alarm_counts(rig: Rig) -> None:
    """The very rises that make "unstable ignition": 3 in the day, as ``alarm_unstable_ignition``
    reads them, are the 3 the card says — they are one count."""
    await counted(rig, {FAILED: "40"})
    for value in ("41", "42", "43"):
        await later(rig, HOUR)
        await put(rig, failed_ignitions=value)
    found = await view(rig)
    assert rises(found, FAILED) == (3, 3)


async def test_a_count_that_stays_the_same_is_none_rising_not_not_known(rig: Rig) -> None:
    await counted(rig, {FAILED: "7"})
    found = await view(rig)
    assert rises(found, FAILED) == (0, 0)


@pytest.mark.parametrize(
    ("from_t1", "last_day", "last_week"),
    [
        (DAY, 0, 3),  # the rise lies at the very start of the day: it is no rise within it
        (DAY - 1, 3, 3),  # one second inside
        (DAY + 1, 0, 3),
        (7 * DAY - 1, 0, 3),  # one second inside the week
        (7 * DAY, 0, 0),  # exactly at the week's start
        (7 * DAY + 1, 0, 0),
    ],
)
async def test_a_rise_at_the_edge_of_a_window_follows_the_alarms_count(
    rig: Rig, from_t1: float, last_day: int, last_week: int
) -> None:
    """The windows end at the moment asked for and are ``[start, end)`` as the alarm's: the first
    known value of a window is its mark, so a rise exactly at its start is none, one second
    younger counts. The count read 40 for an hour, then 43."""
    await counted(rig, {FAILED: "40"})
    await later(rig, HOUR)
    at = now_of()
    await put(rig, failed_ignitions="43")
    found = await view(rig, at + from_t1)
    assert rises(found, FAILED) == (last_day, last_week)


async def test_the_windows_end_at_the_moment_asked_for(rig: Rig) -> None:
    await counted(rig, {FAILED: "40"})
    await later(rig, HOUR)
    at = now_of()
    await put(rig, failed_ignitions="43")
    found = await view(rig, at + 2 * HOUR)
    assert rises(found, FAILED) == (3, 3)
    found = await view(rig, at + 2 * DAY)  # the day has passed it by; the week has not
    assert rises(found, FAILED) == (0, 3)


# --- counted since / zero ---


async def test_known_for_a_day_only_says_since_when_it_is_counted(rig: Rig) -> None:
    await counted(rig, {FAILED: "40"})
    first = now_of()
    await later(rig, HOUR)
    await put(rig, failed_ignitions="42")
    await later(rig, 23 * HOUR)
    await put(rig, failed_ignitions="45")
    found = await view(rig)
    assert rises(found, FAILED) == (5, 5)  # all the day's, and the week's known part
    since = notes_of(found, FAILED)["counted_since"]
    assert since["values"] == {"at": pytest.approx(first, abs=5)}
    assert LOSSES not in {note["signal"] for note in found["notes"]}


async def test_counted_since_is_told_only_where_the_first_value_is_over_an_hour_late(
    rig: Rig,
) -> None:
    """The first known value of the seven days lies exactly an hour after their start: no note;
    a second later: told, with that moment."""
    await counted(rig, {FAILED: "40"})
    # The week asked for begins two hours before the first value: told, with that moment.
    probe = await view(rig, now_of() + 7 * DAY - 2 * HOUR)
    first = notes_of(probe, FAILED)["counted_since"]["values"]["at"]
    on_the_hour = await view(rig, first + 7 * DAY - HOUR)  # the week begins an hour before it
    assert "counted_since" not in notes_of(on_the_hour, FAILED)
    a_second_late = await view(rig, first + 7 * DAY - HOUR - 1)
    assert notes_of(a_second_late, FAILED)["counted_since"]["values"] == {
        "at": pytest.approx(first)
    }


async def test_until_the_recorders_history_is_read_the_counts_are_not_known(rig: Rig) -> None:
    """After a start the monitor holds minutes of the counts until the recorder's days are read:
    neither "none" nor "counted since" just now is said from them; the boiler's own count is."""
    await counted(rig, {FAILED: "40"})
    rig.entry.runtime_data._history_back = False
    found = await view(rig)
    assert rises(found, FAILED) == (None, None)
    assert notes_of(found, FAILED) == {}
    assert [reading["value"] for reading in found["readings"]] == [40]
    rig.entry.runtime_data._history_back = True
    found = await view(rig)
    assert rises(found, FAILED) == (0, 0)
    assert "counted_since" in notes_of(found, FAILED)


async def test_nothing_is_said_of_since_where_the_week_is_known(rig: Rig) -> None:
    await counted(rig, {FAILED: "40"})
    started = now_of()
    for now in (started + 7 * DAY, started + 8 * DAY):  # the value is known all the week
        found = await view(rig, now)
        assert "counted_since" not in notes_of(found, FAILED), now


async def test_a_note_belongs_to_its_signal(rig: Rig) -> None:
    await counted(rig, {FAILED: "40", LOSSES: "0"})
    found = await view(rig)
    assert "zero" in notes_of(found, LOSSES)
    assert "zero" not in notes_of(found, FAILED)
    assert all(note["signal"] in (FAILED, LOSSES) for note in found["notes"])


@pytest.mark.parametrize("signal", [FAILED, LOSSES])
async def test_a_count_that_reads_0_says_so_for_boilers_that_never_count(
    rig: Rig, signal: str
) -> None:
    await counted(rig, {signal: "0"})
    found = await view(rig)
    assert "zero" in notes_of(found, signal)
    assert reading_of(found, signal)["value"] == 0
    assert rises(found, signal) == (0, 0)


@pytest.mark.parametrize("value", ["1", "12", "40"])
async def test_a_count_above_0_has_no_zero_note(rig: Rig, value: str) -> None:
    await counted(rig, {FAILED: value})
    assert "zero" not in notes_of(await view(rig), FAILED)


@pytest.mark.parametrize("shown", ["unavailable", "unknown", "many", "-3"])
async def test_a_count_not_known_makes_no_zero_note(rig: Rig, shown: str) -> None:
    await counted(rig, {FAILED: shown})
    found = await view(rig)
    assert "zero" not in notes_of(found, FAILED)
    assert reading_of(found, FAILED)["value"] != 0


# --- a counter that cannot be read ---

BAD = ["unavailable", "unknown", "many", "-3", "nan", "inf", "70000", "", "1e999"]


@pytest.mark.parametrize("shown", [*BAD, None])
@pytest.mark.parametrize("when", ["at the start", "after good values"])
async def test_a_counter_not_known_says_not_known_never_0(
    rig: Rig, shown: str | None, when: str
) -> None:
    """Out of its range (0 to 65535), a text, NaN, unavailable, unknown, gone: not ``ok``, no
    value, the rises ``None`` (never 0), the other count as it was."""
    if when == "at the start":
        await counted(rig, {FAILED: shown, LOSSES: "5"})
    else:
        await counted(rig, {FAILED: "40", LOSSES: "5"})
        await later(rig, HOUR)
        await put(rig, failed_ignitions="43")
        await later(rig, HOUR)
        await put(rig, failed_ignitions=shown)
    found = await view(rig)
    item = reading_of(found, FAILED)
    assert item["state"] in ("stale", "unavailable")
    assert item["value"] is None
    assert rises(found, FAILED) == (None, None)
    assert reading_of(found, LOSSES)["state"] == "ok"
    assert rises(found, LOSSES) == (0, 0)
    assert [reading["signal"] for reading in found["readings"]] == [FAILED, LOSSES]


async def test_a_stale_counter_says_not_known_never_the_rises_it_had(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Over the age limit its source has earned, without a report: stale. The rises it had are no
    longer said, the count it last showed is; the other counter, kept fresh, goes on. Without such
    a limit a count that stands for hours is no old one: many sources report only a change."""
    await counted(rig, {FAILED: "40", LOSSES: "5"})
    await later(rig, HOUR)
    await put(rig, failed_ignitions="43", flame_losses="6")
    await later(rig, 6 * HOUR)
    await put(rig, flame_losses="7")
    found = await view(rig)
    assert reading_of(found, FAILED)["state"] == "ok"
    assert rises(found, FAILED) == (3, 3)
    assert rig.entry is not None
    monkeypatch.setattr(rig.entry.runtime_data, "max_age", lambda _signal: 5 * HOUR)
    found = await view(rig)
    assert reading_of(found, FAILED) | {"reported_at": 0} == {
        "signal": FAILED,
        "state": "stale",
        "value": 43,
        "unit": None,
        "reported_at": 0,
        "feeds": None,
    }
    assert rises(found, FAILED) == (None, None)
    assert reading_of(found, LOSSES)["state"] == "ok"
    assert rises(found, LOSSES) == (2, 2)


async def test_a_counter_back_after_a_bad_report_counts_what_rose_meanwhile(rig: Rig) -> None:
    await counted(rig, {FAILED: "40"})
    await later(rig, HOUR)
    await put(rig, failed_ignitions="many")
    found = await view(rig)
    assert rises(found, FAILED) == (None, None)
    await later(rig, HOUR)
    await put(rig, failed_ignitions="44")
    found = await view(rig)
    assert reading_of(found, FAILED)["state"] == "ok"
    assert rises(found, FAILED) == (4, 4)


@pytest.mark.parametrize("bad", ["many", "-1", "70000"])
async def test_one_bad_counter_does_not_touch_the_other_row(rig: Rig, bad: str) -> None:
    await counted(rig, {FAILED: "40", LOSSES: bad})
    found = await view(rig)
    assert rises(found, FAILED) == (0, 0)
    assert rises(found, LOSSES) == (None, None)
    assert reading_of(found, FAILED)["value"] == 40
    assert reading_of(found, LOSSES)["value"] is None


# --- an error stays where it is ---


async def test_an_error_putting_the_group_together_gives_no_state_no_facts_and_logs_once(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """B8: the rises cannot be counted: the state and facts are ``None``, the notes empty, the
    readings stay, nothing is raised to the caller, and one line in the log per run of failures,
    however often it is asked."""
    caplog.set_level(logging.WARNING)
    await counted(rig, {FAILED: "40", LOSSES: "5"})
    await refresh(rig)
    break_the_rises_of_the_card(monkeypatch)
    for _ in range(3):
        found = peek(rig)
        assert found is not None
        says_nothing_known(found)
        assert [item["signal"] for item in found["readings"]] == [FAILED, LOSSES]
        assert reading_of(found, FAILED)["value"] == 40
    assert len(logged(caplog)) == 1


async def test_an_error_is_logged_again_after_a_run_of_failures_ends(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    await counted(rig, {FAILED: "40"})
    await refresh(rig)
    with monkeypatch.context() as broken:
        break_the_rises_of_the_card(broken)
        found = peek(rig)
        assert found is not None
        says_nothing_known(found)
        assert len(logged(caplog)) == 1
    found = peek(rig)
    assert found is not None
    assert found["facts"] is not None  # whole again
    assert rises(found, FAILED) == (0, 0)
    with monkeypatch.context() as broken:
        break_the_rises_of_the_card(broken)
        found = peek(rig)
        assert found is not None
        says_nothing_known(found)
    assert len(logged(caplog)) == 2


async def test_an_error_in_the_counts_leaves_the_restarts_untouched_and_the_other_way_round(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await counted(rig, {FAILED: "40"}, control=True, restart=True)
    await rig.advance(310)
    await rig.switch(True)
    await rig.advance(150)
    await show(rig, "4")
    await rig.advance(30)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    before = facts_of(gateway_view(rig.hass, coordinator, now_of()))
    assert before["restarts_24h"] == 1
    with monkeypatch.context() as broken:
        break_the_rises_of_the_card(broken)
        counts = peek(rig)
        assert counts is not None
        says_nothing_known(counts)
        restarts = gateway_view(rig.hass, coordinator, now_of())
        assert restarts is not None
        assert restarts["state"] == "ok"
        assert facts_of(restarts) == before
    watch = coordinator.interface_watch
    coordinator.interface_watch = object()
    try:
        restarts = gateway_view(rig.hass, coordinator, now_of())
        assert restarts is not None
        assert (restarts["state"], restarts["facts"]) == (None, None)
        counts = peek(rig)
        assert counts is not None
        assert rises(counts, FAILED) == (0, 0)
        assert reading_of(counts, FAILED)["state"] == "ok"
    finally:
        coordinator.interface_watch = watch


# --- the page's command ---


async def test_an_ordinary_signed_in_user_reads_both_groups_in_one_answer(
    rig: Rig, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    """Read only, for any signed-in user: ``at``, the restarts' group and the counts' group; no
    entity ID in it."""
    from homeassistant.setup import async_setup_component

    await counted(rig, {FAILED: "40", LOSSES: "5"}, control=True, restart=True)
    await rig.advance(310)
    await rig.switch(True)
    await rig.advance(150)
    assert await async_setup_component(rig.hass, "websocket_api", {})
    client = Client(await hass_ws_client(rig.hass, hass_read_only_access_token))
    reply = await client.ask("gateway")
    assert reply["success"] is True, reply
    result = reply["result"]
    assert set(result) == {"at", "gateway", "ignition"}
    assert result["gateway"]["state"] == "ok"
    found = result["ignition"]
    assert set(found) == {"state", "readings", "facts", "lists", "notes"}
    assert [item["signal"] for item in found["readings"]] == [FAILED, LOSSES]
    assert set(found["facts"]) == FACT_KEYS
    assert rises(found, FAILED) == (0, 0)
    text = json.dumps(reply)
    for entity in (*ENTITY.values(), INDICATOR):
        assert entity not in text  # no entity ID


async def test_the_command_gives_the_counts_where_no_control_unit_runs(
    rig: Rig, hass_ws_client: Any
) -> None:
    await counted(rig, {LOSSES: "5"})
    await later(rig, 1)  # a count is known from the moment after its report on
    client = await connect(rig.hass, hass_ws_client)
    reply = await client.ask("gateway")
    assert reply["success"] is True, reply
    assert reply["result"]["gateway"] is None
    found = reply["result"]["ignition"]
    assert [item["signal"] for item in found["readings"]] == [LOSSES]
    assert rises(found, FAILED) == (None, None)
    assert rises(found, LOSSES) == (0, 0)


async def test_the_command_gives_none_for_the_counts_where_neither_is_mapped(
    rig: Rig, hass_ws_client: Any
) -> None:
    await counted(rig, {}, control=True, restart=True)
    await rig.advance(60)
    client = await connect(rig.hass, hass_ws_client)
    reply = await client.ask("gateway")
    assert reply["success"] is True, reply
    assert reply["result"]["gateway"] is not None
    assert "ignition" in reply["result"]
    assert reply["result"]["ignition"] is None


async def test_the_command_goes_on_where_the_counts_cannot_be_put_together(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The restarts' group beside is as without the error; the command succeeds."""
    await counted(rig, {FAILED: "40"}, control=True, restart=True)
    await rig.advance(310)
    await rig.switch(True)
    await rig.advance(150)
    client = await connect(rig.hass, hass_ws_client)
    before = (await client.ask("gateway"))["result"]
    break_the_rises_of_the_card(monkeypatch)
    reply = await client.ask("gateway")
    assert reply["success"] is True, reply
    assert reply["result"]["gateway"]["state"] == "ok"
    assert reply["result"]["gateway"]["facts"] == before["gateway"]["facts"]
    says_nothing_known(reply["result"]["ignition"])
    assert [item["signal"] for item in reply["result"]["ignition"]["readings"]] == [FAILED]


async def test_the_command_gives_the_counts_while_control_is_switched_off_and_writes_nothing(
    rig: Rig, hass_ws_client: Any
) -> None:
    await counted(rig, {FAILED: "40", LOSSES: "5"}, control=True, restart=True)
    await rig.advance(310)  # control is configured and switched off
    client = await connect(rig.hass, hass_ws_client)
    calls = list(rig.gateway.calls)
    for _ in range(3):
        reply = await client.ask("gateway")
        assert reply["success"] is True, reply
        assert reply["result"]["ignition"]["readings"][0]["value"] == 40
        assert rises(reply["result"]["ignition"], FAILED) == (0, 0)
    assert rig.gateway.calls == calls  # asking writes nothing


# --- the diagnostics and the assistants' status tool ---


async def test_the_diagnostics_hold_the_group_under_ignition_health(rig: Rig) -> None:
    await counted(rig, {FAILED: "40", LOSSES: "5"})
    await later(rig, HOUR)
    await put(rig, failed_ignitions="42")
    await refresh(rig)
    await later(rig, 1)
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    found = result["ignition_health"]
    assert [item["signal"] for item in found["readings"]] == [FAILED, LOSSES]
    assert rises(found, FAILED) == (2, 2)
    assert rises(found, LOSSES) == (0, 0)
    assert not any(entity in json.dumps(found) for entity in ENTITY.values())
    json.dumps(result)  # plain data: a download of it works


async def test_the_diagnostics_hold_none_where_neither_count_is_mapped(rig: Rig) -> None:
    await counted(rig, {})
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert "ignition_health" in result
    assert result["ignition_health"] is None


async def test_the_diagnostics_go_on_after_an_error_in_the_counts(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await counted(rig, {FAILED: "40"})
    await refresh(rig)
    break_the_rises_of_the_card(monkeypatch)
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    says_nothing_known(result["ignition_health"])
    assert set(result) - {"ignition_health"}  # the rest of the diagnostics are still there
    json.dumps(result)


async def tool_rig(rig: Rig, values: dict[str, str | None], **kinds: bool) -> None:
    """The entry running a minute, its "Control state" exposed to the assistant."""
    await counted(rig, values, control=True, **kinds)
    await rig.advance(60)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))


async def test_the_status_tool_gives_the_group_under_ignition_health(rig: Rig) -> None:
    await tool_rig(rig, {FAILED: "40", LOSSES: "5"})
    await put(rig, failed_ignitions="43")
    await later(rig, 1)
    data = await answer(rig.hass, "boiler_status")
    found = data["ignition_health"]
    assert [item["signal"] for item in found["readings"]] == [FAILED, LOSSES]
    assert rises(found, FAILED)[0] == 3
    assert rises(found, LOSSES) == (0, 0)
    assert not any(entity in json.dumps(found) for entity in ENTITY.values())
    assert "gateway_health" in data  # the restarts' key stays beside it
    assert data["control"] is not None


async def test_the_status_tool_says_none_where_neither_count_is_mapped(rig: Rig) -> None:
    await tool_rig(rig, {})
    data = await answer(rig.hass, "boiler_status")
    assert "ignition_health" in data
    assert data["ignition_health"] is None


async def test_the_status_tool_goes_on_after_an_error_in_the_counts(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await tool_rig(rig, {FAILED: "40"})
    break_the_rises_of_the_card(monkeypatch)
    data = await answer(rig.hass, "boiler_status")
    says_nothing_known(data["ignition_health"])
    assert data["control"] is not None  # the rest of the answer


# --- control's level ---


async def asked(rig: Rig, client: Client | None) -> None:
    """The card asked, as the page does: through the command, or here through the group's own
    function where no client is given."""
    if client is not None:
        reply = await client.ask("gateway")
        assert reply["success"] is True, reply
    else:
        assert peek(rig) is not None


@pytest.mark.parametrize("mode", ["quiet", "asked", "raises"])
async def test_the_commands_to_the_boiler_are_the_same_whether_the_card_is_asked_or_raises(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    """The restart's case of W29.3 with the counts mapped (a lost command with a trace, later
    one without): the command sent again at once, the fall-back verdict as without the card,
    never a hand-back, nothing written but control's own setpoint, no alarm — with the card never
    asked, asked all along, or raising each time it is asked."""
    if mode == "raises":
        break_the_rises_of_the_card(monkeypatch)
    await counted(rig, {FAILED: "40", LOSSES: "5"}, control=True, restart=True)
    await rig.advance(310)
    await rig.switch(True)
    if mode != "quiet":
        await asked(rig, None)
    await rig.advance(150)  # held: the start phase is over
    calls = len(rig.gateway.setpoints())
    rig.hass.states.async_set(INDICATOR, "4")
    rig.gateway.override = None
    if mode != "quiet":
        await asked(rig, None)
    await rig.advance(10)
    assert rig.gateway.setpoints()[calls:] == [EXPECTED]  # sent again at once, with the trace
    guard = unit_of(rig)._session.loop.setpoint
    assert guard.fallbacks == ()  # a lost command with a trace primes nothing
    for _ in range(10):
        await rig.advance(60)
        if mode != "quiet":
            await asked(rig, None)
    rig.gateway.override = None  # again, now with no trace
    await rig.advance(10)
    assert unit_of(rig)._session.loop.setpoint.rewritten_at is None  # only the first such
    assert set(rig.gateway.setpoints()) == {EXPECTED}  # never a hand-back, never another value
    assert ("ch", False) not in rig.gateway.calls
    assert rig.state("sensor", "control_state").state == "heating"
    for alarm in ("hand_back_failed", "outside_change", "write_ignored", "commands_lost"):
        assert rig.state("binary_sensor", f"alarm_{alarm}").state == "off", alarm
    if mode == "raises":
        # The patch is in force where the card is asked: its answer says it is not known.
        says_nothing_known(peek(rig) or {})


async def test_asking_the_card_writes_nothing_and_changes_no_state_of_control(
    rig: Rig, hass_ws_client: Any
) -> None:
    await counted(rig, {FAILED: "40", LOSSES: "5"}, control=True, restart=True)
    await rig.advance(310)
    await rig.switch(True)
    await rig.advance(150)
    client = await connect(rig.hass, hass_ws_client)
    calls = list(rig.gateway.calls)
    services = len(rig.services)
    state = rig.state("sensor", "control_state")
    for _ in range(5):
        await asked(rig, client)
        await asked(rig, None)
    assert rig.gateway.calls == calls
    assert len(rig.services) == services
    assert rig.state("sensor", "control_state").state == state.state


@pytest.mark.parametrize("rises_", [2, 3])
@pytest.mark.parametrize("mode", ["quiet", "asked", "raises"])
async def test_unstable_ignition_is_judged_as_before_whether_the_card_is_asked_or_raises(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    rises_: int,
) -> None:
    """I14.14: with the boiler's own count mapped, more than 2 rises over the day warn. The same
    verdict whether the card is never asked, asked after each report, or raises each time (asked
    here through the group's own function: the command's connection would outlive its token over
    13 simulated hours)."""
    if mode == "raises":
        break_the_rises_of_the_card(monkeypatch)
    await counted(rig, {FAILED: "40", LOSSES: "5"})
    client = None
    await rig.advance(13 * HOUR, step=300)
    for count in range(41, 41 + rises_):
        await rig.advance(30 * 60, step=300)
        await put(rig, failed_ignitions=str(count))
        if mode != "quiet":
            await asked(rig, client)
    await rig.advance(60, step=30)
    assert rig.entry is not None
    await analyse_now(rig.entry.runtime_data)
    await rig.entry.runtime_data.async_refresh()  # the monitor's next run judges the alarms
    await rig.hass.async_block_till_done()
    alarm = rig.state("binary_sensor", "alarm_unstable_ignition")
    assert alarm.state == ("on" if rises_ == 3 else "off")
    if mode != "quiet":
        await asked(rig, client)
    if mode == "raises":
        says_nothing_known(peek(rig) or {})
    elif mode == "asked":
        assert rises(peek(rig) or {"facts": {}}, FAILED) == (rises_, rises_)


async def test_the_counts_are_there_while_control_holds_the_boiler_and_while_it_is_off(
    rig: Rig,
) -> None:
    await counted(rig, {FAILED: "40"}, control=True, restart=True)
    await rig.advance(310)  # switched off
    off = await view(rig)
    assert rises(off, FAILED) == (0, 0)
    off_calls = list(rig.gateway.calls)
    assert await view(rig)  # asked again: nothing more is written
    assert rig.gateway.calls == off_calls
    await rig.switch(True)
    await rig.advance(150)
    await put(rig, failed_ignitions="41")
    held = await view(rig)
    assert rises(held, FAILED) == (1, 1)
    assert set(rig.gateway.setpoints()) <= {EXPECTED}
    assert ("ch", False) not in rig.gateway.calls
