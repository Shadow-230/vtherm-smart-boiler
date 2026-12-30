"""The plugin's journal (``docs/en/development/plans/plan-i10-boiler-page.md``, I10.6): what it
decided and why, from one look at control and the alarms to the next — the heat call on and off, a
water setpoint change of at least 1 K with its reason, a circuit's need holding the water, control
handed back and taken again, an alarm raised and cleared — kept 14 days, 2,000 entries at most."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.curve import OutdoorSource
from custom_components.vtherm_smart_boiler.core.journal import (
    CHANGES_MAX,
    JOURNAL_DAYS,
    JOURNAL_MAX,
    STILL_ON,
    TEXT_MAX,
    WHY_MAX,
    Cause,
    Change,
    Ended,
    Entry,
    JournalState,
    Kind,
    Observed,
    entry_from_stored,
    entry_to_stored,
    follow,
    on_at_stop,
    option_changes,
    option_fields,
    prune,
    settings_saved,
    start_cause,
    stopped,
)
from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import CutoffState, CutoffStatus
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


def test_heating_held_through_vts_delay() -> None:
    """I23.2: heating held on through VT's activation delay is journaled as it begins, with
    control's reasons — once, while the call stays on; again only after it ended. At a start
    under such a hold it comes with the takeover."""
    held = replace(HEATING, reasons=("outdoor_sensor", "activation_delay_held"))
    entries = run(HEATING, held, held, HEATING, held)
    holds = [(e.kind, e.reasons, e.at) for e in entries if e.kind is Kind.DELAY_HOLD]
    assert holds == [
        (Kind.DELAY_HOLD, held.reasons, 60.0),
        (Kind.DELAY_HOLD, held.reasons, 240.0),
    ]
    assert not any(e.kind in (Kind.CALL_ON, Kind.CALL_OFF) for e in entries)
    _state, entries = follow(JournalState(), held, 0.0)
    assert [e.kind for e in entries] == [
        Kind.TOOK_OVER,
        Kind.CALL_ON,
        Kind.DELAY_HOLD,
        Kind.WATER,
    ]
    stored = entry_to_stored(entries[2])
    assert stored["kind"] == "delay_hold"
    assert entry_from_stored(stored) == entries[2]


def test_heating_held_for_vts_off_starts_no_entry_of_its_own() -> None:
    """W46: VT's "off" held says ``vt_off_held`` where it said ``demand``; the journal gets no new
    kind and no entry for the hold — VT's helper goes off up to some 96 times a day (the plan's
    "Out of scope") — and the heat call stays on across it, so no call-off or call-on entry
    either. Only ``activation_delay_held`` starts a ``delay_hold`` entry."""
    held = replace(HEATING, reasons=("outdoor_sensor", "vt_off_held"))
    entries = run(HEATING, held, held, held, HEATING)
    assert entries == []
    assert "vt_off_held" not in {kind.value for kind in Kind}
    delay = replace(HEATING, reasons=("outdoor_sensor", "activation_delay_held"))
    entries = run(HEATING, held, delay, held, HEATING)
    assert [e.kind for e in entries] == [Kind.DELAY_HOLD]  # the wait's hold, as ever


def test_a_water_entry_made_during_the_hold_of_vts_off_carries_its_reason() -> None:
    """W46: the water setpoint moving by 1 K or more while VT's "off" is held — an entry of the
    water kind with control's reasons then, ``vt_off_held`` among them; the call-off at the hold's
    end says ``no_demand`` as ever."""
    held = replace(HEATING, water=47.0, reasons=("outdoor_sensor", "vt_off_held"))
    ended = replace(IDLE, reasons=("outdoor_sensor", "no_demand"))
    entries = run(HEATING, held, ended)
    water = [e for e in entries if e.kind is Kind.WATER]
    assert [(e.value, e.previous, e.reasons) for e in water] == [
        (47.0, 45.0, ("outdoor_sensor", "vt_off_held"))
    ]
    assert [(e.kind, e.reasons) for e in entries if e.kind is Kind.CALL_OFF] == [
        (Kind.CALL_OFF, ("no_demand",))
    ]


def test_a_start_under_a_hold_of_vts_off_journals_no_delay_hold() -> None:
    """A first look in the hold of VT's "off" (a reload while it runs): the takeover, the call and
    the water as for any heating — no ``delay_hold``, which is the wait's."""
    held = replace(HEATING, reasons=("outdoor_sensor", "vt_off_held"))
    _state, entries = follow(JournalState(), held, 0.0)
    assert [e.kind for e in entries] == [Kind.TOOK_OVER, Kind.CALL_ON, Kind.WATER]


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


