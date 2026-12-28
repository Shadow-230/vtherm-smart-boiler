"""The heating starts of the last days as the Boiler page's Analyses tab counts them, in pure
form (``research/2026-12-28-mcp-contract.md``, "The rule for the starts"): the last 28 days up to
yesterday, a day whole where the flame was known for 90 % of its own length, the means over the
whole days only and only over four of them, the starts by clock hour in the zone of Home
Assistant — the repeated hour of the autumn change adding up, the one the spring change skips not
known."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from zoneinfo import ZoneInfo

import pytest

from custom_components.vtherm_smart_boiler.core.daily import DaySummary
from custom_components.vtherm_smart_boiler.core.day_starts import RecentStarts, recent_starts

LONDON = ZoneInfo("Europe/London")
KOLKATA = ZoneInfo("Asia/Kolkata")  # +5:30, no clock changes
ST_JOHNS = ZoneInfo("America/St_Johns")  # -3:30, with clock changes
CAIRO = ZoneInfo("Africa/Cairo")  # its spring change skips midnight
TODAY = date(2026, 12, 10)
YESTERDAY = TODAY - timedelta(days=1)
HOUR = 3600.0
DAY = 86400.0


def midnight(day: date, zone: tzinfo = UTC) -> float:
    return datetime.combine(day, time(), tzinfo=zone).timestamp()


def summary(
    day: date,
    zone: tzinfo = UTC,
    *,
    starts: int = 5,
    seen: float = 1.0,
    observed: float | None = None,
    outdoor: float | None = None,
    hourly: Sequence[int] | None = None,
    unseen: Sequence[int] | None = None,
    late: float = 0.0,
) -> DaySummary:
    """The summary of local ``day``: from its midnight (``late`` seconds after it) to the next,
    the flame known for the share ``seen`` of its length unless ``observed`` seconds are given."""
    start = midnight(day, zone)
    end = midnight(day + timedelta(days=1), zone)
    return replace(
        DaySummary.empty(start + late, end),
        observed_s=seen * (end - start - late) if observed is None else observed,
        starts=starts,
        outdoor_mean=outdoor,
        hourly_starts=None if hourly is None else tuple(hourly),
        unseen_hours=None if unseen is None else tuple(unseen),
    )


def back(count: int, *, first: int = 1) -> list[date]:
    """``count`` consecutive dates from ``first`` days before today, going back, oldest first."""
    return [TODAY - timedelta(days=first + k) for k in reversed(range(count))]


def dates_of(found: RecentStarts) -> list[date]:
    return [day.day for day in found.days]


# --- the days -------------------------------------------------------------------------------


def test_the_last_28_days_up_to_yesterday_oldest_first_and_today_never() -> None:
    kept = [summary(d) for d in back(40, first=-2)]  # 40 days: today and two days ahead among them
    found = recent_starts(reversed(kept), TODAY, UTC)  # any order, any iterable
    assert dates_of(found) == back(28)
    assert found.days[0].day == TODAY - timedelta(days=28)
    assert found.days[-1].day == TODAY - timedelta(days=1)
    assert {day.data for day in found.days} == {"whole"}
    assert len(found.hours) == 24


def test_29_days_kept_show_28_and_the_28th_back_is_the_oldest() -> None:
    found = recent_starts([summary(d) for d in back(29)], TODAY, UTC)
    assert len(found.days) == 28
    assert found.days[0].day == TODAY - timedelta(days=28)


def test_without_yesterday_the_days_end_the_day_before_and_the_window_moves_with_it() -> None:
    found = recent_starts([summary(d) for d in back(40, first=2)], TODAY, UTC)
    assert dates_of(found) == back(28, first=2)
    assert found.days[0].day == TODAY - timedelta(days=29)
    assert found.days[-1].day == TODAY - timedelta(days=2)


def test_a_day_older_than_the_window_is_left_out_with_yesterday_kept() -> None:
    old = summary(TODAY - timedelta(days=29))
    yesterday = summary(TODAY - timedelta(days=1))
    assert dates_of(recent_starts([old, yesterday], TODAY, UTC)) == [YESTERDAY]
    edge = summary(TODAY - timedelta(days=28))
    found = recent_starts([edge, yesterday], TODAY, UTC)
    assert len(found.days) == 28
    assert found.days[0].starts == 5
    assert found.days[1].data == "none"  # the days between stay, with nothing known


def test_a_day_without_a_summary_between_the_kept_ones_stays_as_none() -> None:
    kept = [summary(TODAY - timedelta(days=k), starts=k) for k in (6, 5, 3, 1)]
    found = recent_starts(kept, TODAY, UTC)
    assert dates_of(found) == back(6)
    gap = {day.day: day for day in found.days}
    for missing in (TODAY - timedelta(days=4), TODAY - timedelta(days=2)):
        assert (gap[missing].starts, gap[missing].data, gap[missing].outdoor) == (
            None,
            "none",
            None,
        )
    assert [day.starts for day in found.days] == [6, 5, None, 3, None, 1]


def test_the_days_end_at_the_day_before_yesterday_even_where_it_has_no_summary() -> None:
    kept = [summary(TODAY - timedelta(days=5)), summary(TODAY - timedelta(days=3))]
    found = recent_starts(kept, TODAY, UTC)
    assert [day.starts for day in found.days] == [5, None, 5, None]
    assert found.days[-1].day == TODAY - timedelta(days=2)


@pytest.mark.parametrize(
    "offsets",
    [
        [],
        [30],  # older than the window only
        [30, 60, 400],
        [0],  # today's summary alone
        [0, -1, -5],  # today's and the future's
        [-1, -2, -3],  # a clock set back: every day lies ahead
    ],
)
def test_no_day_in_the_window_no_day_and_no_mean_and_24_unknown_hours(offsets: list[int]) -> None:
    kept = [summary(TODAY - timedelta(days=k), hourly=[1] * 24) for k in offsets]
    found = recent_starts(kept, TODAY, UTC)
    assert found.days == ()
    for mean in (found.last_week, found.week_before, found.all_days):
        assert (mean.whole_days, mean.starts, mean.outdoor) == (0, None, None)
    assert found.hours == (None,) * 24


def test_one_day_is_shown_and_told_by_no_mean() -> None:
    found = recent_starts([summary(TODAY - timedelta(days=1), starts=17, outdoor=-3.0)], TODAY, UTC)
    (day,) = found.days
    assert (day.day, day.starts, day.data, day.outdoor) == (YESTERDAY, 17, "whole", -3.0)
    assert (found.all_days.whole_days, found.all_days.starts) == (1, None)


# --- a day of the summaries: its date, its two summaries -------------------------------------


def test_a_summary_belongs_to_the_date_of_its_start_in_the_zone() -> None:
    """A day of Kolkata starts at 18:30 UTC the evening before: its date is the local one."""
    kept = [summary(TODAY - timedelta(days=k), KOLKATA, starts=k) for k in (3, 2, 1)]
    found = recent_starts(kept, TODAY, KOLKATA)
    assert [(day.day, day.starts) for day in found.days] == [
        (TODAY - timedelta(days=k), k) for k in (3, 2, 1)
    ]
    # Seen from UTC the same moments are the evenings before: the zone decides the date.
    in_utc = recent_starts(kept, TODAY, UTC)
    assert in_utc.days[0].day == TODAY - timedelta(days=4)


def test_a_start_a_second_before_the_next_midnight_still_belongs_to_its_date() -> None:
    late = summary(TODAY - timedelta(days=2), starts=6, late=DAY - 1)
    found = recent_starts([late, summary(TODAY - timedelta(days=1), starts=8)], TODAY, UTC)
    assert [(day.day, day.starts) for day in found.days] == [
        (TODAY - timedelta(days=2), 6),
        (YESTERDAY, 8),
    ]


@pytest.mark.parametrize("reverse", [False, True])
def test_two_summaries_of_one_date_the_one_from_midnight_wins(reverse: bool) -> None:
    on_the_hour = summary(TODAY - timedelta(days=2), starts=7)
    later = summary(TODAY - timedelta(days=2), starts=9, late=3 * HOUR)
    pair = [on_the_hour, later][:: -1 if reverse else 1]
    found = recent_starts([*pair, summary(TODAY - timedelta(days=1))], TODAY, UTC)
    assert found.days[0].starts == 7


@pytest.mark.parametrize("reverse", [False, True])
def test_where_the_clocks_skip_midnight_the_summary_from_the_days_first_moment_wins(
    reverse: bool,
) -> None:
    """Cairo's summer time begins at 00:00 of 24 April 2026: the day starts at 01:00 and has 23
    hours. The summary that starts there is the one from the date's first moment."""
    day = date(2026, 4, 24)
    today = date(2026, 4, 26)
    assert midnight(day + timedelta(days=1), CAIRO) - midnight(day, CAIRO) == 23 * HOUR
    first = summary(day, CAIRO, starts=7)  # from the day's first moment, 01:00
    later = summary(day, CAIRO, starts=9, late=3 * HOUR)
    assert first.start == datetime(2026, 4, 24, 1, tzinfo=CAIRO).timestamp()
    pair = [first, later][:: -1 if reverse else 1]
    found = recent_starts(pair, today, CAIRO)
    assert [(d.day, d.starts) for d in found.days] == [(day, 7)]


