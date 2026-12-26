"""W32 step 2: what the scenario runner and the plant's boiler and rooms gain — the boiler's
lowest water, the restart wait by the setpoint, pulses left out and the regulated valve, each
room's own cycle, setbacks and sun, the motor-driven mixer in runs of days with both drives, the
circuits' series, the view's mixed water, and everything wrong refused.

Written from the step's spec. Every new feature is off by default, and with all of them off a run
equals the one without them; the first tests below say so."""

from __future__ import annotations

import dataclasses
import functools
import itertools
import math
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager

import pytest
from custom_components.boiler_sim.circuits import FixedValveSetup, PumpedSetup
from custom_components.boiler_sim.mixing import MixingDrive, MixingSetup
from custom_components.boiler_sim.plant import Plant, PlantOutput, Request, WithoutOverride
from custom_components.boiler_sim.profiles import (
    BOILERS,
    HOUSES,
    VAILLANT_LOCKOUT,
    BoilerProfile,
    radiator_zones,
    shared_loop_zones,
)
from custom_components.boiler_sim.tpi import TpiConfig, TpiZone, on_percent

from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from sim.simulator import (
    DAY,
    HOUR,
    WATER_KWH_PER_L_K,
    DhwSchedule,
    Scenario,
    SimCommand,
    SimResult,
    SimView,
    SimZoneView,
    boiler_setpoint,
    daily_cycle,
    setback,
    simulate,
    sunny,
)

LIVING, BEDROOM, BATH = "zone_living", "zone_bedroom", "zone_bath"
STEP = 20.0  # the runner's default step
DT = 10.0  # the plant tests' step

type Views = list[tuple[float, SimView]]
type Command = Callable[[float], SimCommand | None]


def refused() -> AbstractContextManager[pytest.ExceptionInfo[ValueError]]:
    """Something wrong is refused; the spec fixes no wording."""
    return pytest.raises(ValueError)  # noqa: PT011


def constant(mean: float) -> Callable[[float], float]:
    return daily_cycle([mean], amplitude=0.0)


def scenario(
    outdoor: float = 5.0,
    days: float = 1.0,
    *,
    boiler: str | BoilerProfile = "condensing_large",
    zones: Sequence[object] | None = None,
    **changes: object,
) -> Scenario:
    return Scenario(
        boiler=BOILERS[boiler] if isinstance(boiler, str) else boiler,
        house=HOUSES["average"],
        zones=radiator_zones() if zones is None else tuple(zones),  # type: ignore[arg-type]
        outdoor=constant(outdoor),
        days=days,
        **changes,  # type: ignore[arg-type]
    )


def recorder(
    views: Views, command: Command | None = None
) -> Callable[[float, SimView], SimCommand | None]:
    """A controller that notes what it sees and gives ``command(t)`` (nothing by default)."""

    def controller(t: float, view: SimView) -> SimCommand | None:
        views.append((t, view))
        return None if command is None else command(t)

    return controller


