"""The energy signature (``docs/en/development/plans/plan-i10-boiler-page.md``, I10.7): each day's
heating gas against its mean outdoor temperature, the days the plugin only watched and the days
under control apart, each with its fitted line — by the building fit's own rules — and the two
compared where their temperatures overlap."""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.daily import DaySummary
from custom_components.vtherm_smart_boiler.core.signature import (
    NoLine,
    energy_signature,
)

HOUR = 3600.0
DAY = 86400.0


def day(
    index: int,
    outdoor: float | None,
    gas: float | None,
    *,
    controlled: bool = False,
    hours: float = 24.0,
    observed: float = 1.0,
) -> DaySummary:
    start = index * DAY
    end = start + hours * HOUR
    return replace(
        DaySummary.empty(start, end),
        observed_s=observed * (end - start),
        outdoor_mean=outdoor,
        gas=gas,
        controlled_s=2 * HOUR if controlled else 0.0,
    )


def line_days(
    first: int, slope: float, intercept: float, temperatures: list[float], **kw: object
) -> list[DaySummary]:
    return [
        day(first + k, t, intercept + slope * t, **kw)  # type: ignore[arg-type]
        for k, t in enumerate(temperatures)
    ]


COLD = [-6.0, -4.0, -2.0, 0.0, 2.0, 4.0, 6.0, 8.0]


def test_the_days_watched_and_under_control_are_fitted_apart() -> None:
    days = [
        *line_days(0, -0.8, 12.0, COLD),
        *line_days(20, -0.7, 10.5, COLD, controlled=True),
    ]
    signature = energy_signature(days, threshold=15.0)
    watched, control = signature.observing.line, signature.control.line
    assert watched is not None
    assert control is not None
    assert (watched.slope, watched.intercept) == (pytest.approx(-0.8), pytest.approx(12.0))
    assert (control.slope, control.intercept) == (pytest.approx(-0.7), pytest.approx(10.5))
    assert (watched.low, watched.high, watched.days) == (-6.0, 8.0, 8)
    assert watched.r_squared == pytest.approx(1.0)
    assert watched.balance == pytest.approx(15.0)  # where the heating gas reaches nothing
    assert [d.controlled for d in signature.days] == [False] * 8 + [True] * 8
    # Compared in the middle of the temperatures both share: at 1 °C.
    compared = signature.comparison
    assert compared is not None
    assert compared.outdoor == pytest.approx(1.0)
    assert (compared.observing, compared.control) == (pytest.approx(11.2), pytest.approx(9.8))
    assert compared.change == pytest.approx(9.8 / 11.2 - 1)


def test_warm_days_and_days_without_heating_gas_are_shown_not_fitted() -> None:
    days = [*line_days(0, -0.8, 12.0, COLD), day(30, 16.0, 0.4), day(31, 5.0, 0.0)]
    signature = energy_signature(days, threshold=15.0)
    assert [d.fitted for d in signature.days][-2:] == [False, False]
    assert signature.observing.line is not None
    assert signature.observing.line.days == 8


def test_a_day_needs_its_gas_its_temperature_and_most_of_it_seen() -> None:
    days = [
        day(0, 2.0, None),
        day(1, None, 5.0),
        day(2, 2.0, 5.0, observed=0.5),
        day(3, 2.0, 5.0),
        day(4, 2.0, 5.0, hours=0.0),  # a stored day with no length
    ]
    assert [d.start for d in energy_signature(days, threshold=15.0).days] == [3 * DAY]


def test_a_day_of_23_hours_counts_as_a_whole_day() -> None:
    [shown] = energy_signature([day(0, 2.0, 23.0, hours=23.0)], threshold=None).days
    assert shown.gas == pytest.approx(24.0)


