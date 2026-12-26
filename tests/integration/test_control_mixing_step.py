"""W58, first part, in Home Assistant: the radiators join while the floor heats behind a mixing
valve the plugin runs by position. First the drives alone (``mixing_drive.MixingDrives``): who can
take X, the writes that fail. Then the whole path through ``control.py``: what the valve and the
gateway get in the step of the call and after it.
Written from the plan (docs/en/development/plans/plan-w55-water-rise.md, "First part"), not from the
code. X = position x (water - g) / (new setpoint - g), g the floor's target less 5 K: 25 °C."""

# ruff: noqa: F811

from __future__ import annotations

from collections.abc import Callable
from itertools import pairwise
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler.control_config import MixingOptions
from custom_components.vtherm_smart_boiler.core.installation import MixingDrive
from custom_components.vtherm_smart_boiler.core.mixing import WaterStep
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.mixing_drive import MixingDrives

from .test_control import (  # the rig fixture comes with them
    Rig,
    add_entry,
    heating_on,
    rig,  # noqa: F401
    set_up,
    vt_waits,
)
from .test_control_mixing import (
    MIXED,
    TARGET,
    VALVE,
    _w41_keep_reporting,
    devices,
    mixed,
    mixing_options,
    mixing_state,
)
from .test_mixing_drive import drives, floor, need, sensor
from .test_mixing_drive import step as drive_step

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

# --- the drives alone ----------------------------------------------------------------------------

NUMBER = "number.floor_valve"
STEP = WaterStep(35.0, 48.0)
OPEN = 46.0  # with STEP and 35 °C measured: X = 46 x 10 / 23
X = 20.0


class Device:
    """A valve as a ``number`` of 0 to 100 %: every value asked for, and those it took; while
    ``broken`` its service raises."""

    def __init__(self, hass: HomeAssistant, entity: str = NUMBER, shown: float = OPEN) -> None:
        self.hass, self.entity = hass, entity
        self.asked: list[float] = []
        self.taken: list[float] = []
        self.broken = False
        self.show(shown)

        async def set_value(call: ServiceCall) -> None:
            if call.data["entity_id"] != self.entity:
                return
            self.asked.append(call.data["value"])
            if self.broken:
                raise HomeAssistantError("the valve does not answer")
            self.taken.append(call.data["value"])
            self.show(call.data["value"])

        hass.services.async_register("number", "set_value", set_value)

    def show(self, value: object) -> None:
        attributes = {"min": 0, "max": 100, "step": 0.1, "unit_of_measurement": "%"}
        self.hass.states.async_set(self.entity, str(value), attributes)


async def regulating(hass: HomeAssistant, at: float = 0.0, **kw: Any) -> MixingDrives:
    """A unit whose valve the loop holds at 46 %, the mixed water at the floor's 30 °C."""
    sensor(hass, "30.0")
    unit = drives(hass, MixingDrive.POSITION, NUMBER)
    unit.restore({"floor": {"entity": NUMBER, "drive": "position", "written": OPEN}})
    await drive_step(unit, at, (need(),), **kw)
    return unit


def ready(unit: MixingDrives, now: float, flow: float | None = 35.0, hot: bool = False) -> bool:
    found = unit.ready(now, flow=flow, hot_water=hot)
    assert found in (frozenset(), frozenset({"floor"}))
    return bool(found)


@pytest.mark.parametrize(
    ("flow", "hot", "expected"),
    [
        (35.0, False, True),
        (29.0, False, True),  # 1 K under the mixed water
        (28.9, False, False),
        (None, False, False),
        (float("nan"), False, False),
        (35.0, True, False),  # hot water, now or in the last two minutes
    ],
)
async def test_a_regulating_valve_is_ready_with_the_measured_water_and_no_hot_water(
    hass: HomeAssistant, flow: float | None, hot: bool, expected: bool
) -> None:
    Device(hass)
    assert ready(await regulating(hass), 10.0, flow, hot) is expected


