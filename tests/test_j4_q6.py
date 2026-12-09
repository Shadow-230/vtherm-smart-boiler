"""J4's Q6 (``devenv/j4/corrections.py``): its house is set so that the trim's precondition — every
room under 70 % open — holds for the scenario's whole length and the burner burns without a break,
so that the trim, which waits while the boiler starts more often than before it (rule 3), can
reach its depth (J4 on qas 478f7da, L23 again; J4 on qas 65d4f8d, L30).

Checked against the simulator with the plugin's own control (``loop_step``, wired as in
``tests/sim/test_control_loop.py``) and VT's TPI in every room as VT's stand-in — the bedroom's
SmartPI too: VT's central boiler with its count of 1 switches the helper, and the plugin follows
its "off" once it has held ``VT_OFF_HOLD_S`` (2 min since I17.1, 30 s before). The plant is
stepped every 5 s, and the plugin with it — it steps
at each change of VT's helper and every 10 s —, so that a valve's open time within VT's 5-min
cycle, and the gaps between the valves, are resolved. The plugin has either seen the outdoor
temperature for an hour, as on an instance that ran before Q6, or not yet — the trim then waits
an hour (rule 5). The setups the bench ran fail there as they failed on the bench, with the hold
the bench ran (30 s, I12.23), and so do the steps Q6's setup was found by; the new one, with the
plugin's hold now (2 min, I17.1), burns without a start, keeps every room under 70 % open and
trims 0.5 K within an hour of the trim's first move. Then the scenario itself on recorded states:
not run while the bedroom's SmartPI learns from scratch, and its first steps.

The runner's ``lib.py`` reads the test instances' access data when imported, so a stand-in takes
its place, as in ``tests/test_j4_q5.py``: nothing connects anywhere."""

# The fixture ``j4`` is imported by name: each test's parameter of that name is the fixture pytest
# injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import dataclasses
import importlib
from functools import cache
from typing import Any

import pytest
from custom_components.boiler_sim.profiles import BOILERS, HOUSES, light_bedroom_zones

from custom_components.vtherm_smart_boiler.control_config import parse_control
from custom_components.vtherm_smart_boiler.core import controller as controller_module
from custom_components.vtherm_smart_boiler.core.comfort_rules import (
    OUTDOOR_SAMPLE_S,
    OUTDOOR_WINDOW_S,
)
from custom_components.vtherm_smart_boiler.core.controller import (
    SATISFIED,
    VT_OFF_HOLD_S,
    ControlState,
)
from custom_components.vtherm_smart_boiler.core.curve import curve_of
from custom_components.vtherm_smart_boiler.core.cycles import find_burns
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    Installation,
    Zone,
)
from custom_components.vtherm_smart_boiler.core.loop import LoopState
from custom_components.vtherm_smart_boiler.core.signals import Signal
from sim.simulator import DAY, HOUR, Scenario, SimView, TpiConfig, simulate
from tests.conftest import correction_offered
from tests.sim.test_control_loop import LoopController
from tests.test_j4_q5 import j4, j4_offered  # noqa: F401

SETTLE_S = HOUR  # Q6 waits up to an hour for the precondition
RUN_S = SETTLE_S + 5 * HOUR  # then up to 5 h for the trim
OUTDOOR = 3.0  # the gateway's outdoor temperature (devenv/config/configuration.yaml), Q6's
STEP_S = 5.0  # the default 20 s would hold a valve open up to 20 s longer each cycle
VT_CYCLE_S = 300.0  # VT's default cycle, the gateway's zones'
STARTS_TOGETHER = 10  # starts an hour at least where the cycles run together (the bench: 11–12)
LATE_S = 5.0  # each setpoint call a little late on the bench: generous for a call over the API
BENCH_HOLD_S = 30.0  # the plugin's hold on VT's "off" when the bench ran L23 and L30 (I12.23)
SEEN = [True, False]  # the plugin has seen the outdoor temperature for an hour, or not yet
SEEN_IDS = ["outdoor_seen", "outdoor_new"]


