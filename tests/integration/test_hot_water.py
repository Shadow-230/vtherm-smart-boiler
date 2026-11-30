"""The hot-water setpoint (I14.18): the owner's one exception to "nothing written to the boiler's
persistent memory" — off by default; written only when set, through the connection's path, at
most ten times in 24 hours, within the boiler's bounds; nothing written at a start."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import (
    MockConfigEntry,
    MockModule,
    async_mock_service,
    mock_integration,
    mock_restore_cache_with_extra_data,
)

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.hot_water import WRITES_PER_DAY
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import FakeBoiler

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

SETPOINT = "number.boiler_hot_water_setpoint"
DHW_NUMBER = "input_number.ems_esp_dhw_seltemp"  # its own domain: number.set_value is ours
READ_BACK = "sensor.boiler_dhw_setpoint"
LOW, HIGH = "sensor.boiler_dhw_lower", "sensor.boiler_dhw_upper"
CELSIUS = {"unit_of_measurement": "°C", "device_class": "temperature"}


def options(connection: str, dhw: str = "combi", **hot_water: Any) -> dict[str, Any]:
    """An entry's options at the advanced level for ``connection``; ``hot_water``: the section,
    switched on, with these answers."""
    boiler = {"class": "flow_setpoint", "dhw": dhw, "connection": connection}
    if connection == "otgw_mqtt":
        boiler |= {"mqtt_top": "OTGW", "mqtt_node": "otgw-1"}
    found: dict[str, Any] = {"level": "advanced", "boiler": boiler}
    if hot_water:
        found["hot_water"] = {"hot_water_setpoint": True} | hot_water
    return found


async def set_up(hass: HomeAssistant, entry_options: dict[str, Any]) -> MockConfigEntry:
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    signals = {s.value: boiler.entity(s) for s in boiler.signals}
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": signals} | entry_options
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def set_value(hass: HomeAssistant, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": SETPOINT, "value": value}, blocking=True
    )


def dhw_number(hass: HomeAssistant, value: str = "50", **attributes: Any) -> None:
    """EMS-ESP's hot-water setpoint as a number entity, in °C, 30–70."""
    hass.states.async_set(
        DHW_NUMBER,
        value,
        {"unit_of_measurement": "°C", "min": 30, "max": 70, "step": 1} | attributes,
    )


# --- the entity -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("entry_options", "created"),
    [
        (options("opentherm_gw", hot_water_gateway="gw"), True),
        (options("opentherm_gw"), False),  # off by default
        (options("opentherm_gw", dhw="none", hot_water_gateway="gw"), False),  # no hot water
        (options("relay", hot_water_gateway="gw"), False),  # never through a relay
        (options("opentherm_gw", hot_water_setpoint=True), False),  # no gateway known
        (options("otgw_mqtt", hot_water_setpoint=True), True),
        (options("other_entity", hot_water_setpoint=True), False),  # no number picked
        (options("ems_esp", hot_water_entity=DHW_NUMBER), True),
    ],
    ids=["gateway", "off", "no_hot_water", "relay", "no_gateway", "mqtt", "no_entity", "entity"],
)
async def test_the_entity_exists_only_where_switched_on_and_writable(
    hass: HomeAssistant, entry_options: dict[str, Any], created: bool
) -> None:
    """Off by default; only for a boiler that heats hot water, through a gateway or a writable
    entity with what the path needs — never a relay."""
    await set_up(hass, entry_options)
    assert (hass.states.get(SETPOINT) is not None) is created


async def test_nothing_is_written_at_a_start_and_a_set_value_goes_to_the_gateway(
    hass: HomeAssistant,
) -> None:
    """Through Home Assistant's OpenTherm Gateway: nothing at the start; a value set goes to
    ``set_hot_water_setpoint`` once, and is shown as written where nothing reads it back."""
    calls = async_mock_service(hass, "opentherm_gw", "set_hot_water_setpoint")
    await set_up(hass, options("opentherm_gw", hot_water_gateway="gw"))
    state = hass.states.get(SETPOINT)
    assert state is not None
    assert state.state == "unknown"
    assert (state.attributes["min"], state.attributes["max"]) == (35.0, 65.0)  # nothing read
    assert calls == []
    await set_value(hass, 52.5)
    assert [call.data for call in calls] == [{"gateway_id": "gw", "temperature": 52.5}]
    state = hass.states.get(SETPOINT)
    assert state is not None
    assert float(state.state) == 52.5
    assert state.attributes["writes_left"] == WRITES_PER_DAY - 1
    assert state.attributes["confirmed"] is None  # nothing reads it back


