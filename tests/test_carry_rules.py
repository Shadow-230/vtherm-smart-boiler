"""I23.5.6 (a): the route rules of a settings save that carries control — ``control_config``'s
``route_lapse_s``, ``lapses_by_itself`` and ``carry_route``.

Written from ``docs/en/development/plans/plan-i23-5-settings-save.md`` (R1.6, R1.7, "The rule
built"), not from the code. They run without Home Assistant, as ``tests/core`` does, but sit beside
``test_control_config.py`` because they need the shipped device files (the autouse fixture of
``tests/conftest.py`` reads them; ``tests/core`` does not), and every case is built from a stored
control section through ``parse_control``, as a run reads its options.

A route carries a save only where its setpoint lapses by itself within a minute and the device's
own timeout is the minute the plan names; everything else — a held value, a value or switch
hand-back, the relay, a timeout read wrongly — hands back as today. The verdict asked here is
control's: carry or hand back.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.const import CONTROL_TICK_SECONDS
from custom_components.vtherm_smart_boiler.control_config import (
    Connection,
    ControlOptions,
    carry_route,
    connection_abilities,
    lapses_by_itself,
    offered_connections,
    parse_control,
    route_lapse_s,
    use_device_files,
)
from custom_components.vtherm_smart_boiler.core.guards import WriteType
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    Installation,
    Zone,
)
from custom_components.vtherm_smart_boiler.core.reload_carry import carry_window_s

NAN = float("nan")
INF = float("inf")

MAIN = Circuit("main", unmixed_underfloor=False)
RADIATORS = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (MAIN,), (Zone("climate.a", "main"),))
HELPER = "input_boolean.vt_central_boiler"
CURVE = {"slope": 1.0}

# --- the stored sections, one per route --------------------------------------------------------

# The OTGW through ``opentherm_gw``: stand-alone, nothing on the thermostat terminals.
OTGW_STANDALONE: dict[str, Any] = {
    "write_path": "opentherm_gw",
    "gateway_id": "gw1",
    "confirmed_entity": "sensor.cs_read_back",
    "topology": "gateway_standalone",
    "thermostat_kind": "none",
    "curve": CURVE,
    "vt_boiler_helper": HELPER,
}
OTGW_WITH_THERMOSTAT = OTGW_STANDALONE | {
    "topology": "gateway_with_thermostat",
    "thermostat_kind": "opentherm",
}
# The OTGW firmware over MQTT.
MQTT_STANDALONE: dict[str, Any] = {
    "write_path": "otgw_mqtt",
    "mqtt_top": "otgw-firmware",
    "mqtt_node": "node1",
    "confirmed_entity": "sensor.cs_read_back",
    "topology": "gateway_standalone",
    "thermostat_kind": "none",
    "curve": CURVE,
    "vt_boiler_helper": HELPER,
}
MQTT_WITH_THERMOSTAT = MQTT_STANDALONE | {
    "topology": "gateway_with_thermostat",
    "thermostat_kind": "opentherm",
}
# EMS-ESP: a writable entity, the setpoint expiring, the timeout hand-back, no heating switch.
EMS_ESP: dict[str, Any] = {
    "write_path": "entity",
    "setpoint_entity": "number.flow_target",
    "write_type": "expiring",
    "hand_back": "timeout",
    "confirmed_entity": "sensor.flow_target_read",
    "topology": "virtual",
    "curve": CURVE,
    "vt_boiler_helper": HELPER,
}
# A picked entity declared expiring, the device's timeout 1 min as the form stores it.
PICKED: dict[str, Any] = EMS_ESP | {"hand_back_timeout_min": 1}
RELAY: dict[str, Any] = {
    "write_path": "relay",
    "relay_entity": "switch.boiler_relay",
    "relay_is_separate_contact": True,
    "vt_boiler_helper": HELPER,
}


def _control(
    section: dict[str, Any],
    connection: str | None,
    installation: Installation = RADIATORS,
    **changes: Any,
) -> ControlOptions:
    return parse_control(section | changes, installation, None, connection=connection)


def _window(control: ControlOptions) -> float | None:
    return carry_window_s(route_lapse_s(control), CONTROL_TICK_SECONDS)


def _lapses(control: ControlOptions) -> bool:
    """The route's own verdict on its own lapse, as the listener asks it."""
    lapse = route_lapse_s(control)
    return lapses_by_itself(control, lapse)  # type: ignore[arg-type]