@pytest.mark.parametrize("reverse", [False, True])
def test_two_summaries_of_one_date_neither_from_midnight_the_later_wins(reverse: bool) -> None:
    first = summary(TODAY - timedelta(days=2), starts=7, late=1 * HOUR)
    second = summary(TODAY - timedelta(days=2), starts=9, late=5 * HOUR)
    pair = [first, second][:: -1 if reverse else 1]
    found = recent_starts([*pair, summary(TODAY - timedelta(days=1))], TODAY, UTC)
    assert (len(found.days), found.days[0].starts) == (2, 9)


# --- whole, part, none ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("observed", "data"),
    [
        (DAY, "whole"),
        (0.9 * DAY, "whole"),
        (math.nextafter(0.9 * DAY, 0.0), "part"),
        (0.9 * DAY - 1.0, "part"),
        (0.5 * DAY, "part"),
        (0.0, "part"),  # nothing seen
        (math.nan, "part"),
        (-DAY, "part"),
    ],
)
def test_a_day_is_whole_where_the_flame_was_known_for_90_percent_of_it(
    observed: float, data: str
) -> None:
    kept = [summary(YESTERDAY, observed=observed, starts=4)]
    (day,) = recent_starts(kept, TODAY, UTC).days
    assert day.data == data
    assert day.starts == 4  # a part day keeps the starts it saw


