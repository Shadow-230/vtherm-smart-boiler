"""The plugin's journal (``docs/en/development/plans/plan-0.2-i10.md``, I10.6): what it decided
and why, from one look at control and the alarms to the next — the heat call on and off, a water
setpoint change of at least 1 K with its reason, a circuit's need holding the water, control
handed back and taken again, an alarm raised and cleared — kept 14 days, 2,000 entries at most."""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.journal import (
    JOURNAL_DAYS,
    JOURNAL_MAX,
    STILL_ON,
    WHY_MAX,
    Cause,
    Ended,
    Entry,
    JournalState,
    Kind,
    Observed,
    entry_from_stored,
    entry_to_stored,
    follow,
    on_at_stop,
    prune,
    settings_saved,
    start_cause,
    stopped,
)
from custom_components.vtherm_smart_boiler.core.why import Fact, Unit, Why

DAY = 86400.0

IDLE = Observed(
    controlling=True,
    called=False,
    call_reason="no_demand",
    water=None,
    reasons=("no_demand",),
    alarms={},
)
HEATING = Observed(
    controlling=True,
    called=True,
    call_reason=None,
    water=45.0,
    reasons=("demand", "outdoor_sensor"),
    alarms={},
)
OFF = Observed(
    controlling=False,
    called=None,
    call_reason="not_controlling",
    water=None,
    reasons=("control_off",),
    alarms={},
)


def run(*looks: Observed, start: float = 0.0) -> list[Entry]:
    """The entries of a run of looks, one a minute, after the first: what changed since it (the
    first look's own entries, a start's, are tested apart)."""
    state = JournalState()
    out: list[Entry] = []
    for k, look in enumerate(looks):
        state, entries = follow(state, look, start + 60.0 * k)
        if k:
            out.extend(entries)
    return out


def test_a_start_under_control_journals_the_boiler_taken_again() -> None:
    """J4 I10.10, F18: a start under control — a restart, a reload — takes the boiler again:
    the takeover, the heat call, a circuit's need and the water as it takes them. Without
    control nothing of control (I20.5: an alarm on is journaled, below)."""
    need = replace(HEATING, reasons=("circuit_asks", "limit_circuit_need"))
    _state, entries = follow(JournalState(), need, 0.0)
    assert [(e.kind, e.reasons, e.value) for e in entries] == [
        (Kind.TOOK_OVER, need.reasons, None),
        (Kind.CALL_ON, need.reasons, None),
        (Kind.WATER, need.reasons, 45.0),
        (Kind.CIRCUIT_NEED, need.reasons, 45.0),
    ]
    state, entries = follow(JournalState(), IDLE, 0.0)
    assert [e.kind for e in entries] == [Kind.TOOK_OVER]
    # The water taken is the baseline of its steps, as any first water of a session.
    _state, entries = follow(state, replace(HEATING, water=45.0), 60.0)
    assert [(e.kind, e.value, e.previous) for e in entries if e.kind is Kind.WATER] == [
        (Kind.WATER, 45.0, None)
    ]
    assert follow(JournalState(), OFF, 0.0)[1] == ()


def test_the_heat_call_on_and_off_with_their_reasons() -> None:
    entries = run(IDLE, HEATING, IDLE)
    assert [(e.kind, e.reasons) for e in entries if e.kind in (Kind.CALL_ON, Kind.CALL_OFF)] == [
        (Kind.CALL_ON, ("demand", "outdoor_sensor")),
        (Kind.CALL_OFF, ("no_demand",)),
    ]
    assert [e.at for e in entries if e.kind is Kind.CALL_ON] == [60.0]


def test_a_call_that_ends_unknown_ends_with_why() -> None:
    waiting = replace(IDLE, called=None, call_reason="waiting_data", reasons=("zones_unknown",))
    entries = run(IDLE, HEATING, waiting)
    assert (entries[-1].kind, entries[-1].reasons) == (Kind.CALL_OFF, ("waiting_data",))
    # From unknown to off, nothing: no call was on.
    assert run(waiting, IDLE) == []


def test_the_water_from_its_first_value_then_steps_of_at_least_1_k() -> None:
    looks = [IDLE] + [replace(HEATING, water=w) for w in (45.0, 45.5, 45.9, 46.0, 44.9, 44.0)]
    water = [(e.value, e.previous) for e in run(*looks) if e.kind is Kind.WATER]
    # 45 first; 46.0 is 1 K from the 45 last journaled, 45.5 and 45.9 not; 44.9 is 1.1 K below
    # 46; 44.0 only 0.9 K below 44.9.
    assert water == [(45.0, None), (46.0, 45.0), (44.9, 46.0)]