def _carries(control: ControlOptions) -> bool:
    """Control's level: the route can carry a save at all — a known lapse with a window, and a
    route that lapses by itself."""
    return _window(control) is not None and _lapses(control)


GATEWAYS = [
    pytest.param(OTGW_STANDALONE, Connection.OPENTHERM_GW, id="otgw_standalone"),
    pytest.param(OTGW_WITH_THERMOSTAT, Connection.OPENTHERM_GW, id="otgw_with_thermostat"),
    pytest.param(MQTT_STANDALONE, Connection.OTGW_MQTT, id="firmware_standalone"),
    pytest.param(MQTT_WITH_THERMOSTAT, Connection.OTGW_MQTT, id="firmware_with_thermostat"),
]


# --- route_lapse_s and the window --------------------------------------------------------------


@pytest.mark.parametrize(("section", "connection"), GATEWAYS)
def test_the_otgw_lapses_in_a_minute_and_its_window_is_50_seconds(
    section: dict[str, Any], connection: str
) -> None:
    control = _control(section, connection)
    assert route_lapse_s(control) == 60.0
    assert _window(control) == pytest.approx(50.0)


@pytest.mark.parametrize(
    ("section", "stored_connection"),
    [
        (OTGW_STANDALONE, None),
        (OTGW_WITH_THERMOSTAT, None),
        (MQTT_STANDALONE, None),
    ],
)
def test_an_otgw_entry_with_no_checked_file_lapses_in_a_minute_too(
    section: dict[str, Any], stored_connection: str | None
) -> None:
    """An entry stored before the connection question, or one no checked file gives: the path's
    own writer, which the firmware page says lapses within a minute (fact 24)."""
    control = _control(section, stored_connection)
    assert route_lapse_s(control) == 60.0
    assert _carries(control)
    use_device_files({})  # no file checked at all, the connection still named
    control = _control(section, Connection.OPENTHERM_GW)
    assert route_lapse_s(control) == 60.0
    assert _carries(control)


def test_ems_esp_lapses_in_a_minute_from_its_file() -> None:
    control = _control(EMS_ESP, Connection.EMS_ESP)
    assert route_lapse_s(control) == 60.0
    assert _window(control) == pytest.approx(50.0)


def test_a_picked_entity_lapses_by_the_devices_timeout_as_stored() -> None:
    """No file value: the device's timeout, exactly the minute the plan names."""
    control = _control(PICKED, Connection.OTHER_ENTITY)
    assert route_lapse_s(control) == 60.0
    assert _window(control) == pytest.approx(50.0)


@pytest.mark.parametrize("minutes", [2, 5, 10, 60])
def test_a_picked_entity_with_a_longer_timeout_has_no_window(minutes: int) -> None:
    """The device would keep the plugin's water for minutes: above the lapse the plan allows."""
    control = _control(PICKED, Connection.OTHER_ENTITY, hand_back_timeout_min=minutes)
    assert _window(control) is None
    assert not _carries(control)


@pytest.mark.parametrize(
    "stored", [None, "", "abc", NAN, INF, -INF, -1, 0, 61, True, False, [1], {"a": 1}]
)
def test_a_picked_entity_whose_timeout_is_missing_or_wrong_has_no_lapse_known(stored: Any) -> None:
    """The timeout is read raw, never as the parser's cautious "1 min" (fact 20): what the user
    never gave, or gave wrongly, is unknown, and unknown is no carry."""
    section = {k: v for k, v in PICKED.items() if k != "hand_back_timeout_min"}
    if stored is not None:
        section["hand_back_timeout_min"] = stored
    control = _control(section, Connection.OTHER_ENTITY)
    assert not _carries(control)


