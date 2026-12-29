"""I28.4 in Home Assistant: the drives' entities read and written — a target in the entity's own
unit, on its step; a valve's position; what an entity cannot take; a step without its circuit's
need, the recognition period, a write that fails, a hand-back that fails, the store."""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler.control_config import MixingOptions
from custom_components.vtherm_smart_boiler.core.controller import MixingNeed
from custom_components.vtherm_smart_boiler.core.installation import MixingDrive
from custom_components.vtherm_smart_boiler.core.mixing import (
    DriveState,
    EntityLimits,
    MixingCircuit,
)
from custom_components.vtherm_smart_boiler.mixing_drive import (
    MixingDrives,
    drive_services,
    target_cannot_take,
    target_limits,
    target_read,
    valve_cannot_take,
    valve_read,
)

MIXED = "sensor.floor_mixed"
TARGET = "number.floor_target"
VALVE = "valve.floor_mixer"
CLIMATE = "climate.floor_controller"


def floor(drive: MixingDrive, circuit_id: str = "floor") -> MixingCircuit:
    return MixingCircuit(circuit_id, maximum=40.0, fixed=30.0, drive=drive)


def options(drive: MixingDrive, entity: str, circuit_id: str = "floor") -> MixingOptions:
    return MixingOptions(circuit_id, MIXED, drive, entity, complete=True)


def need(target: float = 30.0, claims: bool = True, circuit_id: str = "floor") -> MixingNeed:
    return MixingNeed(circuit_id, target, claims, claims, target + 5.0, None)


def writes_of(hass: HomeAssistant) -> list[tuple[str, Any]]:
    found: list[tuple[str, Any]] = []

    async def record(call: ServiceCall) -> None:
        key = next(k for k in ("value", "temperature", "position") if k in call.data)
        found.append((call.data["entity_id"], call.data[key]))

    for domain, service in (
        ("number", "set_value"),
        ("climate", "set_temperature"),
        ("valve", "set_valve_position"),
    ):
        hass.services.async_register(domain, service, record)
    return found


def sensor(hass: HomeAssistant, value: str = "29.0") -> None:
    hass.states.async_set(MIXED, value, {"unit_of_measurement": "°C"})


def drives(hass: HomeAssistant, drive: MixingDrive, entity: str) -> MixingDrives:
    return MixingDrives(hass, (options(drive, entity),), (floor(drive),), lambda: None)


async def step(unit: MixingDrives, now: float, needs: tuple = (), **kw: Any) -> None:
    kw.setdefault("controlling", True)
    kw.setdefault("deciding", True)
    kw.setdefault("recognition", False)
    kw.setdefault("heating", True)
    await unit.async_step(now, needs, **kw)


def test_the_services_named_by_the_drives() -> None:
    found = drive_services(
        (
            options(MixingDrive.TARGET, TARGET),
            options(MixingDrive.POSITION, VALVE),
            MixingOptions("other", MIXED, MixingDrive.TARGET, "light.x"),
            MixingOptions("none", MIXED, None, None),
        )
    )
    assert found == {("number", "set_value"), ("valve", "set_valve_position")}


def test_a_climate_s_target_is_read_in_home_assistant_s_unit(hass: HomeAssistant) -> None:
    hass.config.units = US_CUSTOMARY_SYSTEM
    hass.states.async_set(
        CLIMATE, "heat", {"temperature": 86, "min_temp": 50, "max_temp": 122, "target_temp_step": 1}
    )
    assert target_read(hass, CLIMATE) == pytest.approx(30.0)
    limits = target_limits(hass, CLIMATE)
    assert limits.low == pytest.approx(10.0)
    assert limits.high == pytest.approx(50.0)
    assert limits.step == pytest.approx(1 / 1.8)
    assert not target_cannot_take(hass, CLIMATE, 40.0)


def test_what_an_entity_does_not_tell_is_not_known(hass: HomeAssistant) -> None:
    assert target_limits(hass, "number.gone") == EntityLimits()
    assert target_read(hass, "number.gone") is None
    hass.states.async_set(TARGET, "unknown", {"min": "low", "step": 0})
    assert target_read(hass, TARGET) is None
    assert target_limits(hass, TARGET) == EntityLimits()
    assert valve_read(hass, "valve.gone") is None
    hass.states.async_set(VALVE, "open", {"current_position": 40})
    assert valve_read(hass, VALVE) == 40.0
    hass.states.async_set("number.position", "35", {"min": 0, "max": 100})
    assert valve_read(hass, "number.position") == 35.0


@pytest.mark.parametrize(
    ("entity", "state", "attributes", "cannot"),
    [
        ("sensor.x", "30", {"unit_of_measurement": "°C"}, True),  # no target entity
        (TARGET, "30", {"unit_of_measurement": "W"}, True),  # no temperature
        (TARGET, "30", {"unit_of_measurement": "°C", "min": 45}, True),  # above the maximum
        (TARGET, "30", {"unit_of_measurement": "°C", "min": 5}, False),
        ("input_number.floor", "30", {"unit_of_measurement": "°C"}, False),  # nothing told
    ],
)
def test_a_target_entity_that_cannot_take_the_circuit_s_water(
    hass: HomeAssistant, entity: str, state: str, attributes: dict, cannot: bool
) -> None:
    hass.states.async_set(entity, state, attributes)
    assert target_cannot_take(hass, entity, 40.0) is cannot


def test_a_valve_entity_of_another_kind_cannot_take_a_position(hass: HomeAssistant) -> None:
    assert valve_cannot_take(hass, "valve.gone")
    hass.states.async_set("switch.pump", "on")
    assert valve_cannot_take(hass, "switch.pump")


async def test_drive_a_on_a_climate_writes_its_temperature(hass: HomeAssistant) -> None:
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(
        CLIMATE, "heat", {"temperature": 25, "min_temp": 7, "max_temp": 35, "target_temp_step": 0.5}
    )
    unit = drives(hass, MixingDrive.TARGET, CLIMATE)
    await step(unit, 0.0, (need(30.3),))
    assert writes == [(CLIMATE, 30.5)]  # the nearest on its step, never above the maximum
    assert unit.stored() == {
        "floor": {
            "entity": CLIMATE,
            "drive": "target",
            "found": 25.0,
            "maximum": 40.0,  # the circuit's maximum, which found was capped at
            "written": 30.5,
        }
    }


async def test_drive_a_in_fahrenheit_writes_the_entity_s_own_unit(hass: HomeAssistant) -> None:
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(
        TARGET, "77", {"unit_of_measurement": "°F", "min": 50, "max": 140, "step": 1}
    )
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await step(unit, 0.0, (need(30.0),))
    assert writes == [(TARGET, 86.0)]


async def test_drive_a_with_no_value_at_or_below_the_maximum_writes_nothing(
    hass: HomeAssistant,
) -> None:
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(TARGET, "50", {"unit_of_measurement": "°C", "min": 45, "max": 80})
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await step(unit, 0.0, (need(),))
    assert writes == []
    assert unit.status()[0]["state"] == DriveState.NO_VALUE.value


async def test_a_target_entity_without_a_temperature_unit_fails_its_write(
    hass: HomeAssistant,
) -> None:
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(TARGET, "50", {"unit_of_measurement": "W"})
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await step(unit, 0.0, (need(),))
    assert writes == []
    assert unit.status()[0]["drive_failed"] is True
    assert not unit.holding


async def test_nothing_new_without_its_need_or_in_the_recognition_period(
    hass: HomeAssistant,
) -> None:
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(VALVE, "closed", {"current_position": 0, "supported_features": 15})
    unit = drives(hass, MixingDrive.POSITION, VALVE)
    await step(unit, 0.0, ())
    await step(unit, 10.0, (need(),), recognition=True)
    await step(unit, 20.0, (need(),), deciding=False)
    assert writes == []
    assert unit.status()[0]["state"] == DriveState.RECOGNITION.value


