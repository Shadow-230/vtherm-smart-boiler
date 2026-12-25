"""T3 of the device templates (``docs/en/development/plans/plan-t-device-templates-2.md``): the
shipped files in ``device_templates/`` load and pass their check, and each says what the code's
own tables and constants say today — the ones the later steps replace —, so the two cannot drift
apart. A file the check refuses, or cannot read, is left out and told. The cards in
``device-connections.md``, in English and in Polish, show each file as it is. T4: what a
connection can do — its modes, class, topologies and write path — is the file's, as T2 recorded
it. T5: what the forms ask and suggest is the file's. T6: the safety layer control runs with is
the file's. T7: how control writes — a gateway's commands, topic and payloads, and each value's
repeat — is the file's. T8: how the readings are taken — the topics heard, the gateway's own
entities, their zero rule and fault gate, the "never repeats" warning — is the file's."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import pytest
import yaml

from custom_components.vtherm_smart_boiler import config_flow as flow
from custom_components.vtherm_smart_boiler import device_template_loader as loader
from custom_components.vtherm_smart_boiler.const import MQTT_DOMAIN, OPENTHERM_GW_DOMAIN
from custom_components.vtherm_smart_boiler.control_config import (
    CONFIRMATION_BLOCKERS,
    CONNECTION_READINGS,
    CONTROL_DEFAULTS,
    EMS_ESP_FIELDS,
    EMS_ESP_TOPICS,
    ESPHOME_SAFE_START,
    KEEPALIVE_S,
    OFF_AS_LOW_SETPOINT_ALLOWED,
    OTGW_CH_REFRESH_S,
    OTGW_PATHS,
    OTGW_TOPICS,
    PATH_READINGS,
    PATH_SAFETY,
    PATH_TOPOLOGIES,
    PATH_WRITING,
    RELEASE_JUDGED_BY,
    ROUTE_ALIASES,
    Connection,
    ConnectionReadings,
    ConnectionSafety,
    ConnectionWriting,
    ControlMode,
    ControlOptions,
    Suggestions,
    Topology,
    WritePath,
    _off_setpoint,
    abilities_from_file,
    boiler_class_for,
    config_blockers,
    connection_abilities,
    connection_form,
    connection_modes,
    connection_topologies,
    connection_write_path,
    control_writing,
    fixed_keys,
    gateway_read_back_confirms,
    gateway_release_hands_back,
    heating_writes,
    off_as_low_setpoint_allowed,
    offered_connections,
    parse_control,
    readings_for,
    safety_for,
    safety_from_file,
    use_device_files,
    writing_for,
)
from custom_components.vtherm_smart_boiler.core import device_template as dt
from custom_components.vtherm_smart_boiler.core.freshness import FRESHNESS_CAP_S, PAUSE_FACTOR
from custom_components.vtherm_smart_boiler.core.guards import HELD_REFRESH_S, WriteType
from custom_components.vtherm_smart_boiler.core.hand_back import DEVICE_TIMEOUT_DEFAULT_S
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    Installation,
)
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.transport.mqtt_reports import report_topics
from custom_components.vtherm_smart_boiler.transport.writers import (
    OTGW_MIN_SETPOINT,
    OTGW_SERVICES,
    gateway_floor,
)

ROOT = Path(__file__).resolve().parents[1]
TRANSLATIONS = loader.FOLDER.parent / "translations"
RECORD = json.loads(
    (ROOT / "tests/integration/connections_record.json").read_text(encoding="utf-8")
)
LOADED = loader.load_templates()
# Every route the shipped files give (T10: the connections, by their files).
CONNECTIONS = [route for template in LOADED.templates for route in template.route_ids]


def _route(connection: str) -> tuple[dt.DeviceTemplate, Mapping[str, Any]]:
    found = LOADED.route(connection)
    assert found is not None, connection
    return found


def _behaviour(connection: str, section: str) -> Mapping[str, Any]:
    return _route(connection)[0].behaviour.get(section, {})


def _path(connection: str) -> WritePath | None:
    """The write path the route's transport writes through."""
    path = dt.TRANSPORT_PATHS[_route(connection)[1]["transport"]["type"]]
    return None if path is None else WritePath(path)


def _options(connection: str, mode: ControlMode | None = None) -> dict[str, Any]:
    boiler: dict[str, Any] = {"connection": connection}
    if mode is not None:
        boiler["control_mode"] = mode.value
    return {"boiler": boiler}


# --- The files load -----------------------------------------------------------------------------


def test_the_shipped_files_load_and_pass() -> None:
    """Seven devices, one file each; the OpenTherm Gateway's has two routes."""
    assert LOADED.broken == ()
    files = sorted(path.name for path in loader.FOLDER.iterdir())
    assert files == sorted(f"{t.id}{loader.SUFFIX}" for t in LOADED.templates)
    assert len(LOADED.templates) == 7


def test_each_connection_is_one_route() -> None:
    """Every connection an entry stores is exactly one route's ``id``: no entry moves. T10: the
    routes the code names are among them; the form offers every route the files give. T11:
    except a route kept as another name, whose file names the route it is another name for."""
    ids = [route for template in LOADED.templates for route in template.route_ids]
    assert len(ids) == len(set(ids))
    assert sorted(ids) == sorted(RECORD["connections"])
    assert {c.value for c in Connection} <= set(ids)
    assert set(ROUTE_ALIASES) <= set(ids)
    assert {route.value for route in ROUTE_ALIASES.values()} <= set(offered_connections())
    assert sorted(offered_connections()) == sorted(set(ids) - set(ROUTE_ALIASES))
    assert LOADED.route("a_route_no_file_gives") is None
    assert LOADED.route("opentherm_gw")[0] is LOADED.route("otgw_mqtt")[0]  # type: ignore[index]


def test_every_name_and_hint_is_translated() -> None:
    """The keys a file names exist in every language (the key-parity test keeps them equal)."""
    for path in sorted(TRANSLATIONS.glob("*.json")):
        texts = json.loads(path.read_text(encoding="utf-8"))
        for template in LOADED.templates:
            for key in dt.text_keys(template):
                node: Any = texts
                for part in key.split("."):
                    node = node[part]
                assert isinstance(node, str), (path.name, key)
                assert node, (path.name, key)


def test_the_words_match_the_code() -> None:
    """The words a file may use for what the code already names."""
    assert dt.TOPOLOGIES == {t.value for t in Topology}
    assert dt.CONTROL_MODES == {m.value for m in ControlMode}
    assert {path for path in dt.TRANSPORT_PATHS.values() if path} == {p.value for p in WritePath}
    assert dt.WRITE_TYPES == {t.value for t in WriteType}
    assert dt.BOILER_CLASSES - {"by_mode"} <= {c.value for c in BoilerClass}
    assert dt.SETUP_FIELDS == {*flow.ALL_TOPIC_KEYS, flow.GATEWAY_ID}
    assert dt.CONFIRMATIONS == set(CONFIRMATION_BLOCKERS)
    assert dt.SIGNALS == {s.value for s in Signal}


# --- What a connection can do (the plan's T4) ---------------------------------------------------


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_modes_class_and_path(connection: str) -> None:
    """The modes, the class by mode and the write path come from the file, as T2 recorded
    them; the code's lookups give the file's (the run read the shipped files)."""
    _template, route = _route(connection)
    abilities = LOADED.abilities()[connection]
    record = RECORD["connections"][connection]
    assert [m.value for m in abilities.modes] == list(route["control_modes"]) == record["modes"]
    assert connection_modes(connection) == abilities.modes
    by_mode = {m.value: abilities.class_for(m).value for m in abilities.modes}
    assert by_mode == record["class"]
    for mode in abilities.modes:
        assert boiler_class_for(connection, mode) is abilities.class_for(mode)
    if route["boiler_class"] == "by_mode":
        assert by_mode == {"full": "flow_setpoint", "monitor": "read_only"}
    else:
        assert set(by_mode.values()) == {route["boiler_class"]}
    assert abilities.write_path is _path(connection) is connection_write_path(connection)
    assert record["write_path"] == (abilities.write_path.value if abilities.write_path else None)


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_topologies(connection: str) -> None:
    """What the form offers and the check takes: the device's topologies — the virtual one
    alone for a controller on Home Assistant's side, which the form then does not ask; none
    for the relay and the read-only route. T2 recorded the write path's, and the topology
    asked only where the connection does not decide it."""
    template = _route(connection)[0]
    own = {Topology(t) for t in template.behaviour.get("topologies", ())}
    assert connection_topologies(connection) == own
    expected = {
        Connection.ESPHOME: {Topology.VIRTUAL},
        Connection.EMS_ESP: {Topology.VIRTUAL},
        Connection.RELAY: set(),
        Connection.READ_ONLY: set(),
    }.get(connection)
    path = _path(connection)
    assert path is not None or expected == set()
    if expected is None:
        assert path is not None
        expected = set(PATH_TOPOLOGIES[path])
    assert own == expected
    record = RECORD["connections"][connection]
    assert {t.value for t in own} <= set(record["topologies"])
    for mode in record["modes"]:
        asked = "topology" in record["interface_fields"][mode]
        assert asked is (mode != "monitor" and bool(own) and own != {Topology.VIRTUAL})


