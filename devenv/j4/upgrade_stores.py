"""J4's upgrade scenarios (``upgrade.py``): instance 1's entry as the two earlier betas stored it,
and what the upgrade must make of it. Pure data and checks, so the in-process test
(``tests/integration/test_j4_upgrade.py``) holds them against the plugin's own migrations.

No recorded ``.storage`` of the bench was kept, so the entries were made by each tag's own code,
2026-11-30: the tag's ``devenv/j4/setup_instance.py`` steps for the gateway role through the tag's
config flow, then the tag's ``base.py gateway`` walk (``BASE_GATEWAY`` of its ``options.py``)
through its options flow — on the tag's in-process Home Assistant, VT 10.6.5 vendored — and the
entry's options dumped as stored. Added to that, each a step a user takes:

- both: a flue-gas sensor picked among the signals (``sensor.j4_flue_gas``; the simulator has none,
  so the scenario writes its state for the run): its monitor form then stored the flue-gas limits
  it showed — on beta.1 the warning at the old default, 85 °C (minor version 30 moves it);
- beta.1 (options minor version 25): the modulation cap ticked at its form's default (I13.7,
  gone with minor version 26), and a run that held the boiler with a cap in force and stopped
  without a clean stop — a crash, a power cut (the control store below); since W18 the plugin no
  longer releases such a cap, it raises a one-time warning instead;
- beta.2 (options minor version 27): its "Hot water" item switched on — the section its own
  options flow stored — and one value written through its number entity, which stays in Home
  Assistant's entity registry (``LEFTOVERS``); the value itself was in its restore state, which
  this version never reads.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

DAY_S = 86400.0
VT_HELPER = "input_boolean.j4_vt_central_boiler"  # options.VT_HELPER, as both betas stored it
FLUE_GAS = "sensor.j4_flue_gas"
FLUE_GAS_STATE = {
    "state": "60.0",
    "attributes": {
        "unit_of_measurement": "°C",
        "device_class": "temperature",
        "state_class": "measurement",
    },
}

SIGNALS = {
    "boiler_lockout": "binary_sensor.boiler_sim_boiler_lockout",
    "ch_active": "binary_sensor.boiler_sim_ch_active",
    "ch_enabled": "binary_sensor.otgw_sim_boiler_master_ch_enabled",
    "ch_setpoint": "sensor.otgw_sim_boiler_control_setpoint",
    "dhw_active": "binary_sensor.boiler_sim_dhw_active",
    "fault_indication": "binary_sensor.boiler_sim_fault_indication",
    "flame": "binary_sensor.boiler_sim_flame",
    "flow": "sensor.boiler_sim_flow",
    "flue_gas": FLUE_GAS,
    "low_pressure_fault": "binary_sensor.boiler_sim_low_pressure_fault",
    "modulation": "sensor.boiler_sim_modulation",
    "outdoor": "sensor.boiler_sim_outdoor",
    "pressure": "sensor.boiler_sim_pressure",
    "pump_running": "binary_sensor.boiler_sim_pump_running",
    "return": "sensor.boiler_sim_return",
    "room_setpoint": "sensor.otgw_sim_thermostat_room_setpoint",
}
BOILER = {
    "bypass": False,
    "class": "flow_setpoint",
    "condensing": True,
    "connection": "opentherm_gw",
    "control_mode": "full",
    "dhw": "combi",
    "dhw_priority": True,
    "heat_source": "gas",
    "modulation_scale": "range",
    "type": "combi",
}
# The curve both betas ran with: 55 °C at −15 °C, the curve's room entered (Manual) at 20 °C, no
# exponent entered — the radiators' 1.3 (``exponent_before``) — and no offset.
CURVE = {"design_flow": 55.0, "offset": 0.0, "room": 20.0, "room_mode": "manual"}
OLD_CURVE = {"design_outdoor": -15.0, "design_flow": 55.0, "room": 20.0, "exponent": 1.3}
HARD_MIN = 20.0  # the lowest water both stored
HIGHEST = 70.0  # the circuit's highest water, none entered


def _control(helper: str) -> dict[str, Any]:
    return {
        "alarm_reactions": {"write_ignored": "info"},
        "comfort_correction": False,
        "comfort_correction_max_k": 3.0,
        "curve": dict(CURVE),
        "decision_interval_min": 5.0,
        "gateway_id": "sim",
        "hard_min": HARD_MIN,
        "ramp_k_per_min": 1.0,
        "thermostat_kind": "opentherm",
        "topology": "gateway_with_thermostat",
        "vt_boiler_helper": helper,
        "write_path": "opentherm_gw",
    }


# beta.1's modulation cap, ticked at its default share (beta.1's CAP_DEFAULT_PCT; the module went
# with W18, the options' keys stay stored and nothing reads them).
CAP = {"modulation_cap": True, "modulation_cap_pct": 70.0}


def beta1_options(helper: str = VT_HELPER) -> dict[str, Any]:
    """Options minor version 25: the circuit says nothing of underfloor heating without a mixer
    (asked since I14.1), the monitor keeps the values that lost their fields (I14.14), the curve
    its design flow (I14.11)."""
    return {
        "boiler": dict(BOILER),
        "building": {},
        "circuits": [{"control": "unmixed_shared", "id": "main"}],
        "control": _control(helper) | CAP,
        "level": "advanced",
        "monitor": {
            "condensing_return": 55.0,
            "flue_gas_alarm": 100.0,
            "flue_gas_warning": 85.0,
            "monitoring_days": 7.0,
            "short_burn_min": 10.0,
            "starts_per_hour_limit": 12.0,
            "unstable_burns_limit": 10.0,
        },
        "parameters": {"design_outdoor": -15.0},
        "signals": dict(SIGNALS),
        "weather": "weather.boiler_sim_weather",
    }


def beta2_options(helper: str = VT_HELPER) -> dict[str, Any]:
    """Options minor version 27: the underfloor question answered "no", the monitor left to set
    up later, the hot-water setpoint switched on."""
    return {
        "boiler": dict(BOILER) | {"gas_use": False},
        "building": {},
        "circuits": [{"control": "unmixed_shared", "id": "main", "unmixed_underfloor": "no"}],
        "control": _control(helper),
        "hot_water": dict(HOT_WATER),
        "level": "advanced",
        "parameters": {"design_outdoor": -15.0},
        "setup_left": ["monitor"],
        "signals": dict(SIGNALS),
        "weather": "weather.boiler_sim_weather",
    }


HOT_WATER = {"hot_water_setpoint": True}  # beta.2's "Hot water" item, as its flow stored it
# beta.2's hot-water setpoint entity: number.<device>_hot_water_setpoint, unique ID
# "<entry>_hot_water_setpoint".
LEFTOVERS = [{"domain": "number", "key": "hot_water_setpoint"}]

# What both betas' control stores held with nothing owed.
CONTROL_STORE: dict[str, Any] = {
    "alarms": [],
    "baseline": None,
    "controlling": False,
    "enabled": False,
    "failed": False,
    "fallback_at": None,
    "hand_back_pending": False,
    "heating_baseline": None,
    "heating_fallback_at": None,
    "heating_rewritten_at": None,
    "last_command": None,
    "latched": False,
    "latched_by": [],
    "link_lost_issue": False,
    "relay_lapses": [],
    "relay_restarts": [],
    "relay_rewritten_at": None,
    "relay_timer_entity": None,
    "relay_timer_seen_s": None,
    "release_baseline": None,
    "release_from": None,
    "rewritten_at": None,
    "step_aside_seen": None,
    "stopped_heating": False,
    "taken_by_other": [],
    "taken_with": None,
}


# 0.2.8 (options minor version 35), J4's WC1 and WC2 (``water.py``): the two options of the return by
# itself after another controller, which its control form stored and minor version 36 removes (the
# plugin's ``control_config.RETURN_REMOVED``), and what a circuit stores only since W32
# (``tests/integration/test_j4_water.py`` holds both against the plugin's).
RELEASE_028_MINOR = 35
RETURN_REMOVED = ("return_after_outside_change", "return_after_switch_hand_back")
CIRCUIT_SINCE_028 = (
    "boiler_controls_circuit",
    "floor_choice",
    "floor_shift",
    "floor_slope",
    "floor_temperature",
    "has_mixer",
    "second_active",
    "second_present",
    "second_pump_with_setpoint",
    "second_read_back",
    "second_setpoint",
    "second_switch",
    "water_choice",
    "water_excess",
    "water_shift",
    "water_slope",
    "water_temperature",
)


def release_028_options(options: Mapping[str, Any]) -> dict[str, Any]:
    """``options``, as this version stores them, as 0.2.8 stored them: the return by itself after
    another controller switched on, and no circuit saying which water it gets."""
    circuits = [
        {key: value for key, value in circuit.items() if key not in CIRCUIT_SINCE_028}
        for circuit in options.get("circuits") or [{"id": "main"}]
    ]
    control = {**(options.get("control") or {}), **dict.fromkeys(RETURN_REMOVED, True)}
    return {**options, "circuits": circuits, "control": control}


def _main(now: float, control: Mapping[str, Any]) -> dict[str, Any]:
    """The entry store, the plugin's monitor running two days."""
    since = now - 2 * DAY_S
    return {
        "control": dict(control),
        "control_store": 1,
        "daily": {},
        "down": [[since, since + 0.05]],
        "fit_since": {},
        "long_runs": {},
        "measured": {},
        "monitoring_since": since,
    }


