"""Zone Boiler Demand's heat call shown beside the plugin's own data — display only.

The plugin finds that other plugin's ``binary_sensor`` by its config entry and its unique id in the
entity registry (never by name), reads its state and attributes through the pure parser
``core.zone_boiler_demand.demand_now``, and shows the result: the page's installation, the AI
assistants' status tool and the diagnostics. Nothing of it reaches control, the boiler or VT: with
its entity wrong, missing or contradictory, what is written to the boiler, the heat call and its
reason are those of no such entity."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
from typing import Any

import pytest
from homeassistant.config_entries import SOURCE_IGNORE, ConfigEntryDisabler
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.core.zone_boiler_demand import DemandNow
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.panel import page_texts
from custom_components.vtherm_smart_boiler.vtherm_link import (
    read_zone_boiler_demand,
    zone_boiler_demand_heat_call,
)

from .test_control import Rig, rig  # noqa: F401  (the rig fixture comes with them)
from .test_llm import answer, exposed_rig
from .test_websocket import connect, monitoring

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DOMAINS = ["vtherm_zone_boiler_demand", "vtherm_fine_grained_demand"]
FIRST = DOMAINS[0]
SECRET = "Zone Secret"  # a room's name as Zone Boiler Demand tells it: never shown
NAN = float("nan")


def attributes(**changes: Any) -> dict[str, Any]:
    """The heat call's attributes while Zone Boiler Demand decides: 900 W asked of 800 W."""
    found: dict[str, Any] = {
        "control": "active",
        "answer": "heat",
        "reason": "together",
        "asked_w": 900,
        "vt_power_threshold": 800,
        "end_w": 750,
        "temperature_unit": "°C",
        "zones_calling": [
            {"zone": SECRET, "way": "percent", "asked_w": 500},
            {"zone": "Zone B", "way": "temperature", "shortfall": 1.5},
        ],
    }
    found.update(changes)
    return found


def add_zbd(
    hass: HomeAssistant,
    domain: str = FIRST,
    *,
    state: str | None = "on",
    attrs: Any = None,
    registered: bool = True,
    unique_id: str | None = None,
    platform: str | None = None,
    entity_domain: str = "binary_sensor",
    disabled: bool = False,
    **entry: Any,
) -> tuple[MockConfigEntry, str | None]:
    """Zone Boiler Demand's config entry and, where asked, a stand-in of its heat call: a registry
    entry with its platform and unique id, and a state (``None``: none yet)."""
    config = MockConfigEntry(domain=domain, title="Zone Boiler Demand", **entry)
    config.add_to_hass(hass)
    if not registered:
        return config, None
    found = er.async_get(hass).async_get_or_create(
        entity_domain,
        platform or domain,
        f"{config.entry_id}_heat_call" if unique_id is None else unique_id,
        config_entry=config,
        suggested_object_id="stand_in_heat_call",
        disabled_by=er.RegistryEntryDisabler.USER if disabled else None,
    )
    if state is not None:
        hass.states.async_set(found.entity_id, state, attributes() if attrs is None else attrs)
    return config, found.entity_id


# --- Finding its entity ----------------------------------------------------------------------


async def test_nothing_is_found_where_it_is_not_set_up(hass: HomeAssistant) -> None:
    assert zone_boiler_demand_heat_call(hass) is None
    assert read_zone_boiler_demand(hass) is None
    # Another integration's entry, its name only like it.
    MockConfigEntry(domain="vtherm_zone_boiler_demand_other").add_to_hass(hass)
    MockConfigEntry(domain="versatile_thermostat").add_to_hass(hass)
    assert zone_boiler_demand_heat_call(hass) is None
    assert read_zone_boiler_demand(hass) is None