# --- Forms and suggestions (the plan's T5) ------------------------------------------------------


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_setup_fields(connection: str) -> None:
    """The interface form's own fields are the route's setup fields (T5): with control wanted
    and two gateways set up, all of them; as T2 recorded them, with one gateway — taken without
    asking —, all but the gateway."""
    _template, route = _route(connection)
    own = tuple(route["setup_fields"])
    assert flow.setup_fields(_options(connection)) == own
    mode = connection_modes(connection)[0]
    asked = flow.interface_fields(_options(connection, mode), gateways=2)
    assert set(own) == set(asked) & dt.SETUP_FIELDS
    for fields in RECORD["connections"][connection]["interface_fields"].values():
        assert set(fields) & dt.SETUP_FIELDS == set(own) - {flow.GATEWAY_ID}


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_entity_defaults_and_fixed_write_types(connection: str) -> None:
    """The write types and the hand-back the writable-entity form starts from, and the ones it
    does not ask, are the file's (T5), as T2 recorded them; a route that writes another way
    gives the form nothing."""
    _template, route = _route(connection)
    form = connection_form(connection)
    assert form is not None
    fixed: dict[str, str] = {}
    if route["transport"]["type"] != "entity":
        assert (form.write_type, form.ch_write_type) == (WriteType.UNKNOWN, WriteType.UNKNOWN)
        assert (form.fixed, form.hand_back, form.hand_back_timeout_s) == ((), None, None)
    else:
        setpoint = _behaviour(connection, "setpoint")
        ch = _behaviour(connection, "ch")
        hand_back = _behaviour(connection, "hand_back")
        assert form.write_type.value == setpoint["write_type"]
        assert form.ch_write_type.value == ch["write_type"]
        assert (form.hand_back and form.hand_back.value) == hand_back.get("method")
        assert form.hand_back_timeout_s == hand_back.get("timeout_s")
        fixed = {
            key: section["write_type"]
            for key, section in (("write_type", setpoint), ("ch_write_type", ch))
            if section["fixed"]
        }
    assert flow.fixed_write_types(_options(connection)) == fixed
    assert RECORD["connections"][connection]["fixed_write_types"] == fixed


def test_the_gateways_write_types() -> None:
    """``parse_control``'s gateway branch, as T2 recorded it: ``CS`` lapses, ``CH=`` is held —
    from the file (T7), as the path's own (``PATH_WRITING``) where no checked file gives it."""
    for connection in (Connection.OPENTHERM_GW, Connection.OTGW_MQTT):
        control = RECORD["walks"][f"{connection}/gateway_standalone/full"]["control"]
        assert _behaviour(connection, "setpoint")["write_type"] == control["write_type"]
        assert _behaviour(connection, "ch")["write_type"] == control["ch_write_type"]
        own = PATH_WRITING[WritePath(connection)]
        assert (own.write_type, own.ch_write_type) == (WriteType.EXPIRING, WriteType.HELD)
        assert (own.repeat_s, own.ch_repeat_s) == (KEEPALIVE_S, OTGW_CH_REFRESH_S)


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_safety_ticks_and_hints(connection: str) -> None:
    """The ticks to confirm — ESPHome's safe start alone — and the signals step's hint, one per
    connection, are the file's (T5)."""
    template, route = _route(connection)
    form = connection_form(connection)
    assert form is not None
    must = tuple(template.behaviour.get("safety", {}).get("must_confirm", ()))
    assert form.must_confirm == must
    assert must == ((ESPHOME_SAFE_START,) if connection == Connection.ESPHOME else ())
    hint = f"selector.signal_hint.options.{connection}"
    assert form.hint == route["texts"]["hint"] == hint
    # The device's known limits, which the Heating panel lists (the owner's choice of 2026-12-05).
    limits = tuple(template.behaviour.get("safety", {}).get("known_limits", ()))
    assert form.known_limits == limits == KNOWN_LIMITS.get(template.id, ())


# What each shipped device file names as its known limits; the other files name none.
KNOWN_LIMITS = {
    "otgw": ("read_back_is_gateway_echo",),
    "esphome_opentherm": ("low_setpoint_leaves_ch_enabled",),
    # W32 (R6.5): and the one to check on one's own boiler before control is switched on
    "ems_esp": ("setpoint_only_below_panel_setting", "may_keep_setpoint_or_ignore_off"),
}


def test_a_known_limit_without_its_text_is_refused() -> None:
    """A file naming a limit the English texts do not have is refused, and says which; one the
    texts have passes."""
    data = _shipped("otgw.yaml")
    data["behaviour"]["safety"]["known_limits"] = ["read_back_is_gateway_echo", "no_such_limit"]
    with pytest.raises(loader.TemplateError, match=f"{loader.LIMIT_WITHOUT_TEXT}: no_such_limit"):
        loader.check_template(data, "otgw.yaml")
    with pytest.raises(loader.TemplateError, match=loader.LIMIT_WITHOUT_TEXT):
        loader.check_template(_shipped("otgw.yaml"), "otgw.yaml", limits=())
    assert loader.check_template(
        _shipped("otgw.yaml"), "otgw.yaml", limits=("read_back_is_gateway_echo",)
    )


def test_the_texts_name_exactly_the_shipped_limits() -> None:
    """Every limit the English texts have is one a shipped file names, and each one a file
    names has its text — in every language (the key-parity test keeps them equal)."""
    named = {limit for limits in KNOWN_LIMITS.values() for limit in limits}
    assert loader.limit_texts() == named
    for path in sorted(TRANSLATIONS.glob("*.json")):
        texts = json.loads(path.read_text(encoding="utf-8"))
        assert set(texts["selector"]["known_limit"]["options"]) == named, path.name


@pytest.mark.parametrize(
    "content",
    [
        None,  # no file
        "{not json",
        "[]",
        '{"selector": {}}',
        '{"selector": {"known_limit": {"options": ["a_limit"]}}}',
    ],
)
def test_texts_that_cannot_be_read_name_no_limit(tmp_path: Path, content: str | None) -> None:
    """Without the texts, every file that names a limit is refused: its connections monitor
    only; the others load."""
    texts = tmp_path / "en.json"
    if content is not None:
        texts.write_text(content, encoding="utf-8")
    assert loader.limit_texts(texts) == frozenset()
    loaded = loader.load_templates(texts=texts)
    assert sorted(item.name for item in loaded.broken) == sorted(
        f"{name}{loader.SUFFIX}" for name in KNOWN_LIMITS
    )
    assert all(loader.LIMIT_WITHOUT_TEXT in item.problem for item in loaded.broken)
    assert len(loaded.templates) == len(LOADED.templates) - len(KNOWN_LIMITS)


def test_an_empty_text_is_no_text(tmp_path: Path) -> None:
    texts = tmp_path / "en.json"
    options = {"read_back_is_gateway_echo": "", "low_setpoint_leaves_ch_enabled": 1, "x": "X"}
    texts.write_text(json.dumps({"selector": {"known_limit": {"options": options}}}))
    assert loader.limit_texts(texts) == {"x"}


def test_the_gateway_suggestions() -> None:
    """The integration's entities by unique ID: the forms find them by the file's keys (T5),
    each a field of the signals' form."""
    _template, route = _route(Connection.OPENTHERM_GW)
    form = connection_form(Connection.OPENTHERM_GW)
    assert form is not None
    assert route["suggest"]["by"] == form.suggest.by == "registry_unique_id"
    keys = {field: (k["domain"], k["key"]) for field, k in route["suggest"]["keys"].items()}
    assert dict(form.suggest.keys) == keys
    assert set(keys) <= set(flow.SIGNAL_FIELDS)


def test_the_otgw_firmware_suggestions_and_topics_are_one_list() -> None:
    """One topic list (decision 4 of 2026-11-30): the forms suggest by the topics the file
    listens to (T5) — every signal by its own, the hot-water setpoint's control by the
    setpoint's —, under the file's prefix, with the file's domains last; the report times
    listen to the same topics (T8, ``test_the_topics_listened_to``), and the code's own list
    that stands in for them (``OTGW_TOPICS``) is the same."""
    _template, route = _route(Connection.OTGW_MQTT)
    form = connection_form(Connection.OTGW_MQTT)
    assert form is not None
    listen = dict(route["readings"]["listen"])
    assert listen == {signal.value: label for signal, label in OTGW_TOPICS.items()}
    assert form.suggest.by == "mqtt_topic"
    assert form.suggest.prefix == route["readings"]["listen_prefix"]
    extra = {field: listen[signal] for field, signal in route["suggest"]["keys"].items()}
    assert dict(form.suggest.labels) == listen | extra
    assert set(dict(form.suggest.labels)) <= set(flow.SIGNAL_FIELDS)
    last = {field: tuple(domains) for field, domains in route["suggest"]["last_domains"].items()}
    assert dict(form.suggest.last_domains) == last


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_no_other_connection_suggests(connection: str) -> None:
    if connection in (Connection.OPENTHERM_GW, Connection.OTGW_MQTT):
        return
    _template, route = _route(connection)
    assert route.get("suggest", {}).get("by", "none") == "none"
    form = connection_form(connection)
    assert form is not None
    assert form.suggest == Suggestions()


# --- Safety parameters (the plan's T6) ----------------------------------------------------------


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_repeats(connection: str) -> None:
    """``KEEPALIVE_S`` for a lapsing value; ``OTGW_CH_REFRESH_S`` for the gateways' ``CH=``;
    a held one without its own repeat is refreshed by the code (``HELD_REFRESH_S``). The
    shipped files give the code's own repeats (T7 takes them from the files)."""
    for name in ("setpoint", "ch"):
        section = _behaviour(connection, name)
        repeat = section.get("repeat_every_s")
        if section.get("write_type") == "expiring":
            assert repeat == KEEPALIVE_S
        elif name == "ch" and _path(connection) in OTGW_PATHS:
            assert repeat == OTGW_CH_REFRESH_S
        else:
            assert repeat is None, (connection, name)