@pytest.mark.parametrize(
    ("day", "zone", "hours"),
    [
        (date(2026, 10, 25), LONDON, 25),
        (date(2026, 3, 29), LONDON, 23),
        (date(2026, 11, 1), ST_JOHNS, 25),
        (date(2026, 3, 8), ST_JOHNS, 23),
    ],
)
def test_a_day_of_23_or_25_hours_is_whole_by_its_own_length(
    day: date, zone: tzinfo, hours: int
) -> None:
    today = day + timedelta(days=1)
    length = midnight(today, zone) - midnight(day, zone)
    assert length == hours * HOUR
    whole = recent_starts([summary(day, zone, observed=0.9 * length)], today, zone)
    assert whole.days[0].data == "whole"
    just_under = math.nextafter(0.9 * length, 0.0)
    part = recent_starts([summary(day, zone, observed=just_under)], today, zone)
    assert part.days[0].data == "part"
    # 75000 s seen: under 90 % of a 24-hour day (77760 s), over 90 % of one of 23 hours (74520 s).
    some = recent_starts([summary(day, zone, observed=75000.0)], today, zone)
    assert some.days[0].data == ("whole" if hours == 23 else "part")


@pytest.mark.parametrize("length", [0.0, -3600.0])
def test_a_day_of_no_length_is_a_part_day(length: float) -> None:
    day = TODAY - timedelta(days=1)
    start = midnight(day)
    broken = replace(DaySummary.empty(start, start + length), observed_s=DAY, starts=3)
    found = recent_starts([broken], TODAY, UTC)
    assert (found.days[0].data, found.days[0].starts) == ("part", 3)


