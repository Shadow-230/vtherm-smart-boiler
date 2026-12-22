"""I23.5.6 (c), "Negative: the new run" (``docs/en/development/plans/plan-i23-5-settings-save.md``):
what happens after a settings save carried control and the run that follows it does not come as
planned — it fails, it cannot take the boiler, it gets a carry that is not its own, or the
reload is a manual one.

The rig is the acceptance tests' (the simulated boiler, which lets the plugin's setpoint lapse by
itself). Every test saves a change to the control section (the curve's slope) or one outside it,
and asserts at control's level: what the boiler's device was sent — the carry's one keep-alive,
then nothing, or then the whole hand-back —, whether its override lapsed or the burner stopped,
the repair issues, the journal, the log, and that nothing raises.

"The whole hand-back" is ``CS=<lowest>``, ``CH=1``, ``CS=0`` on a gateway, and on EMS-ESP's
options the lowest water temperature once (its device's own timeout lets go of the rest).
"""

# The acceptance tests' ``rig`` fixture is imported by name: each test's parameter of that name
# is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import dataclasses
import json
import logging
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState

from custom_components import vtherm_smart_boiler as integration
from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.coordinator import (
    SmartBoilerCoordinator,
    hand_over_wish,
)

from .carry_run_support import (
    GATEWAY,
    HAND_BACK_OWED,
    NOT_HEATED,
    ROUTES,
    STANDALONE,
    STOPPED_HEATING,
    Failing,
    Route,
    assert_taken_up_cleanly,
    control_changed_much,
    heating,
    hold_before_the_platforms,
    hold_before_the_unit,
    hold_the_next_setup,
    issue,
    kinds,
    last_setpoint,
    pass_time,
    route_ids,
    times_heating_stopped,
)
from .test_acceptance import Rig, rig  # noqa: F401
from .test_carry_lapse import (
    CHANGED,
    SAVES,
    TAKEN_UP,
    assert_the_last_command_given_again,
    assert_the_owed_hand_back_then_a_new_session,
    keep_alive,
    the_save,
)
from .test_control import plugin_shutdown_jobs

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

CONTROL_LOGGER = "custom_components.vtherm_smart_boiler.control"


@pytest.fixture(autouse=True)
def _no_wait_for_a_late_report(monkeypatch: pytest.MonkeyPatch) -> None:
    """A stop waits up to ``STOP_REPORT_WAIT_S`` for a device that reports late; under the
    frozen clock of these tests that wait would never end."""
    monkeypatch.setattr(control_module, "STOP_REPORT_WAIT_S", 0.0)


def control_key(rig: Rig) -> str:
    assert rig.entry is not None
    return f"{DOMAIN}.{rig.entry.entry_id}.control"


class Begun:
    """What a test needs of the run before the save: the setpoint it wrote last and how much the
    device's log held then (the carry's keep-alive and all after it are the test's)."""

    def __init__(self, rig: Rig, route: Route) -> None:
        self.before = last_setpoint(route.log(rig))
        self.written = len(route.log(rig))
        self.keep = keep_alive(route, self.before)

    def tail(self, rig: Rig, route: Route) -> list[tuple[str, Any]]:
        """What the device was sent after the carry's keep-alive."""
        return route.log(rig)[self.written + len(self.keep) :]

    def all_since(self, rig: Rig, route: Route) -> list[tuple[str, Any]]:
        return route.log(rig)[self.written :]


async def begin(rig: Rig, route: Route) -> Begun:
    await heating(rig, route)
    return Begun(rig, route)


# --- Home Assistant stops between the carry and the new run ---------------------------------