def _options_of(connection: str, **given: Any) -> ControlOptions:
    """Control options through the route's write path."""
    return ControlOptions(connection=connection, write_path=_path(connection), **given)


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_the_safety_layer_is_the_files(connection: str) -> None:
    """T6: control runs with the file's safety layer, through the route's write path. It is
    the write path's own (``PATH_SAFETY``, for entries stored before the connection question
    and a route no checked file gives) but for what a device adds: the gateway's lowest lapsing
    setpoint, EMS-ESP's own "off", the hand-back an entity's form starts from."""
    template, _route_of = _route(connection)
    abilities = LOADED.abilities()[connection]
    path = _path(connection)
    assert abilities.safety == safety_from_file(template.behaviour)
    if path is None:
        assert safety_for(connection, path) == ConnectionSafety()
        return
    assert safety_for(connection, path) == abilities.safety
    assert safety_for(connection, path.value) == abilities.safety
    own = PATH_SAFETY[path]
    differs = {
        name
        for name in ConnectionSafety.__dataclass_fields__
        if getattr(abilities.safety, name) != getattr(own, name)
    }
    assert differs == {
        Connection.OPENTHERM_GW: {"min_c"},
        Connection.OTGW_MQTT: {"min_c"},
        Connection.ESPHOME: {"hand_back"},
        Connection.EMS_ESP: {"off_method", "off_setpoint_c", "falls_back_s", "hand_back"},
    }.get(connection, set())


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_the_lowest_lapsing_setpoint(connection: str) -> None:
    """The gateways' lowest lapsing setpoint is the file's, never below ``OTGW_MIN_SETPOINT``
    — their writers' own floor (T6): an override between 0 and it would never lapse; 0 is the
    release, the last part of the gateway's release."""
    setpoint = _behaviour(connection, "setpoint")
    options = _options_of(connection)
    if _path(connection) in OTGW_PATHS:
        assert setpoint["min_c"] == OTGW_MIN_SETPOINT == gateway_floor(options)
        assert setpoint["zero_releases"] is True
        assert gateway_release_hands_back(options)
    else:
        assert "min_c" not in setpoint
        assert not setpoint.get("zero_releases")
        assert not gateway_release_hands_back(options)


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_off_and_its_fall_back(connection: str) -> None:
    """How "off" is written is the file's (T6): with the gateway's flag, the relay, a heating
    switch, or — EMS-ESP alone, the exception to decision 11 — its own setpoint 0 without a
    switch, allowed only with the setpoint declared expiring, as T2 recorded it."""
    ch = _behaviour(connection, "ch")
    path = _path(connection)
    if path is None:
        assert ch == {}
        return
    safety = safety_for(connection, path)
    assert safety.off_method == ch["off_method"]
    off = _off_setpoint({"off_setpoint": 25.0}, safety, False)
    assert _off_setpoint({"off_setpoint": 25.0}, safety, True) == 25.0  # with a switch
    if ch["off_method"] == "setpoint":
        assert off == ch["off_setpoint_c"] == 0.0
        assert RECORD["walks"][f"{connection}/full"]["control"]["loop"]["off_setpoint"] == 0
    else:
        assert off == 25.0
    assert not OFF_AS_LOW_SETPOINT_ALLOWED
    for write_type in WriteType:
        allowed = off_as_low_setpoint_allowed(_options_of(connection, write_type=write_type))
        assert allowed is ("falls_back_s" in ch and write_type is WriteType.EXPIRING)
    writes = heating_writes({"write_path": path.value}, connection)
    assert writes is (ch["off_method"] in ("gateway_flag", "relay"))
    assert flow.fixed_off(
        {"boiler": {"connection": connection}, "control": {"write_path": path.value}}
    ) is (ch["off_method"] == "setpoint")


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_hand_back_and_its_confirmation(connection: str) -> None:
    """What confirms a release is the file's (T6) — a gateway's own read-back, where the
    thermostat's request counts too; the user's read-back of the entity; the relay's own state
    — and what judges it (``RELEASE_JUDGED_BY``), kept while a hand-back is owed, is the stored
    path's own, the same. The timeout method's device timeout: the code's default."""
    hand_back = _behaviour(connection, "hand_back")
    path = _path(connection)
    if path is None:
        assert hand_back == {}
        return
    if hand_back.get("method") == "timeout":
        assert hand_back["timeout_s"] == DEVICE_TIMEOUT_DEFAULT_S
    expected = {
        WritePath.OPENTHERM_GW: "separate_read_back",
        WritePath.OTGW_MQTT: "separate_read_back",
        WritePath.ENTITY: "entity_read_back",
        WritePath.RELAY: "relay_state",
    }[path]
    assert hand_back["confirmed_by"] == expected == PATH_SAFETY[path].confirmed_by
    gateway = expected == "separate_read_back"
    assert gateway_read_back_confirms(_options_of(connection)) is gateway
    judged = set(fixed_keys(path, owed=True)) - set(fixed_keys(None, owed=True))
    assert judged == set(RELEASE_JUDGED_BY.get(expected, ()))
    assert ("thermostat_setpoint_entity" in judged) is gateway
    assert ("confirmed_entity" in judged) is (expected != "relay_state")


def set_at(where: str, value: Any) -> Callable[[dict[str, Any]], None]:
    """A change to a file's fields: ``value`` at the dotted path ``where``; ``None`` removes it."""

    def change(data: dict[str, Any]) -> None:
        *parents, last = where.split(".")
        node = data
        for part in parents:
            node = node[part]
        if value is None:
            del node[last]
        else:
            node[last] = value

    return change


def _changed(name: str, change: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((loader.FOLDER / name).read_text(encoding="utf-8"))
    change(data)
    return data


def use_changed_file(name: str, change: Callable[[dict[str, Any]], None]) -> None:
    """The run's device files with the shipped ``name`` changed, checked as the loader checks a
    file and used from now on; the next test starts from the shipped files again."""
    template = loader.check_template(_changed(name, change), name)
    abilities = dict(LOADED.abilities())
    for route_id in template.route_ids:
        route = template.route(route_id)
        assert route is not None
        abilities[route_id] = abilities_from_file(template.behaviour, route)
    use_device_files(abilities)


# Each safety rule (T6) with a shipped file that breaks it: the rule's name, or the schema's
# word for a field the format does not have.
SAFETY_REFUSED: list[tuple[str, str, Any, str]] = [
    # "Off" as a low setpoint only where the device falls back by itself, its setpoint lapsing.
    ("ems_esp.yaml", "behaviour.ch.falls_back_s", None, dt.OFF_SETPOINT_NEEDS_FALL_BACK),
    ("ems_esp.yaml", "behaviour.setpoint", {"write_type": "held", "fixed": True},
     dt.OFF_SETPOINT_NEEDS_FALL_BACK),
    # That "off" stays below any water control asks for heating.
    ("ems_esp.yaml", "behaviour.ch.off_setpoint_c", 10, dt.OFF_SETPOINT_TOO_HIGH),
    ("ems_esp.yaml", "behaviour.ch.off_setpoint_c", 60, dt.OFF_SETPOINT_TOO_HIGH),
    # The device leaves it by itself no later than its setpoint lapses.
    ("ems_esp.yaml", "behaviour.ch.falls_back_s", 86400, dt.FALL_BACK_WITHIN_EXPIRY),
    ("ems_esp.yaml", "behaviour.setpoint.expires_after_s", None, dt.FALL_BACK_WITHIN_EXPIRY),
    # The gateway's flag as "off" needs the gateway's release, and the thermostat terminals
    # asked so that an on/off contact, or "I don't know", blocks control.
    ("otgw.yaml", "behaviour.hand_back.method", "value", dt.GATEWAY_FLAG_NEEDS_RELEASE),
    ("otgw.yaml", "behaviour.topologies", ["virtual"], dt.GATEWAY_FLAG_NEEDS_TERMINALS),
    # A timeout hand-back needs a lapsing setpoint.
    ("esphome_opentherm.yaml", "behaviour.hand_back",
     {"method": "timeout", "timeout_s": 60, "confirmed_by": "entity_read_back"},
     dt.TIMEOUT_NEEDS_EXPIRING),
    # CH=1 before CS=0: the release's steps are the code's; the device must take 0 as its
    # release, and no file can name the steps.
    ("otgw.yaml", "behaviour.setpoint.zero_releases", False, dt.RELEASE_NEEDS_ZERO),
    ("otgw.yaml", "behaviour.hand_back.steps", ["cs_0", "ch_1"], "not a valid option"),
    # Only the read-back confirms; a gateway's is its own.
    ("esphome_opentherm.yaml", "behaviour.hand_back.confirmed_by", "none",
     dt.CONFIRMATION_NEEDS_READ_BACK),
    ("otgw.yaml", "behaviour.hand_back.confirmed_by", "entity_read_back",
     dt.MECHANISM_NOT_FOR_TRANSPORT),
    # The gateway's lowest lapsing setpoint never above the lowest water temperature.
    ("otgw.yaml", "behaviour.setpoint.min_c", 12, dt.MIN_ABOVE_LOWEST_WATER),
]  # fmt: skip


@pytest.mark.parametrize(("name", "where", "value", "rule"), SAFETY_REFUSED)
def test_a_shipped_file_that_breaks_a_safety_rule_is_refused(
    name: str, where: str, value: Any, rule: str
) -> None:
    """T6: the safety rules stay in the code, and refuse a file that breaks one — the loader
    leaves it out, so its connection monitors only (T4)."""
    with pytest.raises(loader.TemplateError, match=rule):
        loader.check_template(_changed(name, set_at(where, value)), name)


_INSTALLATION = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (Circuit("main"),))
# The writable entity's answers, with no heating switch: "off" is a low setpoint.
_ENTITY = {
    "write_path": "entity",
    "setpoint_entity": "number.boiler_setpoint",
    "write_type": "expiring",
    "confirmed_entity": "sensor.boiler_setpoint",
    "topology": "virtual",
    "hand_back": "timeout",
}


def _control(connection: str, **data: Any) -> ControlOptions:
    return parse_control(
        {**_ENTITY, **data},
        _INSTALLATION,
        None,
        connection=connection,
        control_mode=ControlMode.FULL,
    )


def test_the_devices_own_off_follows_its_file() -> None:
    """T6: "off" without a heating switch is the value the device's file gives — EMS-ESP's 0
    made 5 here —, not the option, in control and in the form alike; with a switch, the
    switch."""
    use_changed_file("ems_esp.yaml", set_at("behaviour.ch.off_setpoint_c", 5))
    control = _control(Connection.EMS_ESP)
    assert (control.loop.ch_writes, control.loop.off_setpoint) == (False, 5.0)
    assert off_as_low_setpoint_allowed(control)
    assert flow.fixed_off({"boiler": {"connection": "ems_esp"}, "control": _ENTITY})
    switch = _control(Connection.EMS_ESP, ch_entity="switch.boiler_heating", ch_write_type="held")
    assert switch.loop.ch_writes
    assert switch.loop.off_setpoint == CONTROL_DEFAULTS["off_setpoint"]