@pytest.mark.parametrize("domain", DOMAINS)
async def test_each_of_its_two_domains_is_found_by_its_unique_id(
    hass: HomeAssistant, domain: str
) -> None:
    _entry, entity = add_zbd(hass, domain)
    assert zone_boiler_demand_heat_call(hass) == (domain, entity)
    found = read_zone_boiler_demand(hass)
    assert isinstance(found, DemandNow)
    assert (found.decides, found.heat, found.control) == (True, True, "active")
    assert (found.asked_w, found.start_w, found.end_w, found.zones) == (900.0, 800.0, 750.0, 2)


@pytest.mark.parametrize("domain", DOMAINS)
async def test_set_up_without_its_entity_it_is_unseen(hass: HomeAssistant, domain: str) -> None:
    add_zbd(hass, domain, registered=False)
    assert zone_boiler_demand_heat_call(hass) == (domain, None)
    found = read_zone_boiler_demand(hass)
    assert found is not None
    assert found.decides is None


async def test_an_entity_without_a_state_yet_is_unseen(hass: HomeAssistant) -> None:
    _entry, entity = add_zbd(hass, state=None)
    assert zone_boiler_demand_heat_call(hass) == (FIRST, entity)
    found = read_zone_boiler_demand(hass)
    assert found is not None
    assert (found.decides, found.heat) == (None, None)


@pytest.mark.parametrize(
    "changes", [{"source": SOURCE_IGNORE}, {"disabled_by": ConfigEntryDisabler.USER}]
)
@pytest.mark.parametrize("domain", DOMAINS)
async def test_an_ignored_or_disabled_entry_is_not_set_up(
    hass: HomeAssistant, domain: str, changes: dict[str, Any]
) -> None:
    """Its entity may stay in the registry and even hold a state: nothing is told."""
    add_zbd(hass, domain, **changes)
    assert zone_boiler_demand_heat_call(hass) is None
    assert read_zone_boiler_demand(hass) is None


async def test_an_entry_switched_off_after_it_was_read_is_no_longer_read(
    hass: HomeAssistant,
) -> None:
    entry, _entity = add_zbd(hass)
    assert read_zone_boiler_demand(hass) is not None
    await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
    assert zone_boiler_demand_heat_call(hass) is None
    assert read_zone_boiler_demand(hass) is None


async def test_an_entity_the_user_disabled_is_not_its_heat_call(hass: HomeAssistant) -> None:
    add_zbd(hass, disabled=True)
    assert zone_boiler_demand_heat_call(hass) == (FIRST, None)
    found = read_zone_boiler_demand(hass)
    assert found is not None
    assert found.decides is None


@pytest.mark.parametrize(
    "stand_in",
    [
        {"platform": "another_integration"},  # the same unique id, another platform
        {"unique_id": "some_entry_id_heat_call"},  # another entry's heat call
        {"unique_id": "stand_in_id"},  # another kind of entity of its own
        {"unique_id": ""},
        {"entity_domain": "sensor"},  # the unique id right, the domain not a binary sensor
        {"entity_domain": "switch"},
    ],
    ids=["platform", "entry", "other_unique_id", "empty_unique_id", "sensor", "switch"],
)
async def test_an_entity_of_another_platform_unique_id_or_domain_is_not_its_heat_call(
    hass: HomeAssistant, stand_in: dict[str, Any]
) -> None:
    """Found by the unique id, platform and domain of the contract, never by what it looks like:
    the decoy holds a state that says "heat"."""
    _entry, decoy = add_zbd(hass, **stand_in)
    assert decoy is not None
    assert hass.states.get(decoy) is not None
    assert zone_boiler_demand_heat_call(hass) == (FIRST, None)
    found = read_zone_boiler_demand(hass)
    assert found is not None
    assert found.decides is None


