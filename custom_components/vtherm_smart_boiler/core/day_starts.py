"""The burner's heating starts of the last four weeks, day by day and by clock hour, with their
means — for the AI assistants' tool on the analyses (``llm.AnalysesTool``). The rules are those of
the page's tab Analyses (``frontend/src/analyses.ts``: ``daySlots``, ``meansOf``, ``dayHours``,
``hourProfile``; ``docs/en/development/plans/plan-w63-analyses-tab.md``, W63-D3, D4), so the page
and an assistant never tell two different figures.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from math import isfinite

from .daily import DaySummary

HOUR = 3600.0
DAYS_SHOWN = 28
WEEK_DAYS = 7
WHOLE_DAYS_NEEDED = 4  # a mean over fewer whole days says more about those days than the boiler
WHOLE_DAY = 0.9  # the share of a day the flame was known for, for it to count as whole
CLOCK_HOURS = 24

WHOLE, PART, NONE = "whole", "part", "none"


@dataclass(frozen=True, slots=True)
class StartsDay:
    day: date
    starts: int | None  # ``None``: no summary kept
    data: str  # WHOLE, PART or NONE
    outdoor: float | None  # °C, the day's mean


@dataclass(frozen=True, slots=True)
class StartsMean:
    """The means over the whole days of some days; ``None`` over fewer than needed."""

    whole_days: int
    starts: float | None
    outdoor: float | None


@dataclass(frozen=True, slots=True)
class RecentStarts:
    days: tuple[StartsDay, ...]  # oldest first, without today
    last_week: StartsMean
    week_before: StartsMean
    all_days: StartsMean
    hours: tuple[float | None, ...]  # the mean starts of each clock hour, from 00 on


def recent_starts(days: Iterable[DaySummary], today: date, zone: tzinfo) -> RecentStarts:
    """The last ``DAYS_SHOWN`` days before ``today`` in ``zone``: up to yesterday where its
    summary is kept, else to the day before, from the oldest kept among them; a date without a
    summary keeps its place."""
    kept = _by_date(days, zone)
    last = today - timedelta(days=1)
    if last not in kept:
        last -= timedelta(days=1)
    dates = [last - timedelta(days=back) for back in range(DAYS_SHOWN - 1, -1, -1)]
    first = next((place for place, day in enumerate(dates) if day in kept), len(dates))
    shown = tuple(_day(day, kept.get(day)) for day in dates[first:])
    whole = [kept[found.day] for found in shown if found.data == WHOLE]
    return RecentStarts(
        days=shown,
        last_week=_means(shown[-WEEK_DAYS:]),
        week_before=_means(shown[-2 * WEEK_DAYS : -WEEK_DAYS]),
        all_days=_means(shown),
        hours=_by_hour(whole, zone),
    )


def _by_date(days: Iterable[DaySummary], zone: tzinfo) -> dict[date, DaySummary]:
    """The summaries by the date they start on; of two of one date the one from its first moment
    (01:00 where the clocks skip midnight), else the later one."""
    kept: dict[date, DaySummary] = {}
    for summary in sorted(days, key=lambda found: found.start):
        day = _local(summary.start, zone).date()
        other = kept.get(day)
        if other is None or other.start != datetime.combine(day, time.min, zone).timestamp():
            kept[day] = summary
    return kept


def _local(at: float, zone: tzinfo) -> datetime:
    return datetime.fromtimestamp(at, UTC).astimezone(zone)


def _day(day: date, summary: DaySummary | None) -> StartsDay:
    if summary is None:
        return StartsDay(day, None, NONE, None)
    length = summary.end - summary.start
    whole = length > 0 and summary.observed_s >= WHOLE_DAY * length
    outdoor = summary.outdoor_mean
    if outdoor is not None and not isfinite(outdoor):
        outdoor = None  # no number is no temperature, as on the page
    return StartsDay(day, summary.starts, WHOLE if whole else PART, outdoor)


def _mean(values: Sequence[float]) -> float | None:
    return None if len(values) < WHOLE_DAYS_NEEDED else sum(values) / len(values)


def _means(days: Sequence[StartsDay]) -> StartsMean:
    whole = [day for day in days if day.data == WHOLE]
    return StartsMean(
        len(whole),
        _mean([day.starts for day in whole if day.starts is not None]),
        _mean([day.outdoor for day in whole if day.outdoor is not None]),
    )


def _by_hour(whole: Iterable[DaySummary], zone: tzinfo) -> tuple[float | None, ...]:
    known: list[list[float]] = [[] for _hour in range(CLOCK_HOURS)]
    for summary in whole:
        for hour, count in _hours_seen(summary, zone).items():
            known[hour].append(count)
    return tuple(_mean(counts) for counts in known)


def _hours_seen(summary: DaySummary, zone: tzinfo) -> dict[int, int]:
    """A whole day's starts by clock hour, the hours seen whole only: the hour the clocks repeat
    adds up and is seen only where both were, the one they skip is not there."""
    unseen = summary.unseen_hours or ()  # not kept: every hour of a whole day counts as seen
    counts: dict[int, int] = {}
    partly: set[int] = set()
    for place, count in enumerate(summary.hourly_starts or ()):
        hour = _local(summary.start + place * HOUR, zone).hour
        counts[hour] = counts.get(hour, 0) + count
        if place in unseen:
            partly.add(hour)
    return {hour: count for hour, count in counts.items() if hour not in partly}