@pytest.mark.parametrize(("write_type", "allowed"), [("expiring", True), ("held", False)])
def test_another_device_stops_heating_by_its_own_setpoint_where_its_file_says(
    write_type: str, allowed: bool
) -> None:
    """T6: a device whose file says its own low setpoint stops heating, and that it falls back
    by itself, controls without a heating switch — only with its setpoint declared expiring
    (decision 11's rule, the code's). With the shipped file it needs a heating switch. The file
    here does not fix the setpoint's type: one it fixes wins over the one declared (T5)."""
    assert "no_heating_switch" in config_blockers(_control(Connection.OTHER_ENTITY), _INSTALLATION)
    setpoint = {"write_type": "expiring", "expires_after_s": 60, "repeat_every_s": 30}
    ch = {"write_type": "unknown", "off_method": "setpoint", "off_setpoint_c": 3,
          "falls_back_s": 60}  # fmt: skip
    use_changed_file(
        "other_entity.yaml",
        lambda data: data["behaviour"].update(setpoint=setpoint, ch=ch),
    )
    control = _control(Connection.OTHER_ENTITY, write_type=write_type)
    assert control.loop.off_setpoint == 3.0
    assert off_as_low_setpoint_allowed(control) is allowed
    blocked = "no_heating_switch" in config_blockers(control, _INSTALLATION)
    assert blocked is not allowed


def test_a_cleared_device_timeout_is_the_shortest_whatever_the_file() -> None:
    """The first half of T5 left it to T6: the form suggests the device file's timeout; a field
    the user cleared reads as the code's shortest, 1 min, whatever the file says — a release
    is judged no later than any device lets go, so a failed hand-back is told rather too early
    than too late (decision 5 of 0.2.3)."""
    use_changed_file("ems_esp.yaml", set_at("behaviour.hand_back.timeout_s", 600))
    form = connection_form(Connection.EMS_ESP)
    assert form is not None
    assert flow._hand_back_timeout_default(form) == 10.0
    assert _control(Connection.EMS_ESP).hand_back_timeout_s == DEVICE_TIMEOUT_DEFAULT_S == 60.0
    entered = _control(Connection.EMS_ESP, hand_back_timeout_min=10)
    assert entered.hand_back_timeout_s == 600.0


@pytest.mark.parametrize(
    ("kind", "blocker"),
    [("on_off", "thermostat_on_off"), ("unknown", "thermostat_kind_dont_know"),
     (None, "thermostat_kind_unknown"), ("none", None)],
)  # fmt: skip
@pytest.mark.parametrize("connection", [Connection.OPENTHERM_GW, Connection.OTGW_MQTT])
def test_the_gateway_flag_blocks_on_off_terminals(
    connection: str, kind: str | None, blocker: str | None
) -> None:
    """T6: the gateways stop heating by their flag (their file's), which the gateway keeps
    through the release's lapse: an on/off contact on the thermostat terminals, "I don't know"
    or no answer blocks control (decision 1)."""
    assert safety_for(connection, _path(connection)).off_method == "gateway_flag"
    data = {"write_path": connection, "topology": "gateway_standalone"}
    if kind is not None:
        data["thermostat_kind"] = kind
    control = parse_control(
        data, _INSTALLATION, None, connection=connection, control_mode=ControlMode.FULL
    )
    blockers = config_blockers(control, _INSTALLATION)
    kinds = {"thermostat_on_off", "thermostat_kind_dont_know", "thermostat_kind_unknown"}
    assert kinds & set(blockers) == ({blocker} if blocker else set())


def test_the_write_paths_own_safety_stands_in() -> None:
    """T6: where no checked file gives the stored write path — an entry stored before the
    connection question, a path left from another connection, a connection no checked file
    gives —, control runs with the path's own mechanisms, so a hand-back owed goes out, and is
    judged, through the path the boiler was taken with. Nothing without a path."""
    gateway = PATH_SAFETY[WritePath.OPENTHERM_GW]
    assert safety_for(None, WritePath.OPENTHERM_GW) == gateway
    assert safety_for(Connection.EMS_ESP, WritePath.OPENTHERM_GW) == gateway
    assert safety_for(Connection.EMS_ESP, "bus") == ConnectionSafety()
    assert safety_for(Connection.EMS_ESP, None) == ConnectionSafety()
    use_device_files({})
    assert safety_for(Connection.EMS_ESP, WritePath.ENTITY) == PATH_SAFETY[WritePath.ENTITY]
    assert safety_for(Connection.OPENTHERM_GW, "opentherm_gw") == gateway
    stored = ControlOptions(connection=Connection.OTGW_MQTT, write_path=WritePath.OTGW_MQTT)
    assert gateway_read_back_confirms(stored)
    assert gateway_release_hands_back(stored)
    assert gateway_floor(stored) == OTGW_MIN_SETPOINT
    control = _control(Connection.EMS_ESP)
    assert control.loop.off_setpoint == CONTROL_DEFAULTS["off_setpoint"]  # not its own 0
    assert not off_as_low_setpoint_allowed(control)


# --- Writing (the plan's T7) --------------------------------------------------------------------


def _calls(walk: str, action: str) -> list[list[Any]]:
    calls: list[list[Any]] = RECORD["walks"][walk]["writer"]["actions"][action]["calls"]
    return calls


def test_the_gateway_service_commands() -> None:
    """``OTGW_SERVICES``, and each call T2 recorded."""
    _template, route = _route(Connection.OPENTHERM_GW)
    transport = route["transport"]
    domain = transport["domain"]
    assert domain == OPENTHERM_GW_DOMAIN == route["integration"]
    assert {(domain, transport["setpoint_command"]), (domain, transport["ch_command"])} == set(
        OTGW_SERVICES
    )
    walk = "opentherm_gw/gateway_standalone/full"
    assert _calls(walk, "write_setpoint")[0][0] == f"{domain}.{transport['setpoint_command']}"
    assert _calls(walk, "write_heating_on")[0][0] == f"{domain}.{transport['ch_command']}"
    release = _calls(walk, "hand_back")
    assert release[-1][1]["temperature"] == 0  # zero_releases
    assert release[-2][1]["ch_override"] is True  # CH=1 before CS=0


def test_the_otgw_firmware_commands() -> None:
    """The MQTT writer's topics and payloads, as T2 recorded them."""
    _template, route = _route(Connection.OTGW_MQTT)
    transport = route["transport"]
    assert route["integration"] == MQTT_DOMAIN
    walk = "otgw_mqtt/gateway_standalone/full"
    boiler = RECORD["walks"][walk]["stored"]["boiler"]
    setup = {key: boiler[key] for key in route["setup_fields"]}
    payloads = transport["payloads"]

    def call(command: str, payload: str) -> list[Any]:
        topic = transport["command_topic"].format(**setup, command=command)
        return ["mqtt.publish", {"payload": payload, "topic": topic}]

    setpoint = transport["setpoint_command"]
    ch = transport["ch_command"]
    decimals = payloads["setpoint_decimals"]
    assert _calls(walk, "write_setpoint") == [call(setpoint, f"{55:.{decimals}f}")]
    assert _calls(walk, "write_heating_on") == [call(ch, payloads["ch_on"])]
    assert _calls(walk, "write_heating_off") == [call(ch, payloads["ch_off"])]
    assert _calls(walk, "hand_back")[-2:] == [call(ch, payloads["ch_on"]), call(setpoint, "0")]


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_reachable_by_read_back(connection: str) -> None:
    """``_require_connected``: only a gateway's writes fail while its read-back is unavailable."""
    _template, route = _route(connection)
    gateway = _path(connection) in OTGW_PATHS
    assert (route["transport"]["reachable_by"] == "read_back") is gateway
    abilities = connection_abilities(connection)
    assert abilities is not None
    assert abilities.writing.reachable_by_read_back is gateway


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_the_shipped_writing_is_the_paths_own(connection: str) -> None:
    """T7: with the shipped files each gateway writes as its path's writer wrote before
    (``PATH_WRITING``, the stand-in): the same commands, topic, payloads and repeats."""
    abilities = connection_abilities(connection)
    assert abilities is not None
    path = _path(connection)
    if path in OTGW_PATHS:
        assert abilities.writing == PATH_WRITING[path]
        assert writing_for(connection, path) == PATH_WRITING[path]
    elif path is not None:
        assert PATH_WRITING[path] == ConnectionWriting()
        assert abilities.writing.domain is abilities.writing.command_topic is None


def test_the_write_paths_own_writing_stands_in() -> None:
    """T7: where no checked file gives the stored write path, control writes as the path's
    writer did before the files — a hand-back owed goes out through the commands the boiler was
    taken with. Nothing without a path."""
    gateway = PATH_WRITING[WritePath.OPENTHERM_GW]
    assert writing_for(None, WritePath.OPENTHERM_GW) == gateway
    assert writing_for(Connection.EMS_ESP, "opentherm_gw") == gateway
    assert writing_for(Connection.EMS_ESP, "bus") == ConnectionWriting()
    assert writing_for(Connection.EMS_ESP, None) == ConnectionWriting()
    use_changed_file(
        "otgw.yaml", _at_route(0, "transport", {**_SERVICE, "domain": "other_gateway"})
    )
    assert writing_for(Connection.OPENTHERM_GW, "opentherm_gw").domain == "other_gateway"
    use_device_files({})
    assert writing_for(Connection.OPENTHERM_GW, "opentherm_gw") == gateway
    stored = ControlOptions(connection=Connection.OTGW_MQTT, write_path=WritePath.OTGW_MQTT)
    assert control_writing(stored) == PATH_WRITING[WritePath.OTGW_MQTT]


_SERVICE = {
    "type": "service",
    "domain": "opentherm_gw",
    "setpoint_command": "set_control_setpoint",
    "ch_command": "set_central_heating_ovrd",
    "reachable_by": "read_back",
}


