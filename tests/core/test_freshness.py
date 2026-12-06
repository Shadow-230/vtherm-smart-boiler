"""Automatic freshness limits: earned only by a source seen to repeat an unchanged value. And
what a message on the device's own MQTT topic reports (I19.4)."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.freshness import (
    HEARTBEATS_NEEDED,
    KEPT_GAPS,
    Rhythm,
    automatic_limit,
    observe,
    signals_reported,
)

FLOOR, CAP = 300.0, 1800.0


def seen(*reports: tuple) -> Rhythm:
    """Reports as (time, value) — the value set at that time when it differs from the last, else
    unchanged since — or as (time, value, changed at)."""
    rhythm = Rhythm()
    changed: float | None = None
    last: object = object()
    for report in reports:
        if len(report) == 3:
            reported_at, value, changed = report
        else:
            reported_at, value = report
            if value != last or changed is None:
                changed = reported_at
        last = value
        rhythm = observe(rhythm, reported_at, value, changed)
    return rhythm


def test_a_source_that_repeats_an_unchanged_value_earns_a_limit() -> None:
    """Four heartbeats 60 s apart (the OTGW firmware's repeat): five times that, 300 s. Fewer
    earn nothing yet (I13.2: a limit from two heartbeats may come from a burst; Chen, Toueg,
    Aguilera 2002: the estimate needs several samples; provisional, K4)."""
    assert HEARTBEATS_NEEDED == 4
    rhythm = seen(*((t * 60.0, 40.0) for t in range(5)))
    assert rhythm.heartbeats == HEARTBEATS_NEEDED
    assert automatic_limit(rhythm, FLOOR, CAP) == 300.0
    assert automatic_limit(seen(*((t * 60.0, 40.0) for t in range(4))), FLOOR, CAP) is None


def test_a_source_that_reports_only_changes_earns_none() -> None:
    """A flow that moves at every report — as on change-only MQTT while the burner runs — has
    no rhythm to judge by: no limit, however often it reports."""
    rhythm = seen(*((t * 10.0, 40.0 + t) for t in range(30)))
    assert rhythm.heartbeats == 0
    assert automatic_limit(rhythm, FLOOR, CAP) is None


def test_one_heartbeat_is_not_enough() -> None:
    rhythm = seen((0.0, True), (30.0, True))
    assert rhythm.heartbeats == 1
    assert automatic_limit(rhythm, FLOOR, CAP) is None


def test_the_limit_stays_within_its_floor_and_cap() -> None:
    """A fast source (every 10 s) gets the floor; a slow one (hourly) the cap."""
    fast = seen(*((t * 10.0, 1.0) for t in range(5)))
    assert automatic_limit(fast, FLOOR, CAP) == FLOOR
    slow = seen(*((t * 3600.0, 1.0) for t in range(5)))
    assert automatic_limit(slow, FLOOR, CAP) == CAP


def test_the_limit_follows_the_median_heartbeat_gap() -> None:
    """One long gap (a source back after an outage) does not stretch the limit."""
    rhythm = seen((0.0, 1.0), (100.0, 1.0), (200.0, 1.0), (300.0, 1.0), (3300.0, 1.0))
    assert automatic_limit(rhythm, 0.0, 10_000.0) == 500.0


def test_a_source_that_often_pauses_longer_is_not_judged_stale_by_its_median() -> None:
    """I13.2: a source whose heartbeats are mostly 60 s apart but often 400 s (a gateway busy
    with other traffic) would be stale at five times the median, 300 s, between every long pause:
    the limit is at least twice its second-largest gap — one long gap alone (back after an
    outage) still does not stretch it."""
    times = (0.0, 60.0, 460.0, 520.0, 940.0, 1000.0)  # gaps 60, 400, 60, 420, 60
    rhythm = seen(*((t, 1.0) for t in times))
    assert automatic_limit(rhythm, 0.0, 10_000.0) == 800.0


@pytest.mark.parametrize(
    "reports",
    [
        # Unknown or unavailable: no value to repeat.
        ((0.0, None), (60.0, None), (120.0, None)),
        # No report, or none newer than the last seen.
        ((None, 1.0), (None, 1.0), (None, 1.0)),
        ((60.0, 1.0), (60.0, 1.0), (30.0, 1.0)),
    ],
)
def test_nothing_but_a_newer_known_unchanged_report_is_a_heartbeat(reports: tuple) -> None:
    assert seen(*reports).heartbeats == 0


def test_a_change_keeps_the_heartbeats_already_seen() -> None:
    """A source that showed its rhythm keeps it when its value then changes: the change is a
    report, and a later repeat of the new value is a heartbeat again."""
    rhythm = seen((0.0, 1.0), (60.0, 1.0), (120.0, 1.0), (180.0, 2.0), (240.0, 2.0))
    assert rhythm.heartbeats == 3
    assert rhythm.value == 2.0
    assert rhythm.reported_at == 240.0


def test_only_the_newest_gaps_are_kept() -> None:
    rhythm = seen(*((t * 10.0, 1.0) for t in range(KEPT_GAPS + 5)))
    assert rhythm.heartbeats == KEPT_GAPS


def test_a_value_that_changed_and_changed_back_between_looks_is_no_heartbeat() -> None:
    """The plugin looks every 30 s: a change-only source that went 40.0 → 40.1 → 40.0 in
    between shows the same value again, but it changed meanwhile — no heartbeat. Only a report
    with nothing changed since the last one seen counts."""
    rhythm = seen((0.0, 40.0, 0.0), (30.0, 40.0, 25.0), (60.0, 40.0, 55.0), (90.0, 40.0, 85.0))
    assert rhythm.heartbeats == 0
    assert automatic_limit(rhythm, FLOOR, CAP) is None


def test_a_report_without_its_change_time_proves_nothing() -> None:
    rhythm = Rhythm()
    for t in (0.0, 60.0, 120.0):
        rhythm = observe(rhythm, t, 40.0, None)
    assert rhythm.heartbeats == 0


# I19.4: what one message on the device's own MQTT topic reports. A topic with one value (the
# OTGW firmware's): its signal, where the payload holds anything. A JSON topic (EMS-ESP's boiler
# data): each signal only where the message's object holds its field with a value.
FIELDS = {"flame": "burngas", "flow": "curflowtemp"}
BOTH = frozenset({"flame", "flow"})
NOTHING: frozenset[str] = frozenset()


@pytest.mark.parametrize(
    ("payload", "reported"),
    [
        ("OFF", True),
        (b"40.00", True),
        (bytearray(b"1"), True),
        (" ON\n", True),
        ("0", True),
        # Missing: an empty message, or whitespace only.
        ("", False),
        (b"", False),
        ("   ", False),
        (b"\n\t \r", False),
        # Wrong: not UTF-8.
        (b"\xff\xfe", False),
        (b"4\xc3", False),
    ],
)
def test_a_message_on_a_topic_with_one_value(payload: str | bytes, reported: bool) -> None:
    assert signals_reported(payload, ["flow"]) == (frozenset({"flow"}) if reported else NOTHING)


@pytest.mark.parametrize(
    ("payload", "found"),
    [
        ('{"burngas":"off","curflowtemp":40.5}', BOTH),
        (b'{"burngas": "on", "curflowtemp": 0, "rettemp": 30}', BOTH),
        ('{"burngas":true,"curflowtemp":-1.5}', BOTH),
        (' {"burngas":false}\n', frozenset({"flame"})),
        # Missing: a field the message does not hold is no report for its signal.
        ('{"burngas":"off"}', frozenset({"flame"})),
        ('{"curflowtemp":41}', frozenset({"flow"})),
        ('{"rettemp":30,"syspress":1.5}', NOTHING),
        ("{}", NOTHING),
        # Missing: a field present with no value.
        ('{"burngas":null,"curflowtemp":40}', frozenset({"flow"})),
        ('{"burngas":"","curflowtemp":40}', frozenset({"flow"})),
        ('{"burngas":"  ","curflowtemp":40}', frozenset({"flow"})),
        # Missing: an empty message, or whitespace only.
        ("", NOTHING),
        (b"", NOTHING),
        (" \n ", NOTHING),
        # Wrong: truncated, or not JSON at all.
        ('{"burngas":"off","curflowtemp":4', NOTHING),
        ('{"burngas":"off"', NOTHING),
        ("off", NOTHING),
        ("40.5", NOTHING),
        # Wrong: JSON, but not an object.
        ('[{"burngas":"off","curflowtemp":40}]', NOTHING),
        ("40", NOTHING),
        ('"curflowtemp"', NOTHING),
        ("null", NOTHING),
        ("true", NOTHING),
        # Wrong: a value that is no reading — a list, an object, NaN or infinity.
        ('{"burngas":"off","curflowtemp":[40]}', frozenset({"flame"})),
        ('{"burngas":{"value":"off"},"curflowtemp":40}', frozenset({"flow"})),
        ('{"burngas":"off","curflowtemp":NaN}', frozenset({"flame"})),
        ('{"burngas":"off","curflowtemp":Infinity}', frozenset({"flame"})),
        ('{"burngas":"off","curflowtemp":-Infinity}', frozenset({"flame"})),
        # Wrong: not UTF-8.
        (b'{"burngas":"\xff","curflowtemp":40}', NOTHING),
        # Mixed up: a field held twice — the message contradicts itself, so it reports nothing.
        ('{"burngas":"on","burngas":"off","curflowtemp":40}', NOTHING),
        ('{"curflowtemp":40,"dhw":{"curtemp":50,"curtemp":51},"burngas":"on"}', NOTHING),
        # Mixed up: a field only nested, or in another case, is not the signal's field.
        ('{"dhw":{"curflowtemp":40,"burngas":"on"}}', NOTHING),
        ('{"CurFlowTemp":40,"BURNGAS":"on"}', NOTHING),
    ],
)
def test_a_message_on_a_json_topic(payload: str | bytes, found: frozenset[str]) -> None:
    assert signals_reported(payload, ["flame", "flow"], FIELDS) == found


def test_a_json_topic_reports_only_the_signals_asked_that_have_a_field() -> None:
    """A signal without a field — EMS-ESP's ``dhw`` values, say — is never reported on a JSON
    topic, whatever the message holds; a signal not asked for is never reported."""
    message = '{"burngas":"on","curflowtemp":40,"rettemp":30,"return":30}'
    assert signals_reported(message, ["flow", "return"], FIELDS) == frozenset({"flow"})
    assert signals_reported(message, ["return"], FIELDS) == NOTHING
    assert signals_reported(message, [], FIELDS) == NOTHING
    assert signals_reported(message, ["flame", "flow"], {}) == NOTHING


def test_a_message_nested_deeper_than_the_parser_reads_never_raises() -> None:
    """How deep a JSON message Python reads depends on its build and its stack (CI's 3.14 read
    100 000 levels that a local one refused): either way the message never raises, and where it
    is read, its top-level field counts as any other."""
    deep = '{"curflowtemp":40,"x":' + "[" * 100_000 + "]" * 100_000 + "}"
    assert signals_reported(deep, ["flow"], FIELDS) in (NOTHING, frozenset({"flow"}))


def test_a_number_too_long_for_a_float_is_still_a_value_and_one_too_long_to_read_is_not() -> None:
    """Wrong but harmless: a whole number too long for a float is a value (the plausibility
    checks judge it); one longer than Python reads makes the message unreadable. Neither
    raises."""
    long = '{"curflowtemp":1' + "0" * 400 + "}"
    assert signals_reported(long, ["flow"], FIELDS) == frozenset({"flow"})
    too_long = '{"burngas":"on","curflowtemp":1' + "0" * 5000 + "}"
    assert signals_reported(too_long, ["flame", "flow"], FIELDS) == NOTHING
    assert signals_reported('{"curflowtemp":1e400}', ["flow"], FIELDS) == NOTHING  # infinity


@pytest.mark.parametrize(
    "payload",
    ["", " ", "OFF", "{}", '{"burngas":"on","curflowtemp":40}', "[1]", b"\xff", "null"],
)
@pytest.mark.parametrize("fields", [None, FIELDS, {}])
def test_a_message_never_reports_more_than_the_topic_was_heard_for(
    payload: str | bytes, fields: dict[str, str] | None
) -> None:
    """No message makes a signal's age younger than its topic allowed before I19.4: what one
    reports is always among the signals its topic is heard for."""
    assert signals_reported(payload, ["flame"], fields) <= {"flame"}
