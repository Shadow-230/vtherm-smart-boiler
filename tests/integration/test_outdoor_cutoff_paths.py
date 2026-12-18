"""W33 (``docs/en/development/plans/plan-0.2.6-w33.md``, "Home Assistant layer — every path"):
what the cut-off writes to the boiler, on every write path.

The plan's four promises, for the OpenTherm Gateway service, the OTGW firmware over MQTT, EMS-ESP,
ESPHome, another writable entity (a boiler module among them: a setpoint number and a heating
switch) and a relay, with the cut-off holding while VT calls:

- the commands written are VT's "off" and nothing else — no new command appears that "VT's off"
  does not write, none lights the burner, keep-alives included;
- nothing is written to a hot-water entity, topic or override: only the path's own services;
- control off, or monitoring only: nothing is written;
- the hand-back on exit while holding is today's.

The reference is the same entry in the same weather with VT's helper off: "VT's off". The
warm day is the same in both, so only the cut-off can tell them apart.
"""

# The control tests' fixtures are imported by name: each test's parameter of that name is the
# fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .cutoff_support import BINARY_SENSOR
from .test_control import (  # the rig fixtures come with them
    DEFAULT_LOWEST,
    MQTT_PATH,
    OTGW_NODE,
    OTGW_TOP,
    FakeNumber,
    FakeRelay,
    FakeSwitch,
    OtgwFirmware,
    Rig,
    add_current_entry,
    held_entity,
    mqtt_hand_back,
    mqtt_rig,  # noqa: F401
    options,
    published,
    relay,  # noqa: F401
    relay_options,
    rig,  # noqa: F401
    set_up,
    unit_of,
    without_control,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

WINDOW_S = 300  # long enough for each path's keep-alive and repeat to come round twice
# The gateway's hand-back for an entry stored by this version, as today: the lowest water
# temperature at its default (no migrated value), CH on, the override cleared.
HAND_BACK = [("setpoint", DEFAULT_LOWEST), ("ch", True), ("setpoint", 0.0)]


@dataclass
class Path:
    """One write path as a test sees it: what has been written to the boiler so far, whether a
    command lights the burner, whether the record shows "off", and what a hand-back leaves."""

    name: str
    record: Callable[[], list[Any]]
    lights: Callable[[list[Any]], bool]
    shows_off: Callable[[list[Any]], bool]
    handed_back: Callable[[list[Any]], bool]
    targets: set[str]  # the entities the plugin may write; empty: not an entity path


def warm(rig: Rig, outdoor: float = 25.0) -> None:
    rig.outdoor = outdoor
    rig.live()


def vt_helper(rig: Rig, on: bool) -> None:
    rig.zones.set_helper("on" if on else "off")


async def launch(rig: Rig, entry_options: dict[str, Any], *, control_on: bool = True) -> None:
    await set_up(rig, add_current_entry(rig, entry_options))
    if control_on:
        await rig.switch(True)


async def build(rig: Rig, name: str, relay: FakeRelay, *, control_on: bool = True) -> Path:
    """The entry for a write path set up, control on, and the way to read what it wrote."""
    if name == "gateway":
        await launch(rig, options(rig.zones), control_on=control_on)
        return Path(
            name,
            lambda: list(rig.gateway.calls),
            lambda rec: ("ch", True) in rec,
            lambda rec: ("ch", False) in rec,
            lambda rec: rec[-3:] == HAND_BACK,
            set(),
        )
    if name == "ems_esp":
        number = FakeNumber(rig.hass)
        number.register()
        entry_options = options(
            rig.zones,
            write_path="entity",
            setpoint_entity=number.entity_id,
            write_type="expiring",
            hand_back="timeout",
            confirmed_entity=number.entity_id,
            topology="virtual",
        )
        entry_options["boiler"] |= {"connection": "ems_esp", "control_mode": "full"}
        await launch(rig, entry_options, control_on=control_on)
        return Path(
            name,
            lambda: list(number.writes),
            lambda rec: any(value != 0.0 for value in rec),
            lambda rec: bool(rec) and rec[-1] == 0.0,
            # The lowest water written on exit, then EMS-ESP's own timeout lets it go — as on a
            # day the cut-off does not hold.
            lambda rec: bool(rec) and rec[-1] == DEFAULT_LOWEST,
            {number.entity_id},
        )
    if name in ("esphome", "other_entity"):
        number = FakeNumber(rig.hass)
        number.register()
        switch = FakeSwitch(rig.hass)
        switch.register()
        extra: dict[str, Any] = {"ch_entity": switch.entity_id, "ch_write_type": "held"}
        if name == "esphome":
            extra["esphome_safe_start"] = True
        entry_options = options(rig.zones, **held_entity(number, **extra))
        if name == "esphome":
            entry_options["boiler"] |= {"connection": "esphome", "control_mode": "full"}
        await launch(rig, entry_options, control_on=control_on)

        def record() -> list[Any]:
            return [("switch", on) for on in switch.writes] + [
                ("number", value) for value in number.writes
            ]

        return Path(
            name,
            record,
            lambda rec: ("switch", True) in rec,
            lambda rec: ("switch", False) in rec,
            lambda rec: ("number", 50.0) in rec,
            {number.entity_id, switch.entity_id},
        )
    assert name == "relay"
    entry_options = relay_options(rig.zones)
    await launch(rig, entry_options, control_on=control_on)
    return Path(
        name,
        lambda: list(relay.calls),
        lambda rec: True in rec,
        lambda rec: not relay.on,
        lambda rec: not relay.on,
        {relay.entity_id},
    )


async def build_mqtt(rig: Rig, *, control_on: bool = True) -> Path:
    """The OTGW firmware over MQTT: its commands as MQTT's client was given them."""
    firmware = OtgwFirmware(rig.hass)
    read_back = await firmware.start()
    entry_options = options(rig.zones, **MQTT_PATH, gateway_id=None, confirmed_entity=read_back)
    await launch(rig, entry_options, control_on=control_on)
    base = f"{OTGW_TOP}/set/{OTGW_NODE}"
    return Path(
        "otgw_mqtt",
        lambda: [],  # filled by the caller from the client mock: see ``mqtt_path``
        lambda rec: (f"{base}/chenable", "1") in rec,
        lambda rec: (f"{base}/chenable", "0") in rec,
        lambda rec: rec[-3:] == mqtt_hand_back(DEFAULT_LOWEST),
        set(),
    )


def mqtt_path(rig: Rig, client: Any, path: Path) -> Path:
    path.record = lambda: published(client)
    return path


PATHS = ["gateway", "ems_esp", "esphome", "other_entity", "relay"]


def distinct(record: list[Any]) -> set[Any]:
    return set(record)


def vts_off_on_a_warm_day(rig: Rig) -> None:
    """Before the entry is set up: a warm day and VT's helper off, its zone still heating."""
    warm(rig)
    vt_helper(rig, False)


async def holds_like_vts_off(rig: Rig, path: Path) -> None:
    """VT's "off" first — its helper off, the warm day the same — then VT's "on": the cut-off
    holds. Everything the second part writes is something the first one wrote too; no command
    lights the burner; the hold is shown."""
    await rig.advance(130 + WINDOW_S, step=10)
    off_record = path.record()
    assert path.shows_off(off_record)
    assert not path.lights(off_record)
    off_window = len(off_record)
    await rig.advance(WINDOW_S, step=10)
    off_keepalives = distinct(path.record()[off_window:])
    vt_helper(rig, True)
    await rig.advance(130, step=10)  # VT's "on" is taken up
    before = len(path.record())
    await rig.advance(WINDOW_S, step=10)
    record = path.record()
    assert rig.state("sensor", "control_state").attributes["outdoor_cutoff"] == "holding"
    assert not path.lights(record), "heating was lit while the cut-off holds"
    assert distinct(record) <= distinct(off_record) | off_keepalives
    assert distinct(record[before:]) <= distinct(off_record) | off_keepalives
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"
    assert rig.state("sensor", "control_state").state == "idle"


@pytest.mark.parametrize("name", PATHS)
async def test_holding_writes_what_vts_off_writes_on_every_path(
    rig: Rig, relay: FakeRelay, name: str
) -> None:
    """The commands written while the cut-off holds with VT calling equal those for VT's "off"
    in the same situation, keep-alives included; nothing lights the burner."""
    vts_off_on_a_warm_day(rig)
    path = await build(rig, name, relay)
    await holds_like_vts_off(rig, path)


async def test_holding_writes_what_vts_off_writes_on_the_firmware_over_mqtt(
    mqtt_rig: Rig, mqtt_client_mock: Any
) -> None:
    vts_off_on_a_warm_day(mqtt_rig)
    path = mqtt_path(mqtt_rig, mqtt_client_mock, await build_mqtt(mqtt_rig))
    await holds_like_vts_off(mqtt_rig, path)


@pytest.mark.parametrize("name", PATHS)
async def test_the_cutoff_holding_from_the_start_never_lights_the_burner(
    rig: Rig, relay: FakeRelay, name: str
) -> None:
    """Switched on into a warm day with VT calling: the first command is already VT's "off" —
    there is no moment of heating before the cut-off applies."""
    warm(rig)
    path = await build(rig, name, relay)
    await rig.advance(130 + WINDOW_S, step=10)
    record = path.record()
    assert not path.lights(record)
    assert rig.state("sensor", "control_state").attributes["outdoor_cutoff"] == "holding"
    assert path.shows_off(record)


async def test_the_firmware_over_mqtt_is_never_told_heating_on_from_the_start(
    mqtt_rig: Rig, mqtt_client_mock: Any
) -> None:
    warm(mqtt_rig)
    path = mqtt_path(mqtt_rig, mqtt_client_mock, await build_mqtt(mqtt_rig))
    await mqtt_rig.advance(130 + WINDOW_S, step=10)
    record = path.record()
    assert not path.lights(record)
    assert path.shows_off(record)
    assert mqtt_rig.state("sensor", "control_state").attributes["outdoor_cutoff"] == "holding"


# --- hot water is never touched ---------------------------------------------------------------


def only_the_paths_own(rig: Rig, path: Path) -> None:
    """Every call of the plugin is a service the write path allows, to an entity it configured;
    none to another entity of the same services, none to a hot-water entity."""
    allowed = unit_of(rig).allowed_services | {("weather", "get_forecasts")}
    assert rig.plugin_calls() <= allowed
    assert rig.spy is not None
    calls = rig.spy.plugin_calls()
    targets = {data.get("entity_id") for domain, _, data in calls if domain != "weather"}
    if path.targets:
        assert targets <= path.targets
    else:
        assert targets <= {None}


@pytest.mark.parametrize("name", PATHS)
async def test_nothing_is_written_to_hot_water_while_holding(
    rig: Rig, relay: FakeRelay, name: str
) -> None:
    """A hot-water draw while the cut-off holds changes nothing written: the same commands, the
    plugin's calls only the path's own services to the entities it was given."""
    warm(rig)
    path = await build(rig, name, relay)
    await rig.advance(130 + WINDOW_S, step=10)
    before = distinct(path.record())
    rig.dhw = True
    await rig.advance(120, step=10)
    rig.dhw = False
    await rig.advance(120, step=10)
    assert rig.state("sensor", "control_state").attributes["outdoor_cutoff"] == "holding"
    assert distinct(path.record()) == before
    only_the_paths_own(rig, path)
    if name == "gateway":
        assert {kind for kind, _ in rig.gateway.calls} <= {"ch", "setpoint"}


async def test_nothing_is_written_to_hot_water_topics_while_holding_over_mqtt(
    mqtt_rig: Rig, mqtt_client_mock: Any
) -> None:
    warm(mqtt_rig)
    path = mqtt_path(mqtt_rig, mqtt_client_mock, await build_mqtt(mqtt_rig))
    await mqtt_rig.advance(130 + WINDOW_S, step=10)
    mqtt_rig.dhw = True
    await mqtt_rig.advance(120, step=10)
    mqtt_rig.dhw = False
    await mqtt_rig.advance(120, step=10)
    commands = {topic.rsplit("/", 1)[-1] for topic, _ in path.record()}
    assert commands <= {"ctrlsetpt", "chenable"}  # no hot-water override, no other command
    assert mqtt_rig.plugin_calls() == {("mqtt", "publish")}


# --- control off, monitoring only -------------------------------------------------------------


@pytest.mark.parametrize("name", PATHS)
async def test_with_control_switched_off_nothing_is_written(
    rig: Rig, relay: FakeRelay, name: str
) -> None:
    """The cut-off acts through control only: with control never switched on, a warm day and VT
    calling write nothing, and the cut-off's binary sensor is off."""
    warm(rig)
    path = await build(rig, name, relay, control_on=False)
    await rig.advance(130 + WINDOW_S, step=10)
    assert path.record() == []
    assert rig.state("binary_sensor", BINARY_SENSOR).state != "on"


async def test_with_control_switched_off_nothing_is_published_over_mqtt(
    mqtt_rig: Rig, mqtt_client_mock: Any
) -> None:
    warm(mqtt_rig)
    path = mqtt_path(mqtt_rig, mqtt_client_mock, await build_mqtt(mqtt_rig, control_on=False))
    await mqtt_rig.advance(130 + WINDOW_S, step=10)
    assert path.record() == []
    assert mqtt_rig.state("binary_sensor", BINARY_SENSOR).state != "on"


async def test_monitoring_only_writes_nothing_on_a_warm_day(rig: Rig) -> None:
    """No write path stored: nothing is written, whatever the outdoor reading, with no Control
    state and no cut-off binary sensor."""
    warm(rig)
    await set_up(rig, add_current_entry(rig, without_control(options(rig.zones))))
    await rig.advance(130 + WINDOW_S, step=10)
    assert rig.gateway.calls == []
    assert rig.plugin_calls() <= {("weather", "get_forecasts")}
    assert rig.entry is not None
    registry = er.async_get(rig.hass)
    assert (
        registry.async_get_entity_id("sensor", DOMAIN, f"{rig.entry.entry_id}_control_state")
        is None
    )
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, f"{rig.entry.entry_id}_{BINARY_SENSOR}"
        )
        is None
    )