@pytest.mark.parametrize("save", SAVES)
@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_stop_between_the_carry_and_the_new_run_leaves_the_next_start_todays_rules(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: Route,
    save: str,
) -> None:
    """The carry lives in memory only. The old run wrote its keep-alive and stored the boiler as
    held, nothing owed; Home Assistant stops before the new run begins — its memory with it. Nothing
    is written after the keep-alive, the device lets go by itself, and the next start finds no
    carry: with the control section changed the owed hand-back first, then control afresh;
    unchanged, decision 3's restore."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    begun = await begin(rig, route)
    gate = hold_the_next_setup(monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=the_save(rig, save))
    await gate.held()
    assert rig.entry is not None
    carried = rig.hass.data[integration.CARRY_KEY]
    assert list(carried) == [rig.entry.entry_id]  # in memory, for the run that follows
    stored = rig.storage[control_key(rig)]["data"]
    assert stored["controlling"] is True  # the boiler held,
    assert stored["hand_back_pending"] is False  # nothing owed: the carry's own state
    assert begun.all_since(rig, route) == begun.keep
    carried.clear()  # Home Assistant stopped: the process, and its memory, are gone
    demand: list[bool] = [bool(rig.sim.last.demand)]
    await pass_time(rig, 70, demand=demand)
    assert begun.all_since(rig, route) == begun.keep  # nothing more written
    assert not rig.sim.plant.override_active(rig.now())  # the device lapsed by itself
    assert times_heating_stopped(demand) == (1 if route.stops_heating else 0)

    gate.open.set()  # the next start
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    assert TAKEN_UP not in caplog.text
    if save == CHANGED:
        assert_the_owed_hand_back_then_a_new_session(route, begun.tail(rig, route), begun.before)
    else:
        assert_the_last_command_given_again(route, begun.all_since(rig, route), begun.before)
    assert_taken_up_cleanly(rig)
    await rig.advance(180)
    assert issue(rig, HAND_BACK_OWED) is None


# --- the new setup fails ----------------------------------------------------------------------


def fail_the_platforms_once(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """The next setup fails late, in its platforms — after its control unit was built."""
    original = rig.hass.config_entries.async_forward_entry_setups
    failures = [RuntimeError("the platforms could not be set up")]

    async def forward(*args: Any, **kwargs: Any) -> None:
        if failures:
            raise failures.pop()
        await original(*args, **kwargs)

    monkeypatch.setattr(rig.hass.config_entries, "async_forward_entry_setups", forward)


@pytest.mark.parametrize("save", SAVES)
@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_setup_that_fails_after_its_unit_is_built_makes_the_whole_hand_back(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, route: Route, save: str
) -> None:
    """R4.2: the new setup fails once its control unit stands — the carry was taken, the first
    step never ran. The unit's stop makes the whole hand-back the old run skipped: the lowest,
    CH=1, CS=0 on a gateway; the lowest on EMS-ESP, with the persistent issue its unconfirmed
    timeout leaves. SB-10's issue where the hand-back stops heating (a stand-alone gateway). No
    loop is left, nothing is written afterwards, the override is gone."""
    begun = await begin(rig, route)
    fail_the_platforms_once(rig, monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=the_save(rig, save))
    await rig.hass.async_block_till_done()
    await rig.advance(10)  # a timeout route's hand-back waits for the device's report
    assert rig.entry.state is ConfigEntryState.SETUP_ERROR
    assert begun.all_since(rig, route) == begun.keep + route.whole_hand_back()
    assert plugin_shutdown_jobs(rig.hass) == []  # no loop left
    not_heated = issue(rig, NOT_HEATED)
    if route.stops_heating:
        assert not_heated is not None
        assert not_heated.is_persistent
    else:
        assert not_heated is None
    if route.gateway:
        assert issue(rig, HAND_BACK_OWED) is None  # confirmed by the gateway's read-back
    else:
        owed = issue(rig, HAND_BACK_OWED)  # EMS-ESP's timeout cannot be confirmed at once
        assert owed is not None
        assert owed.is_persistent
    count = len(route.log(rig))
    await pass_time(rig, 300, step=30.0)
    assert len(route.log(rig)) == count  # nothing written by a loop left behind
    assert not rig.sim.plant.override_active(rig.now())
    assert rig.sim.last.demand is (not route.stops_heating)


@pytest.mark.parametrize("save", SAVES)
@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_setup_that_fails_before_its_unit_is_built_leaves_the_boiler_to_lapse(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: Route,
    save: str,
) -> None:
    """R4.3: the new setup fails before any control unit exists (its stores cannot be read):
    nothing can be written. The keep-alive was the last write — the override lapses within the
    minute (a stand-alone boiler stops heating) —, and the persistent "hand-back owed" issue is
    raised from the store, with SB-10's where the hand-back stops heating. The carry was taken
    at the setup's start and is spent: a setup ten minutes later follows today's rules — with the
    control section changed the owed hand-back and then a new session, unchanged decision 3's
    restore — and clears both issues."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    begun = await begin(rig, route)
    original = SmartBoilerCoordinator.async_load
    failures = [RuntimeError("the stores could not be read")]

    async def load(self: SmartBoilerCoordinator) -> None:
        if failures:
            raise failures.pop()
        await original(self)

    monkeypatch.setattr(SmartBoilerCoordinator, "async_load", load)
    rig.hass.config_entries.async_update_entry(rig.entry, options=the_save(rig, save))
    await rig.hass.async_block_till_done()
    assert rig.entry.state is ConfigEntryState.SETUP_ERROR
    assert begun.all_since(rig, route) == begun.keep  # nothing written: no unit, no writer
    owed = issue(rig, HAND_BACK_OWED)
    assert owed is not None
    assert owed.is_persistent
    assert (issue(rig, NOT_HEATED) is not None) is route.stops_heating
    assert plugin_shutdown_jobs(rig.hass) == []
    assert rig.hass.data.get(integration.CARRY_KEY, {}) == {}  # taken at the setup's start
    await pass_time(rig, 70)
    assert begun.all_since(rig, route) == begun.keep
    assert not rig.sim.plant.override_active(rig.now())  # lapsed within its minute
    assert rig.sim.last.demand is (not route.stops_heating)  # a stand-alone boiler stopped

    await pass_time(rig, 540, step=30.0)  # ten minutes after the save
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    assert TAKEN_UP not in caplog.text  # the carry was not used
    if save == CHANGED:
        assert_the_owed_hand_back_then_a_new_session(route, begun.tail(rig, route), begun.before)
    else:
        assert_the_last_command_given_again(route, begun.all_since(rig, route), begun.before)
    assert_taken_up_cleanly(rig)
    await rig.advance(180)
    assert issue(rig, HAND_BACK_OWED) is None
    assert issue(rig, NOT_HEATED) is None  # a setup that works removes it


