"""I28.6: the mixing circuit in the simulated installation (no Home Assistant) — its two drives'
writes, its faults, what a restart keeps, the rooms VT's thermostats drive on it, and an
installation without one exactly as before: no circuit, nothing kept, its changes refused."""

from __future__ import annotations

import math

import pytest
from custom_components.boiler_sim.mixing import MixingDrive, MixingSetup
from custom_components.boiler_sim.simulation import SimConfig, Simulation, Topology, Valves

START = 1_768_197_600.0
FLOOR = ("zone_living",)


def sim(drive: MixingDrive | None = MixingDrive.TARGET, **changes: object) -> Simulation:
    mixing = None if drive is None else MixingSetup(FLOOR, drive=drive)
    config = SimConfig(zones="shared_loop", outdoor=0.0, mixing=mixing, **changes)  # type: ignore[arg-type]
    return Simulation(config, START)


def run(s: Simulation, seconds: float, start: float = START) -> None:
    for t in range(10, int(seconds) + 1, 10):
        s.advance(start + t)


# --- drive B: the valve's position written ------------------------------------------------------


def test_drive_b_takes_a_position_and_the_valve_moves_to_it() -> None:
    s = sim(MixingDrive.POSITION)
    circuit = s.mixing
    assert circuit is not None
    assert circuit.controller is None
    s.mixing_position_write(START, 60.0)
    assert circuit.valve.command == 60.0
    s.advance(START + 36)
    assert circuit.valve.position == pytest.approx(30.0)  # 36 s of a 120-s stroke: 30 %
    run(s, 120, START + 36)
    assert circuit.valve.position == pytest.approx(60.0)
    assert [(kind, value) for _t, kind, value in s.mixing_writes] == [("position", 60.0)]


@pytest.mark.parametrize(("written", "command"), [(150.0, 100.0), (-5.0, 0.0), (math.nan, 0.0)])
def test_drive_b_keeps_its_command_within_the_valve_s_range(written: float, command: float) -> None:
    """Beyond the valve's range, its end; a value that is not a number changes nothing."""
    s = sim(MixingDrive.POSITION)
    s.mixing_position_write(START, written)
    assert s.mixing is not None
    assert s.mixing.valve.command == command


def test_each_drive_refuses_the_other_s_write() -> None:
    with pytest.raises(ValueError, match="not driven by a target"):
        sim(MixingDrive.POSITION).mixing_target_write(START, 30.0)
    with pytest.raises(ValueError, match="not driven by a position"):
        sim(MixingDrive.TARGET).mixing_position_write(START, 30.0)
    with pytest.raises(ValueError, match="not driven by a target"):
        sim(MixingDrive.POSITION).ignore_mixing_target(True)


# --- drive A: the controller's target written, and ignored --------------------------------------


def test_drive_a_takes_a_target_and_brings_the_mixed_water_to_it() -> None:
    s = sim()
    circuit = s.mixing
    assert circuit is not None
    assert s.mixing_target_write(START, 33.0)
    run(s, 3600)
    assert circuit.mixed == pytest.approx(33.0, abs=0.5)
    assert [(kind, value) for _t, kind, value in s.mixing_writes] == [("target", 33.0)]


def test_an_ignored_target_changes_nothing_until_the_next_write_after_the_fault() -> None:
    """While ignored, a write is recorded and refused: the controller keeps the target it had and
    the mixed water stays there; the fault cleared, the write before is not taken late, the next
    one is."""
    s = sim()
    circuit = s.mixing
    assert circuit is not None
    controller = circuit.controller
    assert controller is not None
    run(s, 1800)
    s.ignore_mixing_target(True)
    assert not s.mixing_read_back
    assert not s.mixing_target_write(START + 1800, 40.0)
    run(s, 1800, START + 1800)
    assert controller.target == 30.0
    assert circuit.mixed == pytest.approx(30.0, abs=0.5)
    assert len(s.mixing_writes) == 1
    s.ignore_mixing_target(False)
    assert controller.target == 30.0
    assert s.mixing_target_write(START + 3600, 40.0)
    assert controller.target == 40.0


def test_the_read_back_holds_only_while_the_target_is_ignored() -> None:
    s = sim()
    s.ignore_mixing_target(True, read_back=True)
    assert s.mixing_read_back
    s.ignore_mixing_target(False, read_back=True)
    assert not s.mixing_read_back