def beta1_stores(now: float, helper: str = VT_HELPER) -> dict[str, Any]:
    """beta.1 holding the boiler with its cap in force, stopped without a clean stop two minutes
    before ``now``: the stores ``j4_faults.restart_with_stores`` takes. The flag
    ``modulation_cap_in_force`` is no longer acted on but by a one-time warning (W18-D2 b)."""
    control = CONTROL_STORE | {
        "enabled": True,
        "controlling": True,
        "last_command": {"heating": True, "setpoint": 45.0, "at": now - 120.0},
        "taken_with": _control(helper) | CAP,
        "modulation_cap_in_force": True,
    }
    return {"main": _main(now, {}), "control": control}


def beta2_stores(now: float) -> dict[str, Any]:
    """beta.2 stopped cleanly with control off."""
    return {"main": _main(now, CONTROL_STORE), "control": dict(CONTROL_STORE)}


# --- what the upgrade must make of them -------------------------------------------------------

# The keys the migrations take away (the plugin's ``config.MONITOR_REMOVED``,
# ``control_config.MODULATION_CAP_REMOVED``; ``tests/integration/test_j4_upgrade.py`` holds them
# against the plugin's).
MONITOR_REMOVED = (
    "condensing_return",
    "short_burn_min",
    "monitoring_days",
    "verdict_window_days",
    "starts_per_hour_limit",
    "unstable_burns_limit",
)
CAP_REMOVED = ("modulation_cap", "modulation_cap_pct")
CURRENT_MINOR = 36  # the plugin's ``SmartBoilerConfigFlow.MINOR_VERSION``, held there too
# I15.4 (31): the sections the options no longer have — the freshness limits, the Boiler page's
# sidebar settings.
SECTIONS_REMOVED = ("freshness", "sidebar")
# 2026-12-05 (32): the Boiler page's switch became this setting, its choice kept.
SIDEBAR_PAGE = "sidebar_page"
# I22.4 (33): the field "your 'heat hot water now' script or button" gone with the built-in run
# (the plugin's ``RETIRED_HEAT_NOW_OPTION``, held there too).
HEAT_NOW_SIGNAL = "dhw_heat_now"


