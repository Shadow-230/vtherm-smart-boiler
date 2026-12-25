"""W32: "Restore control" while another controller still holds its value (``research/2026-12-25-
w32-restored-still-held-spec.md``, S1–S8 and its two amendments) — written from that specification.

A session the user restored after control had stepped aside from another controller on the
setpoint's own read-back carries ``GuardState.after_outside``: the setpoint the other controller
showed at the latch (S1''). In it the setpoint guard's start phase — three attempts that each leave
the read-back at the value from before the plugin — ends in "another controller" (the one rewrite,
then the block) and no longer in "ignored from the start" (S2), unless the read-back is below every
value the attempts sent and is not the latch's value: that may be the boiler's own limit (S2'').
The field belongs to the setpoint guard alone (S3), lives one session (S4'), and judges nothing
else differently (S7).
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.guards import (
    DAY,
    REWRITE_WINDOW_S,
    START_ATTEMPTS,
    ChangeClass,
    GuardConfig,
    GuardEvent,
    GuardResult,
    GuardState,
    WriteAction,
    WriteKind,
    WriteType,
    after_hand_back,
    for_new_session,
)
from custom_components.vtherm_smart_boiler.core.loop import LoopState, new_session
from custom_components.vtherm_smart_boiler.core.relay import relay_for_new_session

from .test_guards import ECHOED, EXPIRING, HELD, OFF, ON, result_of, step

OTHER = 62.0  # the value another controller holds, and the baseline the new session reads
WANTED = 45.0
SPENT = -100.0  # the one rewrite was used 100 s before the session's start: spent for its day
BOTH = pytest.mark.parametrize("config", [EXPIRING, HELD], ids=["expiring", "held"])


def drive(
    state: GuardState,
    config: GuardConfig,
    until: float,
    read_back: float | None = OTHER,
    desired: float = WANTED,
    **context: object,
) -> list[tuple[float, GuardResult]]:
    """The first send at 0 (the read-back already at ``read_back``), then a step every 10 s up to
    ``until``; each step's result, in time order. A context value may be a function of the time."""

    def known(t: float) -> dict[str, object]:
        return {name: v(t) if callable(v) else v for name, v in context.items()}

    first = result_of(state, desired, read_back, 0.0, config, **known(0.0))
    assert first.action == WriteAction(desired, WriteKind.CHANGE)
    rows = [(0.0, first)]
    state = first.state
    for t in range(10, int(until) + 1, 10):
        result = result_of(state, desired, read_back, float(t), config, **known(float(t)))
        rows.append((float(t), result))
        state = result.state
    return rows


def events_of(rows: list[tuple[float, GuardResult]]) -> list[tuple[float, GuardEvent]]:
    return [(t, event) for t, result in rows for event in result.events]


def sends_of(rows: list[tuple[float, GuardResult]]) -> list[tuple[float, WriteKind]]:
    """The sends that count — an expiring override's repeats every 30 s left out."""
    sent = [(t, r.action.kind) for t, r in rows if r.action is not None]
    return [(t, kind) for t, kind in sent if kind is not WriteKind.KEEPALIVE]


# --- S2: the start phase's third failed attempt, with the value ---------------------------------


@BOTH
def test_s2_a_held_value_after_a_restore_is_another_controller_at_the_third_attempt(
    config: GuardConfig,
) -> None:
    """S2 (the day's rewrite spent, the usual case): the read-back stays at the other controller's
    value after each of the three sends, 120 s apart — blocked at once at the third, with
    OUTSIDE_CHANGE, no rewrite, no "ignored" event, nothing written again; never ignored."""
    rows = drive(GuardState(after_outside=OTHER, rewritten_at=SPENT), config, 900.0)
    assert events_of(rows) == [(360.0, GuardEvent.OUTSIDE_CHANGE)]
    assert sends_of(rows) == [
        (0.0, WriteKind.CHANGE),
        (120.0, WriteKind.RESEND),
        (240.0, WriteKind.RESEND),
    ]
    last = rows[-1][1].state
    assert last.blocked is GuardEvent.OUTSIDE_CHANGE
    assert not last.ignored
    assert rows[36][1].judged is ChangeClass.ANOTHER_CONTROLLER