# --- the valve stuck ----------------------------------------------------------------------------


@pytest.mark.parametrize("drive", list(MixingDrive))
def test_a_stuck_valve_does_not_move_whatever_its_command(drive: MixingDrive) -> None:
    s = sim(drive)
    circuit = s.mixing
    assert circuit is not None
    s.stick_mixing_valve(True)
    if drive is MixingDrive.POSITION:
        s.mixing_position_write(START, 100.0)
    else:
        s.mixing_target_write(START, 50.0)
    run(s, 600)
    assert circuit.valve.position == 0.0
    assert circuit.valve.command > 0.0
    s.stick_mixing_valve(False)
    run(s, 60, START + 600)
    assert circuit.valve.position > 0.0


# --- the rooms VT's thermostats drive -----------------------------------------------------------


def test_a_floor_room_whose_valve_vt_closed_takes_nothing() -> None:
    """With VT's switches on the rooms, the floor's room takes heat from the circuit only while
    its own valve is open; the radiators fed straight take theirs from the boiler."""
    s = sim(valves=Valves.SWITCH, topology=Topology.STANDALONE)
    circuit = s.mixing
    assert circuit is not None
    s.gateway_setpoint(START, 45.0)
    s.valves["zone_bedroom"] = True
    for t in range(10, 1801, 10):
        if t % 30 == 0:
            s.gateway_setpoint(START + t, 45.0)  # repeated, as the plugin repeats it
        s.advance(START + t)
    assert circuit.flowing
    assert circuit.taken_kw == 0.0
    s.valves["zone_living"] = True
    for t in range(1810, 3601, 10):
        if t % 30 == 0:
            s.gateway_setpoint(START + t, 45.0)
        s.advance(START + t)
    assert circuit.taken_kw > 0.1


# --- what a restart keeps -----------------------------------------------------------------------


def test_the_valve_s_command_and_the_controller_s_target_survive_a_restart() -> None:
    """The devices keep their settings through Home Assistant's restart: drive B's command (the
    valve found there), drive A's target; what cannot be read is left at the start's."""
    b = sim(MixingDrive.POSITION)
    b.mixing_position_write(START, 70.0)
    kept = b.memory()
    assert kept["mixing"] == {"command": 70.0}
    again = sim(MixingDrive.POSITION)
    again.restore(kept)
    assert again.mixing is not None
    assert (again.mixing.valve.command, again.mixing.valve.position) == (70.0, 70.0)

    a = sim()
    a.mixing_target_write(START, 38.0)
    kept = a.memory()
    assert kept["mixing"] == {"command": 0.0, "target": 38.0}
    again = sim()
    again.restore(kept)
    assert again.mixing is not None
    assert again.mixing.controller is not None
    assert again.mixing.controller.target == 38.0

    for garbage in (
        {"command": "open", "target": None},
        {"command": 250.0, "target": math.nan},
        {"command": True, "target": "warm"},
    ):
        fresh = sim()
        fresh.restore({"mixing": garbage})
        assert fresh.mixing is not None
        assert fresh.mixing.controller is not None
        assert (fresh.mixing.valve.command, fresh.mixing.controller.target) == (0.0, 30.0)


# --- without a mixing circuit: as before ---------------------------------------------------------


def test_an_installation_without_a_mixing_circuit_is_as_before() -> None:
    """The default has none: no circuit in the plant, nothing kept for it, and each of its
    changes refused, as the tank's are without a tank."""
    assert SimConfig().mixing is None
    s = sim(None)
    assert s.mixing is None
    assert s.plant.mixing is None
    assert "mixing" not in s.memory()
    for change in (
        lambda: s.mixing_position_write(START, 50.0),
        lambda: s.mixing_target_write(START, 30.0),
        lambda: s.stick_mixing_valve(True),
        lambda: s.ignore_mixing_target(True),
    ):
        with pytest.raises(ValueError, match="no mixing circuit"):
            change()
    assert s.mixing_writes == []
    s.restore({"mixing": {"command": 50.0, "target": 40.0}})  # kept by another: changes nothing
    assert s.mixing is None


def test_a_mixing_circuit_on_a_room_not_in_the_layout_is_refused() -> None:
    with pytest.raises(ValueError, match="not in the layout"):
        Simulation(SimConfig(mixing=MixingSetup(("zone_ground",))), START)
