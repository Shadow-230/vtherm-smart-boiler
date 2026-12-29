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
from custom_components.vtherm_smart_boiler.core.mixing import MixingCircuit, WaterStep
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.mixing_drive import MixingDrives

from .harness import BOILER_ENTITIES
from .test_control import (  # the rig fixture comes with them
    SIGNALS,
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
from .test_mixing_drive import drives, floor, need, sensor, writes_of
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
    Once its cause is over the valve opens from X as today, with X taken a minute ago: its two
    minutes do not go on. W58: that is without hot water, which now lets nothing open."""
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
        await drive_step(unit, now, (need(),), flow=48.0)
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
    where it stands by the loop's own bounded move, and neither rule after X applies: 4 K short, it
    opens as today. W58: that is without hot water, which now lets nothing open."""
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
        await drive_step(unit, now, (need(),), flow=48.0)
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
    signals: tuple[Signal, ...] | None = None,
    setpoint: float = 35.0,
) -> House:
    """Control on until the floor's valve stands at some 40 % with the mixed water at 30 °C.
    ``signals``: the boiler's signals mapped, where not the rig's own; ``setpoint``: the boiler's
    water the circuits ask for (the highest need)."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass, "20.0")
    house = House(rig, writes)
    house.radiators(False)
    rig.outdoor = -10.0
    options = mixing_options(rig, drive)
    options["boiler"] |= boiler or {}
    options["circuits"] += [second] if second else []
    if signals is not None:
        options["signals"] = {s.value: BOILER_ENTITIES[s] for s in signals}
    await set_up(rig, add_entry(rig, options))
    _w41_keep_reporting(rig)  # the mixed water's sensor reports at every tick, as the boiler's do
    await rig.switch(True)
    await rig.advance(570, 30)
    mixed(rig, "30.0")
    await rig.advance(60, 30)
    assert house.setpoint == setpoint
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


async def test_hot_water_with_no_step_before_lets_nothing_open(rig: Rig) -> None:
    """W58 (R1): with no step of the setpoint before, hot water too holds the valve back; the
    floor's water cools and nothing opens."""
    house = await heats(rig)
    count = len(house.positions)
    rig.dhw = True
    mixed(rig, "24.0")
    await rig.advance(120)
    assert house.positions[count:] == []  # no write at all: the valve stands where it was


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
    await rig.advance(180)
    opened = house.positions[count:]
    assert opened
    assert opened[-1] > 0
    assert all(b - a <= 6 for a, b in pairwise([0, *opened]))


# =================================================================================================
# W58, the rest: a calmer valve in hot water, and in water that runs too warm
# (docs/en/development/plans/plan-w58-calm-valve.md). Written from the plan: R1 in hot water the
# valve only closes; R2 and it stands no wider than the limit of the boiler's measured water; R3
# after hot water it opens more quickly for 10 minutes; R4 hot water is believed for 20 minutes
# (and the 2 minutes of its tail), then the valve may open up to 1.5 times the limit, and after 2
# hours it is free; R5 from 3 K too warm the valve closes in proportion. The floor's target is
# 30 °C, its highest 40 °C; the boiler's setpoint for it 35 °C.
# =================================================================================================

HOT = 70.0  # the boiler's water in a charge of hot water
LIMIT = 29.9  # a wide-open valve at that water: 100 x (6 / (70 - 30 + 5)) ** 0.6
WIDER = 44.8  # 1.5 times it
CHARGE = "24.0"  # the floor's water cooling while no heat comes: 6 K short
BELIEVED_S = 1320  # 20 minutes and the 2 minutes of the tail
MOST_S = 7200  # 2 hours

# --- the drives alone ----------------------------------------------------------------------------


async def told_step(unit: MixingDrives, now: float, **kw: Any) -> None:
    """A step in hot water that is believed, the boiler's water at 70 °C, its setpoint 35 °C."""
    kw = {"flow": HOT, "setpoint": 35.0, "hot_water": True, "hot_water_believed": True} | kw
    await drive_step(unit, now, (need(),), **kw)


async def kept_at(hass: HomeAssistant, written: float, **kw: Any) -> tuple[Device, MixingDrives]:
    """A valve the plugin last wrote at ``written`` %, the mixed water at the floor's 30 °C."""
    device = Device(hass, shown=written)
    sensor(hass, "30.0")
    unit = drives(hass, MixingDrive.POSITION, NUMBER)
    unit.restore({"floor": {"entity": NUMBER, "drive": "position", "written": written}})
    await drive_step(unit, 0.0, (need(),), **kw)
    return device, unit


async def test_the_drive_writes_the_limit_of_the_boiler_s_water_once_and_no_more(
    hass: HomeAssistant,
) -> None:
    device = Device(hass)
    unit = await regulating(hass)
    await told_step(unit, 30.0)
    assert device.taken == [pytest.approx(LIMIT, abs=0.15)]
    for now in range(60, 900, 30):
        await told_step(unit, float(now))
    assert len(device.taken) == 1  # the limit is worked out anew at each step: it stands


@pytest.mark.parametrize("written", [60.0, 100.0])
async def test_a_valve_left_wide_open_by_an_unclean_restart_is_closed_to_the_limit(
    hass: HomeAssistant, written: float
) -> None:
    device, unit = await kept_at(hass, written)
    await told_step(unit, 30.0)
    assert device.taken == [pytest.approx(LIMIT, abs=0.15)]


async def test_a_valve_stored_under_the_limit_is_left_where_it_stood(hass: HomeAssistant) -> None:
    """After an unclean restart: it holds where it was written, which is no wider than the limit."""
    device, unit = await kept_at(hass, 25.8)
    for now in (30.0, 60.0, 90.0):
        await told_step(unit, now)
    assert device.taken == []