async def test_the_unique_id_of_its_own_entry_is_what_counts(hass: HomeAssistant) -> None:
    """Two entries, one entity of each; the one of the entry that is set up is the heat call."""
    _mine, entity = add_zbd(hass)
    registry = er.async_get(hass)
    other = registry.async_get_or_create(
        "binary_sensor", FIRST, "another_entry_heat_call", suggested_object_id="decoy"
    )
    hass.states.async_set(other.entity_id, "off", attributes(answer="idle", control="taken"))
    assert zone_boiler_demand_heat_call(hass) == (FIRST, entity)
    found = read_zone_boiler_demand(hass)
    assert found is not None
    assert (found.decides, found.heat) == (True, True)


async def test_an_entity_renamed_by_the_user_is_found_by_its_unique_id_never_by_name(
    hass: HomeAssistant,
) -> None:
    _entry, entity = add_zbd(hass, state="off", attrs=attributes(answer="idle"))
    assert entity is not None
    registry = er.async_get(hass)
    # An entity with the name the plugin's own would have, beside it: another platform's.
    hass.states.async_set("binary_sensor.zone_boiler_demand_heat_call", "on", attributes())
    registry.async_update_entity(
        entity, new_entity_id="binary_sensor.renamed_by_the_user", name="x"
    )
    hass.states.async_remove(entity)
    hass.states.async_set("binary_sensor.renamed_by_the_user", "off", attributes(answer="idle"))
    assert zone_boiler_demand_heat_call(hass) == (FIRST, "binary_sensor.renamed_by_the_user")
    found = read_zone_boiler_demand(hass)
    assert found is not None
    assert (found.decides, found.heat) == (True, False)


async def test_an_entity_named_like_one_but_not_registered_is_never_read(
    hass: HomeAssistant,
) -> None:
    add_zbd(hass, registered=False)
    hass.states.async_set("binary_sensor.zone_boiler_demand_heat_call", "on", attributes())
    found = read_zone_boiler_demand(hass)
    assert found is not None
    assert found.decides is None


# --- Reading its state: wrong, missing, mixed-up ---------------------------------------------

WRONG: dict[str, tuple[str, Any]] = {
    "unavailable": ("unavailable", attributes()),
    "no_state_word": ("heat", attributes()),
    "no_attributes": ("on", {}),
    "control_wrong_type": ("on", attributes(control=["active"])),
    "control_unknown_code": ("on", attributes(control="busy")),
    "control_missing": ("on", {k: v for k, v in attributes().items() if k != "control"}),
    "answer_against_state": ("on", attributes(answer="idle")),
    "answer_against_off": ("off", attributes(answer="heat")),
}


@pytest.mark.parametrize("name", list(WRONG))
async def test_an_answer_that_cannot_be_read_is_unseen(hass: HomeAssistant, name: str) -> None:
    state, attrs = WRONG[name]
    add_zbd(hass, state=state, attrs=attrs)
    found = read_zone_boiler_demand(hass)
    assert found is not None
    assert (found.decides, found.heat) == (None, None)
    assert (found.asked_w, found.start_w, found.end_w, found.zones) == (None,) * 4


async def test_figures_of_the_wrong_type_are_not_known_and_nothing_else_changes(
    hass: HomeAssistant,
) -> None:
    add_zbd(
        hass,
        attrs=attributes(
            asked_w="900",
            vt_power_threshold=NAN,
            end_w=True,
            reason="Not A Code",
            zones_calling={"zone": "Zone A"},
        ),
    )
    found = read_zone_boiler_demand(hass)
    assert found == DemandNow(True, True, "active", None, None, None, None, None)


async def test_a_state_that_changes_is_read_again(hass: HomeAssistant) -> None:
    _entry, entity = add_zbd(hass)
    assert entity is not None
    first = read_zone_boiler_demand(hass)
    hass.states.async_set(entity, "off", attributes(answer="idle", reason="below_limit"))
    second = read_zone_boiler_demand(hass)
    hass.states.async_set(entity, "unavailable")
    third = read_zone_boiler_demand(hass)
    assert first is not None
    assert second is not None
    assert third is not None
    assert (first.heat, second.heat, third.decides) == (True, False, None)
    assert second.reason == "below_limit"


