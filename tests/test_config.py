"""Config entry options parsed into core objects, with the cautious defaults."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.config import (
    ConfigError,
    EntryConfig,
    migrated_pressure_high,
    named_entities,
    rename_entity,
)
from custom_components.vtherm_smart_boiler.control_config import CONTROL_BOUNDS
from custom_components.vtherm_smart_boiler.core.installation import (
    BoilerClass,
    CircuitControl,
    EmitterType,
    Zone,
)
from custom_components.vtherm_smart_boiler.core.metrics import ModulationScale
from custom_components.vtherm_smart_boiler.core.parameters import ParameterKey, Source
from custom_components.vtherm_smart_boiler.core.signals import Signal

MINIMAL = {"signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"}}


def test_a_circuit_run_by_other_automation_names_its_request_and_need() -> None:
    """I8 (decision F3): a circuit run by other automation's request and need entities and its
    need entered are read — followed for changes, and renamed with the entity; another circuit
    type's are kept in the options and read as nothing."""
    from custom_components.vtherm_smart_boiler.config import rename_entity

    options = MINIMAL | {
        "circuits": [
            {"id": "main", "control": "unmixed_shared", "zones": ["climate.a"]},
            {
                "id": "floor",
                "control": "separate",
                "zones": ["climate.b"],
                "request_entity": "binary_sensor.mixer_wants",
                "needed_entity": "sensor.mixer_target",
                "needed_temperature": 35,
            },
            {"id": "hall", "control": "passive_fixed", "fixed_temperature": 40,
             "request_entity": "binary_sensor.kept", "needed_temperature": 50},
        ],
    }  # fmt: skip
    config = EntryConfig.from_options(options)
    assert config.circuit_request_entities == {"floor": "binary_sensor.mixer_wants"}
    assert config.circuit_need_entities == {"floor": "sensor.mixer_target"}
    needed = {c.circuit_id: c.needed for c in config.installation.circuits}
    assert needed == {"main": None, "floor": 35.0, "hall": None}
    assert {"binary_sensor.mixer_wants", "sensor.mixer_target"} <= set(config.watched_entities)
    renamed = rename_entity(options, "binary_sensor.mixer_wants", "binary_sensor.wants")
    assert renamed["circuits"][1]["request_entity"] == "binary_sensor.wants"


SPLIT = MINIMAL | {
    "circuits": [
        {"id": "main", "zones": ["climate.living", "climate.bath"],
         "devices": {"climate.living": ["switch.radiator"]}},
        {"id": "floor", "control": "separate", "zones": ["climate.living"],
         "underfloor": ["climate.living"], "devices": {"climate.living": ["switch.loop"]}},
    ],
}  # fmt: skip


def test_a_zone_split_by_its_devices_is_read_in_each_of_its_circuits() -> None:
    """I8.8b (decision F2): with several circuits each lists the rooms it feeds, and of a room it
    feeds only in part, those devices; the devices are followed in a rename and named in a
    removal, as devices. No room is watched: the rooms are VT's (I12.11)."""
    from custom_components.vtherm_smart_boiler.config import rename_entity
    from custom_components.vtherm_smart_boiler.core.installation import EmitterType, Zone

    config = EntryConfig.from_options(SPLIT)
    assert config.installation.zones == (
        Zone("climate.living", "main", devices=frozenset({"switch.radiator"})),
        Zone("climate.bath", "main"),
        Zone("climate.living", "floor", EmitterType.UNDERFLOOR, devices=frozenset({"switch.loop"})),
    )
    assert "climate.living" not in config.watched_entities
    assert named_entities(SPLIT)["switch.loop"] == ("devices",)
    renamed = rename_entity(SPLIT, "switch.loop", "switch.floor_loop")
    assert renamed["circuits"][1]["devices"] == {"climate.living": ["switch.floor_loop"]}
    moved = rename_entity(SPLIT, "climate.living", "climate.lounge")
    assert moved["circuits"][0]["devices"] == {"climate.lounge": ["switch.radiator"]}
    assert EntryConfig.from_options(moved).installation.zone_ids == (
        "climate.lounge",
        "climate.bath",
    )


@pytest.mark.parametrize(
    "devices",
    [
        ["switch.loop"],
        {"climate.elsewhere": ["switch.loop"]},
        {"climate.living": []},
        {"climate.living": "switch.loop"},
        {"climate.living": [None]},
    ],
    ids=["not_a_mapping", "zone_not_listed", "empty", "text", "foreign"],
)
def test_a_circuits_devices_of_another_shape_are_refused(devices: object) -> None:
    """Devices only for a room the circuit lists, as a list of entities — a hand edit of another
    shape is refused, as a circuit's rooms are (several circuits: one alone lists none)."""
    circuit = {"id": "main", "zones": ["climate.living"], "devices": devices}
    options = MINIMAL | {"circuits": [circuit, {"id": "floor", "control": "separate"}]}
    with pytest.raises(ConfigError) as raised:
        EntryConfig.from_options(options)
    assert raised.value.code == "invalid_circuit"


def test_minimal_options_get_cautious_defaults() -> None:
    config = EntryConfig.from_options(MINIMAL)
    assert config.level == "simple"
    assert config.signals == {Signal.FLAME: "binary_sensor.flame", Signal.FLOW: "sensor.flow"}
    assert config.installation.boiler.boiler_class is BoilerClass.READ_ONLY
    assert [c.circuit_id for c in config.installation.circuits] == ["main"]
    assert config.installation.zones == ()
    assert config.installation.every_room
    assert config.weather is None
    assert config.monitor.monitoring_days == 7.0
    assert config.monitor.monitor.modulation_scale is ModulationScale.RANGE
    assert config.parameters.value(ParameterKey.HEATING_THRESHOLD) == 15.0  # class default
    assert config.watched_entities == ("binary_sensor.flame", "sensor.flow")
    assert not config.control.configured


def test_control_section_uses_the_boilers_maximum() -> None:
    options = MINIMAL | {
        "boiler": {"class": "flow_setpoint"},
        "parameters": {"max_ch_setpoint": 60},
        "control": {
            "write_path": "opentherm_gw",
            "gateway_id": "gw",
            "confirmed_entity": "sensor.setpoint",
            "topology": "gateway_with_thermostat",
            "curve": {"slope": 0.86},
        },
    }
    control = EntryConfig.from_options(options).control
    assert control.configured
    assert control.loop.control.boiler_max == 60.0
    assert control.loop.control.curve.design_flow == pytest.approx(50.1)  # 20 + 0.86 x 35


def test_the_curve_reads_no_design_outdoor_temperature() -> None:
    """I14.11: the curve is its slope and shift from the fixed 20 °C reference; a design outdoor
    temperature still stored — the building's, or the curve's own (a hand edit) — changes
    nothing: the slope is held at −15 °C inside."""
    control = {
        "write_path": "opentherm_gw",
        "gateway_id": "gw",
        "confirmed_entity": "sensor.setpoint",
        "topology": "gateway_with_thermostat",
        "curve": {"slope": 1.0, "design_outdoor": -25},
    }
    options = MINIMAL | {
        "boiler": {"class": "flow_setpoint"},
        "parameters": {"design_outdoor": -22},
        "control": control,
    }
    curve = EntryConfig.from_options(options).control.loop.control.curve
    assert (curve.design_outdoor, curve.room) == (-15.0, 20.0)
    assert curve.flow(-15.0) == pytest.approx(55.0)


def test_full_options() -> None:
    options = {
        "level": "advanced",
        "signals": {
            "flame": "binary_sensor.flame",
            "flow": "sensor.flow",
            "return": "sensor.ret",
            "gas_meter": "",
        },
        "weather": "weather.home",
        "boiler": {"class": "flow_setpoint", "dhw": "storage", "modulation_scale": "capacity"},
        "parameters": {"boiler_min_power": 4, "boiler_max_power": 24},
        "circuits": [
            {
                "id": "c1",
                "control": "unmixed_shared",
                "max_flow": 45,
                "zones": ["climate.a"],
                "underfloor": ["climate.a"],
            },
            {
                "id": "c2",
                "control": "separate",
                "flow_entity": "sensor.mixed_flow",
                "zones": ["climate.b"],
            },
        ],
        # I14.14: values from before for judgements that lost their fields are not read.
        "monitor": {"condensing_return": 52, "short_burn_min": 8, "monitoring_days": 10},
        "freshness": {"flow": 600, "pressure": None},
    }
    config = EntryConfig.from_options(options)
    assert Signal.GAS_METER not in config.signals  # an empty field is not mapped
    assert config.installation.boiler.boiler_class is BoilerClass.FLOW_SETPOINT
    assert config.installation.circuit("c2").control is CircuitControl.SEPARATE
    assert config.circuit_flow_entities == {"c2": "sensor.mixed_flow"}
    assert config.installation.zone("climate.a").emitter is EmitterType.UNDERFLOOR
    # I14.11: the building's heat loss is measured only — nothing entered gives one.
    assert config.parameters.get(ParameterKey.LOSS_COEFFICIENT).effective() is None
    assert config.monitor.monitor.condensing_return == 55.0  # a gas boiler's dew point (I14.14)
    assert config.monitor.monitor.short_burn_s == 600.0
    assert config.monitor.monitor.diagnosis.min_days == 7.0
    assert "sensor.mixed_flow" in config.watched_entities
    assert "weather.home" in config.watched_entities


