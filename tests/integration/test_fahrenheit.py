"""I14.13 (the owner's decision 3): Home Assistant in °F — the forms, the Boiler page's data and
the messages in Home Assistant's own unit, the stored options still in °C, and no value moved by
a save that leaves it as shown. The entities in °F are the acceptance test's
(``test_acceptance.test_a_home_assistant_in_fahrenheit``).

Each test sets Home Assistant to US customary units itself (``fahrenheit``); the round trips run
in °C too, where nothing but the unit of a difference may differ (K shown as °C)."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811
from __future__ import annotations

import inspect
from typing import Any

import probatio as vol
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import selector
from homeassistant.util.unit_system import METRIC_SYSTEM, US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler import config_flow as flow
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import BOILER_ENTITIES, FakeBoiler
from .test_config_flow import (
    create_entry,
    entities,  # noqa: F401  (a fixture)
    form_default,
    loaded_gateway,
    open_control,
    options_step,
    to_control_curve,
)
from .test_control import (  # the rig fixture comes with them
    SIGNALS,
    Rig,
    add_entry,
    issue,
    options,
    rig,  # noqa: F401
    set_up,
    start,
)
from .test_control_settings import set_control, started
from .test_websocket import connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

FLUE_GAS = BOILER_ENTITIES[Signal.FLUE_GAS]


@pytest.fixture
def fahrenheit(hass: HomeAssistant) -> None:
    hass.config.units = US_CUSTOMARY_SYSTEM


@pytest.fixture
async def settled(hass: HomeAssistant):
    """As the config flow tests: a reload a save started is let finish, and the mocked gateway
    entries are not unloaded by Home Assistant's own teardown."""
    yield
    await hass.async_block_till_done()
    for entry in hass.config_entries.async_entries():
        if entry.domain in ("mqtt", "opentherm_gw") and entry.state is ConfigEntryState.LOADED:
            entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


def number(result: dict[str, Any], key: str) -> dict[str, Any]:
    """A number field's bounds, step and unit as the form shows them."""
    for marker, field in result["data_schema"].schema.items():
        if str(marker) == key:
            config = field.config
            return {k: config.get(k) for k in ("min", "max", "step", "unit_of_measurement")}
    raise AssertionError(f"{key} is not in the form")


# --- the forms' conversion, every kind ----------------------------------------------------------


def _schema() -> vol.Schema:
    return vol.Schema(
        {
            vol.Required("water", default=22.5): flow._number(10, 50, 0.5, "°C"),
            vol.Optional("limit", description={"suggested_value": 0.5}): flow._number(
                0.5, 10, 0.5, "K"
            ),
            vol.Required("ramp", default=1.0): flow._number(0.1, 10, 0.1, "K/min"),
            vol.Required("minutes", default=5): flow._number(1, 30, 1, "min"),
            vol.Optional("empty"): flow._number(20, 90, 1, "°C"),
        }
    )