@pytest.mark.parametrize(
    ("days", "reason"),
    [
        (line_days(0, -0.8, 12.0, COLD[:6]), NoLine.TOO_FEW_DAYS),
        (
            line_days(0, -0.8, 12.0, [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]),
            NoLine.TOO_LITTLE_SPREAD,
        ),
        (line_days(0, 0.3, 4.0, COLD), NoLine.NOT_HEATING),
        (
            [
                day(k, t, g)
                for k, (t, g) in enumerate(zip(COLD, [9, 2, 14, 6, 13, 3, 10, 5], strict=True))
            ],
            NoLine.TOO_SCATTERED,
        ),
    ],
)
def test_no_line_where_the_days_cannot_carry_one(days: list[DaySummary], reason: NoLine) -> None:
    fit = energy_signature(days, threshold=15.0).observing
    assert (fit.line, fit.reason) == (None, reason)


def test_no_comparison_without_both_lines_or_shared_temperatures() -> None:
    watched = line_days(0, -0.8, 12.0, COLD)
    assert energy_signature(watched, threshold=15.0).comparison is None
    warmer = [7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0]
    control = line_days(20, -0.7, 10.5, [t + 10 for t in COLD[:1]] + warmer[1:], controlled=True)
    apart = energy_signature(
        [*line_days(0, -0.8, 12.0, [-14.0, -13, -12, -11, -10, -9, -8, -6]), *control],
        threshold=15.0,
    )
    assert apart.observing.line is not None
    assert apart.control.line is not None
    assert apart.comparison is None


def test_no_comparison_where_the_watched_line_gives_no_gas() -> None:
    """Where the watched line, fitted over days that end near no heating, reaches zero in the
    shared temperatures, there is nothing to compare against."""
    watched = [
        (-8, 10),
        (-6, 9),
        (-4, 6),
        (-2, 5),
        (0, 2.2),
        (2, 1.0),
        (4, 0.3),
        (6, 0.05),
        (8, 0.05),
    ]
    control = [(4, 3), (5, 2.8), (6, 2.6), (7, 2.4), (8, 2.2), (9, 2.0), (10, 1.8), (12, 1.5)]
    days = [
        *(day(k, t, g) for k, (t, g) in enumerate(watched)),
        *(day(20 + k, t, g, controlled=True) for k, (t, g) in enumerate(control)),
    ]
    signature = energy_signature(days, threshold=15.0)
    assert signature.observing.line is not None
    assert signature.control.line is not None
    assert signature.observing.line.at(6.0) < 0
    assert signature.comparison is None


def test_without_a_threshold_every_day_with_heating_gas_counts() -> None:
    days = [*line_days(0, -0.8, 12.0, COLD), day(30, 14.0, 0.8)]
    fit = energy_signature(days, threshold=None).observing
    assert fit.line is not None
    assert fit.line.days == 9


# --- I13.4: the comparison's ranges ------------------------------------------------------------

TEN = [-6.0, -4.5, -3.0, -1.5, 0.0, 1.5, 3.0, 4.5, 6.0, 7.5]


def wavy(
    first: int,
    slope: float,
    intercept: float,
    error: float,
    *,
    warmer: float = 0.0,
    controlled: bool = False,
) -> list[DaySummary]:
    """Ten days on a line, ``warmer`` than ``TEN``, each off by ``error`` in runs of two."""
    return [
        day(
            first + k,
            t + warmer,
            intercept + slope * (t + warmer) + error * (1 if k % 4 < 2 else -1),
            controlled=controlled,
        )
        for k, t in enumerate(TEN)
    ]


def test_clean_lines_show_their_difference_with_no_range() -> None:
    """Days exactly on two lines: no error, each range is its value; the difference is
    shown."""
    signature = energy_signature(
        [*line_days(0, -0.8, 12.0, COLD), *line_days(20, -0.7, 10.5, COLD, controlled=True)],
        threshold=15.0,
    )
    compared = signature.comparison
    assert compared is not None
    assert (compared.observing_low, compared.observing_high) == (
        pytest.approx(11.2),
        pytest.approx(11.2),
    )
    assert (compared.control_low, compared.control_high) == (
        pytest.approx(9.8),
        pytest.approx(9.8),
    )
    assert compared.change_low == pytest.approx(compared.change)
    assert compared.change_high == pytest.approx(compared.change)
    assert compared.shown


