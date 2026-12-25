"""W34 through Home Assistant: the early values of the heat loss and the heating threshold (shown
only), the reset that can be undone, who may press the four buttons, the journal's record of it and
what leaves with it.

Written from the plan (``plan-w34-measured-values.md``) and the contract, not from the code. The
rule every test holds to: nothing here changes control — no command to the boiler, no option, no
parameter of the parameter set; the early values travel apart from it, and the diagnosis, the
parameters and the degree-days are the same with and without them.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import asyncio
import json
import logging
import math
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from homeassistant.auth.const import GROUP_ID_ADMIN, GROUP_ID_USER
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError, Unauthorized, UnknownUser
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant.common import MockConfigEntry, MockUser

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.daily import DaySummary
from custom_components.vtherm_smart_boiler.core.journal import Kind
from custom_components.vtherm_smart_boiler.core.parameters import ParameterKey, Source
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import FakeBoiler, analyse_now
from .test_building import house_days, measured, measured_value, press, stored
from .test_control import START, Rig, options, ran_before, rig  # noqa: F401
from .test_setup import entity_id, entry_for, setup
from .test_websocket import Client

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DAY = 86400.0
HOUR = 3600.0
NOW = datetime(2026, 2, 1, tzinfo=UTC)
LOSS = ParameterKey.LOSS_COEFFICIENT
THRESHOLD = ParameterKey.HEATING_THRESHOLD
BUTTONS = (
    ("reset_loss_coefficient", LOSS, False),
    ("reset_heating_threshold", THRESHOLD, False),
    ("restore_loss_coefficient", LOSS, True),
    ("restore_heating_threshold", THRESHOLD, True),
)


def days_at(
    first: float, loss: float, threshold: float, settings: str, outdoors: list[float]
) -> dict[float, DaySummary]:
    """Whole days of a house with ``loss`` (kW/K) and ``threshold`` (°C), one for each outdoor
    mean given, from ``first`` on, as the plugin keeps them."""
    days: dict[float, DaySummary] = {}
    for index, outdoor in enumerate(outdoors):
        start = first + index * DAY
        days[start] = DaySummary(
            start, start + DAY, DAY, 10, 10, 0, HOUR, 10 * HOUR, 0.0, 0.0, None, None,
            outdoor_mean=outdoor, heat_kwh=24 * loss * (threshold - outdoor), settings=settings,
            outdoor_s=((round(outdoor), DAY),),
        )  # fmt: skip
    return days


def spread(count: int) -> list[float]:
    """``count`` outdoor means spread evenly over −5…+10 °C."""
    return [-5.0 + 15.0 * i / (count - 1) for i in range(count)]


async def running(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    clock: datetime = NOW,
    **data: Any,
) -> tuple[MockConfigEntry, Any]:
    """A monitor-only entry, set up at ``clock`` (``NOW``) over a store holding ``data`` (if
    any)."""
    freezer.move_to(clock)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    if data:
        hass_storage[f"{DOMAIN}.{entry.entry_id}"] = stored(entry, **data)
    await setup(hass, entry)
    return entry, entry.runtime_data


def sensor(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> Any:
    found = hass.states.get(entity_id(hass, entry, "sensor", key))
    assert found is not None
    return found


def building_entries(coordinator: Any) -> list[Any]:
    return [
        e
        for e in coordinator.journal.entries
        if e.kind in (Kind.BUILDING_RESET, Kind.BUILDING_RESTORED)
    ]


async def refresh(hass: HomeAssistant, coordinator: Any) -> None:
    """The analysis a reset or an undo starts, done, and one more of the test's own."""
    await hass.async_block_till_done(wait_background_tasks=True)
    await analyse_now(coordinator)
    await hass.async_block_till_done()


async def pressed(
    hass: HomeAssistant, entry: MockConfigEntry, key: str, user_id: str | None = None
) -> None:
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": entity_id(hass, entry, "button", key)},
        blocking=True,
        context=Context(user_id=user_id),
    )
    await hass.async_block_till_done()


# --- the early values ---------------------------------------------------------------------------