# --- The page's installation -----------------------------------------------------------------


async def test_the_installation_names_zone_boiler_demand_and_its_entity(
    rig: Rig, hass_ws_client: Any
) -> None:
    await exposed_rig(rig)
    client = await connect(rig.hass, hass_ws_client)
    view = (await client.ask("installation"))["result"]
    assert view["zone_boiler_demand"] is None  # not set up: the key is there, empty
    plain = {key: view[key] for key in ("vt_thresholds", "zones_call") if key in view}

    _entry, entity = add_zbd(rig.hass)
    await rig.hass.async_block_till_done()
    view = (await client.ask("installation"))["result"]
    assert view["zone_boiler_demand"] == {"domain": FIRST, "heat_call": entity}
    # The view names the entity and tells nothing of what it says: no room, no figure.
    assert SECRET not in json.dumps(view)
    assert set(plain) <= set(view)


@pytest.mark.parametrize("domain", DOMAINS)
async def test_the_installation_of_an_entry_without_its_entity(
    rig: Rig, hass_ws_client: Any, domain: str
) -> None:
    await exposed_rig(rig)
    add_zbd(rig.hass, domain, registered=False)
    client = await connect(rig.hass, hass_ws_client)
    reply = await client.ask("installation")
    assert reply["success"] is True
    assert reply["result"]["zone_boiler_demand"] == {"domain": domain, "heat_call": None}


@pytest.mark.parametrize(
    ("stand_in", "told"),
    [
        ({"source": SOURCE_IGNORE}, None),
        ({"disabled_by": ConfigEntryDisabler.USER}, None),
        ({"disabled": True}, {"domain": FIRST, "heat_call": None}),
        ({"platform": "another_integration"}, {"domain": FIRST, "heat_call": None}),
    ],
    ids=["ignored", "entry_disabled", "entity_disabled", "other_platform"],
)
async def test_the_installation_names_nothing_it_does_not_run(
    rig: Rig, hass_ws_client: Any, stand_in: dict[str, Any], told: Any
) -> None:
    await exposed_rig(rig)
    add_zbd(rig.hass, **stand_in)
    client = await connect(rig.hass, hass_ws_client)
    view = (await client.ask("installation"))["result"]
    assert view["zone_boiler_demand"] == told


