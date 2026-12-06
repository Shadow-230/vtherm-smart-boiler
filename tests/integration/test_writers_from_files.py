"""T7 of the device templates (``docs/en/development/plans/plan-device-templates-2.md``): the
gateway writers write as their device file says. A changed file's service domain and commands, or
its MQTT command topic and payloads, are what goes out; the data each call carries, the release's
steps and its ``0``, and the cap's release stay the code's. ``test_writers.py`` and T2's record
keep every call as it was with the shipped files."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant

from custom_components.vtherm_smart_boiler.control_config import (
    Connection,
    ConnectionWriting,
    ControlOptions,
    connection_abilities,
    parse_control,
    use_device_files,
)
from custom_components.vtherm_smart_boiler.transport.writers import (
    OTGW_CAP_SERVICES,
    make_writer,
    writer_services,
)
from tests.test_device_templates import use_changed_file

from .test_writers import GATEWAYS, INSTALLATION, LOWEST, READ_BACK, record


def _control(path: str) -> ControlOptions:
    return parse_control(
        {**GATEWAYS[path], "confirmed_entity": READ_BACK},
        INSTALLATION,
        None,
        connection=Connection(path),
    )


def _transport(route: int, **given: Any) -> Callable[[dict[str, Any]], None]:
    """A change to the OpenTherm Gateway's file: the transport of its ``route`` updated."""

    def change(data: dict[str, Any]) -> None:
        data["access"][route]["transport"].update(given)

    return change


async def test_the_service_writer_calls_its_files_commands(hass: HomeAssistant) -> None:
    """The service domain and the two commands are the file's; the data, the release's steps —
    the lowest, ``CH=1``, then ``CS=0`` — and the cap's service stay the code's."""
    use_changed_file(
        "otgw.yaml",
        _transport(0, domain="other_gateway", setpoint_command="set_water", ch_command="set_ch"),
    )
    calls = record(hass, ("other_gateway", "set_water"), ("other_gateway", "set_ch"))
    hass.states.async_set(READ_BACK, "45.0", {"unit_of_measurement": "°C"})
    control = _control("opentherm_gw")
    writer = make_writer(hass, control)
    commands = {("other_gateway", "set_water"), ("other_gateway", "set_ch")}
    assert writer.services == commands
    assert writer_services(control) == commands | OTGW_CAP_SERVICES
    await writer.write_setpoint(45.04)
    await writer.write_heating(False)
    await writer.hand_back()
    assert calls == [
        ("other_gateway", "set_water", {"gateway_id": "gw1", "temperature": 45.0}),
        ("other_gateway", "set_ch", {"gateway_id": "gw1", "ch_override": False}),
        ("other_gateway", "set_water", {"gateway_id": "gw1", "temperature": LOWEST}),
        ("other_gateway", "set_ch", {"gateway_id": "gw1", "ch_override": True}),
        ("other_gateway", "set_water", {"gateway_id": "gw1", "temperature": 0}),
    ]


async def test_the_mqtt_writer_publishes_as_its_file_says(hass: HomeAssistant) -> None:
    """The command topic — the top topic and the node filled in —, the two commands and the
    payloads are the file's; the release stays ``0``, whatever the decimals."""
    use_changed_file(
        "otgw.yaml",
        _transport(
            1,
            command_topic="{mqtt_node}/cmd/{mqtt_top}/{command}",
            setpoint_command="cs",
            ch_command="ch",
            payloads={"setpoint_decimals": 2, "ch_on": "on", "ch_off": "off"},
        ),
    )
    calls = record(hass, ("mqtt", "publish"))
    hass.states.async_set(READ_BACK, "45.0", {"unit_of_measurement": "°C"})
    writer = make_writer(hass, _control("otgw_mqtt"))
    await writer.write_setpoint(45.04)
    await writer.write_heating(True)
    await writer.write_heating(False)
    await writer.hand_back()
    assert [(data["topic"], data["payload"]) for _domain, _service, data in calls] == [
        ("otgw-1/cmd/OTGW/cs", "45.00"),
        ("otgw-1/cmd/OTGW/ch", "on"),
        ("otgw-1/cmd/OTGW/ch", "off"),
        ("otgw-1/cmd/OTGW/cs", f"{LOWEST:.2f}"),
        ("otgw-1/cmd/OTGW/ch", "on"),
        ("otgw-1/cmd/OTGW/cs", "0"),
    ]


def _use_writing(**writing: ConnectionWriting) -> None:
    """The shipped files, with these routes' writing replaced — as no checked file gives it."""
    abilities = {}
    for route, given in writing.items():
        found = connection_abilities(Connection(route))
        assert found is not None
        abilities[Connection(route)] = replace(found, writing=given)
    use_device_files(abilities)


async def test_no_gateway_writer_without_its_commands(hass: HomeAssistant) -> None:
    """A writing the check would refuse makes no writer, and names no service: nothing is
    written through commands nobody checked."""
    mqtt = connection_abilities(Connection.OTGW_MQTT)
    assert mqtt is not None
    _use_writing(
        opentherm_gw=ConnectionWriting(),
        otgw_mqtt=replace(mqtt.writing, command_topic="{gateway_id}/{command}"),
    )
    control = _control("opentherm_gw")
    with pytest.raises(ValueError, match="no gateway commands"):
        make_writer(hass, control)
    assert writer_services(control) == OTGW_CAP_SERVICES  # the cap's release stays as it is
    with pytest.raises(ValueError, match="cannot fill in"):
        make_writer(hass, _control("otgw_mqtt"))
    _use_writing(otgw_mqtt=ConnectionWriting())
    with pytest.raises(ValueError, match="no gateway commands"):
        make_writer(hass, _control("otgw_mqtt"))


@pytest.mark.parametrize("path", list(GATEWAYS))
async def test_the_gateways_read_back_counts_only_where_its_file_says(
    hass: HomeAssistant, path: str
) -> None:
    """``reachable_by``: without ``read_back`` a write counts while the gateway's read-back is
    unavailable (the check asks ``read_back`` of every gateway route); the release is judged on
    the read-back all the same."""
    found = connection_abilities(Connection(path))
    assert found is not None
    _use_writing(**{path: replace(found.writing, reachable_by_read_back=False)})
    record(
        hass, ("opentherm_gw", "set_control_setpoint"), ("opentherm_gw", "set_central_heating_ovrd")
    )
    record(hass, ("mqtt", "publish"))
    hass.states.async_set(READ_BACK, "unavailable")
    writer = make_writer(hass, _control(path))
    await writer.write_setpoint(45.0)
    await writer.write_heating(True)
    checks = await writer.hand_back()
    assert [check.entity_id for check in checks] == [READ_BACK]