def test_a_part_day_keeps_its_outdoor_temperature_and_a_wrong_one_is_none() -> None:
    kept = [
        summary(TODAY - timedelta(days=3), seen=0.5, outdoor=2.5),
        summary(TODAY - timedelta(days=2), outdoor=math.nan),
        summary(TODAY - timedelta(days=1), outdoor=math.inf),
    ]
    found = recent_starts(kept, TODAY, UTC)
    assert [day.outdoor for day in found.days] == [2.5, None, None]


# --- the means --------------------------------------------------------------------------------


def test_a_mean_needs_four_whole_days_and_counts_nothing_else() -> None:
    three = [summary(TODAY - timedelta(days=k), starts=10) for k in (1, 2, 3)]
    parts = [summary(TODAY - timedelta(days=k), starts=500, seen=0.5) for k in (4, 5)]
    found = recent_starts([*three, *parts], TODAY, UTC)
    assert (found.all_days.whole_days, found.all_days.starts) == (3, None)

    four = [*three, summary(TODAY - timedelta(days=6), starts=14)]
    found = recent_starts([*four, *parts], TODAY, UTC)
    assert found.all_days.whole_days == 4
    assert found.all_days.starts == pytest.approx(11.0)  # the part days' 500 are not in it


def test_the_outdoor_mean_needs_four_known_among_the_whole_days_by_itself() -> None:
    def week(known: int, whole: int) -> list[DaySummary]:
        return [
            summary(
                TODAY - timedelta(days=k + 1),
                starts=8,
                outdoor=float(k) if k < known else None,
            )
            for k in range(whole)
        ]

    found = recent_starts(week(3, 5), TODAY, UTC)  # 5 whole, 3 of them with a temperature
    assert (found.all_days.whole_days, found.all_days.starts) == (5, 8.0)
    assert found.all_days.outdoor is None
    found = recent_starts(week(4, 5), TODAY, UTC)
    assert found.all_days.outdoor == pytest.approx(1.5)  # 0, 1, 2, 3
    # A part day's temperature is not one of the whole days'.
    extra = summary(TODAY - timedelta(days=9), seen=0.4, outdoor=-40.0)
    assert recent_starts([*week(4, 5), extra], TODAY, UTC).all_days.outdoor == pytest.approx(1.5)
    # A temperature that is no number is not known: four numbers and one that is none.
    for wrong in (math.nan, math.inf, -math.inf):
        kept = [*week(4, 5)[:4], replace(week(5, 5)[4], outdoor_mean=wrong)]
        found = recent_starts(kept, TODAY, UTC)
        assert found.all_days.outdoor == pytest.approx(1.5), wrong
        kept = [*week(3, 5)[:3], *[replace(d, outdoor_mean=wrong) for d in week(5, 5)[3:]]]
        assert recent_starts(kept, TODAY, UTC).all_days.outdoor is None, wrong


@pytest.mark.parametrize(
    ("count", "week_before_days"),
    [(10, 3), (11, 4), (14, 7), (20, 7)],
)
def test_the_last_week_the_week_before_and_all_days(count: int, week_before_days: int) -> None:
    """Day ``k`` (oldest first) has ``k`` starts; the last week is the last 7 of the days shown,
    the week before the 7 before them — fewer where the days run out —, all days every one."""
    kept = [summary(d, starts=k) for k, d in enumerate(back(count))]
    found = recent_starts(kept, TODAY, UTC)
    assert len(found.days) == count
    assert found.last_week.whole_days == 7
    assert found.last_week.starts == pytest.approx(sum(range(count - 7, count)) / 7)
    assert found.week_before.whole_days == week_before_days
    expected = (
        sum(range(count - 7 - week_before_days, count - 7)) / week_before_days
        if week_before_days >= 4
        else None
    )
    assert found.week_before.starts == (None if expected is None else pytest.approx(expected))
    assert found.all_days.whole_days == count
    assert found.all_days.starts == pytest.approx(sum(range(count)) / count)


