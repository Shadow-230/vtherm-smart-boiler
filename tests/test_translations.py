"""Translations: every language has exactly the keys of the English source, with the same
placeholders."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
import voluptuous as vol

from custom_components.vtherm_smart_boiler import config as _config

TRANSLATIONS = (
    Path(__file__).resolve().parents[1] / "custom_components/vtherm_smart_boiler/translations"
)
SOURCE = json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8"))
PLACEHOLDER = re.compile(r"\{(\w+)\}")
TEXT_VALUES = _config.TEXT_VALUES

# W32 (R3): the entry's one latch issue is fixable for every cause and text, so its text is the
# fix flow's confirm step's — Home Assistant allows one of the two — and each key names the
# placeholders the plugin fills (control.py, ``_report_latched``).
LATCH_PLACEHOLDERS: dict[str, set[str]] = {
    "control_latched": {"target", "value"},
    "control_latched_switch": {"target"},
    "control_latched_probe": {"target", "value"},
    "control_latched_heating_off_ignored": set(),
    "control_latched_heating_on_ignored": set(),
    "control_latched_write_ignored": set(),
    "control_latched_other": {"alarm"},
    "control_latched_relay_off": {"relay"},
    "control_latched_relay_on": {"relay"},
    "control_latched_relay_short_timer_off": {"relay", "minutes"},
    "control_latched_relay_short_timer_on": {"relay", "minutes"},
    "control_latched_relay_heating_off_ignored": {"relay"},
    "control_latched_relay_heating_on_ignored": {"relay"},
    "control_latched_relay_off_not_taken": {"relay"},
}


def latch_text(issues: dict, key: str) -> str:
    """What the user reads of a latch issue: its confirm step's description."""
    text = issues[key]["fix_flow"]["step"]["confirm"]["description"]
    assert isinstance(text, str)
    return text


def flatten(data: object, prefix: str = "") -> dict[str, str]:
    if isinstance(data, dict):
        result: dict[str, str] = {}
        for key, value in data.items():
            result.update(flatten(value, f"{prefix}.{key}" if prefix else key))
        return result
    return {prefix: str(data)}


LANGUAGES = sorted(p.name for p in TRANSLATIONS.glob("*.json") if p.name != "en.json")


def test_there_is_a_polish_translation() -> None:
    assert "pl.json" in LANGUAGES


@pytest.mark.parametrize("language", LANGUAGES)
def test_same_keys_and_placeholders(language: str) -> None:
    source = flatten(SOURCE)
    other = flatten(json.loads((TRANSLATIONS / language).read_text(encoding="utf-8")))
    assert sorted(set(source) - set(other)) == [], "missing"
    assert sorted(set(other) - set(source)) == [], "extra"
    for key, text in source.items():
        assert set(PLACEHOLDER.findall(text)) == set(PLACEHOLDER.findall(other[key])), key
    assert all(text.strip() for text in other.values())


def test_every_entity_key_has_a_name() -> None:
    from custom_components.vtherm_smart_boiler.core.alarms import AlarmKind
    from custom_components.vtherm_smart_boiler.sensor import BOILER_SENSORS

    sensors = SOURCE["entity"]["sensor"]
    binary = SOURCE["entity"]["binary_sensor"]
    for description in BOILER_SENSORS:
        assert "name" in sensors[description.key], description.key
    for key in ("critical_zone", "features"):
        assert "name" in sensors[key]
    for kind in AlarmKind:
        assert "name" in binary[f"alarm_{kind.value}"], kind
    for key in ("connection", "outdoor_sensor_problem"):
        assert "name" in binary[key]


# Forms whose one description covers every field alike (P-103: the freshness step has its
# fields' own now).
ONE_DESCRIPTION: set[str] = set()


# A count before a noun that changes with the number — in Polish for 1, for 2 to 4 and for 5 and
# more; in English for 1 — reads wrong for some counts with one form of the text ("1 paleń",
# "1 rooms"; the testing session's screenshot, 2026-12-12): it goes after its words. Allowed: a
# number that is never 1 nor 2 to 4 — each a constant of the plugin's: 24 h, 2 h, 6 h, 30 min,
# 5 min, VT's shortest cycle and its activation time.
AGREEING_NOUNS = {
    "pl": re.compile(
        r"\{\w+\} (dni|dniach|godzin|godziny|minut|minuty|sekund|paleń|pokoi|sygnałów|startów)\b"
    ),
    "en": re.compile(
        r"\{\w+\} (days|hours|minutes|seconds|burns|rooms|signals|boiler signals|reasons)\b"
    ),
}
CONSTANT_COUNTS = {
    "issues.circuit_request_stuck.description",
    "issues.control_state_not_saved.description",
    "issues.heating_signal_stuck_off.description",
    "issues.hot_water_signal_stuck.description",
    "issues.no_sign_boiler_heats.description",
    "issues.outdoor_sensor_indoor.description",
    "issues.outdoor_sensor_indoor_weather.description",
    "issues.zone_cycle_short.description",
    "selector.mode_note.options.guard_note_wait_short",  # W61: 10 to 15, advised wait
}