def _at_route(index: int, where: str, value: Any) -> Callable[[dict[str, Any]], None]:
    """A change to a route of a file: ``value`` at the dotted path ``where`` of route ``index``."""

    def change(data: dict[str, Any]) -> None:
        set_at(where, value)(data["access"][index])

    return change


def _gateway_guards(connection: str) -> tuple[float, float, float]:
    control = parse_control(
        {"write_path": connection, "gateway_id": "gw", "mqtt_top": "t", "mqtt_node": "n"},
        _INSTALLATION,
        None,
        connection=connection,
    )
    loop = control.loop
    return (
        loop.setpoint_guard.keepalive_s,
        loop.switch_guard.refresh_s or 0.0,
        loop.switch_guard.keepalive_s,
    )


@pytest.mark.parametrize("connection", [Connection.OPENTHERM_GW, Connection.OTGW_MQTT])
def test_the_gateways_repeat_as_their_file_says(connection: str) -> None:
    """T7: ``CS`` every ``setpoint.repeat_every_s`` and ``CH=`` every ``ch.repeat_every_s`` —
    the code's 30 s each with the shipped file."""
    assert _gateway_guards(connection) == (KEEPALIVE_S, OTGW_CH_REFRESH_S, KEEPALIVE_S)
    use_changed_file(
        "otgw.yaml",
        lambda data: (
            set_at("behaviour.setpoint.repeat_every_s", 20)(data),
            set_at("behaviour.ch.repeat_every_s", 15)(data),
        ),
    )
    assert _gateway_guards(connection) == (20.0, 15.0, KEEPALIVE_S)


def test_an_entitys_repeat_follows_its_file_only_for_the_type_it_gives() -> None:
    """T7: EMS-ESP's lapsing setpoint repeats every ``repeat_every_s`` of its file — a "held"
    stored earlier too, as the file fixes the type (T5); a value written as another type than
    the file gives it — the user declared it, where the file does not fix it — repeats as the
    code says, and so does one the file gives no repeat (ESPHome's held values)."""
    assert _control(Connection.EMS_ESP).loop.setpoint_guard.keepalive_s == KEEPALIVE_S
    use_changed_file("ems_esp.yaml", set_at("behaviour.setpoint.repeat_every_s", 20))
    lapsing = _control(Connection.EMS_ESP).loop.setpoint_guard
    assert (lapsing.keepalive_s, lapsing.refresh_s) == (20.0, HELD_REFRESH_S)
    stored = _control(Connection.EMS_ESP, write_type="held").loop.setpoint_guard
    assert (stored.write_type, stored.keepalive_s) == (WriteType.EXPIRING, 20.0)
    use_changed_file(
        "ems_esp.yaml",
        lambda data: (
            set_at("behaviour.setpoint.repeat_every_s", 20)(data),
            set_at("behaviour.setpoint.fixed", None)(data),
        ),
    )
    held = _control(Connection.EMS_ESP, write_type="held").loop.setpoint_guard
    assert (held.keepalive_s, held.refresh_s) == (KEEPALIVE_S, HELD_REFRESH_S)
    esphome = _control(
        Connection.ESPHOME, write_type="held", ch_entity="switch.ch", ch_write_type="held"
    ).loop
    assert esphome.setpoint_guard.refresh_s == esphome.switch_guard.refresh_s == HELD_REFRESH_S
    use_changed_file(
        "esphome_opentherm.yaml",
        lambda data: (
            set_at("behaviour.setpoint.repeat_every_s", 120)(data),
            set_at("behaviour.ch.repeat_every_s", 60)(data),
        ),
    )
    esphome = _control(
        Connection.ESPHOME, write_type="held", ch_entity="switch.ch", ch_write_type="held"
    ).loop
    assert (esphome.setpoint_guard.refresh_s, esphome.switch_guard.refresh_s) == (120.0, 60.0)
    assert esphome.setpoint_guard.keepalive_s == esphome.switch_guard.keepalive_s == KEEPALIVE_S


# Each writing rule (T7) with a shipped file that breaks it: the change, the rule.
WRITING_REFUSED: list[tuple[str, Callable[[dict[str, Any]], None], str]] = [
    # A lapsing value repeated at least every half of its lapse: CS at least twice a minute.
    ("otgw.yaml", set_at("behaviour.setpoint.repeat_every_s", 31), dt.REPEAT_TOO_SLOW),
    ("ems_esp.yaml", set_at("behaviour.setpoint.expires_after_s", 59), dt.REPEAT_TOO_SLOW),
    # A held value no less often than the code refreshes one.
    ("otgw.yaml", set_at("behaviour.ch.repeat_every_s", 600), dt.REPEAT_TOO_SLOW),
    # The gateway's own: CS lapses, CH= is held and goes out with every CS repeat.
    ("otgw.yaml", set_at("behaviour.ch.repeat_every_s", 60), dt.GATEWAY_WRITE_TYPES),
    ("otgw.yaml", set_at("behaviour.ch.write_type", "expiring"), dt.GATEWAY_WRITE_TYPES),
    # A payload that cannot write a setpoint the guard allows, or tell on from off.
    ("otgw.yaml", _at_route(1, "transport.payloads.setpoint_decimals", 0),
     dt.PAYLOADS_CANNOT_WRITE),
    ("otgw.yaml", _at_route(1, "transport.payloads.ch_on", "0"), dt.PAYLOADS_CANNOT_WRITE),
    # A command topic without the command, or with a field the MQTT writer does not fill in.
    ("otgw.yaml", _at_route(1, "transport.command_topic", "{mqtt_top}/set/{mqtt_node}/ctrlsetpt"),
     dt.TOPIC_FIELD_UNKNOWN),
    ("otgw.yaml", _at_route(1, "transport.command_topic", "{mqtt_top}/{command}/{gateway_id}"),
     dt.TOPIC_FIELD_UNKNOWN),
    # A service route without the gateway's ID among its interface fields; MQTT without topics.
    ("otgw.yaml", _at_route(0, "setup_fields", []), dt.WRITER_NEEDS_SETUP_FIELDS),
    ("otgw.yaml", _at_route(1, "setup_fields", ["mqtt_top"]), dt.WRITER_NEEDS_SETUP_FIELDS),
    # A gateway's writes count only while its read-back is there.
    ("otgw.yaml", _at_route(0, "transport.reachable_by", "none"), dt.MECHANISM_NOT_FOR_TRANSPORT),
    # A file names commands, never a data field or a step.
    ("otgw.yaml", _at_route(0, "transport.data", {"temperature": "value"}), "not a valid option"),
]  # fmt: skip


@pytest.mark.parametrize(("name", "change", "rule"), WRITING_REFUSED)
def test_a_shipped_file_that_breaks_a_writing_rule_is_refused(
    name: str, change: Callable[[dict[str, Any]], None], rule: str
) -> None:
    """T7: the writers' limits stay in the code, and refuse a file that breaks one — the loader
    leaves it out, so its connection monitors only (T4), and a hand-back owed goes out as the
    path's writer wrote before the files."""
    with pytest.raises(loader.TemplateError, match=rule):
        loader.check_template(_changed(name, change), name)


# --- Readings (the plan's T8) -------------------------------------------------------------------


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_gateway_source_zero_rule_and_fault_gate(connection: str) -> None:
    """``gateway_signals``: the integration's own entities by platform, the firmware's by its
    Home Assistant device; theirs alone read 0 as unknown and need the fault indication."""
    template, route = _route(connection)
    source = {
        Connection.OPENTHERM_GW: "platform",
        Connection.OTGW_MQTT: "same_device",
    }.get(connection, "none")
    assert route["gateway_source"] == source
    gateway = source != "none"
    assert (route["readings"]["zero_rule"] == "gateway") is gateway
    faults = template.behaviour.get("fault_details", {"needs_indication": False})
    assert faults["needs_indication"] is gateway


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_the_topics_listened_to(connection: str) -> None:
    """The OTGW firmware's topic per signal and EMS-ESP's boiler data for each signal it holds
    the field of (I19.4), under the topics the entry stores; nothing elsewhere. Only EMS-ESP's
    file gives fields, and they are the code's own list."""
    _template, route = _route(connection)
    abilities = connection_abilities(connection)
    assert abilities is not None
    signals = list(Signal)
    setup = {"mqtt_top": "my/OTGW", "mqtt_node": "otgw-1", "ems_esp_base": "ems-esp"}
    expected: dict[str, frozenset[Signal]] = {}
    if connection == Connection.OTGW_MQTT:
        expected = {f"my/OTGW/value/otgw-1/{t}": frozenset({s}) for s, t in OTGW_TOPICS.items()}
    elif connection == Connection.EMS_ESP:
        fielded = frozenset(EMS_ESP_FIELDS)
        expected = {f"ems-esp/{topic}": fielded for topic in EMS_ESP_TOPICS}
        assert route["readings"]["fields"] == {s.value: f for s, f in EMS_ESP_FIELDS.items()}
        assert abilities.readings.message_fields == route["readings"]["fields"]
        # Hot water's values, nested under "dhw", and the setpoint have no field: never heard.
        assert not fielded & {Signal.DHW_TEMPERATURE, Signal.DHW_SETPOINT, Signal.CH_SETPOINT}
    else:
        assert "listen" not in route["readings"]
    if connection != Connection.EMS_ESP:
        assert "fields" not in route["readings"]
        assert abilities.readings.message_fields is None
    assert report_topics(abilities.readings, setup, signals) == expected
    found = dt.listen_topics(route, setup, [signal.value for signal in signals])
    assert found == {topic: frozenset(s.value for s in got) for topic, got in expected.items()}
    assert report_topics(abilities.readings, {**setup, "mqtt_node": None}, signals) == (
        {} if connection == Connection.OTGW_MQTT else expected
    )


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_the_repeat_warning(connection: str) -> None:
    """``_check_repeats``: on ESPHome only, after six hours."""
    _template, route = _route(connection)
    warning = route["readings"].get("repeat_warning")
    abilities = connection_abilities(connection)
    assert abilities is not None
    if connection == Connection.ESPHOME:
        assert dict(warning) == {"platform": "esphome", "after_s": 6 * 3600}
        assert abilities.readings.repeat_platform == "esphome"
        assert abilities.readings.repeat_after_s == 6 * 3600.0
    else:
        assert warning is None
        assert abilities.readings.repeat_platform is abilities.readings.repeat_after_s is None


