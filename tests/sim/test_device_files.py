"""T9 (``docs/en/development/plans/plan-t-device-templates-2.md``): the simulator's writable setpoint
takes its device's behaviour from one of the plugin's device files — the file the plugin ships,
checked by the plugin's own rules. EMS-ESP's file: a setpoint that lapses at the file's time
unless repeated, and "off" as its setpoint 0, which stops heating while repeated and lapses as
any setpoint. ESPHome's file: a setpoint held through time, lost at the device's restart, then
back at its initial value. Without a file, the simulator is as before.

Every number checked here is the file's, read from it: the simulator holds no copy of it."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pytest
from custom_components.boiler_sim.device import (
    DeviceFileError,
    behaviour_of,
    device_folder,
    read_device,
)
from custom_components.boiler_sim.plant import boiler_setpoint
from custom_components.boiler_sim.simulation import (
    DeviceBehaviour,
    SimConfig,
    Simulation,
    WriteType,
    with_device,
)
from homeassistant.util.yaml import load_yaml_dict

START = 1_768_197_600.0  # 2026-01-12 06:00 UTC
PLUGIN = Path(__file__).resolve().parents[2] / "custom_components" / "vtherm_smart_boiler"
FILES = PLUGIN / "device_templates"
EMS_ESP = "ems_esp"
ESPHOME = "esphome_opentherm"
OUTDOOR = -5.0  # cold: on its own the boiler heats, the valves open


def the_file(name: str) -> dict[str, Any]:
    return load_yaml_dict(FILES / f"{name}.yaml")


def lapse_s() -> float:
    """EMS-ESP's lapse, as its file gives it."""
    return float(the_file(EMS_ESP)["behaviour"]["setpoint"]["expires_after_s"])


def off_c() -> float:
    """EMS-ESP's "off", as its file gives it."""
    return float(the_file(EMS_ESP)["behaviour"]["ch"]["off_setpoint_c"])


def sim(device: str | None, **changes: Any) -> Simulation:
    behaviour = None if device is None else read_device(device)
    return Simulation(SimConfig(device=behaviour, outdoor=OUTDOOR, **changes), START)


def own(s: Simulation) -> float:
    """What the boiler works to on its own regulation."""
    return boiler_setpoint(s.plant.boiler, s.outdoor)


# --- what the simulator takes from a file ----------------------------------------------------


def test_the_plugins_own_folder_is_read() -> None:
    """In the repository the plugin's files are under its own ``custom_components``; on a test
    instance beside the simulator's component (both in ``/config/custom_components``)."""
    assert device_folder() == FILES


def test_on_a_test_instance_the_files_beside_the_simulator_are_read(tmp_path: Path) -> None:
    components = tmp_path / "config" / "custom_components"
    beside = components / "vtherm_smart_boiler" / "device_templates"
    beside.mkdir(parents=True)
    (components / "boiler_sim").mkdir()
    assert device_folder(components / "boiler_sim") == beside
    with pytest.raises(DeviceFileError, match="not found"):
        device_folder(tmp_path / "elsewhere" / "custom_components" / "boiler_sim")


def test_ems_esps_file_gives_a_lapsing_setpoint_and_off_as_its_setpoint() -> None:
    behaviour = the_file(EMS_ESP)["behaviour"]
    device = read_device(EMS_ESP)
    assert device == DeviceBehaviour(
        device=EMS_ESP,
        write_type=WriteType.EXPIRING,
        expires_after_s=float(behaviour["setpoint"]["expires_after_s"]),
        ch_write_type=None,  # the file leaves the heating switch unknown: no switch is written
        off_setpoint=float(behaviour["ch"]["off_setpoint_c"]),
    )


def test_esphomes_file_gives_a_held_setpoint_and_a_held_switch() -> None:
    assert read_device(ESPHOME) == DeviceBehaviour(
        device=ESPHOME, write_type=WriteType.HELD, ch_write_type=WriteType.HELD
    )


@pytest.mark.parametrize(
    ("name", "why"),
    [
        pytest.param("otgw", "no route through an entity", id="a_gateway"),
        pytest.param("relay", "no route through an entity", id="a_relay"),
        pytest.param("other_entity", "not expiring or held", id="the_user_declares_it"),
        pytest.param("no_such_device", "no device file", id="missing"),
        pytest.param("../otgw", "no device file", id="outside_the_folder"),
    ],
)
def test_a_file_of_no_device_of_the_entity_path_is_refused(name: str, why: str) -> None:
    with pytest.raises(DeviceFileError, match=why):
        read_device(name)


def test_a_file_the_plugins_rules_refuse_is_refused() -> None:
    """EMS-ESP's "off" as 0 with a held setpoint would never fall back: the plugin's rule
    refuses the file, and so does the simulator."""
    data = the_file(EMS_ESP)
    data["behaviour"]["setpoint"]["write_type"] = "held"
    with pytest.raises(DeviceFileError, match="the plugin's rules refuse it"):
        behaviour_of(data, "ems_esp.yaml")


