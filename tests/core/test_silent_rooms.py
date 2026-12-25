"""W32, Q1: the rooms of which VT gives nothing for ten minutes while another room is known —
the pure part of the repair that names them (``core.zone_watch``: ``ZoneWatch.silent_since``,
``silent_rooms``).

What the plan promises: the wait is ``NO_ZONE_ISSUE_S`` (10 minutes); with every room unknown
today's "no zone known" tells alone; a start of Home Assistant and a reload of VT (the recognition
period) raise none; a room that answers again, is removed or is no room (not counted by VT, marked
outside the boiler on purpose: the link never hands it over) is never listed; a clock set back
starts the wait anew. Nothing of it is stored.
"""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.zone_watch import (
    NO_ZONE_ISSUE_S,
    RECOGNITION_S,
    ZoneWatch,
    follow_zones,
    in_recognition,
    no_zone_issue_due,
    silent_rooms,
)

MIN = 60.0
STEP = 10.0


def known(zone_id: str, t: float, **kw) -> ZoneState:
    """A room VT has started and gives its data of."""
    kw.setdefault("heating_enabled", True)
    return ZoneState(zone_id, reported_at=t, **kw)


def silent(zone_id: str) -> ZoneState:
    """A room VT gives nothing of: its climate unavailable or unknown."""
    return ZoneState(zone_id)


def not_started(zone_id: str) -> ZoneState:
    """A thermostat VT has not handed over (a reload of it)."""
    return ZoneState(zone_id, started=False)


def walk(
    watch: ZoneWatch,
    start: float,
    stop: float,
    rooms,
    *,
    starting: bool = False,
    max_age: float | None = None,
) -> ZoneWatch:
    """Steps every ``STEP`` seconds from ``start`` to ``stop`` inclusive; ``rooms(t)`` gives the
    zones VT shows at ``t``."""
    t = start
    while t <= stop:
        watch = follow_zones(watch, rooms(t), t, max_age, starting=starting)
        t += STEP
    return watch


def settled(*ids: str, until: float = 100.0) -> ZoneWatch:
    """Every room answering from 0 to ``until``: the recognition period over."""
    watch = walk(ZoneWatch(), 0.0, until, lambda t: [known(i, t) for i in ids])
    assert not in_recognition(watch)
    return watch


def test_a_fresh_watch_names_nothing() -> None:
    assert silent_rooms(ZoneWatch(), 0.0) == ()
    assert silent_rooms(ZoneWatch(), 10_000.0) == ()


def test_ten_minutes_is_the_wait() -> None:
    assert NO_ZONE_ISSUE_S == 10 * MIN


@pytest.mark.parametrize(
    ("silent_for", "named"),
    [
        (0.0, ()),
        (1.0, ()),
        (NO_ZONE_ISSUE_S - STEP, ()),
        (NO_ZONE_ISSUE_S - 0.1, ()),  # just under ten minutes
        (NO_ZONE_ISSUE_S, ("b",)),  # ten minutes
        (NO_ZONE_ISSUE_S + 0.1, ("b",)),  # just over
        (NO_ZONE_ISSUE_S + 30 * MIN, ("b",)),
    ],
)
def test_one_silent_room_is_named_from_ten_minutes(silent_for: float, named: tuple) -> None:
    """The room is silent from the step at 200 s; another room is known throughout."""
    watch = settled("a", "b")
    watch = walk(watch, 110.0, 200.0, lambda t: [known("a", t), known("b", t)])
    first = 210.0
    watch = follow_zones(watch, [known("a", first), silent("b")], first, None)
    assert watch.silent_since == {"b": first}
    last = first + silent_for
    watch = follow_zones(watch, [known("a", last), silent("b")], last, None)
    assert silent_rooms(watch, last) == named


def test_the_wait_counts_at_every_step_not_only_at_the_last() -> None:
    watch = settled("a", "b")
    watch = walk(watch, 110.0, 110.0 + 20 * MIN, lambda t: [known("a", t), silent("b")])
    assert watch.silent_since == {"b": 110.0}
    assert silent_rooms(watch, 110.0 + 20 * MIN) == ("b",)