@pytest.mark.parametrize(
    ("state", "unit_shown", "expected"),
    [
        ("36.0", "°C", True),  # the reading of this step, not the last one's 30 °C
        ("36.1", "°C", False),  # the boiler's 35 °C is over 1 K cooler
        ("86.0", "°F", True),  # 30 °C
        ("97.0", "°F", False),  # 36.1 °C
        ("nan", "°C", False),
        ("unavailable", "°C", False),
        ("unknown", "°C", False),
        ("warm", "°C", False),
        ("120", "°C", False),  # no water is that hot here
        ("30.0", "%", False),
    ],
)
async def test_the_mixed_water_is_read_in_this_very_step(
    hass: HomeAssistant, state: str, unit_shown: str, expected: bool
) -> None:
    Device(hass)
    unit = await regulating(hass)
    hass.states.async_set(MIXED, state, {"unit_of_measurement": unit_shown})
    assert ready(unit, 10.0) is expected


async def test_a_mixed_water_past_its_age_limit_makes_no_valve_ready(hass: HomeAssistant) -> None:
    Device(hass)
    sensor(hass, "30.0")
    options = MixingOptions("floor", MIXED, MixingDrive.POSITION, NUMBER, complete=True)
    unit = MixingDrives(hass, (options,), (floor(MixingDrive.POSITION),), lambda: 60.0)
    unit.restore({"floor": {"entity": NUMBER, "drive": "position", "written": OPEN}})
    now = dt_util.utcnow().timestamp()
    await drive_step(unit, now, (need(),))
    assert ready(unit, now + 10.0)
    assert not ready(unit, now + 120.0)


@pytest.mark.parametrize("gone", ["unavailable", "removed"])
async def test_a_valve_out_of_reach_is_not_ready_though_no_write_was_due(
    hass: HomeAssistant, gone: str
) -> None:
    device = Device(hass)
    unit = await regulating(hass)
    if gone == "removed":
        hass.states.async_remove(NUMBER)
    else:
        device.show("unavailable")
    assert unit.status()[0]["drive_failed"] is False
    assert not ready(unit, 10.0)
    device.show(OPEN)
    assert ready(unit, 20.0)


async def test_a_valve_whose_last_write_failed_is_not_ready_until_one_gets_through(
    hass: HomeAssistant,
) -> None:
    device = Device(hass)
    unit = await regulating(hass)
    device.broken = True
    sensor(hass, "34.0")  # too warm: the loop closes, the write fails
    await drive_step(unit, 30.0, (need(),))
    assert unit.status()[0]["drive_failed"] is True
    assert not ready(unit, 40.0, 45.0)
    device.broken = False
    await drive_step(unit, 60.0, (need(),))
    assert device.taken
    assert ready(unit, 70.0, 45.0)


async def test_a_valve_closed_for_safety_is_not_ready(hass: HomeAssistant) -> None:
    """Too hot for a minute; back between the highest and its 2 K it is still closed."""
    device = Device(hass)
    unit = await regulating(hass)
    sensor(hass, "43.0")
    for now in (30.0, 60.0, 90.0):
        await drive_step(unit, now, (need(),))
    assert device.taken[-1] == 0.0
    sensor(hass, "41.0")
    await drive_step(unit, 120.0, (need(),))
    assert not ready(unit, 130.0, 50.0)


async def test_a_reading_too_hot_for_its_minute_at_this_very_step_makes_no_valve_ready(
    hass: HomeAssistant,
) -> None:
    """The step of the call is the one that will close the valve: the last step had not yet."""
    Device(hass)
    unit = await regulating(hass)
    sensor(hass, "43.0")  # the highest + 3 K, first seen at 30 s
    for now in (30.0, 60.0, 80.0):
        await drive_step(unit, now, (need(),))
    assert unit.closed == frozenset()
    assert ready(unit, 85.0, 50.0)  # not yet a minute
    assert not ready(unit, 90.0, 50.0)
    sensor(hass, "39.0")
    assert ready(unit, 90.0, 50.0)  # back in time


@pytest.mark.parametrize("reads", ["unavailable", "nan", "43.0"])
async def test_an_idle_valve_about_to_be_closed_for_safety_is_not_ready(
    hass: HomeAssistant, reads: str
) -> None:
    """Closed for 240 s, its circuit without a claim: the sensor lost at this step, or its minute
    too hot over at it."""
    Device(hass, shown=0.0)
    sensor(hass, "24.0")
    unit = drives(hass, MixingDrive.POSITION, NUMBER)
    for k in range(30):
        await drive_step(unit, 10.0 * k, (need(claims=False),))
    assert ready(unit, 300.0)
    sensor(hass, reads)
    if reads == "43.0":
        await drive_step(unit, 300.0, (need(claims=False),))
        assert ready(unit, 350.0)
        assert not ready(unit, 360.0)
    else:
        assert not ready(unit, 300.0)