def test_scattered_days_show_no_difference_where_the_ranges_overlap() -> None:
    """Days off by ±1.5 a day around lines 3 % apart: the ranges overlap — no difference
    shown, the change's range holding zero."""
    signature = energy_signature(
        [*wavy(0, -0.8, 12.0, 1.5), *wavy(20, -0.8, 11.64, 1.5, controlled=True)],
        threshold=15.0,
    )
    compared = signature.comparison
    assert compared is not None
    assert compared.change == pytest.approx(-0.03, abs=0.01)
    assert compared.observing_low < compared.observing < compared.observing_high
    assert compared.control_high > compared.observing_low
    assert not compared.shown
    assert compared.change_low is not None
    assert compared.change_high is not None
    assert compared.change_low < 0 < compared.change_high


def test_a_large_difference_is_shown_beyond_the_scatter() -> None:
    """The same scatter around lines 40 % apart: the ranges part — the difference is shown."""
    signature = energy_signature(
        [*wavy(0, -0.8, 12.0, 0.3), *wavy(20, -0.48, 7.2, 0.3, controlled=True)],
        threshold=15.0,
    )
    compared = signature.comparison
    assert compared is not None
    assert compared.change == pytest.approx(-0.4, abs=0.02)
    assert compared.shown
    assert compared.change_high is not None
    assert compared.change_high < 0


def test_a_watched_range_down_to_zero_leaves_the_change_unbounded() -> None:
    """Where the watched range reaches zero — compared at the warm end of a scattered watched
    line — the change could be anything: no range for it, and no difference shown."""
    signature = energy_signature(
        [*wavy(0, -0.8, 7.0, 2.5), *wavy(20, -0.2, 4.0, 0.3, warmer=10.0, controlled=True)],
        threshold=None,
    )
    compared = signature.comparison
    assert compared is not None
    assert compared.observing > 0
    assert compared.observing_low <= 0
    assert (compared.change_low, compared.change_high) == (None, None)
    assert not compared.shown


def test_days_apart_are_not_taken_as_correlated() -> None:
    """The same days a week apart do not follow each other: no allowance — a narrower range
    than day after day."""
    near = energy_signature(
        [*wavy(0, -0.8, 12.0, 1.0), *wavy(20, -0.7, 10.5, 1.0, controlled=True)], threshold=15.0
    )
    far = energy_signature(
        [
            *(replace(d, start=d.start * 7, end=d.start * 7 + DAY) for d in wavy(0, -0.8, 12, 1)),
            *wavy(200, -0.7, 10.5, 1.0, controlled=True),
        ],
        threshold=15.0,
    )
    assert near.comparison is not None
    assert far.comparison is not None
    near_width = near.comparison.observing_high - near.comparison.observing_low
    far_width = far.comparison.observing_high - far.comparison.observing_low
    assert far_width < near_width


# --- W63-D10: one gas source in a signature, the days left out, each group's days and spread ----
# ``energy_signature(days, threshold, gas_key)``: ``None`` takes every day, as before; a text only
# the days with that very key; ``""`` none. ``Signature.left_out`` counts the days that would have
# been shown but for their gas source; ``SignatureFit.days`` and ``spread`` are a group's heating
# days and the kelvins their outdoor temperatures spread over (``None`` without a day).


def keyed(days: list[DaySummary], key: str) -> list[DaySummary]:
    return [replace(d, gas_key=key) for d in days]


def two_sources() -> list[DaySummary]:
    """Eight cold days on one line with source "a", eight on another with source "b"."""
    return [
        *keyed(line_days(0, -0.8, 12.0, COLD), "a"),
        *keyed(line_days(20, -0.5, 6.0, COLD), "b"),
    ]


def test_no_gas_key_given_takes_every_day_as_before() -> None:
    days = [*two_sources(), *line_days(40, -0.6, 8.0, COLD)]  # the last with no key at all
    signature = energy_signature(days, threshold=15.0)
    assert len(signature.days) == 24
    assert signature.left_out == 0
    plain = energy_signature([replace(d, gas_key="") for d in days], threshold=15.0)
    assert signature == plain  # the keys alone change nothing where none is asked for
    assert energy_signature(days, 15.0, None) == signature


