"""I28.9 (``docs/en/development/plans/plan-i28-mixing-control.md``; the owner's decision of
2026-12-10): a circuit behind a mixing valve the plugin runs on a curve of its own has that curve's
slope and shift set on the Boiler page, as the main curve's (I14.12) — its settings form no longer
asks them. The page's save takes them by circuit through the same settings, with their bounds;
wrong, missing and mixed-up input changes nothing; an edit of the circuit in the settings keeps
them."""

# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler import config_flow as flow
from custom_components.vtherm_smart_boiler.websocket_api import _saved_sections

from .test_control import Rig, rig  # noqa: F401
from .test_control_mixing import start_mixing
from .test_websocket import connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

CURVE = {"mixing_target": "curve", "mixing_slope": 0.5}


def floor_of(rig: Rig) -> dict[str, Any]:
    [floor] = [c for c in rig.entry.options["circuits"] if c["id"] == "floor"]
    return floor


async def test_the_floors_curve_is_saved_from_the_page(rig: Rig, hass_ws_client: Any) -> None:
    await start_mixing(rig, **CURVE)
    client = await connect(rig.hass, hass_ws_client)
    before = dict(rig.entry.options)
    settings = (await client.ask("installation"))["result"]["curve"]
    # The page's form names the floor's two, with the settings' bounds and what is stored.
    assert settings["page"]["mixing_slope.floor"] == {
        "min": 0.2, "max": 4.0, "step": 0.05, "unit": None, "value": 0.5,
    }  # fmt: skip
    assert settings["page"]["mixing_shift.floor"]["value"] == 0.0

    reply = await client.ask(
        "curve/save", circuits={"floor": {"mixing_slope": 0.6, "mixing_shift": -1.5}}
    )
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    floor = floor_of(rig)
    assert (floor["mixing_slope"], floor["mixing_shift"]) == (0.6, -1.5)
    # The main curve and the other circuit as they were — the main curve's shift stored at its
    # default, as every page save stores it.
    control = rig.entry.options["control"]
    assert control["curve"] == {"slope": before["control"]["curve"]["slope"], "shift": 0.0}
    assert {k: v for k, v in control.items() if k != "curve"} == {
        k: v for k, v in before["control"].items() if k != "curve"
    }
    assert rig.entry.options["circuits"][0] == before["circuits"][0]
    view = (await client.ask("installation"))["result"]
    [shown] = [c for c in view["circuits"] if c["id"] == "floor"]
    assert (shown["mixing_slope"], shown["mixing_shift"]) == (0.6, -1.5)
    assert rig.hass.config_entries.options.async_progress() == []


async def test_the_main_curve_and_the_floors_are_saved_together(
    rig: Rig, hass_ws_client: Any
) -> None:
    await start_mixing(rig, **CURVE)
    client = await connect(rig.hass, hass_ws_client)
    reply = await client.ask("curve/save", shift=1.5, circuits={"floor": {"mixing_slope": 0.7}})
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry.options["control"]["curve"]["shift"] == 1.5
    assert floor_of(rig)["mixing_slope"] == 0.7