def test_the_weeks_count_the_days_of_the_window_gaps_and_part_days_included() -> None:
    """The last 7 days of the window are 7 dates — a gap or a part day is one of them, though
    it adds nothing to the mean."""
    kept = [summary(d, starts=10) for d in back(14)]
    gap, part = TODAY - timedelta(days=3), TODAY - timedelta(days=5)
    kept = [replace(day, observed_s=1.0) if day.start == midnight(part) else day for day in kept]
    kept = [day for day in kept if day.start != midnight(gap)]
    found = recent_starts(kept, TODAY, UTC)
    assert len(found.days) == 14
    assert found.last_week.whole_days == 5
    assert found.last_week.starts == pytest.approx(10.0)
    assert found.week_before.whole_days == 7


# --- the hours --------------------------------------------------------------------------------


def hours_of(starts_at: dict[int, int], length: int = 24) -> list[int]:
    return [starts_at.get(h, 0) for h in range(length)]


def five_days(changes: dict[int, dict[str, object]] | None = None) -> list[DaySummary]:
    """Five whole days back from yesterday, each with 2 starts at 07:00 and the day's own number
    (1 to 5) at 19:00; ``changes``: by that number, the fields to put in."""
    days = []
    for number in range(1, 6):
        day = summary(
            TODAY - timedelta(days=number),
            starts=2 + number,
            hourly=hours_of({7: 2, 19: number}),
        )
        days.append(replace(day, **(changes or {}).get(number, {})))
    return days


def test_the_starts_by_hour_are_the_mean_over_the_whole_days_that_saw_it() -> None:
    found = recent_starts(five_days(), TODAY, UTC)
    assert found.hours[7] == pytest.approx(2.0)
    assert found.hours[19] == pytest.approx(3.0)  # 1 to 5
    assert found.hours[3] == 0.0  # seen, no start: a zero, not unknown
    assert None not in found.hours


def test_three_whole_days_tell_no_hour_and_a_part_day_is_not_a_fourth() -> None:
    kept = five_days()[:3]
    kept.append(summary(TODAY - timedelta(days=4), seen=0.5, hourly=hours_of({7: 9})))
    assert recent_starts(kept, TODAY, UTC).hours == (None,) * 24


def test_a_part_days_hours_are_not_in_the_mean() -> None:
    kept = [*five_days(), summary(TODAY - timedelta(days=6), seen=0.8, hourly=hours_of({7: 100}))]
    assert recent_starts(kept, TODAY, UTC).hours[7] == pytest.approx(2.0)


@pytest.mark.parametrize("unseen", [None, ()])
def test_where_no_hour_is_unseen_every_hour_of_a_whole_day_counts(
    unseen: tuple[int, ...] | None,
) -> None:
    kept = [replace(day, unseen_hours=unseen) for day in five_days()]
    assert recent_starts(kept, TODAY, UTC).hours[19] == pytest.approx(3.0)


def test_an_unseen_hour_is_left_out_of_that_days_mean_only() -> None:
    one = {1: {"unseen_hours": (7,)}}
    found = recent_starts(five_days(one), TODAY, UTC)  # four days still saw 07:00
    assert found.hours[7] == pytest.approx(2.0)
    assert found.hours[19] == pytest.approx(3.0)  # the day's other hours count
    two = {1: {"unseen_hours": (7, 19)}, 2: {"unseen_hours": (7,)}}
    found = recent_starts(five_days(two), TODAY, UTC)
    assert found.hours[7] is None  # three days saw it
    assert found.hours[19] == pytest.approx((2 + 3 + 4 + 5) / 4)  # four did
    assert found.hours[10] == 0.0  # the others: all five


def test_a_day_without_hourly_starts_gives_no_hour() -> None:
    one = {3: {"hourly_starts": None}}
    found = recent_starts(five_days(one), TODAY, UTC)  # four days left
    assert found.hours[19] == pytest.approx((1 + 2 + 4 + 5) / 4)
    two = {3: {"hourly_starts": None}, 4: {"hourly_starts": None}}
    found = recent_starts(five_days(two), TODAY, UTC)
    assert found.hours == (None,) * 24
    assert found.all_days.whole_days == 5  # its starts are told all the same


