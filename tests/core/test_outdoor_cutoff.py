"""W33: the central heating held off above an outdoor temperature (the owner's decisions of
2026-12-18, ``docs/en/development/plans/plan-w33-outdoor-cutoff.md``, R2 and W33-D1 … D17).

The cut-off's own state, pure: ``follow_cutoff`` works out, at every control step, whether heating
is held off, from the previous state, the option, the outdoor state the curve uses (its effective
value and its source), whether the monitor's check rejected a live sensor, when the live source
last reported, and the time. These tests are written from the plan, not from the code:

- the band (strictly above the threshold to start, at or below threshold − band to end);
- the sources it compares (``sensor``, ``weather``, ``held``) and those it lets go
  (``average_24h``, ``cold_day``, none, not a finite number);
- the weather entity standing in for a sensor without a reading, for an hour (W33-D16);
- a frozen source, let go after 6 hours without a report (W33-D17);
- an unusable option (the bounds and the 9 °C floor) — never holds.

Names beyond the plan's, for the main session to align: ``CutoffState`` (the state ``follow_cutoff``
returns and takes, ``CutoffState()`` being "not holding", no memory) with ``holding``, ``status``,
``since``, and, in the one test that reads them, ``value`` and ``source``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.curve import (
    DEFAULT_HOLD_S,
    OutdoorSource,
    OutdoorState,
    update_outdoor,
)
from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import (
    FROZEN_S,
    CutoffConfig,
    CutoffState,
    CutoffStatus,
    follow_cutoff,
)

MIN = 60.0
HOUR = 3600.0
T0 = 1_000_000.0  # a realistic clock

SENSOR = OutdoorSource.SENSOR
WEATHER = OutdoorSource.WEATHER
HELD = OutdoorSource.HELD
AVERAGE = OutdoorSource.AVERAGE
COLD_DAY = OutdoorSource.COLD_DAY

CFG = CutoffConfig(on=True, threshold=20.0, band=1.0)
_FRESH = object()  # "reported just now"


def config(threshold: float | None = 20.0, band: float | None = 1.0, on: bool = True):
    return CutoffConfig(on=on, threshold=threshold, band=band)


def step(
    previous: CutoffState,
    value: float | None,
    source: OutdoorSource = SENSOR,
    *,
    t: float,
    cfg: CutoffConfig | None = CFG,
    rejected: bool = False,
    reported: Any = _FRESH,
) -> CutoffState:
    """One control step: the curve's effective ``value`` and ``source`` at time ``t``. The live
    source reported just now unless ``reported`` says another time or none."""
    outdoor = OutdoorState(average=value, effective=value, source=source, updated_at=t)
    reported_at = t if reported is _FRESH else reported
    return follow_cutoff(previous, cfg, outdoor, rejected, reported_at, t)


@dataclass(frozen=True)
class Move:
    t: float
    value: float | None
    source: OutdoorSource = SENSOR
    rejected: bool = False
    reported: Any = _FRESH


def walk(
    moves: list[Move], cfg: CutoffConfig | None = CFG, state: CutoffState | None = None
) -> list[CutoffState]:
    """The states after each move, from ``state`` ("not holding" by default)."""
    state = CutoffState() if state is None else state
    found = []
    for m in moves:
        state = step(
            state, m.value, m.source, t=m.t, cfg=cfg, rejected=m.rejected, reported=m.reported
        )
        found.append(state)
    return found


def holding(value: float = 25.0, t: float = T0, source: OutdoorSource = SENSOR) -> CutoffState:
    """A state that is holding, reached at ``t`` the plain way: a reading well above the
    threshold."""
    state = step(CutoffState(), value, source, t=t)
    assert state.holding is True
    return state


# --- the constants and the shape ---------------------------------------------------------------


def test_the_frozen_limit_is_six_hours() -> None:
    """W33-D17: the plugin's own choice, provisional (K4)."""
    assert FROZEN_S == 6 * HOUR


def test_the_statuses_are_the_ones_the_page_and_the_translations_use() -> None:
    assert {s.value for s in CutoffStatus} >= {
        "off",
        "holding",
        "below",
        "no_live_reading",
        "invalid",
    }