@dataclasses.dataclass(frozen=True)
class House:
    """What the model shows of a run: each burner start, the comfort correction at each step,
    and each room's duty at each step (``on_percent``)."""

    starts: tuple[float, ...]
    corrections: tuple[tuple[float, float], ...]
    duties: tuple[tuple[float, dict[str, float]], ...]

    def starts_in(self, start: float, end: float) -> int:
        return sum(1 for t in self.starts if start <= t < end)

    def trimmed_at(self, depth: float) -> float | None:
        """When the correction first reached ``depth`` (below 0)."""
        return next((t for t, k in self.corrections if k <= depth), None)

    def highest_duty(self) -> dict[str, float]:
        """Each room's highest duty over the run."""
        found: dict[str, float] = {}
        for _t, duties in self.duties:
            for zone, duty in duties.items():
                found[zone] = max(found.get(zone, 0.0), duty)
        return found


@cache
def q6_house(
    slope: float,
    shift: float,
    rooms: tuple[tuple[str, float, float], ...],
    phases: tuple[tuple[str, float], ...] = (),
    outdoor_seen: bool = True,
    hold_s: float = VT_OFF_HOLD_S,
) -> House:
    """Q6 in the simulator: the gateway's house (``devenv/config/configuration.yaml``: the small
    condensing boiler, the average house, the light bedroom) at Q6's outdoor temperature, under
    the plugin's control with the curve's ``slope`` and ``shift`` and the comfort correction on.
    ``rooms``: (zone, setpoint, where the room is put); ``phases``: when each zone's TPI cycles
    begin, (zone, s) — VT starts a zone's cycle anew when its setpoint is set
    (``TpiZone.phase_s``); ``outdoor_seen``: the plugin's outdoor readings cover the last hour;
    ``hold_s``: the plugin's hold on VT's "off" — the one the bench ran, for its runs."""
    put = {zone: (setpoint, room) for zone, setpoint, room in rooms}
    zones = tuple(
        dataclasses.replace(z, target=put[z.zone_id][0]) if z.zone_id in put else z
        for z in light_bedroom_zones()
    )
    installation = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (Circuit("main"),),
        tuple(Zone(z.zone_id, "main") for z in zones),
    )
    options = importlib.import_module("options").BASE_GATEWAY
    control = {
        "write_path": "opentherm_gw",
        "gateway_id": "sim",
        "confirmed_entity": options["ch_setpoint"],
        "topology": options["topology"],
        "thermostat_kind": options["thermostat_kind"],
        "curve": {"slope": slope, "shift": shift},
        "hard_min": options["hard_min"],
        "ramp_k_per_min": options["ramp_k_per_min"],
        "decision_interval_min": options["decision_interval_min"],
        "comfort_correction": True,
    }
    # I22: the correction is not offered in this version; its model switches it on to keep the
    # trim's study (and Q6, for a later re-enable) tested.
    with correction_offered():
        loop = parse_control(control, installation, None).loop
    assert loop.control.comfort_correction
    controller = LoopController(loop, cycle_s=VT_CYCLE_S)
    if outdoor_seen:
        samples = round(OUTDOOR_WINDOW_S / OUTDOOR_SAMPLE_S) + 1
        seen = tuple((-OUTDOOR_SAMPLE_S * (samples - i), OUTDOOR) for i in range(samples))
        controller.state = LoopState(control=ControlState(outdoor_seen=seen))
    duties: list[tuple[float, dict[str, float]]] = []

    def control_step(t: float, view: SimView) -> Any:
        duties.append((t, {z.zone_id: z.on_percent or 0.0 for z in view.zones}))
        return controller(t, view)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(controller_module, "VT_OFF_HOLD_S", hold_s)
        result = _simulate(zones, put, phases, control_step)
    flame = result.history.signal(Signal.FLAME)
    starts = tuple(b.start for b in find_burns(flame, 0.0, RUN_S) if b.start_seen)
    return House(starts, tuple(controller.corrections), tuple(duties))


