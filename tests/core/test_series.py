"""Step-wise series: ordering, change-only storage, segments, windows and helpers."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.series import (
    Segment,
    Series,
    duration_where,
    known_duration,
    time_weighted_mean,
)


def test_keeps_only_changes() -> None:
    series = Series([(0, 1.0), (10, 1.0), (20, 2.0), (30, 2.0)])
    assert [(s.t, s.value) for s in series] == [(0, 1.0), (20, 2.0)]


def test_same_time_replaces_last_value() -> None:
    series = Series([(0, 1.0), (10, 2.0)])
    series.append(10, 3.0)
    assert [(s.t, s.value) for s in series] == [(0, 1.0), (10, 3.0)]


def test_same_time_back_to_previous_value_drops_the_sample() -> None:
    series = Series([(0, 1.0), (10, 2.0)])
    series.append(10, 1.0)
    assert [(s.t, s.value) for s in series] == [(0, 1.0)]


def test_a_number_is_kept_only_once_it_moves_past_its_band() -> None:
    """I14.19: within the band of the last value kept, a number is dropped — a slow drift is
    kept at each band's step, a jump at once; unknown, back from unknown and a flag always."""
    series: Series[float] = Series()
    for t, value in enumerate([40.0, 40.03, 40.07, 39.95, 40.1, 40.18, 40.21, 45.0]):
        series.append_beyond(float(t), value, 0.1)
    assert [(s.t, s.value) for s in series] == [(0.0, 40.0), (4.0, 40.1), (6.0, 40.21), (7.0, 45.0)]
    series.append_beyond(8.0, None, 0.1)
    series.append_beyond(9.0, 45.01, 0.1)
    assert [s.value for s in series][-2:] == [None, 45.01]
    flags: Series[bool] = Series()
    for t, flag in enumerate([True, False, True]):
        flags.append_beyond(float(t), flag, 0.1)
    assert [s.value for s in flags] == [True, False, True]
    whole: Series[float] = Series()
    for t, value in enumerate([1.0, 1.01]):
        whole.append_beyond(float(t), value, 0.0)
    assert len(whole) == 2


def test_rejects_samples_going_back_in_time() -> None:
    series = Series([(10, 1.0)])
    with pytest.raises(ValueError, match="older"):
        series.append(5, 2.0)


def test_value_at_holds_until_next_sample() -> None:
    series = Series([(10, 1.0), (20, None), (30, 3.0)])
    assert series.value_at(5) is None
    assert series.value_at(10) == 1.0
    assert series.value_at(19.9) == 1.0
    assert series.value_at(25) is None
    assert series.value_at(1000) == 3.0


def test_segments_cover_the_window_with_unknown_before_first_sample() -> None:
    series = Series([(10, True), (20, False)])
    assert list(series.segments(0, 30)) == [
        Segment(0, 10, None),
        Segment(10, 20, True),
        Segment(20, 30, False),
    ]


def test_segments_clip_to_the_window() -> None:
    series = Series([(0, 1.0), (10, 2.0), (20, 3.0)])
    assert list(series.segments(5, 15)) == [Segment(5, 10, 1.0), Segment(10, 15, 2.0)]
    assert list(series.segments(15, 15)) == []


def test_empty_series_is_unknown() -> None:
    assert list(Series[float]().segments(0, 10)) == [Segment(0, 10, None)]
    assert Series[float]().last is None


def test_window_starts_with_the_value_holding_at_start() -> None:
    series = Series([(0, 1.0), (10, 2.0), (20, 3.0)])
    window = series.window(5, 15)
    assert [(s.t, s.value) for s in window] == [(5, 1.0), (10, 2.0)]


def test_tail_keeps_the_sample_holding_at_start_with_its_own_time() -> None:
    """What the history holds of ``[start, end)``, as ``drop_before`` leaves it: the sample
    holding at the start with its own time, none at or after the end; a copy."""
    series = Series([(0, 1.0), (10, 2.0), (20, 3.0)])
    tail = series.tail(5, 20)
    assert [(s.t, s.value) for s in tail] == [(0, 1.0), (10, 2.0)]
    assert [(s.t, s.value) for s in series.tail(-1, 10)] == [(0, 1.0)]
    assert [(s.t, s.value) for s in series.tail(25, 30)] == [(20, 3.0)]
    assert len(series.tail(5, 0)) == 0
    assert len(Series[float]().tail(0, 10)) == 0
    tail.append(30, 4.0)
    assert len(series) == 3  # the original untouched


def test_assign_takes_the_samples_and_keeps_the_object() -> None:
    series = Series([(0, 1.0)])
    other = Series([(5, 2.0), (10, 3.0)])
    series.assign(other)
    assert [(s.t, s.value) for s in series] == [(5, 2.0), (10, 3.0)]
    other.append(20, 4.0)
    assert len(series) == 2  # a copy of the samples, not the other's lists