def test_the_state_starts_as_not_holding() -> None:
    """R2 rule 8: no stored state — after a restart or a reload — is "not holding"."""
    assert CutoffState().holding is False


# --- the option off ----------------------------------------------------------------------------


@pytest.mark.parametrize("cfg", [config(on=False), None], ids=["switched_off", "no_config"])
def test_option_off_never_holds_at_30_degrees(cfg: CutoffConfig | None) -> None:
    states = walk([Move(T0, 30.0), Move(T0 + 60.0, 45.0, WEATHER)], cfg)
    assert [s.holding for s in states] == [False, False]
    assert all(s.status == "off" for s in states)


def test_switching_the_option_off_ends_a_hold_at_once() -> None:
    held = holding()
    after = step(held, 30.0, t=T0 + 60.0, cfg=config(on=False))
    assert after.holding is False
    assert after.status == "off"


# --- the band ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [(25.0, True), (20.1, True), (20.0, False), (19.9, False), (15.0, False)],
)
def test_holding_starts_strictly_above_the_threshold(value: float, expected: bool) -> None:
    state = step(CutoffState(), value, t=T0)
    assert state.holding is expected
    assert state.status == ("holding" if expected else "below")


@pytest.mark.parametrize(
    ("value", "expected"),
    [(20.0, True), (19.5, True), (19.1, True), (19.0, False), (18.9, False), (10.0, False)],
)
def test_holding_ends_at_or_below_the_threshold_less_the_band(value: float, expected: bool) -> None:
    state = step(holding(), value, t=T0 + 60.0)
    assert state.holding is expected
    assert state.status == ("holding" if expected else "below")


@pytest.mark.parametrize(
    ("band", "still", "ends"),
    [(0.5, 19.6, 19.5), (1.0, 19.1, 19.0), (3.0, 17.1, 17.0)],
    ids=["band_0.5", "band_1", "band_3"],
)
def test_the_band_is_the_users(band: float, still: float, ends: float) -> None:
    cfg = config(band=band)
    assert step(holding(), still, t=T0 + 60.0, cfg=cfg).holding is True
    assert step(holding(), ends, t=T0 + 60.0, cfg=cfg).holding is False


def test_inside_the_band_nothing_changes_either_way() -> None:
    """From not holding it stays not holding, from holding it stays holding, at every step; the
    start of the hold does not move."""
    inside = [19.2, 19.8, 20.0, 19.5, 19.3, 20.0]
    for first, wanted in ((CutoffState(), False), (holding(), True)):
        state = first
        for k, value in enumerate(inside):
            state = step(state, value, t=T0 + 60.0 * (k + 1))
            assert state.holding is wanted
        if wanted:
            assert state.since == first.since


def test_a_hold_that_comes_back_inside_the_band_is_not_a_new_start() -> None:
    state = holding(25.0)
    started = state.since
    for k, value in enumerate([22.0, 19.5, 20.0, 19.2, 25.0]):
        state = step(state, value, t=T0 + 60.0 * (k + 1))
        assert state.holding is True
        assert state.since == started


def test_since_is_when_the_hold_began_and_moves_on_a_new_hold() -> None:
    state = step(CutoffState(), 21.0, t=T0 + 100.0)
    assert state.since == T0 + 100.0
    state = step(state, 25.0, t=T0 + 200.0)
    assert state.since == T0 + 100.0
    state = step(state, 18.0, t=T0 + 300.0)
    assert state.holding is False
    state = step(state, 21.0, t=T0 + 400.0)
    assert state.since == T0 + 400.0


@pytest.mark.parametrize(
    ("threshold", "band", "returns"),
    [(10.0, 1.0, 9.0), (30.0, 3.0, 27.0), (10.0, 0.5, 9.5), (30.0, 0.5, 29.5), (20.0, 3.0, 17.0)],
)
def test_the_bounds_work(threshold: float, band: float, returns: float) -> None:
    """The threshold 10–30 and the band 0.5–3: usable at both ends, the return point where the
    band puts it."""
    cfg = config(threshold, band)
    above = step(CutoffState(), threshold + 0.1, t=T0, cfg=cfg)
    assert above.holding is True
    assert step(CutoffState(), threshold, t=T0, cfg=cfg).holding is False
    assert step(above, returns + 0.1, t=T0 + 60.0, cfg=cfg).holding is True
    ended = step(above, returns, t=T0 + 60.0, cfg=cfg)
    assert ended.holding is False
    assert ended.status == "below"


