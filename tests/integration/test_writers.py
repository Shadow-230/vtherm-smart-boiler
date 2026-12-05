"""Writers: the service calls each write path makes, refused values and failures."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError

from custom_components.vtherm_smart_boiler.control_config import Connection, parse_control
from custom_components.vtherm_smart_boiler.core.hand_back import CheckKind, CheckSource
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    Installation,
)
from custom_components.vtherm_smart_boiler.transport import writers
from custom_components.vtherm_smart_boiler.transport.writers import (
    EntityWriter,
    HandBackCheck,
    HandBackFailed,
    OpenthermGwWriter,
    OtgwMqttWriter,
    WriteError,
    make_writer,
    writer_entities,
    writer_services,
)
from tests.test_device_templates import set_at, use_changed_file

INSTALLATION = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (Circuit("main"),))
READ_BACK = "sensor.gw_control_setpoint"
LOWEST = 20.0  # the lowest water temperature set: its default (decision 2)
GATEWAYS = {
    "opentherm_gw": {"write_path": "opentherm_gw", "gateway_id": "gw1"},
    "otgw_mqtt": {"write_path": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "otgw-1"},
}
GATEWAY_SERVICES = (
    ("opentherm_gw", "set_control_setpoint"),
    ("opentherm_gw", "set_central_heating_ovrd"),
    ("mqtt", "publish"),
)


def record(
    hass: HomeAssistant, *services: tuple[str, str]
) -> list[tuple[str, str, dict[str, Any]]]:
    calls: list[tuple[str, str, dict[str, Any]]] = []
    for domain, service in services:

        async def handle(call: ServiceCall, domain=domain, service=service) -> None:
            calls.append((domain, service, dict(call.data)))

        hass.services.async_register(domain, service, handle)
    return calls


def options(**data: Any):
    return parse_control(data, INSTALLATION, None)


def present(hass: HomeAssistant, *entities: str) -> None:
    """The targets exist and are available, as a device's entities are while it is online."""
    for entity in entities:
        on_off = entity.split(".", 1)[0] in ("switch", "input_boolean")
        hass.states.async_set(entity, "on" if on_off else "40")


async def test_opentherm_gw_writer(hass: HomeAssistant) -> None:
    calls = record(
        hass, ("opentherm_gw", "set_control_setpoint"), ("opentherm_gw", "set_central_heating_ovrd")
    )
    hass.states.async_set(READ_BACK, "45.0", {"unit_of_measurement": "°C"})
    writer = make_writer(
        hass, options(write_path="opentherm_gw", gateway_id="gw1", confirmed_entity=READ_BACK)
    )
    assert isinstance(writer, OpenthermGwWriter)
    await writer.write_setpoint(45.04)
    await writer.write_heating(False)
    await writer.hand_back()
    assert calls == [
        ("opentherm_gw", "set_control_setpoint", {"gateway_id": "gw1", "temperature": 45.0}),
        ("opentherm_gw", "set_central_heating_ovrd", {"gateway_id": "gw1", "ch_override": False}),
        # The safe hand-back: the lowest water temperature, then CH=1 — the gateway keeps a
        # CH=0 through CS=0 (PIC 6.6) — then the release.
        ("opentherm_gw", "set_control_setpoint", {"gateway_id": "gw1", "temperature": LOWEST}),
        ("opentherm_gw", "set_central_heating_ovrd", {"gateway_id": "gw1", "ch_override": True}),
        ("opentherm_gw", "set_control_setpoint", {"gateway_id": "gw1", "temperature": 0}),
    ]
    assert writer.services == {
        ("opentherm_gw", "set_control_setpoint"),
        ("opentherm_gw", "set_central_heating_ovrd"),
    }


async def test_opentherm_gw_writes_fail_while_the_read_back_is_unavailable(
    hass: HomeAssistant,
) -> None:
    """TB-30: opentherm_gw's services return while its gateway is away (the command dropped); the
    read-back unavailable makes each write a failure, sent all the same."""
    calls = record(
        hass, ("opentherm_gw", "set_control_setpoint"), ("opentherm_gw", "set_central_heating_ovrd")
    )
    hass.states.async_set(READ_BACK, "unavailable")
    writer = make_writer(
        hass, options(write_path="opentherm_gw", gateway_id="gw1", confirmed_entity=READ_BACK)
    )
    with pytest.raises(WriteError, match="not connected"):
        await writer.write_setpoint(45.0)
    with pytest.raises(WriteError, match="not connected"):
        await writer.write_heating(True)
    assert [service for _, service, _ in calls] == [
        "set_control_setpoint",
        "set_central_heating_ovrd",
    ]


@pytest.mark.parametrize("value", [5.0, 0.5, 7.9, 95.0, float("nan")])
async def test_otgw_refuses_setpoints_that_never_lapse_or_are_implausible(
    hass: HomeAssistant, value: float
) -> None:
    calls = record(hass, ("opentherm_gw", "set_control_setpoint"))
    writer = make_writer(hass, options(write_path="opentherm_gw", gateway_id="gw1"))
    with pytest.raises(WriteError):
        await writer.write_setpoint(value)
    assert calls == []


async def test_mqtt_writer(hass: HomeAssistant) -> None:
    calls = record(hass, ("mqtt", "publish"))
    hass.states.async_set(READ_BACK, "38.3", {"unit_of_measurement": "°C"})
    writer = make_writer(
        hass,
        options(
            write_path="otgw_mqtt",
            mqtt_top="OTGW/",
            mqtt_node="otgw-1",
            confirmed_entity=READ_BACK,
        ),
    )
    assert isinstance(writer, OtgwMqttWriter)
    await writer.write_setpoint(38.26)
    await writer.write_heating(True)
    await writer.hand_back()
    assert calls == [
        ("mqtt", "publish", {"topic": "OTGW/set/otgw-1/ctrlsetpt", "payload": "38.3"}),
        ("mqtt", "publish", {"topic": "OTGW/set/otgw-1/chenable", "payload": "1"}),
        ("mqtt", "publish", {"topic": "OTGW/set/otgw-1/ctrlsetpt", "payload": "20.0"}),
        ("mqtt", "publish", {"topic": "OTGW/set/otgw-1/chenable", "payload": "1"}),
        ("mqtt", "publish", {"topic": "OTGW/set/otgw-1/ctrlsetpt", "payload": "0"}),
    ]
    assert writer.services == {("mqtt", "publish")}


async def test_entity_writer_with_value_hand_back(hass: HomeAssistant) -> None:
    calls = record(hass, ("number", "set_value"), ("switch", "turn_on"), ("switch", "turn_off"))
    present(hass, "number.flow", "switch.ch")
    writer = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            ch_entity="switch.ch",
            write_type="expiring",
            ch_write_type="expiring",
            hand_back="value",
            hand_back_value=0,
            hand_back_value_effect="own_control",
        ),
    )
    assert isinstance(writer, EntityWriter)
    await writer.write_setpoint(41.0)
    await writer.write_heating(False)
    checks = await writer.hand_back(release_from=41.0)
    # Done only once each target shows it: the switch on, the setpoint at the hand-back value
    # or — expiring — away from the plugin's value and the lowest. No read-back but the
    # written entities themselves: unverified.
    assert checks == (
        HandBackCheck("switch.ch", "on", CheckKind.SWITCH, CheckSource.SELF),
        HandBackCheck(
            "number.flow",
            0.0,
            CheckKind.LEAVES_VALUE,
            CheckSource.SELF,
            release_from=41.0,
            lowest=LOWEST,
        ),
    )
    ch = {"entity_id": "switch.ch"}
    assert calls == [
        ("number", "set_value", {"entity_id": "number.flow", "value": 41.0}),
        ("switch", "turn_off", ch),
        ("number", "set_value", {"entity_id": "number.flow", "value": LOWEST}),  # the lowest
        ("switch", "turn_on", ch),  # the heating override is cleared: the boiler heats itself
        ("number", "set_value", {"entity_id": "number.flow", "value": 0.0}),
    ]
    assert writer.services == {
        ("number", "set_value"),
        ("switch", "turn_on"),
        ("switch", "turn_off"),
    }
    calls.clear()
    await writer.write_setpoint(42.0)
    await writer.hand_back()  # untouched this session: on all the same, as the effect says (S-27)
    assert ("switch", "turn_on", ch) in calls


@pytest.mark.parametrize("ch_write_type", ["persistent", "unknown"])
async def test_a_heating_switch_the_boiler_may_store_is_left_alone(
    hass: HomeAssistant, ch_write_type: str
) -> None:
    data = {
        "write_path": "entity",
        "setpoint_entity": "number.flow",
        "ch_entity": "switch.ch",
        "write_type": "expiring",
        "ch_write_type": ch_write_type,
        "hand_back": "value",
        "hand_back_value": 0,
    }
    assert writer_services(options(**data)) == {("number", "set_value")}


