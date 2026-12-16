"""Item 3 of 0.2.5 (the owner, 2026-12-15): "experimental" goes from the control entity.

Control works as before: off until switched on, "Monitoring only" stays. What changes is what the
user reads — the entity's name ("Control", Polish "Sterowanie"), and the attribute
``experimental`` (always ``true``) is gone. An existing installation keeps the entity's id, so
automations keep working; a new one gets an id from the new name. Nothing here reaches the boiler:
the outcome asserted is what the entity carries and where it lives, and that the change wrote
nothing."""

# The control tests' ``rig`` and ``relay`` fixtures are imported by name: each test's parameter
# of that name is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_control import (  # the fixtures come with them
    FakeRelay,
    Rig,
    add_entry,
    options,
    relay,  # noqa: F401
    rig,  # noqa: F401
    set_up,
    start,
    start_relay,
)
from .test_websocket import connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

OLD_ID = "binary_sensor.boiler_control_experimental"
NEW_ID = "binary_sensor.boiler_control"

# What the control entity carries on every path, before and after the change.
ALWAYS = {
    "blockers",
    "blockers_text",
    "blocked_by",
    "blocked_by_text",
    "hand_back_effect",
    "frost_protection_by",
    "off_by",
    "allowed_services",
}
# What it carries on one path only: the relay's confirmation, a stand-alone gateway's outage
# effect, and the wall thermostat's (an OpenTherm thermostat on the gateway).
OPTIONAL = {
    "confirmation",
    "outage_effect",
    "wall_thermostat_setpoint",
    "wall_thermostat_warning",
}
# Home Assistant's own, added to any state.
HOME_ASSISTANT = {"friendly_name", "icon", "device_class", "restored", "supported_features"}


def plugin_attributes(rig: Rig) -> set[str]:
    """The control entity's attributes the plugin writes."""
    return set(rig.state("binary_sensor", "control").attributes) - HOME_ASSISTANT


def only_the_attribute_went(rig: Rig, *, present: frozenset[str] | set[str] = frozenset()) -> None:
    """``experimental`` is not among the attributes; every other attribute is as before —
    all of those every path has, the path's own only where its path is, nothing new."""
    attributes = plugin_attributes(rig)
    assert "experimental" not in rig.state("binary_sensor", "control").attributes
    assert ALWAYS <= attributes, sorted(ALWAYS - attributes)
    assert present <= attributes, sorted(present - attributes)
    assert attributes <= ALWAYS | OPTIONAL, sorted(attributes - ALWAYS - OPTIONAL)


async def test_control_off_has_no_experimental_attribute_and_writes_nothing(rig: Rig) -> None:
    await start(rig)
    state = rig.state("binary_sensor", "control")
    assert state.state == "off"
    only_the_attribute_went(rig)
    assert state.attributes["blockers"] == []
    assert state.attributes["off_by"] in ("heating_switch", "low_setpoint")
    await rig.advance(60)
    assert rig.state("binary_sensor", "control").state == "off"
    assert rig.gateway.calls == []  # the change wrote nothing to the boiler
    only_the_attribute_went(rig)


async def test_control_on_has_no_experimental_attribute(rig: Rig) -> None:
    await start(rig)
    await rig.switch(True)
    await rig.advance(30)
    state = rig.state("binary_sensor", "control")
    assert state.state == "on"  # the state follows the wish, as before
    only_the_attribute_went(rig)
    assert state.attributes["blockers"] == []
    assert state.attributes["blocked_by"] == []
    assert "confirmation" not in state.attributes  # the relay path's only
    await rig.switch(False)
    assert rig.state("binary_sensor", "control").state == "off"
    only_the_attribute_went(rig)


async def test_a_stand_alone_gateway_has_its_outage_effect_and_no_experimental(rig: Rig) -> None:
    await set_up(rig, add_entry(rig, options(rig.zones, topology="gateway_standalone")))
    only_the_attribute_went(rig, present={"outage_effect"})
    state = rig.state("binary_sensor", "control")
    assert state.attributes["outage_effect"] == "heating_stops"
    assert "confirmation" not in state.attributes


