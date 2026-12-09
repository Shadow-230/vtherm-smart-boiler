"""Y3 through Home Assistant: the building model's measured values shown and resettable (P-90),
measured only since I14.11 (no design load entered), the installation's warnings as repair issues
(P-94), and control starting on the first day whatever the boiler diagnosis says (S-43).

The rig — the gateway, VT's zones and the boiler signals as fakes — is the control tests'.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.daily import DaySummary
from custom_components.vtherm_smart_boiler.core.parameters import ParameterKey, Source
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import FakeBoiler, FakeZones, analyse_now
from .test_control import (  # the rig fixture comes with them
    SIGNALS,
    START,
    Rig,
    options,
    ran_before,
    rig,  # noqa: F401
)
from .test_setup import entity_id, entry_for, setup

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DAY = 86400.0
HOUR = 3600.0
NOW = datetime(2026, 2, 1, tzinfo=UTC)
TRANSLATIONS = (
    Path(__file__).resolve().parents[2] / "custom_components/vtherm_smart_boiler/translations"
)
SOURCE_EN = json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8"))
SOURCE_PL = json.loads((TRANSLATIONS / "pl.json").read_text(encoding="utf-8"))


def house_days(
    first: float, loss: float, threshold: float, settings: str, count: int = 20
) -> dict[float, DaySummary]:
    """``count`` whole days of a house with ``loss`` (kW/K) and ``threshold`` (°C), at outdoor
    temperatures spread evenly over −5…+10 °C, from ``first`` on — as the plugin keeps them."""
    days: dict[float, DaySummary] = {}
    for index in range(count):
        outdoor = -5.0 + 15.0 * index / (count - 1)
        start = first + index * DAY
        days[start] = DaySummary(
            start, start + DAY, DAY, 10, 10, 0, HOUR, 10 * HOUR, 0.0, 0.0, None, None,
            outdoor_mean=outdoor, heat_kwh=24 * loss * (threshold - outdoor), settings=settings,
            outdoor_s=((round(outdoor), DAY),),
        )  # fmt: skip
    return days


def stored(entry: MockConfigEntry, **data: Any) -> dict[str, Any]:
    key = f"{DOMAIN}.{entry.entry_id}"
    return {"version": 1, "key": key, "data": {"monitoring_since": 0.0, **data}}


def measured(value: float, confidence: float, at: float) -> dict[str, float]:
    return {"value": value, "confidence": confidence, "at": at}


async def test_the_measured_threshold_is_shown(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """P-90: the heating threshold — the degree-days' base — has a sensor, hidden by default like
    the loss coefficient: the value in use with its source and confidence, and the measured one.
    A measured value without the confidence the plugin counts is shown, never used. I14.11: it
    is measured only — one stored in the options by hand is not read."""
    freezer.move_to(NOW)
    now = NOW.timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = stored(
        entry, measured={"heating_threshold": measured(17.5, 0.6, now - DAY)}
    )
    await setup(hass, entry)
    sensor = entity_id(hass, entry, "sensor", "heating_threshold")
    registered = er.async_get(hass).async_get(sensor)
    assert registered is not None
    assert registered.hidden_by is er.RegistryEntryHider.INTEGRATION
    state = hass.states.get(sensor)
    assert state is not None
    assert float(state.state) == 17.5
    assert state.attributes["source"] == "measured"
    assert state.attributes["confidence"] == 0.6
    assert state.attributes["measured"] == 17.5
    assert "entered" not in state.attributes
    assert "mismatch" not in state.attributes
    # 15 °C written into the options by hand: not read; the measured value stays in use.
    parameters = {**entry.options["parameters"], "heating_threshold": 15.0}
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "parameters": parameters}
    )
    await hass.async_block_till_done()
    state = hass.states.get(sensor)
    assert state is not None
    assert float(state.state) == 17.5
    assert state.attributes["source"] == "measured"


async def test_a_measured_threshold_without_confidence_is_shown_never_used(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """P-31: a threshold held at 0.3 (a standard error over 2 K) is shown beside the class
    default, which stays in use."""
    freezer.move_to(NOW)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = stored(
        entry, measured={"heating_threshold": measured(19.0, 0.3, NOW.timestamp() - DAY)}
    )
    await setup(hass, entry)
    state = hass.states.get(entity_id(hass, entry, "sensor", "heating_threshold"))
    assert state is not None
    assert float(state.state) == 15.0
    assert state.attributes["source"] == "default"
    assert (state.attributes["measured"], state.attributes["measured_confidence"]) == (19.0, 0.3)


async def press(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> None:
    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id(hass, entry, "button", key)}, blocking=True
    )
    await hass.async_block_till_done()


def measured_value(entry: MockConfigEntry, key: ParameterKey) -> float | None:
    estimate = entry.runtime_data.parameters.get(key).estimate(Source.MEASURED)
    return None if estimate is None else estimate.value


async def test_reset_buttons_forget_measured_values_and_refit_from_new_days_only(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """P-90, question 11: each button forgets only its own measured value — shown at once,
    stored at once — and it is fitted again from the days that start after the press only:
    the old days of the house as it was never bring it back. No option is saved, nothing is
    reloaded, and control, which never reads the building model, goes on without a hand-back."""
    hass = rig.hass
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options(rig.zones))
    ran_before(rig, entry)
    await setup(hass, entry)
    rig.entry = entry
    coordinator = entry.runtime_data
    now = START.timestamp()
    # Twenty days of the house before: 0.25 kW/K, heating up to 18 °C outside.
    coordinator.daily = house_days(now - 25 * DAY, 0.25, 18.0, coordinator.settings_key)
    await analyse_now(coordinator)
    assert measured_value(entry, ParameterKey.LOSS_COEFFICIENT) == pytest.approx(0.25)
    assert measured_value(entry, ParameterKey.HEATING_THRESHOLD) == pytest.approx(18.0)
    await rig.switch(True)
    await rig.advance(30)
    assert rig.state("sensor", "control_state").state == "heating"
    count = len(rig.gateway.calls)
    options_before = dict(entry.options)

    await press(hass, entry, "reset_heating_threshold")
    assert measured_value(entry, ParameterKey.HEATING_THRESHOLD) is None
    assert measured_value(entry, ParameterKey.LOSS_COEFFICIENT) == pytest.approx(0.25)
    reset_at = datetime.now(UTC).timestamp()
    assert coordinator.fit_since == {ParameterKey.HEATING_THRESHOLD: reset_at}
    saved = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]
    assert saved["fit_since"] == {"heating_threshold": reset_at}  # at once
    assert set(saved["measured"]) == {"loss_coefficient"}
    shown = rig.state("sensor", "heating_threshold")
    assert (float(shown.state), shown.attributes["measured"]) == (15.0, None)  # at once
    await hass.async_block_till_done(wait_background_tasks=True)  # the analysis it starts
    await analyse_now(coordinator)
    # The old days fit the loss as before, but never the threshold again.
    assert measured_value(entry, ParameterKey.HEATING_THRESHOLD) is None
    assert measured_value(entry, ParameterKey.LOSS_COEFFICIENT) == pytest.approx(0.25)

    await press(hass, entry, "reset_loss_coefficient")
    assert measured_value(entry, ParameterKey.LOSS_COEFFICIENT) is None
    assert set(coordinator.fit_since) == {
        ParameterKey.HEATING_THRESHOLD,
        ParameterKey.LOSS_COEFFICIENT,
    }
    assert rig.state("sensor", "loss_coefficient").attributes.get("measured") is None
    # Neither reset touched the options or control: no reload, no hand-back.
    assert entry.runtime_data is coordinator
    assert dict(entry.options) == options_before
    await rig.advance(30)
    assert 0.0 not in rig.gateway.setpoints()[count:]
    assert rig.state("sensor", "control_state").state == "heating"
    assert rig.state("binary_sensor", "control").state == "on"

    # Twenty days after the resets, of the house insulated since: 0.2 kW/K up to 16 °C.
    await rig.switch(False)
    rig.freezer.move_to(START + timedelta(days=22))
    coordinator.daily |= house_days(reset_at + HOUR, 0.2, 16.0, coordinator.settings_key)
    await analyse_now(coordinator)
    assert measured_value(entry, ParameterKey.LOSS_COEFFICIENT) == pytest.approx(0.2)
    assert measured_value(entry, ParameterKey.HEATING_THRESHOLD) == pytest.approx(16.0)


async def test_a_reset_while_an_analysis_runs_is_not_undone(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P-90: an analysis that started before the press finishes after it: its fit, from the old
    days, is not written over the reset."""
    import asyncio

    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    freezer.move_to(NOW)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    coordinator.daily = house_days(NOW.timestamp() - 25 * DAY, 0.25, 18.0, coordinator.settings_key)
    started, release = asyncio.Event(), asyncio.Event()
    analyse = coordinator_module.analyse

    def slow(*args: Any) -> Any:
        result = analyse(*args)
        hass.loop.call_soon_threadsafe(started.set)
        asyncio.run_coroutine_threadsafe(release.wait(), hass.loop).result()
        return result

    monkeypatch.setattr(coordinator_module, "analyse", slow)
    running = hass.async_create_task(coordinator.async_run_analysis())
    await started.wait()
    await coordinator.async_reset_measured(ParameterKey.HEATING_THRESHOLD)
    release.set()
    await running
    assert measured_value(entry, ParameterKey.HEATING_THRESHOLD) is None
    assert measured_value(entry, ParameterKey.LOSS_COEFFICIENT) == pytest.approx(0.25)