def test_writer_entities_are_what_a_path_writes_to() -> None:
    """The setpoint, a heating switch in use and an external-control switch; the relay; nothing
    on a gateway, which writes through its own commands."""
    entity = {
        "write_path": "entity",
        "setpoint_entity": "number.flow",
        "write_type": "expiring",
        "ch_entity": "switch.ch",
        "ch_write_type": "held",
        "hand_back": "switch",
        "hand_back_entity": "switch.external",
        "hand_back_entity_write_type": "held",
    }
    assert writer_entities(options(**entity)) == ("number.flow", "switch.ch", "switch.external")
    by_value = entity | {"hand_back": "value", "hand_back_value": 0}
    assert writer_entities(options(**by_value)) == ("number.flow", "switch.ch")
    assert writer_entities(options(**by_value | {"ch_write_type": "unknown"})) == ("number.flow",)
    relay = {"write_path": "relay", "relay_entity": "switch.relay"}
    assert writer_entities(options(**relay)) == ("switch.relay",)
    assert writer_entities(options()) == ()


async def test_entity_writer_switch_and_timeout_hand_back(hass: HomeAssistant) -> None:
    calls = record(
        hass,
        ("input_number", "set_value"),
        ("input_boolean", "turn_off"),
        ("input_boolean", "turn_on"),
    )
    present(hass, "input_number.flow", "input_boolean.external_control")
    switch = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="input_number.flow",
            hand_back="switch",
            hand_back_entity="input_boolean.external_control",
        ),
    )
    external = {"entity_id": "input_boolean.external_control"}
    await switch.write_setpoint(40.0)
    await switch.write_setpoint(41.0)
    assert await switch.hand_back() == (
        HandBackCheck("input_boolean.external_control", "off", CheckKind.SWITCH, CheckSource.SELF),
    )
    await switch.write_setpoint(42.0)
    assert calls == [
        ("input_boolean", "turn_on", external),  # control is taken once per session
        ("input_number", "set_value", {"entity_id": "input_number.flow", "value": 40.0}),
        ("input_number", "set_value", {"entity_id": "input_number.flow", "value": 41.0}),
        ("input_number", "set_value", {"entity_id": "input_number.flow", "value": LOWEST}),
        ("input_boolean", "turn_off", external),
        ("input_boolean", "turn_on", external),
        ("input_number", "set_value", {"entity_id": "input_number.flow", "value": 42.0}),
    ]
    assert switch.services == {
        ("input_number", "set_value"),
        ("input_boolean", "turn_on"),
        ("input_boolean", "turn_off"),
    }
    with pytest.raises(WriteError, match="no heating switch"):
        await switch.write_heating(True)
    calls.clear()
    timeout = make_writer(
        hass, options(write_path="entity", setpoint_entity="input_number.flow", hand_back="timeout")
    )
    [check] = await timeout.hand_back(baseline=45.0)
    assert check.kind is CheckKind.BACK_TO_BASELINE
    assert check.baseline == 45.0
    # Only the lowest: the device's own timeout hands back.
    assert calls == [
        ("input_number", "set_value", {"entity_id": "input_number.flow", "value": LOWEST})
    ]
    assert timeout.services == {("input_number", "set_value")}


async def test_a_value_hand_back_ignores_a_hand_back_switch(hass: HomeAssistant) -> None:
    services = writer_services(
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            hand_back="value",
            hand_back_entity="switch.unused",
        )
    )
    assert services == {("number", "set_value")}


async def test_a_hanging_service_times_out(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def hang(call: ServiceCall) -> None:
        await asyncio.sleep(3600)

    hass.services.async_register("opentherm_gw", "set_control_setpoint", hang)
    monkeypatch.setattr(writers, "WRITE_TIMEOUT_S", 0.05)
    writer = make_writer(hass, options(write_path="opentherm_gw", gateway_id="gw1"))
    with pytest.raises(WriteError, match="set_control_setpoint"):
        await writer.write_setpoint(45.0)


async def test_a_failing_service_is_a_write_error(hass: HomeAssistant) -> None:
    writer = make_writer(hass, options(write_path="opentherm_gw", gateway_id="gw1"))
    with pytest.raises(WriteError, match="set_control_setpoint"):
        await writer.write_setpoint(45.0)  # the service does not exist


async def test_unconfigured_control_has_no_writer(hass: HomeAssistant) -> None:
    with pytest.raises(ValueError, match="not configured"):
        make_writer(hass, options())
    assert writer_services(options()) == frozenset()


async def test_each_hand_back_step_is_tried_whatever_the_others_do(hass: HomeAssistant) -> None:
    calls = record(hass, ("number", "set_value"))  # the heating switch's service is missing
    present(hass, "number.flow", "switch.ch")
    writer = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            ch_entity="switch.ch",
            write_type="expiring",
            ch_write_type="expiring",
            hand_back="value",
            hand_back_value=0,
        ),
    )
    with pytest.raises(WriteError, match=r"switch\.turn_on"):
        await writer.hand_back()
    assert calls == [
        ("number", "set_value", {"entity_id": "number.flow", "value": LOWEST}),
        ("number", "set_value", {"entity_id": "number.flow", "value": 0.0}),
    ]


@pytest.mark.parametrize("switch", ["off", "on", "skipped", "missing", "unavailable", "failing"])
async def test_a_step_aside_writes_the_heating_switch_once_and_owes_nothing_for_it(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture, switch: str
) -> None:
    """SB-03 (finding 1 of the part-1 check D): at a step aside (``once``) — the boiler did not
    take "heating on" from the start — the heating switch's "on" is written once, unless it
    shows "on" already or is left alone (``skip``), and its check counts once written
    (``ASSUMED``) whatever comes of the write: a switch missing, unavailable or whose call
    fails is logged, not owed — no ``HandBackFailed`` for it. The release goes as before."""
    services = [("number", "set_value")]
    if switch != "failing":
        services.append(("switch", "turn_on"))  # failing: the switch's service is missing
    calls = record(hass, *services)
    present(hass, "number.flow")
    if switch != "missing":
        shown = {"on": "on", "unavailable": "unavailable"}.get(switch, "off")
        hass.states.async_set("switch.ch", shown)
    writer = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            ch_entity="switch.ch",
            write_type="held",
            ch_write_type="held",
            hand_back="value",
            hand_back_value=0,
            hand_back_value_effect="own_control",
        ),
    )
    skip = ("switch.ch",) if switch == "skipped" else ()
    checks = await writer.hand_back(once=True, skip=skip)
    turned_on = [call for call in calls if call[:2] == ("switch", "turn_on")]
    assert len(turned_on) == (1 if switch == "off" else 0)
    found = next(check for check in checks if check.key == "switch.ch")
    assert found.source is CheckSource.ASSUMED
    assert found.written
    assert ("number", "set_value", {"entity_id": "number.flow", "value": 0.0}) in calls
    logged = "Could not switch switch.ch back on in the hand-back" in caplog.text
    assert logged == (switch in ("missing", "unavailable", "failing"))


@pytest.mark.parametrize("state", [None, "unavailable"])
async def test_a_missing_or_unavailable_target_is_a_failure(
    hass: HomeAssistant, state: str | None
) -> None:
    """Home Assistant skips an unavailable entity without an error, and a missing one with a log
    line only: the writer must not take such a call for a write that went through."""
    calls = record(hass, ("number", "set_value"), ("switch", "turn_on"), ("switch", "turn_off"))
    present(hass, "switch.ch")
    if state is not None:
        hass.states.async_set("number.flow", state)
    writer = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            ch_entity="switch.ch",
            write_type="held",
            ch_write_type="held",
            hand_back="value",
            hand_back_value=0,
            hand_back_value_effect="own_control",
        ),
    )
    with pytest.raises(WriteError, match=r"number\.flow"):
        await writer.write_setpoint(41.0)
    await writer.write_heating(True)  # the switch is there
    with pytest.raises(WriteError, match=r"number\.flow"):
        await writer.hand_back()
    assert ("number", "set_value") not in {(d, s) for d, s, _ in calls}
    hass.states.async_set("switch.ch", "unavailable")
    with pytest.raises(WriteError, match=r"switch\.ch"):
        await writer.write_heating(False)