def test_a_form_in_fahrenheit_converts_each_kind_and_moves_no_value_left_as_shown() -> None:
    """A temperature as a temperature, a difference and a ramp by the scale alone, on whole °F
    where °C takes halves and on tenths where it takes tenths, the bounds inside the plugin's
    own; any other unit untouched. An answer left as shown keeps the stored value exactly; a
    changed one is stored in °C or K, to two decimals and inside the plugin's bounds."""
    schema, shown = flow.in_system_unit(_schema(), "°F")
    fields = {str(marker): (marker, field.config) for marker, field in schema.schema.items()}
    water, limit, ramp = fields["water"], fields["limit"], fields["ramp"]
    assert (water[1]["min"], water[1]["max"], water[1]["step"]) == (50.0, 122.0, 1.0)
    assert water[1]["unit_of_measurement"] == "°F"
    assert water[0].default() == 72.0  # 72.5 °F, on the form's whole degrees
    assert (limit[1]["min"], limit[1]["max"], limit[1]["unit_of_measurement"]) == (1.0, 18.0, "°F")
    assert limit[0].description["suggested_value"] == 1.0  # 0.9 °F, inside the form's bounds
    assert (ramp[1]["min"], ramp[1]["max"], ramp[1]["step"]) == (0.2, 18.0, 0.1)
    assert ramp[1]["unit_of_measurement"] == "°F/min"
    assert ramp[0].default() == 1.8
    assert fields["minutes"][1]["unit_of_measurement"] == "min"
    assert set(shown) == {"water", "limit", "ramp", "empty"}
    kept = flow.answers_in_own_units(
        {"water": 72.0, "limit": 1.0, "ramp": 1.8, "minutes": 5}, shown, "°F"
    )
    assert kept == {"water": 22.5, "limit": 0.5, "ramp": 1.0, "minutes": 5}
    changed = flow.answers_in_own_units(
        {"water": 73, "limit": 9, "ramp": 0.2, "empty": 194, "minutes": 7}, shown, "°F"
    )
    assert changed == {"water": 22.78, "limit": 5.0, "ramp": 0.11, "empty": 90.0, "minutes": 7}
    # Shown again, a value stored from °F shows as it was entered: no drift.
    again, _ = flow.in_system_unit(
        vol.Schema({vol.Required("water", default=22.78): flow._number(10, 50, 0.5, "°C")}), "°F"
    )
    assert next(iter(again.schema)).default() == 73.0


def test_a_form_in_celsius_changes_only_the_unit_of_a_difference() -> None:
    """In °C the values, bounds and steps stay; a difference shows as °C, never K; nothing is
    converted back."""
    schema, shown = flow.in_system_unit(_schema(), "°C")
    units = {str(m): f.config.get("unit_of_measurement") for m, f in schema.schema.items()}
    assert units == {
        "water": "°C",
        "limit": "°C",
        "ramp": "°C/min",
        "minutes": "min",
        "empty": "°C",
    }
    configs = {str(m): f.config for m, f in schema.schema.items()}
    assert (configs["limit"]["min"], configs["limit"]["step"]) == (0.5, 0.5)
    assert shown == {}
    answer = {"water": 22.5, "limit": 0.5}
    assert flow.answers_in_own_units(answer, shown, "°C") == answer


def test_the_breaks_bands_are_shown_in_fahrenheit() -> None:
    """I20.2: each band's ends and the crossover in °F; the row of no outdoor and the counts as
    they are; in °C nothing changes."""
    from custom_components.vtherm_smart_boiler.core.breaks import BandBreaks, BreakBands
    from custom_components.vtherm_smart_boiler.sensor import _breaks_in_system_units

    kept = BreakBands((BandBreaks(-5, rest=3), BandBreaks(None, unknown=1)), 3600.0, 4.0).to_dict()
    shown = _breaks_in_system_units(kept, "°F")
    assert shown["crossover"] == pytest.approx(39.2)
    assert [(b["low"], b["high"], b["rest"]) for b in shown["bands"]] == [
        (23.0, 32.0, 3),
        (None, None, 0),
    ]
    assert _breaks_in_system_units(kept, "°C") == kept


def test_every_form_with_a_temperature_converts_its_answers() -> None:
    """Each step whose form asks a temperature or a difference converts its answers before
    anything reads them — the boiler's panels (its maximum, the flue-gas limits, the circuits'
    too-hot alarms; I15.4), a circuit's temperatures, the hand-back value, the curve item, the
    control mode's "off" setpoint and the page's form."""
    for step in ("circuit", "control_entity", "control_curve", "mode", "page"):
        method = getattr(flow.SmartBoilerOptionsFlow, f"async_step_{step}")
        source = inspect.getsource(method)
        assert "user_input = self._own_units(user_input)" in source, step
    panels = inspect.getsource(flow.SmartBoilerOptionsFlow._async_panel)
    assert "user_input = self._own_units(user_input)" in panels
    for panel in flow.PANELS:
        method = getattr(flow.SmartBoilerOptionsFlow, f"async_step_{panel}")
        assert "self._async_panel(" in inspect.getsource(method), panel