# --- I22.19: what a settings save changed, field by field ------------------------------------

UNITS = {
    "control.hard_min": "°C",
    "control.curve.shift": "K",
    "control.ramp_k_per_min": "K/min",
    "control.fall_k_per_min": "K/min",
    "circuits.max_flow": "°C",
    "monitor.add_water_below": "bar",
}
HIDDEN = frozenset({"mqtt_top", "mqtt_node"})
BEFORE: dict[str, object] = {
    "level": "simple",
    "signals": {"flow": "sensor.flow_old", "return": "sensor.return"},
    "boiler": {"connection": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "node-1"},
    "control": {"hard_min": 25.0, "curve": {"slope": 1.0, "shift": 0.0}, "ramp_k_per_min": 1.0},
    "circuits": [
        {"id": "main", "control": "unmixed_shared", "max_flow": 45.0, "zones": ["climate.a"]},
        {"id": "c2", "control": "mixed"},
    ],
}


def changes_of(before: object, after: object) -> dict[str, Change]:
    found = option_changes(before, after, units=UNITS, redacted=HIDDEN)
    assert len({change.field for change in found}) == len(found)
    return {change.field: change for change in found}


def test_a_save_lists_each_changed_field_before_and_after_with_its_unit() -> None:
    after = {
        **BEFORE,
        "signals": {"flow": "sensor.flow_new", "return": "sensor.return"},
        "control": {"hard_min": 30.0, "curve": {"slope": 1.0, "shift": 1.5}, "ramp_k_per_min": 1.0},
        "circuits": [
            {"id": "main", "control": "unmixed_shared", "max_flow": 40.0, "zones": ["climate.a"]},
            {"id": "c2", "control": "mixed"},
        ],
    }
    found = changes_of(BEFORE, after)
    assert found == {
        # Entities as their IDs.
        "signals.flow": Change("signals.flow", "sensor.flow_old", "sensor.flow_new"),
        "control.hard_min": Change("control.hard_min", 25.0, 30.0, "°C"),
        "control.curve.shift": Change("control.curve.shift", 0.0, 1.5, "K"),
        # A circuit by its place in the list, its unit by its key.
        "circuits.1.max_flow": Change("circuits.1.max_flow", 45.0, 40.0, "°C"),
    }


def test_the_fall_rate_is_listed_with_its_unit_set_changed_and_emptied() -> None:
    """W55: ``control.fall_k_per_min`` is told in K/min (shown in Home Assistant's own unit by the
    journal's page), beside the ramp's, and apart from it."""

    def fall(value: object) -> dict[str, object]:
        return {"control": {"hard_min": 25.0, "ramp_k_per_min": 1.0, "fall_k_per_min": value}}

    none: dict[str, object] = {"control": {"hard_min": 25.0, "ramp_k_per_min": 1.0}}
    key = "control.fall_k_per_min"
    assert changes_of(none, fall(4.0)) == {key: Change(key, None, 4.0, "K/min")}
    assert changes_of(fall(4.0), fall(0.5)) == {key: Change(key, 4.0, 0.5, "K/min")}
    assert changes_of(fall(0.5), none) == {key: Change(key, 0.5, None, "K/min")}  # emptied
    assert changes_of(fall(4.0), fall(4)) == {}  # the same value
    ramp_too = {"control": {"hard_min": 25.0, "ramp_k_per_min": 2.0, "fall_k_per_min": 4.0}}
    assert set(changes_of(fall(4.0), ramp_too)) == {"control.ramp_k_per_min"}  # told apart