async def test_a_target_without_a_value_yet_is_written(hass: HomeAssistant) -> None:
    """An entity whose state is unknown is available, only without a value (never written, or
    its device not heard yet): Home Assistant calls it, so the writer does too — and a
    hand-back is never held back for it. Whether it took the value is the read-back's job."""
    calls = record(hass, ("number", "set_value"), ("switch", "turn_on"), ("switch", "turn_off"))
    hass.states.async_set("number.flow", "unknown", {"unit_of_measurement": "°C", "step": 0.5})
    hass.states.async_set("switch.ch", "unknown")
    writer = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            ch_entity="switch.ch",
            write_type="held",
            ch_write_type="held",
            hand_back="value",
            hand_back_value=0,
            hand_back_value_effect="own_control",
        ),
    )
    await writer.write_setpoint(41.0)
    await writer.write_heating(True)
    await writer.hand_back()
    assert ("number", "set_value", {"entity_id": "number.flow", "value": 41.0}) in calls
    assert ("switch", "turn_on", {"entity_id": "switch.ch"}) in calls
    assert ("number", "set_value", {"entity_id": "number.flow", "value": 0.0}) in calls


async def test_an_otgw_hand_back_tries_every_part(hass: HomeAssistant) -> None:
    """CS=<lowest>, CH=1 and CS=0 are each tried whatever the others do; a failure is raised
    at the end."""
    calls = record(hass, ("opentherm_gw", "set_control_setpoint"))  # CH's service is missing
    writer = make_writer(hass, options(write_path="opentherm_gw", gateway_id="gw1"))
    with pytest.raises(WriteError, match="set_central_heating_ovrd"):
        await writer.hand_back()
    assert calls == [
        ("opentherm_gw", "set_control_setpoint", {"gateway_id": "gw1", "temperature": LOWEST}),
        ("opentherm_gw", "set_control_setpoint", {"gateway_id": "gw1", "temperature": 0}),
    ]


@pytest.mark.parametrize(
    ("attributes", "value", "written"),
    [
        ({"unit_of_measurement": "°F", "step": 1, "min": 50, "max": 190}, 45.0, 113.0),
        ({"unit_of_measurement": "°F", "step": 1, "min": 50, "max": 190}, (114 - 32) / 1.8, 114.0),
        ({"unit_of_measurement": "°C", "step": 1, "min": 20, "max": 80}, 46.0, 46.0),
        ({"unit_of_measurement": "°C", "step": 0.5, "min": 0.25, "max": 80}, 69.75, 69.75),
        ({"unit_of_measurement": "°C"}, 45.6, 45.6),
    ],
)
async def test_the_setpoint_goes_in_the_entitys_unit_and_step(
    hass: HomeAssistant, attributes: dict[str, Any], value: float, written: float
) -> None:
    """P11, P87, P-15: a number takes its value in its own unit — else 45 °C would reach a °F
    boiler as 7 °C — on its grid, where the loop put it inside the limits; the writer no longer
    rounds, so what the guard compares is what the device gets."""
    calls = record(hass, ("number", "set_value"))
    hass.states.async_set("number.flow", "40", attributes)
    writer = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            write_type="held",
            hand_back="value",
            hand_back_value=0,
            hand_back_value_effect="own_control",
        ),
    )
    await writer.write_setpoint(value)
    assert calls[-1][2]["value"] == pytest.approx(written)


@pytest.mark.parametrize(
    ("attributes", "value"),
    [
        ({"unit_of_measurement": "°C", "step": 1, "min": 20, "max": 80}, 45.6),  # off its grid
        ({"unit_of_measurement": "°C", "step": 0.5, "min": 0.25, "max": 80}, 70.0),
        ({"unit_of_measurement": "°C", "step": 0.5, "min": 20, "max": 60}, 65.0),  # above max
        ({"unit_of_measurement": "°C", "min": 30}, 25.0),  # below min
    ],
)
async def test_a_value_off_the_entitys_grid_or_range_is_refused(
    hass: HomeAssistant, attributes: dict[str, Any], value: float
) -> None:
    """P-15, P-98: a value not on the entity's grid, or outside its ``min`` and ``max``, is a
    failed write — sent again at the next step, never rounded past the limits here."""
    calls = record(hass, ("number", "set_value"))
    hass.states.async_set("number.flow", "40", attributes)
    writer = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            write_type="held",
            hand_back="value",
            hand_back_value=40,
            hand_back_value_effect="own_control",
        ),
    )
    with pytest.raises(WriteError):
        await writer.write_setpoint(value)
    assert calls == []


async def test_a_setpoint_entity_in_an_unknown_unit_is_not_written(hass: HomeAssistant) -> None:
    calls = record(hass, ("number", "set_value"))
    hass.states.async_set("number.flow", "40", {"unit_of_measurement": "furlong"})
    writer = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            write_type="held",
            hand_back="value",
            hand_back_value=0,
            hand_back_value_effect="own_control",
        ),
    )
    with pytest.raises(WriteError, match="unit"):
        await writer.write_setpoint(45.0)
    assert calls == []


@pytest.mark.parametrize(
    ("effect", "kind"),
    [("heating_stops", CheckKind.VALUE), ("own_control", CheckKind.LEAVES_VALUE)],
)
async def test_the_hand_back_value_goes_in_the_entitys_unit(
    hass: HomeAssistant, effect: str, kind: CheckKind
) -> None:
    """The hand-back value in the entity's unit, read back in °C. Held, it is judged at that
    value where it stops heating; where it hands the device to its own control, the device's
    own value shows it too, as on an expiring target (F27)."""
    calls = record(hass, ("number", "set_value"))
    hass.states.async_set("number.flow", "104", {"unit_of_measurement": "°F", "step": 1})
    writer = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            write_type="held",
            hand_back="value",
            hand_back_value=40,
            hand_back_value_effect=effect,
        ),
    )
    [check] = await writer.hand_back()
    # The lowest water temperature (20 °C = 68 °F), then the hand-back value (40 °C = 104 °F).
    assert [call[2]["value"] for call in calls] == [pytest.approx(68.0), pytest.approx(104.0)]
    assert check.expected == 40.0  # read back in °C
    assert (check.kind, check.held) == (kind, True)


# --- V4: a gateway's hand-back is judged by its read-back; cancels and caps -------------------


@pytest.mark.parametrize("path", list(GATEWAYS))
@pytest.mark.parametrize("release_from", [45.0, None], ids=["known", "unknown"])
async def test_a_gateway_hand_back_is_judged_by_its_read_back(
    hass: HomeAssistant, path: str, release_from: float | None
) -> None:
    """R7 (Open after R6 #8): a service's normal return proves nothing — pyotgw returns after a
    timeout, and an MQTT publish once written to the socket. The hand-back returns a check on
    the gateway's setpoint read-back: released once it leaves the value the plugin wrote (the
    caller's; unknown: a value reported after the command, judged from the state before it)."""
    calls = record(hass, *GATEWAY_SERVICES)
    hass.states.async_set(READ_BACK, "45.0", {"unit_of_measurement": "°C"})
    before = hass.states.get(READ_BACK)
    writer = make_writer(hass, options(**GATEWAYS[path], confirmed_entity=READ_BACK))
    checks = await writer.hand_back(release_from=release_from)
    assert checks == (
        HandBackCheck(
            READ_BACK,
            0.0,  # CS=0 read back
            CheckKind.LEAVES_VALUE,
            CheckSource.SEPARATE,
            release_from=release_from,
            lowest=LOWEST,
        ),
    )
    assert checks[0].before is before  # the read-back as it stood before the writes
    assert len(calls) == 3  # every part written first


@pytest.mark.parametrize("path", list(GATEWAYS))
async def test_a_gateway_hand_back_without_a_read_back_cannot_count(
    hass: HomeAssistant, path: str
) -> None:
    """Negative: without a read-back the release cannot be seen, so the hand-back fails after
    its writes, and stays owed."""
    calls = record(hass, *GATEWAY_SERVICES)
    writer = make_writer(hass, options(**GATEWAYS[path]))
    with pytest.raises(WriteError, match="read-back"):
        await writer.hand_back(release_from=45.0)
    assert len(calls) == 3  # written all the same


async def test_a_cancel_inside_a_service_is_a_failed_write(hass: HomeAssistant) -> None:
    """P-42: a service that raises CancelledError while the caller is not being cancelled (a
    task inside the integration cancelled under it) is a failed write, like any other error:
    the hand-back's other part is still tried."""
    calls: list[float] = []

    async def cancelled(call: ServiceCall) -> None:
        calls.append(call.data["temperature"])
        raise asyncio.CancelledError

    async def heating(call: ServiceCall) -> None:
        return None

    hass.services.async_register("opentherm_gw", "set_control_setpoint", cancelled)
    hass.services.async_register("opentherm_gw", "set_central_heating_ovrd", heating)
    hass.states.async_set(READ_BACK, "45.0", {"unit_of_measurement": "°C"})
    writer = make_writer(
        hass, options(write_path="opentherm_gw", gateway_id="gw1", confirmed_entity=READ_BACK)
    )
    with pytest.raises(WriteError, match="cancelled inside the service"):
        await writer.write_setpoint(45.0)
    with pytest.raises(WriteError, match="cancelled inside the service"):
        await writer.hand_back()
    assert calls == [45.0, LOWEST, 0]


