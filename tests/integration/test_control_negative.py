"""I19.10 (the testing session's list, §3 item 6): control when its connection is not what the
options promise.

The boiler's connection changed while control holds the boiler: the old route hands the boiler
back through the path it was taken with, and the new one starts only once its blockers are clear.
A hand-back the last run left owed goes through the options the boiler was taken with — after a
crash, a retry, a reload — and control takes it through the options now only once it is done."""

# The control tests' ``rig`` fixtures are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811
from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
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
    issue,
    mqtt_hand_back,
    mqtt_rig,  # noqa: F401
    options,
    published,
    restorable,
    rig,  # noqa: F401
    seed_stores,
    set_up,
    stored_control,
    taken_with,
    unit_of,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

# A setpoint target Home Assistant does not have: tests/integration/test_control_missing_target.py.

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


# --- An owed hand-back goes through the options the boiler was taken with -----------------------

# Another gateway, and its own setpoint read-back, for a change of the targets alone.
OTHER_GATEWAY = "gw2"
OTHER_READ_BACK = "sensor.other_gateway_control_setpoint"
# What the plugin writes through: the gateway's services, a setpoint entity, a heating switch.
WRITE_DOMAINS = ("opentherm_gw", "input_number", "input_boolean")
EARLIER_ROUTE = "hand_back_on_earlier_route"


def writes(rig: Rig) -> list[tuple[str, Any]]:
    """The plugin's writes in the order they were made: the domain, with the gateway's ID for
    a gateway's call."""
    assert rig.spy is not None
    return [
        (domain, data.get("gateway_id"))
        for domain, _service, data in rig.spy.plugin_calls()
        if domain in WRITE_DOMAINS
    ]


async def taken_by_gateway(
    rig: Rig, hass_storage: dict[str, Any]
) -> tuple[MockConfigEntry, FakeNumber, FakeSwitch]:
    """The last run held the boiler through the gateway (a crash, control on); the options now
    control through another connection — an entity of another device: a held setpoint with its
    own read-back and a held heating switch, handed back to the device's own control at 50 °C —
    changed outside the form, a restored backup, say. The gateway keeps its override: the
    hand-back does not get through yet."""
    number, switch = FakeNumber(rig.hass), FakeSwitch(rig.hass)
    number.register()
    switch.register()
    control = held_entity(number) | {"ch_entity": switch.entity_id, "ch_write_type": "held"}
    entry_options = options(rig.zones, **control)
    entry_options["boiler"] |= {"connection": "other_entity", "control_mode": "full"}
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=entry_options)
    entry.add_to_hass(rig.hass)
    seed_stores(hass_storage, entry, restorable(rig), "0.2.2")  # taken with the gateway's
    rig.gateway.ignore_release = True
    await set_up(rig, entry)
    return entry, number, switch


async def test_an_owed_hand_back_goes_through_the_path_the_boiler_was_taken_with(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The last run held the boiler through a held setpoint entity (a crash, control on); the
    options now control through the gateway — changed outside the form, a restored backup, say.
    At the start, the boiler is handed back through the entity that has its value: the lowest,
    then the hand-back value; nothing goes through the gateway before that. Its read-back ends
    the debt, and control — on, as the user left it — then takes the boiler through the gateway:
    a new session, stored with the gateway's options."""
    number = FakeNumber(rig.hass)
    number.register()
    entry_options = gateway_entry_options(rig)
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=entry_options)
    entry.add_to_hass(rig.hass)
    held = taken_with(rig, **held_entity(number))
    seed_stores(hass_storage, entry, restorable(rig, taken_with=held), "0.2.2")
    await set_up(rig, entry)
    await rig.advance(10)
    assert number.writes == [LOWEST, 50.0]
    assert rig.gateway.calls[:3] != HAND_BACK
    assert writes(rig)[:2] == [("input_number", None)] * 2  # the entity first
    assert ("input_number", None) not in writes(rig)[2:]
    unit = unit_of(rig)
    assert not unit.hand_back_owed
    assert rig.gateway.setpoints()[:1] == [EXPECTED]
    assert unit.holding
    assert stored_control(hass_storage, rig)["taken_with"]["write_path"] == "opentherm_gw"