@pytest.mark.parametrize(
    ("connection", "section"),
    [
        (Connection.RELAY, RELAY),
        (Connection.ESPHOME, EMS_ESP | {"write_type": "held", "hand_back": "value"}),
        (Connection.OTHER_ENTITY, EMS_ESP | {"write_type": "held", "hand_back": "value"}),
    ],
    ids=["relay", "esphome", "held_value_entity"],
)
def test_a_route_that_holds_its_last_value_has_no_lapse(connection: str, section: dict) -> None:
    control = _control(section, connection)
    assert route_lapse_s(control) is None
    assert not _carries(control)


def test_options_not_configured_have_no_lapse() -> None:
    control = parse_control({}, RADIATORS, None)
    assert route_lapse_s(control) is None
    assert not lapses_by_itself(control, 60.0)


# --- lapses_by_itself: the routes that carry ----------------------------------------------------


@pytest.mark.parametrize(("section", "connection"), GATEWAYS)
def test_every_otgw_path_and_topology_control_allows_lapses_by_itself(
    section: dict[str, Any], connection: str
) -> None:
    """R1.6, first bullet: the OTGW through each path, stand-alone with "nothing" and with an
    OpenTherm thermostat."""
    assert _lapses(_control(section, connection))


def test_ems_esp_lapses_by_itself_with_nothing_stored() -> None:
    """Nothing stored for the device's timeout counts only where the connection's checked file
    declares ``hand_back.timeout_s: 60`` — EMS-ESP's does."""
    assert _lapses(_control(EMS_ESP, Connection.EMS_ESP))


@pytest.mark.parametrize("stored", ["", None, 1, 1.0])
def test_ems_esp_lapses_by_itself_with_the_file_minute_or_one_stored(stored: Any) -> None:
    assert _lapses(_control(EMS_ESP, Connection.EMS_ESP, hand_back_timeout_min=stored))


def test_ems_esp_with_an_expiring_heating_switch_lapses_by_itself() -> None:
    section = EMS_ESP | {"ch_entity": "switch.heat_on", "ch_write_type": "expiring"}
    assert _lapses(_control(section, Connection.EMS_ESP))


def test_a_picked_entity_declared_expiring_with_the_timeout_hand_back_lapses_by_itself() -> None:
    """D5 (a): the setpoint expiring, the timeout hand-back, the device's timeout 1 min."""
    assert _lapses(_control(PICKED, Connection.OTHER_ENTITY))
    assert _lapses(_control(PICKED, Connection.OTHER_ENTITY, hand_back_timeout_min=1.0))


def test_a_picked_entity_with_an_expiring_heating_switch_lapses_by_itself() -> None:
    section = PICKED | {"ch_entity": "switch.heat_on", "ch_write_type": "expiring"}
    assert _lapses(_control(section, Connection.OTHER_ENTITY))


@pytest.mark.parametrize("lapse", [10.5, 20.0, 30.0, 59.9, 60.0])
def test_a_lapse_of_up_to_a_minute_is_accepted_for_the_otgw(lapse: float) -> None:
    for section, connection in ((OTGW_STANDALONE, Connection.OPENTHERM_GW),):
        assert lapses_by_itself(_control(section, connection), lapse)


# --- lapses_by_itself: the routes that never carry ----------------------------------------------


@pytest.mark.parametrize("lapse", [60.001, 61.0, 120.0, 3600.0, None, NAN, INF, -INF, -1.0, 0.0])
@pytest.mark.parametrize(("section", "connection"), GATEWAYS[:3])
def test_a_lapse_above_a_minute_or_unknown_never_carries(
    section: dict[str, Any], connection: str, lapse: float | None
) -> None:
    assert not lapses_by_itself(_control(section, connection), lapse)  # type: ignore[arg-type]


@pytest.mark.parametrize("lapse", [61.0, None, NAN, INF, -1.0])
def test_ems_esp_and_a_picked_entity_with_a_wrong_lapse_never_carry(lapse: Any) -> None:
    assert not lapses_by_itself(_control(EMS_ESP, Connection.EMS_ESP), lapse)
    assert not lapses_by_itself(_control(PICKED, Connection.OTHER_ENTITY), lapse)