async def test_a_real_cancel_passes_through_the_writer(hass: HomeAssistant) -> None:
    """Negative: the caller itself being cancelled (a stop) is not a failed write: it passes."""
    started = asyncio.Event()

    async def hang(call: ServiceCall) -> None:
        started.set()
        await asyncio.sleep(3600)

    hass.services.async_register("opentherm_gw", "set_control_setpoint", hang)
    writer = make_writer(hass, options(write_path="opentherm_gw", gateway_id="gw1"))
    task = asyncio.ensure_future(writer.write_setpoint(45.0))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.parametrize("path", ["entity", *GATEWAYS])
async def test_a_hand_back_write_can_be_capped(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    """R6: at a stop each hand-back write gets the cap it is given, not the usual 10 s."""

    async def hang(call: ServiceCall) -> None:
        await asyncio.sleep(3600)

    for domain, service in (*GATEWAY_SERVICES, ("number", "set_value")):
        hass.services.async_register(domain, service, hang)
    monkeypatch.setattr(writers, "WRITE_TIMEOUT_S", 3600.0)
    hass.states.async_set(READ_BACK, "45.0", {"unit_of_measurement": "°C"})
    present(hass, "number.flow")
    data = GATEWAYS.get(path) or {
        "write_path": "entity",
        "setpoint_entity": "number.flow",
        "write_type": "held",
        "hand_back": "value",
        "hand_back_value": 30,
        "hand_back_value_effect": "own_control",
    }
    writer = make_writer(hass, options(**data, confirmed_entity=READ_BACK))
    async with asyncio.timeout(5.0):  # well below the usual cap, set to an hour here
        with pytest.raises(WriteError):
            await writer.hand_back(write_timeout_s=0.05)


# --- V5: the safe hand-back ---------------------------------------------------------------------

NUMBER_SERVICES = (("number", "set_value"), ("switch", "turn_on"), ("switch", "turn_off"))
ENTITY_PATH = {
    "write_path": "entity",
    "setpoint_entity": "number.flow",
    "write_type": "held",
    "ch_entity": "switch.ch",
    "ch_write_type": "held",
    "confirmed_entity": "sensor.flow_setpoint",
    "hard_min": 22.0,
}
ORDERS = {
    "opentherm_gw": (
        GATEWAYS["opentherm_gw"],
        [
            ("opentherm_gw", "set_control_setpoint", {"gateway_id": "gw1", "temperature": 22.0}),
            (
                "opentherm_gw",
                "set_central_heating_ovrd",
                {"gateway_id": "gw1", "ch_override": True},
            ),
            ("opentherm_gw", "set_control_setpoint", {"gateway_id": "gw1", "temperature": 0}),
        ],
    ),
    "otgw_mqtt": (
        GATEWAYS["otgw_mqtt"],
        [
            ("mqtt", "publish", {"topic": "OTGW/set/otgw-1/ctrlsetpt", "payload": "22.0"}),
            ("mqtt", "publish", {"topic": "OTGW/set/otgw-1/chenable", "payload": "1"}),
            ("mqtt", "publish", {"topic": "OTGW/set/otgw-1/ctrlsetpt", "payload": "0"}),
        ],
    ),
    "value_own_control": (
        ENTITY_PATH
        | {"hand_back": "value", "hand_back_value": 50, "hand_back_value_effect": "own_control"},
        [
            ("number", "set_value", {"entity_id": "number.flow", "value": 22.0}),
            ("switch", "turn_on", {"entity_id": "switch.ch"}),
            ("number", "set_value", {"entity_id": "number.flow", "value": 50.0}),
        ],
    ),
    "value_heating_stops": (
        ENTITY_PATH
        | {"hand_back": "value", "hand_back_value": 10, "hand_back_value_effect": "heating_stops"},
        [
            ("number", "set_value", {"entity_id": "number.flow", "value": 22.0}),
            ("number", "set_value", {"entity_id": "number.flow", "value": 10.0}),
        ],  # the heating switch left as it is (S-27)
    ),
    "timeout": (
        ENTITY_PATH | {"hand_back": "timeout", "write_type": "expiring", "topology": "virtual"},
        [
            ("number", "set_value", {"entity_id": "number.flow", "value": 22.0}),
            ("switch", "turn_on", {"entity_id": "switch.ch"}),
        ],  # then silence: the device's own timeout releases
    ),
    "switch": (
        ENTITY_PATH
        | {
            "hand_back": "switch",
            "hand_back_entity": "switch.external",
            "hand_back_entity_write_type": "held",
            "topology": "virtual",
        },
        [
            ("number", "set_value", {"entity_id": "number.flow", "value": 22.0}),
            ("switch", "turn_on", {"entity_id": "switch.ch"}),
            ("switch", "turn_off", {"entity_id": "switch.external"}),
        ],
    ),
}


@pytest.mark.parametrize("path", list(ORDERS))
async def test_the_hand_back_order_per_path(hass: HomeAssistant, path: str) -> None:
    """The safe hand-back (the user's decision of 2026-09-26/27): the lowest water temperature,
    heating on where the boiler returns to a thermostat or its own control (on a gateway always
    CH=1), then the release — the hand-back value, the external switch off, nothing more for
    the timeout, CS=0 on a gateway."""
    calls = record(hass, *GATEWAY_SERVICES, *NUMBER_SERVICES)
    hass.states.async_set(READ_BACK, "45.0", {"unit_of_measurement": "°C"})
    hass.states.async_set("sensor.flow_setpoint", "45.0", {"unit_of_measurement": "°C"})
    present(hass, "number.flow", "switch.ch", "switch.external")
    data, order = ORDERS[path]
    writer = make_writer(hass, options(**{"confirmed_entity": READ_BACK} | data | {"hard_min": 22}))
    await writer.hand_back(release_from=45.0)
    assert calls == order


@pytest.mark.parametrize("path", list(GATEWAYS))
async def test_a_stand_alone_gateway_still_gets_ch_1_at_hand_back(
    hass: HomeAssistant, path: str
) -> None:
    """CH=1 only clears the plugin's own CH=0 flag, which the gateway would keep through CS=0 and
    mask any later demand: it is not the "heating on" a stopping hand-back leaves out (S-27).
    Stand-alone, CS=0 still leaves the boiler without demand."""
    calls = record(hass, *GATEWAY_SERVICES)
    hass.states.async_set(READ_BACK, "45.0", {"unit_of_measurement": "°C"})
    data = GATEWAYS[path] | {"topology": "gateway_standalone", "confirmed_entity": READ_BACK}
    await make_writer(hass, options(**data)).hand_back(release_from=45.0)
    heating = [c for c in calls if c[1] == "set_central_heating_ovrd" or "chenable" in str(c)]
    assert len(heating) == 1
    assert calls.index(heating[0]) == 1  # between the lowest and the release


@pytest.mark.parametrize("lowest_fails", [False, True], ids=["not_shown", "write_fails"])
async def test_the_hand_back_does_not_wait_between_its_parts(
    hass: HomeAssistant, lowest_fails: bool
) -> None:
    """The parts follow one another at once: a read-back that never shows the lowest water
    temperature — or a write of it that fails — holds up neither the heating part nor the
    release, which go out in the same attempt; the failure is raised at the end, with what the
    targets must show all the same."""
    moments: list[float] = []
    loop = asyncio.get_running_loop()

    async def handle(call: ServiceCall) -> None:
        moments.append(loop.time())
        if lowest_fails and call.data.get("value") == 22.0:
            raise HomeAssistantError("the device refused it")

    for domain, service in NUMBER_SERVICES:
        hass.services.async_register(domain, service, handle)
    hass.states.async_set("sensor.flow_setpoint", "60.0", {"unit_of_measurement": "°C"})
    present(hass, "number.flow", "switch.ch")
    data, _order = ORDERS["value_own_control"]
    writer = make_writer(hass, options(**data))
    if lowest_fails:
        with pytest.raises(HandBackFailed, match="refused") as failed:
            await writer.hand_back(release_from=60.0)
        checks = failed.value.checks
    else:
        checks = await writer.hand_back(release_from=60.0)
    assert len(moments) == 3  # the lowest, the heating switch, the release
    assert moments[-1] - moments[0] < 1.0  # no wait between them
    assert [check.key for check in checks] == ["switch.ch", "number.flow"]
    value = checks[1]
    assert value.entity_id == "sensor.flow_setpoint"  # the separate read-back judges it
    assert value.written is not lowest_fails  # every part of the release target, or not


@pytest.mark.parametrize(
    ("confirmed", "assumed", "source"),
    [
        ("sensor.flow_setpoint", None, CheckSource.SEPARATE),
        ("number.flow", None, CheckSource.SELF),
        (None, None, CheckSource.SELF),
        ("number.flow", "number.flow", CheckSource.ASSUMED),
        ("sensor.flow_setpoint", "sensor.flow_setpoint", CheckSource.ASSUMED),
        ("sensor.flow_setpoint", "number.flow", CheckSource.SEPARATE),
    ],
)
async def test_what_confirms_a_release(
    hass: HomeAssistant, confirmed: str | None, assumed: str | None, source: CheckSource
) -> None:
    """S-09: a separate read-back without ``assumed_state`` confirms; the written entity itself
    is the same check, unverified; an optimistic entity is no check at all."""
    record(hass, *NUMBER_SERVICES)
    for entity in ("number.flow", "sensor.flow_setpoint", "switch.ch"):
        attributes: dict[str, Any] = {"unit_of_measurement": "°C"}
        if entity == assumed:
            attributes["assumed_state"] = True
        hass.states.async_set(entity, "on" if entity == "switch.ch" else "45", attributes)
    data, _order = ORDERS["value_own_control"]
    writer = make_writer(hass, options(**data | {"confirmed_entity": confirmed}))
    heating, value = await writer.hand_back()
    assert value.source is source
    assert value.held  # the setpoint is declared held
    assert value.key == "number.flow"
    assert heating.source is CheckSource.SELF  # a switch has no separate report


async def test_no_lowest_is_left_without_a_release(hass: HomeAssistant) -> None:
    """Negative: without a hand-back method there is no release to follow the lowest water
    temperature, which a device that keeps its values would hold for good: nothing is written.
    (Control is blocked without one; this guards a unit built from options that lost it.)"""
    calls = record(hass, *NUMBER_SERVICES)
    present(hass, "number.flow")
    writer = make_writer(hass, options(write_path="entity", setpoint_entity="number.flow"))
    assert await writer.hand_back(release_from=45.0) == ()
    assert calls == []


async def test_an_expiring_external_switch_is_due_again_every_keep_alive(
    hass: HomeAssistant, freezer: Any
) -> None:
    """P-40: an expiring external-control switch is turned on at the take, again once a
    keep-alive has passed — a clock set back counts as passed — and never before; a held one
    only at the take; after the hand-back, not at all."""
    from datetime import timedelta

    calls = record(hass, *NUMBER_SERVICES)
    present(hass, "number.flow", "switch.external")
    base = {
        "write_path": "entity",
        "setpoint_entity": "number.flow",
        "write_type": "held",
        "hand_back": "switch",
        "hand_back_entity": "switch.external",
    }
    on = ("switch", "turn_on", {"entity_id": "switch.external"})
    expiring = make_writer(hass, options(**base, hand_back_entity_write_type="expiring"))
    await expiring.keep_alive()
    assert calls == []  # nothing taken yet: nothing to keep alive
    await expiring.write_setpoint(40.0)
    await expiring.keep_alive()
    assert calls.count(on) == 1  # not before a keep-alive has passed
    freezer.tick(timedelta(seconds=30))
    await expiring.keep_alive()
    assert calls.count(on) == 2
    freezer.move_to(datetime.now(UTC) - timedelta(hours=1))  # the clock set back
    await expiring.keep_alive()
    assert calls.count(on) == 3
    await expiring.hand_back()
    freezer.tick(timedelta(seconds=60))
    await expiring.keep_alive()
    assert calls.count(on) == 3  # handed back: nothing kept alive
    calls.clear()
    held = make_writer(hass, options(**base, hand_back_entity_write_type="held"))
    await held.write_setpoint(40.0)
    freezer.tick(timedelta(seconds=90))
    await held.keep_alive()
    await held.write_setpoint(41.0)
    assert calls.count(on) == 1  # once per take — and, since X1, refreshed:
    freezer.tick(timedelta(seconds=210))
    await held.keep_alive()
    assert calls.count(on) == 2  # every five minutes, with no echo required
    await held.keep_alive(returned=True)
    assert calls.count(on) == 3  # at once when it came back from unavailable
    await held.keep_alive()
    assert calls.count(on) == 3
    await held.renew_external()
    assert calls.count(on) == 4  # found off after an outage of its device (M15)


async def test_the_writer_tells_when_the_external_switch_was_last_turned_on(
    hass: HomeAssistant, freezer: Any
) -> None:
    """Z4-09: the moment the external-control switch was last turned on — at the take, at a
    keep-alive that turned it on, at a renewal — from which control tells the plugin's own
    lapse (M17). Not yet turned on, or no such switch, or a path without one: ``None``."""
    from datetime import timedelta

    record(hass, *NUMBER_SERVICES)
    present(hass, "number.flow", "switch.external")
    base = {"write_path": "entity", "setpoint_entity": "number.flow", "write_type": "held"}
    writer = make_writer(
        hass,
        options(
            **base,
            hand_back="switch",
            hand_back_entity="switch.external",
            hand_back_entity_write_type="expiring",
        ),
    )
    assert writer.external_on_at is None  # not turned on yet
    await writer.write_setpoint(40.0)
    taken = datetime.now(UTC).timestamp()
    assert writer.external_on_at == taken
    freezer.tick(timedelta(seconds=10))
    await writer.keep_alive()  # not due: not turned on
    assert writer.external_on_at == taken
    freezer.tick(timedelta(seconds=25))
    await writer.keep_alive()
    assert writer.external_on_at == datetime.now(UTC).timestamp()
    freezer.tick(timedelta(seconds=5))
    await writer.renew_external()
    assert writer.external_on_at == datetime.now(UTC).timestamp()
    without = make_writer(
        hass,
        options(
            **base, hand_back="value", hand_back_value=50, hand_back_value_effect="own_control"
        ),
    )
    await without.write_setpoint(40.0)
    assert without.external_on_at is None  # no external-control switch
    gateway = make_writer(
        hass, options(write_path="opentherm_gw", gateway_id="gw1", confirmed_entity=READ_BACK)
    )
    assert gateway.external_on_at is None


async def test_the_hand_back_puts_its_values_on_the_entitys_grid(hass: HomeAssistant) -> None:
    """P-15, P-98: the lowest water temperature and the hand-back value go on the setpoint
    entity's grid — the lowest never below itself, the hand-back value never above the highest
    water temperature — and the release is checked against the value on the grid."""
    calls = record(hass, ("number", "set_value"))
    hass.states.async_set(
        "number.flow", "40", {"unit_of_measurement": "°C", "step": 0.5, "min": 0.25, "max": 90}
    )
    writer = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            write_type="held",
            hand_back="value",
            hand_back_value=50,
            hand_back_value_effect="own_control",
        ),
    )
    checks = await writer.hand_back()
    assert [call[2]["value"] for call in calls] == [20.25, 50.25]
    (check,) = checks
    assert check.expected == pytest.approx(50.25)
    assert check.lowest == pytest.approx(20.25)