def _simulate(zones: Any, put: Any, phases: Any, control_step: Any) -> Any:
    return simulate(
        Scenario(
            BOILERS["condensing_small"],
            HOUSES["average"],
            zones,
            lambda _t: OUTDOOR,
            days=RUN_S / DAY,
            step_s=STEP_S,
            control_period_s=STEP_S,
            tpi=TpiConfig(cycle_s=VT_CYCLE_S),
            tpi_phases=dict(phases),
            rooms_start={zone: room for zone, (_setpoint, room) in put.items()},
            controller=control_step,
        )
    )


def _shift() -> float:
    return float(importlib.import_module("options").BASE_GATEWAY["shift"])


def _rooms(corrections: Any, under_k: float = 0.0) -> tuple[tuple[str, float, float], ...]:
    """Every room's setpoint Q6's, the room put ``under_k`` under it."""
    setpoint = corrections.TRIM_SETPOINT
    return tuple((zone, setpoint, setpoint - under_k) for zone, _target in corrections.ZONES)


def _phases(corrections: Any, late_s: float = 0.0) -> tuple[tuple[str, float], ...]:
    """Each zone's cycles a third of VT's cycle after the one before, as Q6 sets them."""
    zones = [zone for zone, _target in corrections.ZONES]
    stagger = corrections.VT_CYCLE_S / len(zones)
    return tuple((zone, i * (stagger + late_s)) for i, zone in enumerate(zones))


def _held_back(house: House) -> None:
    """The trim held back by the starts: it left 0 and was stepped back to it (with every room
    under 70 % open, rule 3 alone steps it back), and two hours after its first move it is still
    short of 0.5 K — its own pace takes one."""
    began = house.trimmed_at(-0.01)
    assert began is not None
    assert any(k == 0.0 for t, k in house.corrections if t > began)
    deep = house.trimmed_at(-0.5)
    assert deep is None or deep > began + 2 * HOUR


def test_the_house_the_bench_ran_first_misses_the_precondition_in_the_model(j4) -> None:
    """L23 again (J4 on qas 478f7da): slope 1.2 (44.5 °C at +3 °C) with the rooms at their usual
    setpoints — the setpoints just above them come to the same — opens the living room and the
    bath 70 % or more, as the bench saw (70–91 %, about 1 K short), with the bench's 30-s hold."""
    _run, corrections = j4
    usual = tuple((zone, target, target) for zone, target in corrections.ZONES)
    house = q6_house(1.2, _shift(), usual, outdoor_seen=False, hold_s=BENCH_HOLD_S)
    duties = house.highest_duty()
    assert duties["zone_living"] >= SATISFIED
    assert duties["zone_bath"] >= SATISFIED


@pytest.mark.parametrize("outdoor_seen", SEEN, ids=SEEN_IDS)
def test_the_house_the_bench_ran_next_starts_the_burner_once_a_cycle(
    j4, outdoor_seen: bool
) -> None:
    """L30 (J4 on qas 65d4f8d): slope 2.3 (65.6 °C at +3 °C) with every room at 18 °C, its
    setpoint set at once — VT's cycles together. Every room stays under 70 % open, but all three
    valves shut together for most of each cycle: VT's boiler goes off, the plugin follows it after
    the bench's 30 s, and the burner starts once a cycle, as on the bench (about 12 an hour); the
    trim is held back (the bench: −0.19 K in 5 h)."""
    _run, corrections = j4
    house = q6_house(
        2.3, _shift(), _rooms(corrections), outdoor_seen=outdoor_seen, hold_s=BENCH_HOLD_S
    )
    for hour in range(round(RUN_S / HOUR)):
        assert house.starts_in(hour * HOUR, (hour + 1) * HOUR) >= STARTS_TOGETHER, hour
    assert all(duty < SATISFIED for duty in house.highest_duty().values())
    _held_back(house)