async def test_a_hand_back_that_fails_is_tried_again(hass: HomeAssistant) -> None:
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(TARGET, "35", {"unit_of_measurement": "°C", "min": 10, "max": 60})
    hass.states.async_set(VALVE, "closed", {"current_position": 0, "supported_features": 15})
    target = drives(hass, MixingDrive.TARGET, TARGET)
    valve = drives(hass, MixingDrive.POSITION, VALVE)
    await step(target, 0.0, (need(),))
    await step(valve, 0.0, (need(),))
    assert target.holding
    assert valve.holding
    hass.states.async_set(TARGET, "unavailable")
    hass.states.async_set(VALVE, "unavailable")
    await step(target, 10.0, (need(),), controlling=False)
    await step(valve, 10.0, (need(),), controlling=False)
    assert target.holding  # still owed
    assert valve.holding
    hass.states.async_set(TARGET, "30", {"unit_of_measurement": "°C", "min": 10, "max": 60})
    hass.states.async_set(VALVE, "open", {"current_position": 5, "supported_features": 15})
    await target.async_hand_back()
    await valve.async_hand_back()
    assert not target.holding
    assert not valve.holding
    assert writes[-2:] == [(TARGET, 35.0), (VALVE, 0)]


async def test_a_hand_back_that_raises_lets_the_boiler_s_go_on(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    unit = drives(hass, MixingDrive.POSITION, VALVE)

    async def broken(*_args: Any) -> None:
        raise RuntimeError("a broken hand-back")

    monkeypatch.setattr(unit, "_async_hand_back", broken)
    await unit.async_hand_back()
    assert "Handing a mixing valve back failed" in caplog.text


def test_only_the_drives_that_hold_are_stored(hass: HomeAssistant) -> None:
    unit = MixingDrives(
        hass,
        (options(MixingDrive.POSITION, VALVE), options(MixingDrive.POSITION, "valve.b", "b")),
        (floor(MixingDrive.POSITION), floor(MixingDrive.POSITION, "b")),
        lambda: None,
    )
    unit.restore({"floor": {"entity": VALVE, "drive": "position", "written": 140.0}})
    assert unit.stored() == {
        "floor": {
            "entity": VALVE,
            "drive": "position",
            "found": None,
            "maximum": 40.0,
            "written": 140.0,
        }
    }
    unit.restore({"b": {"entity": "valve.b", "drive": "position"}})
    assert set(unit.stored()) == {"floor", "b"}


def test_an_incomplete_circuit_is_not_driven(hass: HomeAssistant) -> None:
    incomplete = MixingOptions("floor", MIXED, MixingDrive.TARGET, None, complete=False)
    unit = MixingDrives(hass, (incomplete,), (floor(MixingDrive.TARGET),), lambda: None)
    assert not unit.configured


async def test_a_mixed_water_reading_past_its_age_limit_is_lost(hass: HomeAssistant) -> None:
    """One freshness rule: a reading older than the boiler's flow's age limit closes the valve
    as a lost one does."""
    from homeassistant.util import dt as dt_util

    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(VALVE, "open", {"current_position": 40, "supported_features": 15})
    unit = MixingDrives(
        hass, (options(MixingDrive.POSITION, VALVE),), (floor(MixingDrive.POSITION),), lambda: 60.0
    )
    now = dt_util.utcnow().timestamp()
    await step(unit, now, (need(),))
    assert unit.status()[0]["safety"] is None
    await step(unit, now + 120.0, (need(),))
    assert unit.status()[0]["safety"] == "sensor_lost"
    assert unit.closed == frozenset({"floor"})
    assert writes[-1] == (VALVE, 0)


# --- W41: a controller that cannot close ---
# The circuit's maximum is 40 °C (``floor``). The fake number service below rejects a value
# outside the entity's range, as Home Assistant does (``number/services.py``,
# ``input_number/services.py``, ``climate/services.py``).

from dataclasses import dataclass, field  # noqa: E402

from homeassistant.exceptions import ServiceValidationError  # noqa: E402

from custom_components.vtherm_smart_boiler.units import parse_number  # noqa: E402

_W41_MAX = 40.0
_W41_OTHER = "number.other_target"
_W41_NUMBER_VALVE = "number.floor_valve"
_W41_KEYS = {"climate": "temperature", "valve": "position"}


@dataclass
class _W41Log:
    """The writes a device took, and those it rejected as outside its range."""

    writes: list[tuple[str, float]] = field(default_factory=list)
    rejected: list[tuple[str, float]] = field(default_factory=list)


def _w41_services(hass: HomeAssistant) -> _W41Log:
    """The drives' services as Home Assistant's own check a value: outside the entity's range
    (a ``valve`` without its position feature too) the call raises and nothing changes."""
    log = _W41Log()

    async def handler(call: ServiceCall) -> None:
        entity = call.data["entity_id"]
        value = float(call.data[_W41_KEYS.get(call.domain, "value")])
        state = hass.states.get(entity)
        assert state is not None
        attrs = state.attributes
        if call.domain == "climate":
            keys = ("min_temp", "max_temp")
        elif call.domain == "valve":
            keys = ("", "")
        else:
            keys = ("min", "max")
        low, high = (parse_number(attrs.get(key)) for key in keys)
        if call.domain == "valve":
            low, high = 0.0, 100.0
        outside = (
            (low is not None and value < low - 1e-9)
            or (high is not None and value > high + 1e-9)
            or (call.domain == "valve" and not int(attrs.get("supported_features", 0)) & 4)
        )
        if outside:
            log.rejected.append((entity, value))
            raise ServiceValidationError(f"{value} is outside the range of {entity}")
        log.writes.append((entity, value))
        if call.domain == "climate":
            hass.states.async_set(entity, state.state, {**attrs, "temperature": value})
        elif call.domain == "valve":
            hass.states.async_set(entity, "open", {**attrs, "current_position": value})
        else:
            hass.states.async_set(entity, str(value), attrs)

    for domain, service in (
        ("number", "set_value"),
        ("input_number", "set_value"),
        ("climate", "set_temperature"),
        ("valve", "set_valve_position"),
    ):
        hass.services.async_register(domain, service, handler)
    return log


def _w41_target(
    hass: HomeAssistant,
    entity: str = TARGET,
    *,
    low: object = 10.0,
    high: object = 60.0,
    shown: object = 35.0,
    unit: str = "°C",
    step: float = 0.5,
) -> None:
    """A target entity: a ``number``'s or ``input_number``'s value, a ``climate``'s temperature."""
    if entity.startswith("climate."):
        hass.states.async_set(
            entity,
            "heat",
            {"temperature": shown, "min_temp": low, "max_temp": high, "target_temp_step": step},
        )
        return
    hass.states.async_set(
        entity,
        str(shown),
        {"unit_of_measurement": unit, "min": low, "max": high, "step": step},
    )


def _w41_show(hass: HomeAssistant, entity: str, shown: object) -> None:
    """What the controller shows now, its range as it was."""
    state = hass.states.get(entity)
    assert state is not None
    if entity.startswith("climate."):
        hass.states.async_set(entity, state.state, {**state.attributes, "temperature": shown})
    else:
        hass.states.async_set(entity, str(shown), state.attributes)


def _w41_range(hass: HomeAssistant, entity: str, low: object, high: object) -> None:
    """The controller's range changed, what it shows as it was."""
    state = hass.states.get(entity)
    assert state is not None
    keys = ("min_temp", "max_temp") if entity.startswith("climate.") else ("min", "max")
    hass.states.async_set(entity, state.state, {**state.attributes, keys[0]: low, keys[1]: high})


def _w41_valve(hass: HomeAssistant, entity: str = VALVE) -> None:
    if entity.startswith("valve."):
        hass.states.async_set(entity, "closed", {"current_position": 0, "supported_features": 15})
    else:
        hass.states.async_set(
            entity, "0", {"unit_of_measurement": "%", "min": 0, "max": 100, "step": 1}
        )


async def _w41_run(
    unit: MixingDrives, times: range | tuple[float, ...], target: float = 30.0, **kw: Any
) -> None:
    for now in times:
        await step(unit, float(now), (need(target),), **kw)


def _w41_alarms(unit: MixingDrives) -> set[str]:
    return unit.safety_alarms()


# The lowest at the maximum, just below and just above it; 104 °F is 40 °C.


@pytest.mark.parametrize(
    ("low", "cannot"), [(39.9, False), (40.0, False), (40.1, True), (45.0, True)]
)
async def test_w41_the_lowest_decides_whether_the_close_holds_the_water_at_once(
    hass: HomeAssistant, low: float, cannot: bool
) -> None:
    """The close is written whatever the lowest is (it is the entity's lowest); only a lowest
    above the maximum holds the boiler's water, at once, and is listed."""
    log = _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, low=low, high=80.0, shown=60.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 61, 10))
    assert log.writes == [(TARGET, low)]
    assert log.rejected == []
    assert unit.cannot_close() == ({"floor": low} if cannot else {})
    assert unit.capped == ({"floor": _W41_MAX} if cannot else {})
    assert ("valve_not_closing" in _w41_alarms(unit)) is cannot
    assert unit.status()[0]["valve_not_closing"] is cannot
    assert "too_hot" in _w41_alarms(unit)


