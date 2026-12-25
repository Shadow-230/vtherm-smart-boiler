"""J4: a freshly cleaned test instance set up as docs/en/testing/test-environment.md §4 says,
through Home Assistant's API (I12.28) — the pack's own, after the bench's script of 2026-11-27
(the test session's, read with the user's consent).

VT's central configuration: its central boiler on, its two commands on the helper
``input_boolean.j4_vt_central_boiler``, its safety delay 1440 min; then, after the restart below,
its device threshold at 1 (VT's thresholds are 0 by default, and 0 turns a threshold off). SmartPI
on the gateway role, whose bedroom uses it. The three VT zones, each counted by VT's central
boiler; the bath reads its window sensor (W2). The simulated gateway. Smart Boiler's entry for the
role — the gateway roles with the base the flow asks first (``base.py`` walks the rest), the relay
and entity paths in full; VT's two thresholds as the plugin suggests them (I14.12); on the
stand-alone role, a single-function boiler with the simulator's hot-water tank and the boiler's
ignition counts mapped (``TANK_SIGNALS``, J4's ``tank.py``); on the stand-alone and entity roles,
whose simulator heats the living room's floor behind a mixing valve (``shared_loop``, ``mixing:``),
a second circuit behind that valve, run by the plugin (I28, ``MIXING_ROLES``; J4's ``mixing.py``):
drive A, the valve's controller taking a target, on the stand-alone role; drive B, the valve taking
a position, on the entity role. Each part is skipped where its entry exists. Once Home Assistant is back, the base's curve is set as the
Boiler page sets it, for every role but the relay's: the entry holds the default (I14.12, 1.2 for
the radiators), and no settings form asks the curve.

Home Assistant then restarts once — VT's central configuration made while it runs blocks control
until it has (``vt_central_boiler_active``) — and the script waits for it to go down, then to come
back.

L48: Home Assistant's MQTT entry on the bench's broker — compose.yaml's ``mqtt`` service, started
with its profile — is made apart, with ``mqtt`` in place of the role, on the entity instance where
N11 runs (``ems_esp_mqtt.py``; devenv/README.md); no restart follows.

Usage: HA_INSTANCE=N scripts/env.sh python devenv/j4/setup_instance.py ROLE
ROLE: gateway | starts | relay | entity | standalone, or mqtt
"""

from __future__ import annotations

import asyncio
import sys
import time
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from options import BASE_GATEWAY, CORRECTION_OFFERED, VT_HELPER
from walk import (
    MAX_SHOWINGS,
    PAGE_COMMAND,
    WsCmd,
    options_shown,
    page_view,
    save_options,
    save_page,
    shown,
)

Rest = Callable[[str, str, dict[str, Any] | None], Awaitable[tuple[int, Any]]]
State = Callable[[str], Awaitable[dict[str, Any] | None]]
# ("menu", option), ("form", step_id, answers), or ("form?", step_id, answers) for a form shown
# again only where an answer revealed more of it; a form's other fields keep what it shows. I15.4:
# ("panels", answers) — the boiler's panels on the menu, each with the answers it asks. I28:
# ("fields", step_id, answers) — one form answered at each showing with the answers it asks, until
# the flow leaves it: an answer reveals the next fields (the mixing circuit's).
Step = tuple[Any, ...]
# I15.4: the boiler's panels, in the menu's order (the plugin's ``config_flow.PANELS``).
PANELS = ("heating", "hot_water", "faults", "gas_power", "wired_thermostat")