def test_a_room_that_answers_again_is_no_longer_named_and_its_wait_starts_anew() -> None:
    watch = settled("a", "b")
    watch = walk(watch, 110.0, 800.0, lambda t: [known("a", t), silent("b")])
    assert silent_rooms(watch, 800.0) == ("b",)
    watch = follow_zones(watch, [known("a", 810.0), known("b", 810.0)], 810.0, None)
    assert watch.silent_since == {}
    assert silent_rooms(watch, 810.0) == ()
    # silent again: ten minutes from now, not from the first time
    again = 820.0
    watch = walk(
        watch, again, again + NO_ZONE_ISSUE_S - STEP, lambda t: [known("a", t), silent("b")]
    )
    assert silent_rooms(watch, again + NO_ZONE_ISSUE_S - STEP) == ()
    end = again + NO_ZONE_ISSUE_S
    watch = follow_zones(watch, [known("a", end), silent("b")], end, None)
    assert silent_rooms(watch, end) == ("b",)


def test_two_rooms_the_list_changes_with_each() -> None:
    """Sorted by id whatever the order VT hands them in; each room has its own wait."""
    watch = settled("a", "m", "z")
    # "z" goes silent at 200, "m" at 500
    watch = walk(watch, 110.0, 190.0, lambda t: [known(i, t) for i in ("a", "m", "z")])
    watch = walk(watch, 200.0, 490.0, lambda t: [known("a", t), known("m", t), silent("z")])
    watch = walk(watch, 500.0, 790.0, lambda t: [known("a", t), silent("m"), silent("z")])
    assert silent_rooms(watch, 790.0) == ()  # "z" 590 s, "m" 290 s
    watch = follow_zones(watch, [known("a", 800.0), silent("m"), silent("z")], 800.0, None)
    assert silent_rooms(watch, 800.0) == ("z",)  # "z" 600 s
    watch = walk(watch, 810.0, 1090.0, lambda t: [known("a", t), silent("m"), silent("z")])
    assert silent_rooms(watch, 1090.0) == ("z",)  # "m" 590 s
    watch = follow_zones(watch, [known("a", 1100.0), silent("m"), silent("z")], 1100.0, None)
    assert silent_rooms(watch, 1100.0) == ("m", "z")  # "m" 600 s
    # "z" answers: the list shrinks to "m"
    watch = follow_zones(watch, [known("a", 1110.0), silent("m"), known("z", 1110.0)], 1110.0, None)
    assert silent_rooms(watch, 1110.0) == ("m",)
    # "m" answers too: none
    watch = follow_zones(watch, [known(i, 1120.0) for i in ("a", "m", "z")], 1120.0, None)
    assert silent_rooms(watch, 1120.0) == ()


def test_the_order_vt_hands_the_rooms_over_in_does_not_matter() -> None:
    watch = settled("a", "b", "c")
    t = 110.0
    watch = follow_zones(watch, [known("a", t), silent("c"), silent("b")], t, None)
    t += NO_ZONE_ISSUE_S
    watch = follow_zones(watch, [silent("b"), known("a", t), silent("c")], t, None)
    assert silent_rooms(watch, t) == ("b", "c")


def test_a_room_that_is_removed_is_no_longer_named_and_does_not_come_back_by_itself() -> None:
    """A room gone from the list (removed from Home Assistant, unticked in VT, marked outside the
    boiler on purpose: the link hands it over no more) leaves at once."""
    watch = settled("a", "b", "c")
    watch = walk(watch, 110.0, 800.0, lambda t: [known("a", t), silent("b"), silent("c")])
    assert silent_rooms(watch, 800.0) == ("b", "c")
    watch = follow_zones(watch, [known("a", 810.0), silent("c")], 810.0, None)
    assert silent_rooms(watch, 810.0) == ("c",)
    assert "b" not in watch.silent_since
    # the same room back, still silent: its wait begins again
    watch = follow_zones(watch, [known("a", 820.0), silent("b"), silent("c")], 820.0, None)
    assert silent_rooms(watch, 820.0) == ("c",)
    assert watch.silent_since["b"] == 820.0