@pytest.mark.parametrize("write_type", ["held", "unknown", "persistent", "", "nonsense"])
def test_a_picked_setpoint_not_declared_expiring_never_carries(write_type: str) -> None:
    """A held or unknown setpoint would stay on the device after the plugin is gone."""
    try:
        control = _control(PICKED, Connection.OTHER_ENTITY, write_type=write_type)
    except ValueError:
        return  # a type the parser itself refuses is no carry either
    assert not _carries(control)


@pytest.mark.parametrize("write_type", [WriteType.HELD, WriteType.UNKNOWN])
@pytest.mark.parametrize(("section", "connection"), GATEWAYS[:1] + GATEWAYS[2:3])
def test_a_gateway_whose_file_does_not_declare_the_setpoint_expiring_never_carries(
    section: dict[str, Any], connection: str, write_type: WriteType
) -> None:
    kept = {c: a for c in offered_connections() if (a := connection_abilities(c)) is not None}
    file = kept[connection]
    kept[connection] = replace(file, writing=replace(file.writing, write_type=write_type))
    use_device_files(kept)
    control = _control(section, connection)
    assert control.write_type is write_type
    assert not _carries(control)


def test_a_gateway_whose_hand_back_is_not_the_gateways_release_never_carries() -> None:
    kept = {c: a for c in offered_connections() if (a := connection_abilities(c)) is not None}
    file = kept[Connection.OPENTHERM_GW]
    kept[Connection.OPENTHERM_GW] = replace(file, safety=replace(file.safety, hand_back=None))
    use_device_files(kept)
    assert not _carries(_control(OTGW_STANDALONE, Connection.OPENTHERM_GW))


@pytest.mark.parametrize("hand_back", ["value", "switch"])
def test_a_value_or_switch_hand_back_never_carries(hand_back: str) -> None:
    """The value stays on the device for ever unless written back: the hand-back stays."""
    extra = {"hand_back_value": 0, "hand_back_value_effect": "own_control"}
    if hand_back == "switch":
        extra = {"hand_back_entity": "switch.external", "hand_back_entity_write_type": "expiring"}
    for connection in (Connection.OTHER_ENTITY, Connection.EMS_ESP):
        control = _control(PICKED, connection, hand_back=hand_back, **extra)
        assert not _carries(control)


def test_no_hand_back_method_never_carries() -> None:
    section = {k: v for k, v in PICKED.items() if k != "hand_back"}
    assert not _carries(_control(section, Connection.OTHER_ENTITY))


@pytest.mark.parametrize("kind", ["held", "unknown", "persistent"])
def test_a_heating_switch_that_is_written_but_not_expiring_never_carries(kind: str) -> None:
    """R1.6 / fact 21: a held heating switch that is written stays on after the plugin is gone —
    the carry is refused; one declared unknown is no better (nothing is assumed to lapse)."""
    for connection, section in (
        (Connection.EMS_ESP, EMS_ESP),
        (Connection.OTHER_ENTITY, PICKED),
    ):
        control = _control(section, connection, ch_entity="switch.heat_on", ch_write_type=kind)
        assert not _carries(control), (connection, kind)


@pytest.mark.parametrize("stored", [0, 0.5, 2, 5, 60, 61, -1, "abc", "1", True, False, NAN, INF])
def test_a_picked_entity_whose_timeout_is_not_exactly_one_minute_never_carries(stored: Any) -> None:
    """The device's timeout read raw: any other value — out of 1-60, 0.5, 5, text (hand-edited,
    even "1"), a flag, NaN — refuses. The parser's cautious "1 min" is not the device's lapse."""
    control = _control(PICKED, Connection.OTHER_ENTITY, hand_back_timeout_min=stored)
    assert not _carries(control)


