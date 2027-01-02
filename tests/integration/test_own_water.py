"""W32, steps 7 to 9 through ``control.py`` and what is told: two circuits fed straight from the
boiler and a circuit of other automation, each with water of its own — the setpoint written to the
boiler, the blockers' texts with their circuits' names, Control state, the page's view of the
settings, the assistant's answers and the diagnostics.

The rig's curve is ``curve_of(1.0, 0.0)`` (about 42 °C at 0 °C outdoors, 37.3 °C at 5 °C, 32.3 °C at
10 °C); the floor is fixed at 33 °C and may have at most 45 °C. The forms and the repair that write
these answers are a later task: the options here are written as a hand edit would.
"""

# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.exceptions import ServiceValidationError

from custom_components.vtherm_smart_boiler.core.curve import curve_of
from custom_components.vtherm_smart_boiler.websocket_api import installation_view

from .test_control import (  # the rig fixture comes with them
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

CURVE = curve_of(1.0, 0.0)
FLOOR_WATER = 33.0
FLOOR_HIGHEST = 45.0
KEYS = ("water_basis", "water_groups", "water_rooms", "water_unknown_rooms")
TENTH = 0.06  # the boiler's setpoint is written to a tenth of a degree
FAN_REQUEST = "binary_sensor.fan_asks"
FAN_NEED = "sensor.fan_needs"


def house(rig: Rig, floor: dict[str, Any] | None = None, **radiators: Any) -> dict[str, Any]:
    """Two circuits fed straight from the boiler: "Radiators" with the living room on the main
    curve, "Floor" with the bath at a fixed 33 °C, at most 45 °C — each key of ``floor`` replaces
    or adds (a ``None`` takes it out)."""
    found = options(rig.zones)
    floor_circuit: dict[str, Any] = {
        "id": "floor",
        "name": "Floor",
        "control": "unmixed_shared",
        "unmixed_underfloor": "yes",
        "max_flow": FLOOR_HIGHEST,
        "water_choice": "fixed",
        "water_temperature": FLOOR_WATER,
        "zones": [rig.zones.entities["bath"]],
        "underfloor": [rig.zones.entities["bath"]],
    }
    for key, value in (floor or {}).items():
        if value is None:
            floor_circuit.pop(key, None)
        else:
            floor_circuit[key] = value
    found["circuits"] = [
        {
            "id": "rad",
            "name": "Radiators",
            "control": "unmixed_shared",
            "unmixed_underfloor": "no",
            "water_choice": "main_curve",
            "zones": [rig.zones.entities["living"]],
        }
        | radiators,
        floor_circuit,
    ]
    return found


async def start_house(rig: Rig, floor: dict[str, Any] | None = None, **radiators: Any) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    await set_up(rig, add_entry(rig, house(rig, floor, **radiators)))


def call(rig: Rig, zone: str, on: bool) -> None:
    if on:
        rig.zones.set(zone, hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    else:
        rig.zones.set(zone, hvac_action="idle", valve_open_percent=0, on_percent=0.0)


async def run_house(rig: Rig, *, living: bool, bath: bool, outdoor: float = 5.0, **kw: Any) -> None:
    rig.outdoor = outdoor
    rig.live()
    await start_house(rig, **kw)
    call(rig, "living", living)
    call(rig, "bath", bath)
    await rig.switch(True)
    await rig.advance(60)


def written(rig: Rig, expected: float, within: float = TENTH) -> None:
    assert rig.gateway.setpoints()[-1] == pytest.approx(expected, abs=within)


def told(rig: Rig) -> dict[str, Any] | None:
    attributes = rig.state("sensor", "control_state").attributes
    present = [key for key in KEYS if key in attributes]
    if not present:
        return None
    assert present == list(KEYS), present
    return {
        "basis": attributes["water_basis"],
        "groups": sorted(attributes["water_groups"]),
        "rooms": sorted(attributes["water_rooms"]),
        "unknown": sorted(attributes["water_unknown_rooms"]),
    }


# --- the boiler's setpoint, whoever calls -------------------------------------------------------


async def test_only_the_floor_heating_the_boiler_gets_its_own_water_cooler_than_the_curve(
    rig: Rig,
) -> None:
    await run_house(rig, living=False, bath=True)
    assert CURVE.flow(5.0) > FLOOR_WATER
    written(rig, FLOOR_WATER)
    bath = rig.zones.entities["bath"]
    assert told(rig) == {"basis": "calling", "groups": ["floor"], "rooms": [bath], "unknown": []}
    assert "mixing_only" in rig.state("sensor", "control_state").attributes["reasons"]


async def test_only_the_radiators_heating_the_boiler_gets_the_main_curve(rig: Rig) -> None:
    await run_house(rig, living=True, bath=False)
    written(rig, CURVE.flow(5.0))
    living = rig.zones.entities["living"]
    assert told(rig) == {"basis": "calling", "groups": ["main"], "rooms": [living], "unknown": []}


async def test_both_heating_the_higher_water_wins(rig: Rig) -> None:
    await run_house(rig, living=True, bath=True)
    written(rig, CURVE.flow(5.0))
    told_now = told(rig)
    assert told_now is not None
    assert told_now["groups"] == ["main"]


async def test_both_heating_in_mild_weather_the_floor_s_water_is_the_higher(rig: Rig) -> None:
    await run_house(rig, living=True, bath=True, outdoor=10.0)
    assert CURVE.flow(10.0) < FLOOR_WATER
    written(rig, FLOOR_WATER)
    told_now = told(rig)
    assert told_now is not None
    assert told_now["groups"] == ["floor"]


async def test_in_frost_the_floor_s_highest_water_caps_the_boiler_whoever_calls(rig: Rig) -> None:
    assert CURVE.flow(-20.0) > FLOOR_HIGHEST
    await run_house(rig, living=True, bath=False, outdoor=-20.0)
    await rig.advance(300)
    assert max(rig.gateway.setpoints()) <= FLOOR_HIGHEST + TENTH
    written(rig, FLOOR_HIGHEST)
    call(rig, "bath", True)  # the floor joins: still the floor's highest water
    await rig.advance(300)
    assert max(rig.gateway.setpoints()) <= FLOOR_HIGHEST + TENTH


async def test_nobody_heating_the_water_waits_at_the_main_curve_and_names_nobody(rig: Rig) -> None:
    await run_house(rig, living=False, bath=False)
    assert told(rig) == {"basis": "nobody", "groups": [], "rooms": [], "unknown": []}


async def test_the_floor_s_hold_after_its_call_is_15_minutes(rig: Rig) -> None:
    await run_house(rig, living=False, bath=True, outdoor=0.0)
    written(rig, FLOOR_WATER)
    call(rig, "bath", False)
    await rig.advance(10 * 60)
    bath = rig.zones.entities["bath"]
    assert told(rig) == {"basis": "held", "groups": ["floor"], "rooms": [bath], "unknown": []}
    written(rig, FLOOR_WATER)
    await rig.advance(6 * 60)
    assert told(rig) == {"basis": "nobody", "groups": [], "rooms": [], "unknown": []}


async def test_the_floor_without_a_choice_runs_nothing_of_its_own_and_is_not_told(rig: Rig) -> None:
    """A temperature that stands in the settings switches nothing on: with the choice gone the
    house is refused (two straight circuits) and nothing is written."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    await set_up(rig, add_entry(rig, house(rig, {"water_choice": None})))
    before = len(rig.gateway.setpoints())
    with pytest.raises(ServiceValidationError) as refused:
        await rig.switch(True)
    assert refused.value.translation_key == "blocked_circuits_water_not_answered"
    assert len(rig.gateway.setpoints()) == before


# --- the blockers' texts with their circuits' names --------------------------------------------


async def test_two_unanswered_circuits_are_named_in_the_refusal(rig: Rig) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    unanswered = house(rig, {"water_choice": None}, water_choice=None)
    await set_up(rig, add_entry(rig, unanswered))
    with pytest.raises(ServiceValidationError) as refused:
        await rig.switch(True)
    assert refused.value.translation_key == "blocked_circuits_water_not_answered"
    assert refused.value.translation_placeholders is not None
    assert refused.value.translation_placeholders["circuits"] == "Radiators, Floor"


async def test_only_the_circuit_that_did_not_answer_is_named(rig: Rig) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    await set_up(rig, add_entry(rig, house(rig, {"water_choice": "warm"})))  # a word nobody knows
    with pytest.raises(ServiceValidationError) as refused:
        await rig.switch(True)
    assert refused.value.translation_key == "blocked_circuits_water_not_answered"
    assert refused.value.translation_placeholders is not None
    assert refused.value.translation_placeholders["circuits"] == "Floor"


async def test_a_floor_without_its_highest_water_is_named_alone(rig: Rig) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    await set_up(rig, add_entry(rig, house(rig, {"max_flow": None})))
    before = len(rig.gateway.setpoints())
    with pytest.raises(ServiceValidationError) as refused:
        await rig.switch(True)
    assert refused.value.translation_key == "blocked_underfloor_without_max_flow"
    assert refused.value.translation_placeholders is not None
    assert refused.value.translation_placeholders["circuits"] == "Floor"
    assert len(rig.gateway.setpoints()) == before  # nothing written to the boiler


@pytest.mark.parametrize(
    "incomplete",
    [{"water_choice": "own_curve", "water_temperature": None}, {"water_temperature": None}],
)
async def test_a_choice_without_its_numbers_is_refused_naming_the_circuit(
    rig: Rig, incomplete: dict[str, Any]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    await set_up(rig, add_entry(rig, house(rig, incomplete)))
    with pytest.raises(ServiceValidationError) as refused:
        await rig.switch(True)
    assert refused.value.translation_key == "blocked_circuit_water_incomplete"
    assert refused.value.translation_placeholders is not None
    assert refused.value.translation_placeholders["circuits"] == "Floor"


async def test_a_blocker_that_names_no_circuit_gets_a_dash_and_the_other_reasons_are_counted(
    rig: Rig,
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    found = house(rig, {"max_flow": None, "water_choice": "warm"})
    found["signals"] = {}  # no flame signal: another reason, naming no circuit
    await set_up(rig, add_entry(rig, found))
    with pytest.raises(ServiceValidationError) as refused:
        await rig.switch(True)
    placeholders = refused.value.translation_placeholders
    assert placeholders is not None
    assert int(placeholders["count"]) >= 1
    assert placeholders["circuits"] in ("-", "Floor", "Radiators, Floor")


# --- the page's view of the settings ------------------------------------------------------------


async def test_the_page_gets_each_circuit_s_choice_and_only_the_numbers_it_uses(rig: Rig) -> None:
    await start_house(rig, {"water_choice": "own_curve", "water_slope": 0.5, "water_shift": 1.0})
    view = installation_view(rig.hass, rig.entry.runtime_data)
    floor = next(c for c in view["circuits"] if c["id"] == "floor")
    assert floor["water_choice"] == "own_curve"
    assert (floor["water_slope"], floor["water_shift"]) == (0.5, 1.0)
    assert floor["water_temperature"] is None  # the choice does not use it
    assert floor["needed"] is None
    radiators = next(c for c in view["circuits"] if c["id"] == "rad")
    assert radiators["water_choice"] == "main_curve"
    assert radiators["water_slope"] is None


async def test_the_page_gets_the_floor_s_fixed_water(rig: Rig) -> None:
    await start_house(rig)
    view = installation_view(rig.hass, rig.entry.runtime_data)
    floor = next(c for c in view["circuits"] if c["id"] == "floor")
    assert floor["water_choice"] == "fixed"
    assert floor["water_temperature"] == FLOOR_WATER
    assert floor["water_slope"] is None
    assert floor["has_mixer"] is None


async def test_the_page_tells_a_stored_curve_that_was_never_chosen_as_not_chosen(rig: Rig) -> None:
    standing = {"water_choice": None, "water_slope": 0.5, "water_temperature": 40.0}
    await start_house(rig, standing, water_choice=None)
    view = installation_view(rig.hass, rig.entry.runtime_data)
    floor = next(c for c in view["circuits"] if c["id"] == "floor")
    assert floor["water_choice"] is None
    assert floor["water_slope"] is None
    assert floor["water_temperature"] is None


# --- the assistant's answers and the diagnostics ------------------------------------------------


async def test_the_assistant_names_the_circuits_whose_water_it_is_and_tells_their_settings(
    rig: Rig,
) -> None:
    from .test_llm import answer, expose, exposure

    await run_house(rig, living=False, bath=True)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    status = await answer(rig.hass, "boiler_status")
    source = status["control"]["water_source"]
    assert source["basis"] == "calling"
    assert source["circuits"] == ["Floor"]
    curve = await answer(rig.hass, "heating_curve")
    [own] = curve["own_water"]
    assert own["circuit"] == "Floor"
    assert own["follows"] == "fixed"
    assert own["fixed_water"] == FLOOR_WATER
    assert own["highest_water"] == FLOOR_HIGHEST
    assert own["excess"] is None  # no mixer, no excess
    assert curve["mixing_circuits"] == []  # not a valve the plugin runs


async def test_the_assistant_names_the_main_curve_as_such(rig: Rig) -> None:
    from .test_llm import answer, expose, exposure

    await run_house(rig, living=True, bath=False)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    source = (await answer(rig.hass, "boiler_status"))["control"]["water_source"]
    assert source["circuits"] == ["main curve"]


async def test_the_diagnostics_tell_the_circuit_s_own_water(rig: Rig) -> None:
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    await run_house(rig, living=True, bath=True)
    assert rig.entry is not None
    found = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    [own] = found["control"]["own_water"]
    assert own == {
        "group": "floor",
        "choice": "fixed",
        "fixed": FLOOR_WATER,
        "slope": None,
        "shift": None,
        "mixer": "none",
        "highest": FLOOR_HIGHEST,
        "excess_k": None,
    }


async def test_a_house_without_water_of_its_own_tells_none_of_it(rig: Rig) -> None:
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    from .test_llm import answer, expose, exposure

    plain = options(rig.zones)
    await set_up(rig, add_entry(rig, plain))
    await rig.switch(True)
    await rig.advance(60)
    assert told(rig) is None
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    assert (await answer(rig.hass, "heating_curve"))["own_water"] == []
    assert rig.entry is not None
    assert (await async_get_config_entry_diagnostics(rig.hass, rig.entry))["control"][
        "own_water"
    ] == []


# --- a circuit of other automation that answered -------------------------------------------------


def fan_house(rig: Rig, **fan: Any) -> dict[str, Any]:
    found = house(rig)
    found["circuits"][1] = {
        "id": "fan",
        "name": "Fan convector",
        "control": "separate",
        "request_entity": FAN_REQUEST,
        "needed_entity": FAN_NEED,
        "needed_temperature": 60,
        "has_mixer": "yes",
        "water_choice": "fixed",
        "water_temperature": 28.0,
        "max_flow": 55.0,
        "zones": [rig.zones.entities["bath"]],
    } | fan
    return found


def fan_states(rig: Rig, asking: str, need: str = "unavailable") -> None:
    rig.hass.states.async_set(FAN_REQUEST, asking)
    rig.hass.states.async_set(FAN_NEED, need, {"unit_of_measurement": "°C"})


async def start_fan(
    rig: Rig,
    asking: str,
    need: str = "unavailable",
    *,
    living: bool = False,
    outdoor: float = 5.0,
    **fan: Any,
) -> None:
    rig.zones.add("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    fan_states(rig, asking, need)
    rig.outdoor = outdoor
    rig.live()
    call(rig, "living", living)
    await set_up(rig, add_entry(rig, fan_house(rig, **fan)))
    await rig.switch(True)
    await rig.advance(60)


async def test_a_circuit_that_asks_gets_its_own_water_plus_its_excess_and_the_entered_need_is_gone(
    rig: Rig,
) -> None:
    await start_fan(rig, "on")
    written(rig, 28.0 + 5.0)  # not the 60 °C entered; cooler than the curve's 37.3
    assert told(rig) is not None
    assert (told(rig) or {})["groups"] == ["fan"]


async def test_the_circuit_s_need_read_from_its_entity_is_exact(rig: Rig) -> None:
    await start_fan(rig, "on", "44.5")
    written(rig, 44.5)


@pytest.mark.parametrize("need", ["unavailable", "unknown", "nan", "inf", "warm", ""])
async def test_a_need_that_cannot_be_read_counts_for_nothing_not_the_entered_one(
    rig: Rig, need: str
) -> None:
    await start_fan(rig, "on", need)
    written(rig, 28.0 + 5.0)


async def test_a_need_above_every_limit_is_cut_to_the_boiler_s_highest_water(rig: Rig) -> None:
    await start_fan(rig, "on", "90")
    assert max(rig.gateway.setpoints()) <= 70.0 + TENTH  # the plugin's own hard maximum
    assert max(rig.gateway.setpoints()) > 60.0


async def test_a_need_no_thermometer_could_show_counts_for_nothing(rig: Rig) -> None:
    """250 °C is read as no reading: the water of its own stands, not the entered 60."""
    await start_fan(rig, "on", "250")
    written(rig, 28.0 + 5.0)


async def test_a_circuit_that_does_not_ask_starts_nothing(rig: Rig) -> None:
    await start_fan(rig, "off", "44.5")
    assert rig.state("binary_sensor", "boiler_called").state == "off"


async def test_the_request_unavailable_the_circuit_does_not_ask(rig: Rig) -> None:
    await start_fan(rig, "unavailable", "44.5")
    assert rig.state("binary_sensor", "boiler_called").state == "off"


async def test_a_circuit_of_other_automation_answered_in_part_works_as_before(rig: Rig) -> None:
    """The mixer answered, the water not: "Water temperature needed" holds as ever."""
    await start_fan(rig, "on", "unavailable", water_choice=None)
    written(rig, 60.0)
    assert told(rig) is None or (told(rig) or {})["groups"] != ["fan"]


async def test_without_a_mixer_the_circuit_s_highest_water_caps_the_boiler(rig: Rig) -> None:
    """With its floor question answered (no): without it control waits, see below."""
    await start_fan(rig, "on", "90", has_mixer="no", unmixed_underfloor="no", max_flow=48.0)
    assert max(rig.gateway.setpoints()) <= 48.0 + TENTH
    written(rig, 48.0)


# W32, the owner's decisions of 2026-12-24: without a mixer, whether the circuit feeds underfloor
# loops is asked — its floor may have no room in VT —, and its highest water caps the boiler only
# where it feeds a floor or the user entered one.


async def test_a_floor_without_any_room_in_vt_never_gets_more_than_its_highest_water(
    rig: Rig,
) -> None:
    """The user says "yes": the circuit's room carries no underfloor mark, yet the boiler's water
    never passes the floor's highest water — also in frost, with the radiators calling."""
    assert CURVE.flow(-20.0) > 48.0
    await start_fan(
        rig, "on", "90", has_mixer="no", unmixed_underfloor="yes", max_flow=40.0,
        living=True, outdoor=-20.0,
    )  # fmt: skip
    await rig.advance(300)
    assert max(rig.gateway.setpoints()) <= 40.0 + TENTH
    written(rig, 40.0)
    call(rig, "living", False)  # the radiators stop: the need read, 90 °C, is cut to it too
    await rig.advance(300)
    assert max(rig.gateway.setpoints()) <= 40.0 + TENTH


async def test_a_floor_said_yes_without_its_highest_water_is_refused_and_nothing_is_written(
    rig: Rig,
) -> None:
    rig.zones.add("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    fan_states(rig, "on")
    found = fan_house(rig, has_mixer="no", unmixed_underfloor="yes", max_flow=None)
    await set_up(rig, add_entry(rig, found))
    before = len(rig.gateway.setpoints())
    with pytest.raises(ServiceValidationError) as refused:
        await rig.switch(True)
    assert refused.value.translation_key == "blocked_underfloor_without_max_flow"
    assert refused.value.translation_placeholders is not None
    assert refused.value.translation_placeholders["circuits"] == "Fan convector"
    assert len(rig.gateway.setpoints()) == before


async def test_a_stored_mixer_and_water_without_the_floors_answer_blocks_control(
    rig: Rig,
) -> None:
    """The question is new: an entry that stored the mixer's "no" and the water before it has
    none — control waits, naming the circuit, and writes nothing to the boiler."""
    rig.zones.add("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    fan_states(rig, "on")
    found = fan_house(rig, has_mixer="no", max_flow=48.0)
    await set_up(rig, add_entry(rig, found))
    before = len(rig.gateway.setpoints())
    with pytest.raises(ServiceValidationError) as refused:
        await rig.switch(True)
    assert refused.value.translation_key == "blocked_underfloor_not_answered"
    assert refused.value.translation_placeholders is not None
    assert refused.value.translation_placeholders["circuits"] == "Fan convector"
    assert len(rig.gateway.setpoints()) == before


async def test_without_a_floor_only_an_entered_highest_water_caps_the_boiler(rig: Rig) -> None:
    """ "No": the circuit sets a cap only by a value the user entered — never the 70 °C default,
    which would cap the whole house unasked. The radiators in frost get their curve's water."""
    assert 48.0 < CURVE.flow(-10.0) < 60.0
    await start_fan(
        rig, "off", "unavailable", has_mixer="no", unmixed_underfloor="no", max_flow=None,
        living=True, outdoor=-10.0,
    )  # fmt: skip
    await rig.advance(300)
    assert max(rig.gateway.setpoints()) == pytest.approx(CURVE.flow(-10.0), abs=TENTH)


async def test_without_a_floor_an_entered_highest_water_caps_the_boiler_in_frost_too(
    rig: Rig,
) -> None:
    await start_fan(
        rig, "off", "unavailable", has_mixer="no", unmixed_underfloor="no", max_flow=48.0,
        living=True, outdoor=-10.0,
    )  # fmt: skip
    await rig.advance(300)
    assert max(rig.gateway.setpoints()) <= 48.0 + TENTH
    assert max(rig.gateway.setpoints()) > 40.0


async def test_the_floor_rooms_left_on_the_main_curve_get_the_main_curves_water(rig: Rig) -> None:
    """A circuit with water of its own whose floor rooms the user left on the main curve: those
    rooms are the main curve's, though their circuit is not; the radiators' too."""
    rig.zones.add("bath", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    found = options(rig.zones)
    living, bath = rig.zones.entities["living"], rig.zones.entities["bath"]
    found["circuits"] = [
        {
            "id": "rad",
            "name": "Radiators",
            "control": "unmixed_shared",
            "unmixed_underfloor": "yes",
            "max_flow": FLOOR_HIGHEST,
            "water_choice": "fixed",
            "water_temperature": FLOOR_WATER,
            "floor_choice": "main_curve",
            "zones": [living, bath],
            "underfloor": [bath],
        },
        {
            "id": "other",
            "name": "Other",
            "control": "unmixed_shared",
            "unmixed_underfloor": "no",
            "water_choice": "main_curve",
            "zones": [],
        },
    ]
    rig.outdoor = 5.0
    rig.live()
    await set_up(rig, add_entry(rig, found))
    call(rig, "living", False)
    call(rig, "bath", True)  # only the floor rooms call
    await rig.switch(True)
    await rig.advance(60)
    written(rig, CURVE.flow(5.0))  # the main curve's 37.3 °C, not the circuit's own 33 °C
    assert (told(rig) or {})["groups"] == ["main"]
    call(rig, "bath", False)
    call(rig, "living", True)  # the circuit's other rooms: its own water, once the hold is over
    await rig.advance(40 * 60)  # the hold, then the way down to it
    written(rig, FLOOR_WATER, within=0.5)
    assert (told(rig) or {})["groups"] == ["rad"]


@pytest.mark.parametrize(
    "exposed",
    [("living", "bath"), ("bath",), ("living",), ()],
    ids=["all_exposed", "only_the_calling_room", "only_the_silent_room", "none_exposed"],
)
async def test_the_assistant_names_only_the_exposed_rooms_of_the_water_source(
    rig: Rig, exposed: tuple[str, ...]
) -> None:
    """The Boiler status tool's water source: the calling room (``rooms``) and the room VT gives
    nothing of (``rooms_without_data_from_vt``) are named only where their thermostats are
    exposed to the assistant; each other one is counted once in ``rooms_not_exposed``, a key
    that is missing where every room is exposed. Nothing exposed: both lists empty, all counted.
    A hidden room's name and entity ID are told nowhere in the answer."""
    import json

    from .test_llm import answer, expose, exposure

    await run_house(rig, living=False, bath=True)
    rig.zones.set("living", "unavailable", current_temperature=None)  # VT gives nothing of it
    await rig.advance(10 * 60)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    for zone in exposed:
        expose(rig.hass, rig.zones.entities[zone])
    status = await answer(rig.hass, "boiler_status")
    source = status["control"]["water_source"]
    assert source["basis"] == "calling"
    assert source["rooms"] == (["fake bath"] if "bath" in exposed else [])
    assert source["rooms_without_data_from_vt"] == (["fake living"] if "living" in exposed else [])
    counted = 2 - len(exposed)
    if counted:
        assert source["rooms_not_exposed"] == counted
    else:
        assert "rooms_not_exposed" not in source
    text = json.dumps(status)
    for zone in ("living", "bath"):
        if zone not in exposed:
            assert f"fake {zone}" not in text
            assert rig.zones.entities[zone] not in text


async def test_a_water_source_of_rooms_none_of_which_is_named_counts_none_where_it_has_none(
    rig: Rig,
) -> None:
    """Negative: nobody calls, nobody is silent: no room is named or counted, whatever is
    exposed, and the key of the hidden count is missing."""
    from .test_llm import answer, expose, exposure

    await run_house(rig, living=False, bath=False)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    source = (await answer(rig.hass, "boiler_status"))["control"]["water_source"]
    if source is not None:
        assert source["rooms_without_data_from_vt"] == []
        assert "rooms_not_exposed" not in source
