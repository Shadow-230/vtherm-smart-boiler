"""I19.3: a hot-water signal stuck on, or "heating active" stuck off while the flame burns, is no
draw for control after 2 h without a break, and a warning names it (``core.stuck_draw``)."""

# The fixture ``rig`` is imported by name: each test's parameter of that name is the fixture
# pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.stuck_draw import STUCK_DRAW_S

from .harness import BOILER_ENTITIES, FakeBoiler
from .test_acceptance import SIGNALS as ACCEPTANCE_SIGNALS
from .test_acceptance import Rig, rig, start  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DHW_ISSUE = "hot_water_signal_stuck"
HEATING_ISSUE = "heating_signal_stuck_off"
MINUTE = 60.0
ALMOST = STUCK_DRAW_S - MINUTE  # 1 h 59: still a draw


async def set_up(hass: HomeAssistant, signals: tuple[Signal, ...], **extra: Any) -> Any:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={"signals": FakeBoiler(hass, signals).mapping()} | extra,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def look(hass: HomeAssistant, entry: Any, freezer: Any, seconds: float) -> None:
    """Time passes, and the coordinator takes one look."""
    freezer.tick(seconds)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


def issue(hass: HomeAssistant, entry: Any, key: str) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{key}_{entry.entry_id}")


def draws(entry: Any) -> tuple[bool | None, bool | None]:
    """Hot water now as control judges a draw, and as the monitor reads it."""
    coordinator = entry.runtime_data
    snapshot = coordinator.transport.snapshot(dt_util.utcnow().timestamp())
    return coordinator.draw_now(snapshot), coordinator.dhw_now(snapshot)


async def test_a_hot_water_signal_on_for_over_two_hours_is_no_draw_until_it_goes_off(
    hass: HomeAssistant, freezer
) -> None:
    """Hot water enabled picked as hot water active: on all the time. A draw for 1 h 59;
    past 2 h no draw for control — the monitor still reads it as given — and a warning names it;
    off once, the warning goes, and on again it is a draw again."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0, Signal.DHW_ACTIVE: True})
    entry = await set_up(hass, boiler.signals)
    assert draws(entry) == (True, True)
    await look(hass, entry, freezer, ALMOST)
    assert draws(entry) == (True, True)
    assert issue(hass, entry, DHW_ISSUE) is None
    await look(hass, entry, freezer, 2 * MINUTE)
    assert draws(entry) == (None, True)
    found = issue(hass, entry, DHW_ISSUE)
    assert found is not None
    assert found.severity is ir.IssueSeverity.WARNING
    assert not found.is_fixable
    assert BOILER_ENTITIES[Signal.DHW_ACTIVE] in found.translation_placeholders["entity"]
    assert found.translation_placeholders["hours"] == "2"
    boiler.set(Signal.DHW_ACTIVE, False)
    await look(hass, entry, freezer, MINUTE)
    assert issue(hass, entry, DHW_ISSUE) is None
    assert draws(entry) == (False, False)
    boiler.set(Signal.DHW_ACTIVE, True)
    await look(hass, entry, freezer, MINUTE)
    assert draws(entry) == (True, True)
    assert issue(hass, entry, DHW_ISSUE) is None
    await look(hass, entry, freezer, STUCK_DRAW_S)
    assert issue(hass, entry, DHW_ISSUE) is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert issue(hass, entry, DHW_ISSUE) is None  # gone with the entry


async def test_unavailable_is_no_break_and_reads_as_today(hass: HomeAssistant, freezer) -> None:
    """Missing: a signal that drops out now and then is still caught — unavailable is no
    break —, and while it is unavailable hot water reads as today, from the flame and heating
    active; the warning stays until it reads off."""
    signals = (Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE, Signal.CH_ACTIVE)
    boiler = FakeBoiler(hass, signals)
    boiler.set_many(
        {Signal.FLAME: True, Signal.FLOW: 50.0, Signal.DHW_ACTIVE: True, Signal.CH_ACTIVE: True}
    )
    entry = await set_up(hass, signals)
    await look(hass, entry, freezer, 30 * MINUTE)
    boiler.set(Signal.DHW_ACTIVE, None)
    await look(hass, entry, freezer, MINUTE)
    assert draws(entry) == (None, None)  # unknown: the burn heats (heating active on)
    boiler.set(Signal.DHW_ACTIVE, True)
    await look(hass, entry, freezer, STUCK_DRAW_S - 30 * MINUTE)
    assert draws(entry) == (None, True)  # stuck since the first on; heating active on
    assert issue(hass, entry, DHW_ISSUE) is not None
    boiler.set_many({Signal.DHW_ACTIVE: None, Signal.CH_ACTIVE: False})
    await look(hass, entry, freezer, MINUTE)
    assert draws(entry) == (True, True)  # as today: the flame on while heating is off
    assert issue(hass, entry, DHW_ISSUE) is not None  # unknown keeps it


async def test_a_stale_hot_water_signal_reads_as_today(hass: HomeAssistant, freezer) -> None:
    """Missing: a source that earned an age limit and then fell silent, on, is unknown — as
    today, judged by control, and named by no warning: it blinds nothing."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0, Signal.DHW_ACTIVE: True})
    entry = await set_up(hass, boiler.signals)
    for _ in range(5):
        boiler.set(Signal.DHW_ACTIVE, True)  # repeated unchanged: the source earns a limit
        await look(hass, entry, freezer, MINUTE)
    assert entry.runtime_data.max_age(Signal.DHW_ACTIVE) == 600.0
    await look(hass, entry, freezer, STUCK_DRAW_S)  # silent since: stale
    assert draws(entry) == (None, None)
    assert issue(hass, entry, DHW_ISSUE) is None