async def test_the_reset_buttons_exist_without_control(hass: HomeAssistant, freezer) -> None:
    """The building model feeds the monitor: its reset buttons exist for a monitor-only entry,
    in the configuration category; the comfort correction's does not."""
    freezer.move_to(NOW)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    registry = er.async_get(hass)
    for key in ("reset_heating_threshold", "reset_loss_coefficient"):
        found = registry.async_get(entity_id(hass, entry, "button", key))
        assert found is not None
        assert found.entity_category is not None
        assert found.entity_category.value == "config"
    missing = registry.async_get_entity_id(
        "button", DOMAIN, f"{entry.entry_id}_reset_comfort_correction"
    )
    assert missing is None
    # A press with nothing measured changes nothing but the moment fitting starts from.
    await press(hass, entry, "reset_loss_coefficient")
    assert set(entry.runtime_data.fit_since) == {ParameterKey.LOSS_COEFFICIENT}


async def test_an_unreadable_stored_reset_counts_from_the_start(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """The negative: a stored reset whose moment cannot be read — not a number, none, one in
    the future — counts from this start, so the days the user set aside are never fitted
    again; one of a value that cannot be reset is ignored."""
    freezer.move_to(NOW)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    entry.add_to_hass(hass)
    now = NOW.timestamp()
    for broken in ("yesterday", None, now + DAY):
        hass_storage[f"{DOMAIN}.{entry.entry_id}"] = stored(
            entry,
            fit_since={
                "heating_threshold": broken,
                "loss_coefficient": now - DAY,
                "boiler_min_power": now - DAY,
                "unknown": now - DAY,
            },
        )
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.runtime_data.fit_since == {
            ParameterKey.HEATING_THRESHOLD: now,
            ParameterKey.LOSS_COEFFICIENT: now - DAY,
        }, broken
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_the_heat_loss_is_measured_only(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """I14.11 (the owner's note 8): no design load is entered — a building section left in the
    options by hand is not read, and no form asks for one; the loss in use is the one recorded
    days measure, with its range (I13.4)."""
    freezer.move_to(NOW)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler, building={"design_load_kw": 7.0})
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    # 21 heating days: a measured loss counts from 3 weeks of heating on (K4, 2026-11-17).
    days = house_days(NOW.timestamp() - 25 * DAY, 0.35, 16.0, coordinator.settings_key, count=21)
    coordinator.daily = days
    await analyse_now(coordinator)
    assert measured_value(entry, ParameterKey.LOSS_COEFFICIENT) == pytest.approx(0.35)
    state = hass.states.get(entity_id(hass, entry, "sensor", "loss_coefficient"))
    assert state is not None
    assert float(state.state) == pytest.approx(0.35, abs=1e-3)
    assert state.attributes["source"] == "measured"
    assert "entered" not in state.attributes
    # I13.4: the range from the fit — days on a clean line: the ±15 % floor.
    assert state.attributes["measured_range"] == pytest.approx([0.2975, 0.4025], abs=1e-3)
    for source in (SOURCE_EN, SOURCE_PL):
        for flow in ("config", "options"):
            assert "building" not in source[flow]["step"]


def empty_circuit(hass: HomeAssistant, entry: MockConfigEntry, circuit: str) -> Any:
    """The issue of one circuit without rooms — one each (review of I24, finding 1), its ID
    ending in the circuit's internal ID."""
    issue_id = f"installation_empty_circuit_{entry.entry_id}_{circuit}"
    return ir.async_get(hass).async_get_issue(DOMAIN, issue_id)


async def test_installation_warnings_raise_an_issue(
    hass: HomeAssistant, zones: FakeZones, freezer
) -> None:
    """P-94: a circuit without zones and underfloor heating on an unmixed circuit without a
    maximum each raise a warning repair issue naming the circuits — by their names, else their
    number, as the menu names them, never the internal ID (I8.10); fixed in the options, they
    go; the entry's removal takes them. A circuit without zones has an issue of its own, which
    lasts (I24)."""
    freezer.move_to(NOW)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    floor = zones.add("floor")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={
            "signals": {s.value: boiler.entity(s) for s in boiler.signals},
            "circuits": [{"id": "ground", "name": "Ground floor"}, {"id": "upstairs"}],
            "zones": [{"entity_id": floor, "circuit": "ground", "emitter": "underfloor"}],
        },
    )
    await setup(hass, entry)
    registry = ir.async_get(hass)
    empty = empty_circuit(hass, entry, "upstairs")
    assert empty is not None
    assert empty.severity is ir.IssueSeverity.WARNING
    assert empty.is_persistent
    assert empty.translation_key == "installation_empty_circuit"
    assert empty.translation_placeholders == {"circuit": "2"}  # no name: its number
    underfloor = registry.async_get_issue(
        DOMAIN, f"installation_underfloor_without_max_flow_{entry.entry_id}"
    )
    assert underfloor is not None
    assert underfloor.severity is ir.IssueSeverity.WARNING
    assert underfloor.translation_placeholders == {"circuits": "Ground floor"}
    # Fixed: the floor's maximum entered, the empty circuit gone — both issues go.
    ground = {"id": "ground", "max_flow": 40.0, "zones": [floor], "underfloor": [floor]}
    fixed = {**entry.options, "circuits": [ground]}  # the zones the circuits' (I8, F4)
    hass.config_entries.async_update_entry(entry, options=fixed)
    await hass.async_block_till_done()
    assert empty_circuit(hass, entry, "upstairs") is None
    assert (
        registry.async_get_issue(
            DOMAIN, f"installation_underfloor_without_max_flow_{entry.entry_id}"
        )
        is None
    )
    # A circuit added without zones, then the entry removed: its issue goes with it.
    two = {**fixed, "circuits": [ground, {"id": "attic", "zones": []}]}
    hass.config_entries.async_update_entry(entry, options=two)
    await hass.async_block_till_done()
    again = empty_circuit(hass, entry, "attic")
    assert again is not None
    assert again.translation_placeholders == {"circuit": "2"}  # its number, not its ID
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert empty_circuit(hass, entry, "attic") is None