async def test_a_valve_not_told_by_the_clock_opens_up_to_one_and_a_half_times_the_limit(
    hass: HomeAssistant,
) -> None:
    device = Device(hass)
    unit = await regulating(hass)
    await told_step(unit, 30.0)
    sensor(hass, CHARGE)
    for k in range(60):  # half an hour, the water 6 K short
        await told_step(unit, 60.0 + 30.0 * k, hot_water_believed=False)
    assert all(b - a <= 5.0 + 1e-6 for a, b in pairwise(device.taken))
    assert max(device.taken) > LIMIT + 5.0
    assert max(device.taken) <= WIDER + 0.15
    assert device.taken[-1] == pytest.approx(WIDER, abs=0.15)


async def test_a_valve_wider_than_one_and_a_half_times_the_limit_is_closed_to_it_at_once(
    hass: HomeAssistant,
) -> None:
    device, unit = await kept_at(hass, 60.0)
    await told_step(unit, 30.0, hot_water_believed=False)
    assert device.taken == [pytest.approx(WIDER, abs=0.15)]  # by over 20 %: no 20 % bound


@pytest.mark.parametrize("setpoint", [None, float("nan"), float("inf"), -float("inf")])
async def test_with_no_setpoint_to_go_by_no_limit_is_set_while_told_and_nothing_opens(
    hass: HomeAssistant, setpoint: float | None
) -> None:
    """Not a finite number: the valve is held back all the same, by R1, and still closes."""
    device = Device(hass)
    unit = await regulating(hass)
    sensor(hass, CHARGE)
    for now in (30.0, 60.0, 90.0, 120.0):
        await told_step(unit, now, setpoint=setpoint)
    assert device.taken == []
    sensor(hass, "32.0")
    await told_step(unit, 150.0, setpoint=setpoint)
    assert device.taken
    assert device.taken[-1] < OPEN


@pytest.mark.parametrize("setpoint", [None, float("nan")])
async def test_with_no_setpoint_the_limit_after_the_belief_is_the_same(
    hass: HomeAssistant, setpoint: float | None
) -> None:
    device, unit = await kept_at(hass, 60.0)
    await told_step(unit, 30.0, hot_water_believed=False, setpoint=setpoint)
    assert device.taken == [pytest.approx(WIDER, abs=0.15)]


@pytest.mark.parametrize("flow", [None, float("nan"), float("inf")])
@pytest.mark.parametrize("believed", [True, False])
async def test_without_the_boiler_s_water_in_hot_water_the_valve_never_opens_blindly(
    hass: HomeAssistant, flow: float | None, believed: bool
) -> None:
    device = Device(hass)
    unit = await regulating(hass)
    sensor(hass, CHARGE)
    for now in (30.0, 60.0, 90.0, 120.0, 600.0, 1500.0):
        await told_step(unit, now, flow=flow, hot_water_believed=believed)
    assert device.taken == []  # not opened, nor narrowed: no limit without the water
    sensor(hass, "32.0")
    await told_step(unit, 1530.0, flow=flow, hot_water_believed=believed)
    assert device.taken
    assert device.taken[-1] < OPEN  # too warm: still closes


async def test_two_valves_each_stand_at_the_limit_of_their_own_target(
    hass: HomeAssistant,
) -> None:
    """One mark of hot water for the house; each circuit its own target, so its own limit."""
    entities = {"floor": NUMBER, "hall": "number.hall_valve"}
    log: list[tuple[str, float]] = []
    attributes = {"min": 0, "max": 100, "step": 0.1, "unit_of_measurement": "%"}
    for entity in entities.values():
        hass.states.async_set(entity, str(OPEN), attributes)

    async def set_value(call: ServiceCall) -> None:
        log.append((call.data["entity_id"], call.data["value"]))
        hass.states.async_set(call.data["entity_id"], str(call.data["value"]), attributes)

    hass.services.async_register("number", "set_value", set_value)
    sensor(hass, "30.0")
    hass.states.async_set("sensor.hall_mixed", "40.0", {"unit_of_measurement": "°C"})
    hall = MixingCircuit("hall", maximum=50.0, fixed=40.0, drive=MixingDrive.POSITION)
    unit = MixingDrives(
        hass,
        (
            MixingOptions("floor", MIXED, MixingDrive.POSITION, NUMBER, complete=True),
            MixingOptions(
                "hall",
                "sensor.hall_mixed",
                MixingDrive.POSITION,
                "number.hall_valve",
                complete=True,
            ),
        ),
        (floor(MixingDrive.POSITION), hall),
        lambda: None,
    )
    unit.restore(
        {cid: {"entity": e, "drive": "position", "written": OPEN} for cid, e in entities.items()}
    )
    needs = (need(), need(40.0, circuit_id="hall"))
    await drive_step(
        unit, 30.0, needs, flow=HOT, setpoint=45.0, hot_water=True, hot_water_believed=True
    )
    written = dict(log)
    assert written[NUMBER] == pytest.approx(LIMIT, abs=0.15)  # 100 x (6 / 45) ** 0.6
    assert written["number.hall_valve"] == pytest.approx(34.7, abs=0.15)  # 100 x (6 / 35) ** 0.6


@pytest.mark.parametrize("believed", [True, False])
async def test_without_priority_or_hot_water_declared_the_valve_is_the_plain_loop(
    hass: HomeAssistant, believed: bool
) -> None:
    """The plugin gives the valves ``hot_water=False``: R1 to R4 do nothing, whatever the rest
    says (the setpoint, the water at 70 °C, the belief): the writes are those of a call without
    them."""

    async def run(**kw: Any) -> list[float]:
        device = Device(hass)
        unit = await regulating(hass)
        sensor(hass, CHARGE)
        for now in range(30, 600, 30):
            await drive_step(unit, float(now), (need(),), **kw)
        return list(device.taken)

    plain = await run()
    assert plain
    assert max(plain) > OPEN
    sensor(hass, "30.0")
    marked = await run(flow=HOT, setpoint=35.0, hot_water=False, hot_water_believed=believed)
    assert marked == plain