@pytest.mark.parametrize("connection", CONNECTIONS)
def test_the_shipped_readings_are_the_codes_own(connection: str) -> None:
    """T8: with the shipped files each connection's readings are those the code took before
    the files (``CONNECTION_READINGS``, the stand-in): the same topics, gateway source, zero
    rule, fault gate and warning."""
    abilities = connection_abilities(connection)
    assert abilities is not None
    assert abilities.readings == CONNECTION_READINGS.get(connection, ConnectionReadings())
    assert readings_for(connection, None) == abilities.readings


def test_the_codes_own_readings_stand_in() -> None:
    """T8: where no checked file gives the connection, the readings are the code's own, so a
    file that fails takes no reading away; a stored write path through the OTGW firmware's MQTT
    tells the gateway's entities by their device whatever connection is stored, as before the
    files; nothing without a connection."""
    assert readings_for(None, None) == ConnectionReadings()
    assert readings_for(None, "entity") == ConnectionReadings()
    assert readings_for(None, WritePath.OTGW_MQTT) == PATH_READINGS[WritePath.OTGW_MQTT]
    taken = readings_for(Connection.OPENTHERM_GW, "otgw_mqtt")
    assert (taken.gateway_source, taken.zero_rule, taken.fault_gate) == ("same_device", True, True)
    esphome = readings_for(Connection.ESPHOME, "otgw_mqtt")
    assert esphome.told_by_device
    assert esphome.repeat_platform == "esphome"
    assert readings_for(Connection.OTGW_MQTT, "opentherm_gw").told_by_device
    use_device_files({})
    for connection in CONNECTIONS:
        expected = CONNECTION_READINGS.get(connection, ConnectionReadings())
        assert readings_for(connection, None) == expected


def test_the_rhythm_is_checked_only() -> None:
    """T8: the code takes no report rhythm from a connection — freshness is earned from what
    is seen, by the same floor and cap for every source —, so a file's rhythm changes no
    reading; the check keeps it to one freshness can judge (half its cap at most)."""
    assert dt.REPORT_GAP_MAX_S == FRESHNESS_CAP_S / PAUSE_FACTOR
    before = connection_abilities(Connection.EMS_ESP)
    assert before is not None
    use_changed_file("ems_esp.yaml", _at_route(0, "readings.report_every_s", 900))
    after = connection_abilities(Connection.EMS_ESP)
    assert after is not None
    assert after.readings == before.readings


# Each readings rule (T8) with a shipped file that breaks it: the change, the rule.
READINGS_REFUSED: list[tuple[str, Callable[[dict[str, Any]], None], str]] = [
    # The gateway's own entities told only on its routes, each the way its writer reads them.
    ("otgw.yaml", _at_route(0, "gateway_source", "same_device"),
     dt.GATEWAY_SOURCE_NOT_FOR_TRANSPORT),
    ("otgw.yaml", _at_route(1, "gateway_source", "none"), dt.GATEWAY_SOURCE_NOT_FOR_TRANSPORT),
    ("esphome_opentherm.yaml", _at_route(0, "gateway_source", "platform"),
     dt.GATEWAY_SOURCE_NOT_FOR_TRANSPORT),
    # Theirs, and only theirs, read 0 as unknown.
    ("otgw.yaml", _at_route(1, "readings.zero_rule", "none"), dt.ZERO_RULE_NOT_FOR_SOURCE),
    ("ems_esp.yaml", _at_route(0, "readings.zero_rule", "gateway"), dt.ZERO_RULE_NOT_FOR_SOURCE),
    # Their fault flags, and only theirs, wait for the fault indication.
    ("otgw.yaml", set_at("behaviour.fault_details.needs_indication", False),
     dt.FAULT_GATE_NOT_FOR_SOURCE),
    ("other_entity.yaml", set_at("behaviour.fault_details.needs_indication", True),
     dt.FAULT_GATE_NOT_FOR_SOURCE),
    # Report times heard through MQTT only, on one topic each, for every signal suggested.
    ("ems_esp.yaml", _at_route(0, "integration", "esphome"), dt.LISTEN_NOT_MQTT),
    ("otgw.yaml", _at_route(1, "readings.listen.flame", "#"), dt.LISTEN_WILDCARD),
    ("ems_esp.yaml", _at_route(0, "readings.listen_prefix", "{ems_esp_base}/+"),
     dt.LISTEN_WILDCARD),
    ("otgw.yaml", lambda data: (
        _at_route(1, "readings.listen.pressure", None)(data),
        _at_route(1, "suggest", {"by": "registry_unique_id", "keys": {
            "pressure": {"domain": "sensor", "key": "ch_water_pressure"}}})(data),
    ), dt.LISTEN_MISSES_SUGGESTED),
    # I19.4: on EMS-ESP's JSON topics, each signal by its own field; none on the firmware's.
    ("ems_esp.yaml", _at_route(0, "readings.fields", None), dt.LISTEN_FIELDS_INVALID),
    ("ems_esp.yaml", _at_route(0, "readings.fields.flow", "burngas"), dt.LISTEN_FIELDS_INVALID),
    ("ems_esp.yaml", _at_route(0, "readings.fields.boiler", "boiltemp"),
     dt.LISTEN_FIELDS_INVALID),
    ("ems_esp.yaml", _at_route(0, "readings.listen.flow", "curflowtemp"),
     dt.LISTEN_FIELDS_INVALID),
    ("otgw.yaml", _at_route(1, "readings.fields", {"flow": "Tboiler"}), dt.FIELDS_NEED_JSON_TOPIC),
    ("ems_esp.yaml", _at_route(0, "suggest", {"by": "registry_unique_id", "keys": {
        "dhw_temperature": {"domain": "sensor", "key": "dhw_curtemp"}}}),
     dt.LISTEN_MISSES_SUGGESTED),
    # A rhythm freshness can judge.
    ("ems_esp.yaml", _at_route(0, "readings.report_every_s", 3600), dt.REPORT_RHYTHM_INVALID),
    ("otgw.yaml", _at_route(1, "readings.heartbeat_s", 1200), dt.REPORT_RHYTHM_INVALID),
    ("otgw.yaml", _at_route(1, "readings.report_every_s", 60), dt.REPORT_RHYTHM_INVALID),
    # The warning keeps to its text: ESPHome's sensors, after six hours at the soonest.
    ("esphome_opentherm.yaml", _at_route(0, "readings.repeat_warning.after_s", 3600),
     dt.REPEAT_WARNING_INVALID),
    ("ems_esp.yaml", _at_route(0, "readings.repeat_warning",
                               {"platform": "esphome", "after_s": 21600}),
     dt.REPEAT_WARNING_INVALID),
]  # fmt: skip


@pytest.mark.parametrize(
    ("change", "where"),
    [
        (_at_route(0, "readings.fields.flow", 40), "fields.flow"),
        (_at_route(0, "readings.fields.flow", True), "fields.flow"),
        (_at_route(0, "readings.fields.flow", ""), "fields.flow"),
        (_at_route(0, "readings.fields.flow", ["curflowtemp"]), "fields.flow"),
        (_at_route(0, "readings.fields.Flow", "curflowtemp"), "fields.Flow"),
        (_at_route(0, "readings.fields", "curflowtemp"), "fields"),
        (_at_route(0, "readings.fields", ["curflowtemp"]), "fields"),
    ],
)  # fmt: skip
def test_a_field_of_the_wrong_kind_is_refused(
    change: Callable[[dict[str, Any]], None], where: str
) -> None:
    """I19.4: each signal's field is a name, under a signal's key; the format takes no other."""
    with pytest.raises(loader.TemplateError, match=re.escape(f"readings.{where}")):
        loader.check_template(_changed("ems_esp.yaml", change), "ems_esp.yaml")


@pytest.mark.parametrize(("name", "change", "rule"), READINGS_REFUSED)
def test_a_shipped_file_that_breaks_a_readings_rule_is_refused(
    name: str, change: Callable[[dict[str, Any]], None], rule: str
) -> None:
    """T8: the readers' limits stay in the code, and refuse a file that would hide a reading —
    the loader leaves it out, and its connection's readings are the code's own."""
    with pytest.raises(loader.TemplateError, match=rule):
        loader.check_template(_changed(name, change), name)


# --- A file the check refuses -------------------------------------------------------------------


def _shipped(name: str) -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((loader.FOLDER / name).read_text(encoding="utf-8"))
    return data


@pytest.mark.parametrize(
    ("where", "field", "value"),
    [
        # Water limits and guards are not fields.
        (("behaviour", "setpoint"), "max_c", 90),
        (("behaviour",), "limits", {"hard_min_c": 20}),
        (("behaviour",), "guards", {"min_write_interval_s": 1}),
        (("behaviour", "ch"), "min_write_interval_s", 1),
        ((), "water_max_c", 80),
        # A word the format does not have; a number that is not one.
        (("behaviour", "setpoint"), "write_type", "eeprom"),
        (("behaviour", "setpoint"), "repeat_every_s", True),
        (("behaviour", "setpoint"), "repeat_every_s", "30"),
        (("behaviour", "setpoint"), "min_c", -1),
        ((), "schema_version", 2),
        ((), "name_key", "OpenTherm Gateway"),
        # T10: a route's id an entry could not store and read back.
        (("access", 0), "id", "Opentherm_gw"),
        (("access", 0), "id", "opentherm_gw\n"),
        # T5: a hint that is not a choice's text.
        (("access", 0, "texts"), "hint", "config.step.heating.description"),
        (("access", 0, "texts"), "hint", "selector.signal_hint.opentherm_gw"),
    ],
)
def test_a_field_the_format_does_not_take_is_refused(
    where: tuple[str, ...], field: str, value: Any
) -> None:
    data = _shipped("otgw.yaml")
    node = data
    for part in where:
        node = node[part]
    node[field] = value
    with pytest.raises(loader.TemplateError):
        loader.check_template(data, "otgw.yaml")