FLOW = "/api/config/config_entries/flow"
ENTRIES = "/api/config/config_entries/entry"
VT = "versatile_thermostat"
SMARTPI = "vtherm_smartpi"
SB = "vtherm_smart_boiler"
GW = "opentherm_gw"
ROLES = ("gateway", "starts", "relay", "entity", "standalone")
# L48: the bench's broker, by its service's name in the instance's own compose network, anonymous,
# plain TCP — the broker form's collapsed section answered as a user who leaves TLS off.
MQTT = "mqtt"
MQTT_BROKER = {
    "broker": "mqtt",
    "port": 1883,
    "other_settings": {"set_client_cert": False, "set_ca_cert": "off", "transport": "tcp"},
}
VT_CENTRAL = "Central configuration"
ZONES = ("zone_living", "zone_bedroom", "zone_bath")
BATH_WINDOW = "binary_sensor.boiler_sim_zone_bath_window"  # W2 (devenv/j4/rooms.py)
SAFETY_DELAY_MIN = 1440  # the simulator's steady rooms hold one value longer than VT's 60 min
THRESHOLD_ID = "boiler_activation_threshold"  # VT 10.6.5 ``number.py``: its device threshold
WALL_SETPOINT = "sensor.otgw_sim_thermostat_room_setpoint"

SIGNALS = {
    "flame": "binary_sensor.boiler_sim_flame",
    "flow": "sensor.boiler_sim_flow",
    "return": "sensor.boiler_sim_return",
    "modulation": "sensor.boiler_sim_modulation",
    "dhw_active": "binary_sensor.boiler_sim_dhw_active",
    "pressure": "sensor.boiler_sim_pressure",
    "outdoor": "sensor.boiler_sim_outdoor",
    "ch_active": "binary_sensor.boiler_sim_ch_active",
    "pump_running": "binary_sensor.boiler_sim_pump_running",
    # F1 and F2 need the boiler's own faults.
    "low_pressure_fault": "binary_sensor.boiler_sim_low_pressure_fault",
    "boiler_lockout": "binary_sensor.boiler_sim_boiler_lockout",
    "fault_indication": "binary_sensor.boiler_sim_fault_indication",
    "weather": "weather.boiler_sim_weather",
}
GATEWAY_READ_BACKS = {
    "ch_setpoint": "sensor.otgw_sim_boiler_control_setpoint",
    "ch_enabled": "binary_sensor.otgw_sim_boiler_master_ch_enabled",
}
# The role that holds the simulator's hot-water tank (devenv/config/standalone.yaml) and maps the
# boiler's ignition counts — J4's hot-water request and counters scenarios (devenv/j4/tank.py): its
# boiler a single-function one with a tank; the tank's temperature (ID 26), the setpoint the
# boiler confirms (ID 56), hot water enabled and the counts (IDs 113, 114) as the gateway shows
# them, the user's writable setpoint and the boiler's switch-on difference from the simulator.
TANK_ROLE = "standalone"
TANK_BOILER = "single_tank"
TANK_SIGNALS = {
    "dhw_temperature": "sensor.otgw_sim_boiler_dhw_temp",
    "dhw_setpoint": "sensor.otgw_sim_boiler_dhw_setpoint",
    "dhw_setpoint_control": "number.boiler_sim_dhw_setpoint",
    "dhw_enabled": "binary_sensor.otgw_sim_boiler_master_dhw_enabled",
    "dhw_hysteresis": "sensor.boiler_sim_dhw_hysteresis",
    "failed_ignitions": "sensor.otgw_sim_boiler_unsuccessful_burner_starts",
    "flame_losses": "sensor.otgw_sim_boiler_flame_signal_too_low",
}
# Instance 1's base as the flow first asks it (options.py BASE_GATEWAY); base.py walks the rest.
# I14.12: the curve's slope and shift, the ramp and the decision interval are the Boiler page's —
# the entry made with the default curve, the base's set there once the entry runs
# (``enter_curve``), the pace left at its defaults.
# I22: the comfort correction is asked only where it is offered (options.CORRECTION_OFFERED).
CURVE = {"hard_min": 20.0, **({"comfort_correction": False} if CORRECTION_OFFERED else {})}
BEHAVIOUR = {"vt_boiler_helper": VT_HELPER}
PAGE_CURVE = {key: BASE_GATEWAY[key] for key in ("slope", "shift")}


class FlowError(RuntimeError):
    """A flow went elsewhere than its steps say, or refused an answer."""


def _where(d: dict[str, Any]) -> str:
    fields = [f"{f['name']}{'*' if f.get('required') else ''}" for f in d.get("data_schema") or []]
    return (
        f"{d.get('type')} {d.get('step_id')} errors={d.get('errors')} "
        f"menu={d.get('menu_options')} fields={fields} reason={d.get('reason')}"
    )