def grid(series: Series, start: float, end: float, step: float = STEP) -> list:
    return [series.value_at(start + i * step) for i in range(int((end - start) // step))]


def starts(flame: Sequence[bool | None]) -> int:
    return sum(1 for a, b in itertools.pairwise(flame) if b and not a)


def fingerprint(result: SimResult) -> tuple:
    """Everything a run's physics gives, to the last digit."""
    zones = tuple(
        (zone_id, tuple((s.t, s.value) for s in z.temperature))
        for zone_id, z in result.history.zones.items()
    )
    signals = tuple(
        tuple((s.t, s.value) for s in result.history.signals[signal])
        for signal in (Signal.FLAME, Signal.FLOW, Signal.RETURN, Signal.CH_SETPOINT)
    )
    return (
        result.burner_kwh,
        result.ch_kwh,
        result.emitted_kwh,
        result.room_kwh,
        result.water_end,
        tuple(result.daily_ch_kwh),
        signals,
        zones,
    )


def zone_view(view: SimView, zone_id: str) -> SimZoneView:
    return next(z for z in view.zones if z.zone_id == zone_id)


# --- nothing new set: today's results -----------------------------------------------------------


def test_with_nothing_new_set_a_run_equals_the_defaults() -> None:
    """Explicit empty values everywhere, a boiler and a TPI with the new fields at their defaults:
    the very run the scenario without them gives, to the last digit — through a day with TPI
    valves, a short-cycling boiler and two hot water runs."""
    plain = simulate(scenario(10.0, boiler="short_cycling", tpi=TpiConfig(), dhw=DhwSchedule()))
    explicit_boiler = dataclasses.replace(
        BOILERS["short_cycling"], lowest_water=None, lockout_table=()
    )
    explicit = simulate(
        scenario(
            10.0,
            boiler=explicit_boiler,
            tpi=TpiConfig(min_on_s=0.0, regulated=False),
            dhw=DhwSchedule(),
            mixing=None,
            circuits=(),
            targets={},
            sun={},
            zone_tpi={},
        )
    )
    assert fingerprint(explicit) == fingerprint(plain)
    for result in (plain, explicit):
        assert result.circuits == {}
        assert result.circuits_start_kwh == 0.0
        assert result.circuits_end_kwh == 0.0


def test_a_run_with_nothing_new_set_gives_the_results_of_before() -> None:
    """Pinned from a run on ``qas`` before W32: its results, value for value."""
    result = simulate(
        Scenario(
            BOILERS["condensing_small"],
            HOUSES["average"],
            shared_loop_zones(),
            daily_cycle([4.0]),
            dhw=DhwSchedule(),
            tpi=TpiConfig(),
        )
    )
    assert result.burner_kwh == pytest.approx(87.7910937572624, rel=1e-9)
    assert result.room_kwh == pytest.approx(80.71666511731907, rel=1e-9)
    assert result.water_end == pytest.approx(42.19402517802224, rel=1e-9)
    assert result.emitters_end_kwh == pytest.approx(4.732887713073513, rel=1e-9)
    assert result.ch_switchings == 142


def test_the_new_view_and_command_fields_default_to_nothing() -> None:
    view = SimView(False, 30.0, 25.0, False, 5.0, 35.0, ())
    assert dict(view.mixed) == {}
    command = SimCommand()
    assert command.mixing_target is None
    assert command.mixing_position is None
    views: Views = []
    result = simulate(scenario(5.0, 0.05, controller=recorder(views)))
    assert views
    assert all(dict(v.mixed) == {} for _t, v in views)
    assert result.circuits == {}


def test_no_boiler_profile_holds_a_lowest_water_or_a_lockout_table_by_default() -> None:
    for profile in BOILERS.values():
        assert profile.lowest_water is None
        assert profile.lockout_table == ()


def test_the_makers_table_is_the_published_one() -> None:
    """Vaillant ecoTEC plus VU ..6/6-5: 990, 780, 570, 360, 150 and 60 s at 30 to 75 °C."""
    assert VAILLANT_LOCKOUT == (
        (30.0, 990.0),
        (40.0, 780.0),
        (50.0, 570.0),
        (60.0, 360.0),
        (70.0, 150.0),
        (75.0, 60.0),
    )


# --- the helpers: setbacks and sun ---------------------------------------------------------------


@pytest.mark.parametrize("days_later", [0, 1, 4])
def test_a_setback_gives_its_day_and_night_values_every_day(days_later: int) -> None:
    f = setback(21.0, 17.0, 6.0, 22.0)
    for hour, expected in [
        (0.0, 17.0),
        (3.0, 17.0),
        (5.98, 17.0),
        (6.02, 21.0),
        (12.0, 21.0),
        (21.98, 21.0),
        (22.02, 17.0),
        (23.9, 17.0),
    ]:
        assert f(hour * HOUR + days_later * DAY) == expected


@pytest.mark.parametrize("days_later", [0, 1, 4])
def test_a_setback_across_midnight_gives_its_day_value_through_the_night(days_later: int) -> None:
    """A "day" from 22:00 to 06:00 (a night worker's): the day value either side of midnight."""
    f = setback(21.0, 17.0, 22.0, 6.0)
    for hour, expected in [
        (0.0, 21.0),
        (3.0, 21.0),
        (5.98, 21.0),
        (6.02, 17.0),
        (12.0, 17.0),
        (21.98, 17.0),
        (22.02, 21.0),
        (23.9, 21.0),
    ]:
        assert f(hour * HOUR + days_later * DAY) == expected


def test_the_sun_is_half_a_sine_between_its_hours_and_nothing_outside() -> None:
    f = sunny(3.0)  # from 10:00 to 16:00
    assert f(13 * HOUR) == pytest.approx(3.0)
    assert f(11.5 * HOUR) == pytest.approx(3.0 * math.sin(math.pi / 4))
    assert f(11 * HOUR) == pytest.approx(f(15 * HOUR))
    for hour in (0.0, 5.0, 9.0, 9.99, 16.01, 17.0, 23.9):
        assert f(hour * HOUR) == 0.0
    assert f(10 * HOUR) == pytest.approx(0.0, abs=1e-9)
    assert f(16 * HOUR) == pytest.approx(0.0, abs=1e-9)
    assert all(f(t) >= 0.0 for t in range(0, int(DAY), 60))
    assert f(13 * HOUR + 3 * DAY) == pytest.approx(3.0)  # every day
    # The energy of the day: the peak times 6 h times 2/π.
    energy = sum(f(t) for t in range(0, int(DAY), 60)) * 60.0 / HOUR
    assert energy == pytest.approx(3.0 * 6.0 * 2.0 / math.pi, rel=0.01)


def test_the_sun_takes_its_own_hours() -> None:
    f = sunny(2.0, from_h=8.0, to_h=12.0)
    assert f(10 * HOUR) == pytest.approx(2.0)
    assert f(7 * HOUR) == 0.0
    assert f(13 * HOUR) == 0.0


# --- the boiler's lowest water -------------------------------------------------------------------


def lowest_boiler(lowest: float | None = 45.0, **changes: object) -> BoilerProfile:
    return dataclasses.replace(BOILERS["condensing_small"], lowest_water=lowest, **changes)  # type: ignore[arg-type]


def lowest_plant(boiler: BoilerProfile, water: float = 40.0) -> Plant:
    p = Plant(boiler, HOUSES["average"], radiator_zones(), water)
    p.settle(10.0)
    return p


@pytest.mark.parametrize(
    ("asked", "works_to"),
    [
        (20.0, 45.0),
        (30.0, 45.0),
        (44.9, 45.0),
        (45.0, 45.0),
        (45.1, 45.1),
        (60.0, 60.0),
        (90.0, 90.0),
    ],
)
def test_the_boiler_never_works_below_its_lowest_water_and_its_highest_is_not_its_business(
    asked: float, works_to: float
) -> None:
    """Whoever asks — an override, a request or its own curve — the setpoint it works to, as it
    reports it, is at least the lowest water; above it the asked value stands."""
    p = lowest_plant(lowest_boiler())
    p.set_setpoint(0.0, asked, holds=True)
    assert p.step(0.0, DT, 10.0, False, [1.0, 1.0, 1.0]).setpoint == pytest.approx(works_to)
    q = lowest_plant(lowest_boiler())
    out = q.step(0.0, DT, 10.0, False, [1.0, 1.0, 1.0], request=Request(True, asked))
    assert out.setpoint == pytest.approx(works_to)


def test_without_a_lowest_water_the_asked_setpoint_stands() -> None:
    p = lowest_plant(lowest_boiler(None))
    p.set_setpoint(0.0, 30.0, holds=True)
    assert p.step(0.0, DT, 10.0, False, [1.0, 1.0, 1.0]).setpoint == pytest.approx(30.0)


def test_the_own_curve_is_lifted_to_the_lowest_water_but_the_curve_itself_is_unchanged() -> None:
    boiler = lowest_boiler()
    assert boiler_setpoint(boiler, 10.0) == boiler_setpoint(BOILERS["condensing_small"], 10.0)
    assert boiler_setpoint(boiler, 10.0) < 45.0
    p = lowest_plant(boiler)
    assert p.step(0.0, DT, 10.0, False, [1.0, 1.0, 1.0]).setpoint == pytest.approx(45.0)


def test_the_flow_follows_the_lowest_water_not_the_lower_request() -> None:
    """A hold at 30 °C on a boiler that never works under 45 °C: its flow while the flame burns
    sits near 45 °C, where without it the flow stays near 30 °C."""
    means = {}
    for lowest in (None, 45.0):
        p = lowest_plant(lowest_boiler(lowest), water=32.0)
        p.set_setpoint(0.0, 30.0, holds=True)
        flows = [
            o.flow
            for o in (p.step(i * DT, DT, 10.0, False, [1.0, 1.0, 1.0]) for i in range(360))
            if o.flame
        ]
        means[lowest] = sum(flows) / len(flows)
    assert means[None] < 36.0
    assert means[45.0] > 40.0


@functools.cache
def lowest_water_run() -> tuple[SimResult, Views]:
    """A day: the controller asks 35 °C for the first half, 60 °C for the second."""
    views: Views = []

    def command(t: float) -> SimCommand:
        return SimCommand(setpoint=35.0 if t < DAY / 2 else 60.0)

    result = simulate(
        scenario(10.0, boiler=lowest_boiler(45.0), controller=recorder(views, command))
    )
    return result, views


def test_a_run_reports_the_lowest_water_as_the_setpoint_whoever_asked() -> None:
    result, views = lowest_water_run()
    recorded = [s.value for s in result.history.signals[Signal.CH_SETPOINT]]
    assert min(recorded) == pytest.approx(45.0)
    assert max(recorded) == pytest.approx(60.0)  # the larger request is not clipped
    before = [v.confirmed_setpoint for t, v in views if 600.0 <= t < DAY / 2]
    after = [v.confirmed_setpoint for t, v in views if DAY / 2 + 600.0 <= t]
    assert before
    assert after
    assert all(s == pytest.approx(45.0) for s in before)
    assert all(s == pytest.approx(60.0) for s in after)


# --- the restart wait by the setpoint ------------------------------------------------------------

# A boiler holding little water and a large minimum power: it stops itself within a few steps of
# starting and is back below its restart threshold at once, so that what keeps it off is the wait.
SMALL = BoilerProfile(
    12.0,
    24.0,
    5.0,
    hysteresis_on_k=2.0,
    hysteresis_off_k=2.0,
    curve_slope=0.0,
    min_setpoint=20.0,
    max_setpoint=95.0,
)
OPEN = [0.5, 0.5, 0.5]


def lockout_plant(setpoint: float, **profile: object) -> Plant:
    """The boiler on its own curve — flat at ``setpoint`` — starting 20 K under it."""
    boiler = dataclasses.replace(SMALL, curve_offset=setpoint, **profile)  # type: ignore[arg-type]
    p = Plant(boiler, HOUSES["average"], radiator_zones(), setpoint - 20.0)
    p.settle(10.0)
    return p


def off_gaps(outs: Sequence[PlantOutput]) -> list[float]:
    """Seconds from each burner stop to the next start, the first burn aside."""
    gaps, stop = [], None
    for i, (a, b) in enumerate(itertools.pairwise(outs), start=1):
        if a.flame and not b.flame:
            stop = i
        elif b.flame and not a.flame and stop is not None:
            gaps.append((i - stop) * DT)
            stop = None
    return gaps


def table_wait(table: Sequence[tuple[float, float]], setpoint: float) -> float:
    """The wait the table gives: linear between points, flat outside."""
    if setpoint <= table[0][0]:
        return table[0][1]
    if setpoint >= table[-1][0]:
        return table[-1][1]
    for (x0, y0), (x1, y1) in itertools.pairwise(table):
        if x0 <= setpoint <= x1:
            return y0 + (y1 - y0) * (setpoint - x0) / (x1 - x0)
    raise AssertionError(setpoint)


def scripted(
    p: Plant, seconds: float, *, script: dict[int, Callable[[Plant, float], None]] | None = None
) -> list[PlantOutput]:
    """Step ``p`` for ``seconds`` with the valves at ``OPEN``, a script's action done before the
    step of its index."""
    outs = []
    for i in range(int(seconds // DT)):
        if script and i in script:
            script[i](p, i * DT)
        outs.append(p.step(i * DT, DT, 10.0, False, OPEN))
    return outs


@pytest.mark.parametrize("setpoint", [25.0, 30.0, 35.0, 40.0, 52.0, 60.0, 70.0, 72.5, 75.0])
def test_the_wait_after_the_burner_stopped_itself_follows_the_makers_table(
    setpoint: float,
) -> None:
    wait = table_wait(VAILLANT_LOCKOUT, setpoint)
    p = lockout_plant(setpoint, lockout_table=VAILLANT_LOCKOUT)
    gaps = off_gaps(scripted(p, 3 * (wait + 150.0)))
    assert len(gaps) >= 2
    for gap in gaps:
        assert wait <= gap <= wait + 2 * DT


@pytest.mark.parametrize(
    ("setpoint", "wait"), [(25.0, 600.0), (30.0, 600.0), (40.0, 300.0), (70.0, 300.0)]
)
def test_the_table_is_flat_outside_its_points(setpoint: float, wait: float) -> None:
    p = lockout_plant(setpoint, lockout_table=((30.0, 600.0), (40.0, 300.0)))
    gaps = off_gaps(scripted(p, 3 * (wait + 150.0)))
    assert len(gaps) >= 2
    assert all(wait <= g <= wait + 2 * DT for g in gaps)


def test_a_rising_wait_between_points_is_taken_too() -> None:
    p = lockout_plant(35.0, lockout_table=((30.0, 100.0), (40.0, 200.0)))
    gaps = off_gaps(scripted(p, 900.0))
    assert gaps
    assert all(150.0 <= g <= 150.0 + 2 * DT for g in gaps)


@pytest.mark.parametrize("anti_cycle_s", [180.0, 420.0])
def test_without_a_table_the_wait_is_the_anti_cycle_time(anti_cycle_s: float) -> None:
    p = lockout_plant(50.0, anti_cycle_s=anti_cycle_s)
    gaps = off_gaps(scripted(p, 4 * (anti_cycle_s + 150.0)))
    assert len(gaps) >= 2
    assert all(anti_cycle_s <= g <= anti_cycle_s + 2 * DT for g in gaps)


def test_a_zero_wait_is_a_wait_of_nothing() -> None:
    """The burner stays off only while the water cools to its switch-on point, never for a wait."""
    p = lockout_plant(50.0, lockout_table=((30.0, 0.0),))
    outs = scripted(p, 600.0)
    assert off_gaps(outs)
    assert not any(out.lockout for out in outs)


def test_the_wait_after_a_falling_setpoint_is_that_of_the_setpoint_now() -> None:
    """The burner running at 70 °C is stopped by a fall of the setpoint to 40 °C: it waits the
    780 s of 40 °C, not the 150 s of 70 °C."""
    p = lockout_plant(70.0, lockout_table=VAILLANT_LOCKOUT)
    script = {2: lambda plant, t: plant.set_setpoint(t, 40.0, holds=True)}
    outs = scripted(p, 1200.0, script=script)
    assert outs[1].flame
    assert not outs[2].flame  # stopped by the fall
    gaps = off_gaps(outs)
    assert gaps
    assert 780.0 <= gaps[0] <= 780.0 + 2 * DT


def test_heating_called_off_after_a_stop_by_itself_cuts_the_wait_to_the_anti_cycle_time() -> None:
    """Stopped by itself at 40 °C (the table's 780 s), heating is called off for 60 s and on
    again: the burner waits at most the anti-cycle time, 180 s, from its stop; its next stop by
    itself waits by the table again."""
    p = lockout_plant(40.0, lockout_table=VAILLANT_LOCKOUT)
    outs = []
    for i in range(int(1500.0 // DT)):
        openings = [0.0, 0.0, 0.0] if 4 <= i < 10 else OPEN  # off from 40 s to 100 s
        outs.append(p.step(i * DT, DT, 10.0, False, openings))
    assert outs[2].flame
    assert not outs[4].flame  # stopped by itself before it was called off
    gaps = off_gaps(outs)
    assert len(gaps) >= 2
    assert 180.0 <= gaps[0] <= 180.0 + 2 * DT
    assert 780.0 <= gaps[1] <= 780.0 + 2 * DT


def self_stop_then_hot_water(
    demand_off: range | None = None, until: int = 160
) -> list[PlantOutput]:
    """A burner stopped by itself at 40 °C (the table's 780 s, at step 3), then hot water from 60 s
    to 180 s; the heating demand ends during it — the valves shut — for the steps in
    ``demand_off``."""
    p = lockout_plant(40.0, lockout_table=VAILLANT_LOCKOUT)
    outs = []
    for i in range(until):
        closed = demand_off is not None and i in demand_off
        outs.append(p.step(i * DT, DT, 10.0, 6 <= i < 18, [0.0, 0.0, 0.0] if closed else OPEN))
    assert outs[2].flame
    assert not outs[4].flame  # stopped by itself, before the hot water
    assert outs[10].dhw
    assert not outs[18].dhw
    return outs


def test_hot_water_in_the_wait_after_a_stop_by_itself_leaves_the_anti_cycle_time_at_most() -> None:
    """The wait the table gives (780 s) does not outlast the hot water run: heating resumes within
    the anti-cycle time (180 s) of the burner's stop for it."""
    outs = self_stop_then_hot_water()
    restart = next(i for i, out in enumerate(outs) if i >= 18 and out.flame)
    last_hot_water = 17
    assert 0 < (restart - last_hot_water) * DT <= 180.0 + 2 * DT


def test_heating_demand_that_ends_during_hot_water_restarts_at_once_when_it_comes_back() -> None:
    """The demand ends with the hot water (step 10 on) and returns at 400 s: the anti-cycle time
    counted from the stop is long over, so the burner starts as the demand returns — it does
    not wait the table's time again — and not before it."""
    outs = self_stop_then_hot_water(demand_off=range(10, 40), until=160)
    first = next(i for i, out in enumerate(outs) if i >= 18 and out.flame)
    assert 40 <= first <= 40 + 2


def test_a_rising_setpoint_during_the_wait_shortens_it() -> None:
    """Stopped at 30 °C (990 s), the setpoint is raised to 75 °C (60 s) 20 s later: it restarts
    60 s after the stop."""
    p = lockout_plant(30.0, lockout_table=VAILLANT_LOCKOUT)
    script = {5: lambda plant, t: plant.set_setpoint(t, 75.0, holds=True)}
    gaps = off_gaps(scripted(p, 600.0, script=script))
    assert gaps
    assert 60.0 <= gaps[0] <= 60.0 + 2 * DT


def test_the_wait_follows_the_lowest_water_where_it_lifts_the_setpoint() -> None:
    """Asked 30 °C, a boiler that never works under 45 °C waits the 675 s of 45 °C."""
    p = lockout_plant(30.0, lockout_table=VAILLANT_LOCKOUT, lowest_water=45.0)
    p.set_setpoint(0.0, 30.0, holds=True)
    gaps = off_gaps(scripted(p, 3 * (675.0 + 150.0)))
    assert len(gaps) >= 2
    assert all(675.0 <= g <= 675.0 + 2 * DT for g in gaps)


@pytest.mark.parametrize(
    ("setpoint", "table", "wait"),
    [
        (30.0, VAILLANT_LOCKOUT, 180.0),  # the table's 990 s is cut to the anti-cycle time
        (40.0, VAILLANT_LOCKOUT, 180.0),
        (70.0, VAILLANT_LOCKOUT, 150.0),  # a table below it stays
        (75.0, VAILLANT_LOCKOUT, 60.0),
        (40.0, (), 180.0),
    ],
)
def test_after_hot_water_the_wait_is_the_anti_cycle_time_at_most(
    setpoint: float, table: tuple, wait: float
) -> None:
    """The burner's last stop is the end of the hot water run: heating resumes after
    ``min(anti_cycle_s, table)``, counted from the last step of the run."""
    p = lockout_plant(setpoint, lockout_table=table)
    outs = [p.step(i * DT, DT, 10.0, True, OPEN) for i in range(12)]  # 120 s of hot water
    last_dhw = 11 * DT
    restart = None
    for i in range(12, 12 + int((wait + 300.0) // DT)):
        out = p.step(i * DT, DT, 10.0, False, OPEN)
        if out.flame:
            restart = i * DT
            break
    assert outs[-1].dhw
    assert restart is not None
    assert wait <= restart - last_dhw <= wait + 2 * DT


@pytest.mark.parametrize("setpoint", [40.0, 70.0])
@pytest.mark.parametrize("how", ["valves", "heating switch", "gateway CH off"])
def test_after_the_heating_demand_ended_the_wait_is_the_anti_cycle_time_at_most(
    how: str, setpoint: float
) -> None:
    """Heat called off — the valves shut, the heating switch off, the gateway's CH off — stops
    the burner; calling it back waits ``min(anti_cycle_s, table)`` where a burner stopping by
    itself would wait the table's time."""
    p = lockout_plant(setpoint, lockout_table=VAILLANT_LOCKOUT)
    wait = min(180.0, table_wait(VAILLANT_LOCKOUT, setpoint))
    outs = []
    for i in range(int((wait + 400.0) // DT)):
        t = i * DT
        openings = OPEN
        if how == "valves":
            openings = [0.0, 0.0, 0.0] if i == 2 else OPEN
        elif how == "heating switch":
            if i == 2:
                p.set_heating(t, False, holds=True)
            elif i == 3:
                p.set_heating(t, True, holds=True)
        elif i == 2:
            p.gateway_ch_off = True
        elif i == 3:
            p.gateway_ch_off = False
        outs.append(p.step(t, DT, 10.0, False, openings))
    assert outs[1].flame
    assert not outs[2].flame
    gaps = off_gaps(outs)
    assert gaps
    assert wait <= gaps[0] <= wait + 2 * DT


BAD_TABLES = {
    "NaN wait": ((30.0, math.nan),),
    "NaN setpoint": ((math.nan, 100.0),),
    "infinite wait": ((30.0, math.inf),),
    "infinite setpoint": ((math.inf, 100.0),),
    "negative infinite setpoint": ((-math.inf, 100.0), (40.0, 100.0)),
    "negative wait": ((30.0, -1.0),),
    "negative wait later": ((30.0, 100.0), (40.0, -0.5)),
    "falling setpoints": ((40.0, 100.0), (30.0, 200.0)),
    "equal setpoints": ((30.0, 100.0), (30.0, 200.0)),
    "a point out of order in the middle": ((30.0, 100.0), (40.0, 200.0), (35.0, 150.0)),
    "NaN in the middle": ((30.0, 100.0), (math.nan, 150.0), (50.0, 200.0)),
}


@pytest.mark.parametrize("table", BAD_TABLES.values(), ids=BAD_TABLES)
def test_a_table_that_is_not_rising_or_not_finite_is_refused(table: tuple) -> None:
    with refused():
        boiler = dataclasses.replace(BOILERS["condensing_small"], lockout_table=table)
        Plant(boiler, HOUSES["average"], radiator_zones(), 40.0)


def test_the_makers_table_cuts_the_starts_of_a_short_cycling_boiler() -> None:
    """A day in mild weather: with the table's 885 s at 35 °C instead of 180 s the oversized
    boiler starts a fraction as often."""
    counts = {}
    for name, table in (("default", ()), ("table", VAILLANT_LOCKOUT)):
        boiler = dataclasses.replace(BOILERS["short_cycling"], lockout_table=table)
        result = simulate(scenario(10.0, boiler=boiler))
        counts[name] = starts([s.value for s in result.history.signals[Signal.FLAME]])
    assert counts["table"] >= 1
    assert counts["table"] < 0.6 * counts["default"]


# --- the room's valve: pulses left out, the regulated valve --------------------------------------


def tpi_zone(**config: float | bool) -> TpiZone:
    """A room whose on-percent is exactly its deficit: cycle 300 s, ``coef_int`` 1, no outdoor
    term."""
    return TpiZone(TpiConfig(cycle_s=300.0, coef_int=1.0, coef_ext=0.0, **config))  # type: ignore[arg-type]


def one_cycle(zone: TpiZone, target: float, room: float, start: float = 0.0) -> tuple[float, float]:
    """The seconds the valve is open in the cycle that begins at ``start`` (sampled every 5 s) and
    the share the zone publishes for it."""
    openings = [zone.advance(start + i * 5.0, target, room, 0.0) for i in range(60)]
    return sum(openings) * 5.0, zone.percent


def test_tpi_defaults_leave_every_pulse_in_and_the_valve_switching() -> None:
    config = TpiConfig()
    assert config.min_on_s == 0.0
    assert config.regulated is False
    open_s, published = one_cycle(tpi_zone(), 20.0005, 20.0)  # a deficit of 0.0005: a 0.15 s pulse
    assert open_s == 5.0  # the first sample, inside it
    assert published == pytest.approx(0.0005)


@pytest.mark.parametrize(
    ("min_on_s", "given"),
    [
        (0.0, True),
        (74.9, True),
        (75.0, True),  # exactly as long: given
        (75.1, False),  # just under: left out
        (150.0, False),
        (1e9, False),
    ],
)
def test_a_pulse_shorter_than_min_on_is_left_out_and_one_as_long_is_given(
    min_on_s: float, given: bool
) -> None:
    """A deficit of 0.25 K gives 25 % of a 300 s cycle: a 75 s pulse."""
    open_s, published = one_cycle(tpi_zone(min_on_s=min_on_s), 20.25, 20.0)
    if given:
        assert open_s == 75.0
        assert published == pytest.approx(0.25)
    else:
        assert open_s == 0.0  # the valve stays shut for the whole cycle
        assert published == 0.0  # and the zone publishes no share


@pytest.mark.parametrize(("min_on_s", "given"), [(300.0, True), (300.1, False)])
def test_a_whole_cycle_of_pulse_is_given_only_up_to_the_cycle(min_on_s: float, given: bool) -> None:
    open_s, published = one_cycle(tpi_zone(min_on_s=min_on_s), 21.5, 20.0)  # share 1 after clipping
    assert (open_s, published) == ((300.0, 1.0) if given else (0.0, 0.0))


def test_a_left_out_cycle_is_followed_by_a_new_decision() -> None:
    """The next cycle takes the room as it is then: a pulse of exactly 150 s is given, a short one
    left out again."""
    zone = tpi_zone(min_on_s=150.0)
    assert one_cycle(zone, 20.25, 20.0, start=0.0) == (0.0, 0.0)  # 75 s: left out
    assert one_cycle(zone, 20.25, 19.75, start=300.0) == (150.0, 0.5)  # 150 s: as long as min_on_s
    assert one_cycle(zone, 20.25, 20.0, start=600.0) == (0.0, 0.0)


def test_the_on_percent_function_is_unchanged_by_min_on() -> None:
    config = TpiConfig(cycle_s=300.0, coef_int=1.0, coef_ext=0.0, min_on_s=500.0, regulated=True)
    assert on_percent(config, 20.25, 20.0, 0.0) == pytest.approx(0.25)
    assert on_percent(config, 25.0, 20.0, 0.0) == 1.0
    assert on_percent(config, 20.0, 25.0, 0.0) == 0.0


def test_a_regulated_valve_takes_the_share_as_its_opening_all_through_the_cycle() -> None:
    zone = tpi_zone(regulated=True)
    openings = [zone.advance(i * 5.0, 20.25, 20.0, 0.0) for i in range(60)]
    assert openings == [pytest.approx(0.25)] * 60
    assert zone.percent == pytest.approx(0.25)
    # The next cycle takes a new share; the valve follows it, again for the whole cycle.
    openings = [zone.advance(300.0 + i * 5.0, 20.5, 20.0, 0.0) for i in range(60)]
    assert openings == [pytest.approx(0.5)] * 60
    assert zone.percent == pytest.approx(0.5)


def test_a_regulated_valve_is_shut_at_a_share_of_nothing_and_open_at_a_full_share() -> None:
    zone = tpi_zone(regulated=True)
    assert zone.advance(0.0, 19.0, 20.0, 0.0) == 0.0
    assert zone.advance(300.0, 25.0, 20.0, 0.0) == 1.0


def test_a_regulated_valve_does_not_use_min_on() -> None:
    zone = tpi_zone(regulated=True, min_on_s=1e9)
    assert zone.advance(0.0, 20.25, 20.0, 0.0) == pytest.approx(0.25)
    assert zone.percent == pytest.approx(0.25)


@functools.cache
def living_pulses(min_on_s: float) -> tuple[SimResult, Views]:
    """Two days at 15 °C outside, the living room on TPI valves (cycle 300 s), the rest on heads."""
    views: Views = []
    result = simulate(
        scenario(
            15.0,
            2.0,
            zone_tpi={LIVING: TpiConfig(min_on_s=min_on_s)},
            controller=recorder(views),
        )
    )
    return result, views


def cycle_open_seconds(series: Series, start: float, end: float, cycle: float) -> list[float]:
    """The seconds the valve is open in each cycle window (sampled each step)."""
    values = grid(series, start, end)
    per_cycle = int(cycle // STEP)
    return [
        sum(1 for v in values[i : i + per_cycle] if v and v > 0.5) * STEP
        for i in range(0, len(values) - per_cycle + 1, per_cycle)
    ]


def test_the_heads_of_rooms_not_named_stay_thermostatic() -> None:
    """With no ``tpi`` the room in ``zone_tpi`` switches, the others keep proportional heads."""
    result, views = living_pulses(0.0)
    living = {s.value for s in result.history.zones[LIVING].valve_open}
    assert living <= {0.0, 1.0}
    bedroom = {s.value for s in result.history.zones[BEDROOM].valve_open}
    assert any(v is not None and 0.0 < v < 1.0 for v in bedroom)
    assert zone_view(views[-1][1], LIVING).on_percent is not None


def test_pulses_under_min_on_are_left_out_of_a_run_and_the_room_sits_colder() -> None:
    """With ``min_on_s`` of 240 s of a 300 s cycle: every cycle's valve is shut or open for at
    least 240 s, the published share is 0 or at least 0.8, and the room needs a deeper dip to
    be heated, so it sits colder than without."""
    result, views = living_pulses(240.0)
    windows = cycle_open_seconds(result.history.zones[LIVING].valve_open, 0.0, 2 * DAY, 300.0)
    assert any(w >= 240.0 for w in windows)
    assert all(w == 0.0 or w >= 240.0 for w in windows)
    shares = [zone_view(v, LIVING).on_percent for _t, v in views]
    assert all(s is not None and (s == 0.0 or s >= 0.8 - 1e-9) for s in shares)
    assert any(s is not None and s >= 0.8 for s in shares)
    for _t, v in views:
        z = zone_view(v, LIVING)
        if z.on_percent == 0.0:
            assert z.opening == 0.0

    base, base_views = living_pulses(0.0)
    base_windows = cycle_open_seconds(base.history.zones[LIVING].valve_open, 0.0, 2 * DAY, 300.0)
    assert any(0.0 < w < 240.0 for w in base_windows)  # without it, short pulses do occur
    assert any(
        s is not None and 0.0 < s < 0.8
        for s in (zone_view(v, LIVING).on_percent for _t, v in base_views)
    )

    def mean_day_two(r: SimResult) -> float:
        temps = grid(r.history.zones[LIVING].temperature, DAY, 2 * DAY, 60.0)
        return sum(temps) / len(temps)

    assert mean_day_two(result) < mean_day_two(base) - 0.2


@functools.cache
def regulated_run() -> tuple[SimResult, Views]:
    views: Views = []
    result = simulate(
        scenario(8.0, zone_tpi={LIVING: TpiConfig(regulated=True)}, controller=recorder(views))
    )
    return result, views


def test_a_regulated_valve_in_a_run_opens_by_the_share_and_holds_the_room() -> None:
    result, views = regulated_run()
    shares = [zone_view(v, LIVING) for _t, v in views]
    assert all(z.on_percent is not None and abs(z.opening - z.on_percent) <= 0.006 for z in shares)
    assert any(0.1 < z.opening < 0.9 for z in shares)  # neither shut nor wide open: regulated
    target = 20.5
    late = grid(result.history.zones[LIVING].temperature, 6 * HOUR, DAY, 60.0)
    assert min(late) > target - 2.0
    assert max(late) < target + 1.0


@functools.cache
def cycles_run() -> SimResult:
    return simulate(
        scenario(
            8.0,
            tpi=TpiConfig(),
            zone_tpi={LIVING: TpiConfig(cycle_s=600.0), BEDROOM: TpiConfig(cycle_s=420.0)},
            tpi_phases={BEDROOM: 100.0},
        )
    )


def rising_edges(series: Series, end: float) -> list[float]:
    values = grid(series, 0.0, end)
    return [
        (i + 1) * STEP
        for i, (a, b) in enumerate(itertools.pairwise(values))
        if not (a and a > 0.5) and b and b > 0.5
    ]


@pytest.mark.parametrize(
    ("zone", "cycle", "phase"),
    [(LIVING, 600.0, 0.0), (BEDROOM, 420.0, 100.0), (BATH, 300.0, 0.0)],
    ids=["its own cycle", "its own cycle and phase", "the common tpi"],
)
def test_each_room_switches_by_its_own_cycle(zone: str, cycle: float, phase: float) -> None:
    """A room named in ``zone_tpi`` has its own cycle, the others the common ``tpi``'s; each valve
    opens only at the start of its own cycle, which ``tpi_phases`` shifts for it too."""
    edges = rising_edges(cycles_run().history.zones[zone].valve_open, DAY)
    assert len(edges) >= 30
    assert all((e - phase) % cycle == 0.0 for e in edges)


# --- setbacks ------------------------------------------------------------------------------------


def living_target(t: float) -> float:
    return 20.5 if 6.0 <= (t % DAY) / HOUR < 22.0 else 16.0


def bedroom_target(t: float) -> float:
    hour = (t % DAY) / HOUR
    return 19.5 if hour >= 18.0 or hour < 2.0 else 15.0  # a "day" across midnight


@functools.cache
def setback_run() -> tuple[SimResult, Views]:
    views: Views = []
    result = simulate(
        scenario(
            5.0,
            2.0,
            targets={
                LIVING: setback(20.5, 16.0, 6.0, 22.0),
                BEDROOM: setback(19.5, 15.0, 18.0, 2.0),
            },
            controller=recorder(views),
        )
    )
    return result, views


def test_the_recorded_targets_follow_the_setbacks() -> None:
    result, _views = setback_run()
    living = result.history.zones[LIVING].target
    bedroom = result.history.zones[BEDROOM].target
    for hour in (3.0, 12.0, DAY / HOUR + 3.0, DAY / HOUR + 23.0):
        assert living.value_at(hour * HOUR) == living_target(hour * HOUR)
    assert living.value_at(7 * HOUR) == 20.5
    assert living.value_at(DAY + 7 * HOUR) == 20.5
    # Across midnight: the day value on both sides of it, from the start of the run too.
    for hour in (1.0, 3.0, 12.0, 19.0, DAY / HOUR + 1.0, DAY / HOUR + 3.0, DAY / HOUR + 19.0):
        assert bedroom.value_at(hour * HOUR) == bedroom_target(hour * HOUR)
    # A room not named keeps its own setpoint.
    assert {s.value for s in result.history.zones[BATH].target} == {22.0}


def test_the_view_follows_the_setbacks() -> None:
    _result, views = setback_run()
    boundaries = [h * HOUR + k * DAY for h in (2.0, 6.0, 18.0, 22.0) for k in range(3)]
    checked = 0
    for t, view in views:
        if any(abs(t - b) < 60.0 for b in boundaries):
            continue
        assert zone_view(view, LIVING).target == pytest.approx(living_target(t))
        assert zone_view(view, BEDROOM).target == pytest.approx(bedroom_target(t))
        assert zone_view(view, BATH).target == pytest.approx(22.0)
        checked += 1
    assert checked > 1000


def test_a_room_cools_in_its_setback_and_is_heated_again_after_it() -> None:
    result, _views = setback_run()
    temperature = result.history.zones[LIVING].temperature
    evening = temperature.value_at(22 * HOUR - STEP)
    dawn = temperature.value_at(DAY + 6 * HOUR - STEP)
    noon = temperature.value_at(DAY + 14 * HOUR)
    assert dawn < 18.0
    assert dawn > 15.0
    assert evening - dawn > 1.5  # the night's setback cooled it
    assert noon > dawn + 0.5  # and the morning heats it again


@pytest.mark.parametrize("which", ["targets", "sun"])
def test_the_functions_are_called_with_the_seconds_since_the_start_of_the_run(which: str) -> None:
    seen: list[float] = []

    def function(seconds: float) -> float:
        seen.append(seconds)
        return 20.5 if which == "targets" else 0.0

    simulate(scenario(5.0, 0.05, start=7200.0, **{which: {LIVING: function}}))
    assert seen
    assert min(seen) == 0.0
    assert max(seen) < 0.05 * DAY + STEP


# --- sun in one room only ------------------------------------------------------------------------


@functools.cache
def sun_run(sunny_living: bool) -> SimResult:
    """A day with the heating off, so that the rooms stand alone."""
    return simulate(
        scenario(
            0.0,
            without_override=WithoutOverride.OFF,
            sun={LIVING: sunny(3.0)} if sunny_living else {},
        )
    )


def test_sun_warms_the_room_it_shines_into_and_no_other() -> None:
    base, sun = sun_run(False), sun_run(True)
    living_base = base.history.zones[LIVING].temperature
    living_sun = sun.history.zones[LIVING].temperature
    assert living_sun.value_at(9 * HOUR) == living_base.value_at(9 * HOUR)  # before it comes
    gain = living_sun.value_at(18 * HOUR) - living_base.value_at(18 * HOUR)
    assert 2.5 < gain < 4.3  # about 11 kWh into 2.75 kWh/K, less what it loses meanwhile
    for room in (BEDROOM, BATH):
        assert grid(sun.history.zones[room].temperature, 0.0, DAY, 600.0) == grid(
            base.history.zones[room].temperature, 0.0, DAY, 600.0
        )


# --- the motor-driven mixer in runs of days, both drives -----------------------------------------


def mixer_scenario(drive: MixingDrive, command: Command | None, views: Views) -> Scenario:
    return scenario(
        0.0,
        3.0,
        zones=shared_loop_zones(),
        step_s=30.0,
        mixing=MixingSetup((LIVING,), drive=drive),
        controller=recorder(views, command),
    )


@functools.cache
def target_drive_run() -> tuple[SimResult, Views]:
    """Drive A: the target 28 °C for a day and a half, then 36 °C."""
    views: Views = []

    def command(t: float) -> SimCommand:
        return SimCommand(mixing_target=28.0 if t < 1.5 * DAY else 36.0)

    return simulate(mixer_scenario(MixingDrive.TARGET, command, views)), views


@functools.cache
def position_drive_run() -> tuple[SimResult, Views]:
    """Drive B: the valve at 100 % for a day and a half, then 20 %."""
    views: Views = []

    def command(t: float) -> SimCommand:
        return SimCommand(mixing_position=100.0 if t < 1.5 * DAY else 20.0)

    return simulate(mixer_scenario(MixingDrive.POSITION, command, views)), views


def flowing_values(result: SimResult, circuit: str, series: str, start: float, end: float) -> list:
    """What a circuit's series held at the steps in ``[start, end)`` while its water flowed."""
    data = result.circuits[circuit]
    flowing = grid(data.flowing, start, end, 30.0)
    values = grid(getattr(data, series), start, end, 30.0)
    return [v for f, v in zip(flowing, values, strict=True) if f]


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def test_the_mixer_follows_a_target_through_days_and_a_new_target() -> None:
    result, _views = target_drive_run()
    early = flowing_values(result, "mixing", "mixed", 0.9 * DAY, 1.5 * DAY)
    late = flowing_values(result, "mixing", "mixed", 2.5 * DAY, 3.0 * DAY)
    assert len(early) > 30
    assert len(late) > 30
    assert mean(early) == pytest.approx(28.0, abs=2.0)
    assert mean(late) == pytest.approx(36.0, abs=2.0)
    # The room behind it is held where it should be on the third day.
    day_three = grid(result.history.zones[LIVING].temperature, 2 * DAY, 3 * DAY, 60.0)
    assert min(day_three) > 19.0
    assert max(day_three) < 21.7
    assert result.override_s == 0.0  # mixer commands alone never touch the boiler's setpoint


def test_the_mixer_follows_a_position_through_days_and_a_new_position() -> None:
    result, _views = position_drive_run()
    data = result.circuits["mixing"]
    assert all(
        v == pytest.approx(1.0, abs=0.011) for v in grid(data.share, 1.2 * DAY, 1.5 * DAY, 30.0)
    )
    assert all(
        v == pytest.approx(0.2, abs=0.011) for v in grid(data.share, 2.7 * DAY, 3.0 * DAY, 30.0)
    )
    open_wide = flowing_values(result, "mixing", "mixed", 1.2 * DAY, 1.5 * DAY)
    nearly_shut = flowing_values(result, "mixing", "mixed", 2.7 * DAY, 3.0 * DAY)
    assert len(open_wide) > 30
    assert len(nearly_shut) > 30
    assert mean(open_wide) > mean(nearly_shut) + 3.0
    assert result.override_s == 0.0
    flow = result.history.signals[Signal.FLOW]
    for t in (1.3 * DAY, 1.4 * DAY):  # fully open: the boiler's flow itself while it flows
        if data.flowing.value_at(t):
            assert data.mixed.value_at(t) == pytest.approx(flow.value_at(t), abs=0.2)


def test_the_view_shows_the_mixed_water_of_the_motor_driven_circuit() -> None:
    result, views = target_drive_run()
    series = result.circuits["mixing"].mixed
    shown = 0
    for t, view in views:
        assert set(view.mixed) == {"mixing"}
        if t == 0.0:
            continue  # before the first step nothing is recorded yet
        near = {series.value_at(t - STEP), series.value_at(t)}  # the step before, or this one
        assert any(
            view.mixed["mixing"] == pytest.approx(v, abs=0.11) for v in near if v is not None
        )
        shown += 1
    assert shown > 1000


def test_commands_for_the_mixer_alone_leave_the_boiler_as_it_is() -> None:
    """The very target the circuit already holds, sent each time: the run is the run with no
    controller at all — no override, no change of the boiler's setpoint."""
    quiet = simulate(scenario(0.0, 0.5, zones=shared_loop_zones(), mixing=MixingSetup((LIVING,))))
    views: Views = []
    commanded = simulate(
        scenario(
            0.0,
            0.5,
            zones=shared_loop_zones(),
            mixing=MixingSetup((LIVING,), target=30.0),
            controller=recorder(views, lambda _t: SimCommand(mixing_target=30.0)),
        )
    )
    assert views
    assert commanded.commands > 0
    assert commanded.override_s == 0.0
    assert fingerprint(commanded) == fingerprint(quiet)


def test_a_command_with_a_setpoint_and_a_mixer_target_does_both() -> None:
    views: Views = []
    result = simulate(
        scenario(
            0.0,
            0.1,
            zones=shared_loop_zones(),
            mixing=MixingSetup((LIVING,)),
            controller=recorder(views, lambda _t: SimCommand(setpoint=50.0, mixing_target=30.0)),
        )
    )
    assert result.override_s > 0.0
    assert any(v.confirmed_setpoint == pytest.approx(50.0) for t, v in views if t > 300.0)


@pytest.mark.parametrize(
    ("drive", "command"),
    [
        (MixingDrive.TARGET, SimCommand(mixing_position=50.0)),
        (MixingDrive.POSITION, SimCommand(mixing_target=30.0)),
        (MixingDrive.TARGET, SimCommand(mixing_target=30.0, mixing_position=50.0)),
        (MixingDrive.POSITION, SimCommand(mixing_target=30.0, mixing_position=50.0)),
    ],
    ids=["position to a target drive", "target to a position drive", "both to A", "both to B"],
)
def test_a_command_of_the_other_drive_s_kind_is_refused(
    drive: MixingDrive, command: SimCommand
) -> None:
    with refused():
        simulate(mixer_scenario(drive, lambda _t: command, []))


@pytest.mark.parametrize(
    "command",
    [SimCommand(mixing_target=30.0), SimCommand(mixing_position=50.0)],
    ids=["target", "position"],
)
def test_a_mixer_command_with_no_mixing_circuit_is_refused(command: SimCommand) -> None:
    with refused():
        simulate(scenario(0.0, 0.01, controller=recorder([], lambda _t: command)))


def assert_a_sane_run(result: SimResult) -> None:
    data = result.circuits["mixing"]
    for series in (data.water, data.mixed):
        assert all(s.value is not None and math.isfinite(s.value) for s in series)
        assert all(-10.0 < s.value < 100.0 for s in series)
    assert all(s.value is not None and 0.0 <= s.value <= 1.0 for s in data.share)
    assert math.isfinite(result.burner_kwh)


def position_run(position: float) -> SimResult:
    return simulate(
        scenario(
            0.0,
            0.3,
            zones=shared_loop_zones(),
            mixing=MixingSetup((LIVING,), drive=MixingDrive.POSITION),
            controller=recorder([], lambda _t: SimCommand(mixing_position=position)),
        )
    )


def target_run(target: float) -> SimResult:
    return simulate(
        scenario(
            0.0,
            0.3,
            zones=shared_loop_zones(),
            mixing=MixingSetup((LIVING,)),
            controller=recorder([], lambda _t: SimCommand(mixing_target=target)),
        )
    )


@pytest.mark.parametrize("position", [-1.0, -0.01, 100.01, 1e9, math.nan, math.inf, -math.inf])
def test_a_position_that_is_not_a_number_or_outside_0_to_100_is_refused(position: float) -> None:
    with refused():
        position_run(position)


@pytest.mark.parametrize("position", [0.0, 100.0])
def test_a_position_at_the_ends_of_its_range_is_taken(position: float) -> None:
    assert_a_sane_run(position_run(position))


@pytest.mark.parametrize("target", [math.nan, math.inf, -math.inf])
def test_a_target_that_is_not_finite_is_refused(target: float) -> None:
    with refused():
        target_run(target)


@pytest.mark.parametrize(
    ("target", "limit"), [(500.0, 55.0), (56.0, 55.0), (-50.0, 20.0), (19.0, 20.0)]
)
def test_a_finite_target_outside_the_controller_s_limits_is_clamped_to_them(
    target: float, limit: float
) -> None:
    """The very run the limit itself gives (the setup's lowest target 20 °C, highest 55 °C)."""
    clamped, at_limit = target_run(target), target_run(limit)
    assert_a_sane_run(clamped)
    for name in ("water", "mixed", "share"):
        assert [(s.t, s.value) for s in getattr(clamped.circuits["mixing"], name)] == [
            (s.t, s.value) for s in getattr(at_limit.circuits["mixing"], name)
        ]


# --- the circuits in a run: the series, the pump, the water held ---------------------------------


@functools.cache
def circuits_run(pump_flow: float = 1.0) -> tuple[SimResult, Views]:
    """Two days with TPI valves and hot water: the living room's floor behind the motor-driven
    mixer (valve at 40 %), the bedroom on a circuit with a pump of its own, the bath behind a fixed
    valve at 38 °C. The boiler's pump gives ``pump_flow`` kW/K: by default less than the circuits
    together can ask for (the hydraulic separator)."""
    views: Views = []
    result = simulate(
        scenario(
            0.0,
            2.0,
            boiler=dataclasses.replace(BOILERS["condensing_small"], pump_flow_kw_per_k=pump_flow),
            zones=shared_loop_zones(),
            dhw=DhwSchedule(),
            tpi=TpiConfig(),
            mixing=MixingSetup((LIVING,), drive=MixingDrive.POSITION, position=40.0),
            circuits=(PumpedSetup("pump", (BEDROOM,)), FixedValveSetup("valve", (BATH,), 38.0)),
            controller=recorder(views),
        )
    )
    return result, views


def test_each_circuit_has_its_series_and_the_view_its_mixed_water() -> None:
    result, views = circuits_run()
    assert set(result.circuits) == {"mixing", "pump", "valve"}
    for data in result.circuits.values():
        for series in (data.water, data.mixed, data.share, data.flowing):
            assert series.first_time == 0.0
        assert all(isinstance(s.value, bool) for s in data.flowing)
    for _t, view in views:
        assert set(view.mixed) == {"mixing", "pump", "valve"}
        assert all(math.isfinite(v) for v in view.mixed.values())


def test_a_circuit_with_its_own_pump_flows_only_with_the_boiler_s_pump_and_an_open_room() -> None:
    result, _views = circuits_run()
    signals = result.history.signals
    for circuit, zone in (("pump", BEDROOM), ("valve", BATH)):
        flowing = result.circuits[circuit].flowing
        valve = result.history.zones[zone].valve_open
        pump_with_room_shut = pump_with_room_open = 0
        for i in range(int(2 * DAY // STEP)):
            t = i * STEP
            boiler_pump = bool(signals[Signal.PUMP_RUNNING].value_at(t)) and not signals[
                Signal.DHW_ACTIVE
            ].value_at(t)
            open_room = (valve.value_at(t) or 0.0) > 0.0
            assert bool(flowing.value_at(t)) == (boiler_pump and open_room), (circuit, t)
            pump_with_room_shut += boiler_pump and not open_room
            pump_with_room_open += boiler_pump and open_room
        assert pump_with_room_shut > 50  # the rule is tested where it makes a difference
        assert pump_with_room_open > 50


def test_the_motor_driven_circuit_keeps_flowing_with_the_boiler_s_pump() -> None:
    result, _views = circuits_run()
    signals = result.history.signals
    flowing = result.circuits["mixing"].flowing
    valve = result.history.zones[LIVING].valve_open
    shut_while_flowing = 0
    for i in range(int(2 * DAY // STEP)):
        t = i * STEP
        boiler_pump = bool(signals[Signal.PUMP_RUNNING].value_at(t)) and not signals[
            Signal.DHW_ACTIVE
        ].value_at(t)
        assert bool(flowing.value_at(t)) == boiler_pump
        shut_while_flowing += bool(flowing.value_at(t)) and not (valve.value_at(t) or 0.0) > 0.0
    assert shut_while_flowing > 0


def test_the_water_of_a_circuit_that_does_not_flow_stands() -> None:
    result, _views = circuits_run()
    for circuit in ("pump", "valve"):
        data = result.circuits[circuit]
        water = grid(data.water, 0.0, 2 * DAY)
        flowing = grid(data.flowing, 0.0, 2 * DAY)
        standing = [i for i in range(1, len(water)) if not flowing[i]]
        assert len(standing) > 200
        assert all(water[i] == water[i - 1] for i in standing)


def test_a_pump_that_gives_less_than_the_circuits_ask_feeds_them_cooler_water() -> None:
    cooler = {}
    for pump_flow in (1.0, 5.0):  # less than the circuits together ask at times; more than ever
        result, _views = circuits_run(pump_flow)
        flow = result.history.signals[Signal.FLOW]
        pump = result.circuits["pump"]
        times = [i * STEP for i in range(int(2 * DAY // STEP)) if pump.flowing.value_at(i * STEP)]
        # Never warmer than the boiler's flow, or than its own water where the boiler's is cooler.
        assert all(
            pump.mixed.value_at(t) <= max(flow.value_at(t), pump.water.value_at(t)) + 0.11
            for t in times
        )
        cooler[pump_flow] = sum(pump.mixed.value_at(t) < flow.value_at(t) - 0.5 for t in times)
    assert cooler[1.0] > 0
    assert cooler[5.0] == 0


def test_the_mixed_water_of_the_circuits_is_by_their_laws() -> None:
    result, _views = circuits_run(5.0)  # more than the circuits ask: each takes the flow itself
    flow = result.history.signals[Signal.FLOW]
    pump, valve, mixing = (result.circuits[c] for c in ("pump", "valve", "mixing"))
    assert all(s.value == 1.0 for s in pump.share)  # a pumped circuit takes the flow whole
    assert all(s.value is not None and 0.0 <= s.value <= 0.6 + 0.011 for s in valve.share)
    assert all(s.value is not None and 0.0 <= s.value <= 1.0 for s in mixing.share)
    assert max(s.value for s in valve.share) > 0.05  # the valve does let water in
    pumped_checked = valve_checked = 0
    for i in range(int(2 * DAY // STEP)):
        t = i * STEP
        if pump.flowing.value_at(t):
            assert pump.mixed.value_at(t) == pytest.approx(flow.value_at(t), abs=0.11)
            pumped_checked += 1
        if valve.flowing.value_at(t):
            # A mix of the boiler's flow and the circuit's return (no warmer than its water).
            assert valve.mixed.value_at(t) <= max(flow.value_at(t), valve.water.value_at(t)) + 0.11
            valve_checked += 1
    assert pumped_checked > 500
    assert valve_checked > 500


def test_the_energy_balance_counts_the_water_held_in_the_circuits() -> None:
    """Burner output = emitted + stored in the boiler's water and in the circuits' water, within
    1 %: here with a large volume behind a pump of its own, so that leaving it out would show."""
    boiler = BOILERS["condensing_small"]
    setup = PumpedSetup("big", (BEDROOM,), water_l=1500.0)
    result = simulate(
        scenario(
            0.0,
            1.0,
            boiler="condensing_small",
            zones=shared_loop_zones(),
            tpi=TpiConfig(),
            circuits=(setup,),
        )
    )
    held = result.circuits_end_kwh - result.circuits_start_kwh
    stored = (result.water_end - result.water_start) * boiler.water_volume_l * WATER_KWH_PER_L_K
    assert held > 0.03 * result.burner_kwh
    assert result.burner_kwh == pytest.approx(result.emitted_kwh + stored + held, rel=0.01)
    # The heat held is that of the water against 0 °C: its litres, 4.186 kJ/(kg K) and its degrees.
    series = result.circuits["big"].water
    capacity = 1500.0 * WATER_KWH_PER_L_K
    assert result.circuits_start_kwh == pytest.approx(capacity * series.value_at(0.0), rel=0.02)
    assert result.circuits_end_kwh == pytest.approx(
        capacity * series.value_at(DAY - STEP), rel=0.02
    )


# --- everything wrong is refused -----------------------------------------------------------------

GHOST = "zone_ghost"
SHARED = shared_loop_zones()


@pytest.mark.parametrize(
    "changes",
    [
        {"targets": {GHOST: lambda _s: 20.0}},
        {"sun": {GHOST: lambda _s: 0.0}},
        {"zone_tpi": {GHOST: TpiConfig()}},
        {"mixing": MixingSetup((GHOST,))},
        {"circuits": (PumpedSetup("a", (GHOST,)),)},
        {"circuits": (FixedValveSetup("a", (GHOST,), 35.0),)},
        {"circuits": (PumpedSetup("a", (BEDROOM, GHOST)),)},
        {"targets": {LIVING: lambda _s: 20.0, GHOST: lambda _s: 20.0}},
        {"sun": {LIVING: lambda _s: 0.0, GHOST: lambda _s: 0.0}},
        {"zone_tpi": {LIVING: TpiConfig(), GHOST: TpiConfig()}},
        {"targets": {"": lambda _s: 20.0}},
        {"sun": {LIVING.upper(): lambda _s: 0.0}},
    ],
    ids=[
        "target of a room not in the layout",
        "sun",
        "own tpi",
        "mixer",
        "pumped circuit",
        "fixed valve",
        "one room unknown among known",
        "target, with a known one beside",
        "sun, with a known one beside",
        "tpi, with a known one beside",
        "empty name",
        "name in the wrong case",
    ],
)
def test_a_name_not_in_the_layout_is_refused(changes: dict) -> None:
    with refused():
        simulate(scenario(0.0, 0.01, zones=SHARED, **changes))


@pytest.mark.parametrize(
    "changes",
    [
        {"circuits": (PumpedSetup("a", (BEDROOM,)), PumpedSetup("a", (BATH,)))},
        {"circuits": (PumpedSetup("a", (BEDROOM,)), FixedValveSetup("a", (BATH,), 35.0))},
        {"circuits": (PumpedSetup("a", (BEDROOM,)), PumpedSetup("b", (BEDROOM,)))},
        {"circuits": (PumpedSetup("a", (BEDROOM,)), FixedValveSetup("b", (BEDROOM, BATH), 35.0))},
        {"mixing": MixingSetup((BEDROOM,)), "circuits": (PumpedSetup("a", (BEDROOM,)),)},
        {
            "mixing": MixingSetup((BEDROOM, BATH)),
            "circuits": (FixedValveSetup("a", (BATH,), 35.0),),
        },
    ],
    ids=[
        "id twice, both pumped",
        "id twice, pumped and fixed",
        "a room on two pumped circuits",
        "a room on a pumped and a fixed circuit",
        "a room on the mixer and a circuit",
        "a room on the mixer and a fixed valve",
    ],
)
def test_a_layout_that_contradicts_itself_is_refused(changes: dict) -> None:
    with refused():
        simulate(scenario(0.0, 0.01, zones=SHARED, **changes))


def test_a_circuit_on_every_room_runs() -> None:
    result = simulate(
        scenario(
            0.0,
            0.2,
            zones=SHARED,
            circuits=(
                PumpedSetup("a", (LIVING, BEDROOM)),
                FixedValveSetup("b", (BATH,), 35.0),
            ),
        )
    )
    assert set(result.circuits) == {"a", "b"}
    assert math.isfinite(result.burner_kwh)