def test_the_water_says_why() -> None:
    held = replace(HEATING, water=30.0, reasons=("demand", "limit_hard_min"))
    entries = [e for e in run(IDLE, HEATING, held) if e.kind is Kind.WATER]
    assert entries[-1].reasons == ("demand", "limit_hard_min")


def test_the_water_starts_again_after_control_was_given_back() -> None:
    entries = run(IDLE, HEATING, OFF, IDLE, replace(HEATING, water=45.4))
    assert [(e.value, e.previous) for e in entries if e.kind is Kind.WATER] == [
        (45.0, None),
        (45.4, None),
    ]


def test_a_circuit_need_holding_the_water() -> None:
    need = replace(HEATING, water=55.0, reasons=("circuit_asks", "limit_circuit_need"))
    entries = run(HEATING, need, need, HEATING)
    kinds = [e.kind for e in entries if e.kind in (Kind.CIRCUIT_NEED, Kind.CIRCUIT_NEED_END)]
    assert kinds == [Kind.CIRCUIT_NEED, Kind.CIRCUIT_NEED_END]
    assert next(e for e in entries if e.kind is Kind.CIRCUIT_NEED).value == 55.0


def test_control_handed_back_and_taken_again() -> None:
    back = replace(OFF, reasons=("alarm_hand_back",))
    entries = run(HEATING, back, IDLE)
    control = [(e.kind, e.reasons) for e in entries if e.kind in (Kind.HANDED_BACK, Kind.TOOK_OVER)]
    assert control == [
        (Kind.HANDED_BACK, ("alarm_hand_back",)),
        (Kind.TOOK_OVER, ("no_demand",)),
    ]
    # The call ends with the hand-back, and says so.
    assert (Kind.CALL_OFF, ("not_controlling",)) in [(e.kind, e.reasons) for e in entries]


def test_an_alarm_raised_its_level_changed_and_cleared() -> None:
    """I20.5: a level changed while the alarm stays on is an entry of its own, old and new — not
    a new start; each end says how long the alarm lasted and that it cleared."""
    warning = replace(IDLE, alarms={"alarm_pressure_low": "warning"})
    alarm = replace(IDLE, alarms={"alarm_pressure_low": "alarm", "alarm_write_failed": "alarm"})
    entries = run(IDLE, warning, warning, alarm, IDLE)
    assert [(e.kind, e.subject, e.level, e.was_level) for e in entries] == [
        (Kind.ALARM_ON, "alarm_pressure_low", "warning", None),
        (Kind.ALARM_CHANGED, "alarm_pressure_low", "alarm", "warning"),
        (Kind.ALARM_ON, "alarm_write_failed", "alarm", None),
        (Kind.ALARM_OFF, "alarm_pressure_low", None, None),
        (Kind.ALARM_OFF, "alarm_write_failed", None, None),
    ]
    ends = [(e.cause, e.duration) for e in entries if e.kind is Kind.ALARM_OFF]
    assert ends == [(Ended.CLEARED, 180.0), (Ended.CLEARED, 60.0)]


def test_an_alarm_that_cannot_be_judged_now_stays_as_it_was() -> None:
    on = replace(IDLE, alarms={"alarm_pressure_low": "alarm"})
    unknown = replace(IDLE, alarms={"alarm_pressure_low": None})
    entries = run(IDLE, on, unknown, unknown, IDLE)
    assert [e.kind for e in entries] == [Kind.ALARM_ON, Kind.ALARM_OFF]
    assert (entries[-1].at, entries[-1].duration) == (240.0, 180.0)
    assert run(IDLE, unknown, IDLE) == []


def test_settings_saved_name_where_from_and_what() -> None:
    entry = settings_saved(100.0, "page", ("curve",))
    assert (entry.kind, entry.subject, entry.reasons) == (Kind.SETTINGS, "page", ("curve",))


def test_kept_14_days_and_2000_entries_the_oldest_dropped_first() -> None:
    assert (JOURNAL_DAYS, JOURNAL_MAX) == (14, 2000)
    now = 30 * DAY
    old = Entry(now - 15 * DAY, Kind.STARTED)
    kept = [Entry(now - DAY + k, Kind.CALL_ON) for k in range(2100)]
    pruned = prune([old, *kept], now)
    assert len(pruned) == JOURNAL_MAX
    assert pruned[0] == kept[100]
    assert pruned[-1] == kept[-1]