@pytest.mark.parametrize(
    "freshness", [{"flow": 600, "weather": 1800}, {"flow": "soon"}, [60], "five minutes"]
)
def test_a_stored_freshness_section_is_not_read(freshness: object) -> None:
    """I15.4 (the owner's decision 4 of 2026-11-30): the plugin decides the age limits — the
    automatic ones its sources earn —, the user sets none: a freshness section still stored (the
    migration to minor version 31 drops it) is read by nothing, whatever it holds."""
    config = EntryConfig.from_options(MINIMAL | {"weather": "weather.home", "freshness": freshness})
    assert not hasattr(config, "freshness")
    assert not hasattr(config, "weather_max_age_s")


def test_the_building_is_measured_only() -> None:
    """I14.11 (the owner's note 8): the Building section is gone — a design load still stored
    gives no heat loss, and a stored heat loss, heating threshold or design outdoor temperature
    (hand edits; the migration drops them) is left out: they are measured, or not asked."""
    stored = MINIMAL | {
        "building": {"design_load_kw": 7.0},
        "parameters": {"loss_coefficient": 0.3, "heating_threshold": 16, "design_outdoor": -20},
    }
    parameters = EntryConfig.from_options(stored).parameters
    for key in (
        ParameterKey.LOSS_COEFFICIENT,
        ParameterKey.HEATING_THRESHOLD,
        ParameterKey.DESIGN_OUTDOOR,
    ):
        found = parameters.get(key).effective()
        assert found is None or found.source is not Source.ENTERED, key


@pytest.mark.parametrize(
    ("options", "code"),
    [
        (MINIMAL | {"parameters": {"boiler_min_power": 0.0}}, "implausible_parameter"),
        (
            MINIMAL | {"circuits": [{"id": "a", "zones": ["c.x"]}, {"id": "b", "zones": ["c.x"]}]},
            "duplicate_zone",
        ),
        (
            MINIMAL | {"circuits": [{"id": "t", "control": "passive_fixed"}]},
            "fixed_temperature_missing",
        ),
        (MINIMAL | {"control": {"write_path": "carrier_pigeon"}}, "invalid_control"),
        (
            MINIMAL | {"control": {"write_path": "entity", "ch_write_type": "sometimes"}},
            "invalid_control",
        ),
    ],
)
def test_unusable_options(options: dict, code: str) -> None:
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(options)
    assert err.value.code == code


@pytest.mark.parametrize(
    "circuits",
    [[], [{"id": "main"}], [{"id": "main", "zones": ["c.a"]}, {"id": "floor", "zones": ["c.b"]}]],
    ids=["none", "one", "two"],
)
def test_every_zone_is_on_a_circuit_that_is_there(circuits: list) -> None:
    """A zone is read only from the circuit that lists it: a zone naming a circuit that is not
    there (the zones' section of minor version 19, a hand edit) is not read, so the check's
    ``unknown_circuit`` never reaches a form (no text is kept for it)."""
    stored = [{"entity_id": "c.x", "circuit": "gone"}, {"entity_id": "c.a", "circuit": "gone"}]
    installation = EntryConfig.from_options(
        MINIMAL | {"circuits": circuits, "zones": stored}
    ).installation
    ids = {c.circuit_id for c in installation.circuits}
    assert all(zone.circuit_id in ids for zone in installation.zones)
    assert "c.x" not in installation.zone_ids
    assert installation.is_valid


_UNSTORED = object()


@pytest.mark.parametrize(
    ("circuits", "expected"),
    [
        (_UNSTORED, ["main"]),
        (None, ["main"]),
        ([], ["main"]),
        ((), ["main"]),
        ([{"id": "floor"}], ["floor"]),
        ([{"id": "a"}, {"id": "b"}], ["a", "b"]),
        ({}, "invalid_circuit"),
        ("main", "invalid_circuit"),
        ([None], "invalid_circuit"),
        ([{}], "invalid_circuit"),
    ],
    ids=["unstored", "none", "empty", "tuple", "one", "two", "mapping", "text", "item", "no_id"],
)
def test_no_stored_shape_gives_zero_circuits(circuits: object, expected: list[str] | str) -> None:
    """The owner's decision of 2026-12-07: the check's ``no_circuit`` never reaches a form. With
    no circuit stored the options imply one, ``main`` (``config._circuits``); circuits stored in
    another shape are ``invalid_circuit``. No stored shape gives zero circuits, so no step and no
    text are kept for it."""
    options = MINIMAL if circuits is _UNSTORED else MINIMAL | {"circuits": circuits}
    if isinstance(expected, str):
        with pytest.raises(ConfigError) as err:
            EntryConfig.from_options(options)
        assert err.value.code == expected
        return
    installation = EntryConfig.from_options(options).installation
    assert [c.circuit_id for c in installation.circuits] == expected
    assert installation.is_valid


def test_unknown_keys_from_a_later_version_are_ignored_and_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """PB-68: a signal or parameter key this version does not know (an entry saved by a later
    version, then a downgrade) is left out and logged, rather than stopping the entry; what is
    known is still read. Negative: an empty unknown key logs nothing."""
    options = MINIMAL | {
        "signals": MINIMAL["signals"] | {"bogus": "a.b", "empty": ""},
        "parameters": {"nope": 1, "boiler_max_power": 24},
    }
    config = EntryConfig.from_options(options)
    assert config.signals == {Signal.FLAME: "binary_sensor.flame", Signal.FLOW: "sensor.flow"}
    assert config.parameters.value(ParameterKey.BOILER_MAX_POWER) == 24.0
    logged = caplog.text
    for key in ("bogus", "nope"):
        assert key in logged
    assert "empty" not in logged


def test_alarm_thresholds_default_and_options() -> None:
    from custom_components.vtherm_smart_boiler.core.alarms import add_water_band

    defaults = EntryConfig.from_options(MINIMAL).monitor.alarms
    assert defaults.pressure_low is None  # Y1: no "add water" threshold by default
    assert defaults.add_water_below is None
    assert defaults.pressure_high is None  # decision 13: no high-pressure limits by default
    options = MINIMAL | {
        "monitor": {
            "add_water_below": 0.8,
            "pressure_high_warning": 2.2,
            "pressure_high_alarm": 2.6,
            "flue_gas_warning": 70,
            "flue_gas_alarm": 90,
            # I14.14: no fields any more; values from before are not read.
            "starts_per_hour_limit": 8,
            "unstable_burns_limit": 5,
        }
    }
    alarms = EntryConfig.from_options(options).monitor.alarms
    assert alarms.pressure_low == add_water_band(0.8)
    assert alarms.add_water_below == 0.8
    assert (alarms.pressure_high.warning, alarms.pressure_high.alarm) == (2.2, 2.6)
    assert (alarms.flue_gas.warning, alarms.flue_gas.alarm) == (70.0, 90.0)
    assert not hasattr(alarms, "starts_per_hour")


def test_the_boilers_anti_cycling_time_and_ignition_tries_are_read() -> None:
    """The owner's decision of 2026-11-30: two optional facts in the boiler section — none by
    default — which the starts and ignition alarms follow."""
    defaults = EntryConfig.from_options(MINIMAL).monitor.alarms
    assert (defaults.anti_cycling_min, defaults.ignition_tries) == (None, None)
    options = MINIMAL | {"boiler": {"anti_cycling_min": 7.0, "ignition_tries": 5.0}}
    alarms = EntryConfig.from_options(options).monitor.alarms
    assert (alarms.anti_cycling_min, alarms.ignition_tries) == (7.0, 5)
    assert isinstance(alarms.ignition_tries, int)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("anti_cycling_min", -1),
        ("anti_cycling_min", 61),
        ("anti_cycling_min", "soon"),
        ("anti_cycling_min", True),
        ("ignition_tries", 0),
        ("ignition_tries", 11),
        ("ignition_tries", 3.5),
    ],
)
def test_a_boiler_fact_outside_its_bounds_cannot_be_used(key: str, value: object) -> None:
    """PB-24: a hand edit outside 0–60 min or 1–10 whole tries is refused, named on the
    boiler step."""
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(MINIMAL | {"boiler": {key: value}})
    assert (err.value.code, err.value.subject) == ("invalid_boiler", key)


def test_the_old_low_pressure_limits_are_no_longer_read() -> None:
    """Y1: 0.2.1's warning and alarm below 1.0 / 0.7 bar are gone — stored ones (the entry
    migration drops them) give no low-pressure alarm."""
    options = MINIMAL | {"monitor": {"pressure_low_warning": 1.0, "pressure_low_alarm": 0.7}}
    assert EntryConfig.from_options(options).monitor.alarms.pressure_low is None


@pytest.mark.parametrize("value", [0.05, 2.5, "a lot", -1])
def test_an_add_water_threshold_outside_its_range_cannot_be_used(value: object) -> None:
    """A hand edit outside 0.1–2.0 bar is shown on the monitor step (P-70)."""
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(MINIMAL | {"monitor": {"add_water_below": value}})
    assert (err.value.code, err.value.subject) == ("invalid_monitor", "add_water_below")