async def test_each_circuit_without_rooms_has_its_own_issue(
    hass: HomeAssistant, zones: FakeZones, freezer
) -> None:
    """Review of I24, finding 1: one issue per circuit without rooms. One ignored stays ignored
    through a settings save and a restart; a circuit added later without rooms gets an issue of
    its own, shown. The one issue for all an earlier version raised is deleted at the setup."""
    from .harness import restart_entry

    freezer.move_to(NOW)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    floor = zones.add("floor")
    ground = {"id": "ground", "name": "Ground floor", "zones": [floor]}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={
            "signals": {s.value: boiler.entity(s) for s in boiler.signals},
            "circuits": [ground, {"id": "attic", "name": "Attic", "zones": []}],
        },
    )
    entry.add_to_hass(hass)
    old = f"installation_empty_circuit_{entry.entry_id}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        old,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="installation_empty_circuit",
        translation_placeholders={"circuits": "Attic"},
    )
    await setup(hass, entry)
    registry = ir.async_get(hass)
    assert registry.async_get_issue(DOMAIN, old) is None
    attic = empty_circuit(hass, entry, "attic")
    assert attic is not None
    assert attic.translation_placeholders == {"circuit": "Attic"}
    ir.async_ignore_issue(hass, DOMAIN, attic.issue_id, True)
    three = {
        **entry.options,
        "circuits": [*entry.options["circuits"], {"id": "cellar", "name": "Cellar", "zones": []}],
    }
    hass.config_entries.async_update_entry(entry, options=three)
    await hass.async_block_till_done()
    cellar = empty_circuit(hass, entry, "cellar")
    assert cellar is not None
    assert cellar.dismissed_version is None
    await restart_entry(hass, entry)
    attic = empty_circuit(hass, entry, "attic")
    assert attic is not None
    assert attic.dismissed_version is not None


