"""The simulated hot-water tank and the boiler's ignition counts, without Home Assistant: the
boiler's own regulation of the tank (a charge below its setpoint less the switch-on difference,
up to the setpoint, heating paused meanwhile), its setpoint followed live, the confirmation that
can freeze, the charge held off, and what survives a restart (J4's "heat now" scenarios,
``devenv/j4/tank.py``); the counts of IDs 113 and 114, their reset, and the gateway's 0 after its
own reset (#301). An installation without a tank runs as before."""

from __future__ import annotations

import pytest
from custom_components.boiler_sim.simulation import (
    GATEWAY_PRESSURE_POLL_S,
    GATEWAY_RESET_S,
    SimConfig,
    Simulation,
)
from custom_components.boiler_sim.tank import WRITES_LOGGED, Tank, TankSetup

START = 1_768_197_600.0  # 2026-01-12 06:00 UTC


def sim(tank: TankSetup | None = None, **changes) -> Simulation:
    return Simulation(SimConfig(tank=tank, **changes), START)


def run(s: Simulation, seconds: float) -> None:
    s.advance(s.t + seconds)


def test_without_a_tank_the_installation_runs_as_before() -> None:
    """No tank: nothing of one is shown, its changes are refused, and the plant steps exactly
    as an installation configured before the tank existed."""
    with_none, before = sim(), Simulation(SimConfig(), START)
    assert with_none.tank is None
    assert with_none.gateway_dhw_temperature() is None
    assert with_none.gateway_dhw_setpoint() is None
    for change in (
        lambda: with_none.dhw_setpoint_write(START, 55.0),
        lambda: with_none.draw_hot_water(START, 5.0),
        lambda: with_none.set_tank(START, temperature=40.0),
        lambda: with_none.hold_charge(True),
        lambda: with_none.freeze_dhw_setpoint(True),
    ):
        with pytest.raises(ValueError, match="no hot-water tank"):
            change()
    for s in (with_none, before):
        run(s, 3600)
    assert with_none.last == before.last
    assert with_none.memory() == {
        "tank": None,
        "counters": {"failed_ignitions": 0, "flame_losses": 0},
        "gateway_restarts": 0,  # W29
    }


def test_the_tank_rests_between_its_setpoint_and_its_start_point() -> None:
    """48 °C under a setpoint of 50 °C and a switch-on difference of 5 K: no charge, and with no
    standing loss by default none starts on its own — the tank changes with draws and charges
    only, so it never disturbs another scenario."""
    s = sim(TankSetup())
    run(s, 6 * 3600)
    assert s.tank is not None
    assert not s.tank.charging
    assert not s.last.dhw
    assert s.tank.temperature == pytest.approx(48.0)
    assert s.gateway_dhw_temperature() == pytest.approx(48.0)
    assert s.gateway_dhw_setpoint() == 50.0


def test_a_draw_starts_a_charge_up_to_the_setpoint_with_heating_paused() -> None:
    """A draw cools the tank past the start point: the boiler charges it — hot water active, the
    heating's pump stopped, the burner on the tank after its changeover — up to its setpoint,
    then stops; heating resumes."""
    s = sim(TankSetup(), outdoor=-5.0)
    tank = s.tank
    assert tank is not None
    s.draw_hot_water(START, minutes=4)
    run(s, 120)
    assert tank.temperature < 45.0
    assert tank.charging
    assert s.last.dhw
    assert not s.last.pump  # hot-water priority: the circulation goes to the tank
    seen = []
    for _ in range(120):
        run(s, 10)
        seen.append((tank.charging, tank.temperature))
        if not tank.charging:
            break
    assert not tank.charging
    assert 50.0 <= tank.temperature < 50.6  # stopped at its setpoint, not past it
    assert max(t for _c, t in seen) < 50.6
    run(s, 10)
    assert not s.last.dhw


def test_a_raised_setpoint_starts_a_charge_at_once_and_a_lowered_one_ends_it() -> None:
    """The boiler follows its setpoint live, as "heat now" relies on: raised to setpoint + the
    difference + 1 K, the tank is below the new start point and a charge starts at once; put
    back, the charge goes on up to the original setpoint, then stops."""
    s = sim(TankSetup())
    tank = s.tank
    assert tank is not None
    s.dhw_setpoint_write(START + 5, 56.0)
    s.advance(START + 5)
    assert tank.charging
    assert s.last.dhw
    assert s.gateway_dhw_setpoint() == 56.0
    s.dhw_setpoint_write(START + 30, 50.0)
    s.advance(START + 30)
    assert tank.charging  # 48 °C: below the original setpoint, the charge goes on
    while tank.charging:
        run(s, 10)
    assert 50.0 <= tank.temperature < 50.6
    assert tank.write_count == 2
    assert [v for _t, v in tank.writes] == [56.0, 50.0]