@pytest.mark.parametrize(
    "monitor",
    [
        {"pressure_high_warning": 2.9, "pressure_high_alarm": 2.8},
        {"flue_gas_warning": 100, "flue_gas_alarm": 90},
    ],
)
def test_alarm_limits_must_be_in_order(monitor: dict) -> None:
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(MINIMAL | {"monitor": monitor})
    assert err.value.code == "alarm_limits_out_of_order"


def test_a_broken_control_section_keeps_the_monitor_at_setup() -> None:
    """The flow refuses such options; at setup — options saved by an older version that a newer
    check refuses — control is left out with its problem named, and the monitor keeps running."""
    options = MINIMAL | {"control": {"write_path": "entity", "ch_write_type": "sometimes"}}
    with pytest.raises(ConfigError):
        EntryConfig.from_options(options)
    config = EntryConfig.from_options(options, strict_control=False)
    assert not config.control.configured
    assert config.control_problem is not None
    assert EntryConfig.from_options(MINIMAL, strict_control=False).control_problem is None


def test_the_monitors_judgements_have_their_values_in_the_code() -> None:
    """I14.14: the diagnosis covers the latest 28 days with data and needs 7; the short burn is
    10 minutes; the condensing return is the fuel's dew point — fuel oil's 47.0 °C, LPG's 51 °C,
    else natural gas's 55 °C (also a boiler whose fuel is not said) — and "good condensing" the
    fuel's share (Butcher 2004): 90 % gas or a fuel not said, 85 % LPG, 75 % oil. Values stored
    for them from before change nothing."""
    options = {
        "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"},
        "monitor": {"monitoring_days": 14, "verdict_window_days": 7, "condensing_return": 40},
    }
    monitor = EntryConfig.from_options(options).monitor
    assert (monitor.monitoring_days, monitor.monitor.diagnosis_window_days) == (7.0, 28)
    assert monitor.monitor.short_burn_s == 600.0
    assert monitor.monitor.condensing_return == 55.0
    assert monitor.monitor.diagnosis.good_condensing_share == 0.9
    for source, line, good in (("oil", 47.0, 0.75), ("lpg", 51.0, 0.85), ("gas", 55.0, 0.9)):
        fuel = EntryConfig.from_options(options | {"boiler": {"heat_source": source}}).monitor
        assert (fuel.monitor.condensing_return, fuel.monitor.diagnosis.good_condensing_share) == (
            line,
            good,
        )


def test_the_diagnosis_knows_whether_the_boiler_condenses() -> None:
    assert EntryConfig.from_options(MINIMAL).monitor.monitor.diagnosis.condensing_boiler is True
    options = MINIMAL | {"boiler": {"condensing": False}}
    diagnosis = EntryConfig.from_options(options).monitor.monitor.diagnosis
    assert diagnosis.condensing_boiler is False


def test_the_diagnosis_is_the_same_whatever_writes_to_the_boiler() -> None:
    """I15.3: the diagnosis is the boiler's own condition — nothing in it depends on how control
    writes to the boiler, or whether it may (the verdict's "control sets the water" went)."""

    def options_of(options: dict) -> object:
        return EntryConfig.from_options(options).monitor.monitor.diagnosis

    gateway = {"write_path": "opentherm_gw", "gateway_id": "gw"}
    relay = {"write_path": "relay", "relay_entity": "switch.r", "relay_is_separate_contact": True}
    found = {
        options_of(MINIMAL),
        options_of(MINIMAL | {"boiler": {"class": "flow_setpoint"}, "control": gateway}),
        options_of(MINIMAL | {"boiler": {"class": "on_off"}, "control": relay}),
        options_of(MINIMAL | {"boiler": {"class": "curve_only"}}),
    }
    assert len(found) == 1


# --- X4: the circuit maximum's alarm (decision 10), the zone's "closes when off" (decision 4) ---


def test_a_circuit_with_a_maximum_gets_its_alarm_temperature_and_time() -> None:
    """Pre-filled when absent — the maximum + 5 K and 10 minutes — so never empty; a stored
    value wins; a circuit without a maximum has no alarm."""
    options = MINIMAL | {"circuits": [{"id": "main", "max_flow": 40}]}
    circuit = EntryConfig.from_options(options).installation.circuits[0]
    assert (circuit.max_flow_alarm, circuit.max_flow_alarm_s) == (45.0, 600.0)
    stored = {"id": "main", "max_flow": 40, "max_flow_alarm": 48, "max_flow_alarm_min": 20}
    circuit = EntryConfig.from_options(MINIMAL | {"circuits": [stored]}).installation.circuits[0]
    assert (circuit.max_flow_alarm, circuit.max_flow_alarm_s) == (48.0, 1200.0)
    plain = EntryConfig.from_options(MINIMAL | {"circuits": [{"id": "main"}]})
    assert plain.installation.circuits[0].max_flow_alarm is None
    assert plain.installation.circuits[0].max_flow_alarm_s is None
    # Negative: a stored alarm left behind without its maximum raises nothing.
    orphan = {"id": "main", "max_flow_alarm": 48, "max_flow_alarm_min": 20}
    circuit = EntryConfig.from_options(MINIMAL | {"circuits": [orphan]}).installation.circuits[0]
    assert circuit.max_flow_alarm is None


def test_the_rooms_are_vts_and_the_options_keep_only_the_mapping() -> None:
    """I12.11: no zone list of the plugin's — a zones' section left by a hand edit is not read,
    whatever its shape; the only circuit takes every room, its emitter lists kept and a room or
    device list beside them not read; several circuits each keep their list."""
    zones = [{"entity_id": "climate.a", "closes_when_off": True}, "climate.b"]
    one = {
        "id": "main",
        "zones": ["climate.x"],
        "devices": "not read",
        "underfloor": ["climate.a"],
        "convectors": ["climate.b", "climate.a"],
    }
    installation = EntryConfig.from_options(
        MINIMAL | {"zones": zones, "circuits": [one]}
    ).installation
    assert installation.zones == (
        Zone("climate.a", "main", EmitterType.UNDERFLOOR),
        Zone("climate.b", "main", EmitterType.CONVECTOR),
    )
    assert installation.with_rooms(["climate.a", "climate.c"]).zones == (
        Zone("climate.a", "main", EmitterType.UNDERFLOOR),
        Zone("climate.c", "main"),
    )
    several = [{"id": "main", "zones": ["climate.a"]}, {"id": "floor", "zones": ["climate.b"]}]
    installation = EntryConfig.from_options(MINIMAL | {"circuits": several}).installation
    assert [(z.zone_id, z.circuit_id) for z in installation.zones] == [
        ("climate.a", "main"),
        ("climate.b", "floor"),
    ]


def test_the_migration_drops_the_zones_and_the_only_circuits_list() -> None:
    """I12.11 (minor version 25): the zones' section goes; the only circuit's room and device
    lists go, its emitter lists stay; several circuits keep theirs; a circuit list of another
    shape is left for the check."""
    from custom_components.vtherm_smart_boiler.config import rooms_from_vt

    one = {"id": "main", "zones": ["c.a"], "devices": {"c.a": ["s.a"]}, "underfloor": ["c.a"]}
    options = MINIMAL | {"zones": [{"entity_id": "c.a", "closes_when_off": True}]}
    moved = rooms_from_vt(options | {"circuits": [one]})
    assert moved == MINIMAL | {"circuits": [{"id": "main", "underfloor": ["c.a"]}]}
    several = [{"id": "main", "zones": ["c.a"]}, {"id": "floor", "zones": ["c.b"]}]
    assert rooms_from_vt(options | {"circuits": several}) == MINIMAL | {"circuits": several}
    assert rooms_from_vt(MINIMAL | {"circuits": "odd"}) == MINIMAL | {"circuits": "odd"}
    assert rooms_from_vt(MINIMAL | {"circuits": ["odd"]}) == MINIMAL | {"circuits": ["odd"]}
    assert rooms_from_vt(MINIMAL) == MINIMAL


# --- X5: one entity, one signal (P-16, T-32); unknown stored values (P-70) -----------------------