async def test_w41_a_lowest_in_fahrenheit_is_read_in_celsius(hass: HomeAssistant) -> None:
    """104 °F is the circuit's 40 °C: it can close; 105 °F cannot."""
    log = _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, low=104.0, high=176.0, shown=140.0, unit="°F", step=1.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 61, 10))
    assert log.writes == [(TARGET, 104.0)]
    assert unit.cannot_close() == {}
    assert unit.capped == {}
    _w41_range(hass, TARGET, 105.0, 176.0)
    assert unit.cannot_close() == {"floor": pytest.approx(40.5556, abs=1e-3)}


@pytest.mark.parametrize("low", ["low", "", "nan", "inf", None, True])
async def test_w41_a_lowest_that_is_no_number_is_unknown_the_close_is_todays_10_c(
    hass: HomeAssistant, low: object
) -> None:
    """Missing, text, NaN: the lowest is not known — no controller that cannot close, no hold,
    and the close writes the old fallback, 10 °C."""
    log = _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, low=low, high=60.0, shown=60.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 61, 10))
    assert log.writes[-1] == (TARGET, 10.0)  # after the circuit's own 30 °C while it was open
    assert unit.cannot_close() == {}
    assert unit.capped == {}  # the slow rule's 180 s stays


@pytest.mark.parametrize("shown", ["unknown", "unavailable"])
async def test_w41_a_close_does_not_open_a_valve_the_controller_does_not_show(
    hass: HomeAssistant, shown: str
) -> None:
    log = _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, low=45.0, high=80.0, shown=shown)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 121, 10))
    assert log.writes == []
    assert log.rejected == []
    assert unit.capped == {"floor": _W41_MAX}
    assert not unit.holding


# The range wrong, the mixed water too hot.


async def test_w41_a_close_the_controller_cannot_make_writes_its_lowest_and_holds_the_water(
    hass: HomeAssistant,
) -> None:
    log = _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, low=45.0, high=80.0, shown=60.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 60, 10))  # a minute not yet: nothing to close
    assert log.writes == []
    assert unit.capped == {}
    assert not unit.holding
    await _w41_run(unit, (60.0,))
    assert log.writes == [(TARGET, 45.0)]  # the one write above the maximum, downwards only
    assert log.rejected == []
    assert unit.capped == {"floor": _W41_MAX}  # at once, not 180 s later
    assert unit.cannot_close() == {"floor": 45.0}
    assert {"too_hot", "valve_not_closing"} <= _w41_alarms(unit)
    assert unit.status()[0]["valve_not_closing"] is True
    assert unit.status()[0]["safety"] == "too_hot"
    await _w41_run(unit, range(70, 300, 10))
    assert log.writes == [(TARGET, 45.0)]  # shown now: not written again within five minutes


@pytest.mark.parametrize("shown", [45.0, 35.0])
async def test_w41_a_controller_that_shows_the_lowest_or_less_gets_no_write_the_hold_stays(
    hass: HomeAssistant, shown: float
) -> None:
    log = _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, low=45.0, high=80.0, shown=shown)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 200, 10))
    assert log.writes == []
    assert log.rejected == []
    assert unit.capped == {"floor": _W41_MAX}
    assert "valve_not_closing" in _w41_alarms(unit)


async def test_w41_written_30_shown_60_the_close_goes_out_at_once(hass: HomeAssistant) -> None:
    """Written 30 a moment ago, the controller shows 60, its lowest 45: the close is below what it
    shows, above what was written — it goes out at the trip's step, not at the interval's end."""
    log = _w41_services(hass)
    sensor(hass, "29.0")
    _w41_target(hass, low=10.0, high=60.0, shown=35.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await step(unit, 0.0, (need(30.0),))
    assert log.writes == [(TARGET, 30.0)]
    sensor(hass, "43.0")
    await _w41_run(unit, (10.0, 20.0, 30.0, 40.0, 50.0))
    await step(unit, 60.0, (need(32.0),))  # a new value, written; the trip is 10 s away
    assert log.writes[-1] == (TARGET, 32.0)
    _w41_range(hass, TARGET, 45.0, 80.0)
    _w41_show(hass, TARGET, 60.0)
    await step(unit, 69.0, (need(32.0),))
    assert unit.capped == {}
    assert log.writes[-1] == (TARGET, 32.0)
    await step(unit, 70.0, (need(32.0),))  # tripped
    assert log.writes[-1] == (TARGET, 45.0)
    assert log.rejected == []
    assert unit.capped == {"floor": _W41_MAX}


async def test_w41_a_close_written_and_not_yet_shown_waits_for_the_interval(
    hass: HomeAssistant,
) -> None:
    log = _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, low=45.0, high=80.0, shown=60.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 61, 10))
    assert log.writes == [(TARGET, 45.0)]
    _w41_show(hass, TARGET, 60.0)  # the controller has not taken it yet
    await _w41_run(unit, range(70, 120, 10))
    assert log.writes == [(TARGET, 45.0)]
    await _w41_run(unit, (120.0,))
    assert log.writes == [(TARGET, 45.0), (TARGET, 45.0)]
    assert log.rejected == []


# The hold's end.


async def test_w41_the_hold_ends_once_the_water_is_back_and_the_target_shown_is_at_or_below(
    hass: HomeAssistant,
) -> None:
    log = _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, low=45.0, high=80.0, shown=60.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 61, 10))
    assert unit.capped == {"floor": _W41_MAX}
    sensor(hass, "38.0")  # cooled; the controller shows 45, above the maximum: the hold stays
    await _w41_run(unit, range(70, 400, 10))
    assert unit.capped == {"floor": _W41_MAX}
    assert "valve_not_closing" in _w41_alarms(unit)
    assert unit.closed == frozenset()  # the valve itself is released
    _w41_show(hass, TARGET, 35.0)  # lowered
    await _w41_run(unit, (400.0,))
    assert unit.capped == {}
    assert "valve_not_closing" not in _w41_alarms(unit)
    assert unit.status()[0]["valve_not_closing"] is False
    assert log.rejected == []


async def test_w41_the_target_lowered_while_the_water_is_still_hot_keeps_the_hold(
    hass: HomeAssistant,
) -> None:
    _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, low=45.0, high=80.0, shown=60.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 61, 10))
    _w41_show(hass, TARGET, 35.0)
    await _w41_run(unit, range(70, 200, 10))
    assert unit.capped == {"floor": _W41_MAX}  # the water is still above the maximum
    sensor(hass, "40.0")
    await _w41_run(unit, (200.0,))
    assert unit.capped == {}