async def test_drive_a_is_written_byte_for_byte_as_before_whatever_hot_water_says(
    hass: HomeAssistant,
) -> None:
    writes = writes_of(hass)

    async def run(**kw: Any) -> tuple[list[tuple[str, Any]], dict[str, Any]]:
        writes.clear()
        hass.states.async_set(
            TARGET, "45.0", {"min": 10, "max": 60, "step": 0.5, "unit_of_measurement": "°C"}
        )
        unit = drives(hass, MixingDrive.TARGET, TARGET)
        for now in range(0, 1800, 30):
            sensor(hass, "30.0" if now < 900 else CHARGE)
            await drive_step(unit, float(now), (need(),), **kw)
        return list(writes), dict(unit.status()[0])

    plain, plain_status = await run()
    assert plain
    for believed in (True, False):
        found, status = await run(
            flow=HOT, setpoint=35.0, hot_water=True, hot_water_believed=believed
        )
        assert found == plain
        assert status == plain_status
        assert status.get("rule") is None


# --- the rule that holds the valve ---------------------------------------------------------------


def rule(unit: MixingDrives) -> Any:
    return unit.status()[0]["rule"]


async def test_the_rule_is_none_where_no_loop_holds_the_valve(hass: HomeAssistant) -> None:
    """Closed (no claim, or for safety), held with the boiler off, handed back."""
    Device(hass)
    unit = await regulating(hass)
    assert rule(unit) == "loop"
    await drive_step(unit, 30.0, (need(),), heating=False)
    assert rule(unit) is None  # held
    await drive_step(unit, 60.0, (need(claims=False),))
    assert rule(unit) is None  # no claim: closed
    await drive_step(unit, 90.0, (need(),))
    assert rule(unit) == "loop"
    sensor(hass, "unavailable")
    await drive_step(unit, 120.0, (need(),))
    assert rule(unit) is None  # closed for safety
    sensor(hass, "30.0")
    await drive_step(unit, 150.0, (need(),), controlling=False)
    assert rule(unit) is None  # handed back


async def test_the_rule_is_worked_out_at_every_step_a_loop_step_or_not(hass: HomeAssistant) -> None:
    Device(hass)
    unit = await regulating(hass)  # a loop step at 0 s
    assert rule(unit) == "loop"
    await told_step(unit, 10.0, flow=36.0)  # not a loop step: told, no limit at that water
    assert rule(unit) == "hot_water"
    await told_step(unit, 20.0)  # still none: the valve (46 %) stands wider than the limit
    assert rule(unit) == "hot_water_limit"
    await told_step(unit, 30.0)  # the loop step writes the limit
    assert rule(unit) == "hot_water_limit"
    await told_step(unit, 40.0, flow=36.0)
    assert rule(unit) == "hot_water"


async def test_the_limit_holds_the_valve_that_stands_wider_between_two_loop_steps(
    hass: HomeAssistant,
) -> None:
    """The target falls at a step that is no loop step: the valve stands wider than the new
    limit until the next one, and the rule still says the limit holds it."""
    device = Device(hass)
    unit = await regulating(hass)
    await told_step(unit, 30.0)
    assert rule(unit) == "hot_water_limit"
    written = len(device.taken)
    await drive_step(
        unit, 40.0, (need(25.0),), flow=HOT, setpoint=30.0, hot_water=True, hot_water_believed=True
    )
    assert rule(unit) == "hot_water_limit"
    assert len(device.taken) == written  # nothing written between two loop steps


async def test_the_rule_after_the_belief_is_the_limit_where_the_valve_is_at_it(
    hass: HomeAssistant,
) -> None:
    device, unit = await kept_at(hass, 60.0)
    await told_step(unit, 30.0, hot_water_believed=False)
    assert device.taken[-1] == pytest.approx(WIDER, abs=0.15)
    assert rule(unit) == "hot_water_limit"  # at 1.5 times the limit


@pytest.mark.parametrize("believed", [True, False])
async def test_the_rule_hot_water_holds_where_hot_water_lasts_and_the_water_is_not_known(
    hass: HomeAssistant, believed: bool
) -> None:
    Device(hass)
    unit = await regulating(hass)
    for now, flow in ((30.0, None), (60.0, float("nan"))):
        await told_step(unit, now, flow=flow, hot_water_believed=believed)
        assert rule(unit) == "hot_water"


async def test_the_rule_step_wins_over_the_limit_and_the_belief(hass: HomeAssistant) -> None:
    Device(hass)
    unit = await regulating(hass)
    await drive_step(unit, 10.0, (need(),), flow=35.0, step=STEP)
    assert rule(unit) == "step"
    await told_step(unit, 20.0)
    assert rule(unit) == "step"
    await told_step(unit, 30.0, hot_water_believed=False)
    assert rule(unit) == "step"
    for now in range(40, 130, 10):
        await told_step(unit, float(now))
        assert rule(unit) == "step"
    for now in range(130, 200, 10):  # X's 2 minutes are over: told, and X (20 %) is under the limit
        await told_step(unit, float(now))
    assert rule(unit) == "hot_water"


async def test_the_rule_hot_water_wins_over_the_proportion(hass: HomeAssistant) -> None:
    Device(hass)
    unit = await regulating(hass)
    sensor(hass, "34.0")  # 4 K over the target
    await told_step(unit, 30.0, flow=36.0)
    assert rule(unit) == "hot_water"  # not "proportion": told is the stronger
    await told_step(unit, 60.0, flow=HOT)
    assert rule(unit) == "hot_water"  # the valve closes in proportion, under the limit

    device, other = await kept_at(hass, 46.0)
    sensor(hass, "34.0")
    await told_step(other, 30.0)  # the proportion's step ends at the limit
    assert device.taken[-1] == pytest.approx(LIMIT, abs=0.15)
    assert rule(other) == "hot_water_limit"


@pytest.mark.parametrize(
    ("mixed_water", "expected"),
    [("33.0", "loop"), ("33.1", "proportion"), ("34.0", "proportion"), ("30.0", "loop")],
)
async def test_the_rule_proportion_holds_from_3_k_over_the_target(
    hass: HomeAssistant, mixed_water: str, expected: str
) -> None:
    Device(hass)
    unit = await regulating(hass)
    sensor(hass, mixed_water)
    await drive_step(unit, 30.0, (need(),))
    assert rule(unit) == expected


