"""W32, steps 7 to 9, the repair that asks which water the circuits get (the plan
``plan-w32-water-by-callers.md``: "What is built", the table of the three houses, R2, R4.4, R4.5,
"After the update"): raised for the houses the plan names and no other, one per entry, answered a
circuit at a time, never stored in part, and judged on the options as they are when the answer
comes."""

# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import (
    _report_circuit_water,
    _report_floor_limit,
    _report_floor_water,
)
from custom_components.vtherm_smart_boiler import config_flow as flow
from custom_components.vtherm_smart_boiler.config import EntryConfig
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control_config import circuit_blockers, water_answered
from custom_components.vtherm_smart_boiler.core.curve import DEFAULT_SLOPE
from custom_components.vtherm_smart_boiler.repairs import (
    CircuitWaterFlow,
    FloorLimitFlow,
    FloorWaterFlow,
    async_create_fix_flow,
    floor_limits_open,
)

from .test_config_flow import entities  # noqa: F401
from .test_config_flow_water import (
    FIXED_VALVE,
    OTHER,
    STRAIGHT,
    house,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

KEY = "circuit_water_needed"
NO_FLOOR = {"has_mixer": "no", "unmixed_underfloor": "no"}  # no mixer, and no underfloor loops
# A mixer "no" and its water stored, the floor question not answered: an entry from before it.
NO_ANSWER_FLOOR = {"has_mixer": "no", "water_choice": "main_curve", "max_flow": 45}


def entry_of(hass: HomeAssistant, options: dict[str, Any]) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    return entry


def report(hass: HomeAssistant, entry: MockConfigEntry) -> ir.IssueEntry | None:
    """The setup's check of the entry, and the issue it leaves."""
    _report_circuit_water(hass, entry, EntryConfig.from_options(entry.options))
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{KEY}_{entry.entry_id}")


async def opened(hass: HomeAssistant, entry: MockConfigEntry) -> tuple[CircuitWaterFlow, dict]:
    """The issue's fix flow, as Home Assistant creates it, at its first form."""
    flow_ = await async_create_fix_flow(
        hass, f"{KEY}_{entry.entry_id}", {"entry_id": entry.entry_id}
    )
    assert isinstance(flow_, CircuitWaterFlow)
    flow_.hass = hass
    return flow_, await flow_.async_step_init()


async def ask(flow_: CircuitWaterFlow, form: dict, answers: dict[str, Any]) -> dict[str, Any]:
    """An answer as Home Assistant takes it: the form's own fields check it first — a value out of
    its bounds, of a type or a choice it does not offer, or a field it does not ask, is refused
    there and never reaches the repair."""
    answers = form["data_schema"](answers)
    step = {"straight": flow_.async_step_straight, "other": flow_.async_step_other}[form["step_id"]]
    return await step(answers)


async def mixer_told(flow_: CircuitWaterFlow, form: dict, mixer: str) -> dict[str, Any]:
    """The other automation's first form asks the mixer only; its answer shows the water — and,
    without a mixer, whether it feeds underfloor loops (where no room of it is marked) and its
    highest water."""
    shown = await ask(flow_, form, {"has_mixer": mixer})
    assert "water_choice" in fields(shown)
    assert ("max_flow" in fields(shown)) is (mixer == "no")
    return shown


def confirms(shown: dict, step: str) -> bool:
    """Whether the step to confirm is ``step``, with its two buttons."""
    assert (shown["type"], shown["menu_options"]) == ("menu", ["save", "back"]), shown
    return bool(shown["step_id"] == step)


def options_of(entry: MockConfigEntry) -> dict[str, Any]:
    return dict(entry.options)


def circuit_of(entry: MockConfigEntry, number: int) -> dict[str, Any]:
    return dict(entry.options["circuits"][number - 1])


def fields(form: dict) -> set[str]:
    return {str(marker) for marker in form["data_schema"].schema}


def placeholder_of(form: dict, key: str) -> Any:
    marker = next(m for m in form["data_schema"].schema if str(m) == key)
    return (marker.description or {}).get("suggested_value")


# --- raised for exactly the houses the plan names --------------------------------------------


@pytest.mark.parametrize(
    ("circuits", "severity"),
    [
        ((STRAIGHT, STRAIGHT), ir.IssueSeverity.ERROR),  # control stays refused until answered
        ((STRAIGHT, STRAIGHT | {"water_choice": "main_curve"}), ir.IssueSeverity.ERROR),
        ((STRAIGHT, OTHER), ir.IssueSeverity.WARNING),  # works as before
        ((OTHER,), ir.IssueSeverity.WARNING),
        ((STRAIGHT, OTHER | {"has_mixer": "yes"}), ir.IssueSeverity.WARNING),  # the water missing
        ((STRAIGHT, OTHER | {"water_choice": "own_curve"}), ir.IssueSeverity.WARNING),  # the mixer
        ((STRAIGHT, STRAIGHT, OTHER | {"zones": []}), ir.IssueSeverity.ERROR),
        # The mixer "no" and the water stored, but not whether it feeds underfloor loops: control
        # waits for it (``underfloor_not_answered``), so the issue is an error, not a warning.
        (
            (STRAIGHT | {"water_choice": "main_curve"}, OTHER | NO_ANSWER_FLOOR),
            ir.IssueSeverity.ERROR,
        ),
    ],
)
async def test_the_repair_is_raised_for_the_houses_that_need_an_answer(
    hass: HomeAssistant, entities: dict[str, str], circuits: tuple, severity: ir.IssueSeverity
) -> None:
    entry = entry_of(hass, house(entities, *circuits))
    issue = report(hass, entry)
    assert issue is not None
    assert (issue.is_fixable, issue.severity) == (True, severity)
    assert issue.translation_key == KEY
    assert issue.data == {"entry_id": entry.entry_id}


@pytest.mark.parametrize(
    "circuits",
    [
        (STRAIGHT,),  # the only circuit: the boiler's own curve
        (STRAIGHT, FIXED_VALVE),  # one straight circuit and a fixed valve: nothing is asked
        (STRAIGHT, {"control": "mixing_valve"}),
        (STRAIGHT, {"control": "through_boiler"}),
        ({"control": "mixing_valve"}, {"control": "mixing_valve"}),
        (FIXED_VALVE, FIXED_VALVE),
        # answered: each of the two straight circuits, the other automation's mixer and water
        (STRAIGHT | {"water_choice": "main_curve"}, STRAIGHT | {"water_choice": "own_curve"}),
        (
            STRAIGHT | {"water_choice": "main_curve"},
            OTHER | NO_FLOOR | {"water_choice": "main_curve"},
        ),
        (  # a mixer: no floor question
            STRAIGHT | {"water_choice": "main_curve"},
            OTHER | {"has_mixer": "yes", "water_choice": "main_curve"},
        ),
        (  # "yes": answered, whatever is still missing of its highest water (control's blocker)
            STRAIGHT | {"water_choice": "main_curve"},
            OTHER | {"has_mixer": "no", "unmixed_underfloor": "yes", "water_choice": "own_curve"},
        ),
    ],
)
async def test_the_repair_is_not_raised_for_any_other_house(
    hass: HomeAssistant, entities: dict[str, str], circuits: tuple
) -> None:
    entry = entry_of(hass, house(entities, *circuits))
    assert report(hass, entry) is None


async def test_a_value_that_merely_stands_does_not_answer(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """A temperature, a slope or a need left in the settings is no choice: still asked."""
    stands = STRAIGHT | {"water_temperature": 40, "water_slope": 1.1}
    entry = entry_of(hass, house(entities, stands, stands))
    assert report(hass, entry) is not None


async def test_a_choice_this_version_does_not_know_does_not_answer(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    odd = STRAIGHT | {"water_choice": "lukewarm"}
    entry = entry_of(hass, house(entities, odd, odd))
    assert report(hass, entry) is not None


@pytest.mark.parametrize("case", ["monitor", "relay"])
async def test_no_repair_where_control_sets_no_water(
    hass: HomeAssistant, entities: dict[str, str], case: str
) -> None:
    """Monitoring only, or an on/off boiler through a relay: no water temperature exists."""
    kwargs = {"mode": "monitor"} if case == "monitor" else {"path": "relay"}
    entry = entry_of(hass, house(entities, STRAIGHT, STRAIGHT, OTHER | {"zones": []}, **kwargs))
    assert report(hass, entry) is None


async def test_no_repair_where_control_is_not_set_up(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, STRAIGHT, STRAIGHT)
    del options["control"]
    entry = entry_of(hass, options)
    assert report(hass, entry) is None


async def test_one_issue_per_entry_and_it_goes_with_the_last_answer(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    first = entry_of(hass, house(entities, STRAIGHT, STRAIGHT))
    second = entry_of(hass, house(entities, OTHER))
    assert report(hass, first) is not None
    assert report(hass, second) is not None
    assert report(hass, first) is not None  # reported again at the next setup: still one
    issues = [
        issue
        for (domain, issue_id), issue in ir.async_get(hass).issues.items()
        if domain == DOMAIN and issue_id.startswith(KEY)
    ]
    assert len(issues) == 2
    answered = house(
        entities,
        STRAIGHT | {"water_choice": "main_curve"},
        STRAIGHT | {"water_choice": "main_curve"},
    )
    hass.config_entries.async_update_entry(first, options=answered)
    assert report(hass, first) is None
    assert report(hass, second) is not None


async def test_the_repair_goes_with_its_entry(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    from custom_components.vtherm_smart_boiler import async_remove_entry

    entry = entry_of(hass, house(entities, STRAIGHT, STRAIGHT))
    assert report(hass, entry) is not None
    await async_remove_entry(hass, entry)
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"{KEY}_{entry.entry_id}") is None


async def test_an_issue_with_no_entry_gets_no_such_flow(hass: HomeAssistant) -> None:
    from homeassistant.components.repairs import ConfirmRepairFlow

    for data in (None, {}, {"entry_id": 5}):
        assert isinstance(await async_create_fix_flow(hass, f"{KEY}_abc", data), ConfirmRepairFlow)


# --- two straight circuits: each answered in turn ---------------------------------------------


async def test_the_form_asks_the_first_unanswered_circuit_and_then_the_next(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Each circuit on its own form, named; the choice only — with no answer suggested; a fixed
    temperature once chosen. The answer is stored by the options' save, the issue stays with the
    circuit left, and goes at the setup after the last."""
    entry = entry_of(hass, house(entities, STRAIGHT, STRAIGHT | {"name": "Upstairs"}))
    flow_, form = await opened(hass, entry)
    assert (form["type"], form["step_id"], form["errors"]) == ("form", "straight", {})
    assert fields(form) == {"water_choice"}
    assert placeholder_of(form, "water_choice") is None
    assert form["description_placeholders"]["name"] == "1"
    form = await ask(flow_, form, {"water_choice": "fixed"})  # reveals the temperature
    assert (form["step_id"], fields(form)) == ("straight", {"water_choice", "water_temperature"})
    form = await ask(flow_, form, {"water_choice": "fixed", "water_temperature": 40})
    assert (form["type"], form["step_id"]) == ("form", "straight")  # circuit 2
    assert form["description_placeholders"]["name"] == "Upstairs"
    stored = circuit_of(entry, 1)
    assert (stored["water_choice"], stored["water_temperature"]) == ("fixed", 40)
    assert report(hass, entry) is not None  # one circuit is left: still raised
    done = await ask(flow_, form, {"water_choice": "main_curve"})
    assert done["type"] == "create_entry"
    assert circuit_of(entry, 2)["water_choice"] == "main_curve"
    assert report(hass, entry) is None
    assert "circuits_water_not_answered" not in (flow.options_blockers(dict(entry.options)) or ())


async def test_a_circuit_left_in_part_is_asked_again_and_only_it(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Answered in part — the first circuit, the second left when the window is closed: what was
    answered stays; the next opening asks the one that is left."""
    entry = entry_of(hass, house(entities, STRAIGHT, STRAIGHT))
    flow_, form = await opened(hass, entry)
    form = await ask(flow_, form, {"water_choice": "own_curve"})
    assert form["step_id"] == "straight"  # the second circuit's form; the window is closed here
    assert circuit_of(entry, 1)["water_choice"] == "own_curve"
    assert "water_choice" not in circuit_of(entry, 2)
    assert report(hass, entry) is not None
    _again, form = await opened(hass, entry)
    assert form["description_placeholders"]["name"] == "2"
    assert circuit_of(entry, 1)["water_choice"] == "own_curve"  # not asked again


async def test_a_fixed_water_without_its_temperature_is_refused_and_nothing_is_stored(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, STRAIGHT, STRAIGHT)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    form = await ask(flow_, form, {"water_choice": "fixed"})
    refused = await ask(flow_, form, {"water_choice": "fixed"})
    assert refused["errors"] == {"water_temperature": "water_temperature_missing"}
    assert options_of(entry) == options


async def test_no_answer_at_all_is_refused_by_the_form(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, STRAIGHT, STRAIGHT)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    with pytest.raises(vol.Invalid):
        await ask(flow_, form, {})
    assert options_of(entry) == options


@pytest.mark.parametrize(
    ("answers"),
    [
        {"water_choice": "tepid"},
        {"water_choice": ["fixed"]},
        {"water_choice": None},
        {"water_choice": 1},
        {"water_choice": "fixed", "water_temperature": 19},
        {"water_choice": "fixed", "water_temperature": 71},
        {"water_choice": "fixed", "water_temperature": "hot"},
        # (NaN has its own test below)
        # a field of another question: not asked on this form
        {"water_choice": "own_curve", "has_mixer": "yes"},
        {"water_choice": "own_curve", "water_excess": 5},
        {"water_choice": "own_curve", "water_slope": 1.0},
    ],
)
async def test_a_wrong_or_mixed_up_answer_never_reaches_the_options(
    hass: HomeAssistant, entities: dict[str, str], answers: dict[str, Any]
) -> None:
    options = house(entities, STRAIGHT, STRAIGHT)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    form = await ask(flow_, form, {"water_choice": "fixed"})  # shows the temperature too
    try:
        result = await ask(flow_, form, answers)
        refused = bool(result.get("errors"))
    except vol.Invalid:
        refused = True
    assert refused
    assert options_of(entry) == options


# --- a circuit of other automation ------------------------------------------------------------


async def test_other_automation_is_asked_its_mixer_then_its_water(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Works as before until answered; the water is asked with the mixer; an excess is not asked
    — its first value, 5 K, holds — and an own curve starts from its rooms' slope."""
    entry = entry_of(hass, house(entities, STRAIGHT, OTHER | {"name": "Fan heater"}))
    flow_, form = await opened(hass, entry)
    assert (form["type"], form["step_id"]) == ("form", "other")
    assert fields(form) == {"has_mixer"}  # the water is asked once the mixer is answered
    assert form["description_placeholders"]["name"] == "Fan heater"
    form = await ask(flow_, form, {"has_mixer": "yes"})
    assert (form["step_id"], fields(form)) == ("other", {"has_mixer", "water_choice"})
    done = await ask(flow_, form, {"has_mixer": "yes", "water_choice": "own_curve"})
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert (stored["has_mixer"], stored["water_choice"]) == ("yes", "own_curve")
    assert stored["water_slope"] == DEFAULT_SLOPE
    assert "water_excess" not in stored
    [_, read] = EntryConfig.from_options(options_of(entry)).installation.circuits
    assert read.has_mixer is True
    assert read.water_excess in (None, 5.0)
    assert report(hass, entry) is None


async def test_a_mixer_answered_alone_is_not_an_answer(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The mixer without the water: the form still asks the circuit."""
    options = house(entities, STRAIGHT, OTHER)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    form = await ask(flow_, form, {"has_mixer": "yes"})  # asks the water, stores nothing
    assert "water_choice" in fields(form)
    assert options_of(entry) == options
    with pytest.raises(vol.Invalid):  # the water is required beside it
        await ask(flow_, form, {"has_mixer": "yes"})
    assert options_of(entry) == options


async def test_a_wrong_mixer_answer_is_refused(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, STRAIGHT, OTHER)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    for wrong in ("maybe", True, 1, None, "dont_know"):
        with pytest.raises(vol.Invalid):
            await ask(flow_, form, {"has_mixer": wrong})
    assert options_of(entry) == options


async def test_the_old_need_is_shown_and_becomes_the_fixed_temperature_on_the_yes(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R2: one value, not two. The need entered before is told in the form's text and suggested as
    the fixed temperature; the user's yes stores it as that, and the circuit's own water replaces
    it — a need that stood stays in the options, counted no more."""
    entry = entry_of(hass, house(entities, STRAIGHT, OTHER | {"needed_temperature": 50}))
    flow_, form = await opened(hass, entry)
    assert form["description_placeholders"]["needed"] == "50 °C"
    form = await mixer_told(flow_, form, "no")
    form = await ask(flow_, form, NO_FLOOR | {"water_choice": "fixed"})
    assert placeholder_of(form, "water_temperature") == 50
    done = await ask(flow_, form, NO_FLOOR | {"water_choice": "fixed", "water_temperature": 50})
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert (stored["water_choice"], stored["water_temperature"]) == ("fixed", 50)
    [_, read] = EntryConfig.from_options(options_of(entry)).installation.circuits
    assert (read.water_choice, read.water_temperature) == ("fixed", 50)
    assert water_answered(read)  # the need entered no longer counts: the circuit's water does


async def test_a_need_of_75_is_suggested_and_a_fixed_water_of_other_automation_goes_to_90(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """A fixed water of other automation takes what its need took, 20 to 90 °C: a need of 75 °C
    is told and suggested as it is, and stored as the fixed water. Above 90 or below 20 the
    form refuses it, and a choice of a curve takes none: the need stays stored, counted no
    more."""
    options = house(entities, STRAIGHT, OTHER | {"needed_temperature": 75})
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    assert form["description_placeholders"]["needed"] == "75 °C"
    shown = await mixer_told(flow_, form, "no")
    shown = await ask(flow_, shown, NO_FLOOR | {"water_choice": "fixed"})
    assert placeholder_of(shown, "water_temperature") == 75
    bounds = (
        shown["data_schema"]
        .schema[next(m for m in shown["data_schema"].schema if str(m) == "water_temperature")]
        .config
    )
    assert (bounds["min"], bounds["max"]) == (20, 90)
    for wrong in (19.5, 90.5, 150, "hot", float("nan"), float("inf"), float("-inf")):
        with pytest.raises(vol.Invalid):
            await ask(
                flow_, shown, NO_FLOOR | {"water_choice": "fixed", "water_temperature": wrong}
            )
    refused = await ask(flow_, shown, NO_FLOOR | {"water_choice": "fixed"})
    assert refused["errors"] == {"water_temperature": "water_temperature_missing"}
    assert options_of(entry) == options
    done = await ask(flow_, shown, NO_FLOOR | {"water_choice": "fixed", "water_temperature": 75})
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert (stored["water_choice"], stored["water_temperature"]) == ("fixed", 75)
    [_, read] = EntryConfig.from_options(options_of(entry)).installation.circuits
    assert water_answered(read)
    assert read.water_temperature == 75


async def test_a_curve_chosen_leaves_the_need_stored_and_counted_no_more(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, STRAIGHT, OTHER | {"needed_temperature": 75})
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    shown = await mixer_told(flow_, form, "no")
    done = await ask(flow_, shown, NO_FLOOR | {"water_choice": "own_curve"})
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert stored["water_choice"] == "own_curve"
    assert stored["needed_temperature"] == 75  # kept as entered; no value of the user's is lost
    assert "water_temperature" not in stored
    [_, read] = EntryConfig.from_options(options_of(entry)).installation.circuits
    assert water_answered(read)


async def test_a_need_read_from_an_entity_stays(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """A need read from an entity goes on as before — exact, nothing added; the answer does not
    touch the entity."""
    other = OTHER | {"request_entity": "binary_sensor.ask", "needed_entity": "sensor.need"}
    entry = entry_of(hass, house(entities, STRAIGHT, other))
    flow_, form = await opened(hass, entry)
    form = await mixer_told(flow_, form, "no")
    done = await ask(flow_, form, NO_FLOOR | {"water_choice": "own_curve"})
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert (stored["request_entity"], stored["needed_entity"]) == (
        "binary_sensor.ask",
        "sensor.need",
    )


async def test_a_floor_there_is_not_offered_the_main_curve_and_without_a_mixer_asks_its_limit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R4.4: the main curve is the radiators'; a floor behind no mixer gets its highest water
    asked — required, and told once what must protect it."""
    floor = OTHER | {"zones": [entities["bedroom"]], "underfloor": [entities["bedroom"]]}
    options = house(entities, STRAIGHT, floor)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    form = await mixer_told(flow_, form, "no")
    form = await ask(flow_, form, {"has_mixer": "no", "water_choice": "own_curve"})
    assert "max_flow" in fields(form), fields(form)
    choices = (
        form["data_schema"]
        .schema[next(m for m in form["data_schema"].schema if str(m) == "water_choice")]
        .config["options"]
    )
    assert "main_curve" not in {o["value"] if isinstance(o, dict) else o for o in choices}
    answers = {"has_mixer": "no", "water_choice": "own_curve"}
    refused = await ask(flow_, form, answers)  # the highest water left empty
    assert refused["errors"] == {"max_flow": "max_flow_needed_for_underfloor"}
    assert options_of(entry) == options
    told = await ask(flow_, form, answers | {"max_flow": 45})
    assert confirms(told, "confirm_floor")  # a step of its own, nothing stored before "save"
    assert options_of(entry) == options
    done = await flow_.async_step_save()
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert (stored["max_flow"], stored["water_choice"]) == (45, "own_curve")
    assert stored["max_flow_alarm"] == 50  # the too-hot alarm goes with a highest water entered
    assert report(hass, entry) is None


async def test_a_floor_behind_a_mixer_is_not_asked_its_limit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    floor = OTHER | {"zones": [entities["bedroom"]], "underfloor": [entities["bedroom"]]}
    entry = entry_of(hass, house(entities, STRAIGHT, floor))
    flow_, form = await opened(hass, entry)
    form = await mixer_told(flow_, form, "yes")
    assert "max_flow" not in fields(form)
    answers = {"has_mixer": "yes", "water_choice": "own_curve"}
    told = await ask(flow_, form, answers)  # R4.3: said in every new layout with a floor
    assert confirms(told, "confirm_floor_mixed")  # its mixer sets the water: no degrees named
    done = await flow_.async_step_save()
    assert done["type"] == "create_entry"
    assert "max_flow" not in circuit_of(entry, 2)


async def test_a_hot_floor_is_warned_of_once_and_confirmable_here_too(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R4.6: above 55 °C, a step to confirm and no refusal, one with the floor's own; the value
    confirmed is kept with the circuit, so the settings' form does not ask it again."""
    floor = OTHER | {"zones": [entities["bedroom"]], "underfloor": [entities["bedroom"]]}
    entry = entry_of(hass, house(entities, STRAIGHT, floor))
    flow_, form = await opened(hass, entry)
    answers = {"has_mixer": "no", "water_choice": "own_curve", "max_flow": 60}
    form = await mixer_told(flow_, form, "no")
    told = await ask(flow_, form, answers | {"max_flow": 45})
    assert confirms(told, "confirm_floor")
    form = await flow_.async_step_back()
    told = await ask(flow_, form, answers)
    assert confirms(told, "confirm_both")
    assert told["description_placeholders"]["maximum"] == "60 °C"
    assert "max_flow" not in circuit_of(entry, 2)
    done = await flow_.async_step_save()
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert (stored["max_flow"], stored["max_flow_confirmed"]) == (60, 60)


# --- other automation without a mixer: does it feed underfloor loops? --------------------------
# (W32, the owner's decisions of 2026-12-24: its floor may have no room in VT, so no mark can say.)


def choices_of(form: dict, key: str) -> set[str]:
    marker = next(m for m in form["data_schema"].schema if str(m) == key)
    options = form["data_schema"].schema[marker].config["options"]
    return {o["value"] if isinstance(o, dict) else o for o in options}


async def test_the_floor_question_comes_with_the_mixers_no_and_not_with_a_yes(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry = entry_of(hass, house(entities, STRAIGHT, OTHER))
    flow_, form = await opened(hass, entry)
    assert fields(form) == {"has_mixer"}  # the mixer first
    no = await ask(flow_, form, {"has_mixer": "no"})
    assert fields(no) == {"has_mixer", "unmixed_underfloor", "water_choice", "max_flow"}
    assert choices_of(no, "unmixed_underfloor") == {"yes", "no"}  # "I don't know" is not offered
    assert placeholder_of(no, "unmixed_underfloor") is None  # no answer is suggested
    flow_, form = await opened(hass, entry)
    yes = await ask(flow_, form, {"has_mixer": "yes"})
    assert fields(yes) == {"has_mixer", "water_choice"}  # a mixer takes its own water: no floor
    floor = OTHER | {"zones": [entities["bedroom"]], "underfloor": [entities["bedroom"]]}
    marked = entry_of(hass, house(entities, STRAIGHT, floor))
    flow_, form = await opened(hass, marked)
    no = await ask(flow_, form, {"has_mixer": "no"})
    assert "unmixed_underfloor" not in fields(no)  # a room marked underfloor says it already
    assert "max_flow" in fields(no)


@pytest.mark.parametrize("wrong", [None, "", "maybe", "dont_know", True, 1, ["yes"]])
async def test_the_floor_question_left_out_or_answered_wrongly_is_refused(
    hass: HomeAssistant, entities: dict[str, str], wrong: Any
) -> None:
    options = house(entities, STRAIGHT, OTHER)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    form = await mixer_told(flow_, form, "no")
    answers = {"has_mixer": "no", "water_choice": "own_curve"}
    with pytest.raises(vol.Invalid):  # left out: the form's own field is required
        await ask(flow_, form, answers)
    with pytest.raises(vol.Invalid):
        await ask(flow_, form, answers | {"unmixed_underfloor": wrong})
    assert options_of(entry) == options


async def test_a_yes_needs_water_of_its_own_and_the_highest_water_and_the_curve_starts_at_half(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R4.4: its floor is the radiators' no more: not the main curve, and its highest water —
    which caps the boiler — is required; the curve it chooses starts at the floors' slope, 0.5,
    whatever else the circuit feeds."""
    options = house(entities, STRAIGHT, OTHER)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    form = await mixer_told(flow_, form, "no")
    yes = {"has_mixer": "no", "unmixed_underfloor": "yes"}
    main = await ask(flow_, form, yes | {"water_choice": "main_curve", "max_flow": 45})
    assert main["errors"] == {"water_choice": "floor_needs_own_water"}
    assert choices_of(main, "water_choice") == {"own_curve", "fixed"}  # not offered any more
    assert options_of(entry) == options
    form = main
    uncapped = await ask(flow_, form, yes | {"water_choice": "own_curve"})
    assert uncapped["errors"] == {"max_flow": "max_flow_needed_for_underfloor"}
    assert options_of(entry) == options
    answers = yes | {"water_choice": "own_curve", "max_flow": 45}
    told = await ask(flow_, uncapped, answers)
    assert confirms(told, "confirm_floor")
    assert options_of(entry) == options
    done = await flow_.async_step_save()
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert (stored["unmixed_underfloor"], stored["water_choice"]) == ("yes", "own_curve")
    assert (stored["water_slope"], stored["max_flow"]) == (0.5, 45)
    assert report(hass, entry) is None
    [_, read] = EntryConfig.from_options(options_of(entry)).installation.circuits
    assert water_answered(read)
    assert circuit_blockers(EntryConfig.from_options(options_of(entry)).installation) == {}


async def test_a_no_answers_without_a_highest_water_and_one_entered_is_kept_with_its_alarm(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """ "No": the field of the highest water is there all the same — it caps the boiler's water for
    the house — and may stay empty. Entered, it is stored with its too-hot alarm, emptied again it
    takes the alarm with it."""
    entry = entry_of(hass, house(entities, STRAIGHT, OTHER))
    flow_, form = await opened(hass, entry)
    form = await mixer_told(flow_, form, "no")
    assert "max_flow" in fields(form)
    done = await ask(flow_, form, NO_FLOOR | {"water_choice": "main_curve"})
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert (stored["unmixed_underfloor"], "max_flow" in stored) == ("no", False)
    assert "max_flow_alarm" not in stored
    # Another house: entered.
    capped = entry_of(hass, house(entities, STRAIGHT, OTHER))
    flow_, form = await opened(hass, capped)
    form = await mixer_told(flow_, form, "no")
    done = await ask(flow_, form, NO_FLOOR | {"water_choice": "main_curve", "max_flow": 48})
    assert done["type"] == "create_entry"
    stored = circuit_of(capped, 2)
    assert (stored["max_flow"], stored["max_flow_alarm"]) == (48, 53)


async def test_the_stored_mixer_and_water_without_the_floors_answer_are_asked_it(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """An entry from before the question: control waits (an error issue), and the repair asks the
    floor question, showing what is stored; the answer "no" lifts the wait."""
    entry = entry_of(
        hass, house(entities, STRAIGHT | {"water_choice": "main_curve"}, OTHER | NO_ANSWER_FLOOR)
    )
    issue = report(hass, entry)
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.ERROR
    assert circuit_blockers(EntryConfig.from_options(entry.options).installation) == {
        "underfloor_not_answered": ("c2",)
    }
    flow_, form = await opened(hass, entry)
    assert (form["type"], form["step_id"]) == ("form", "other")
    assert "unmixed_underfloor" in fields(form)
    assert placeholder_of(form, "max_flow") == 45  # what is stored is shown
    done = await ask(flow_, form, NO_FLOOR | {"water_choice": "main_curve", "max_flow": 45})
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert (stored["unmixed_underfloor"], stored["max_flow"]) == ("no", 45)
    assert report(hass, entry) is None
    assert circuit_blockers(EntryConfig.from_options(entry.options).installation) == {}


async def test_a_steep_slope_stored_is_kept_and_never_told_of_when_the_repair_makes_it_a_floor(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The form's warning of a floor that keeps a steep curve is the options form's only: here the
    answer "yes" asks the floor's own-water confirmation and no more, and the slope stays."""
    steep = OTHER | NO_ANSWER_FLOOR | {"water_choice": "own_curve", "water_slope": 1.2}
    entry = entry_of(hass, house(entities, STRAIGHT | {"water_choice": "main_curve"}, steep))
    flow_, form = await opened(hass, entry)
    assert form["step_id"] == "other"
    answers = {"has_mixer": "no", "unmixed_underfloor": "yes", "water_choice": "own_curve"}
    told = await ask(flow_, form, answers | {"max_flow": 45})
    assert confirms(told, "confirm_floor")  # its own step, no unknown one
    assert (await flow_.async_step_save())["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert (stored["unmixed_underfloor"], stored["water_choice"]) == ("yes", "own_curve")
    assert (stored["water_slope"], stored["max_flow"]) == (1.2, 45)  # the answer is not lost
    assert report(hass, entry) is None


async def test_the_floors_confirmation_names_the_water_it_gets_and_back_confirms_nothing(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """It names the lowest water in force — the stored one, else the default — and the highest
    entered. "Back" shows the form with the answers kept, and the next answer is asked to be
    confirmed again, with its own highest water."""
    entry = entry_of(hass, house(entities, STRAIGHT, OTHER))
    flow_, form = await opened(hass, entry)
    form = await mixer_told(flow_, form, "no")
    yes = {"has_mixer": "no", "unmixed_underfloor": "yes", "max_flow": 45}
    told = await ask(flow_, form, yes | {"water_choice": "own_curve"})
    assert confirms(told, "confirm_floor")
    assert told["description_placeholders"]["maximum"] == "45 °C"
    lowest = told["description_placeholders"]["lowest_water"]
    assert lowest != "—"
    assert lowest.endswith("°C")
    assert float(lowest.removesuffix(" °C")) > 0  # the number in force, not a dash
    form = await flow_.async_step_back()
    assert (form["step_id"], form["errors"]) == ("other", {})
    kept = {key: placeholder_of(form, key) for key in fields(form)}
    assert kept == yes | {"water_choice": "own_curve"}
    again = await ask(flow_, form, yes | {"water_choice": "own_curve", "max_flow": 44})
    assert confirms(again, "confirm_floor")
    assert again["description_placeholders"]["maximum"] == "44 °C"
    assert "max_flow" not in circuit_of(entry, 2)
    assert (await flow_.async_step_save())["type"] == "create_entry"
    assert circuit_of(entry, 2)["max_flow"] == 44
    # Another house: another choice of water after "back".
    other = entry_of(hass, house(entities, STRAIGHT, OTHER))
    flow_, form = await opened(hass, other)
    form = await mixer_told(flow_, form, "no")
    told = await ask(flow_, form, yes | {"water_choice": "own_curve"})
    assert confirms(told, "confirm_floor")
    form = await flow_.async_step_back()
    changed = await ask(flow_, form, yes | {"water_choice": "fixed"})
    assert changed["errors"] == {}  # the choice reveals the temperature: asked next
    assert "water_temperature" in fields(changed)
    fixed = await ask(flow_, changed, yes | {"water_choice": "fixed", "water_temperature": 40})
    assert confirms(fixed, "confirm_floor")
    done = await flow_.async_step_save()
    assert done["type"] == "create_entry"


async def test_an_answer_for_another_kind_goes_with_the_kind_or_the_mixer_meanwhile(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """A floor answer, or water numbers, stored for what the circuit no longer is, must not stay
    to block control with no question left: a stored "yes" and its curve go when the repair
    answers a mixer — the answers it asks no more with this mixer."""
    left = OTHER | {"unmixed_underfloor": "yes", "water_slope": 0.5, "max_flow": 45}
    entry = entry_of(hass, house(entities, STRAIGHT, left))
    flow_, form = await opened(hass, entry)
    form = await mixer_told(flow_, form, "yes")
    assert "unmixed_underfloor" not in fields(form)
    form = await ask(flow_, form, {"has_mixer": "yes", "water_choice": "fixed"})
    done = await ask(
        flow_, form, {"has_mixer": "yes", "water_choice": "fixed", "water_temperature": 55}
    )
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert "unmixed_underfloor" not in stored  # asked no more with a mixer
    assert (stored["has_mixer"], stored["water_temperature"]) == ("yes", 55)
    installation = EntryConfig.from_options(options_of(entry)).installation
    assert circuit_blockers(installation) == {}


# --- a floor on a straight circuit: its underfloor question and its highest water --------------


async def test_the_second_straight_circuit_without_its_highest_water_is_asked_it(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """R4.5: today only the first circuit's limit is checked; here the second one's too — a floor
    is refused without its highest water, and told what it needs."""
    bare = {"control": "unmixed_shared"}
    options = house(entities, STRAIGHT | {"water_choice": "main_curve"}, bare)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    assert "unmixed_underfloor" in fields(form)
    form = await ask(flow_, form, {"water_choice": "main_curve", "unmixed_underfloor": "yes"})
    assert "max_flow" in fields(form)
    refused = await ask(flow_, form, {"water_choice": "main_curve", "unmixed_underfloor": "yes"})
    assert refused["errors"] == {"max_flow": "max_flow_needed_for_underfloor"}
    assert options_of(entry) == options
    done = await ask(
        flow_, form, {"water_choice": "main_curve", "unmixed_underfloor": "yes", "max_flow": 45}
    )
    assert done["type"] == "create_entry"
    assert circuit_of(entry, 2)["max_flow"] == 45


# --- opened twice, changed meanwhile, gone, busy ---------------------------------------------


async def test_opened_twice_the_second_answer_is_judged_on_the_options_as_they_are_then(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Two windows, the same circuit: the first answers it; the second, which still shows it,
    stores nothing over it and goes on to the circuit that is left."""
    entry = entry_of(hass, house(entities, STRAIGHT, STRAIGHT))
    first, form_a = await opened(hass, entry)
    second, form_b = await opened(hass, entry)
    await ask(first, form_a, {"water_choice": "own_curve"})
    assert circuit_of(entry, 1)["water_choice"] == "own_curve"
    after = await ask(second, form_b, {"water_choice": "fixed"})
    assert after["step_id"] == "straight"
    assert after["description_placeholders"]["name"] == "2"  # asked about the one that is left
    assert circuit_of(entry, 1)["water_choice"] == "own_curve"  # not written over
    assert "water_temperature" not in circuit_of(entry, 1)


async def test_both_windows_answering_the_last_circuit_leave_one_answer(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry = entry_of(hass, house(entities, STRAIGHT | {"water_choice": "main_curve"}, STRAIGHT))
    first, form_a = await opened(hass, entry)
    second, form_b = await opened(hass, entry)
    done = await ask(first, form_a, {"water_choice": "own_curve"})
    assert done["type"] == "create_entry"
    late = await ask(second, form_b, {"water_choice": "fixed"})
    assert late["type"] == "create_entry"  # nothing is left to ask
    stored = circuit_of(entry, 2)
    assert stored["water_choice"] == "own_curve"
    assert "water_temperature" not in stored


async def test_a_circuit_removed_meanwhile_is_dropped(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, STRAIGHT, STRAIGHT, STRAIGHT)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    assert form["description_placeholders"]["name"] == "1"
    fewer = {**options, "circuits": [options["circuits"][1], options["circuits"][2]]}
    hass.config_entries.async_update_entry(entry, options=fewer)  # circuit 1 removed
    after = await ask(flow_, form, {"water_choice": "own_curve"})
    assert after["step_id"] == "straight"
    assert after["description_placeholders"]["name"] == "1"  # the former second, now first
    assert all("water_choice" not in circuit for circuit in entry.options["circuits"])


async def test_the_circuit_asked_about_removed_with_one_straight_left_ends_the_repair(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """One straight circuit is the boiler's own curve: nothing is left to ask."""
    options = house(entities, STRAIGHT, STRAIGHT)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    hass.config_entries.async_update_entry(
        entry, options={**options, "circuits": [options["circuits"][1]]}
    )
    done = await ask(flow_, form, {"water_choice": "own_curve"})
    assert done["type"] == "create_entry"
    assert "water_choice" not in circuit_of(entry, 1)


@pytest.mark.parametrize(
    "now",
    [
        {"control": "mixing_valve"},
        {"control": "passive_fixed", "fixed_temperature": 40},
        {"control": "through_boiler"},
    ],
)
async def test_a_circuit_whose_kind_changed_meanwhile_is_not_answered(
    hass: HomeAssistant, entities: dict[str, str], now: dict[str, Any]
) -> None:
    options = house(entities, STRAIGHT, STRAIGHT)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    changed = [{**options["circuits"][0], **now}, options["circuits"][1]]
    hass.config_entries.async_update_entry(entry, options={**options, "circuits": changed})
    after = await ask(flow_, form, {"water_choice": "own_curve"})
    assert after["type"] == "create_entry"  # one straight circuit is left: the boiler's curve
    assert "water_choice" not in circuit_of(entry, 1)
    assert "water_choice" not in circuit_of(entry, 2)


async def test_a_circuit_that_became_other_automation_meanwhile_gets_its_own_question(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, STRAIGHT, STRAIGHT, STRAIGHT)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    changed = [{**options["circuits"][0], **OTHER}, *options["circuits"][1:]]
    hass.config_entries.async_update_entry(entry, options={**options, "circuits": changed})
    after = await ask(flow_, form, {"water_choice": "own_curve"})
    assert after["step_id"] == "other"  # the mixer first
    assert "water_choice" not in circuit_of(entry, 1)


async def test_the_entry_gone_aborts_without_a_trace(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry = entry_of(hass, house(entities, STRAIGHT, STRAIGHT))
    flow_, _form = await opened(hass, entry)
    await hass.config_entries.async_remove(entry.entry_id)
    for result in (
        await flow_.async_step_straight({"water_choice": "own_curve"}),
        await flow_.async_step_init(),
    ):
        assert (result["type"], result["reason"]) == ("abort", "not_running")
    lost = CircuitWaterFlow("missing")
    lost.hass = hass
    assert (await lost.async_step_other({}))["reason"] == "not_running"


async def test_an_entry_being_set_up_again_keeps_the_answers_and_stores_nothing(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The save of the circuit before reloads the entry: an answer stored then would be written
    and not followed. The form asks again with a message; the answers stay on it."""
    options = house(entities, STRAIGHT, STRAIGHT)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    entry.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    busy = await ask(flow_, form, {"water_choice": "own_curve"})
    assert busy["errors"] == {"base": "entry_busy"}
    assert options_of(entry) == options
    entry.mock_state(hass, ConfigEntryState.LOADED)
    done = await ask(flow_, busy, {"water_choice": "own_curve"})
    assert done["step_id"] == "straight"
    assert circuit_of(entry, 1)["water_choice"] == "own_curve"


NOT_FINITE = [float("nan"), float("inf"), float("-inf"), "nan", "inf", "-inf"]


@pytest.mark.parametrize("value", NOT_FINITE)
async def test_a_number_that_is_not_finite_is_never_stored_by_the_straight_form(
    hass: HomeAssistant, entities: dict[str, str], value: Any
) -> None:
    """Home Assistant's number box takes NaN, neither below its lowest nor above its highest: it
    is refused here — a NaN in the options would make the whole entry unreadable ("invalid
    circuit") and stop the plugin."""
    options = house(entities, STRAIGHT, STRAIGHT)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    form = await ask(flow_, form, {"water_choice": "fixed"})
    with pytest.raises(vol.Invalid):
        await ask(flow_, form, {"water_choice": "fixed", "water_temperature": value})
    assert options_of(entry) == options
    EntryConfig.from_options(options_of(entry))  # still readable


@pytest.mark.parametrize("key", ["water_temperature", "max_flow"])
@pytest.mark.parametrize("value", NOT_FINITE)
async def test_a_number_that_is_not_finite_is_never_stored_by_the_other_automations_form(
    hass: HomeAssistant, entities: dict[str, str], key: str, value: Any
) -> None:
    options = house(entities, STRAIGHT, OTHER)
    entry = entry_of(hass, options)
    flow_, form = await opened(hass, entry)
    form = await mixer_told(flow_, form, "no")
    form = await ask(flow_, form, NO_FLOOR | {"water_choice": "fixed"})
    answers = NO_FLOOR | {"water_choice": "fixed", "water_temperature": 40, "max_flow": 45}
    with pytest.raises(vol.Invalid):
        await ask(flow_, form, answers | {key: value})
    assert options_of(entry) == options
    EntryConfig.from_options(options_of(entry))


# --- Fahrenheit ------------------------------------------------------------------------------


async def test_the_temperatures_are_asked_and_stored_in_the_users_unit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The fixed water in °F with the bounds converted — 104 °F is stored as 40 °C —, and the
    floor's highest water too; a value out of the bounds in °F is refused by the form."""
    hass.config.units = US_CUSTOMARY_SYSTEM
    floor = OTHER | {"zones": [entities["bedroom"]], "underfloor": [entities["bedroom"]]}
    entry = entry_of(hass, house(entities, STRAIGHT, floor))
    flow_, form = await opened(hass, entry)
    answers = {"has_mixer": "no", "water_choice": "fixed"}
    form = await mixer_told(flow_, form, "no")
    form = await ask(flow_, form, answers)
    told = await ask(flow_, form, answers | {"water_temperature": 104, "max_flow": 113})
    assert confirms(told, "confirm_floor")
    assert told["description_placeholders"]["maximum"] == "113 °F"
    form = await flow_.async_step_back()
    number = next(m for m in form["data_schema"].schema if str(m) == "water_temperature")
    config = form["data_schema"].schema[number].config
    # Other automation's fixed water goes to 90 °C, 194 °F (the need's own bound).
    assert (config["min"], config["max"], config["unit_of_measurement"]) == (68, 194, "°F")
    with pytest.raises(vol.Invalid):
        await ask(flow_, form, answers | {"water_temperature": 60, "max_flow": 113})
    await ask(flow_, form, answers | {"water_temperature": 104, "max_flow": 113})
    assert (await flow_.async_step_save())["type"] == "create_entry"
    stored = circuit_of(entry, 2)
    assert stored["water_temperature"] == pytest.approx(40.0)
    assert stored["max_flow"] == pytest.approx(45.0)


# --- a floor that shares a straight circuit with radiators, its water never chosen ------------
# (the owner, 2026-12-26: "I got no alarm that it has to be set".)

FLOOR_KEY = "floor_water_choice"


def shared_floor(entities: dict[str, str], **more: Any) -> dict[str, Any]:
    floor = {"underfloor": [entities["living"]], "unmixed_underfloor": "yes", "max_flow": 45}
    return STRAIGHT | floor | {"zones": []} | more


def floor_issue(hass: HomeAssistant, entry: MockConfigEntry) -> ir.IssueEntry | None:
    _report_floor_water(hass, entry, EntryConfig.from_options(entry.options))
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{FLOOR_KEY}_{entry.entry_id}")


async def floor_opened(hass: HomeAssistant, entry: MockConfigEntry) -> tuple[FloorWaterFlow, dict]:
    flow_ = await async_create_fix_flow(
        hass, f"{FLOOR_KEY}_{entry.entry_id}", {"entry_id": entry.entry_id}
    )
    assert isinstance(flow_, FloorWaterFlow)
    flow_.hass = hass
    return flow_, await flow_.async_step_init()


async def test_a_floors_water_is_asked_once_and_the_main_curve_ends_it_too(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry = entry_of(hass, house(entities, shared_floor(entities)))
    config = EntryConfig.from_options(entry.options)
    assert circuit_blockers(config.installation) == {}  # control goes on meanwhile
    issue = floor_issue(hass, entry)
    assert issue is not None
    assert (issue.severity, issue.is_fixable) == (ir.IssueSeverity.WARNING, True)
    assert report(hass, entry) is None  # the other question is not this house's
    flow_, form = await floor_opened(hass, entry)
    assert (form["step_id"], fields(form)) == ("floor", {"floor_choice"})
    # "Leave as it is" comes first and is chosen already: one press ends the question.
    assert placeholder_of(form, "floor_choice") == "main_curve"
    [choice] = form["data_schema"].schema.values()
    assert choice.config["options"][0] == "main_curve"
    assert choice.config["translation_key"] == "floor_water_choice"
    done = await flow_.async_step_floor(form["data_schema"]({"floor_choice": "main_curve"}))
    assert done["type"] == "create_entry"
    assert circuit_of(entry, 1)["floor_choice"] == "main_curve"
    assert floor_issue(hass, entry) is None


async def test_a_floors_fixed_water_is_asked_its_temperature_then_warned_of_once(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry = entry_of(hass, house(entities, shared_floor(entities)))
    before = options_of(entry)
    flow_, form = await floor_opened(hass, entry)
    form = await flow_.async_step_floor(form["data_schema"]({"floor_choice": "fixed"}))
    assert fields(form) == {"floor_choice", "floor_temperature"}
    refused = await flow_.async_step_floor(form["data_schema"]({"floor_choice": "fixed"}))
    assert refused["errors"] == {"floor_temperature": "water_temperature_missing"}
    for wrong in (float("nan"), 5, 200, "warm"):
        with pytest.raises(vol.Invalid):
            form["data_schema"]({"floor_choice": "fixed", "floor_temperature": wrong})
    with pytest.raises(vol.Invalid):
        form["data_schema"]({"floor_choice": "lukewarm"})
    answers = {"floor_choice": "fixed", "floor_temperature": 32}
    told = await flow_.async_step_floor(form["data_schema"](answers))
    assert confirms(told, "confirm_floor")
    assert options_of(entry) == before
    done = await flow_.async_step_save()
    assert done["type"] == "create_entry"
    stored = circuit_of(entry, 1)
    assert (stored["floor_choice"], stored["floor_temperature"]) == ("fixed", 32)
    assert floor_issue(hass, entry) is None


async def test_a_floors_own_curve_starts_from_the_floors_slope(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry = entry_of(hass, house(entities, shared_floor(entities)))
    flow_, form = await floor_opened(hass, entry)
    answers = {"floor_choice": "own_curve"}
    told = await flow_.async_step_floor(form["data_schema"](answers))
    assert confirms(told, "confirm_floor")
    await flow_.async_step_save()
    assert circuit_of(entry, 1)["floor_slope"] == 0.5


async def test_a_floors_water_is_not_asked_where_there_is_nothing_to_choose(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    both = [entities["living"], entities["bedroom"]]
    for circuit in (
        shared_floor(entities, underfloor=[]),  # no floor
        shared_floor(entities, underfloor=both),  # nothing but the floor: the curve is its own
        shared_floor(entities, floor_choice="own_curve", floor_slope=0.5),  # chosen
        shared_floor(entities, floor_choice="main_curve"),
        OTHER | {"underfloor": [entities["living"]]},  # of another kind
    ):
        assert floor_issue(hass, entry_of(hass, house(entities, circuit))) is None, circuit
    watched = entry_of(hass, house(entities, shared_floor(entities), mode="monitor"))
    assert floor_issue(hass, watched) is None  # nothing sets the water


async def test_an_ignored_question_stays_ignored_while_the_rooms_are_not_known(
    hass: HomeAssistant, entities: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """At a start VT has not handed its rooms over: the issue is neither raised nor taken away, so
    one the user ignored does not come back."""
    from custom_components.vtherm_smart_boiler import vtherm_link

    entry = entry_of(hass, house(entities, shared_floor(entities)))
    assert floor_issue(hass, entry) is not None
    issue_id = f"{FLOOR_KEY}_{entry.entry_id}"
    ir.async_ignore_issue(hass, DOMAIN, issue_id, True)
    with monkeypatch.context() as patched:
        patched.setattr(vtherm_link, "rooms", lambda _hass: [])
        kept = floor_issue(hass, entry)
        assert kept is not None
        assert kept.dismissed_version is not None
        fresh = entry_of(hass, house(entities, shared_floor(entities)))
        assert floor_issue(hass, fresh) is None
    again = floor_issue(hass, entry)
    assert again is not None
    assert again.dismissed_version is not None


async def test_the_question_goes_once_there_is_nothing_left_to_choose(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The other room marked underfloor too: the circuit's curve is the floor's own."""
    entry = entry_of(hass, house(entities, shared_floor(entities)))
    assert floor_issue(hass, entry) is not None
    both = [entities["living"], entities["bedroom"]]
    options = house(entities, shared_floor(entities, underfloor=both))
    hass.config_entries.async_update_entry(entry, options=options)
    assert floor_issue(hass, entry) is None


async def test_the_floors_question_goes_with_its_entry(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    from custom_components.vtherm_smart_boiler import async_remove_entry

    entry = entry_of(hass, house(entities, shared_floor(entities)))
    assert floor_issue(hass, entry) is not None
    await async_remove_entry(hass, entry)
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"{FLOOR_KEY}_{entry.entry_id}") is None


async def test_an_answer_is_kept_though_vt_reloads_its_rooms_meanwhile(
    hass: HomeAssistant, entities: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from custom_components.vtherm_smart_boiler import vtherm_link

    entry = entry_of(hass, house(entities, shared_floor(entities)))
    flow_, form = await floor_opened(hass, entry)
    monkeypatch.setattr(vtherm_link, "rooms", lambda _hass: [])
    answers = {"floor_choice": "own_curve"}
    told = await flow_.async_step_floor(form["data_schema"](answers))
    assert confirms(told, "confirm_floor")
    assert (await flow_.async_step_save())["type"] == "create_entry"
    stored = circuit_of(entry, 1)
    assert (stored["floor_choice"], stored["floor_slope"]) == ("own_curve", 0.5)
    other = entry_of(hass, house(entities, shared_floor(entities)))
    _flow, form = await floor_opened(hass, other)  # opened without a room known: asked all the same
    assert form["type"] == "form"


async def test_the_circuits_question_does_not_warn_of_a_need_it_does_not_ask(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    floor = OTHER | {"zones": [entities["bedroom"]], "underfloor": [entities["bedroom"]]}
    needing = floor | {"request_entity": "input_boolean.asks", "needed_entity": "sensor.needs"}
    entry = entry_of(hass, house(entities, STRAIGHT, needing))
    flow_, form = await opened(hass, entry)
    form = await mixer_told(flow_, form, "yes")
    told = await ask(flow_, form, {"has_mixer": "yes", "water_choice": "own_curve"})
    assert confirms(told, "confirm_floor_mixed")
    done = await flow_.async_step_save()
    assert done["type"] == "create_entry"


async def test_the_floors_question_comes_with_a_real_setup_and_stays_ignored(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Raised as the entry runs, not only by the check itself; ignored, it stays so through a
    reload that finds no room yet, and once VT hands them over."""
    entry = entry_of(hass, house(entities, shared_floor(entities)))
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = ir.async_get(hass)
    issue_id = f"{FLOOR_KEY}_{entry.entry_id}"
    assert registry.async_get_issue(DOMAIN, issue_id) is not None
    ir.async_ignore_issue(hass, DOMAIN, issue_id, True)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    kept = registry.async_get_issue(DOMAIN, issue_id)
    assert kept is not None
    assert kept.dismissed_version is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_the_main_curve_beside_a_high_limit_is_confirmed_and_keeps_every_other_value(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry = entry_of(hass, house(entities, shared_floor(entities, max_flow=60)))
    before = circuit_of(entry, 1)
    flow_, form = await floor_opened(hass, entry)
    assert fields(form) == {"floor_choice", "max_flow"}
    answers = {"floor_choice": "main_curve", "max_flow": 60}
    told = await flow_.async_step_floor(form["data_schema"](answers))
    assert confirms(told, "confirm_limit")
    assert told["description_placeholders"]["maximum"] == "60 °C"
    assert told["description_placeholders"]["guide"].endswith("#410-circuits-and-zones")
    assert circuit_of(entry, 1) == before
    assert (await flow_.async_step_save())["type"] == "create_entry"
    added = {"floor_choice": "main_curve", "max_flow_confirmed": 60}
    stored = circuit_of(entry, 1)
    assert {key: stored[key] for key in before} == before
    assert {k: v for k, v in stored.items() if k not in before and "alarm" not in k} == added
    assert limit_issue(hass, entry) is None


@pytest.mark.parametrize(
    ("maximum", "step"),
    [
        (45, "confirm_floor"),
        (45.5, "confirm_floor_high"),
        (55, "confirm_floor_high"),
        (55.5, "confirm_both"),
        (70, "confirm_both"),
    ],
)
async def test_a_floors_own_water_names_a_high_limit_though_confirmed_before(
    hass: HomeAssistant, entities: dict[str, str], maximum: float, step: str
) -> None:
    """The limit is not asked for again, but the step says it is high; the main curve, which
    changes nothing, is saved at once."""
    circuit = shared_floor(entities, max_flow=maximum, max_flow_confirmed=maximum)
    entry = entry_of(hass, house(entities, circuit))
    before = options_of(entry)
    flow_, form = await floor_opened(hass, entry)
    assert fields(form) == {"floor_choice"}
    told = await flow_.async_step_floor(form["data_schema"]({"floor_choice": "own_curve"}))
    assert confirms(told, step)
    named = told["description_placeholders"]
    assert (named["advised_max"], named["hot_floor"]) == ("45 °C", "55 °C")
    assert options_of(entry) == before
    assert (await flow_.async_step_save())["type"] == "create_entry"
    assert circuit_of(entry, 1)["max_flow"] == maximum
    kept = entry_of(hass, house(entities, circuit))
    flow_, form = await floor_opened(hass, kept)
    done = await flow_.async_step_floor(form["data_schema"]({"floor_choice": "main_curve"}))
    assert done["type"] == "create_entry"


async def test_a_floor_on_a_circuit_with_water_of_its_own_is_not_told_the_main_curve_is_no_change(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """There the floor gets its circuit's own water today: the main curve would change it, so it
    is neither called "leave as it is" nor chosen beforehand."""
    own = {"water_choice": "own_curve", "water_slope": 0.8}
    entry = entry_of(hass, house(entities, shared_floor(entities, **own)))
    assert floor_issue(hass, entry) is not None
    flow_, form = await floor_opened(hass, entry)
    assert form["step_id"] == "floor_own"
    assert placeholder_of(form, "floor_choice") is None
    [choice] = form["data_schema"].schema.values()
    assert choice.config["translation_key"] == "water_choice"
    done = await flow_.async_step_floor_own(form["data_schema"]({"floor_choice": "main_curve"}))
    assert done["type"] == "create_entry"
    assert circuit_of(entry, 1)["floor_choice"] == "main_curve"


@pytest.mark.parametrize("button", ["save", "back", "again"])
@pytest.mark.parametrize("meanwhile", ["answered", "removed", "gone"])
async def test_a_confirmation_come_too_late_writes_nothing(
    hass: HomeAssistant, entities: dict[str, str], button: str, meanwhile: str
) -> None:
    entry = entry_of(hass, house(entities, shared_floor(entities)))
    flow_, form = await floor_opened(hass, entry)
    await flow_.async_step_floor(form["data_schema"]({"floor_choice": "own_curve"}))
    if meanwhile == "gone":
        await hass.config_entries.async_remove(entry.entry_id)
    else:
        circuit = shared_floor(entities, floor_choice="main_curve")
        now = house(entities, circuit if meanwhile == "answered" else STRAIGHT)
        hass.config_entries.async_update_entry(entry, options=now)
    before = options_of(entry)
    step = {
        "save": flow_.async_step_save,
        "back": flow_.async_step_back,
        "again": flow_.async_step_confirm_floor,
    }[button]
    result = await step()
    assert result["type"] == ("abort" if meanwhile == "gone" else "create_entry")
    assert options_of(entry) == before


async def test_a_confirmation_while_the_entry_is_set_up_again_keeps_the_answers(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """Busy: nothing is stored, the form comes back with a message; sent again, what was
    confirmed is not asked again."""
    entry = entry_of(hass, house(entities, shared_floor(entities)))
    before = options_of(entry)
    flow_, form = await floor_opened(hass, entry)
    answers = {"floor_choice": "own_curve"}
    await flow_.async_step_floor(form["data_schema"](answers))
    assert confirms(await flow_.async_step_confirm_floor({}), "confirm_floor")  # no button pressed
    entry.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    busy = await flow_.async_step_save()
    assert (busy["step_id"], busy["errors"]) == ("floor", {"base": "entry_busy"})
    assert placeholder_of(busy, "floor_choice") == "own_curve"
    assert options_of(entry) == before
    entry.mock_state(hass, ConfigEntryState.LOADED)
    done = await flow_.async_step_floor(busy["data_schema"](answers))
    assert done["type"] == "create_entry"


# --- a floor's highest water above 55 °C, never confirmed ---------------------------------------
# (the owner, 2026-12-27: one question about an old limit, for a floor alone too.)

LIMIT_KEY = "floor_limit_high"


def lone_floor(entities: dict[str, str], maximum: Any = 60, **more: Any) -> dict[str, Any]:
    both = [entities["living"], entities["bedroom"]]
    return shared_floor(entities, underfloor=both, max_flow=maximum) | more


def limit_issue(hass: HomeAssistant, entry: MockConfigEntry) -> ir.IssueEntry | None:
    _report_floor_limit(hass, entry, EntryConfig.from_options(entry.options))
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{LIMIT_KEY}_{entry.entry_id}")


async def limit_opened(hass: HomeAssistant, entry: MockConfigEntry) -> tuple[FloorLimitFlow, dict]:
    flow_ = await async_create_fix_flow(
        hass, f"{LIMIT_KEY}_{entry.entry_id}", {"entry_id": entry.entry_id}
    )
    assert isinstance(flow_, FloorLimitFlow)
    flow_.hass = hass
    return flow_, await flow_.async_step_init()


async def test_an_old_high_limit_of_a_floor_alone_is_asked_and_kept(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry = entry_of(hass, house(entities, lone_floor(entities)))
    before = circuit_of(entry, 1)
    issue = limit_issue(hass, entry)
    assert issue is not None
    assert (issue.severity, issue.is_fixable) == (ir.IssueSeverity.WARNING, True)
    assert issue.translation_placeholders == {"maximum": "60 °C"}
    assert floor_issue(hass, entry) is None
    assert circuit_blockers(EntryConfig.from_options(entry.options).installation) == {}
    flow_, asked = await limit_opened(hass, entry)
    assert (asked["step_id"], asked["menu_options"]) == ("limit", ["keep", "change"])
    assert asked["description_placeholders"]["maximum"] == "60 °C"
    assert (await flow_.async_step_limit({}))["step_id"] == "limit"  # no button pressed
    assert circuit_of(entry, 1) == before
    assert (await flow_.async_step_keep())["type"] == "create_entry"
    assert circuit_of(entry, 1) == before | {"max_flow_confirmed": 60}  # nothing else changes
    assert limit_issue(hass, entry) is None


@pytest.mark.parametrize(
    "circuit",
    [
        {"max_flow": 55},
        {"max_flow_confirmed": 60},
        {"underfloor": [], "unmixed_underfloor": "no"},  # no floor
    ],
)
async def test_no_limit_is_asked_about_where_none_is_high_or_open(
    hass: HomeAssistant, entities: dict[str, str], circuit: dict[str, Any]
) -> None:
    entry = entry_of(hass, house(entities, lone_floor(entities) | circuit))
    assert limit_issue(hass, entry) is None


@pytest.mark.parametrize("kwargs", [{"mode": "monitor"}, {"path": "relay"}])
async def test_no_limit_is_asked_about_where_the_plugin_sets_no_water(
    hass: HomeAssistant, entities: dict[str, str], kwargs: dict[str, str]
) -> None:
    entry = entry_of(hass, house(entities, lone_floor(entities), **kwargs))
    assert limit_issue(hass, entry) is None


async def test_the_limit_waits_for_the_question_that_asks_it_too(
    hass: HomeAssistant, entities: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """One question at a time: a floor sharing its circuit is asked its limit beside its water,
    and two straight circuits beside theirs. With no room known it may be either: not raised."""
    from custom_components.vtherm_smart_boiler import vtherm_link

    shared = entry_of(hass, house(entities, shared_floor(entities, max_flow=60)))
    assert floor_issue(hass, shared) is not None
    assert limit_issue(hass, shared) is None
    two = entry_of(hass, house(entities, lone_floor(entities), STRAIGHT))
    assert report(hass, two) is not None
    assert limit_issue(hass, two) is None
    monkeypatch.setattr(vtherm_link, "rooms", lambda _hass: [])
    assert limit_issue(hass, entry_of(hass, house(entities, lone_floor(entities)))) is None


async def test_an_ignored_limit_stays_ignored_and_one_taken_over_goes(
    hass: HomeAssistant, entities: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from custom_components.vtherm_smart_boiler import vtherm_link

    entry = entry_of(hass, house(entities, lone_floor(entities)))
    assert limit_issue(hass, entry) is not None
    ir.async_ignore_issue(hass, DOMAIN, f"{LIMIT_KEY}_{entry.entry_id}", True)
    with monkeypatch.context() as patched:
        patched.setattr(vtherm_link, "rooms", lambda _hass: [])
        assert limit_issue(hass, entry) is not None
    kept = limit_issue(hass, entry)
    assert kept is not None
    assert kept.dismissed_version is not None
    # Another house: the floor shares its circuit now, whose own question asks the limit too.
    other = entry_of(hass, house(entities, lone_floor(entities)))
    assert limit_issue(hass, other) is not None
    now = house(entities, shared_floor(entities, max_flow=60))
    hass.config_entries.async_update_entry(other, options=now)
    assert limit_issue(hass, other) is None


async def test_a_limit_is_changed_with_its_alarm_and_nothing_else(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    entry = entry_of(hass, house(entities, lone_floor(entities, max_flow_alarm=62)))
    before = options_of(entry)
    flow_, _asked = await limit_opened(hass, entry)
    form = await flow_.async_step_change()
    assert (form["step_id"], fields(form)) == ("change", {"max_flow"})
    assert placeholder_of(form, "max_flow") == 60
    for wrong in (float("nan"), float("inf"), -5, 200, "warm"):
        with pytest.raises(vol.Invalid):
            form["data_schema"]({"max_flow": wrong})
    empty = await flow_.async_step_change({})
    assert empty["errors"] == {"max_flow": "max_flow_needed_for_underfloor"}
    form = await flow_.async_step_change(form["data_schema"]({"max_flow": 65}))
    assert confirms(form, "confirm_limit")
    assert form["description_placeholders"]["maximum"] == "65 °C"
    form = await flow_.async_step_back()
    assert (form["step_id"], placeholder_of(form, "max_flow")) == ("change", 65)
    assert options_of(entry) == before
    done = await flow_.async_step_change(form["data_schema"]({"max_flow": 45}))
    assert done["type"] == "create_entry"
    circuit = before["circuits"][0]
    stored = circuit_of(entry, 1)
    alarm_min = stored["max_flow_alarm_min"]
    assert stored == circuit | {"max_flow": 45, "max_flow_alarm_min": alarm_min}
    assert limit_issue(hass, entry) is None


async def test_a_limit_control_could_not_run_with_is_refused(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, lone_floor(entities))
    options["control"] = options["control"] | {"hard_min": 40}
    entry = entry_of(hass, options)
    flow_, _asked = await limit_opened(hass, entry)
    form = await flow_.async_step_change()
    refused = await flow_.async_step_change(form["data_schema"]({"max_flow": 35}))
    assert refused["errors"] == {"max_flow": "hard_min_above_max"}
    assert options_of(entry) == options


async def test_a_limit_kept_too_late_or_while_busy_writes_nothing(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    options = house(entities, lone_floor(entities))
    entry = entry_of(hass, options)
    flow_, _asked = await limit_opened(hass, entry)
    entry.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    busy = await flow_.async_step_keep()
    assert (busy["type"], busy["reason"]) == ("abort", "entry_busy")
    assert options_of(entry) == options
    entry.mock_state(hass, ConfigEntryState.LOADED)
    # Raised elsewhere meanwhile: the new value is not the one the question named.
    higher = house(entities, lone_floor(entities, 65))
    hass.config_entries.async_update_entry(entry, options=higher)
    again = await flow_.async_step_keep()
    assert (again["step_id"], again["description_placeholders"]["maximum"]) == ("limit", "65 °C")
    assert options_of(entry) == higher
    lowered = house(entities, lone_floor(entities, 45))
    hass.config_entries.async_update_entry(entry, options=lowered)
    assert (await flow_.async_step_keep())["type"] == "create_entry"
    assert options_of(entry) == lowered


async def test_two_high_limits_are_asked_one_after_another_in_the_users_unit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """A mixing valve the plugin runs as well: its floor gets water up to its highest."""
    hass.config.units = US_CUSTOMARY_SYSTEM
    floors = [
        lone_floor(entities, zones=[entities["living"]], underfloor=[entities["living"]]),
        {
            "control": "mixing_valve",
            "zones": [entities["bedroom"]],
            "underfloor": [entities["bedroom"]],
            "max_flow": 65,
        },
    ]
    entry = entry_of(hass, house(entities, *floors))
    assert floor_limits_open(entry.options) == ["c1", "c2"]
    issue = limit_issue(hass, entry)
    assert issue is not None
    assert issue.translation_placeholders == {"maximum": "140 °F"}
    flow_, _asked = await limit_opened(hass, entry)
    second = await flow_.async_step_keep()
    assert second["description_placeholders"]["maximum"] == "149 °F"
    assert (await flow_.async_step_keep())["type"] == "create_entry"
    assert [c["max_flow_confirmed"] for c in entry.options["circuits"]] == [60, 65]


async def test_the_limits_question_comes_with_a_real_setup_and_goes_with_its_entry(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    from custom_components.vtherm_smart_boiler import async_remove_entry

    entry = entry_of(hass, house(entities, lone_floor(entities)))
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    issue_id = f"{LIMIT_KEY}_{entry.entry_id}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await async_remove_entry(hass, entry)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_every_step_shown_can_be_answered_through_home_assistant(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The dialog's own path: Home Assistant's flow manager opens the repair, takes the form, then
    the button of the confirmation, and drops the issue at the end."""
    from homeassistant.components.repairs.const import DOMAIN as REPAIRS
    from homeassistant.setup import async_setup_component

    entry = entry_of(hass, house(entities, shared_floor(entities)))
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert await async_setup_component(hass, REPAIRS, {})
    await hass.async_block_till_done()
    issue_id = f"{FLOOR_KEY}_{entry.entry_id}"
    manager = hass.data[REPAIRS]["flow_manager"]
    form = await manager.async_init(DOMAIN, data={"issue_id": issue_id})
    assert form["step_id"] == "floor"
    told = await manager.async_configure(form["flow_id"], {"floor_choice": "own_curve"})
    assert confirms(told, "confirm_floor")
    form = await manager.async_configure(form["flow_id"], {"next_step_id": "back"})
    assert form["step_id"] == "floor"
    await manager.async_configure(form["flow_id"], {"floor_choice": "own_curve"})
    done = await manager.async_configure(form["flow_id"], {"next_step_id": "save"})
    assert done["type"] == "create_entry"
    await hass.async_block_till_done()
    assert circuit_of(entry, 1)["floor_choice"] == "own_curve"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