@pytest.mark.parametrize("stored", [0, 0.5, 2, 5, 60, 61, -1, "abc", "1", True, False, NAN, INF])
def test_ems_esp_with_a_timeout_that_is_not_one_minute_never_carries(stored: Any) -> None:
    """A user who raised EMS-ESP's timeout has a device that holds longer than its file says."""
    control = _control(EMS_ESP, Connection.EMS_ESP, hand_back_timeout_min=stored)
    assert not _lapses(control)


@pytest.mark.parametrize("stored", [None, ""])
def test_a_picked_entity_with_no_timeout_stored_never_carries(stored: Any) -> None:
    """Nothing stored counts only where the checked file declares the device's minute: not for
    another entity, whose file knows nothing."""
    section = {k: v for k, v in PICKED.items() if k != "hand_back_timeout_min"}
    control = _control(section, Connection.OTHER_ENTITY, hand_back_timeout_min=stored)
    assert not _carries(control)


def test_a_picked_entity_with_nothing_stored_does_not_carry_with_the_timeout_key_absent() -> None:
    section = {k: v for k, v in PICKED.items() if k != "hand_back_timeout_min"}
    assert not _carries(_control(section, Connection.OTHER_ENTITY))
    assert not _carries(_control(section, None))  # an entry stored before the connection question


def test_esphome_never_carries() -> None:
    """Held setpoint and heating switch, a value hand-back: the ESP keeps its last values."""
    section = EMS_ESP | {
        "hand_back": "value",
        "hand_back_value": 0,
        "hand_back_value_effect": "own_control",
        "ch_entity": "switch.heat_on",
        "ch_write_type": "held",
        "esphome_safe_start": True,
    }
    assert not _carries(_control(section, Connection.ESPHOME))
    # even a section that would otherwise lapse, stored under the ESPHome connection
    assert not _carries(_control(EMS_ESP | {"hand_back_timeout_min": 1}, Connection.ESPHOME))


def test_the_relay_never_carries() -> None:
    control = _control(RELAY, Connection.RELAY)
    assert not _carries(control)
    assert not lapses_by_itself(control, 60.0)
    assert not _carries(_control(RELAY, None))


def test_a_save_that_moves_a_gateway_to_the_relay_path_never_carries() -> None:
    """Mixed-up: a gateway's keys with the relay path stored."""
    section = OTGW_STANDALONE | RELAY
    assert not _carries(_control(section, Connection.RELAY))


@pytest.mark.parametrize(
    "changes",
    [
        {"topology": "virtual"},  # not a gateway topology on a gateway path
        {"topology": None},  # a topology missing
        {"topology": "nonsense"},
        {"thermostat_kind": "on_off"},  # an on/off contact: the gateway's CH=0 would mask it
        {"thermostat_kind": "unknown"},  # "I don't know"
        {"thermostat_kind": None},  # no answer
        {"thermostat_kind": "nonsense"},
        {"thermostat_kind": 7},
        {"thermostat_kind": "opentherm"},  # stand-alone with a thermostat: contradictory
    ],
    ids=[
        "virtual", "no_topology", "bad_topology", "on_off", "dont_know", "no_answer",
        "bad_answer", "wrong_type_answer", "contradicts_standalone",
    ],
)  # fmt: skip
@pytest.mark.parametrize("path", [OTGW_STANDALONE, MQTT_STANDALONE], ids=["gw", "mqtt"])
def test_a_gateway_topology_control_does_not_allow_never_carries(
    path: dict[str, Any], changes: dict[str, Any]
) -> None:
    connection = Connection.OPENTHERM_GW if path is OTGW_STANDALONE else Connection.OTGW_MQTT
    try:
        control = _control(path, connection, **changes)
    except ValueError:
        return  # a topology the parser refuses outright is no carry
    assert not _carries(control)


def test_with_a_thermostat_the_other_contradiction_never_carries() -> None:
    control = _control(OTGW_WITH_THERMOSTAT, Connection.OPENTHERM_GW, thermostat_kind="none")
    assert not _carries(control)
    for kind in ("on_off", "unknown", None):
        control = _control(OTGW_WITH_THERMOSTAT, Connection.OPENTHERM_GW, thermostat_kind=kind)
        assert not _carries(control), kind