DROP = object()  # the field taken out of the file


def _put(data: dict[str, Any], where: tuple[str | int, ...], value: Any) -> None:
    """``value`` at the path ``where`` in a file's fields; ``DROP`` takes the field out."""
    node: Any = data
    for part in where[:-1]:
        node = node[part]
    if value is DROP:
        del node[where[-1]]
    else:
        node[where[-1]] = value


# I19.10 (the testing session's list, §3 item 7): shapes and words the format does not take, in
# the shipped OTGW file (its two routes: the integration's services, the firmware over MQTT) and
# EMS-ESP's (its "off" as a setpoint). Each one is refused: the file is left out and its
# connections monitor only.
SHAPES_REFUSED: list[Any] = [
    # A list where a mapping belongs, a mapping where a list belongs.
    pytest.param(("behaviour",), ["topologies"], id="behaviour_a_list"),
    pytest.param(("behaviour", "setpoint"), ["expiring"], id="setpoint_a_list"),
    pytest.param(("behaviour", "hand_back"), ["gateway_release"], id="hand_back_a_list"),
    pytest.param(("access", 0, "transport"), ["service"], id="transport_a_list"),
    pytest.param(("access", 0, "readings"), [], id="readings_a_list"),
    pytest.param(("access",), {"id": "opentherm_gw"}, id="access_a_mapping"),
    pytest.param(("access", 0, "control_modes"), "full", id="control_modes_a_word"),
    pytest.param(("behaviour", "topologies"), "gateway_standalone", id="topologies_a_word"),
    # No route; no control mode.
    pytest.param(("access",), [], id="access_empty"),
    pytest.param(("access", 0, "control_modes"), [], id="control_modes_empty"),
    # An id that is a number, not a name.
    pytest.param(("id",), 5, id="file_id_a_number"),
    pytest.param(("access", 0, "id"), 5, id="route_id_a_number"),
    # A boolean where a whole number belongs (YAML's true is 1 to Python).
    pytest.param(("schema_version",), True, id="schema_version_a_boolean"),
    pytest.param(
        ("access", 1, "transport", "payloads", "setpoint_decimals"), True, id="decimals_a_boolean"
    ),
    pytest.param(("schema_version",), 1.5, id="schema_version_a_fraction"),
    # Not a number: infinity and NaN, as YAML's .inf and .nan give them.
    pytest.param(("behaviour", "setpoint", "min_c"), math.inf, id="celsius_inf"),
    pytest.param(("behaviour", "setpoint", "min_c"), math.nan, id="celsius_nan"),
    pytest.param(("behaviour", "setpoint", "min_c"), -math.inf, id="celsius_minus_inf"),
    pytest.param(("behaviour", "setpoint", "expires_after_s"), math.inf, id="seconds_inf"),
    pytest.param(("behaviour", "setpoint", "repeat_every_s"), math.nan, id="seconds_nan"),
    pytest.param(
        ("access", 1, "transport", "payloads", "setpoint_decimals"), math.nan, id="decimals_nan"
    ),
    # No time, or one before now.
    pytest.param(("behaviour", "setpoint", "expires_after_s"), 0, id="seconds_zero"),
    pytest.param(("behaviour", "setpoint", "repeat_every_s"), -30, id="seconds_negative"),
    pytest.param(("behaviour", "on_ha_stop", "within_s"), 0, id="within_zero"),
    pytest.param(("access", 1, "readings", "heartbeat_s"), -60, id="heartbeat_negative"),
    pytest.param(("behaviour", "setpoint", "expires_after_s"), 86401, id="seconds_over_a_day"),
    # Water over 100 °C, or below 0 °C.
    pytest.param(("behaviour", "setpoint", "min_c"), 100.5, id="celsius_over_100"),
    pytest.param(("behaviour", "setpoint", "min_c"), -0.5, id="celsius_below_0"),
    # A word the format does not have.
    pytest.param(("protocol",), "zigbee", id="protocol_unknown"),
    pytest.param(("behaviour", "topologies"), ["cascade"], id="topology_unknown"),
    pytest.param(("behaviour", "ch", "off_method"), "unplug", id="off_method_unknown"),
    pytest.param(("behaviour", "hand_back", "method"), "pray", id="hand_back_unknown"),
    pytest.param(("behaviour", "hand_back", "confirmed_by"), "eyes", id="confirmed_by_unknown"),
    pytest.param(("behaviour", "on_ha_stop", "effect"), "explodes", id="ha_stop_unknown"),
    pytest.param(("behaviour", "dhw", "active_source"), "guess", id="dhw_source_unknown"),
    pytest.param(("access", 0, "transport", "type"), "wifi", id="transport_unknown"),
    pytest.param(("access", 0, "control_modes"), ["auto"], id="control_mode_unknown"),
    pytest.param(("access", 0, "boiler_class"), "heat_pump", id="boiler_class_unknown"),
    pytest.param(("access", 0, "verified"), "trust_me", id="verified_unknown"),
    pytest.param(("access", 0, "link"), "radio", id="link_unknown"),
    pytest.param(("access", 0, "readings", "report_mode"), "sometimes", id="report_unknown"),
    pytest.param(("access", 0, "gateway_source"), "anywhere", id="gateway_source_unknown"),
    pytest.param(("behaviour", "setpoint", "fixed"), "yes", id="flag_a_word"),
    pytest.param(("behaviour", "setpoint", "zero_releases"), 1, id="flag_a_number"),
    # A known field in the wrong layer: each is a field of another layer, not of this one.
    pytest.param(("min_c",), 8, id="setpoint_field_at_the_top"),
    pytest.param(("behaviour", "boiler_class"), "flow_setpoint", id="route_field_in_behaviour"),
    pytest.param(("behaviour", "transport"), {"type": "service"}, id="transport_in_behaviour"),
    pytest.param(("access", 0, "write_type"), "expiring", id="setpoint_field_in_a_route"),
    pytest.param(("access", 0, "protocol"), "opentherm", id="top_field_in_a_route"),
    pytest.param(("behaviour", "setpoint", "off_method"), "gateway_flag", id="ch_in_setpoint"),
    pytest.param(("access", 0, "transport", "report_mode"), "periodic", id="readings_in_transport"),
    pytest.param(("access", 0, "readings", "zero_releases"), True, id="behaviour_in_readings"),
    # A whole layer missing.
    pytest.param(("protocol",), DROP, id="no_protocol"),
    pytest.param(("behaviour",), DROP, id="no_behaviour"),
    pytest.param(("access",), DROP, id="no_access"),
    pytest.param(("behaviour", "dhw"), DROP, id="no_hot_water"),
    pytest.param(("behaviour", "setpoint", "write_type"), DROP, id="no_setpoint_write_type"),
    pytest.param(("behaviour", "hand_back", "confirmed_by"), DROP, id="no_confirmation"),
    pytest.param(("access", 0, "transport"), DROP, id="no_transport"),
    pytest.param(("access", 0, "readings"), DROP, id="no_readings"),
    pytest.param(("access", 0, "id"), DROP, id="no_route_id"),
]  # fmt: skip


@pytest.mark.parametrize(("where", "value"), SHAPES_REFUSED)
def test_a_shape_or_word_the_format_does_not_take_is_refused(
    where: tuple[str | int, ...], value: Any
) -> None:
    """I19.10: the file's fields checked for their shape, their words and their layer, before
    any rule reads them — none crashes the check, each is refused with its reason."""
    data = _shipped("otgw.yaml")
    _put(data, where, value)
    with pytest.raises(loader.TemplateError) as err:
        loader.check_template(data, "otgw.yaml")
    assert str(err.value)


@pytest.mark.parametrize(
    ("where", "value"),
    [
        pytest.param(("behaviour", "ch", "off_setpoint_c"), 120, id="off_over_100"),
        pytest.param(("behaviour", "ch", "off_setpoint_c"), math.nan, id="off_nan"),
        pytest.param(("behaviour", "ch", "falls_back_s"), 0, id="falls_back_zero"),
        pytest.param(("behaviour", "ch", "falls_back_s"), -math.inf, id="falls_back_minus_inf"),
        pytest.param(("behaviour", "hand_back", "timeout_s"), math.inf, id="timeout_inf"),
        pytest.param(("access", 0, "readings", "report_every_s"), 0, id="report_every_zero"),
        pytest.param(("access", 0, "readings", "listen"), ["ems-esp/data"], id="listen_list"),
        pytest.param(("access", 0, "readings", "fields"), [], id="fields_a_list"),
    ],
)  # fmt: skip
def test_ems_esps_numbers_and_shapes_out_of_range_are_refused(
    where: tuple[str | int, ...], value: Any
) -> None:
    """The same for the fields EMS-ESP's file has and OTGW's does not: its "off" as a setpoint,
    the time it falls back in, its report rhythm, the topics and fields it reads."""
    data = _shipped("ems_esp.yaml")
    _put(data, where, value)
    with pytest.raises(loader.TemplateError):
        loader.check_template(data, "ems_esp.yaml")


def test_the_same_key_twice_in_a_file_is_refused(tmp_path: Path) -> None:
    """I19.10: a key given twice in one mapping — Home Assistant's YAML loader keeps the last and
    only logs it — leaves which value the file meant unknown: the file is refused, its
    connections monitor only, the others load."""
    otgw = (loader.FOLDER / "otgw.yaml").read_text(encoding="utf-8")
    twice = otgw.replace("    min_c: 8\n", "    min_c: 8\n    min_c: 9\n", 1)
    assert twice != otgw
    relay = (loader.FOLDER / "relay.yaml").read_text(encoding="utf-8")
    top_twice = relay.replace("protocol: on_off\n", "protocol: on_off\nprotocol: on_off\n", 1)
    assert top_twice != relay
    folder = _folder(
        tmp_path,
        {
            "otgw.yaml": twice,
            "relay.yaml": top_twice,
            "ems_esp.yaml": (loader.FOLDER / "ems_esp.yaml").read_text(encoding="utf-8"),
        },
    )
    loaded = loader.load_templates(folder)
    assert [t.id for t in loaded.templates] == ["ems_esp"]
    broken = {item.name: item.problem for item in loaded.broken}
    assert sorted(broken) == ["otgw.yaml", "relay.yaml"]
    assert f"{loader.KEY_TWICE}: min_c" in broken["otgw.yaml"]
    assert f"{loader.KEY_TWICE}: protocol" in broken["relay.yaml"]
    abilities = loaded.abilities()
    assert {"opentherm_gw", "otgw_mqtt", "relay"}.isdisjoint(abilities)  # they monitor only


