"""VT link: the rooms are the thermostats VT hands over and counts for its central boiler
(I12.7, I12.11), and capability detection."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from importlib.metadata import version
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler import vtherm_link
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.zone_call import VtThresholds, ZoneLoad
from custom_components.vtherm_smart_boiler.vtherm_link import (
    VT_OLDEST,
    VThermLink,
    ZoneAlgorithm,
    any_handed_over,
    holds_thermostats,
    not_counted,
    parents,
    power_in_watts,
    read_vt_thresholds,
    register_thermostat,
    room_name,
    rooms,
    thermostat_name,
    unregister_thermostat,
    vt_climates_registered,
    vt_supported,
)

from .harness import (
    VT_HELPER,
    VT_PLATFORM,
    FakeVtThermostat,
    FakeZones,
    vt_central_settings,
    vt_central_unticked,
)

# The installed vtherm_api: the pinned version, or the newest in the early warnings.
VTHERM_API = version("vtherm_api")


async def test_zones_from_vt_climate_entities(hass: HomeAssistant, zones: FakeZones) -> None:
    living = zones.add(
        "living",
        current_temperature=19.5,
        temperature=21.0,
        hvac_action="heating",
        valve_open_percent=80,
        on_percent=0.8,
    )
    bedroom = zones.add("bedroom", state="off")
    link = VThermLink(hass)
    states = {z.zone_id: z for z in link.zones()}
    assert set(states) == {living, bedroom}
    assert states[living].deficit == pytest.approx(1.5)
    assert states[living].valve_open == pytest.approx(0.8)
    assert states[living].calling is True
    assert states[living].reported_at is not None
    assert states[bedroom].heating_enabled is False
    missing = link.zone("climate.missing")
    assert missing.temperature is None
    assert missing.reported_at is None


async def test_the_rooms_are_the_thermostats_vts_central_boiler_counts(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I12.11: the rooms are the thermostats VT hands over whose ``entry_infos`` say its central
    boiler counts them (``used_by_controls_central_boiler``: only a clear true), sorted; the
    others it hands over are listed apart; one not handed over is neither. Each room is named by
    its thermostat's declared ``name``; one VT holds no thermostat for, by its entity ID."""
    assert not any_handed_over(hass) or holds_thermostats(hass)  # the stand-in, at most
    bedroom = zones.add("bedroom")
    living = zones.add("living")
    garage = zones.add("garage")
    zones.configure("garage", used_by_controls_central_boiler=False)
    odd = zones.add("odd")
    zones.configure("odd", used_by_controls_central_boiler="yes")
    late = zones.add("late", handed_over=False)
    assert rooms(hass) == sorted([bedroom, living])
    assert not_counted(hass) == sorted([garage, odd, zones.stand_in.entity_id])
    assert late not in rooms(hass) + not_counted(hass)
    link = VThermLink(hass)
    assert [z.zone_id for z in link.zones()] == link.rooms() == rooms(hass)  # nothing known before
    assert link.not_counted() == not_counted(hass)
    assert room_name(hass, living) == link.zone_name(living) == "fake living"
    assert room_name(hass, late) == late
    zones.thermostats["living"].name = ""
    assert room_name(hass, living) == living
    zones.configure("garage", used_by_controls_central_boiler=True)  # ticked in VT
    assert garage in rooms(hass)
    assert any_handed_over(hass)
    zones.withdraw()  # VT reloads them: none held now, handed over before in this run
    assert rooms(hass) == []
    assert not holds_thermostats(hass)
    assert any_handed_over(hass)


