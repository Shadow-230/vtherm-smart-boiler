"""The hot-water setpoint on the Home Assistant side (I14.18, the owner's decision 7 of 2026-11-29).

The owner's one exception to "nothing written to the boiler's persistent memory": the plugin
writes the boiler's hot-water setpoint (OpenTherm ID 56), off by default, only where the user
switched it on in the options ("Hot water", at the advanced level) and only when a person or an
automation changes its number entity — never from a loop, never again on its own, never at a
start or a reload, and at most ``core.hot_water.WRITES_PER_DAY`` times in 24 hours.

It goes through the connection's own path: Home Assistant's OpenTherm Gateway
(``set_hot_water_setpoint``, the gateway's ``SW=``), the OTGW firmware over MQTT
(``<top>/set/<node>/maxdhwsetpt``, which the firmware sends as ``SW=``), or a number entity the
user picks (EMS-ESP's ``dhw/seltemp``, ESPHome's hot-water setpoint). Never through a relay. The
hot-water enable (``HW=``) is never sent; there is no schedule and no charging. Nothing is handed
back: the value is the user's own, kept by the boiler as a setting made on its panel would be.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.core import Context

from .control_config import CONNECTION_PATH, WritePath
from .core.installation import DhwType
from .transport.entities import read_bounds, temperature_from_state, unitless
from .transport.writers import WRITE_TIMEOUT_S, WriteError
from .units import celsius_to, parse_number

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .config import EntryConfig

# The options' section and its keys.
HOT_WATER = "hot_water"
SETPOINT = "hot_water_setpoint"  # the switch: the plugin may write the hot-water setpoint
GATEWAY_ID = "hot_water_gateway"  # the gateway, where control names none
SETPOINT_ENTITY = "hot_water_entity"  # on a writable entity's path: the number it writes
READ_BACK = "hot_water_read_back"  # the boiler's own hot-water setpoint (ID 56), optional
BOUND_LOW = "hot_water_bound_low"  # the boiler's hot-water setpoint bounds (ID 48), optional
BOUND_HIGH = "hot_water_bound_high"
# The paths that can write it: the gateway through either integration, or a number entity.
HOT_WATER_PATHS = (WritePath.OPENTHERM_GW, WritePath.OTGW_MQTT, WritePath.ENTITY)
# The OTGW firmware's command for ``SW=`` (named "max", but the hot-water setpoint itself).
MQTT_COMMAND = "maxdhwsetpt"


@dataclass(frozen=True, slots=True)
class HotWaterTarget:
    """Where the hot-water setpoint goes, and what reads it back. ``gateway_id`` on the OpenTherm
    Gateway's path, ``topic`` on the firmware's, ``entity`` on a writable entity's;
    ``read_back``, ``bound_low`` and ``bound_high`` the user's sensors, where picked."""

    path: WritePath
    gateway_id: str | None = None
    topic: str | None = None
    entity: str | None = None
    read_back: str | None = None
    bound_low: str | None = None
    bound_high: str | None = None

    @property
    def watched(self) -> tuple[str, ...]:
        """The entities whose changes the setpoint's entity shows."""
        found = (self.entity, self.read_back, self.bound_low, self.bound_high)
        return tuple(dict.fromkeys(e for e in found if e))


def hot_water_path(config: EntryConfig) -> WritePath | None:
    """The path the boiler's connection writes through; for an entry made before the
    connection question, control's."""
    connection = config.panel.connection
    if connection is not None:
        return CONNECTION_PATH.get(connection)
    return config.control.write_path


def _text(section: Mapping[str, Any], key: str) -> str | None:
    value = section.get(key)
    return str(value) if isinstance(value, str) and value else None