async def test_over_mqtt_the_firmware_gets_its_command(hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "mqtt", "publish")
    await set_up(hass, options("otgw_mqtt", hot_water_setpoint=True))
    await set_value(hass, 55)
    assert [call.data for call in calls] == [
        {"topic": "OTGW/set/otgw-1/maxdhwsetpt", "payload": "55"}
    ]


async def test_a_writable_entity_gets_the_value_in_its_own_unit_within_its_range(
    hass: HomeAssistant,
) -> None:
    """On the entity path: its own minimum and maximum bound the setpoint, it is the read-back,
    and it gets the value in its own unit; one away or in no temperature unit fails, said."""
    calls = async_mock_service(hass, "input_number", "set_value")
    dhw_number(hass)
    await set_up(hass, options("ems_esp", hot_water_entity=DHW_NUMBER))
    state = hass.states.get(SETPOINT)
    assert state is not None
    assert (state.attributes["min"], state.attributes["max"]) == (30.0, 70.0)
    assert float(state.state) == 50.0  # the entity's own value
    await set_value(hass, 55)
    assert [c.data for c in calls if c.data["entity_id"] == DHW_NUMBER] == [
        {"entity_id": DHW_NUMBER, "value": 55.0}
    ]
    dhw_number(hass, "131", unit_of_measurement="°F", min=86, max=158)
    await set_value(hass, 60)
    assert calls[-1].data == {"entity_id": DHW_NUMBER, "value": pytest.approx(140.0)}
    dhw_number(hass, "50", unit_of_measurement="%")
    with pytest.raises(HomeAssistantError) as err:
        await set_value(hass, 50)
    assert err.value.translation_key == "hot_water_write_failed"
    hass.states.async_set(DHW_NUMBER, "unavailable")
    with pytest.raises(HomeAssistantError):
        await set_value(hass, 50)


async def test_a_value_outside_the_entitys_own_range_is_refused_there(hass: HomeAssistant) -> None:
    """The device's range narrowed after the plugin read it: the write is refused, not
    clipped."""
    calls = async_mock_service(hass, "input_number", "set_value")
    dhw_number(hass)
    entry = await set_up(hass, options("ems_esp", hot_water_entity=DHW_NUMBER))
    unit = entry.runtime_data
    assert unit is not None
    from custom_components.vtherm_smart_boiler.hot_water import async_write, hot_water_target
    from custom_components.vtherm_smart_boiler.transport.writers import WriteError

    target = hot_water_target(unit.config, entry.options)
    assert target is not None
    with pytest.raises(WriteError, match="outside its range"):
        await async_write(hass, target, 75.0)
    assert [c for c in calls if c.data["entity_id"] == DHW_NUMBER] == []


async def test_at_most_ten_writes_in_24_hours_through_a_restart(
    hass: HomeAssistant, freezer: Any
) -> None:
    """Every write counts, a failed one too; the eleventh in a day is refused with a message,
    and nothing goes; a day after the first, one more may go."""
    calls = async_mock_service(hass, "opentherm_gw", "set_hot_water_setpoint")
    await set_up(hass, options("opentherm_gw", hot_water_gateway="gw"))
    for n in range(WRITES_PER_DAY):
        await set_value(hass, 40 + n)
        freezer.tick(60)
    with pytest.raises(ServiceValidationError) as err:
        await set_value(hass, 60)
    assert err.value.translation_key == "hot_water_rate_limited"
    assert len(calls) == WRITES_PER_DAY
    state = hass.states.get(SETPOINT)
    assert state is not None
    assert state.attributes["writes_left"] == 0
    freezer.tick(24 * 3600)
    await set_value(hass, 60)
    assert len(calls) == WRITES_PER_DAY + 1


async def test_a_restart_keeps_the_writes_and_the_value_and_writes_nothing(
    hass: HomeAssistant,
) -> None:
    """What a restart kept comes back — the value last written, the writes that count — and
    nothing is written; stored data this version cannot read is nothing kept."""
    now = dt_util.utcnow().timestamp()
    stored = {"written": 48.0, "writes": [now - 60.0] * WRITES_PER_DAY}
    mock_restore_cache_with_extra_data(hass, [(State(SETPOINT, "48.0"), stored)])
    calls = async_mock_service(hass, "opentherm_gw", "set_hot_water_setpoint")
    await set_up(hass, options("opentherm_gw", hot_water_gateway="gw"))
    state = hass.states.get(SETPOINT)
    assert state is not None
    assert float(state.state) == 48.0
    assert state.attributes["writes_left"] == 0
    with pytest.raises(ServiceValidationError):
        await set_value(hass, 50)
    assert calls == []