def test_an_entry_kept_and_read_back() -> None:
    entry = Entry(
        12.5,
        Kind.WATER,
        reasons=("demand",),
        value=45.04,
        previous=44.0,
        subject=None,
        level=None,
    )
    assert entry_from_stored(entry_to_stored(entry)) == entry
    alarm = Entry(3.0, Kind.ALARM_ON, subject="alarm_pressure_low", level="warning")
    assert entry_from_stored(entry_to_stored(alarm)) == alarm
    # I20.5: the new fields, each optional.
    for new in (
        Entry(4.0, Kind.ALARM_ON, subject="long_burn", level="warning", cause=STILL_ON, since=1.0),
        Entry(5.0, Kind.ALARM_OFF, ("water_too_cool",), subject="long_burn", cause="cleared",
              duration=3600.0),
        Entry(6.0, Kind.ALARM_CHANGED, ("water_too_cool",), subject="long_burn",
              level="warning", was_level="warning", was_reason="room_not_warming"),
        Entry(7.0, Kind.STARTED, cause=Cause.UPDATE),
        Entry(8.0, Kind.STOPPED, cause=Cause.SETTINGS),
    ):  # fmt: skip
        assert entry_from_stored(entry_to_stored(new)) == new


def test_older_entries_stay_readable_as_they_are() -> None:
    """I20.5: entries kept before it — an end without its cause or length, a stop without its
    cause — read as they were: nothing is migrated, nothing guessed."""
    assert entry_from_stored({"at": 1.0, "kind": "alarm_off", "subject": "long_burn"}) == Entry(
        1.0, Kind.ALARM_OFF, subject="long_burn"
    )
    assert entry_from_stored({"at": 2.0, "kind": "stopped"}) == Entry(2.0, Kind.STOPPED)


WHY_COOL = Why((Fact("finding", "water_too_cool", Unit.CODE),))
WHY_ROOM = Why((Fact("finding", "room_not_warming", Unit.CODE),))


def test_an_event_raised_keeps_its_why_and_a_new_finding_is_a_new_entry() -> None:
    """I16.2: the evidence taken when an event comes on is kept with its entry, the finding as
    its reason; a new finding while it stays on — the long burn's class changing — is an entry
    of its own with its own evidence; the same finding again is nothing. An event that cannot be
    judged now keeps what it found."""
    room = replace(
        IDLE,
        alarms={"long_burn": "warning"},
        findings={"long_burn": "room_not_warming"},
        whys={"long_burn": WHY_ROOM},
    )
    cool = replace(room, findings={"long_burn": "water_too_cool"}, whys={"long_burn": WHY_COOL})
    unknown = replace(IDLE, alarms={"long_burn": None})
    entries = run(IDLE, room, room, cool, unknown, cool, IDLE)
    assert [(e.kind, e.reasons, e.why) for e in entries] == [
        (Kind.ALARM_ON, ("room_not_warming",), WHY_ROOM),
        (Kind.ALARM_CHANGED, ("water_too_cool",), WHY_COOL),
        (Kind.ALARM_OFF, ("water_too_cool",), None),  # I20.5: what ended, its last finding
    ]
    # I20.5: the change says what the finding was.
    assert (entries[1].was_reason, entries[1].was_level) == ("room_not_warming", "warning")
    # Only the event's own entry carries it.
    calls = run(IDLE, replace(HEATING, whys={"long_burn": WHY_COOL}))
    assert all(e.why is None for e in calls)


def test_the_why_is_kept_on_the_newest_entries_only() -> None:
    """At most ``WHY_MAX`` entries keep their evidence: an older one keeps its line, without."""
    assert WHY_MAX == 100
    now = 30 * DAY
    entries = [
        Entry(now - DAY + k, Kind.ALARM_ON, subject="long_burn", why=WHY_COOL)
        for k in range(WHY_MAX + 5)
    ]
    pruned = prune(entries, now)
    assert len(pruned) == WHY_MAX + 5
    assert [e.why for e in pruned[:5]] == [None] * 5
    assert all(e.why == WHY_COOL for e in pruned[5:])