async def test_beside_a_valve_run_through_a_controllers_target_only_the_other_is_ready(
    hass: HomeAssistant,
) -> None:
    """So the boiler's water rises by the ramp there: every such valve must be ready."""
    Device(hass)
    sensor(hass, "30.0")
    hass.states.async_set(
        TARGET, "30.0", {"min": 10, "max": 60, "step": 0.5, "unit_of_measurement": "°C"}
    )
    unit = MixingDrives(
        hass,
        (
            MixingOptions("floor", MIXED, MixingDrive.POSITION, NUMBER, complete=True),
            MixingOptions("hall", MIXED, MixingDrive.TARGET, TARGET, complete=True),
        ),
        (floor(MixingDrive.POSITION), floor(MixingDrive.TARGET, "hall")),
        lambda: None,
    )
    unit.restore({"floor": {"entity": NUMBER, "drive": "position", "written": OPEN}})
    for now in (0.0, 300.0):
        await drive_step(unit, now, (need(), need(circuit_id="hall")))
        assert unit.ready(now + 5.0, flow=35.0, hot_water=False) == frozenset({"floor"})


@pytest.mark.parametrize("end", ["sensor_lost", "claim_over", "hand_back"])
async def test_a_close_that_fails_inside_x_is_tried_again_and_x_is_over_all_the_same(
    hass: HomeAssistant, end: str
) -> None:
    """X went out at 10 s; the close at 40 s does not get through. It is asked for again at 50 s.
    Once its cause is over the valve opens from X as today, in hot water with X taken a minute ago:
    neither its two minutes nor its rules go on."""
    device = Device(hass)
    unit = await regulating(hass)
    await drive_step(unit, 10.0, (need(),), flow=35.0, step=STEP)
    assert device.taken == [pytest.approx(X)]
    device.broken = True
    if end == "sensor_lost":
        sensor(hass, "unavailable")
    for now in (40.0, 50.0):
        await drive_step(
            unit,
            now,
            (need(claims=end != "claim_over"),),
            controlling=end != "hand_back",
            flow=48.0,
        )
    assert device.asked[1:] == [0.0, 0.0]
    assert device.taken == [pytest.approx(X)]
    assert unit.status()[0]["drive_failed"] is True
    assert unit.held == frozenset({"floor"})
    device.broken = False
    sensor(hass, "26.0")
    for now in (60.0, 90.0):
        await drive_step(unit, now, (need(),), flow=48.0, hot_water=True)
    assert X < device.taken[-1] <= X + 10.0
    await drive_step(unit, 100.0, (), controlling=False)
    assert device.taken[-1] == 0.0
    assert unit.held == frozenset()


async def test_a_circuit_run_through_its_controllers_target_is_never_ready(
    hass: HomeAssistant,
) -> None:
    Device(hass, TARGET, 30.0)
    hass.states.async_set(
        TARGET, "30.0", {"min": 10, "max": 60, "step": 0.5, "unit_of_measurement": "°C"}
    )
    sensor(hass, "30.0")
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    for now in (0.0, 30.0, 300.0):
        await drive_step(unit, now, (need(),))
        assert not ready(unit, now + 5.0)
        await drive_step(unit, now + 10.0, (need(claims=False),))
        assert not ready(unit, now + 15.0)


@pytest.mark.parametrize("start", ["fresh", "restart"])
async def test_an_idle_valve_is_ready_240_s_after_its_first_closed_step(
    hass: HomeAssistant, start: str
) -> None:
    """After a restart too: the store does not say when the valve was closed."""
    Device(hass, shown=0.0)
    sensor(hass, "24.0")
    unit = drives(hass, MixingDrive.POSITION, NUMBER)
    if start == "restart":
        unit.restore({"floor": {"entity": NUMBER, "drive": "position", "written": 0.0}})
    for k in range(24):
        await drive_step(unit, 1000.0 + 10.0 * k, (need(claims=False),))
        assert not ready(unit, 1000.0 + 10.0 * k + 5.0)
    await drive_step(unit, 1240.0, (need(claims=False),))
    assert ready(unit, 1245.0)
    assert not ready(unit, 1245.0, hot=True)