async def test_w41_the_range_put_right_ends_the_hold(hass: HomeAssistant) -> None:
    log = _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, low=45.0, high=80.0, shown=60.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 61, 10))
    sensor(hass, "38.0")
    await _w41_run(unit, range(70, 130, 10))
    assert unit.capped == {"floor": _W41_MAX}
    _w41_range(hass, TARGET, 10.0, 60.0)
    await _w41_run(unit, range(130, 400, 10))
    assert unit.capped == {}
    assert unit.cannot_close() == {}
    assert log.writes[-1] == (TARGET, 30.0)  # the circuit's own target again
    assert log.rejected == []


# The sensor lost.


@pytest.mark.parametrize("reading", ["unavailable", "unknown", "nan", "text"])
async def test_w41_a_lost_sensor_with_a_target_above_the_maximum_holds_until_a_reading_is_back(
    hass: HomeAssistant, reading: str
) -> None:
    log = _w41_services(hass)
    sensor(hass, "29.0")
    _w41_target(hass, low=45.0, high=80.0, shown=45.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 31, 10))
    assert unit.capped == {}
    hass.states.async_set(MIXED, reading)
    await _w41_run(unit, (40.0,))
    assert unit.capped == {"floor": _W41_MAX}  # at once, not after a hot reading
    assert {"sensor_lost", "valve_not_closing"} <= _w41_alarms(unit)
    assert log.writes == []  # shown at the lowest already: a close never opens
    await _w41_run(unit, range(50, 400, 10))
    assert unit.capped == {"floor": _W41_MAX}
    sensor(hass, "29.0")
    await _w41_run(unit, (400.0,))
    assert unit.capped == {}
    assert "valve_not_closing" not in _w41_alarms(unit)
    assert log.rejected == []


async def test_w41_a_lost_sensor_with_a_target_above_is_closed_by_the_lowest_and_held(
    hass: HomeAssistant,
) -> None:
    log = _w41_services(hass)
    hass.states.async_set(MIXED, "unavailable")
    _w41_target(hass, low=45.0, high=80.0, shown=60.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, (0.0,))
    assert log.writes == [(TARGET, 45.0)]
    assert unit.capped == {"floor": _W41_MAX}
    assert log.rejected == []


async def test_w41_the_target_lowered_ends_a_hold_by_a_lost_sensor(hass: HomeAssistant) -> None:
    _w41_services(hass)
    hass.states.async_set(MIXED, "unavailable")
    _w41_target(hass, low=45.0, high=80.0, shown=45.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 100, 10))
    assert unit.capped == {"floor": _W41_MAX}
    _w41_show(hass, TARGET, 35.0)
    await _w41_run(unit, (100.0,))
    assert unit.capped == {}  # the sensor is still lost
    assert "sensor_lost" in _w41_alarms(unit)


async def test_w41_a_lost_sensor_with_a_target_at_or_below_the_maximum_holds_nothing(
    hass: HomeAssistant,
) -> None:
    """Showing 35 from the start: the controller's own loop goes on — no hold, however long."""
    log = _w41_services(hass)
    hass.states.async_set(MIXED, "unavailable")
    _w41_target(hass, low=45.0, high=80.0, shown=35.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 3600, 60))
    assert unit.capped == {}
    assert "valve_not_closing" not in _w41_alarms(unit)
    assert log.writes == []
    assert log.rejected == []
    assert unit.cannot_close() == {"floor": 45.0}  # but the range is told


async def test_w41_a_target_entity_gone_unavailable_keeps_the_last_target_shown(
    hass: HomeAssistant,
) -> None:
    """Shown unknown: the last one shown counts — 45 holds, and 35 would not."""
    log = _w41_services(hass)
    sensor(hass, "29.0")
    _w41_target(hass, low=45.0, high=80.0, shown=45.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 31, 10))
    hass.states.async_set(MIXED, "unavailable")
    await _w41_run(unit, range(40, 100, 10))
    assert unit.capped == {"floor": _W41_MAX}  # held while it shows 45
    hass.states.async_set(TARGET, "unavailable")  # now it shows nothing
    await _w41_run(unit, range(100, 300, 10))
    assert unit.capped == {"floor": _W41_MAX}  # the last one shown, 45, still counts
    _w41_target(hass, low=45.0, high=80.0, shown=35.0)
    await _w41_run(unit, (300.0,))
    assert unit.capped == {}
    assert log.rejected == []


async def test_w41_the_controller_unavailable_for_an_hour_with_the_sensor_lost_and_the_range_right_holds_nothing(  # noqa: E501
    hass: HomeAssistant,
) -> None:
    log = _w41_services(hass)
    sensor(hass, "29.0")
    _w41_target(hass, low=10.0, high=60.0, shown=35.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 31, 10))
    assert log.writes == [(TARGET, 30.0)]
    hass.states.async_set(MIXED, "unavailable")
    hass.states.async_set(TARGET, "unavailable")
    for now in range(40, 3700, 60):
        await _w41_run(unit, (float(now),))
        assert unit.capped == {}, now
    assert unit.status()[0]["drive_failed"] is True
    assert log.writes == [(TARGET, 30.0)]  # the close could not go out, nothing else did
    assert "valve_not_closing" not in _w41_alarms(unit)


# Control no longer holds the boiler: a fresh hold, and the hand-back.


async def test_w41_the_hold_is_followed_only_while_control_holds_the_boiler(
    hass: HomeAssistant,
) -> None:
    _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, low=45.0, high=80.0, shown=60.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 61, 10))
    assert unit.capped == {"floor": _W41_MAX}
    await _w41_run(unit, (70.0,), controlling=False)
    assert unit.capped == {}
    assert "valve_not_closing" not in _w41_alarms(unit)
    assert unit.status()[0]["valve_not_closing"] is False


async def test_w41_the_hand_back_of_a_range_that_cannot_close_is_once_and_into_the_range(
    hass: HomeAssistant,
) -> None:
    """Found 35 (below the range), the controller shows 60: the lowest, once. Shown at the
    lowest: nothing — in both the drive has let go and nothing is repeated."""
    for shown, expected in ((60.0, [(TARGET, 45.0)]), (45.0, [])):
        log = _w41_services(hass)
        sensor(hass, "29.0")
        _w41_target(hass, low=10.0, high=60.0, shown=35.0)
        unit = drives(hass, MixingDrive.TARGET, TARGET)
        await _w41_run(unit, (0.0,))  # takes the entity, found 35
        _w41_range(hass, TARGET, 45.0, 80.0)
        _w41_show(hass, TARGET, shown)
        log.writes.clear()
        await _w41_run(unit, (10.0, 20.0, 30.0), controlling=False)
        assert log.writes == expected, shown
        assert log.rejected == [], shown
        assert not unit.holding
        assert unit.stored() == {}


async def test_w41_a_hand_back_that_fails_is_tried_again_as_before(hass: HomeAssistant) -> None:
    log = _w41_services(hass)
    sensor(hass, "29.0")
    _w41_target(hass, low=10.0, high=60.0, shown=35.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, (0.0,))
    hass.states.async_set(TARGET, "unavailable")
    await _w41_run(unit, (10.0, 20.0), controlling=False)
    assert unit.holding
    _w41_target(hass, low=10.0, high=60.0, shown=30.0)
    await _w41_run(unit, (30.0,), controlling=False)
    assert not unit.holding
    assert log.writes[-1] == (TARGET, 35.0)


# A climate, an input_number, a °F entity: one close each.


@pytest.mark.parametrize(
    ("entity", "unit_name", "low", "high", "shown", "expected"),
    [
        (CLIMATE, "°C", 45.0, 80.0, 60.0, 45.0),
        ("input_number.floor", "°C", 45.0, 80.0, 60.0, 45.0),
        (TARGET, "°F", 113.0, 176.0, 140.0, 113.0),
    ],
    ids=["climate", "input_number", "fahrenheit"],
)
async def test_w41_each_kind_of_controller_gets_one_close_to_its_lowest(
    hass: HomeAssistant,
    entity: str,
    unit_name: str,
    low: float,
    high: float,
    shown: float,
    expected: float,
) -> None:
    log = _w41_services(hass)
    sensor(hass, "43.0")
    _w41_target(hass, entity, low=low, high=high, shown=shown, unit=unit_name, step=1.0)
    unit = drives(hass, MixingDrive.TARGET, entity)
    await _w41_run(unit, range(0, 200, 10))
    assert log.writes == [(entity, expected)]
    assert log.rejected == []
    assert unit.capped == {"floor": _W41_MAX}
    assert unit.cannot_close() == {"floor": pytest.approx(45.0)}