async def test_the_installation_of_an_entry_that_only_watches_has_the_key_too(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    _boiler, _entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    assert (await client.ask("installation"))["result"]["zone_boiler_demand"] is None
    _zbd, entity = add_zbd(hass)
    view = (await client.ask("installation"))["result"]
    assert view["zone_boiler_demand"] == {"domain": FIRST, "heat_call": entity}
    assert view["vt_thresholds"] is None  # nothing else of the view changed


@pytest.mark.parametrize("name", list(WRONG))
async def test_the_installation_answers_whatever_the_entity_holds(
    rig: Rig, hass_ws_client: Any, name: str
) -> None:
    """The command never reads the entity's state: a wrong one changes nothing in it."""
    await exposed_rig(rig)
    state, attrs = WRONG[name]
    _entry, entity = add_zbd(rig.hass, state=state, attrs=attrs)
    client = await connect(rig.hass, hass_ws_client)
    reply = await client.ask("installation")
    assert reply["success"] is True
    assert reply["result"]["zone_boiler_demand"] == {"domain": FIRST, "heat_call": entity}


# --- The assistants' status tool -------------------------------------------------------------

BLOCK = {
    "decides",
    "heat",
    "control",
    "reason",
    "asked_power_w",
    "starts_from_w",
    "ends_below_w",
    "zones_counting",
}


async def calling(rig: Rig) -> None:
    """Control on, one room calling, VT's central boiler not: "Heat call" off, ``below_threshold``;
    the assistants' tools offered."""
    rig.zones.set_helper("off")
    await exposed_rig(rig)
    await rig.switch(True)
    await rig.advance(60)


async def control_of(rig: Rig) -> dict[str, Any]:
    return (await answer(rig.hass, "boiler_status"))["control"]


async def test_the_status_tool_tells_the_block_and_names_no_zone(rig: Rig) -> None:
    await calling(rig)
    assert (await control_of(rig))["zone_boiler_demand"] is None

    add_zbd(rig.hass)
    status = await answer(rig.hass, "boiler_status")
    block = status["control"]["zone_boiler_demand"]
    assert set(block) == BLOCK
    assert block == {
        "decides": True,
        "heat": True,
        "control": "active",
        "reason": "together",
        "asked_power_w": 900,
        "starts_from_w": 800,
        "ends_below_w": 750,
        "zones_counting": 2,
    }
    # Its zones are named by Zone Boiler Demand, and by no word of the answer; nor are the rooms.
    text = json.dumps(status)
    assert SECRET not in text
    assert "Zone B" not in text
    assert "zones_calling" not in text
    for entity in rig.zones.entities.values():
        assert entity not in text


async def test_the_status_tool_tells_an_entry_without_its_entity_as_unseen(rig: Rig) -> None:
    await calling(rig)
    add_zbd(rig.hass, registered=False)
    block = (await control_of(rig))["zone_boiler_demand"]
    assert set(block) == BLOCK
    assert block["decides"] is None
    assert {k: v for k, v in block.items() if k != "decides"} == dict.fromkeys(BLOCK - {"decides"})


@pytest.mark.parametrize("name", list(WRONG))
async def test_the_status_tool_invents_no_figure_from_a_wrong_entity(rig: Rig, name: str) -> None:
    await calling(rig)
    state, attrs = WRONG[name]
    add_zbd(rig.hass, state=state, attrs=attrs)
    block = (await control_of(rig))["zone_boiler_demand"]
    assert set(block) == BLOCK
    assert block["decides"] is None
    # Its control code may be kept where only the answer contradicts the state; no figure is.
    assert [block[k] for k in BLOCK - {"decides", "control"}] == [None] * (len(BLOCK) - 2)


async def test_the_status_tool_tells_no_figure_where_it_does_not_decide(rig: Rig) -> None:
    await calling(rig)
    _entry, entity = add_zbd(rig.hass, attrs=attributes(control="taken", reason="not_open"))
    block = (await control_of(rig))["zone_boiler_demand"]
    assert (block["decides"], block["control"], block["reason"]) == (False, "taken", "not_open")
    assert [block[k] for k in BLOCK - {"decides", "control", "reason"}] == [None] * 5
    assert entity is not None
    rig.hass.states.async_set(entity, "unknown", attributes(reason="evaluation_failed"))
    block = (await control_of(rig))["zone_boiler_demand"]
    assert (block["decides"], block["asked_power_w"], block["zones_counting"]) == (
        False,
        None,
        None,
    )


async def test_the_reason_text_follows_zone_boiler_demand_only_where_it_says_no_heat(
    rig: Rig,
) -> None:
    """Rooms call, VT's central boiler does not: where Zone Boiler Demand decides and says no
    heat, the page's words say so (the same as the page's); in any other case the plugin's own."""
    await calling(rig)
    control = await control_of(rig)
    assert (control["heat_call"], control["heat_call_reason"]) == (False, "below_threshold")
    own = control["heat_call_reason_text"]
    assert own == "Rooms call, VT's central boiler does not"
    page = page_texts("en")["status.stands_zone_boiler_demand"]
    assert page != own

    _entry, entity = add_zbd(rig.hass, state="off", attrs=attributes(answer="idle"))
    assert entity is not None
    control = await control_of(rig)
    assert control["heat_call_reason"] == "below_threshold"  # the code is the plugin's, as before
    assert control["heat_call_reason_text"] == page

    for state, attrs in (
        ("on", attributes()),  # it says heat: the rooms' call is VT's to stand
        ("unknown", attributes(answer="defer")),  # aside: VT's thresholds decide
        ("off", attributes(control="waiting", answer="idle")),  # aside
        ("off", attributes(control="taken", answer="idle")),  # aside: another plugin decides
        ("off", attributes(answer="heat")),  # contradictory: unseen
        ("unavailable", attributes()),  # unseen
        ("off", attributes(control="nonsense")),  # unseen
        ("off", {}),  # unseen
    ):
        rig.hass.states.async_set(entity, state, attrs)
        control = await control_of(rig)
        assert control["heat_call_reason"] == "below_threshold", (state, attrs)
        assert control["heat_call_reason_text"] == own, (state, attrs)

    # Gone from the registry: as with no entity at all.
    rig.hass.states.async_set(entity, "off", attributes(answer="idle"))
    assert (await control_of(rig))["heat_call_reason_text"] == page
    er.async_get(rig.hass).async_remove(entity)
    rig.hass.states.async_remove(entity)
    assert (await control_of(rig))["heat_call_reason_text"] == own


async def test_a_reason_other_than_below_threshold_keeps_the_plugin_s_own_text(rig: Rig) -> None:
    """Control off: "not controlling", whatever Zone Boiler Demand says."""
    rig.zones.set_helper("off")
    await exposed_rig(rig)
    add_zbd(rig.hass, state="off", attrs=attributes(answer="idle"))
    control = await control_of(rig)
    assert control["heat_call_reason"] == "not_controlling"
    assert control["heat_call_reason_text"] != page_texts("en")["status.stands_zone_boiler_demand"]
    assert control["heat_call_reason_text"] is not None


# --- The diagnostics -------------------------------------------------------------------------

FIELDS = {"decides", "heat", "control", "reason", "asked_w", "start_w", "end_w", "zones"}


async def test_the_diagnostics_tell_what_it_says_and_no_room(rig: Rig) -> None:
    await calling(rig)
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert result["zone_boiler_demand"] is None
    assert "zones_call" in result

    _entry, entity = add_zbd(rig.hass)
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert result["zone_boiler_demand"] == {
        "decides": True,
        "heat": True,
        "control": "active",
        "reason": "together",
        "asked_w": 900.0,
        "start_w": 800.0,
        "end_w": 750.0,
        "zones": 2,
    }
    assert set(result["zone_boiler_demand"]) == FIELDS
    text = json.dumps(result)
    assert SECRET not in text
    assert "Zone B" not in text
    assert entity is not None
    assert entity not in text


@pytest.mark.parametrize("name", list(WRONG))
async def test_the_diagnostics_invent_nothing_from_a_wrong_entity(rig: Rig, name: str) -> None:
    await calling(rig)
    assert rig.entry is not None
    state, attrs = WRONG[name]
    add_zbd(rig.hass, state=state, attrs=attrs)
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    told = result["zone_boiler_demand"]
    assert set(told) == FIELDS
    assert told["decides"] is None
    assert [told[k] for k in FIELDS - {"decides", "control"}] == [None] * 6


async def test_the_diagnostics_of_an_entry_without_its_entity(rig: Rig) -> None:
    await calling(rig)
    assert rig.entry is not None
    add_zbd(rig.hass, registered=False)
    told = (await async_get_config_entry_diagnostics(rig.hass, rig.entry))["zone_boiler_demand"]
    assert set(told) == FIELDS
    assert told["decides"] is None


# --- At control's level: display only ---------------------------------------------------------

VARIANTS: dict[str, tuple[str | None, Any]] = {
    "unavailable": ("unavailable", {}),
    "unknown": ("unknown", {}),
    "no_state_word": ("garbage", attributes()),
    "no_attributes": ("on", {}),
    "wrong_types": (
        "on",
        attributes(
            control=["active"],
            answer={},
            reason=5,
            asked_w="x",
            vt_power_threshold=NAN,
            end_w=-1,
            zones_calling="boom",
        ),
    ),
    "figures_wrong_only": (
        "on",
        attributes(asked_w=float("inf"), vt_power_threshold=0, end_w=True, zones_calling=None),
    ),
    "on_with_idle": ("on", attributes(answer="idle")),
    "off_with_heat": ("off", attributes(answer="heat")),
    "off_with_defer": ("off", attributes(answer="defer")),
    "aside_taken": ("off", attributes(control="taken", answer="idle")),
    "aside_waiting": ("on", attributes(control="waiting")),
    "says_heat": ("on", attributes()),
    "says_no_heat": ("off", attributes(answer="idle", reason="below_limit")),
}


def snapshot(rig: Rig) -> tuple[Any, ...]:
    """What control shows of its decision now."""
    called = rig.state("binary_sensor", "boiler_called")
    control = rig.state("sensor", "control_state")
    return (
        called.state,
        called.attributes.get("call_reason"),
        called.attributes.get("demand_count"),
        control.state,
        control.attributes.get("heating_on"),
        control.attributes.get("reasons"),
    )


async def window(rig: Rig, seconds: float = 60.0) -> tuple[list[Any], list[Any], tuple[Any, ...]]:
    """What is written to the boiler, and the services called, while it runs ``seconds``, and what
    control shows after."""
    calls, services = len(rig.gateway.calls), len(rig.services)
    await rig.advance(seconds)
    return rig.gateway.calls[calls:], rig.services[services:], snapshot(rig)


@pytest.mark.parametrize("helper", ["on", "off"])
async def test_no_answer_of_zone_boiler_demand_reaches_the_boiler_or_the_heat_call(
    rig: Rig, helper: str
) -> None:
    """With VT's central boiler on (the boiler heats) or off (rooms call, it does not), whatever
    the heat call of Zone Boiler Demand says — a right answer, the opposite, a wrong one, none —
    the writes to the boiler, the services, "Heat call" and its reason are those with no such
    entity. Display only."""
    rig.zones.set_helper(helper)
    add_zbd(rig.hass, registered=False)  # set up, its entity not there: the baseline
    await exposed_rig(rig)
    await rig.switch(True)
    await rig.advance(180)
    baseline = await window(rig)
    assert baseline[2][0] == ("on" if helper == "on" else "off")
    assert baseline[2][4] is (helper == "on")  # what control decides, by VT's helper alone
    assert baseline[0], "the boiler is written to while control runs"

    registry = er.async_get(rig.hass)
    entry = rig.hass.config_entries.async_entries(FIRST)[0]
    entity = registry.async_get_or_create(
        "binary_sensor",
        FIRST,
        f"{entry.entry_id}_heat_call",
        config_entry=entry,
        suggested_object_id="stand_in_heat_call",
    ).entity_id
    for name, (state, attrs) in VARIANTS.items():
        assert state is not None
        rig.hass.states.async_set(entity, state, attrs)
        assert await window(rig) == baseline, name

    # Taken away and put back: the same.
    registry.async_remove(entity)
    rig.hass.states.async_remove(entity)
    assert await window(rig) == baseline
    rig.hass.states.async_set("binary_sensor.stand_in_heat_call", "off", attributes(answer="idle"))
    assert await window(rig) == baseline


@pytest.mark.parametrize("helper", ["on", "off"])
async def test_an_entity_of_zone_boiler_demand_that_is_disabled_or_another_one_changes_nothing(
    rig: Rig, helper: str
) -> None:
    rig.zones.set_helper(helper)
    add_zbd(rig.hass, registered=False)
    await exposed_rig(rig)
    await rig.switch(True)
    await rig.advance(180)
    baseline = await window(rig)

    add_zbd(rig.hass, DOMAINS[1], disabled=True)
    rig.hass.states.async_set("binary_sensor.anything", "off", attributes(answer="idle"))
    assert await window(rig) == baseline