@pytest.mark.parametrize(
    ("after", "flow", "expected"),
    [
        (30.0, 36.0, "reopening"),  # the 48 s of the first part, for 10 minutes after hot water
        (599.0, 36.0, "reopening"),
        (600.0, 36.0, "loop"),
        (30.0, 33.9, "loop"),  # the boiler's water under its setpoint less 1 K
        (30.0, 34.0, "reopening"),
    ],
)
async def test_the_rule_reopening_holds_for_ten_minutes_after_hot_water(
    hass: HomeAssistant, after: float, flow: float, expected: str
) -> None:
    Device(hass)
    unit = await regulating(hass)
    sensor(hass, CHARGE)
    await told_step(unit, 30.0, flow=36.0)  # the last step with hot water
    await drive_step(unit, 30.0 + after, (need(),), flow=flow, setpoint=35.0)
    assert rule(unit) == expected


async def test_the_rule_is_not_reopening_where_the_water_is_not_short(
    hass: HomeAssistant,
) -> None:
    Device(hass)
    unit = await regulating(hass)
    await told_step(unit, 30.0, flow=36.0)
    await drive_step(unit, 60.0, (need(),), flow=36.0, setpoint=35.0)
    assert rule(unit) == "loop"  # the mixed water is at its target


# --- the whole path: a charge of hot water as the house lives it ---------------------------------

FLAME_SIGNALS = (Signal.FLAME, Signal.FLOW, Signal.OUTDOOR, Signal.CH_ACTIVE)  # no hot-water signal


