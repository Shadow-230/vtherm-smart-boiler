"""W32, steps 7 to 9, the page's side (``plan-w32-water-by-callers.md``: "What is built", the curve
card, R8; the interface ``contract.md``, "Steps 7 to 9"): what the installation view tells of each
circuit's own water, and the page's save of a curve of its own's slope and shift — of a straight
circuit, a fixed valve's, other automation's, and of the floor rooms that share a straight circuit
— as I28.9 does for a mixing valve the plugin runs: by circuit, through the settings, with their
bounds; wrong, missing and mixed-up input changes nothing."""

# ruff: noqa: F811

from __future__ import annotations

import math
from typing import Any

import pytest
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler import config_flow as flow
from custom_components.vtherm_smart_boiler.websocket_api import _saved_sections

from .test_control import (  # the rig fixture comes with them
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
)
from .test_control_mixing import start_mixing
from .test_websocket import connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

# --- the houses, in the rig's rooms -----------------------------------------------------------

STRAIGHT = {"control": "unmixed_shared", "unmixed_underfloor": "no"}
OWN_CURVE = {"water_choice": "own_curve", "water_slope": 1.0, "water_shift": 0.5}
FIXED_VALVE = {"control": "passive_fixed", "fixed_temperature": 40}
OTHER = {"control": "separate"}
# The rooms are named by the rig's short names; ``house`` puts their entities in.
MAIN = {"id": "main", **STRAIGHT, **OWN_CURVE, "zones": ["living"]}
VALVE = {
    "id": "valve", **FIXED_VALVE, "water_choice": "own_curve", "water_slope": 0.6,
    "zones": ["bath"],
}  # fmt: skip
FAN = {
    "id": "fan",
    **OTHER,
    "has_mixer": "no",
    **OWN_CURVE | {"water_slope": 1.2},
    "zones": ["den"],
}