def _changed(change: Any) -> Any:
    """EMS-ESP's file with ``change`` made to its fields (a function of them, or the whole
    content in their place)."""
    data = the_file(EMS_ESP)
    if callable(change):
        change(data)
        return data
    return change


def _set(where: tuple[Any, ...], value: Any) -> Any:
    def change(data: dict[str, Any]) -> None:
        node = data
        for part in where[:-1]:
            node = node[part]
        if value is None:
            del node[where[-1]]
        else:
            node[where[-1]] = value

    return change


# I19.10 (the testing session's list, §3 item 8): what the plugin's schema refuses — shapes
# that crashed the simulator's reading before (a TypeError, a KeyError), and fields or words the
# plugin's rules alone did not see.
SCHEMA_REFUSED = [
    pytest.param({}, id="empty"),
    pytest.param([], id="a_list"),
    pytest.param(_set(("id",), None), id="no_id"),
    pytest.param(_set(("access",), None), id="no_access"),
    pytest.param(_set(("access",), 5), id="access_a_number"),
    pytest.param(_set(("access",), {"id": "ems_esp"}), id="access_a_mapping"),
    pytest.param(_set(("access",), []), id="access_empty"),
    pytest.param(_set(("access", 0), "ems_esp"), id="route_a_word"),
    pytest.param(_set(("behaviour",), ["setpoint"]), id="behaviour_a_list"),
    pytest.param(_set(("behaviour", "setpoint"), "expiring"), id="setpoint_a_word"),
    pytest.param(_set(("behaviour", "setpoint", "max_c"), 90), id="a_water_limit"),
    pytest.param(_set(("behaviour", "setpoint", "expires_after_s"), math.inf), id="seconds_inf"),
    pytest.param(_set(("behaviour", "setpoint", "expires_after_s"), 0), id="seconds_zero"),
    pytest.param(_set(("behaviour", "ch", "off_setpoint_c"), math.nan), id="celsius_nan"),
    pytest.param(_set(("behaviour", "ch", "off_setpoint_c"), 120), id="celsius_over_100"),
    pytest.param(_set(("behaviour", "setpoint", "write_type"), "eeprom"), id="an_unknown_word"),
    pytest.param(_set(("id",), 5), id="id_a_number"),
    pytest.param(_set(("id",), "ems_esp_copy"), id="id_not_the_file_name"),
]


@pytest.mark.parametrize("change", SCHEMA_REFUSED)
def test_what_the_plugins_schema_refuses_the_simulator_refuses_with_a_clear_error(
    change: Any,
) -> None:
    """I19.10: the simulator checks a file as the plugin's loader does — its schema first, then
    its rules — so a file of the wrong shape is refused with the file's name and the reason,
    never a crash."""
    with pytest.raises(DeviceFileError, match=r"^ems_esp\.yaml: the plugin's rules refuse it"):
        behaviour_of(_changed(change), "ems_esp.yaml")


def test_a_file_the_simulator_reads_is_refused_with_its_name(tmp_path: Path) -> None:
    """The same through the folder: a file of the wrong shape, read from the disk."""
    (tmp_path / "ems_esp.yaml").write_text("schema_version: 1\nid: ems_esp\naccess: 5\n", "utf-8")
    with pytest.raises(DeviceFileError, match="the plugin's rules refuse it"):
        read_device(EMS_ESP, tmp_path)


def test_without_a_file_the_simulator_is_as_before() -> None:
    config = SimConfig(write_type=WriteType.HELD, ch_write_type=WriteType.EXPIRING)
    assert with_device(config) is config
    s = Simulation(config, START)
    assert s.config == config
    assert s.plant.override_expires_s == SimConfig().override_expires_s


def test_the_files_write_types_and_lapse_replace_the_configurations() -> None:
    s = sim(EMS_ESP, write_type=WriteType.HELD, ch_write_type=WriteType.EXPIRING)
    assert s.config.write_type is WriteType.EXPIRING
    assert s.config.ch_write_type is WriteType.EXPIRING  # the file leaves it unknown: kept
    assert s.plant.override_expires_s == lapse_s()
    held = sim(ESPHOME, write_type=WriteType.EXPIRING, ch_write_type=WriteType.EXPIRING)
    assert (held.config.write_type, held.config.ch_write_type) == (WriteType.HELD,) * 2


# --- lapsing (EMS-ESP) -----------------------------------------------------------------------


def test_a_lapsing_setpoint_lapses_at_the_files_time() -> None:
    lapse = lapse_s()
    s = sim(EMS_ESP)
    s.entity_setpoint(START, 55.0)
    s.advance(START + lapse - 10.0)
    assert s.plant.override_active(s.t)
    assert s.last.setpoint == 55.0
    s.advance(START + lapse + 10.0)
    assert not s.plant.override_active(s.t)
    assert s.last.setpoint == own(s)  # back on its own regulation