async def test_of_two_valves_each_is_told_by_itself(hass: HomeAssistant) -> None:
    other = "number.hall_valve"
    Device(hass)
    sensor(hass, "30.0")
    hass.states.async_set(other, "unavailable")
    both = ((NUMBER, "floor"), (other, "hall"))
    unit = MixingDrives(
        hass,
        tuple(
            MixingOptions(cid, MIXED, MixingDrive.POSITION, entity, complete=True)
            for entity, cid in both
        ),
        tuple(floor(MixingDrive.POSITION, cid) for _entity, cid in both),
        lambda: None,
    )
    stored = {cid: {"entity": entity, "drive": "position", "written": OPEN} for entity, cid in both}
    unit.restore(stored)
    needs = (need(), need(circuit_id="hall"))
    await drive_step(unit, 0.0, needs)
    assert unit.ready(10.0, flow=35.0, hot_water=False) == frozenset({"floor"})


async def test_the_step_writes_x_at_once_and_no_second_one_is_taken_until_it_is_over(
    hass: HomeAssistant,
) -> None:
    device = Device(hass)
    unit = await regulating(hass)
    await drive_step(unit, 10.0, (need(),), flow=35.0, step=STEP)
    assert device.taken == [pytest.approx(X)]
    assert unit.status()[0]["command"] == pytest.approx(X)
    sensor(hass, "26.0")
    for now in range(20, 130, 10):
        assert not ready(unit, float(now))
        await drive_step(unit, float(now), (need(),), flow=40.0)
    assert device.asked == [pytest.approx(X)]  # two minutes: nothing more
    for now in (130.0, 140.0, 150.0, 160.0):
        await drive_step(unit, now, (need(),), flow=48.0)
    assert ready(unit, 170.0, 48.0)
    # 4 K short with warm water: 2.5 / 48 x 4 x 30 = 6.25, held at 5 % a step
    assert X < device.taken[1] <= X + 5.0 + 1e-6


async def test_an_x_whose_write_fails_once_goes_out_at_the_next_step(hass: HomeAssistant) -> None:
    device = Device(hass)
    unit = await regulating(hass)
    device.broken = True
    await drive_step(unit, 10.0, (need(),), flow=35.0, step=STEP)
    assert device.taken == []
    assert unit.status()[0]["drive_failed"] is True
    device.broken = False
    await drive_step(unit, 20.0, (need(),), flow=39.0)  # the water already rises: X stays
    assert device.taken == [pytest.approx(X)]
    assert unit.status()[0]["drive_failed"] is False
    sensor(hass, "26.0")
    for now in range(30, 130, 10):
        await drive_step(unit, float(now), (need(),), flow=45.0)
    assert len(device.asked) == 2  # its clock ran from the step: nothing else till then


async def test_an_x_that_never_goes_out_is_dropped_after_two_minutes_and_today_s_loop_goes_on(
    hass: HomeAssistant,
) -> None:
    """Asked for at every step until they are over. Then the valve, back at last, is moved from
    where it stands by the loop's own bounded move, and neither rule after X applies: 4 K short in
    hot water, it opens as today."""
    device = Device(hass)
    unit = await regulating(hass)
    device.broken = True
    for now in range(10, 130, 10):
        kw = {"step": STEP} if now == 10 else {}
        await drive_step(unit, float(now), (need(),), flow=35.0, **kw)
    assert device.asked == pytest.approx([X] * 12)
    sensor(hass, "31.0")  # 1 K too warm: at most 2.5 x 1 and a little
    for now in range(130, 220, 10):
        await drive_step(unit, float(now), (need(),), flow=48.0)
    device.broken = False
    await drive_step(unit, 220.0, (need(),), flow=48.0)
    assert len(device.taken) == 1
    assert OPEN - 4.0 <= device.taken[0] <= OPEN
    sensor(hass, "27.0")
    for now in (250.0, 280.0):
        await drive_step(unit, now, (need(),), flow=48.0, hot_water=True)
    assert device.taken[0] < device.taken[-1]


async def test_a_step_changes_nothing_for_a_controllers_target(hass: HomeAssistant) -> None:
    device = Device(hass, TARGET, 45.0)
    hass.states.async_set(
        TARGET, "45.0", {"min": 10, "max": 60, "step": 0.5, "unit_of_measurement": "°C"}
    )
    sensor(hass, "30.0")
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await drive_step(unit, 0.0, (need(),))
    await drive_step(unit, 10.0, (need(),), flow=35.0, step=STEP, hot_water=True)
    assert device.asked == [30.0]


