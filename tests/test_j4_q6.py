"""J4's Q6 (``devenv/j4/corrections.py``): its house is set so that the trim's precondition — every
room under 70 % open and none short — holds for the scenario's whole length (J4 on qas 478f7da,
L23 again). Checked against the simulator's room model, VT's TPI in every room as its stand-in:
the setup the bench ran fails there as it failed on the bench, the new one holds for hours, with
the water at the curve and 3 K under it (the trim's limit). Then the scenario itself on recorded
states: not run while the bedroom's SmartPI learns from scratch, and its first steps.

The runner's ``lib.py`` reads the test instances' access data when imported, so a stand-in takes
its place, as in ``tests/test_j4_q5.py``: nothing connects anywhere."""

# The fixture ``j4`` is imported by name: each test's parameter of that name is the fixture pytest
# injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import dataclasses
import importlib
from typing import Any

import pytest
from custom_components.boiler_sim.profiles import BOILERS, HOUSES, light_bedroom_zones

from custom_components.vtherm_smart_boiler.core.curve import curve_of
from sim.simulator import HOUR, Scenario, SimCommand, SimView, TpiConfig, simulate
from tests.test_j4_q5 import j4  # noqa: F401

SETTLE_S = HOUR  # Q6 waits up to an hour for the precondition
RUN_H = 6.0  # then up to 5 h for the trim, and the rest for its way back


def _worst(slope: float, shift: float, setpoints: dict[str, float], lower_k: float) -> dict:
    """The gateway's house (``devenv/config/configuration.yaml``: the small condensing boiler, the
    average house, the light bedroom) at +3 °C, every room starting at its setpoint, the water
    held at the curve less ``lower_k`` while any valve is open (VT's central boiler): each room's
    highest duty and largest shortfall after the first hour."""
    zones = tuple(
        dataclasses.replace(z, target=setpoints.get(z.zone_id, z.target))
        for z in light_bedroom_zones()
    )
    flow = min(70.0, curve_of(slope, shift).flow(3.0)) - lower_k
    worst: dict[str, list[float]] = {z.zone_id: [0.0, -99.0] for z in zones}

    def controller(t: float, view: SimView) -> SimCommand:
        if t >= SETTLE_S:
            for zone in view.zones:
                found = worst[zone.zone_id]
                found[0] = max(found[0], zone.on_percent or 0.0)
                found[1] = max(found[1], zone.target - zone.temperature)
        return SimCommand(ch_enable=any(z.opening > 0 for z in view.zones), setpoint=flow)

    scenario = Scenario(
        BOILERS["condensing_small"],
        HOUSES["average"],
        zones,
        lambda _t: 3.0,
        days=(SETTLE_S / HOUR + RUN_H) / 24.0,
        tpi=TpiConfig(),
        controller=controller,
    )
    simulate(scenario)
    return {zone: (duty, round(short, 2)) for zone, (duty, short) in worst.items()}


def _options() -> Any:
    return importlib.import_module("options")


def test_the_house_the_bench_ran_misses_the_precondition_in_the_model(j4) -> None:
    """L23 again: slope 1.2 (44.5 °C at +3 °C) with the rooms at their usual setpoints — the
    setpoints just above them come to the same — leaves the living room and the bath about 1 K
    short at 80–93 % open, as the bench saw (70–91 %, 1 K)."""
    shift = float(_options().BASE_GATEWAY["shift"])
    worst = _worst(1.2, shift, {}, 0.0)
    assert worst["zone_living"][0] >= 0.7
    assert worst["zone_bath"][0] >= 0.7
    assert worst["zone_bath"][1] >= 0.9


@pytest.mark.parametrize("lower_k", [0.0, 3.0], ids=["at_the_curve", "trimmed_3k"])
def test_q6s_house_holds_the_precondition_for_hours(j4, lower_k: float) -> None:
    """Q6's curve and setpoints: every room under 70 % open, with room to spare, and less than
    0.3 K short, from the first hour to the sixth — with the water at the curve, and 3 K under
    it, as far as the trim goes."""
    _run, corrections = j4
    shift = float(_options().BASE_GATEWAY["shift"])
    slope = corrections.TRIM_CURVE["slope"]
    assert 60.0 <= curve_of(slope, shift).flow(3.0) <= 68.0  # under the circuit's 70 °C
    setpoints = {zone: corrections.TRIM_SETPOINT for zone, _target in corrections.ZONES}
    worst = _worst(slope, shift, setpoints, lower_k)
    for zone, (duty, short) in worst.items():
        assert duty < corrections.TRIM_OPEN - 0.3, (zone, duty)
        assert short < corrections.SHORT_K, (zone, short)


class FakeHA:
    """VT's zones and the bedroom's SmartPI as recorded; every call kept."""

    def __init__(self, states: dict[str, dict[str, Any]]) -> None:
        self.states = states
        self.calls: list[tuple[Any, ...]] = []

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        return self.states.get(entity_id)

    async def call(self, domain: str, service: str, **data: Any) -> None:
        self.calls.append((domain, service, data))

    async def wait(self, seconds: float) -> None:
        return None

    async def entities(self) -> dict[str, str]:
        return {}


