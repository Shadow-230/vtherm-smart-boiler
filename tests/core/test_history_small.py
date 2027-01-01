"""W66: what the history, the starts and the breaks make of a room too small to heat alone that
waits for others (``HoldKind.SMALL``, and ``SHOWN_SMALL`` as the recorder shows it).

Written from the plan's S6 and the code critic's fixes (``core/history.py``, ``core/starts.py``,
``core/breaks.py``), not from the code: a start after such a wait is the other room's call, never
"the limit let go", whose advice — a longer wait, a lower sum — would be wrong. Everywhere else the
wait is as a hold of the limit: wanted heat kept back. Each case stands beside ``held``.
"""

from __future__ import annotations

import json
import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.history import (
    HELD_WANTED,
    KEPT_BACK,
    History,
    HoldKind,
    ZoneSeries,
    hold_kind,
)
from custom_components.vtherm_smart_boiler.core.history_store import (
    history_from_named,
    history_from_stored,
    history_to_stored,
    named_series,
)
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.starts import (
    Cause,
    Trigger,
    classify_starts,
    look_at_starts,
)

from .test_analyses_held import breaks_house, hold_series, the_breaks
from .test_analyses_held_days import one_day
from .test_history_held import _fingerprint
from .test_history_pause import after_a_pause
from .test_starts_hold import (
    HOLD_BEGAN,
    HOUR,
    LINK_S,
    MIN,
    T0,
    after_a_hold,
    burn,
    held_series,
    last_start,
    plain_trigger,
)

B = 10_000.0
SMALL, SHOWN_SMALL, HELD, IDLE, NONE = (
    HoldKind.SMALL,
    HoldKind.SHOWN_SMALL,
    HoldKind.HELD,
    HoldKind.IDLE,
    HoldKind.NONE,
)


def at_b(*samples: tuple[float, Any]) -> Series[Any]:
    """The ``held`` series, each sample ``(seconds after B, value)``."""
    return Series([(B + t, value) for t, value in samples])


# --- the kind ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("held", "wanted", "opening", "pausing", "kind"),
    [
        (True, True, False, False, SMALL),
        (True, False, False, False, IDLE),  # nobody wanted heat: idle, as any hold
        (True, True, False, True, HoldKind.PAUSE),  # the pause comes before any other hold
        (True, False, False, True, IDLE),
        (False, True, False, False, NONE),  # not held: the flag alone makes no hold
        (False, True, True, False, HoldKind.OPENING),
        (None, True, False, False, None),
    ],
)
def test_the_kind_of_a_step_where_the_marks_hold(held, wanted, opening, pausing, kind) -> None:
    assert hold_kind(held, wanted, opening, pausing, small=True) is kind


def test_without_the_flag_the_kind_is_what_it_was() -> None:
    for held in (True, False, None):
        for wanted in (True, False):
            for opening in (True, False):
                for pausing in (True, False):
                    now = hold_kind(held, wanted, opening, pausing)
                    assert now is hold_kind(held, wanted, opening, pausing, small=False)
                    assert now is not SMALL


def test_a_small_rooms_wait_is_wanted_heat_kept_back() -> None:
    assert SMALL in KEPT_BACK
    assert SMALL in HELD_WANTED
    assert SHOWN_SMALL not in HELD_WANTED


# --- what the series says ------------------------------------------------------------------------


def test_what_the_recorder_shows_is_the_wait_where_heat_was_wanted_and_idle_where_not() -> None:
    called = Series([(B, False), (B + 100, True), (B + 200, False)])
    history = History(held=at_b((0, SHOWN_SMALL), (300, NONE)), vt_called=called)
    assert [history.hold_at(B + t) for t in (50, 150, 250, 350)] == [IDLE, SMALL, IDLE, NONE]
    asks = ZoneSeries("climate.room", calling=Series([(B, True)]))
    history = History(held=at_b((0, SHOWN_SMALL)), zones={"climate.room": asks})
    assert history.hold_at(B + 50) is SMALL
    assert history.holds(B, B + 100).value_at(B + 50) is SMALL


@pytest.mark.parametrize("value", ["Small", "small_rooms", "small_rooms_wait", "", 1, math.nan])
def test_a_foreign_text_is_no_small_rooms_wait(value: Any) -> None:
    history = History(held=at_b((0, NONE), (100, value)))
    assert history.hold_at(B + 150) is None
    assert history.held_back(B + 150) is False


@pytest.mark.parametrize("shown", [False, True])
def test_everywhere_but_the_starts_the_wait_is_as_a_hold_of_the_limit(shown: bool) -> None:
    """VT's call in it is no heat asked, its seconds count, and a burn that ended as it began was
    ended by it."""

    def told(kind: HoldKind) -> tuple:
        history = History(
            held=at_b((-5000, NONE), (0, kind), (600, NONE)),
            vt_called=Series([(B - 5000, True)]),
        )
        return (
            history.held_back(B + 10),
            history.heat_asked().value_at(B + 10),
            history.held_wanted_s(B - 100, B + 1000),
            history.ended_by_hold(B - 1000, B + 20),
        )

    small, limit = (SHOWN_SMALL, HoldKind.SHOWN) if shown else (SMALL, HELD)
    assert told(small) == told(limit)
    assert told(small) == (True, False, pytest.approx(600.0), True)