# --- the old entry's unload fails -------------------------------------------------------------


@pytest.mark.parametrize("how", ["returns_false", "raises"])
@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_an_unload_that_fails_after_a_carry_drops_it_and_owes_the_hand_back(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, route: Route, how: str
) -> None:
    """R4.1: the platforms do not unload after the control unit carried — no setup follows. The
    carry is dropped, nothing more is written (the writer is gone), no loop is left, the persistent
    "hand-back owed" issue is raised from the store, and the device lets go by itself within
    its lapse (a stand-alone boiler stops heating)."""
    begun = await begin(rig, route)

    async def unload(*_args: Any, **_kwargs: Any) -> bool:
        if how == "raises":
            raise RuntimeError("the platforms are stuck")
        return False

    monkeypatch.setattr(rig.hass.config_entries, "async_unload_platforms", unload)
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await rig.hass.async_block_till_done()
    assert rig.entry.state is ConfigEntryState.FAILED_UNLOAD
    assert rig.hass.data.get(integration.CARRY_KEY, {}) == {}  # dropped, not left for a setup
    assert begun.all_since(rig, route) == begun.keep
    owed = issue(rig, HAND_BACK_OWED)
    assert owed is not None
    assert owed.is_persistent
    assert plugin_shutdown_jobs(rig.hass) == []
    await pass_time(rig, 120)
    assert begun.all_since(rig, route) == begun.keep  # no loop left writing
    assert not rig.sim.plant.override_active(rig.now())  # lapsed within the window
    assert rig.sim.last.demand is (not route.stops_heating)


# --- the whole hand-back where the new run cannot take the boiler ----------------------------


