"""The water reaching a circuit's emitters, and the return they give back."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.installation import Circuit, CircuitControl
from custom_components.vtherm_smart_boiler.core.supply import (
    Supply,
    SupplyReason,
    circuit_return,
    circuit_supply,
)
from custom_components.vtherm_smart_boiler.core.water import WaterChoice

SHARED = Circuit("main")
FIXED = Circuit("floor", CircuitControl.PASSIVE_FIXED, fixed_temperature=35.0)


def test_an_unmixed_circuit_gets_the_boiler_flow() -> None:
    assert circuit_supply(SHARED, 45.0, True) == Supply(45.0)


def test_a_measured_circuit_flow_wins() -> None:
    mixed = Circuit("mixed", CircuitControl.SEPARATE)
    assert circuit_supply(mixed, 60.0, True, 32.0) == Supply(32.0)
    assert circuit_supply(SHARED, None, False, 40.0) == Supply(40.0)


@pytest.mark.parametrize("control", [CircuitControl.THROUGH_BOILER, CircuitControl.SEPARATE])
def test_a_mixed_circuit_without_its_own_sensor_is_not_known(control: CircuitControl) -> None:
    result = circuit_supply(Circuit("mixed", control), 60.0, True)
    assert result == Supply(None, SupplyReason.CIRCUIT_NOT_MEASURED)


def test_an_unknown_or_stale_boiler_flow() -> None:
    assert circuit_supply(SHARED, None, True) == Supply(None, SupplyReason.FLOW_UNKNOWN)
    assert circuit_supply(SHARED, 45.0, False) == Supply(None, SupplyReason.FLOW_STALE)


def test_a_passive_fixed_circuit_gets_at_most_its_temperature() -> None:
    assert circuit_supply(FIXED, 60.0, True) == Supply(35.0)
    assert circuit_supply(FIXED, 30.0, True) == Supply(30.0)
    undeclared = Circuit("floor", CircuitControl.PASSIVE_FIXED)
    assert circuit_supply(undeclared, 60.0, True) == Supply(60.0)


def test_only_an_unmixed_circuit_gives_back_the_boiler_return() -> None:
    assert circuit_return(SHARED, 38.0) == 38.0
    for control in (
        CircuitControl.THROUGH_BOILER,
        CircuitControl.SEPARATE,
        CircuitControl.PASSIVE_FIXED,
    ):
        assert circuit_return(Circuit("c", control), 38.0) is None


# --- I9.1: lasting and momentary reasons ----------------------------------------------------------


def test_no_water_sensor_at_all_is_not_mapped() -> None:
    """No boiler flow mapped and no circuit sensor: lasting, `not_mapped` — not the momentary
    `flow_unknown` a mapped flow without a value gives."""
    assert circuit_supply(SHARED, None, False, flow_mapped=False) == Supply(
        None, SupplyReason.NOT_MAPPED
    )
    assert circuit_supply(FIXED, None, False, flow_mapped=False) == Supply(
        None, SupplyReason.NOT_MAPPED
    )
    assert circuit_supply(SHARED, None, True) == Supply(None, SupplyReason.FLOW_UNKNOWN)


@pytest.mark.parametrize("control", [CircuitControl.THROUGH_BOILER, CircuitControl.SEPARATE])
def test_a_mixed_circuit_s_own_sensor_lost_for_now_is_momentary(control: CircuitControl) -> None:
    """A mixed circuit whose own sensor is mapped but reads nothing usable, or nothing fresh,
    now: momentary (`flow_unknown`, `flow_stale`), not the lasting `circuit_not_measured`; the
    boiler's flow says nothing about it either way."""
    mixed = Circuit("mixed", control)
    assert circuit_supply(mixed, 60.0, True, own_mapped=True) == Supply(
        None, SupplyReason.FLOW_UNKNOWN
    )
    assert circuit_supply(mixed, 60.0, True, own_mapped=True, own_stale=True) == Supply(
        None, SupplyReason.FLOW_STALE
    )
    assert circuit_supply(mixed, None, False, flow_mapped=False) == Supply(
        None, SupplyReason.CIRCUIT_NOT_MEASURED
    )


def test_a_straight_circuit_falls_back_to_the_boiler_flow() -> None:
    """A circuit fed straight from the boiler whose own sensor is lost for now takes the
    boiler's flow; without the boiler's flow mapped, its own sensor's reason."""
    assert circuit_supply(SHARED, 45.0, True, own_mapped=True) == Supply(45.0)
    assert circuit_supply(
        SHARED, None, False, flow_mapped=False, own_mapped=True, own_stale=True
    ) == Supply(None, SupplyReason.FLOW_STALE)


# --- W32, steps 7 to 9: other automation without a mixer gets the boiler's water as it is ------


def test_other_automation_without_a_mixer_gets_the_boiler_flow_and_gives_back_its_return() -> None:
    """With its water answered too: the mixer's "no" alone changes nothing (see below)."""
    bare = Circuit("fan", CircuitControl.SEPARATE, has_mixer=False, water_choice=WaterChoice.MAIN)
    assert bare.unmixed is True
    assert circuit_supply(bare, 45.0, True) == Supply(45.0)
    assert circuit_return(bare, 38.0) == 38.0


def test_the_mixer_answered_no_without_the_water_is_measured_as_before() -> None:
    """Answered by half it works wholly as before the questions: not an unmixed circuit, so no
    supply from the boiler's flow and no return given back."""
    half = Circuit("fan", CircuitControl.SEPARATE, has_mixer=False)
    assert half.unmixed is False
    assert circuit_supply(half, 45.0, True) == Supply(None, SupplyReason.CIRCUIT_NOT_MEASURED)
    assert circuit_return(half, 38.0) is None


@pytest.mark.parametrize("mixer", [True, None])
def test_other_automation_with_a_mixer_or_not_asked_is_not_measured_as_before(
    mixer: bool | None,
) -> None:
    fan = Circuit("fan", CircuitControl.SEPARATE, has_mixer=mixer)
    assert fan.unmixed is False
    assert circuit_supply(fan, 45.0, True) == Supply(None, SupplyReason.CIRCUIT_NOT_MEASURED)
    assert circuit_return(fan, 38.0) is None


def test_the_answer_about_a_mixer_changes_no_other_kind() -> None:
    for control in (CircuitControl.MIXING_VALVE, CircuitControl.THROUGH_BOILER):
        circuit = Circuit("c", control, has_mixer=False)
        assert circuit.unmixed is False
        assert circuit_return(circuit, 38.0) is None
    assert Circuit("c", CircuitControl.UNMIXED_SHARED, has_mixer=True).unmixed is True