def test_an_entry_with_its_why_kept_and_read_back() -> None:
    entry = Entry(
        5.0,
        Kind.ALARM_ON,
        reasons=("water_too_cool",),
        subject="long_burn",
        level="warning",
        why=WHY_COOL,
    )
    stored = entry_to_stored(entry)
    assert stored["why"] == {"facts": [["finding", "water_too_cool", "code"]], "rows": []}
    assert entry_from_stored(stored) == entry
    # Evidence that cannot be read is left out; the entry stays.
    damaged = {**stored, "why": {"facts": "x"}}
    assert entry_from_stored(damaged) == replace(entry, why=None)


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "x",
        {},
        {"at": "noon", "kind": "water"},
        {"at": 1.0, "kind": "something"},
        {"at": 1.0, "kind": "water", "value": "hot"},
        {"at": 1.0, "kind": "water", "reasons": "demand"},
        {"at": 1.0, "kind": "alarm_off", "duration": "long"},
        {"at": 1.0, "kind": "stopped", "cause": 3},
    ],
)
def test_an_entry_that_cannot_be_read_is_left_out(raw: object) -> None:
    assert entry_from_stored(raw) is None


# --- I20.5: a complete journal ---------------------------------------------------------------

PRESSURE = "alarm_pressure_low"
FAILED = "alarm_write_failed"


def test_a_start_journals_each_alarm_on_still_on_where_the_last_stop_saw_it() -> None:
    """I20.5: after a start, an alarm on that was on at the last stop is opened again "still on
    after the restart", with when it came on; one on that was not is a start of its own; one off
    stays the silent baseline, and one not judged yet waits for its first judgement."""
    state = JournalState(was_on={PRESSURE: 100.0, "long_burn": None, "rooms_keep_calling": 5.0})
    first = replace(IDLE, alarms={PRESSURE: "warning", FAILED: "alarm", "rooms_keep_calling": None})
    state, entries = follow(state, first, 1000.0)
    alarms = [e for e in entries if e.kind is Kind.ALARM_ON]
    assert [(e.subject, e.level, e.cause, e.since) for e in alarms] == [
        (PRESSURE, "warning", STILL_ON, 100.0),
        (FAILED, "alarm", None, None),
    ]
    # Judged on later: still on after the restart all the same.
    calling = replace(first, alarms={**first.alarms, "rooms_keep_calling": "warning"})
    state, entries = follow(state, calling, 1060.0)
    assert [(e.kind, e.subject, e.cause, e.since) for e in entries] == [
        (Kind.ALARM_ON, "rooms_keep_calling", STILL_ON, 5.0)
    ]
    # Each end counts from when the alarm came on, the restart's gap included.
    _state, entries = follow(state, IDLE, 1120.0)
    assert [(e.subject, e.cause, e.duration) for e in entries] == [
        (PRESSURE, Ended.CLEARED, 1020.0),
        (FAILED, Ended.CLEARED, 120.0),
        ("rooms_keep_calling", Ended.CLEARED, 1115.0),
    ]
    # An alarm on with no start the journal keeps (older than its days): still on, its length
    # not told.
    state, _ = follow(JournalState(was_on={PRESSURE: None}), first, 0.0)
    _state, entries = follow(state, IDLE, 60.0)
    assert [(e.subject, e.duration) for e in entries if e.subject == PRESSURE] == [(PRESSURE, None)]


def test_a_stop_with_two_alarms_on_ends_each_then_the_stop_with_its_cause() -> None:
    """I20.5: at the plugin's stop each alarm still on ends "the plugin stopped" — "the settings
    changed" where a settings save stopped it — with how long it lasted, then the stop with its
    cause; a second stop adds nothing."""
    on = replace(
        IDLE, alarms={PRESSURE: "alarm", "long_burn": "warning"}, findings={"long_burn": "water"}
    )
    state, _ = follow(JournalState(), IDLE, 0.0)
    state, _ = follow(state, on, 60.0)
    after, entries = stopped(state, 600.0, Cause.HOME_ASSISTANT)
    assert [(e.kind, e.subject, e.cause, e.duration, e.reasons) for e in entries] == [
        (Kind.ALARM_OFF, PRESSURE, Ended.STOPPED, 540.0, ()),
        (Kind.ALARM_OFF, "long_burn", Ended.STOPPED, 540.0, ("water",)),
        (Kind.STOPPED, None, Cause.HOME_ASSISTANT, None, ()),
    ]
    assert stopped(after, 700.0, Cause.RELOAD)[1] == ()
    _after, entries = stopped(state, 600.0, Cause.SETTINGS)
    assert [e.cause for e in entries] == [Ended.SETTINGS, Ended.SETTINGS, Cause.SETTINGS]
    # Nothing looked at yet: the stop alone.
    assert [e.kind for e in stopped(JournalState(), 1.0, Cause.RELOAD)[1]] == [Kind.STOPPED]