# --- the forms in Home Assistant, end to end ----------------------------------------------------


# I22: the comfort correction's limit in °F too, where it is offered (a later re-enable).
@pytest.mark.usefixtures("fahrenheit", "settled", "comfort_correction_offered")
async def test_the_curve_item_asks_in_fahrenheit_and_stores_celsius(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The lowest water temperature and the comfort correction's limit in °F, their bounds and
    defaults too; saved in °C and K; shown again as entered; a stored value between two whole
    °F kept as it is when left as shown."""
    loaded_gateway(hass, "living_room_gw")
    entry_id = await create_entry(hass, entities, "simple", ("living",))
    result = await to_control_curve(hass, entry_id)
    assert number(result, "hard_min") == {
        "min": 50.0,
        "max": 167.0,  # 75 °C since 2026-11-30: a standard boiler's manual may ask more
        "step": 1.0,
        "unit_of_measurement": "°F",
    }
    assert number(result, "comfort_correction_max_k") == {
        "min": 1.0,
        "max": 18.0,
        "step": 1.0,
        "unit_of_measurement": "°F",
    }
    assert form_default(result, "hard_min") == 68.0  # 20 °C
    assert form_default(result, "comfort_correction_max_k") == 5.0  # 3 K is 5.4 °F
    placeholders = result["description_placeholders"]
    assert placeholders["hard_min_default"] == "68 °F"
    assert placeholders["correction_day"] == "5.4 °F"
    options_flow = hass.config_entries.options
    answer = {"hard_min": 77, "comfort_correction": True, "comfort_correction_max_k": 9}
    menu = await options_flow.async_configure(result["flow_id"], answer)
    assert menu["type"] is FlowResultType.MENU
    saved = await options_flow.async_configure(menu["flow_id"], {"next_step_id": "save"})
    assert saved["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    control = entry.options["control"]
    assert (control["hard_min"], control["comfort_correction_max_k"]) == (25.0, 5.0)

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "control": {**control, "hard_min": 22.5}}
    )
    await hass.async_block_till_done()
    menu = await options_flow.async_init(entry_id)
    result = await options_flow.async_configure(menu["flow_id"], {"next_step_id": "control_curve"})
    assert result["step_id"] == "control_curve"
    assert form_default(result, "hard_min") == 72.0  # 72.5 °F on whole degrees
    assert form_default(result, "comfort_correction_max_k") == 9.0  # as entered
    unchanged = {"hard_min": 72, "comfort_correction": True, "comfort_correction_max_k": 9}
    menu = await options_flow.async_configure(result["flow_id"], unchanged)
    await options_flow.async_configure(menu["flow_id"], {"next_step_id": "save"})
    await hass.async_block_till_done()
    control = hass.config_entries.async_get_entry(entry_id).options["control"]  # type: ignore[union-attr]
    assert (control["hard_min"], control["comfort_correction_max_k"]) == (22.5, 5.0)


@pytest.mark.usefixtures("fahrenheit", "settled")
async def test_a_circuit_maximum_is_asked_in_fahrenheit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The circuit's highest water temperature in °F — 68 to 194, whole degrees — stored in °C;
    the form names the default in °F; a value outside the form's bounds is refused by the form
    itself, in °F."""
    from homeassistant.data_entry_flow import InvalidData

    entry_id = await create_entry(hass, entities, "simple")
    options_flow = hass.config_entries.options
    menu = await options_flow.async_init(entry_id)
    result = await options_flow.async_configure(menu["flow_id"], {"next_step_id": "circuit_1"})
    assert number(result, "max_flow") == {
        "min": 68.0,
        "max": 194.0,
        "step": 1.0,
        "unit_of_measurement": "°F",
    }
    assert result["description_placeholders"]["max_flow_default"] == "158 °F"
    answer = {"control": "unmixed_shared", "unmixed_underfloor": "no"}
    with pytest.raises(InvalidData):
        await options_flow.async_configure(result["flow_id"], {**answer, "max_flow": 60})
    result = await options_flow.async_configure(result["flow_id"], {**answer, "max_flow": 140})
    if result["type"] is not FlowResultType.MENU:  # a revealed field: shown again
        result = await options_flow.async_configure(result["flow_id"], answer | {"max_flow": 140})
    await options_flow.async_configure(result["flow_id"], {"next_step_id": "save"})
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    assert entry.options["circuits"][0]["max_flow"] == 60.0


@pytest.mark.usefixtures("fahrenheit", "settled")
async def test_the_off_setpoint_and_its_texts_are_in_fahrenheit(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """On the entity path without a heating switch: the hand-back value and the "off"
    setpoint in °F — "off" by default 10 °C as 50 °F —, checked in °C: 76 °F (24.4 °C) is
    within 1 °C of a lowest water of 77 °F (25 °C) and refused, the error naming "1.8 °F"; 75 °F
    passes. All stored in °C. I15.4: "off" in the control mode's form."""
    hass.states.async_set("number.boiler_flow", "45", {"unit_of_measurement": "°C"})
    entry_id = await create_entry(hass, entities, "advanced", ("living",))
    result = await open_control(hass, entry_id)
    result = await options_step(
        hass,
        result,
        {"write_path": "entity", "topology": "virtual", "confirmed_entity": "number.boiler_flow"},
    )
    assert result["step_id"] == "control_entity"
    details = {
        "setpoint_entity": "number.boiler_flow",
        "write_type": "expiring",
        "hand_back": "value",
        "hand_back_value_effect": "own_control",
    }
    result = await options_step(hass, result, details)  # reveals the hand-back value
    assert number(result, "hand_back_value") == {
        "min": 32.0,
        "max": 194.0,
        "step": 1.0,
        "unit_of_measurement": "°F",
    }
    assert result["description_placeholders"]["zero"] == "32 °F"
    result = await options_step(hass, result, details | {"hand_back_value": 104})  # 40 °C
    result = await options_step(hass, result, {"hard_min": 77})  # 25 °C
    assert result["step_id"] == "control_behaviour"
    result = await options_step(hass, result, {})  # VT's helper, as the chain gives it
    result = await options_step(hass, result, {})  # the alarms, then saved
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    menu = await hass.config_entries.options.async_init(entry_id)
    result = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "mode"}
    )
    mode = {"control_mode": "full"}
    assert number(result, "off_setpoint") == {
        "min": 32.0,
        "max": 86.0,
        "step": 1.0,
        "unit_of_measurement": "°F",
    }
    assert form_default(result, "off_setpoint") == 50.0
    placeholders = result["description_placeholders"]
    assert placeholders["off_setpoint_default"] == "50 °F"
    result = await options_step(hass, result, mode | {"off_setpoint": 76})
    assert result["errors"] == {"off_setpoint": "off_setpoint_not_below_hard_min"}
    placeholders = result["description_placeholders"]
    assert (placeholders["off_gap"], placeholders["hand_back_gap"]) == ("1.8 °F", "0.9 °F")
    result = await options_step(hass, result, mode | {"off_setpoint": 75})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    control = entry.options["control"]
    assert (control["hand_back_value"], control["hard_min"]) == (40.0, 25.0)
    assert control["off_setpoint"] == 23.89


