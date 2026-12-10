"""I28.4 in Home Assistant: the drives' entities read and written — a target in the entity's own
unit, on its step; a valve's position; what an entity cannot take; a step without its circuit's
need, the recognition period, a write that fails, a hand-back that fails, the store."""

from __future__ import annotations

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
        "floor": {"entity": CLIMATE, "drive": "target", "found": 25.0, "written": 30.5}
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
        "floor": {"entity": VALVE, "drive": "position", "found": None, "written": 140.0}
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