@pytest.mark.parametrize(
    ("circuits", "error"),
    [
        ({"radiators": {"mixing_slope": 0.6}}, "not_available"),  # not a mixing circuit
        ({"nowhere": {"mixing_slope": 0.6}}, "not_available"),  # no such circuit
        ({"floor": {"mixing_slope": "abc"}}, "invalid_format"),  # not a number
        ({"floor": {"max_flow": 90}}, "invalid_format"),  # not the page's to change
        # W32: the excess is the settings' own, not the curve command's
        ({"floor": {"water_excess": 10}}, "invalid_format"),
        ({"floor": {"mixing_slope": 0.6, "water_excess": 10}}, "invalid_format"),
        ({"floor": 0.6}, "invalid_format"),  # not by circuit
        ([0.6], "invalid_format"),
    ],
)
async def test_a_wrong_or_mixed_up_circuit_change_is_refused_and_nothing_changes(
    rig: Rig, hass_ws_client: Any, circuits: Any, error: str
) -> None:
    await start_mixing(rig, **CURVE)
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
        ({"mixing_slope": 0.1}, "mixing_slope.floor"),  # below the form's bounds
        ({"mixing_slope": 9}, "mixing_slope.floor"),
        ({"mixing_shift": -40}, "mixing_shift.floor"),
        ({"mixing_slope": "nan"}, "mixing_slope.floor"),  # a number, but none
        ({"mixing_shift": "inf"}, "mixing_shift.floor"),
    ],
)
async def test_a_value_outside_the_forms_bounds_is_named_by_its_field(
    rig: Rig, hass_ws_client: Any, change: dict[str, Any], field: str
) -> None:
    await start_mixing(rig, **CURVE)
    client = await connect(rig.hass, hass_ws_client)
    before = dict(rig.entry.options)
    reply = await client.ask("curve/save", circuits={"floor": change})
    assert reply["result"] == {"saved": False, "errors": {field: "out_of_range"}}
    assert dict(rig.entry.options) == before