# --- the page -----------------------------------------------------------------------------------


async def test_the_page_offers_and_saves_in_fahrenheit(rig: Rig, hass_ws_client: Any) -> None:
    """The page's numbers in °F as the settings' form shows them — the shift a difference,
    ±27 °F in whole degrees, the ramp in °F per minute — with the value shown; a save in °F is
    stored in K, and one that sends a shown value back moves nothing."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    entry = rig.entry
    assert entry is not None
    page = (await client.ask("installation"))["result"]["curve"]["page"]
    assert page["shift"] == {"min": -27.0, "max": 27.0, "step": 1.0, "unit": "°F", "value": 0.0}
    assert page["slope"]["unit"] is None  # a ratio: the same in °F

    reply = await client.ask("curve/save", shift=9)
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options["control"]["curve"]["shift"] == 5.0
    view = (await client.ask("installation"))["result"]["curve"]
    assert view["shift"] == 5.0  # the curve's own values stay °C and K
    assert view["page"]["shift"]["value"] == 9.0

    control = entry.options["control"]
    rig.hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            "level": "advanced",
            "control": {**control, "curve": {**control["curve"], "shift": 2.37}},
        },
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    page = (await client.ask("installation"))["result"]["curve"]["page"]
    assert page["shift"]["value"] == 4.0  # 4.27 °F on whole degrees
    assert page["ramp_k_per_min"] == {
        "min": 0.2,
        "max": 18.0,
        "step": 0.1,
        "unit": "°F/min",
        "value": 1.8,
    }
    reply = await client.ask("curve/save", slope=1.1, shift=4.0, ramp_k_per_min=0.9)
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    control = entry.options["control"]
    assert control["curve"] == {"slope": 1.1, "shift": 2.37}  # left as shown: kept
    assert control["ramp_k_per_min"] == 0.5


async def test_the_page_in_celsius_shows_a_difference_in_celsius(
    rig: Rig, hass_ws_client: Any
) -> None:
    rig.hass.config.units = METRIC_SYSTEM
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    page = (await client.ask("installation"))["result"]["curve"]["page"]
    assert page["shift"] == {"min": -15.0, "max": 15.0, "step": 0.5, "unit": "°C", "value": 0.0}


# --- the messages and the alarms ----------------------------------------------------------------


async def test_the_flue_gas_message_and_its_limit_are_in_fahrenheit(rig: Rig) -> None:
    """A flue-gas sensor in °F at 221 °F (105 °C): the alarm's limit attribute and the repair
    issue name 212 °F; the plugin judged it in °C."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    rig.boiler = FakeBoiler(rig.hass, (*SIGNALS, Signal.FLUE_GAS))
    rig.hass.states.async_set(FLUE_GAS, "140", {"unit_of_measurement": "°F"})
    entry_options = options(rig.zones)
    entry_options["signals"][Signal.FLUE_GAS.value] = FLUE_GAS
    await set_up(rig, add_entry(rig, entry_options))
    await rig.advance(60)
    rig.hass.states.async_set(FLUE_GAS, "221", {"unit_of_measurement": "°F"})
    await rig.advance(6 * 60)
    found = issue(rig, "flue_gas_high")
    assert found is not None
    assert found.translation_placeholders == {"value": "221 °F", "limit": "212 °F"}
    alarm = rig.state("binary_sensor", "alarm_flue_gas_high")
    assert alarm.state == "on"
    assert alarm.attributes["limit"] == 212.0