def test_the_cutoff_beside_a_small_rooms_wait_counts_as_beside_the_limits() -> None:
    cutoff = Series([(B, False), (B + 1000, True), (B + 2000, False)])
    for kind in (SMALL, HELD):
        history = History(
            held=at_b((0, NONE), (1000, kind), (2000, NONE)),
            vt_called=Series([(B, False)]),
            outdoor_cutoff=cutoff,
        )
        assert history.cutoff_held_while_called(B, B + 3000) is True, kind


def test_a_day_of_a_small_rooms_wait_is_long_held_as_one_of_the_limit() -> None:
    for hours, long in ((5.0, False), (7.0, True)):
        for kind in ("small", "held"):
            assert one_day([(0.0, hours * HOUR, kind)]).held_long is long, kind


# --- the starts ----------------------------------------------------------------------------------


def test_a_start_after_a_small_rooms_wait_is_the_other_rooms_call() -> None:
    """The bath waited 35 minutes, then the hall's valve opened: VT's call, as without the series;
    after the limit's own hold it is the hold's."""
    history, burns, _ = after_a_hold(kind="small")
    found = last_start(history, burns, delay_s=120.0)
    assert found.trigger is Trigger.CALL
    assert found.trigger is plain_trigger(history, burns, delay_s=120.0)
    history, burns, _ = after_a_hold(kind="held")
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOLD


@pytest.mark.parametrize("kind", ["shown_small", "shown"])
def test_read_back_from_the_recorder_the_start_is_told_the_same(kind: str) -> None:
    """A room asking all the while, so heat was wanted: only the limit's own hold tells a start."""
    history, burns, _ = after_a_hold(kind=kind)
    history.zones = {"climate.room": ZoneSeries("climate.room", calling=Series([(T0, True)]))}
    found = last_start(history, burns, delay_s=120.0).trigger
    assert found is (Trigger.HOLD if kind == "shown" else Trigger.CALL)


@pytest.mark.parametrize(("first", "second"), [("small", "held"), ("held", "small")])
def test_a_hold_with_a_part_of_the_limits_is_the_holds(first: str, second: str) -> None:
    """Ten minutes of each without a break: as today."""
    history, burns, ended = after_a_hold(hold_s=20 * MIN)
    history.held = held_series(
        (HOLD_BEGAN, first), (HOLD_BEGAN + 10 * MIN, second), (ended, "none")
    )
    assert last_start(history, burns, delay_s=120.0).trigger is Trigger.HOLD


LIMIT_PARTS = {
    "before": lambda h: [(0.0, "held"), (h, "small"), (1800.0, "none")],
    "between": lambda h: [(0.0, "small"), (600.0, "held"), (600.0 + h, "small"), (1800.0, "none")],
    "after": lambda h: [(0.0, "small"), (1800.0 - h, "held"), (1800.0, "none")],
    "in two parts": lambda h: [
        (0.0, "small"),
        (300.0, "held"),
        (350.0, "small"),
        (900.0, "held"),
        (900.0 + h - 50.0, "small"),
        (1800.0, "none"),
    ],
}


@pytest.mark.parametrize("place", LIMIT_PARTS)
@pytest.mark.parametrize(
    ("limit_s", "trigger"), [(119.0, "call"), (120.0, "hold"), (121.0, "hold")]
)
def test_beside_a_small_rooms_wait_the_limits_own_parts_must_last_two_minutes(
    place: str, limit_s: float, trigger: str
) -> None:
    """Half an hour in all: the small room's time never counts for the limit's two minutes."""
    found, _plain = after_a_pause(*LIMIT_PARTS[place](limit_s))
    assert found.trigger is Trigger(trigger)


def test_hours_of_a_small_rooms_wait_and_one_step_of_the_limit_is_the_other_rooms_call() -> None:
    """The hall's valve opens and passes "too closed" for one step on its way: its call, as where
    that step is not there. Three hours of the limit's own are the limit's."""
    hours = 3 * HOUR
    for step_s in (0.0, 10.0, 60.0):
        samples = [(0.0, "small"), (hours, "held"), (hours + step_s, "none")]
        found, _plain = after_a_pause(*(samples if step_s else [samples[0], (hours, "none")]))
        assert found.trigger is Trigger.CALL, step_s
    found, _plain = after_a_pause((0.0, "held"), (hours, "none"))
    assert found.trigger is Trigger.HOLD