def test_the_alarms_on_at_the_last_stop_read_from_the_journal() -> None:
    """I20.5: the alarms the last run left on — ended by its stop, or left open by a run whose
    stop was not journaled — with when each came on; a journal from before I20.5, whose stop
    ended its alarms unsaid, reads the same."""
    run1 = [
        Entry(0.0, Kind.STARTED),
        Entry(10.0, Kind.ALARM_ON, subject=PRESSURE, level="warning"),
        Entry(20.0, Kind.ALARM_CHANGED, subject=PRESSURE, level="alarm", was_level="warning"),
        Entry(30.0, Kind.ALARM_ON, subject=FAILED, level="alarm"),
        Entry(40.0, Kind.ALARM_OFF, subject=FAILED, cause=Ended.CLEARED, duration=10.0),
        Entry(50.0, Kind.ALARM_OFF, subject=PRESSURE, cause=Ended.STOPPED, duration=40.0),
        Entry(50.0, Kind.STOPPED, cause=Cause.RELOAD),
    ]
    assert on_at_stop(run1) == {PRESSURE: 10.0}
    # Opened again after the start, then the run cut off: still on since its first start.
    still = Entry(60.0, Kind.ALARM_ON, subject=PRESSURE, level="alarm", cause=STILL_ON, since=10.0)
    run2 = [*run1, Entry(60.0, Kind.STARTED), still]
    assert on_at_stop(run2) == {PRESSURE: 10.0}
    # The next run saw it clear at its start (silently): not on at its stop.
    assert on_at_stop([*run2, Entry(70.0, Kind.STARTED), Entry(80.0, Kind.STOPPED)]) == {}
    # Before I20.5: the stop ended what was on, unsaid; an end seen at no start is no alarm on.
    old = [
        Entry(0.0, Kind.STARTED),
        Entry(5.0, Kind.ALARM_OFF, subject=FAILED),
        Entry(10.0, Kind.ALARM_ON, subject="long_burn", level="warning"),
        Entry(20.0, Kind.ALARM_ON, subject="long_burn", level="warning", reasons=("x",)),
        Entry(30.0, Kind.STOPPED),
    ]
    assert on_at_stop(old) == {"long_burn": 10.0}
    # Its start older than the journal's days: on, since when not known.
    ended = Entry(50.0, Kind.ALARM_OFF, subject=PRESSURE, cause=Ended.STOPPED)
    assert on_at_stop([ended]) == {PRESSURE: None}
    assert on_at_stop([]) == {}


@pytest.mark.parametrize(
    ("last", "starting", "kept", "version", "cause"),
    [
        (Entry(1.0, Kind.STOPPED, cause=Cause.HOME_ASSISTANT), True, "1", "2", Cause.UPDATE),
        (
            Entry(1.0, Kind.STOPPED, cause=Cause.HOME_ASSISTANT),
            True,
            "1",
            "1",
            Cause.HOME_ASSISTANT,
        ),
        (None, True, None, "1", Cause.HOME_ASSISTANT),
        (Entry(1.0, Kind.STOPPED, cause=Cause.RELOAD), False, "1", "1", Cause.RELOAD),
        (Entry(1.0, Kind.STOPPED, cause=Cause.SETTINGS), False, "1", "1", Cause.SETTINGS),
        (Entry(1.0, Kind.STOPPED, cause=Cause.DISABLED), False, None, None, Cause.DISABLED),
        (Entry(1.0, Kind.STOPPED, cause=Cause.HOME_ASSISTANT), False, "1", "1", Cause.UNKNOWN),
        (Entry(1.0, Kind.STOPPED), False, None, "1", Cause.UNKNOWN),
        (Entry(1.0, Kind.CALL_ON), False, "1", "1", Cause.UNKNOWN),
        (None, False, None, None, Cause.UNKNOWN),
    ],
    ids=[
        "update",
        "ha",
        "ha_first",
        "reload",
        "settings",
        "enabled",
        "after_ha",
        "old_stop",
        "cut_off",
        "nothing",
    ],
)
def test_a_start_says_its_cause(
    last: Entry | None, starting: bool, kept: str | None, version: str | None, cause: Cause
) -> None:
    """I20.5: a new version is an update; else Home Assistant starting; else the stop just
    before, where it was a reload, a settings save or the entry disabled; else unknown."""
    entries = [] if last is None else [last]
    found = start_cause(
        entries, home_assistant_starting=starting, kept_version=kept, version=version
    )
    assert found is cause