def test_a_value_off_the_half_degree_step_works() -> None:
    """A value a °F answer gives is off the 0.5 step: only the bounds and the floor count."""
    cfg = config(20.3, 0.7)
    assert step(CutoffState(), 20.35, t=T0, cfg=cfg).holding is True
    held = step(CutoffState(), 25.0, t=T0, cfg=cfg)
    assert step(held, 19.7, t=T0 + 60.0, cfg=cfg).holding is True
    assert step(held, 19.5, t=T0 + 60.0, cfg=cfg).holding is False


# --- the sources it compares -------------------------------------------------------------------


@pytest.mark.parametrize("source", [SENSOR, WEATHER, HELD], ids=lambda s: s.value)
def test_a_live_source_and_the_hour_are_compared_from_not_holding(source: OutdoorSource) -> None:
    """``held`` is the curve's last value for its hour, from not holding too (a restart inside
    the hour): holding at 25."""
    state = step(CutoffState(), 25.0, source, t=T0)
    assert state.holding is True
    assert state.status == "holding"


@pytest.mark.parametrize("source", [SENSOR, WEATHER, HELD], ids=lambda s: s.value)
def test_a_value_in_the_band_keeps_the_state_whatever_the_source(source: OutdoorSource) -> None:
    held = holding()
    assert step(held, 19.5, source, t=T0 + 60.0).holding is True
    assert step(CutoffState(), 19.5, source, t=T0 + 60.0).holding is False


def test_the_state_shows_the_value_and_its_source() -> None:
    """R2: the status carries the value read and its source (beside ``since``)."""
    state = step(holding(), 19.5, HELD, t=T0 + 60.0)
    assert state.holding is True
    assert state.value == 19.5
    assert state.source == HELD


def test_a_dropout_inside_the_hour_changes_nothing() -> None:
    """Holding at 25 on the sensor, then ``held`` at 25 for several steps: holding throughout,
    ``since`` unchanged, no end and no new start."""
    state = holding(25.0)
    for k in range(1, 7):
        state = step(state, 25.0, HELD, t=T0 + 10 * MIN * k)
        assert state.holding is True
        assert state.since == T0


def test_the_effective_value_is_the_lower_of_the_reading_and_its_mean() -> None:
    """The curve's own function: a current reading of 25 against a mean of 18 gives 18 — no hold.
    The cut-off compares the effective value, not the reading."""
    previous = OutdoorState(average=18.0, effective=18.0, source=SENSOR, updated_at=T0)
    outdoor = update_outdoor(previous, 25.0, None, T0)
    assert outdoor.effective == 18.0
    state = follow_cutoff(CutoffState(), CFG, outdoor, False, T0, T0)
    assert state.holding is False
    warm = update_outdoor(
        OutdoorState(average=25.0, effective=25.0, source=SENSOR, updated_at=T0), 25.0, None, T0
    )
    assert follow_cutoff(CutoffState(), CFG, warm, False, T0, T0).holding is True


# --- the weather entity standing in for a sensor without a reading (R2 rule 3, W33-D16) --------


def test_the_sensor_lost_for_one_step_several_times_an_hour_changes_nothing() -> None:
    """The critique's case: holding on the sensor at 21 °C, the weather entity at 18.5 °C, the
    sensor lost for one step again and again — holding throughout, no end and no new start; the
    weather's value is shown, not compared."""
    state = holding(25.0)
    started = state.since
    steps = []
    t = T0
    for _ in range(6):
        t += 5 * MIN
        steps.append(Move(t, 21.0, SENSOR))
        t += 5 * MIN
        steps.append(Move(t, 18.5, WEATHER))
    for found in walk(steps, state=state):
        assert found.holding is True
        assert found.since == started