@pytest.mark.parametrize(
    "stored",
    [
        {"flame": "binary_sensor.flame", "flow": "sensor.flow", "return": "sensor.flow"},
        # Stored in another order: the form's order still decides which signal keeps it.
        {"return": "sensor.flow", "flame": "binary_sensor.flame", "flow": "sensor.flow"},
    ],
    ids=["form_order", "stored_reversed"],
)
def test_one_entity_for_two_signals_drops_the_later_one(stored: dict) -> None:
    """X5.2: the first signal in the form's order keeps a shared entity and the later one is
    dropped — absent from the signals, so the feature that needs it is inactive and names it —
    and control gets the blocker ``entity_for_two_signals``. No ``ConfigError``: the monitor
    runs."""
    from custom_components.vtherm_smart_boiler.control_config import config_blockers
    from custom_components.vtherm_smart_boiler.core.signal_check import (
        Feature,
        FeatureStatus,
        features,
    )

    options = {
        "signals": stored,
        "boiler": {"class": "flow_setpoint"},
        "circuits": [{"id": "main", "unmixed_underfloor": "no"}],  # I14.1
        "control": {
            "write_path": "opentherm_gw",
            "gateway_id": "gw",
            "confirmed_entity": "sensor.setpoint",
            "topology": "gateway_with_thermostat",
            "thermostat_kind": "opentherm",
            "curve": {"slope": 1.0},
            "vt_boiler_helper": "input_boolean.vt_boiler",  # I12
        },
    }
    config = EntryConfig.from_options(options)
    assert config.signals == {Signal.FLAME: "binary_sensor.flame", Signal.FLOW: "sensor.flow"}
    assert config.shared_signals == {Signal.RETURN: Signal.FLOW}
    condensing = features(frozenset(config.signals), False, False, shared=config.shared_signals)[
        Feature.CONDENSING
    ]
    assert condensing.status is FeatureStatus.INACTIVE
    # Y4: named as dropped, with the signal that kept the entity.
    assert condensing.missing == ("entity_for_two_signals",)
    assert condensing.shared == ((Signal.RETURN, Signal.FLOW),)
    blockers = config_blockers(config.control, config.installation, config.shared_signals)
    assert blockers == ["entity_for_two_signals"]
    # The control's setpoint read-back is watched too, without a CH setpoint signal (X6).
    assert config.watched_entities == ("binary_sensor.flame", "sensor.flow", "sensor.setpoint")


@pytest.mark.parametrize(
    "extra",
    [{"return": "sensor.return"}, {"return": ""}, {"return": None}, {}],
    ids=["different", "empty", "none", "absent"],
)
def test_different_or_empty_signal_entities_are_kept(extra: dict) -> None:
    """Negative: two different entities are both kept; a field left empty is never a
    duplicate."""
    config = EntryConfig.from_options({"signals": MINIMAL["signals"] | extra})
    assert config.shared_signals == {}
    assert (Signal.RETURN in config.signals) is bool(extra.get("return"))


def test_the_form_lists_the_signals_in_their_precedence() -> None:
    """The form's order and the parser's precedence are one list — but for control's heating
    on/off read-back, which no monitor feature reads (I8.5b), and the user's hot-water controls,
    which nothing of the plugin's reads (I14.20)."""
    from custom_components.vtherm_smart_boiler.config_flow import SIGNAL_FIELDS
    from custom_components.vtherm_smart_boiler.const import NOT_SIGNALS
    from custom_components.vtherm_smart_boiler.core.signals import SIGNAL_PRECEDENCE

    fields = tuple(key for key in SIGNAL_FIELDS if key not in NOT_SIGNALS)
    assert fields == tuple(signal.value for signal in SIGNAL_PRECEDENCE)
    assert set(SIGNAL_PRECEDENCE) == set(Signal)


@pytest.mark.parametrize(
    ("options", "code", "subject"),
    [
        (MINIMAL | {"boiler": {"class": "steam"}}, "invalid_boiler", "class"),
        (MINIMAL | {"boiler": {"dhw": "tea"}}, "invalid_boiler", "dhw"),
        (MINIMAL | {"boiler": {"modulation_scale": "loud"}}, "invalid_boiler", "modulation_scale"),
        (
            MINIMAL | {"circuits": [{"id": "main", "control": "magic"}]},
            "invalid_circuit",
            "control",
        ),
        (
            MINIMAL | {"circuits": [{"id": "main", "max_flow": "hot"}]},
            "invalid_circuit",
            "max_flow",
        ),
        (MINIMAL | {"circuits": [{"control": "unmixed_shared"}]}, "invalid_circuit", "id"),
        (
            MINIMAL | {"circuits": [{"id": "main", "underfloor": "climate.a"}]},
            "invalid_circuit",
            "main",
        ),
        (
            MINIMAL | {"monitor": {"flue_gas_warning": "warm"}},
            "invalid_monitor",
            "flue_gas_warning",
        ),
    ],
)
def test_unknown_stored_values_name_their_section(options: dict, code: str, subject: str) -> None:
    """P-70: a value this version does not know — a hand edit, an option of another version —
    raises a ``ConfigError`` naming its section (the form shows it on that section's step),
    never a bare ``ValueError``."""
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(options)
    assert (err.value.code, err.value.subject) == (code, subject)


# PB-24 (TB-25): an underfloor circuit with its maximum, and a gateway's control section.
UNDERFLOOR = MINIMAL | {
    "boiler": {"class": "flow_setpoint"},
    "circuits": [{"id": "floor", "max_flow": 40}],
    "zones": [{"entity_id": "climate.a", "circuit": "floor", "emitter": "underfloor"}],
}
GATEWAY_CONTROL = {
    "write_path": "opentherm_gw",
    "gateway_id": "gw",
    "confirmed_entity": "sensor.setpoint",
    "topology": "gateway_standalone",
    "thermostat_kind": "none",
    "curve": {"slope": 0.43},
}
NAN, INF = float("nan"), float("inf")


def _floor_circuit(**values: object) -> dict:
    return UNDERFLOOR | {"circuits": [{"id": "floor", "max_flow": 40} | values]}


@pytest.mark.parametrize(
    ("options", "code", "subject"),
    [
        *(
            (_floor_circuit(max_flow=value), "invalid_circuit", "max_flow")
            for value in ("nan", "inf", NAN, INF, -5, 500, 19.5, True)
        ),
        (_floor_circuit(max_flow_alarm="nan"), "invalid_circuit", "max_flow_alarm"),
        (_floor_circuit(max_flow_alarm=101), "invalid_circuit", "max_flow_alarm"),
        (_floor_circuit(max_flow_alarm_min=0), "invalid_circuit", "max_flow_alarm_min"),
        (_floor_circuit(fixed_temperature="-inf"), "invalid_circuit", "fixed_temperature"),
        *(
            (MINIMAL | {"monitor": {key: value}}, "invalid_monitor", key)
            for key, value in (
                ("pressure_high_alarm", "nan"),
                ("flue_gas_warning", 500),
            )
        ),
        (MINIMAL | {"boiler": {"condensing": "false"}}, "invalid_boiler", "condensing"),
        (MINIMAL | {"boiler": {"bypass": 1}}, "invalid_boiler", "bypass"),
    ],
)
def test_stored_numbers_outside_the_form_are_refused(
    options: dict, code: str, subject: str
) -> None:
    """PB-24 (TB-25): a number the form bounds, read back not finite or outside the form's
    bounds — a hand edit, an import — is refused naming its section, never used or widened: a
    circuit maximum of nan would drop an underfloor circuit's cap; a flag is a yes or a no,
    never text read as true."""
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(options)
    assert (err.value.code, err.value.subject) == (code, subject)


def test_stored_numbers_at_the_form_bounds_are_kept() -> None:
    """The bounds themselves, and nothing stored, are read as before (the negative of PB-24)."""
    config = EntryConfig.from_options(
        _floor_circuit(max_flow=20, max_flow_alarm=100, max_flow_alarm_min=120)
        | {"monitor": {"flue_gas_warning": 40, "flue_gas_alarm": 200}}
    )
    circuit = config.installation.circuits[0]
    assert (circuit.max_flow, circuit.max_flow_alarm) == (20.0, 100.0)
    assert (config.monitor.alarms.flue_gas.warning, config.monitor.alarms.flue_gas.alarm) == (
        40.0,
        200.0,
    )
    floor = EntryConfig.from_options(UNDERFLOOR | {"monitor": {"flue_gas_warning": None}})
    assert floor.installation.circuits[0].max_flow == 40.0
    assert floor.monitor.monitoring_days == 7.0


@pytest.mark.parametrize(
    ("changes", "key"),
    [
        ({"curve": {"slope": "nan"}}, "slope"),
        ({"curve": {"slope": 1.0, "shift": 20}}, "shift"),
        ({"decision_interval_min": 0}, "decision_interval_min"),
        ({"decision_interval_min": "nan"}, "decision_interval_min"),
    ],
)
def test_stored_control_numbers_outside_the_form_leave_control_out(changes: dict, key: str) -> None:
    """PB-24 (TB-25): a control value the form bounds, stored not finite or outside them, is
    refused at a save (the control step shows it) and leaves control out at setup — the monitor
    runs, an owed hand-back still goes out through the options the boiler was taken with."""
    options = UNDERFLOOR | {"control": GATEWAY_CONTROL | changes}
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(options)
    assert err.value.code == "invalid_control"
    assert key in str(err.value)
    config = EntryConfig.from_options(options, strict_control=False)
    assert not config.control.configured
    assert config.control_problem is not None
    assert key in config.control_problem
    assert EntryConfig.from_options(UNDERFLOOR | {"control": GATEWAY_CONTROL}).control.configured