def test_two_gas_sources_are_never_in_one_line() -> None:
    days = two_sources()
    for key, slope, first in (("a", -0.8, 0), ("b", -0.5, 20)):
        signature = energy_signature(days, 15.0, key)
        assert [d.start for d in signature.days] == [(first + k) * DAY for k in range(8)]
        line = signature.observing.line
        assert line is not None
        assert line.slope == pytest.approx(slope)
        assert line.days == 8
        assert signature.left_out == 8
    # Together they would be one scattered line: the key keeps them from being fitted so.
    mixed = energy_signature(days, 15.0)
    assert mixed.observing.line is None or mixed.observing.line.r_squared < 0.99


def test_a_key_no_day_has_shows_no_day_and_leaves_them_all_out() -> None:
    signature = energy_signature(two_sources(), 15.0, "c")
    assert signature.days == ()
    assert signature.left_out == 16
    assert signature.observing.line is None
    assert signature.observing.reason is NoLine.TOO_FEW_DAYS


def test_the_keys_are_told_apart_exactly() -> None:
    days = keyed(line_days(0, -0.8, 12.0, COLD), "Abc")
    for other in ("abc", "Abc ", " Abc", "ABC", "Ab"):
        assert energy_signature(days, 15.0, other).days == ()
        assert energy_signature(days, 15.0, other).left_out == 8
    assert len(energy_signature(days, 15.0, "Abc").days) == 8


def test_the_empty_key_shows_no_day() -> None:
    """A source not known — gas use off, or a day kept before its source was told — is no source
    to compare by: a day with no key is never shown, and asking for none shows none."""
    unkeyed = line_days(0, -0.8, 12.0, COLD)
    for given, held in (("", ""), ("", "a"), ("a", "")):
        signature = energy_signature(keyed(unkeyed, held), 15.0, given)
        assert signature.days == (), (given, held)
        assert signature.observing.line is None
        assert signature.observing.reason is NoLine.TOO_FEW_DAYS
        # Each of the eight days would have been shown but for its (missing) source: counted.
        assert signature.left_out == 8, (given, held)
    # Days that have a source, in a signature that asks for a source, are left out and counted.
    assert energy_signature(keyed(unkeyed, ""), 15.0, "a").left_out == 8


def test_the_days_of_the_other_group_are_left_out_by_their_source_too() -> None:
    days = [
        *keyed(line_days(0, -0.8, 12.0, COLD), "a"),
        *keyed(line_days(20, -0.7, 10.5, COLD, controlled=True), "a"),
        *keyed(line_days(40, -0.7, 10.5, COLD, controlled=True), "b"),
    ]
    signature = energy_signature(days, 15.0, "a")
    assert signature.observing.line is not None
    assert signature.control.line is not None
    assert signature.control.line.days == 8
    assert signature.left_out == 8
    assert signature.comparison is not None  # the two lines of one source are compared
    only_b = energy_signature(days, 15.0, "b")
    assert only_b.observing.line is None
    assert only_b.comparison is None
    assert only_b.left_out == 16


def test_only_days_that_would_be_shown_are_counted_as_left_out() -> None:
    """A day another source measured, but with no gas, no outdoor mean, little of it seen or no
    length, would not be shown with any key: it is not "left out for its gas source"."""
    others = keyed(
        [
            day(0, 2.0, 5.0),  # would be shown
            day(1, 2.0, None),  # no gas
            day(2, None, 5.0),  # no outdoor temperature
            day(3, 2.0, 5.0, observed=0.5),  # half of it seen
            day(4, 2.0, 5.0, hours=0.0),  # no length
            day(5, 2.0, 5.0, observed=0.89),  # just under most of it
            day(6, 20.0, 0.0),  # warm, no heating gas: shown, not fitted
        ],
        "b",
    )
    mine = keyed([day(10, 2.0, 5.0)], "a")
    signature = energy_signature([*others, *mine], 15.0, "a")
    assert [d.start for d in signature.days] == [10 * DAY]
    assert signature.left_out == 2  # days 0 and 6
    assert energy_signature(others, 15.0, "a").left_out == 2