@pytest.mark.parametrize("state", ["abc", "1", "", "unknown"])
async def test_a_hot_water_state_that_is_no_flag_is_never_stuck(
    hass: HomeAssistant, freezer, state: str
) -> None:
    """Wrong: a state that is neither on nor off is unknown — as today, never a run, no
    warning however long it lasts."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0})
    hass.states.async_set(BOILER_ENTITIES[Signal.DHW_ACTIVE], state)
    entry = await set_up(hass, boiler.signals)
    await look(hass, entry, freezer, 2 * STUCK_DRAW_S)
    assert draws(entry) == (None, None)
    assert issue(hass, entry, DHW_ISSUE) is None


async def test_hot_water_on_with_heating_active_on_is_judged_alike(
    hass: HomeAssistant, freezer
) -> None:
    """Contradictory: hot water and heating active both on — the hot-water signal wins for 2 h,
    as today; past them it is unknown, and the burn heats."""
    signals = (Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE, Signal.CH_ACTIVE)
    boiler = FakeBoiler(hass, signals)
    boiler.set_many(
        {Signal.FLAME: True, Signal.FLOW: 50.0, Signal.DHW_ACTIVE: True, Signal.CH_ACTIVE: True}
    )
    entry = await set_up(hass, signals)
    await look(hass, entry, freezer, ALMOST)
    assert draws(entry) == (True, True)
    await look(hass, entry, freezer, 2 * MINUTE)
    assert draws(entry) == (None, True)
    assert issue(hass, entry, HEATING_ISSUE) is None


async def test_heating_active_off_while_the_flame_burns_for_over_two_hours_is_named(
    hass: HomeAssistant, freezer
) -> None:
    """No hot-water signal: the flame on while heating active reads off is a draw — for 2 h. A
    longer burn is no draw for control, and a warning names heating active; it stays over the
    burns after it, each a draw again for its first 2 h, until heating active reads on."""
    signals = (Signal.FLAME, Signal.FLOW, Signal.CH_ACTIVE)
    boiler = FakeBoiler(hass, signals)
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 55.0, Signal.CH_ACTIVE: False})
    entry = await set_up(hass, signals)
    await look(hass, entry, freezer, ALMOST)
    assert draws(entry) == (True, True)
    assert issue(hass, entry, HEATING_ISSUE) is None
    await look(hass, entry, freezer, 2 * MINUTE)
    assert draws(entry) == (None, True)
    found = issue(hass, entry, HEATING_ISSUE)
    assert found is not None
    assert BOILER_ENTITIES[Signal.CH_ACTIVE] in found.translation_placeholders["entity"]
    assert issue(hass, entry, DHW_ISSUE) is None
    boiler.set(Signal.FLAME, False)
    await look(hass, entry, freezer, MINUTE)
    assert draws(entry) == (None, None)
    boiler.set(Signal.FLAME, True)
    await look(hass, entry, freezer, MINUTE)
    assert draws(entry) == (True, True)  # a new burn: a draw for its first 2 h
    assert issue(hass, entry, HEATING_ISSUE) is not None  # kept until heating active reads on
    boiler.set(Signal.CH_ACTIVE, True)
    await look(hass, entry, freezer, MINUTE)
    assert issue(hass, entry, HEATING_ISSUE) is None
    assert draws(entry) == (None, None)


async def test_a_boiler_without_hot_water_is_never_judged(hass: HomeAssistant, freezer) -> None:
    """Declared without hot water: never a draw, never a warning, whatever the signals say."""
    signals = (Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE, Signal.CH_ACTIVE)
    boiler = FakeBoiler(hass, signals)
    boiler.set_many(
        {Signal.FLAME: True, Signal.FLOW: 50.0, Signal.DHW_ACTIVE: True, Signal.CH_ACTIVE: False}
    )
    entry = await set_up(hass, signals, boiler={"dhw": "none"})
    await look(hass, entry, freezer, 2 * STUCK_DRAW_S)
    assert draws(entry) == (False, False)
    assert issue(hass, entry, DHW_ISSUE) is None
    assert issue(hass, entry, HEATING_ISSUE) is None


# --- under control: the simulated gateway ----------------------------------------------------

STUCK = "binary_sensor.boiler_sim_dhw_enabled_picked"  # "hot water enabled", picked as active


def controller_dhw(rig: Rig) -> bool | None:
    """Hot water as the comfort correction's inputs read it now."""
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    now = rig.now()
    return coordinator.control._inputs(
        now, coordinator.transport.snapshot(now), coordinator.link.zones(), ()
    ).dhw