@BOTH
def test_s2_with_the_rewrite_not_spent_one_rewrite_goes_out_then_the_block(
    config: GuardConfig,
) -> None:
    """S2 (restored more than a day after the one rewrite): the third failed attempt is answered
    by the one rewrite; not read back within 120 s, the block comes — one OUTSIDE_CHANGE, no
    "ignored" event, nothing written after it."""
    rows = drive(GuardState(after_outside=OTHER), config, 900.0)
    kinds = sends_of(rows)
    assert [kind for _t, kind in kinds].count(WriteKind.REWRITE) == 1
    assert kinds[:3] == [
        (0.0, WriteKind.CHANGE),
        (120.0, WriteKind.RESEND),
        (240.0, WriteKind.RESEND),
    ]
    rewrite_at = next(t for t, kind in kinds if kind is WriteKind.REWRITE)
    assert rewrite_at == 360.0
    [(blocked_at, event)] = events_of(rows)
    assert event is GuardEvent.OUTSIDE_CHANGE
    assert rewrite_at + 120.0 <= blocked_at <= rewrite_at + 140.0
    assert all(t <= rewrite_at for t, _kind in kinds)  # nothing after the rewrite
    assert rows[-1][1].state.blocked is GuardEvent.OUTSIDE_CHANGE


@BOTH
def test_s2_a_rewrite_that_takes_is_no_other_controller(config: GuardConfig) -> None:
    """S2, negative: the other controller let go before the rewrite — the plugin's value is read
    back and held: no block, no event, nothing ignored."""
    rows = drive(GuardState(after_outside=OTHER), config, 360.0)
    state = rows[-1][1].state
    for t in range(370, 700, 10):
        result = result_of(state, WANTED, WANTED, float(t), config)
        assert result.events == ()
        state = result.state
    assert state.blocked is None
    assert not state.ignored


@BOTH
def test_without_the_value_the_same_run_is_ignored_from_the_start_as_before(
    config: GuardConfig,
) -> None:
    """S5': an ordinary session — first start, restart, off and on with no such latch before —
    still ends in "ignored from the start": one IGNORED event at the third attempt, no block, no
    rewrite, nothing written again. (Unchanged behaviour: passes without the new code.)"""
    rows = drive(GuardState(rewritten_at=SPENT), config, 900.0)
    assert events_of(rows) == [(360.0, GuardEvent.IGNORED)]
    assert not [1 for _t, kind in sends_of(rows) if kind is WriteKind.REWRITE]
    last = rows[-1][1].state
    assert last.ignored
    assert last.blocked is None


def test_s2_the_third_attempt_is_the_start_attempts_number() -> None:
    """The number of failed attempts the flag waits for is the start phase's, not another one.
    (Unchanged: passes without the new code.)"""
    assert START_ATTEMPTS == 3


@BOTH
def test_s2_attempts_with_a_trace_of_an_outage_do_not_count_with_the_value_either(
    config: GuardConfig,
) -> None:
    """S2: an outage seen at 50 s marks the attempts of 0, 120 and 240 s (a trace until 350 s): not
    counted, sent again; the three that count are those of 360, 480 and 600 s — the block at 720 s,
    nothing before. Negative: no event of any kind earlier."""
    rows = drive(
        GuardState(after_outside=OTHER, rewritten_at=SPENT),
        config,
        900.0,
        outage_at=50.0,
    )
    assert events_of(rows) == [(720.0, GuardEvent.OUTSIDE_CHANGE)]
    assert not rows[-1][1].state.ignored


def test_s2_a_read_back_unknown_in_an_attempt_makes_no_judgement_with_the_value() -> None:
    """S2, boundary (missing): an unknown read-back is a trace — that attempt does not count, so
    the block comes later than with the read-back known throughout; no crash, never ignored."""
    state = GuardState(after_outside=OTHER, rewritten_at=SPENT)
    state, _, _ = step(state, WANTED, OTHER, 0.0, EXPIRING)
    blocked_at = None
    for t in range(10, 900, 10):
        read_back = None if t == 50 else OTHER
        result = result_of(state, WANTED, read_back, float(t), EXPIRING)
        state = result.state
        assert GuardEvent.IGNORED not in result.events
        if GuardEvent.OUTSIDE_CHANGE in result.events:
            blocked_at = t
            break
    assert blocked_at is not None
    assert blocked_at > 360


