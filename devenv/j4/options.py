"""J4: the options instance 1 is set up with (docs/en/testing/test-environment.md, section 4), as the flat changes
``walk.save_options`` takes, and the menu items that ask them (I8). Pure data, so the
in-process test that walks them through the options flow (``tests/integration/test_j4_walk.py``)
reads the same values the runner writes."""

from __future__ import annotations

# I12.8: the helper VT's central boiler switches (every configuration in devenv/config/).
VT_HELPER = "input_boolean.j4_vt_central_boiler"

# The menu items instance 1's options live in, in the menu's order.
GATEWAY_ITEMS = (
    "interface",
    "signals",
    "circuit_1",
    "control",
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
    # Boiler signals: the read-backs (I8.5b).
    "ch_setpoint": "sensor.otgw_sim_boiler_control_setpoint",
    "ch_enabled": "binary_sensor.otgw_sim_boiler_master_ch_enabled",
    # Circuit 1: whether it feeds underfloor loops without a mixer (I14.1), its highest water
    # temperature (the curve's former hard maximum, I8 F2).
    "unmixed_underfloor": "no",
    "max_flow": None,
    "max_flow_alarm": None,
    "max_flow_alarm_min": None,
    # Heating curve.
    "design_outdoor": -15.0,
    "design_flow": 55.0,
    "hard_min": 20.0,
    "room_mode": "manual",
    "room": 20.0,
    "room_excluded": [],
    # The emitters' default (1.3 for radiators): an exponent another base stored (the starts
    # criterion's 1, found on instances 3 and 4 by J4 of 2026-10-14 — 37 °C where instance 1
    # had 40.1) is emptied.
    "exponent": None,
    "offset": 0.0,
    "comfort_correction": False,
    # Control behaviour; "off" is asked only at the simple level, where S-49 refuses it. VT's
    # central boiler decides whether the boiler heats, through its helper (I12.8).
    "vt_boiler_helper": VT_HELPER,
    "ramp_k_per_min": 1.0,
    "decision_interval_min": 5.0,
    "off_setpoint": 10.0,
    # No frost protection of the plugin's since I12.10: VT's frost preset and central mode.
    # Alarm reactions.
    "write_ignored": "info",
    "return_after_outside_change": False,
}

# Instances 2 to 5: the starts criterion's house (docs/en/testing/test-environment.md §5) — the plugin's curve the
# boiler's own (design flow 55 °C at −15 °C, exponent 1, offset 5 K, lowest 25 °C, highest 70 °C),
# the comfort correction off; a run comparing it switches it on (K4: F8). Walked back with
# ``base.py starts`` after an instance served the other scenarios (J4 of 2026-10-14).
BASE_STARTS: dict[str, object] = BASE_GATEWAY | {
    "exponent": 1.0,
    "offset": 5.0,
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