async def run_flow(
    rest: Rest, handler: str, steps: Sequence[Step], start: dict[str, Any] | None = None
) -> dict[str, Any]:
    """A config flow walked through ``steps``; it must create its entry. A flow left half-way is
    closed."""
    _status, d = await rest(
        "POST", FLOW, {"handler": handler, "show_advanced_options": True, **(start or {})}
    )
    try:
        for step in steps:
            kind, name = step[0], step[1]
            if kind == "panels":
                d = await answer_panels(rest, handler, d, dict(name))
                continue
            if kind == "fields":
                d = await answer_fields(rest, handler, d, name, dict(step[2]))
                continue
            if kind == "form?":
                if d.get("type") != "form" or d.get("step_id") != name:
                    continue
                kind = "form"
            if kind == "menu":
                if name not in (d.get("menu_options") or []):
                    raise FlowError(f"{handler}: no {name} in the menu: {_where(d)}")
                _status, d = await rest("POST", f"{FLOW}/{d['flow_id']}", {"next_step_id": name})
                continue
            if d.get("type") != "form" or d.get("step_id") != name:
                raise FlowError(f"{handler}: expected form {name}, found {_where(d)}")
            answers = dict(step[2]) if len(step) > 2 else {}
            unknown = sorted(set(answers) - {f["name"] for f in d.get("data_schema") or []})
            if unknown:
                raise FlowError(f"{handler}: form {name} has no {unknown}: {_where(d)}")
            flow_id = d["flow_id"]
            _status, d = await rest("POST", f"{FLOW}/{flow_id}", shown(d) | answers)
            if d.get("errors"):
                d.setdefault("flow_id", flow_id)
                raise FlowError(f"{handler}: form {name} refused: {_where(d)}")
        if d.get("type") != "create_entry":
            raise FlowError(f"{handler}: ended at {_where(d)}, not at the entry's creation")
        return d
    except FlowError:
        if d.get("type") in ("form", "menu") and d.get("flow_id"):
            await rest("DELETE", f"{FLOW}/{d['flow_id']}", None)
        raise


async def answer_panels(
    rest: Rest, handler: str, d: dict[str, Any], answers: dict[str, Any]
) -> dict[str, Any]:
    """I15.4: the boiler's panels the menu offers, in its order, each answered with what it shows
    and the ``answers`` it asks — shown again where an answer revealed more of it. Every answer
    must be asked by one of them."""
    asked: set[str] = set()
    for panel in PANELS:
        if d.get("type") != "menu" or panel not in (d.get("menu_options") or []):
            continue
        _status, d = await rest("POST", f"{FLOW}/{d['flow_id']}", {"next_step_id": panel})
        for _showing in range(MAX_SHOWINGS):
            if d.get("type") != "form" or d.get("step_id") != panel:
                break
            here = {k: v for k, v in answers.items() if k in {f["name"] for f in d["data_schema"]}}
            asked |= here.keys()
            flow_id = d["flow_id"]
            _status, d = await rest("POST", f"{FLOW}/{flow_id}", shown(d) | here)
            if d.get("errors"):
                d.setdefault("flow_id", flow_id)
                raise FlowError(f"{handler}: panel {panel} refused: {_where(d)}")
        if d.get("type") != "menu":
            raise FlowError(f"{handler}: panel {panel} did not return to the menu: {_where(d)}")
    missing = sorted(set(answers) - asked)
    if missing:
        raise FlowError(f"{handler}: no panel asked {missing}: {_where(d)}")
    return d