def test_a_fall_rate_that_is_not_a_number_is_told_readable_never_as_nan() -> None:
    before = {"control": {"fall_k_per_min": 4.0}}
    found = changes_of(before, {"control": {"fall_k_per_min": math.nan}})
    assert found["control.fall_k_per_min"].after == "nan"
    found = changes_of(before, {"control": {"fall_k_per_min": "fast"}})
    assert found["control.fall_k_per_min"].after == "fast"


def test_a_save_that_changes_nothing_lists_nothing() -> None:
    assert option_changes(BEFORE, dict(BEFORE), units=UNITS, redacted=HIDDEN) == ()
    assert option_changes({}, {}, units=UNITS, redacted=HIDDEN) == ()
    # An integer and the same float are the same value; a flag and a number are not.
    assert changes_of({"control": {"hard_min": 25}}, {"control": {"hard_min": 25.0}}) == {}
    assert set(changes_of({"boiler": {"bypass": True}}, {"boiler": {"bypass": 1}})) == {
        "boiler.bypass"
    }


def test_the_pause_switch_is_noted_when_it_is_turned_on_and_off() -> None:
    """W64.3: the switch is an option like the bypass: its change is listed, and a save that
    keeps it lists nothing."""
    on = {"boiler": {"count_pauses": True}}
    off = {"boiler": {"count_pauses": False}}
    found = changes_of(off, on)
    assert set(found) == {"boiler.count_pauses"}
    assert found["boiler.count_pauses"].before is False
    assert found["boiler.count_pauses"].after is True
    assert set(changes_of(on, off)) == {"boiler.count_pauses"}
    assert changes_of(on, dict(on)) == {}


def test_the_mqtt_top_topic_and_node_say_only_that_they_changed() -> None:
    after = {**BEFORE, "boiler": {"connection": "otgw_mqtt", "mqtt_top": "GW", "mqtt_node": "n"}}
    found = changes_of(BEFORE, after)
    assert found == {
        "boiler.mqtt_top": Change("boiler.mqtt_top", None, None, redacted=True),
        "boiler.mqtt_node": Change("boiler.mqtt_node", None, None, redacted=True),
    }
    # Set where there was none, and gone: told alike, never the value.
    assert changes_of({}, {"boiler": {"mqtt_top": "GW"}}) == {
        "boiler.mqtt_top": Change("boiler.mqtt_top", None, None, redacted=True)
    }
    assert changes_of({"control": {"mqtt_node": "n"}}, {}) == {
        "control.mqtt_node": Change("control.mqtt_node", None, None, redacted=True)
    }


def test_a_field_added_or_removed_by_a_migration_reads_as_none_on_its_other_side() -> None:
    before = {"control": {"hard_min": 25.0, "frost_limit": 5.0}}
    after = {"control": {"hard_min": 25.0, "hard_min_for": "condensing"}}
    assert changes_of(before, after) == {
        "control.frost_limit": Change("control.frost_limit", 5.0, None),
        "control.hard_min_for": Change("control.hard_min_for", None, "condensing"),
    }
    # A circuit added and one taken out, each field by its place.
    two = {"circuits": [{"id": "main", "control": "mixed"}, {"id": "c2", "control": "fixed"}]}
    one = {"circuits": [{"id": "main", "control": "mixed"}]}
    assert set(changes_of(one, two)) == {"circuits.2.id", "circuits.2.control"}
    assert changes_of(two, one)["circuits.2.control"] == Change("circuits.2.control", "fixed", None)