def test_a_timeout_on_a_gateway_section_is_never_read_for_the_gateway() -> None:
    """Mixed-up: a stored entity timeout of 5 min beside a gateway's keys does not touch the
    gateway's own minute (the gateway path has no device timeout), and one of 1 min does not
    make an entity route of a gateway."""
    control = _control(OTGW_STANDALONE, Connection.OPENTHERM_GW, hand_back_timeout_min=5)
    assert route_lapse_s(control) == 60.0
    assert _carries(control)


# --- carry_route ---------------------------------------------------------------------------------


def _same(first: ControlOptions, second: ControlOptions) -> bool:
    forward = carry_route(first) == carry_route(second)
    assert forward == (carry_route(second) == carry_route(first))  # swapped: the same answer
    return forward


def test_the_route_is_a_tuple_and_equal_for_equal_options() -> None:
    first = _control(PICKED, Connection.OTHER_ENTITY)
    second = _control(PICKED, Connection.OTHER_ENTITY)
    assert isinstance(carry_route(first), tuple)
    assert carry_route(first) == carry_route(second)
    assert hash(carry_route(first)) == hash(carry_route(second))


@pytest.mark.parametrize(
    ("section", "connection"),
    [
        (OTGW_WITH_THERMOSTAT, Connection.OPENTHERM_GW),
        (MQTT_STANDALONE, Connection.OTGW_MQTT),
        (PICKED, Connection.OTHER_ENTITY),
        (EMS_ESP, Connection.EMS_ESP),
    ],
    ids=["otgw", "mqtt", "picked", "ems_esp"],
)
@pytest.mark.parametrize(
    "changes",
    [
        {"curve": {"slope": 1.8, "shift": 2.0}},
        {"hard_min": 30.0},
        {"hard_max": 80.0},
        {"decision_interval_min": 10.0},
        {"ramp_k_per_min": 2.0},
        {"vt_boiler_helper": "input_boolean.other_helper"},
        {"restart_entity": "sensor.gateway_uptime"},
        {"alarm_reactions": {"write_ignored": "hand_back"}},
    ],
    ids=["curve", "lowest", "highest", "interval", "ramp", "helper", "restart", "reaction"],
)
def test_options_that_differ_only_outside_the_route_keep_the_carry(
    section: dict[str, Any], connection: str, changes: dict[str, Any]
) -> None:
    """The curve, the limits, the decision interval and the like are the new options' own: the
    route is the same, the carry stays."""
    assert _same(_control(section, connection), _control(section, connection, **changes))


def test_a_circuits_name_or_a_zones_thermometer_is_outside_the_route() -> None:
    other = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (Circuit("hall", unmixed_underfloor=False),),
        (Zone("climate.other_room", "hall"),),
    )
    for section, connection in (
        (OTGW_STANDALONE, Connection.OPENTHERM_GW),
        (PICKED, Connection.OTHER_ENTITY),
    ):
        assert _same(_control(section, connection), _control(section, connection, other))


def _differs(base: dict[str, Any], connection: str | None, **changes: Any) -> None:
    first = _control(base, connection)
    keep = changes.pop("_connection", connection)
    second = _control(base, keep, **changes)
    assert not _same(first, second), changes


def test_each_part_of_a_gateways_route_changed_alone_changes_the_route() -> None:
    gw = Connection.OPENTHERM_GW
    _differs(OTGW_STANDALONE, gw, gateway_id="gw2")
    _differs(OTGW_STANDALONE, gw, gateway_id=None)
    _differs(OTGW_STANDALONE, gw, confirmed_entity="sensor.other_read_back")
    _differs(OTGW_STANDALONE, gw, confirmed_entity=None)
    _differs(OTGW_STANDALONE, gw, ch_confirmed_entity="binary_sensor.ch_read_back")
    _differs(OTGW_STANDALONE, gw, topology="gateway_with_thermostat")
    _differs(OTGW_STANDALONE, gw, thermostat_kind="opentherm")
    _differs(OTGW_STANDALONE, gw, thermostat_kind="on_off")
    _differs(OTGW_STANDALONE, gw, thermostat_kind=None)
    _differs(OTGW_STANDALONE, gw, _connection=None)  # the connection