async def test_blocked_control_has_no_experimental_attribute(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Control on and then blocked (an internal error, which hands back and blocks): the
    blockers and their text are as before, the attribute gone."""
    await start(rig)
    await rig.switch(True)

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(control_module, "loop_step", broken)
    await rig.advance(10)
    state = rig.state("binary_sensor", "control")
    assert "control_error" in state.attributes["blockers"]
    assert state.attributes["blockers_text"]  # its text is still given
    only_the_attribute_went(rig)


async def test_control_on_the_relay_path_has_its_confirmation_and_no_experimental(
    rig: Rig, relay: FakeRelay
) -> None:
    await start_relay(rig)
    only_the_attribute_went(rig, present={"confirmation"})
    assert rig.state("binary_sensor", "control").attributes["off_by"] == "relay"
    assert "outage_effect" not in rig.state("binary_sensor", "control").attributes
    assert relay.calls == []  # control off: the relay is not touched
    await rig.switch(True)
    await rig.advance(30)
    assert rig.state("binary_sensor", "control").state == "on"
    only_the_attribute_went(rig, present={"confirmation"})


def entries_of_control(rig: Rig) -> list[er.RegistryEntry]:
    """Every registry entry of the plugin with the control's unique id, in any domain."""
    assert rig.entry is not None
    unique_id = f"{rig.entry.entry_id}_control"
    return [
        entry
        for entry in er.async_get(rig.hass).entities.values()
        if entry.platform == DOMAIN and entry.unique_id == unique_id
    ]


def registry_entry_before_setup(
    rig: Rig, entry: MockConfigEntry, *, name: str | None = None
) -> er.RegistryEntry:
    """What an installation made before the change has: the control entity's entry, id from the
    old name, its original name the old one."""
    registry = er.async_get(rig.hass)
    old = registry.async_get_or_create(
        "binary_sensor",
        DOMAIN,
        f"{entry.entry_id}_control",
        config_entry=entry,
        suggested_object_id="boiler_control_experimental",
        original_name="Control (experimental)",
        translation_key="control",
    )
    if name is not None:
        old = registry.async_update_entity(old.entity_id, name=name)
    assert old.entity_id == OLD_ID
    return old


async def test_an_existing_entity_keeps_its_id_and_shows_the_new_name(
    rig: Rig, hass_ws_client: Any
) -> None:
    entry = add_entry(rig, options(rig.zones))
    registry_entry_before_setup(rig, entry)
    await set_up(rig, entry)
    registry = er.async_get(rig.hass)
    kept = registry.async_get_entity_id("binary_sensor", DOMAIN, f"{entry.entry_id}_control")
    assert kept == OLD_ID  # automations that name it keep working
    state = rig.hass.states.get(OLD_ID)
    assert state is not None  # the state is written there
    assert state.state == "off"
    assert state.name == "Boiler Control"  # the device's name, then the new one
    only_the_attribute_went(rig)
    registered = registry.async_get(OLD_ID)
    assert registered is not None
    assert registered.original_name == "Control"
    assert registered.name is None  # no name of the user's: the plugin's own is shown
    client = await connect(rig.hass, hass_ws_client)
    view = (await client.ask("installation"))["result"]
    assert view["entities"]["control"] == OLD_ID  # the page and the dashboard find it there


async def test_no_second_control_entity_is_made_for_an_existing_one(rig: Rig) -> None:
    """Negative: exactly one registry entry with the unique id, in any domain, and nothing at
    the new id."""
    entry = add_entry(rig, options(rig.zones))
    registry_entry_before_setup(rig, entry)
    await set_up(rig, entry)
    found = entries_of_control(rig)
    assert [(e.domain, e.entity_id) for e in found] == [("binary_sensor", OLD_ID)]
    assert er.async_get(rig.hass).async_get(NEW_ID) is None
    assert rig.hass.states.get(NEW_ID) is None
    # Reloaded: still the one.
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert [e.entity_id for e in entries_of_control(rig)] == [OLD_ID]
    assert rig.hass.states.get(OLD_ID) is not None
    assert rig.hass.states.get(NEW_ID) is None


async def test_a_name_the_user_gave_is_kept(rig: Rig) -> None:
    """The user renamed the entity: the plugin's new name does not take it back."""
    entry = add_entry(rig, options(rig.zones))
    registry_entry_before_setup(rig, entry, name="Heating switch of the house")
    await set_up(rig, entry)
    registered = er.async_get(rig.hass).async_get(OLD_ID)
    assert registered is not None
    assert registered.name == "Heating switch of the house"
    assert registered.original_name == "Control"
    state = rig.hass.states.get(OLD_ID)
    assert state is not None
    # The entity has a name part (has_entity_name): Home Assistant's friendly name is the
    # device's name followed by the entity's, and the user's name is the entity's.
    assert state.name == "Boiler Heating switch of the house"
    assert "experimental" not in state.name.lower()
    assert [e.entity_id for e in entries_of_control(rig)] == [OLD_ID]


async def test_an_entity_the_user_gave_an_id_of_their_own_keeps_it(rig: Rig) -> None:
    """Mixed up: the entity's id changed by hand to one with neither word — kept, not moved to
    the plugin's idea of it."""
    entry = add_entry(rig, options(rig.zones))
    registry_entry_before_setup(rig, entry)
    er.async_get(rig.hass).async_update_entity(OLD_ID, new_entity_id="binary_sensor.my_control")
    await set_up(rig, entry)
    assert [e.entity_id for e in entries_of_control(rig)] == ["binary_sensor.my_control"]
    assert rig.hass.states.get("binary_sensor.my_control") is not None
    assert rig.hass.states.get(OLD_ID) is None
    assert rig.hass.states.get(NEW_ID) is None


async def test_a_new_installation_gets_an_id_from_the_new_name(rig: Rig) -> None:
    """No registry entry before: the id is made from the device's name ("Boiler") and the
    entity's ("Control"), with no word more; the one entity, the old id nowhere."""
    await start(rig)
    assert [e.entity_id for e in entries_of_control(rig)] == [NEW_ID]
    state = rig.hass.states.get(NEW_ID)
    assert state is not None
    assert state.state == "off"
    assert state.name == "Boiler Control"
    assert rig.hass.states.get(OLD_ID) is None
    assert "experimental" not in NEW_ID
    only_the_attribute_went(rig)