async def house(rig: Rig, *circuits: dict[str, Any]) -> None:
    """A rig with these circuits, each with its rooms (``living``, ``bath``, ``den``)."""
    for room in ("bath", "den"):
        rig.zones.add(room, hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    found = options(rig.zones)
    found["circuits"] = [
        {**c, "zones": [rig.zones.entities[room] for room in c.get("zones", ())]}
        | (
            {"underfloor": [rig.zones.entities[room] for room in c["underfloor"]]}
            if "underfloor" in c
            else {}
        )
        for c in circuits
    ]
    await set_up(rig, add_entry(rig, found))


def circuit_of(rig: Rig, circuit_id: str) -> dict[str, Any]:
    [found] = [c for c in rig.entry.options["circuits"] if c["id"] == circuit_id]
    return found


async def view_of(client: Any, circuit_id: str) -> dict[str, Any]:
    [found] = [
        c for c in (await client.ask("installation"))["result"]["circuits"] if c["id"] == circuit_id
    ]
    return found


# A straight circuit with a floor among its other rooms: the floor's own curve beside the circuit's.
FLOOR_AMONG_OTHERS = {
    "id": "main", **STRAIGHT, "unmixed_underfloor": "yes", "max_flow": 45,
    **OWN_CURVE, "floor_choice": "own_curve", "floor_slope": 0.5, "floor_shift": -1.0,
    "zones": ["living", "bath"], "underfloor": ["bath"],
}  # fmt: skip

OWN_KEYS = (
    "has_mixer", "water_choice", "water_slope", "water_shift", "water_temperature",
    "floor_choice", "floor_slope", "floor_shift", "floor_temperature", "water_excess",
)  # fmt: skip


# --- the installation view --------------------------------------------------------------------


async def test_the_view_tells_each_circuits_own_water_by_its_choice(
    rig: Rig, hass_ws_client: Any
) -> None:
    """A curve of its own: its slope and shift, none of the temperature; a fixed temperature: that
    and none of the curve; the main curve and a circuit not answered: the choice only (none), and
    no number the choice does not use. The excess is the kind's own, before a mixer only."""
    await house(
        rig,
        MAIN,
        {"id": "valve", **FIXED_VALVE, "water_choice": "fixed", "water_temperature": 35,
         "water_slope": 0.9, "zones": ["bath"]},  # a slope that merely stands
        {"id": "fan", **OTHER, "zones": ["den"]},
    )  # fmt: skip
    client = await connect(rig.hass, hass_ws_client)
    main = await view_of(client, "main")
    assert {key: main[key] for key in OWN_KEYS} == {
        "has_mixer": None,
        "water_choice": "own_curve",
        "water_slope": 1.0,
        "water_shift": 0.5,
        "water_temperature": None,
        "floor_choice": None,
        "floor_slope": None,
        "floor_shift": None,
        "floor_temperature": None,
        "water_excess": None,  # no mixer in front of a straight circuit
    }
    valve = await view_of(client, "valve")
    assert valve["water_choice"] == "fixed"
    assert (valve["water_temperature"], valve["water_slope"], valve["water_shift"]) == (
        35,
        None,
        None,
    )
    assert valve["water_excess"] == 10.0  # a fixed valve's first value
    fan = await view_of(client, "fan")  # nothing answered: as before
    assert {key: fan[key] for key in OWN_KEYS} == dict.fromkeys(OWN_KEYS)


async def test_the_view_tells_the_other_automations_mixer_and_its_excess(
    rig: Rig, hass_ws_client: Any
) -> None:
    await house(
        rig,
        STRAIGHT | {"id": "main", "zones": ["living"], "water_choice": "main_curve"},
        {**FAN, "has_mixer": "yes"} | {"zones": ["den"]},
        {"id": "pump", **OTHER, "has_mixer": "no", "water_choice": "fixed", "water_temperature": 50,
         "zones": ["bath"]},
    )  # fmt: skip
    client = await connect(rig.hass, hass_ws_client)
    fan = await view_of(client, "fan")
    assert (fan["has_mixer"], fan["water_choice"], fan["water_slope"]) == (True, "own_curve", 1.2)
    assert fan["water_excess"] == 5.0  # behind a motor mixer
    pump = await view_of(client, "pump")
    assert (pump["has_mixer"], pump["water_temperature"]) == (False, 50)
    assert pump["water_excess"] is None  # no mixer: nothing is added
    main = await view_of(client, "main")
    assert main["water_choice"] == "main_curve"
    assert main["water_excess"] is None


async def test_the_view_gives_a_stored_excess_only_before_a_mixer(
    rig: Rig, hass_ws_client: Any
) -> None:
    await house(
        rig,
        {**MAIN, "water_excess": 7},  # stale on a straight circuit
        {**VALVE, "water_excess": 12.5},
        {**FAN, "has_mixer": "yes", "water_excess": 3.0},
    )
    client = await connect(rig.hass, hass_ws_client)
    assert (await view_of(client, "main"))["water_excess"] is None
    assert (await view_of(client, "valve"))["water_excess"] == 12.5
    assert (await view_of(client, "fan"))["water_excess"] == 3.0


async def test_the_view_tells_the_floor_rooms_water_where_they_share_a_straight_circuit(
    rig: Rig, hass_ws_client: Any
) -> None:
    await house(rig, FLOOR_AMONG_OTHERS)
    client = await connect(rig.hass, hass_ws_client)
    main = await view_of(client, "main")
    assert (main["water_choice"], main["water_slope"], main["water_shift"]) == (
        "own_curve",
        1.0,
        0.5,
    )
    assert (main["floor_choice"], main["floor_slope"], main["floor_shift"]) == (
        "own_curve",
        0.5,
        -1.0,
    )
    assert main["floor_temperature"] is None


async def test_the_floors_fixed_temperature_is_told_and_its_curve_is_not(
    rig: Rig, hass_ws_client: Any
) -> None:
    floor = {**FLOOR_AMONG_OTHERS, "floor_choice": "fixed", "floor_temperature": 32}
    await house(rig, floor)
    client = await connect(rig.hass, hass_ws_client)
    main = await view_of(client, "main")
    assert (main["floor_choice"], main["floor_temperature"]) == ("fixed", 32)
    assert (main["floor_slope"], main["floor_shift"]) == (None, None)


async def test_a_floor_stored_where_none_shares_the_circuit_is_not_told(
    rig: Rig, hass_ws_client: Any
) -> None:
    """Floor answers left on a circuit whose every room is underfloor, or on a kind that has no
    floor of its own to ask: stale, never shown."""
    every_room_floor = {**FLOOR_AMONG_OTHERS, "zones": ["living"], "underfloor": ["living"]}
    await house(rig, every_room_floor, {**VALVE, "floor_choice": "own_curve", "floor_slope": 0.4})
    client = await connect(rig.hass, hass_ws_client)
    for circuit_id in ("main", "valve"):
        view = await view_of(client, circuit_id)
        assert (view["floor_choice"], view["floor_slope"], view["floor_shift"]) == (
            None,
            None,
            None,
        )


async def test_a_mixing_valve_the_plugin_runs_tells_no_water_of_its_own(
    rig: Rig, hass_ws_client: Any
) -> None:
    """Its curve is told as before (I28.5); the water-of-its-own keys stay empty, even where a
    choice stands in the options."""
    await start_mixing(rig, mixing_target="curve", mixing_slope=0.5, water_choice="own_curve")
    client = await connect(rig.hass, hass_ws_client)
    floor = await view_of(client, "floor")
    assert (floor["mixing_target"], floor["mixing_slope"]) == ("curve", 0.5)
    assert floor["water_choice"] is None
    assert (floor["water_slope"], floor["water_shift"], floor["water_temperature"]) == (None,) * 3
    assert (floor["floor_choice"], floor["has_mixer"]) == (None, None)


async def test_the_old_need_is_not_told_once_the_circuits_water_is_answered(
    rig: Rig, hass_ws_client: Any
) -> None:
    """One value, not two: a need entered is not told where the circuit's water replaces it."""
    await house(
        rig,
        STRAIGHT | {"id": "main", "zones": ["living"], "water_choice": "main_curve"},
        {"id": "half", **OTHER, "has_mixer": "yes", "needed_temperature": 55, "zones": ["bath"]},
        {**FAN, "needed_temperature": 60},
    )
    client = await connect(rig.hass, hass_ws_client)
    assert (await view_of(client, "half"))["needed"] == 55  # the mixer alone: works as before
    assert (await view_of(client, "fan"))["needed"] is None


# --- the page's form: which curves it offers ---------------------------------------------------

BASE = {
    "boiler": {"connection": "opentherm_gw", "control_mode": "full"},
    "control": {"write_path": "opentherm_gw"},
}


def page_of(*circuits: Any) -> dict[str, Any]:
    return BASE | {"circuits": list(circuits)}


def pages_values(options: dict[str, Any]) -> dict[str, Any]:
    return {str(marker): flow.marker_value(marker) for marker in flow.page_schema(options).schema}


def test_the_pages_form_names_the_own_curve_of_every_kind_of_circuit_in_the_settings_order() -> (
    None
):
    straight = {"id": "main", **STRAIGHT, **OWN_CURVE, "zones": ["climate.a"]}
    valve = {"id": "valve", **FIXED_VALVE, "water_choice": "own_curve", "water_slope": 0.6}
    other = {
        "id": "fan",
        **OTHER,
        "has_mixer": "no",
        "water_choice": "own_curve",
        "water_slope": 1.2,
    }
    floor = {
        "id": "ground", **STRAIGHT, "unmixed_underfloor": "yes", "water_choice": "main_curve",
        "floor_choice": "own_curve", "floor_slope": 0.5, "floor_shift": -1.0,
        "zones": ["climate.b", "climate.c"], "underfloor": ["climate.b"],
    }  # fmt: skip
    options = page_of(straight, valve, other, floor)
    assert flow.page_fields(options) == [
        "slope", "shift",
        "water_slope.main", "water_shift.main",
        "water_slope.valve", "water_shift.valve",
        "water_slope.fan", "water_shift.fan",
        "floor_slope.ground", "floor_shift.ground",
    ]  # fmt: skip
    values = pages_values(options)
    assert (values["water_slope.main"], values["water_shift.main"]) == (1.0, 0.5)
    assert (values["water_slope.valve"], values["water_shift.valve"]) == (
        0.6,
        0.0,
    )  # none stored: 0
    assert values["water_slope.fan"] == 1.2
    assert (values["floor_slope.ground"], values["floor_shift.ground"]) == (0.5, -1.0)


def test_the_pages_form_names_the_own_curve_of_a_circuit_the_boiler_mixes() -> None:
    """Step 10: its water is the user's to choose too, so its curve is the page's like any other."""
    options = page_of(
        {"id": "main", **STRAIGHT}, {"id": "low", "control": "through_boiler", **OWN_CURVE}
    )
    assert flow.page_fields(options) == ["slope", "shift", "water_slope.low", "water_shift.low"]
    values = pages_values(options)
    assert (values["water_slope.low"], values["water_shift.low"]) == (1.0, 0.5)


def test_the_pages_form_bounds_each_own_curve_as_the_settings_do() -> None:
    schema = flow.page_schema(page_of({"id": "main", **STRAIGHT, **OWN_CURVE}))
    by_name = {str(marker): selector for marker, selector in schema.schema.items()}
    slope = by_name["water_slope.main"].config
    shift = by_name["water_shift.main"].config
    assert (slope["min"], slope["max"], slope["step"]) == (0.2, 4.0, 0.05)
    assert shift["unit_of_measurement"] == "K"
    assert (shift["min"], shift["max"]) == (-15.0, 15.0)


@pytest.mark.parametrize(
    "circuit",
    [
        # the main curve, a fixed temperature or no answer: nothing of a curve of its own
        {"id": "a", **STRAIGHT, "water_choice": "main_curve", "water_slope": 1.0},
        {
            "id": "a",
            **STRAIGHT,
            "water_choice": "fixed",
            "water_temperature": 40,
            "water_slope": 1.0,
        },
        {"id": "a", **STRAIGHT, "water_slope": 1.0},
        {"id": "a", **STRAIGHT, "water_choice": "lukewarm", "water_slope": 1.0},  # unknown
        {"id": "a", **STRAIGHT, "water_choice": ["own_curve"], "water_slope": 1.0},
        # a curve of its own chosen, but no slope stored: the settings' form completes it
        {"id": "a", **STRAIGHT, "water_choice": "own_curve"},
        {"id": "a", **STRAIGHT, "water_choice": "own_curve", "water_slope": ""},
        {"id": "a", **STRAIGHT, "water_choice": "own_curve", "water_slope": "steep"},
        {"id": "a", **STRAIGHT, "water_choice": "own_curve", "water_slope": True},
        # other automation: both answers or none
        {"id": "a", **OTHER, "water_choice": "own_curve", "water_slope": 1.0},
        {"id": "a", **OTHER, "has_mixer": "maybe", "water_choice": "own_curve", "water_slope": 1.0},
        # one the boiler mixes itself, on the main curve or not answered (step 10)
        {"id": "a", "control": "through_boiler", "water_choice": "main_curve", "water_slope": 1.0},
        {"id": "a", "control": "through_boiler", "water_slope": 1.0},
        # a circuit with no id, or stored in another shape
        {**STRAIGHT, **OWN_CURVE},
        {"id": "", **STRAIGHT, **OWN_CURVE},
        "main",
        None,
    ],
)
def test_the_pages_form_offers_no_curve_where_none_of_its_own_is_chosen_and_whole(
    circuit: Any,
) -> None:
    assert flow.page_fields(page_of(circuit)) == ["slope", "shift"]
    assert set(pages_values(page_of(circuit))) == {"slope", "shift"}


def test_a_floor_among_the_circuits_rooms_is_offered_only_with_its_own_curve_chosen_and_whole() -> (
    None
):
    base = {
        "id": "main", **STRAIGHT, "unmixed_underfloor": "yes", "water_choice": "main_curve",
        "zones": ["climate.a", "climate.b"], "underfloor": ["climate.b"],
    }  # fmt: skip
    chosen = base | {"floor_choice": "own_curve", "floor_slope": 0.5}
    assert flow.page_fields(page_of(chosen)) == [
        "slope",
        "shift",
        "floor_slope.main",
        "floor_shift.main",
    ]
    for rest in (
        {"floor_choice": "fixed", "floor_temperature": 32, "floor_slope": 0.5},
        {"floor_choice": "main_curve", "floor_slope": 0.5},
        {"floor_choice": "own_curve"},  # no slope stored
        {"floor_choice": "own_curve", "floor_slope": "flat"},
        {"floor_slope": 0.5},  # a slope that merely stands
    ):
        assert flow.page_fields(page_of(base | rest)) == ["slope", "shift"], rest
    # every room of the circuit underfloor: its own water is the floor's, there is no floor beside
    everywhere = chosen | {"underfloor": ["climate.a", "climate.b"]}
    assert flow.page_fields(page_of(everywhere)) == ["slope", "shift"]


def test_the_pages_form_offers_no_circuit_curve_where_control_sets_no_water() -> None:
    circuit = {"id": "main", **STRAIGHT, **OWN_CURVE}
    assert flow.page_fields({"circuits": [circuit]}) == []  # no control section
    relay = {"boiler": {"connection": "relay", "control_mode": "full"}, "circuits": [circuit]}
    assert flow.page_fields(relay) == []


def test_the_page_stores_an_own_curve_only_in_its_own_circuit_and_only_what_it_offers() -> None:
    main = {"id": "main", **STRAIGHT, **OWN_CURVE}
    valve = {"id": "valve", **FIXED_VALVE, "water_choice": "own_curve", "water_slope": 0.6}
    fixed = {"id": "fixed", **FIXED_VALVE, "water_choice": "fixed", "water_temperature": 40}
    options = page_of(main, valve, fixed, "not a circuit")
    flow.apply_page(
        options,
        {
            "slope": 1.0, "shift": 0.0,
            "water_slope.main": 1.3, "water_shift.main": -2.0,
            "water_slope.valve": 0.7,  # the shift left out: not stored over what is there
            "water_slope.fixed": 2.0,  # not offered for it: left alone
            "floor_slope.main": 0.4,  # no floor there: left alone
        },
    )  # fmt: skip
    assert options["circuits"][0] == main | {"water_slope": 1.3, "water_shift": -2.0}
    assert options["circuits"][1] == valve | {"water_slope": 0.7}
    assert options["circuits"][2] == fixed
    assert options["circuits"][3] == "not a circuit"


def test_the_page_never_stores_an_emptied_curve_field() -> None:
    main = {"id": "main", **STRAIGHT, **OWN_CURVE}
    options = page_of(main)
    flow.apply_page(
        options, {"slope": 1.0, "shift": 0.0, "water_slope.main": None, "water_shift.main": ""}
    )
    assert options["circuits"][0] == main


def test_the_journal_names_an_own_curve_of_a_circuit_as_the_curve() -> None:
    assert _saved_sections({"water_slope.main": 1.2}) == ["curve"]
    assert _saved_sections({"floor_shift.main": 1.0, "ramp_k_per_min": 1.0}) == ["curve", "control"]


# --- the page's save --------------------------------------------------------------------------


async def test_the_circuits_own_curve_is_saved_from_the_page(rig: Rig, hass_ws_client: Any) -> None:
    await house(rig, MAIN, VALVE, FAN)
    client = await connect(rig.hass, hass_ws_client)
    before = dict(rig.entry.options)
    page = (await client.ask("installation"))["result"]["curve"]["page"]
    assert page["water_slope.main"] == {
        "min": 0.2, "max": 4.0, "step": 0.05, "unit": None, "value": 1.0,
    }  # fmt: skip
    assert page["water_shift.main"]["value"] == 0.5
    assert page["water_slope.fan"]["value"] == 1.2
    assert page["water_shift.valve"]["value"] == 0.0  # none stored: the form's 0

    reply = await client.ask(
        "curve/save",
        circuits={"main": {"water_slope": 1.1, "water_shift": -1.5}, "fan": {"water_slope": 0.9}},
    )
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    main = circuit_of(rig, "main")
    assert (main["water_slope"], main["water_shift"]) == (1.1, -1.5)
    assert circuit_of(rig, "fan")["water_slope"] == 0.9
    # nothing else of the circuits changed; the valve as it was, the choices as they were
    # every page save stores each field the form shows, a shift not set at its default 0
    assert circuit_of(rig, "valve") == {**before["circuits"][1], "water_shift": 0.0}
    assert main["water_choice"] == "own_curve"
    for key in ("water_choice", "has_mixer", "control", "zones"):
        assert circuit_of(rig, "fan").get(key) == before["circuits"][2].get(key)
    view = await view_of(client, "main")
    assert (view["water_slope"], view["water_shift"]) == (1.1, -1.5)
    assert rig.hass.config_entries.options.async_progress() == []


async def test_the_floor_rooms_curve_is_saved_apart_from_the_circuits(
    rig: Rig, hass_ws_client: Any
) -> None:
    await house(rig, FLOOR_AMONG_OTHERS)
    client = await connect(rig.hass, hass_ws_client)
    reply = await client.ask(
        "curve/save", circuits={"main": {"floor_slope": 0.6, "floor_shift": 2.0}}
    )
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    main = circuit_of(rig, "main")
    assert (main["floor_slope"], main["floor_shift"]) == (0.6, 2.0)
    assert (main["water_slope"], main["water_shift"]) == (1.0, 0.5)  # the circuit's own, untouched
    both = await client.ask(
        "curve/save",
        circuits={"main": {"water_slope": 1.4, "floor_slope": 0.3, "floor_shift": -3.0}},
    )
    assert both["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    main = circuit_of(rig, "main")
    assert (main["water_slope"], main["floor_slope"], main["floor_shift"]) == (1.4, 0.3, -3.0)


async def test_the_main_curve_and_the_circuits_own_are_saved_together(
    rig: Rig, hass_ws_client: Any
) -> None:
    await house(rig, MAIN, VALVE)
    client = await connect(rig.hass, hass_ws_client)
    reply = await client.ask("curve/save", shift=1.5, circuits={"valve": {"water_slope": 0.8}})
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry.options["control"]["curve"]["shift"] == 1.5
    assert circuit_of(rig, "valve")["water_slope"] == 0.8


@pytest.mark.parametrize(
    ("circuits", "error"),
    [
        ({"nowhere": {"water_slope": 0.6}}, "not_available"),  # no such circuit
        ({"main": {"floor_slope": 0.6}}, "not_available"),  # no floor beside the others there
        ({"main": {"mixing_slope": 0.6}}, "not_available"),  # a mixing valve's field
        ({"fixed": {"water_slope": 0.6}}, "not_available"),  # a fixed water has no curve
        ({"curve": {"water_slope": 0.6}}, "not_available"),  # the main curve: the main one's
        ({"unanswered": {"water_slope": 0.6}}, "not_available"),
        ({"main": {"water_slope": 0.6}, "nowhere": {"water_slope": 0.6}}, "not_available"),
        ({"main": {"water_slope": "abc"}}, "invalid_format"),  # not a number
        ({"main": {"water_slope": None}}, "invalid_format"),
        ({"main": {"water_slope": [1.0]}}, "invalid_format"),
        ({"main": {"water_choice": "fixed"}}, "invalid_format"),  # not the page's to change
        ({"main": {"water_temperature": 30}}, "invalid_format"),
        ({"main": {"water_excess": 10}}, "invalid_format"),
        ({"main": {"has_mixer": "yes"}}, "invalid_format"),
        ({"main": {"water_slope": 0.6, "max_flow": 90}}, "invalid_format"),
        ({"main": 0.6}, "invalid_format"),  # not by circuit
        ([0.6], "invalid_format"),
    ],
)
async def test_a_wrong_or_mixed_up_circuit_change_is_refused_and_nothing_changes(
    rig: Rig, hass_ws_client: Any, circuits: Any, error: str
) -> None:
    await house(
        rig,
        MAIN,
        {"id": "fixed", **FIXED_VALVE, "water_choice": "fixed", "water_temperature": 40,
         "zones": ["bath"]},
        {"id": "curve", **OTHER, "has_mixer": "no", "water_choice": "main_curve", "zones": ["den"]},
        {"id": "unanswered", **OTHER},  # nothing answered, no rooms
    )  # fmt: skip
    client = await connect(rig.hass, hass_ws_client)
    before = dict(rig.entry.options)
    reply = await client.ask("curve/save", circuits=circuits)
    assert reply["success"] is False
    assert reply["error"]["code"] == error
    assert dict(rig.entry.options) == before
    assert rig.hass.config_entries.options.async_progress() == []


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"water_slope": 0.1}, "water_slope.main"),  # below the form's bounds
        ({"water_slope": 9}, "water_slope.main"),
        ({"water_slope": 0}, "water_slope.main"),
        ({"water_slope": -1.0}, "water_slope.main"),
        ({"water_shift": -40}, "water_shift.main"),
        ({"water_shift": 40}, "water_shift.main"),
        ({"water_slope": "nan"}, "water_slope.main"),  # a number, but none
        ({"water_shift": "inf"}, "water_shift.main"),
        ({"water_slope": "-inf"}, "water_slope.main"),
        ({"water_slope": 1.0, "water_shift": "nan"}, "water_shift.main"),
    ],
)
async def test_a_value_outside_the_forms_bounds_is_named_by_its_field(
    rig: Rig, hass_ws_client: Any, change: dict[str, Any], field: str
) -> None:
    await house(rig, MAIN)
    client = await connect(rig.hass, hass_ws_client)
    before = dict(rig.entry.options)
    reply = await client.ask("curve/save", circuits={"main": change})
    assert reply["result"] == {"saved": False, "errors": {field: "out_of_range"}}
    assert dict(rig.entry.options) == before


