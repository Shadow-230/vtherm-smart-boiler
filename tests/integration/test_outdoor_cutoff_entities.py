"""W33 (``docs/en/development/plans/plan-w33-outdoor-cutoff.md``, W33-D6, "Home Assistant layer —
entities, actions, texts"): what the user and the AI assistants see of the outdoor cut-off.

- the binary sensor "Outdoor cut-off" exists only with control and the option on, and is on only
  while control holds heating off by it;
- the Control state's attributes (the status recorded, the rest not) and the Heat call;
- ``set_control`` off while holding hands back as today, on applies the cut-off; no new action;
- diagnostics, the AI assistants' Settings and Boiler status tools, the journal's words in both
  languages, and the texts of the new keys.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler import llm as plugin_llm
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.journal import Kind
from custom_components.vtherm_smart_boiler.panel import page_texts
from custom_components.vtherm_smart_boiler.sensor import ControlStateSensor

from .cutoff_support import (
    BINARY_SENSOR,
    INVALID_ISSUE,
    JOURNAL_END,
    JOURNAL_START,
    ON_ISSUE,
    REASON,
    with_cutoff,
)
from .test_control import (  # the rig fixtures come with them
    FLOOR_ASKS,
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    set_up,
    with_circuit,
)
from .test_cutoff_journal_told import kinds_told
from .test_llm import ASSISTANT, answer, expose, exposed_rig, exposure, settings_of
from .test_outdoor_cutoff_control import control_state, lit, started, status, warm
from .test_outdoor_cutoff_paths import HAND_BACK

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

COMPONENT = Path(__file__).resolve().parents[2] / "custom_components/vtherm_smart_boiler"


def binary_sensor_id(rig: Rig) -> str | None:
    assert rig.entry is not None
    return er.async_get(rig.hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"{rig.entry.entry_id}_{BINARY_SENSOR}"
    )


# --- the binary sensor "Outdoor cut-off" --------------------------------------------------------


async def test_the_binary_sensor_is_on_only_while_control_holds_by_the_cutoff(rig: Rig) -> None:
    """Off before the day is warm and while control is not holding by the cut-off; on while it
    holds; off again when the outdoor temperature falls to the threshold less the band (19 °C)
    — and heating follows VT — and when control is switched off."""
    rig.outdoor = 15.0
    rig.live()
    await started(rig)
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "off"
    assert lit(rig.gateway.calls)  # a cold day: heating follows VT
    rig.outdoor = 25.0
    await rig.advance(3 * 3 * 3600, step=300)  # the curve's mean follows
    assert status(rig) == "holding"
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"
    rig.outdoor = 19.0
    await rig.advance(3 * 3 * 3600, step=300)
    assert status(rig) == "below"
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "off"


async def test_the_binary_sensor_is_off_with_control_switched_off(rig: Rig) -> None:
    warm(rig)
    await started(rig)
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"
    await rig.switch(False)
    await rig.advance(30)
    assert rig.state("binary_sensor", BINARY_SENSOR).state != "on"


async def test_the_binary_sensor_stays_on_with_the_helper_off(rig: Rig) -> None:
    """It says the cut-off holds and control applies it, whether or not anybody calls; the reason
    ``outdoor_cutoff`` shows only where VT calls or would (R3; W61, R18: where VT does not tell,
    while a room calls)."""
    warm(rig)
    await started(rig)
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"
    rig.zones.set_helper("off")
    await rig.advance(130)
    assert REASON in control_state(rig).attributes["reasons"]  # the room still calls
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.advance(130)
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"
    assert status(rig) == "holding"
    assert REASON not in control_state(rig).attributes["reasons"]
    assert not lit(rig.gateway.calls[-6:])
    rig.zones.set_helper("on")
    await rig.advance(30)
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"
    assert REASON in control_state(rig).attributes["reasons"]


def a_floor_run_by_other_automation(rig: Rig) -> dict[str, Any]:
    """The living room on the main circuit, plus a circuit another automation runs (a tank, say)
    that asks through an entity — off at first."""
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    floor = {
        "id": "floor",
        "control": "separate",
        "max_flow": 45,
        "request_entity": FLOOR_ASKS,
        "needed_temperature": 40,
    }
    entry_options = with_circuit(rig, {}) | {
        "zones": [{"entity_id": rig.zones.entities["living"], "circuit": "main"}]
    }
    entry_options["circuits"].append(floor)
    return entry_options


def held_in_history(rig: Rig) -> bool | None:
    """What the history's series says now: control holds heating off by the cut-off (``True``),
    does not (``False``), or it is not known (``None``)."""
    assert rig.entry is not None
    last = rig.entry.runtime_data.history.outdoor_cutoff.last
    assert last is not None
    value: bool | None = last.value
    return value


async def test_a_circuit_run_by_other_automation_asking_is_not_held_off_by_the_cutoff(
    rig: Rig,
) -> None:
    """W33-D6: the binary sensor is on "while control holds heating off by it". A circuit run by
    other automation asking still heats on top of the cut-off (R3), so then heating is not held
    off: the sensor is off, the history does not say "held", and the journal is told neither an
    end when the circuit starts asking nor a second start when it stops — the cut-off itself
    never stopped holding ("would hold": the status stays ``holding``). VT calls throughout."""
    warm(rig)
    await started(rig, a_floor_run_by_other_automation(rig))
    assert status(rig) == "holding"
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"
    assert held_in_history(rig) is True
    assert kinds_told(rig) == [JOURNAL_START]
    assert not lit(rig.gateway.calls)
    sent = len(rig.gateway.calls)

    rig.hass.states.async_set(FLOOR_ASKS, "on")
    for _ in range(3):  # the circuit keeps asking: nothing changes by the minute
        await rig.advance(60)
        state = control_state(rig)
        assert state.state == "heating"
        assert "circuit_asks" in state.attributes["reasons"]
        assert REASON not in state.attributes["reasons"]
        assert state.attributes["outdoor_cutoff"] == "holding"
        assert rig.state("binary_sensor", BINARY_SENSOR).state == "off"
        assert held_in_history(rig) is not True
        assert kinds_told(rig) == [JOURNAL_START]
    assert lit(rig.gateway.calls[sent:])  # the circuit's heat is written: CH on

    rig.hass.states.async_set(FLOOR_ASKS, "off")
    sent = len(rig.gateway.calls)
    await rig.advance(60)
    assert status(rig) == "holding"
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"
    assert held_in_history(rig) is True
    assert REASON in control_state(rig).attributes["reasons"]
    assert kinds_told(rig) == [JOURNAL_START]  # one hold: no end, no second start
    assert [v for k, v in rig.gateway.calls[sent:] if k == "ch"][-1:] == [False]
    assert not lit(rig.gateway.calls[sent:])
    await rig.advance(1800, step=60)
    assert kinds_told(rig) == [JOURNAL_START]


async def test_a_circuit_run_by_other_automation_unknown_holds_the_cutoff_as_before(
    rig: Rig,
) -> None:
    """Negative: the circuit's entity unavailable, unknown or of a word no state has asks for
    nothing (it is not "asking"): the cut-off holds, the sensor stays on, nothing is lit, the
    journal is told nothing more."""
    warm(rig)
    await started(rig, a_floor_run_by_other_automation(rig))
    sent = len(rig.gateway.calls)
    for shown in ("unavailable", "unknown", "garbage"):
        rig.hass.states.async_set(FLOOR_ASKS, shown)
        await rig.advance(60)
        assert status(rig) == "holding"
        assert rig.state("binary_sensor", BINARY_SENSOR).state == "on", shown
        assert not lit(rig.gateway.calls[sent:]), shown
        assert kinds_told(rig) == [JOURNAL_START], shown


async def test_with_vts_decision_unknown_the_binary_sensor_is_off_and_nothing_is_lit(
    rig: Rig,
) -> None:
    """R3: "decision 3" (VT's helper neither on nor off, nothing asking) comes before the
    cut-off, so control holds nothing off by it: the sensor is off whatever the status says, and
    stand-alone the usual "off" is written — the burner is never lit. Back on, the cut-off holds."""
    warm(rig)
    await started(rig, options(rig.zones, topology="gateway_standalone"))
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"
    sent = len(rig.gateway.calls)
    for shown in ("unknown", "unavailable"):
        rig.zones.set_helper(shown)
        await rig.advance(60)
        assert "vt_decision_unknown" in control_state(rig).attributes["reasons"], shown
        assert rig.state("binary_sensor", BINARY_SENSOR).state == "off", shown
        assert not lit(rig.gateway.calls[sent:]), shown
        assert REASON not in control_state(rig).attributes["reasons"], shown
        assert held_in_history(rig) is not True, shown
        rig.zones.set_helper("on")
        await rig.advance(60)
        assert rig.state("binary_sensor", BINARY_SENSOR).state == "on", shown
        assert not lit(rig.gateway.calls[sent:]), shown


@pytest.mark.parametrize("shown", ["unknown", "unavailable"])
async def test_with_vts_decision_unknown_and_a_thermostat_the_boiler_is_handed_back_not_held(
    rig: Rig, shown: str
) -> None:
    """With a thermostat on the gateway decision 3 hands the boiler to it: control holds nothing
    off by the cut-off, so the sensor is off and the history does not say "held"."""
    warm(rig)
    await started(rig, options(rig.zones, topology="gateway_with_thermostat"))
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"
    rig.zones.set_helper(shown)
    await rig.advance(60)
    state = control_state(rig)
    assert "vt_decision_unknown" in state.attributes["reasons"]
    assert state.state == "handed_back"
    assert REASON not in state.attributes["reasons"]
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "off"
    assert held_in_history(rig) is not True


async def test_without_the_option_there_is_no_binary_sensor(rig: Rig) -> None:
    """Control configured, the option switched off: the entity is not created."""
    await set_up(rig, add_current_entry(rig, with_cutoff(options(rig.zones), outdoor_cutoff=False)))
    assert binary_sensor_id(rig) is None


async def test_with_the_option_on_the_binary_sensor_exists_before_control_is_switched_on(
    rig: Rig,
) -> None:
    """Created with control and the option on, whether or not control is switched on."""
    warm(rig)
    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    assert binary_sensor_id(rig) is not None
    assert rig.state("binary_sensor", BINARY_SENSOR).state != "on"


async def test_the_binary_sensor_turns_the_heat_call_to_the_cutoffs_reason(rig: Rig) -> None:
    """Held off, the Heat call reads "off" with the reason ``outdoor_cutoff`` (VT calls), and the
    "boiler gives no heat" signal is on with the same reason, not a fault's: SmartPI's "heating
    unavailable" then counts no power (R3)."""
    warm(rig)
    await started(rig)
    called = rig.state("binary_sensor", "boiler_called")
    assert (called.state, called.attributes["call_reason"]) == ("off", REASON)
    no_heat = rig.state("binary_sensor", "no_heat")
    assert (no_heat.state, no_heat.attributes["reason"]) == ("on", REASON)


# --- the Control state's attributes -------------------------------------------------------------


async def test_the_control_state_attributes_tell_the_cutoff(rig: Rig) -> None:
    """The status, since when it holds, the threshold and the band in force."""
    warm(rig)
    await started(rig)
    attributes = control_state(rig).attributes
    assert attributes["outdoor_cutoff"] == "holding"
    assert attributes["outdoor_cutoff_since"] is not None
    assert attributes["outdoor_cutoff_threshold"] == pytest.approx(20.0)
    assert attributes["outdoor_cutoff_band"] == pytest.approx(1.0)
    assert REASON in attributes["reasons"]


async def test_the_attributes_tell_each_status_and_since_when_it_holds(rig: Rig) -> None:
    """``outdoor_cutoff_since`` is the start of the current status, whatever it is: below the
    threshold too, and a new time when the status changes."""
    rig.outdoor = 10.0
    rig.live()
    await started(rig)
    attributes = control_state(rig).attributes
    assert attributes["outdoor_cutoff"] == "below"
    below_since = attributes["outdoor_cutoff_since"]
    assert below_since is not None
    assert REASON not in attributes["reasons"]
    rig.outdoor = 25.0
    await rig.advance(3 * 3 * 3600, step=300)  # the curve's mean follows
    attributes = control_state(rig).attributes
    assert attributes["outdoor_cutoff"] == "holding"
    assert attributes["outdoor_cutoff_since"] not in (None, below_since)


async def test_the_status_is_recorded_and_the_rest_of_the_attributes_are_not() -> None:
    """The recorder keeps the status — what the history of a day needs — and leaves out what
    changes at every step or restates the settings."""
    unrecorded = ControlStateSensor._unrecorded_attributes
    assert "outdoor_cutoff" not in unrecorded
    assert {
        "outdoor_cutoff_since",
        "outdoor_cutoff_threshold",
        "outdoor_cutoff_band",
    } <= unrecorded


async def test_with_the_option_off_the_status_says_so(rig: Rig) -> None:
    warm(rig)
    await set_up(rig, add_current_entry(rig, with_cutoff(options(rig.zones), outdoor_cutoff=False)))
    await rig.switch(True)
    await rig.advance(130)
    assert control_state(rig).attributes.get("outdoor_cutoff") in (None, "off")
    assert REASON not in control_state(rig).attributes["reasons"]
    assert lit(rig.gateway.calls)


# --- set_control --------------------------------------------------------------------------------


async def test_set_control_off_while_holding_hands_back_as_today_and_on_applies_the_cutoff(
    rig: Rig,
) -> None:
    """The same service as ever, no new action: off hands the boiler back (the lowest water,
    CH on, override cleared); on again, the cut-off holds once more and never lights the burner."""
    warm(rig)
    await started(rig)
    assert status(rig) == "holding"
    await rig.switch(False)
    assert rig.gateway.calls[-3:] == HAND_BACK
    assert rig.hass.services.has_service(DOMAIN, "set_control")
    assert not rig.hass.services.has_service(DOMAIN, "set_outdoor_cutoff")
    sent = len(rig.gateway.calls)
    await rig.switch(True)
    await rig.advance(130)
    assert status(rig) == "holding"
    assert control_state(rig).state == "idle"
    assert ("ch", True) not in rig.gateway.calls[sent:]
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"


# --- diagnostics and the AI assistants -----------------------------------------------------------


async def test_diagnostics_tell_the_option_the_status_and_the_value(rig: Rig) -> None:
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    warm(rig)
    await started(rig)
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    dumped = json.dumps(result, default=str)
    assert "holding" in dumped
    assert "outdoor_cutoff" in dumped
    assert rig.zones.entities["living"] not in dumped  # redacted as before


async def test_the_settings_tool_tells_the_three_options_in_the_mode_group(rig: Rig) -> None:
    await exposed_rig(rig)
    found = await answer(rig.hass, "settings")
    settings = settings_of(found)
    switch = settings["control.outdoor_cutoff"]
    assert (switch["value"], switch["default"], switch["differs"]) == (True, True, False)
    assert switch["group"] == "mode"
    threshold = settings["control.outdoor_cutoff_temperature"]
    assert (threshold["value"], threshold["default"], threshold["unit"]) == (20.0, 20.0, "°C")
    assert threshold["group"] == "mode"
    band = settings["control.outdoor_cutoff_band"]
    assert (band["value"], band["default"], band["unit"]) == (1.0, 1.0, "°C")
    assert band["group"] == "mode"


async def test_the_settings_tool_in_fahrenheit_and_with_stored_values(rig: Rig) -> None:
    """Stored values told as the user's: in °F the threshold and, a difference, the band."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    entry = add_current_entry(
        rig,
        with_cutoff(
            options(rig.zones),
            outdoor_cutoff_temperature=25.0,
            outdoor_cutoff_band=2.0,
        ),
    )
    await set_up(rig, entry)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    found = await answer(rig.hass, "settings")
    settings = settings_of(found)
    threshold = settings["control.outdoor_cutoff_temperature"]
    assert (threshold["value"], threshold["unit"], threshold["source"]) == (77.0, "°F", "yours")
    assert threshold["differs"] is True
    band = settings["control.outdoor_cutoff_band"]
    assert band["unit"] == "°F"
    assert band["value"] == pytest.approx(3.6)


async def test_the_boiler_status_tool_tells_the_cutoff_and_its_words(rig: Rig) -> None:
    warm(rig)
    await exposed_rig(rig)
    await rig.switch(True)
    await rig.advance(130)
    control = (await answer(rig.hass, "boiler_status"))["control"]
    assert control["state"] == "idle"
    assert control["heat_call"] is False
    assert REASON in control["reasons"]
    assert len(control["reasons_text"]) == len(control["reasons"])
    told = control["reasons_text"][control["reasons"].index(REASON)]
    assert told
    assert told != REASON
    assert "{" not in told
    assert "holding" in json.dumps(control)


@pytest.mark.parametrize("language", ["en", "pl"])
@pytest.mark.parametrize("kind", [JOURNAL_START, JOURNAL_END])
async def test_the_assistants_tell_the_journals_cutoff_entries_in_words(
    rig: Rig, language: str, kind: str
) -> None:
    """An entry where holding starts or ends: words, no placeholder left; the outdoor value and
    the threshold given beside the words in Home Assistant's unit (77 °F for 25 °C, 68 °F for
    20 °C), the source with its words; a stored entry of an older version, with no threshold, is
    told too."""
    await exposed_rig(rig)
    coordinator = rig.entry.runtime_data if rig.entry else None
    assert coordinator is not None
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    ask = plugin_llm.Ask(rig.hass, coordinator, page_texts(language), "°F", ASSISTANT)
    for extra in ({"threshold": 20.0}, {}):
        stored: dict[str, Any] = {"at": 1.0, "kind": kind, "reasons": ["sensor"], "value": 25.0}
        if kind == JOURNAL_END:
            stored["cause"] = "below"
        told = plugin_llm._entry(ask, stored | extra)
        text = told["text"]
        assert text, kind
        assert text != kind
        assert "{" not in text, text
        assert told["value"] == pytest.approx(77.0), told
        if extra:
            assert told["threshold"] == pytest.approx(68.0), told
        else:
            assert "threshold" not in told
        assert told["reasons"] == ["sensor"]
        assert told["reasons_text"][0], told


def test_the_journal_has_both_cutoff_kinds() -> None:
    assert {JOURNAL_START, JOURNAL_END} <= {kind.value for kind in Kind}


# --- the texts ------------------------------------------------------------------------------------


def flat(path: str) -> dict[str, str]:
    from tests.test_translations import flatten

    return flatten(json.loads((COMPONENT / path).read_text(encoding="utf-8")))


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_new_keys_have_texts_in_both_languages(language: str) -> None:
    """The reason on the Control state, the Heat call and the no-heat signal; the binary sensor;
    the form's three fields with their words; both repair issues; the page's journal words."""
    texts = flat(f"translations/{language}.json")
    reasons = [k for k in texts if k.endswith(f".state.{REASON}")]
    assert len(reasons) >= 3, reasons  # control state, heat call (sensor and attribute), no heat
    assert any(
        k.startswith("entity.binary_sensor.") and k.endswith(f".{BINARY_SENSOR}.name")
        for k in texts
    )
    for field in ("outdoor_cutoff", "outdoor_cutoff_temperature", "outdoor_cutoff_band"):
        labels = [k for k in texts if k.endswith(f".data.{field}")]
        helpers = [k for k in texts if k.endswith(f".data_description.{field}")]
        assert labels, field
        assert helpers, field
    # The upgrade notice is fixable: its words are in the confirm step; the unusable value's are
    # a plain issue's.
    assert texts[f"issues.{ON_ISSUE}.title"].strip()
    assert texts[f"issues.{ON_ISSUE}.fix_flow.step.confirm.title"].strip()
    assert texts[f"issues.{ON_ISSUE}.fix_flow.step.confirm.description"].strip()
    assert texts[f"issues.{INVALID_ISSUE}.title"].strip()
    assert texts[f"issues.{INVALID_ISSUE}.description"].strip()
    page = flat(f"frontend/translations/{language}.json")
    for kind in (JOURNAL_START, JOURNAL_END):
        assert any(k.startswith(f"journal.{kind}") for k in page), kind
        assert all(text.strip() for k, text in page.items() if k.startswith(f"journal.{kind}"))


def test_the_upgrade_notice_names_where_the_setting_is() -> None:
    """The notice (``outdoor_cutoff_on``) tells what changed and what the user can do about it:
    its text names the cut-off, the threshold (a placeholder: 20 °C or 68 °F, filled where it is
    raised), the band, and where the setting is — the settings' link and "Control mode"."""
    for language in ("en", "pl"):
        texts = flat(f"translations/{language}.json")
        title = texts[f"issues.{ON_ISSUE}.title"]
        body = texts[f"issues.{ON_ISSUE}.fix_flow.step.confirm.description"]
        assert "{threshold}" in title, language
        assert "{threshold}" in body, language
        assert "{band}" in body, language
        assert "({settings})" in body, language
    english = flat("translations/en.json")[f"issues.{ON_ISSUE}.fix_flow.step.confirm.description"]
    assert "Control mode" in english
    title = flat("translations/en.json")[f"issues.{ON_ISSUE}.title"].lower()
    assert "cut-off" in title or "cutoff" in title