# --- S2'': a lower read-back may be the boiler's own limit --------------------------------------


@BOTH
@pytest.mark.parametrize(
    ("asked", "read_back", "latch", "another"),
    [
        (60.0, 62.0, 62.0, True),  # the latch's value, above what was asked
        (45.0, 50.0, 62.0, True),  # above every value sent: not a limit
        (45.0, 62.5, 62.0, True),  # above every value sent, whatever the latch
        (45.0, 30.0, 30.0, True),  # lower than asked, but the very value of the latch
        (60.0, 55.0, 62.0, False),  # a limit below the ask and not the latch's: the boiler's own
        (45.0, 30.0, 62.0, False),  # lower than asked and not the latch's
    ],
    ids=["latch", "above", "above_other", "lower_equal_latch", "limit_55", "lower"],
)
def test_s2_a_read_back_below_every_value_sent_and_not_the_latchs_is_ignored_as_today(
    config: GuardConfig, asked: float, read_back: float, latch: float, another: bool
) -> None:
    """S2'': with the latch's value known, the third failed attempt is another controller where
    the read-back is not below every value the attempts sent, or is the latch's value; below them
    all and another than the latch's it may be the boiler's own limit — "ignored from the start"
    as today, never a block (a stand-alone house must not lose its heating to it)."""
    state = GuardState(after_outside=latch, rewritten_at=SPENT)
    rows = drive(state, config, 900.0, read_back=read_back, desired=asked)
    expected = GuardEvent.OUTSIDE_CHANGE if another else GuardEvent.IGNORED
    assert events_of(rows) == [(360.0, expected)]
    last = rows[-1][1].state
    assert (last.blocked is GuardEvent.OUTSIDE_CHANGE) is another
    assert last.ignored is not another


# --- S7: what is still not another controller ---------------------------------------------------


@BOTH
def test_s7_the_plugins_value_read_back_and_held_is_not_another_controller(
    config: GuardConfig,
) -> None:
    """S7: with the value set, a value of the plugin's read back from the first step on — over a
    baseline another controller (or a thermostat) had — holds: the start phase ends, no event, no
    block."""
    state, _, _ = step(GuardState(after_outside=OTHER), WANTED, OTHER, 0.0, config)
    for t in range(10, 900, 10):
        result = result_of(state, WANTED, WANTED, float(t), config)
        assert result.events == ()
        state = result.state
    assert state.start_done
    assert state.blocked is None
    assert not state.ignored


def test_s7_a_boiler_limit_is_clipped_not_another_controller_with_the_value() -> None:
    """S7: 45, then 50 sent; the read-back holds 40 throughout — the boiler's own limit, as
    without the value: shown as clipped, no event, no rewrite, no block."""
    state, _, _ = step(GuardState(after_outside=OTHER), WANTED, 0.0, 0.0, HELD)
    for t in range(10, 60, 10):
        state, _, _ = step(state, WANTED, 40.0, float(t), HELD)
    state, action, _ = step(state, 50.0, 40.0, 60.0, HELD)
    assert action == WriteAction(50.0, WriteKind.CHANGE)
    for t in range(70, 400, 10):
        result = result_of(state, 50.0, 40.0, float(t), HELD)
        state = result.state
        assert result.events == ()
        assert result.action is None or result.action.kind is not WriteKind.REWRITE
    assert state.clip == 40.0
    assert state.blocked is None


PROBING = GuardConfig(write_type=WriteType.EXPIRING, probe=True)
WARMING = {"heating": True, "highest": 80.0}  # heating asked for, room for a probe above 62