@pytest.mark.parametrize("key", ["floor_slope", "floor_shift"])
async def test_a_floor_value_outside_the_bounds_is_refused_by_its_field(
    rig: Rig, hass_ws_client: Any, key: str
) -> None:
    await house(rig, FLOOR_AMONG_OTHERS)
    client = await connect(rig.hass, hass_ws_client)
    before = dict(rig.entry.options)
    for value in (99, "nan", "inf"):
        reply = await client.ask("curve/save", circuits={"main": {key: value}})
        assert reply["result"] == {"saved": False, "errors": {f"{key}.main": "out_of_range"}}
    assert dict(rig.entry.options) == before


async def test_one_wrong_value_among_good_ones_saves_none(rig: Rig, hass_ws_client: Any) -> None:
    await house(rig, MAIN, FAN)
    client = await connect(rig.hass, hass_ws_client)
    before = dict(rig.entry.options)
    reply = await client.ask(
        "curve/save",
        circuits={"main": {"water_slope": 1.1}, "fan": {"water_slope": 9.0}},
    )
    assert reply["result"]["saved"] is False
    assert dict(rig.entry.options) == before


async def test_the_circuits_that_lose_their_curve_are_no_longer_offered_or_saved(
    rig: Rig, hass_ws_client: Any
) -> None:
    """The choice changed in the settings meanwhile — a curve of its own to the main curve: the
    page's form no longer has it, and a save sent from the old page is refused whole."""
    await house(rig, MAIN, VALVE)
    client = await connect(rig.hass, hass_ws_client)
    circuits = [{**MAIN, "water_choice": "main_curve"}, rig.entry.options["circuits"][1]]
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, "circuits": circuits}
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    page = (await client.ask("installation"))["result"]["curve"]["page"]
    assert "water_slope.main" not in page
    assert "water_slope.valve" in page
    before = dict(rig.entry.options)
    reply = await client.ask(
        "curve/save", circuits={"main": {"water_slope": 1.1}, "valve": {"water_slope": 0.7}}
    )
    assert reply["error"]["code"] == "not_available"
    assert dict(rig.entry.options) == before