async def answer_fields(
    rest: Rest, handler: str, d: dict[str, Any], step_id: str, answers: dict[str, Any]
) -> dict[str, Any]:
    """I28: the form ``step_id`` answered at each showing with what it shows and the ``answers``
    it asks — an answer reveals more of it, asked at its next showing —, until the flow leaves
    it. The form must be there to begin with, and every answer must be asked."""
    if d.get("type") != "form" or d.get("step_id") != step_id:
        raise FlowError(f"{handler}: expected form {step_id}, found {_where(d)}")
    asked: set[str] = set()
    for _showing in range(MAX_SHOWINGS):
        if d.get("type") != "form" or d.get("step_id") != step_id:
            break
        here = {k: v for k, v in answers.items() if k in {f["name"] for f in d["data_schema"]}}
        asked |= here.keys()
        flow_id = d["flow_id"]
        _status, d = await rest("POST", f"{FLOW}/{flow_id}", shown(d) | here)
        if d.get("errors"):
            d.setdefault("flow_id", flow_id)
            raise FlowError(f"{handler}: form {step_id} refused: {_where(d)}")
    else:
        raise FlowError(f"{handler}: form {step_id} shown again and again: {_where(d)}")
    missing = sorted(set(answers) - asked)
    if missing:
        raise FlowError(f"{handler}: form {step_id} never asked {missing}: {_where(d)}")
    return d


def vt_central() -> list[Step]:
    return [
        ("form", "user", {"thermostat_type": "thermostat_central_config"}),
        ("menu", "main"),
        ("form", "main", {"external_temperature_sensor_entity_id": "sensor.boiler_sim_outdoor"}),
        ("menu", "features"),
        ("form", "features", {"use_central_boiler_feature": True}),
        ("menu", "central_boiler"),
        (
            "form",
            "central_boiler",
            {
                "central_boiler_activation_service": f"{VT_HELPER}/input_boolean.turn_on",
                "central_boiler_deactivation_service": f"{VT_HELPER}/input_boolean.turn_off",
            },
        ),
        ("menu", "tpi"),
        ("form", "tpi", {}),
        ("menu", "advanced"),
        ("form", "advanced", {"safety_delay_min": SAFETY_DELAY_MIN}),
        ("menu", "finalize"),
    ]


def vt_zone(zone: str, function: str, window: str | None = None) -> list[Step]:
    """A zone counted by VT's central boiler; with ``window``, read by VT's window detection."""
    features: dict[str, Any] = {"use_window_feature": True} if window else {}
    steps: list[Step] = [
        ("form", "user", {"thermostat_type": "thermostat_over_switch"}),
        ("menu", "main"),
        (
            "form",
            "main",
            {
                "name": zone,
                "temperature_sensor_entity_id": f"sensor.boiler_sim_{zone}_temperature",
                "used_by_controls_central_boiler": True,
            },
        ),
        ("menu", "features"),
        ("form", "features", features),
        ("menu", "type"),
        (
            "form",
            "type",
            {
                "underlying_entity_ids": [f"switch.boiler_sim_{zone}_valve"],
                "proportional_function": function,
            },
        ),
    ]
    if window:
        # Its own window settings, at VT's defaults (30 s, 30 s, the zone turned off): with the
        # central configuration's, which has none, VT counts the window as not set up (VT 10.6.5
        # ``feature_window_manager.py``; J4 on qas bc1c71f, L22).
        own = {"window_sensor_entity_id": window, "use_window_central_config": False}
        # VT then shows the window form again, with its delays and action.
        steps += [("menu", "window"), ("form", "window", own), ("form", "window", {})]
    return [*steps, ("menu", "finalize")]


def vt_device(name: str, device: str, thermometer: str) -> list[Step]:
    """I14.8 (T4): a thermostat for one more device in a room — an electric heater beside the
    radiator's valve, say — on the room's thermometer, on TPI, counted by VT's central boiler."""
    return [
        ("form", "user", {"thermostat_type": "thermostat_over_switch"}),
        ("menu", "main"),
        (
            "form",
            "main",
            {
                "name": name,
                "temperature_sensor_entity_id": thermometer,
                "used_by_controls_central_boiler": True,
            },
        ),
        ("menu", "features"),
        ("form", "features", {}),
        ("menu", "type"),
        ("form", "type", {"underlying_entity_ids": [device], "proportional_function": "tpi"}),
        ("menu", "finalize"),
    ]