# --- the clock changes ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("zone", "autumn", "repeated", "spring", "skipped"),
    [
        (LONDON, date(2026, 10, 25), 1, date(2026, 3, 29), 1),
        (ST_JOHNS, date(2026, 11, 1), 1, date(2026, 3, 8), 2),  # half an hour off UTC
    ],
    ids=["london", "st_johns"],
)
class TestClockChange:
    @staticmethod
    def days_to(change: date, zone: tzinfo, **fields: object) -> tuple[list[DaySummary], date]:
        """Three ordinary days (one start an hour) and the day of the change, with ``fields``."""
        ordinary = [summary(change - timedelta(days=k), zone, hourly=[1] * 24) for k in (3, 2, 1)]
        return [*ordinary, replace(summary(change, zone), **fields)], change + timedelta(days=1)

    def test_the_repeated_hour_adds_up_and_the_others_keep_their_clock_hour(
        self, zone: tzinfo, autumn: date, repeated: int, spring: date, skipped: int
    ) -> None:
        counts = [1] * 25
        counts[repeated], counts[repeated + 1] = 2, 3  # the hour and its repeat
        kept, today = self.days_to(autumn, zone, hourly_starts=tuple(counts), starts=sum(counts))
        assert kept[-1].end - kept[-1].start == 25 * HOUR
        found = recent_starts(kept, today, zone)
        assert found.days[-1].data == "whole"
        assert found.hours[repeated] == pytest.approx((1 + 1 + 1 + 5) / 4)
        assert found.hours[repeated + 1] == pytest.approx(1.0)  # the clock hour after the repeat
        assert found.hours[23] == pytest.approx(1.0)
        assert found.hours[0] == pytest.approx(1.0)

    @pytest.mark.parametrize("which", [0, 1])
    def test_the_repeated_hour_is_whole_only_where_both_were(
        self, zone: tzinfo, autumn: date, repeated: int, spring: date, skipped: int, which: int
    ) -> None:
        kept, today = self.days_to(
            autumn, zone, hourly_starts=(1,) * 25, unseen_hours=(repeated + which,)
        )
        found = recent_starts(kept, today, zone)
        assert found.hours[repeated] is None  # three days know it, not four
        assert found.hours[repeated + 1] == pytest.approx(1.0)

    def test_the_hour_the_spring_change_skips_is_not_known_that_day(
        self, zone: tzinfo, autumn: date, repeated: int, spring: date, skipped: int
    ) -> None:
        counts = [1] * 23
        counts[skipped] = 9  # the first hour after the gap
        kept, today = self.days_to(spring, zone, hourly_starts=tuple(counts), starts=sum(counts))
        assert kept[-1].end - kept[-1].start == 23 * HOUR
        found = recent_starts(kept, today, zone)
        assert found.days[-1].data == "whole"
        assert found.hours[skipped] is None  # three days know it
        assert found.hours[skipped + 1] == pytest.approx((1 + 1 + 1 + 9) / 4)
        assert found.hours[23] == pytest.approx(1.0)
        assert found.hours[skipped - 1] == pytest.approx(1.0)

    def test_a_clock_change_day_beside_four_ordinary_ones_leaves_every_hour_known(
        self, zone: tzinfo, autumn: date, repeated: int, spring: date, skipped: int
    ) -> None:
        kept, today = self.days_to(spring, zone, hourly_starts=(1,) * 23)
        kept.append(summary(spring - timedelta(days=4), zone, hourly=[1] * 24))
        found = recent_starts(kept, today, zone)
        assert found.hours[skipped] == pytest.approx(1.0)  # four ordinary days know it


def test_an_ordinary_day_of_a_half_hour_zone_counts_its_hours_by_the_local_clock() -> None:
    counts = hours_of({0: 4, 5: 2, 23: 1})
    kept = [summary(TODAY - timedelta(days=k), KOLKATA, hourly=counts) for k in (1, 2, 3, 4)]
    found = recent_starts(kept, TODAY, KOLKATA)
    assert (found.hours[0], found.hours[5], found.hours[23]) == (4.0, 2.0, 1.0)
    assert found.hours[12] == 0.0
