"""Every default of ``docs/en/specification/scope.md`` §7's table "Defaults of the safety options
and why" (P-127), as Q1 left it, pinned where the plugin holds it: ``CONTROL_DEFAULTS`` and
``CURVE_DEFAULTS`` (which the parser and the options forms both read), the alarm bands, the forms'
own defaults — the monitor schema among them — and what the parser applies to a control section that
stores nothing.

Each row names its SCOPE row. A default changed in the code fails here; the test does not read the
table, so a default changed in the table alone does not: the table is then brought in line by hand.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
import voluptuous as vol

from custom_components.vtherm_smart_boiler import config_flow
from custom_components.vtherm_smart_boiler.config import EntryConfig
from custom_components.vtherm_smart_boiler.control_config import (
    ALWAYS_HAND_BACK_ALARMS,
    CONTROL_DEFAULTS,
    CURVE_DEFAULTS,
    OPTIONAL_HAND_BACK_ALARMS,
    RELAY_DEFAULTS,
    ControlOptions,
    HandBack,
    RelayOptions,
    WritePath,
    comfort_correction_offered,
    config_blockers,
    parse_control,
    with_default_slope,
)
from custom_components.vtherm_smart_boiler.coordinator import WEATHER_CAP_S, WEATHER_FLOOR_S
from custom_components.vtherm_smart_boiler.core.alarms import (
    CIRCUIT_ALARM_MIN,
    CIRCUIT_ALARM_RISE_K,
    counter_limit,
    starts_limit,
)
from custom_components.vtherm_smart_boiler.core.controller import (
    CORRECTION_MAX_K,
    fallback_setpoint,
)
from custom_components.vtherm_smart_boiler.core.curve import (
    DAY_MEAN_MIN_S,
    DAY_MEAN_WINDOW_S,
    DEFAULT_HOLD_S,
    DEFAULT_SLOPE,
    DEFAULT_SLOPE_UNDERFLOOR,
    slope_of,
)
from custom_components.vtherm_smart_boiler.core.freshness import (
    DIAGNOSTIC_CAP_S,
    FRESHNESS_CAP_S,
    FRESHNESS_FLOOR_S,
    Rhythm,
    automatic_limit,
)
from custom_components.vtherm_smart_boiler.core.guards import WriteType
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    CircuitControl,
    DhwType,
    Installation,
    Zone,
)
from custom_components.vtherm_smart_boiler.core.relay import (
    REPEAT_DEFAULT_S,
    REPEAT_MAX_S,
    REPEAT_MIN_S,
    RelayConfig,
    RelayPowerOn,
    RelayReports,
    RelayRest,
    RelayTimer,
)
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.transport.writers import OTGW_MIN_SETPOINT

HOUR = 3600.0
INSTALLATION = Installation(
    boiler=Boiler(BoilerClass.FLOW_SETPOINT, DhwType.COMBI),
    circuits=(Circuit("main", CircuitControl.UNMIXED_SHARED),),
    zones=(Zone("climate.a", "main"),),
)
ON_OFF = Installation(
    boiler=Boiler(BoilerClass.ON_OFF, DhwType.COMBI),
    circuits=INSTALLATION.circuits,
    zones=INSTALLATION.zones,
)
# A control section that stores nothing but its path: what the parser applies by itself.
BARE = parse_control({"write_path": WritePath.OPENTHERM_GW.value}, INSTALLATION, None)
BARE_ENTITY = parse_control({"write_path": WritePath.ENTITY.value}, INSTALLATION, None)
BARE_RELAY = parse_control({"write_path": WritePath.RELAY.value}, ON_OFF, None)
MINIMAL_OPTIONS: dict[str, Any] = {
    "signals": {Signal.FLAME.value: "binary_sensor.flame", Signal.FLOW.value: "sensor.flow"},
}


def form_defaults(schema: vol.Schema) -> dict[str, Any]:
    """What a form offers before the user types anything (``vol.UNDEFINED``: no default)."""
    found: dict[str, Any] = {}
    for key in schema.schema:
        if isinstance(key, vol.Required | vol.Optional):
            found[str(key)] = key.default() if callable(key.default) else vol.UNDEFINED
    return found


ADVANCED = {"level": "advanced"}
CURVE_FORM = form_defaults(config_flow.control_curve_schema(ADVANCED))


def _lowest(technology: str) -> object:
    """The curve form's lowest water temperature for a boiler of ``technology`` (the owner's
    decision of 2026-11-30); ``vol.UNDEFINED`` where it offers none."""
    options = {**ADVANCED, "boiler": {"technology": technology, "condensing": False}}
    return form_defaults(config_flow.control_curve_schema(options)).get("hard_min")


# I14.12: the Boiler page's own form, for full control at the advanced level.
PAGE_FORM = form_defaults(
    config_flow.page_schema(
        ADVANCED
        | {
            "boiler": {"connection": "opentherm_gw", "control_mode": "full"},
            "control": {"write_path": "opentherm_gw"},
        }
    )
)
# The pressure and flue-gas limits, asked with their sensors (I6, I7) in "Faults and safety"
# (I15.4).
MONITOR_FORM = form_defaults(
    config_flow.panel_schema(
        {**ADVANCED, "signals": {"flue_gas": "sensor.flue"}}, config_flow.FAULTS
    )
)
BOILER_FORM = form_defaults(
    config_flow.panel_schema({"signals": {"pressure": "sensor.water"}}, config_flow.FAULTS)
)
# The owner's decision of 2026-11-30: the boiler's two facts the alarms follow, at the advanced
# level, with the flame and an ignition counter mapped.
FACTS_FORM = form_defaults(
    config_flow.panel_schema(
        {"level": "advanced", "signals": {"flame": "b.flame", "failed_ignitions": "s.failed"}},
        config_flow.FAULTS,
    )
)
ENTITY_FORM = form_defaults(config_flow.control_entity_schema({}))
# The hand-back value's own fields, shown once its method is picked (I8, decision H1).
VALUE_FORM = form_defaults(config_flow.control_entity_schema({}, {"hand_back": "value"}))
# The tick is offered on the entity path with the virtual topology (answers F, M).
OWN_CONTROL_FORM = form_defaults(
    config_flow.control_entity_schema({"control": {"write_path": "entity", "topology": "virtual"}})
)
RELAY_FORM = form_defaults(config_flow.control_relay_schema({}))
CIRCUIT_FORM = form_defaults(config_flow.circuit_schema({}, {"zones": ["c.a"]}))
BEHAVIOUR_FORM = form_defaults(config_flow.control_behaviour_schema(ADVANCED))
# I15.4: the boiler's own fault signals are "Faults and safety"'s.
SIGNALS_FORM = form_defaults(config_flow.panel_schema({}, config_flow.FAULTS))
# An entity field offers its entity as a suggested value, not a default.
SIGNALS_SUGGESTED = {
    str(key): (key.description or {}).get("suggested_value")
    for key in config_flow.panel_schema({}, config_flow.FAULTS).schema
}
CONFIG = EntryConfig.from_options(MINIMAL_OPTIONS)

# (the SCOPE §7 row, what the plugin holds, the table's value)
ROWS: list[tuple[str, Callable[[], Any], Any]] = [
    # Control | off; may be switched on from the first day; the diagnosis after 7 days of data. The
    # control switch's own start, off, is Home Assistant's to show: tests/integration/
    # test_control.py pins it (test_control_is_off_by_default,
    # test_control_is_not_held_back_on_the_first_day).
    ("control: not configured, nothing to switch on", lambda: ControlOptions().configured, False),
    ("diagnosis: 7 days of data (parser)", lambda: CONFIG.monitor.monitoring_days, 7.0),
    # Heating curve | slope 1.2, 0.5 where every room the curve serves is underfloor; shift 0
    # (I14.12, the owner's decision of 2026-11-30): stored once, at the first save
    ("heating curve: the default slope", lambda: DEFAULT_SLOPE, 1.2),
    ("heating curve: underfloor's default slope", lambda: DEFAULT_SLOPE_UNDERFLOOR, 0.5),
    ("heating curve: the default slope stored", lambda: _stored_slope(), 1.2),
    ("heating curve: none stored runs on the default (parser)", lambda: _bare_slope(), 1.2),
    ("heating curve: none stored blocks nothing", lambda: [b for b in _bare() if "curve" in b], []),
    ("heating curve: the form's shift", lambda: CURVE_DEFAULTS["shift"], 0.0),
    ("heating curve: the shift's form (page)", lambda: PAGE_FORM["shift"], 0.0),
    # Emitter type | radiator, unless the circuit lists the zone as underfloor or convectors
    ("emitter type: none listed (form)", lambda: CIRCUIT_FORM["underfloor"], []),
    # Lowest / highest water temperature | by the boiler's technology: condensing 20 °C,
    # low-temperature 40 °C, standard none (the owner's decision of 2026-11-30) / 70 °C
    ("lowest water temperature", lambda: CONTROL_DEFAULTS["hard_min"], 20.0),
    ("lowest water temperature (form)", lambda: CURVE_FORM["hard_min"], 20.0),
    ("lowest water temperature (parser)", lambda: BARE.loop.control.limits.hard_min, 20.0),
    ("lowest water temperature: low-temperature (form)", lambda: _lowest("low_temperature"), 40.0),
    ("lowest water temperature: standard, none (form)", lambda: _lowest("standard"), vol.UNDEFINED),
    ("highest water temperature", lambda: CONTROL_DEFAULTS["hard_max"], 70.0),
    # I8 (decision F2): the circuit's, this where its form gives none.
    ("highest water temperature (form)", lambda: config_flow.highest_water_of({}), 70.0),
    ("highest water temperature (parser)", lambda: BARE.loop.control.circuit_max, 70.0),
    # Ramp | 1 K per minute
    ("ramp", lambda: CONTROL_DEFAULTS["ramp_k_per_min"], 1.0),
    ("ramp (the page's form)", lambda: PAGE_FORM["ramp_k_per_min"], 1.0),
    ("ramp (parser)", lambda: BARE.loop.control.ramp_k_per_min, 1.0),
    # Decision interval | 5 min
    ("decision interval", lambda: CONTROL_DEFAULTS["decision_interval_min"], 5.0),
    ("decision interval (the page's form)", lambda: PAGE_FORM["decision_interval_min"], 5.0),
    ("decision interval (parser)", lambda: BARE.loop.control.decision_interval_s, 300.0),
    # VT's central boiler's helper (I12) | none — control waits until the user picks it
    ("VT's helper (parser)", lambda: BARE.vt_boiler_helper, None),
    ("VT's helper (form)", lambda: BEHAVIOUR_FORM["vt_boiler_helper"], vol.UNDEFINED),
    # Write type of a picked target | unknown — control stays off until declared
    ("write type (form)", lambda: ENTITY_FORM["write_type"], WriteType.UNKNOWN.value),
    ("write type (parser)", lambda: BARE_ENTITY.write_type, WriteType.UNKNOWN),
    (
        "write type: unknown blocks control",
        lambda: "write_type_not_supported" in _bare(WritePath.ENTITY),
        True,
    ),
    # "Off" setpoint | 10 °C — only where "off" sends one with the heating switch (OTGW CS,
    # never below 8 °C)
    ('"off" setpoint', lambda: CONTROL_DEFAULTS["off_setpoint"], 10.0),
    ('"off" setpoint (parser)', lambda: BARE.loop.off_setpoint, 10.0),
    ('"off" setpoint: never below 8 °C on the gateway', lambda: OTGW_MIN_SETPOINT, 8.0),
    # Hand-back value (entity) | none — entered with its effect
    ("hand-back value (form)", lambda: VALUE_FORM["hand_back_value"], vol.UNDEFINED),
    (
        "hand-back value's effect (form)",
        lambda: VALUE_FORM["hand_back_value_effect"],
        vol.UNDEFINED,
    ),
    ("hand-back method (form)", lambda: ENTITY_FORM["hand_back"], vol.UNDEFINED),
    (
        "hand-back (parser)",
        lambda: (BARE_ENTITY.hand_back, BARE_ENTITY.hand_back_value),
        (None, None),
    ),
    ("hand-back: none blocks control", lambda: "no_hand_back" in _bare(WritePath.ENTITY), True),
    # Fallback setpoint | without any reading the last value for 1 h, then the last day's mean,
    # with under 6 h of it recorded the curve at its design point (decision 9, the owner's answer
    # of I14.11; no field)
    ("fallback: the last outdoor temperature's hold", lambda: DEFAULT_HOLD_S, HOUR),
    ("fallback: the hold (parser)", lambda: BARE.loop.control.outdoor_hold_s, HOUR),
    ("fallback: the last day's mean", lambda: DAY_MEAN_WINDOW_S, 24 * HOUR),
    ("fallback: the mean needs 6 h recorded", lambda: DAY_MEAN_MIN_S, 6 * HOUR),
    ("fallback: no field (form)", lambda: "fallback_setpoint" in CURVE_FORM, False),
    (
        "fallback: then the design flow",
        lambda: fallback_setpoint(BARE.loop.control),
        BARE.loop.control.curve.flow(BARE.loop.control.curve.design_outdoor),
    ),
    # Comfort correction | off (K4, the user's decision of 2026-11-17); not offered in this
    # version (I22, the owner's decision of 2026-12-08): no field; switched on, up to its limit,
    # 3 K by default (at most 10 K), rising at most 3 K a day
    ("comfort correction", lambda: CONTROL_DEFAULTS["comfort_correction"], False),
    ("comfort correction: not offered", comfort_correction_offered, False),
    ("comfort correction: no field (form)", lambda: "comfort_correction" in CURVE_FORM, False),
    ("comfort correction (parser)", lambda: BARE.loop.control.comfort_correction, False),
    (
        "comfort correction: not with the relay",
        lambda: BARE_RELAY.loop.control.comfort_correction,
        False,
    ),
    ("comfort correction: its limit", lambda: CONTROL_DEFAULTS["comfort_correction_max_k"], 3.0),
    (
        "comfort correction: its limit, no field (form)",
        lambda: "comfort_correction_max_k" in CURVE_FORM,
        False,
    ),
    ("comfort correction: its limit (parser)", lambda: BARE.loop.control.correction_max_k, 3.0),
    ("comfort correction: its limit (core)", lambda: CORRECTION_MAX_K, 3.0),
    # Modulation cap (I13.7) | off; ticked, 70 % (30–100 %) (provisional, K4)
    # Alarm reaction | information; the hand-backs of decision 7 always
    ("alarm reaction: information (parser)", lambda: dict(BARE.alarm_reactions), {}),
    (
        "alarm reaction: decision 7's hand-backs, always",
        lambda: ALWAYS_HAND_BACK_ALARMS,
        frozenset(
            {
                "control_error",
                "boiler_link_lost",
                "outside_change",
                "monitor_failed",
                "heating_off_ignored",
                "heating_on_ignored",  # decision 4 of 0.2.3: "heating on" ignored from the start
                "relay_off_not_taken",  # decision 6 of 0.2.3: a relay's "off" no longer taken
            }
        ),
    ),
    (
        "alarm reaction: the one optional",
        lambda: OPTIONAL_HAND_BACK_ALARMS,
        frozenset({"write_ignored"}),
    ),
    # Circuit-maximum alarm | the circuit's maximum + 5 K, for 10 min (information)
    ("circuit-maximum alarm: + 5 K", lambda: CIRCUIT_ALARM_RISE_K, 5.0),
    ("circuit-maximum alarm: 10 min", lambda: CIRCUIT_ALARM_MIN, 10.0),
    # "Add water" threshold | none
    ('"add water" threshold (form)', lambda: BOILER_FORM["add_water_below"], vol.UNDEFINED),
    ('"add water" threshold (parser)', lambda: CONFIG.monitor.alarms.add_water_below, None),
    # Flue gas warning / alarm | 90 / 100 °C on a condensing boiler (the owner's decision of
    # 2026-11-30)
    ("flue gas warning (form)", lambda: MONITOR_FORM["flue_gas_warning"], 90.0),
    ("flue gas alarm (form)", lambda: MONITOR_FORM["flue_gas_alarm"], 100.0),
    (
        "flue gas limits (parser)",
        lambda: (CONFIG.monitor.alarms.flue_gas.warning, CONFIG.monitor.alarms.flue_gas.alarm),
        (90.0, 100.0),
    ),
    # The boiler's anti-cycling time | none — the starts alarm above 12 in an hour
    ("anti-cycling time (form)", lambda: FACTS_FORM["anti_cycling_min"], vol.UNDEFINED),
    (
        "anti-cycling time (parser): the starts alarm above 12",
        lambda: (CONFIG.monitor.alarms.anti_cycling_min, starts_limit(None)),
        (None, 12.0),
    ),
    # The boiler's ignition tries | none — the counters' alarm at a rise of 3 in a day
    ("ignition tries (form)", lambda: FACTS_FORM["ignition_tries"], vol.UNDEFINED),
    (
        "ignition tries (parser): the counters' alarm above 2",
        lambda: (CONFIG.monitor.alarms.ignition_tries, counter_limit(None)),
        (None, 2),
    ),
    # Boiler-fault signals | none
    # PB-95: read from the signals form, which offers every signal — not from options that map
    # other signals only.
    (
        "boiler-fault signals (form)",
        lambda: {
            (SIGNALS_FORM[signal.value], SIGNALS_SUGGESTED[signal.value])
            for signal in (Signal.LOW_PRESSURE_FAULT, Signal.FAULT_INDICATION)
        },
        {(vol.UNDEFINED, None)},
    ),
    # Thermostat terminals (gateway) | none — required; "I don't know" blocks control
    ("thermostat terminals (parser)", lambda: BARE.thermostat_kind, None),
    (
        "thermostat terminals: none blocks control",
        lambda: "thermostat_kind_unknown" in _gateway_blockers(),
        True,
    ),
    (
        'thermostat terminals: "I don\'t know" blocks control',
        lambda: "thermostat_kind_dont_know" in _gateway_blockers(thermostat_kind="unknown"),
        True,
    ),
    # "The boiler has its own room controller" | not ticked
    ("own room controller", lambda: CONTROL_DEFAULTS["own_room_controller"], False),
    ("own room controller (form)", lambda: OWN_CONTROL_FORM["own_room_controller"], False),
    ("own room controller (parser)", lambda: BARE_ENTITY.own_room_controller, False),
    # Relay rest state | off
    ("relay rest state", lambda: RELAY_DEFAULTS["relay_rest_state"], RelayRest.OFF.value),
    ("relay rest state (form)", lambda: RELAY_FORM["relay_rest_state"], RelayRest.OFF.value),
    ("relay rest state (parser)", lambda: BARE_RELAY.relay.rest, RelayRest.OFF),
    # Relay settings | "I don't know" — its state report treated as "no"
    ("relay reports its state (form)", lambda: RELAY_FORM["relay_reports_state"], "unknown"),
    ("relay state after a power cut (form)", lambda: RELAY_FORM["relay_power_on_state"], "unknown"),
    ("relay switch-off timer (form)", lambda: RELAY_FORM["relay_off_timer"], "unknown"),
    (
        "relay settings (parser)",
        lambda: (BARE_RELAY.relay.reports, BARE_RELAY.relay.power_on, BARE_RELAY.relay.timer),
        (RelayReports.UNKNOWN, RelayPowerOn.UNKNOWN, RelayTimer.UNKNOWN),
    ),
    ('relay: "I don\'t know" reports as "no"', lambda: RelayConfig().reports_state, False),
    (
        'relay: "I don\'t know" is "maybe on" after a power cut',
        lambda: RelayConfig().power_cut_state,
        None,
    ),
    ('relay: "I don\'t know" may have a timer', lambda: RelayConfig().renew_s, REPEAT_DEFAULT_S),
    # Relay repeat interval | 300 s (10–300 s)
    ("relay repeat interval", lambda: REPEAT_DEFAULT_S, 300.0),
    ("relay repeat interval's range", lambda: (REPEAT_MIN_S, REPEAT_MAX_S), (10.0, 300.0)),
    ("relay repeat interval (parser)", lambda: BARE_RELAY.relay.repeat_s, 300.0),
    ("relay repeat interval (options)", lambda: RelayOptions().repeat_s, 300.0),
    # Relay "separate contact" tick | not ticked — control does not start without it
    ('relay "separate contact"', lambda: RELAY_DEFAULTS["relay_is_separate_contact"], False),
    ('relay "separate contact" (form)', lambda: RELAY_FORM["relay_is_separate_contact"], False),
    ('relay "separate contact" (parser)', lambda: BARE_RELAY.relay.separate_contact, False),
    (
        'relay "separate contact": unticked blocks control',
        lambda: "relay_contact_not_confirmed" in _bare(WritePath.RELAY),
        True,
    ),
    # Freshness age limit | none — availability only — until a source earns its automatic
    # one; the user sets none (I15.4, the owner's decision 4 of 2026-11-30).
    (
        "freshness age limit",
        lambda: automatic_limit(Rhythm(), FRESHNESS_FLOOR_S, FRESHNESS_CAP_S),
        None,
    ),
    (
        "freshness age limit: the weather",
        lambda: automatic_limit(Rhythm(), WEATHER_FLOOR_S, WEATHER_CAP_S),
        None,
    ),
    (
        "freshness age limit: a diagnostic signal",
        lambda: automatic_limit(Rhythm(), FRESHNESS_FLOOR_S, DIAGNOSTIC_CAP_S),
        None,
    ),
    # W61 — the guard of open valves: off; switched on with nothing else stored it starts at a
    # sum of 50, stops below 25, counts 3 minutes for a relay actuator and waits 2 minutes before
    # the stop (10 where a room has a relay: the form gives that start value, see
    # tests/integration/test_valve_guard_settings.py)
    ("valve guard: off (parser)", lambda: _guard_reads_off(), True),
    ("valve guard: off, nothing judged (parser)", lambda: _guard_parsed(False)[1], None),
    ("valve guard: on starts at a sum of 50", lambda: _guard_on().start, 50),
    ("valve guard: on stops below a sum of 25", lambda: _guard_on().stop, 25),
    ("valve guard: a relay actuator opens in 3 min", lambda: _guard_on().opening_min, 3),
    ("valve guard: the wait before the stop 2 min", lambda: _guard_on().wait_min, 2),
    # W66 — rooms too small to heat alone: none marked
    ("valve guard: no room marked too small", lambda: _guard_on().small_rooms, ()),
    # W67 — near freezing every room lifts the limits (the second option on at first, principle
    # 11): no room is on the list of those that keep them
    ("valve guard: no room keeps the limits near freezing", lambda: _guard_on().frost_kept, ()),
    ("valve guard: the stored defaults' switch", lambda: _guard_defaults("valve_guard"), False),
    ("valve guard: the stored defaults' start", lambda: _guard_defaults("valve_guard_start"), 50),
    ("valve guard: the stored defaults' stop", lambda: _guard_defaults("valve_guard_stop"), 25),
    (
        "valve guard: the stored defaults' opening time",
        lambda: _guard_defaults("valve_guard_opening_min"),
        3,
    ),
    (
        "valve guard: the stored defaults' wait",
        lambda: _guard_defaults("valve_guard_wait_min"),
        2,
    ),
    ("valve guard: the bare section holds no problem", lambda: _guard_problem(), None),
    # W9 — the last valves held open until the pump stops: off where nothing is stored
    ("held valves: off (parser)", lambda: BARE.loop.control.hold_last_valves, False),
    (
        "held valves: off on the relay path (parser)",
        lambda: BARE_RELAY.loop.control.hold_last_valves,
        False,
    ),
]


def _guard_parsed(on: bool) -> tuple[Any, Any]:
    """The guard as control reads it from a section that stores its switch and nothing else of it,
    and the problem the options name (``None``: none)."""
    section = {"write_path": WritePath.OPENTHERM_GW.value, "valve_guard": on}
    parsed = parse_control(section, INSTALLATION, None)
    return parsed.loop.control.valve_guard, parsed.valve_guard_problem


def _guard_reads_off() -> bool:
    """Off, whether control holds no guard or one marked off (the parser's own choice)."""
    guard = _guard_parsed(False)[0]
    return guard is None or guard.on is False


def _guard_on() -> Any:
    guard = _guard_parsed(True)[0]
    assert guard is not None
    return guard


def _guard_defaults(key: str) -> Any:
    from custom_components.vtherm_smart_boiler import control_config

    return control_config.GUARD_DEFAULTS[key]


def _guard_problem() -> Any:
    return BARE.valve_guard_problem


def _stored_slope() -> float:
    """The slope a save stores in a control section that sets the water and holds none."""
    return float(with_default_slope({"write_path": "opentherm_gw"}, frozenset())["curve"]["slope"])


def _bare_slope() -> float:
    return round(slope_of(BARE.loop.control.curve), 2)


def _bare(path: WritePath = WritePath.OPENTHERM_GW) -> list[str]:
    """The blockers of a control section that stores nothing but its path."""
    control = {
        WritePath.OPENTHERM_GW: BARE,
        WritePath.ENTITY: BARE_ENTITY,
        WritePath.RELAY: BARE_RELAY,
    }
    installation = ON_OFF if path is WritePath.RELAY else INSTALLATION
    return config_blockers(control[path], installation, signals=(Signal.FLAME, Signal.FLOW))


def _gateway_blockers(**stored: Any) -> list[str]:
    """The blockers of a gateway section with its topology and nothing more (decision 1)."""
    section = {"write_path": WritePath.OPENTHERM_GW.value, "topology": "gateway_with_thermostat"}
    control = parse_control(section | stored, INSTALLATION, None)
    return config_blockers(control, INSTALLATION, signals=(Signal.FLAME, Signal.FLOW))


@pytest.mark.parametrize(("row", "read", "expected"), ROWS, ids=[row for row, _, _ in ROWS])
def test_every_default_of_the_scope_table(row: str, read: Callable[[], Any], expected: Any) -> None:
    assert read() == expected, row


def test_the_bare_sections_parse_to_their_paths() -> None:
    """The table reads what a section storing nothing but its path gives: the parser takes
    those paths, and hands back nothing else by itself."""
    assert (BARE.write_path, BARE_ENTITY.write_path, BARE_RELAY.write_path) == (
        WritePath.OPENTHERM_GW,
        WritePath.ENTITY,
        WritePath.RELAY,
    )
    assert BARE_ENTITY.hand_back is not HandBack.TIMEOUT