# --- the whole path ------------------------------------------------------------------------------

G = 25.0


class House:
    """The floor heats behind its valve (30 °C, the boiler at 35), the radiators idle on a cold
    day: when they call, their curve wants some 51 °C. The mixed water's sensor and the valve are
    the tests'."""

    def __init__(self, rig: Rig, writes: list[tuple[str, Any]]) -> None:
        self.rig, self.writes = rig, writes

    @property
    def positions(self) -> list[float]:
        return [value for entity, value in self.writes if entity == VALVE]

    @property
    def setpoint(self) -> float:
        return self.rig.gateway.setpoints()[-1]

    def radiators(self, call: bool = True) -> None:
        self.rig.zones.set(
            "living",
            hvac_action="heating" if call else "idle",
            valve_open_percent=60 if call else 0,
            on_percent=0.6 if call else 0.0,
        )

    def x(self, position: float, flow: float = 35.0) -> float:
        """X from the setpoint the gateway got, the one before 35 °C."""
        return position * (min(flow, 38.0) - G) / (self.setpoint - G)

    async def ramp(self, seconds: float = 300.0) -> None:
        """The radiators call: 1 K a minute from 35 °C, and the valve never wider."""
        before = self.positions[-1]
        self.radiators()
        for elapsed in range(10, int(seconds) + 1, 10):
            await self.rig.advance(10)
            assert self.setpoint <= 35.0 + elapsed / 60.0 + 0.5, elapsed
        assert self.setpoint >= 35.0 + seconds / 60.0 - 1.5  # it does rise
        assert self.positions[-1] <= before