class Stopped(Exception):
    """The scenario reached the wait for its precondition."""


def _run(run: Any, ha: FakeHA) -> Any:
    class Recorded(run.Run):
        asked: list[tuple[str, Any]]

        async def options(self, **changes: Any) -> dict:
            self.asked.append(("options", changes))
            return {}

        async def switch(self, on: bool, refusal_ok: bool = False) -> dict:
            self.asked.append(("switch", on))
            if on:
                raise Stopped
            return {}

        async def zones(self, mode: str = "heat") -> None:
            self.asked.append(("zones", mode))

    r = Recorded(ha, {})
    r.asked = []
    return r


DIAGNOSTICS = "sensor.zone_bedroom_smartpi_diagnostics"


def _bedroom(state: str) -> dict[str, dict[str, Any]]:
    specific = {"specific_states": {"regulation_diagnostics": DIAGNOSTICS}}
    return {
        "climate.zone_bedroom": {"state": "heat", "attributes": specific},
        DIAGNOSTICS: {"state": state, "attributes": {}},
    }


async def test_q6_is_not_run_while_the_bedrooms_smartpi_learns_from_scratch(j4) -> None:
    """Learning from scratch SmartPI opens the bedroom fully, then shuts it: the precondition
    cannot hold, and nothing is changed."""
    run, corrections = j4
    ha = FakeHA(_bedroom("bootstrap_hysteresis"))
    r = _run(run, ha)
    with pytest.raises(run.NotRun, match="bootstrap_hysteresis"):
        await corrections.Q6(r)
    assert r.asked == []
    assert ha.calls == []


async def test_q6_sets_its_house_before_it_switches_control_on(j4) -> None:
    """The curve with the correction on, the outdoor temperature, every room's setpoint at
    18 °C and the room put there at once — then control on; options and zones back after."""
    run, corrections = j4
    ha = FakeHA(_bedroom("stable"))
    r = _run(run, ha)
    with pytest.raises(Stopped):
        await corrections.Q6(r)
    assert r.asked[0] == ("options", {"curve": corrections.TRIM_CURVE | corrections.CORRECTION_ON})
    assert r.asked[1:4] == [("zones", "heat"), ("switch", True), ("switch", False)]
    zones = [zone for zone, _target in corrections.ZONES]
    setpoints = [
        (c[2]["entity_id"], c[2]["temperature"])
        for c in ha.calls
        if c[:2] == ("climate", "set_temperature")
    ]
    assert setpoints == [(f"climate.{zone}", corrections.TRIM_SETPOINT) for zone in zones]
    rooms = [
        (c[2]["zone"], c[2]["temperature"])
        for c in ha.calls
        if c[:2] == ("boiler_sim", "set_room_temperature")
    ]
    assert rooms == [(zone, corrections.TRIM_SETPOINT) for zone in zones]
    assert ("boiler_sim", "set_outdoor", {"temperature": 3.0}) in ha.calls


async def test_the_wait_for_the_trim_notes_how_long_the_precondition_held(
    j4, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The evidence where no trim comes (J4 on qas 478f7da: 0.0 K for 5 h): the minutes the
    precondition held, and why not in the others."""
    _run_module, corrections = j4
    clock = [0.0]
    monkeypatch.setattr(corrections.time, "time", lambda: clock[0])
    readings = iter([None, "zone_bath 75 % open", None, "zone_living short: 17.6 °C against 18.0"])

    async def correction(_r: Any) -> float:
        return 0.0

    async def blocked(_r: Any) -> str | None:
        return next(readings)

    class Ticking:
        async def wait(self, seconds: float) -> None:
            clock[0] += seconds

    class R:
        ha = Ticking()

    monkeypatch.setattr(corrections, "correction", correction)
    monkeypatch.setattr(corrections, "trim_blocked", blocked)
    got, held, reasons = await corrections.wait_trim(R(), 4 * 60)
    assert got is None
    assert held == 2
    assert reasons == ["zone_bath 75 % open", "zone_living short: 17.6 °C against 18.0"]


@pytest.mark.parametrize(
    ("bath", "short"),
    [((0.4, 17.7, 18.0), True), ((0.4, 17.71, 18.0), False)],
    ids=["exactly_0.3_k", "under_0.3_k"],
)
async def test_a_room_exactly_0_3_k_under_its_setpoint_is_short(
    j4, bath: tuple[float, float, float], short: bool
) -> None:
    """The plugin counts a room short at 0.3 K under its setpoint, exactly 0.3 K included
    (``core/controller.py`` ``SHORT_K``): the runner's precondition reads it the same way."""
    run, corrections = j4
    zones = {"zone_living": (0.3, 18.0, 18.0), "zone_bedroom": (0.2, 18.0, 18.0), "zone_bath": bath}
    states = {
        f"climate.{zone}": {
            "state": "heat",
            "attributes": {"on_percent": d, "current_temperature": t, "temperature": s},
        }
        for zone, (d, t, s) in zones.items()
    }
    found = await corrections.trim_blocked(run.Run(FakeHA(states), {}))
    assert (found is not None and found.startswith("zone_bath short")) is short