def test_values_of_the_wrong_type_are_told_as_they_are_and_never_break_the_save() -> None:
    nan = float("nan")
    wrong: dict[object, object] = {
        "signals": ["sensor.flow"],  # a section of another shape
        "control": {"hard_min": "warm", "ramp_k_per_min": nan, "curve": 3},
        "circuits": {"id": "main"},
        "monitor": {"add_water_below": object()},
        5: "a key that is no text",
    }
    found = changes_of(BEFORE, wrong)
    assert found["signals"].after == ("sensor.flow",)
    assert found["signals.flow"].before == "sensor.flow_old"
    assert found["control.hard_min"] == Change("control.hard_min", 25.0, "warm", "°C")
    assert found["control.ramp_k_per_min"].after == "nan"  # kept readable, never NaN in a store
    assert found["control.curve"].after == 3
    assert isinstance(found["monitor.add_water_below"].after, str)
    assert found["5"].after == "a key that is no text"
    # Options that are no mapping at all: every field gone, nothing raised.
    assert changes_of(BEFORE, None)["control.hard_min"].after is None
    assert changes_of("garbage", BEFORE)["control.hard_min"].before is None
    # A long text is cut; a save of many fields keeps the first ``CHANGES_MAX``.
    long = changes_of({}, {"boiler": {"name": "x" * 1000}})["boiler.name"]
    assert isinstance(long.after, str)
    assert len(long.after) <= TEXT_MAX
    many = option_changes(
        {}, {"signals": {f"s{k}": k for k in range(500)}}, units=UNITS, redacted=HIDDEN
    )
    assert len(many) == CHANGES_MAX


def test_every_field_the_options_store_by_its_name() -> None:
    """I22.20: the fields as the changes name them — the Settings tool reads them so."""
    fields = option_fields(BEFORE)
    assert fields["control.curve.slope"] == 1.0
    assert fields["circuits.2.control"] == "mixed"
    assert fields["circuits.1.zones"] == ("climate.a",)
    assert fields["boiler.mqtt_top"] == "OTGW"  # the tool tells it only as set
    assert option_fields(None) == option_fields(["a"]) == {}
    assert option_fields({"monitor": {}}) == {"monitor": None}


def test_an_entity_renamed_between_the_two_is_before_and_after() -> None:
    renamed = {**BEFORE, "circuits": [
        {"id": "main", "control": "unmixed_shared", "max_flow": 45.0, "zones": ["climate.b"]},
        {"id": "c2", "control": "mixed"},
    ]}  # fmt: skip
    assert changes_of(BEFORE, renamed) == {
        "circuits.1.zones": Change("circuits.1.zones", ("climate.a",), ("climate.b",))
    }


def test_a_settings_save_with_its_changes_kept_and_read_back() -> None:
    changes = (
        Change("control.hard_min", 25.0, 30.0, "°C"),
        Change("circuits.1.zones", ("climate.a",), ("climate.b",)),
        Change("boiler.mqtt_top", None, None, redacted=True),
    )
    entry = settings_saved(100.0, "settings", ("control",), changes)
    assert entry.changes == changes
    stored = entry_to_stored(entry)
    assert stored["changes"][0] == {
        "field": "control.hard_min",
        "before": 25.0,
        "after": 30.0,
        "unit": "°C",
        "redacted": False,
    }
    assert stored["changes"][1]["after"] == ["climate.b"]
    assert entry_from_stored(stored) == entry
    # Kept before I22.19: no changes, read as it was.
    assert entry_from_stored({"at": 1.0, "kind": "settings", "reasons": ["control"]}) == Entry(
        1.0, Kind.SETTINGS, ("control",)
    )


