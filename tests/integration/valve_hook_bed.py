"""A bed for the valve write hook of VT (W9.1, ``plan-w61-enough-flow.md`` facts 19 to 22): VT's own
thermostat code, in process, with a stand-in feature manager of the test's own registered through
``vtherm_api`` as a plugin registers its own.

What is real: VT's ``over_climate`` thermostat with valve regulation (its cycle, its demand, its
opening and closing degrees, its central boiler) and Home Assistant's ``number`` platform. What is
the test's: the valve's two ``number`` entities — their value follows what is written, and every
writing is recorded —, the room's and the outdoor sensors, and the manager that answers what the
test tells it. The room's demand is made by the room's temperature: the thermostat's coefficient is
1 per kelvin, so a room ``share`` hundredths of a kelvin under the target asks for ``share`` %.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

CELSIUS = {"unit_of_measurement": "°C", "device_class": "temperature"}
ROOM_SENSOR = "sensor.hook_room_temperature"
OUTDOOR_SENSOR = "sensor.hook_outdoor_temperature"
ROOM = "climate.hook_room"
HEAD = "climate.hook_trv"
SECOND_HEAD = "climate.hook_trv2"
OPENING = "number.hook_valve_opening"
CLOSING = "number.hook_valve_closing"
SECOND_OPENING = "number.hook_valve2_opening"
SECOND_CLOSING = "number.hook_valve2_closing"
BOILER_HELPER = "input_boolean.hook_boiler"
TARGET = 21.0
FACTORY_NAME = "zz_valve_hook_standin"  # named after the plugins': asked last
OPENING_THRESHOLD = 10  # VT's threshold: a share under it is a closed valve
OPEN_AT_50 = 44  # what VT writes to the opening entity at a share of 50 %, by that threshold


def vt_has_the_valve_hook() -> bool:
    """Whether the vendored VT asks a feature manager before it writes a valve."""
    try:
        from custom_components.versatile_thermostat.external_manager import ExternalManager
    except ImportError:
        return False
    return hasattr(ExternalManager, "async_before_valve_write")


def vt_asks_a_boiler_decider() -> bool:
    """Whether the vendored VT consults the decider ``vtherm_api`` lets a plugin register: its API
    then makes the runtime the decider's request goes to (``vtherm_api`` refuses one otherwise)."""
    try:
        from custom_components.versatile_thermostat.vtherm_central_api import (
            VersatileThermostatAPI,
        )
        from vtherm_api.vtherm_api import VThermAPI
    except ImportError:
        return False
    return (
        VersatileThermostatAPI._get_central_boiler_runtime
        is not VThermAPI._get_central_boiler_runtime
    )


def vt_counts_a_held_valve_by_its_share() -> bool:
    """Whether the vendored VT lets a valve call for the boiler only with a share above 0."""
    try:
        from custom_components.versatile_thermostat.thermostat_climate_valve import (
            ThermostatOverClimateValve,
        )
    except ImportError:
        return False
    return hasattr(ThermostatOverClimateValve, "devices_calling_for_boiler")


@dataclass
class Write:
    entity_id: str
    value: float