@pytest.mark.parametrize("language", ["en", "pl"])
def test_no_count_that_may_be_1_stands_before_a_noun(language: str) -> None:
    texts = flatten(json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8")))
    agreeing = sorted(
        key
        for key, text in texts.items()
        if AGREEING_NOUNS[language].search(text) and key not in CONSTANT_COUNTS
    )
    assert agreeing == []
    # The constants' own texts keep the counts they were written for.
    shown = texts["issues.zone_cycle_short.description"]
    assert "{cycle} min" in shown  # VT's cycle is the room's own: any number


def test_every_form_field_and_select_option_is_translated() -> None:
    from custom_components.vtherm_smart_boiler import config_flow as flow

    options = {
        "level": "advanced",
        "circuits": [{"id": "main"}, {"id": "second"}],
        # I6.1: a boiler that burns fuel and heats hot water shows every field of the panels.
        "boiler": {"connection": "opentherm_gw", "heat_source": "gas", "type": "combi"},
    }
    # W55: the part named "Boiler water temperature" shows the fall's rate where a circuit has
    # water of its own beside the main curve's: its field is translated like the others.
    with_own_water = options | {
        "circuits": [
            {"id": "main", "control": "unmixed_shared", "water_choice": "main_curve"},
            {
                "id": "floor",
                "control": "unmixed_shared",
                "unmixed_underfloor": "yes",
                "max_flow": 40,
                "water_choice": "fixed",
                "water_temperature": 30,
            },
        ]
    }
    fall = flow.control_curve_schema(with_own_water)
    assert "fall_k_per_min" in {str(marker) for marker in fall.schema}
    assert "fall_k_per_min" not in {
        str(marker) for marker in flow.control_curve_schema(options).schema
    }  # not where no circuit has water of its own
    for section in ("config", "options"):
        texts = SOURCE[section]["step"]["control_curve"]
        assert {"hard_min", "fall_k_per_min"} <= set(texts["data"]), section
        assert {"hard_min", "fall_k_per_min"} <= set(texts["data_description"]), section
    schemas = {
        "connection": flow.connection_schema(options),
        "mode": flow.mode_schema(options),
        "name": flow.user_schema({}),
        "circuit": flow.circuit_schema(
            options, {}, {"control": "passive_fixed", "zones": ["c.a"]}, removable=True
        ),
        # I15.4: the boiler's panels, at their fullest.
        **_panel_schemas(flow),
    }
    options_only = {
        # I11.1: the tick where control runs, in the options only.
        "mode": flow.mode_schema(options, control_on=False),
        "level": flow.level_schema(options),
        # I8 (decision B7): the write path, for an entry made before the connection question.
        "control": flow.control_schema({"boiler": {"class": "flow_setpoint"}}),
        "control_entity": flow.control_entity_schema(
            options | {"control": {"write_path": "entity", "topology": "virtual"}}
        ),  # with the "own room controller" tick (answers F, M)
        # I8 (decision D2): the interface's form at its fullest — a gateway's, and MQTT's topics.
        "interface": _interface_schemas(flow),
        "control_curve": flow.control_curve_schema(options),
        "control_behaviour": flow.control_behaviour_schema(options),
        # Asked only where a hand-back returns the boiler to a thermostat or its own control.
        "control_alarms": flow.control_alarms_schema(
            options
            | {
                "control": {
                    "write_path": "opentherm_gw",
                    "topology": "gateway_with_thermostat",
                    "thermostat_kind": "opentherm",
                }
            }
        ),
        "confirm_blocking": flow.confirm_blocking_schema(),  # X5.12
        # X8: the relay path's steps.
        "control_relay": flow.control_relay_schema(options),
    }
    for section in ("config", "options"):
        steps = schemas | (options_only if section == "options" else {})
        for step, schema in steps.items():
            if section == "options" and step == "name":
                continue
            texts = SOURCE[section]["step"][step]
            assert schema.schema, (section, step)
            for marker, validator in schema.schema.items():
                assert str(marker) in texts["data"], (section, step, marker)
                if step not in ONE_DESCRIPTION:
                    assert str(marker) in texts["data_description"], (section, step, marker)
                config = getattr(validator, "config", {})
                key = config.get("translation_key")
                if key:
                    for option in config["options"]:
                        assert option in SOURCE["selector"][key]["options"], (key, option)
    menu = SOURCE["options"]["step"]["init"]["menu_options"]
    assert "control" in menu
    assert next(iter(menu)) == "level"  # I15.4: "General" first, the level of detail


def test_every_config_error_code_can_be_shown() -> None:
    from custom_components.vtherm_smart_boiler.core.installation import IssueCode

    # The warnings are repair issues. Two errors never reach a form, so no step and no text are
    # kept for them: ``unknown_circuit`` — a zone is read only from the circuit that lists it
    # (``config._zones``), so no stored shape names a circuit that is not there; ``no_circuit``
    # — with none stored, the options imply one (``config._circuits``), so none gives zero.
    never_shown = ("unknown_circuit", "no_circuit")
    unshown = (
        "empty_circuit",
        "underfloor_without_max_flow",
        "underfloor_not_answered",
        *never_shown,
    )
    codes = {
        "missing_signal",
        "implausible_parameter",
    } | {code.value for code in IssueCode if code.value not in unshown}
    codes |= {"invalid_control", "alarm_limits_out_of_order"}
    # X5: a stored value this version does not know, shown on its section's step (P-70); what
    # every form checks on submit (P-79, P-16, X5.19, P-64).
    codes |= {
        "invalid_boiler",
        "invalid_circuit",
        "invalid_monitor",
        "unreadable_options",
        "entity_not_suitable",
        "zone_not_room",  # I12.11: a room is a thermostat VT hands over and counts
        "entity_for_two_signals",
        "zone_on_boiler_thermostat",
        "zone_in_another_circuit",  # I8 (F4): a zone belongs to one circuit
        "emitter_twice",
    }
    for section in ("config", "options"):
        errors = set(SOURCE[section]["error"])  # shown on the step that can fix them
        assert codes <= errors, sorted(codes - errors)
        assert not errors & set(never_shown), section
    from custom_components.vtherm_smart_boiler.config_flow import _PROBLEM_STEPS

    assert set(_PROBLEM_STEPS) <= set(SOURCE["options"]["error"])
    assert not set(_PROBLEM_STEPS) & set(never_shown)
    options_only = {
        "hand_back_switch_is_heating_switch",
        "gateway_not_set_up",
        "mqtt_not_set_up",
        "hard_min_not_below_design_flow",
        "off_setpoint_not_below_hard_min",
    }
    assert options_only <= set(SOURCE["options"]["error"])
    zone = SOURCE["config"]["error"]["zone_on_boiler_thermostat"]
    assert set(PLACEHOLDER.findall(zone)) == {"zone"}  # the zones step names the zone
    for key in ("vt_helper_not_input_boolean", "vt_helper_missing"):  # I12: the helper's field
        assert SOURCE["options"]["error"][key], key


def test_two_circuits_of_one_id_are_told_by_the_identifier() -> None:
    """The owner's decision of 2026-12-07: ``duplicate_circuit`` compares the circuits' internal
    IDs (``core.installation``), never their names, and only a hand edit of the stored settings
    makes two share one — the forms give a new circuit a free ID. Its text says so, in both
    flows and every language; a language without its own text has the English one."""
    words = {
        "en.json": ("internal identifier", "edited by hand", "name"),
        "pl.json": ("wewnętrzny identyfikator", "ręcznej zmianie", "nazw"),
    }
    for language in ALL_LANGUAGES:
        identifier, by_hand, name = words.get(language, words["en.json"])
        for flow in ("config", "options"):
            text = _texts(language)[flow]["error"]["duplicate_circuit"]
            assert identifier in text, (language, flow)
            assert by_hand in text, (language, flow)
            assert name not in text.lower(), (language, flow)


def test_every_control_entity_blocker_and_issue_is_translated() -> None:
    from custom_components.vtherm_smart_boiler.control import RUNTIME_BLOCKERS, ControlAlarm
    from custom_components.vtherm_smart_boiler.control_config import CONFIG_BLOCKERS
    from custom_components.vtherm_smart_boiler.core.controller import ControlMode

    for blocker in (*CONFIG_BLOCKERS, *RUNTIME_BLOCKERS):
        message = SOURCE["exceptions"][f"blocked_{blocker}"]["message"]
        assert "{count}" in message, blocker  # P-74: the others counted, not listed by key
    for kind in ControlAlarm:
        assert "name" in SOURCE["entity"]["binary_sensor"][f"alarm_{kind.value}"], kind
    assert set(SOURCE["entity"]["sensor"]["control_state"]["state"]) == {
        mode.value for mode in ControlMode
    }
    assert "name" in SOURCE["entity"]["sensor"]["control_setpoint"]
    assert "name" in SOURCE["entity"]["binary_sensor"]["control"]
    # I12.9: the learning pauses and their issues are gone.
    for key in ("learning_not_paused", "learning_not_resumed", "learning_left_off_after_removal"):
        assert key not in SOURCE["issues"], key
    # I12: VT's commands on anything but the helper; VT's decision unknown; the settings moved.
    for key, placeholders in (
        ("vt_command_not_helper", {"entity", "helper"}),
        ("vt_decision_unknown_off", {"helper"}),
        ("vt_decision_unknown_handed_back", {"helper"}),
        ("vt_settings_moved", {"count", "power", "opening", "delay"}),
    ):
        issue = SOURCE["issues"][key]
        assert issue["title"], key
        assert set(PLACEHOLDER.findall(issue["description"])) == placeholders, key
    taken = SOURCE["issues"]["hand_back_taken_by_other"]  # V5
    assert "{target}" in taken["description"]
    assert taken["title"]
    failed = SOURCE["issues"]["monitor_failed"]  # V6: the issue, and the note it becomes
    assert failed["title"]
    assert failed["description"]
    note = SOURCE["issues"]["monitor_recovered"]
    assert set(PLACEHOLDER.findall(note["description"])) == {"since", "until"}
    assert note["title"]
    assert SOURCE["exceptions"]["monitor_refresh_failed"]["message"]  # the refresh's failure
    # V7's two repair issues; the latch's is fixable since W32 — its text is its confirm step's.
    assert SOURCE["issues"]["control_stopped_heating"]["title"]
    assert SOURCE["issues"]["control_stopped_heating"]["description"]
    assert SOURCE["issues"]["control_latched"]["title"]
    assert latch_text(SOURCE["issues"], "control_latched")
    # I12.11: the first installation's "reload VT once", with its "done" step and the error it
    # shows while no thermostat has come; the thermostats VT's central boiler does not count.
    reload = SOURCE["issues"]["vt_reload_once"]
    assert reload["title"]
    assert reload["fix_flow"]["step"]["done"]["description"]
    assert reload["fix_flow"]["error"]["no_thermostats_yet"]
    assert "vt_reload_needed" not in SOURCE["issues"]
    # I14.8: fixable — its text is the repair's form's, the thermostat named by the flow; one
    # issue per thermostat, named in its title too (review of I24, finding 1).
    counted = SOURCE["issues"]["vt_thermostats_not_counted"]
    assert set(PLACEHOLDER.findall(counted["title"])) == {"zone"}
    choose = counted["fix_flow"]["step"]["choose"]
    assert set(PLACEHOLDER.findall(choose["description"])) == {"zone", "entity"}
    assert "Used by central boiler" in choose["description"]  # VT's own label
    assert counted["fix_flow"]["error"]["nothing_picked"]
    assert "reload" in SOURCE["config"]["create_entry"]["reload_vt"]  # I14.4: after "Create"
    assert SOURCE["issues"]["setup_unfinished"]["title"]  # I14.4
    for kind in ("off", "handed_back", "monitor"):  # decision 3's repair issue (X3)
        no_zone = SOURCE["issues"][f"no_zone_known_{kind}"]
        assert no_zone["title"], kind
        assert set(PLACEHOLDER.findall(no_zone["description"])) == {"zones"}, kind
    assert "no_criterion_judged_off" not in SOURCE["issues"]  # I12: VT's decision instead
    # I12.10: frost protection is VT's — the plugin's closed-room issue went.
    assert not any(key.startswith("frost_zone_closed") for key in SOURCE["issues"])
    assert SOURCE["entity"]["button"]["reset_comfort_correction"]["name"]  # answer J (X4)
    too_hot = SOURCE["entity"]["binary_sensor"]["alarm_circuit_too_hot"]["state_attributes"]
    # Y1 (S-16): held through a gap in the flow, then unknown with its reason; not judged while
    # hot water takes the boiler's heat from a circuit fed straight from it (2026-10-12).
    reasons = {"no_flow_reading", "circuit_not_measured", "held", "hot_water"}
    assert set(too_hot["reason"]["state"]) == reasons


def _values(entity: dict, attribute: str) -> set[str]:
    return set(entity["state_attributes"][attribute]["state"])


def test_coded_states_and_attributes_are_translated() -> None:
    """P50: no raw code reaches the user where Home Assistant can translate it."""
    from custom_components.vtherm_smart_boiler.control import CONFIRMED_BY_GATEWAY
    from custom_components.vtherm_smart_boiler.core.alarms import AlarmKind, Level
    from custom_components.vtherm_smart_boiler.core.guards import Confirmation
    from custom_components.vtherm_smart_boiler.core.hand_back import HandBackConfirmation
    from custom_components.vtherm_smart_boiler.core.signal_check import OutdoorStatus
    from custom_components.vtherm_smart_boiler.core.zones import SelectionStatus

    sensors = SOURCE["entity"]["sensor"]
    binary = SOURCE["entity"]["binary_sensor"]
    confirmations = {c.value for c in Confirmation} | {CONFIRMED_BY_GATEWAY}
    selection = {s.value for s in SelectionStatus}
    assert _values(sensors["critical_zone"], "status") == selection
    assert _values(binary["outdoor_sensor_problem"], "status") == {s.value for s in OutdoorStatus}
    for kind in AlarmKind:
        assert _values(binary[f"alarm_{kind.value}"], "level") == {lv.value for lv in Level}
    assert _values(sensors["control_setpoint"], "confirmation") == confirmations
    assert _values(sensors["control_state"], "heating_confirmation") == confirmations
    assert _values(sensors["control_state"], "hand_back_confirmation") == {
        c.value for c in HandBackConfirmation
    }
    assert _values(SOURCE["entity"]["binary_sensor"]["control"], "off_by") == {
        "heating_switch",
        "low_setpoint",
        "relay",
    }
    from custom_components.vtherm_smart_boiler.control_config import (
        FrostProtection,
        HandBackEffect,
    )

    assert _values(SOURCE["entity"]["binary_sensor"]["control"], "frost_protection_by") == {
        who.value for who in FrostProtection
    }
    assert _values(SOURCE["entity"]["binary_sensor"]["control"], "hand_back_effect") == {
        effect.value for effect in HandBackEffect
    }
    # SB-16: a stand-alone gateway's setpoint lapses within about a minute of an outage.
    assert _values(SOURCE["entity"]["binary_sensor"]["control"], "outage_effect") == {
        "heating_stops"
    }
    # 2026-10-14: why the boiler is not called, wherever shown.
    from custom_components.vtherm_smart_boiler.core.boiler_call import CallReason

    reasons = {reason.value for reason in CallReason}
    assert _values(binary["boiler_called"], "call_reason") == reasons
    assert _values(sensors["control_state"], "call_reason") == reasons
    # I12.9: why the boiler gives no heat.
    from custom_components.vtherm_smart_boiler.core.boiler_call import NoHeatReason

    assert _values(binary["no_heat"], "reason") == {reason.value for reason in NoHeatReason}


def test_every_reason_of_heating_held_is_translated() -> None:
    """Whoever reads the sensor gets the code; the user sees its text."""
    from custom_components.vtherm_smart_boiler.core.controller import HeldReason

    held = SOURCE["entity"]["binary_sensor"]["heating_held"]
    assert _values(held, "reason") == {reason.value for reason in HeldReason}


# The codes other plugins and automations read, as the user guide (4.16) gave them on 2027-01-01 and
# promised they stay. A code is added here with a new reason; none is ever renamed or taken out.
CODES_PROMISED = {
    ("heating_held", "reason"): {
        "least_pause",
        "only_held_valves",
        "outdoor_cutoff",
        "small_rooms_wait",
        "valves_not_known",
        "valves_too_closed",
    },
    ("boiler_called", "call_reason"): {
        "activation_delay",
        "below_threshold",
        "boiler_fault",
        "least_pause",
        "no_demand",
        "not_controlling",
        "only_held_valves",
        "outdoor_cutoff",
        "small_rooms_wait",
        "valves_not_known",
        "valves_opening",
        "valves_too_closed",
        "waiting_data",
    },
    ("no_heat", "reason"): {
        "boiler_fault",
        "boiler_pause",
        "handed_back",
        "hot_water",
        "least_pause",
        "outdoor_cutoff",
        "small_rooms_wait",
        "valves_not_known",
        "valves_too_closed",
        "vt_not_calling",
    },
}


def test_the_codes_others_read_are_never_renamed() -> None:
    binary = SOURCE["entity"]["binary_sensor"]
    for (sensor, attribute), codes in CODES_PROMISED.items():
        assert codes == _values(binary[sensor], attribute), sensor


def test_every_icon_belongs_to_an_entity() -> None:
    """An icon under a key no entity has would silently never show."""
    import json
    from pathlib import Path

    path = Path(__file__).parent.parent / "custom_components/vtherm_smart_boiler/icons.json"
    icons = json.loads(path.read_text())
    for domain, keys in icons["entity"].items():
        assert set(keys) <= set(SOURCE["entity"][domain]), domain


def test_no_text_names_another_plugin() -> None:
    """I14.9 (N15): the plugin's texts name no other plugin — SmartPI, Auto-TPI — in any
    language: what another plugin does is its own documentation's."""
    for language, texts in (("en", SOURCE), ("pl", _texts("pl.json"))):
        found = [path for path, text in _strings(texts) if "SmartPI" in text or "Auto-TPI" in text]
        assert found == [], language


def _strings(texts: object, path: str = "") -> list[tuple[str, str]]:
    """Every text in a translation file, with its path."""
    if isinstance(texts, dict):
        return [found for key, value in texts.items() for found in _strings(value, f"{path}/{key}")]
    return [(path, texts)] if isinstance(texts, str) else []


def test_x6_texts_are_translated() -> None:
    """X6: the thermostat-terminals question's errors and notice, the wall thermostat's
    attributes and issues, and the lowest water temperature's sensor and issues — every coded
    value with its text, every issue with the placeholders the code fills in."""
    from custom_components.vtherm_smart_boiler.control_config import ThermostatKind
    from custom_components.vtherm_smart_boiler.core.lowest_water import (
        EstimateGap,
        SetpointSource,
        SuggestionState,
        WallWarning,
    )

    assert set(SOURCE["selector"]["thermostat_kind"]["options"]) == {
        k.value
        for k in ThermostatKind
        if k is not ThermostatKind.NONE  # stand-alone's (I14.5)
    }
    for key in ("thermostat_kind_missing", "thermostat_kind_contradicts_topology"):
        assert SOURCE["options"]["error"][key], key
    kind = SOURCE["issues"]["thermostat_kind_missing"]
    assert kind["title"]
    assert not PLACEHOLDER.findall(kind["description"])
    switch = SOURCE["entity"]["binary_sensor"]["control"]
    assert switch["state_attributes"]["wall_thermostat_setpoint"]["name"]
    assert _values(switch, "wall_thermostat_warning") == {w.value for w in WallWarning}
    wall = SOURCE["issues"]["wall_thermostat_fallback"]
    assert set(PLACEHOLDER.findall(wall["description"])) == {"value", "limit"}
    unknown = SOURCE["issues"]["wall_thermostat_fallback_unknown"]
    assert not PLACEHOLDER.findall(unknown["description"])
    sensor = SOURCE["entity"]["sensor"]["lowest_water_suggestion"]
    # I20.6: named in the makers' term (Vaillant's "minimum flow temperature"); its key and
    # entity ID stay.
    assert sensor["name"] == "Minimum flow temperature for mild weather"
    polish = _texts("pl.json")["entity"]["sensor"]["lowest_water_suggestion"]["name"]
    assert polish == "Minimalna temperatura zasilania na łagodne dni"
    feature = SOURCE["entity"]["sensor"]["features"]["state_attributes"]
    assert feature["lowest_water_suggestion"]["name"] == sensor["name"]
    assert _values(sensor, "state") == {s.value for s in SuggestionState}
    assert _values(sensor, "source") == {s.value for s in SetpointSource}
    assert _values(sensor, "estimate_gap") == {g.value for g in EstimateGap}
    placeholders = {"days", "short", "burns", "reference", "limit", "value"}
    for key in ("lowest_water_suggestion", "lowest_water_suggestion_boiler"):
        issue = SOURCE["issues"][key]
        assert issue["title"], key
        assert set(PLACEHOLDER.findall(issue["description"])) == placeholders, key
    # I15.5: the gateway's or topic's risk stays in the form; the repeat every 30 s is the user
    # guide's (5.1).
    interface = SOURCE["options"]["step"]["interface"]["data_description"]  # I8 (decision D2)
    assert "another one would get the plugin's commands" in interface["gateway_id"]
    assert "its commands go nowhere" in interface["mqtt_top"]
    assert "its commands go nowhere" in interface["mqtt_node"]
    labels = SOURCE["options"]["step"]["control_curve"]["data"]
    assert labels["hard_min"] == "Lowest water temperature"  # the carry-over from X5
    circuit = SOURCE["options"]["step"]["circuit"]["data"]  # I8 (F2): the curve's merged in
    assert circuit["max_flow"] == "Highest water temperature"
    flat = flatten(SOURCE)
    assert not [key for key, text in flat.items() if "flow setpoint" in text and "hard_" in key]


def test_x7_texts_are_translated() -> None:
    """X7: an entity removed (P-19), VT without feature managers naming the first version that
    loads them and the one tested (P-60), and the zone value's public name (P-61) — each issue
    with the placeholders the code fills in; I12: the blockers of VT's central boiler say what
    to do in VT."""
    from custom_components.vtherm_smart_boiler import REMOVED_ISSUE
    from custom_components.vtherm_smart_boiler.feature_manager import UNSUPPORTED_ISSUE
    from custom_components.vtherm_smart_boiler.vtherm_link import VT_TESTED

    removed = SOURCE["issues"][REMOVED_ISSUE]
    assert removed["title"]
    assert set(PLACEHOLDER.findall(removed["description"])) == {"field", "entity"}
    unsupported = SOURCE["issues"][UNSUPPORTED_ISSUE]["description"]
    assert set(PLACEHOLDER.findall(unsupported)) == {"version"}
    assert f"VT {VT_TESTED}" in unsupported
    exceptions = SOURCE["exceptions"]
    assert "input_boolean.turn_on" in exceptions["blocked_vt_central_boiler_not_set"]["message"]
    assert "two controllers" in exceptions["blocked_vt_command_not_helper"]["message"]
    assert "reload VT once" in exceptions["blocked_vt_central_boiler_unknown"]["message"]
    assert "blocked_vt_central_boiler_active" not in exceptions
    relay = SOURCE["issues"]["vt_command_not_helper"]["description"]
    assert "If {entity} is the boiler's relay, pick it as the relay" in relay
    flat = flatten(SOURCE)
    assert not [key for key, text in flat.items() if "hot-water and emitter" in text]


def test_x8_texts_are_translated() -> None:
    """X8: the relay path's options, blockers, alarms, attributes and issues — every coded value
    with its text, every issue with the placeholders the code fills in; the relay's own settings
    say a Shelly's timer on a repeated "on" is not documented (Q3.10)."""
    from custom_components.vtherm_smart_boiler.control import (
        RELAY_IGNORED_ISSUE,
        RELAY_NOT_TAKING_ISSUE,
        RELAY_RESTS_OFF_ISSUE,
        RELAY_UNREACHABLE_ISSUE,
    )
    from custom_components.vtherm_smart_boiler.control_config import WritePath
    from custom_components.vtherm_smart_boiler.core.relay import (
        HeatEvidence,
        RelayCheck,
        RelayPowerOn,
        RelayReports,
        RelayRest,
        RelayTimer,
    )

    selectors = SOURCE["selector"]
    assert set(selectors["write_path"]["options"]) == {"none"} | {p.value for p in WritePath}
    for key, kind in (
        ("relay_reports_state", RelayReports),
        ("relay_power_on_state", RelayPowerOn),
        ("relay_off_timer", RelayTimer),
        ("relay_rest_state", RelayRest),
    ):
        assert set(selectors[key]["options"]) == {k.value for k in kind}, key
    state = SOURCE["entity"]["sensor"]["control_state"]
    assert _values(state, "relay_state") == {"on", "off", "other", "unreachable"}
    assert _values(state, "relay_check") == {c.value for c in RelayCheck}
    assert _values(state, "boiler_heats") == {h.value for h in HeatEvidence}
    switch = SOURCE["entity"]["binary_sensor"]["control"]
    assert _values(switch, "confirmation") == {
        "controlled_without_confirmation",
        "without_heat_confirmation",
    }
    for value in RelayPowerOn:
        issue = SOURCE["issues"][f"{RELAY_UNREACHABLE_ISSUE}_{value.value}"]
        assert issue["title"]
        assert set(PLACEHOLDER.findall(issue["description"])) == {"relay"}
    for key in (RELAY_IGNORED_ISSUE, f"{RELAY_IGNORED_ISSUE}_off"):
        assert set(PLACEHOLDER.findall(SOURCE["issues"][key]["description"])) == {"relay"}
    off = SOURCE["issues"][f"{RELAY_IGNORED_ISSUE}_off"]["description"]
    assert "the relay does not switch off" in off
    # Decision 6 of 0.2.3 (SB-06): the relay that stopped taking commands in the session.
    for key in (RELAY_NOT_TAKING_ISSUE, f"{RELAY_NOT_TAKING_ISSUE}_off"):
        assert set(PLACEHOLDER.findall(SOURCE["issues"][key]["description"])) == {"relay"}
    assert "the house is not heated" in SOURCE["issues"][RELAY_NOT_TAKING_ISSUE]["description"]
    stuck = SOURCE["issues"][f"{RELAY_NOT_TAKING_ISSUE}_off"]["description"]
    assert "the relay does not switch off" in stuck
    rests = SOURCE["issues"][RELAY_RESTS_OFF_ISSUE]
    assert set(PLACEHOLDER.findall(rests["description"])) == {"zones"}
    for key in (
        "control_latched_relay_off",
        "control_latched_relay_on",
        "control_latched_relay_heating_off_ignored",
        "control_latched_relay_heating_on_ignored",
        "control_latched_relay_off_not_taken",
    ):
        issue = SOURCE["issues"][key]
        assert issue["title"], key
        assert set(PLACEHOLDER.findall(latch_text(SOURCE["issues"], key))) == {"relay"}, key
    step = SOURCE["options"]["step"]
    timer = step["control_relay"]["data_description"]["relay_off_timer"]
    # I15.5: the timer names a Shelly's; that a repeated "on" may not restart it is the user
    # guide's (5.4, 12.10).
    assert "Shelly" in timer
    assert "control_relay_from_vt" not in step  # I12: no moving over from VT's central boiler
    assert SOURCE["options"]["error"]["relay_off_timer_min_missing"]
    assert "blocked_boiler_not_flow_setpoint" not in SOURCE["exceptions"]
    for panel in (SOURCE["config"]["step"]["gas_power"], step["gas_power"]):
        assert panel["data"]["boiler_power"]  # I15.4: with the gas, the power


def test_y1_texts_are_translated() -> None:
    """Y1: the notifications, the hand-back issues and every latch cause's issue, each with the
    placeholders the code fills in; the reasons an alarm cannot be judged; the fault signals and
    the "add water" threshold with their risks; the words the plan asks for — "there is a risk
    of a leak", never "likely"; the safety valve's rating read on the valve."""
    from custom_components.vtherm_smart_boiler.core.alarms import HOT_WATER_UNKNOWN, NO_ZONE_DATA
    from custom_components.vtherm_smart_boiler.core.controller import ControlMode

    issues = SOURCE["issues"]
    for key, placeholders in (
        ("add_water", {"value", "threshold"}),
        ("pressure_high", {"value", "limit"}),
        ("flue_gas_high", {"value", "limit"}),
        ("pressure_falling", {"change"}),
        ("boiler_fault", {"entity"}),
        ("hand_back_boiler_link_lost", set()),
        ("hand_back_control_error", set()),
        ("reactions_removed", {"alarms"}),
    ):
        issue = issues[key]
        assert issue["title"], key
        assert set(PLACEHOLDER.findall(issue["description"])) == placeholders, key
    falling = issues["pressure_falling"]["description"]
    assert "there is a risk of a leak" in falling
    assert "likely" not in falling
    assert (
        "read on the valve"
        in SOURCE["config"]["step"]["faults"]["data_description"]["pressure_high_alarm"]
    )
    binary = SOURCE["entity"]["binary_sensor"]
    for kind in ("pressure_low", "pressure_high", "flue_gas_high", "frequent_starts"):
        assert {"held", "unknown_input"} <= _values(binary[f"alarm_{kind}"], "reason"), kind
    assert HOT_WATER_UNKNOWN in _values(binary["alarm_low_flow"], "reason")
    assert NO_ZONE_DATA in _values(binary["alarm_hysteresis_drift"], "reason")
    assert SOURCE["entity"]["sensor"]["control_state"]["state"][ControlMode.BOILER_FAULT.value]
    switch = SOURCE["entity"]["binary_sensor"]["control"]
    assert _values(switch, "blocked_by") == {"boiler_link_lost"}
    for flow in ("config", "options"):
        steps = SOURCE[flow]["step"]
        faults = steps["faults"]  # I15.4: the faults and the pressure's limits together
        for key in ("low_pressure_fault", "boiler_lockout", "fault_indication"):
            assert faults["data"][key], key
        # I15.5: each says what it does to heating — the two faults stop it, the indication not.
        for key in ("low_pressure_fault", "boiler_lockout"):
            assert "switch heating off" in faults["data_description"][key], key
            assert "stops heating for nothing" in faults["data_description"][key], key
        assert "stops nothing" in faults["data_description"]["fault_indication"]
        assert "Empty by default" in faults["data_description"]["add_water_below"]
        assert "pressure_low_warning" not in faults["data"]


def test_y2_texts_are_translated() -> None:
    """Y2: the gas meter's text says that gas used with the burner off is shown apart and that
    gas used while it runs counts as heating (S-31); the attributes that show it and the days
    under control the diagnosis counts (P-96, I15.3) have their names, in every language."""
    for flow in ("config", "options"):
        text = SOURCE[flow]["step"]["gas_power"]["data_description"]["gas_meter"]  # I15.4
        assert "while the burner is off" in text
        assert "is shown apart" in text
        assert "counts as heating" in text
    sensors = SOURCE["entity"]["sensor"]
    assert sensors["gas_per_degree_day"]["state_attributes"]["other_gas"]["name"]
    assert sensors["verdict"]["state_attributes"]["days_under_control"]["name"]
    for language in LANGUAGES:
        other = json.loads((TRANSLATIONS / language).read_text(encoding="utf-8"))
        names = other["entity"]["sensor"]
        assert names["gas_per_degree_day"]["state_attributes"]["other_gas"]["name"], language
        assert names["verdict"]["state_attributes"]["days_under_control"]["name"], language


def test_y3_texts_are_translated() -> None:
    """Y3: the heating threshold's sensor with its attributes and the source of each value
    (P-90); the diagnosis's reasons and what the load check lacks (S-32, S-17, S-43); the
    two reset buttons; the installation's issues with the circuits they name (P-94); the
    building values' sources (P-92) — in every language."""
    from custom_components.vtherm_smart_boiler.core.diagnosis import (
        Diagnosis,
        LoadMissing,
        ReasonCode,
    )
    from custom_components.vtherm_smart_boiler.core.parameters import Source

    for language in ("en.json", *LANGUAGES):
        texts = json.loads((TRANSLATIONS / language).read_text(encoding="utf-8"))
        sensors = texts["entity"]["sensor"]
        threshold = sensors["heating_threshold"]
        assert threshold["name"], language
        # I14.11: measured only — no value entered beside it, no mismatch.
        for attribute in ("source", "confidence", "measured", "measured_confidence"):
            assert threshold["state_attributes"][attribute]["name"], (language, attribute)
        sources = {s.value for s in Source} | {"early"}  # W34: an early value, shown only
        assert _values(threshold, "source") == sources, language
        assert _values(sensors["loss_coefficient"], "source") == sources, language
        # W34: the early value's attributes, the two undo buttons and the refusal of an undo.
        for sensor in (threshold, sensors["loss_coefficient"]):
            for attribute in (
                "heating_days",
                "heating_days_needed",
                "outdoor_spread",
                "outdoor_spread_needed",
                "waits_for",
                "accuracy",
                "likely_range",
                "reset_at",
                "reset_days_before",
                "reset_days_since",
            ):
                assert sensor["state_attributes"][attribute]["name"], (language, attribute)
            assert _values(sensor, "waits_for") == {"days", "spread", "accuracy"}, language
        for key in ("restore_heating_threshold", "restore_loss_coefficient"):
            assert texts["entity"]["button"][key]["name"], (language, key)
        assert texts["exceptions"]["building_nothing_to_restore"]["message"], language
        diagnosis = sensors["verdict"]  # I15.3: the verdict's entity, the boiler diagnosis now
        assert set(diagnosis["state"]) == {d.value for d in Diagnosis}, language
        codes = {ReasonCode.CHECKS_MADE.value, ReasonCode.NO_BURNER_SIGNAL.value}
        assert codes <= _values(diagnosis, "reasons"), language
        assert _values(diagnosis, "detail") == {lacks.value for lacks in LoadMissing}, language
        for key in ("reset_heating_threshold", "reset_loss_coefficient"):
            assert texts["entity"]["button"][key]["name"], (language, key)
        for key in (
            "installation_underfloor_without_max_flow",
            "installation_underfloor_not_answered",
        ):
            issue = texts["issues"][key]
            assert issue["title"], (language, key)
            assert set(PLACEHOLDER.findall(issue["description"])) == {"circuits"}, key
        # Review of I24, finding 1: one issue per circuit without rooms, named in its title.
        empty = texts["issues"]["installation_empty_circuit"]
        assert set(PLACEHOLDER.findall(empty["title"])) == {"circuit"}, language
        assert set(PLACEHOLDER.findall(empty["description"])) == {"circuit"}, language
    # PB-75: no version or file the user does not have, no nested parentheses (the detail is
    # shown inside parentheses after the reason).
    for language in ALL_LANGUAGES:
        texts = _texts(language)["entity"]["sensor"]["verdict"]["state_attributes"]
        for text in texts["detail"]["state"].values():
            assert not re.search(r"\d+\.\d+|PLAN|\(|\)", text), (language, text)
    buttons = SOURCE["entity"]["button"]
    assert buttons["reset_heating_threshold"]["name"] == "Reset measured heating threshold"
    assert buttons["reset_loss_coefficient"]["name"] == "Reset measured heat loss"
    for flow in ("config", "options"):
        # I14.11 (the owner's note 8): no Building section; the curve as boiler makers set it.
        assert "building" not in SOURCE[flow]["step"]
        curve = SOURCE[flow]["step"]["control_curve"]["data"]
        assert not set(curve) & {"design_outdoor", "design_flow", "room", "exponent", "offset"}
        assert "fallback_setpoint" not in curve
        # I14.12 (the owner's decision 1): the curve's slope and shift, the ramp and the
        # decision interval are the Boiler page's — no settings form asks them; VT's two
        # thresholds are picked beside its helper.
        assert not set(curve) & {"slope", "shift"}
        behaviour = SOURCE[flow]["step"]["control_behaviour"]["data"]
        assert not set(behaviour) & {"ramp_k_per_min", "decision_interval_min"}
        assert {"vt_device_threshold_entity", "vt_power_threshold_entity"} <= set(behaviour)
        # I14.14: the days of data for the diagnosis have no field (I15.4: no monitor step).
        assert "monitoring_days" not in SOURCE[flow]["step"]["faults"]["data"]


def test_the_diagnosis_says_nothing_on_control() -> None:
    """I15.3 (decision 10): the boiler diagnosis's texts are the boiler's own condition — no
    word on enabling control, no source code (the sources stay in the documentation), no
    "verdict" left in any text; the control switch has no verdict attribute — in every
    language."""
    sources = re.compile(r"HEM-VAL|EST/GASTEC|Butcher|Bennett|Elwell|BNL|SAP 10|\(\d{4}\)")
    for language in ALL_LANGUAGES:
        texts = _texts(language)
        diagnosis = texts["entity"]["sensor"]["verdict"]
        assert diagnosis["name"] in ("Diagnosis", "Diagnoza"), language  # "Boiler …" by device
        shown = [
            *diagnosis["state"].values(),
            *diagnosis["state_attributes"]["reasons"]["state"].values(),
            *diagnosis["state_attributes"]["detail"]["state"].values(),
        ]
        for text in shown:
            assert not sources.search(text), (language, text)
            assert "enabl" not in text.lower(), (language, text)
            assert "włącz" not in text.lower(), (language, text)
        assert "changed_by_control" not in diagnosis["state_attributes"], language
        assert "verdict" not in texts["entity"]["binary_sensor"]["control"]["state_attributes"]
        flat = json.dumps(texts, ensure_ascii=False).lower()
        assert "verdict" not in flat.replace('"verdict', "").replace("verdict_", ""), language
        assert "werdykt" not in flat, language


# --- P-76: the reverse key parity ---------------------------------------------------------------

PACKAGE = TRANSLATIONS.parent


def _module_constants() -> dict[str, str]:
    """Every module-level string constant of the package, by name (a name bound to two values
    is left out)."""
    import ast

    found: dict[str, str] = {}
    clashes: set[str] = set()
    for path in PACKAGE.rglob("*.py"):
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            targets = [node.target] if isinstance(node, ast.AnnAssign) else []
            if isinstance(node, ast.Assign):
                targets = node.targets
            value = getattr(node, "value", None)
            if not (isinstance(value, ast.Constant) and isinstance(value.value, str)):
                continue
            for target in targets:
                if isinstance(target, ast.Name):
                    if found.get(target.id, value.value) != value.value:
                        clashes.add(target.id)
                    found[target.id] = value.value
    return {name: value for name, value in found.items() if name not in clashes}


def _code_mentions() -> tuple[set[str], list[re.Pattern[str]]]:
    """What the package's code can name a translation key with: every string constant, every
    value of its enums, and every f-string as a pattern — its names resolved to the package's
    constants, anything else any text (an f-string of fewer than three letters of its own is
    left out: it could match anything)."""
    import ast
    import enum
    import importlib
    import inspect

    constants = _module_constants()
    literals: set[str] = {"true", "false"}  # a bool shown as its state's key
    patterns: list[re.Pattern[str]] = []
    for path in PACKAGE.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                literals.add(node.value)
            elif isinstance(node, ast.JoinedStr):
                parts: list[str] = []
                own = 0
                for value in node.values:
                    if isinstance(value, ast.Constant):
                        parts.append(re.escape(str(value.value)))
                        own += len(str(value.value))
                    elif (
                        isinstance(value, ast.FormattedValue)
                        and isinstance(value.value, ast.Name)
                        and value.value.id in constants
                    ):
                        parts.append(re.escape(constants[value.value.id]))
                        own += len(constants[value.value.id])
                    else:
                        parts.append(".+")
                if own >= 3:
                    patterns.append(re.compile("^" + "".join(parts) + "$"))
        module = ".".join(path.relative_to(PACKAGE.parents[1]).with_suffix("").parts)
        loaded = importlib.import_module(module.removesuffix(".__init__"))
        for _name, member in inspect.getmembers(loaded, inspect.isclass):
            if issubclass(member, enum.StrEnum) and member.__module__ == loaded.__name__:
                literals.update(item.value for item in member)
    return literals, patterns


def _mentioned(code: str, literals: set[str], patterns: list[re.Pattern[str]]) -> bool:
    return code in literals or any(pattern.match(code) for pattern in patterns)


def _flow_fields() -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """The fields of every step's form, built at both levels of detail and for each write path,
    and the options each translated selector offers."""
    from custom_components.vtherm_smart_boiler import config_flow as flow

    circuits = {"circuits": [{"id": "main", "max_flow": 45}, {"id": "second"}]}
    signals = {"signals": dict.fromkeys(flow.SIGNAL_FIELDS, "sensor.x"), "weather": "weather.x"}
    controls = [
        {
            "write_path": "opentherm_gw",
            "topology": "gateway_with_thermostat",
            "thermostat_kind": "opentherm",
        },
        {"write_path": "otgw_mqtt", "topology": "gateway_standalone"},
        {"write_path": "entity", "topology": "virtual", "hand_back": "value"},
        {"write_path": "entity", "topology": "virtual", "hand_back": "switch"},
        {"write_path": "relay"},
    ]
    fields: dict[str, set[str]] = {}
    selectors: dict[str, set[str]] = {}
    for level in ("simple", "advanced"):
        for control in controls:
            relay = control["write_path"] == "relay"
            boiler = {
                "class": "on_off" if relay else "flow_setpoint",
                # I6.1: the panels — every mode a connection offers, and every field shown;
                # I6.2: the connection whose path the control section takes.
                "connection": {"entity": "other_entity"}.get(
                    control["write_path"], control["write_path"]
                ),
                "heat_source": "gas",
                "type": "combi",
            }
            options = {"level": level, **circuits, **signals, "boiler": boiler}
            options["control"] = control
            schemas = {
                "connection": flow.connection_schema(options),
                "mode": flow.mode_schema(options, control_on=False),  # I11.1
                "name": flow.user_schema({}),
                "level": flow.level_schema(options),
                **{panel: flow.panel_schema(options, panel) for panel in flow.PANELS},
                "circuit": flow.circuit_schema(options, {}, removable=True),
                "control": flow.control_schema(options),
                "control_entity": flow.control_entity_schema(options),
                "interface": _interface_schemas(flow),
                "control_curve": flow.control_curve_schema(options),
                "control_behaviour": flow.control_behaviour_schema(options),
                "control_alarms": flow.control_alarms_schema(options),
                "confirm_blocking": flow.confirm_blocking_schema(),
                "control_relay": flow.control_relay_schema(options),
            }
            for step, schema in schemas.items():
                for marker, validator in schema.schema.items():
                    fields.setdefault(step, set()).add(str(marker))
                    config = getattr(validator, "config", {})
                    key = config.get("translation_key")
                    if key:
                        offered = config["options"]
                        values = {o["value"] if isinstance(o, dict) else o for o in offered}
                        selectors.setdefault(key, set()).update(values)
    # I8 (decision B7): the write path, asked only for an entry made before the connection
    # question — the paths of a flow-setpoint boiler, and the relay of an on/off one.
    for boiler_class in ("flow_setpoint", "on_off"):
        schema = flow.control_schema({"boiler": {"class": boiler_class}})
        for marker, validator in schema.schema.items():
            fields.setdefault("control", set()).add(str(marker))
            config = getattr(validator, "config", {})
            if config.get("translation_key"):
                selectors.setdefault(config["translation_key"], set()).update(config["options"])
    # The repair of a floor's water offers to leave it as it is, first (the owner, 2026-12-27).
    from custom_components.vtherm_smart_boiler.repairs import circuit_water_schema

    for validator in circuit_water_schema({"floor_choice"}, {}).schema.values():
        config = validator.config
        selectors.setdefault(config["translation_key"], set()).update(config["options"])
    # I8 (decision F2): the circuit's fields an answer reveals — a fixed valve's temperature, a
    # mixed circuit's own flow sensor and, read by it, the too-hot alarm.
    advanced = {"level": "advanced"}
    fixed = {"control": "passive_fixed", "flow_entity": "sensor.x", "zones": ["climate.a"]}
    fields["circuit"] |= {str(m) for m in flow.circuit_schema(advanced, {}, fixed).schema}
    # I8 (decision F3): a circuit run by other automation's request and need; W61: asking by its
    # entity, whether it has its own way for the water, and the entity that says it is open.
    other = {"control": "separate"}
    fields["circuit"] |= {str(m) for m in flow.circuit_schema(advanced, {}, other).schema}
    ticked = {**other, "request_entity": "switch.x", "own_way": True}
    fields["circuit"] |= {str(m) for m in flow.circuit_schema(advanced, {}, ticked).schema}
    # W61: the guard of open valves switched on, where the running VT asks a decider and a room
    # has a relay (its opening time).
    from custom_components.vtherm_smart_boiler.core.valve_guard import Opening
    from custom_components.vtherm_smart_boiler.vtherm_link import RoomOpenings

    full = {
        "boiler": {"connection": "opentherm_gw", "class": "flow_setpoint", "control_mode": "full"},
        "control": {"write_path": "opentherm_gw", "topology": "gateway_standalone"},
    }
    relay_room = RoomOpenings("climate.a", True, (Opening("switch.x", relay=True, on=True),), 100.0)
    # W4: and, at the advanced level, the least pause after heating switched on (its length). W9:
    # and the last valves held open, with a VT that lets them be held and a room whose valve it
    # regulates. (W67: the rooms too small to heat alone, and the rooms that ignore the limits near
    # freezing, are the tab "Rooms and limits"'s, not this form's.)
    regulated_room = RoomOpenings("climate.b", True, regulated=True)
    guarded = flow.mode_schema(
        {**full, "level": "advanced"},
        None,
        {"valve_guard": True, "least_pause": True},
        flow.GuardView(offered=True, holds_valves=True, rooms=(relay_room, regulated_room)),
    )
    fields["mode"] |= {str(m) for m in guarded.schema}
    # W67: the tab "Rooms and limits", both its fields, where VT names rooms to offer.
    fields["room_limits"] = {
        str(m)
        for m in flow.room_limits_schema(
            {**full, "level": "advanced"},
            flow.GuardView(offered=True, holds_valves=True, rooms=(relay_room, regulated_room)),
        ).schema
    }
    # W9: the guard's field is a choice of two words, its own selector.
    for validator in guarded.schema.values():
        config = getattr(validator, "config", {})
        if config.get("translation_key"):
            selectors.setdefault(config["translation_key"], set()).update(config["options"])
    # I28.1: a mixing valve the plugin runs — a fixed water through a controller's target, a
    # curve through a valve's position, a floor on it with its safety limiter.
    for mixing in (
        {"control": "mixing_valve", "mixing_target": "fixed", "mixing_drive": "target"},
        {
            "control": "mixing_valve",
            "mixing_target": "curve",
            "mixing_drive": "position",
            "zones": ["climate.a"],
            "underfloor": ["climate.a"],
        },
    ):
        fields["circuit"] |= {str(m) for m in flow.circuit_schema(advanced, {}, mixing).schema}
        schema = flow.circuit_schema(advanced, {}, mixing)
        for validator in schema.schema.values():
            config = getattr(validator, "config", {})
            if config.get("translation_key"):
                selectors.setdefault(config["translation_key"], set()).update(config["options"])
    # W32: a circuit's own water — each kind's question and the answers it reveals: a straight
    # circuit's, and its floor rooms' beside others, a fixed water's temperature; a fixed valve's;
    # a circuit run by other automation first its mixer, then its water and, behind a mixer, the
    # excess of the boiler's water.
    water = {"control": "unmixed_shared", "zones": ["climate.a", "climate.b"]}
    floors = {**water, "underfloor": ["climate.a"], "floor_choice": "fixed"}
    for answers in (
        {**water, "water_choice": "fixed"},
        floors,
        {"control": "passive_fixed", "water_choice": "own_curve"},
        {"control": "separate", "has_mixer": "yes", "water_choice": "fixed"},
        {"control": "separate", "has_mixer": "no", "water_choice": "own_curve"},
    ):
        schema = flow.circuit_schema(advanced, {}, answers)
        fields["circuit"] |= {str(m) for m in schema.schema}
        for validator in schema.schema.values():
            config = getattr(validator, "config", {})
            if config.get("translation_key"):
                selectors.setdefault(config["translation_key"], set()).update(config["options"])
    # W55: the part "Boiler water temperature" asks the fall's rate where a circuit has water of
    # its own beside the main curve's (assumed: the schema reads the stored circuits).
    own_water = {
        "circuits": [
            {"id": "main", "control": "unmixed_shared", "water_choice": "main_curve"},
            {
                "id": "floor",
                "control": "unmixed_shared",
                "unmixed_underfloor": "yes",
                "max_flow": 40,
                "water_choice": "fixed",
                "water_temperature": 30,
            },
        ]
    }
    fields.setdefault("control_curve", set()).update(
        str(m)
        for m in flow.control_curve_schema(
            advanced | own_water | {"control": {"write_path": "opentherm_gw"}}
        ).schema
    )
    # Step 10: a circuit the boiler mixes itself, by what sets it — on EMS-ESP once the user says
    # that no control unit of the boiler runs it.
    through = {"control": "through_boiler", "boiler_controls_circuit": "no"}
    for connection in ("esphome", "ems_esp"):
        boiler = {"connection": connection, "control_mode": "full", "class": "flow_setpoint"}
        by = advanced | {"boiler": boiler, "control": {"write_path": "entity"}}
        schema = flow.circuit_schema(by, {}, through)
        fields["circuit"] |= {str(m) for m in schema.schema}
        for validator in schema.schema.values():
            config = getattr(validator, "config", {})
            if config.get("translation_key"):
                selectors.setdefault(config["translation_key"], set()).update(config["options"])
    # I8.8c: the zones' own devices, where VT's lists offer any.
    offered = flow.circuit_schema(advanced, {}, other, devices={"switch.x": "climate.a"})
    fields["circuit"] |= {str(m) for m in offered.schema}
    # I14.8: VT's thermostats left out of its boiler, where there are any to offer.
    outside = flow.circuit_schema(advanced, {}, other, outside=["climate.stairs"])
    fields["circuit"] |= {str(m) for m in outside.schema}
    # I8 (decision E1): the gas rates, asked with the modulation and no gas meter; I14.7: with
    # gas use switched on, beside the gas meter.
    no_meter = {k: v for k, v in signals["signals"].items() if k != "gas_meter"}
    rates = {"level": "advanced", "signals": no_meter}
    gas = flow.panel_schema(rates, flow.GAS_POWER, None, {"gas_use": True})
    fields[flow.GAS_POWER] |= {str(m) for m in gas.schema}
    # I15.4: each circuit's too-hot alarm in "Faults and safety", the most circuits there are.
    for panel, schema in _panel_schemas(flow).items():
        fields[panel] |= {str(m) for m in schema.schema}
    # I6.2: ESPHome's safe-start tick, asked on the writable-entity step for ESPHome only.
    esphome = {"boiler": {"connection": "esphome"}, "control": {"write_path": "entity"}}
    fields["control_entity"] |= {str(m) for m in flow.control_entity_schema(esphome).schema}
    # I8 (decision H1): what an answer reveals — each hand-back method's own fields, the
    # heating switch's write type; the relay's timer length, its repeat interval, and "boiler
    # heats above" with the boiler's power mapped.
    for method in ("value", "switch", "timeout"):
        answers = {"hand_back": method, "ch_entity": "switch.x"}
        schema = flow.control_entity_schema(options, answers)
        fields["control_entity"] |= {str(m) for m in schema.schema}
    powered = options | {"signals": {"boiler_power": "sensor.x"}}
    relay = flow.control_relay_schema(powered, {"relay_off_timer": "minutes"})
    fields["control_relay"] |= {str(m) for m in relay.schema}
    # I6.2: the signals step reads its hint for the connection into its description — T5: the
    # one the connection's device file names, as each of its names below.
    # T3: the names and hints the shipped device files name (``device_templates/``).
    from custom_components.vtherm_smart_boiler.core.device_template import text_keys
    from custom_components.vtherm_smart_boiler.device_template_loader import load_templates

    for template in load_templates().templates:
        for key in text_keys(template):
            _section, name, _options, choice = key.split(".")
            selectors.setdefault(name, set()).add(choice)
    # I15.4: each screen's line of what the plugin sees now, and its words.
    from custom_components.vtherm_smart_boiler import settings_state

    selectors.setdefault(settings_state.STATE_NOW, set()).update(
        ("general", "connection_none", "connection_current", "connection_stale", "heating",
         "hot_water", "faults", "gas_power", "wired_thermostat", "circuit", "control_none",
         "control_off", "control_off_blocked", "control_on", "control_waiting")
    )  # fmt: skip
    selectors.setdefault(settings_state.STATE_WORD, set()).update(
        ("on", "off", "unknown", "charging", "not_charging")
    )
    # I6.3: and the heat source's, where it changes what to pick.
    selectors.setdefault(flow.SOURCE_HINT, set()).update(("electric", "oil"))
    # I7: the menus read what is left, what to fix and what changed into their descriptions;
    # I14.4: what may wait at the setup, and what the setup left for later.
    selectors.setdefault(flow.MENU_STATE, set()).update(
        ("left", "fix", "ready", "ready_later", "changed", "unchanged", "left_since_setup")
    )
    # T4: "Control mode"'s note where the stored mode waits for the connection's device file.
    # W33: the monitor's measured heating threshold, a hint under "Control mode".
    selectors.setdefault(flow.MODE_NOTE, set()).update(
        (flow.WAITS_FOR_DEVICE_FILE, flow.OUTDOOR_CUTOFF_HINT, flow.LIMITS_NO_ROOMS)
    )  # W67: and the tab "Rooms and limits"'s sentence for no rooms now
    selectors[flow.MODE_NOTE] |= _guard_notes(flow)
    return fields, selectors


def _guard_notes(flow: Any) -> set[str]:
    """W61: what the guard's form can name: a house where all of it applies, with VT's activation
    delay short, and with none; and W9's tick, in houses where each of its notes applies."""
    from custom_components.vtherm_smart_boiler.core.valve_guard import Opening
    from custom_components.vtherm_smart_boiler.vtherm_link import RoomOpenings

    options = {
        "boiler": {"connection": "opentherm_gw", "class": "flow_setpoint", "control_mode": "full"}
        | {"bypass": True},
        "control": {"write_path": "opentherm_gw", "topology": "gateway_standalone"},
        "circuits": [{"id": "tank", "control": "separate", "request_entity": "switch.tank"}],
    }
    relay = Opening("switch.x", relay=True, on=True)
    rooms = (
        RoomOpenings("climate.plain", False),
        RoomOpenings("climate.small", True, (Opening("number.y", percent=5.0),), 20.0),
        RoomOpenings("climate.odd", True, (Opening("number.z", percent=5.0),), 100.0, True),
        RoomOpenings("climate.relay", True, (relay,), 100.0, cycle_s=60.0),
    )
    # The opening time that counts is the longer of VT's delay (at most 5 minutes) and the field:
    # VT's the longer (the "vt" note), the field's (the "own" note), and under 2 minutes either
    # way (the short note); VT's delay not told at all.
    cases = ((60.0, 3), (600.0, 3), (60.0, 1), (0.0, 0), (None, 3))
    found: set[str] = set()
    for delay, field in cases:
        answers = {"valve_guard": True, "valve_guard_wait_min": 1, "valve_guard_opening_min": field}
        view = flow.GuardView(offered=True, rooms=rooms, vt_delay_s=delay)
        found |= {key for key, _words in flow.guard_notes(options, answers, view)}
    # W9: no bypass, the signals asked and none given: the alarm cannot come, with either choice.
    bare = {key: value for key, value in options.items() if key != "boiler"} | {
        "boiler": {"connection": "opentherm_gw", "class": "flow_setpoint", "control_mode": "full"},
        "signals": {},
    }
    view = flow.GuardView(offered=True, rooms=rooms, vt_delay_s=None)
    found |= {key for key, _w in flow.guard_notes(bare, {"valve_guard": False}, view)}
    # W9: no flame signal, the limit at "alarm only", and rooms whose valves are never held beside
    # one that may be.
    fitting = RoomOpenings("climate.fitting", True, regulated=True)
    view = flow.GuardView(offered=True, holds_valves=True, rooms=(*rooms, fitting))
    straight = {"id": "main", "control": "unmixed_shared", "unmixed_underfloor": "no"}
    house = bare | {"level": "advanced", "circuits": [straight]}
    answers = {"valve_guard": False, "hold_last_valves": True}
    found |= {key for key, _w in flow.hold_notes(house, answers, view)}
    # W9: one stored on that does nothing now: beside a bypass, and with no room that fits.
    stored_on = house | {"control": bare["control"] | {"hold_last_valves": True}}
    beside_a_bypass = stored_on | {"boiler": options["boiler"]}
    found |= {key for key, _w in flow.hold_notes(beside_a_bypass, {}, view)}
    none_fits = flow.GuardView(offered=True, holds_valves=True, rooms=rooms)
    found |= {key for key, _w in flow.hold_notes(stored_on, {}, none_fits)}
    return found


def _panel_schemas(flow: Any) -> dict[str, Any]:
    """I15.4: the boiler's panels at their fullest — every signal mapped at the advanced level,
    a boiler that burns gas, heats hot water and condenses, with a thermostat wired to it, and
    four circuits that each have a maximum and a flow reading."""
    options = {
        "level": "advanced",
        "signals": dict.fromkeys(flow.SIGNAL_FIELDS, "sensor.x"),
        "boiler": {"connection": "relay", "heat_source": "gas", "type": "combi", "gas_use": True},
        "circuits": [{"id": f"c{n}", "max_flow": 45} for n in range(4)],
    }
    return {panel: flow.panel_schema(options, panel) for panel in flow.PANELS}


def _interface_schemas(flow: Any) -> Any:
    """I8 (decision D2): the "Boiler interface" form at its fullest — a gateway with a
    thermostat among two gateways set up, and both MQTT connections' topics."""
    gateway = {
        "boiler": {"connection": "opentherm_gw", "control_mode": "full"},
        "control": {"topology": "gateway_with_thermostat"},
    }
    fields: dict[Any, Any] = {}
    for options, gateways in (
        (gateway, ["gw1", "gw2"]),
        ({"boiler": {"connection": "other_entity", "control_mode": "full"}}, []),  # virtual too
        ({"boiler": {"connection": "otgw_mqtt"}}, []),
        ({"boiler": {"connection": "ems_esp"}}, []),
    ):
        fields.update(flow.interface_schema(options, None, gateways).schema)
    return vol.Schema(fields)


def _unused_keys(texts: dict) -> list[str]:
    from custom_components.vtherm_smart_boiler.config_flow import (
        SmartBoilerConfigFlow,
        SmartBoilerOptionsFlow,
    )

    literals, patterns = _code_mentions()
    fields, selectors = _flow_fields()
    actions = _described_actions()
    flows = {"config": SmartBoilerConfigFlow, "options": SmartBoilerOptionsFlow}
    unused: list[str] = []
    for key in flatten(texts):
        parts = key.split(".")
        section = parts[0]
        if section in flows and parts[1] == "step":
            step, part = parts[2], parts[3]
            no_step = not hasattr(flows[section], f"async_step_{step}")
            no_field = part in ("data", "data_description") and parts[4] not in fields.get(step, ())
            # W67: the label of the stored exception list has no form field on purpose: the
            # assistants and the journal name the list by it.
            if (section, step, part, parts[4:5]) == (
                "options",
                "room_limits",
                "data",
                ["valve_guard_frost_kept"],
            ):
                no_field = False
            no_menu = part == "menu_options" and not _mentioned(parts[4], literals, patterns)
            if no_step or no_field or no_menu:
                unused.append(key)
        elif section in flows:
            if not _mentioned(parts[2], literals, patterns):
                unused.append(key)  # an error or abort reason the code never gives
        elif section == "selector":
            if parts[3] not in selectors.get(parts[1], set()):
                unused.append(key)  # a choice no form offers
        elif section == "entity":
            codes = [parts[2]] + [
                p for p in parts[3:] if p not in ("name", "state", "state_attributes")
            ]
            if not all(_mentioned(code, literals, patterns) for code in codes):
                unused.append(key)
        elif section in ("exceptions", "issues", "device"):
            if not _mentioned(parts[1], literals, patterns):
                unused.append(key)
        elif section == "services":
            # I11.2: an action and its fields as ``services.yaml`` describes them.
            described = actions.get(parts[1])
            if described is None or (parts[2] == "fields" and parts[3] not in described):
                unused.append(key)
        else:
            unused.append(key)
    return unused


def _described_actions() -> dict[str, set[str]]:
    """The actions ``services.yaml`` describes, each with its fields."""
    import yaml

    path = (
        Path(__file__).resolve().parents[1] / "custom_components/vtherm_smart_boiler/services.yaml"
    )
    described = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {name: set((spec or {}).get("fields", {})) for name, spec in described.items()}


def test_every_key_is_used() -> None:
    """P-76: the reverse key parity — every text in the English source is one the code can
    show: a step and field of a form built at both levels, a selector's choice a form offers, an
    entity, attribute or state the code names, an error, exception or issue the code raises. A
    text left behind by removed code (the ``frequent_starts`` reaction's, say) fails here."""
    assert _unused_keys(SOURCE) == []


def test_an_unused_key_is_found() -> None:
    """P-76's negative: a text the code cannot show — a field no form has, a selector's choice
    no form offers, an issue, an attribute's state or an error nobody raises — is reported."""
    import copy

    texts = copy.deepcopy(SOURCE)
    texts["options"]["step"]["control_alarms"]["data"]["frequent_starts"] = "Frequent starts"
    texts["options"]["step"]["no_such_step"] = {"title": "Nowhere"}
    texts["selector"]["level"]["options"]["expert"] = "Expert"
    texts["issues"]["never_raised_issue"] = {"title": "Never"}
    texts["entity"]["sensor"]["verdict"]["state_attributes"]["reasons"]["state"]["xyzzy"] = "X"
    texts["options"]["error"]["never_given_error"] = "Never"
    assert sorted(_unused_keys(texts)) == [
        "entity.sensor.verdict.state_attributes.reasons.state.xyzzy",
        "issues.never_raised_issue.title",
        "options.error.never_given_error",
        "options.step.control_alarms.data.frequent_starts",
        "options.step.no_such_step.title",
        "selector.level.options.expert",
    ]


ALL_LANGUAGES = ("en.json", *LANGUAGES)


def _texts(language: str) -> dict:
    return json.loads((TRANSLATIONS / language).read_text(encoding="utf-8"))


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_coded_lists_have_translated_text(language: str) -> None:
    """P-39: every code the coded lists carry — control's reasons, blockers and latch, the
    diagnosis's reasons — has a text under its entity's ``state_attributes.<name>.state``, each
    list with its ``_text`` attribute named, in every language."""
    from custom_components.vtherm_smart_boiler.control import RUNTIME_BLOCKERS, ControlAlarm
    from custom_components.vtherm_smart_boiler.control_config import CONFIG_BLOCKERS
    from custom_components.vtherm_smart_boiler.core.controller import Reason
    from custom_components.vtherm_smart_boiler.core.diagnosis import ReasonCode
    from custom_components.vtherm_smart_boiler.core.loop import (
        HEATING_OFF_IGNORED,
        HEATING_ON_IGNORED,
        RELAY_OFF_NOT_TAKEN,
    )

    entity = _texts(language)["entity"]
    state = entity["sensor"]["control_state"]
    switch = entity["binary_sensor"]["control"]
    verdict = entity["sensor"]["verdict"]
    blockers = {*CONFIG_BLOCKERS, *RUNTIME_BLOCKERS}
    latches = {ControlAlarm.OUTSIDE_CHANGE.value, ControlAlarm.WRITE_IGNORED.value}
    latches |= {HEATING_OFF_IGNORED, HEATING_ON_IGNORED, RELAY_OFF_NOT_TAKEN}
    assert _values(state, "reasons") == {reason.value for reason in Reason}
    assert _values(state, "blockers") == blockers
    assert _values(switch, "blockers") == blockers
    assert _values(state, "latched_by") == latches
    assert _values(verdict, "reasons") == {code.value for code in ReasonCode}
    for owner, attributes in (
        (state, ("reasons", "blockers", "latched_by")),
        (switch, ("blockers", "blocked_by")),
        (verdict, ("reasons",)),
    ):
        for attribute in attributes:
            assert owner["state_attributes"][f"{attribute}_text"]["name"], attribute
    for texts in (state, switch, verdict):
        for attribute in texts["state_attributes"].values():
            assert all(text.strip() for text in attribute.get("state", {}).values())


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_every_feature_and_missing_input_has_a_text(language: str) -> None:
    """The missing-data rule (Y4): the "Features" sensor names every feature, its statuses and
    both its attributes, and every input a feature can lack has a text — a signal by its field's
    label, a dropped signal with the one that kept its entity."""
    from custom_components.vtherm_smart_boiler.core import signal_check
    from custom_components.vtherm_smart_boiler.core.signal_check import Feature, FeatureStatus
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    texts = _texts(language)
    sensor = texts["entity"]["sensor"]["features"]
    assert sensor["name"]
    attributes = sensor["state_attributes"]
    for feature in Feature:
        assert set(attributes[feature.value]["state"]) == {s.value for s in FeatureStatus}
        assert attributes[f"{feature.value}_missing"]["name"]
        assert attributes[f"{feature.value}_missing_text"]["name"]
    inputs = {
        value
        for name, value in vars(signal_check).items()
        if name.isupper() and isinstance(value, str)
    }
    missing = attributes["missing"]["state"]
    # Every signal a feature can lack: all but the modulation, the wired thermostat's room
    # temperature, the boiler's ignition counts (I14.14: they refine unstable ignition, which
    # runs without them) and hot water's own (I14.20: only shown), which no feature needs alone.
    unneeded = {
        Signal.MODULATION,
        Signal.ROOM_TEMPERATURE,
        Signal.FAILED_IGNITIONS,
        Signal.FLAME_LOSSES,
        Signal.DHW_TEMPERATURE,
        Signal.DHW_SETPOINT,
        Signal.DHW_ENABLED,
        Signal.DHW_HYSTERESIS,
    }
    assert inputs | {s.value for s in Signal if s not in unneeded} <= set(missing)
    # Composed by the plugin with the signals' names: no placeholders (hassfest forbids them in
    # an attribute's states).
    assert missing[signal_check.ENTITY_FOR_TWO_SIGNALS]
    assert missing["unavailable_now"]
    fields = texts["options"]["step"]["heating"]["data"]
    assert missing["flame"] == fields["flame"]  # a signal is named as its field is


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_critical_zone_states_are_translated(language: str) -> None:
    """P-73: the critical zone's own states have their text, and its name the circuit's
    number, as the options show the circuit."""
    from custom_components.vtherm_smart_boiler.core.zones import SelectionStatus

    critical = _texts(language)["entity"]["sensor"]["critical_zone"]
    assert set(critical["state"]) == {s.value for s in SelectionStatus} - {"ok"}
    assert set(PLACEHOLDER.findall(critical["name"])) == {"circuit"}


BLOCKED_NAMING_CIRCUITS = {
    "blocked_circuits_water_not_answered",
    "blocked_circuit_water_incomplete",
    "blocked_underfloor_without_max_flow",
    "blocked_underfloor_not_answered",
    # Step 10: a circuit the boiler mixes itself.
    "blocked_second_circuit_gateway_faulty",
    "blocked_second_circuit_not_settable",
    "blocked_second_circuit_control_unit_not_answered",
    "blocked_second_circuit_control_unit",
    "blocked_second_circuit_two",
    "blocked_second_circuit_entities",
    "blocked_second_circuit_floor_not_answered",
    "blocked_second_circuit_without_max_flow",
}


def test_blocked_switch_messages_count_the_others() -> None:
    """P-74: no raw code in a message — the switch's refusal counts the other blockers, and
    the options' error gives its reason in words. W32 (steps 7 to 10): the reasons that
    concern circuits name them (``circuits``, ``EntryConfig.blocker_circuits``) beside the count;
    every other one still has the count alone."""
    for language in ALL_LANGUAGES:
        exceptions = _texts(language)["exceptions"]
        for key, text in exceptions.items():
            if key.startswith("blocked_"):
                # I14.13: a degree it names is a placeholder in Home Assistant's unit.
                found = set(PLACEHOLDER.findall(text["message"])) - set(TEXT_VALUES)
                # W32: those that name the circuits they concern say them besides the count of
                # the others; every other message says the count alone.
                names = {"count", "circuits"} if key in BLOCKED_NAMING_CIRCUITS else {"count"}
                assert found == names, (language, key)
        assert set(PLACEHOLDER.findall(exceptions["invalid_options"]["message"])) == {
            "reason",
            "subject",
        }


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_entity_names_do_not_repeat_the_device(language: str) -> None:
    """P-104: the device is named after the entry ("Boiler" by default); no entity's name
    starts with it again."""
    names = [
        texts["name"]
        for platform in _texts(language)["entity"].values()
        for texts in platform.values()
    ]
    assert not [name for name in names if name.split()[0].lower() in ("boiler", "kocioł")]
    entity = _texts(language)["entity"]
    assert entity["binary_sensor"]["connection"]["name"] in ("Signals", "Sygnały")
    named = {"en.json": "Control", "pl.json": "Sterowanie"}
    if language in named:  # a language added later is held to the scan below, not to a word
        assert entity["binary_sensor"]["control"]["name"] == named[language]


# Item 3 of 0.2.5 (the owner, 2026-12-15): "experimental" goes from every text of the plugin.
FRONTEND_TRANSLATIONS = (
    Path(__file__).resolve().parents[1]
    / "custom_components/vtherm_smart_boiler/frontend/translations"
)
EXPERIMENTAL = re.compile(r"experimental|eksperyment", re.IGNORECASE)


def _every_text_file() -> list[Path]:
    return sorted([*TRANSLATIONS.glob("*.json"), *FRONTEND_TRANSLATIONS.glob("*.json")])


def test_the_word_finder_finds_the_word_in_either_language_and_any_case() -> None:
    """The finder of the test below is not blind: it names each form the plugin had, in any
    case, and passes the plain texts."""
    for found in (
        "Control (experimental)",
        "Sterowanie (eksperymentalne)",
        "EXPERIMENTAL",
        "Eksperymentalne",
        "an Experimentally tested thing",
    ):
        assert EXPERIMENTAL.search(found), found
    for plain in ("Control", "Sterowanie", "Control device", "Urządzenie sterujące", ""):
        assert not EXPERIMENTAL.search(plain), plain


def test_both_sets_of_translations_are_found() -> None:
    """The scan below must not pass for want of files: English and Polish, backend and page."""
    found = {(path.parent.name, path.name) for path in _every_text_file()}
    assert {
        ("translations", "en.json"),
        ("translations", "pl.json"),
    } <= found
    assert len([path for path in _every_text_file() if path.parent == FRONTEND_TRANSLATIONS]) >= 2


@pytest.mark.parametrize(
    "path",
    _every_text_file(),
    ids=lambda p: f"{'page' if p.parent == FRONTEND_TRANSLATIONS else 'backend'}/{p.name}",
)
def test_no_text_says_experimental(path: Path) -> None:
    """Item 3 of 0.2.5: no value — and no key — of any translation file, the backend's or the
    page's, in any language, holds "experimental" or "eksperyment", in any case. Control works
    as it did; only the word goes."""
    flat = flatten(json.loads(path.read_text(encoding="utf-8")))
    assert flat, "an empty file proves nothing"
    found = {key: text for key, text in flat.items() if EXPERIMENTAL.search(text)}
    assert found == {}
    assert [key for key in flat if EXPERIMENTAL.search(key)] == []


def test_control_has_no_text_for_the_removed_attribute() -> None:
    """The control entity's attribute ``experimental`` is gone, and so is its translated name
    (P-76: a text nothing uses is a fault); every other attribute keeps its name."""
    for language in ALL_LANGUAGES:
        attributes = _texts(language)["entity"]["binary_sensor"]["control"]["state_attributes"]
        assert "experimental" not in attributes, language
        assert {"blockers", "blocked_by", "hand_back_effect", "off_by"} <= set(attributes), language


def test_y4_texts_are_translated() -> None:
    """Y4: the "correction range" is gone from the curve's step (P-66; I8 B6). I22: so are the
    comfort correction's own fields, not offered in this version; its limit's default stays a
    text value, in Home Assistant's unit, for a later re-enable. W55: the part asks the lowest
    water and the fall's rate, nothing else."""
    from custom_components.vtherm_smart_boiler.core.controller import CORRECTION_MAX_K

    assert TEXT_VALUES["correction_default"] == ("K", CORRECTION_MAX_K)
    for section in ("config", "options"):
        curve = SOURCE[section]["step"]["control_curve"]
        for part in ("data", "data_description"):
            assert set(curve[part]) == {"hard_min", "fall_k_per_min"}, (section, part)


FALL_LABELS = {"en.json": "Floor curve ramp", "pl.json": "Rampa krzywej podłogówki"}
PART_BEGINS = {
    "en.json": "The water the boiler gives; the heating curve itself",
    "pl.json": "Woda, którą daje kocioł; samą krzywą grzewczą",
}
OLD_PART_NAMES = {"en.json": "Lowest water temperature", "pl.json": "Najniższa temperatura wody"}


@pytest.mark.parametrize("language", ALL_LANGUAGES)
@pytest.mark.parametrize("section", ["config", "options"])
def test_the_fall_rate_and_the_renamed_part_are_translated(language: str, section: str) -> None:
    """W55: the field has its own label and a description with no placeholder (the plugin's usual
    value is not told in it); the step's text begins with what the part now holds; the old name
    stays only on the lowest water's own field."""
    curve = _texts(language)[section]["step"]["control_curve"]
    assert curve["data"]["fall_k_per_min"] == FALL_LABELS[language]
    assert curve["data"]["hard_min"] == OLD_PART_NAMES[language]  # the value keeps its name
    description = curve["data_description"]["fall_k_per_min"]
    assert description.strip()
    assert PLACEHOLDER.findall(description) == []
    assert "ramp_default" not in json.dumps(curve, ensure_ascii=False)
    assert curve["description"].removeprefix("{now}").startswith(PART_BEGINS[language])
    assert curve["title"] != OLD_PART_NAMES[language]


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_the_circuit_form_points_to_the_part_that_sets_the_fall(language: str) -> None:
    """W55: one sentence on the circuit's water says where the fall's rate is set, named as the
    part is named now."""
    part = {"en.json": "Boiler water temperature", "pl.json": "Temperatura wody z kotła"}[language]
    for section in ("config", "options"):
        text = _texts(language)[section]["step"]["circuit"]["data_description"]["water_choice"]
        assert f"{part}”" in text, (language, section)  # opened by “ or „


def test_the_unknown_relay_timer_says_what_it_costs() -> None:
    """Z4-02: the relay timer's "I don't know" says that its switch-offs may make control step
    aside, and to declare the timer (I15.5: how they count — the fourth in a day — is the user
    guide's, 12.10)."""
    timer = SOURCE["options"]["step"]["control_relay"]["data_description"]["relay_off_timer"]
    assert "may make control step aside" in timer
    assert "declare it" in timer


def test_the_read_back_waiting_issue_is_translated() -> None:
    """Z4-10: the repair issue of control waiting for the gateway's read-back, with a title and
    a text and no placeholder, in every language."""
    from custom_components.vtherm_smart_boiler.control import READ_BACK_WAIT_ISSUE

    for language in ALL_LANGUAGES:
        issue = _texts(language)["issues"][READ_BACK_WAIT_ISSUE]
        assert issue["title"], language
        assert issue["description"], language
        assert PLACEHOLDER.findall(issue["description"]) == [], language


def test_the_control_store_issue_is_translated() -> None:
    """PB-16: the repair issue of a control store that cannot be written, with a title and a
    text in every language, its one placeholder the minutes of the hold (M1 of the part-1
    check); it says that control does not take the boiler meanwhile, that the plugin saves
    again every minute and that control resumes by itself once saving has worked that long."""
    from custom_components.vtherm_smart_boiler.control import STORE_NOT_SAVED

    for language in ALL_LANGUAGES:
        issue = _texts(language)["issues"][STORE_NOT_SAVED]
        assert issue["title"], language
        assert issue["description"], language
        assert PLACEHOLDER.findall(issue["description"]) == ["minutes"], language
    text = SOURCE["issues"][STORE_NOT_SAVED]["description"]
    assert "control does not take the boiler" in text
    assert "every minute" in text
    assert "resumes on its own once saving has worked for {minutes} minutes" in text


def test_the_ignored_command_without_heat_issue_is_translated() -> None:
    """Z4-11: the repair issue of a command ignored from the start with nothing else heating the
    house, with a title and a text and no placeholder, in every language. It says the command is
    tried again at the next session, not at the next take (Z4R-06): "ignored from the start"
    lasts through hand-backs inside the session."""
    from custom_components.vtherm_smart_boiler.control import WRITE_IGNORED_ISSUE

    for language in ALL_LANGUAGES:
        issue = _texts(language)["issues"][WRITE_IGNORED_ISSUE]
        assert issue["title"], language
        assert issue["description"], language
        assert PLACEHOLDER.findall(issue["description"]) == [], language
    text = SOURCE["issues"][WRITE_IGNORED_ISSUE]["description"]
    assert "at the next session" in text
    assert "next takes the boiler" not in text


def test_the_relay_timer_seen_issue_is_translated() -> None:
    """Z4R-02: the warning issue asking to declare the relay's own timer, naming the relay and
    the minutes, in every language — read in the relay's own settings, as the time seen may be a
    whole multiple of it. That switch-offs recurring the same time after "on" are taken for the
    relay's own timer is the user guide's (I15.5, 12.10)."""
    from custom_components.vtherm_smart_boiler.control import RELAY_TIMER_ISSUE

    for language in ALL_LANGUAGES:
        issue = _texts(language)["issues"][RELAY_TIMER_ISSUE]
        assert issue["title"], language
        assert set(PLACEHOLDER.findall(issue["description"])) == {"relay", "minutes"}, language
    issue = SOURCE["issues"][RELAY_TIMER_ISSUE]["description"]
    assert "read its length in the relay's own settings" in issue  # not the number seen
    assert "or an automation" in issue  # an automation looks the same (Z4R2-05)
    # I15.5: the renewal at half of a declared time is said by the field; the rest is the guide's.
    timer = SOURCE["options"]["step"]["control_relay"]["data_description"]["relay_off_timer"]
    assert "repeated at half of it" in timer


def test_the_short_relay_timer_texts_are_translated() -> None:
    """K4.2 (decided by the user 2026-10-03): the latch issue of a relay that switched itself off
    every few minutes — one per rest state, naming the relay and the minutes — says how often,
    and to set its timer to at least 30 min or switch the timer off; the form's error for a
    declared timer under 10 min; the timer fields say the shortest is 10 min, in every
    language."""
    for language in ALL_LANGUAGES:
        texts = _texts(language)
        for rest in ("off", "on"):
            issue = texts["issues"][f"control_latched_relay_short_timer_{rest}"]
            assert issue["title"], language
            description = latch_text(texts["issues"], f"control_latched_relay_short_timer_{rest}")
            found = set(PLACEHOLDER.findall(description))
            assert found == {"relay", "minutes"}, (language, rest)
            assert "30 min" in description, (language, rest)
        assert "10" in texts["options"]["error"]["relay_off_timer_min_short"], language
        length = texts["options"]["step"]["control_relay"]["data_description"]
        assert "10–120" in length["relay_off_timer_min"], language
    for rest in ("off", "on"):
        text = latch_text(SOURCE["issues"], f"control_latched_relay_short_timer_{rest}")
        assert "switched itself off about every {minutes} min" in text
        assert "at least 30 min, or switch the timer off" in text
    on = latch_text(SOURCE["issues"], "control_latched_relay_short_timer_on")
    assert "switches it off again" in on  # the rest state "on" does not hold
    # KD-02's 9 minutes (a 10-min timer measured up to a minute short): the user guide's (I15.5).


def test_the_relay_not_taking_texts_count_through_command_changes() -> None:
    """L2 of the part-1 check: the run of checks without the plugin's command goes on through
    new commands, so the current one may be younger than the quarter hour: the texts say the
    relay has shown none of the commands for about 15 minutes, and not the current one now."""
    for key, command in (("relay_not_taking", "on"), ("relay_not_taking_off", "off")):
        text = SOURCE["issues"][key]["description"]
        assert "For about 15 minutes — three checks — {relay} has shown none of" in text
        assert f"and is not {command}:" in text
        assert f'has not shown "{command}" for about' not in text


def test_the_heating_read_back_says_how_soon_it_must_report() -> None:
    """K4.3 (decided by the user 2026-10-03; Z4R3-03): the heating read-back field says to pick an
    entity that reports a change within about a minute — one slower than 5 min can make the
    plugin wrongly step aside — in every language. I8.5b: a boiler signal now. I15.5: that a
    slower one delays noticing a change is the user guide's."""
    for language in ALL_LANGUAGES:
        step = _texts(language)["options"]["step"]["heating"]
        text = step["data_description"]["ch_enabled"]
        assert "5 min" in text, language
    text = SOURCE["options"]["step"]["heating"]["data_description"]["ch_enabled"]
    assert "reports a change within about a minute" in text
    assert "one slower than 5 min can make the plugin wrongly step aside" in text


def test_the_setpoint_not_shown_issue_is_translated() -> None:
    """Z4R2-03: the repair issue of a setpoint the boiler does not show, with a title and a text
    and no placeholder, in every language; it says control goes on without a hand-back."""
    from custom_components.vtherm_smart_boiler.control import NOT_SHOWN_ISSUE

    for language in ALL_LANGUAGES:
        issue = _texts(language)["issues"][NOT_SHOWN_ISSUE]
        assert issue["title"], language
        assert issue["description"], language
        assert PLACEHOLDER.findall(issue["description"]) == [], language
    assert "does not hand the boiler back" in SOURCE["issues"][NOT_SHOWN_ISSUE]["description"]


def test_the_no_sign_the_boiler_heats_issue_is_translated() -> None:
    """Decision 2 of 0.2.3 (SB-01): the warning of a boiler that shows no sign of heating on the
    water paths, in every language, with its minutes; it says what it may mean — a lockout,
    summer mode or heating off on the panel, no gas — what to check, and that control goes on
    without a hand-back. The alarm's name says the same on every path."""
    from custom_components.vtherm_smart_boiler.control import NO_HEAT_SIGN_ISSUE

    for language in ALL_LANGUAGES:
        issue = _texts(language)["issues"][NO_HEAT_SIGN_ISSUE]
        assert issue["title"], language
        assert PLACEHOLDER.findall(issue["description"]) == ["minutes"], language
    text = SOURCE["issues"][NO_HEAT_SIGN_ISSUE]["description"]
    for said in ("locked out", "summer mode", "gas", "does not hand the boiler back"):
        assert said in text, said
    alarm = SOURCE["entity"]["binary_sensor"]["alarm_boiler_not_responding"]["name"]
    assert alarm == "Control: no sign the boiler heats"


def test_the_comfort_correction_is_not_described() -> None:
    """I22 (the owner's decision of 2026-12-08): the comfort correction is not offered, and no
    text a user reads describes it. The curve's step — at the setup and in the options — and its
    menu item are named for the lowest water alone, in every language; the step says nothing of
    the correction and asks neither it nor its limit; the texts that name the step use its new
    name, and none says the correction is reworked. The hot-water issue no longer names it. The
    texts of what is not created while it is not offered — its button, its alarm, the "curve too
    low" issues — stay, for a later re-enable."""
    named = {"en.json": "Boiler water temperature", "pl.json": "Temperatura wody z kotła"}
    old = {
        "en.json": "Lowest water and comfort correction",
        "pl.json": "Najniższa woda i korekta komfortu",
    }
    correction = {"en.json": "comfort correction", "pl.json": "korekt"}
    reworked = {"en.json": "rework", "pl.json": "przerab"}
    assert set(named) == set(ALL_LANGUAGES)
    for language in ALL_LANGUAGES:
        texts = _texts(language)
        menus = {
            "config": texts["config"]["step"]["menu"]["menu_options"],
            "options": texts["options"]["step"]["init"]["menu_options"],
        }
        for section, menu in menus.items():
            curve = texts[section]["step"]["control_curve"]
            assert curve["title"] == menu["control_curve"] == named[language], (language, section)
            assert correction[language] not in curve["description"].lower(), (language, section)
            assert "comfort_correction" not in curve["data"], (language, section)
        for key in ("blocked_hard_min_above_max", "blocked_lowest_water_from_manual"):
            assert named[language] in texts["exceptions"][key]["message"], (language, key)
        assert named[language] in texts["issues"]["lowest_water_suggestion"]["description"]
        stuck = texts["issues"]["hot_water_signal_stuck"]["description"].lower()
        assert correction[language] not in stuck, language
        everything = json.dumps(texts, ensure_ascii=False)
        assert old[language] not in everything, language
        assert reworked[language] not in everything.lower(), language
        missing = texts["entity"]["sensor"]["features"]["state_attributes"]["missing"]["state"]
        assert missing["not_offered"], language
    features = SOURCE["entity"]["sensor"]["features"]["state_attributes"]
    assert features["missing"]["state"]["not_offered"] == "Not offered in this version"
    for key in ("curve_too_low", "room_short_at_limit"):  # additions 2 and 3: the causes
        issue = SOURCE["issues"][key]
        assert set(PLACEHOLDER.findall(issue["title"] + issue["description"])) == {
            "zones",
            "limit",
            "correction_day",  # I14.13: the day's rise in Home Assistant's unit
        }, key
        assert "radiator" in issue["description"], key
        assert "heat" in issue["description"], key
        assert "climbs no further" in issue["description"], key
        # L13: as high as it may go — its limit, or the day's 3 K spent (2026-11-22).
        assert "{correction_day} it may rise in a day" in issue["description"], key


def test_sb10_texts_are_translated() -> None:
    """SB-10 (decision 12): a failed setup's issue, the house known or only possibly unheated —
    every report the rule gives has its text, without placeholders, and says what to do."""
    from custom_components.vtherm_smart_boiler.control_config import FailedSetupReport

    for report in FailedSetupReport:
        issue = SOURCE["issues"][report.value]
        assert issue["title"], report
        assert issue["description"], report
        assert "{" not in issue["title"] + issue["description"], report
        assert "reload the entry" in issue["description"], report


# Step 3.1's specification points that are texts: each option description named here says it,
# wherever the option is asked (``data_description``), and the issue is worded as settled.
SAID: list[tuple[str, str, str]] = [
    ("SB-35", "max_flow", "own maximum is the only one"),
    ("SB-35", "topology", "own maximum, not the plugin's"),
    ("SB-35", "hand_back", "own maximum is the only one"),
    ("SB-37", "setpoint_entity", "the water would not follow the curve"),
    ("SB-37", "hand_back_value_effect", "leaves the house unheated"),
    ("SB-37", "gateway_id", "another one would get the plugin's commands"),
    ("SB-37", "max_flow", "too low: rooms stay cold"),  # I8 (F2): the curve's merged in
    ("SB-37", "boiler_heats_above_w", "Too low:"),
    ("SB-38", "relay_is_separate_contact", "for a boiler thermostat entity"),
]


@pytest.mark.parametrize(("point", "key", "phrase"), SAID, ids=[f"{p}-{k}" for p, k, _ in SAID])
def test_the_settled_texts_say_it(point: str, key: str, phrase: str) -> None:
    found = {
        path: text
        for path, text in flatten(SOURCE).items()
        if ".data_description." in f".{path}" and path.endswith(f".{key}")
    }
    assert found, (point, key)
    assert all(phrase in text for text in found.values()), (point, key)


def test_the_unreadable_notice_does_not_claim_the_hand_back() -> None:
    """SB-39: the notice goes once its hand-back is confirmed, so it never says it was made."""
    text = SOURCE["issues"]["control_state_unreadable"]["description"]
    assert "handed it back" not in text
    assert "goes once the boiler shows that hand-back" in text


# PB-82 had these attributes in °C whatever unit Home Assistant shows, each naming it; I14.13
# (the owner's decision 3) shows them in Home Assistant's unit, as its climate and weather
# entities show theirs, so no name holds a unit.
CELSIUS_ATTRIBUTES = (
    ("sensor", "control_setpoint", "requested"),
    ("sensor", "control_setpoint", "read_back"),
    ("sensor", "control_state", "target"),
    ("sensor", "lowest_water_suggestion", "reference"),
    ("sensor", "lowest_water_suggestion", "estimate_from_power"),
    ("binary_sensor", "alarm_flue_gas_high", "limit"),
    ("binary_sensor", "alarm_circuit_too_hot", "limit"),
    ("binary_sensor", "control", "wall_thermostat_setpoint"),
)


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_temperature_attributes_name_no_unit(language: str) -> None:
    entities = _texts(language)["entity"]
    for platform, key, attribute in CELSIUS_ATTRIBUTES:
        name = entities[platform][key]["state_attributes"][attribute]["name"]
        assert not UNIT_IN_TEXT.search(name), (language, key, attribute)


# I14.13: a degree in a text — °C, °F or K after a number or a placeholder, or a kelvin named
# in words. The one text naming units as such (an entity without one, I14.2) is left out.
UNIT_IN_TEXT = re.compile(r"(\d|\})\s?(°C|°F|K)\b|\(°C\)|\(K\)|\bin (°C|K)\b|[Kk]elvin|[Kk]elwin")
UNIT_NAMES = "temperature_without_unit"


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_no_text_holds_a_degree_of_its_own(language: str) -> None:
    """I14.13 (the owner's decision 3): every temperature and difference a text names comes in
    a placeholder, in Home Assistant's unit — no K beside °C, no degree written into a text."""
    found = [
        key
        for key, text in flatten(_texts(language)).items()
        if UNIT_IN_TEXT.search(text) and not key.endswith(UNIT_NAMES)
    ]
    assert not found, (language, found)


def test_the_text_values_are_degrees() -> None:
    """I14.13: each value a text names is a temperature (°C) or a difference (K), shown in
    Home Assistant's unit — "0 °C" and "32 °F", "1 °C" and "1.8 °F" for a difference."""
    from custom_components.vtherm_smart_boiler.config import text_placeholders

    assert {unit for unit, _value in TEXT_VALUES.values()} == {"°C", "K"}
    celsius, fahrenheit = text_placeholders("°C"), text_placeholders("°F")
    assert (celsius["zero"], fahrenheit["zero"]) == ("0 °C", "32 °F")
    assert (celsius["step_limit"], fahrenheit["step_limit"]) == ("1 °C", "1.8 °F")
    assert (celsius["cold_day_outdoor"], fahrenheit["cold_day_outdoor"]) == ("−15 °C", "5 °F")
    assert fahrenheit["hand_back_gap"] == "0.9 °F"
    assert set(celsius) == set(fahrenheit) == set(TEXT_VALUES)


# PB-78: the coded lists joined with ", " into one text (``coded_text``, the diagnosis's reasons
# with their details): a text with a comma of its own would read as two items.
JOINED_LISTS = (
    ("sensor", "features", "missing"),
    ("sensor", "control_state", "reasons"),
    ("sensor", "control_state", "blockers"),
    ("sensor", "control_state", "latched_by"),
    ("sensor", "verdict", "reasons"),
    ("sensor", "verdict", "detail"),
    ("sensor", "lowest_water_suggestion", "missing"),
    ("binary_sensor", "control", "blockers"),
    ("binary_sensor", "control", "blocked_by"),
    ("binary_sensor", "connection", "problems"),
)


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_joined_list_texts_have_no_comma(language: str) -> None:
    entities = _texts(language)["entity"]
    found = [
        (key, attribute, code)
        for platform, key, attribute in JOINED_LISTS
        for code, text in entities[platform][key]["state_attributes"][attribute]["state"].items()
        if "," in text
    ]
    assert found == [], language


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_every_signal_has_its_label_among_the_signals_problems(language: str) -> None:
    """The Boiler page's Signals card names each signal by the "Signals" sensor's problem labels:
    every signal the plugin can map has one there, and the relay — no raw key such as
    ``failed_ignitions`` can show (the owner's report of 2026-12-06)."""
    from custom_components.vtherm_smart_boiler.core.signals import SIGNAL_PRECEDENCE, Signal

    connection = _texts(language)["entity"]["binary_sensor"]["connection"]
    labels = connection["state_attributes"]["problems"]["state"]
    assert set(SIGNAL_PRECEDENCE) == set(Signal)
    assert set(labels) == {signal.value for signal in Signal} | {"relay"}, language
    assert all(text.strip() for text in labels.values()), language


@pytest.mark.parametrize("language", ["en.json", *LANGUAGES])
def test_i22_hot_water_request_texts_are_translated(language: str) -> None:
    """I22: every reason a press is refused and the entry not running, the request's sensor
    with each outcome, the button, the action without a field, and the two issues naming the
    entity and the value to set by hand that the removed built-in "heat now" may leave."""
    from custom_components.vtherm_smart_boiler.core.hot_water_request import Outcome, Refusal

    texts = _texts(language)
    exceptions = texts["exceptions"]
    for code in (*(refusal.value for refusal in Refusal), "not_running"):
        assert exceptions[f"hot_water_request_{code}"]["message"].strip(), code
    sensor = texts["entity"]["binary_sensor"]["hot_water_request"]
    outcomes = sensor["state_attributes"]["last_outcome"]["state"]
    assert set(outcomes) == {outcome.value for outcome in Outcome}
    assert texts["entity"]["button"]["heat_hot_water_now"]["name"].strip()
    assert "fields" not in texts["services"]["heat_hot_water_now"]
    for key in ("heat_now_return_owed", "heat_now_return_owed_after_removal"):
        assert set(PLACEHOLDER.findall(texts["issues"][key]["description"])) == {
            "entity",
            "value",
        }
    # The built-in run's texts are gone with it.
    assert not [key for key in exceptions if key.startswith("heat_now_")]


@pytest.mark.parametrize("language", ["en.json", *LANGUAGES])
def test_the_ignition_alarms_basis_is_translated(language: str) -> None:
    """The owner's decision of 2026-11-30: unstable ignition says what it judged — burns under a
    minute in one call, the boiler's counts over a day, or the days of the last 7 with a rise —
    and the boiler's two facts its alarms follow have their texts."""
    from custom_components.vtherm_smart_boiler.core.alarms import CALL, LAST_DAY, WEEK

    texts = json.loads((TRANSLATIONS / language).read_text(encoding="utf-8"))
    ignition = texts["entity"]["binary_sensor"]["alarm_unstable_ignition"]["state_attributes"]
    assert ignition["basis"]["name"]
    assert set(ignition["basis"]["state"]) == {CALL, LAST_DAY, WEEK}
    for flow in ("config", "options"):
        boiler = texts[flow]["step"]["faults"]  # I15.4: with the ignitions
        for key in ("anti_cycling_min", "ignition_tries"):
            assert boiler["data"][key], (flow, key)
            assert boiler["data_description"][key], (flow, key)


@pytest.mark.parametrize("language", ["en.json", *LANGUAGES])
def test_each_changed_defaults_review_is_translated(language: str) -> None:
    """The owner's decision of 2026-11-30: each review of a changed default has its issue —
    the values the code fills in, the two choices and the two refusals."""
    from custom_components.vtherm_smart_boiler.changed_defaults import (
        CHANGED_DEFAULTS,
        placeholders,
    )

    texts = json.loads((TRANSLATIONS / language).read_text(encoding="utf-8"))
    for change in CHANGED_DEFAULTS:
        issue = texts["issues"][change.translation_key]
        assert issue["title"]
        step = issue["fix_flow"]["step"]["init"]
        filled = set(placeholders(change, 1.0, lambda _unit, _value: ""))
        assert set(PLACEHOLDER.findall(step["description"])) == filled
        assert set(step["menu_options"]) == {"keep", "use_default"}
        assert set(issue["fix_flow"]["abort"]) == {"not_running", "default_does_not_fit"}


# W40-D3 (a) (``plan-w40-outdoor-day-mean.md``): the repair issue of a lost outdoor temperature
# has its own three texts while the sensor is left out — the plain ones said "neither the sensor
# nor the weather entity gives a temperature", which is not true then. Each keeps the placeholders
# of the plain one and may add one, ``reason`` (the brief: unless the code words it in two
# sentences, with none).
LEFT_OUT_TEXTS = {
    "outdoor_lost_held_left_out": ({"until"}, {"until", "reason"}),
    "outdoor_lost_average_24h_left_out": (set(), {"reason"}),
    "outdoor_lost_cold_day_left_out": ({"cold_day_outdoor"}, {"cold_day_outdoor", "reason"}),
}


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_the_left_out_outdoor_issues_have_texts_and_no_placeholder_left_open(
    language: str,
) -> None:
    """Each of the three has a title and a text in every language; the placeholders are those the
    code fills in — the plain issue's own, and at most ``reason`` — none a text names that code
    does not give, none that the text of the plain one has and this lacks."""
    issues = _texts(language)["issues"]
    for key, (required, allowed) in LEFT_OUT_TEXTS.items():
        issue = issues[key]
        assert issue["title"].strip(), (language, key)
        assert issue["description"].strip(), (language, key)
        found = set(PLACEHOLDER.findall(issue["title"] + " " + issue["description"]))
        assert required <= found <= allowed, (language, key, found)


def test_the_left_out_texts_do_not_say_the_sensor_gives_nothing() -> None:
    """The plain texts' claim, "neither the outdoor sensor nor the weather entity", is what was
    wrong: the new ones name the sensor as left out and the weather entity as the one lost; the
    plain ones are still there for a sensor that is simply lost."""
    issues = SOURCE["issues"]
    for key in ("outdoor_lost_held", "outdoor_lost_average_24h", "outdoor_lost_cold_day"):
        assert "Neither the outdoor sensor nor the weather entity" in issues[key]["description"]
    for key in LEFT_OUT_TEXTS:
        text = issues[key]["description"]
        assert "Neither the outdoor sensor nor the weather entity" not in text, key
        assert "left out" in (issues[key]["title"] + " " + text).lower(), key
        assert "weather" in text.lower(), key
    average = issues["outdoor_lost_average_24h_left_out"]["description"].lower()
    assert "average" in average
    assert "weather" in average  # whose average it is: the weather entity's
    # I14.13: a degree in a text is a placeholder in Home Assistant's unit, never "°C" in the text.
    for key in LEFT_OUT_TEXTS:
        assert not re.search(r"\d\s*°", issues[key]["description"]), key


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_the_outdoor_sensor_alarm_names_its_attributes_and_each_reason(language: str) -> None:
    """W40, the third rule added after the code's critique: the alarm "outdoor sensor left out"
    carries ``reason`` (``stuck`` before ``warm``) and ``since``. Both attributes have a name in
    every language, and ``reason`` a text for each of its two states — Home Assistant shows
    the text, not the code. The repair issue's ``reason`` placeholder is filled from these."""
    alarm = _texts(language)["entity"]["binary_sensor"]["alarm_outdoor_sensor_suspect"]
    attributes = alarm["state_attributes"]
    assert attributes["reason"]["name"].strip(), language
    assert attributes["since"]["name"].strip(), language
    states = attributes["reason"]["state"]
    assert set(states) == {"stuck", "warm"}, language
    for code, text in states.items():
        assert text.strip(), (language, code)
        assert text != code, (language, code)
    assert states["stuck"] != states["warm"], language


def _latch_issues(language: str) -> dict[str, Any]:
    issues = _texts(language)["issues"]
    return {key: value for key, value in issues.items() if key.startswith("control_latched")}


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_every_latch_issue_is_fixed_by_a_restore_control_step(language: str) -> None:
    """W32 (R3): each text of the entry's one latch issue — every cause, every relay text — has
    a fix flow in place of a description (Home Assistant allows one of the two): one step
    ``confirm`` titled "Restore control" in the language, whose description fills exactly the
    placeholders the plugin supplies; its aborts say what happened. The issue keeps its own
    title. No text is left out and none is added unlisted."""
    issues = _latch_issues(language)
    assert set(issues) == set(LATCH_PLACEHOLDERS), language
    title = {"en.json": "Restore control", "pl.json": "Przywróć sterowanie"}.get(language)
    for key, text in issues.items():
        assert "description" not in text, (language, key)
        assert text["title"].strip(), (language, key)
        flow = text["fix_flow"]
        assert set(flow["step"]) == {"confirm"}, (language, key)
        confirm = flow["step"]["confirm"]
        if title is not None:
            assert confirm["title"] == title, (language, key)
        assert confirm["title"].strip(), (language, key)
        body = confirm["description"]
        assert body.strip(), (language, key)
        assert set(PLACEHOLDER.findall(body)) == LATCH_PLACEHOLDERS[key], (language, key)
        assert {"entry_busy", "not_running", "blocked"} <= set(flow["abort"]), (language, key)
        for reason, message in flow["abort"].items():
            assert message.strip(), (language, key, reason)


def test_the_english_latch_texts_end_by_pointing_to_the_button() -> None:
    """W32 (R3): the text's last sentence names the button, no longer switching control off and
    on; the texts for another controller say it steps aside again if it still writes."""
    issues = _latch_issues("en.json")
    for key, text in issues.items():
        body = text["fix_flow"]["step"]["confirm"]["description"]
        assert "confirm here to restore control" in body.lower(), key
        assert "off and on" not in body.lower(), key
        assert "off and then on" not in body.lower(), key
    for key in ("control_latched", "control_latched_switch", "control_latched_probe"):
        body = issues[key]["fix_flow"]["step"]["confirm"]["description"].lower()
        assert "steps aside again" in body, key


def _both_flows(language: str, tail: str) -> dict[str, str]:
    """The texts of the config flow and the options flow whose key ends with ``tail``."""
    found = {k: v for k, v in flatten(_texts(language)).items() if k.endswith(tail)}
    assert {key.split(".")[0] for key in found} == {"config", "options"}, (language, tail)
    return found


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_the_steep_floor_slope_warning_is_told_in_both_flows(language: str) -> None:
    """The circuit's form warns once of a floor that keeps a steep curve: its text names the slope
    and, being a warning, in English says the answers can be submitted again."""
    texts = _both_flows(language, ".error.floor_slope_kept")
    assert set(texts) == {"config.error.floor_slope_kept", "options.error.floor_slope_kept"}
    for key, text in texts.items():
        assert "{kept_slope}" in text, key
        assert set(PLACEHOLDER.findall(text)) == {"kept_slope"}, key
        if language == "en.json":
            assert "Submit again" in text, key


@pytest.mark.parametrize("language", ALL_LANGUAGES)
def test_the_circuit_form_texts_name_the_valve_setting_and_what_a_valve_requires(
    language: str,
) -> None:
    english = language == "en.json"
    label = "Valve setting" if english else "Nastawa zaworu"
    for key, text in _both_flows(language, ".circuit.data.fixed_temperature").items():
        assert text == label, key
    # The highest water's text is not asserted: it keeps its settled safety wording.
    for key, text in _both_flows(language, ".circuit.data_description.flow_entity").items():
        assert text.strip(), key
        assert ("requires it" if english else "wymaga") in text, key
    for key, text in _both_flows(language, ".circuit.data_description.mixing_target").items():
        assert text.strip(), key
        assert ("requires" if english else "wymaga") in text, key
    add = "Add circuit" if english else "Dodaj obieg"
    for key, text in _both_flows(language, ".data_description.level").items():
        assert add in text, key


def test_the_polish_mixing_valve_texts_say_regulator_never_sterownik() -> None:
    """The mixing valve's controller is a "regulator" in Polish — "sterownik" is the word for the
    other automation that runs a circuit or the boiler."""
    pl = _texts("pl.json")
    issues = pl["issues"]
    drive = {
        key: text for key, text in flatten(pl).items() if key.endswith("drive_state.state.no_value")
    }
    assert drive
    shown = json.loads((FRONTEND_TRANSLATIONS / "pl.json").read_text(encoding="utf-8"))
    [page_key] = [k for k in flatten(shown) if k.endswith("state_no_value")]
    page = {"state_no_value": flatten(shown)[page_key]}
    mixing = {
        key: flatten(issues[key])
        for key in (
            "mixing_controller_range",
            "mixing_left_target",
            "mixing_left_target_unknown",
            "mixing_left_valve",
        )
    }
    texts = {
        **{
            f"issues.{key}.{sub}": text
            for key, found in mixing.items()
            for sub, text in found.items()
        },
        **drive,
        "page.state_no_value": page["state_no_value"],
    }
    for key, text in texts.items():
        assert "sterownik" not in text.lower(), (key, text)
    for key in ("mixing_controller_range", "mixing_left_target", "mixing_left_target_unknown"):
        assert any("regulator" in text.lower() for text in mixing[key].values()), key
    assert "regulator" in page["state_no_value"].lower()
    assert all("regulator" in text.lower() for text in drive.values())


# --- every attribute of the two held signals has a name (U51) -----------------------------------

BINARY_SENSOR = (
    Path(__file__).resolve().parents[1] / "custom_components/vtherm_smart_boiler/binary_sensor.py"
)


def _attributes_of(class_name: str) -> tuple[str, set[str]]:
    """The entity's key and the keys of the dictionary its ``extra_state_attributes`` returns,
    read from the code: the key is the text ``__init__`` gives ``super().__init__``, the
    attributes are the literal keys of the one dictionary returned."""
    import ast

    tree = ast.parse(BINARY_SENSOR.read_text(encoding="utf-8"))
    (owner,) = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef) and node.name == class_name
    ]
    methods = {node.name: node for node in owner.body if isinstance(node, ast.FunctionDef)}
    (call,) = [
        node
        for node in ast.walk(methods["__init__"])
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        if node.func.attr == "__init__"
    ]
    assert isinstance(call.args[1], ast.Constant), class_name
    returned = [
        node for node in ast.walk(methods["extra_state_attributes"]) if isinstance(node, ast.Return)
    ]
    dictionaries = [node.value for node in returned if isinstance(node.value, ast.Dict)]
    assert len(dictionaries) == len(returned) >= 1, class_name  # a dictionary of literals only
    keys: set[str] = set()
    for dictionary in dictionaries:
        assert all(isinstance(key, ast.Constant) for key in dictionary.keys), class_name
        keys |= {str(key.value) for key in dictionary.keys if isinstance(key, ast.Constant)}
    return str(call.args[1].value), keys