async def test_a_mixing_valves_fields_stay_its_own(rig: Rig, hass_ws_client: Any) -> None:
    """A mixing valve the plugin runs takes the mixing fields only: the water fields of the other
    kinds are not its, and its own are not theirs."""
    await start_mixing(rig, mixing_target="curve", mixing_slope=0.5)
    client = await connect(rig.hass, hass_ws_client)
    before = dict(rig.entry.options)
    reply = await client.ask("curve/save", circuits={"floor": {"water_slope": 0.6}})
    assert reply["error"]["code"] == "not_available"
    assert dict(rig.entry.options) == before
    reply = await client.ask("curve/save", circuits={"floor": {"mixing_slope": 0.6}})
    assert reply["result"] == {"saved": True, "errors": {}}


async def test_the_shifts_are_offered_and_saved_in_fahrenheit(
    rig: Rig, hass_ws_client: Any
) -> None:
    """A shift is a difference: ±9 °F in whole degrees, as the main curve's; a save in °F stored
    in K; a slope is a ratio, the same in °F."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await house(
        rig,
        {**MAIN, "water_shift": 2.37},
        FLOOR_AMONG_OTHERS | {"id": "ground"} | {"zones": ["bath", "den"], "underfloor": ["bath"]},
    )
    client = await connect(rig.hass, hass_ws_client)
    page = (await client.ask("installation"))["result"]["curve"]["page"]
    assert page["water_shift.main"]["unit"] == "°F"
    assert page["water_shift.main"]["value"] == pytest.approx(4.0)  # 2.37 K, in whole °F
    assert page["water_slope.main"]["unit"] is None
    assert page["floor_shift.ground"]["unit"] == "°F"
    reply = await client.ask("curve/save", circuits={"main": {"water_shift": 4.0}})
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert circuit_of(rig, "main")["water_shift"] == 2.37  # left as shown: kept
    reply = await client.ask("curve/save", circuits={"main": {"water_shift": 9}})
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert circuit_of(rig, "main")["water_shift"] == 5.0
    assert math.isfinite(circuit_of(rig, "main")["water_slope"])