def test_the_weather_value_is_shown_while_it_is_not_compared() -> None:
    state = step(holding(25.0), 18.5, WEATHER, t=T0 + 5 * MIN)
    assert state.holding is True
    assert state.value == 18.5
    assert state.source == WEATHER


def test_the_sensor_lost_for_59_minutes_the_weather_entity_does_not_end_the_hold() -> None:
    state = holding(25.0)
    moves = [Move(T0 + 5 * MIN * k, 18.5, WEATHER) for k in range(1, 12)]
    moves.append(Move(T0 + 59 * MIN, 18.5, WEATHER))
    assert all(s.holding for s in walk(moves, state=state))


def test_the_sensor_lost_for_61_minutes_the_weather_entity_decides() -> None:
    """After the hour the weather entity's value is compared by the band: 18.5 ≤ 19 ends."""
    state = holding(25.0)
    moves = [Move(T0 + 5 * MIN * k, 18.5, WEATHER) for k in range(1, 12)]
    walked = walk(moves, state=state)
    assert walked[-1].holding is True
    ended = step(walked[-1], 18.5, WEATHER, t=T0 + 61 * MIN)
    assert ended.holding is False
    assert ended.status == "below"


def test_after_the_hour_a_weather_value_in_the_band_still_holds() -> None:
    state = holding(25.0)
    state = step(state, 19.5, WEATHER, t=T0 + 61 * MIN)
    assert state.holding is True


def test_the_hour_is_the_curves_own_hold() -> None:
    """Not a copy of the number: the cut-off keeps to ``DEFAULT_HOLD_S`` of ``core.curve``."""
    state = holding(25.0)
    assert step(state, 18.5, WEATHER, t=T0 + DEFAULT_HOLD_S - 60.0).holding is True
    assert step(state, 18.5, WEATHER, t=T0 + DEFAULT_HOLD_S + 60.0).holding is False


def test_not_holding_the_weather_entity_does_not_start_a_hold_for_the_hour() -> None:
    """Not holding on the sensor at 18 °C, the weather entity at 25 °C for 59 minutes: not
    holding; after the hour: holds."""
    state = step(CutoffState(), 18.0, SENSOR, t=T0)
    assert state.holding is False
    moves = [Move(T0 + 5 * MIN * k, 25.0, WEATHER) for k in range(1, 12)]
    moves.append(Move(T0 + 59 * MIN, 25.0, WEATHER))
    assert not any(s.holding for s in walk(moves, state=state))
    assert step(state, 25.0, WEATHER, t=T0 + 61 * MIN).holding is True


def test_each_step_on_the_sensor_starts_the_hour_again() -> None:
    """A sensor that drops out and comes back changes the state at most once an hour: after a
    step on the sensor, 59 minutes of the weather entity still change nothing — even where the
    first loss was 50 minutes long."""
    state = holding(25.0)
    state = step(state, 21.0, SENSOR, t=T0 + 50 * MIN)
    state = step(state, 18.5, WEATHER, t=T0 + 50 * MIN + 59 * MIN)
    assert state.holding is True
    state = step(state, 18.5, WEATHER, t=T0 + 50 * MIN + 61 * MIN)
    assert state.holding is False


def test_a_sensor_the_check_rejected_gives_way_to_the_weather_entity_at_once() -> None:
    """Stuck, or deviating warm: ``sensor_rejected`` — holding on the sensor at 21 °C, the
    weather entity at 18.5 °C: ends at that step, as the curve takes the weather entity."""
    state = step(holding(25.0), 21.0, SENSOR, t=T0 + 5 * MIN)
    assert state.holding is True
    ended = step(state, 18.5, WEATHER, t=T0 + 6 * MIN, rejected=True)
    assert ended.holding is False


def test_a_rejected_sensor_with_a_warm_weather_entity_starts_a_hold_at_once() -> None:
    state = step(CutoffState(), 18.0, SENSOR, t=T0)
    started = step(state, 25.0, WEATHER, t=T0 + 5 * MIN, rejected=True)
    assert started.holding is True