async def test_a_refusal_names_its_degrees_in_fahrenheit(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The control action's refusal names the "off" setpoint's gap in °F."""
    from homeassistant.exceptions import ServiceValidationError

    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await started(rig)
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    monkeypatch.setattr(unit, "blockers", lambda _now: ("off_setpoint_not_below_hard_min",))
    with pytest.raises(ServiceValidationError) as raised:
        await set_control(rig, True)
    placeholders = raised.value.translation_placeholders
    assert placeholders is not None
    assert (placeholders["off_gap"], placeholders["count"]) == ("1.8 °F", "0")


async def test_the_monitors_figures_are_in_fahrenheit(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer: Any
) -> None:
    """The building's loss per °F (kW/°F, its likely range too), the diagnosis's design point in
    °F, the hot-water split per °F warmer and the hysteresis drift's limit in °F — the plugin's
    own figures, per kelvin and in °C, converted where they are shown."""
    from dataclasses import replace

    from homeassistant.helpers import issue_registry as ir

    from custom_components.vtherm_smart_boiler.const import DOMAIN
    from custom_components.vtherm_smart_boiler.core.alarms import AlarmKind
    from custom_components.vtherm_smart_boiler.core.dhw_check import check_dhw_split

    from .harness import analyse_now
    from .test_building import DAY, NOW, house_days, measured, stored
    from .test_setup import entity_id, entry_for, setup

    hass.config.units = US_CUSTOMARY_SYSTEM
    freezer.move_to(NOW)
    now = NOW.timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = stored(entry, measured={"loss_coefficient": measured(0.3, 0.6, now - DAY)})
    await setup(hass, entry)
    loss = hass.states.get(entity_id(hass, entry, "sensor", "loss_coefficient"))
    assert loss is not None
    assert loss.attributes["unit_of_measurement"] == "kW/°F"
    assert float(loss.state) == loss.attributes["measured"] == 0.167  # 0.3 kW/K
    coordinator = entry.runtime_data
    days = house_days(now - 40 * DAY, 0.35, 16.0, coordinator.settings_key, count=40)
    coordinator.daily = {
        start: replace(
            day,
            dhw_gas=1.0 + 0.1 * (10.0 - (day.outdoor_mean or 0.0)) + 0.05 * (i % 2),
            hysteresis_median=10.0 if start < now - 21 * DAY else 5.0,
            # An hour of heating burns a day with the return at 40 °C throughout.
            condensing_s=3600.0,
            condensing_basis_s=3600.0,
            return_degree_s=40.0 * 3600.0,
        )
        for i, (start, day) in enumerate(sorted(days.items()))
    }
    await analyse_now(coordinator)
    loss = hass.states.get(entity_id(hass, entry, "sensor", "loss_coefficient"))
    assert loss is not None
    assert loss.attributes["measured_range"] == pytest.approx([0.165, 0.224], abs=2e-3)
    diagnosis = hass.states.get(entity_id(hass, entry, "sensor", "verdict"))
    assert diagnosis is not None
    assert diagnosis.attributes["sizing"]["design_outdoor"] == 5.0  # −15 °C
    # The mean return beside the condensing share, in °F like every temperature it shows; 28
    # days with heating, but days kept without bands: the share of the season seen is not known,
    # so the diagnosis stays provisional.
    [good] = [r for r in diagnosis.attributes["reasons"] if r["code"] == "good_condensing"]
    assert (good["mean_return"], good["condensing_return"]) == (104.0, 131.0)  # 40 °C, 55 °C
    attributes = diagnosis.attributes
    assert (attributes["provisional"], attributes["heating_days"]) == (True, 28)
    assert (attributes["season_unseen"], attributes["season_reference"]) == (None, None)
    check = check_dhw_split(coordinator.daily.values())
    assert check is not None
    found = ir.async_get(hass).async_get_issue(DOMAIN, f"dhw_split_suspect_{entry.entry_id}")
    assert found is not None
    assert found.translation_placeholders is not None
    assert found.translation_placeholders["change"] == f"{check.slope_share * 100 / 1.8:+.1f}"
    drift = hass.states.get(entity_id(hass, entry, "binary_sensor", "alarm_hysteresis_drift"))
    assert drift is not None
    limit = coordinator.data.alarms[AlarmKind.HYSTERESIS_DRIFT].limit
    assert drift.attributes["limit"] == round(limit * 1.8, 2)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def test_a_number_selector_keeps_its_mode() -> None:
    """The form's number box stays a box in °F (its mode is kept)."""
    schema, _ = flow.in_system_unit(_schema(), "°F")
    for field in schema.schema.values():
        assert isinstance(field, selector.NumberSelector)
        assert field.config["mode"] == "box"