async def test_a_straight_circuit_not_saying_whether_it_feeds_unmixed_underfloor_is_an_issue(
    hass: HomeAssistant, zones: FakeZones, freezer
) -> None:
    """I14.1: an entry from before the question — its circuit straight from the boiler does not
    say whether it feeds underfloor loops without a mixer — raises a warning repair issue naming
    it, as control blocks on it; answered, the issue goes. A circuit of another type is not
    asked."""
    freezer.move_to(NOW)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    room = zones.add("room")
    fixed_valve = {"id": "valve", "control": "passive_fixed", "fixed_temperature": 40.0}
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={
            "signals": {s.value: boiler.entity(s) for s in boiler.signals},
            "circuits": [{"id": "main", "name": "Radiators", "zones": [room]}, fixed_valve],
        },
    )
    await setup(hass, entry)
    registry = ir.async_get(hass)
    issue_id = f"installation_underfloor_not_answered_{entry.entry_id}"
    found = registry.async_get_issue(DOMAIN, issue_id)
    assert found is not None
    assert found.severity is ir.IssueSeverity.WARNING
    assert found.translation_placeholders == {"circuits": "Radiators"}  # not the fixed valve
    answered = [entry.options["circuits"][0] | {"unmixed_underfloor": "no"}, fixed_valve]
    hass.config_entries.async_update_entry(entry, options={**entry.options, "circuits": answered})
    await hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, issue_id) is None


