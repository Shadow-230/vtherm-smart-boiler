"""Shared helpers of the I23.5 tests that save settings while control holds the boiler: the routes
that lapse by itself brought up under control, the save as a program writes it
(``async_update_entry`` — the options listener's reload), and what to read afterwards: the
device's writes, the journal and the repair issues.

The plan's source: ``docs/en/development/plans/plan-i23-5-settings-save.md``, "Tests". Nothing here reads
the new code's details: a route is brought up as the other control tests bring it up.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import async_capture_events

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.curve import curve_of
from custom_components.vtherm_smart_boiler.core.journal import Kind

from .test_control import (
    GATEWAY_PATHS,
    LOWEST,
    OUTDOOR,
    FakeNumber,
    Rig,
    add_entry,
    mqtt_gateway,
    options,
    set_up,
)

# The slope a save changes: the one change that leaves every route as it was.
NEW_SLOPE = 1.1
OLD_WATER = round(curve_of(1.0, 0.0).flow(OUTDOOR), 1)
NEW_WATER = round(curve_of(NEW_SLOPE, 0.0).flow(OUTDOOR), 1)

# The routes whose setpoint lapses by itself, brought up by ``bring_up``.
GATEWAY_ROUTES = ("gateway_thermostat", "gateway_standalone", "gateway_connection", "mqtt_firmware")
ENTITY_ROUTES = ("ems_esp_one_minute", "ems_esp_file_timeout", "picked_entity")
LAPSING_ROUTES = GATEWAY_ROUTES + ENTITY_ROUTES

TIMEOUT_ENTITY = {
    "write_path": "entity",
    "write_type": "expiring",
    "hand_back": "timeout",
    "topology": "virtual",
}


@dataclass
class Up:
    """A route under control and heating, with what it writes to."""

    rig: Rig
    route: str
    number: FakeNumber | None = None
    issues: list[Any] = field(default_factory=list)

    def calls(self) -> list[tuple[str, Any]]:
        """Every write the boiler's device got, in order, as ``("setpoint", °C)`` and
        ``("ch", on)`` — on an entity route the setpoint only."""
        if self.number is not None:
            return [("setpoint", value) for value in self.number.writes]
        return [(kind, value) for kind, value in self.rig.gateway.calls]

    @property
    def gateway(self) -> bool:
        return self.number is None

    @property
    def unit(self) -> Any:
        assert self.rig.entry is not None
        return self.rig.entry.runtime_data.control

    @property
    def entry(self) -> Any:
        assert self.rig.entry is not None
        return self.rig.entry

    def journal_kinds(self) -> list[Kind]:
        return [e.kind for e in self.entry.runtime_data.journal.entries]


def lowered(calls: list[tuple[str, Any]]) -> list[tuple[str, Any]]:
    """The writes of a hand-back among ``calls``: a setpoint at the lowest water temperature or
    below it (``CS=0`` too)."""
    return [c for c in calls if c[0] == "setpoint" and float(c[1]) <= LOWEST]


def route_options(rig: Rig, route: str, number: FakeNumber | None) -> dict[str, Any]:
    """The entry's options for ``route``."""
    if route == "gateway_thermostat":
        return options(rig.zones)
    if route == "gateway_standalone":
        return options(rig.zones, topology="gateway_standalone")
    if route == "gateway_connection":
        found = options(rig.zones)
        found["boiler"] |= {"connection": "opentherm_gw", "control_mode": "full"}
        return found
    if route == "mqtt_firmware":
        return options(
            rig.zones,
            **GATEWAY_PATHS["otgw_mqtt"],
            gateway_id=None,
        )
    assert number is not None
    entity = TIMEOUT_ENTITY | {
        "setpoint_entity": number.entity_id,
        "confirmed_entity": number.entity_id,
    }
    if route == "ems_esp_one_minute":
        found = options(rig.zones, **entity, hand_back_timeout_min=1)
        found["boiler"] |= {"connection": "ems_esp", "control_mode": "full"}
        return found
    if route == "ems_esp_file_timeout":  # nothing stored: the device file's 60 s
        found = options(rig.zones, **entity)
        found["boiler"] |= {"connection": "ems_esp", "control_mode": "full"}
        return found
    assert route == "picked_entity"
    return options(rig.zones, **entity, hand_back_timeout_min=1)


async def bring_up(
    rig: Rig,
    route: str,
    edit: Callable[[dict[str, Any]], None] | None = None,
    **control: Any,
) -> Up:
    """``route`` set up, control switched on, the boiler heating for a minute and a half.
    ``control`` adds to the entry's control section, ``edit`` changes the options as built."""
    number: FakeNumber | None = None
    if route in ENTITY_ROUTES:
        number = FakeNumber(rig.hass, value=45.0)
        number.register()
    if route == "mqtt_firmware":
        mqtt_gateway(rig)
    # A copy: the harness shares its circuit and section dicts between tests.
    entry_options = copy.deepcopy(route_options(rig, route, number))
    entry_options["control"] |= control
    if edit is not None:
        edit(entry_options)
    await set_up(rig, add_entry(rig, entry_options))
    await rig.switch(True)
    await rig.advance(90)
    return Up(rig, route, number)


def changed(entry: Any, change: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    """A deep copy of the entry's options with ``change`` applied to it."""
    saved = copy.deepcopy(dict(entry.options))
    change(saved)
    return saved


def slope(value: float = NEW_SLOPE) -> Callable[[dict[str, Any]], None]:
    """A save that changes the curve's slope only."""

    def change(saved: dict[str, Any]) -> None:
        saved["control"]["curve"] = {**saved["control"].get("curve", {}), "slope": value}

    return change


def collect_issues(rig: Rig) -> list[Any]:
    """Every change of a repair issue from now on."""
    return async_capture_events(rig.hass, ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED)


def owed_issue_events(events: list[Any], entry_id: str) -> list[tuple[str, str]]:
    """The creations and updates of the entry's "hand-back owed" issue among ``events``."""
    wanted = f"hand_back_owed_{entry_id}"
    return [
        (e.data["action"], e.data["issue_id"])
        for e in events
        if e.data["issue_id"] == wanted and e.data["action"] != "remove"
    ]


def owed_issue(rig: Rig) -> ir.IssueEntry | None:
    assert rig.entry is not None
    return ir.async_get(rig.hass).async_get_issue(DOMAIN, f"hand_back_owed_{rig.entry.entry_id}")


async def save(up_or_rig: Up | Rig, change: Callable[[dict[str, Any]], None]) -> None:
    """The settings saved as the window, the page or a repair save them: the entry's options
    updated, the options listener's reload run to its end."""
    rig = up_or_rig.rig if isinstance(up_or_rig, Up) else up_or_rig
    assert rig.entry is not None
    rig.hass.config_entries.async_update_entry(rig.entry, options=changed(rig.entry, change))
    await settle_reload(rig)


async def settle_reload(rig: Rig) -> None:
    """The reload the save started, run to its end: a hand-back that waits for its read-back
    waits on the clock, which the frozen test clock moves only a step at a time."""
    assert rig.entry is not None
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    for _ in range(30):
        if rig.entry.state is ConfigEntryState.LOADED:
            return
        await rig.advance(10)