async def heats(
    rig: Rig,
    drive: str = "position",
    boiler: dict[str, Any] | None = None,
    second: dict[str, Any] | None = None,
) -> House:
    """Control on until the floor's valve stands at some 40 % with the mixed water at 30 °C."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass, "20.0")
    house = House(rig, writes)
    house.radiators(False)
    rig.outdoor = -10.0
    options = mixing_options(rig, drive)
    options["boiler"] |= boiler or {}
    options["circuits"] += [second] if second else []
    await set_up(rig, add_entry(rig, options))
    _w41_keep_reporting(rig)  # the mixed water's sensor reports at every tick, as the boiler's do
    await rig.switch(True)
    await rig.advance(570, 30)
    mixed(rig, "30.0")
    await rig.advance(60, 30)
    assert house.setpoint == 35.0
    if drive == "position":
        assert 30 <= house.positions[-1] <= 60
    return house


async def test_the_setpoint_and_x_go_out_in_the_same_step_and_nothing_moves_for_two_minutes(
    rig: Rig,
) -> None:
    house = await heats(rig)
    before, count = house.positions[-1], len(house.positions)
    house.radiators()
    await rig.advance(10)
    assert house.setpoint > 45.0  # 2 K under the curve, not 35.2 by the ramp
    assert "ramp" in rig.state("sensor", "control_state").attributes["reasons"]
    assert house.positions[count:] == [pytest.approx(house.x(before), abs=1.0)]
    assert mixing_state(rig)["state"] == "regulating"
    for k in range(10):
        rig.flow = min(48.0, 36.0 + 2.0 * k)
        mixed(rig, ("27.0", "34.0", "30.0")[k % 3])
        await rig.advance(10)
    assert len(house.positions) == count + 1
    mixed(rig, "27.0")
    await rig.advance(120)
    after = house.positions[count:]
    assert after[1] > after[0]  # the loop goes on, by 5 % at most
    assert all(b - a <= 6 for a, b in pairwise(after))
    assert mixing_state(rig)["safety"] is None


def flow_reads(state: str, unit: str) -> Callable[[Rig], None]:
    def show(rig: Rig) -> None:
        rig.flow_reported = False
        rig.hass.states.async_set(
            rig.boiler.entity(Signal.FLOW), state, {"unit_of_measurement": unit}
        )

    return show


def flow_is(value: float) -> Callable[[Rig], None]:
    def show(rig: Rig) -> None:
        rig.flow = value

    return show


@pytest.mark.parametrize(
    ("shown", "counted"),
    [
        (flow_is(29.0), 31.0),  # 1 K under the mixed water; counted as the target + 1 K
        (flow_reads("95", "°F"), 35.0),
        (flow_is(47.0), 38.0),  # stuck a little under the new setpoint: 35 + 3 K
    ],
    ids=["cool", "fahrenheit", "stuck_under"],
)
async def test_x_by_what_the_boiler_s_sensor_reads(
    rig: Rig, shown: Callable[[Rig], None], counted: float
) -> None:
    house = await heats(rig)
    before = house.positions[-1]
    shown(rig)
    house.radiators()
    await rig.advance(10)
    assert house.setpoint > 48.0
    assert house.positions[-1] == pytest.approx(house.x(before, counted), abs=1.0)
    assert house.positions[-1] < before


@pytest.mark.parametrize(
    "shown",
    [flow_is(28.0), flow_is(48.8), flow_is(60.0), flow_reads("140", "°F")],
    ids=["cooler_than_the_mixed_water", "at_the_radiators_water", "after_hot_water", "fahrenheit"],
)
async def test_a_reading_that_leaves_x_nothing_to_do_or_contradicts_keeps_the_ramp(
    rig: Rig, shown: Callable[[Rig], None]
) -> None:
    house = await heats(rig)
    shown(rig)
    await house.ramp()


@pytest.mark.parametrize("state", ["unavailable", "nan", "unknown", "35 warm"])
async def test_without_the_boiler_s_reading_nothing_is_written_and_the_step_comes_with_it(
    rig: Rig, state: str
) -> None:
    house = await heats(rig)
    before = house.positions[-1]
    flow_reads(state, "°C")(rig)
    calls, count = len(rig.gateway.calls), len(house.positions)
    house.radiators()
    await rig.advance(60)
    assert rig.gateway.calls[calls:] == []
    assert house.positions[count:] == []
    rig.flow_reported = True
    await rig.advance(10)
    assert house.setpoint > 48.0
    assert house.positions[-1] == pytest.approx(house.x(before), abs=1.0)


async def test_the_boiler_s_reading_lost_inside_the_two_minutes_opens_nothing(rig: Rig) -> None:
    house = await heats(rig)
    house.radiators()
    await rig.advance(10)
    x = house.positions[-1]
    rig.flow = None
    await rig.advance(80)
    assert house.positions[-1] == x
    rig.flow = 45.0
    await rig.advance(20)
    assert house.positions[-1] == x


@pytest.mark.parametrize("state", ["unavailable", "nan", "unknown"])
async def test_the_mixed_water_lost_at_the_call_closes_the_valve_and_keeps_the_ramp(
    rig: Rig, state: str
) -> None:
    house = await heats(rig)
    mixed(rig, state)
    house.radiators()
    await rig.advance(10)
    assert house.positions[-1] == 0
    assert mixing_state(rig)["safety"] == "sensor_lost"
    await rig.advance(20)
    assert house.setpoint < 37.0
    assert rig.state("binary_sensor", "alarm_mixed_sensor_lost").state == "on"


async def test_a_valve_unavailable_with_no_write_due_keeps_the_ramp(rig: Rig) -> None:
    house = await heats(rig)
    rig.hass.states.async_set(VALVE, "unavailable", {"supported_features": 15})
    await house.ramp(120)


async def test_beside_a_controller_that_takes_a_target_the_ramp_stays(rig: Rig) -> None:
    house = await heats(rig, "target")
    count = len(house.writes)
    house.radiators()
    for elapsed in range(10, 310, 10):
        await rig.advance(10)
        assert house.setpoint <= 35.0 + elapsed / 60.0 + 0.5
    assert house.setpoint > 38.0
    assert {value for entity, value in house.writes[count:] if entity == TARGET} <= {30.0}


async def test_beside_two_valves_one_run_through_its_controllers_target_the_ramp_stays(
    rig: Rig,
) -> None:
    """The second circuit, behind a controller that takes a target, does not even call."""
    rig.zones.add("hall", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    second = {
        "id": "hall",
        "control": "mixing_valve",
        "max_flow": 40.0,
        "flow_entity": "sensor.hall_mixed",
        "mixing_target": "fixed",
        "mixing_temperature": 30.0,
        "mixing_drive": "target",
        "mixing_target_entity": TARGET,
        "zones": [rig.zones.entities["hall"]],
    }
    plain = rig.advance

    async def advance(seconds: float, step: float = 10.0) -> None:
        """Its sensor reports at every tick too."""
        rig.hass.states.async_set("sensor.hall_mixed", "29.0", {"unit_of_measurement": "°C"})
        await plain(seconds, step)

    rig.advance = advance  # type: ignore[method-assign]
    rig.hass.states.async_set("sensor.hall_mixed", "29.0", {"unit_of_measurement": "°C"})
    house = await heats(rig, second=second)
    states = rig.state("sensor", "control_state").attributes["mixing_circuits"]
    assert [(c["drive"], c["safety"]) for c in states] == [("position", None), ("target", None)]
    await house.ramp()


@pytest.mark.parametrize("at_fault", ["the_valve", "the_setpoint"])
async def test_a_write_that_fails_in_that_step_never_leaves_a_wider_valve(
    rig: Rig, at_fault: str
) -> None:
    """The valve's: X goes out at the next step. The setpoint's: the valve has X all the same."""
    house = await heats(rig)
    before = house.positions[-1]
    domain, service = {
        "the_valve": ("valve", "set_valve_position"),
        "the_setpoint": ("opentherm_gw", "set_control_setpoint"),
    }[at_fault]
    plain = rig.hass.services.async_services_internal()[domain][service].job.target
    failed: list[ServiceCall] = []

    async def fail(call: ServiceCall) -> None:
        failed.append(call)
        raise HomeAssistantError("no answer")

    rig.hass.services.async_register(domain, service, fail)
    house.radiators()
    await rig.advance(10)
    assert failed
    rig.hass.services.async_register(domain, service, plain)
    if at_fault == "the_valve":
        assert house.positions[-1] == before
        assert mixing_state(rig)["drive_failed"] is True
        await rig.advance(10)
    else:
        assert house.positions[-1] < before
        await rig.advance(60)
    assert house.setpoint > 48.0
    assert house.positions[-1] < before * 13 / 23 + 1.0
    assert mixing_state(rig)["drive_failed"] is False
    assert max(house.positions[-2:]) <= before


# --- hot water -----------------------------------------------------------------------------------


@pytest.mark.parametrize("priority", [True, False])
@pytest.mark.parametrize(("ago", "at_once"), [(0, False), (100, False), (140, True)])
async def test_hot_water_now_or_in_the_last_two_minutes_keeps_the_ramp(
    rig: Rig, ago: int, at_once: bool, priority: bool
) -> None:
    """Any hot water, also one that takes no heat from the rooms: its heat still comes through the
    pipes."""
    house = await heats(rig, boiler={"dhw_priority": priority})
    rig.dhw = True
    await rig.advance(60)
    if ago:
        rig.dhw = False
        await rig.advance(ago)
    if at_once:
        house.radiators()
        await rig.advance(10)
        assert house.setpoint > 48.0
        assert house.positions[-1] < 30
    else:
        await house.ramp(60 if ago else 180)


async def test_hot_water_not_known_counts_as_none(rig: Rig) -> None:
    house = await heats(rig)
    rig.dhw = None  # type: ignore[assignment]
    await rig.advance(20)
    house.radiators()
    await rig.advance(10)
    assert house.setpoint > 48.0


async def test_hot_water_no_longer_known_after_x_leaves_the_loop_as_it_is(rig: Rig) -> None:
    """Nobody can tell whether hot water is made: once X's two minutes are over, the valve opens
    where the floor's water is too cool."""
    house = await heats(rig)
    house.radiators()
    await rig.advance(60)
    x = house.positions[-1]
    rig.dhw = None  # type: ignore[assignment]
    mixed(rig, "24.0")
    await rig.advance(120)
    assert house.positions[-1] > x