async def test_the_loss_is_unknown_at_two_heating_days_early_at_three_and_measured_once_it_counts(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """The plan's states: under 3 heating days the loss is ``unknown`` with its progress; from the
    third an early value (source ``early``) with its accuracy in whole per cent and its range, the
    progress beside it; once a value counts, today's figures and no progress."""
    entry, coordinator = await running(hass, hass_storage, freezer)
    key = coordinator.settings_key
    first = NOW.timestamp() - 30 * DAY
    coordinator.daily = days_at(first, 0.25, 15.0, key, [-5.0, 10.0])
    await analyse_now(coordinator)
    loss = sensor(hass, entry, "loss_coefficient")
    assert loss.state == "unknown"
    assert loss.attributes["heating_days"] == 2
    assert loss.attributes["heating_days_needed"] == 21
    assert loss.attributes["outdoor_spread"] == 15.0
    assert loss.attributes["outdoor_spread_needed"] == 8.0
    assert loss.attributes["waits_for"] == "days"
    assert loss.attributes.get("source") != "early"
    threshold = sensor(hass, entry, "heating_threshold")
    assert float(threshold.state) == 15.0
    assert threshold.attributes["source"] == "default"
    assert threshold.attributes["heating_days"] == 2
    assert threshold.attributes["early"] is None

    coordinator.daily = days_at(first, 0.25, 15.0, key, [-5.0, 2.5, 10.0])
    await analyse_now(coordinator)
    loss = sensor(hass, entry, "loss_coefficient")
    assert loss.attributes["source"] == "early"
    assert 0.1 < float(loss.state) < 0.5  # the days' own heat loss, with the range around it
    assert loss.attributes["heating_days"] == 3
    assert loss.attributes["waits_for"] == "days"
    accuracy = loss.attributes["accuracy"]
    assert isinstance(accuracy, int)
    assert 15 <= accuracy < 100  # never narrower than ±15 %, never ±100 % or wider
    low, high = loss.attributes["likely_range"]
    assert low < float(loss.state) < high
    assert loss.attributes["measured"] is None  # nothing measured: the early value is no estimate
    threshold = sensor(hass, entry, "heating_threshold")
    assert float(threshold.state) == 15.0  # the state stays what is in use ...
    assert threshold.attributes["source"] == "default"  # ... assumed
    assert isinstance(threshold.attributes["early"], float)  # ... and beside it where days point
    assert threshold.attributes["accuracy"] > 0  # a temperature difference
    cold, warm = threshold.attributes["likely_range"]
    assert cold <= threshold.attributes["early"] <= warm
    assert "reset_at" not in loss.attributes  # no reset in force

    # 21 heating days with their spread: a value that counts, today's own figures, no progress.
    coordinator.daily = house_days(first, 0.25, 16.0, key, count=21)
    await analyse_now(coordinator)
    loss = sensor(hass, entry, "loss_coefficient")
    assert loss.attributes["source"] == "measured"
    assert float(loss.state) == pytest.approx(0.25, abs=1e-3)
    for attribute in ("heating_days", "waits_for", "accuracy", "likely_range"):
        assert attribute not in loss.attributes, attribute
    threshold = sensor(hass, entry, "heating_threshold")
    assert threshold.attributes["source"] == "measured"
    assert float(threshold.state) == pytest.approx(16.0, abs=0.1)
    assert "early" not in threshold.attributes


async def test_the_early_values_decide_nothing(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W34-D1 (a): with the early values and without them (the function that finds them made to
    find none) the parameters, the diagnosis, the day and the week of the monitor — the
    degree-days among them — and the threshold's state are the same, and the early loss is in no
    estimate of the parameter set."""
    from custom_components.vtherm_smart_boiler.core import analysis as analysis_module

    entry, coordinator = await running(hass, hass_storage, freezer)
    key = coordinator.settings_key
    coordinator.daily = days_at(NOW.timestamp() - 30 * DAY, 0.25, 15.0, key, [-5.0, 2.5, 10.0])
    await analyse_now(coordinator)
    assert coordinator.early[LOSS].value is not None  # an early value is shown ...
    with_early = (
        coordinator.analysis.diagnosis,
        coordinator.analysis.day,
        coordinator.analysis.week,
        coordinator.analysis.report,
        sensor(hass, entry, "heating_threshold").state,
        sensor(hass, entry, "verdict").state,
    )
    parameters = coordinator.parameters
    for source in Source:  # ... and is no estimate of any source
        assert parameters.get(LOSS).estimate(source) is None, source
    assert parameters.get(LOSS).effective() is None
    effective = parameters.get(THRESHOLD).effective()
    assert effective is not None
    assert (effective.value, effective.source) == (15.0, Source.DEFAULT)

    monkeypatch.setattr(analysis_module, "early_values", lambda *args, **kwargs: {})
    await analyse_now(coordinator)
    assert coordinator.early == {}
    without = (
        coordinator.analysis.diagnosis,
        coordinator.analysis.day,
        coordinator.analysis.week,
        coordinator.analysis.report,
        sensor(hass, entry, "heating_threshold").state,
        sensor(hass, entry, "verdict").state,
    )
    assert without == with_early
    assert coordinator.parameters == parameters
    assert sensor(hass, entry, "loss_coefficient").state == "unknown"


async def test_the_early_values_in_fahrenheit(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """°F: the threshold's early value and its range are temperatures (converted with the offset),
    its accuracy and the outdoor spread are differences (the factor only); the loss, in kW/K, is
    kW per degree, so per °F as before (its factor, no offset); the threshold's state is still
    the 15 °C in use."""
    entry, coordinator = await running(hass, hass_storage, freezer)
    key = coordinator.settings_key
    coordinator.daily = days_at(NOW.timestamp() - 30 * DAY, 0.25, 15.0, key, [-5.0, 2.5, 10.0])
    await analyse_now(coordinator)
    celsius = sensor(hass, entry, "heating_threshold").attributes
    loss_c = sensor(hass, entry, "loss_coefficient")
    hass.config.units = US_CUSTOMARY_SYSTEM
    await analyse_now(coordinator)
    fahrenheit = sensor(hass, entry, "heating_threshold")
    assert float(fahrenheit.state) == pytest.approx(59.0, abs=0.1)
    attributes = fahrenheit.attributes
    assert attributes["early"] == pytest.approx(celsius["early"] * 1.8 + 32.0, abs=0.2)
    assert attributes["accuracy"] == pytest.approx(celsius["accuracy"] * 1.8, abs=0.2)
    assert attributes["likely_range"][0] == pytest.approx(
        celsius["likely_range"][0] * 1.8 + 32.0, abs=0.2
    )
    assert attributes["outdoor_spread"] == pytest.approx(celsius["outdoor_spread"] * 1.8, abs=0.2)
    assert attributes["outdoor_spread_needed"] == pytest.approx(8.0 * 1.8, abs=0.2)
    # The loss is kW per degree: per °F it is the Celsius figure over 1.8 (a difference's factor,
    # no offset), as its measured range has always been.
    loss_f = sensor(hass, entry, "loss_coefficient")
    assert float(loss_f.state) == pytest.approx(float(loss_c.state) / 1.8, abs=1e-3)
    assert loss_f.attributes["likely_range"] == pytest.approx(
        [x / 1.8 for x in loss_c.attributes["likely_range"]], abs=1e-3
    )
    assert loss_f.attributes["accuracy"] == loss_c.attributes["accuracy"]  # a share: no unit


@pytest.mark.parametrize(
    "bad",
    [
        {"outdoor_mean": math.nan},
        {"outdoor_mean": math.inf},
        {"outdoor_mean": None},
        {"heat_kwh": math.nan},
        {"heat_kwh": math.inf},
        {"heat_kwh": -5.0},
        {"heat_kwh": None},
        {"heat_kwh": 1e12},
    ],
    ids=[
        "outdoor_nan",
        "outdoor_infinite",
        "outdoor_missing",
        "heat_nan",
        "heat_infinite",
        "heat_negative",
        "heat_missing",
        "one_huge_day",
    ],
)
async def test_a_wrong_day_leaves_the_early_value_without_a_crash_or_a_nan(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, bad: dict[str, Any]
) -> None:
    """Negative, the days: one of four days with a wrong outdoor mean or heat. No crash, no NaN or
    infinity in any state or attribute; a value shown (from the other days) or none, and the
    diagnosis, the threshold's state and the parameters as they are without the early values."""
    from dataclasses import replace

    entry, coordinator = await running(hass, hass_storage, freezer)
    key = coordinator.settings_key
    days = days_at(NOW.timestamp() - 30 * DAY, 0.25, 15.0, key, [-5.0, 0.0, 5.0, 10.0])
    first = min(days)
    days[first] = replace(days[first], **bad)
    coordinator.daily = days
    await analyse_now(coordinator)
    for name in ("loss_coefficient", "heating_threshold"):
        shown = sensor(hass, entry, name)
        text = json.dumps([shown.state, dict(shown.attributes)], default=str)
        assert "NaN" not in text, (name, text)
        assert "Infinity" not in text, (name, text)
    assert float(sensor(hass, entry, "heating_threshold").state) == 15.0
    assert coordinator.parameters.get(LOSS).effective() is None


@pytest.mark.parametrize(
    "outdoors",
    [
        [3.0, 3.0, 3.0, 3.0, 3.0],  # all at one temperature
        [18.0, 20.0, 22.0, 25.0],  # only days warmer than the threshold
    ],
    ids=["one_temperature", "only_warm_days"],
)
async def test_days_that_cannot_tell_the_house_give_no_value_and_no_crash(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, outdoors: list[float]
) -> None:
    entry, coordinator = await running(hass, hass_storage, freezer)
    coordinator.daily = days_at(
        NOW.timestamp() - 30 * DAY, 0.25, 15.0, coordinator.settings_key, outdoors
    )
    await analyse_now(coordinator)
    loss = sensor(hass, entry, "loss_coefficient")
    if loss.state != "unknown":  # a value shown rests on a range, never ±100 % or wider
        assert loss.attributes["accuracy"] < 100
    assert float(sensor(hass, entry, "heating_threshold").state) == 15.0


async def test_days_the_cutoff_held_and_a_gap_of_weeks_do_not_make_an_early_value(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """Days the outdoor cut-off held are the fit's own exclusions; three heating days with the
    cut-off held at each leave nothing to show, and days weeks apart are not a run."""
    from dataclasses import replace

    entry, coordinator = await running(hass, hass_storage, freezer)
    key = coordinator.settings_key
    days = days_at(NOW.timestamp() - 40 * DAY, 0.25, 15.0, key, [-5.0, 2.5, 10.0])
    coordinator.daily = {s: replace(d, cutoff_held=True) for s, d in days.items()}
    await analyse_now(coordinator)
    assert sensor(hass, entry, "loss_coefficient").state == "unknown"
    assert sensor(hass, entry, "loss_coefficient").attributes["heating_days"] == 0
    # Three days, 30 days apart: shown or not, never a crash, and never counting.
    far = {}
    for i, outdoor in enumerate([-5.0, 2.5, 10.0]):
        far |= days_at(NOW.timestamp() - 100 * DAY + i * 30 * DAY, 0.25, 15.0, key, [outdoor])
    coordinator.daily = far
    await analyse_now(coordinator)
    assert sensor(hass, entry, "loss_coefficient").attributes.get("source") != "measured"


# --- the cut-off's hint -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("confidence", "shown"),
    [(0.3, False), (0.49, False), (0.6, True)],
    ids=["low", "just_below", "counts"],
)
async def test_the_hint_takes_only_a_measured_threshold_that_counts(
    rig: Rig, confidence: float, shown: bool
) -> None:
    """W34 (fact 7): the cut-off form's hint asks for a measured threshold with confidence, as
    everything else does — one of low confidence, shown on the page as measured before, is not in
    the hint. An early value, which is no parameter, never is."""
    from .test_control import add_current_entry, seed_main, set_up
    from .test_outdoor_cutoff_settings import HINT_PLACEHOLDER, abort_open, open_mode

    entry = add_current_entry(rig, options(rig.zones))
    seed_main(rig.storage, entry, measured={"heating_threshold": measured(12.0, confidence, 0.0)})
    await set_up(rig, entry)
    hint = (await open_mode(rig))["description_placeholders"].get(HINT_PLACEHOLDER, "")
    assert ("12" in hint) is shown, hint
    abort_open(rig)


async def test_the_hint_never_shows_an_early_value(rig: Rig) -> None:
    from .test_control import add_current_entry, set_up
    from .test_outdoor_cutoff_settings import HINT_PLACEHOLDER, abort_open, open_mode

    entry = add_current_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    coordinator = entry.runtime_data
    now = START.timestamp()
    coordinator.daily = days_at(
        now - 30 * DAY, 0.25, 15.0, coordinator.settings_key, [-5.0, 2.5, 10.0]
    )
    await analyse_now(coordinator)
    assert coordinator.early[THRESHOLD].value is not None
    hint = (await open_mode(rig))["description_placeholders"].get(HINT_PLACEHOLDER, "")
    assert hint == ""
    abort_open(rig)


# --- the reset and its undo ---------------------------------------------------------------------


async def test_a_reset_then_its_undo_brings_back_the_days_and_changes_nothing_in_control(
    rig: Rig,
) -> None:
    """The reset's record, the undo, the journal, the sensors' attributes: ``fit_since`` as before
    (none), the analysis the undo starts gives the value, confidence and range from before, the
    journal has both with no user (an automation). No command to the boiler, no option and no
    hand-back through any of it, with control on."""
    hass = rig.hass
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options(rig.zones))
    ran_before(rig, entry)
    await setup(hass, entry)
    rig.entry = entry
    coordinator = entry.runtime_data
    now = START.timestamp()
    coordinator.daily = house_days(now - 26 * DAY, 0.25, 16.0, coordinator.settings_key, count=24)
    await analyse_now(coordinator)
    before = coordinator.parameters.get(LOSS).estimate(Source.MEASURED)
    assert before is not None
    range_before = sensor(hass, entry, "loss_coefficient").attributes["measured_range"]
    await rig.switch(True)
    await rig.advance(30)
    assert rig.state("sensor", "control_state").state == "heating"
    written = len(rig.gateway.calls)
    options_before = dict(entry.options)

    await press(hass, entry, "reset_loss_coefficient")
    reset_at = coordinator.fit_since[LOSS]
    assert coordinator.fit_undo[LOSS].at == reset_at
    assert coordinator.fit_undo[LOSS].before is None  # no reset was in force before it
    assert measured_value(entry, LOSS) is None
    shown = sensor(hass, entry, "loss_coefficient")
    assert shown.attributes["reset_days_before"] == 24
    assert shown.attributes["reset_days_since"] == 0
    assert datetime.fromisoformat(shown.attributes["reset_at"]).timestamp() == pytest.approx(
        reset_at, abs=1
    )
    restore = rig.hass.states.get(entity_id(hass, entry, "button", "restore_loss_coefficient"))
    assert restore is not None
    assert restore.state != "unavailable"
    other = rig.hass.states.get(entity_id(hass, entry, "button", "restore_heating_threshold"))
    assert other is not None
    assert other.state == "unavailable"
    await refresh(hass, coordinator)
    assert measured_value(entry, LOSS) is None  # the days before are set aside

    await press(hass, entry, "restore_loss_coefficient")
    assert LOSS not in coordinator.fit_since  # as before the reset
    assert LOSS not in coordinator.fit_undo
    await refresh(hass, coordinator)
    after = coordinator.parameters.get(LOSS).estimate(Source.MEASURED)
    assert after is not None
    assert after.value == pytest.approx(before.value, abs=1e-6)
    assert after.confidence == pytest.approx(before.confidence, abs=1e-6)
    assert sensor(hass, entry, "loss_coefficient").attributes["measured_range"] == range_before
    assert "reset_at" not in sensor(hass, entry, "loss_coefficient").attributes
    kept = building_entries(coordinator)
    assert [(e.kind, e.subject, e.user) for e in kept] == [
        (Kind.BUILDING_RESET, "loss_coefficient", None),
        (Kind.BUILDING_RESTORED, "loss_coefficient", None),
    ]
    assert kept[0].value == pytest.approx(before.value, abs=1e-3)  # what it was
    # Control never noticed: no command, no option, no hand-back.
    assert entry.runtime_data is coordinator
    assert dict(entry.options) == options_before
    await rig.advance(30)
    assert rig.state("sensor", "control_state").state == "heating"
    assert 0.0 not in rig.gateway.setpoints()[written:]


async def test_an_undo_after_a_change_of_the_settings_gives_no_old_value(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """The forgotten value is never kept: where the settings changed since the reset, the days
    kept under the old key do not count again and the undo gives only what the days under the new
    key give — here fewer than a value that counts needs, so none is measured."""
    from dataclasses import replace

    entry, coordinator = await running(hass, hass_storage, freezer)
    key = coordinator.settings_key
    first = NOW.timestamp() - 30 * DAY
    coordinator.daily = house_days(first, 0.25, 16.0, key, count=21)
    await analyse_now(coordinator)
    assert measured_value(entry, LOSS) == pytest.approx(0.25)
    await pressed(hass, entry, "reset_loss_coefficient")
    await refresh(hass, coordinator)
    # Settings changed: all but 6 of the earlier days were summarised under another key.
    ordered = sorted(coordinator.daily)
    coordinator.daily = {
        s: (day if i >= 15 else replace(day, settings="the old settings"))
        for i, (s, day) in enumerate((s, coordinator.daily[s]) for s in ordered)
    }
    await pressed(hass, entry, "restore_loss_coefficient")
    await refresh(hass, coordinator)
    assert LOSS not in coordinator.fit_since
    assert measured_value(entry, LOSS) is None  # 6 days: no value that counts, not the old 0.25
    shown = sensor(hass, entry, "loss_coefficient")
    assert shown.attributes["measured"] is None
    assert shown.attributes["source"] == "early"  # what the six days give, shown only
    assert 0.1 < float(shown.state) < 0.5


async def test_an_undo_where_every_earlier_day_is_of_other_settings_is_refused(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    from dataclasses import replace

    entry, coordinator = await running(hass, hass_storage, freezer)
    key = coordinator.settings_key
    coordinator.daily = house_days(NOW.timestamp() - 30 * DAY, 0.25, 16.0, key, count=10)
    await pressed(hass, entry, "reset_loss_coefficient")
    coordinator.daily = {s: replace(d, settings="another") for s, d in coordinator.daily.items()}
    state = hass.states.get(entity_id(hass, entry, "button", "restore_loss_coefficient"))
    await coordinator.async_refresh()
    state = hass.states.get(entity_id(hass, entry, "button", "restore_loss_coefficient"))
    assert state is not None
    assert state.state == "unavailable"
    kept = len(building_entries(coordinator))
    moment = dict(coordinator.fit_since)
    with pytest.raises(ServiceValidationError) as raised:
        await coordinator.async_restore_measured(LOSS)
    assert raised.value.translation_key == "building_nothing_to_restore"
    assert (dict(coordinator.fit_since), len(building_entries(coordinator))) == (moment, kept)


async def test_a_double_reset_loses_nothing(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """A second reset before a value has counted moves the moment and keeps the first one's
    record: one undo goes back to where it all was; both resets are in the journal."""
    entry, coordinator = await running(hass, hass_storage, freezer)
    key = coordinator.settings_key
    coordinator.daily = house_days(NOW.timestamp() - 30 * DAY, 0.25, 16.0, key, count=21)
    await analyse_now(coordinator)
    await pressed(hass, entry, "reset_loss_coefficient")
    first = coordinator.fit_since[LOSS]
    freezer.move_to(NOW + timedelta(hours=2))
    await pressed(hass, entry, "reset_loss_coefficient")
    assert coordinator.fit_since[LOSS] > first
    assert coordinator.fit_undo[LOSS].before is None  # still: no reset before the first one
    await refresh(hass, coordinator)
    await pressed(hass, entry, "restore_loss_coefficient")
    assert LOSS not in coordinator.fit_since
    await refresh(hass, coordinator)
    assert measured_value(entry, LOSS) == pytest.approx(0.25)
    assert [e.kind for e in building_entries(coordinator)] == [
        Kind.BUILDING_RESET,
        Kind.BUILDING_RESET,
        Kind.BUILDING_RESTORED,
    ]
    with pytest.raises(ServiceValidationError):  # a second undo: nothing left to undo
        await coordinator.async_restore_measured(LOSS)
    assert len(building_entries(coordinator)) == 3


async def test_a_reset_after_a_value_counted_makes_a_new_record(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """After a value has counted since the first reset, the next reset's record points back to
    the first: its undo returns to the first reset, not to none."""
    entry, coordinator = await running(hass, hass_storage, freezer)
    key = coordinator.settings_key
    coordinator.daily = house_days(NOW.timestamp() - 30 * DAY, 0.25, 16.0, key, count=21)
    await pressed(hass, entry, "reset_loss_coefficient")
    first = coordinator.fit_since[LOSS]
    freezer.move_to(NOW + timedelta(days=23))
    later = NOW.timestamp() + DAY
    coordinator.daily |= house_days(later, 0.25, 16.0, key, count=21)
    await refresh(hass, coordinator)
    assert measured_value(entry, LOSS) == pytest.approx(0.25, abs=0.01)  # a value counts since
    await pressed(hass, entry, "reset_loss_coefficient")
    assert coordinator.fit_undo[LOSS].before == pytest.approx(first)
    await pressed(hass, entry, "restore_loss_coefficient")
    assert coordinator.fit_since[LOSS] == pytest.approx(first)  # back to the first reset


async def test_an_undo_with_nothing_to_undo_is_refused_and_changes_nothing(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """No reset in force: refused in the user's language (a validation error with its key), the
    buttons unavailable, nothing changed or journaled; after a reset and its undo, a second undo
    is refused alike."""
    entry, coordinator = await running(hass, hass_storage, freezer)
    for button, _key, restore in BUTTONS:
        if restore:
            state = hass.states.get(entity_id(hass, entry, "button", button))
            assert state is not None, button
            assert state.state == "unavailable", button
    journal_before = len(coordinator.journal.entries)
    for key in (LOSS, THRESHOLD):
        with pytest.raises(ServiceValidationError) as raised:
            await coordinator.async_restore_measured(key)
        assert raised.value.translation_key == "building_nothing_to_restore"
        assert raised.value.translation_domain == DOMAIN
    assert coordinator.fit_since == {}
    assert coordinator.fit_undo == {}
    assert len(coordinator.journal.entries) == journal_before
    with pytest.raises(ValueError, match=ParameterKey.BOILER_MIN_POWER.value):
        await coordinator.async_restore_measured(ParameterKey.BOILER_MIN_POWER)
    with pytest.raises(ValueError, match=ParameterKey.BOILER_MIN_POWER.value):
        await coordinator.async_reset_measured(ParameterKey.BOILER_MIN_POWER)


async def test_a_reset_by_an_earlier_version_can_be_undone_back_to_every_day(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """A store with ``fit_since`` and no record of an undo (0.2.8's): the reset can be undone while
    an earlier usable day exists — back to every day."""
    at = NOW.timestamp() - 10 * DAY
    entry, coordinator = await running(
        hass, hass_storage, freezer, fit_since={"loss_coefficient": at}
    )
    assert coordinator.fit_since == {LOSS: at}
    assert coordinator.fit_undo == {}
    key = coordinator.settings_key
    coordinator.daily = days_at(NOW.timestamp() - 30 * DAY, 0.25, 15.0, key, spread(19))
    await coordinator.async_refresh()
    shown = sensor(hass, entry, "loss_coefficient")
    assert shown.attributes["reset_days_before"] == 19
    await pressed(hass, entry, "restore_loss_coefficient")
    assert LOSS not in coordinator.fit_since


async def test_a_reset_over_a_year_old_cannot_be_undone(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    at = NOW.timestamp() - 400 * DAY
    entry, coordinator = await running(
        hass, hass_storage, freezer, fit_since={"loss_coefficient": at}
    )
    coordinator.daily = days_at(at - 40 * DAY, 0.25, 15.0, coordinator.settings_key, spread(10))
    await coordinator.async_refresh()
    state = hass.states.get(entity_id(hass, entry, "button", "restore_loss_coefficient"))
    assert state is not None
    assert state.state == "unavailable"
    assert "reset_at" not in sensor(hass, entry, "loss_coefficient").attributes
    with pytest.raises(ServiceValidationError):
        await coordinator.async_restore_measured(LOSS)
    assert coordinator.fit_since == {LOSS: at}


async def test_a_clock_set_back_counts_the_reset_from_now_and_the_undo_works(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    now = NOW.timestamp()
    future = now + 10 * DAY
    entry, coordinator = await running(
        hass,
        hass_storage,
        freezer,
        fit_since={"loss_coefficient": future},
        fit_undo={"loss_coefficient": {"at": future, "before": None}},
    )
    assert coordinator.fit_since == {LOSS: now}  # from now: no day could count from a future moment
    assert coordinator.fit_undo[LOSS].at == now
    coordinator.daily = days_at(now - 30 * DAY, 0.25, 15.0, coordinator.settings_key, spread(8))
    await coordinator.async_refresh()
    await pressed(hass, entry, "restore_loss_coefficient")
    assert LOSS not in coordinator.fit_since
    # A reset made now, the clock then set back: the next press counts from the new now.
    await pressed(hass, entry, "reset_loss_coefficient")
    freezer.move_to(NOW - timedelta(days=3))
    await pressed(hass, entry, "reset_loss_coefficient")
    assert coordinator.fit_since[LOSS] <= (NOW - timedelta(days=3)).timestamp() + 1


# --- the stored fields of every wrong shape -----------------------------------------------------

AT = NOW.timestamp() - 3 * DAY


@pytest.mark.parametrize(
    "bad",
    [
        "text",
        7,
        [],
        {"loss_coefficient": "x"},
        {"loss_coefficient": None},
        {"loss_coefficient": {"before": None}},
        {"loss_coefficient": {"at": "yesterday", "before": None}},
        {"loss_coefficient": {"at": AT + 1.0, "before": None}},  # not fit_since's own moment
        {"loss_coefficient": {"at": AT, "before": math.nan}},
        {"loss_coefficient": {"at": AT, "before": "earlier"}},
        {"loss_coefficient": {"at": AT, "before": NOW.timestamp() + 5 * DAY}},  # in the future
        {"loss_coefficient": {"at": AT, "before": AT + DAY}},  # after the reset itself
        {"boiler_min_power": {"at": AT, "before": None}},  # cannot be reset
        {"heating_threshold": {"at": AT, "before": None}},  # no reset of it in force
    ],
    ids=[
        "text",
        "number",
        "list",
        "record_text",
        "record_none",
        "record_without_moment",
        "moment_text",
        "moment_not_fit_since",
        "before_nan",
        "before_text",
        "before_future",
        "before_after_reset",
        "parameter_cannot_be_reset",
        "no_reset_in_force",
    ],
)
async def test_a_stored_undo_record_of_a_wrong_shape_is_ignored_and_the_reset_stays(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer,
    caplog: pytest.LogCaptureFixture,
    bad: Any,
) -> None:
    """The record is read defensively: whatever is wrong with it, it is left out with a log line,
    ``fit_since`` is as stored, and the reset can still be undone as an earlier version's."""
    with caplog.at_level(logging.WARNING):
        _entry, coordinator = await running(
            hass, hass_storage, freezer, fit_since={"loss_coefficient": AT}, fit_undo=bad
        )
    assert coordinator.fit_since == {LOSS: AT}
    assert coordinator.fit_undo == {}
    assert [r for r in caplog.records if "undo record" in r.message.lower()]
    coordinator.daily = days_at(AT - 20 * DAY, 0.25, 15.0, coordinator.settings_key, spread(6))
    await coordinator.async_restore_measured(LOSS)
    assert LOSS not in coordinator.fit_since


async def test_a_good_undo_record_goes_back_to_the_reset_before(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    before = AT - 5 * DAY
    _entry, coordinator = await running(
        hass,
        hass_storage,
        freezer,
        fit_since={"loss_coefficient": AT},
        fit_undo={"loss_coefficient": {"at": AT, "before": before}},
    )
    assert coordinator.fit_undo[LOSS].before == before
    days = days_at(before, 0.25, 15.0, coordinator.settings_key, spread(8))
    coordinator.daily = days
    await coordinator.async_restore_measured(LOSS)
    assert coordinator.fit_since == {LOSS: before}


async def test_a_store_of_0_2_8_loads_whole_and_this_one_keeps_fit_since_in_the_old_form(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """A store with no ``fit_undo``, ``lowest_since`` or day bands loads whole: the measured value
    and the days stay. The store this version writes holds ``fit_since`` as before — moments by
    value — so an earlier version still honours a reset, and reads past what it does not know."""
    now = NOW.timestamp()
    days = house_days(now - 30 * DAY, 0.25, 16.0, "k", count=21)
    entry, coordinator = await running(
        hass,
        hass_storage,
        freezer,
        measured={"loss_coefficient": measured(0.25, 0.8, now - DAY)},
        fit_since={"heating_threshold": now - 2 * DAY},
        daily={str(int(s)): d.to_dict() for s, d in days.items()},
    )
    assert measured_value(entry, LOSS) == pytest.approx(0.25)
    assert coordinator.fit_since == {THRESHOLD: now - 2 * DAY}
    assert coordinator.fit_undo == {}
    assert coordinator._lowest_since is None
    await pressed(hass, entry, "reset_loss_coefficient")
    await coordinator.async_save_now()
    saved = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]
    assert set(saved["fit_since"]) == {"heating_threshold", "loss_coefficient"}
    assert all(isinstance(at, float) for at in saved["fit_since"].values())  # the old form
    assert saved["fit_undo"]["loss_coefficient"]["at"] == saved["fit_since"]["loss_coefficient"]
    assert "measured" in saved
    assert "daily" in saved
    # What 0.2.8 reads: ``fit_since`` by moments; the rest it does not know it drops.
    assert json.dumps(saved["fit_since"])


@pytest.mark.parametrize(
    "bad",
    ["x", 5, [1, 2], {"value": math.nan, "at": None}, {"value": "30", "at": None},
     {"value": 30.0, "at": "later"}, {"at": 5.0}, {"value": math.inf, "at": None}],
    ids=["text", "number", "list", "nan", "value_text", "at_text", "no_value", "infinite"],
)  # fmt: skip
async def test_a_stored_lowest_since_of_a_wrong_shape_is_left_out(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, bad: Any
) -> None:
    _entry, coordinator = await running(hass, hass_storage, freezer, lowest_since=bad)
    assert coordinator._lowest_since is None
    assert coordinator.data is not None  # no crash


# --- who may press, and who is told --------------------------------------------------------------


async def seeded(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, clock: datetime = NOW
) -> tuple[MockConfigEntry, Any]:
    """A running entry whose both values have been reset (so every button has something to do) and
    whose days before the resets are kept."""
    entry, coordinator = await running(hass, hass_storage, freezer, clock)
    key = coordinator.settings_key
    coordinator.daily = days_at(clock.timestamp() - 30 * DAY, 0.25, 15.0, key, spread(12))
    await coordinator.async_reset_measured(LOSS)
    await coordinator.async_reset_measured(THRESHOLD)
    await coordinator.async_refresh()
    coordinator.journal._entries.clear()  # only what the presses below journal
    return entry, coordinator


@pytest.mark.parametrize(("button", "key", "restore"), BUTTONS, ids=[b[0] for b in BUTTONS])
async def test_the_buttons_are_for_administrators_and_automations(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer,
    hass_admin_user: MockUser,
    button: str,
    key: ParameterKey,
    restore: bool,
) -> None:
    """W34-D2: an administrator presses, an automation (no user) presses; a person who is not an
    administrator, and a user since removed, are refused — nothing changed, nothing journaled."""
    from homeassistant.helpers.entity_component import DATA_INSTANCES

    entry, coordinator = await seeded(hass, hass_storage, freezer)
    plain = MockUser(groups=[await hass.auth.async_get_group(GROUP_ID_USER)]).add_to_hass(hass)
    assert not plain.is_admin
    moments = dict(coordinator.fit_since), dict(coordinator.fit_undo)
    entity = entity_id(hass, entry, "button", button)

    with pytest.raises(Unauthorized):
        await pressed(hass, entry, button, plain.id)
    stranger = Context(user_id="a-user-not-known")
    with pytest.raises(UnknownUser):
        await hass.services.async_call(
            "button", "press", {"entity_id": entity}, blocking=True, context=stranger
        )
    direct = hass.data[DATA_INSTANCES]["button"].get_entity(entity)
    direct.async_set_context(stranger)
    with pytest.raises(UnknownUser):
        await direct.async_press()
    assert (dict(coordinator.fit_since), dict(coordinator.fit_undo)) == moments
    assert building_entries(coordinator) == []

    await pressed(hass, entry, button, hass_admin_user.id)
    done = building_entries(coordinator)
    assert len(done) == 1
    assert done[0].kind is (Kind.BUILDING_RESTORED if restore else Kind.BUILDING_RESET)
    assert done[0].user == hass_admin_user.id  # stored as the Home Assistant user's ID
    assert done[0].subject == key.value


@pytest.mark.parametrize(("button", "key", "restore"), BUTTONS, ids=[b[0] for b in BUTTONS])
async def test_an_automation_presses_all_four_and_the_journal_says_so(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer,
    button: str,
    key: ParameterKey,
    restore: bool,
) -> None:
    entry, coordinator = await seeded(hass, hass_storage, freezer)
    await pressed(hass, entry, button)
    done = building_entries(coordinator)
    assert [(e.user, e.subject) for e in done] == [(None, key.value)]


async def test_the_page_names_the_user_to_administrators_only_and_no_id_leaves(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer,
    hass_ws_client: Any,
    hass_admin_user: MockUser,
    hass_read_only_access_token: str,
) -> None:
    """The journal command: ``user_name`` for an administrator — the name, the empty text for a user
    removed since, absent for an automation —, ``by_person`` for everyone; never a user ID, to the
    page, to the assistants or in the diagnostics download."""
    # The clock stays where the access tokens were made: a token is valid only from its own time.
    from homeassistant.util import dt as dt_util

    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    from .test_llm import answer, expose, exposure

    entry, coordinator = await seeded(hass, hass_storage, freezer, dt_util.utcnow())
    admin_group = await hass.auth.async_get_group(GROUP_ID_ADMIN)
    gone = MockUser(name="Leaver", groups=[admin_group]).add_to_hass(hass)
    hass_admin_user.name = "Admin Person"
    await pressed(hass, entry, "restore_loss_coefficient", hass_admin_user.id)
    await pressed(hass, entry, "restore_heating_threshold", gone.id)
    await hass.auth.async_remove_user(gone)
    await coordinator.async_reset_measured(LOSS)  # an automation

    def mine(reply: dict[str, Any]) -> list[dict[str, Any]]:
        assert reply["success"] is True
        return [e for e in reply["result"]["entries"] if e["kind"].startswith("building_")]

    admin = Client(await hass_ws_client(hass))
    entries = mine(await admin.ask("journal"))
    assert [e.get("user_name") for e in entries] == ["Admin Person", "", None]
    assert [e.get("by_person") for e in entries] == [True, True, None]
    plain = Client(await hass_ws_client(hass, hass_read_only_access_token))
    entries = mine(await plain.ask("journal"))
    assert all("user_name" not in e for e in entries)
    assert [e.get("by_person") for e in entries] == [True, True, None]

    everything = json.dumps(
        [mine(await admin.ask("journal")), mine(await plain.ask("journal"))], default=str
    )
    assert hass_admin_user.id not in everything
    assert gone.id not in everything
    assert '"user"' not in everything
    await exposure(hass)
    expose(hass, entity_id(hass, entry, "sensor", "loss_coefficient"))
    told = json.dumps(await answer(hass, "journal"), default=str)
    assert hass_admin_user.id not in told
    assert gone.id not in told
    assert "Admin Person" not in told
    assert "Leaver" not in told
    diagnostics = json.dumps(await async_get_config_entry_diagnostics(hass, entry), default=str)
    assert hass_admin_user.id not in diagnostics
    assert gone.id not in diagnostics
    assert "Admin Person" not in diagnostics
    assert '"by_person": true' in diagnostics


# --- races ---------------------------------------------------------------------------------------


async def slow_analysis(
    hass: HomeAssistant, coordinator: Any, monkeypatch: pytest.MonkeyPatch
) -> tuple[asyncio.Event, asyncio.Event, Any]:
    """An analysis made to stop once it has its result, until released: the analysis the test's
    reset or undo then comes in the middle of."""
    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    started, release = asyncio.Event(), asyncio.Event()
    analyse = coordinator_module.analyse

    def slow(*args: Any, **kwargs: Any) -> Any:
        result = analyse(*args, **kwargs)
        hass.loop.call_soon_threadsafe(started.set)
        asyncio.run_coroutine_threadsafe(release.wait(), hass.loop).result()
        return result

    monkeypatch.setattr(coordinator_module, "analyse", slow)
    running_task = hass.async_create_task(coordinator.async_run_analysis())
    await started.wait()
    return started, release, running_task


async def test_a_reset_during_an_analysis_takes_neither_its_fit_nor_its_early_value(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry, coordinator = await running(hass, hass_storage, freezer)
    key = coordinator.settings_key
    coordinator.daily = house_days(NOW.timestamp() - 30 * DAY, 0.25, 16.0, key, count=21)
    _started, release, task = await slow_analysis(hass, coordinator, monkeypatch)
    await coordinator.async_reset_measured(LOSS)
    release.set()
    await task
    assert measured_value(entry, LOSS) is None  # not the fit of the days the user set aside
    assert LOSS not in coordinator.early  # nor its early value
    monkeypatch.undo()
    await refresh(hass, coordinator)  # the analysis that follows at once: days since the reset
    assert measured_value(entry, LOSS) is None
    assert coordinator.early[LOSS].value is None  # no heating day since
    assert sensor(hass, entry, "loss_coefficient").state == "unknown"


async def test_an_undo_during_an_analysis_is_not_overwritten_by_it(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry, coordinator = await running(hass, hass_storage, freezer)
    key = coordinator.settings_key
    coordinator.daily = house_days(NOW.timestamp() - 30 * DAY, 0.25, 16.0, key, count=21)
    await coordinator.async_reset_measured(LOSS)
    await refresh(hass, coordinator)
    assert measured_value(entry, LOSS) is None
    _started, release, task = await slow_analysis(hass, coordinator, monkeypatch)
    await coordinator.async_restore_measured(LOSS)  # the analysis in the air has the old days
    release.set()
    await task
    assert measured_value(entry, LOSS) is None  # its fit is of days that no longer are in force
    assert LOSS not in coordinator.early
    monkeypatch.undo()
    await refresh(hass, coordinator)  # the analysis that follows: the days count again
    assert measured_value(entry, LOSS) == pytest.approx(0.25, abs=1e-3)
    assert [e.kind for e in building_entries(coordinator)] == [
        Kind.BUILDING_RESET,
        Kind.BUILDING_RESTORED,
    ]


async def test_a_reset_or_an_undo_after_the_stop_changes_nothing(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """A stop during either: once the coordinator is stopped, neither moves ``fit_since``, saves
    or journals — no crash, no entry."""
    _entry, coordinator = await running(hass, hass_storage, freezer)
    coordinator.daily = house_days(
        NOW.timestamp() - 30 * DAY, 0.25, 16.0, coordinator.settings_key, count=12
    )
    await coordinator.async_reset_measured(LOSS)
    moment = dict(coordinator.fit_since)
    entries = len(coordinator.journal.entries)
    coordinator._stopped = True
    await coordinator.async_reset_measured(THRESHOLD)
    await coordinator.async_restore_measured(LOSS)
    assert dict(coordinator.fit_since) == moment
    assert len(coordinator.journal.entries) == entries
    coordinator._stopped = False  # the entry's own unload follows