@pytest.mark.usefixtures("comfort_correction_offered")
@pytest.mark.parametrize(
    ("changes", "key"),
    [
        ({"comfort_correction": "false"}, "comfort_correction"),
        ({"comfort_correction_max_k": 99.0}, "comfort_correction_max_k"),
    ],
)
def test_a_wrong_comfort_correction_leaves_control_out_where_offered(
    changes: dict, key: str
) -> None:
    """PB-24 for the comfort correction, where it is offered (a later re-enable): a tick or a
    limit the form would not take is refused at a save and leaves control out at setup."""
    options = UNDERFLOOR | {"control": GATEWAY_CONTROL | changes}
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(options)
    assert err.value.code == "invalid_control"
    assert key in str(err.value)
    assert not EntryConfig.from_options(options, strict_control=False).control.configured


@pytest.mark.parametrize(
    "changes",
    [
        {"comfort_correction": True},
        {"comfort_correction": "false"},
        {"comfort_correction": "true"},
        {"comfort_correction": 1},
        {"comfort_correction": [True]},
        {"comfort_correction": True, "comfort_correction_max_k": 99.0},
        {"comfort_correction": True, "comfort_correction_max_k": float("nan")},
        {"comfort_correction": True, "comfort_correction_max_k": "three"},
        {"comfort_correction_max_k": ""},
        {"comfort_correction_max_k": True},
    ],
)
def test_a_stored_comfort_correction_is_off_and_never_a_problem(changes: dict) -> None:
    """I22 (the owner's decision of 2026-12-08): the comfort correction is not offered in this
    version. Stored on by a hand edit, of the wrong type, or with a limit out of range: off, no
    error at a save, nothing that leaves control out or blocks it."""
    options = UNDERFLOOR | {"control": GATEWAY_CONTROL | changes}
    config = EntryConfig.from_options(options)
    assert config.control.configured
    assert config.control_problem is None
    assert not config.control.loop.control.comfort_correction
    low, high = CONTROL_BOUNDS["comfort_correction_max_k"]
    assert low <= config.control.loop.control.correction_max_k <= high


SECTIONS_OF_ANOTHER_SHAPE = [
    ("signals", ["binary_sensor.flame"], "invalid_signals"),
    ("boiler", "flow_setpoint", "invalid_boiler"),
    ("circuits", {"id": "main"}, "invalid_circuit"),
    ("circuits", ["main"], "invalid_circuit"),
    ("parameters", [], "invalid_parameters"),
    ("monitor", [], "invalid_monitor"),
    ("control", ["opentherm_gw"], "invalid_control"),
    ("control", "opentherm_gw", "invalid_control"),
]


@pytest.mark.parametrize(("section", "value", "code"), SECTIONS_OF_ANOTHER_SHAPE)
def test_a_section_of_another_shape_is_refused_naming_it(
    section: str, value: object, code: str
) -> None:
    """PB-06: a section of another shape — a list where a mapping belongs, text where a section
    belongs (a hand edit, an import) — raises a ``ConfigError`` naming it, never an
    ``AttributeError``; a control section so leaves control out at setup."""
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(MINIMAL | {section: value})
    assert (err.value.code, err.value.subject) == (code, section)
    if section == "control":
        config = EntryConfig.from_options(MINIMAL | {section: value}, strict_control=False)
        assert not config.control.configured
        assert config.control_problem is not None


@pytest.mark.parametrize("section", sorted({s for s, _, _ in SECTIONS_OF_ANOTHER_SHAPE}))
def test_a_section_stored_as_none_reads_as_empty(section: str) -> None:
    """The negative of PB-06: a section stored as nothing (``None``) is no section."""
    config = EntryConfig.from_options(MINIMAL | {section: None})
    assert not config.control.configured


@pytest.mark.parametrize(
    ("signals", "control", "recorded"),
    [
        ({}, {"write_path": "opentherm_gw", "confirmed_entity": "sensor.setpoint"}, True),
        (
            {"ch_setpoint": "sensor.ch"},
            {"write_path": "opentherm_gw", "confirmed_entity": "s"},
            False,
        ),
        ({}, {}, False),  # no control: no read-back
        ({}, {"write_path": "opentherm_gw"}, False),  # control without a read-back
    ],
)
def test_the_setpoint_read_back_is_recorded_without_a_setpoint_signal(
    signals: dict, control: dict, recorded: bool
) -> None:
    """X6: the lowest water temperature's evidence needs the setpoint in force; without the
    boiler's CH setpoint signal, the control's read-back is recorded into the history (and
    watched); with the signal, or without control, nothing more is watched."""
    options = MINIMAL | {"signals": MINIMAL["signals"] | signals, "control": control}
    config = EntryConfig.from_options(options, strict_control=False)
    read_back = control.get("confirmed_entity") if recorded else None
    assert config.setpoint_read_back == read_back
    assert (read_back in config.watched_entities) is recorded


# P-19 (X7): every entity the options name, so a rename can be followed and a removal told.
NAMING = {
    "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow", "outdoor": "sensor.out"},
    "weather": "weather.home",
    "boiler": {"class": "flow_setpoint"},
    "circuits": [
        {
            "id": "main",
            "flow_entity": "sensor.circuit_flow",
            "underfloor": ["climate.living"],
            "convectors": ["climate.bedroom"],
        }
    ],
    "freshness": {"flow": 600},
    "control": {
        "write_path": "entity",
        "topology": "virtual",
        "setpoint_entity": "number.setpoint",
        "ch_entity": "switch.heating",
        "hand_back_entity": "switch.external",
        "confirmed_entity": "sensor.confirmed",
        "ch_confirmed_entity": "binary_sensor.heating_echo",
        "thermostat_setpoint_entity": "sensor.thermostat_setpoint",
        "restart_entity": "sensor.uptime",
        "curve": {"slope": 0.86},
    },
}


def test_every_entity_the_options_name_is_found_with_its_fields() -> None:
    assert named_entities(NAMING) == {
        "binary_sensor.flame": ("signals.flame",),
        "sensor.flow": ("signals.flow",),
        "sensor.out": ("signals.outdoor",),
        "weather.home": ("weather",),
        "sensor.circuit_flow": ("circuits.main.flow_entity",),
        "climate.living": ("zones",),
        "climate.bedroom": ("zones",),
        "number.setpoint": ("control.setpoint_entity",),
        "switch.heating": ("control.ch_entity",),
        "switch.external": ("control.hand_back_entity",),
        "sensor.confirmed": ("control.confirmed_entity",),
        "binary_sensor.heating_echo": ("control.ch_confirmed_entity",),
        "sensor.thermostat_setpoint": ("control.thermostat_setpoint_entity",),
        "sensor.uptime": ("control.restart_entity",),
    }
    # Every entity the entry follows is among them.
    assert set(EntryConfig.from_options(NAMING).watched_entities) <= set(named_entities(NAMING))


@pytest.mark.parametrize(
    ("old", "new", "changed"),
    [
        ("climate.living", "climate.lounge", ("circuits",)),
        ("climate.bedroom", "climate.guest_room", ("circuits",)),
        ("sensor.flow", "sensor.boiler_flow", ("signals",)),
        ("sensor.circuit_flow", "sensor.radiator_flow", ("circuits",)),
        ("weather.home", "weather.house", ("weather",)),
        ("number.setpoint", "number.boiler_setpoint", ("control",)),
    ],
)
def test_a_renamed_entity_is_replaced_wherever_the_options_name_it(
    old: str, new: str, changed: tuple[str, ...]
) -> None:
    import copy

    before = copy.deepcopy(NAMING)
    renamed = rename_entity(NAMING, old, new)
    assert NAMING == before  # the stored options are not touched
    assert old not in named_entities(renamed)
    assert named_entities(renamed)[new] == named_entities(NAMING)[old]
    assert {key for key in NAMING if renamed[key] != NAMING[key]} == set(changed)
    EntryConfig.from_options(renamed)  # still options this version reads


@pytest.mark.parametrize(
    "old",
    [
        "climate.elsewhere",  # an entity the options do not name
        "main",  # a circuit's ID is no entity
        "flow",  # nor is a signal's key
        "chosen_zone",  # nor an option's value
    ],
)
def test_renaming_what_the_options_do_not_name_as_an_entity_changes_nothing(old: str) -> None:
    assert rename_entity(NAMING, old, "sensor.new") == NAMING


@pytest.mark.parametrize(
    "broken",
    [
        {"signals": None, "zones": "climate.a", "circuits": {"id": "main"}},
        {"zones": [None, {"entity_id": None}, {"entity_id": "climate.a"}]},
        {"control": ["setpoint_entity"], "weather": 5},
        {},
    ],
)
def test_options_of_another_shape_name_what_they_can_and_never_raise(broken: dict) -> None:
    """Missing data: a hand edit of another shape is read as far as it goes; nothing raises."""
    found = named_entities(broken)
    assert set(found) <= {"climate.a"}
    assert rename_entity(broken, "climate.a", "climate.b") is not None


def test_an_entry_without_boiler_signals_parses() -> None:
    """X8 (R4): flame and flow are optional for the whole entry — a home with only a relay is
    monitored too; no signal at all, or flame without flow, parses."""
    for signals in ({}, {"flame": "binary_sensor.flame"}, {"flow": "sensor.flow"}):
        config = EntryConfig.from_options({"signals": signals})
        assert set(config.signals) == {Signal(key) for key in signals}
        assert config.shared_signals == {}
    config = EntryConfig.from_options({})
    assert config.signals == {}