def migrated_problems(options: Mapping[str, Any], *, beta: int) -> list[str]:
    """The options as the migrations must leave a beta's: the curve its slope and shift (28), no
    design outdoor temperature nor building (28), the monitor without the values that lost their
    fields (27), no modulation cap (26); beta.1's flue-gas warning at the old default dropped for
    the new one (30), its alarm kept, nothing to review; no freshness limits nor sidebar
    settings (31); the Boiler page in the sidebar on, as its switch was left (32: P3 leaves it
    on); no "heat hot water now" script or button among the signals (33); beta.2's hot-water
    section left as it was — ignored, not migrated."""
    problems: list[str] = []
    found = sorted(set(options) & set(SECTIONS_REMOVED))
    if found:
        problems.append(f"the options keep {found}")
    if HEAT_NOW_SIGNAL in (options.get("signals") or {}):
        problems.append(f"the signals keep {HEAT_NOW_SIGNAL}")
    if options.get(SIDEBAR_PAGE) is not True:
        problems.append(f"the Boiler page in the sidebar: {options.get(SIDEBAR_PAGE)!r}")
    control = options.get("control") or {}
    curve = control.get("curve") or {}
    if set(curve) != {"slope", "shift"}:
        problems.append(f"the curve: {curve!r}")
    if "design_outdoor" in (options.get("parameters") or {}) or "building" in options:
        problems.append("the building's values kept")
    found = sorted(set(options.get("monitor") or {}) & set(MONITOR_REMOVED))
    if found:
        problems.append(f"the monitor keeps {found}")
    found = sorted(set(control) & set(CAP_REMOVED))
    if found:
        problems.append(f"control keeps {found}")
    if beta == 1:
        monitor = options.get("monitor") or {}
        if "flue_gas_warning" in monitor or monitor.get("flue_gas_alarm") != 100.0:
            problems.append(f"the flue-gas limits: {monitor!r}")
        if options.get("reviews"):
            problems.append(f"a review: {options.get('reviews')!r}")
    if beta == 2 and options.get("hot_water") != HOT_WATER:
        problems.append(f"the hot-water section: {options.get('hot_water')!r}")
    return problems