@pytest.mark.parametrize("stored", ["garbage", {"written": "x", "writes": "y"}])
async def test_stored_data_that_cannot_be_read_is_nothing_kept(
    hass: HomeAssistant, stored: Any
) -> None:
    mock_restore_cache_with_extra_data(hass, [(State(SETPOINT, "48.0"), stored)])
    await set_up(hass, options("opentherm_gw", hot_water_gateway="gw"))
    state = hass.states.get(SETPOINT)
    assert state is not None
    assert state.state == "unknown"
    assert state.attributes["writes_left"] == WRITES_PER_DAY


async def test_the_boilers_bounds_and_read_back(hass: HomeAssistant, freezer: Any) -> None:
    """The boiler's own bounds (ID 48) where their sensors are picked, a value outside refused;
    its read-back shown, and "not taken" once it does not follow within two minutes."""
    calls = async_mock_service(hass, "opentherm_gw", "set_hot_water_setpoint")
    hass.states.async_set(LOW, "40", CELSIUS)
    hass.states.async_set(HIGH, "60", CELSIUS)
    hass.states.async_set(READ_BACK, "50", CELSIUS)
    picked = {"hot_water_read_back": READ_BACK, "hot_water_bound_low": LOW}
    await set_up(
        hass,
        options("opentherm_gw", hot_water_gateway="gw", hot_water_bound_high=HIGH, **picked),
    )
    state = hass.states.get(SETPOINT)
    assert state is not None
    assert (state.attributes["min"], state.attributes["max"]) == (40.0, 60.0)
    assert float(state.state) == 50.0
    with pytest.raises(ServiceValidationError):
        await set_value(hass, 62)  # Home Assistant's own check of the range
    entity = hass.data["entity_components"]["number"].get_entity(SETPOINT)
    with pytest.raises(ServiceValidationError) as err:
        await entity.async_set_native_value(61.0)  # the plugin's own, as the bounds may move
    assert err.value.translation_key == "hot_water_outside_bounds"
    await set_value(hass, 55)
    hass.states.async_set(READ_BACK, "55", CELSIUS)
    await hass.async_block_till_done()
    state = hass.states.get(SETPOINT)
    assert state is not None
    assert state.attributes["confirmed"] is True
    await set_value(hass, 45)
    freezer.tick(130)
    hass.states.async_set(READ_BACK, "55.0", CELSIUS | {"changed": 1})  # not followed
    await hass.async_block_till_done()
    state = hass.states.get(SETPOINT)
    assert state is not None
    assert state.attributes["confirmed"] is False
    assert len(calls) == 2


async def test_a_failing_write_is_said_and_counted(hass: HomeAssistant) -> None:
    """The gateway's service failing: the user is told; the write counts, as it may have gone."""
    await set_up(hass, options("opentherm_gw", hot_water_gateway="gw"))  # no service registered
    with pytest.raises(HomeAssistantError) as err:
        await set_value(hass, 50)
    assert err.value.translation_key == "hot_water_write_failed"
    state = hass.states.get(SETPOINT)
    assert state is not None
    assert state.attributes["writes_left"] == WRITES_PER_DAY - 1
    assert state.state == "unknown"


async def test_the_entity_takes_an_id_change(hass: HomeAssistant) -> None:
    """Renamed by the user, it keeps working: nothing of it is kept under its ID."""
    calls = async_mock_service(hass, "opentherm_gw", "set_hot_water_setpoint")
    await set_up(hass, options("opentherm_gw", hot_water_gateway="gw"))
    registry = er.async_get(hass)
    registry.async_update_entity(SETPOINT, new_entity_id="number.dhw")
    await hass.async_block_till_done()
    await hass.services.async_call(
        "number", "set_value", {"entity_id": "number.dhw", "value": 50}, blocking=True
    )
    assert len(calls) == 1


# --- the options' item ------------------------------------------------------------------------


async def open_item(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, Any]:
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    assert "hot_water" in menu["menu_options"]
    return await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "hot_water"}
    )


async def answer_and_save(
    hass: HomeAssistant, result: dict[str, Any], answer: dict[str, Any]
) -> dict[str, Any]:
    configure = hass.config_entries.options.async_configure
    result = await configure(result["flow_id"], answer)
    if result["type"] is FlowResultType.MENU:
        result = await configure(result["flow_id"], {"next_step_id": "save"})
        await hass.async_block_till_done()
    return result


@pytest.mark.parametrize(
    ("entry_options", "shown"),
    [
        (options("opentherm_gw"), True),
        (options("opentherm_gw") | {"level": "simple"}, False),
        (options("opentherm_gw", dhw="none"), False),
        (options("relay"), False),
        (options("read_only"), False),
    ],
    ids=["gateway", "simple_level", "no_hot_water", "relay", "read_only"],
)
async def test_the_item_shows_where_it_can_work(
    hass: HomeAssistant, entry_options: dict[str, Any], shown: bool
) -> None:
    entry = await set_up(hass, entry_options)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    assert ("hot_water" in menu["menu_options"]) is shown


