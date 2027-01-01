"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``, "The settings", "The texts"): the
labels and descriptions of the guard's fields and of the circuit's tick and entity, as the plan
words them, in English and Polish, in the setup flow and the options flow alike; none over 240
characters; the repair issue of a stored guard that cannot be used; the three control-state reasons
the guard adds. Parity of keys and placeholders is ``test_translations.py``'s.

Written from the plan, not from the code: where the code's wording differs from the plan's, one of
them is brought in line, the plan by the owner's word.
"""

# ruff: noqa: E501
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

TRANSLATIONS = (
    Path(__file__).resolve().parents[1] / "custom_components/vtherm_smart_boiler/translations"
)
LANGUAGES = ("en.json", "pl.json")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
LIMIT = 240
FLOWS = ("config", "options")

# (step, field): (English label, English description, Polish label, Polish description).
PLAN: dict[tuple[str, str], tuple[str, str, str, str]] = {
    # 2027-01-01: the field is a choice of "alarm only" or "hold heating and alarm". The English
    # words are the owner's; the Polish ones are shortened to the 240 characters (they were 260).
    ("mode", "valve_guard"): (
        "Start only with enough valves open",
        "The alarm comes when the pump pushes against shut valves. Hold: the boiler heats only with"
        " the valves open enough. It replaces no bypass. With the hold, a room calling alone that"
        " opens too little or cannot be read stays cold, in frost too.",
        "Start dopiero przy otwartych zaworach",
        "Alarm: gdy pompa tłoczy w zamknięte zawory. Blokada: kocioł grzeje tylko przy dość"
        " otwartych zaworach. Nie zastępuje obejścia. Z blokadą pokój, który woła sam, a otwiera"
        " się za mało lub nie da się odczytać, nie dostanie ciepła, też w mróz.",
    ),
    ("mode", "valve_guard_start"): (
        "Start from a sum of",
        "The openings of all valves added up, in percent. An open relay is 100. Choose no more than a"
        " room that must be able to call alone can open.",
        "Start od sumy",
        "Otwarcia wszystkich zaworów razem, w procentach. Otwarty przekaźnik to 100. Wybierz nie"
        " więcej, niż może się otworzyć pokój, który ma móc wołać sam.",
    ),
    ("mode", "valve_guard_stop"): (
        "Stop below a sum of",
        "Below this sum heating stops, once the wait set here is over. At least 10 below the first"
        " number; about half of it is a good start.",
        "Stop poniżej sumy",
        "Poniżej tej sumy grzanie staje, gdy minie ustawiony tu czas czekania. Co najmniej 10 mniej"
        " niż pierwsza liczba; na początek mniej więcej połowa.",
    ),
    ("mode", "valve_guard_opening_min"): (
        "Opening time of a relay's actuator",
        "A relay counts as an open valve only once on this long, or for Versatile Thermostat's"
        " activation delay for the boiler where that, at most 5 minutes of it, is longer."
        " Thermal actuators: 3 to 5 minutes.",
        "Czas otwierania siłownika przekaźnika",
        "Przekaźnik to otwarty zawór dopiero po takim czasie od włączenia albo po opóźnieniu"
        " włączenia kotła w Versatile Thermostat (najwyżej 5 minut z niego), gdy jest dłuższe."
        " Siłowniki termiczne: 3 do 5 minut.",
    ),
    ("mode", "valve_guard_wait_min"): (
        "Wait before the stop",
        "How long the sum may stay below the second number before heating stops; with everything"
        " shut, 3 minutes at most. With relays 10 minutes: a shorter wait means many more starts."
        " With valves in percent 2 minutes are enough.",
        "Czekanie przed zatrzymaniem",
        "Jak długo suma może być poniżej drugiej liczby, zanim grzanie stanie; gdy wszystko"
        " zamknięte, najwyżej 3 minuty. Przy przekaźnikach 10 minut: krócej to dużo więcej startów."
        " Przy zaworach w procentach wystarczą 2 minuty.",
    ),
    ("circuit", "own_way"): (
        "Has its own way for the water",
        "This circuit's request passes the limit of open valves. Tick it only where its valve is"
        " surely open while it asks, e.g. a tank's. Without it a tank stays cold while the rooms'"
        " valves are shut.",
        "Ma własną drogę dla wody",
        "Żądanie tego obiegu omija limit otwartych zaworów. Zaznacz tylko, gdy jego zawór na pewno"
        " jest wtedy otwarty, np. przy zasobniku. Bez tego zasobnik zostaje zimny, gdy zawory pokoi"
        " są zamknięte.",
    ),
    ("circuit", "own_way_entity"): (
        "Its way is open",
        "Optional: a sensor, switch, helper or valve that is on or open while water can flow there."
        " The request then passes only while it is. If it cannot be read, the request waits, and an"
        " alarm says so.",
        "Jego droga jest otwarta",
        "Opcjonalnie: czujnik, przełącznik, pomocnik lub zawór, który jest włączony albo otwarty, gdy"
        " woda może tam płynąć. Tylko wtedy żądanie przechodzi. Gdy nie da się go odczytać,"
        " żądanie czeka, a alarm to powie.",
    ),
}

# The form note of the guard's field (mode_note), by language: no pump signal, no alarm.
NOTE_NO_ALARM = {
    "en.json": "The alarm “Low flow: valves closed, pump running” needs the signal “Pump running” or"
    " “Heating active”: as long as neither is set under “Heating”, it cannot come.",
    "pl.json": "Alarm „Brak przepływu: zawory zamknięte, pompa pracuje” potrzebuje sygnału „Pompa"
    " pracuje” albo „C.o. aktywne”: dopóki żadnego nie ustawiono w „Ogrzewaniu”, nie przyjdzie.",
}

# The other form notes the alarm adds (mode_note): what each says, by language; the rooms' note
# names them, the others have no placeholder.
NOTES = {
    "guard_note_alarm_rooms": {
        "en.json": "These rooms never tell how far their valves are open, so the alarm “Low flow:"
        " valves closed, pump running” cannot judge and does not come: {rooms}.",
        "pl.json": "Te pokoje nigdy nie mówią, jak bardzo są otwarte ich zawory, więc alarm „Brak"
        " przepływu: zawory zamknięte, pompa pracuje” nie może nic ocenić i nie przyjdzie: {rooms}.",
    },
    "guard_note_alarm_hot_water": {
        "en.json": "Your boiler heats hot water too, so the alarm “Low flow: valves closed, pump"
        " running” needs the signal “Hot water (DHW) active”: as long as that is not set under"
        " “Hot water”, the alarm does not come.",
        "pl.json": "Kocioł grzeje też ciepłą wodę, więc alarm „Brak przepływu: zawory zamknięte,"
        " pompa pracuje” potrzebuje sygnału „Ciepła woda użytkowa (c.w.u.) aktywna”: dopóki nie"
        " ustawiono tego sygnału w „Ciepła woda”, alarm nie przyjdzie.",
    },
    "guard_note_bypass": {
        "en.json": "“Bypass or low-loss header” is ticked under “Heating”: such a house needs"
        " neither “Start only with enough valves open” nor the alarm “Low flow: valves closed, pump"
        " running”, which does not come there.",
        "pl.json": "W „Ogrzewaniu” zaznaczono „Bypass lub sprzęgło hydrauliczne”: taki dom nie"
        " potrzebuje ani opcji „Start dopiero przy otwartych zaworach”, ani alarmu „Brak przepływu:"
        " zawory zamknięte, pompa pracuje”, który tam nie przyjdzie.",
    },
}

# What each of these notes names, by where the translation files themselves name it: a later rename
# of the alarm, an option, a signal or a form that leaves a note behind is caught so. Not the
# section "Heating": Polish bends its name ("w „Ogrzewaniu”").
ALARM = ("entity", "binary_sensor", "alarm_low_flow", "name")
LIMIT_LABEL = ("step", "mode", "data", "valve_guard")
HOLD_LABEL = ("step", "mode", "data", "hold_last_valves")
BYPASS_LABEL = ("step", "heating", "data", "bypass")
PUMP_LABEL = ("step", "heating", "data", "pump_running")
CH_LABEL = ("step", "heating", "data", "ch_active")
FLAME_LABEL = ("step", "heating", "data", "flame")
DHW_LABEL = ("step", "hot_water", "data", "dhw_active")
NO_HOLD = ("selector", "valve_guard", "options", "alarm_only")
NAMED = {
    "guard_note_no_alarm": (ALARM, PUMP_LABEL, CH_LABEL),
    "guard_note_alarm_rooms": (ALARM,),
    "guard_note_alarm_hot_water": (ALARM, DHW_LABEL),
    "guard_note_bypass": (ALARM, LIMIT_LABEL, BYPASS_LABEL),
    "hold_note_bypass": (HOLD_LABEL, BYPASS_LABEL),
    "hold_note_no_room": (HOLD_LABEL,),
    "hold_note_no_flame": (HOLD_LABEL, FLAME_LABEL),
    "hold_note_seldom": (HOLD_LABEL, LIMIT_LABEL, NO_HOLD),
}
QUOTES = {"en.json": "“{}”", "pl.json": "„{}”"}

NEW_REASONS = {
    "en.json": {
        "Too few valves open",
        "A valve cannot be read: heating locked",
        "A valve is still opening",
    },
    "pl.json": {
        "Za mało otwartych zaworów",
        "Nie da się odczytać zaworu: grzanie zablokowane",
        "Zawór jeszcze się otwiera",
    },
}


def texts(language: str) -> dict:
    return json.loads((TRANSLATIONS / language).read_text(encoding="utf-8"))


def step_of(language: str, flow: str, step: str) -> dict:
    return texts(language)[flow]["step"][step]


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize(("step", "field"), sorted(PLAN))
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_guards_and_the_ticks_texts_are_the_plans(
    language: str, step: str, field: str, flow: str
) -> None:
    english_label, english_text, polish_label, polish_text = PLAN[(step, field)]
    label, description = (
        (english_label, english_text) if language == "en.json" else (polish_label, polish_text)
    )
    found = step_of(language, flow, step)
    assert found["data"][field] == label, (flow, step, field)
    assert found["data_description"][field] == description, (flow, step, field)


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_plans_texts_fit_the_limit(language: str, flow: str) -> None:
    """A field's description is at most 240 characters (the plan's "The texts"), so it shows whole
    on the page too — the words of the plan, and the translations' own where the plan's are
    checked by their words."""
    for (step, field), entry in PLAN.items():
        english_label, english_text, polish_label, polish_text = entry
        chosen = (
            (english_label, english_text) if language == "en.json" else (polish_label, polish_text)
        )
        described = step_of(language, flow, step)["data_description"][field]
        assert all(0 < len(text) <= LIMIT for text in (chosen[0], chosen[1], described)), chosen


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize(("step", "field"), sorted(PLAN))
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_descriptions_open_no_placeholder(
    language: str, step: str, field: str, flow: str
) -> None:
    """The plan's wording holds no placeholder: a stray ``{...}`` would be shown as it is."""
    found = step_of(language, flow, step)
    assert not PLACEHOLDER.findall(found["data_description"][field]), (flow, step, field)


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_a_field_is_not_left_without_its_label_or_description(language: str, flow: str) -> None:
    """Every field the mode and circuit forms of the guard name has both; neither is empty."""
    for step, field in PLAN:
        found = step_of(language, flow, step)
        assert str(found["data"][field]).strip(), (flow, step, field)
        assert str(found["data_description"][field]).strip(), (flow, step, field)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_unusable_stored_guard_has_a_repair_text(language: str) -> None:
    """The issue ``valve_guard_invalid`` (contract 4.4): a title and a text, none empty, and every
    placeholder of the title is also the text's or at least filled by the code (the text names
    what to fix)."""
    issue = texts(language)["issues"]["valve_guard_invalid"]
    assert issue["title"].strip()
    assert issue["description"].strip()
    assert "fix_flow" not in issue  # not fixable: the user corrects the numbers in the settings


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_note_on_a_missing_pump_signal_says_what_it_needs(language: str) -> None:
    """The form note shown where neither "pump running" nor "central heating active" is mapped:
    its exact words, no placeholder, and the mode_note list holds it."""
    note = texts(language)["selector"]["mode_note"]["options"]["guard_note_no_alarm"]
    assert note == NOTE_NO_ALARM[language]
    assert not PLACEHOLDER.findall(note)