async def test_w41_two_circuits_each_holds_at_its_own_maximum(hass: HomeAssistant) -> None:
    """The boiler's water takes the lowest of the maxima: the drives list each of its own."""
    log = _w41_services(hass)
    sensor(hass, "43.0")
    hass.states.async_set("sensor.other_mixed", "43.0", {"unit_of_measurement": "°C"})
    _w41_target(hass, TARGET, low=45.0, high=80.0, shown=60.0)
    _w41_target(hass, _W41_OTHER, low=45.0, high=80.0, shown=60.0)
    unit = MixingDrives(
        hass,
        (
            options(MixingDrive.TARGET, TARGET),
            MixingOptions(
                "low", "sensor.other_mixed", MixingDrive.TARGET, _W41_OTHER, complete=True
            ),
        ),
        (
            floor(MixingDrive.TARGET),
            MixingCircuit("low", maximum=35.0, fixed=30.0, drive=MixingDrive.TARGET),
        ),
        lambda: None,
    )
    for now in range(0, 61, 10):
        await step(unit, float(now), (need(30.0), need(30.0, circuit_id="low")))
    assert sorted(log.writes) == [(TARGET, 45.0), (_W41_OTHER, 45.0)]
    assert unit.capped == {"floor": 40.0, "low": 35.0}
    assert unit.cannot_close() == {"floor": 45.0, "low": 45.0}


# A range of nothing sensible: no crash, nothing above the maximum, today's 180 s.


@pytest.mark.parametrize("kind", ["swapped", "not_a_temperature", "gone"])
async def test_w41_a_range_that_cannot_be_read_writes_nothing_above_and_keeps_todays_180_s(
    hass: HomeAssistant, kind: str
) -> None:
    log = _w41_services(hass)
    sensor(hass, "43.0")
    if kind == "swapped":
        _w41_target(hass, low=80.0, high=45.0, shown=60.0)
    elif kind == "not_a_temperature":
        _w41_target(hass, low=45.0, high=80.0, shown=60.0, unit="W")
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, range(0, 240, 10))  # the trip at 60 s, 170 s after it at 230
    assert unit.capped == {}, kind
    assert unit.safety_alarms() == {"too_hot"}
    assert all(value <= _W41_MAX for _, value in log.writes), kind
    await _w41_run(unit, (240.0,))  # 180 s after the trip: today's second stage
    assert unit.capped == {"floor": _W41_MAX}, kind
    assert all(value <= _W41_MAX for _, value in log.writes), kind


# B: a valve that takes a position, and a close that does not go out.


def _w41_break(hass: HomeAssistant, entity: str, kind: str) -> None:
    state = hass.states.get(entity)
    assert state is not None
    if kind == "unavailable":
        hass.states.async_set(entity, "unavailable")
    elif kind == "lowest_rose":  # a number whose lowest rose above 0
        hass.states.async_set(entity, state.state, {**state.attributes, "min": 10})
    else:  # a valve that lost its position
        hass.states.async_set(entity, state.state, {**state.attributes, "supported_features": 11})


def _w41_mend(hass: HomeAssistant, entity: str, kind: str) -> None:
    if kind == "lowest_rose":
        _w41_valve(hass, entity)
    else:
        hass.states.async_set(entity, "closed", {"current_position": 5, "supported_features": 15})


_W41_B_KINDS = [
    pytest.param(VALVE, "unavailable", id="unavailable"),
    pytest.param(_W41_NUMBER_VALVE, "lowest_rose", id="number_lowest_10"),
    pytest.param(VALVE, "no_position", id="valve_without_position"),
]


async def _w41_open_valve(
    hass: HomeAssistant, unit: MixingDrives, log: _W41Log, entity: str
) -> None:
    """B takes the valve: the mixed water short of its target opens it."""
    sensor(hass, "25.0")
    await _w41_run(unit, (0.0,))
    assert log.writes
    assert log.writes[-1][0] == entity
    assert log.writes[-1][1] > 0
    assert unit.holding


@pytest.mark.parametrize(("entity", "kind"), _W41_B_KINDS)
async def test_w41_a_close_that_cannot_go_out_with_the_sensor_lost_holds_after_180_s(
    hass: HomeAssistant, entity: str, kind: str
) -> None:
    log = _w41_services(hass)
    _w41_valve(hass, entity)
    unit = drives(hass, MixingDrive.POSITION, entity)
    await _w41_open_valve(hass, unit, log, entity)
    _w41_break(hass, entity, kind)
    hass.states.async_set(MIXED, "unavailable")  # both on one device
    await _w41_run(unit, (10.0, 60.0, 100.0, 189.0))  # 179 s since the first failure
    assert unit.capped == {}
    assert unit.status()[0]["drive_failed"] is True
    assert "sensor_lost" in _w41_alarms(unit)
    assert "valve_not_closing" not in _w41_alarms(unit)
    await _w41_run(unit, (190.0,))  # 180 s
    assert unit.capped == {"floor": _W41_MAX}
    assert "valve_not_closing" in _w41_alarms(unit)
    assert unit.status()[0]["valve_not_closing"] is True
    await _w41_run(unit, range(200, 1000, 50))
    assert unit.capped == {"floor": _W41_MAX}


@pytest.mark.parametrize(("entity", "kind"), _W41_B_KINDS)
async def test_w41_the_valve_back_gets_its_close_and_the_hold_goes(
    hass: HomeAssistant, entity: str, kind: str
) -> None:
    log = _w41_services(hass)
    _w41_valve(hass, entity)
    unit = drives(hass, MixingDrive.POSITION, entity)
    await _w41_open_valve(hass, unit, log, entity)
    _w41_break(hass, entity, kind)
    hass.states.async_set(MIXED, "unavailable")
    await _w41_run(unit, (10.0, 100.0, 190.0, 250.0))
    assert unit.capped == {"floor": _W41_MAX}
    _w41_mend(hass, entity, kind)
    await _w41_run(unit, (260.0,))
    assert log.writes[-1] == (entity, 0.0)  # the close goes out
    assert unit.capped == {}
    assert "valve_not_closing" not in _w41_alarms(unit)
    assert "sensor_lost" in _w41_alarms(unit)  # the sensor is still lost: the valve stays shut
    await _w41_run(unit, (270.0, 280.0))
    assert unit.capped == {}


@pytest.mark.parametrize(("entity", "kind"), _W41_B_KINDS)
async def test_w41_the_sensor_back_ends_the_hold_of_a_valve_that_cannot_be_reached(
    hass: HomeAssistant, entity: str, kind: str
) -> None:
    log = _w41_services(hass)
    _w41_valve(hass, entity)
    unit = drives(hass, MixingDrive.POSITION, entity)
    await _w41_open_valve(hass, unit, log, entity)
    _w41_break(hass, entity, kind)
    hass.states.async_set(MIXED, "unavailable")
    await _w41_run(unit, (10.0, 100.0, 190.0))
    assert unit.capped == {"floor": _W41_MAX}
    sensor(hass, "25.0")
    await _w41_run(unit, (200.0,))
    assert unit.capped == {}