@pytest.mark.usefixtures("seven_days_of_data")
async def test_control_starts_on_the_first_day_whatever_the_diagnosis(rig: Rig) -> None:
    """S-43, as changed by the user's decision of 2026-10-08: no monitoring period holds control
    back. The entry is created now, its diagnosis needing 7 days of data (the plugin's own,
    I14.14); control may be switched on at once. I15.3: the switch shows nothing of the
    diagnosis, and control does not read it."""

    hass = rig.hass
    monitored = options(rig.zones)
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=monitored)
    entry.created_at = START  # the first day
    ran_before(rig, entry)
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    rig.entry = entry
    switch = rig.state("binary_sensor", "control")
    assert "verdict" not in switch.attributes
    assert switch.attributes["blockers"] == []
    assert rig.state("sensor", "verdict").state == "not_enough_data"
    await rig.switch(True)
    await rig.advance(30)
    assert rig.state("binary_sensor", "control").state == "on"
    assert rig.state("sensor", "control_state").state == "heating"  # not enough data yet
    for source in (SOURCE_EN, SOURCE_PL):
        assert "verdict" not in source["entity"]["binary_sensor"]["control"]["state_attributes"]
    control_step = SOURCE_EN["options"]["step"]["control"]["description"]
    assert "Until you switch control on, nothing changes" in control_step
    assert "from the first day" in control_step
    for flow in ("config", "options"):  # I14.14: the days of data have no field
        for step in SOURCE_EN[flow]["step"].values():
            assert "monitoring_days" not in step.get("data", {})


