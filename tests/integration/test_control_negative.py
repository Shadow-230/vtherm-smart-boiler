"""I19.10 (the testing session's list, §3 items 5 and 6): control where its targets or its
connection are not what the options promise.

A setpoint target Home Assistant does not have — never there, or removed after —, and the
boiler's connection changed while control holds the boiler: the old route hands the boiler back
through the path it was taken with, and the new one starts only once its blockers are clear.
What the code does not do yet is marked ``xfail`` with the finding."""

# The control tests' ``rig`` fixtures are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811
from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_control import (  # the rig fixtures come with them
    CONFIRMED,
    EXPECTED,
    HAND_BACK,
    LOWEST,
    MQTT_PATH,
    FakeNumber,
    FakeSwitch,
    OtgwFirmware,
    Rig,
    add_entry,
    blockers,
    gateway_entry_options,
    held_entity,
    mqtt_hand_back,
    mqtt_rig,  # noqa: F401
    options,
    published,
    restorable,
    rig,  # noqa: F401
    seed_stores,
    set_up,
    start,
    taken_with,
    unit_of,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

# --- A setpoint target Home Assistant does not have ----------------------------------------------

GHOST = "input_number.not_there"


async def missing_target(rig: Rig, when: str) -> tuple[FakeNumber, FakeSwitch]:
    """An entry on the entity path — a held setpoint, its own read-back, a held heating switch,
    handed back to the device's own control at 50 °C — whose setpoint entity Home Assistant does
    not have: picked as an ID it never had (``never_there``), or removed after the entry started
    (``removed``). The fakes record every write their services get, whatever entity it names."""
    number = FakeNumber(rig.hass)
    number.register()
    switch = FakeSwitch(rig.hass)
    switch.register()
    setpoint = GHOST if when == "never_there" else number.entity_id
    control = held_entity(number) | {
        "setpoint_entity": setpoint,
        "confirmed_entity": setpoint,
        "ch_entity": switch.entity_id,
        "ch_write_type": "held",
    }
    await start(rig, **control)
    if when == "removed":
        rig.hass.states.async_remove(number.entity_id)
    await rig.advance(10)
    return number, switch


@pytest.mark.xfail(
    strict=True,
    reason=(
        "I19.10 finding: no blocker names a setpoint entity Home Assistant does not have — "
        "switching control on is accepted, the heating switch is written on every 10 s while "
        "every setpoint write fails, and control shows 'heating'"
    ),
)
@pytest.mark.parametrize("when", ["never_there", "removed"])
async def test_a_setpoint_entity_that_does_not_exist_blocks_control_on(rig: Rig, when: str) -> None:
    """Switching control on is refused with a reason, and nothing is written — neither the
    setpoint nor the heating switch."""
    number, switch = await missing_target(rig, when)
    assert blockers(rig)
    with pytest.raises(ServiceValidationError):
        await rig.switch(True)
    await rig.advance(60)
    assert number.writes == []
    assert switch.writes == []


@pytest.mark.parametrize("when", ["never_there", "removed"])
async def test_a_setpoint_entity_that_does_not_exist_is_never_written_and_is_told(
    rig: Rig, when: str
) -> None:
    """What the code holds to today: no setpoint goes anywhere — not to another entity of the
    same service —, the write-failed alarm is on, and switching off leaves the hand-back owed
    with its alarm, as it cannot get through; once the entity is back — at a value of its own —,
    the owed hand-back goes out through it."""
    number, _switch = await missing_target(rig, when)
    await rig.switch(True)
    await rig.advance(60)
    assert number.writes == []
    assert rig.state("binary_sensor", "alarm_write_failed").state == "on"
    await rig.switch(False)
    unit = unit_of(rig)
    assert unit.hand_back_owed
    assert rig.state("binary_sensor", "alarm_hand_back_failed").state == "on"
    assert number.writes == []
    if when == "removed":
        number.value = 45.0  # not the hand-back value, which would show it made
        number.publish(number.value)  # the entity is back
        await rig.advance(130)
        assert number.writes[:2] == [LOWEST, 50.0]
        assert not unit.hand_back_owed


# --- The connection changed while control holds the boiler --------------------------------------


async def mqtt_control(rig: Rig, firmware: OtgwFirmware) -> MockConfigEntry:
    """Control through the OTGW firmware over MQTT, its connection answered, holding the
    boiler."""
    read_back = await firmware.start()
    entry_options = options(rig.zones, **MQTT_PATH, gateway_id=None, confirmed_entity=read_back)
    entry_options["boiler"] |= {"connection": "otgw_mqtt", "control_mode": "full"}
    entry = add_entry(rig, entry_options)
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(60)
    assert unit_of(rig).holding
    return entry


async def unload(rig: Rig, entry: MockConfigEntry) -> None:
    """The entry unloaded while time goes on — its hand-back waits for the read-back —, so that
    MQTT's last unsubscribe has run before the test ends."""
    unloading = rig.hass.async_create_task(rig.hass.config_entries.async_unload(entry.entry_id))
    await rig.advance(30)
    assert unloading.done()
    assert unloading.result()


async def test_the_connection_cannot_change_in_the_form_while_control_holds_the_boiler(
    mqtt_rig: Rig, mqtt_client_mock: Any
) -> None:
    """The connection panel takes the new answer, but the save shows the interface item with
    the reason: control holds the boiler, and its hand-back must go through the route that has
    it — the user switches control off first. Nothing is saved; nothing goes through the new
    route; control goes on through the old one."""
    rig = mqtt_rig
    entry = await mqtt_control(rig, OtgwFirmware(rig.hass))
    # The gateway's entry shown as running, as the control forms need (P-69); MQTT's runs.
    for gateway_entry in rig.hass.config_entries.async_entries("opentherm_gw"):
        gateway_entry.mock_state(rig.hass, ConfigEntryState.LOADED)
    stored = copy.deepcopy(dict(entry.options))
    manager = rig.hass.config_entries.options
    menu = await manager.async_init(entry.entry_id)
    result = await manager.async_configure(menu["flow_id"], {"next_step_id": "connection"})
    answers = {"connection": "opentherm_gw", "heat_source": "gas", "type": "combi"}
    result = await manager.async_configure(result["flow_id"], answers)
    result = await manager.async_configure(result["flow_id"], {"next_step_id": "save"})
    assert (result["step_id"], result["errors"]) == ("interface", {"base": "control_holds_boiler"})
    manager.async_abort(result["flow_id"])
    count = len(published(mqtt_client_mock))
    await rig.advance(60)
    assert dict(entry.options) == stored
    assert rig.gateway.calls == []
    assert unit_of(rig).holding
    assert any(topic.endswith("/ctrlsetpt") for topic, _ in published(mqtt_client_mock)[count:])
    await unload(rig, entry)


async def test_a_connection_changed_while_control_holds_hands_back_through_the_old_route(
    mqtt_rig: Rig, mqtt_client_mock: Any
) -> None:
    """The options changed outside the form while control holds the boiler through the OTGW
    firmware over MQTT — the connection now the gateway's integration. The run they reload ends
    with the safe hand-back through MQTT, the route the boiler was taken with; the new run
    blocks control with the reason — the control section belongs to another connection —, and
    nothing goes through the gateway's services, nor anything but the hand-back over MQTT. Once
    the control section is the gateway's, its blockers are clear and control takes the boiler
    through it alone."""
    rig = mqtt_rig
    entry = await mqtt_control(rig, OtgwFirmware(rig.hass))
    count = len(published(mqtt_client_mock))
    changed = copy.deepcopy(dict(entry.options))
    changed["boiler"]["connection"] = "opentherm_gw"
    rig.hass.config_entries.async_update_entry(entry, options=changed)
    await rig.advance(60)  # the reload's hand-back waits for the read-back: time goes on
    sent = published(mqtt_client_mock)[count:]
    hand_back = mqtt_hand_back(LOWEST)
    assert sent[-3:] == hand_back  # the release last
    first = sent.index(hand_back[0])  # a keep-alive may come before the reload
    assert set(sent[first:]) <= set(hand_back)  # from then on, nothing but the hand-back
    assert rig.gateway.calls == []
    assert blockers(rig) == ["connection_not_for_path"]
    unit = unit_of(rig)
    assert not unit.holding
    assert not unit.hand_back_owed
    assert unit.enabled  # the wish stays: control starts once nothing blocks it
    count = len(published(mqtt_client_mock))
    gateway = copy.deepcopy(dict(entry.options))
    gateway["control"] |= {"write_path": "opentherm_gw", "gateway_id": "gw"}
    gateway["signals"]["ch_setpoint"] = CONFIRMED
    rig.hass.config_entries.async_update_entry(entry, options=gateway)
    await rig.advance(60)
    assert blockers(rig) == []
    assert rig.gateway.setpoints()[:1] == [EXPECTED]
    assert unit_of(rig).holding
    assert published(mqtt_client_mock)[count:] == []


@pytest.mark.xfail(
    strict=True,
    reason=(
        "I19.10 finding: where control is in the options, an owed hand-back goes through the "
        "options' write path (``ControlUnit`` built from them), not through the one the boiler "
        "was taken with — only a unit that just hands back is built from ``taken_with``"
    ),
)
async def test_an_owed_hand_back_goes_through_the_path_the_boiler_was_taken_with(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The last run held the boiler through a held setpoint entity (a crash, control on); the
    options now control through the gateway — changed outside the form, a restored backup, say.
    At the start, the boiler is handed back through the entity that has its value: the lowest,
    then the hand-back value; nothing goes through the gateway before that."""
    number = FakeNumber(rig.hass)
    number.register()
    entry_options = gateway_entry_options(rig)
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=entry_options)
    entry.add_to_hass(rig.hass)
    held = taken_with(rig, **held_entity(number))
    seed_stores(hass_storage, entry, restorable(rig, taken_with=held), "0.2.2")
    await set_up(rig, entry)
    await rig.advance(10)
    assert number.writes[:2] == [LOWEST, 50.0]
    assert rig.gateway.calls[:3] != HAND_BACK