@pytest.mark.parametrize(
    "roles",
    [
        {"ch_entity": "switch.ch", "hand_back": "switch", "hand_back_entity": "switch.ch"},
        {"hand_back": "switch", "hand_back_entity": "number.flow"},
        {"ch_entity": "number.flow"},
    ],
    ids=["heating_and_external", "setpoint_and_external", "setpoint_and_heating"],
)
async def test_an_entity_writer_refuses_one_entity_in_two_roles(
    hass: HomeAssistant, roles: dict[str, Any]
) -> None:
    """X5.1 (P-03): each hand-back would switch such an entity on and off for ever — the writer
    is not built, so a hand-back through such options fails and stays owed. Negative: every role
    its own entity, or one left empty, builds."""
    base = {
        "write_path": "entity",
        "setpoint_entity": "number.flow",
        "write_type": "held",
        "ch_write_type": "held",
        "hand_back_entity_write_type": "held",
        "hand_back": "value",
        "hand_back_value": 30,
        "hand_back_value_effect": "own_control",
    }
    with pytest.raises(ValueError, match="two roles"):
        make_writer(hass, options(**base | roles))
    make_writer(hass, options(**base | {"ch_entity": "switch.ch"}))
    make_writer(
        hass,
        options(
            **base
            | {"ch_entity": "switch.ch", "hand_back": "switch", "hand_back_entity": "switch.ext"}
        ),
    )
    make_writer(
        hass,
        options(**base | {"ch_entity": "", "hand_back": "switch", "hand_back_entity": "switch.ch"}),
    )


# --- X8: the relay writer ----------------------------------------------------------------------

