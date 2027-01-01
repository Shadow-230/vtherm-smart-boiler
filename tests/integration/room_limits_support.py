"""W67 (``docs/en/development/plans/plan-w67-limits-near-freezing.md``): what the tests of the tab
"Rooms and limits" share, in Home Assistant — the tab's step and the two fields' names, the stored
key, and the tab opened, answered and saved the way a user does it.

Written from the plan's "Interfaces" and "The form", not from the code. The names are the plan's:
the step ``room_limits``; the fields ``valve_guard_small_rooms`` (W66's list, moved) and
``valve_guard_frost_rooms`` (a tick for each room: ticked means the limits are ignored near
freezing); the stored option ``valve_guard_frost_kept``, the rooms that **keep** the limits (the
opposite of the tick), none stored meaning every room lifts them.
"""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import selector

from custom_components.vtherm_smart_boiler.const import DOMAIN

from . import control_chain
from .guard_support import Tried, abort_open, asks_decider, fields_of
from .test_control import Rig

STEP = "room_limits"
SMALL_ROOMS = "valve_guard_small_rooms"
FROST_ROOMS = "valve_guard_frost_rooms"
FROST_KEPT = "valve_guard_frost_kept"
STORED = (SMALL_ROOMS, FROST_KEPT)
# The form's refusal of a list that leaves no room to wait for: W66's code, moved with its field.
NEVER = "valve_guard_small_rooms_never"
# The two temperatures of the tab's words, and the control mode's unchanged menu item.
FROST, RELEASE = 7.0, 9.0


def limits_stored(rig: Rig) -> dict[str, Any]:
    """The tab's two stored lists as the options hold them (one never written is absent)."""
    assert rig.entry is not None
    control = rig.entry.options["control"]
    return {key: control[key] for key in STORED if key in control}


async def menu_of(rig: Rig) -> list[str]:
    """The options flow's menu as it stands now; the flow is left open for ``abort_open``."""
    assert rig.entry is not None
    menu = await rig.hass.config_entries.options.async_init(rig.entry.entry_id)
    assert menu["type"] is FlowResultType.MENU
    found = [str(option) for option in menu["menu_options"]]
    abort_open(rig)
    return found


async def open_limits(rig: Rig) -> dict[str, Any]:
    """The tab "Rooms and limits" opened from the menu."""
    assert rig.entry is not None
    manager = rig.hass.config_entries.options
    menu = await manager.async_init(rig.entry.entry_id)
    result = await manager.async_configure(menu["flow_id"], {"next_step_id": STEP})
    assert result["type"] is FlowResultType.FORM, result
    assert result["step_id"] == STEP
    return result


def box(form: dict[str, Any], name: str) -> selector.SelectSelector:
    """A field's own box on the form: a list of ticks (``multiple``), by the room's name."""
    found = [v for marker, v in form["data_schema"].schema.items() if str(marker) == name]
    assert len(found) == 1, name
    assert isinstance(found[0], selector.SelectSelector), name
    return found[0]


def offered_of(form: dict[str, Any], name: str) -> dict[str, str]:
    """What a field offers: the room's entity ID and the label it is shown under."""
    config = box(form, name).config
    assert config["multiple"] is True
    assert config["mode"] == selector.SelectSelectorMode.LIST
    return {
        str(option["value"] if isinstance(option, dict) else option): str(
            option["label"] if isinstance(option, dict) else option
        )
        for option in config["options"]
    }


def ticked_of(form: dict[str, Any], name: str) -> list[str]:
    """The rooms ticked as the form is shown."""
    return list(control_chain.form_values(form).get(name) or [])


async def limits_shown(rig: Rig) -> dict[str, Any]:
    """Each field as the tab shows it: ``{"offered": {entity: label}, "ticked": [entity, …]}``
    by field; a field not shown is absent."""
    form = await open_limits(rig)
    found = {
        name: {"offered": offered_of(form, name), "ticked": ticked_of(form, name)}
        for name in (SMALL_ROOMS, FROST_ROOMS)
        if name in fields_of(form)
    }
    abort_open(rig)
    return found


async def try_limits(rig: Rig, *, save: bool = True, **answered: Any) -> Tried:
    """The tab answered with what it shows beside ``answered`` and, where it is taken, "Save and
    finish". A refusal leaves nothing open; Home Assistant's own check of a box counts as one."""
    manager = rig.hass.config_entries.options
    result = await open_limits(rig)
    try:
        sent = control_chain.form_values(result) | {
            key: value for key, value in answered.items() if key in fields_of(result)
        }
        result = await manager.async_configure(result["flow_id"], sent)
    except InvalidData as err:
        abort_open(rig)
        fields = set(err.schema_errors) | {str(part) for part in (err.path or [])}
        return Tried(False, {}, fields)
    if result["type"] is not FlowResultType.MENU:
        abort_open(rig)
        return Tried(False, result)
    if not save:
        abort_open(rig)
        return Tried(True, result)
    done = await manager.async_configure(result["flow_id"], {"next_step_id": "save"})
    if done["type"] is FlowResultType.FORM:  # "Monitoring only" beside a control section
        done = await manager.async_configure(done["flow_id"], {"save_anyway": True})
    assert done["type"] is FlowResultType.CREATE_ENTRY, done
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    return Tried(True, done)


# --- a made-up house ------------------------------------------------------------------------------


def relay_room(rig: Rig, room: str = "bath") -> str:
    """A room VT switches by one relay, as the one radiator of a small bathroom."""
    entity = rig.zones.add(room, hvac_action="idle")
    rig.zones.give_relays(room, ["off"])
    return entity


def house(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> tuple[str, str]:
    """VT asks a decider; the living room has a valve in percent, the bathroom a relay: two rooms
    that tell their opening. Returns their thermostats."""
    asks_decider(monkeypatch, True)
    rig.zones.give_valves("living", [40], kind="over_valve")
    return rig.zones.entities["living"], relay_room(rig)


def names_of(rig: Rig, *rooms: str) -> list[str]:
    """The names VT's thermostats of these rooms carry: what the tab labels a room by."""
    return [rig.zones.thermostats[room].name for room in rooms]


async def rename_room(rig: Rig, room: str, new: str) -> None:
    """The user gives the room's thermostat another entity ID: its state moves, and VT hands it
    over under the new one."""
    old = rig.zones.entities[room]
    state = rig.hass.states.get(old)
    assert state is not None
    rig.zones.stop(room)
    rig.hass.states.async_remove(old)
    er.async_get(rig.hass).async_update_entity(old, new_entity_id=new)
    rig.hass.states.async_set(new, state.state, state.attributes)
    rig.zones.entities[room] = new
    rig.zones.thermostats[room].entity_id = new
    rig.zones.hand(room)
    await rig.hass.async_block_till_done(wait_background_tasks=True)


async def remove_room(rig: Rig, room: str) -> str:
    """The user deletes the room's thermostat in VT. Returns the entity ID it had."""
    entity = rig.zones.entities.pop(room)
    rig.zones.stop(room)
    rig.zones.thermostats.pop(room)
    rig.zones.last.pop(room, None)
    er.async_get(rig.hass).async_remove(entity)
    rig.hass.states.async_remove(entity)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    return entity


def repairs(rig: Rig) -> list[str]:
    """The ids of every repair the plugin has open."""
    return sorted(
        issue_id
        for (domain, issue_id), _ in ir.async_get(rig.hass).issues.items()
        if domain == DOMAIN
    )