class Numbers:
    """``number`` entities made by the test: ``number.set_value`` sets the state, and every
    writing is recorded in order. Made after Home Assistant's own ``number`` component, whose
    service this one replaces: VT's own number entities are set by their methods."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.writes: list[Write] = []
        hass.services.async_register("number", "set_value", self._set_value)

    def add(self, entity_id: str, value: float | str = 0, **attributes: Any) -> None:
        self.hass.states.async_set(
            entity_id, str(value), {"min": 0, "max": 100, "step": 1} | attributes
        )

    async def _set_value(self, call: ServiceCall) -> None:
        entity_ids = call.data["entity_id"]
        for entity_id in [entity_ids] if isinstance(entity_ids, str) else entity_ids:
            self.writes.append(Write(entity_id, float(call.data["value"])))
            old = self.hass.states.get(entity_id)
            attributes = dict(old.attributes) if old else {"min": 0, "max": 100, "step": 1}
            self.hass.states.async_set(entity_id, str(call.data["value"]), attributes)

    def value(self, entity_id: str) -> float:
        state = self.hass.states.get(entity_id)
        assert state is not None, entity_id
        return float(state.state)

    def written_to(self, *entity_ids: str) -> list[tuple[str, float]]:
        return [(w.entity_id, w.value) for w in self.writes if w.entity_id in entity_ids]


Answer = Callable[[Any], Any]


class StandIn:
    """A plugin's feature manager for VT's valve hook: answers what ``answer`` says (nothing, until
    the test sets one) or raises ``fail``, and keeps every question and every report VT makes."""

    name = FACTORY_NAME
    is_configured = True
    is_detected = False

    def __init__(self, hass: HomeAssistant, thermostat: Any) -> None:
        self.hass = hass
        self.thermostat = thermostat
        self.requests: list[Any] = []
        self.commands: list[Any] = []
        self.refreshes = 0
        self.answer: Answer = lambda request: None
        self.fail: BaseException | None = None

    def post_init(self, entry_infos: Any) -> None:
        return None

    async def start_listening(self, force: bool = False) -> None:
        return None

    def stop_listening(self) -> bool | None:
        return None

    async def refresh_state(self) -> bool:
        self.refreshes += 1
        return False

    def restore_state(self, old_state: Any) -> None:
        return None

    def add_listener(self, func: Any) -> None:
        return None

    async def async_before_valve_write(self, request: Any) -> Any:
        self.requests.append(request)
        if self.fail is not None:
            raise self.fail
        return self.answer(request)

    async def async_after_valve_command(self, command: Any) -> None:
        self.commands.append(command)


class StandInFactory:
    name = FACTORY_NAME

    def __init__(self) -> None:
        self.managers: list[StandIn] = []

    def supports(self, thermostat: Any) -> bool:
        return True

    def create(self, thermostat: Any) -> StandIn:
        manager = StandIn(thermostat.hass, thermostat)
        self.managers.append(manager)
        return manager


@dataclass
class Bed:
    hass: HomeAssistant
    freezer: Any
    numbers: Numbers
    factory: StandInFactory
    thermostat_entry: MockConfigEntry

    @property
    def manager(self) -> StandIn:
        """The manager of the newest thermostat (VT makes a new one at each reload)."""
        return self.factory.managers[-1]

    def clear(self) -> None:
        """Forget the questions, the reports and the writings so far."""
        self.manager.requests.clear()
        self.manager.commands.clear()
        self.numbers.writes.clear()

    async def later(self, seconds: float) -> None:
        self.freezer.tick(timedelta(seconds=seconds))
        async_fire_time_changed(self.hass)
        await self.hass.async_block_till_done()

    async def room_is(self, temperature: float) -> None:
        self.hass.states.async_set(ROOM_SENSOR, str(temperature), CELSIUS)
        await self.hass.async_block_till_done()

    async def demand(self, share: float) -> None:
        """Make VT's raw demand ``share`` percent (the coefficient is 1 per kelvin)."""
        await self.room_is(round(TARGET - share / 100, 3))


def vt_room(**changes: Any) -> MockConfigEntry:
    """A VT over_climate thermostat whose valve VT regulates, over a climate of its own with an
    opening and a closing entity; a share under ``OPENING_THRESHOLD`` is a closed valve, and VT's
    safety waits for a reading far longer than a test ticks."""
    from custom_components.versatile_thermostat import const as vt

    return MockConfigEntry(
        version=vt.CONFIG_VERSION,
        minor_version=vt.CONFIG_MINOR_VERSION,
        domain=vt.DOMAIN,
        title="Hook room",
        unique_id="hook_room",
        data={
            vt.CONF_THERMOSTAT_TYPE: vt.CONF_THERMOSTAT_CLIMATE,
            vt.CONF_NAME: "Hook room",
            vt.CONF_TEMP_SENSOR: ROOM_SENSOR,
            vt.CONF_EXTERNAL_TEMP_SENSOR: OUTDOOR_SENSOR,
            vt.CONF_CYCLE_MIN: 5,
            vt.CONF_TEMP_MIN: 7.0,
            vt.CONF_TEMP_MAX: 30.0,
            vt.CONF_STEP_TEMPERATURE: 0.01,
            vt.CONF_UNDERLYING_LIST: [HEAD],
            vt.CONF_AC_MODE: False,
            vt.CONF_USED_BY_CENTRAL_BOILER: True,
            vt.CONF_AUTO_REGULATION_MODE: vt.CONF_AUTO_REGULATION_VALVE,
            vt.CONF_OPENING_DEGREE_LIST: [OPENING],
            vt.CONF_CLOSING_DEGREE_LIST: [CLOSING],
            vt.CONF_AUTO_REGULATION_DTEMP: 0,
            vt.CONF_AUTO_REGULATION_PERIOD_MIN: 0,
            vt.CONF_OPENING_THRESHOLD_DEGREE: OPENING_THRESHOLD,
            vt.CONF_PROP_FUNCTION: vt.PROPORTIONAL_FUNCTION_TPI,
            vt.CONF_TPI_COEF_INT: 1.0,
            vt.CONF_TPI_COEF_EXT: 0.0,
            vt.CONF_MINIMAL_ACTIVATION_DELAY: 0,
            vt.CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            vt.CONF_SAFETY_DELAY_MIN: 1000,
            vt.CONF_SAFETY_MIN_ON_PERCENT: 0.4,
            vt.CONF_SAFETY_DEFAULT_ON_PERCENT: 0.3,
        }
        | changes,
    )