def test_each_part_of_the_firmwares_route_changed_alone_changes_the_route() -> None:
    mq = Connection.OTGW_MQTT
    _differs(MQTT_STANDALONE, mq, mqtt_top="other-top")
    _differs(MQTT_STANDALONE, mq, mqtt_node="node2")
    _differs(MQTT_STANDALONE, mq, mqtt_top=None)
    _differs(MQTT_STANDALONE, mq, confirmed_entity="sensor.other_read_back")
    _differs(MQTT_STANDALONE, mq, ch_confirmed_entity="binary_sensor.ch_read_back")
    _differs(MQTT_STANDALONE, mq, _connection=None)


def test_a_gateway_and_the_firmware_are_different_routes() -> None:
    """The write path alone: the same read-back, topology and answer."""
    gw = _control(OTGW_STANDALONE, Connection.OPENTHERM_GW)
    mqtt = _control(
        OTGW_STANDALONE | {"write_path": "otgw_mqtt", "mqtt_top": "t", "mqtt_node": "n"},
        Connection.OPENTHERM_GW,
    )
    assert not _same(gw, mqtt)
    entity = _control(
        OTGW_STANDALONE | {"write_path": "entity", "setpoint_entity": "number.flow_target"},
        Connection.OPENTHERM_GW,
    )
    assert not _same(gw, entity)


def test_each_part_of_an_entity_route_changed_alone_changes_the_route() -> None:
    other = Connection.OTHER_ENTITY
    base = PICKED | {"ch_entity": "switch.heat_on", "ch_write_type": "expiring"}
    _differs(base, other, setpoint_entity="number.other_target")  # a rename in the route
    _differs(base, other, setpoint_entity=None)
    _differs(base, other, ch_entity="switch.other_heat")
    _differs(base, other, ch_entity=None)  # heating switch written or not
    _differs(base, other, hand_back_entity="switch.external")  # the external switch
    _differs(base, other, confirmed_entity="sensor.other_read")
    _differs(base, other, confirmed_entity=None)
    _differs(base, other, ch_confirmed_entity="binary_sensor.ch_read")
    _differs(base, other, write_type="held")
    _differs(base, other, ch_write_type="held")
    _differs(base, other, ch_write_type="unknown")  # the heating switch no longer written
    _differs(
        base, other, hand_back="value", hand_back_value=0, hand_back_value_effect="own_control"
    )
    _differs(
        base, other, hand_back="switch", hand_back_entity="switch.external",
        hand_back_entity_write_type="expiring",
    )  # fmt: skip
    _differs(base, other, hand_back_timeout_min=2)  # the device's timeout
    _differs(base, other, hand_back_timeout_min=None)
    _differs(base, other, hand_back_timeout_min="abc")
    _differs(base, other, _connection=Connection.EMS_ESP)  # the connection
    _differs(base, other, _connection=None)


def test_a_switch_written_or_not_is_part_of_the_route() -> None:
    """The same heating switch entity, declared expiring against declared unknown (not written)."""
    other = Connection.OTHER_ENTITY
    written = _control(PICKED, other, ch_entity="switch.heat_on", ch_write_type="expiring")
    unwritten = _control(PICKED, other, ch_entity="switch.heat_on", ch_write_type="unknown")
    assert not _same(written, unwritten)


def test_the_relays_route_is_its_entity() -> None:
    assert _same(_control(RELAY, Connection.RELAY), _control(RELAY, Connection.RELAY))
    assert not _same(
        _control(RELAY, Connection.RELAY),
        _control(RELAY, Connection.RELAY, relay_entity="switch.other_relay"),
    )