ON_OFF = Installation(Boiler(BoilerClass.ON_OFF), (Circuit("main"),))
RELAY = "switch.boiler_relay"
BOILER_THERMOSTAT = "climate.boiler"


def relay_options(**data: Any):
    return parse_control(
        {"write_path": "relay", "relay_entity": RELAY, "relay_is_separate_contact": True} | data,
        ON_OFF,
        None,
    )


def record_contexts(hass: HomeAssistant, *services: tuple[str, str]) -> list[tuple[str, str, Any]]:
    """Each call with the id of the context it came with."""
    calls: list[tuple[str, str, Any]] = []
    for domain, service in services:

        async def handle(call: ServiceCall, domain=domain, service=service) -> None:
            calls.append((domain, service, dict(call.data) | {"context": call.context.id}))

        hass.services.async_register(domain, service, handle)
    return calls


async def test_relay_writer_switch(hass: HomeAssistant) -> None:
    """R9: a switch is turned on and off, each call with a context of the plugin's own that it
    remembers; the hand-back writes only the rest state — "off" by default — checked by the
    relay's own reported state (an exception to "the written entity confirms nothing")."""
    from custom_components.vtherm_smart_boiler.transport.writers import RelayWriter

    calls = record_contexts(hass, ("switch", "turn_on"), ("switch", "turn_off"))
    hass.states.async_set(RELAY, "off")
    writer = make_writer(hass, relay_options(relay_reports_state="yes"))
    assert isinstance(writer, RelayWriter)
    await writer.write_heating(True)
    await writer.write_heating(False)
    hass.states.async_set(RELAY, "on")
    checks = await writer.hand_back()
    assert [(d, s, c["entity_id"]) for d, s, c in calls] == [
        ("switch", "turn_on", RELAY),
        ("switch", "turn_off", RELAY),
        ("switch", "turn_off", RELAY),
    ]
    assert all(writer.ours(c["context"]) for _d, _s, c in calls)
    assert not writer.ours("someone-else")
    assert not writer.ours(None)
    assert checks == (HandBackCheck(RELAY, "off", CheckKind.SWITCH, CheckSource.SEPARATE),)
    with pytest.raises(WriteError):
        await writer.write_setpoint(45.0)  # a relay takes no water temperature


async def test_relay_writer_climate(hass: HomeAssistant) -> None:
    """A boiler thermostat entity is set to heat or off with ``climate.set_hvac_mode``; its
    check reads "off" (or "heat" where the rest state is "on")."""
    calls = record(hass, ("climate", "set_hvac_mode"))
    hass.states.async_set(BOILER_THERMOSTAT, "off", {"hvac_modes": ["off", "heat"]})
    options = relay_options(relay_entity=BOILER_THERMOSTAT, relay_reports_state="yes")
    writer = make_writer(hass, options)
    await writer.write_heating(True)
    await writer.write_heating(False)
    hass.states.async_set(BOILER_THERMOSTAT, "heat", {"hvac_modes": ["off", "heat"]})
    [check] = await writer.hand_back()
    assert calls == [
        ("climate", "set_hvac_mode", {"entity_id": BOILER_THERMOSTAT, "hvac_mode": "heat"}),
        ("climate", "set_hvac_mode", {"entity_id": BOILER_THERMOSTAT, "hvac_mode": "off"}),
        ("climate", "set_hvac_mode", {"entity_id": BOILER_THERMOSTAT, "hvac_mode": "off"}),
    ]
    assert check.expected == "off"
    assert check.known is None  # any mode it reports is a known state
    resting_on = make_writer(hass, replace_rest(options, "on"))
    hass.states.async_set(BOILER_THERMOSTAT, "off", {"hvac_modes": ["off", "heat"]})
    [check] = await resting_on.hand_back()
    assert calls[-1][2]["hvac_mode"] == "heat"
    assert check.expected == "heat"


def replace_rest(options: Any, rest: str) -> Any:
    from dataclasses import replace

    from custom_components.vtherm_smart_boiler.core.relay import RelayRest

    return replace(options, relay=replace(options.relay, rest=RelayRest(rest)))


@pytest.mark.parametrize(("rest", "service"), [("off", "turn_off"), ("on", "turn_on")])
async def test_a_relay_hand_back_switches_on_only_when_chosen(
    hass: HomeAssistant, rest: str, service: str
) -> None:
    """S-27: the hand-back never switches the relay on unless its rest state is "on"."""
    calls = record(hass, ("switch", "turn_on"), ("switch", "turn_off"))
    hass.states.async_set(RELAY, "off" if rest == "on" else "on")
    writer = make_writer(hass, relay_options(relay_rest_state=rest))
    await writer.hand_back()
    assert calls == [("switch", service, {"entity_id": RELAY})]


@pytest.mark.parametrize("shown", ["unavailable", None])
async def test_an_unavailable_relay_is_a_failed_write(
    hass: HomeAssistant, shown: str | None
) -> None:
    """Nothing reaches an unavailable or missing relay: every write, the hand-back's included,
    fails — the hand-back stays owed with its check."""
    calls = record(hass, ("switch", "turn_on"), ("switch", "turn_off"))
    if shown is not None:
        hass.states.async_set(RELAY, shown)
    writer = make_writer(hass, relay_options(relay_reports_state="yes"))
    with pytest.raises(WriteError):
        await writer.write_heating(True)
    with pytest.raises(HandBackFailed) as failed:
        await writer.hand_back()
    assert failed.value.checks == (
        HandBackCheck(RELAY, "off", CheckKind.SWITCH, CheckSource.SEPARATE, written=False),
    )
    assert calls == []
    hass.states.async_set(RELAY, "unknown")  # there, without a state: it is written
    await writer.write_heating(True)
    assert calls == [("switch", "turn_on", {"entity_id": RELAY})]


@pytest.mark.parametrize(("reports", "assumed"), [("no", False), ("unknown", False), ("yes", True)])
async def test_a_relay_without_a_state_gives_no_hand_back_check(
    hass: HomeAssistant, reports: str, assumed: bool
) -> None:
    """A relay that reports no state — declared so, not known, or ``assumed_state`` — confirms
    nothing: its hand-back is done once written (shown unverified), never owed for ever."""
    record(hass, ("switch", "turn_on"), ("switch", "turn_off"))
    hass.states.async_set(RELAY, "on", {"assumed_state": True} if assumed else {})
    writer = make_writer(hass, relay_options(relay_reports_state=reports))
    [check] = await writer.hand_back()
    assert check.source is CheckSource.ASSUMED
    assert check.written


async def test_a_step_aside_writes_the_rest_state_once(hass: HomeAssistant) -> None:
    """Answers H, L: stepping aside writes the rest state once, unless the relay already reads
    it — then it is left alone, read back or not: its check is done once written."""
    calls = record(hass, ("switch", "turn_on"), ("switch", "turn_off"))
    hass.states.async_set(RELAY, "on")
    writer = make_writer(hass, relay_options(relay_reports_state="yes"))
    [check] = await writer.hand_back(once=True)
    assert calls == [("switch", "turn_off", {"entity_id": RELAY})]
    assert check.source is CheckSource.ASSUMED
    assert check.written
    hass.states.async_set(RELAY, "off")
    [check] = await writer.hand_back(once=True)
    assert len(calls) == 1  # already at its rest state: nothing written
    assert check.written
    # Another hand-back of a reporting relay already at its rest state writes nothing either.
    [check] = await writer.hand_back()
    assert len(calls) == 1
    assert check.source is CheckSource.SEPARATE


@pytest.mark.parametrize(
    ("entity", "expected"),
    [
        (RELAY, {("switch", "turn_on"), ("switch", "turn_off")}),
        (BOILER_THERMOSTAT, {("climate", "set_hvac_mode")}),
        (None, set()),
    ],
)
async def test_relay_writer_services(entity: str | None, expected: set) -> None:
    assert writer_services(relay_options(relay_entity=entity)) == expected


async def test_a_relay_writer_needs_a_relay_it_can_switch(hass: HomeAssistant) -> None:
    for entity in (None, "input_boolean.x", "light.x"):
        with pytest.raises(ValueError, match="no relay"):
            make_writer(hass, relay_options(relay_entity=entity))


async def test_a_relay_writer_names_its_services(hass: HomeAssistant) -> None:
    writer = make_writer(hass, relay_options())
    assert writer.services == {("switch", "turn_on"), ("switch", "turn_off")}


# --- 2.2b: what an owed hand-back writes (PB-22, PB-26, PB-27, TB-04) --------------------------

NUMBER_AND_SWITCH = (("number", "set_value"), ("switch", "turn_on"), ("switch", "turn_off"))