@pytest.mark.parametrize(
    "raw",
    [
        "control.hard_min",
        {"before": 1.0, "after": 2.0},
        {"field": 3, "before": 1.0, "after": 2.0},
        {"field": "control.hard_min", "before": {"a": 1}, "after": 2.0},
        {"field": "control.hard_min", "before": 1.0, "after": 2.0, "unit": 5},
        {"field": "control.hard_min", "before": 1.0, "after": 2.0, "redacted": "no"},
        {"field": "control.hard_min", "before": [1.0, [2.0]], "after": 2.0},
    ],
)
def test_a_change_that_cannot_be_read_is_left_out_and_the_entry_stays(raw: object) -> None:
    kept = {"field": "control.hard_min", "before": 1.0, "after": 2.0, "unit": "°C"}
    entry = entry_from_stored(
        {"at": 1.0, "kind": "settings", "reasons": ["control"], "changes": [raw, kept]}
    )
    assert entry is not None
    assert entry.changes == (Change("control.hard_min", 1.0, 2.0, "°C"),)
    whole = entry_from_stored({"at": 1.0, "kind": "settings", "changes": "everything"})
    assert whole == Entry(1.0, Kind.SETTINGS)


# --- I28.5: a mixed circuit's target and its safety closes -------------------------------------


def mixed(*targets: float, closed: dict[str, str] | None = None, look: Observed = HEATING) -> list:
    return [replace(look, mixing_targets={"floor": t}, mixing_closed=closed or {}) for t in targets]


def test_a_mixed_circuit_s_target_from_its_first_value_then_steps_of_at_least_1_k() -> None:
    entries = run(IDLE, *mixed(30.0, 30.5, 30.9, 31.0, 29.9, 29.0))
    found = [(e.subject, e.value, e.previous) for e in entries if e.kind is Kind.MIXING_TARGET]
    assert found == [("floor", 30.0, None), ("floor", 31.0, 30.0), ("floor", 29.9, 31.0)]


def test_a_mixed_circuit_s_target_starts_again_after_control_was_given_back() -> None:
    entries = run(*mixed(30.0), OFF, *mixed(30.4))
    found = [(e.value, e.previous) for e in entries if e.kind is Kind.MIXING_TARGET]
    assert found == [(30.4, None)]
    state, first = follow(JournalState(), mixed(30.0)[0], 0.0)
    assert [e.value for e in first if e.kind is Kind.MIXING_TARGET] == [30.0]
    assert state.mixing == {"floor": 30.0}


def test_nothing_of_a_mixed_circuit_is_journaled_while_control_does_not_drive_it() -> None:
    entries = run(OFF, *mixed(30.0, 35.0, look=OFF))
    assert not [e for e in entries if e.kind is Kind.MIXING_TARGET]


def test_a_circuit_gone_is_forgotten() -> None:
    state, _ = follow(JournalState(), mixed(30.0)[0], 0.0)
    state, _ = follow(state, replace(HEATING, mixing_targets={"other": 31.0}), 60.0)
    assert state.mixing == {"other": 31.0}


def test_a_safety_close_is_journaled_once_with_its_cause() -> None:
    hot = {"floor": "too_hot"}
    lost = {"floor": "sensor_lost"}
    looks = [*mixed(30.0), *mixed(30.0, closed=hot), *mixed(30.0, closed=hot)]
    looks += [*mixed(30.0, closed=lost), *mixed(30.0), *mixed(30.0, closed=hot)]
    entries = [e for e in run(*looks) if e.kind is Kind.MIXING_CLOSED]
    assert [(e.subject, e.cause) for e in entries] == [
        ("floor", "too_hot"),
        ("floor", "sensor_lost"),
        ("floor", "too_hot"),
    ]
    stored = entry_from_stored(entry_to_stored(entries[0]))
    assert stored == entries[0]


def test_the_stop_keeps_the_targets_last_journaled() -> None:
    state, _ = follow(JournalState(), mixed(30.0)[0], 0.0)
    state, _ = stopped(state, 60.0, Cause.RELOAD)
    assert state.mixing == {"floor": 30.0}


# --- W33: the outdoor cut-off's start and end (the owner's decisions of 2026-12-18) -------------