def test_s7_a_probing_guard_probes_at_the_third_attempt_and_blocks_when_not_followed() -> None:
    """S7: where the connection has a probe and heating is asked for, the third failed attempt of
    a restored session starts the probe instead of a block (its verdict stands): nothing is
    blocked or ignored at the third attempt, a value above the request goes out; the boiler not
    following it, the probe is "not followed" and another controller follows at once."""
    state = GuardState(after_outside=OTHER, rewritten_at=SPENT)
    rows = drive(state, PROBING, 1500.0, **WARMING)
    probe_at = next(t for t, r in rows if r.state.probe is not None)
    assert probe_at >= 360.0
    assert not [e for t, e in events_of(rows) if t <= probe_at]  # a probe, not a block, there
    sent = [r.action.value for _t, r in rows if r.action is not None and r.action.value != WANTED]
    assert sent  # the probe's water, above the request
    assert all(value > WANTED for value in sent)
    events = [event for _t, event in events_of(rows)]
    assert events == [GuardEvent.PROBE_NOT_FOLLOWED, GuardEvent.OUTSIDE_CHANGE]
    assert rows[-1][1].state.blocked is GuardEvent.OUTSIDE_CHANGE
    assert not rows[-1][1].state.ignored


def test_s7_the_days_probes_spent_the_third_attempt_is_another_controller_at_once() -> None:
    """S7: the day's probes used up (three within a day), the probe is not made: the block comes
    at the third attempt, as for a guard without a probe. Negative: with one probe left it is
    made."""
    spent = GuardState(after_outside=OTHER, rewritten_at=SPENT, probes=(-3600.0, -1800.0, -900.0))
    rows = drive(spent, PROBING, 900.0, **WARMING)
    assert events_of(rows) == [(360.0, GuardEvent.OUTSIDE_CHANGE)]
    assert all(r.state.probe is None for _t, r in rows)
    one_left = replace(spent, probes=(-3600.0, -1800.0))
    rows = drive(one_left, PROBING, 900.0, **WARMING)
    assert any(r.state.probe is not None for _t, r in rows)
    assert (360.0, GuardEvent.OUTSIDE_CHANGE) not in events_of(rows)


def test_s7_without_heating_asked_for_there_is_no_probe_and_the_block_stands() -> None:
    """S7, boundary (missing): heating not asked for, or not known — no probe is made, the third
    attempt is another controller."""
    for heating in (False, None):
        state = GuardState(after_outside=OTHER, rewritten_at=SPENT)
        rows = drive(state, PROBING, 900.0, heating=heating, highest=80.0)
        assert events_of(rows) == [(360.0, GuardEvent.OUTSIDE_CHANGE)]


# --- hot water during the attempts -------------------------------------------------------------


@BOTH
def test_a_draw_during_the_attempts_judges_nothing_and_the_attempts_count_after_it(
    config: GuardConfig,
) -> None:
    """A hot-water draw from 100 to 150 s and the 120 s after it (until 270 s): nothing is judged
    in it — no event, no block — and a failed attempt before it does not count for the block: the
    three that count come after the draw, so the block comes later than without it."""

    def draw(t: float) -> bool:
        return 100.0 <= t <= 150.0

    state = GuardState(after_outside=OTHER, rewritten_at=SPENT)
    rows = drive(state, config, 1200.0, dhw=draw)
    [(blocked_at, event)] = events_of(rows)
    assert event is GuardEvent.OUTSIDE_CHANGE
    assert blocked_at > 360.0
    assert blocked_at >= 270.0 + 2 * 120.0  # three attempts counted after the draw's quiet time
    during = [r for t, r in rows if 100.0 <= t <= 270.0]
    assert all(r.judged is ChangeClass.NOT_JUDGED and not r.events for r in during)
    assert not rows[-1][1].state.ignored


@BOTH
def test_a_draw_that_lasts_judges_nothing_at_all(config: GuardConfig) -> None:
    """Hot water drawn from 100 s to the end: no event, no block and no ignored write, however
    long the other controller holds; nothing is sent beyond the first attempts' resends."""
    state = GuardState(after_outside=OTHER, rewritten_at=SPENT)
    rows = drive(state, config, 1500.0, dhw=lambda t: t >= 100.0)
    assert events_of(rows) == []
    assert rows[-1][1].state.blocked is None
    assert not rows[-1][1].state.ignored


# --- S3: only the setpoint guard ----------------------------------------------------------------