def hot_water_target(config: EntryConfig, options: Mapping[str, Any]) -> HotWaterTarget | None:
    """The target, where the user switched the setpoint on, the boiler heats hot water, and the
    path can write it with what it needs; ``None`` otherwise — no entity then."""
    section = options.get(HOT_WATER)
    if not isinstance(section, Mapping) or section.get(SETPOINT) is not True:
        return None
    if config.installation.boiler.dhw is DhwType.NONE:
        return None
    path = hot_water_path(config)
    read_back = _text(section, READ_BACK)
    bounds = {"bound_low": _text(section, BOUND_LOW), "bound_high": _text(section, BOUND_HIGH)}
    if path is WritePath.OPENTHERM_GW:
        gateway = _text(section, GATEWAY_ID) or config.control.gateway_id
        if gateway is None:
            return None
        return HotWaterTarget(path, gateway_id=gateway, read_back=read_back, **bounds)
    if path is WritePath.OTGW_MQTT:
        top = config.panel.mqtt_top or config.control.mqtt_top
        node = config.panel.mqtt_node or config.control.mqtt_node
        if not top or not node:
            return None
        topic = f"{top.strip('/')}/set/{node.strip('/')}/{MQTT_COMMAND}"
        return HotWaterTarget(path, topic=topic, read_back=read_back, **bounds)
    entity = _text(section, SETPOINT_ENTITY)
    if path is not WritePath.ENTITY or entity is None:
        return None
    return HotWaterTarget(path, entity=entity, read_back=read_back)


def read_celsius(hass: HomeAssistant, entity_id: str | None) -> float | None:
    """A temperature entity's value in °C — its own unit converted (I14.2) — or ``None``."""
    if entity_id is None:
        return None
    return temperature_from_state(hass.states.get(entity_id), unitless(hass)).value


def boiler_bounds(hass: HomeAssistant, target: HotWaterTarget) -> tuple[float | None, float | None]:
    """The boiler's own bounds (ID 48), where the user picked their sensors."""
    return read_celsius(hass, target.bound_low), read_celsius(hass, target.bound_high)


def device_bounds(hass: HomeAssistant, target: HotWaterTarget) -> tuple[float | None, float | None]:
    """A writable entity's own minimum and maximum, in °C; none on a gateway's path."""
    if target.entity is None:
        return None, None
    return read_bounds(hass, target.entity)


def shown_setpoint(hass: HomeAssistant, target: HotWaterTarget) -> float | None:
    """What the boiler's side shows: the read-back where picked, else the writable entity's
    own value; ``None`` on a gateway's path without a read-back."""
    return read_celsius(hass, target.read_back or target.entity)


async def async_write(hass: HomeAssistant, target: HotWaterTarget, celsius: float) -> None:
    """One write of the hot-water setpoint, ``celsius`` in °C, through the target's path;
    raises ``WriteError`` for any failure."""
    value = round(float(celsius), 1)
    if target.path is WritePath.OPENTHERM_GW:
        data: dict[str, object] = {"gateway_id": target.gateway_id, "temperature": value}
        await _call(hass, "opentherm_gw", "set_hot_water_setpoint", data)
    elif target.path is WritePath.OTGW_MQTT:
        await _call(hass, "mqtt", "publish", {"topic": target.topic, "payload": f"{value:g}"})
    else:
        entity = target.entity or ""
        state = hass.states.get(entity)
        if state is None or state.state in ("unavailable", "unknown"):
            raise WriteError(f"{entity} is unavailable")
        unit = state.attributes.get("unit_of_measurement")
        converted = celsius_to(value, unit if isinstance(unit, str) else None, unitless(hass))
        if converted is None:
            raise WriteError(f"{entity}: unit {unit!r} is not a temperature unit")
        low = parse_number(state.attributes.get("min"))
        high = parse_number(state.attributes.get("max"))
        if (low is not None and converted < low) or (high is not None and converted > high):
            raise WriteError(f"{entity}: {converted:g} outside its range")
        await _call(
            hass, entity.split(".", 1)[0], "set_value", {"entity_id": entity, "value": converted}
        )


async def _call(hass: HomeAssistant, domain: str, service: str, data: dict[str, object]) -> None:
    try:
        async with asyncio.timeout(WRITE_TIMEOUT_S):
            await hass.services.async_call(domain, service, data, blocking=True, context=Context())
    except Exception as err:  # every failure is a failed write, said to the user
        raise WriteError(f"{domain}.{service}: {err!r}") from err