def old_flow(outdoor: float) -> float:
    """The water both betas set at ``outdoor`` (their ``core.curve.HeatingCurve.flow``, frozen
    here), within their lowest and the circuit's highest."""
    c = OLD_CURVE
    load = max(0.0, (c["room"] - outdoor) / (c["room"] - c["design_outdoor"]))
    water = c["room"] + (c["design_flow"] - c["room"]) * load ** (1.0 / c["exponent"])
    return min(max(water, HARD_MIN), HIGHEST)


# I14.11: the fit meets the old curve within 1 K over its heating range — its design outdoor
# temperature to +15 °C (``core.curve.fit_slope_shift``). At the cold end, at and below the design
# outdoor temperature, the new water is never colder than the old (0.05 K for the page's floats).
FIT_RANGE = (-15.0, 15.0)
FIT_K = 1.0
COLD_SLACK_K = 0.05


def curve_problems(points: Sequence[Sequence[float]]) -> list[str]:
    """The upgraded curve, as the Boiler page draws it (−25 … +20 °C), against the old one:
    within ``FIT_K`` over the old curve's heating range, and never colder at the cold end."""
    if not points:
        return ["no points"]
    problems: list[str] = []
    for outdoor, water in points:
        gap = water - old_flow(outdoor)
        if outdoor <= OLD_CURVE["design_outdoor"] and gap < -COLD_SLACK_K:
            problems.append(f"{gap:+.2f} K at {outdoor:g} °C: colder at the cold end")
        elif FIT_RANGE[0] <= outdoor <= FIT_RANGE[1] and abs(gap) > FIT_K:
            problems.append(f"{gap:+.2f} K at {outdoor:g} °C: beyond {FIT_K:g} K")
    return problems


def largest_gap(points: Sequence[Sequence[float]]) -> tuple[float, float] | None:
    """The largest difference from the old curve over the page's range, and where."""
    gaps = [(water - old_flow(outdoor), outdoor) for outdoor, water in points]
    return max(gaps, key=lambda g: abs(g[0]), default=None)