def test_a_rejected_sensor_with_no_weather_entity_is_the_hour_on_held() -> None:
    """The curve takes ``held`` (no weather reading): the rejection changes nothing there — the
    hold goes on by the band, and is released once the hour ends (``average_24h``)."""
    state = holding(25.0)
    state = step(state, 25.0, HELD, t=T0 + 30 * MIN, rejected=True)
    assert state.holding is True
    released = step(state, 25.0, AVERAGE, t=T0 + 61 * MIN, rejected=True)
    assert released.holding is False
    assert released.status == "no_live_reading"


def test_with_no_outdoor_sensor_ever_seen_the_weather_entity_is_compared_every_step() -> None:
    state = CutoffState()
    for k, (value, wanted) in enumerate([(25.0, True), (18.5, False), (21.0, True), (18.0, False)]):
        state = step(state, value, WEATHER, t=T0 + 5 * MIN * k)
        assert state.holding is wanted


def test_a_restart_with_the_weather_source_compares_it_at_once() -> None:
    """R2 rule 8: no memory of the sensor after a restart, so the weather entity decides."""
    assert step(CutoffState(), 25.0, WEATHER, t=T0).holding is True
    assert step(CutoffState(), 18.5, WEATHER, t=T0).holding is False


# --- a frozen reading (R2 rule 4, W33-D17) -----------------------------------------------------


@pytest.mark.parametrize("source", [SENSOR, WEATHER], ids=lambda s: s.value)
def test_a_value_repeated_unchanged_keeps_it_live_for_ten_hours(source: OutdoorSource) -> None:
    """The report time moving on with the same value (a re-report) is a report."""
    state = step(CutoffState(), 25.0, source, t=T0)
    for k in range(1, 21):
        state = step(state, 25.0, source, t=T0 + 30 * MIN * k)
        assert state.holding is True


@pytest.mark.parametrize("source", [SENSOR, WEATHER], ids=lambda s: s.value)
def test_a_source_silent_for_5h59_still_holds_and_for_6h01_is_let_go(
    source: OutdoorSource,
) -> None:
    state = step(CutoffState(), 25.0, source, t=T0)
    for k in range(1, 12):  # silent: the same last report every half hour
        state = step(state, 25.0, source, t=T0 + 30 * MIN * k, reported=T0)
        assert state.holding is True
    kept = step(state, 25.0, source, t=T0 + 5 * HOUR + 59 * MIN, reported=T0)
    assert kept.holding is True
    gone = step(kept, 25.0, source, t=T0 + 6 * HOUR + 1 * MIN, reported=T0)
    assert gone.holding is False
    assert gone.status == "no_live_reading"
    assert gone.source == source  # the source shown beside the status tells frozen from lost


@pytest.mark.parametrize(
    ("value", "holds"), [(25.0, True), (20.1, True), (20.0, False), (19.5, False), (18.5, False)]
)
def test_a_fresh_report_after_the_release_acts_by_the_band_from_not_holding(
    value: float, holds: bool
) -> None:
    held = holding(25.0)
    gone = step(held, 25.0, t=T0 + 7 * HOUR, reported=T0)
    assert gone.holding is False
    back = step(gone, value, t=T0 + 7 * HOUR + 10 * MIN, reported=T0 + 7 * HOUR + 10 * MIN)
    assert back.holding is holds


def test_a_frozen_source_never_starts_a_hold() -> None:
    """Not holding, a warm value last reported 7 hours ago: no hold, ``no_live_reading``."""
    state = step(CutoffState(), 25.0, t=T0 + 7 * HOUR, reported=T0)
    assert state.holding is False
    assert state.status == "no_live_reading"