def test_a_room_the_link_never_hands_over_is_never_named() -> None:
    """Not counted by VT, or marked outside the boiler on purpose: not among the zones at all,
    however long the others go on."""
    watch = settled("a", "b")
    watch = walk(watch, 110.0, 5000.0, lambda t: [known("a", t), known("b", t)])
    assert watch.silent_since == {}
    assert silent_rooms(watch, 5000.0) == ()


def test_every_room_silent_is_the_no_zone_repairs_alone() -> None:
    """All unknown: ``silent_rooms`` names none, ``no_zone_issue_due`` tells; the two repairs
    never stand together."""
    watch = settled("a", "b")
    watch = walk(watch, 110.0, 110.0, lambda t: [known("a", t), silent("b")])
    watch = walk(watch, 120.0, 130.0, lambda t: [silent("a"), silent("b")])
    end = 130.0 + NO_ZONE_ISSUE_S + 60.0
    watch = walk(watch, 140.0, end, lambda t: [silent("a"), silent("b")])
    assert watch.unknown_since is not None
    assert no_zone_issue_due(watch, end)
    assert silent_rooms(watch, end) == ()


def test_the_last_room_going_silent_hands_the_telling_to_the_no_zone_repair() -> None:
    """ "b" has been silent for ten minutes and is named; then "a" goes silent too: nothing is
    named any more (every room unknown), and once one room answers the wait that ran
    meanwhile counts: the room still silent is named at once."""
    watch = settled("a", "b")
    watch = walk(watch, 110.0, 800.0, lambda t: [known("a", t), silent("b")])
    assert silent_rooms(watch, 800.0) == ("b",)
    watch = follow_zones(watch, [silent("a"), silent("b")], 810.0, None)
    assert silent_rooms(watch, 810.0) == ()
    watch = walk(watch, 820.0, 900.0, lambda t: [silent("a"), silent("b")])
    assert silent_rooms(watch, 900.0) == ()
    watch = follow_zones(watch, [known("a", 910.0), silent("b")], 910.0, None)
    assert silent_rooms(watch, 910.0) == ("b",)


def test_a_reload_of_vt_names_none_and_the_wait_begins_after_the_recognition_period() -> None:
    """Every room stops answering at once: VT reloads. The recognition period runs; nothing is
    counted in it. A room that does not come back is silent from its end, named ten minutes
    after."""
    watch = settled("a", "b")
    watch = walk(watch, 110.0, 190.0, lambda t: [known("a", t), known("b", t)])
    reload_at = 200.0
    watch = walk(watch, reload_at, 230.0, lambda t: [not_started("a"), not_started("b")])
    assert in_recognition(watch)
    assert watch.silent_since == {}
    # "a" comes back, "b" does not
    t = 240.0
    while in_recognition(watch):
        assert silent_rooms(watch, t) == ()
        assert watch.silent_since == {}
        watch = follow_zones(watch, [known("a", t), not_started("b")], t, None)
        t += STEP
    end = t - STEP
    assert end - reload_at >= RECOGNITION_S  # it waited for "b" to its end
    assert silent_rooms(watch, end) == ()
    last = end + NO_ZONE_ISSUE_S - STEP
    watch = walk(watch, t, last, lambda t: [known("a", t), not_started("b")])
    assert silent_rooms(watch, last) == ()
    watch = follow_zones(watch, [known("a", last + STEP), not_started("b")], last + STEP, None)
    assert silent_rooms(watch, last + STEP) == ("b",)


def test_home_assistant_starting_names_none_however_long_it_takes() -> None:
    """The recognition period cannot end, and no wait runs, while Home Assistant starts."""
    watch = walk(
        ZoneWatch(),
        0.0,
        2 * 3600.0,
        lambda t: [silent("a"), silent("b")],
        starting=True,
    )
    assert silent_rooms(watch, 2 * 3600.0) == ()
    assert watch.silent_since == {}
    # the same with one room known while it starts
    watch = walk(
        ZoneWatch(),
        0.0,
        2 * 3600.0,
        lambda t: [known("a", t), silent("b")],
        starting=True,
    )
    assert silent_rooms(watch, 2 * 3600.0) == ()
    assert watch.silent_since == {}