# --- the hand-back on exit while holding ------------------------------------------------------


@pytest.mark.parametrize("name", PATHS)
async def test_switching_control_off_while_holding_hands_back_as_today(
    rig: Rig, relay: FakeRelay, name: str
) -> None:
    """Exit while the cut-off holds: the same hand-back as on a day it does not — the gateway's
    lowest water, CH on, override cleared; the entity paths' own value or timeout; the relay at
    its rest state. Nothing more is written afterwards, and the binary sensor goes off."""
    warm(rig)
    path = await build(rig, name, relay)
    await rig.advance(130 + WINDOW_S, step=10)
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"
    await rig.switch(False)
    record = path.record()
    assert path.handed_back(record), record
    assert rig.state("binary_sensor", BINARY_SENSOR).state != "on"
    count = len(record)
    await rig.advance(300, step=10)
    assert len(path.record()) == count  # handed back: nothing is written any more
    # EMS-ESP's timeout hand-back is confirmed only once the device lets its setpoint go, which
    # the test's number never does: still owed, as on a day the cut-off does not hold.
    assert unit_of(rig).hand_back_owed is (name == "ems_esp")


async def test_switching_control_off_while_holding_hands_back_over_mqtt(
    mqtt_rig: Rig, mqtt_client_mock: Any
) -> None:
    warm(mqtt_rig)
    path = mqtt_path(mqtt_rig, mqtt_client_mock, await build_mqtt(mqtt_rig))
    await mqtt_rig.advance(130 + WINDOW_S, step=10)
    await mqtt_rig.switch(False)
    assert path.handed_back(path.record())
    count = len(path.record())
    await mqtt_rig.advance(300, step=10)
    assert len(path.record()) == count
    assert not unit_of(mqtt_rig).hand_back_owed
