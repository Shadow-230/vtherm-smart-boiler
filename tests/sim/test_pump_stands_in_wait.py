"""W64.5 (``docs/en/development/plans/plan-w64-boiler-pause.md``): the simulator's boiler can stand
its pump in the restart wait — a test-only option of ``BoilerProfile``, ``pump_stands_in_wait``,
off by default. Off, nothing changes. On, the pump stands only in the restart wait once its
overrun after the burner's stop is over: never while the burner burns, in the overrun or in a
hot-water run."""

from __future__ import annotations

from dataclasses import fields, replace

import pytest
from custom_components.boiler_sim.plant import Plant, PlantOutput, Request
from custom_components.boiler_sim.profiles import (
    BOILERS,
    HOUSES,
    LONG_RESTART_LOCKOUT_S,
    BoilerProfile,
    radiator_zones,
)

OPEN = [1.0] * 3
CALL, STOP = Request(True), Request(False)
STEP = 10.0


def plant(**profile: object) -> Plant:
    boiler = replace(BOILERS["condensing_small"], anti_cycle_s=LONG_RESTART_LOCKOUT_S, **profile)
    return Plant(boiler, HOUSES["average"], radiator_zones(), 30.0)


def run(p: Plant, start: float, seconds: float, *, request: Request, dhw: bool = False):
    return [
        p.step(start + i * STEP, STEP, 0.0, dhw, openings=OPEN, request=request)
        for i in range(int(seconds // STEP))
    ]


def story(p: Plant) -> list[tuple[str, PlantOutput]]:
    """A burn of 10 minutes, the demand ends, comes back a minute later while the water is cold:
    the overrun, then the restart wait of 20 minutes from the stop, then the burner lights; a
    hot-water run of 5 minutes, and heating again. Each step named by what the boiler does."""
    told: list[tuple[str, PlantOutput]] = []
    told += [("burn", o) for o in run(p, 0.0, 600.0, request=CALL)]
    told += [("stopped", o) for o in run(p, 600.0, 60.0, request=STOP)]
    p.water = 20.0
    told += [("back", o) for o in run(p, 660.0, 1500.0, request=CALL)]
    told += [("dhw", o) for o in run(p, 2160.0, 300.0, request=CALL, dhw=True)]
    told += [("after", o) for o in run(p, 2460.0, 900.0, request=CALL)]
    return told


def test_the_option_is_off_by_default_in_every_profile() -> None:
    assert "pump_stands_in_wait" in {f.name for f in fields(BoilerProfile)}
    for name, profile in BOILERS.items():
        assert profile.pump_stands_in_wait is False, name


def test_off_changes_no_figure() -> None:
    """The option off — by default or said so — gives the very figures of a profile without it,
    through a whole story: burn, overrun, wait, hot water."""
    plain, said = story(plant()), story(plant(pump_stands_in_wait=False))
    assert [o for _, o in plain] == [o for _, o in said]
    waiting = [o for name, o in plain if name == "back" and o.lockout and not o.flame]
    assert waiting
    assert any(o.pump for o in waiting)  # as it is today: the pump runs in the wait


def test_on_the_pump_stands_only_in_the_wait_after_its_overrun() -> None:
    """On: until the wait begins to stand the pump the story is the same, step by step — the burn,
    the overrun, the hot-water run: the pump as with the option off. The pump stands in the wait
    once the overrun (5 minutes from the stop) is over, and runs again when the burner lights."""
    off, on = story(plant()), story(plant(pump_stands_in_wait=True))
    assert len(off) == len(on)
    boiler = plant(pump_stands_in_wait=True).boiler
    first = next(i for i, ((_, a), (_, b)) in enumerate(zip(off, on, strict=True)) if a != b)
    # Everything before is the very same: the burn and the overrun.
    assert [o for _, o in off[:first]] == [o for _, o in on[:first]]
    stop_step = 600.0
    when = first * STEP
    assert when >= stop_step + boiler.pump_overrun_s  # never within the overrun
    name, differs = on[first]
    assert name == "back"
    assert differs.lockout
    assert not differs.flame
    assert not differs.pump
    assert off[first][1].pump  # the same step with the option off: the pump runs


def test_on_the_pump_stands_through_the_wait_and_runs_again_when_the_burner_lights() -> None:
    on = story(plant(pump_stands_in_wait=True))
    steps = [o for name, o in on if name == "back"]
    waiting = [o for o in steps if o.lockout and not o.flame]
    assert waiting
    after_overrun = [
        o
        for i, o in enumerate(steps)
        if 660.0 + i * STEP >= 600.0 + 300.0 + STEP and o.lockout and not o.flame
    ]
    assert after_overrun
    assert not any(o.pump for o in after_overrun)  # the pump stands in the wait
    lit = [o for o in steps if o.flame]
    assert lit
    assert all(o.pump for o in lit)  # never while the burner burns
    assert all(o.pump for o in steps[:20])  # the overrun's own first minutes


def test_on_never_stands_the_pump_while_the_burner_burns_nor_in_a_hot_water_run() -> None:
    for name in ("burn", "after"):
        on = [o for n, o in story(plant(pump_stands_in_wait=True)) if n == name]
        assert on
        assert all(o.pump for o in on if o.flame), name
    off_dhw = [o for n, o in story(plant()) if n == "dhw"]
    on_dhw = [o for n, o in story(plant(pump_stands_in_wait=True)) if n == "dhw"]
    assert [o.pump for o in on_dhw] == [o.pump for o in off_dhw]


def test_on_without_a_demand_nothing_changes() -> None:
    """The wait is the burner's, with the heating demand: a plant that is never asked for heat
    shows the same figures with the option on."""
    a, b = plant(), plant(pump_stands_in_wait=True)
    assert run(a, 0.0, 1800.0, request=STOP) == run(b, 0.0, 1800.0, request=STOP)


@pytest.mark.parametrize("name", sorted(BOILERS))
def test_the_option_is_a_plain_yes_or_no_of_the_profile(name: str) -> None:
    """The profile keeps the rest of its figures as they are when the option is set."""
    base = BOILERS[name]
    on = replace(base, pump_stands_in_wait=True)
    assert replace(on, pump_stands_in_wait=False) == base