def test_drop_before_keeps_the_value_holding_at_the_cut() -> None:
    series = Series([(0, 1.0), (10, 2.0), (20, 3.0)])
    series.drop_before(15)
    assert [(s.t, s.value) for s in series] == [(10, 2.0), (20, 3.0)]
    assert series.value_at(15) == 2.0


def test_durations_ignore_unknown_stretches() -> None:
    flame = Series([(0, True), (10, None), (20, False), (30, True)])
    assert duration_where(flame, 0, 40, bool) == 20
    assert known_duration(flame, 0, 40) == 30


def test_time_weighted_mean_uses_known_data_only() -> None:
    flow = Series([(0, 40.0), (10, None), (20, 60.0)])
    mean = time_weighted_mean(flow, 0, 30)
    assert mean.value == pytest.approx(50.0)
    assert mean.known_s == 20
    assert time_weighted_mean(Series[float](), 0, 10).value is None


def test_older_samples_go_before_the_first_one() -> None:
    """A backfill from the recorder arrives after live samples: it goes before them, and only
    what is older than the first live sample."""
    live = Series([(100.0, 2.0), (200.0, 3.0)])
    live.prepend(Series([(0.0, 1.0), (50.0, 2.0), (150.0, 9.0)]))
    assert [(s.t, s.value) for s in live] == [(0.0, 1.0), (50.0, 2.0), (200.0, 3.0)]
    empty: Series[float] = Series()
    empty.prepend(Series([(0.0, 1.0)]))
    assert [(s.t, s.value) for s in empty] == [(0.0, 1.0)]


def _window_by_segments(series: Series[float], start: float, end: float) -> list:
    """The window as the segments define it: the reference the fast copy must match."""
    reference: Series[float] = Series(
        (segment.start, segment.value) for segment in series.segments(start, end)
    )
    return [(s.t, s.value) for s in reference]


def test_the_window_matches_its_segments_on_random_series() -> None:
    """A9: the window is cut out of the sample lists (bisect), not rebuilt sample by sample; it
    must hold exactly what the segments say."""
    import random

    rng = random.Random(7)
    for _ in range(300):
        t, samples = 0.0, []
        for _k in range(rng.randrange(0, 12)):
            t += rng.choice([1.0, 2.0, 5.0])
            samples.append((t, rng.choice([None, 1.0, 2.0, 3.0])))
        series = Series(samples)
        start = rng.uniform(-3.0, t + 3.0)
        end = start + rng.uniform(0.0, 20.0)
        got = [(s.t, s.value) for s in series.window(start, end)]
        assert got == _window_by_segments(series, start, end), (samples, start, end)
        between = series.times_between(start, end)
        assert between == [s for s, _v in samples if start < s < end and s in series._times]


def test_the_value_before_a_moment_leaves_a_sample_at_it_out() -> None:
    series = Series([(10.0, 1.0), (20.0, 2.0)])
    assert series.value_before(20.0) == 1.0  # the sample at 20 left out
    assert series.value_at(20.0) == 2.0
    assert series.value_before(25.0) == 2.0
    assert series.value_before(10.0) is None  # nothing before the first sample
    assert Series().value_before(5.0) is None


# --- Mutation testing (2026-10-12): the last sample, empty windows, short means ---


@pytest.mark.parametrize(
    ("samples", "expected"),
    [
        ([(0.0, 1.0)], [(0.0, 4.0)]),
        ([(0.0, 1.0), (10.0, 2.0), (20.0, 3.0)], [(0.0, 1.0), (10.0, 2.0), (20.0, 4.0)]),
    ],
    ids=["only_sample", "last_of_three"],
)
def test_same_time_replaces_only_the_last_sample(
    samples: list[tuple[float, float]], expected: list[tuple[float, float]]
) -> None:
    """A sample at the last one's time replaces the last one — also when it is the only one —
    and leaves every earlier sample as it was."""
    series = Series(samples)
    series.append(samples[-1][0], 4.0)
    assert [(s.t, s.value) for s in series] == expected


@pytest.mark.parametrize(("start", "end"), [(10.0, 10.0), (10.0, 5.0)], ids=["empty", "reversed"])
def test_an_empty_window_copies_nothing(start: float, end: float) -> None:
    """Negative: a window with no time in it holds no sample, not even the value at its start."""
    series = Series([(0.0, 1.0), (20.0, 2.0)])
    assert len(series.window(start, end)) == 0


@pytest.mark.parametrize("known_s", [0.5, 1.0])
def test_a_mean_over_a_second_or_less_of_known_data_is_that_value(known_s: float) -> None:
    """Any known data at all gives a mean, however short: a second or less is not "nothing"."""
    mean = time_weighted_mean(Series([(0.0, 40.0)]), 0.0, known_s)
    assert mean.value == pytest.approx(40.0)
    assert mean.known_s == known_s