@pytest.mark.parametrize(
    ("ago", "mixed_water", "at_once"),
    [
        (100, "30.0", False),  # inside the two minutes
        (100, "27.0", False),
        (140, "30.0", False),  # after them: the reading contradicts the mixed water
        (140, "27.0", True),  # the mixed water is as cold: X counts it as the target + 1 K
    ],
)
async def test_the_boiler_s_water_reading_low_after_hot_water(
    rig: Rig, ago: int, mixed_water: str, at_once: bool
) -> None:
    house = await heats(rig)
    rig.dhw = True
    await rig.advance(60)
    rig.dhw = False
    rig.flow = 27.0
    await rig.advance(ago - 10)
    mixed(rig, mixed_water)
    await rig.advance(10)
    if not at_once:
        house.radiators()
        await rig.advance(10)
        assert house.setpoint < 36.0
        return
    before = house.positions[-1]
    house.radiators()
    await rig.advance(10)
    assert house.setpoint > 48.0
    assert house.positions[-1] == pytest.approx(house.x(before, 31.0), abs=1.0)


@pytest.mark.parametrize("priority", [True, False])
async def test_in_hot_water_with_priority_the_valve_only_closes_until_two_minutes_after(
    rig: Rig, priority: bool
) -> None:
    """Hot water begins a minute after the call and lasts five: no heat comes and the mixed water
    falls to 24 °C. With priority the valve stands until two minutes after it, then opens; a tank
    charged beside the heating leaves the loop as today, which opens once X's minutes are over."""
    house = await heats(rig, boiler={"dhw_priority": priority})
    house.radiators()
    await rig.advance(60)
    x = house.positions[-1]
    rig.dhw = True
    mixed(rig, "24.0")
    await rig.advance(300)
    assert (house.positions[-1] == x) is priority
    if not priority:
        return
    rig.dhw = False
    await rig.advance(100)
    assert house.positions[-1] == x  # its heat still comes through the pipes
    await rig.advance(80)
    assert x < house.positions[-1] <= x + 15