async def test_another_controller_is_caught_again_after_two_hours_with_hot_water_stuck_on(
    rig: Rig,
) -> None:
    """The plan's proof: "hot water active" stuck on from the start. Another controller holding
    its value for the last 18 min before 2 h is not judged — a draw —; past 2 h it is: rewritten
    once, then control steps aside with the whole hand-back. The comfort correction reads no hot
    water then, and the warning names the signal; off once, it goes. The judging stretches run
    at the control step's own pace (10 s)."""
    rig.hass.states.async_set(STUCK, "on")
    await start(rig, entry_options={"signals": ACCEPTANCE_SIGNALS | {"dhw_active": STUCK}})
    assert rig.entry is not None
    await rig.switch(True)
    await rig.advance(STUCK_DRAW_S - 20 * MINUTE, step=30.0)
    assert controller_dhw(rig) is True
    await rig.scenario("force_setpoint", value=62)
    await rig.advance(18 * MINUTE)  # 1 h 58 since the start
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"
    assert rig.state("sensor", "control_state").state != "handed_back"
    assert issue(rig.hass, rig.entry, DHW_ISSUE) is None
    await rig.advance(3 * MINUTE)  # 2 h 01
    assert controller_dhw(rig) is None
    assert issue(rig.hass, rig.entry, DHW_ISSUE) is not None
    await rig.advance(10 * MINUTE)
    assert rig.state("binary_sensor", "alarm_outside_change").state == "on"
    assert rig.state("sensor", "control_state").state == "handed_back"
    rig.hass.states.async_set(STUCK, "off")
    await rig.advance(MINUTE)
    assert issue(rig.hass, rig.entry, DHW_ISSUE) is None
    assert controller_dhw(rig) is False


async def test_a_real_draw_still_keeps_another_controllers_value_from_being_judged(
    rig: Rig,
) -> None:
    """Negative: a real draw of 1 h 55 still keeps another controller's value, held during its
    last 20 min, from being judged while it runs; once it ends, it is."""
    rig.hass.states.async_set(STUCK, "off")
    await start(rig, entry_options={"signals": ACCEPTANCE_SIGNALS | {"dhw_active": STUCK}})
    assert rig.entry is not None
    await rig.switch(True)
    await rig.advance(5 * MINUTE, step=30.0)
    rig.hass.states.async_set(STUCK, "on")
    await rig.advance(STUCK_DRAW_S - 25 * MINUTE, step=30.0)
    await rig.scenario("force_setpoint", value=62)
    await rig.advance(20 * MINUTE)  # 1 h 55 of the draw, at the control step's pace
    assert controller_dhw(rig) is True
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"
    assert issue(rig.hass, rig.entry, DHW_ISSUE) is None
    rig.hass.states.async_set(STUCK, "off")  # the draw ends: judged from 2 min after it
    await rig.advance(10 * MINUTE)
    assert rig.state("binary_sensor", "alarm_outside_change").state == "on"