@pytest.mark.parametrize("language", ALL_LANGUAGES)
@pytest.mark.parametrize("class_name", ["HeatingHeldSensor", "HeldValveSensor"])
def test_every_attribute_the_held_signals_can_give_has_a_name_in_every_language(
    class_name: str, language: str
) -> None:
    """U51: Home Assistant shows a raw key where an attribute has no name (``limits_lifted_by``
    was one). The attributes are read from the code, not listed here, so one added later without
    its text fails this test in both languages."""
    key, attributes = _attributes_of(class_name)
    assert len(attributes) >= 4, (class_name, attributes)  # the reading found the dictionary
    found = _texts(language)["entity"]["binary_sensor"][key]["state_attributes"]
    missing = sorted(a for a in attributes if not str(found.get(a, {}).get("name", "")).strip())
    assert missing == [], (language, key, missing)
    assert set(found) >= attributes


def test_the_two_held_signals_together_give_the_attributes_the_page_and_the_guide_name() -> None:
    """A guard against the reading above coming up empty: the attributes it finds include the
    ones known today, so a change of the code's shape cannot pass as "nothing to name"."""
    assert {"reason", "may_start", "limits_lifted_by"} <= _attributes_of("HeatingHeldSensor")[1]
    assert {"rooms", "valves", "since"} <= _attributes_of("HeldValveSensor")[1]