async def test_in_hot_water_too_warm_mixed_water_still_closes_the_valve(rig: Rig) -> None:
    house = await heats(rig)
    house.radiators()
    await rig.advance(150)
    x = house.positions[-1]
    rig.dhw = True
    mixed(rig, "35.0")
    await rig.advance(40)
    assert house.positions[-1] < x


async def test_hot_water_with_no_step_before_leaves_the_loop_as_today(rig: Rig) -> None:
    house = await heats(rig)
    before = house.positions[-1]
    rig.dhw = True
    mixed(rig, "24.0")
    await rig.advance(120)
    assert house.positions[-1] > before


# --- VT's delay, a restart, the ends -------------------------------------------------------------


async def test_x_stands_through_vt_s_delay_and_two_minutes_of_heating_more(rig: Rig) -> None:
    """VT's helper is off and VT waits 10 minutes: the valve closes to X in the step of the call,
    the boiler still off, and moves again only two minutes after the boiler may heat."""
    house = await heats(rig)
    before = house.positions[-1]
    rig.zones.set_helper("off")
    await rig.advance(200)
    assert heating_on(rig) is False
    house.radiators()
    await vt_waits(rig, 600)
    await rig.advance(10)
    assert heating_on(rig) is False
    x = house.positions[-1]
    assert x < before
    mixed(rig, "24.0")
    await rig.advance(590)
    assert house.positions[-1] == x
    rig.zones.set_helper("on")
    await rig.advance(100)
    assert heating_on(rig) is True
    assert house.positions[-1] == x
    await rig.advance(80)
    assert house.positions[-1] > x


async def test_control_off_inside_the_two_minutes_closes_the_valve_and_nothing_goes_on(
    rig: Rig,
) -> None:
    house = await heats(rig)
    house.radiators()
    await rig.advance(30)
    await rig.switch(False)
    await rig.advance(10)
    assert house.positions[-1] == 0
    count = len(house.positions)
    await rig.advance(180)
    assert len(house.positions) == count


async def test_too_hot_inside_the_two_minutes_closes_the_valve_after_its_minute(rig: Rig) -> None:
    house = await heats(rig)
    house.radiators()
    await rig.advance(10)
    mixed(rig, "43.0")  # the floor's highest is 40 °C
    await rig.advance(80)
    assert house.positions[-1] == 0
    assert mixing_state(rig)["safety"] == "too_hot"
    assert rig.state("binary_sensor", "alarm_mixed_water_too_hot").state == "on"
    assert mixing_state(rig)["valve_not_closing"] is False


async def test_a_restart_inside_the_two_minutes_is_a_new_start_from_closed(rig: Rig) -> None:
    """The first setpoint is the target itself, no step: the valve opens from closed as today."""
    house = await heats(rig)
    house.radiators()
    await rig.advance(30)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert house.positions[-1] == 0  # handed back closed
    count = len(house.positions)
    mixed(rig, "24.0")
    rig.dhw = True  # and no rule of the run before holds it closed
    await rig.advance(180)
    opened = house.positions[count:]
    assert opened
    assert opened[-1] > 0
    assert all(b - a <= 6 for a, b in pairwise([0, *opened]))