def test_flame_and_flow_sharing_one_entity_drop_the_flow() -> None:
    """X5's carry-over: one entity for flame and flow (a hand edit) — the flow is dropped as a
    shared signal, never a ``missing_signal`` for the whole entry."""
    config = EntryConfig.from_options({"signals": {"flame": "sensor.x", "flow": "sensor.x"}})
    assert config.signals == {Signal.FLAME: "sensor.x"}
    assert config.shared_signals == {Signal.FLOW: Signal.FLAME}


def test_the_boiler_power_signal_parses() -> None:
    """R4: the boiler's electric power, a power sensor in W (kW converted), plausible to
    100 kW; used only as a relay's proof that the boiler heats."""
    from custom_components.vtherm_smart_boiler.core.signals import (
        SIGNAL_PRECEDENCE,
        SIGNAL_SPECS,
        SignalKind,
    )
    from custom_components.vtherm_smart_boiler.units import signal_value

    config = EntryConfig.from_options({"signals": {"boiler_power": "sensor.plug_power"}})
    assert config.signals == {Signal.BOILER_POWER: "sensor.plug_power"}
    assert SIGNAL_SPECS[Signal.BOILER_POWER].kind is SignalKind.POWER
    assert Signal.BOILER_POWER in SIGNAL_PRECEDENCE
    assert signal_value(Signal.BOILER_POWER, "120", "W") == 120.0
    assert signal_value(Signal.BOILER_POWER, "0.12", "kW") == pytest.approx(120.0)
    assert signal_value(Signal.BOILER_POWER, "120", None) == 120.0  # no unit: W
    assert signal_value(Signal.BOILER_POWER, "200", "kW") is None  # beyond 100 kW
    assert signal_value(Signal.BOILER_POWER, "-5", "W") is None
    assert signal_value(Signal.BOILER_POWER, "120", "V") is None  # not a power unit
    assert signal_value(Signal.BOILER_POWER, "unavailable", "W") is None


def test_a_relay_control_section_parses() -> None:
    options = {
        "boiler": {"class": "on_off"},
        "zones": [{"entity_id": "climate.a"}],
        "control": {
            "write_path": "relay",
            "relay_entity": "switch.boiler_relay",
            "relay_is_separate_contact": True,
            "relay_reports_state": "yes",
        },
    }
    config = EntryConfig.from_options(options)
    assert config.control.configured
    assert config.control.relay.entity == "switch.boiler_relay"
    assert "switch.boiler_relay" in named_entities(options)
    assert named_entities(options)["switch.boiler_relay"] == ("control.relay_entity",)


@pytest.mark.parametrize(
    ("monitor", "limits"),
    [
        ({}, None),
        ({"pressure_high_warning": "", "pressure_high_alarm": None}, None),
        ({"pressure_high_warning": 2.9}, (2.9, None)),
        ({"pressure_high_alarm": 1.8}, (None, 1.8)),
        ({"pressure_high_warning": 1.7, "pressure_high_alarm": 1.9}, (1.7, 1.9)),
    ],
    ids=["none", "empty", "warning_only", "alarm_only", "both"],
)
def test_the_high_pressure_limits_are_each_optional(
    monitor: dict, limits: tuple[float | None, float | None] | None
) -> None:
    """Decision 13 (SB-18): each limit optional, none by default; "alarm above the warning"
    only where both are set — one alone is never compared with a default."""
    band = EntryConfig.from_options(MINIMAL | {"monitor": monitor}).monitor.alarms.pressure_high
    assert (None if band is None else (band.warning, band.alarm)) == limits


@pytest.mark.parametrize("value", [1.4, 4.1, "high", True, float("nan")])
def test_a_high_pressure_limit_outside_the_forms_bounds_cannot_be_used(value: object) -> None:
    for key in ("pressure_high_warning", "pressure_high_alarm"):
        with pytest.raises(ConfigError) as err:
            EntryConfig.from_options(MINIMAL | {"monitor": {key: value}})
        assert (err.value.code, err.value.subject) == ("invalid_monitor", key)


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        (
            {"signals": {"pressure": "sensor.p"}},
            {"pressure_high_warning": 2.5, "pressure_high_alarm": 2.8},
        ),
        (
            {"signals": {"pressure": "sensor.p"}, "monitor": {"monitoring_days": 7}},
            {"monitoring_days": 7, "pressure_high_warning": 2.5, "pressure_high_alarm": 2.8},
        ),
        (
            {"signals": {"pressure": "sensor.p"}, "monitor": {"pressure_high_alarm": 3.0}},
            {"pressure_high_warning": 2.5, "pressure_high_alarm": 3.0},
        ),
        (
            {
                "signals": {"pressure": "sensor.p"},
                "monitor": {"pressure_high_warning": 1.8, "pressure_high_alarm": 2.0},
            },
            None,
        ),
        ({"signals": {"flame": "binary_sensor.f"}}, None),
        ({"signals": {"pressure": ""}}, None),
        ({"signals": "pressure"}, None),
        ({"signals": {"pressure": "sensor.p"}, "monitor": ["pressure_high_alarm"]}, None),
    ],
    ids=[
        "no_monitor",
        "monitor_without",
        "one_stored",
        "both_stored",
        "no_pressure",
        "pressure_empty",
        "signals_of_another_shape",
        "monitor_of_another_shape",
    ],
)
def test_the_migration_keeps_the_high_pressure_limits_an_entry_ran_with(
    options: dict, expected: dict | None
) -> None:
    """Decision 13 (minor version 5): an entry from before, with the water pressure mapped,
    keeps 0.2.2's 2.5 / 2.8 bar for each limit it did not store — no alarm drops silently; a
    stored limit stays as stored. Without the pressure, or a section of another shape (refused
    by the reader with its reason), nothing is written."""
    assert migrated_pressure_high(options) == expected


# --- I6.1: the setup's first answers (decisions 1, 6, 7, 8, 12) ------------------------------

OTGW_CONTROL = {
    "write_path": "opentherm_gw",
    "gateway_id": "gw",
    "confirmed_entity": "sensor.setpoint",
    "topology": "gateway_with_thermostat",
    "thermostat_kind": "opentherm",
    "curve": {"slope": 1.0},
}
ANSWERED = {
    "connection": "boiler_module",
    "control_mode": "monitor",
    "heat_source": "gas",
    "type": "combi_tank",
    "dhw_priority": False,
}


def test_an_entry_from_before_the_panel_reads_as_before() -> None:
    """Decision 12: no answer stored — nothing changes: the stored class and hot-water kind,
    the priority taken as before (hot water takes the heat), and no mode reason for control."""
    from custom_components.vtherm_smart_boiler.config import BoilerPanel

    options = MINIMAL | {"boiler": {"class": "flow_setpoint", "dhw": "combi"}}
    config = EntryConfig.from_options(options)
    assert config.panel == BoilerPanel()
    assert config.panel.dhw_priority is True
    assert config.installation.boiler.boiler_class is BoilerClass.FLOW_SETPOINT
    assert config.installation.boiler.dhw.value == "combi"
    assert config.control.connection is None
    assert config.control.control_mode is None


def test_the_panels_answers_are_read_and_decide_the_class_and_hot_water() -> None:
    """Decisions 2, 5 and 8: where the panel is answered, the class follows the connection and
    the mode, and the hot-water kind the boiler type — whatever a hand edit stored beside them."""
    from custom_components.vtherm_smart_boiler.control_config import ControlMode
    from custom_components.vtherm_smart_boiler.core.installation import BoilerType, HeatSource

    boiler = ANSWERED | {"class": "flow_setpoint", "dhw": "none"}
    config = EntryConfig.from_options(MINIMAL | {"boiler": boiler})
    panel = config.panel
    assert panel.connection == "boiler_module"
    assert panel.control_mode is ControlMode.MONITOR
    assert panel.heat_source is HeatSource.GAS
    assert panel.boiler_type is BoilerType.COMBI_TANK
    assert panel.dhw_priority is False
    assert config.installation.boiler.boiler_class is BoilerClass.READ_ONLY
    assert config.installation.boiler.dhw.value == "storage"
    assert config.monitor.monitor.has_dhw
    assert config.control.connection == "boiler_module"
    assert config.control.control_mode is ControlMode.MONITOR


@pytest.mark.parametrize(
    ("changes", "subject"),
    [
        # T10: no route can have it (a route's id is a file's: lower case, digits, "_").
        ({"connection": "Carrier pigeon"}, "connection"),
        ({"connection": 42}, "connection"),
        ({"control_mode": "telepathy"}, "control_mode"),
        ({"heat_source": "peat"}, "heat_source"),
        ({"type": "triple"}, "type"),
        ({"dhw_priority": "yes"}, "dhw_priority"),
        ({"technology": "steam"}, "technology"),  # the owner's decision of 2026-11-30
        # A mode the connection cannot do (a hand edit): a relay cannot set the water.
        ({"connection": "relay", "control_mode": "full"}, "control_mode"),
    ],
)
def test_an_answer_this_version_cannot_read(changes: dict, subject: str) -> None:
    """Decision 12 (P-70): an answer this version does not know is refused naming the panel;
    at setup it leaves control out, the monitor running — and with no control section there is
    nothing to leave out."""
    boiler = {"boiler": ANSWERED | changes}
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(MINIMAL | boiler)
    assert (err.value.code, err.value.subject) == ("invalid_connection", subject)
    config = EntryConfig.from_options(
        MINIMAL | boiler | {"control": OTGW_CONTROL}, strict_control=False
    )
    assert not config.control.configured
    assert config.control_problem == f"invalid_connection: {subject}"
    config = EntryConfig.from_options(MINIMAL | boiler, strict_control=False)
    assert config.control_problem is None
    assert config.signals  # the monitor runs