def test_no_report_time_known_acts_by_the_band_with_no_release() -> None:
    """``reported_at`` none: the frozen rule does not act (a caller that does not give it
    changes nothing)."""
    state = holding(25.0)
    for k in range(1, 30):
        state = step(state, 25.0, t=T0 + HOUR * k, reported=None)
        assert state.holding is True
    assert step(state, 18.0, t=T0 + 40 * HOUR, reported=None).holding is False


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf], ids=["nan", "inf", "minus_inf"])
def test_a_report_time_that_is_no_finite_number_counts_as_none(bad: float) -> None:
    """Negative: no crash, no release, no hold lost."""
    state = holding(25.0)
    state = step(state, 25.0, t=T0 + 10 * HOUR, reported=bad)
    assert state.holding is True
    assert step(CutoffState(), 25.0, t=T0, reported=bad).holding is True


def test_a_report_later_than_now_counts_from_now() -> None:
    """The clock set back: the age is 0 and the cut-off acts; it is released only once 6 hours
    have gone from that moment — never earlier."""
    future = T0 + 100.0
    state = step(CutoffState(), 25.0, t=T0, reported=future)
    assert state.holding is True
    state = step(state, 25.0, t=T0 + 5 * HOUR + 59 * MIN, reported=future)
    assert state.holding is True
    gone = step(state, 25.0, t=T0 + 6 * HOUR + 200.0, reported=future)
    assert gone.holding is False
    assert gone.status == "no_live_reading"


def test_the_clock_set_back_leaves_no_since_in_the_future() -> None:
    held = holding(25.0, t=T0 + 1000.0)
    back = step(held, 25.0, t=T0 + 500.0)
    assert back.holding is True
    assert back.since is not None
    assert back.since <= T0 + 500.0
    ended = step(back, 18.0, t=T0 + 400.0)
    assert ended.holding is False


# --- no live reading: the day's mean, the cold-day value, no value (rules 6, 7) ----------------


@pytest.mark.parametrize("value", [25.0, 30.0, 60.0, 21.0], ids=str)
def test_after_the_hour_the_days_mean_is_never_compared(value: float) -> None:
    """Holding at 25, then ``average_24h`` whatever its value: not holding at that step,
    ``no_live_reading`` — from not holding too."""
    released = step(holding(25.0), value, AVERAGE, t=T0 + 61 * MIN)
    assert released.holding is False
    assert released.status == "no_live_reading"
    never = step(CutoffState(), value, AVERAGE, t=T0)
    assert never.holding is False
    assert never.status == "no_live_reading"


@pytest.mark.parametrize("source", [AVERAGE, COLD_DAY], ids=lambda s: s.value)
def test_released_stays_released_while_the_readings_stay_lost(source: OutdoorSource) -> None:
    state = step(holding(25.0), 25.0, source, t=T0 + 61 * MIN)
    for k in range(2, 10):
        state = step(state, 30.0, source, t=T0 + 61 * MIN + 10 * MIN * k)
        assert state.holding is False
        assert state.status == "no_live_reading"


@pytest.mark.parametrize("source", list(OutdoorSource), ids=lambda s: s.value)
@pytest.mark.parametrize("start", ["not_holding", "holding"])
def test_no_effective_value_lets_go_whatever_the_source(source: OutdoorSource, start: str) -> None:
    """None picked, none yet, a restored state with none: not holding, ``no_live_reading``."""
    previous = holding(25.0) if start == "holding" else CutoffState()
    state = step(previous, None, source, t=T0 + 60.0)
    assert state.holding is False
    assert state.status == "no_live_reading"


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf], ids=["nan", "inf", "minus_inf"])
@pytest.mark.parametrize("source", [SENSOR, WEATHER, HELD], ids=lambda s: s.value)
@pytest.mark.parametrize("start", ["not_holding", "holding"])
def test_a_value_that_is_no_finite_number_lets_go_without_a_crash(
    bad: float, source: OutdoorSource, start: str
) -> None:
    previous = holding(25.0) if start == "holding" else CutoffState()
    state = step(previous, bad, source, t=T0 + 60.0)
    assert state.holding is False
    assert state.status == "no_live_reading"