def test_options_with_a_gateway_and_an_mqtt_topic_both_set_compare_by_the_path_in_use() -> None:
    """Mixed-up: keys of the path not in use are leftovers; they do not make a new route."""
    gw = _control(OTGW_STANDALONE | {"mqtt_top": "a", "mqtt_node": "x"}, Connection.OPENTHERM_GW)
    gw_other = _control(
        OTGW_STANDALONE | {"mqtt_top": "b", "mqtt_node": "y"}, Connection.OPENTHERM_GW
    )
    assert _same(gw, gw_other)
    firmware = _control(MQTT_STANDALONE | {"gateway_id": "gw1"}, Connection.OTGW_MQTT)
    firmware_other = _control(MQTT_STANDALONE | {"gateway_id": "gw9"}, Connection.OTGW_MQTT)
    assert _same(firmware, firmware_other)
    # and the path in use still counts
    assert not _same(
        gw,
        _control(OTGW_STANDALONE | {"mqtt_top": "a", "gateway_id": "gw9"}, Connection.OPENTHERM_GW),
    )
    assert not _same(
        firmware,
        _control(MQTT_STANDALONE | {"gateway_id": "gw1", "mqtt_top": "z"}, Connection.OTGW_MQTT),
    )


def test_a_renamed_route_entity_changes_the_route_and_one_outside_it_does_not() -> None:
    """The rename follower writes the options: an entity in the route changes ``carry_route``
    (so that write hands back through the new ID); a renamed entity outside it — here the
    gateway's restart indicator — keeps the carry (R1.7)."""
    old = _control(PICKED, Connection.OTHER_ENTITY, restart_entity="sensor.up_old")
    outside = _control(PICKED, Connection.OTHER_ENTITY, restart_entity="sensor.up_new")
    inside = _control(
        PICKED | {"restart_entity": "sensor.up_old"},
        Connection.OTHER_ENTITY,
        setpoint_entity="number.flow_target_renamed",
    )
    assert _same(old, outside)
    assert not _same(old, inside)
    # the read-back renamed
    assert not _same(
        old,
        _control(
            PICKED | {"restart_entity": "sensor.up_old"},
            Connection.OTHER_ENTITY,
            confirmed_entity="sensor.renamed",
        ),
    )


def test_swapped_old_and_new_give_the_same_answer_everywhere() -> None:
    pairs = [
        (
            _control(OTGW_STANDALONE, Connection.OPENTHERM_GW),
            _control(MQTT_STANDALONE, Connection.OTGW_MQTT),
        ),
        (_control(PICKED, Connection.OTHER_ENTITY), _control(EMS_ESP, Connection.EMS_ESP)),
        (_control(PICKED, Connection.OTHER_ENTITY), _control(RELAY, Connection.RELAY)),
        (parse_control({}, RADIATORS, None), _control(PICKED, Connection.OTHER_ENTITY)),
    ]
    for first, second in pairs:
        assert carry_route(first) == carry_route(first)
        assert (carry_route(first) == carry_route(second)) is (
            carry_route(second) == carry_route(first)
        )
        assert carry_route(first) != carry_route(second)


def test_options_not_configured_never_share_a_route_with_a_configured_one() -> None:
    """The saved options lost their write path: the route differs, whatever the old was."""
    empty = parse_control({}, RADIATORS, None)
    for section, connection in (
        (OTGW_STANDALONE, Connection.OPENTHERM_GW),
        (PICKED, Connection.OTHER_ENTITY),
        (RELAY, Connection.RELAY),
    ):
        assert not _same(empty, _control(section, connection))


def test_the_routes_lapse_is_part_of_the_route() -> None:
    """The lapse ``L`` rides in ``carry_route``: the same options under a device that lapses
    differently (the timeout alone is its own part; here the file's, read back through the
    window) cannot be taken for one another."""
    short = _control(PICKED, Connection.OTHER_ENTITY)
    longer = _control(PICKED, Connection.OTHER_ENTITY, hand_back_timeout_min=5)
    assert route_lapse_s(short) == 60.0
    assert route_lapse_s(longer) != route_lapse_s(short)
    assert not _same(short, longer)