def vt_parent(name: str, children: Sequence[str], thermometer: str) -> list[Step]:
    """I14.8 (T4): a parent with one setpoint over a room's VT thermostats — VT's over_climate on
    their climates — which VT's central boiler does not count: it counts the children, or it
    would count the room twice."""
    return [
        ("form", "user", {"thermostat_type": "thermostat_over_climate"}),
        ("menu", "main"),
        (
            "form",
            "main",
            {
                "name": name,
                "temperature_sensor_entity_id": thermometer,
                "used_by_controls_central_boiler": False,
            },
        ),
        ("menu", "features"),
        ("form", "features", {}),
        ("menu", "type"),
        ("form", "type", {"underlying_entity_ids": list(children)}),
        ("menu", "finalize"),
    ]


def _sb_common(connection: str, mode: str, boiler_type: str = "combi") -> list[Step]:
    return [
        (
            "form",
            "connection",
            # The boiler's technology (the owner's decision of 2026-11-30; "condensing" before),
            # beside its type since I15.4.
            {
                "connection": connection,
                "heat_source": "gas",
                "type": boiler_type,
                "technology": "condensing",
            },
        ),
        ("form", "mode", {"control_mode": mode}),
        # W33: a control mode picked, the form is shown again with the outdoor cut-off revealed
        # (on by default, 20 °C, 1 K) — kept as shown; monitoring only shows no second round.
        ("form?", "mode", {}),
        ("form", "name", {"name": "Smart Boiler", "level": "advanced"}),
    ]


# I15.4: hot water's priority, the mode panel's before, in "Hot water" — every role's boiler
# heats hot water.
HOT_WATER = {"dhw_priority": True}


def _sb_circuit() -> list[Step]:
    return [
        ("menu", "circuit_1"),
        # I14.1: the simulator's circuit feeds no underfloor loops without a mixer.
        ("form", "circuit", {"control": "unmixed_shared", "unmixed_underfloor": "no"}),
        ("form?", "circuit", {}),
    ]


# I28: the roles whose simulator heats the living room's floor behind a mixing valve
# (devenv/config/standalone.yaml and entity.yaml: ``zones: shared_loop``, ``mixing:``), each with
# the valve's drive its simulator has — A, a controller that takes a target (``target``), on the
# stand-alone gateway; B, a valve that takes a position (``position``), on the entity path, as an
# ESPHome node would offer one. The plugin runs the valve as a second circuit, "Floor": the living
# room, underfloor, behind the valve; its highest water the 45 °C the plugin offers a floor behind
# a valve it runs; its own curve at the underfloor default (slope 0.5, no shift); its mixed water
# the simulator's sensor after the valve; the floor's own safety limiter confirmed (EN 1264-4), as
# the user guide asks. The first circuit keeps the bedroom and the bath.
MIXING_ROLES = {"standalone": "target", "entity": "position"}
MIXING_ZONE = "zone_living"
MIXED_WATER = "sensor.boiler_sim_mixed_water"
# I30: the floor's own return, the simulator's (``boiler_sim`` ``mixing_return``): shown only.
MIXED_RETURN = "sensor.boiler_sim_mixing_return"
MIXING_ENTITIES = {
    "target": ("mixing_target_entity", "number.boiler_sim_mixing_target"),
    "position": ("mixing_valve_entity", "number.boiler_sim_mixing_valve"),
}
MIXING_NAME = "Floor"
MIXING_MAX = 45.0


def mixing_circuit(drive: str) -> dict[str, Any]:
    """The mixing circuit's answers, as its form asks them (``answer_fields``). Its curve's slope
    and shift are the Boiler page's (I28.9): the slope its underfloor room gives, 0.5, stored at
    the save; no shift."""
    key, entity = MIXING_ENTITIES[drive]
    room = f"climate.{MIXING_ZONE}"
    return {
        "name": MIXING_NAME,
        "control": "mixing_valve",
        "zones": [room],
        "underfloor": [room],
        "max_flow": MIXING_MAX,
        "flow_entity": MIXED_WATER,
        "return_entity": MIXED_RETURN,  # I30
        "mixing_target": "curve",
        "mixing_drive": drive,
        key: entity,
        "floor_limiter": True,
    }