def test_a_live_reading_back_after_the_release_acts_at_once_with_no_delay() -> None:
    """Released (``average_24h``), then the sensor at 25: holds at that step; 20.1 holds; 20.0
    does not (strictly above); 19.5 (in the band) does not; then 20.1 holds again."""
    released = step(holding(25.0), 25.0, AVERAGE, t=T0 + 61 * MIN)
    assert released.holding is False
    assert step(released, 25.0, SENSOR, t=T0 + 62 * MIN).holding is True
    assert step(released, 20.1, SENSOR, t=T0 + 62 * MIN).holding is True
    assert step(released, 20.0, SENSOR, t=T0 + 62 * MIN).holding is False
    inside = step(released, 19.5, SENSOR, t=T0 + 62 * MIN)
    assert inside.holding is False
    assert step(inside, 20.1, SENSOR, t=T0 + 63 * MIN).holding is True


def test_one_start_and_one_stop_per_loss_of_more_than_an_hour() -> None:
    """W33-D15: a loss longer than the hour releases once; the reading back above the threshold
    holds again at once; a dropout shorter than the hour starts nothing."""
    state = holding(25.0)
    changes = 0
    moves = [Move(T0 + 10 * MIN * k, 25.0, HELD) for k in range(1, 6)]  # 50 minutes held
    moves += [Move(T0 + 10 * MIN * k, 25.0, AVERAGE) for k in range(7, 13)]  # lost past the hour
    moves += [Move(T0 + 10 * MIN * k, 25.0, SENSOR) for k in range(13, 16)]  # back
    previous = state.holding
    for found in walk(moves, state=state):
        if found.holding is not previous:
            changes += 1
        previous = found.holding
    assert changes == 2  # one release, one hold


# --- an unusable option ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("threshold", "band"),
    [
        (None, 1.0),
        (20.0, None),
        (None, None),
        (math.nan, 1.0),
        (20.0, math.nan),
        (math.inf, 1.0),
        (20.0, math.inf),
        (-math.inf, 1.0),
        (9.9, 1.0),  # below the range
        (30.1, 1.0),  # above the range
        (5.0, 1.0),
        (35.0, 1.0),
        (-20.0, 1.0),
        (20.0, 0.4),  # the band below its range
        (20.0, 0.0),
        (20.0, -1.0),
        (20.0, 3.5),  # above it
        (20.0, 10.0),
        (10.0, 1.5),  # threshold − band = 8.5, below the 9 °C floor
        (10.0, 2.0),
        (10.0, 3.0),
        (10.5, 2.0),  # 8.5
        (10.0, 1.02),  # 8.98: past the floor and its tolerance
    ],
)
def test_an_unusable_option_is_invalid_and_never_holds(
    threshold: float | None, band: float | None
) -> None:
    cfg = config(threshold, band)
    for value, source in ((30.0, SENSOR), (30.0, WEATHER), (30.0, HELD), (60.0, SENSOR)):
        state = step(CutoffState(), value, source, t=T0, cfg=cfg)
        assert state.holding is False
        assert state.status == "invalid"
    # A hold running when the option turns unusable ends too.
    assert step(holding(25.0), 30.0, t=T0 + 60.0, cfg=cfg).holding is False


@pytest.mark.parametrize(
    ("threshold", "band"),
    [(10.0, 1.0), (10.0, 1.004), (10.5, 1.5), (11.0, 2.0), (12.0, 3.0), (30.0, 3.0), (10.0, 0.5)],
)
def test_the_floor_is_nine_degrees_with_a_tolerance_for_rounded_values(
    threshold: float, band: float
) -> None:
    """The return point may not fall below 9 °C; two stored values rounded to two decimals leave
    a hair of tolerance (R1: 0.01 K)."""
    state = step(CutoffState(), threshold + 1.0, t=T0, cfg=config(threshold, band))
    assert state.status != "invalid"
    assert state.holding is True


def test_an_unusable_option_wins_over_every_other_rule() -> None:
    """``invalid`` even where there is nothing to read: no value, a lost source, a frozen one."""
    bad = config(5.0, 1.0)
    assert step(CutoffState(), None, COLD_DAY, t=T0, cfg=bad).status == "invalid"
    assert step(CutoffState(), 25.0, AVERAGE, t=T0, cfg=bad).status == "invalid"
    assert step(CutoffState(), 25.0, t=T0 + 9 * HOUR, cfg=bad, reported=T0).status == "invalid"