def test_writes_are_taken_within_the_boilers_bounds_and_logged() -> None:
    tank = Tank(TankSetup(setpoint_min=40.0, setpoint_max=65.0))
    assert tank.write(START, 80.0) == 65.0
    assert tank.write(START + 1, 20.0) == 40.0
    for i in range(WRITES_LOGGED + 5):
        tank.write(START + 2 + i, 50.0)
    assert tank.write_count == WRITES_LOGGED + 7
    assert len(tank.writes) == WRITES_LOGGED
    assert tank.writes[0] == (START + 7, 50.0)  # the oldest dropped


def test_a_held_charge_never_starts_nor_runs() -> None:
    """The clean-stop and crash scenarios keep a run waiting for its charge: held, the raise
    starts none; let go, the boiler charges."""
    s = sim(TankSetup())
    tank = s.tank
    assert tank is not None
    s.hold_charge(True)
    s.dhw_setpoint_write(START + 5, 56.0)
    run(s, 300)
    assert not tank.charging
    assert not s.last.dhw
    s.hold_charge(False)
    run(s, 10)
    assert tank.charging


def test_hot_water_disabled_stops_and_prevents_a_charge() -> None:
    s = sim(TankSetup())
    s.dhw_enable = False
    s.set_tank(START, temperature=40.0)
    run(s, 60)
    assert s.tank is not None
    assert not s.tank.charging
    assert s.gateway_dhw_enabled() is False


@pytest.mark.parametrize("after", [0, 1, 2])
def test_the_confirmation_freezes_at_once_or_after_some_writes(after: int) -> None:
    """ID 56 frozen at once shows what it showed; after ``n`` writes, each of them is confirmed
    and the next is not — the boiler takes it all the same."""
    s = sim(TankSetup())
    s.freeze_dhw_setpoint(True, after_writes=after)
    values = [56.0, 50.0, 52.0]
    for i, value in enumerate(values):
        s.dhw_setpoint_write(START + i, value)
    assert s.tank is not None
    assert s.tank.setpoint == 52.0
    shown = 50.0 if after == 0 else values[after - 1]
    assert s.gateway_dhw_setpoint() == shown
    s.freeze_dhw_setpoint(False)
    assert s.gateway_dhw_setpoint() == 52.0


def test_the_setpoint_and_counts_survive_a_restart() -> None:
    """What the gateway and the boiler keep comes back in a new simulation — the raise a crash
    left, the writes counted — and the tank's own state starts afresh; unreadable memory changes
    nothing."""
    s = sim(TankSetup())
    s.dhw_setpoint_write(START + 5, 56.0)
    s.ignition_faults(failed_starts=3, flame_losses=1)
    kept = s.memory()
    again = sim(TankSetup())
    again.restore(kept)
    assert again.tank is not None
    assert again.tank.setpoint == 56.0
    assert again.tank.restored == 56.0
    assert again.tank.write_count == 1
    assert again.tank.writes == [(START + 5, 56.0)]
    assert again.counters == {"failed_ignitions": 3, "flame_losses": 1}
    assert again.tank.charging  # the boiler charges to the setpoint it came back with
    for junk in (
        None,
        [],
        {"tank": 5, "counters": {"failed_ignitions": -1}},
        {"tank": {"setpoint": "x"}},
    ):
        fresh = sim(TankSetup())
        fresh.restore(junk)
        assert fresh.tank is not None
        assert fresh.tank.setpoint == 50.0
        assert fresh.tank.restored is None
        assert fresh.counters == {"failed_ignitions": 0, "flame_losses": 0}


def test_ignition_counts_rise_reset_and_wrap() -> None:
    s = sim()
    assert s.gateway_counter("failed_ignitions") == 0  # a true 0, shown as 0 (#301)
    s.ignition_faults(failed_starts=2)
    s.ignition_faults(flame_losses=1)
    assert (s.gateway_counter("failed_ignitions"), s.gateway_counter("flame_losses")) == (2, 1)
    s.reset_counters()
    assert (s.gateway_counter("failed_ignitions"), s.gateway_counter("flame_losses")) == (0, 0)
    s.counters["failed_ignitions"] = 65535
    s.ignition_faults(failed_starts=1)
    assert s.gateway_counter("failed_ignitions") == 0  # an unsigned 16-bit count wraps


def test_the_gateway_shows_the_counts_0_after_its_reset_until_its_poll() -> None:
    """#301: a gateway's 0 after its reset, then the count again — which the plugin must count as
    no rise; out of reach meanwhile, nothing."""
    s = sim()
    s.ignition_faults(failed_starts=3)
    s.reset_gateway(START + 10)
    s.advance(START + 10)
    assert s.gateway_counter("failed_ignitions") is None
    s.advance(START + 10 + GATEWAY_RESET_S + 10)
    assert s.gateway_counter("failed_ignitions") == 0
    s.advance(START + 10 + GATEWAY_RESET_S + GATEWAY_PRESSURE_POLL_S + 10)
    assert s.gateway_counter("failed_ignitions") == 3