async def test_the_floors_shift_is_offered_and_saved_in_fahrenheit(
    rig: Rig, hass_ws_client: Any
) -> None:
    """As the main curve's shift: a difference, ±27 °F in whole degrees; a save in °F stored in
    K; a value sent back as shown keeps what is stored."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await start_mixing(rig, **CURVE, mixing_shift=2.37)
    client = await connect(rig.hass, hass_ws_client)
    page = (await client.ask("installation"))["result"]["curve"]["page"]
    assert page["mixing_shift.floor"] == {
        "min": -27.0, "max": 27.0, "step": 1.0, "unit": "°F", "value": 4.0,
    }  # fmt: skip
    assert page["mixing_slope.floor"]["unit"] is None  # a ratio: the same in °F
    reply = await client.ask("curve/save", circuits={"floor": {"mixing_shift": 4.0}})
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert floor_of(rig)["mixing_shift"] == 2.37  # left as shown: kept
    reply = await client.ask("curve/save", circuits={"floor": {"mixing_shift": 9}})
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert floor_of(rig)["mixing_shift"] == 5.0


async def test_a_fixed_floor_has_no_curve_on_the_page(rig: Rig, hass_ws_client: Any) -> None:
    """A fixed water: nothing of a curve offered, and a change sent for it refused."""
    await start_mixing(rig)  # fixed at 30 °C
    client = await connect(rig.hass, hass_ws_client)
    page = (await client.ask("installation"))["result"]["curve"]["page"]
    assert not any(key.startswith("mixing_") for key in page)
    reply = await client.ask("curve/save", circuits={"floor": {"mixing_slope": 0.6}})
    assert reply["error"]["code"] == "not_available"


def test_the_pages_form_names_each_curve_circuit_with_its_slope_stored_or_its_rooms() -> None:
    base = {
        "boiler": {"connection": "opentherm_gw", "control_mode": "full"},
        "control": {"write_path": "opentherm_gw"},
    }
    radiators = {"id": "main", "control": "unmixed_shared"}
    floor = {"id": "circuit_2", "control": "mixing_valve", "zones": ["climate.a"]}
    floor_ufh = floor | {"underfloor": ["climate.a"]}
    fixed = {"id": "circuit_3", "control": "mixing_valve", "mixing_target": "fixed"}
    stored = floor | {"id": "circuit_4", "mixing_slope": 0.8, "mixing_shift": 2.0}
    no_id = {"control": "mixing_valve"}
    options = base | {"circuits": [radiators, floor, floor_ufh | {"id": "u"}, fixed, stored, no_id]}
    assert flow.page_fields(options) == [
        "slope", "shift",
        "mixing_slope.circuit_2", "mixing_shift.circuit_2",
        "mixing_slope.u", "mixing_shift.u",
        "mixing_slope.circuit_4", "mixing_shift.circuit_4",
    ]  # fmt: skip
    values = {str(marker): flow.marker_value(marker) for marker in flow.page_schema(options).schema}
    assert values["mixing_slope.circuit_2"] == 1.2  # radiators' slope where not all underfloor
    assert values["mixing_slope.u"] == 0.5
    assert (values["mixing_slope.circuit_4"], values["mixing_shift.circuit_4"]) == (0.8, 2.0)
    assert values["mixing_shift.circuit_2"] == 0.0
    # Circuits stored in another shape: none offered, nothing breaks.
    assert flow.page_circuits(base | {"circuits": "floor"}) == []
    assert flow.page_circuits(base | {"circuits": ["floor", None]}) == []
    # Without control setting the water, nothing of the page's.
    assert flow.page_fields({"circuits": [floor]}) == []


def test_the_page_stores_only_what_it_was_given_in_its_circuit() -> None:
    base = {
        "boiler": {"connection": "opentherm_gw", "control_mode": "full"},
        "control": {"write_path": "opentherm_gw"},
    }
    floor = {"id": "circuit_2", "control": "mixing_valve", "max_flow": 40, "name": "Floor"}
    other = {"id": "circuit_3", "control": "mixing_valve", "mixing_slope": 0.9}
    options = base | {"circuits": [floor, other, "not a circuit"]}
    flow.apply_page(options, {"slope": 1.0, "shift": 0.0, "mixing_slope.circuit_2": 0.6})
    assert options["circuits"][0] == floor | {"mixing_slope": 0.6}
    assert options["circuits"][1] == other
    assert options["circuits"][2] == "not a circuit"


_PAGE_BASE = {
    "boiler": {"connection": "opentherm_gw", "control_mode": "full"},
    "control": {"write_path": "opentherm_gw"},
}


def test_a_page_save_of_something_else_does_not_store_the_slope_shown_for_a_circuit() -> None:
    """A circuit with no slope stored is shown 1.2 on the page; a save that changes the main
    curve's shift sends that 1.2 back — and it is not stored, so rooms marked underfloor later
    still start the curve at 0.5."""
    valve = {"id": "circuit_2", "control": "mixing_valve", "max_flow": 40, "zones": ["climate.a"]}
    options = _PAGE_BASE | {"circuits": [valve]}
    shown = {str(marker): flow.marker_value(marker) for marker in flow.page_schema(options).schema}
    assert shown["mixing_slope.circuit_2"] == 1.2
    sent = {"slope": 1.0, "shift": 2.5} | {k: v for k, v in shown.items() if "mixing" in k}
    flow.apply_page(options, sent)
    assert options["control"]["curve"]["shift"] == 2.5  # the change itself is saved
    assert "mixing_slope" not in options["circuits"][0]
    marked = options["circuits"][0] | {"underfloor": ["climate.a"]}
    assert flow.with_own_slopes(marked, ["climate.a"])["mixing_slope"] == 0.5


def test_a_changed_shift_stores_the_slope_shown_with_it_and_only_for_its_circuit() -> None:
    """The shift was set to go with the slope shown: both are stored then, so rooms marked
    underfloor later keep 1.2 (and are warned of). A change of the main curve alone, or of
    another circuit, stores no slope here."""
    one = {"id": "circuit_2", "control": "mixing_valve", "max_flow": 40, "zones": ["climate.a"]}
    two = {"id": "circuit_3", "control": "mixing_valve", "max_flow": 40, "zones": ["climate.b"]}
    options = _PAGE_BASE | {"circuits": [one, two]}
    shown = {str(marker): flow.marker_value(marker) for marker in flow.page_schema(options).schema}
    assert shown["mixing_slope.circuit_2"] == shown["mixing_slope.circuit_3"] == 1.2
    sent = {"slope": 1.0, "shift": 0.0} | {k: v for k, v in shown.items() if "mixing" in k}
    flow.apply_page(options, sent | {"mixing_shift.circuit_2": -10.0})
    first, second = options["circuits"]
    assert (first["mixing_slope"], first["mixing_shift"]) == (1.2, -10.0)
    assert "mixing_slope" not in second  # the other circuit, left as shown
    marked = first | {"underfloor": ["climate.a"]}
    assert flow.with_own_slopes(marked, ["climate.a"])["mixing_slope"] == 1.2  # kept
    again = _PAGE_BASE | {"circuits": [one, two]}
    flow.apply_page(again, sent | {"shift": 3.0})  # the main curve alone
    assert not any("mixing_slope" in c for c in again["circuits"])


def test_a_slope_the_user_changes_on_the_page_is_stored_and_marking_changes_nothing() -> None:
    valve = {"id": "circuit_2", "control": "mixing_valve", "max_flow": 40, "zones": ["climate.a"]}
    options = _PAGE_BASE | {"circuits": [valve]}
    flow.apply_page(options, {"slope": 1.0, "shift": 0.0, "mixing_slope.circuit_2": 0.8})
    assert options["circuits"][0]["mixing_slope"] == 0.8
    marked = options["circuits"][0] | {"underfloor": ["climate.a"]}
    assert flow.with_own_slopes(marked, ["climate.a"])["mixing_slope"] == 0.8


@pytest.mark.parametrize("stored", [1.2, 0.5])
def test_a_slope_stored_stays_stored_through_any_page_save(stored: float) -> None:
    """Also 1.2 itself: once stored it is the user's, sent back as shown or not."""
    valve = {"id": "circuit_2", "control": "mixing_valve", "mixing_slope": stored, "zones": ["a"]}
    options = _PAGE_BASE | {"circuits": [valve]}
    flow.apply_page(options, {"slope": 1.0, "shift": 1.0, "mixing_slope.circuit_2": stored})
    assert options["circuits"][0]["mixing_slope"] == stored
    flow.apply_page(options, {"slope": 1.0, "shift": 1.5})
    assert options["circuits"][0]["mixing_slope"] == stored