def test_the_shipped_files_give_no_key_twice() -> None:
    """The negative: no shipped file is refused for it — the same key in two mappings is not
    twice."""
    for path in sorted(loader.FOLDER.glob(f"*{loader.SUFFIX}")):
        assert loader.keys_given_twice(path.read_text(encoding="utf-8")) == [], path.name
    assert loader.keys_given_twice("") == []
    assert loader.keys_given_twice("a: &x {b: 1}\nc: *x\nd: [*x, *x]\n") == []  # aliases
    assert loader.keys_given_twice("a: {b: 1, b: 2}\nb: 3\n") == ["b (line 1)"]
    with pytest.raises(loader.TemplateError):
        loader.keys_given_twice("id: [unclosed\n")  # not YAML: refused, never a crash


def test_the_check_applies_the_rules() -> None:
    data = _shipped("ems_esp.yaml")
    data["behaviour"]["setpoint"]["write_type"] = "held"  # its "off" as 0 would never fall back
    with pytest.raises(loader.TemplateError, match=dt.OFF_SETPOINT_NEEDS_FALL_BACK):
        loader.check_template(data, "ems_esp.yaml")
    data = _shipped("relay.yaml")
    data["behaviour"]["dhw"]["write"] = "setpoint"
    with pytest.raises(loader.TemplateError, match=dt.DHW_WRITE_NOT_NONE):
        loader.check_template(data, "relay.yaml")


def test_a_tick_the_form_does_not_have_is_refused() -> None:
    """T5: the writable entity's form has a field for each tick a file may name, and no other."""
    data = _shipped("esphome_opentherm.yaml")
    data["behaviour"]["safety"]["must_confirm"] = ["boiler_serviced"]
    with pytest.raises(loader.TemplateError, match="must_confirm"):
        loader.check_template(data, "esphome_opentherm.yaml")


def test_the_id_is_the_file_name() -> None:
    with pytest.raises(loader.TemplateError, match=loader.ID_NOT_FILE_NAME):
        loader.check_template(_shipped("relay.yaml"), "relays.yaml")


def _folder(tmp_path: Path, files: Mapping[str, str]) -> Path:
    folder = tmp_path / "device_templates"
    folder.mkdir()
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")
    return folder


def test_a_broken_file_is_left_out_and_told(tmp_path: Path) -> None:
    """Its connections offer monitoring only; the others load."""
    relay = (loader.FOLDER / "relay.yaml").read_text(encoding="utf-8")
    folder = _folder(
        tmp_path,
        {
            "relay.yaml": relay,
            "otgw.yaml": "schema_version: 1\nid: [unclosed\n",  # not YAML
            "ems_esp.yaml": "- a list\n",  # not a mapping
            "esphome_opentherm.yaml": "",  # empty
            "read_only.yaml": relay,  # its id is not its name
            "notes.txt": "not a device file",
        },
    )
    loaded = loader.load_templates(folder)
    assert [t.id for t in loaded.templates] == ["relay"]
    broken = {item.name: item.problem for item in loaded.broken}
    names = ["ems_esp.yaml", "esphome_opentherm.yaml", "otgw.yaml", "read_only.yaml"]
    assert sorted(broken) == names
    assert all(broken.values())
    assert list(loaded.abilities()) == ["relay"]  # the others monitor only


def test_an_unreadable_file_is_told(tmp_path: Path) -> None:
    folder = _folder(tmp_path, {})
    (folder / "relay.yaml").mkdir()  # a folder by a file's name: it cannot be read
    loaded = loader.load_templates(folder)
    assert loaded.templates == ()
    assert [item.name for item in loaded.broken] == ["relay.yaml"]


def test_no_folder_is_told(tmp_path: Path) -> None:
    loaded = loader.load_templates(tmp_path / "missing")
    assert loaded.templates == ()
    assert loaded.broken == (loader.BrokenFile("missing", loader.NOT_READ),)


def test_the_shipped_folder_misses_no_route() -> None:
    """I19.10: the routes the plugin ships are those its English texts name — every route the
    shipped files give, and no other; the shipped folder misses none."""
    assert loader.shipped_routes() == set(CONNECTIONS)
    assert LOADED.missing is None


def test_an_empty_folder_tells_every_route_missing(tmp_path: Path) -> None:
    """I19.10: a folder emptied — an update stopped halfway, say — gives no connection a file:
    each monitors only, and the folder is told with every route the plugin ships."""
    folder = _folder(tmp_path, {})
    loaded = loader.load_templates(folder)
    assert loaded.templates == ()
    assert loaded.broken == ()
    assert loaded.abilities() == {}  # every connection monitors only
    assert loaded.missing == loader.MissingFiles(str(folder), tuple(sorted(CONNECTIONS)))


def test_a_half_emptied_folder_tells_the_routes_without_a_file(tmp_path: Path) -> None:
    """I19.10: the files that are there load; the routes of those that are not monitor only and
    are told — the gateway's two routes by its one file."""
    folder = _folder(
        tmp_path,
        {
            name: (loader.FOLDER / name).read_text(encoding="utf-8")
            for name in ("relay.yaml", "otgw.yaml")
        },
    )
    loaded = loader.load_templates(folder)
    assert sorted(t.id for t in loaded.templates) == ["otgw", "relay"]
    assert sorted(loaded.abilities()) == ["opentherm_gw", "otgw_mqtt", "relay"]
    assert loaded.missing is not None
    assert loaded.missing.folder == str(folder)
    assert loaded.missing.routes == tuple(
        sorted(set(CONNECTIONS) - {"opentherm_gw", "otgw_mqtt", "relay"})
    )


def test_a_file_that_is_there_but_fails_is_not_missing(tmp_path: Path) -> None:
    """A file that fails its check is told by its own issue: its routes are not told missing too,
    as long as it names them."""
    files = {path.name: path.read_text(encoding="utf-8") for path in loader.FOLDER.glob("*.yaml")}
    files["otgw.yaml"] = files["otgw.yaml"].replace("min_c: 8", "max_c: 90")
    loaded = loader.load_templates(_folder(tmp_path, files))
    assert [item.name for item in loaded.broken] == ["otgw.yaml"]
    assert "opentherm_gw" not in loaded.abilities()
    assert loaded.missing is None


@pytest.mark.parametrize("content", [None, "{", "[]"])
def test_without_the_texts_no_route_can_be_told_missing(
    tmp_path: Path, content: str | None
) -> None:
    """The routes the plugin ships come from its English texts: where they cannot be read, none
    is told missing — every connection without a checked file still monitors only."""
    texts = tmp_path / "en.json"
    if content is not None:
        texts.write_text(content, encoding="utf-8")
    loaded = loader.load_templates(_folder(tmp_path, {}), texts=texts)
    assert loaded.missing is None
    assert loaded.abilities() == {}


def test_two_files_that_give_one_route_are_both_left_out(tmp_path: Path) -> None:
    """Which one is right is not known: the route monitors only."""
    other = (loader.FOLDER / "other_entity.yaml").read_text(encoding="utf-8")
    module = (loader.FOLDER / "boiler_module.yaml").read_text(encoding="utf-8")
    folder = _folder(
        tmp_path,
        {
            "other_entity.yaml": other,
            "boiler_module.yaml": module.replace("- id: boiler_module", "- id: other_entity"),
            "relay.yaml": (loader.FOLDER / "relay.yaml").read_text(encoding="utf-8"),
        },
    )
    loaded = loader.load_templates(folder)
    assert [t.id for t in loaded.templates] == ["relay"]
    assert [(item.name, item.problem) for item in loaded.broken] == [
        ("boiler_module.yaml", f"{dt.ROUTE_IDS_NOT_UNIQUE}: other_entity"),
        ("other_entity.yaml", f"{dt.ROUTE_IDS_NOT_UNIQUE}: other_entity"),
    ]
    assert "other_entity" not in loaded.abilities()  # it monitors only


# --- The cards in device-connections.md (the plan's T3) -----------------------------------------

CARD_DOCUMENTS = {
    language: ROOT / f"docs/{language}/specification/device-connections.md"
    for language in ("en", "pl")
}


def _cards(path: Path) -> dict[str, Any]:
    """The YAML blocks of a document's section 5, "The cards", each by its ``id``."""
    text = path.read_text(encoding="utf-8")
    start = text.index("\n## 5. ")
    end = text.index("\n## ", start + 1)
    blocks = re.findall(r"^```yaml\n(.*?)^```$", text[start:end], flags=re.DOTALL | re.MULTILINE)
    cards: dict[str, Any] = {}
    for block in blocks:
        card = yaml.safe_load(block)
        assert card["id"] not in cards, (path.name, card["id"])
        cards[card["id"]] = card
    return cards


@pytest.mark.parametrize("language", sorted(CARD_DOCUMENTS))
def test_each_card_is_its_device_file(language: str) -> None:
    """One card per shipped file, each with the file's fields and values exactly, in both
    languages: a file changed without its cards, or a card without its file, fails here. Each
    card also passes the check and gives the template the plugin loads."""
    cards = _cards(CARD_DOCUMENTS[language])
    assert sorted(cards) == sorted(template.id for template in LOADED.templates)
    for template in LOADED.templates:
        name = f"{template.id}{loader.SUFFIX}"
        assert cards[template.id] == _shipped(name), (language, name)
        assert loader.check_template(cards[template.id], name) == template, (language, name)