@pytest.mark.parametrize("route", ["carrier_pigeon", "boiler_module"])
def test_a_route_no_checked_file_gives_is_read_and_monitors_only(route: str) -> None:
    """T10: a stored route no checked device file gives — a later version's, or one whose file
    failed or went — is read without error, at every strictness, its mode as stored; control is
    blocked with T4's reason, and runs with the stored write path's own safety and writing, so
    a hand-back owed goes out as the boiler was taken."""
    from custom_components.vtherm_smart_boiler.control_config import (
        DEVICE_FILE_NOT_CHECKED,
        PATH_SAFETY,
        PATH_WRITING,
        ControlMode,
        WritePath,
        config_blockers,
        connection_abilities,
        control_safety,
        control_writing,
        use_device_files,
    )

    use_device_files(
        {c: a for c in ("opentherm_gw", "relay") if (a := connection_abilities(c)) is not None}
    )
    boiler = ANSWERED | {"connection": route, "control_mode": "full"}
    options = MINIMAL | {"boiler": boiler, "control": OTGW_CONTROL}
    for strict in (True, False):
        config = EntryConfig.from_options(options, strict_control=strict)
        assert config.control_problem is None
        assert config.panel.connection == route
        assert config.panel.control_mode is ControlMode.FULL
        assert config.control.connection == route
        assert config.control.write_path is WritePath.OPENTHERM_GW
        assert config_blockers(config.control, config.installation) == [DEVICE_FILE_NOT_CHECKED]
        assert control_safety(config.control) == PATH_SAFETY[WritePath.OPENTHERM_GW]
        assert control_writing(config.control) == PATH_WRITING[WritePath.OPENTHERM_GW]
        assert config.signals  # the monitor runs


def test_monitoring_only_keeps_a_stored_control_section_from_running() -> None:
    """Decision 6: with monitoring only chosen, a control section left from before is parsed,
    and its one blocker is the mode."""
    from custom_components.vtherm_smart_boiler.control_config import config_blockers

    boiler = {"connection": "opentherm_gw", "control_mode": "monitor"}
    config = EntryConfig.from_options(MINIMAL | {"boiler": boiler, "control": OTGW_CONTROL})
    assert config.control.configured
    blockers = config_blockers(config.control, config.installation)
    assert blockers == ["control_mode_monitor"]


@pytest.mark.parametrize(
    ("answer", "parsed"),
    [("yes", True), ("no", False), ("dont_know", None), (None, None), ("maybe", None), ([1], None)],
)
def test_the_unmixed_underfloor_answer_is_read_cautiously(
    answer: object, parsed: bool | None
) -> None:
    """I14.1: "yes" and "no" are answers; "I don't know", nothing, or a value this version does
    not know — one edited by hand — is none, so control stays blocked."""
    circuit: dict[str, object] = {"id": "main"}
    if answer is not None:
        circuit["unmixed_underfloor"] = answer
    config = EntryConfig.from_options({"circuits": [circuit]})
    assert config.installation.circuits[0].unmixed_underfloor is parsed


def test_a_circuit_keeps_the_zones_outside_the_boiler_on_purpose() -> None:
    """I14.8 (N28): a circuit lists the VT thermostats the user marked as outside the boiler on
    purpose (a bypass, say) — no rooms: they get the circuit's water and never ask for heat.
    Anything but entity IDs is passed over; the installation gathers them from every circuit."""
    config = EntryConfig.from_options(
        {
            "circuits": [
                {"id": "main", "outside_boiler": ["climate.stairs", "", 3]},
                {"id": "floor", "control": "separate", "outside_boiler": "climate.wrong"},
            ]
        }
    )
    circuits = config.installation.circuits
    assert circuits[0].outside_zones == frozenset({"climate.stairs"})
    assert circuits[1].outside_zones == frozenset()
    assert config.installation.outside_zones == frozenset({"climate.stairs"})
    assert "climate.stairs" not in config.installation.zone_ids


@pytest.mark.parametrize(
    ("boiler", "signals", "parameters", "on"),
    [
        ({}, {}, {}, False),  # a new entry: off
        ({"gas_use": True}, {}, {}, True),
        ({"gas_use": False}, {"gas_meter": "sensor.gas"}, {"gas_at_min_power": 0.4}, False),
        ({}, {"gas_meter": "sensor.gas"}, {}, True),  # an entry from before: its meter keeps it on
        ({}, {}, {"gas_at_min_power": 0.4, "gas_at_max_power": 2.5}, True),  # its rates too
        ({"gas_use": "yes"}, {}, {}, False),  # an answer this version cannot read: as never given
    ],
)
def test_gas_use_is_a_feature_switched_on(
    boiler: dict[str, Any], signals: dict[str, Any], parameters: dict[str, Any], on: bool
) -> None:
    """I14.7 (N6): gas use is estimated only where it is switched on — off for a new entry; an
    entry from before the switch keeps it on where it has a gas meter or gas rates. Off, no gas
    input reaches the monitor: neither the meter nor the rates (kept in the options)."""
    from custom_components.vtherm_smart_boiler.config import gas_use

    options = {"boiler": boiler, "signals": {"flame": "binary_sensor.f"} | signals}
    options["parameters"] = parameters
    assert gas_use(options) is on
    config = EntryConfig.from_options(options)
    assert config.gas_use is on
    meter = signals.get("gas_meter")
    assert config.signals.get(Signal.GAS_METER) == (meter if on else None)
    rate = parameters.get("gas_at_min_power")
    assert config.parameters.value(ParameterKey.GAS_AT_MIN_POWER) == (rate if on else None)


@pytest.mark.parametrize(
    ("circuits", "rooms", "slope"),
    [
        # One circuit, every room VT hands over on it, all listed as underfloor: 0.5.
        (
            [{"id": "main", "underfloor": ["climate.a", "climate.b"]}],
            ["climate.a", "climate.b"],
            0.5,
        ),
        # One of them on no list: a radiator, so 1.2.
        ([{"id": "main", "underfloor": ["climate.a"]}], ["climate.a", "climate.b"], 1.2),
        # No room handed over yet: not known, 1.2.
        ([{"id": "main", "underfloor": ["climate.a"]}], [], 1.2),
        # Several circuits: the one straight from the boiler, its rooms underfloor only.
        (
            [
                {"id": "floor", "control": "unmixed_shared", "zones": ["climate.a"],
                 "underfloor": ["climate.a"]},
                {"id": "rads", "control": "separate", "zones": ["climate.b"]},
            ],
            ["climate.a", "climate.b"],
            0.5,
        ),
    ],
    ids=["underfloor", "mixed", "not_known", "several_circuits"],
)  # fmt: skip
def test_a_save_stores_the_curves_default_slope(
    circuits: list[dict[str, Any]], rooms: list[str], slope: float
) -> None:
    """I14.12 (the owner's decision of 2026-11-30): a control section that sets the water and
    holds no slope gets the default its curve's rooms give — the rooms VT hands over, with their
    emitters as the circuits list them —, stored with the shift 0; one that holds a slope keeps
    it, whatever the rooms; options with no control section stay as they are."""
    from custom_components.vtherm_smart_boiler.config import with_default_curve

    options = MINIMAL | {"circuits": circuits, "control": {"write_path": "opentherm_gw"}}
    stored = with_default_curve(options, rooms)
    assert stored["control"]["curve"] == {"slope": slope, "shift": 0.0}
    held = options | {"control": {"write_path": "opentherm_gw", "curve": {"slope": 0.9}}}
    assert with_default_curve(held, rooms) == held
    assert with_default_curve(MINIMAL, rooms) == MINIMAL
    broken = options | {"signals": "not a section"}  # unreadable: the rooms are not known
    assert with_default_curve(broken, rooms)["control"]["curve"]["slope"] == 1.2