def test_an_edit_of_the_circuit_in_the_settings_keeps_its_curve() -> None:
    """The form no longer asks the slope and shift: an edit of its rooms or its name keeps what
    the page saved; a curve chosen anew where none is stored starts from its rooms."""
    current = {
        "id": "circuit_2", "control": "mixing_valve", "max_flow": 40, "mixing_target": "curve",
        "mixing_slope": 0.6, "mixing_shift": -1.5, "zones": ["climate.a"],
    }  # fmt: skip
    answer = {"control": "mixing_valve", "max_flow": 40, "name": "Floor", "zones": ["climate.a"]}
    shown = flow.circuit_fields({}, current | answer) | {"name"}  # the name: always asked
    assert not {"mixing_slope", "mixing_shift"} & shown
    edited = flow.circuit_from_input(answer, "circuit_2", current, shown)
    edited = flow.with_own_slopes(edited, ["climate.a"])  # the slope stored is never changed
    assert (edited["mixing_slope"], edited["mixing_shift"], edited["name"]) == (0.6, -1.5, "Floor")
    fresh = flow.circuit_from_input(
        answer | {"underfloor": ["climate.a"]}, "circuit_2", {}, shown | {"underfloor"}
    )
    assert "mixing_slope" not in fresh  # not stored by this function any more
    fresh = flow.with_own_slopes(fresh | {"underfloor": ["climate.a"]}, ["climate.a"])
    assert fresh["mixing_slope"] == 0.5
    assert "mixing_shift" not in fresh


def test_the_journal_names_a_circuits_curve_as_the_curve() -> None:
    assert _saved_sections({"mixing_slope.floor": 0.6}) == ["curve"]
    assert _saved_sections({"mixing_shift.floor": 1.0, "ramp_k_per_min": 1.0}) == [
        "curve",
        "control",
    ]