async def test_the_link_knows_its_rooms_while_vt_reloads_them(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I12.11, decision 3: a room VT stops — reloading it — stays a room of the link's, not
    known for a while, rather than gone; so does one the last run knew (``expect``) until VT
    hands it over. It goes once VT hands it over not counted, or once Home Assistant's registry
    no longer lists its entity; one never seen nor expected is none."""
    living, bedroom = zones.add("living"), zones.add("bedroom")
    link = VThermLink(hass)
    link.expect([living, "climate.last_run", "climate.gone"])
    er.async_get(hass).async_get_or_create(
        "climate", VT_PLATFORM, "last_run", suggested_object_id="last_run"
    )
    assert link.rooms() == sorted([bedroom, "climate.last_run", living])  # gone: no entity
    zones.withdraw()
    assert link.rooms() == sorted([bedroom, "climate.last_run", living])
    zones_now = {z.zone_id: z for z in link.zones()}
    assert zones_now[living] == ZoneState(living, started=False, room_sensor_lost=True)
    zones.hand_over()
    zones.configure("bedroom", used_by_controls_central_boiler=False)  # unticked in VT
    er.async_get(hass).async_remove("climate.last_run")
    assert link.rooms() == [living]
    assert VThermLink(hass).rooms() == [living]  # a new link knows what VT holds now


async def test_a_thermostat_whose_name_or_entity_cannot_be_read(hass: HomeAssistant) -> None:
    """Negative: a thermostat whose declared ``entity_id`` fails or is no text is no room nor
    counted apart; one whose ``name`` fails is named by its entity ID."""

    counted = {"used_by_controls_central_boiler": True}

    class Broken:
        entry_infos = counted

        @property
        def entity_id(self) -> str:
            raise RuntimeError("VT's property failed")

    class Nameless:
        entity_id = "climate.nameless"
        entry_infos = counted

        @property
        def name(self) -> str:
            raise RuntimeError("VT's property failed")

    register_thermostat(hass, Broken())
    register_thermostat(hass, type("Odd", (), {"entity_id": 3, "entry_infos": {}})())
    register_thermostat(hass, Nameless())
    assert rooms(hass) == ["climate.nameless"]
    assert not_counted(hass) == []
    assert room_name(hass, "climate.nameless") == "climate.nameless"


async def test_vts_climates_in_the_registry_tell_that_vt_has_thermostats(
    hass: HomeAssistant,
) -> None:
    """I12.11: Home Assistant's registry — no state of VT's — says whether VT has climates: a
    disabled one, or one of another integration or domain, does not count."""
    registry = er.async_get(hass)
    assert not vt_climates_registered(hass)
    registry.async_get_or_create("climate", "generic_thermostat", "hall")
    registry.async_get_or_create("select", VT_PLATFORM, "central_mode")
    off = registry.async_get_or_create(
        "climate", VT_PLATFORM, "off", disabled_by=er.RegistryEntryDisabler.USER
    )
    assert off.disabled_by is not None
    assert not vt_climates_registered(hass)
    registry.async_get_or_create("climate", VT_PLATFORM, "living")
    assert vt_climates_registered(hass)


async def test_a_zone_vt_has_not_handed_over_is_not_known(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I12.7: no attribute fallback — a zone whose thermostat VT started before the plugin
    registered is not known, whatever its climate shows: not started, no mode, never read."""
    late = zones.add("late", handed_over=False, hvac_action="heating", valve_open_percent=80)
    zone = VThermLink(hass).zone(late)
    assert zone == ZoneState(late, started=False, room_sensor_lost=True)
    assert not zone.is_known(dt_util.utcnow().timestamp(), None)


async def test_nothing_of_smartpi_is_read(hass: HomeAssistant, zones: FakeZones) -> None:
    """I12.9: SmartPI's diagnostic sensor, named in VT's ``specific_states``, is not read, nor
    its learning flag, nor VT's Auto-TPI keys; a SmartPI room is judged like any other."""
    living = zones.add(
        "living",
        specific_states={"regulation_diagnostics": "sensor.diag", "smartpi_learning_enabled": True},
    )
    zones.configure("living", proportional_function="smartpi")
    hass.states.async_set("sensor.diag", "bootstrap_hysteresis")
    link = VThermLink(hass)
    zone = link.zone(living)
    assert not hasattr(zone, "smartpi_learning_phase")
    algorithm = link.zone_algorithm(living)
    for gone in ("proportional_function", "smartpi_learning", "auto_tpi", "uses_water_data"):
        assert not hasattr(algorithm, gone), gone


async def test_zone_temperatures_follow_the_unit_system(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    hass.config.units = US_CUSTOMARY_SYSTEM
    living = zones.add("living", current_temperature=68.0, temperature=69.8)
    zone = VThermLink(hass).zone(living)
    assert zone.temperature == pytest.approx(20.0)
    assert zone.target == pytest.approx(21.0)


async def test_vts_central_mode_is_not_read(hass: HomeAssistant) -> None:
    """I12.11 (gap 12): VT's central mode is VT's to apply through the rooms' demand — the
    plugin no longer reads its select."""
    assert not hasattr(VThermLink(hass), "central_mode")


async def test_capabilities_without_vt(hass: HomeAssistant) -> None:
    link = VThermLink(hass)
    await link.async_detect()
    capabilities = link.capabilities()
    assert capabilities.vt_loaded is False
    assert capabilities.vt_version is None
    assert capabilities.vtherm_api_version == VTHERM_API
    assert not hasattr(capabilities, "smartpi_loaded")  # I12.9


async def test_the_api_version_is_read_once_off_the_event_loop(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P30: reading package metadata is disk I/O — once, in the executor, not every update."""
    import threading

    from custom_components.vtherm_smart_boiler import vtherm_link

    threads: list[bool] = []
    real = vtherm_link.version

    def counted(name: str) -> str:
        threads.append(threading.current_thread() is threading.main_thread())
        return real(name)

    monkeypatch.setattr(vtherm_link, "version", counted)
    link = VThermLink(hass)
    await link.async_detect()
    for _ in range(5):
        assert link.capabilities().vtherm_api_version == VTHERM_API
    assert threads == [False]  # once, not in the loop's thread


async def test_zone_algorithm_from_entry_infos(hass: HomeAssistant, zones: FakeZones) -> None:
    """I12.7: a zone's settings from its thermostat's ``entry_infos`` (VT 10.6.5 ``const.py``)
    — whether VT's central boiler counts it, its type and its cycle; not known for a zone VT has
    not handed over, whatever its climate shows. A value of another kind tells nothing."""
    counted = zones.add("counted")
    zones.configure(
        "counted",
        used_by_controls_central_boiler=True,
        thermostat_type="thermostat_over_switch",
        cycle_min=5,
    )
    left_out = zones.add("left_out")
    zones.configure(
        "left_out", used_by_controls_central_boiler=False, thermostat_type="thermostat_over_valve"
    )
    odd = zones.add("odd")
    zones.configure("odd", used_by_controls_central_boiler="yes", thermostat_type=3, cycle_min=0)
    late = zones.add("late", handed_over=False, configuration={"is_used_by_central_boiler": True})
    link = VThermLink(hass)
    assert link.zone_algorithm(counted) == ZoneAlgorithm(True, "thermostat_over_switch", 5.0, True)
    assert link.zone_algorithm(counted).switches_on_off
    assert link.zone_algorithm(left_out).used_by_central_boiler is False
    assert not link.zone_algorithm(left_out).switches_on_off
    assert link.zone_algorithm(odd) == ZoneAlgorithm(known=True)
    assert link.zone_algorithm(late) == ZoneAlgorithm()
    assert link.zone_algorithm("climate.missing") == ZoneAlgorithm()
    zones.stand_in.entry_infos = None  # VT's settings cannot be read
    assert not link.zone_algorithm(counted).known


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("10.1.0", False),  # takes the registration, never creates the manager (Q3.1)
        ("10.5.1", False),
        ("10.6.3", False),
        ("10.6.4.beta1", False),  # a beta is not a supported install: under-claimed
        ("10.6.4", True),  # VT 10.6.5's manifest says 10.6.4
        ("10.6.5", True),
        ("10.6.6.beta2", True),
        ("10.10.0", True),
        (None, None),  # unknown: capability detection decides
        ("not a version", None),
        ("", None),
    ],
)
def test_vt_versions_the_plugin_supports(version: str | None, expected: bool | None) -> None:
    """I12.6: the oldest VT supported is 10.6.5, compared as 10.6.4 — what its manifest says."""
    assert vt_supported(version) is expected
    assert VT_OLDEST == "10.6.4"


async def test_vt_is_loaded_only_with_a_loaded_entry(hass: HomeAssistant) -> None:
    from homeassistant.config_entries import ConfigEntryState
    from pytest_homeassistant.common import MockConfigEntry

    hass.config.components.add("versatile_thermostat")
    entry = MockConfigEntry(domain="versatile_thermostat", state=ConfigEntryState.SETUP_ERROR)
    entry.add_to_hass(hass)
    assert not VThermLink(hass).capabilities().vt_loaded  # set up, but its entries failed
    entry.mock_state(hass, ConfigEntryState.LOADED)
    assert VThermLink(hass).capabilities().vt_loaded


async def test_a_rooms_thermometer_from_entry_infos_decides_its_trust(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I12, decision 8: the room's thermometer is the sensor the thermostat's ``entry_infos``
    names (VT 10.6.5 ``temperature_sensor_entity_id``), the user's device: unavailable, unknown or
    gone, the room's temperature is not trusted — VT keeps its last view and still runs the zone
    on it. A steady thermometer stays fine, however long ago it changed."""
    living = zones.add("living", current_temperature=20.0, hvac_action="idle")
    thermometer = zones.thermostats["living"].thermometer
    link = VThermLink(hass)
    stop = link.start(dt_util.utcnow().timestamp() - 60.0)
    assert link.zone(living).room_sensor_lost is False
    for state in ("unavailable", "unknown"):
        hass.states.async_set(thermometer, state)
        zone = link.zone(living)
        assert zone.room_sensor_lost is True
        assert zone.temperature == 20.0  # VT's view is kept: VT still runs the zone on it
    hass.states.async_remove(thermometer)
    assert link.zone(living).room_sensor_lost is True
    hass.states.async_set(thermometer, "19.0")
    assert link.zone(living).room_sensor_lost is False
    # A thermostat whose entry_infos names no thermometer: nothing to judge by — trusted.
    zones.stand_in.entry_infos = {}
    zones.thermostats["living"].thermometer = ""
    assert link.zone(living).room_sensor_lost is False
    stop()


async def test_vts_safety_event_leaves_a_room_out_until_it_ends(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I12, decision 8: VT's safety event (``versatile_thermostat_safety_event``, VT 10.6.5
    ``feature_safety_manager.py``: ``type`` start or end, the thermostat in ``entity_id``) takes
    the room out of the curve's judgement until it ends. Another thermostat's event, one of
    another type or without a thermostat changes nothing; a thermostat VT hands over anew — VT
    reloaded it — is not taken for the old one; once stopped, the link hears no more."""
    living = zones.add("living", hvac_action="idle")
    bedroom = zones.add("bedroom", hvac_action="idle")
    link = VThermLink(hass)
    stop = link.start(dt_util.utcnow().timestamp() - 60.0)

    def lost() -> list[str]:
        return [z.zone_id for z in link.zones() if z.room_sensor_lost]

    zones.vt_event("living", "safety", start=True)
    await hass.async_block_till_done()
    assert lost() == [living]
    for data in ({"type": "start"}, {"type": "pause", "entity_id": bedroom}, {"entity_id": 3}):
        hass.bus.async_fire("versatile_thermostat_safety_event", data)
    await hass.async_block_till_done()
    assert lost() == [living]
    zones.vt_event("living", "safety", start=False)
    await hass.async_block_till_done()
    assert lost() == []
    zones.vt_event("bedroom", "safety", start=True)
    await hass.async_block_till_done()
    assert lost() == [bedroom]
    old = zones.thermostats["bedroom"]
    unregister_thermostat(hass, old)  # VT reloads it: a new thermostat handed over
    renewed = replace(old)
    register_thermostat(hass, renewed)
    assert lost() == []  # forgotten with the old thermostat
    stop()
    zones.vt_event("living", "safety", start=True)
    await hass.async_block_till_done()
    assert lost() == []


async def test_a_room_counts_only_once_vt_measured_it_after_the_plugins_start(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I12, decision 8: after the plugin starts, a room's temperature counts only once VT's
    ``last_temperature_measure`` for it — through ``vtherm_api`` only — is newer than the
    start; one VT never handed over has no such clock: never trusted."""
    living = zones.add("living", hvac_action="idle")
    away = zones.add("bedroom", handed_over=False, hvac_action="idle")
    link = VThermLink(hass)
    start = dt_util.utcnow()
    stop = link.start(start.timestamp())
    thermostat = zones.thermostats["living"]
    thermostat.measured = start - timedelta(minutes=5)
    assert link.zone(living).room_sensor_lost is True
    thermostat.measured = start
    assert link.zone(living).room_sensor_lost is True  # not newer than the start
    thermostat.measured = start + timedelta(seconds=1)
    assert link.zone(living).room_sensor_lost is False
    assert link.zone(away).room_sensor_lost is True
    stop()


async def test_a_rooms_safety_delay_comes_from_vt_and_its_age_never_leaves_it_out(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I19.5: each room carries its thermostat's safety delay in VT (``safety_delay_min`` in its
    ``entry_infos``, in minutes: its own setting over the central entry's), for the quiet
    thermometer's warning; without one VT's default of 60 minutes stands, and so for a delay of
    another type, negative or not a number. However old VT's last measurement, the room stays
    trusted (the owner's choice of 2026-12-06); a thermostat VT has not handed over has none."""
    living = zones.add("living", hvac_action="idle")
    away = zones.add("bedroom", handed_over=False, hvac_action="idle")
    link = VThermLink(hass)
    stop = link.start((dt_util.utcnow() - timedelta(days=2)).timestamp())
    thermostat = zones.thermostats["living"]
    assert "safety_delay_min" not in thermostat.entry_infos
    assert link.zone(living).safety_delay_s == 3600.0  # VT's default
    zones.stand_in.entry_infos["safety_delay_min"] = 20  # VT's central entry's
    assert link.zone(living).safety_delay_s == 1200.0
    zones.configure("living", safety_delay_min=30)  # the thermostat's own, over the central one
    assert link.zone(living).safety_delay_s == 1800.0
    for wrong in ("30", True, -1, float("nan"), [30]):
        zones.configure("living", safety_delay_min=wrong)
        assert link.zone(living).safety_delay_s == 3600.0, wrong
    thermostat.measured = dt_util.utcnow() - timedelta(days=1)  # quiet for a day
    assert link.zone(living).room_sensor_lost is False
    assert link.zone(away).safety_delay_s is None
    stop()


@pytest.mark.parametrize("source", ["sensor", "vt_event", "vt_off_reason", "none"])
async def test_a_rooms_window_is_open_by_vt_or_by_its_sensor(
    hass: HomeAssistant, zones: FakeZones, source: str
) -> None:
    """I12.10 (gap 22): a room's window is open while VT holds it off for a window
    (``hvac_off_reason`` ``hvac_off_window_detection``), VT's automatic window detection says so
    (``versatile_thermostat_window_auto_event`` start, until its end), or the window sensor the
    thermostat's ``entry_infos`` names (``window_sensor_entity_id``) reads on."""
    living = zones.add("living", hvac_action="idle")
    link = VThermLink(hass)
    stop = link.start(dt_util.utcnow().timestamp() - 60.0)
    assert link.zone(living).window_open is False
    if source == "sensor":
        hass.states.async_set(zones.thermostats["living"].window_sensor, "on")
    elif source == "vt_event":
        zones.vt_event("living", "window_auto", start=True)
        await hass.async_block_till_done()
    elif source == "vt_off_reason":
        reason = {"hvac_off_reason": "hvac_off_window_detection"}
        zones.set("living", "off", hvac_action="off", specific_states=reason)
    else:
        zones.set("living", "off", specific_states={"hvac_off_reason": "hvac_off_manual"})
    assert link.zone(living).window_open is (source != "none")
    # I16.1: since when the window is open, where its sensor tells: its last change.
    sensor = hass.states.get(zones.thermostats["living"].window_sensor)
    assert sensor is not None
    since = sensor.last_changed.timestamp() if source == "sensor" else None
    assert link.zone(living).window_since == since
    if source == "vt_event":
        zones.vt_event("living", "window_auto", start=False)
        await hass.async_block_till_done()
        assert link.zone(living).window_open is False
    stop()


@pytest.mark.parametrize(
    ("reason", "central_off"),
    [
        ("hvac_off_central_mode", True),
        ("hvac_off_manual", False),
        ("hvac_off_window_detection", False),
        (None, False),
        (7, False),  # wrong type
    ],
)
async def test_a_room_off_by_vts_central_mode(
    hass: HomeAssistant, zones: FakeZones, reason: object, central_off: bool
) -> None:
    """The owner's decision of 2026-12-07: a room VT holds off by its central mode ("Stopped";
    ``hvac_off_reason`` ``hvac_off_central_mode``, VT 10.4.0 to 10.6.5) is told apart from one off
    for another reason, or for none, so VT's "off" is then followed at once."""
    living = zones.add("living", hvac_action="idle")
    link = VThermLink(hass)
    stop = link.start(dt_util.utcnow().timestamp() - 60.0)
    assert link.zone(living).central_off is False
    zones.set("living", "off", hvac_action="off", specific_states={"hvac_off_reason": reason})
    assert link.zone(living).central_off is central_off
    stop()


async def test_a_rooms_humidity_from_the_sensor_vt_names(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I20.4: a room's relative humidity is the humidity sensor the thermostat's
    ``entry_infos`` names (``humidity_sensor_entity_id``) — the user's device; ``vtherm_api``
    declares no humidity. None where VT names none, its humidity feature is off there, or the
    sensor reads no number."""
    living = zones.add("living", hvac_action="idle")
    link = VThermLink(hass)
    stop = link.start(dt_util.utcnow().timestamp() - 60.0)
    assert link.zone(living).humidity is None  # VT names none
    zones.configure("living", humidity_sensor_entity_id="sensor.living_humidity")
    assert link.zone(living).humidity is None  # no state yet
    hass.states.async_set("sensor.living_humidity", "57.5")
    assert link.zone(living).humidity == 57.5
    for unreadable in ("unavailable", "unknown", "nan", "inf", "wet", "-5", "100.5", "150"):
        hass.states.async_set("sensor.living_humidity", unreadable)
        assert link.zone(living).humidity is None, unreadable
    hass.states.async_set("sensor.living_humidity", "57.5")
    zones.configure("living", use_humidity_feature=False)  # VT reads none there
    assert link.zone(living).humidity is None
    stop()


async def test_a_zones_underlying_entities_are_read_from_its_entry_infos(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I12.7: what a thermostat drives, from its ``entry_infos`` (VT 10.6.5
    ``underlying_entity_ids``). Negative: a zone VT has not handed over, or settings without the
    list, cannot be read — ``None``; items that are not entity IDs are left out."""
    from custom_components.vtherm_smart_boiler.vtherm_link import zone_underlying_entities

    living = zones.add("living")
    late = zones.add("late", handed_over=False)
    assert zone_underlying_entities(hass, "climate.not_registered") is None
    assert zone_underlying_entities(hass, living) is None  # no list
    zones.configure("living", underlying_entity_ids=["switch.valve", "", 7, None])
    zones.configure("late", underlying_entity_ids=["switch.valve"])
    assert zone_underlying_entities(hass, living) == ("switch.valve",)
    assert zone_underlying_entities(hass, late) is None  # not handed over
    zones.configure("living", underlying_entity_ids="switch.valve")
    assert zone_underlying_entities(hass, living) is None  # not a list
    zones.stop("living")
    assert zone_underlying_entities(hass, living) is None


async def test_each_rooms_devices_are_found_with_their_room(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I8.8c: the devices a circuit's form offers — each room's own, with the room, in the
    rooms' order; a room whose list cannot be read offers none; a device two rooms name stays
    the first's; a thermostat VT's central boiler does not count offers none (I12.11)."""
    from custom_components.vtherm_smart_boiler.vtherm_link import room_devices

    living, bedroom = zones.add("living"), zones.add("bedroom")
    zones.add("hall")  # no list: nothing to offer
    zones.add("garage")
    zones.configure("garage", used_by_controls_central_boiler=False, underlying_entity_ids=["s.g"])
    assert room_devices(hass) == {}
    zones.configure("living", underlying_entity_ids=["switch.radiator", "switch.loop"])
    zones.configure("bedroom", underlying_entity_ids=["switch.loop"])
    assert room_devices(hass) == {"switch.loop": bedroom, "switch.radiator": living}


async def test_only_climates_of_the_boilers_devices_count_as_its_thermostat(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """X5.19: an ``opentherm_gw`` climate, or a climate on a device that carries a boiler
    entity, among a zone's underlying entities (its ``entry_infos``). Negative: a switch of the
    gateway, a climate of another device, an underlying climate not registered, a zone VT has
    not handed over."""
    from homeassistant.helpers import device_registry as dr
    from pytest_homeassistant.common import MockConfigEntry

    from custom_components.vtherm_smart_boiler.vtherm_link import zones_on_boiler_thermostat

    registry = er.async_get(hass)
    owner = MockConfigEntry(domain="mqtt")
    owner.add_to_hass(hass)
    boiler = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id, identifiers={("mqtt", "boiler")}
    )
    room = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id, identifiers={("mqtt", "room")}
    )
    flame = registry.async_get_or_create(
        "binary_sensor", "mqtt", "flame", device_id=boiler.id
    ).entity_id
    gateway = registry.async_get_or_create("climate", "opentherm_gw", "gw").entity_id
    gateway_switch = registry.async_get_or_create("switch", "opentherm_gw", "gw-ch").entity_id
    on_boiler = registry.async_get_or_create("climate", "mqtt", "thermostat", device_id=boiler.id)
    elsewhere = registry.async_get_or_create("climate", "mqtt", "trv", device_id=room.id)
    cases = {
        "gateway": [gateway],
        "boiler_device": [on_boiler.entity_id],
        "switch_of_gateway": [gateway_switch],
        "other_device": [elsewhere.entity_id],
        "not_registered": ["climate.nowhere"],
    }
    found: dict[str, list[str]] = {}
    for name, underlying in cases.items():
        zone = zones.add(name)
        zones.configure(name, underlying_entity_ids=underlying)
        found[name] = zones_on_boiler_thermostat(hass, [zone], [flame])
    assert {name for name, zones_found in found.items() if zones_found} == {
        "gateway",
        "boiler_device",
    }
    zone = zones.entities["boiler_device"]
    assert zones_on_boiler_thermostat(hass, [zone], []) == []  # no boiler entity on that device
    late = zones.add("late", handed_over=False)
    zones.configure("late", underlying_entity_ids=[gateway])
    assert zones_on_boiler_thermostat(hass, [late], [flame]) == []


async def test_the_rooms_in_an_area_by_the_registry(hass: HomeAssistant, zones: FakeZones) -> None:
    """I8 (F2), I12.11: a circuit's area shortcut — the rooms whose entity, or else its device,
    Home Assistant's registries put in the area, in the rooms' order. Negative: a thermostat VT
    does not count, a room elsewhere, one outside the registry."""
    from homeassistant.helpers import area_registry as ar
    from homeassistant.helpers import device_registry as dr
    from pytest_homeassistant.common import MockConfigEntry

    from custom_components.vtherm_smart_boiler.vtherm_link import rooms_in_area

    area = ar.async_get(hass).async_create("Ground floor")
    registry = er.async_get(hass)
    living, bedroom, garage = zones.add("living"), zones.add("bedroom"), zones.add("garage")
    zones.configure("garage", used_by_controls_central_boiler=False)
    for entity in (living, garage):
        registry.async_update_entity(entity, area_id=area.id)
    source = MockConfigEntry(domain=VT_PLATFORM)
    source.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=source.entry_id, identifiers={(VT_PLATFORM, "hall")}
    )
    dr.async_get(hass).async_update_device(device.id, area_id=area.id)
    hall = zones.add("hall")
    registry.async_update_entity(hall, device_id=device.id)
    register_thermostat(
        hass,
        type(
            "Unregistered",
            (),
            {"entity_id": "climate.unregistered", "entry_infos": zones.stand_in.entry_infos
             | {"used_by_controls_central_boiler": True}},
        )(),
    )  # fmt: skip
    assert rooms_in_area(hass, area.id) == [hall, living]
    assert bedroom not in rooms_in_area(hass, area.id)
    assert rooms_in_area(hass, "elsewhere") == []


# --- I12: VT's central boiler's commands, settings and event, read only ---------------------


@pytest.mark.parametrize(
    ("raw", "parsed"),
    [
        ("switch.r/switch.turn_on", ("switch.r", "switch", "turn_on", None, None)),
        (  # a template in the value, "/" included (VT 10.6.1)
            "input_boolean.h/input_boolean.turn_on/value:{{ 1/2 }}",
            ("input_boolean.h", "input_boolean", "turn_on", "value", "{{ 1/2 }}"),
        ),
        (
            " climate.b / climate.set_hvac_mode / hvac_mode : heat ",
            ("climate.b", "climate", "set_hvac_mode", "hvac_mode", "heat"),
        ),
        ("switch.r/switch.turn_on/", None),  # an empty attribute part
        ("switch.r/switch.turn_on/value", None),  # no "attribute:value"
        ("switch.r", None),
        ("switch/switch.turn_on", None),  # no entity ID
        ("switch.r/turn_on", None),  # no service domain
        ("a/b/c/d", None),
        ("", None),
        (None, None),
        (5, None),
    ],
)
def test_vt_commands_are_read_in_vts_documented_format(raw: object, parsed: tuple | None) -> None:
    from custom_components.vtherm_smart_boiler.vtherm_link import VtCommand, parse_vt_command

    assert parse_vt_command(raw) == (None if parsed is None else VtCommand(*parsed))


ON = f"{VT_HELPER}/input_boolean.turn_on"
OFF = f"{VT_HELPER}/input_boolean.turn_off"


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        ((ON, OFF), (None, None)),
        ((ON.replace("input_boolean.turn", "homeassistant.turn"), OFF), (None, None)),
        ((None, None), ("vt_central_boiler_not_set", None)),  # unticked: VT deletes both
        ((None, OFF), ("vt_central_boiler_not_set", None)),
        ((ON, None), ("vt_central_boiler_not_set", None)),
        (("switch.r/switch.turn_on", OFF), ("vt_command_not_helper", "switch.r")),
        ((ON, "switch.r/switch.turn_off"), ("vt_command_not_helper", "switch.r")),
        ((OFF, ON), ("vt_command_not_helper", VT_HELPER)),  # the other way round
        ((f"{VT_HELPER}/input_boolean.toggle", OFF), ("vt_command_not_helper", VT_HELPER)),
        ((f"{ON}/value:1", OFF), ("vt_command_not_helper", VT_HELPER)),
        (("nonsense", OFF), ("vt_command_not_helper", "nonsense")),
    ],
)
def test_vts_central_boiler_must_switch_the_helper_alone(
    settings: tuple[str | None, str | None], expected: tuple[str | None, str | None]
) -> None:
    """I12: set up with both commands, the activation turning the helper on, the deactivation
    turning it off — else the problem, and the entity a command targets instead."""
    from custom_components.vtherm_smart_boiler.vtherm_link import VtCentralBoiler

    problem, target = VtCentralBoiler(*settings).check(VT_HELPER)
    assert (None if problem is None else problem.value, target) == expected


async def test_vts_central_boiler_settings_come_from_the_newest_thermostat(
    hass: HomeAssistant,
) -> None:
    """I12: read from ``entry_infos`` of the newest thermostat VT handed over that gives them —
    its own settings merged over VT's central entry's; none handed over in this run, or none
    giving them: not known; none held now (VT reloading them), the last ones handed over in
    this run stand. Nothing of VT is written."""
    from custom_components.vtherm_smart_boiler.vtherm_link import VtCentralBoiler, vt_central_boiler

    handed: list[Any] = []

    def hand(thermostat: Any) -> None:
        handed.append(thermostat)
        register_thermostat(hass, thermostat)

    assert vt_central_boiler(hass) is None
    hand(FakeVtThermostat(entry_infos=None, unique_id="first"))  # type: ignore[arg-type]
    assert vt_central_boiler(hass) is None  # none gives them
    hand(FakeVtThermostat(unique_id="older"))
    assert vt_central_boiler(hass) == VtCentralBoiler(ON, OFF)
    unticked = vt_central_unticked()
    hand(FakeVtThermostat(entry_infos=unticked, unique_id="newer"))
    assert vt_central_boiler(hass) == VtCentralBoiler(None, None)

    class Broken:
        unique_id = "broken"

        @property
        def entry_infos(self) -> dict:
            raise RuntimeError("VT's property failed")

    hand(Broken())
    hand(FakeVtThermostat(entry_infos=None, unique_id="none"))  # type: ignore[arg-type]
    assert vt_central_boiler(hass) == VtCentralBoiler(None, None)  # passed over
    hand(
        FakeVtThermostat(
            entry_infos={"central_boiler_activation_service": "  ", "other": 1}, unique_id="blank"
        )
    )
    assert vt_central_boiler(hass) == VtCentralBoiler(None, None)
    for thermostat in handed:
        unregister_thermostat(hass, thermostat)
    assert vt_central_boiler(hass) == VtCentralBoiler(None, None)  # the last, this run
    hass.data.pop("vtherm_smart_boiler_vt_central_boiler")  # a new run
    assert vt_central_boiler(hass) is None


@pytest.mark.parametrize(
    ("delay", "read"),
    [(0, 0.0), (120, 120.0), (90.0, 90.0), (-10, None), ("60", None), (True, None), (None, None)],
)
async def test_vts_activation_delay_is_read_from_its_settings(
    hass: HomeAssistant, delay: object, read: float | None
) -> None:
    """I16.4: VT's central boiler activation delay, from the newest thermostat VT handed over
    that gives it (VT 10.6.5 ``const.py`` 237); none handed over: not known."""
    from custom_components.vtherm_smart_boiler.vtherm_link import VThermLink, vt_activation_delay

    assert vt_activation_delay(hass) is None
    thermostat = FakeVtThermostat(
        entry_infos=vt_central_settings(central_boiler_activation_delay_sec=delay)
    )
    register_thermostat(hass, thermostat)
    assert vt_activation_delay(hass) == read
    assert VThermLink(hass).activation_delay() == read
    unregister_thermostat(hass, thermostat)


@pytest.mark.parametrize(
    ("data", "said"),
    [
        ({"central_boiler": True}, (True, None)),
        ({"central_boiler": False, "delayed_activation_sec": 30}, (True, None)),
        ({"delayed_activation_sec": 120}, (False, 120.0)),
        ({"delayed_activation_sec": 0}, None),
        ({"delayed_activation_sec": True}, None),
        ({"delayed_activation_sec": float("inf")}, None),
        ({"delayed_activation_sec": "60"}, None),
        ({}, None),
    ],
)
def test_vts_central_boiler_event_is_read(data: dict, said: tuple | None) -> None:
    """I12: VT's event — its command went out, or its activation delay starts, a positive
    number of seconds; anything else is not read."""
    from custom_components.vtherm_smart_boiler.vtherm_link import (
        VtBoilerEvent,
        read_central_boiler_event,
    )

    assert read_central_boiler_event(data) == (None if said is None else VtBoilerEvent(*said))


def test_vts_central_boiler_event_is_named_as_vtherm_api_names_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The name from ``vtherm_api``; where it lacks it, the name VT has always given it."""
    import sys

    from custom_components.vtherm_smart_boiler.vtherm_link import (
        CENTRAL_BOILER_EVENT,
        central_boiler_event,
    )

    assert central_boiler_event() == CENTRAL_BOILER_EVENT
    monkeypatch.setitem(sys.modules, "vtherm_api.const", None)  # an import that fails
    assert central_boiler_event() == CENTRAL_BOILER_EVENT


async def test_a_relay_a_vt_zone_drives_or_of_the_gateway_is_found(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """R2: a device any thermostat VT handed over lists in its ``entry_infos`` (I12.7) — a zone
    of the plugin's or not; a thermostat VT has not handed over is not seen."""
    from custom_components.vtherm_smart_boiler.vtherm_link import (
        relay_of_boiler_interface,
        relay_used_by_zone,
    )

    registry = er.async_get(hass)
    zone = zones.add("room")
    zones.configure("room", underlying_entity_ids=["switch.heater"])
    zones.add("late", handed_over=False)
    zones.configure("late", underlying_entity_ids=["switch.other_heater"])
    assert relay_used_by_zone(hass, "switch.heater")
    assert not relay_used_by_zone(hass, "switch.relay")
    assert not relay_used_by_zone(hass, "switch.other_heater")
    gateway = registry.async_get_or_create("switch", "opentherm_gw", "ch").entity_id
    assert relay_of_boiler_interface(hass, gateway)
    assert relay_of_boiler_interface(hass, zone)  # a VT entity
    assert not relay_of_boiler_interface(hass, "switch.relay")  # not registered


async def test_a_room_is_named_by_its_thermostat_not_by_vts_climate(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I12.11: a room's name is its thermostat's declared ``name`` — never its climate's state
    nor its registry entry, which are VT's entities."""
    living = zones.add("living")
    zones.thermostats["living"].name = "Salon"
    hass.states.async_set(living, "heat", {"friendly_name": "Living room"})
    er.async_get(hass).async_update_entity(living, name="Lounge")
    assert room_name(hass, living) == "Salon"


# --- a room's name while VT holds no thermostat for it (testbed round 2) -----------------------


async def test_a_room_keeps_its_last_name_while_vt_holds_no_thermostat(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """A room VT stops — reloading, or its entry switched off — keeps the name VT last declared
    in this run, also where nobody asked for the name before VT stopped it; never handed over, it
    is named by its entity ID."""
    living = zones.add("living")
    bedroom = zones.add("bedroom")  # its name is never asked before VT stops it
    late = zones.add("late", handed_over=False)
    zones.thermostats["living"].name = "Salon"
    link = VThermLink(hass)
    assert link.zone_name(living) == "Salon"  # asked while VT holds it
    zones.thermostats["living"].name = "Lounge"
    assert link.zone_name(living) == "Lounge"  # a name declared anew is taken at once
    zones.withdraw()
    assert not holds_thermostats(hass)
    for name_of in (link.zone_name, lambda entity: room_name(hass, entity)):
        assert name_of(living) == "Lounge"
        assert name_of(bedroom) == "fake bedroom"
        assert name_of(late) == late  # never handed over in this run
    assert link.thermostat_name(living) == thermostat_name(hass, living) == "Lounge"
    assert link.thermostat_name(bedroom) == "fake bedroom"
    assert link.thermostat_name(late) == late
    assert link.zone_names([bedroom, late, living, bedroom]) == ["fake bedroom", late, "Lounge"]


async def test_vt_handing_a_thermostat_over_under_another_name_is_taken_at_once(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """The name VT declares anew replaces the kept one with the first reading — also when the
    room was named before VT stopped it — and the new one is kept when VT stops it again."""
    living = zones.add("living")
    assert room_name(hass, living) == "fake living"
    zones.stop("living")
    assert room_name(hass, living) == "fake living"
    zones.thermostats["living"].name = "Salon"
    assert room_name(hass, living) == "fake living"  # VT has handed nothing over yet
    zones.hand("living")
    assert room_name(hass, living) == thermostat_name(hass, living) == "Salon"
    zones.stop("living")
    assert room_name(hass, living) == thermostat_name(hass, living) == "Salon"


@pytest.mark.parametrize("stopped_first", ["parent", "child"])
async def test_a_child_under_a_parent_keeps_the_parents_name_whichever_vt_stops_first(
    hass: HomeAssistant, zones: FakeZones, stopped_first: str
) -> None:
    """A thermostat under a parent is named by the parent in the room (I14.8) and by itself as a
    thermostat. VT stopping the parent first, then the child — or the other way — leaves the
    room's name the parent's, the child's own name its own (the parent first: where the room's
    name had been read before)."""
    floor = zones.add("floor")
    kitchen = zones.add("kitchen")
    zones.thermostats["kitchen"].name = "Kitchen"
    zones.configure(
        "kitchen",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[floor],
    )
    assert parents(hass) == {kitchen: (floor,)}
    if stopped_first == "parent":
        assert room_name(hass, floor) == "Kitchen"
    first, second = ("kitchen", "floor") if stopped_first == "parent" else ("floor", "kitchen")
    zones.stop(first)
    zones.stop(second)
    unregister_thermostat(hass, zones.stand_in)
    assert not holds_thermostats(hass)
    assert room_name(hass, floor) == "Kitchen"
    assert room_name(hass, kitchen) == "Kitchen"
    assert thermostat_name(hass, floor) == "fake floor"
    assert VThermLink(hass).zone_names([floor, kitchen]) == ["Kitchen"]


@pytest.mark.parametrize("bad", ["", None, 3, ["Salon"]])
async def test_a_name_that_is_no_text_is_no_name_and_replaces_none_kept(
    hass: HomeAssistant, zones: FakeZones, bad: object
) -> None:
    """Negative: while VT holds the thermostat an empty name, or one that is no text, gives the
    entity ID — and is not kept: once VT stops it, the name last declared as a text stands; a
    thermostat that never declared one is named by its entity ID."""
    living = zones.add("living")
    bedroom = zones.add("bedroom")
    assert room_name(hass, living) == "fake living"
    zones.thermostats["living"].name = bad  # type: ignore[assignment]
    zones.thermostats["bedroom"].name = bad  # type: ignore[assignment]
    assert room_name(hass, living) == thermostat_name(hass, living) == living
    assert room_name(hass, bedroom) == thermostat_name(hass, bedroom) == bedroom
    zones.withdraw()
    assert room_name(hass, living) == "fake living"
    assert room_name(hass, bedroom) == bedroom
    assert thermostat_name(hass, bedroom) == bedroom


def _failing(thermostat: Any, member: str) -> None:
    """VT's property ``member`` of this thermostat fails from now on."""

    def fail(self: object) -> str:
        raise RuntimeError("VT's property failed")

    thermostat.__class__ = type("Failing", (type(thermostat),), {member: property(fail)})


@pytest.mark.parametrize("member", ["name", "entity_id"])
async def test_a_thermostat_whose_property_fails_as_vt_stops_it_is_still_forgotten(
    hass: HomeAssistant, zones: FakeZones, member: str
) -> None:
    """Negative: VT stops a thermostat whose ``name`` or ``entity_id`` fails just then: its
    manager's ``stop_listening`` raises nothing into VT, the thermostat is no longer held, and
    the name last read stands (the one VT declared before)."""
    living = zones.add("living")
    assert room_name(hass, living) == "fake living"
    other = zones.add("other")  # stopped after it, one that reads well
    _failing(zones.thermostats["living"], member)
    zones.stop("living")
    assert rooms(hass) == [other]
    zones.stop("other")
    unregister_thermostat(hass, zones.stand_in)
    assert not holds_thermostats(hass)
    assert rooms(hass) == []
    assert room_name(hass, living) == "fake living"
    assert room_name(hass, other) == "fake other"


@pytest.mark.parametrize("member", ["name", "entity_id"])
async def test_forgetting_a_thermostat_whose_property_fails_raises_nothing(
    hass: HomeAssistant, member: str
) -> None:
    """Negative: the module's own ``unregister_thermostat`` raises nothing either, and forgets the
    thermostat, whichever of its properties fails."""

    counted = {"used_by_controls_central_boiler": True}

    class Odd:
        entity_id = "climate.odd"
        name = "Odd"
        entry_infos = counted

    odd = Odd()
    _failing(odd, member)
    register_thermostat(hass, odd)
    assert holds_thermostats(hass)
    unregister_thermostat(hass, odd)
    assert not holds_thermostats(hass)
    assert rooms(hass) == []
    assert room_name(hass, "climate.odd") == "climate.odd"  # nothing could be read of it


async def test_the_names_are_kept_across_the_plugins_own_reload(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """The plugin reloading — a new link on the same Home Assistant — while VT holds nothing:
    the names VT last declared stand, as the first link knew them."""
    living = zones.add("living")
    bedroom = zones.add("bedroom")
    zones.thermostats["living"].name = "Salon"
    assert VThermLink(hass).zone_name(living) == "Salon"
    zones.withdraw()
    reloaded = VThermLink(hass)
    assert reloaded.zone_name(living) == "Salon"
    assert reloaded.zone_name(bedroom) == "fake bedroom"
    assert reloaded.thermostat_name(living) == "Salon"
    assert reloaded.zone_names([bedroom, living]) == ["fake bedroom", "Salon"]


async def test_a_name_declared_anew_just_before_vt_stops_the_thermostat_is_not_lost(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """The room was read as "A"; VT renames the thermostat "B" and stops it before anything reads
    the name again: the room and the thermostat are both "B"."""
    living = zones.add("living")
    zones.thermostats["living"].name = "A"
    assert room_name(hass, living) == thermostat_name(hass, living) == "A"
    zones.thermostats["living"].name = "B"
    zones.stop("living")
    assert room_name(hass, living) == thermostat_name(hass, living) == "B"
    assert VThermLink(hass).zone_names([living]) == ["B"]


def _parent_over_floor(zones: FakeZones, *, handed_over: bool = True) -> tuple[str, str]:
    """A child thermostat ``floor`` and the parent ``kitchen`` over it, named "Kitchen"."""
    floor = zones.add("floor")
    kitchen = zones.add("kitchen", handed_over=handed_over)
    zones.thermostats["kitchen"].name = "Kitchen"
    zones.configure(
        "kitchen",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[floor],
    )
    return floor, kitchen


@pytest.mark.parametrize("read", ["nothing_read", "between_the_stops"])
async def test_the_parent_stopped_first_the_room_is_the_parents_all_the_while(
    hass: HomeAssistant, zones: FakeZones, read: str
) -> None:
    """VT stops the parent first, the child later. The room's name is the parent's after the
    parent stopped — also read between the two stops, as a refresh does, and also where nobody
    read any name before — and after the child stopped too; the child's own name stays its own."""
    floor, kitchen = _parent_over_floor(zones)
    zones.stop("kitchen")
    if read == "between_the_stops":
        assert room_name(hass, floor) == "Kitchen"
        assert thermostat_name(hass, floor) == "fake floor"
        assert VThermLink(hass).zone_name(floor) == "Kitchen"
    zones.stop("floor")
    assert room_name(hass, floor) == "Kitchen"
    assert room_name(hass, kitchen) == "Kitchen"
    assert thermostat_name(hass, floor) == "fake floor"
    assert VThermLink(hass).zone_names([floor, kitchen]) == ["Kitchen"]


async def test_a_parent_that_is_handed_over_again_as_before_names_the_room_again(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Both handed over again as before: the room is the parent's, the child's own name its own,
    whichever of the two VT hands over first."""
    floor, _ = _parent_over_floor(zones)
    zones.withdraw()
    assert room_name(hass, floor) == "Kitchen"
    zones.hand("floor")
    assert room_name(hass, floor) == "Kitchen"  # the parent not handed over yet
    zones.hand("kitchen")
    assert room_name(hass, floor) == "Kitchen"
    assert thermostat_name(hass, floor) == "fake floor"
    zones.thermostats["kitchen"].name = "Kitchen 2"
    assert room_name(hass, floor) == "Kitchen 2"


@pytest.mark.parametrize("child", ["stopped", "held"])
async def test_a_parent_handed_over_without_the_child_lets_the_room_go_to_the_childs_own_name(
    hass: HomeAssistant, zones: FakeZones, child: str
) -> None:
    """The kept parent is let go: VT hands the parent over again without that child among its
    ``underlying_entity_ids`` — the room has the child's own name at once."""
    floor, _ = _parent_over_floor(zones)
    assert room_name(hass, floor) == "Kitchen"
    zones.stop("kitchen")
    if child == "stopped":
        zones.stop("floor")
    assert room_name(hass, floor) == "Kitchen"
    zones.configure("kitchen", underlying_entity_ids=["climate.somebody_elses_head"])
    zones.hand("kitchen")
    assert room_name(hass, floor) == "fake floor"
    zones.stop("kitchen")
    assert room_name(hass, floor) == "fake floor"  # and it stays so


@pytest.mark.parametrize("child", ["stopped", "held"])
async def test_a_parent_gone_from_the_registry_lets_the_room_go_to_the_childs_own_name(
    hass: HomeAssistant, zones: FakeZones, child: str
) -> None:
    """The kept parent is let go: its entity gone from Home Assistant's registry while VT holds no
    parent — the room has the child's own name."""
    floor, kitchen = _parent_over_floor(zones)
    assert room_name(hass, floor) == "Kitchen"
    zones.stop("kitchen")
    if child == "stopped":
        zones.stop("floor")
    assert room_name(hass, floor) == "Kitchen"  # the parent's entity is still listed
    er.async_get(hass).async_remove(kitchen)
    assert room_name(hass, floor) == "fake floor"


class Runtime:
    """VT's thermostat as ``vtherm_api`` declares it (VT 10.6.5's values), with a duty cycle whose
    reading would act on the regulation — counted, so a test sees whether it was read."""

    def __init__(self, entity_id: str, **values: Any) -> None:
        self.entity_id = entity_id
        self.values = {
            "current_temperature": 19.46,
            "target_temperature": 21.0,
            "vtherm_hvac_mode": "heat",
            "hvac_action": "heating",
            "is_device_active": True,
            "last_temperature_measure": datetime(2026, 11, 24, 9, 0, tzinfo=dt_util.UTC),
            "hvac_off_reason": None,
            "entry_infos": {"cycle_min": 10},
        } | values
        self.duty_reads = 0

    def __getattr__(self, name: str) -> Any:
        values = self.__dict__.get("values", {})
        if name not in values:
            raise AttributeError(name)
        value = values[name]
        if isinstance(value, Exception):
            raise value
        return value

    @property
    def on_percent(self) -> float:
        self.duty_reads += 1
        return 0.9


async def test_zone_values_come_through_vtherm_api_alone(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I12.7: where VT has handed the thermostat to the plugin, the zone is the thermostat's —
    its members, read now; the duty and valve only from VT's power hook (unknown until VT's
    first call), never its ``on_percent``, whose reading would act on SmartPI. Without the
    thermostat nothing of VT's climate stands in: not known."""
    living = zones.add(
        "living",
        handed_over=False,
        current_temperature=20.0,
        temperature=20.0,
        hvac_action="idle",
        on_percent=0.3,
        valve_open_percent=30,
        specific_states={"is_device_active": False, "hvac_off_reason": "hvac_off_manual"},
    )
    link = VThermLink(hass)
    assert link.zone(living).temperature is None
    thermostat = Runtime(living)
    register_thermostat(hass, thermostat)
    before = dt_util.utcnow().timestamp()
    zone = link.zone(living)
    assert zone.temperature == pytest.approx(19.5)  # to a tenth, as Home Assistant shows it
    assert zone.target == pytest.approx(21.0)
    assert (zone.heating_enabled, zone.calling, zone.device_active) == (True, True, True)
    assert zone.temperature_at == datetime(2026, 11, 24, 9, 0, tzinfo=dt_util.UTC).timestamp()
    assert (zone.on_percent, zone.valve_open) == (None, None)  # no power hook yet
    assert zone.started is False  # no ``refresh_state`` yet
    assert zone.reported_at is not None
    assert zone.reported_at >= before  # read now
    assert zone.window_open is False
    assert thermostat.duty_reads == 0
    assert link.zone_algorithm(living).cycle_min == 10
    assert zone.cycle_s == 600.0  # I13.3: the comfort correction's pace reads it
    unregister_thermostat(hass, thermostat)
    assert link.zone(living).temperature is None
    assert link.zone(living).cycle_s is None
    assert link.zone_algorithm(living).cycle_min is None


async def test_a_member_that_fails_or_is_missing_is_not_known(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Negative: a member VT lacks, one whose property fails, or a method where ``vtherm_api``
    declares a property gives nothing — that field is not known, whatever VT's climate shows;
    the others still come from the thermostat; another VT entity's thermostat is never taken;
    one whose ``entity_id`` fails is passed over."""
    living = zones.add(
        "living", handed_over=False, current_temperature=20.0, temperature=20.0, hvac_action="idle"
    )
    bedroom = zones.add("bedroom", handed_over=False, current_temperature=18.0, temperature=18.0)
    thermostat = Runtime(
        living,
        current_temperature=RuntimeError("VT failed"),
        hvac_action=lambda: "heating",
        entry_infos=RuntimeError("VT failed"),
    )
    del thermostat.values["target_temperature"]
    register_thermostat(hass, thermostat)

    class NoEntity:
        @property
        def entity_id(self) -> str:
            raise RuntimeError("VT's property failed")

    register_thermostat(hass, NoEntity())
    link = VThermLink(hass)
    zone = link.zone(living)
    assert (zone.temperature, zone.target, zone.calling) == (None, None, None)
    assert zone.device_active is True  # still the thermostat's
    assert link.zone(bedroom).temperature is None
    assert link.zone_algorithm(living) == ZoneAlgorithm(known=False)


async def test_the_newest_thermostat_handed_over_is_read(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """VT's reload hands over a new thermostat for the same entity: the newest is read, as
    VT's own ``get_feature_manager`` picks; one VT stopped is forgotten."""
    living = zones.add("living", handed_over=False, current_temperature=20.0)
    old, new = Runtime(living), Runtime(living, current_temperature=22.0)
    register_thermostat(hass, old)
    register_thermostat(hass, new)
    register_thermostat(hass, new)  # once only
    link = VThermLink(hass)
    assert link.zone(living).temperature == pytest.approx(22.0)
    unregister_thermostat(hass, new)
    assert link.zone(living).temperature == pytest.approx(19.5)


async def test_vts_refresh_and_power_hook_tell_started_duty_and_valve(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I12.7: the zone counts as started from VT's first ``refresh_state`` on the manager; its
    duty from VT's power hook — a switch's applied share; a valve's applied share is also its
    opening; a stop is 0 — and none of it is kept for a new thermostat VT hands over (its
    reload) nor once VT stops the thermostat. A notification that cannot be read changes
    nothing."""
    from custom_components.vtherm_smart_boiler.vtherm_link import (
        thermostat_power,
        thermostat_started,
    )

    from .harness import power_command

    living = zones.add("living", handed_over=False, on_percent=None)
    thermostat = Runtime(living)
    link = VThermLink(hass)
    thermostat_started(hass, thermostat)  # not handed over: nothing to note
    thermostat_power(hass, thermostat, power_command("switch.heater", "switch", 0.4))
    register_thermostat(hass, thermostat)
    zone = link.zone(living)
    assert (zone.started, zone.on_percent, zone.valve_open) == (False, None, None)
    thermostat_started(hass, thermostat)
    thermostat_power(hass, thermostat, power_command("switch.heater", "switch", 0.4))
    zone = link.zone(living)
    assert (zone.started, zone.on_percent, zone.valve_open) == (True, 0.4, None)
    assert zone.is_known(dt_util.utcnow().timestamp(), None)
    for kind in ("valve", "valve_regulation"):
        thermostat_power(hass, thermostat, power_command("number.valve", kind, 0.7))
        assert (link.zone(living).on_percent, link.zone(living).valve_open) == (0.7, 0.7)
    thermostat_power(hass, thermostat, power_command("number.valve", "valve", 0.7, stop=True))
    assert (link.zone(living).on_percent, link.zone(living).valve_open) == (0.0, 0.0)
    for bad in (1.5, -0.1, float("nan"), True, "0.5", None):
        command = replace(power_command("switch.heater", "switch", 0.4), applied_on_percent=bad)
        thermostat_power(hass, thermostat, command)
    thermostat_power(hass, thermostat, object())
    assert link.zone(living).on_percent == 0.0  # unchanged
    newer = Runtime(living)
    register_thermostat(hass, newer)  # VT reloaded it
    zone = link.zone(living)
    assert (zone.started, zone.on_percent) == (False, None)
    unregister_thermostat(hass, newer)
    unregister_thermostat(hass, thermostat)
    register_thermostat(hass, thermostat)  # handed over again: starts unknown
    assert (link.zone(living).started, link.zone(living).on_percent) == (False, None)


# --- I14.8: thermostats VT's central boiler leaves out on purpose -----------------------------


async def test_a_parent_over_other_vt_thermostats_is_no_uncounted_room(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I14.8 (N28, case A): a room with two kinds of devices has a VT thermostat per kind and a
    parent over_climate above them, which VT's central boiler must not count — it would count
    the room twice. Recognised from what VT hands over and Home Assistant's registry alone: an
    over_climate whose climates (``underlying_entity_ids``) include a VT climate — one handed
    over, or one the registry lists as VT's though VT has not handed it over yet. One child or
    several. It is no uncounted thermostat, and its children are named by it; a plain
    over_climate on a radiator head, and a parent of another type, stay uncounted."""
    floor = zones.add("kitchen_floor")
    radiator = zones.add("kitchen_radiator", handed_over=False)  # VT has not handed it over
    kitchen = zones.add("kitchen")
    zones.thermostats["kitchen"].name = "Kitchen"
    zones.configure(
        "kitchen",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[floor, radiator],
    )
    hall_floor = zones.add("hall_floor")
    hall = zones.add("hall")
    zones.configure(
        "hall",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[hall_floor],  # one child only
    )
    head = zones.add("head")
    zones.configure(
        "head",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=["climate.radiator_trv"],  # a radiator head: no VT thermostat
    )
    valve = zones.add("valve")
    zones.configure(
        "valve",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_valve",
        underlying_entity_ids=[floor],
    )
    assert parents(hass) == {kitchen: (floor, radiator), hall: (hall_floor,)}
    assert not_counted(hass) == sorted([head, valve, zones.stand_in.entity_id])
    link = VThermLink(hass)
    assert kitchen not in link.not_counted()
    assert room_name(hass, floor) == link.zone_name(floor) == "Kitchen"
    assert room_name(hass, kitchen) == "Kitchen"
    assert floor in link.rooms()  # calling and circuits keep coming from the children
    assert link.zone_names([floor, kitchen, hall_floor, floor]) == ["Kitchen", "fake hall"]


async def test_a_zone_outside_the_boiler_on_purpose_is_not_listed_as_uncounted(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I14.8 (N28, case B): a thermostat the user marked as outside the boiler on purpose (a
    bypass, say) is no longer listed as uncounted; the others still are."""
    stairs = zones.add("stairs")
    zones.configure("stairs", used_by_controls_central_boiler=False)
    garage = zones.add("garage")
    zones.configure("garage", used_by_controls_central_boiler=False)
    assert not_counted(hass, outside=[stairs]) == sorted([garage, zones.stand_in.entity_id])
    assert VThermLink(hass).not_counted([stairs]) == not_counted(hass, outside=[stairs])
    assert stairs not in rooms(hass)


async def test_every_thermostat_vt_holds_is_listed_with_the_rooms(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """``plan-m-mcp.md``, M2: the AI assistants' rooms tool lists each of VT's thermostats as the
    boiler sees it — the rooms (one the link knew while VT reloads it too), a parent over other
    thermostats and one VT's central boiler does not count —, each once, sorted."""
    living = zones.add("living")
    floor = zones.add("floor")
    parent = zones.add("parent")
    zones.configure(
        "parent",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[floor],
    )
    garage = zones.add("garage")
    zones.configure("garage", used_by_controls_central_boiler=False)
    link = VThermLink(hass)
    er.async_get(hass).async_get_or_create(
        "climate", VT_PLATFORM, "reloading", suggested_object_id="reloading"
    )
    link.expect(["climate.reloading"])  # VT reloads it: not handed over, known
    expected = sorted(
        {living, floor, parent, garage, zones.stand_in.entity_id, "climate.reloading"}
    )
    assert link.thermostats() == expected
    assert set(link.rooms()) <= set(expected)


async def test_what_vts_central_boiler_counts_of_each_zone(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I16.3: each zone's devices, its power in watts and how VT counts them, from its
    thermostat's ``entry_infos`` (VT 10.6.5 ``const.py`` 63, 74-75, 111-128): a switch zone's
    devices spread over its cycle; a valve's and a valve-regulated over_climate's power follows
    their demand, a plain over_climate's does not; kW turned into watts as VT does. Not known for
    a zone VT has not handed over; a parent over other thermostats is left out (I14.8)."""
    floor = zones.add("floor")
    zones.configure(
        "floor",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.floor_pump"],
        device_power=300.0,
        power_unit="w",
    )
    bath = zones.add("bath")
    zones.configure(
        "bath",
        thermostat_type="thermostat_over_valve",
        underlying_entity_ids=["number.bath_a", "number.bath_b"],
        device_power=1.5,
        power_unit="kw",
    )
    head = zones.add("head")
    zones.configure(
        "head",
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=["climate.head_trv"],
        device_power="900",
        power_unit="kW",
        auto_regulation_mode="auto_regulation_valve",
    )
    plain = zones.add("plain")
    zones.configure(
        "plain",
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=["climate.plain_trv"],
        device_power=True,  # no number
    )
    late = zones.add("late", handed_over=False)
    parent = zones.add("parent")
    zones.configure(
        "parent",
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[floor],
        device_power=2000.0,
    )
    link = VThermLink(hass)
    assert link.zone_load(floor) == ZoneLoad(floor, True, 1, 300.0, staggered=True)
    assert link.zone_load(bath) == ZoneLoad(bath, True, 2, 1500.0)
    assert link.zone_load(head) == ZoneLoad(head, True, 1, 900_000.0)
    assert link.zone_load(plain) == ZoneLoad(plain, True, 1, None, follows_demand=False)
    assert link.zone_load(late) == ZoneLoad(late)
    assert parent in link.rooms()  # marked, as a user may leave it — still no zone of its own
    loads = [load.zone_id for load in link.zone_loads()]
    assert loads == sorted([floor, bath, head, plain])  # not "late": no room of the link's yet
    zones.configure("floor", underlying_entity_ids=None, power_unit="auto")  # VT's central "auto"
    assert link.zone_load(floor) == ZoneLoad(floor, True, None, 300.0, staggered=True)
    # I16.4: its cycle and its minimal activation in seconds, where its settings give them.
    zones.configure("floor", cycle_min=15, minimal_activation_delay=30)
    found = link.zone_load(floor)
    assert (found.cycle_s, found.min_on_s) == (900.0, 30.0)
    zones.configure("floor", minimal_activation_delay=-1)
    assert link.zone_load(floor).min_on_s is None
    zones.configure("floor", cycle_min=None, minimal_activation_delay=None)
    assert link.thermostat_name(floor) == "fake floor"
    assert link.thermostat_name(late) == late  # VT holds no thermostat for it
    zones.stand_in.entry_infos = None  # VT's settings cannot be read
    assert link.zone_load(floor) == ZoneLoad(floor)


def _vt_is(monkeypatch: pytest.MonkeyPatch, version: str | None) -> None:
    """VT's version as the link finds it, for the thresholds' version rule."""
    monkeypatch.setattr(vtherm_link, "vt_version", lambda hass: version)


KW = {"unit_of_measurement": "kW"}
WATT = {"unit_of_measurement": "W"}


@pytest.mark.parametrize(
    ("devices", "power", "expected"),
    [
        (("2", {}), ("800", WATT), VtThresholds(2, 800.0)),
        (("2.0", {}), ("1.5", KW), VtThresholds(2, 1000.0)),
        # VT 12's int(): 0.8 kW is 0 — off.
        (("0", {}), ("0.8", KW), VtThresholds(0, 0.0)),
        (("unavailable", {}), ("unknown", {}), VtThresholds()),
        (("-1", {}), ("nan", {}), VtThresholds()),
        (None, ("800", {}), VtThresholds(None, 800.0)),  # gone, and a unit not said: watts
    ],
)
async def test_vts_thresholds_are_read_as_vt_reads_them(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    devices: tuple[str, dict[str, Any]] | None,
    power: tuple[str, dict[str, Any]],
    expected: VtThresholds,
) -> None:
    """I16.3 (the owner's exception of 2026-12-01): VT's two thresholds from the number entities
    the user picked, each as the running VT judges it — with VT 12 the ``int()`` of the value,
    the power in watts by its unit; unknown where the state is no number or the entity is gone."""
    _vt_is(monkeypatch, "12.1.1")
    if devices is not None:
        hass.states.async_set("number.vt_devices", *devices)
    hass.states.async_set("number.vt_power", *power)
    assert read_vt_thresholds(hass, "number.vt_devices", "number.vt_power") == expected


@pytest.mark.parametrize("version", ["13.0.0", "13.2.1", "13.0.0-beta1"])
@pytest.mark.parametrize(
    ("power", "attributes", "watts"),
    [
        ("1.5", KW, 1500.0),
        ("0.8", KW, 800.0),
        ("2", KW, 2000.0),
        ("2.0", KW, 2000.0),
        ("1500.7", WATT, 1500.7),
        ("1500.7", {}, 1500.7),  # a unit not said: watts
        ("0", KW, 0.0),  # zero stays "VT's power criterion off"
    ],
)
async def test_vt_13_keeps_the_fraction_of_the_power_threshold(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    version: str,
    power: str,
    attributes: dict[str, Any],
    watts: float,
) -> None:
    """VT 13 reads the power threshold as a float (its #2376): the fraction of a kW stays; the
    device threshold is still its ``int()``."""
    _vt_is(monkeypatch, version)
    hass.states.async_set("number.vt_devices", "2.9")
    hass.states.async_set("number.vt_power", power, attributes)
    found = read_vt_thresholds(hass, "number.vt_devices", "number.vt_power")
    assert found.devices == 2
    assert found.power_w == pytest.approx(watts)


@pytest.mark.parametrize("version", ["12.1.1", "12.0.0", "10.6.5", "10.6.4", "11.0.0"])
@pytest.mark.parametrize(
    ("power", "attributes", "watts"),
    [
        ("1.5", KW, 1000.0),
        ("0.8", KW, 0.0),  # VT's int(): the criterion is off
        ("2", KW, 2000.0),
        ("1500.7", WATT, 1500.0),
        ("1500.7", {}, 1500.0),
    ],
)
async def test_vt_up_to_12_truncates_the_power_threshold(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    version: str,
    power: str,
    attributes: dict[str, Any],
    watts: float,
) -> None:
    """Up to VT 12.1.1 the power threshold is truncated before its unit: 1.5 kW is 1 kW."""
    _vt_is(monkeypatch, version)
    hass.states.async_set("number.vt_devices", "2.9")
    hass.states.async_set("number.vt_power", power, attributes)
    assert read_vt_thresholds(hass, "number.vt_devices", "number.vt_power") == VtThresholds(
        2, watts
    )


@pytest.mark.parametrize(
    ("version", "keeps"),
    [
        ("v13.0.0", True),
        (" 13.0.0", True),
        ("13", True),
        ("13.0.0b1", True),
        ("13.0.0-alpha1", True),
        ("130.0", True),
        ("12.99", False),
        ("v12.1.1", False),
        ("12.1.1", False),
        ("10.6.5", False),
        (None, True),
        ("", True),
        ("not a version", True),
    ],
)
def test_the_forms_of_vts_version_and_the_decimals_of_its_power_threshold(
    version: str | None, keeps: bool
) -> None:
    """From VT's major version 13 the power threshold keeps its fraction; a version that is not
    known, or not readable as one, is read as the tested VT reads it."""
    assert vtherm_link._vt_keeps_power_decimals(version) is keeps


async def test_vt_not_loaded_reads_the_power_threshold_with_its_fraction(
    hass: HomeAssistant,
) -> None:
    """No patch: the real path. With VT not loaded its version is not known, and a decimal kW
    threshold keeps its fraction (as the tested VT); the device count is still truncated."""
    assert vtherm_link.vt_version(hass) is None
    hass.states.async_set("number.vt_devices", "2.9")
    hass.states.async_set("number.vt_power", "1.5", KW)
    assert read_vt_thresholds(hass, "number.vt_devices", "number.vt_power") == VtThresholds(
        2, 1500.0
    )


@pytest.mark.parametrize("version", [None, "", "not a version", "x.y", "latest"])
async def test_a_vt_version_not_known_is_read_as_vt_13(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, version: str | None
) -> None:
    """VT's version unknown (not loaded, a loader problem, a string no version): as the tested
    VT, 13.0.0 — the fraction stays. No crash."""
    _vt_is(monkeypatch, version)
    hass.states.async_set("number.vt_devices", "2.9")
    hass.states.async_set("number.vt_power", "1.5", KW)
    assert read_vt_thresholds(hass, "number.vt_devices", "number.vt_power") == VtThresholds(
        2, 1500.0
    )


async def test_the_link_finds_vts_version_itself(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The callers pass no version: the function asks the link at each reading, so a VT updated
    while Home Assistant runs is read by its new rule."""
    hass.states.async_set("number.vt_power", "1.5", KW)
    _vt_is(monkeypatch, "12.1.1")
    assert read_vt_thresholds(hass, None, "number.vt_power").power_w == 1000.0
    _vt_is(monkeypatch, "13.0.0")
    assert read_vt_thresholds(hass, None, "number.vt_power").power_w == 1500.0


@pytest.mark.parametrize("version", [None, "not a version", "13.0.0", "12.1.1", "10.6.5"])
@pytest.mark.parametrize(
    "wrong",
    [
        "unavailable",
        "unknown",
        "abc",
        "",
        "nan",
        "NaN",
        "inf",
        "-inf",
        "-1",
        "-0.5",
        "1e999",
        "1,5",
    ],
)
async def test_a_threshold_that_is_no_number_is_not_known_with_every_version(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, version: str | None, wrong: str
) -> None:
    """Wrong input, as VT's number entity can hold it: that threshold is ``None``; the other one,
    readable, is read as it is — one wrong value never costs the other."""
    _vt_is(monkeypatch, version)
    hass.states.async_set("number.vt_devices", wrong, KW)
    hass.states.async_set("number.vt_power", wrong, KW)
    assert read_vt_thresholds(hass, "number.vt_devices", "number.vt_power") == VtThresholds()
    # Only the devices wrong: the power is still read.
    hass.states.async_set("number.vt_power", "2", KW)
    assert read_vt_thresholds(hass, "number.vt_devices", "number.vt_power") == VtThresholds(
        None, 2000.0
    )
    # Only the power wrong: the devices are still read.
    hass.states.async_set("number.vt_devices", "3")
    hass.states.async_set("number.vt_power", wrong, KW)
    assert read_vt_thresholds(hass, "number.vt_devices", "number.vt_power") == VtThresholds(3, None)


@pytest.mark.parametrize("version", [None, "13.0.0", "12.1.1"])
async def test_a_threshold_not_picked_or_gone_is_not_known_with_every_version(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, version: str | None
) -> None:
    """An entity not picked (``None``, empty), or one that is not in Home Assistant (gone), is
    unknown; the other one is read."""
    _vt_is(monkeypatch, version)
    hass.states.async_set("number.vt_power", "2", KW)
    assert read_vt_thresholds(hass, "number.gone", "number.vt_power") == VtThresholds(None, 2000.0)
    assert read_vt_thresholds(hass, None, "number.vt_power") == VtThresholds(None, 2000.0)
    assert read_vt_thresholds(hass, "", "number.vt_power") == VtThresholds(None, 2000.0)
    hass.states.async_set("number.vt_devices", "2")
    assert read_vt_thresholds(hass, "number.vt_devices", "number.gone") == VtThresholds(2, None)
    assert read_vt_thresholds(hass, "number.vt_devices", None) == VtThresholds(2, None)
    assert read_vt_thresholds(hass, "number.vt_devices", "") == VtThresholds(2, None)
    assert read_vt_thresholds(hass, "number.gone", "number.gone_too") == VtThresholds()


@pytest.mark.parametrize("version", ["13.0.0", "12.1.1"])
async def test_the_same_entity_picked_for_both_is_read_for_each(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, version: str
) -> None:
    """Mixed-up input: one number entity picked for both thresholds. The device count stays the
    ``int()``; the power takes the version's rule. Nothing crashes."""
    _vt_is(monkeypatch, version)
    hass.states.async_set("number.vt_same", "1.5", KW)
    found = read_vt_thresholds(hass, "number.vt_same", "number.vt_same")
    assert found.devices == 1
    assert found.power_w == (1500.0 if version == "13.0.0" else 1000.0)


async def test_no_threshold_is_read_where_none_is_picked(hass: HomeAssistant) -> None:
    hass.states.async_set("number.vt_devices", "1")
    assert read_vt_thresholds(hass, None, "") == VtThresholds()


@pytest.mark.parametrize(
    ("value", "unit", "watts"),
    [
        (300, "w", 300.0),
        (1.5, "kw", 1500.0),
        (2, "kW", 2000.0),
        ("4", "W", 4.0),
        ("x", "W", None),
        (None, "W", None),
        (float("inf"), "W", None),
        (5, None, 5.0),
    ],
)
def test_a_power_is_turned_into_watts_as_vt_does(
    value: object, unit: object, watts: object
) -> None:
    assert power_in_watts(value, unit) == watts


# --- W62: the way for the water, read as the valve or the relay stands -------------------------
#
# ``ZoneState.water_path`` (0 to 1, ``None`` not known) and ``water_path_told`` (whether the
# zone can tell at all, by its thermostat's type and the entities its settings name), filled from
# ``entry_infos`` and the states of the entities it names; ``valve_open`` stays VT's share.


def way(link: VThermLink, zone_id: str) -> tuple[float | None, bool]:
    zone = link.zone(zone_id)
    return zone.water_path, zone.water_path_told


@pytest.mark.parametrize("kind", ["over_valve", "over_climate_valve"])
async def test_a_valves_own_opening_is_the_way_and_the_share_stays_vts(
    hass: HomeAssistant, zones: FakeZones, kind: str
) -> None:
    """The opening VT really sends — the valve entity's state over its ``max`` — is the way for
    the water, whatever the share its power hook told: a share of 2 % over a valve at 17 % (a
    minimum opening), 8 % over one at 0 (an opening threshold), 0 over one at 10 (a maximum
    closing). ``valve_open`` stays the share control reads."""
    living = zones.add("living", hvac_action="heating", valve_open_percent=2)
    zones.give_valves("living", 17, kind=kind)
    link = VThermLink(hass)
    zone = link.zone(living)
    assert (zone.water_path, zone.water_path_told) == (pytest.approx(0.17), True)
    assert zone.valve_open == pytest.approx(0.02)
    zones.set("living", hvac_action="heating", valve_open_percent=8)
    zones.set_valve("living", 0)
    zone = link.zone(living)
    assert (zone.water_path, zone.valve_open) == (0.0, pytest.approx(0.08))
    zones.set("living", hvac_action="heating", valve_open_percent=0)
    zones.set_valve("living", 10)
    zone = link.zone(living)
    assert (zone.water_path, zone.valve_open) == (pytest.approx(0.1), 0.0)
    zones.set_valve("living", 100)  # read now: no cache between two reads
    assert link.zone(living).water_path == 1.0


@pytest.mark.parametrize("kind", ["over_valve", "over_climate_valve"])
@pytest.mark.parametrize(
    ("state", "maximum", "expected"),
    [
        ("50", 100, 0.5),
        ("50", 200, 0.25),
        ("100", 200, 0.5),
        ("5", 10, 0.5),
        ("40", None, 0.4),  # no max: 100
        ("40", "abc", 0.4),  # a max that is no number: 100
        ("40", 0, 0.4),  # not above 0: 100
        ("40", -10, 0.4),
        ("40", float("nan"), 0.4),
        ("40", float("inf"), 0.4),
        ("40", "50", 0.8),  # a max given as text counts as the number
        ("40", True, 0.4),  # a bool is no max
        ("40", 10**400, 0.4),  # too large for a float: no finite number, 100 is taken
        ("0", 100, 0.0),
    ],
)
async def test_a_valves_opening_is_read_over_its_max_attribute(
    hass: HomeAssistant,
    zones: FakeZones,
    kind: str,
    state: str,
    maximum: object,
    expected: float,
) -> None:
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", state, kind=kind, maximum=maximum)
    path, told = way(VThermLink(hass), living)
    assert told is True
    assert path == pytest.approx(expected)


@pytest.mark.parametrize("kind", ["over_valve", "over_climate_valve"])
@pytest.mark.parametrize(
    ("state", "maximum"),
    [
        ("unavailable", 100),
        ("unknown", 100),
        ("", 100),
        ("abc", 100),
        ("open", 100),
        ("on", 100),
        ("12 %", 100),
        ("nan", 100),
        ("inf", 100),
        ("-inf", 100),
        ("-1", 100),  # below 0
        ("-0.5", 100),
        ("101", 100),  # above its max
        ("100.1", 100),
        ("60", 50),  # above a max of its own
        ("1", 0.5),
    ],
)
async def test_a_valve_reading_that_is_wrong_is_not_known_and_the_zone_still_tells_by_its_kind(
    hass: HomeAssistant, zones: FakeZones, kind: str, state: str, maximum: object
) -> None:
    """Negative (wrong): unavailable, unknown, text, NaN, infinity, below 0, above its ``max`` —
    the way is not known, never closed and never open; the zone can still tell by its kind, so
    the warning's feature stays available and its alarm held."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", state, kind=kind, maximum=maximum)
    assert way(VThermLink(hass), living) == (None, True)


@pytest.mark.parametrize("kind", ["over_valve", "over_climate_valve"])
async def test_a_valve_entity_that_has_no_state_is_not_known(
    hass: HomeAssistant, zones: FakeZones, kind: str
) -> None:
    """Negative (missing): removed, or not set up yet."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", None, kind=kind)
    assert way(VThermLink(hass), living) == (None, True)
    zones.set_valve("living", 30)  # set up now
    assert way(VThermLink(hass), living) == (pytest.approx(0.3), True)
    zones.set_valve("living", None)  # and gone again
    assert way(VThermLink(hass), living) == (None, True)


@pytest.mark.parametrize("kind", ["over_valve", "over_climate_valve"])
@pytest.mark.parametrize(
    ("openings", "expected"),
    [
        ([0, 30], 0.3),
        ([30, 0], 0.3),
        ([2, 4], 0.04),
        ([0, 5], 0.05),  # all known: the widest
        ([100, 100], 1.0),
        ([0, "unavailable"], None),  # the lost one may be the open one
        (["unavailable", 0, 2], None),
        ([5, "unavailable"], None),  # not above 5 %
        ([30, "unavailable"], 0.3),  # one lost beside an open one
        (["abc", 6], 0.06),
        ([None, 0], None),  # no state at all, beside a closed one
        ([None, 40], 0.4),
        (["unavailable", "unknown"], None),
        ([30, 30], 0.3),
        ([30, "101"], 0.3),  # above its max: not known, the open one counts
    ],
)
async def test_of_several_valves_the_widest_counts_and_a_lost_one_only_beside_an_open_one(
    hass: HomeAssistant, zones: FakeZones, kind: str, openings: list, expected: float | None
) -> None:
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", openings, kind=kind)
    path, told = way(VThermLink(hass), living)
    assert told is True
    assert path == (pytest.approx(expected) if expected is not None else None)


async def test_the_same_valve_twice_in_the_list_reads_the_same(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Mixed-up (duplicated): the same entity listed twice is read by its value."""
    living = zones.add("living", hvac_action="heating")
    (entity,) = zones.give_valves("living", 30)
    zones.configure("living", underlying_entity_ids=[entity, entity])
    assert way(VThermLink(hass), living) == (pytest.approx(0.3), True)
    hass.states.async_set(entity, "unavailable")
    assert way(VThermLink(hass), living) == (None, True)


@pytest.mark.parametrize("listed", [None, [], "number.fake_living_valve_0", 7, {"a": "number.x"}])
async def test_an_over_valve_that_names_no_valve_list_has_no_way(
    hass: HomeAssistant, zones: FakeZones, listed: object
) -> None:
    """Negative (missing, wrong type): no list, an empty one, a text, a number or a mapping
    instead of a list — a zone with no list cannot tell: not told, no way."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 40)
    zones.configure("living", underlying_entity_ids=listed)
    assert way(VThermLink(hass), living) == (None, False)


@pytest.mark.parametrize("junk", ["", 7, None, ["x"]])
@pytest.mark.parametrize("kind", ["valve", "relay"])
async def test_a_list_with_an_item_that_is_no_entity_id_leaves_the_zone_not_told(
    hass: HomeAssistant, zones: FakeZones, kind: str, junk: object
) -> None:
    """Negative (wrong type): ``""``, a number, ``None`` or a list among the entity IDs is a
    device that cannot be read, and it could be the open one — the zone is not told, whatever
    the valve or relay named beside it reads; with nothing else named, likewise."""
    living = zones.add("living", hvac_action="heating")
    if kind == "valve":
        (entity,) = zones.give_valves("living", 40)
    else:
        (entity,) = zones.give_relays("living", ["on"], device_active=True)
    zones.configure("living", underlying_entity_ids=[junk, entity])
    assert way(VThermLink(hass), living) == (None, False)
    zones.configure("living", underlying_entity_ids=[junk])
    assert way(VThermLink(hass), living) == (None, False)


async def test_an_over_climate_valve_reads_its_opening_not_its_closing_nor_its_head(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Mixed-up (swapped): VT's settings name the opening entities, the closing ones and the
    climate head together. Only the opening is the way: a closing entity at 100 beside an
    opening at 0 is a closed valve; the climate's own state (``heat``) is no opening."""
    living = zones.add("living", hvac_action="heating")
    (opening,) = zones.give_valves("living", 0, kind="over_climate_valve")
    hass.states.async_set("number.fake_living_closing", "100", {"min": 0, "max": 100})
    hass.states.async_set("climate.fake_living_head", "heat")
    zones.configure(
        "living",
        closing_degree_entity_ids=["number.fake_living_closing"],
        underlying_entity_ids=["climate.fake_living_head"],
    )
    assert way(VThermLink(hass), living) == (0.0, True)
    hass.states.async_set(opening, "35", {"min": 0, "max": 100})
    assert way(VThermLink(hass), living) == (pytest.approx(0.35), True)
    # The two lists swapped: what the opening list names is what is read.
    zones.configure(
        "living",
        opening_degree_entity_ids=["number.fake_living_closing"],
        closing_degree_entity_ids=[opening],
    )
    assert way(VThermLink(hass), living)[0] == 1.0


async def test_a_valve_list_of_the_other_kind_is_not_read(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Mixed-up (contradictory): an ``over_valve`` that also carries opening-degree entities
    (a stale setting) reads its own ``underlying_entity_ids``; an ``over_climate`` whose
    ``underlying_entity_ids`` name another number reads its opening-degree ones."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 20)
    hass.states.async_set("number.fake_stale", "90", {"max": 100})
    zones.configure("living", opening_degree_entity_ids=["number.fake_stale"])
    assert way(VThermLink(hass), living) == (pytest.approx(0.2), True)
    zones.give_valves("living", 60, kind="over_climate_valve")
    hass.states.async_set("number.fake_other", "10", {"max": 100})
    zones.configure("living", underlying_entity_ids=["number.fake_other"])
    assert way(VThermLink(hass), living) == (pytest.approx(0.6), True)


@pytest.mark.parametrize("mode", [None, "auto_regulation_none", "auto_regulation_slow", 7, ""])
async def test_an_over_climate_whose_valve_vt_does_not_regulate_cannot_tell(
    hass: HomeAssistant, zones: FakeZones, mode: object
) -> None:
    """A plain thermostat head — an ``over_climate`` with no valve regulation — has no opening of
    its own: not told, whatever opening entities its settings still hold."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 40, kind="over_climate_valve")
    zones.configure("living", auto_regulation_mode=mode)
    assert way(VThermLink(hass), living) == (None, False)


@pytest.mark.parametrize("listed", [None, [], "number.fake_living_valve_0", 7])
async def test_an_over_climate_valve_without_its_opening_entities_has_no_way(
    hass: HomeAssistant, zones: FakeZones, listed: object
) -> None:
    """Negative (missing, wrong type): the regulation says valve but no opening entity is
    named."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 40, kind="over_climate_valve")
    zones.configure("living", opening_degree_entity_ids=listed)
    assert way(VThermLink(hass), living) == (None, False)


@pytest.mark.parametrize("kind", [None, "", 7, "thermostat_over_nothing", "central_configuration"])
async def test_a_thermostat_of_no_known_type_cannot_tell(
    hass: HomeAssistant, zones: FakeZones, kind: object
) -> None:
    """Negative (missing, wrong): no type, or one the plugin does not know — not told and no
    way, even with a valve entity at hand."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 40)
    zones.configure("living", thermostat_type=kind)
    assert way(VThermLink(hass), living) == (None, False)


async def test_a_zone_added_without_a_device_cannot_tell_and_shows_no_way(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """The harness's default zone: no type, no devices — not told, no way — while its share
    still reads."""
    living = zones.add("living", hvac_action="heating", valve_open_percent=60)
    zone = VThermLink(hass).zone(living)
    assert (zone.water_path, zone.water_path_told) == (None, False)
    assert zone.valve_open == pytest.approx(0.6)


async def test_a_thermostat_vt_has_not_handed_over_has_no_way(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Negative: not handed over — not started, no way, not told."""
    late = zones.add("late", handed_over=False, hvac_action="heating")
    zones.give_valves("late", 40)
    zone = VThermLink(hass).zone(late)
    assert (zone.water_path, zone.water_path_told, zone.started) == (None, False, False)
    assert VThermLink(hass).zone("climate.never_registered").water_path is None


@pytest.mark.parametrize("domain", ["switch", "input_boolean"])
@pytest.mark.parametrize(
    ("active", "states", "inverted", "expected"),
    [
        (True, ["on"], False, 1.0),
        (True, ["off"], False, 1.0),  # VT's word that a device is active settles it
        (True, ["unavailable"], False, 1.0),
        (True, ["off"], True, 1.0),
        (False, ["off"], False, 0.0),
        (False, ["off", "off"], False, 0.0),
        (False, ["on"], False, None),  # VT cannot read it: its "none active" is not enough
        (False, ["off", "on"], False, None),
        (False, ["unavailable"], False, None),
        (False, ["unknown"], False, None),
        (False, ["off", "unavailable"], False, None),
        (False, ["off", None], False, None),  # one with no state at all
        (False, [None], False, None),
        (False, ["on"], True, 0.0),  # inverted: "on" is VT's off
        (False, ["on", "on"], True, 0.0),
        (False, ["off"], True, None),  # inverted, "off" is the relay driven
        (False, ["on", "off"], True, None),
        (False, ["unavailable"], True, None),
        (None, ["off"], False, None),  # VT says nothing of its devices
        (None, ["on"], True, None),
    ],
)
async def test_a_relay_zone_is_open_while_vt_says_a_device_is_active_closed_only_when_all_confirm(
    hass: HomeAssistant,
    zones: FakeZones,
    domain: str,
    active: bool | None,
    states: list,
    inverted: bool,
    expected: float | None,
) -> None:
    living = zones.add("living", hvac_action="heating")
    zones.give_relays("living", states, inverted=inverted, domain=domain, device_active=active)
    zone = VThermLink(hass).zone(living)
    assert zone.started is True
    assert zone.water_path_told is True
    assert zone.water_path == expected


async def test_a_relay_zone_follows_the_relays_and_vt_as_they_change(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    living = zones.add("living", hvac_action="idle")
    (relay,) = zones.give_relays("living", ["off"], device_active=False)
    link = VThermLink(hass)
    assert way(link, living) == (0.0, True)
    hass.states.async_set(relay, "unavailable")
    assert way(link, living) == (None, True)
    hass.states.async_set(relay, "on")  # on, while VT still says none is active
    assert way(link, living) == (None, True)
    zones.say_device_active("living", True)
    assert way(link, living) == (1.0, True)
    hass.states.async_set(relay, "off")
    zones.say_device_active("living", False)
    assert way(link, living) == (0.0, True)


@pytest.mark.parametrize("inverse", ["yes", "true", "False", 0, None, [], {}])
async def test_a_wrong_inverse_setting_is_not_an_inverted_relay(
    hass: HomeAssistant, zones: FakeZones, inverse: object
) -> None:
    """Negative (wrong type): only a true ``inverse_switch_command`` turns the relay round; an
    odd value leaves it as it is — "off" confirms a closed way, "on" does not."""
    living = zones.add("living", hvac_action="idle")
    (relay,) = zones.give_relays("living", ["off"], device_active=False)
    zones.configure("living", inverse_switch_command=inverse)
    assert way(VThermLink(hass), living) == (0.0, True)
    hass.states.async_set(relay, "on")
    assert way(VThermLink(hass), living) == (None, True)


async def test_a_relay_zone_vt_has_not_started_tells_no_closed_way(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Negative: VT's "no device active" before it has started the thermostat is no word — the
    way is not known — while the zone can still tell by its kind."""
    living = zones.add("living", hvac_action="idle")
    zones.give_relays("living", ["off"], device_active=False)
    assert VThermLink(hass).zone(living).water_path == 0.0
    zones.set(
        "living", hvac_action="idle", is_ready=False, specific_states={"is_device_active": False}
    )
    zone = VThermLink(hass).zone(living)
    assert (zone.started, zone.water_path, zone.water_path_told) == (False, None, True)


@pytest.mark.parametrize(
    "entities",
    [
        ["climate.fake_living_trv"],
        ["switch.fake_living_relay", "climate.fake_living_trv"],
        ["light.fake_living"],
        ["number.fake_living_valve"],
        ["fake_living_relay"],
    ],
)
async def test_a_relay_zone_whose_devices_are_not_all_switches_cannot_tell(
    hass: HomeAssistant, zones: FakeZones, entities: list
) -> None:
    """Negative (wrong, mixed up): a device that is no ``switch`` or ``input_boolean`` — a
    climate, a number, a light, a name with no domain — tells nothing, so the zone is not told,
    whatever its other relays read."""
    living = zones.add("living", hvac_action="idle")
    zones.give_relays("living", ["off"], device_active=False)
    for entity in entities:
        if "." in entity:  # a state can be set only for an entity ID
            hass.states.async_set(entity, "off")
    zones.configure("living", underlying_entity_ids=entities)
    assert way(VThermLink(hass), living) == (None, False)


@pytest.mark.parametrize("listed", [None, [], "switch.fake_living_relay_0", 7])
async def test_a_relay_zone_without_a_relay_list_closes_no_way(
    hass: HomeAssistant, zones: FakeZones, listed: object
) -> None:
    """Negative (missing, wrong type): no relay named, an empty list, a text or a number
    instead of a list — never a closed way: a zone with no list cannot tell."""
    living = zones.add("living", hvac_action="idle")
    zones.give_relays("living", ["off"], device_active=False)
    zones.configure("living", underlying_entity_ids=listed)
    assert way(VThermLink(hass), living) == (None, False)


async def test_the_same_relay_twice_in_the_list_reads_the_same(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Mixed-up (duplicated)."""
    living = zones.add("living", hvac_action="idle")
    (relay,) = zones.give_relays("living", ["off"], device_active=False)
    zones.configure("living", underlying_entity_ids=[relay, relay])
    assert way(VThermLink(hass), living) == (0.0, True)
    hass.states.async_set(relay, "on")
    assert way(VThermLink(hass), living) == (None, True)


async def test_a_valve_zone_reads_its_valve_and_not_vts_word_on_its_devices(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Mixed-up (contradictory): VT's ``is_device_active`` is the relay's word. A valve zone VT
    calls active reads its valve alone: closed, it is closed."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 0)
    zones.say_device_active("living", True)
    assert way(VThermLink(hass), living) == (0.0, True)
    zones.say_device_active("living", False)
    zones.set_valve("living", 50)
    assert way(VThermLink(hass), living) == (pytest.approx(0.5), True)


async def test_a_plain_over_climate_cannot_tell(hass: HomeAssistant, zones: FakeZones) -> None:
    """A radiator head's thermostat (an ``over_climate`` VT does not regulate the valve of):
    VT gives it no opening and no relay — it cannot tell, however it is called to heat."""
    living = zones.add("living", hvac_action="heating", on_percent=0.6)
    zones.configure(
        "living",
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=["climate.fake_living_trv"],
    )
    hass.states.async_set("climate.fake_living_trv", "heat")
    assert way(VThermLink(hass), living) == (None, False)