def test_the_recognition_period_after_the_start_comes_before_the_wait() -> None:
    """Home Assistant runs at 1000 s; "b" never answers: the recognition period runs its
    ``RECOGNITION_S``, then the wait of ten minutes. Not before (give or take the one step by
    which the period's clock follows the last step of the start)."""

    def rooms(t: float) -> list[ZoneState]:
        return [known("a", t), silent("b")]

    watch = walk(ZoneWatch(), 0.0, 990.0, rooms, starting=True)
    run_from = 1000.0
    ready = run_from + RECOGNITION_S + NO_ZONE_ISSUE_S
    first = None
    t = run_from
    while t <= ready + 5 * MIN and first is None:
        watch = follow_zones(watch, rooms(t), t, None)
        if silent_rooms(watch, t):
            first = t
        t += STEP
    assert first is not None
    assert ready - STEP <= first <= ready + STEP


def test_a_start_that_ends_at_once_counts_from_its_end() -> None:
    """Every room answers at the first step with Home Assistant running; "b" stops after: ten
    minutes from then."""
    watch = walk(ZoneWatch(), 0.0, 100.0, lambda t: [known("a", t), known("b", t)], starting=True)
    watch = walk(watch, 110.0, 110.0, lambda t: [known("a", t), known("b", t)])
    assert not in_recognition(watch)
    watch = walk(watch, 120.0, 120.0 + NO_ZONE_ISSUE_S, lambda t: [known("a", t), silent("b")])
    assert silent_rooms(watch, 120.0 + NO_ZONE_ISSUE_S) == ("b",)


def test_the_clock_set_back_starts_the_wait_anew() -> None:
    """Silent from 1000 s, 9 minutes pass; the wall clock is set back to 100 s. The wait begins
    at the new time: not named just under ten minutes after it, named at ten."""
    watch = settled("a", "b", until=900.0)
    watch = walk(watch, 910.0, 1000.0, lambda t: [known("a", t), known("b", t)])
    watch = walk(watch, 1010.0, 1550.0, lambda t: [known("a", t), silent("b")])
    assert watch.silent_since == {"b": 1010.0}
    assert silent_rooms(watch, 1550.0) == ()
    back = 100.0
    watch = follow_zones(watch, [known("a", back), silent("b")], back, None)
    assert watch.silent_since == {"b": back}
    assert silent_rooms(watch, back) == ()
    watch = walk(
        watch, back + STEP, back + NO_ZONE_ISSUE_S - STEP, lambda t: [known("a", t), silent("b")]
    )
    assert silent_rooms(watch, back + NO_ZONE_ISSUE_S - STEP) == ()
    watch = follow_zones(
        watch, [known("a", back + NO_ZONE_ISSUE_S), silent("b")], back + NO_ZONE_ISSUE_S, None
    )
    assert silent_rooms(watch, back + NO_ZONE_ISSUE_S) == ("b",)


def test_after_a_clock_set_back_the_time_since_the_new_start_is_what_counts() -> None:
    """The clock set back to 500 s, then on to 1110 s: the wait began at 500 s and has run."""
    watch = settled("a", "b", until=900.0)
    watch = walk(watch, 910.0, 1000.0, lambda t: [known("a", t), known("b", t)])
    watch = walk(watch, 1010.0, 1100.0, lambda t: [known("a", t), silent("b")])
    watch = follow_zones(watch, [known("a", 500.0), silent("b")], 500.0, None)
    assert watch.silent_since == {"b": 500.0}
    watch = follow_zones(watch, [known("a", 1110.0), silent("b")], 1110.0, None)
    assert silent_rooms(watch, 1110.0) == ("b",)  # 610 s after 500: a clock forward is elapsed time


def test_the_clock_set_forward_counts_as_elapsed_time() -> None:
    """Two minutes silent, the clock set forward by ten: the wait has run."""
    watch = settled("a", "b")
    watch = walk(watch, 110.0, 230.0, lambda t: [known("a", t), silent("b")])
    assert silent_rooms(watch, 230.0) == ()
    later = 230.0 + 10 * MIN
    watch = follow_zones(watch, [known("a", later), silent("b")], later, None)
    assert silent_rooms(watch, later) == ("b",)