async def test_without_a_flame_signal_the_diagnosis_names_it(rig: Rig) -> None:
    """S-43: an entry without a flame signal gets no diagnosis — "not enough data" with the
    reason ``no_burner_signal``."""
    hass = rig.hass
    no_flame = options(rig.zones)
    no_flame["signals"] = {s.value: rig.boiler.entity(s) for s in SIGNALS if s is not Signal.FLAME}
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=no_flame)
    ran_before(rig, entry)
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    rig.entry = entry
    diagnosis = rig.state("sensor", "verdict")
    assert diagnosis.state == "not_enough_data"
    assert [r["code"] for r in diagnosis.attributes["reasons"]] == ["no_burner_signal"]


async def test_a_loss_kept_before_ranges_gets_its_range_at_the_next_analysis(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """I13.4: a measured loss stored before its range was kept shows none — never a range made
    up — until the next analysis fits one from the days; the range is then saved with it. The
    diagnosis shows the house's design load from that loss."""
    freezer.move_to(NOW)
    now = NOW.timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = stored(entry, measured={"loss_coefficient": measured(0.3, 0.6, now - DAY)})
    await setup(hass, entry)
    sensor = entity_id(hass, entry, "sensor", "loss_coefficient")
    state = hass.states.get(sensor)
    assert state is not None
    assert state.attributes["measured"] == 0.3
    assert state.attributes["measured_range"] is None
    coordinator = entry.runtime_data
    coordinator.daily = house_days(now - 25 * DAY, 0.35, 16.0, coordinator.settings_key, count=21)
    await analyse_now(coordinator)
    state = hass.states.get(sensor)
    assert state is not None
    assert state.attributes["measured_range"] == pytest.approx([0.2975, 0.4025], abs=1e-3)
    diagnosis = hass.states.get(entity_id(hass, entry, "sensor", "verdict"))
    assert diagnosis is not None
    sizing = diagnosis.attributes["sizing"]
    # The loss in use when the analysis ran, the one kept (trusted at 0.6), over 20 − (−15) K:
    # 0.3 · 35 = 10.5 kW at −15 °C; the next analysis takes the one just fitted.
    assert sizing["design_load_kw"] == 10.5
    assert sizing["design_outdoor"] == -15.0
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    saved = hass_storage[key]["data"]["measured"]["loss_coefficient"]
    assert saved["range_share"] == pytest.approx(0.15)


async def test_the_monitors_other_figures_reach_home_assistant(
    hass: HomeAssistant, freezer
) -> None:
    """I13.5 through Home Assistant: hot-water gas that follows the outdoor temperature over a
    month raises the information issue, which goes once it no longer does; the hysteresis
    warning says what it compared — the kept days' weeks here, the last day having no calls
    for heat to judge by; the short burns' sensor shows its share under 3 minutes."""
    freezer.move_to(NOW)
    now = NOW.timestamp()
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    days = house_days(now - 40 * DAY, 0.3, 16.0, coordinator.settings_key, count=40)

    def with_hot_water(slope: float) -> dict[float, DaySummary]:
        return {
            start: replace(
                day,
                dhw_gas=1.0 + slope * (10.0 - (day.outdoor_mean or 0.0)) + 0.05 * (i % 2),
                hysteresis_median=10.0 if start < now - 21 * DAY else 5.0,
            )
            for i, (start, day) in enumerate(sorted(days.items()))
        }

    coordinator.daily = with_hot_water(0.1)  # 10 % more hot-water gas for each kelvin colder
    await analyse_now(coordinator)
    issue_id = f"dhw_split_suspect_{entry.entry_id}"
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders is not None
    assert issue.translation_placeholders["days"] == "40"
    assert issue.translation_placeholders["change"].startswith("-")
    drift = hass.states.get(entity_id(hass, entry, "binary_sensor", "alarm_hysteresis_drift"))
    assert drift is not None
    assert (drift.state, drift.attributes["basis"]) == ("on", "weeks")
    coordinator.daily = with_hot_water(0.0)  # flat: the split looks right
    await analyse_now(coordinator)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    short = hass.states.get(entity_id(hass, entry, "sensor", "short_burn_share"))
    assert short is not None
    assert short.attributes["under_3_min"] is None  # no burns in the last day here
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