def assert_only_the_whole_hand_back(rig: Rig, route: Route, begun: Begun) -> None:
    """The carry's keep-alive, then the whole hand-back, then nothing: nothing of the new
    options was written to the device."""
    assert begun.all_since(rig, route) == begun.keep + route.whole_hand_back()


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_blocker_at_the_new_runs_start_makes_the_whole_hand_back(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, route: Route
) -> None:
    """R3.5, a blocker (VT's central-boiler helper removed while the reload ran): the restore is
    refused, the owed hand-back at the setup is made whole — the lowest, CH=1, CS=0 on a gateway;
    the lowest on EMS-ESP — and nothing else is written. Where it stops heating (stand-alone),
    S-10's issue follows after its minute; the hand-back is not owed."""
    begun = await begin(rig, route)
    gate = hold_before_the_unit(monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    rig.zones.set_helper(None)  # VT's helper gone: a blocker that counts
    await pass_time(rig, 5, step=5.0)
    gate.open.set()
    await rig.hass.async_block_till_done()
    assert_only_the_whole_hand_back(rig, route, begun)
    await rig.advance(130)
    assert_only_the_whole_hand_back(rig, route, begun)  # blocked: control writes nothing
    assert not rig.sim.plant.override_active(rig.now())  # the lowest (EMS-ESP) lapsed too
    assert (issue(rig, STOPPED_HEATING) is not None) is route.stops_heating
    if route.gateway:
        assert issue(rig, HAND_BACK_OWED) is None
    assert rig.state("binary_sensor", "alarm_hand_back_failed").state == "off"


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_restore_that_gives_way_makes_the_whole_hand_back(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, route: Route
) -> None:
    """R3.5, the restore that gives way: the unit stands with its restore pending (the carry
    fresh), and a blocker appears before its first write — VT's helper removed. At the first step
    the restore gives way and the owed hand-back goes out whole, with the carry still fresh: the
    lowest on EMS-ESP too. Nothing of the new options is written."""
    begun = await begin(rig, route)
    gate = hold_before_the_platforms(rig, monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    await pass_time(rig, 10, step=5.0)
    rig.zones.set_helper(None)
    await pass_time(rig, 10, step=5.0)  # still inside the window: 20 s after the save
    gate.open.set()
    await rig.hass.async_block_till_done()
    assert_only_the_whole_hand_back(rig, route, begun)
    await rig.advance(60)
    assert_only_the_whole_hand_back(rig, route, begun)


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_control_switched_off_during_the_reload_is_handed_back_whole(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, route: Route
) -> None:
    """O1: "off" is handed over while the reload runs (the entry has no run to take it). The new run
    starts off and makes the whole hand-back the old run skipped, within the carry's window — the
    lowest too on EMS-ESP — and writes nothing else, then or later."""
    begun = await begin(rig, route)
    gate = hold_before_the_unit(monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    hand_over_wish(rig.hass, rig.entry.entry_id, False)
    await pass_time(rig, 5, step=5.0)
    gate.open.set()
    await rig.hass.async_block_till_done()
    assert rig.state("binary_sensor", "control").state == "off"
    assert_only_the_whole_hand_back(rig, route, begun)
    await rig.advance(130)
    assert_only_the_whole_hand_back(rig, route, begun)
    assert rig.state("sensor", "control_state").state == "disabled"
    assert issue(rig, HAND_BACK_OWED) is None or not route.gateway


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_the_new_runs_stop_before_its_first_write_makes_the_whole_hand_back(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, route: Route
) -> None:
    """R4.5: Home Assistant's stop reaches the new run before it wrote — its shutdown jobs run
    (the platforms still held back). The jobs make the whole hand-back the old run skipped,
    and nothing is written afterwards, even when the held setup goes on."""
    begun = await begin(rig, route)
    gate = hold_before_the_platforms(rig, monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    jobs = [j for j in rig.hass._shutdown_jobs if (j.job.name or "").startswith(DOMAIN)]
    assert jobs, "the new run registered no shutdown job"
    for job in jobs:  # Home Assistant's stop, stage 1
        await job.job.target()
    assert_only_the_whole_hand_back(rig, route, begun)
    gate.open.set()
    await rig.hass.async_block_till_done()
    await pass_time(rig, 120)
    assert_only_the_whole_hand_back(rig, route, begun)


@pytest.mark.parametrize("route", [GATEWAY, STANDALONE], ids=["gateway", "standalone"])
async def test_the_gateway_disabled_meanwhile_leaves_the_hand_back_owed_not_forced(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, route: Route
) -> None:
    """The gateway's integration is disabled while the reload runs: the restore is refused, the
    owed hand-back cannot get through (no gateway) — nothing wrong is written, it stays owed with
    its persistent issue, S-10's where a hand-back stops heating, and nothing raises. Once the
    gateway is back the issue goes and control resumes."""
    begun = await begin(rig, route)
    gate = hold_before_the_unit(monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    gateway = rig.hass.config_entries.async_entries("opentherm_gw")[0]
    await rig.hass.config_entries.async_set_disabled_by(gateway.entry_id, ConfigEntryDisabler.USER)
    await pass_time(rig, 5, step=5.0)
    gate.open.set()
    await rig.hass.async_block_till_done()
    assert begun.all_since(rig, route) == begun.keep
    await rig.advance(130)
    assert begun.all_since(rig, route) == begun.keep  # the new options never reached the boiler
    assert issue(rig, HAND_BACK_OWED) is not None
    assert (issue(rig, STOPPED_HEATING) is not None) is route.stops_heating
    await rig.hass.config_entries.async_set_disabled_by(gateway.entry_id, None)
    await rig.hass.async_block_till_done()
    await rig.advance(130)
    assert rig.state("sensor", "control_state").state == "heating"
    assert issue(rig, HAND_BACK_OWED) is None
    assert issue(rig, STOPPED_HEATING) is None


# --- a hand-back attempt that fails ---------------------------------------------------------------


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_failed_first_attempt_at_the_whole_hand_back_is_made_whole_at_the_next(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, route: Route
) -> None:
    """R3.5: the new run's first attempt at the hand-back fails (the writes raise): nothing
    reaches the device. The next attempt, within the start grace, writes every part again — whole
    — and once it went out whole, a later retry leaves the timeout setpoint out: nothing more is
    written at the lowest."""
    failing = Failing()
    failing.install(monkeypatch)
    begun = await begin(rig, route)
    gate = hold_before_the_unit(monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    rig.zones.set_helper(None)  # a blocker: the restore is refused, the hand-back owed
    failing.on = True
    gate.open.set()
    await rig.hass.async_block_till_done()
    assert failing.refused, "no attempt was made"
    assert begun.all_since(rig, route) == begun.keep  # nothing reached the device
    failing.on = False
    await rig.advance(10)
    assert_only_the_whole_hand_back(rig, route, begun)
    await rig.advance(240)  # retries come every minute: none writes the setpoint again
    assert_only_the_whole_hand_back(rig, route, begun)
    assert rig.state("binary_sensor", "alarm_hand_back_failed").state == "off"


# --- carries that are not this entry's, not fresh, not this route --------------------------------

INJECTED = ["another_entry", "another_route", "nan", "infinite", "negative", "future", "window_nan"]


@pytest.mark.parametrize("injected", INJECTED)
@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_carry_that_is_not_this_entrys_fresh_and_same_route_is_not_taken(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: Route,
    injected: str,
) -> None:
    """The carry in memory is replaced before the new run takes it: another entry's, one for
    another route, one with a time that is NaN, infinite, a long time ago or in the future, or a
    window that is NaN. None is taken: the owed hand-back goes first — whole where the carry was
    fresh (another route: the lowest on EMS-ESP too), as after a restart otherwise —, then a new
    session with the new curve. Another entry's carry stays where it was."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    begun = await begin(rig, route)
    gate = hold_the_next_setup(monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    assert rig.entry is not None
    entry_id = rig.entry.entry_id
    held = rig.hass.data[integration.CARRY_KEY]
    carry = held[entry_id]
    replaced = {
        "another_route": dataclasses.replace(carry, route=("some", "other", "route")),
        "nan": dataclasses.replace(carry, t0=float("nan")),
        "infinite": dataclasses.replace(carry, t0=float("inf")),
        "negative": dataclasses.replace(carry, t0=-1.0e9),
        "future": dataclasses.replace(carry, t0=carry.t0 + 1.0e6),
        "window_nan": dataclasses.replace(carry, window_s=float("nan")),
    }
    if injected == "another_entry":
        held["another_entry"] = held.pop(entry_id)
    else:
        held[entry_id] = replaced[injected]
    gate.open.set()
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    assert TAKEN_UP not in caplog.text
    tail = begun.tail(rig, route)
    if injected == "another_route" and not route.gateway:
        # Fresh when taken, so the skipped hand-back is made whole: the lowest, then control.
        lowest = [("setpoint", route.whole_hand_back()[0][1])]
        assert tail[:1] == lowest
        assert tail[1][1] != begun.before
    else:
        assert_the_owed_hand_back_then_a_new_session(route, tail, begun.before)
    if injected == "another_entry":
        assert "another_entry" in rig.hass.data[integration.CARRY_KEY]  # not this entry's to take
    assert entry_id not in rig.hass.data[integration.CARRY_KEY]  # this entry's spent in any case
    assert_taken_up_cleanly(rig)


# --- the wall clock --------------------------------------------------------------------------


@pytest.mark.parametrize("shift_s", [100.0, -100.0], ids=["forward", "back"])
@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_wall_clock_moved_between_the_runs_changes_nothing(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: Route,
    shift_s: float,
) -> None:
    """The carry runs on the monotonic clock: the wall clock set 100 s forward or back between
    the unload and the setup (the plugin's own reading of it, the loop's clock untouched) neither
    makes a fresh carry stale nor a stale one fresh. Here it is fresh: taken, no hand-back, the
    new curve's water at the first step."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    begun = await begin(rig, route)
    gate = hold_before_the_unit(monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    real = control_module.dt_util

    class Shifted:
        """The plugin's reading of the wall clock, moved; the simulator keeps the true one."""

        def __getattr__(self, name: str) -> Any:
            return getattr(real, name)

        @staticmethod
        def utcnow() -> Any:
            return real.utcnow() + timedelta(seconds=shift_s)

    monkeypatch.setattr(control_module, "dt_util", Shifted())
    gate.open.set()
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    assert TAKEN_UP in caplog.text
    tail = begun.tail(rig, route)
    assert tail
    assert tail[0][0] == "setpoint"
    assert tail[0][1] != begun.before  # the new curve's water, written at once
    assert ("setpoint", 0.0) not in tail
    assert ("setpoint", route.whole_hand_back()[0][1]) not in tail
    assert rig.sim.plant.override_active(rig.now())


# --- a manual reload ---------------------------------------------------------------------------


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_manual_reload_still_hands_the_boiler_back_whole(
    rig: Rig, caplog: pytest.LogCaptureFixture, route: Route
) -> None:
    """D1: only a settings save's reload carries control. A reload from the integrations page
    (``async_reload``) hands back whole, as it does today — the lowest, CH=1, CS=0 on a gateway;
    the lowest on EMS-ESP — and the journal says "handed back", never "kept". The new run
    takes the boiler again afterwards."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    begun = await begin(rig, route)
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert begun.all_since(rig, route)[: len(route.whole_hand_back())] == route.whole_hand_back()
    assert TAKEN_UP not in caplog.text
    await rig.advance(30)
    assert "kept_at_save" not in kinds(rig)
    assert {"handed_back", "hand_back_unconfirmed"} & set(kinds(rig))  # EMS-ESP: unconfirmed
    assert rig.sim.plant.override_active(rig.now())
    assert_taken_up_cleanly(rig)


# --- the texts ---------------------------------------------------------------------------------


def test_the_options_menu_says_where_a_save_keeps_control_in_both_languages() -> None:
    """The menu's sentence on saving, English and Polish: the same placeholders and the same keys
    around it; each language names the routes where control keeps the boiler through a save and
    keeps the hand-back (and the relay's rest state) for the others."""
    folder = Path(integration.__file__).parent / "translations"
    texts = {
        language: json.loads((folder / f"{language}.json").read_text(encoding="utf-8"))
        for language in ("en", "pl")
    }
    steps = {language: text["options"]["step"] for language, text in texts.items()}
    assert set(steps["en"]["init"]) == set(steps["pl"]["init"])  # key parity of the menu's step
    for language, step in steps.items():
        description = step["init"]["description"]
        assert "{changes}" in description, language
        assert "{guide}" in description, language
        assert "OpenTherm Gateway" in description, language
        assert "EMS-ESP" in description, language
    english, polish = (steps[language]["init"]["description"] for language in ("en", "pl"))
    assert "keeps the boiler through the save" in english
    assert "handed back and taken again" in english  # the other cases
    assert "relay" in english
    assert "przekaźnik" in polish
    assert english != polish