def test_a_small_clock_set_forward_does_not_name_a_room_early() -> None:
    watch = settled("a", "b")
    watch = walk(watch, 110.0, 230.0, lambda t: [known("a", t), silent("b")])
    later = 230.0 + 4 * MIN
    watch = follow_zones(watch, [known("a", later), silent("b")], later, None)
    assert silent_rooms(watch, later) == ()  # 6 minutes in


def test_a_reading_older_than_the_limit_makes_a_room_silent() -> None:
    """With a limit on a reading's age, a room whose last reading is older is not known: silent
    from the first step that sees it so."""
    watch = walk(
        ZoneWatch(),
        0.0,
        100.0,
        lambda t: [known("a", t), known("b", 0.0)],
        max_age=300.0,
    )
    assert silent_rooms(watch, 100.0) == ()
    watch = walk(watch, 110.0, 400.0, lambda t: [known("a", t), known("b", 0.0)], max_age=300.0)
    assert "b" in watch.silent_since
    since = watch.silent_since["b"]
    assert 300.0 < since <= 310.0
    assert silent_rooms(watch, since + NO_ZONE_ISSUE_S - STEP) == ()
    assert silent_rooms(watch, since + NO_ZONE_ISSUE_S) == ("b",)


def test_a_room_that_answers_without_demand_is_not_silent() -> None:
    """A room VT gives its mode of — off, no valve, no duty — is known: it is not silent however
    little it says (an unavailable device of it is not the room's silence)."""
    watch = settled("a", "b")
    rooms = lambda t: [  # noqa: E731
        known("a", t),
        ZoneState("b", reported_at=t, heating_enabled=False),
    ]
    watch = walk(watch, 110.0, 5000.0, rooms)
    assert silent_rooms(watch, 5000.0) == ()
    assert watch.silent_since == {}


def test_a_thermostat_vt_has_not_started_is_silent_whatever_its_mode() -> None:
    watch = settled("a", "b")

    def rooms(t: float) -> list[ZoneState]:
        return [
            known("a", t),
            ZoneState("b", reported_at=t, heating_enabled=True, started=False),
        ]

    watch = walk(watch, 110.0, 110.0 + NO_ZONE_ISSUE_S, rooms)
    assert silent_rooms(watch, 110.0 + NO_ZONE_ISSUE_S) == ("b",)


def test_a_room_listed_twice_is_named_once_and_a_known_listing_wins() -> None:
    """Mixed-up input: the same room twice in one step."""
    watch = settled("a", "b")
    for t in (110.0, 110.0 + NO_ZONE_ISSUE_S):
        watch = follow_zones(watch, [known("a", t), silent("b"), silent("b")], t, None)
    assert silent_rooms(watch, 110.0 + NO_ZONE_ISSUE_S) == ("b",)
    # one listing known, one not: the room answers
    t = 110.0 + NO_ZONE_ISSUE_S + STEP
    watch = follow_zones(watch, [known("a", t), silent("b"), known("b", t)], t, None)
    assert silent_rooms(watch, t) == ()


def test_no_rooms_at_all_is_no_silent_room() -> None:
    watch = settled("a")
    watch = walk(watch, 110.0, 5000.0, lambda t: [])
    assert silent_rooms(watch, 5000.0) == ()
    assert watch.silent_since == {}


def test_the_watch_before_a_step_is_left_as_it_was() -> None:
    """The watch is a value: a step makes a new one."""
    before = settled("a", "b")
    after = follow_zones(before, [known("a", 110.0), silent("b")], 110.0, None)
    assert dict(before.silent_since) == {}
    assert dict(after.silent_since) == {"b": 110.0}


def test_a_silent_room_has_no_effect_on_who_is_known() -> None:
    """The repair is for information: what the watch says of the other rooms — known, the
    recognition period, every zone unknown — is the same with a room silent or not."""
    with_silent = settled("a", "b")
    without = settled("a")
    for t in (110.0, 800.0, 1500.0):
        with_silent = follow_zones(with_silent, [known("a", t), silent("b")], t, None)
        without = follow_zones(without, [known("a", t)], t, None)
        assert with_silent.unknown_since == without.unknown_since
        assert with_silent.recognition_since == without.recognition_since
        assert in_recognition(with_silent) == in_recognition(without)