@pytest.mark.parametrize("sent", [OFF, ON], ids=["off_ignored", "on_ignored"])
def test_s3_heating_on_off_with_the_value_is_still_ignored_from_the_start(sent: float) -> None:
    """S3: the heating switch's guard (a two-valued target) keeps its rule even where the field is
    set: the other state held after each of the three sends is "ignored from the start", no
    block, no rewrite. (An ignored "on"/"off" already hands back at control's level.)"""
    other = ON if sent == OFF else OFF
    state, _, _ = step(GuardState(after_outside=OTHER), sent, other, 0.0, ECHOED)
    events: list[GuardEvent] = []
    for t in range(10, 900, 10):
        result = result_of(state, sent, other, float(t), ECHOED)
        state = result.state
        events.extend(result.events)
        assert result.action is None or result.action.kind is not WriteKind.REWRITE
    assert events == [GuardEvent.IGNORED]
    assert state.ignored
    assert state.blocked is None


# --- S1'', S4': the field's life ----------------------------------------------------------------


def test_s1_the_field_is_none_by_default() -> None:
    assert GuardState().after_outside is None


def test_s1_a_hand_back_inside_the_session_keeps_the_field() -> None:
    """S1'': ``after_hand_back`` keeps it, as it keeps the baseline and the counters. Negative: a
    state without it keeps none."""
    flagged = replace(GuardState(after_outside=OTHER), rewritten_at=SPENT, ignored=True)
    assert after_hand_back(flagged).after_outside == OTHER
    assert after_hand_back(GuardState(ignored=True)).after_outside is None


def test_s4_a_new_session_has_the_field_only_where_it_is_told() -> None:
    """S4': ``for_new_session`` takes a keyword-only ``after_outside``, None by default: a new
    session's state is otherwise what it was — the one rewrite kept for its day — and the value is
    not carried over from the old session (it serves the one that follows)."""
    old = replace(GuardState(after_outside=OTHER), rewritten_at=100.0, ignored=True, baseline=1.0)
    plain = for_new_session(old, 200.0)
    assert plain == GuardState(rewritten_at=100.0)
    assert plain.after_outside is None
    flagged = for_new_session(old, 200.0, after_outside=55.0)
    assert flagged == GuardState(rewritten_at=100.0, after_outside=55.0)
    assert for_new_session(old, 200.0, after_outside=None) == plain
    # A day later the rewrite is gone, the value stays where it is told.
    assert for_new_session(old, 100.0 + DAY, after_outside=55.0) == GuardState(after_outside=55.0)
    assert REWRITE_WINDOW_S == DAY


def test_s4_the_value_cannot_be_given_by_position() -> None:
    """S4': keyword-only, so that no caller can pass it by mistake as a third argument."""
    with pytest.raises(TypeError):
        for_new_session(GuardState(), 0.0, OTHER)  # type: ignore[misc]
    with pytest.raises(TypeError):
        new_session(LoopState(), 0.0, OTHER)  # type: ignore[misc]


def test_s4_a_flagged_session_is_followed_by_an_ordinary_one() -> None:
    """S4': the field serves the one session that follows: off and on again from it, with no new
    value, is an ordinary session — it ends in "ignored from the start" again."""
    first = for_new_session(GuardState(blocked=GuardEvent.OUTSIDE_CHANGE), 0.0, after_outside=OTHER)
    assert first.after_outside == OTHER
    second = for_new_session(first, 1000.0)
    assert second.after_outside is None
    rows = drive(second, EXPIRING, 900.0)
    assert [event for _t, event in events_of(rows)] == [GuardEvent.IGNORED]


# --- S4': what the loop's new session passes on -------------------------------------------------


def test_s4_the_loops_new_session_gives_the_value_to_the_setpoint_guard_only() -> None:
    """S4' (S3): ``new_session(state, now, after_outside=62.0)`` sets the setpoint guard's field;
    the heating switch's guard and the relay's state are what an ordinary new session gives."""
    state = LoopState(
        setpoint=GuardState(rewritten_at=100.0, ignored=True),
        switch=GuardState(rewritten_at=100.0, ignored=True),
    )
    plain = new_session(state, 200.0)
    flagged = new_session(state, 200.0, after_outside=OTHER)
    assert plain.setpoint.after_outside is None
    assert flagged.setpoint.after_outside == OTHER
    assert flagged.setpoint == replace(plain.setpoint, after_outside=OTHER)
    assert flagged.switch.after_outside is None
    assert flagged.switch == plain.switch == GuardState(rewritten_at=100.0)
    assert flagged.relay == plain.relay == relay_for_new_session(state.relay, 200.0)
    assert flagged.control == plain.control