@pytest.mark.parametrize(
    ("boiler", "control", "lowest", "blocked"),
    [
        # An entry from before the question that condenses, or says nothing: 20 °C, as before.
        ({}, {}, 20.0, False),
        ({"condensing": True}, {}, 20.0, False),
        # One that does not condense keeps what it stored, never lowered.
        ({"condensing": False}, {"hard_min": 25}, 25.0, False),
        # Answered: low-temperature 40 °C; standard none — its manual's value.
        ({"technology": "low_temperature", "condensing": False}, {}, 40.0, False),
        ({"technology": "standard", "condensing": False}, {}, 20.0, True),
        (
            {"technology": "standard", "condensing": False},
            {"hard_min": 62, "hard_min_for": "standard"},
            62.0,
            False,
        ),
        # An electric boiler burns nothing: no flue to condense in.
        ({"heat_source": "electric", "condensing": False}, {}, 20.0, False),
    ],
)
def test_the_lowest_water_follows_the_stored_technology(
    boiler: dict, control: dict, lowest: float, blocked: bool
) -> None:
    """The owner's decision of 2026-11-30: the entry's technology answer, or its condensing
    answer from before the question, sets the lowest water temperature's default."""
    from custom_components.vtherm_smart_boiler.config import lowest_water_rule
    from custom_components.vtherm_smart_boiler.control_config import config_blockers

    options = MINIMAL | {"boiler": boiler, "control": OTGW_CONTROL | control}
    config = EntryConfig.from_options(options)
    assert config.control.loop.control.limits.hard_min == lowest
    assert config.control.lowest_water_from_manual is blocked
    blockers = config_blockers(config.control, config.installation)
    assert ("lowest_water_from_manual" in blockers) is blocked
    if not control:  # none stored: the default the forms offer is the parser's
        assert lowest_water_rule(options).default == (None if blocked else lowest)


def test_the_forms_read_the_technology_leniently() -> None:
    """``lowest_water_rule`` for the forms: an answer this version cannot read counts as not
    given — the parser names it; a section of another shape reads as none."""
    from custom_components.vtherm_smart_boiler.config import lowest_water_rule
    from custom_components.vtherm_smart_boiler.core.installation import BoilerTechnology

    assert lowest_water_rule({}).technology is BoilerTechnology.CONDENSING
    assert lowest_water_rule({"boiler": ["x"]}).technology is BoilerTechnology.CONDENSING
    odd = {"boiler": {"technology": "steam", "condensing": False, "heat_source": "peat"}}
    assert lowest_water_rule(odd).technology is None
    assert lowest_water_rule(odd).burns_fuel
    electric = {"boiler": {"heat_source": "electric", "condensing": False}}
    assert lowest_water_rule(electric).default == 20.0


@pytest.mark.parametrize(
    ("boiler", "waits"),
    [
        ({"condensing": False}, True),  # stored as "not condensing" before the question
        ({"condensing": False, "heat_source": "oil"}, True),
        ({"condensing": False, "technology": "standard"}, False),  # answered
        ({"condensing": True}, False),  # condensing entries untouched
        ({}, False),
        ({"condensing": False, "heat_source": "electric"}, False),  # burns nothing: not asked
    ],
)
def test_an_entry_stored_as_not_condensing_waits_for_its_technology(
    boiler: dict, waits: bool
) -> None:
    """The owner's decision of 2026-11-30: control waits for an entry stored as "not condensing"
    before the technology was asked, until a repair answers it; monitoring goes on."""
    from custom_components.vtherm_smart_boiler.control_config import (
        config_blockers,
        technology_missing,
    )

    options = MINIMAL | {"boiler": boiler, "control": OTGW_CONTROL | {"hard_min": 25}}
    config = EntryConfig.from_options(options)
    assert technology_missing(config.control) is waits
    blockers = config_blockers(config.control, config.installation)
    assert ("boiler_technology_not_answered" in blockers) is waits
    assert config.signals  # the monitor runs


# --- I19.6: a read-back is no entity the options name in another role ---------------------------

READ_BACK_CLASH = "read_back_in_another_role"
# Two circuits, the second run by other automation — its request and need read —, a room split
# between them by its devices, a room left outside the boiler on purpose, the weather.
BESIDE = MINIMAL | {
    "weather": "weather.home",
    "boiler": {"class": "flow_setpoint"},
    "circuits": [
        {"id": "main", "zones": ["climate.living"], "devices": {"climate.living": ["switch.rad"]},
         "outside_boiler": ["climate.bypass"], "unmixed_underfloor": "no"},
        {"id": "floor", "control": "separate", "zones": ["climate.living"],
         "devices": {"climate.living": ["switch.loop"]}, "flow_entity": "sensor.floor_flow",
         "request_entity": "binary_sensor.floor_wants", "needed_entity": "sensor.floor_need"},
    ],
}  # fmt: skip


def test_the_entities_beside_control_are_every_other_section_s() -> None:
    """I19.6: what a read-back may not be, outside the signals and the control section — each
    circuit's flow, request and need entities, the rooms with their devices and those left
    outside, the weather; a request kept for a circuit of another type is read as nothing."""
    config = EntryConfig.from_options(BESIDE)
    assert set(config.entities_beside_control) == {
        "sensor.floor_flow",
        "binary_sensor.floor_wants",
        "sensor.floor_need",
        "climate.living",
        "switch.rad",
        "switch.loop",
        "climate.bypass",
        "weather.home",
    }
    kept = [dict(BESIDE["circuits"][0]) | {"request_entity": "binary_sensor.kept"}]
    assert (
        "binary_sensor.kept"
        not in EntryConfig.from_options(BESIDE | {"circuits": kept}).entities_beside_control
    )
    assert EntryConfig.from_options(MINIMAL).entities_beside_control == ()


def test_vts_thresholds_are_beside_control() -> None:
    """I19.6: VT's two threshold entities, as "Link with Versatile Thermostat" stores them in the
    control section, are among the entities beside control — read for the analyses only. A hand
    edit of another shape — empty, not text, a section that is no mapping — names none."""
    control = {"vt_device_threshold_entity": "number.vt_count", "vt_power_threshold_entity": ""}
    config = EntryConfig.from_options(MINIMAL | {"control": control})
    assert config.vt_thresholds == ("number.vt_count",)
    assert config.entities_beside_control == ("number.vt_count",)
    for odd in ({"vt_power_threshold_entity": 5}, {"vt_device_threshold_entity": None}, []):
        options = MINIMAL | {"control": odd}
        assert EntryConfig.from_options(options, strict_control=False).vt_thresholds == ()


@pytest.mark.parametrize(
    ("read_back", "entity"),
    [
        ("confirmed_entity", "sensor.floor_flow"),
        ("confirmed_entity", "sensor.floor_need"),
        ("confirmed_entity", "weather.home"),
        ("confirmed_entity", "sensor.flow"),  # the flow signal
        ("confirmed_entity", "number.vt_count"),  # VT's device-count threshold
        ("ch_confirmed_entity", "binary_sensor.floor_wants"),
        ("ch_confirmed_entity", "switch.loop"),
        ("ch_confirmed_entity", "binary_sensor.flame"),  # the flame signal
    ],
)
def test_stored_options_with_a_read_back_named_elsewhere_block_control(
    read_back: str, entity: str
) -> None:
    """I19.6 (mixed up): stored options — a hand edit, or saved before the forms checked it —
    whose read-back is a circuit's flow, request or need entity, a room's device, the weather,
    one of VT's thresholds or another signal: the blocker, as the settings' save and control see
    them. Negative: a read-back of its own."""
    from custom_components.vtherm_smart_boiler.config_flow import options_blockers

    control = OTGW_CONTROL | {
        "vt_boiler_helper": "input_boolean.vt",
        "vt_device_threshold_entity": "number.vt_count",
    }
    own = BESIDE | {"control": control | {read_back: "sensor.own_read_back"}}
    assert READ_BACK_CLASH not in (options_blockers(own) or [])
    clash = BESIDE | {"control": control | {read_back: entity}}
    assert READ_BACK_CLASH in (options_blockers(clash) or [])


# --- W64: the switch "Count the boiler's own pauses" ------------------------------------------


def test_the_pause_switch_is_off_where_missing_and_read_as_stored() -> None:
    """W64.3: no migration — an entry from before the update, or one with no boiler section, reads
    off; a stored yes or no is read as it is."""
    assert EntryConfig.from_options(MINIMAL).installation.boiler.count_pauses is False
    assert (
        EntryConfig.from_options(MINIMAL | {"boiler": {}}).installation.boiler.count_pauses is False
    )
    for stored in (True, False):
        options = MINIMAL | {"boiler": {"count_pauses": stored}}
        assert EntryConfig.from_options(options).installation.boiler.count_pauses is stored


@pytest.mark.parametrize("stored", [1, 0, "yes", "on", "true", "false", [True], 2.5])
def test_a_pause_switch_that_is_no_yes_or_no_is_refused(stored: Any) -> None:
    """W64.3, wrong input as for the bypass: a stored value that is no yes or no — a hand edit,
    an import — is refused naming its section and key, never read as true or false."""
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(MINIMAL | {"boiler": {"count_pauses": stored}})
    assert (err.value.code, err.value.subject) == ("invalid_boiler", "count_pauses")


def test_the_pause_switch_does_not_disturb_the_other_boiler_facts() -> None:
    """The switch beside the bypass and the type: each read as stored, one wrong refused
    for its own name."""
    boiler = {"bypass": True, "type": "combi", "count_pauses": True}
    read = EntryConfig.from_options(MINIMAL | {"boiler": boiler}).installation.boiler
    assert (read.bypass, read.count_pauses) == (True, True)
    with pytest.raises(ConfigError) as err:
        EntryConfig.from_options(MINIMAL | {"boiler": boiler | {"bypass": 1}})
    assert (err.value.code, err.value.subject) == ("invalid_boiler", "bypass")