@pytest.mark.parametrize(
    ("limit_s", "pause_s", "trigger"),
    [
        (119.0, 300.0, "pause"),
        (120.0, 300.0, "hold"),
        (121.0, 10.0, "hold"),
        (119.0, 120.0, "pause"),
        (119.0, 119.0, "call"),  # neither lasts two minutes by itself
        (60.0, 100.0, "call"),
    ],
)
def test_a_small_rooms_wait_the_limit_and_a_pause_at_the_end(limit_s, pause_s, trigger) -> None:
    """The limit's where its own parts last two minutes; else the pause's, by its own time."""
    found, _plain = after_a_pause(
        (0.0, "small"),
        (600.0, "held"),
        (600.0 + limit_s, "pause"),
        (600.0 + limit_s + pause_s, "none"),
    )
    assert found.trigger is Trigger(trigger)


def test_without_a_small_rooms_wait_the_two_minutes_are_counted_as_today() -> None:
    """A minute of the limit and a pause after it make two minutes together, the limit's; under two
    minutes of the limit alone tell nothing."""
    found, _plain = after_a_pause((0.0, "held"), (60.0, "pause"), (160.0, "none"))
    assert found.trigger is Trigger.HOLD
    for limit_s, trigger in ((119.0, Trigger.CALL), (120.0, Trigger.HOLD)):
        found, _plain = after_a_pause((0.0, "held"), (limit_s, "none"))
        assert found.trigger is trigger, limit_s


def test_a_pause_and_then_a_small_rooms_wait_is_neithers_start() -> None:
    """The pause of five minutes ended, and the small room waited on for ten: what began the burn is
    the other room's call."""
    found, _plain = after_a_pause((-1.0, "pause"), (300.0, "small"), (900.0, "none"))
    assert found.trigger is Trigger.CALL
    limit, _plain = after_a_pause((-1.0, "pause"), (300.0, "held"), (900.0, "none"))
    assert limit.trigger is Trigger.HOLD


def test_a_house_where_a_small_room_waits_between_the_burns_is_not_told_the_holds() -> None:
    """Six burns, half an hour of waiting between: the frequent starts are not laid on the limit;
    with its own holds in the same hours they are."""
    for kind, hold in (("small", False), ("held", True)):
        history = History()
        called: list[tuple[float, bool]] = [(T0, False)]
        held: list[tuple[float, str]] = []
        burns = []
        t = T0 + 10 * MIN
        for _ in range(6):
            called.append((t - 2 * MIN, True))
            burns.append(burn(t, t + 15 * MIN))
            began = t + 15 * MIN - 20.0
            ended = began + 30 * MIN
            held += [(began, kind), (ended, "none")]
            called += [(began, False), (ended + 30.0, True)]
            t = ended + 3 * MIN
        history.vt_called = Series(called)
        history.held = held_series(*held)
        starts = classify_starts(history, burns, T0, t, LINK_S, delay_s=120.0)
        look = look_at_starts(starts, t, 12 * HOUR, None)
        assert look.split.hold == (5 if hold else 0), kind
        assert (look.cause is Cause.HOLDS) is hold, kind


# --- the breaks ----------------------------------------------------------------------------------

H = 3600.0


@pytest.mark.parametrize("began", [H - 30.0, H + 600.0, 2 * H])
def test_the_breaks_take_a_small_rooms_wait_as_the_limits_hold(began: float) -> None:
    """As the burn ends, soon after it, or in the middle of the break."""
    small, limit, plain = (
        the_breaks(breaks_house(series))
        for series in (
            hold_series((began, "small"), (9 * H - 60.0, "none")),
            hold_series((began, "held"), (9 * H - 60.0, "none")),
            None,
        )
    )
    assert small == limit
    assert small != plain


# --- the store -----------------------------------------------------------------------------------


def test_the_wait_round_trips_through_the_store_and_a_copy_from_before_reads_as_before() -> None:
    now = 1_800_000_000.0
    start = now - 3 * 86400.0
    for kinds in (("small", "shown_small"), ("held", "shown")):
        history = History(
            vt_called=Series([(start, True)]),
            held=Series(
                [
                    (start, "none"),
                    (start + 300, kinds[0]),
                    (start + 600, "idle"),
                    (start + 700, kinds[1]),
                    (start + 900, "none"),
                ]
            ),
        )
        stored = history_to_stored(named_series(history), _fingerprint(), int(now) - 600, 1_000)
        assert stored is not None
        read = history_from_stored(
            json.loads(json.dumps(stored)), _fingerprint(), now, now - 8 * 86400.0
        )
        assert read.reason is None
        back = history_from_named(read.series or {}, [])
        assert [(s.t, s.value) for s in back.held] == [(s.t, s.value) for s in history.held]
        wanted = SMALL if kinds[0] == "small" else HELD
        assert [back.hold_at(start + t) for t in (400, 800)] == [wanted, wanted]
