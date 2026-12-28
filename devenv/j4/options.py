"""J4: the options instance 1 is set up with (docs/en/testing/test-environment.md, section 4), as the flat changes
``walk.save_options`` takes, and the menu items that ask them (I8). Pure data, so the
in-process test that walks them through the options flow (``tests/integration/test_j4_walk.py``)
reads the same values the runner writes — and the one pure reading of the plugin's hold of VT's
"off" (I26.2, ``hold_in_force``), which ``tests/test_j4_config.py`` checks without the runner."""

from __future__ import annotations

import math

# I12.8: the helper VT's central boiler switches (every configuration in devenv/config/).
VT_HELPER = "input_boolean.j4_vt_central_boiler"

# W33: the outdoor cut-off's three fields in "Control mode" — shown where a control mode is
# picked, hidden in monitoring only, a stored value kept either way (G2, X1: L62).
CUTOFF_FIELDS = ("outdoor_cutoff", "outdoor_cutoff_temperature", "outdoor_cutoff_band")
# I12.23, I17.1: the plugin follows VT's "off" once it has held this long (``VT_OFF_HOLD_S`` in
# ``core/controller.py``, which ``tests/test_j4_config.py`` holds equal): 2 minutes since I17.1.
# I26.2: the hold's default — the plugin works its length out from the installation's own data
# and shows the hold in force on Control state; the runner times its waits by that
# (``hold_in_force``, ``run.Run.vt_off_hold``), and by this where the plugin shows none.
VT_OFF_HOLD_S = 120.0
# I26.2: Control state's attributes — the hold of VT's "off" in force, in seconds, and where it
# comes from (``default``, ``learned``, ``minimum``, or ``none``: 0 s, VT's "off" applied at once,
# where VT has an activation delay and the rooms seldom call again — the owner's decision of
# 2026-12-09).
VT_OFF_HOLD_ATTRIBUTE = "vt_off_hold_s"
VT_OFF_HOLD_SOURCE_ATTRIBUTE = "vt_off_hold_source"


def hold_in_force(shown: object) -> float:
    """The hold of VT's "off" in force, in seconds, as Control state's ``vt_off_hold_s`` shows
    it (I26.2): a finite number, 0 or more — 0: no hold, VT's "off" applied at once. Anything
    else — missing (a plugin from before I26), not a number (a string, a truth value), NaN,
    infinite or negative — is mixed-up input, and the default ``VT_OFF_HOLD_S`` stands."""
    if isinstance(shown, bool) or not isinstance(shown, (int, float)):
        return VT_OFF_HOLD_S
    seconds = float(shown)
    return seconds if math.isfinite(seconds) and seconds >= 0 else VT_OFF_HOLD_S


# I13.2: a boiler link lost again within the hour is back only once its data have been fresh this
# long (``OUTAGE_BACK_REPEAT_S`` in ``core/controller.py``, which ``tests/test_j4_config.py``
# holds equal); before, control cannot take the boiler (L43: D1 after C1 and C3).
LINK_BACK_REPEAT_S = 600.0
# I22 (the owner's decision of 2026-12-08): the comfort correction cannot be switched on in this
# version (``COMFORT_CORRECTION_OFFERED`` in ``control_config.py``, which
# ``tests/test_j4_scenarios.py`` holds equal). The scenarios that switch it on — Q1, Q5, Q6 and
# E4 — are not run while it is not offered, with this reason; no form asks it, so no base sets it.
CORRECTION_OFFERED = False
CORRECTION_NOT_OFFERED = (
    "the comfort correction is not offered in this version (the owner's decision of "
    "2026-12-08): no form can switch it on"
)

# The menu items instance 1's options live in, in the menu's order (I15.4: the read-backs in
# Heating, the "off" setpoint in the control mode).
GATEWAY_ITEMS = (
    "interface",
    "heating",
    "circuit_1",
    "control",
    "mode",
    "control_curve",
    "control_behaviour",
    "control_alarms",
)