async def set_up(
    hass: HomeAssistant,
    freezer: Any,
    *,
    opening: float | str = 0,
    room: float | None = None,
    central: MockConfigEntry | None = None,
    start: bool = True,
    second: bool = False,
    **changes: Any,
) -> Bed:
    """VT's entries set up through Home Assistant's start, the stand-in registered before the
    thermostat is made. The room is at the target by default (no demand), in heat mode, the valve
    (and a ``second`` one) standing at ``opening``; ``start=False`` leaves Home Assistant starting.
    ``changes`` replace keys of the thermostat's data."""
    from custom_components.versatile_thermostat import const as vt
    from custom_components.versatile_thermostat.vtherm_central_api import (
        VersatileThermostatAPI,
    )

    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "number", {})  # before the test's own service
    assert await async_setup_component(
        hass, "input_boolean", {"input_boolean": {"hook_heater": {}, "hook_boiler": {}}}
    )
    heads = [
        {
            "platform": "generic_thermostat",
            "name": name,
            "heater": "input_boolean.hook_heater",
            "target_sensor": ROOM_SENSOR,
        }
        for name in (["hook_trv", "hook_trv2"] if second else ["hook_trv"])
    ]
    assert await async_setup_component(hass, "climate", {"climate": heads})
    hass.states.async_set(ROOM_SENSOR, str(TARGET if room is None else room), CELSIUS)
    hass.states.async_set(OUTDOOR_SENSOR, "5.0", CELSIUS)
    numbers = Numbers(hass)
    closing = opening if isinstance(opening, str) else (100 - opening if opening else 0)
    for opening_id, closing_id in [(OPENING, CLOSING)] + (
        [(SECOND_OPENING, SECOND_CLOSING)] if second else []
    ):
        numbers.add(opening_id, opening)
        numbers.add(closing_id, closing)
    factory = StandInFactory()
    VersatileThermostatAPI.get_vtherm_api(hass).register_feature_manager(factory)
    if second:
        changes = {
            vt.CONF_UNDERLYING_LIST: [HEAD, SECOND_HEAD],
            vt.CONF_OPENING_DEGREE_LIST: [OPENING, SECOND_OPENING],
            vt.CONF_CLOSING_DEGREE_LIST: [CLOSING, SECOND_CLOSING],
        } | changes
    entry = vt_room(**changes)
    hass.set_state(CoreState.starting)
    if central is not None:
        central.add_to_hass(hass)
        assert await hass.config_entries.async_setup(central.entry_id)
        await hass.async_block_till_done()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    bed = Bed(hass, freezer, numbers, factory, entry)
    if start:
        await start_home_assistant(hass)
        await heat(hass, TARGET)
    return bed


async def start_home_assistant(hass: HomeAssistant) -> None:
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()


async def heat(hass: HomeAssistant, target: float, mode: str = "heat") -> None:
    for service, data in (
        ("set_hvac_mode", {"hvac_mode": mode}),
        ("set_temperature", {"temperature": target}),
    ):
        await hass.services.async_call(
            "climate", service, {"entity_id": ROOM, **data}, blocking=True
        )
    await hass.async_block_till_done()


async def set_central_device_threshold(hass: HomeAssistant, count: int) -> None:
    """VT's central boiler: how many active devices call for the boiler. Set through the number
    entity itself, as the test's own ``number.set_value`` stands in for the valves' entities."""
    entity = hass.data["number"].get_entity("number.central_number_activation_threshold")
    assert entity is not None
    await entity.async_set_native_value(count)
    await hass.async_block_till_done()