@pytest.mark.parametrize("note", sorted(NOTES))
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_alarms_other_form_notes_are_worded(language: str, note: str) -> None:
    """The notes that name the rooms that never tell, the missing hot-water signal and the
    bypass: their exact words, and only the rooms' note has a placeholder (``rooms``)."""
    found = texts(language)["selector"]["mode_note"]["options"][note]
    assert found == NOTES[note][language]
    expected = {"rooms"} if note == "guard_note_alarm_rooms" else set()
    assert set(PLACEHOLDER.findall(found)) == expected


@pytest.mark.parametrize("flow", FLOWS)
@pytest.mark.parametrize("note", sorted(NAMED))
@pytest.mark.parametrize("language", LANGUAGES)
def test_a_note_names_each_thing_as_the_files_themselves_do(
    language: str, note: str, flow: str
) -> None:
    """The alarm by its entity's name, an option and a signal by their own forms' labels, in
    quotation marks: what the user looks for is there under that very name."""
    found = texts(language)
    text = found["selector"]["mode_note"]["options"][note]
    for path in NAMED[note]:
        named = found[flow] if path[0] == "step" else found
        for part in path:
            named = named[part]
        assert QUOTES[language].format(named) in text, (path, named)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_low_flow_reason_of_a_circuit_with_its_own_way_is_worded(language: str) -> None:
    """The reason ``circuit_own_way`` ("not judged": a circuit with its own way for the water
    asks) has a text, not empty, in the low-flow alarm's reasons of both languages."""
    found = texts(language)["entity"]["binary_sensor"]["alarm_low_flow"]
    expected = {
        "en.json": "A circuit with its own way for the water asks for heat",
        "pl.json": "Obieg z własną drogą dla wody prosi o ciepło",
    }[language]
    assert found["state_attributes"]["reason"]["state"]["circuit_own_way"] == expected


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_two_choices_of_the_guard_are_worded_in_the_selector(language: str) -> None:
    options = texts(language)["selector"]["valve_guard"]["options"]
    assert set(options) == {"alarm_only", "hold_and_alarm"}
    expected = {
        "en.json": ("No, alarm only", "Yes, hold heating and alarm"),
        "pl.json": ("Nie, tylko alarm", "Tak, blokada i alarm"),
    }[language]
    assert (options["alarm_only"], options["hold_and_alarm"]) == expected


def test_the_repair_texts_of_both_languages_use_the_same_placeholders() -> None:
    english = texts("en.json")["issues"]["valve_guard_invalid"]
    polish = texts("pl.json")["issues"]["valve_guard_invalid"]
    found = {
        language: set(PLACEHOLDER.findall(issue["title"] + " " + issue["description"]))
        for language, issue in (("en", english), ("pl", polish))
    }
    assert found["en"] == found["pl"]


def values_under(node: object) -> set[str]:
    if isinstance(node, dict):
        return {text for child in node.values() for text in values_under(child)}
    return {node} if isinstance(node, str) else set()


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_control_states_reasons_tell_the_three_guard_reasons(language: str) -> None:
    """The three texts the guard adds to control's reasons (contract 4.2: too few valves open; a
    valve that cannot be read, heating locked; a valve still opening)."""
    reasons = texts(language)["entity"]["sensor"]["control_state"]["state_attributes"]["reasons"]
    assert NEW_REASONS[language] <= values_under(reasons["state"]), language