def value_hand_back(**extra: Any) -> dict[str, Any]:
    """A held setpoint entity with a value hand-back that returns the boiler to its control."""
    return {
        "write_path": "entity",
        "setpoint_entity": "number.flow",
        "write_type": "held",
        "hand_back": "value",
        "hand_back_value": 0,
        "hand_back_value_effect": "own_control",
    } | extra


@pytest.mark.parametrize("write_type", ["held", "expiring"])
async def test_a_hand_back_value_outside_the_entitys_range_is_never_moved_onto_it(
    hass: HomeAssistant, write_type: str
) -> None:
    """PB-22 (S-21): the number's minimum rose to 10 while control held it. The hand-back value
    0 is not moved onto 10 — a value the device would read as a setpoint, its heating enabled —
    and its release never counts as written: the hand-back fails, stays owed and is shown; the
    lowest is still written. The check keeps the value the hand-back means."""
    calls = record(hass, ("number", "set_value"))
    attributes = {"unit_of_measurement": "°C", "step": 0.5, "min": 10, "max": 90}
    hass.states.async_set("number.flow", "45", attributes)
    writer = make_writer(hass, options(**value_hand_back(write_type=write_type)))
    with pytest.raises(HandBackFailed, match="hand-back value 0") as failed:
        await writer.hand_back(release_from=45.0)
    assert calls == [("number", "set_value", {"entity_id": "number.flow", "value": LOWEST})]
    (check,) = failed.value.checks
    assert (check.expected, check.written) == (0.0, False)


async def test_a_hand_back_value_with_no_grid_point_fails_and_stays_owed(
    hass: HomeAssistant,
) -> None:
    """TB-04: no value on the entity's grid within its range and the highest water temperature
    (the boiler's maximum 45 °C, the entity from 50 °C): the release fails, owed — as does the
    lowest, which has none either."""
    calls = record(hass, ("number", "set_value"))
    attributes = {"unit_of_measurement": "°C", "step": 1, "min": 50, "max": 80}
    hass.states.async_set("number.flow", "60", attributes)
    writer = make_writer(hass, parse_control(value_hand_back(), INSTALLATION, 45.0))
    with pytest.raises(HandBackFailed) as failed:
        await writer.hand_back(release_from=60.0)
    assert calls == []
    (check,) = failed.value.checks
    assert check.written is False


async def test_a_lowest_the_entity_cannot_take_fails_alone(hass: HomeAssistant) -> None:
    """TB-04: the setpoint entity takes 0 to 15 °C, the lowest is 20: the heating switch's "on"
    and the release are still sent; the lowest's part fails and the hand-back stays owed."""
    calls = record(hass, *NUMBER_AND_SWITCH)
    attributes = {"unit_of_measurement": "°C", "step": 1, "min": 0, "max": 15}
    hass.states.async_set("number.flow", "15", attributes)
    hass.states.async_set("switch.ch", "off")
    section = value_hand_back(ch_entity="switch.ch", ch_write_type="held")
    writer = make_writer(hass, options(**section))
    with pytest.raises(HandBackFailed, match="no value") as failed:
        await writer.hand_back(release_from=15.0)
    assert calls == [
        ("switch", "turn_on", {"entity_id": "switch.ch"}),
        ("number", "set_value", {"entity_id": "number.flow", "value": 0.0}),
    ]
    switch, value = failed.value.checks
    assert switch.written is True
    assert value.written is False  # the lowest did not get there: the release is not counted


@pytest.mark.parametrize("path", ["entity", *GATEWAYS])
async def test_a_stored_lowest_above_what_a_writer_takes_fails_alone(
    hass: HomeAssistant, path: str
) -> None:
    """PB-27: a lowest of 92 °C (the core's limits allow up to 95) is refused inside its own
    part: the heating switch or CH=1, and the release, are still tried. Stored by hand it is
    refused when the options are read (PB-24): the writer's own refusal is a second line."""
    calls = record(hass, *NUMBER_AND_SWITCH, *GATEWAY_SERVICES)
    if path == "entity":
        hass.states.async_set("number.flow", "45", {"unit_of_measurement": "°C"})
        hass.states.async_set("switch.ch", "off")
        section = value_hand_back(ch_entity="switch.ch", ch_write_type="held")
    else:
        hass.states.async_set(READ_BACK, "45", {"unit_of_measurement": "°C"})
        section = GATEWAYS[path] | {"confirmed_entity": READ_BACK}
    parsed = options(**section)
    inner = parsed.loop.control
    # The circuit's cap too (I8, F2: the highest water temperature is the circuit's).
    limits = replace(inner.limits, hard_min=92.0, hard_max=95.0)
    inner = replace(inner, limits=limits, circuit_max=95.0)
    writer = make_writer(hass, replace(parsed, loop=replace(parsed.loop, control=inner)))
    with pytest.raises(WriteError, match="92"):
        await writer.hand_back(release_from=45.0)
    sent = [call[2] for call in calls]
    released = {
        "entity": [{"entity_id": "switch.ch"}, {"entity_id": "number.flow", "value": 0.0}],
        "opentherm_gw": [
            {"gateway_id": "gw1", "ch_override": True},
            {"gateway_id": "gw1", "temperature": 0},
        ],
        "otgw_mqtt": [
            {"topic": "OTGW/set/otgw-1/chenable", "payload": "1"},
            {"topic": "OTGW/set/otgw-1/ctrlsetpt", "payload": "0"},
        ],
    }[path]
    assert sent == released


@pytest.mark.parametrize("path", ["entity", *GATEWAYS])
@pytest.mark.parametrize("boiler_max", [40.0, None], ids=["capped", "uncapped"])
async def test_the_lowest_a_hand_back_writes_first_keeps_below_the_maxima(
    hass: HomeAssistant, path: str, boiler_max: float | None
) -> None:
    """PB-26: the lowest water temperature 45 °C, the boiler's maximum 40 °C: the hand-back's
    first part sends 40, not 45, and its release is judged against what it sent. Negative:
    without the maximum, 45."""
    calls = record(hass, *NUMBER_AND_SWITCH, *GATEWAY_SERVICES)
    if path == "entity":
        hass.states.async_set("number.flow", "38", {"unit_of_measurement": "°C"})
        section = value_hand_back(hand_back_value=30)
    else:
        hass.states.async_set(READ_BACK, "38", {"unit_of_measurement": "°C"})
        section = GATEWAYS[path] | {"confirmed_entity": READ_BACK}
    writer = make_writer(hass, parse_control(section | {"hard_min": 45}, INSTALLATION, boiler_max))
    checks = await writer.hand_back(release_from=38.0)
    expected = 45.0 if boiler_max is None else boiler_max
    first = calls[0][2]
    sent = first.get("value", first.get("temperature", first.get("payload")))
    assert float(sent) == expected
    assert checks[-1].lowest == expected


@pytest.mark.parametrize("value", [float("nan"), float("inf"), 95.0, -1.0])
async def test_a_number_without_a_range_refuses_an_implausible_setpoint(
    hass: HomeAssistant, value: float
) -> None:
    """TB-04: a number entity without min, max or step still refuses what no boiler takes."""
    calls = record(hass, ("number", "set_value"))
    hass.states.async_set("number.flow", "40", {"unit_of_measurement": "°C"})
    writer = make_writer(hass, options(**value_hand_back()))
    with pytest.raises(WriteError):
        await writer.write_setpoint(value)
    assert calls == []


async def test_a_value_hand_back_without_its_value_fails_and_stays_owed(
    hass: HomeAssistant,
) -> None:
    """A value hand-back whose value is missing (options from outside the form): the lowest
    goes, the release fails with its reason and stays owed; nothing is guessed."""
    calls = record(hass, ("number", "set_value"))
    hass.states.async_set("number.flow", "45", {"unit_of_measurement": "°C"})
    writer = make_writer(hass, options(**value_hand_back(hand_back_value=None)))
    with pytest.raises(HandBackFailed, match="no hand-back value") as failed:
        await writer.hand_back(release_from=45.0)
    assert calls == [("number", "set_value", {"entity_id": "number.flow", "value": LOWEST})]
    (check,) = failed.value.checks
    assert (check.expected, check.written) == (None, False)


class _NumberComponent:
    """Home Assistant's ``number`` component as far as the step's unit goes (PB-42)."""

    def __init__(self, native_unit: str | None) -> None:
        self._native_unit = native_unit

    def get_entity(self, entity_id: str) -> object:
        from types import SimpleNamespace

        return SimpleNamespace(native_unit_of_measurement=self._native_unit)


