"""W41: the setpoint on the entity's grid where a mixed circuit's valve does not close.

The maximums of such circuits (``ControlInputs.mixing_capped``) cap the boiler's water as the
decision takes them. The entity's grid must not lift the water back above them: a lowest water
temperature above a cap writes the cap; an entity that takes nothing that low gets the nearest
value it takes — but never more than the straight circuit's own maximum or the boiler's maximum,
which nothing may pass. With no cap the setpoint is as it always was.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    ControlConfig,
    ControlInputs,
)
from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve
from custom_components.vtherm_smart_boiler.core.guards import GuardConfig, WriteType
from custom_components.vtherm_smart_boiler.core.limits import FlowLimits, Grid
from custom_components.vtherm_smart_boiler.core.loop import LoopConfig, LoopState, loop_step
from custom_components.vtherm_smart_boiler.core.readings import ZoneState

CAP = 40.0
COLD = -30.0  # the curve asks for far more than any cap here


def config(ch_writes: bool, **control: object) -> LoopConfig:
    limits = control.pop("limits", FlowLimits(hard_min=25.0, hard_max=70.0))
    return LoopConfig(
        control=ControlConfig(
            curve=HeatingCurve(design_flow=75.0),
            ramp_k_per_min=None,
            limits=limits,  # type: ignore[arg-type]
            **control,  # type: ignore[arg-type]
        ),
        setpoint_guard=GuardConfig(write_type=WriteType.EXPIRING),
        ch_writes=ch_writes,
    )


def step(**kw: object) -> ControlInputs:
    kw.setdefault("outdoor_sensor", COLD)
    return ControlInputs(
        now=0.0,
        dhw=False,
        enabled=True,
        zones=(ZoneState("z", 20.0, 21.0, True, reported_at=0.0, valve_open=0.6),),
        flame=False,
        vt_heat=True,
        **kw,  # type: ignore[arg-type]
    )


def written(cfg: LoopConfig, grid: Grid | None, **kw: object) -> float | None:
    _state, out = loop_step(LoopState(), step(**kw), 0.0, cfg, grid=grid)
    return None if out.setpoint is None else out.setpoint.value


ROOMY = Grid(step=0.5, minimum=10.0, maximum=90.0)
FROM_45 = Grid(step=0.5, minimum=45.0, maximum=90.0)


@pytest.mark.parametrize("ch_writes", [True, False], ids=["switch", "low_setpoint"])
def test_a_lowest_water_above_a_cap_writes_the_cap_not_the_lowest(ch_writes: bool) -> None:
    """The lowest water 50 °C, a mixed circuit's cap 40: 40 is written, not 50."""
    cfg = config(ch_writes, limits=FlowLimits(hard_min=50.0, hard_max=70.0))
    assert written(cfg, ROOMY, mixing_capped={"floor": CAP}) == CAP
    assert written(cfg, None, mixing_capped={"floor": CAP}) == CAP  # the same without a grid
    assert written(cfg, ROOMY) >= 50.0  # no cap: the lowest water as ever


@pytest.mark.parametrize("ch_writes", [True, False], ids=["switch", "low_setpoint"])
def test_an_entity_that_takes_nothing_under_a_cap_gets_the_nearest_it_takes(
    ch_writes: bool,
) -> None:
    """The entity's lowest is 45, the cap 40: 45, the nearest it takes — not the hotter value the
    curve left standing."""
    cfg = config(ch_writes)
    assert written(cfg, FROM_45, mixing_capped={"floor": CAP}) == 45.0
    hot = written(cfg, FROM_45)
    assert hot is not None
    assert hot > 45.0  # what the curve would write without the cap


@pytest.mark.parametrize("ch_writes", [True, False], ids=["switch", "low_setpoint"])
@pytest.mark.parametrize(
    "bound", [{"boiler_max": 42.0}, {"circuit_max": 42.0}], ids=["boiler_max", "circuit_max"]
)
def test_nothing_above_the_boilers_or_the_straight_circuits_maximum_is_ever_written(
    ch_writes: bool, bound: dict[str, float]
) -> None:
    """The entity's lowest 45 is above a maximum of 42 that nothing may pass: no value is
    written, the cap or no cap."""
    cfg = config(ch_writes, **bound)
    assert written(cfg, FROM_45, mixing_capped={"floor": CAP}) is None
    assert written(cfg, FROM_45) is None


@pytest.mark.parametrize("ch_writes", [True, False], ids=["switch", "low_setpoint"])
def test_the_nearest_value_still_respects_a_maximum_it_can_reach(ch_writes: bool) -> None:
    """A maximum of 47 is above the entity's lowest 45: the nearest value to the cap is 45, and
    never the 47 or the curve's hotter water."""
    cfg = config(ch_writes, boiler_max=47.0)
    assert written(cfg, FROM_45, mixing_capped={"floor": CAP}) == 45.0


@pytest.mark.parametrize("ch_writes", [True, False], ids=["switch", "low_setpoint"])
def test_two_caps_the_lower_decides(ch_writes: bool) -> None:
    cfg = config(ch_writes)
    both = {"floor": 40.0, "wall": 35.0}
    assert written(cfg, ROOMY, mixing_capped=both) == 35.0
    assert written(cfg, FROM_45, mixing_capped=both) == 45.0


@pytest.mark.parametrize("ch_writes", [True, False], ids=["switch", "low_setpoint"])
def test_a_cap_above_the_water_changes_nothing(ch_writes: bool) -> None:
    cfg = config(ch_writes, circuit_max=45.0)
    assert written(cfg, ROOMY, mixing_capped={"floor": 60.0}) == written(cfg, ROOMY)


@pytest.mark.parametrize("ch_writes", [True, False], ids=["switch", "low_setpoint"])
@pytest.mark.parametrize("grid", [ROOMY, FROM_45, None], ids=["roomy", "from_45", "no_grid"])
def test_with_no_cap_the_setpoint_is_exactly_as_before(ch_writes: bool, grid: Grid | None) -> None:
    """No mixed circuit's valve fails to close: an empty cap mapping is the same as none, and the
    value is the limited curve on the grid — the straight circuit's maximum included."""
    cfg = replace(config(ch_writes, circuit_max=60.0))
    plain = written(cfg, grid)
    assert written(cfg, grid, mixing_capped={}) == plain
    if grid is not None and grid.minimum is not None and plain is not None:
        assert plain >= grid.minimum
        assert plain <= 60.0
    if grid is FROM_45:
        cfg = config(ch_writes, circuit_max=42.0)
        assert written(cfg, grid) is None  # nothing it takes is under the maximum


@pytest.mark.parametrize("ch_writes", [True, False], ids=["switch", "low_setpoint"])
def test_a_cap_in_fahrenheit_on_a_grid_of_its_own_unit(ch_writes: bool) -> None:
    """The entity counts in °F on whole degrees: 40 °C is 104 °F, on its grid, never above."""
    cfg = config(ch_writes)
    fahrenheit = Grid(step=1.0, minimum=50.0, maximum=190.0, scale=1.8, offset=32.0)
    value = written(cfg, fahrenheit, mixing_capped={"floor": CAP})
    assert value is not None
    assert value <= CAP + 1e-6
    assert value > CAP - 0.6  # within one °F step under it
    shown = value * 1.8 + 32.0
    assert abs(shown - round(shown)) < 1e-6