async def test_on_a_writable_entitys_path_the_item_needs_its_number(hass: HomeAssistant) -> None:
    """Switched on, the number must be picked, in no other role, and not through a cloud
    service; saved, the entity comes; switched off, the section goes, and the entity with it."""
    from homeassistant.helpers import entity_registry as er_helper

    mock_integration(hass, MockModule("maker", partial_manifest={"iot_class": "cloud_polling"}))
    cloud = er_helper.async_get(hass).async_get_or_create("number", "maker", "dhw").entity_id
    hass.states.async_set(cloud, "50")
    dhw_number(hass)
    entry = await set_up(hass, options("ems_esp"))
    flow = hass.config_entries.options
    flame = entry.options["signals"]["flame"]
    result = await open_item(hass, entry)
    fields = [str(key) for key in result["data_schema"].schema]
    assert fields == ["hot_water_setpoint", "hot_water_entity", "hot_water_read_back"]
    for answer, error in (
        ({"hot_water_setpoint": True}, {"hot_water_entity": "hot_water_entity_missing"}),
        (
            {"hot_water_setpoint": True, "hot_water_entity": flame},
            {"hot_water_entity": "hot_water_entity_in_another_role"},
        ),
        (
            {"hot_water_setpoint": True, "hot_water_entity": cloud},
            {"hot_water_entity": "write_through_cloud"},
        ),
    ):
        result = await flow.async_configure(result["flow_id"], answer)
        assert result["errors"] == error, answer
    result = await answer_and_save(
        hass, result, {"hot_water_setpoint": True, "hot_water_entity": DHW_NUMBER}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["hot_water"] == {
        "hot_water_setpoint": True,
        "hot_water_entity": DHW_NUMBER,
    }
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(SETPOINT) is not None
    result = await answer_and_save(
        hass, await open_item(hass, entry), {"hot_water_setpoint": False}
    )
    assert "hot_water" not in entry.options
    assert hass.states.get(SETPOINT) is None


async def test_on_the_gateways_path_the_one_gateway_is_taken(hass: HomeAssistant) -> None:
    """One gateway set up, control naming none: taken without asking; none set up: said; two:
    the item asks which."""
    flow = hass.config_entries.options
    entry = await set_up(hass, options("opentherm_gw"))
    result = await open_item(hass, entry)
    assert [str(k) for k in result["data_schema"].schema] == [
        "hot_water_setpoint",
        "hot_water_read_back",
        "hot_water_bound_low",
        "hot_water_bound_high",
    ]
    result = await flow.async_configure(result["flow_id"], {"hot_water_setpoint": True})
    assert result["errors"] == {"base": "hot_water_no_gateway"}
    flow.async_abort(result["flow_id"])
    MockConfigEntry(domain="opentherm_gw", data={"id": "gw"}).add_to_hass(hass)
    result = await answer_and_save(hass, await open_item(hass, entry), {"hot_water_setpoint": True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["hot_water"] == {"hot_water_setpoint": True, "hot_water_gateway": "gw"}
    MockConfigEntry(domain="opentherm_gw", data={"id": "gw2"}).add_to_hass(hass)
    result = await open_item(hass, entry)
    assert "hot_water_gateway" in [str(k) for k in result["data_schema"].schema]
    result = await answer_and_save(
        hass, result, {"hot_water_setpoint": True, "hot_water_gateway": "gw2"}
    )
    assert entry.options["hot_water"]["hot_water_gateway"] == "gw2"


async def test_control_names_the_gateway(hass: HomeAssistant) -> None:
    """Control's gateway is the one written to: nothing more is asked or stored."""
    MockConfigEntry(domain="opentherm_gw", data={"id": "gw"}).add_to_hass(hass)
    MockConfigEntry(domain="opentherm_gw", data={"id": "gw2"}).add_to_hass(hass)
    entry = await set_up(hass, options("opentherm_gw") | {"control": {"gateway_id": "gw2"}})
    result = await open_item(hass, entry)
    assert "hot_water_gateway" not in [str(k) for k in result["data_schema"].schema]
    await answer_and_save(hass, result, {"hot_water_setpoint": True})
    assert entry.options["hot_water"] == {"hot_water_setpoint": True}


def test_switched_on_at_the_simple_level_it_is_a_hidden_advanced_setting() -> None:
    from custom_components.vtherm_smart_boiler.config_flow import has_hidden_advanced

    simple = options("opentherm_gw", hot_water_gateway="gw") | {"level": "simple"}
    assert has_hidden_advanced(simple)
    assert not has_hidden_advanced(options("opentherm_gw") | {"level": "simple"})