# I28: a circuit names its rooms among those VT has handed the plugin over, and VT hands them over
# only once the plugin's entry is set up — so the mixing circuit is added through the options once
# the entry exists, VT given up to this long, a try every ``MIXING_RETRY_S``.
MIXING_RETRY_S = 5.0
MIXING_TRIES = 36


async def add_mixing_circuit(
    rest: Rest,
    entry_id: str,
    role: str,
    pause: Callable[[float], Awaitable[Any]] = asyncio.sleep,
) -> bool:
    """I28: the mixing circuit added beside the first through the options, on a role whose
    simulator has one; tried again while the form says VT has not handed its room over yet.
    False for a role without one; a refusal for another cause, or VT not handing the room over
    in time, raises."""
    drive = MIXING_ROLES.get(role)
    if drive is None:
        return False
    answers = mixing_circuit(drive)
    for _try in range(MIXING_TRIES):
        done = await save_options(
            rest,
            entry_id,
            answers,
            [ADD_CIRCUIT],
            required=("control", "mixing_drive"),
            strict=False,
        )
        errors = done.get("errors") or {}
        if not errors:
            return True
        if errors.get("zones") != "zone_not_room":
            raise FlowError(f"{SB}: the mixing circuit refused: {errors}")
        await pause(MIXING_RETRY_S)
    raise FlowError(f"{SB}: VT has not handed {answers['zones']} over to the plugin in time")


ADD_CIRCUIT = "add_circuit"
MIXING_MADE = "Smart Boiler: the mixing circuit"
# The mixing circuit's own menu item once added: the second circuit, after the radiators'.
MIXING_ITEM = "circuit_2"


async def ensure_mixing_circuit(
    rest: Rest,
    entry_id: str,
    role: str,
    pause: Callable[[float], Awaitable[Any]] = asyncio.sleep,
) -> bool:
    """L53 (J4 on qas bdc1a78): the mixing circuit added wherever the role has one and the entry
    none yet — also on a set-up run again after one that failed before the circuit was saved.
    True where it was added; a second circuit of another kind is refused, never doubled."""
    if role not in MIXING_ROLES:
        return False
    form = await options_shown(rest, entry_id, MIXING_ITEM)
    if form is not None:
        if form.get("control") != "mixing_valve":
            raise FlowError(f"{SB}: {MIXING_ITEM} is no mixing circuit: {form.get('control')}")
        return False
    return await add_mixing_circuit(rest, entry_id, role, pause)


def sb_gateway(role: str, wall_setpoint: bool) -> list[Step]:
    """The gateway roles: a stand-alone gateway, or one with an OpenTherm thermostat."""
    standalone = role == "standalone"
    # I14.5: the terminals are asked beside the topology, and stand-alone needs no answer.
    interface = (
        {"topology": "gateway_standalone"}
        if standalone
        else {"topology": "gateway_with_thermostat", "thermostat_kind": "opentherm"}
    )
    signals = (
        SIGNALS | GATEWAY_READ_BACKS | ({"room_setpoint": WALL_SETPOINT} if wall_setpoint else {})
    )
    tank = role == TANK_ROLE
    if tank:
        signals |= TANK_SIGNALS
    return [
        *_sb_common("opentherm_gw", "full", TANK_BOILER if tank else "combi"),
        ("menu", "interface"),
        ("form", "interface", interface),
        ("form?", "interface", interface),  # with a thermostat its own setpoint, shown again
        ("panels", signals | HOT_WATER),
        *_sb_circuit(),
        ("menu", "control_curve"),
        ("form", "control_curve", CURVE),
        ("menu", "control_behaviour"),
        ("form", "control_behaviour", BEHAVIOUR),
        # Asked only where a hand-back leaves the boiler to a thermostat: stand-alone it asks nothing.
        *(() if standalone else (("menu", "control_alarms"), ("form", "control_alarms", {}))),
        ("menu", "finish"),
    ]