def test_a_day_of_the_right_source_that_would_not_be_shown_is_not_left_out() -> None:
    days = keyed([day(0, 2.0, None), day(1, None, 5.0), day(2, 2.0, 5.0, observed=0.5)], "a")
    signature = energy_signature(days, 15.0, "a")
    assert (signature.days, signature.left_out) == ((), 0)


def test_the_days_left_out_come_into_no_group_count_or_spread() -> None:
    days = two_sources()
    fit = energy_signature(days, 15.0, "a").observing
    assert fit.days == 8
    assert fit.spread == pytest.approx(14.0)  # -6 to 8 °C: the days of "b" add nothing


def test_a_day_the_cutoff_held_is_fitted_as_any_other() -> None:
    """The gas it saves is part of what control does: the cut-off's day is neither left out of
    the line nor flagged in the signature."""
    plain = line_days(0, -0.8, 12.0, COLD)
    held = [replace(d, cutoff_held=True) for d in plain]
    asked_for_none = energy_signature(held, 15.0)  # no key given: every day, as before
    assert asked_for_none == energy_signature(plain, 15.0)
    assert len(asked_for_none.days) == 8
    assert asked_for_none.observing.line is not None
    assert asked_for_none.observing.line.days == 8
    kept = energy_signature(keyed(held, "a"), 15.0, "a")
    assert kept == energy_signature(keyed(plain, "a"), 15.0, "a")
    assert kept.observing.line is not None
    assert kept.observing.line.days == 8
    assert kept.left_out == 0
    mixed = [*keyed(plain[:4], "a"), *keyed([replace(d, cutoff_held=True) for d in plain[4:]], "a")]
    assert energy_signature(mixed, 15.0, "a").observing.line is not None


def test_a_group_tells_its_heating_days_and_how_far_they_spread() -> None:
    days = [*line_days(0, -0.8, 12.0, COLD), *line_days(20, -0.7, 10.5, COLD[:3], controlled=True)]
    signature = energy_signature(days, 15.0)
    assert (signature.observing.days, signature.observing.spread) == (8, pytest.approx(14.0))
    # Under control: three days, no line, but the days and their spread are told.
    assert signature.control.line is None
    assert (signature.control.days, signature.control.spread) == (3, pytest.approx(4.0))


def test_a_group_without_a_heating_day_has_no_spread() -> None:
    signature = energy_signature([], 15.0)
    assert (signature.observing.days, signature.observing.spread) == (0, None)
    assert (signature.control.days, signature.control.spread) == (0, None)
    # Warm days and days with no heating gas are shown, not heating days.
    only_warm = energy_signature([day(0, 18.0, 0.5), day(1, 5.0, 0.0)], 15.0)
    assert len(only_warm.days) == 2
    assert (only_warm.observing.days, only_warm.observing.spread) == (0, None)


def test_a_group_with_one_heating_day_has_a_spread_of_nothing() -> None:
    fit = energy_signature([day(0, 3.0, 8.0)], 15.0).observing
    assert (fit.days, fit.spread) == (1, 0.0)
    assert fit.reason is NoLine.TOO_FEW_DAYS


def test_the_days_and_spread_count_the_fitted_days_not_the_warm_ones() -> None:
    days = [*line_days(0, -0.8, 12.0, COLD), day(30, 16.0, 0.4), day(31, 5.0, 0.0)]
    fit = energy_signature(days, 15.0).observing
    assert fit.days == 8
    assert fit.spread == pytest.approx(14.0)  # the warm day at 16 °C is not in it
    assert fit.line is not None
    assert fit.line.days == fit.days
    # Without a threshold the warm day with gas is a heating day too.
    open_ended = energy_signature(days, None).observing
    assert open_ended.days == 9
    assert open_ended.spread == pytest.approx(22.0)


def test_the_spread_is_told_where_the_line_fails_for_it() -> None:
    narrow = line_days(0, -0.8, 12.0, [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5])
    fit = energy_signature(narrow, 15.0).observing
    assert fit.reason is NoLine.TOO_LITTLE_SPREAD
    assert (fit.days, fit.spread) == (8, pytest.approx(3.5))