async def test_a_crash_then_another_connection_hands_back_through_the_gateway_first(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The boiler taken through the gateway, the options now another connection's
    (``taken_by_gateway``): the hand-back goes to the gateway — the lowest, CH=1, CS=0 — and,
    not confirmed, its release again every minute; meanwhile control waits with its reason,
    the new device gets nothing, the alarm and the owed hand-back's issue tell, and the store
    keeps the gateway's options. A reload carries the debt over: the next run hands back through
    the gateway again. Once the gateway's read-back shows the release, the debt ends, and
    control — on, as the user left it — takes the boiler through the new device: a new session.
    Nothing more goes to the gateway."""
    entry, number, switch = await taken_by_gateway(rig, hass_storage)
    await rig.advance(130)
    assert rig.gateway.calls[:3] == HAND_BACK
    retries = rig.gateway.calls[3:]
    assert retries
    assert set(retries) <= {("ch", True), ("setpoint", 0.0)}  # never the lowest again (PB-10)
    assert (number.writes, switch.writes) == ([], [])
    assert blockers(rig) == [EARLIER_ROUTE]
    unit = unit_of(rig)
    assert unit.hand_back_owed
    assert unit.holding
    assert rig.state("binary_sensor", "alarm_hand_back_failed").state == "on"
    assert issue(rig, "hand_back_owed") is not None
    assert stored_control(hass_storage, rig)["taken_with"]["write_path"] == "opentherm_gw"
    # A reload, while time goes on: the stop's hand-back waits for the read-back and does not
    # get through either; the next run makes it again, whole.
    count = len(rig.gateway.calls)
    reloading = rig.hass.async_create_task(rig.hass.config_entries.async_reload(entry.entry_id))
    await rig.advance(30)
    assert reloading.done()
    assert reloading.result()
    assert rig.gateway.calls[count:][-3:] == HAND_BACK
    assert (number.writes, switch.writes) == ([], [])
    assert blockers(rig) == [EARLIER_ROUTE]
    assert stored_control(hass_storage, rig)["taken_with"]["write_path"] == "opentherm_gw"
    rig.gateway.ignore_release = False
    await rig.advance(70)
    unit = unit_of(rig)
    assert not unit.hand_back_owed
    assert issue(rig, "hand_back_owed") is None
    assert blockers(rig) == []
    assert number.writes[:1] == [EXPECTED]
    assert unit.holding
    assert stored_control(hass_storage, rig)["taken_with"]["write_path"] == "entity"
    count = len(rig.gateway.calls)
    await rig.advance(120)
    assert len(rig.gateway.calls) == count
    first_entity = writes(rig).index(("input_number", None))
    assert ("opentherm_gw", "gw") not in writes(rig)[first_entity:]


async def test_a_gateway_gone_for_good_is_settled_by_hand_and_control_starts(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The gateway the boiler was taken with never shows the release (taken away, say): the
    debt stays, control waits, and the new device gets nothing — until the user confirms in the
    owed hand-back's repair issue that the boiler runs on its own. Then retrying stops, the
    issue and the alarm go, and control takes the boiler through the new device."""
    from homeassistant.components.repairs import DOMAIN as REPAIRS
    from homeassistant.setup import async_setup_component

    _entry, number, _switch = await taken_by_gateway(rig, hass_storage)
    await rig.advance(130)
    found = issue(rig, "hand_back_owed")
    assert found is not None
    assert number.writes == []
    assert await async_setup_component(rig.hass, REPAIRS, {})
    repairs = rig.hass.data[REPAIRS]  # a dict up to 2026.11, a RepairsData from 2026.12
    manager = getattr(repairs, "flow_manager", None) or repairs["flow_manager"]
    flow = await manager.async_init(DOMAIN, data={"issue_id": found.issue_id})
    flow = await manager.async_configure(flow["flow_id"], {})
    assert flow["type"] == "create_entry"
    count = len(rig.gateway.calls)
    await rig.advance(70)
    assert len(rig.gateway.calls) == count  # no more retries
    assert issue(rig, "hand_back_owed") is None
    assert rig.state("binary_sensor", "alarm_hand_back_failed").state == "off"
    assert blockers(rig) == []
    assert number.writes[:1] == [EXPECTED]
    assert not unit_of(rig).hand_back_owed


async def test_only_the_targets_changed_hands_back_through_the_ones_taken(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The same connection and write path, other targets: the options now name another gateway
    and its read-back. The owed hand-back goes to the gateway the boiler was taken with, judged
    by that gateway's read-back; only then does control take the boiler through the other one."""
    MockConfigEntry(domain="opentherm_gw", data={"id": OTHER_GATEWAY}).add_to_hass(rig.hass)
    rig.hass.states.async_set(OTHER_READ_BACK, "40.0", {"unit_of_measurement": "°C"})
    entry_options = gateway_entry_options(
        rig, gateway_id=OTHER_GATEWAY, confirmed_entity=OTHER_READ_BACK
    )
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=entry_options)
    entry.add_to_hass(rig.hass)
    seed_stores(hass_storage, entry, restorable(rig), "0.2.2")  # taken with "gw"
    await set_up(rig, entry)
    await rig.advance(10)
    assert rig.gateway.calls[:3] == HAND_BACK
    sent = writes(rig)
    assert sent[:3] == [("opentherm_gw", "gw")] * 3
    assert sent[3:]  # then the new session
    assert set(sent[3:]) == {("opentherm_gw", OTHER_GATEWAY)}
    unit = unit_of(rig)
    assert not unit.hand_back_owed
    assert unit.holding


@pytest.mark.parametrize(
    "taken", ["not options", {"write_path": "no such path"}], ids=["not_a_mapping", "unparsable"]
)
async def test_options_taken_with_that_cannot_be_read_hand_back_as_before_and_tell(
    rig: Rig, hass_storage: dict[str, Any], taken: Any
) -> None:
    """A hand-back is owed, and the options the boiler was taken with cannot be read: it goes
    out as before this change — through the options as they are now, the gateway — and the
    owed hand-back's repair issue is up at once. It stays after the hand-back has gone through,
    and after a reload, as the boiler may be held where it was taken; control, on as the user
    left it, runs meanwhile. The user's confirmation ends it."""
    from homeassistant.components.repairs import DOMAIN as REPAIRS
    from homeassistant.setup import async_setup_component

    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=gateway_entry_options(rig)
    )
    entry.add_to_hass(rig.hass)
    seed_stores(hass_storage, entry, restorable(rig, taken_with=taken), "0.2.2")
    await set_up(rig, entry)
    assert issue(rig, "hand_back_owed") is not None  # at once, not after the start's grace
    await rig.advance(30)
    assert rig.gateway.calls[:3] == HAND_BACK
    unit = unit_of(rig)
    assert not unit.hand_back_owed
    assert unit.holding  # a new session
    assert issue(rig, "hand_back_owed") is not None
    assert stored_control(hass_storage, rig)["route_unknown"] is True
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done()
    await rig.advance(10)
    found = issue(rig, "hand_back_owed")
    assert found is not None
    assert await async_setup_component(rig.hass, REPAIRS, {})
    repairs = rig.hass.data[REPAIRS]  # a dict up to 2026.11, a RepairsData from 2026.12
    manager = getattr(repairs, "flow_manager", None) or repairs["flow_manager"]
    flow = await manager.async_init(DOMAIN, data={"issue_id": found.issue_id})
    flow = await manager.async_configure(flow["flow_id"], {})
    assert flow["type"] == "create_entry"
    await rig.advance(10)
    assert issue(rig, "hand_back_owed") is None
    assert "route_unknown" not in stored_control(hass_storage, rig)
    assert unit_of(rig).holding  # the session goes on