# Instance 1: a gateway with an OpenTherm thermostat, one unmixed circuit without a maximum of
# its own (70 °C, no too-hot alarm), the curve's room entered and the comfort correction off —
# as the scenarios ran before G11; the corrections' scenarios (corrections.py) switch them on.
BASE_GATEWAY: dict[str, object] = {
    # Control device: asked only of an entry made before the connection question.
    "write_path": "opentherm_gw",
    # Boiler interface; the gateway's ID is asked only where there are several gateways.
    "gateway_id": "sim",
    "topology": "gateway_with_thermostat",
    "thermostat_kind": "opentherm",
    # W29: no restart indicator, as C5 needs it; C8 picks one and takes it off again.
    "restart_entity": None,
    # Heating: the read-backs (I8.5b; I15.4).
    "ch_setpoint": "sensor.otgw_sim_boiler_control_setpoint",
    "ch_enabled": "binary_sensor.otgw_sim_boiler_master_ch_enabled",
    # Circuit 1: whether it feeds underfloor loops without a mixer (I14.1), its highest water
    # temperature (the curve's former hard maximum, I8 F2) — none: no too-hot alarm, which
    # "Faults and safety" asks (I15.4).
    "unmixed_underfloor": "no",
    "max_flow": None,
    # Heating curve (I14.11): the slope and shift the migration fits to the earlier base — 55 °C
    # at −15 °C on the radiators' exponent 1.3, 40.1 °C at +3 °C — within 0.25 K, never colder on
    # the coldest days (J4 F26). I14.12: saved on the Boiler page (``walk.save_page``), as are the
    # ramp and the decision interval below.
    "slope": 0.97,
    "shift": 1.3,
    "hard_min": 20.0,
    # I22: asked only where the comfort correction is offered.
    **({"comfort_correction": False} if CORRECTION_OFFERED else {}),
    # Link with VT: VT's central boiler decides whether the boiler heats, through its helper
    # (I12.8). The control mode's "off" is asked only at the simple level, where S-49 refuses it
    # (I15.4: "Control behaviour" asked it before). The ramp and the decision interval: the
    # Boiler page's (I14.12).
    "vt_boiler_helper": VT_HELPER,
    "ramp_k_per_min": 1.0,
    "decision_interval_min": 5.0,
    "off_setpoint": 10.0,
    # No frost protection of the plugin's since I12.10: VT's frost preset and central mode.
    # When the boiler does not listen or another controller drives it.
    "write_ignored": "info",
}

# Instances 2 to 5: the starts criterion's house (docs/en/testing/test-environment.md §5) — the
# plugin's curve giving the water of the boiler's own (the simulator's large condensing boiler: a
# straight line, 25 °C at +20 °C rising 1 K per degree below; lowest 25 °C, highest 70 °C) at the
# criterion's outdoor temperatures, +8 °C and −5 °C ±3 K, so that both sides of the comparison
# run the same water; the comfort correction off; a run comparing it switches it on (K4: F8).
# The plugin's curve bends (``CURVE_BEND``, I14.11): slope 1 and shift 5 K, the boiler's own
# numbers, gave 2.3 K more at +8 °C and 1.4 K more at −5 °C (L37, J4 on qas 9924a54); slope
# 1.07 and shift 1.7 K, the best on the Boiler page's steps, stay within 0.23 K of it over both
# ranges (``tests/test_j4_config.py``). Walked back with ``base.py starts`` after an instance
# served the other scenarios (J4 of 2026-10-14).
BASE_STARTS: dict[str, object] = BASE_GATEWAY | {
    "slope": 1.07,
    "shift": 1.7,
    "hard_min": 25.0,
}

# The base's keys a form asks only in some installations (above); every other key must be asked.
ASKED_SOMETIMES = frozenset({"write_path", "gateway_id", "off_setpoint"})

# E7: a circuit run by other automation (I8.8a), added through "Add circuit" and removed after.
# It asks through a helper of instance 1's configuration (devenv/config/configuration.yaml); its
# need, 50 °C — a fan heater's, the kind of load the field is for —, lies above the curve at the
# simulator's outdoor temperature, so the water shows it, nothing added (2026-10-14).
CIRCUIT_ASKS_ENTITY = "input_boolean.j4_circuit_asks"
CIRCUIT_ASKS_NEED = 50.0
CIRCUIT_ASKS: dict[str, object] = {
    "name": "J4 heater",
    "control": "separate",
    "request_entity": CIRCUIT_ASKS_ENTITY,
    "needed_temperature": CIRCUIT_ASKS_NEED,
}
REMOVE_CIRCUIT: dict[str, object] = {"remove_circuit": True}