class Run:
    """A charge of hot water. ``t``: seconds since the first step that saw it, the run's start
    (``begin``); ``marks`` says how many of the valve's writes were there at each ``t``."""

    def __init__(self, house: House, source: str = "signal") -> None:
        self.house, self.rig, self.source = house, house.rig, source
        self.t = 0
        self.marks = {0: len(house.positions)}
        self.calls = len(house.rig.gateway.calls)
        self.zero = 0.0

    def on(self, value: bool | None) -> None:
        """Hot water as its source tells it: the signal, or — where none is mapped — the burner
        on while "heating active" reads off."""
        if self.source == "flame":
            self.rig.flame = bool(value)
        else:
            self.rig.dhw = value  # type: ignore[assignment]

    async def begin(self, flow: float | None = HOT, cooled: str | None = CHARGE) -> None:
        if flow is not None:
            self.rig.flow = flow
        if cooled is not None:
            mixed(self.rig, cooled)
        self.on(True)
        await self.rig.advance(10)
        self.zero = dt_util.utcnow().timestamp()
        self.t = 0
        self.marks = {0: self.marks[0]}

    async def go(self, seconds: int) -> None:
        for _ in range(seconds // 10):
            await self.rig.advance(10)
            self.t += 10
            self.marks[self.t] = len(self.house.positions)

    async def jump(self, seconds: int) -> None:
        """One step, ``seconds`` later: no step between."""
        await self.rig.advance(seconds, seconds)
        self.t += seconds
        self.marks[self.t] = len(self.house.positions)

    def writes(self, start: int, end: int | None = None) -> list[float]:
        stop = len(self.house.positions) if end is None else self.marks[end]
        return self.house.positions[self.marks[start] : stop]

    def clock(self) -> float:
        """Seconds of the clock since the run's start, whatever was done to it."""
        return dt_util.utcnow().timestamp() - self.zero

    def boiler_as_before(self, setpoint: float = 35.0) -> None:
        """What reached the boiler since is what reaches it with no rule at all: the floor's water
        and the excess, the heating on."""
        sent = self.rig.gateway.calls[self.calls :]
        assert {value for kind, value in sent if kind == "setpoint"} <= {setpoint}
        assert {value for kind, value in sent if kind == "ch"} <= {True}
        assert heating_on(self.rig) is True


def flow_in_fahrenheit(rig: Rig, shown: str) -> None:
    """The boiler's water read in °F, reported again at every tick as a live sensor does."""
    plain = rig.live

    def live() -> None:
        plain()
        rig.hass.states.async_set(
            rig.boiler.entity(Signal.FLOW), shown, {"unit_of_measurement": "°F"}
        )

    rig.live = live  # type: ignore[method-assign]
    live()


def narrow(values: list[float]) -> bool:
    """Every write no wider than the limit of the water of a charge (a whole point of leeway: the
    valve takes whole percents)."""
    return max(values, default=0.0) <= LIMIT + 1.0


@pytest.mark.parametrize("shown", ["celsius", "fahrenheit"])
async def test_in_hot_water_the_valve_stands_at_the_limit_and_opens_two_minutes_after_it(
    rig: Rig, shown: str
) -> None:
    house = await heats(rig)
    assert house.positions[-1] > LIMIT + 10.0  # wider than the limit as hot water begins
    run = Run(house)
    if shown == "fahrenheit":
        flow_in_fahrenheit(rig, "158")  # 70 °C
        rig.hass.states.async_set(
            MIXED, "75.2", {"unit_of_measurement": "°F", "device_class": "temperature"}
        )  # 24 °C
        await run.begin(flow=None, cooled=None)
    else:
        await run.begin()
    await run.go(590)
    written = run.writes(0)
    assert written[0] == pytest.approx(LIMIT, abs=1.0)  # the limit, written at once and whole
    assert narrow(written)
    assert run.writes(30) == []  # and nothing after it: the water is 6 K short, nothing opens
    run.boiler_as_before()
    rig.dhw = False
    ended = len(house.positions)
    await rig.advance(100)
    assert house.positions[ended:] == []  # its heat still comes through the pipes
    await rig.advance(80)
    opened = house.positions[ended:]
    assert opened
    assert opened[-1] > LIMIT + 1.0
    assert all(b - a <= 6 for a, b in pairwise([written[-1], *opened]))


async def test_hot_water_is_believed_for_22_minutes_then_the_valve_opens_to_one_and_a_half_limits(
    rig: Rig,
) -> None:
    house = await heats(rig)
    run = Run(house)
    await run.begin()
    await run.go(1200)  # 20 minutes
    assert narrow(run.writes(0))
    assert run.writes(30) == []
    await run.go(120)  # 22 minutes: the last step that is still believed
    assert run.writes(30) == []
    await run.go(30)  # the first loop step after it: the valve opens at that very step
    assert max(run.writes(BELIEVED_S, BELIEVED_S + 30)) > LIMIT + 1.0
    await run.go(270)
    opened = run.writes(BELIEVED_S)
    assert opened
    assert max(opened) > LIMIT + 1.0
    assert max(opened) <= WIDER + 1.0
    run.boiler_as_before()


async def test_a_step_of_the_setpoint_is_still_refused_once_hot_water_is_no_longer_believed(
    rig: Rig,
) -> None:
    house = await heats(rig)
    run = Run(house)
    await run.begin()
    await run.go(1400)
    assert max(run.writes(BELIEVED_S)) > LIMIT + 1.0  # it opens
    house.radiators()  # the radiators call: their curve is far above the setpoint
    for elapsed in range(10, 190, 10):
        await rig.advance(10)
        assert house.setpoint <= 35.0 + elapsed / 60.0 + 0.5, elapsed  # the ramp, never X
    assert house.setpoint > 36.5  # it does rise


async def test_after_two_hours_of_hot_water_the_valve_is_free(rig: Rig) -> None:
    house = await heats(rig)
    run = Run(house)
    await run.begin()
    await run.go(MOST_S)
    assert max(run.writes(0)) <= WIDER + 1.0  # never wider than 1.5 limits in all that time
    await run.go(30)  # the first loop step after the two hours: free at that very step
    assert max(run.writes(MOST_S, MOST_S + 30)) > WIDER + 1.0
    await run.go(570)
    freed = run.writes(MOST_S)
    assert max(freed) > WIDER + 5.0
    run.boiler_as_before()


# --- one run, whatever the signal does ------------------------------------------------------------


@pytest.mark.parametrize("source", ["signal", "flame"])
async def test_a_signal_that_chatters_is_one_run_opening_at_22_minutes_and_free_at_two_hours(
    rig: Rig, source: str
) -> None:
    """On for 4 minutes, off for 100 s, over and over: the pauses are no break. The same where the
    boiler has no hot-water signal mapped: "heating active" stuck off, the burner 4 minutes on and
    100 s off."""
    house = await heats(rig, signals=FLAME_SIGNALS if source == "flame" else None)
    if source == "flame":
        rig.boiler.set(Signal.CH_ACTIVE, False)  # and it stays off
    run = Run(house, source)
    await run.begin()
    while run.t < MOST_S + 300:
        run.on((run.t + 10) % 340 < 240)
        await run.go(10)
    assert narrow(run.writes(0, BELIEVED_S))
    assert run.writes(30, BELIEVED_S) == []  # nothing opens for 22 minutes
    assert max(run.writes(BELIEVED_S, BELIEVED_S + 30)) > LIMIT + 1.0  # then it does, at once
    assert max(run.writes(0, MOST_S)) <= WIDER + 1.0
    assert max(run.writes(MOST_S, MOST_S + 30)) > WIDER + 1.0  # free after two hours, at once
    assert max(run.writes(MOST_S)) > WIDER + 5.0
    run.boiler_as_before()


async def pause(run: Run, seconds: int) -> int:
    """The hot water off for ``seconds`` between two steps that saw it, the next step seeing it
    on again (the steps between see it off). Returns ``t`` just before that step."""
    run.on(False)
    last = (seconds - 10) // 10 * 10
    await run.go(last)
    run.on(True)
    before = run.t
    await run.jump(seconds - last)
    return before


@pytest.mark.parametrize(
    ("seconds", "new_run"), [(119, False), (120, False), (121, True)], ids=["119", "120", "121"]
)
async def test_a_pause_of_up_to_120_seconds_is_no_break_121_begins_a_new_run(
    rig: Rig, seconds: int, new_run: bool
) -> None:
    house = await heats(rig)
    run = Run(house)
    await run.begin()
    await run.go(1250)  # the belief is nearly over
    back = await pause(run, seconds)  # ``back``: just before the step that sees it on again
    await run.go(30)  # the first loop step after the pause
    if new_run:
        # told again: the limit at the first loop step, and nothing opens for 22 minutes
        assert run.writes(back)
        assert narrow(house.positions[-1:])
        assert narrow(run.writes(back))
        await run.go(1190)
        assert narrow(run.writes(back))
        await run.go(300)
        assert max(run.writes(back)) > LIMIT + 1.0
    else:
        assert house.positions[-1] > LIMIT + 1.0  # one run: its 22 minutes are over
        assert all(write > LIMIT + 1.0 for write in run.writes(back))  # and no limit comes


async def test_two_draws_told_by_the_burner_12_hours_apart_hold_the_valve_alike(rig: Rig) -> None:
    """No hot-water signal is mapped: the burner on while "heating active" reads off is the
    draw. The second, half a day later, is a run of its own."""
    house = await heats(rig, signals=FLAME_SIGNALS)
    rig.boiler.set(Signal.CH_ACTIVE, False)
    for _draw in range(2):
        before = house.positions[-1]
        assert before > LIMIT + 10.0
        run = Run(house, "flame")
        await run.begin()
        await run.go(1190)
        written = run.writes(0)
        assert written[0] == pytest.approx(LIMIT, abs=1.0)
        assert narrow(written)
        assert run.writes(30) == []
        run.on(False)
        rig.flow = 35.0
        await rig.advance(300)  # the water is still 6 K short: the valve opens again
        assert house.positions[-1] > LIMIT + 10.0
        mixed(rig, "30.0")
        await rig.advance(12 * 3600, 60)
        mixed(rig, CHARGE)


async def test_a_signal_on_for_over_two_hours_with_the_burner_on_is_no_new_run(rig: Rig) -> None:
    """After two hours the plugin no longer believes the signal and turns to the burner (on, with
    "heating active" off): hot water goes on with no break, so it is the same run, and the valve
    stays free."""
    house = await heats(rig, signals=(*SIGNALS, Signal.CH_ACTIVE))
    rig.boiler.set(Signal.CH_ACTIVE, False)
    run = Run(house)
    await run.begin()
    await run.go(600)
    rig.flame = True
    await run.go(MOST_S + 590 - run.t)
    assert max(run.writes(0, MOST_S)) <= WIDER + 1.0
    assert max(run.writes(MOST_S + 30)) > WIDER + 5.0  # a new run would narrow it at once


@pytest.mark.parametrize(("seconds", "new_run"), [(60, False), (180, True)])
async def test_the_signal_unavailable_for_a_minute_is_no_break_for_three_minutes_it_is(
    rig: Rig, seconds: int, new_run: bool
) -> None:
    house = await heats(rig)
    run = Run(house)
    await run.begin()
    await run.go(600)  # the last step that sees hot water, at 600 s
    run.on(None)  # unavailable
    await run.go(seconds)
    run.on(True)
    if not new_run:
        await run.go(660)  # back at 670: the same run, told to its 22 minutes
        assert run.writes(30) == []
        await run.go(30)  # and it opens at the first loop step after them
        assert max(run.writes(BELIEVED_S, BELIEVED_S + 30)) > LIMIT + 1.0
        return
    assert run.writes(600, 720) == []  # the signal's two minutes of tail: told, held
    assert max(run.writes(720, 750)) > LIMIT + 1.0  # then hot water is over: it opens at once
    await run.go(30)  # back at 790, a new run, told: the limit at the first loop step
    assert house.positions[-1] <= LIMIT + 1.0
    await run.go(1000)
    assert narrow(run.writes(810))
    await run.go(400)  # its 22 minutes were up at 2110
    assert max(run.writes(810)) > LIMIT + 1.0


async def test_a_reload_in_hot_water_begins_the_run_anew_from_closed(rig: Rig) -> None:
    house = await heats(rig)
    run = Run(house)
    await run.begin()
    await run.go(300)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert house.positions[-1] == 0  # handed back closed
    run = Run(house)  # the run begins at the first step after the reload
    await run.begin(flow=None, cooled=None)
    await run.go(1300)
    assert run.writes(0) == []  # the valve starts from closed and stays: told
    await run.go(60)  # the belief ends at 1310 or 1320, by that step; the loop step follows
    opened = run.writes(1300)
    assert opened
    assert 0 < max(opened) <= WIDER + 1.0
    assert all(b - a <= 6 for a, b in pairwise([0, *opened]))


async def steps_after_set_back(rig: Rig, seconds: int) -> None:
    """Control's steps as its timer would run them, 10 s of the clock each, after the clock was
    set back (the test's timers wait for the clock to come round again)."""
    assert rig.entry is not None
    control = rig.entry.runtime_data.control
    for _ in range(seconds // 10):
        state = rig.hass.states.get(MIXED)
        assert state is not None
        rig.hass.states.async_set(MIXED, state.state, state.attributes)
        rig.freezer.tick(10)
        rig.live()
        await control._async_timer(dt_util.utcnow())
        await rig.hass.async_block_till_done(wait_background_tasks=True)


async def test_the_clock_an_hour_forward_begins_a_new_run(rig: Rig) -> None:
    house = await heats(rig)
    run = Run(house)
    await run.begin()
    await run.go(1500)
    assert max(run.writes(BELIEVED_S)) > LIMIT + 1.0
    rig.freezer.tick(3600)
    count = len(house.positions)
    await rig.advance(60)
    assert house.positions[count:]
    assert narrow(house.positions[count:])  # told again: the limit at once
    await rig.advance(1100)
    assert narrow(house.positions[count:])
    await rig.advance(400)
    assert max(house.positions[count:]) > LIMIT + 1.0


async def test_the_clock_an_hour_back_begins_a_new_run(rig: Rig) -> None:
    house = await heats(rig)
    run = Run(house)
    await run.begin()
    await run.go(1500)
    assert max(run.writes(BELIEVED_S)) > LIMIT + 1.0
    rig.freezer.tick(-3600)
    count = len(house.positions)
    await steps_after_set_back(rig, 60)
    assert house.positions[count:]
    assert narrow(house.positions[count:])  # told again: the limit at once
    await steps_after_set_back(rig, 1100)
    assert narrow(house.positions[count:])
    await steps_after_set_back(rig, 400)
    assert max(house.positions[count:]) > LIMIT + 1.0


async def test_the_clock_a_minute_back_tells_hot_water_that_much_longer(rig: Rig) -> None:
    house = await heats(rig)
    run = Run(house)
    await run.begin()
    await run.go(600)
    rig.freezer.tick(-60)
    count = len(house.positions)
    while run.clock() < BELIEVED_S - 10:
        await steps_after_set_back(rig, 10)
    assert narrow(house.positions[count - 1 :])  # by the clock the belief has not ended
    while run.clock() < BELIEVED_S + 60:
        await steps_after_set_back(rig, 10)
    assert max(house.positions[count:]) > LIMIT + 1.0  # not a new run: it opened soon after


# --- what is lost, what is off, what is not a valve of position -------------------------


async def test_the_boiler_s_water_lost_in_hot_water_writes_nothing_and_the_limit_comes_back(
    rig: Rig,
) -> None:
    house = await heats(rig)
    run = Run(house)
    await run.begin(flow=36.0)  # no limit at that water (35 + 5 K): R1 alone holds the valve
    await run.go(120)
    assert run.writes(0) == []
    rig.flow = None  # the boiler's water is not reported
    await run.go(120)
    assert run.writes(120) == []  # no step comes of it: nothing is written, nothing opens
    rig.flow = HOT
    await run.go(60)
    assert house.positions[-1] == pytest.approx(LIMIT, abs=1.0)
    assert narrow(run.writes(240))


@pytest.mark.parametrize("state", ["unavailable", "nan", "unknown", "70 hot"])
async def test_the_boiler_s_water_that_is_no_number_in_hot_water_opens_nothing(
    rig: Rig, state: str
) -> None:
    house = await heats(rig)
    run = Run(house)
    await run.begin(flow=None)
    flow_reads(state, "°C")(rig)
    await run.go(300)
    assert run.writes(0) == []  # no step without the water: the valve stands, it never opens blind


@pytest.mark.parametrize(
    "boiler",
    [{"dhw_priority": False}, {"dhw": "none"}],
    ids=["priority_off", "no_hot_water_declared"],
)
async def test_without_priority_or_with_no_hot_water_declared_the_valve_is_not_held_back(
    rig: Rig, boiler: dict[str, Any]
) -> None:
    """ "Hot water has priority" off (a tank with its own pump), or the boiler declared to make no
    hot water: R1 to R4 do nothing, the loop opens as today, and no limit narrows the valve."""
    house = await heats(rig, boiler=boiler)
    before = house.positions[-1]
    run = Run(house)
    await run.begin()
    await run.go(900)
    written = run.writes(0)
    assert written
    assert min(written) > before
    assert house.positions[-1] >= before + 10.0
    run.boiler_as_before()


async def test_with_no_room_calling_hot_water_writes_nothing_to_the_valve(rig: Rig) -> None:
    house = await heats(rig)
    rig.zones.set("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.advance(900)  # VT does not call: the valve is closed
    assert house.positions[-1] == 0
    run = Run(house)
    await run.begin()
    await run.go(1500)
    assert run.writes(0) == []
    assert mixing_state(rig)["rule"] is None


async def test_drive_a_is_written_as_before_through_a_whole_charge(rig: Rig) -> None:
    """A controller that takes a target: its writes are the target, hot water or not; no rule of
    the valve touches it, and no valve is written."""
    house = await heats(rig, "target")
    count = len(house.writes)
    run = Run(house)
    await run.begin()
    await run.go(1500)
    assert {value for entity, value in house.writes[count:] if entity == TARGET} <= {30.0}
    assert {entity for entity, _value in house.writes[count:]} <= {TARGET}
    assert mixing_state(rig)["command"] == 30.0
    assert mixing_state(rig)["rule"] is None
    run.boiler_as_before()


@pytest.mark.parametrize("hot", [False, True], ids=["no_hot_water", "hot_water"])
async def test_water_well_over_the_target_closes_the_valve_in_proportion(
    rig: Rig, hot: bool
) -> None:
    """4 K over a target of 30 °C (the floor's highest is 40): the more it stands open the bigger
    the step it closes by, 10 % at most — with hot water and without."""
    house = await heats(rig)
    before = house.positions[-1]
    count, calls = len(house.positions), len(rig.gateway.calls)
    if hot:
        rig.dhw = True
        rig.flow = 36.0  # no limit at that water
    mixed(rig, "34.0")
    await rig.advance(150)
    written = house.positions[count:]
    assert len(written) >= 3
    steps = [a - b for a, b in pairwise([before, *written])]
    assert all(step > 0 for step in steps)
    assert steps[0] >= 8.5  # the first step the loop's own
    assert steps[1] >= 8.5  # the second the proportion's: the loop alone would close 1 %
    assert all(step <= 20.5 for step in steps)
    assert {v for k, v in rig.gateway.calls[calls:] if k == "setpoint"} <= {35.0}
    assert mixing_state(rig)["safety"] is None


async def test_the_pace_of_the_reopening_between_the_belief_and_the_end_of_hot_water(
    hass: HomeAssistant,
) -> None:
    """R3 as the plan has it: from minute 22 the quicker reopening (the 48 s: 5 % a step) holds at
    every step at which hot water lasts; not where the boiler's water is under its setpoint less
    1 K. The one place to turn round if the owner chooses "only after hot water"."""
    quick = Device(hass)
    unit = await regulating(hass)
    await told_step(unit, 30.0)
    sensor(hass, CHARGE)
    for k in range(3):
        await told_step(unit, 60.0 + 30.0 * k, hot_water_believed=False)
    assert quick.taken[1:] == [
        pytest.approx(LIMIT + 5.0, abs=0.15),
        pytest.approx(LIMIT + 10.0, abs=0.15),
        pytest.approx(WIDER, abs=0.15),
    ]

    slow = Device(hass)
    unit = await regulating(hass)
    sensor(hass, CHARGE)
    await told_step(unit, 30.0, flow=33.0)  # told: nothing opens, the error is followed
    for k in range(6):
        await told_step(unit, 60.0 + 30.0 * k, flow=33.0, hot_water_believed=False)
    assert slow.taken
    assert all(b - a <= 2.5 for a, b in pairwise([OPEN, *slow.taken]))


# --- the rule in Control state ------------------------------------------------------------


async def test_control_state_tells_the_rule_in_hot_water_and_after_it(rig: Rig) -> None:
    house = await heats(rig)
    assert mixing_state(rig)["rule"] == "loop"
    rig.dhw = True
    rig.flow = 36.0
    mixed(rig, CHARGE)
    await rig.advance(20)
    assert mixing_state(rig)["rule"] == "hot_water"  # told, no limit at that water
    rig.flow = HOT
    await rig.advance(60)
    assert mixing_state(rig)["rule"] == "hot_water_limit"
    assert house.positions[-1] == pytest.approx(LIMIT, abs=1.0)
    rig.dhw = False
    rig.flow = 36.0
    await rig.advance(60)
    assert mixing_state(rig)["rule"] == "hot_water"  # its heat still comes: two minutes
    await rig.advance(100)
    assert mixing_state(rig)["rule"] == "reopening"  # 6 K short: the quicker integral time
    mixed(rig, "30.0")
    await rig.advance(30)
    assert mixing_state(rig)["rule"] == "loop"


async def test_control_state_tells_the_rule_step_then_the_proportion(rig: Rig) -> None:
    house = await heats(rig)
    house.radiators()
    await rig.advance(10)
    assert mixing_state(rig)["rule"] == "step"  # X stands for two minutes
    await rig.advance(200)
    assert mixing_state(rig)["rule"] != "step"
    mixed(rig, "34.0")
    await rig.advance(40)
    assert mixing_state(rig)["rule"] == "proportion"


async def test_control_state_has_no_rule_where_the_valve_is_closed_or_handed_back(
    rig: Rig,
) -> None:
    await heats(rig)
    mixed(rig, "unavailable")
    await rig.advance(20)
    assert mixing_state(rig)["safety"] == "sensor_lost"
    assert mixing_state(rig)["rule"] is None
    mixed(rig, "30.0")
    await rig.advance(60)
    assert mixing_state(rig)["rule"] == "loop"
    await rig.switch(False)
    await rig.advance(10)
    assert mixing_state(rig)["state"] == "off"
    assert mixing_state(rig)["rule"] is None


async def test_the_rule_is_none_in_the_recognition_period_and_after_a_hand_back(
    hass: HomeAssistant,
) -> None:
    """The rule is told only where the valve regulates: not while nothing new is decided (VT
    reloading), not once control lets go."""
    Device(hass)
    unit = await regulating(hass)
    assert rule(unit) == "loop"
    await drive_step(unit, 30.0, (need(),), recognition=True)
    assert rule(unit) is None
    await drive_step(unit, 60.0, (need(),))
    assert rule(unit) == "loop"
    await drive_step(unit, 90.0, (need(),), controlling=False)
    assert unit.status()[0]["state"] == "off"
    assert rule(unit) is None


async def test_a_valve_that_cannot_be_written_from_the_first_step_in_hot_water_has_no_rule_off(
    hass: HomeAssistant,
) -> None:
    Device(hass, shown="unavailable")
    sensor(hass, "30.0")
    unit = drives(hass, MixingDrive.POSITION, NUMBER)
    for now in (0.0, 30.0, 60.0):
        await told_step(unit, now)
    await drive_step(unit, 90.0, (need(),), controlling=False)
    assert unit.status()[0]["state"] == "off"
    assert rule(unit) is None


# --- the clock set back after hot water ended -----------------------------------------------------


async def test_the_clock_set_back_after_hot_water_ended_holds_nothing_as_it_passes_that_time(
    rig: Rig,
) -> None:
    """Hot water ended at 10:00; the clock is set to 09:00 and runs on. As it passes 09:58 to
    10:02 again there is no hot water: the valve is not held back and no limit is written."""
    house = await heats(rig)
    run = Run(house)
    await run.begin()
    await run.go(1500)
    rig.dhw = False  # its last step is at 1500: "10:00"
    await run.go(300)
    mixed(rig, "30.0")  # the water is at its target: the valve stands where the loop left it
    await run.go(60)
    assert house.positions[-1] > WIDER + 5.0  # wider than any limit of that water
    count = len(house.positions)
    rig.freezer.tick(-(3600 + 360))  # the clock now reads an hour before the end of hot water
    await steps_after_set_back(rig, 4200)  # past 10:02 again
    assert run.clock() > 1500 + 120
    assert house.positions[count:] == []  # nothing held back, no limit written


# --- two valves, the belief by the clock --------------------------------------------------

HALL_VALVE = "valve.hall_mixer"
HALL_MIXED = "sensor.hall_mixed"
HALL_LIMIT = 32.5  # 100 x (6 / (70 - 36 + 5)) ** 0.6


async def test_two_valves_in_the_house_each_stand_at_their_own_limit_and_open_together(
    rig: Rig,
) -> None:
    """The floor's target is 30 °C, the hall's 36 °C: each its own limit, one mark of hot water —
    both held until the same step, both opening at the first loop step after it."""
    rig.zones.add("hall", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    attributes = {"unit_of_measurement": "°C", "device_class": "temperature"}
    rig.hass.states.async_set(HALL_MIXED, "30.0", attributes)  # 6 K short
    rig.hass.states.async_set(
        HALL_VALVE, "closed", {"current_position": 0, "supported_features": 15}
    )
    second = {
        "id": "hall",
        "control": "mixing_valve",
        "max_flow": 45.0,
        "flow_entity": HALL_MIXED,
        "mixing_target": "fixed",
        "mixing_temperature": 36.0,
        "mixing_drive": "position",
        "mixing_valve_entity": HALL_VALVE,
        "zones": [rig.zones.entities["hall"]],
    }
    plain = rig.advance
    hall_water = {"value": "30.0"}

    async def advance(seconds: float, step: float = 10.0) -> None:
        """Its sensor reports at every tick too."""
        rig.hass.states.async_set(HALL_MIXED, hall_water["value"], attributes)
        await plain(seconds, step)

    rig.advance = advance  # type: ignore[method-assign]
    house = await heats(rig, second=second, setpoint=41.0)

    def hall() -> list[float]:
        return [value for entity, value in house.writes if entity == HALL_VALVE]

    assert hall()
    assert hall()[-1] > HALL_LIMIT + 10.0
    assert house.positions[-1] > LIMIT + 10.0
    before = len(hall())
    run = Run(house)
    await run.begin()
    await run.go(30)
    floor_written, hall_written = run.writes(0), hall()[before:]
    assert floor_written[0] == pytest.approx(LIMIT, abs=1.0)
    assert hall_written[0] == pytest.approx(HALL_LIMIT, abs=1.0)  # its own target's limit
    assert narrow(floor_written)
    assert max(hall_written) <= HALL_LIMIT + 1.0
    mark = len(hall())
    await run.go(BELIEVED_S - 30)
    assert run.writes(30) == []
    assert hall()[mark:] == []  # both held to the same step
    mark = len(hall())
    await run.go(30)
    assert max(run.writes(BELIEVED_S, BELIEVED_S + 30)) > LIMIT + 1.0
    assert max(hall()[mark:]) > HALL_LIMIT + 1.0
    await run.go(300)
    assert max(run.writes(BELIEVED_S)) <= WIDER + 1.0
    assert max(hall()[mark:]) <= 1.5 * HALL_LIMIT + 1.0
    run.boiler_as_before(setpoint=41.0)