def sb_relay() -> list[Step]:
    """The relay path (the test environment's §4: an on/off boiler on ``switch.boiler_sim_relay``)."""
    reads = {k: SIGNALS[k] for k in ("flame", "flow", "return", "outdoor", "weather")}
    return [
        *_sb_common("relay", "on_off"),
        ("menu", "interface"),
        ("form", "interface", {}),
        ("panels", {"relay_reads_boiler": False, **reads} | HOT_WATER),
        *_sb_circuit(),
        ("menu", "control"),
        (
            "form",
            "control_relay",
            {
                "relay_entity": "switch.boiler_sim_relay",
                "relay_is_separate_contact": True,
                "relay_reports_state": "yes",
                "relay_power_on_state": "off",
                "relay_off_timer": "none",
                "relay_rest_state": "off",
                "own_room_controller": False,
            },
        ),
        ("menu", "control_behaviour"),
        ("form", "control_behaviour", {"vt_boiler_helper": VT_HELPER}),
        ("menu", "finish"),
    ]


def sb_entity() -> list[Step]:
    """The entity path: a held flow setpoint and heating switch, as ESPHome or EMS-ESP offer them."""
    control = {
        "setpoint_entity": "number.boiler_sim_flow_setpoint",
        "write_type": "held",
        "ch_entity": "switch.boiler_sim_ch_enable",
        "hand_back": "value",
        "own_room_controller": False,
    }
    revealed = control | {
        "ch_write_type": "held",
        "hand_back_value": 0,
        "hand_back_value_effect": "own_control",
    }
    return [
        *_sb_common("other_entity", "full"),
        ("menu", "interface"),
        ("form", "interface", {"topology": "virtual"}),
        ("panels", SIGNALS | {"ch_setpoint": "sensor.boiler_sim_ch_setpoint"} | HOT_WATER),
        *_sb_circuit(),
        ("menu", "control"),
        ("form", "control_entity", control),
        ("form", "control_entity", revealed),  # the write types reveal the rest, shown again
        ("menu", "control_curve"),
        ("form", "control_curve", CURVE),
        ("menu", "control_behaviour"),
        ("form", "control_behaviour", {"vt_boiler_helper": VT_HELPER}),
        ("menu", "control_alarms"),
        ("form", "control_alarms", {}),
        ("menu", "finish"),
    ]


async def entries(rest: Rest, domain: str) -> list[dict[str, Any]]:
    _status, found = await rest("GET", ENTRIES, None)
    return [e for e in found if e["domain"] == domain]


async def set_up(rest: Rest, state: State, role: str) -> list[str]:
    """Every part of the role's installation that is not there yet; what was made, by name."""
    if role not in ROLES:
        raise ValueError(f"no role {role!r}: one of {ROLES}")
    made: list[str] = []
    titles = {e["title"] for e in await entries(rest, VT)}
    if VT_CENTRAL not in titles:
        await run_flow(rest, VT, vt_central())
        made.append(f"VT: {VT_CENTRAL}")
    smartpi = role == "gateway"  # the gateway's bedroom learns with SmartPI
    if smartpi and not await entries(rest, SMARTPI):
        await run_flow(rest, SMARTPI, [])
        made.append("SmartPI")
    for zone in ZONES:
        if zone in titles:
            continue
        function = "smartpi" if smartpi and zone == "zone_bedroom" else "tpi"
        window = BATH_WINDOW if zone == "zone_bath" else None
        await run_flow(rest, VT, vt_zone(zone, function, window))
        made.append(f"VT: {zone} ({function})")
    if role != "relay" and not await entries(rest, GW):
        await run_flow(rest, GW, [("form", "user", {})])
        made.append("the simulated gateway")
    if not await entries(rest, SB):
        if role == "relay":
            steps = sb_relay()
        elif role == "entity":
            steps = sb_entity()
        else:
            reading = (await state(WALL_SETPOINT) or {}).get("state")
            steps = sb_gateway(role, reading not in (None, "unknown", "unavailable"))
        await run_flow(rest, SB, steps)
        made.append(f"Smart Boiler: {role}")
    (entry,) = await entries(rest, SB)
    if await ensure_mixing_circuit(rest, entry["entry_id"], role):
        made.append(MIXING_MADE)
    return made