def test_the_new_curve_alone_still_starts_the_burner_once_a_cycle(j4) -> None:
    """Q6's curve and rooms with the setpoints set at once: every valve open longer, but still all
    shut together for part of each cycle — the stagger is what keeps VT's boiler on (found with
    the bench's 30-s hold)."""
    _run, corrections = j4
    slope = corrections.TRIM_CURVE["slope"]
    rooms = _rooms(corrections, corrections.ROOM_UNDER_K)
    house = q6_house(slope, _shift(), rooms, hold_s=BENCH_HOLD_S)
    for hour in range(1, round(RUN_S / HOUR)):
        assert house.starts_in(hour * HOUR, (hour + 1) * HOUR) >= STARTS_TOGETHER, hour
    _held_back(house)


def test_rooms_put_at_their_setpoint_start_the_burner_in_the_first_hour(j4) -> None:
    """Q6's curve and stagger with every room put at its setpoint: each valve opens 15 % at first,
    too little for one always to be open, and the burner starts in the first hour — after the
    trim's first move where the plugin has seen the outdoor temperature, so that the trim is held
    back for an hour or more. Put under it, the rooms open their valves long enough at once
    (found with the bench's 30-s hold)."""
    _run, corrections = j4
    slope = corrections.TRIM_CURVE["slope"]
    rooms = _rooms(corrections)
    house = q6_house(slope, _shift(), rooms, _phases(corrections), hold_s=BENCH_HOLD_S)
    began = house.trimmed_at(-0.01)
    assert began is not None
    assert house.starts_in(began, HOUR) >= 3
    deep = house.trimmed_at(corrections.TRIMMED_K)
    assert deep is None or deep > began + 2 * HOUR


@pytest.mark.parametrize("outdoor_seen", SEEN, ids=SEEN_IDS)
@pytest.mark.parametrize("late_s", [0.0, LATE_S], ids=["on_time", "each_call_late"])
def test_q6s_house_trims_without_a_start_every_room_under_70_percent(
    j4, late_s: float, outdoor_seen: bool
) -> None:
    """Q6's curve, every room put 0.4 K under 18 °C and its setpoint set to 18 °C a third of VT's
    cycle after the one before: the valves open in turn, one always open, so VT's boiler stays on
    and the burner burns without a start — never more starts than before the trim, so rule 3
    never holds it back. Every room stays under 70 % open throughout, the trim reaches 0.5 K
    within an hour of its first move — within two of control on, where Q6 allows six — and never
    goes past 3 K."""
    _run, corrections = j4
    slope = corrections.TRIM_CURVE["slope"]
    assert 44.0 <= curve_of(slope, _shift()).flow(OUTDOOR) <= 48.0
    house = q6_house(
        slope,
        _shift(),
        _rooms(corrections, corrections.ROOM_UNDER_K),
        _phases(corrections, late_s),
        outdoor_seen,
    )
    assert house.starts == ()
    for zone, duty in house.highest_duty().items():
        assert duty < corrections.TRIM_OPEN - 0.1, (zone, duty)
    began = house.trimmed_at(-0.01)
    trimmed = house.trimmed_at(corrections.TRIMMED_K)
    assert began is not None
    assert trimmed is not None
    assert trimmed <= began + HOUR
    assert trimmed <= 2 * HOUR
    assert min(k for _t, k in house.corrections) >= -3.0


class FakeHA:
    """VT's zones and the bedroom's SmartPI as recorded; every call and wait kept."""

    def __init__(self, states: dict[str, dict[str, Any]]) -> None:
        self.states = states
        self.calls: list[tuple[Any, ...]] = []

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        return self.states.get(entity_id)

    async def call(self, domain: str, service: str, **data: Any) -> None:
        self.calls.append((domain, service, data))

    async def wait(self, seconds: float) -> None:
        self.calls.append(("wait", seconds))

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


async def test_q6_is_not_run_while_the_bedrooms_smartpi_learns_from_scratch(j4_offered) -> None:
    """Learning from scratch SmartPI opens the bedroom fully, then shuts it: the precondition
    cannot hold, and nothing is changed."""
    run, corrections = j4_offered
    ha = FakeHA(_bedroom("bootstrap_hysteresis"))
    r = _run(run, ha)
    with pytest.raises(run.NotRun, match="bootstrap_hysteresis"):
        await corrections.Q6(r)
    assert r.asked == []
    assert ha.calls == []