async def test_a_celsius_number_shown_in_fahrenheit_keeps_its_device_grid(
    hass: HomeAssistant,
) -> None:
    """PB-42: Home Assistant shows a °C number in °F but keeps its step in °C — 0.5 °C is a
    0.9 °F grid from its shown ``min``; a value on it is written, and the too-coarse check
    measures the device's step (1.5 °C is 1.5 K, not 0.83 K)."""
    from custom_components.vtherm_smart_boiler.transport.entities import read_grid

    hass.data["number"] = _NumberComponent("°C")
    calls = record(hass, ("number", "set_value"))
    shown = {"unit_of_measurement": "°F", "step": 0.5, "min": 68.0, "max": 176.0}
    hass.states.async_set("number.flow", "113.0", shown)
    writer = make_writer(
        hass,
        options(
            write_path="entity",
            setpoint_entity="number.flow",
            write_type="held",
            hand_back="value",
            hand_back_value=40,
            hand_back_value_effect="own_control",
        ),
    )
    await writer.write_setpoint(45.5)
    assert calls[-1][2]["value"] == pytest.approx(113.9)
    with pytest.raises(WriteError):
        await writer.write_setpoint(45.3)  # 113.54 °F: off the device's 0.9 °F grid
    grid = read_grid(hass, "number.flow")
    assert grid is not None
    assert grid.step == pytest.approx(0.9)
    assert grid.step_k == pytest.approx(0.5)
    hass.states.async_set("number.flow", "113.0", {**shown, "step": 1.5})
    coarse = read_grid(hass, "number.flow")
    assert coarse is not None
    assert coarse.too_coarse


@pytest.mark.parametrize("component", [None, object(), _NumberComponent(None)])
async def test_a_number_whose_device_unit_is_not_known_keeps_its_shown_step(
    hass: HomeAssistant, component: object
) -> None:
    """PB-42, negative: without the entity object or its unit the step is taken in the shown
    unit, as before."""
    from custom_components.vtherm_smart_boiler.transport.entities import read_grid

    hass.data["number"] = component
    hass.states.async_set(
        "number.flow", "113.0", {"unit_of_measurement": "°F", "step": 0.5, "min": 68.0}
    )
    grid = read_grid(hass, "number.flow")
    assert grid is not None
    assert grid.step == pytest.approx(0.5)
    hass.states.async_set("input_number.flow", "45", {"unit_of_measurement": "°C", "step": 0.5})
    plain = read_grid(hass, "input_number.flow")
    assert plain is not None
    assert plain.step == pytest.approx(0.5)


# --- I14.3: the release of a modulation cap an earlier version left ------------------------------

CAP_ENTITY_PATH = {
    "write_path": "entity",
    "setpoint_entity": "number.flow",
    "write_type": "expiring",
    "hand_back": "timeout",
    "modulation_cap_entity": "number.selburnpow",
}


async def test_the_gateways_release_of_a_cap(hass: HomeAssistant) -> None:
    """I14.3: a cap an earlier version left is released — ``MM=`` cleared through opentherm_gw
    (``-1``) and through the firmware's MQTT (a non-numeric value); a gateway read-back
    unavailable makes it a failure."""
    calls = record(hass, ("opentherm_gw", "set_max_modulation"), ("mqtt", "publish"))
    hass.states.async_set(READ_BACK, "45.0", {"unit_of_measurement": "°C"})
    otgw = writers.make_cap_writer(
        hass, options(**GATEWAYS["opentherm_gw"], confirmed_entity=READ_BACK)
    )
    assert isinstance(otgw, writers.OpenthermGwCapWriter)
    assert otgw.read_back is None
    assert otgw.services == {("opentherm_gw", "set_max_modulation")}
    assert await otgw.release() is None
    mqtt = writers.make_cap_writer(
        hass, options(**GATEWAYS["otgw_mqtt"], confirmed_entity=READ_BACK)
    )
    assert isinstance(mqtt, writers.OtgwMqttCapWriter)
    assert mqtt.read_back is None
    assert mqtt.services == {("mqtt", "publish")}
    assert await mqtt.release() is None
    assert calls == [
        ("opentherm_gw", "set_max_modulation", {"gateway_id": "gw1", "level": -1}),
        ("mqtt", "publish", {"topic": "OTGW/set/otgw-1/maxmodulation", "payload": "-"}),
    ]
    hass.states.async_set(READ_BACK, "unavailable")
    with pytest.raises(WriteError, match="not connected"):
        await otgw.release()


async def test_the_cap_entity_is_released_as_it_takes_values(hass: HomeAssistant) -> None:
    """I14.3: the cap's number entity is set to 100 %, or its maximum where lower; a unit that is
    no percentage, or the entity away, is a failure."""
    calls = record(hass, ("number", "set_value"))
    writer = writers.make_cap_writer(hass, options(**CAP_ENTITY_PATH))
    assert isinstance(writer, writers.EntityCapWriter)
    assert writer.read_back == "number.selburnpow"
    assert writer.services == {("number", "set_value")}
    percent = {"unit_of_measurement": "%", "min": 0, "max": 254, "step": 1}
    hass.states.async_set("number.selburnpow", "45", percent)
    assert await writer.release() == 100.0
    hass.states.async_set("number.selburnpow", "80", {"max": 80})
    assert await writer.release() == 80.0
    hass.states.async_set("number.selburnpow", "40", {"unit_of_measurement": "°C"})
    with pytest.raises(WriteError, match="not a percentage"):
        await writer.release()
    hass.states.async_set("number.selburnpow", "unavailable")
    with pytest.raises(WriteError, match="unavailable"):
        await writer.release()
    assert [call[2]["value"] for call in calls] == [100.0, 80.0]


def test_the_caps_services_and_targets() -> None:
    """I14.3: the release's service and entity count among a writer's wherever it has a target;
    never for a relay, nor without one."""
    entity = options(**CAP_ENTITY_PATH)
    assert writer_services(entity) == {("number", "set_value")}
    assert writer_entities(entity) == ("number.flow", "number.selburnpow")
    no_target = options(**{**CAP_ENTITY_PATH, "modulation_cap_entity": None})
    assert writers.cap_services(no_target) == frozenset()
    assert writer_entities(no_target) == ("number.flow",)
    gateway = options(**GATEWAYS["opentherm_gw"])
    assert writer_services(gateway) == {
        ("opentherm_gw", "set_control_setpoint"),
        ("opentherm_gw", "set_central_heating_ovrd"),
        ("opentherm_gw", "set_max_modulation"),
    }
    assert writers.cap_services(options(**GATEWAYS["otgw_mqtt"])) == {("mqtt", "publish")}
    relay = options(write_path="relay", relay_entity="switch.relay")
    assert writers.cap_services(relay) == frozenset()


async def test_no_cap_writer_without_a_target(hass: HomeAssistant) -> None:
    assert (
        writers.make_cap_writer(hass, options(write_path="relay", relay_entity="switch.r")) is None
    )
    assert (
        writers.make_cap_writer(hass, options(**{**CAP_ENTITY_PATH, "modulation_cap_entity": None}))
        is None
    )
    # Switched off, a writer is still made: a cap the last run left is released through it.
    assert writers.make_cap_writer(hass, options(**CAP_ENTITY_PATH)) is not None


# --- T6: the gateway's lowest lapsing setpoint from its device file ---------------------------


@pytest.mark.parametrize("path", list(GATEWAYS))
@pytest.mark.parametrize(("min_c", "floor"), [(10, 10.0), (8, 8.0), (5, 8.0)])
async def test_the_gateway_floor_is_the_files_never_below_its_own(
    hass: HomeAssistant, path: str, min_c: float, floor: float
) -> None:
    """T6: a gateway writer refuses an override between 0 and the device's lowest lapsing
    setpoint, as the device file gives it — never below its own 8 °C, whatever the file says:
    such an override would never lapse. The release is the code's whatever the file: the
    lowest, ``CH=1``, then ``CS=0``."""
    use_changed_file("otgw.yaml", set_at("behaviour.setpoint.min_c", min_c))
    calls = record(hass, *GATEWAY_SERVICES)
    hass.states.async_set(READ_BACK, "45.0", {"unit_of_measurement": "°C"})
    control = parse_control(
        {**GATEWAYS[path], "confirmed_entity": READ_BACK},
        INSTALLATION,
        None,
        connection=Connection(path),
    )
    writer = make_writer(hass, control)
    with pytest.raises(WriteError, match="outside"):
        await writer.write_setpoint(floor - 0.5)
    assert calls == []
    await writer.write_setpoint(floor)
    await writer.hand_back()
    sent = [
        data.get("temperature", data.get("ch_override", data.get("payload")))
        for _domain, _service, data in calls
    ]
    if path == "opentherm_gw":
        assert sent == [floor, LOWEST, True, 0]
    else:
        assert sent == [f"{floor:.1f}", f"{LOWEST:.1f}", "1", "0"]