async def test_w41_a_controller_with_the_sensor_lost_is_not_held_by_the_valve_rule(
    hass: HomeAssistant,
) -> None:
    """The wait of B is for a position valve: a controller whose range is right goes on with its
    own loop for as long as the sensor is lost (fact 8)."""
    _w41_services(hass)
    sensor(hass, "29.0")
    _w41_target(hass, low=10.0, high=60.0, shown=35.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w41_run(unit, (0.0,))
    hass.states.async_set(MIXED, "unavailable")
    await _w41_run(unit, range(10, 1200, 10))
    assert unit.capped == {}
    assert unit.safety_alarms() == {"sensor_lost"}


async def test_w41_a_reading_past_its_age_limit_is_a_lost_sensor_for_the_hold(
    hass: HomeAssistant,
) -> None:
    """Stale as unavailable is: a controller shown above the maximum, a range that cannot close —
    held once the reading is past the age limit."""
    from homeassistant.util import dt as dt_util

    _w41_services(hass)
    sensor(hass, "29.0")
    _w41_target(hass, low=45.0, high=80.0, shown=45.0)
    unit = MixingDrives(
        hass,
        (options(MixingDrive.TARGET, TARGET),),
        (floor(MixingDrive.TARGET),),
        lambda: 60.0,
    )
    now = dt_util.utcnow().timestamp()
    await step(unit, now, (need(),))
    assert unit.capped == {}
    await step(unit, now + 120.0, (need(),))
    assert unit.status()[0]["safety"] == "sensor_lost"
    assert unit.capped == {"floor": _W41_MAX}


# --- W60: a safety close of a valve run by position always goes out ---
# 0 % at the close's first step, whatever was written last, and again every minute while it lasts;
# with the sensor lost, a valve that still reports open 3 minutes on holds the boiler's water.

_W60_VALVES = [pytest.param(VALVE, id="valve"), pytest.param(_W41_NUMBER_VALVE, id="number")]
_W60_HELD = {"floor": _W41_MAX}


def _w60_shows(hass: HomeAssistant, entity: str, position: object) -> None:
    """The valve's reported position from now on; ``None``: a ``valve`` that names none."""
    state = hass.states.get(entity)
    assert state is not None
    if entity.startswith("valve."):
        told = {k: v for k, v in state.attributes.items() if k != "current_position"}
        if position is not None:
            told["current_position"] = position
        hass.states.async_set(entity, "open", told)
    else:
        hass.states.async_set(entity, "unknown" if position is None else str(position), {
            "unit_of_measurement": "%", "min": 0, "max": 100, "step": 1
        })  # fmt: skip


async def _w60_run(
    unit: MixingDrives,
    writes: list[tuple[str, Any]],
    times: Iterable[float],
    *,
    claims: bool = False,
    **kw: Any,
) -> list[tuple[float, float]]:
    """Control's steps at ``times``: each write the valve took, with the step it went out at."""
    found = []
    for now in times:
        before = len(writes)
        await step(unit, float(now), (need(claims=claims),), **kw)
        found += [(float(now), float(value)) for _, value in writes[before:]]
    return found


async def _w60_opened_by_somebody(
    hass: HomeAssistant, unit: MixingDrives, writes: list[tuple[str, Any]], entity: str
) -> None:
    """The circuit calls for nothing: the valve written closed at 0 s, then opened by hand."""
    sensor(hass, "25.0")
    assert await _w60_run(unit, writes, (0.0,)) == [(0.0, 0.0)]
    _w60_shows(hass, entity, 60)


async def _w60_stays_open(
    hass: HomeAssistant, entity: str = VALVE, shown: object = 60
) -> tuple[MixingDrives, list[tuple[str, Any]]]:
    """A valve that takes every write and moves no more: it reports ``shown`` all along. The loop
    runs it at 0 s, then the sensor is lost: its first close goes out at 10 s."""
    writes = writes_of(hass)
    _w41_valve(hass, entity)
    unit = drives(hass, MixingDrive.POSITION, entity)
    sensor(hass, "25.0")
    [(_, opened)] = await _w60_run(unit, writes, (0.0,), claims=True)
    assert opened > 0
    _w60_shows(hass, entity, shown)
    hass.states.async_set(MIXED, "unavailable")
    return unit, writes


@pytest.mark.parametrize("entity", _W60_VALVES)
@pytest.mark.parametrize("reads", ["43.0", "unavailable", "unknown", "nan", "warm"])
async def test_w60_a_valve_opened_by_somebody_is_closed_for_safety(
    hass: HomeAssistant, entity: str, reads: str
) -> None:
    """0 % was the last position written. Too hot trips after its minute; a lost sensor at once.
    The close repeats each minute and ends with the fault."""
    log = _w41_services(hass)
    _w41_valve(hass, entity)
    unit = drives(hass, MixingDrive.POSITION, entity)
    await _w60_opened_by_somebody(hass, unit, log.writes, entity)
    assert await _w60_run(unit, log.writes, range(10, 300, 10)) == []  # no fault: left as it is
    sensor(hass, reads)
    first = 360 if reads == "43.0" else 300
    assert await _w60_run(unit, log.writes, range(300, first + 10, 10)) == [(first, 0.0)]
    assert valve_read(hass, entity) == 0.0
    _w60_shows(hass, entity, 100)  # opened again while the close lasts
    found = await _w60_run(unit, log.writes, range(first + 10, first + 130, 10))
    assert found == [(first + 60, 0.0), (first + 120, 0.0)]
    assert valve_read(hass, entity) == 0.0
    assert unit.capped == {}
    sensor(hass, "25.0")
    assert await _w60_run(unit, log.writes, range(first + 130, first + 900, 10)) == []
    assert unit.safety_alarms() == set()
    assert log.rejected == []


async def test_w60_a_valve_opened_by_somebody_is_closed_once_the_reading_is_stale(
    hass: HomeAssistant,
) -> None:
    from homeassistant.util import dt as dt_util

    log = _w41_services(hass)
    _w41_valve(hass)
    unit = MixingDrives(
        hass, (options(MixingDrive.POSITION, VALVE),), (floor(MixingDrive.POSITION),), lambda: 60.0
    )
    sensor(hass, "25.0")
    now = dt_util.utcnow().timestamp()
    assert await _w60_run(unit, log.writes, (now,)) == [(now, 0.0)]
    _w60_shows(hass, VALVE, 60)
    found = await _w60_run(unit, log.writes, [now + 120.0 + 10.0 * k for k in range(13)])
    assert found == [(now + 120.0, 0.0), (now + 180.0, 0.0), (now + 240.0, 0.0)]


@pytest.mark.parametrize("entity", _W60_VALVES)
async def test_w60_an_idle_valve_opened_by_somebody_is_left_without_a_fault(
    hass: HomeAssistant, entity: str
) -> None:
    """Out of W60's scope, on purpose: its circuit calls for nothing, the water is not too hot."""
    log = _w41_services(hass)
    _w41_valve(hass, entity)
    unit = drives(hass, MixingDrive.POSITION, entity)
    await _w60_opened_by_somebody(hass, unit, log.writes, entity)
    assert await _w60_run(unit, log.writes, range(10, 3600, 10)) == []
    assert unit.status()[0]["state"] == DriveState.IDLE.value
    assert unit.capped == {}


@pytest.mark.parametrize("written", [0.0, 40.0, None], ids=["closed", "open", "not_stored"])
@pytest.mark.parametrize(("reads", "first"), [("unavailable", 0.0), ("43.0", 60.0)])
async def test_w60_after_a_restart_the_close_goes_out_whatever_was_stored(
    hass: HomeAssistant, reads: str, first: float, written: float | None
) -> None:
    """In the recognition period too, in which control moves no valve otherwise."""
    log = _w41_services(hass)
    _w41_valve(hass)
    _w60_shows(hass, VALVE, 60)
    sensor(hass, reads)
    unit = drives(hass, MixingDrive.POSITION, VALVE)
    unit.restore({"floor": {"entity": VALVE, "drive": "position", "written": written}})
    found = await _w60_run(unit, log.writes, range(0, 130, 10), recognition=True)
    assert found == [(at, 0.0) for at in (first, first + 60.0, first + 120.0) if at < 130.0]


async def test_w60_a_close_of_a_valve_opened_by_somebody_that_fails_is_tried_each_step(
    hass: HomeAssistant,
) -> None:
    log = _w41_services(hass)
    _w41_valve(hass)
    unit = drives(hass, MixingDrive.POSITION, VALVE)
    await _w60_opened_by_somebody(hass, unit, log.writes, VALVE)
    told = hass.states.get(VALVE)
    assert told is not None
    hass.states.async_set(MIXED, "unavailable")
    hass.states.async_set(VALVE, "unavailable")
    assert await _w60_run(unit, log.writes, (10.0, 20.0, 30.0)) == []
    assert unit.status()[0]["drive_failed"] is True
    hass.states.async_set(VALVE, told.state, told.attributes)
    found = await _w60_run(unit, log.writes, range(40, 170, 10))
    assert found == [(40.0, 0.0), (100.0, 0.0), (160.0, 0.0)]
    assert unit.status()[0]["drive_failed"] is False


@pytest.mark.parametrize(
    ("entity", "shown"),
    [(VALVE, 6), (VALVE, 100), (_W41_NUMBER_VALVE, 5.1), (_W41_NUMBER_VALVE, 60)],
)
async def test_w60_a_valve_that_reports_open_180_s_after_its_close_holds_the_boiler_s_water(
    hass: HomeAssistant, entity: str, shown: object
) -> None:
    unit, writes = await _w60_stays_open(hass, entity, shown)
    found = await _w60_run(unit, writes, range(10, 190, 10))
    assert found == [(10.0, 0.0), (70.0, 0.0), (130.0, 0.0)]
    assert unit.capped == {}
    assert "valve_not_closing" not in _w41_alarms(unit)
    await _w60_run(unit, writes, (190.0,))  # 180 s
    assert unit.capped == _W60_HELD
    assert _w41_alarms(unit) == {"sensor_lost", "valve_not_closing"}
    assert unit.status()[0]["valve_not_closing"] is True
    assert unit.status()[0]["drive_failed"] is False  # each write went out
    found = await _w60_run(unit, writes, range(200, 400, 10))
    assert found == [(250.0, 0.0), (310.0, 0.0), (370.0, 0.0)]  # and goes on
    assert unit.capped == _W60_HELD


@pytest.mark.parametrize(
    ("entity", "shown"),
    [
        (VALVE, 5),
        (VALVE, 0),
        (VALVE, None),
        (VALVE, math.nan),
        (VALVE, "open"),
        (_W41_NUMBER_VALVE, 5),
        (_W41_NUMBER_VALVE, None),
        (_W41_NUMBER_VALVE, "nan"),
        (_W41_NUMBER_VALVE, "open"),
    ],
)
async def test_w60_a_position_that_is_closed_or_no_number_holds_nothing(
    hass: HomeAssistant, entity: str, shown: object
) -> None:
    unit, writes = await _w60_stays_open(hass, entity, shown)
    for now in range(10, 1000, 10):
        await _w60_run(unit, writes, (now,))
        assert unit.capped == {}
    assert _w41_alarms(unit) == {"sensor_lost"}


async def test_w60_a_valve_two_minutes_on_its_way_holds_nothing(hass: HomeAssistant) -> None:
    unit, writes = await _w60_stays_open(hass, shown=100)
    for now in range(10, 1000, 10):
        _w60_shows(hass, VALVE, max(0, round(100 - (now - 10) * 100 / 120)))
        await _w60_run(unit, writes, (now,))
        assert unit.capped == {}


async def test_w60_a_close_that_fails_and_then_a_valve_that_stays_open_are_one_wait(
    hass: HomeAssistant,
) -> None:
    unit, writes = await _w60_stays_open(hass)
    hass.states.async_set(VALVE, "unavailable")
    assert await _w60_run(unit, writes, range(10, 100, 10)) == []
    hass.states.async_set(VALVE, "open", {"current_position": 60, "supported_features": 15})
    await _w60_run(unit, writes, range(100, 190, 10))
    assert unit.capped == {}
    await _w60_run(unit, writes, (190.0,))
    assert unit.capped == _W60_HELD


@pytest.mark.parametrize("gone", [None, math.nan, "unavailable"])
async def test_w60_a_valve_seen_open_whose_position_is_then_not_known_counts_as_open(
    hass: HomeAssistant, gone: object
) -> None:
    """Open for 170 s, then not known: held at 180 s, and held on, until it reports closed."""
    unit, writes = await _w60_stays_open(hass)
    await _w60_run(unit, writes, range(10, 181, 10))
    if gone == "unavailable":
        hass.states.async_set(VALVE, "unavailable")
    else:
        _w60_shows(hass, VALVE, gone)
    assert unit.capped == {}
    await _w60_run(unit, writes, (190.0,))
    assert unit.capped == _W60_HELD
    await _w60_run(unit, writes, range(200, 500, 10))
    assert unit.capped == _W60_HELD
    hass.states.async_set(VALVE, "closed", {"current_position": 0, "supported_features": 15})
    await _w60_run(unit, writes, (500.0, 510.0))
    assert unit.capped == {}
    assert _w41_alarms(unit) == {"sensor_lost"}


@pytest.mark.parametrize("ends", ["closed", "sensor_back", "handed_back"])
async def test_w60_the_hold_ends_with_the_valve_closed_the_sensor_back_or_control_off(
    hass: HomeAssistant, ends: str
) -> None:
    unit, writes = await _w60_stays_open(hass)
    await _w60_run(unit, writes, range(10, 200, 10))
    assert unit.capped == _W60_HELD
    if ends == "closed":
        _w60_shows(hass, VALVE, 5)
    elif ends == "sensor_back":
        sensor(hass, "25.0")
    await _w60_run(unit, writes, (200.0,), controlling=ends != "handed_back")
    assert unit.capped == {}
    assert "valve_not_closing" not in _w41_alarms(unit)


# Sensor and valve on one device, gone together: a close that failed is owed until it goes out, and
# a repeat that cannot be sent is no reason to hold the boiler's water by itself.


def _w60_ready(unit: MixingDrives, now: float) -> bool:
    return unit.ready(now, flow=35.0, hot_water=False) == frozenset({"floor"})


@pytest.mark.parametrize(
    ("reads", "valve_back", "sensor_back", "expected"),
    [
        pytest.param("unavailable", 400, 400, [400.0], id="both_at_once"),
        pytest.param("unavailable", 400, 200, [400.0], id="the_sensor_first"),
        pytest.param("unavailable", 300, 390, [300.0, 360.0], id="the_valve_first"),
        pytest.param("43.0", 400, 400, [400.0], id="too_hot"),
    ],
)
@pytest.mark.parametrize("entity", _W60_VALVES)
async def test_w60_an_idle_valve_gets_the_close_that_failed_once_it_is_there_again(
    hass: HomeAssistant,
    entity: str,
    reads: str,
    valve_back: int,
    sensor_back: int,
    expected: list[float],
) -> None:
    """0 % written before; the fault and the valve's loss come at 100 s. Once the close is out
    nothing more is written, and the valve can take X again 240 s after it."""
    log = _w41_services(hass)
    _w41_valve(hass, entity)
    told = hass.states.get(entity)
    assert told is not None
    unit = drives(hass, MixingDrive.POSITION, entity)
    sensor(hass, "25.0")
    assert await _w60_run(unit, log.writes, range(0, 100, 10)) == [(0.0, 0.0)]
    sensor(hass, reads)
    hass.states.async_set(entity, "unavailable")
    assert await _w60_run(unit, log.writes, range(100, 200, 10)) == []
    assert unit.status()[0]["drive_failed"] is True
    found = []
    for now in range(200, 1600, 10):
        if now == sensor_back:
            sensor(hass, "25.0")
        if now == valve_back:
            hass.states.async_set(entity, told.state, told.attributes)
        found += await _w60_run(unit, log.writes, (now,))
        assert unit.status()[0]["drive_failed"] is (now < valve_back)
        assert _w60_ready(unit, now + 9.0) is (now + 9.0 >= expected[-1] + 240.0)
    assert found == [(at, 0.0) for at in expected]
    assert unit.safety_alarms() == set()


async def test_w60_an_idle_valve_that_was_gone_with_no_close_to_send_gets_none(
    hass: HomeAssistant,
) -> None:
    log = _w41_services(hass)
    _w41_valve(hass)
    unit = drives(hass, MixingDrive.POSITION, VALVE)
    sensor(hass, "25.0")
    assert await _w60_run(unit, log.writes, range(0, 100, 10)) == [(0.0, 0.0)]
    hass.states.async_set(VALVE, "unavailable")
    await _w60_run(unit, log.writes, range(100, 400, 10))
    assert unit.status()[0]["drive_failed"] is False
    _w41_valve(hass)
    await _w60_run(unit, log.writes, range(400, 1500, 10))
    assert log.writes == [(VALVE, 0.0)]


@pytest.mark.parametrize("entity", _W60_VALVES)
@pytest.mark.parametrize("shown", [(0,), (5,), (60, 0), (None,)], ids=str)
async def test_w60_ten_minutes_offline_hold_nothing_with_the_valve_last_known_closed(
    hass: HomeAssistant, entity: str, shown: tuple[object, ...]
) -> None:
    """0 % written, the valve last reporting 5 % or less, or never a position: the boiler's water
    stays free for the other circuits."""
    writes = writes_of(hass)
    _w41_valve(hass, entity)
    _w60_shows(hass, entity, shown[0])
    unit = drives(hass, MixingDrive.POSITION, entity)
    sensor(hass, "25.0")
    assert await _w60_run(unit, writes, (0.0,)) == [(0.0, 0.0)]
    for now, position in zip((10, 50), shown, strict=False):
        _w60_shows(hass, entity, position)
        await _w60_run(unit, writes, (now,))
    hass.states.async_set(MIXED, "unavailable")
    hass.states.async_set(entity, "unavailable")
    for now in range(100, 700, 10):
        await _w60_run(unit, writes, (now,))
        assert unit.capped == {}
    assert unit.status()[0]["drive_failed"] is True
    assert _w41_alarms(unit) == {"sensor_lost"}


@pytest.mark.parametrize("reports", [True, False], ids=["reports_0", "never_reports"])
async def test_w60_repeats_that_fail_after_the_close_went_out_hold_nothing(
    hass: HomeAssistant, reports: bool
) -> None:
    """The loop had the valve open; the close went out at 10 s, the valve gone from 40 s on."""
    writes = writes_of(hass)
    _w41_valve(hass)
    _w60_shows(hass, VALVE, 0 if reports else None)
    unit = drives(hass, MixingDrive.POSITION, VALVE)
    sensor(hass, "25.0")
    [(_, opened)] = await _w60_run(unit, writes, (0.0,), claims=True)
    assert opened > 0
    hass.states.async_set(MIXED, "unavailable")
    assert await _w60_run(unit, writes, (10.0, 20.0, 30.0), claims=True) == [(10.0, 0.0)]
    hass.states.async_set(VALVE, "unavailable")
    for now in range(40, 700, 10):
        await _w60_run(unit, writes, (now,), claims=True)
        assert unit.capped == {}
    assert unit.status()[0]["drive_failed"] is True


@pytest.mark.parametrize("claims", [False, True], ids=["opened_by_hand", "regulating"])
@pytest.mark.parametrize("entity", _W60_VALVES)
async def test_w60_offline_with_the_valve_last_known_open_holds_at_180_s(
    hass: HomeAssistant, entity: str, claims: bool
) -> None:
    """Its last position was reported before the close, and counts all the same."""
    writes = writes_of(hass)
    _w41_valve(hass, entity)
    unit = drives(hass, MixingDrive.POSITION, entity)
    sensor(hass, "25.0")
    await _w60_run(unit, writes, (0.0,), claims=claims)
    _w60_shows(hass, entity, 60)
    await _w60_run(unit, writes, (10.0,), claims=claims)
    hass.states.async_set(MIXED, "unavailable")
    hass.states.async_set(entity, "unavailable")
    await _w60_run(unit, writes, range(20, 200, 10), claims=claims)
    assert unit.capped == {}
    await _w60_run(unit, writes, (200.0,), claims=claims)
    assert unit.capped == _W60_HELD
    await _w60_run(unit, writes, range(210, 700, 10), claims=claims)
    assert unit.capped == _W60_HELD
    assert _w41_alarms(unit) == {"sensor_lost", "valve_not_closing"}


@pytest.mark.parametrize(("written", "held"), [(40.0, True), (0.0, False)])
async def test_w60_a_valve_offline_since_a_restart_holds_only_if_it_was_written_open(
    hass: HomeAssistant, written: float, held: bool
) -> None:
    """No position is known in this session: what was last written decides."""
    writes = writes_of(hass)
    hass.states.async_set(MIXED, "unavailable")
    hass.states.async_set(VALVE, "unavailable")
    unit = drives(hass, MixingDrive.POSITION, VALVE)
    unit.restore({"floor": {"entity": VALVE, "drive": "position", "written": written}})
    await _w60_run(unit, writes, range(0, 180, 10))
    assert unit.capped == {}
    await _w60_run(unit, writes, range(180, 700, 10))
    assert unit.capped == (_W60_HELD if held else {})


async def test_w60_a_close_that_never_went_out_from_an_open_position_holds(
    hass: HomeAssistant,
) -> None:
    """The valve never reports a position: the write that failed is all there is to go by, and
    the hold ends as it goes out."""
    unit, writes = await _w60_stays_open(hass, shown=None)
    told = hass.states.get(VALVE)
    assert told is not None
    hass.states.async_set(VALVE, "unavailable")
    await _w60_run(unit, writes, range(10, 190, 10))
    assert unit.capped == {}
    await _w60_run(unit, writes, (190.0,))
    assert unit.capped == _W60_HELD
    hass.states.async_set(VALVE, told.state, told.attributes)
    assert await _w60_run(unit, writes, (200.0,)) == [(200.0, 0.0)]
    assert unit.capped == {}


async def test_w60_a_controller_s_close_is_written_as_before(hass: HomeAssistant) -> None:
    """Drive A has no minute's repeat: its lowest at once, and again every 5 minutes as any
    target it holds."""
    log = _w41_services(hass)
    sensor(hass, "29.0")
    _w41_target(hass, low=10.0, high=60.0, shown=35.0)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await _w60_run(unit, log.writes, (0.0,), claims=True)
    hass.states.async_set(MIXED, "unavailable")
    found = await _w60_run(unit, log.writes, range(10, 600, 10), claims=True)
    assert found == [(10.0, 10.0), (310.0, 10.0)]
    assert unit.capped == {}


# --- W58 (the rest): the rule in each circuit's status -----------------------------------------


async def test_w58_every_status_has_the_rule_key_and_a_controller_s_is_none(
    hass: HomeAssistant,
) -> None:
    """Hot water, its belief, the setpoint and the boiler's water are handed to every drive, drive
    A's too: it writes what it wrote, and its status has the key, with no rule."""
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(
        TARGET, "45", {"min": 10, "max": 60, "step": 0.5, "unit_of_measurement": "°C"}
    )
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await step(
        unit,
        0.0,
        (need(),),
        flow=70.0,
        setpoint=35.0,
        hot_water=True,
        hot_water_believed=True,
    )
    assert writes == [(TARGET, 30.0)]
    [status] = unit.status()
    assert "rule" in status
    assert status["rule"] is None


async def test_w58_a_valve_with_no_step_yet_has_no_rule(hass: HomeAssistant) -> None:
    sensor(hass)
    hass.states.async_set(VALVE, "closed", {"current_position": 0, "supported_features": 15})
    unit = drives(hass, MixingDrive.POSITION, VALVE)
    [status] = unit.status()
    assert status["rule"] is None
    await step(unit, 0.0, (need(claims=False),))  # closed: no claim
    assert unit.status()[0]["rule"] is None