async def set_up_mqtt(rest: Rest) -> list[str]:
    """L48: Home Assistant's MQTT entry on the bench's broker, through MQTT's own flow, as a user
    adds it — Home Assistant tries the broker before it saves; nothing where one is there."""
    if await entries(rest, MQTT):
        return []
    await run_flow(rest, MQTT, [("form", "broker", MQTT_BROKER)])
    return [f"MQTT: the broker {MQTT_BROKER['broker']}:{MQTT_BROKER['port']}"]


async def enter_curve(page: WsCmd, role: str) -> bool:
    """I14.12: the base's curve set as the Boiler page sets it — the plugin's own command, which
    saves through the settings' form for the page — in place of the default the entry was made
    with, for every role but the relay's, which has none; whether it was saved (the base's
    curve already there is not saved again)."""
    if role == "relay":
        return False
    return (await save_page(page, PAGE_CURVE)).get("type") == "saved"


async def enter_mixing_curve(page: WsCmd) -> bool:
    """J4 of 2026-12-12 (its point 7): the mixing circuit's slope and shift stored as the Boiler
    page stores them — the base's (``run.MIXING_BASE``). The page's save stores each of its
    values, so a set-up that saved the main curve stored them; one run again finds that curve
    there and saves nothing, and a circuit it added then kept no shift (0.0 all the same, but
    not as a fresh set-up stores it). Whether it was saved."""
    from run import MIXING_BASE

    view = await page_view(page)
    circuit = next(
        (c for c in view.get("circuits", []) if c.get("control") == "mixing_valve"), None
    )
    if circuit is None:
        return False
    values = {key: MIXING_BASE[f"mixing.{key}"] for key in ("mixing_slope", "mixing_shift")}
    answer = await page({"type": f"{PAGE_COMMAND}/curve/save", "circuits": {circuit["id"]: values}})
    return bool(answer.get("saved"))


async def vt_threshold(ws_cmd: Callable[[dict[str, Any]], Awaitable[Any]]) -> str | None:
    """The entity of VT's device threshold, from the entity registry; ``None`` before VT's
    central configuration has made it."""
    registry = await ws_cmd({"type": "config/entity_registry/list"})
    return next(
        (
            e["entity_id"]
            for e in registry
            if e.get("platform") == VT and e.get("unique_id") == THRESHOLD_ID
        ),
        None,
    )


async def wait_down(limit: float = 120.0) -> float | None:
    """Seconds until the instance stops answering as running after the restart was asked; it
    answers a while longer before it stops (J4 on qas bc1c71f: "back in 0 s")."""
    from lib import HA

    start = time.time()
    while time.time() - start < limit:
        try:
            async with HA() as ha:
                _s, config = await ha.rest("GET", "/api/config")
                if not isinstance(config, dict) or config.get("state") != "RUNNING":
                    return time.time() - start
        except Exception:  # gone, as it should be
            return time.time() - start
        await asyncio.sleep(2)
    return None


async def main(argv: Sequence[str]) -> None:
    from lib import HA
    from restart import wait_running

    if len(argv) != 1 or argv[0] not in (*ROLES, MQTT):
        raise SystemExit(__doc__)
    role = argv[0]
    if role == MQTT:
        async with HA() as ha:
            print("\n".join(await set_up_mqtt(ha.rest)) or "everything was there")
        return
    async with HA() as ha:
        made = await set_up(ha.rest, ha.state, role)
        print("\n".join(made) or "everything was there")
        await ha.call("homeassistant", "restart")
    if await wait_down() is None:
        raise SystemExit("Home Assistant did not go down for its restart")
    up = await wait_running()
    if up is None:
        raise SystemExit("Home Assistant did not come back")
    async with HA() as ha:
        threshold = await vt_threshold(ha.ws_cmd)
        if threshold is None:
            raise SystemExit("VT shows no device threshold")
        await ha.call("number", "set_value", entity_id=threshold, value=1)
        print(f"Home Assistant back in {round(up)} s; VT's device threshold {threshold} at 1")
        if await enter_curve(ha.ws_cmd, role):
            print(f"the base's curve set on the Boiler page: {PAGE_CURVE}")
        elif MIXING_MADE in made and await enter_mixing_curve(ha.ws_cmd):
            print("the mixing circuit's curve stored as the Boiler page stores it")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