def cut(
    look: Observed,
    holding: bool | None,
    value: float | None = 25.0,
    status: CutoffStatus | None = None,
    source: OutdoorSource | None = OutdoorSource.SENSOR,
) -> Observed:
    """``look`` with the cut-off holding (or not, or ``None``: this look does not tell it) at
    ``value``, read from ``source``."""
    if holding is None:
        return replace(look, cutoff=None)
    if status is None:
        status = CutoffStatus.HOLDING if holding else CutoffStatus.BELOW
    state = CutoffState(
        holding=holding,
        status=status,
        value=value,
        source=source,
        threshold=20.0,
        band=1.0,
    )
    return replace(look, cutoff=state)


def cutoff_entries(entries: list[Entry]) -> list[Entry]:
    return [e for e in entries if e.kind in (Kind.CUTOFF_START, Kind.CUTOFF_END)]


def test_the_cutoff_starting_and_ending_are_one_entry_each() -> None:
    held = replace(IDLE, reasons=("outdoor_cutoff",))
    looks = [cut(HEATING, False, 18.0), cut(held, True, 25.0), cut(held, True, 24.0)]
    looks += [cut(HEATING, False, 18.5)]
    entries = cutoff_entries(run(*looks))
    assert len(entries) == 2
    start, end = entries
    assert start.kind is Kind.CUTOFF_START
    assert end.kind is Kind.CUTOFF_END
    assert start.at == 60.0
    assert end.at == 180.0


def test_nothing_is_journaled_inside_the_band() -> None:
    """Holding at 25, then 19.8, 19.2, 20.0: still holding — no entry; not holding in the band:
    none either."""
    held = replace(IDLE, reasons=("outdoor_cutoff",))
    looks = [cut(HEATING, False, 19.5), cut(HEATING, False, 19.8)]
    looks += [cut(held, True, 25.0), cut(held, True, 19.8), cut(held, True, 19.2)]
    looks += [cut(held, True, 20.0)]
    entries = cutoff_entries(run(*looks))
    assert len(entries) == 1  # the start only


def test_the_start_and_the_end_carry_the_value_read() -> None:
    held = replace(IDLE, reasons=("outdoor_cutoff",))
    entries = cutoff_entries(
        run(cut(HEATING, False, 18.0), cut(held, True, 21.5), cut(HEATING, False, 18.5))
    )
    assert [e.value for e in entries] == [21.5, 18.5]
    assert [e.reasons for e in entries] == [("sensor",), ("sensor",)]
    assert [e.threshold for e in entries] == [20.0, 20.0]


def test_the_end_says_what_it_ended_into_and_the_start_no_cause() -> None:
    held = replace(IDLE, reasons=("outdoor_cutoff",))
    looks = [cut(HEATING, False, 18.0), cut(held, True, 25.0)]
    looks += [cut(HEATING, False, None, CutoffStatus.NO_LIVE_READING, None)]
    start, end = cutoff_entries(run(*looks))
    assert start.cause is None
    assert end.cause == "no_live_reading"
    # No source known: the entry names none; the threshold of the look before stays.
    assert end.reasons == ()
    assert end.value is None


def test_a_cutoff_holding_at_the_first_look_is_journaled_as_a_start() -> None:
    held = replace(IDLE, reasons=("outdoor_cutoff",))
    _state, entries = follow(JournalState(), cut(held, True, 25.0), 0.0)
    [start] = cutoff_entries(list(entries))
    assert start.kind is Kind.CUTOFF_START
    assert start.value == 25.0
    # Not holding at the first look: nothing to tell.
    _state, entries = follow(JournalState(), cut(HEATING, False, 18.0), 0.0)
    assert cutoff_entries(list(entries)) == []


def test_the_cutoff_holding_with_vts_helper_off_is_journaled_all_the_same() -> None:
    """The status is ``holding`` whether or not VT calls: the journal tells the hold itself."""
    idle = replace(IDLE, reasons=("no_demand",))
    entries = cutoff_entries(run(cut(HEATING, False, 18.0), cut(idle, True, 22.0)))
    assert len(entries) == 1