@pytest.mark.parametrize(("cycle_min", "stagger"), [(None, 100.0), (15, 300.0)])
async def test_q6_sets_its_house_before_it_switches_control_on(
    j4_offered, cycle_min: int | None, stagger: float
) -> None:
    """The curve with the correction on, the outdoor temperature, every room put 0.4 K under
    18 °C, then each room's setpoint set to 18 °C a third of VT's cycle after the one before —
    VT's default 5 min where a zone shows none — and only then control on; options and zones back
    after."""
    run, corrections = j4_offered
    states = _bedroom("stable")
    if cycle_min is not None:
        for zone, _target in corrections.ZONES:
            climate = states.setdefault(f"climate.{zone}", {"state": "heat", "attributes": {}})
            climate["attributes"]["configuration"] = {"cycle_min": cycle_min}
    ha = FakeHA(states)
    r = _run(run, ha)
    with pytest.raises(Stopped):
        await corrections.Q6(r)
    assert r.asked[0] == ("options", {"curve": corrections.TRIM_CURVE | corrections.CORRECTION_ON})
    assert r.asked[1:4] == [("zones", "heat"), ("switch", True), ("switch", False)]
    zones = [zone for zone, _target in corrections.ZONES]
    put = [c[2] for c in ha.calls if c[1] == "set_room_temperature"]
    room = corrections.TRIM_SETPOINT - corrections.ROOM_UNDER_K
    assert put == [{"zone": zone, "temperature": room} for zone in zones]
    assert room == pytest.approx(17.6)
    assert ("boiler_sim", "set_outdoor", {"temperature": 3.0}) in ha.calls
    expected: list[tuple[Any, ...]] = []
    for i, zone in enumerate(zones):
        if i:
            expected.append(("wait", stagger))
        setpoint = {"entity_id": f"climate.{zone}", "temperature": corrections.TRIM_SETPOINT}
        expected.append(("climate", "set_temperature", setpoint))
    rooms_put = max(i for i, c in enumerate(ha.calls) if c[1] == "set_room_temperature")
    assert ha.calls[rooms_put + 1 : rooms_put + 1 + len(expected)] == expected


async def test_the_wait_for_the_trim_notes_how_long_the_precondition_held(
    j4, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The evidence where no trim comes (J4 on qas 478f7da: 0.0 K for 5 h): the minutes the
    precondition held, and why not in the others."""
    _run_module, corrections = j4
    clock = [0.0]
    monkeypatch.setattr(corrections.time, "time", lambda: clock[0])
    readings = iter([None, "zone_bath 75 % open", None, "zone_living 72 % open"])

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
    assert reasons == ["zone_bath 75 % open", "zone_living 72 % open"]


@pytest.mark.parametrize(
    ("bath", "blocked"),
    [
        ((0.69, 17.4, 18.0), None),
        ((0.7, 18.0, 18.0), "zone_bath 70 % open"),
        ((1.0, 17.4, 18.0), "zone_bath 100 % open"),
    ],
    ids=["under_70_percent_0.6_k_under", "exactly_70_percent", "short_fully_open"],
)
async def test_only_a_room_70_percent_open_stops_the_trim(
    j4, bath: tuple[float, float, float], blocked: str | None
) -> None:
    """L30: the plugin stops the trim at a room 70 % open, exactly 70 % included
    (``core/controller.py`` ``SATISFIED``), and counts a room short only fully open — under 70 %
    open and under its setpoint, as VT's TPI holds it, the trim goes on: the runner's precondition
    reads it the same way."""
    run, corrections = j4
    assert corrections.TRIM_OPEN == SATISFIED
    zones = {"zone_living": (0.3, 18.0, 18.0), "zone_bedroom": (0.2, 18.0, 18.0), "zone_bath": bath}
    states = {
        f"climate.{zone}": {
            "state": "heat",
            "attributes": {"on_percent": d, "current_temperature": t, "temperature": s},
        }
        for zone, (d, t, s) in zones.items()
    }
    assert await corrections.trim_blocked(run.Run(FakeHA(states), {})) == blocked