def test_a_lapsing_setpoint_repeated_within_its_time_never_lapses() -> None:
    lapse = lapse_s()
    s = sim(EMS_ESP)
    t = START
    while t < START + 1800.0:
        s.entity_setpoint(t, 55.0)
        for step in range(0, int(lapse) - 5, 5):
            s.advance(t + step)
            assert s.plant.override_active(s.t)
        t += lapse - 5.0
    assert s.last.setpoint == 55.0


# --- held (ESPHome) --------------------------------------------------------------------------


def test_a_held_setpoint_is_kept_through_time() -> None:
    s = sim(ESPHOME)
    s.entity_setpoint(START, 55.0)
    s.advance(START + 6 * 3600.0)
    assert s.plant.override_active(s.t)
    assert s.last.setpoint == 55.0


@pytest.mark.parametrize("initial", [None, 15.0])
def test_a_held_setpoint_is_lost_at_a_restart_then_back_at_its_initial_value(
    initial: float | None,
) -> None:
    """The device restarts: out of reach, what it was given lost; back, it starts from its
    initial value (the user's own setting) — or from nothing, the boiler on its own."""
    s = sim(ESPHOME, initial_setpoint=initial)
    s.entity_setpoint(START, 55.0)
    s.entity_heating(START, True)
    s.advance(START + 600.0)
    s.restart_device(s.t, seconds=20.0)
    assert not s.plant.override_active(s.t)
    assert s.plant.heating_allowed(s.t) is None
    s.entity_setpoint(s.t + 5.0, 55.0)  # out of reach: not taken
    s.advance(s.t + 30.0)
    assert s.device_reachable()
    if initial is None:
        assert not s.plant.override_active(s.t)
        assert s.last.setpoint == own(s)
    else:
        assert s.plant.override_active(s.t)
        assert s.last.setpoint == initial
        s.advance(s.t + 6 * 3600.0)
        assert s.last.setpoint == initial  # held, as any write of its own
    s.entity_setpoint(s.t, 55.0)  # written again
    s.advance(s.t + 10.0)
    assert s.last.setpoint == 55.0


def test_a_held_device_starts_from_its_initial_value() -> None:
    s = sim(ESPHOME, initial_setpoint=15.0)
    assert s.plant.override_active(s.t)
    assert s.last.setpoint == 15.0


# --- "off" as setpoint 0 (EMS-ESP) -----------------------------------------------------------


def test_off_as_the_files_setpoint_stops_heating_while_repeated_then_lapses() -> None:
    lapse, off = lapse_s(), off_c()
    s = sim(EMS_ESP)
    s.advance(START + 600.0)
    assert s.last.demand  # cold: on its own it heats
    t = s.t
    for repeat in range(20):  # 0 every half lapse, for ten minutes
        s.entity_setpoint(t + repeat * lapse / 2, off)
        s.advance(t + (repeat + 1) * lapse / 2 - 1.0)
        assert s.plant.override_active(s.t)
        assert not s.last.demand
        assert not s.last.flame
        assert s.last.setpoint == off  # what the read-back shows
    s.advance(s.t + lapse + 15.0)
    assert not s.plant.override_active(s.t)
    assert s.last.demand  # lapsed: the boiler heats on its own again
    assert s.last.setpoint == own(s)


def test_a_setpoint_after_off_heats_again() -> None:
    s = sim(EMS_ESP)
    s.entity_setpoint(START, off_c())
    s.advance(START + 10.0)
    assert not s.last.demand
    s.entity_setpoint(s.t, 55.0)
    s.advance(s.t + 10.0)
    assert s.last.demand
    assert s.last.setpoint == 55.0


def test_off_as_a_setpoint_only_where_the_file_allows_it() -> None:
    """ESPHome's file stops heating by its switch: 0 there is no "off" but the instance's
    hand-back value — the boiler back on its own; without a file, likewise."""
    for device in (ESPHOME, None):
        s = sim(device)
        s.entity_setpoint(START, 55.0)
        s.entity_setpoint(START + 10.0, 0.0)
        s.advance(START + 20.0)
        assert not s.plant.override_active(s.t)
        assert s.last.demand


# --- changed in place (J4: a mode of the entity instance) ------------------------------------


def test_a_device_is_changed_in_place_and_back() -> None:
    s = Simulation(SimConfig(write_type=WriteType.HELD, outdoor=OUTDOOR), START)
    s.set_device(read_device(EMS_ESP), None)
    assert s.config.write_type is WriteType.EXPIRING
    assert s.plant.override_expires_s == lapse_s()
    s.entity_setpoint(START, 55.0)
    s.advance(START + lapse_s() + 10.0)
    assert not s.plant.override_active(s.t)
    s.set_device(read_device(ESPHOME), 15.0)
    assert (s.config.write_type, s.config.initial_setpoint) == (WriteType.HELD, 15.0)
    s.set_device(None, None)
    assert s.config == s.configured
    assert s.plant.override_expires_s == SimConfig().override_expires_s