def test_a_look_that_cannot_tell_the_cutoff_leaves_it_as_it_was() -> None:
    """Negative: not known (``None``) is neither a start nor an end."""
    held = replace(IDLE, reasons=("outdoor_cutoff",))
    looks = [cut(HEATING, False, 18.0), cut(held, True, 25.0), cut(held, None, None)]
    looks += [cut(held, True, 26.0)]
    entries = cutoff_entries(run(*looks))
    assert len(entries) == 1


def test_a_run_without_the_cutoff_journals_none() -> None:
    """The fields' defaults are "not holding": the existing looks make no entry."""
    assert cutoff_entries(run(IDLE, HEATING, IDLE, OFF, HEATING)) == []


def test_a_cutoff_entry_survives_the_store() -> None:
    held = replace(IDLE, reasons=("outdoor_cutoff",))
    [start, end] = cutoff_entries(
        run(cut(HEATING, False, 18.0), cut(held, True, 21.5), cut(HEATING, False, 18.5))
    )
    for entry in (start, end):
        assert entry_from_stored(entry_to_stored(entry)) == entry


@pytest.mark.parametrize(
    "value", ["warm", math.nan, math.inf, True], ids=["text", "nan", "inf", "bool"]
)
def test_a_stored_cutoff_entry_with_a_wrong_value_never_crashes(value: object) -> None:
    """Negative: read back as an entry without the value, or left out — never a crash and never a
    non-finite number kept."""
    for kind in (Kind.CUTOFF_START.value, Kind.CUTOFF_END.value):
        entry = entry_from_stored({"at": 1.0, "kind": kind, "value": value})
        if entry is not None:
            assert entry.value is None or math.isfinite(entry.value)


# --- W32 (Q2): what a probe of the setpoint found --------------------------------------------

PROBE_KINDS = (Kind.LOWEST_WATER_FOUND, Kind.PROBE_NOT_FOLLOWED)


def test_the_probes_two_findings_are_kinds_of_their_own() -> None:
    assert {kind.value for kind in PROBE_KINDS} == {"lowest_water_found", "probe_not_followed"}


@pytest.mark.parametrize("kind", PROBE_KINDS, ids=lambda kind: kind.value)
def test_a_probes_entry_survives_the_store_with_both_its_values(kind: Kind) -> None:
    entry = Entry(100.0, kind, value=43.3, previous=37.5)
    assert entry_from_stored(entry_to_stored(entry)) == entry
    stored = entry_to_stored(entry)
    assert (stored["kind"], stored["value"], stored["previous"]) == (kind.value, 43.3, 37.5)


@pytest.mark.parametrize("kind", PROBE_KINDS, ids=lambda kind: kind.value)
def test_a_probes_entry_without_a_value_is_kept_as_it_is(kind: Kind) -> None:
    """The value may be unknown (the read-back was gone when the verdict came): the entry stays,
    with none."""
    entry = Entry(100.0, kind, value=None, previous=None)
    assert entry_from_stored(entry_to_stored(entry)) == entry


@pytest.mark.parametrize("kind", PROBE_KINDS, ids=lambda kind: kind.value)
@pytest.mark.parametrize("key", ["value", "previous"])
@pytest.mark.parametrize("bad", ["warm", math.nan, math.inf, -math.inf, True, [], {}], ids=repr)
def test_a_stored_probe_entry_with_a_wrong_value_never_crashes_nor_keeps_it(
    kind: Kind, key: str, bad: object
) -> None:
    """Negative: read back as an entry without the value, or left out — never a crash and never a
    non-finite number, a flag or a text kept."""
    entry = entry_from_stored({"at": 1.0, "kind": kind.value, key: bad})
    if entry is not None:
        assert getattr(entry, key) is None


def test_a_probes_entries_are_pruned_like_any_other() -> None:
    old = Entry(1.0, Kind.LOWEST_WATER_FOUND, value=43.3, previous=37.5)
    kept = Entry(JOURNAL_DAYS * 86400.0 + 100.0, Kind.PROBE_NOT_FOLLOWED, value=43.3, previous=45.5)
    assert prune([old, kept], kept.at) == [kept]
