"""I23.5.6 (c), "Negative: the lapse" (``docs/en/development/plans/plan-i23-5-settings-save.md``): a
settings save carries control through the reload, and the reload is slower than the route's
window. The boiler's device lets go of the plugin's setpoint by itself, so the carry must not be
taken on trust: the new run follows today's rules after a restart.

The simulator lapses the setpoint at 60 s (a gateway's control setpoint, EMS-ESP's flow
temperature) and stops a stand-alone boiler without it; the rig is the acceptance tests'. Every
test asserts what the boiler's device was sent, whether its override lapsed and whether heating
stopped, the repair issues, the journal and that control is taken up cleanly.

Three ways the new run is late: the whole setup held back (the carry is stale before the unit is
built), the platforms' forward held back (the carry fresh when the unit is built, stale at its
first step), and the last write already old at the save.
"""

# The acceptance tests' ``rig`` fixture is imported by name: each test's parameter of that name
# is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import logging
from typing import Any

import pytest

from .carry_run_support import (
    EMS_ESP,
    HAND_BACK_OWED,
    ROUTES,
    Route,
    age_the_last_write,
    assert_taken_up_cleanly,
    control_changed_much,
    control_unchanged,
    heating,
    hold_before_the_platforms,
    hold_before_the_unit,
    issue,
    kinds,
    last_setpoint,
    pass_time,
    route_ids,
    times_heating_stopped,
)
from .test_acceptance import Rig, rig  # noqa: F401
from .test_control import plugin_shutdown_jobs, state_trackers

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

CONTROL_LOGGER = "custom_components.vtherm_smart_boiler.control"
# The INFO line of the new run taking a carry up (R3.4); its absence says the carry was not taken.
TAKEN_UP = "carried through the settings save is taken up"
# The INFO line where a taken-up carry is found stale at the first step (R3.3).
LAPSED = "carry lapsed before the first write"
CHANGED = "control section changed"
UNCHANGED = "control section unchanged"
SAVES = [CHANGED, UNCHANGED]


def the_save(rig: Rig, which: str) -> dict[str, Any]:
    """A save the plugin reloads for: the curve's slope moved (the control section changes), or
    a value outside the control section moved (it does not)."""
    return control_changed_much(rig) if which == CHANGED else control_unchanged(rig)


def keep_alive(route: Route, value: float) -> list[tuple[str, Any]]:
    """What the old run writes as it lets go (D3): its last setpoint once more, and CH=1 on a
    gateway."""
    return [("setpoint", value), ("ch", True)] if route.gateway else [("setpoint", value)]


def assert_the_owed_hand_back_then_a_new_session(
    route: Route, tail: list[tuple[str, Any]], before: float
) -> None:
    """After a carry that was not taken and a changed control section: the hand-back goes before
    anything of the new options — whole on a gateway, nothing on EMS-ESP, whose device lapsed by
    itself — and then control takes the boiler again with the new curve's water."""
    assert tail, "nothing written by the new run"
    hand_back = route.whole_hand_back() if route.gateway else []
    if route.gateway:
        assert tail[: len(hand_back)] == hand_back
    session = tail[len(hand_back) :]
    assert session, "no new session after the hand-back"
    assert ("setpoint", before) not in session  # the old command is not given again
    assert session[0][0] == "setpoint"
    assert session[0][1] != before  # the new curve's water
    if not route.gateway:
        assert ("setpoint", route.whole_hand_back()[0][1]) not in tail  # no lowest: it lapsed


def assert_the_last_command_given_again(
    route: Route, tail: list[tuple[str, Any]], before: float
) -> None:
    """Decision 3's restore: no hand-back, the last command again at the first step."""
    assert tail[: len(keep_alive(route, before))] == keep_alive(route, before)
    assert ("setpoint", 0.0) not in tail
    assert ("setpoint", route.whole_hand_back()[0][1]) not in tail


@pytest.mark.parametrize("save", SAVES)
@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_reload_slower_than_the_window_is_not_carried(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: Route,
    save: str,
) -> None:
    """The new setup is held back 70 s. The final keep-alive is all the device got: its override
    lapses at 60 s — a stand-alone boiler stops heating once, the others go to their thermostat's
    or panel's own value —, and nothing is written meanwhile. The carry is not taken (D2): with
    the control section changed, the owed hand-back and then a new session; unchanged, decision
    3's restore. Control is taken up cleanly, with one loop."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    await heating(rig, route)
    before = last_setpoint(route.log(rig))
    written = len(route.log(rig))
    jobs, trackers = plugin_shutdown_jobs(rig.hass), state_trackers(rig.hass)
    gate = hold_before_the_unit(monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=the_save(rig, save))
    await gate.held()
    assert route.log(rig)[written:] == keep_alive(route, before)  # the carry's one write
    assert rig.sim.plant.override_active(rig.now())  # held by it, for now
    demand: list[bool] = [bool(rig.sim.last.demand)]
    await pass_time(rig, 70, demand=demand)
    assert route.log(rig)[written:] == keep_alive(route, before)  # nothing written while held
    assert not rig.sim.plant.override_active(rig.now())  # lapsed at 60 s
    assert times_heating_stopped(demand) == (1 if route.stops_heating else 0)
    assert rig.sim.last.demand is (not route.stops_heating)

    gate.open.set()
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    tail = route.log(rig)[written:]
    if save == CHANGED:
        assert_the_owed_hand_back_then_a_new_session(
            route, tail[len(keep_alive(route, before)) :], before
        )
    else:
        assert_the_last_command_given_again(route, tail, before)
    assert rig.sim.plant.override_active(rig.now())  # control holds the boiler again
    assert rig.sim.last.demand
    assert_taken_up_cleanly(rig)
    await rig.advance(180)  # past the start grace
    assert issue(rig, HAND_BACK_OWED) is None
    assert_taken_up_cleanly(rig)
    assert TAKEN_UP not in caplog.text  # the carry was not taken (D2)
    assert plugin_shutdown_jobs(rig.hass) == jobs  # one loop, one shutdown job
    assert state_trackers(rig.hass) == trackers


@pytest.mark.parametrize("save", SAVES)
@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_the_platforms_held_past_the_window_give_the_restore_way(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: Route,
    save: str,
) -> None:
    """The unit is built while the carry is fresh, then the platforms' setup is held (55 s: less
    than the minute after which control counts as switched off for want of its switch). At its
    first step past the window the restore gives way: with the control section changed the owed
    hand-back goes, then a new session — nothing of the new options written before the
    hand-back; unchanged, decision 3's restore as after a restart."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    await heating(rig, route)
    before = last_setpoint(route.log(rig))
    written = len(route.log(rig))
    gate = hold_before_the_platforms(rig, monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=the_save(rig, save))
    await gate.held()
    assert route.log(rig)[written:] == keep_alive(route, before)
    await pass_time(rig, 55, step=5.0)
    held = route.log(rig)[written + len(keep_alive(route, before)) :]
    if save == CHANGED:
        # Nothing of the new curve before the hand-back: what went out while held is the hand-back
        # alone (none on EMS-ESP, whose device lapses by itself).
        assert held == (route.whole_hand_back() if route.gateway else [])
    else:
        assert held == []  # decision 3's restore waits for the switch, as after a restart

    gate.open.set()
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    tail = route.log(rig)[written:]
    if save == CHANGED:
        assert_the_owed_hand_back_then_a_new_session(
            route, tail[len(keep_alive(route, before)) :], before
        )
    else:
        assert_the_last_command_given_again(route, tail, before)
    assert rig.sim.plant.override_active(rig.now())
    assert_taken_up_cleanly(rig)
    assert LAPSED in caplog.text  # the carry was fresh at the unit's start, stale at its step
    await rig.advance(180)
    assert issue(rig, HAND_BACK_OWED) is None
    assert_taken_up_cleanly(rig)
    journal = kinds(rig)
    assert "handed_back" not in journal[journal.index("kept_at_save") :]


@pytest.mark.parametrize("save", SAVES)
async def test_a_write_target_away_past_the_window_is_retried_never_forced(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    save: str,
) -> None:
    """EMS-ESP's setpoint entity is out of reach when the new run starts and stays away past the
    window (its device restarting: back after 100 s with the override lost). Nothing reaches the
    unreachable device; once it is back, no lowest and no hand-back value is written to it (the
    override lapsed by itself) — control's first write is the new session's water: the new
    curve's where the control section changed, the old command's where not; it ends clean.
    (With the entity unavailable the first step tries its write at once, so the restore does not
    wait for it: this is not the held-forward case above.)"""
    await heating(rig, EMS_ESP)
    before = last_setpoint(EMS_ESP.log(rig))
    written = len(EMS_ESP.log(rig))
    gate = hold_before_the_unit(monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=the_save(rig, save))
    await gate.held()
    await rig.scenario("restart_device", seconds=100)
    await pass_time(rig, 5, step=5.0)
    gate.open.set()
    await rig.hass.async_block_till_done()
    assert EMS_ESP.log(rig)[written:] == keep_alive(EMS_ESP, before)  # nothing got through
    await rig.advance(60)  # past the window, the device still away
    assert EMS_ESP.log(rig)[written:] == keep_alive(EMS_ESP, before)
    await rig.advance(120)  # the device is back
    tail = EMS_ESP.log(rig)[written + 1 :]
    assert tail, "no write once the device was back"
    assert all(kind == "setpoint" for kind, _value in tail)
    assert ("setpoint", EMS_ESP.whole_hand_back()[0][1]) not in tail  # no lowest: it lapsed
    assert ("setpoint", 0.0) not in tail
    if save == CHANGED:
        assert tail[0][1] != before  # the new curve's water
    else:
        assert tail[0][1] == before  # decision 3's restore, as after a restart
    assert rig.sim.plant.override_active(rig.now())
    await rig.advance(120)
    assert_taken_up_cleanly(rig)
    assert issue(rig, HAND_BACK_OWED) is None


@pytest.mark.parametrize("held_s", [5, 15], ids=["inside", "outside"])
@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_the_last_keep_alive_old_at_the_save_shortens_the_window(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: Route,
    held_s: int,
) -> None:
    """The save is made when the last setpoint write is 39 s old: the window (50 s on a 60 s
    route) ends 11 s after the stop — dated from that write, never from the final keep-alive.
    A setup held back 5 s still carries (no hand-back, the new curve's water at the first step);
    one held back 15 s does not (the owed hand-back, then a new session with the new curve)."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    await heating(rig, route)
    before = last_setpoint(route.log(rig))
    age_the_last_write(rig, route, 39.0)
    written = len(route.log(rig))
    gate = hold_before_the_unit(monkeypatch)
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    assert route.log(rig)[written:] == keep_alive(route, before)  # carried: age 39 is inside 50
    await pass_time(rig, held_s, step=5.0)
    gate.open.set()
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    tail = route.log(rig)[written + len(keep_alive(route, before)) :]
    journal = kinds(rig)
    if held_s == 5:
        assert TAKEN_UP in caplog.text
        assert tail[0][0] == "setpoint"
        assert tail[0][1] != before  # the new curve's water, at the first step
        assert ("setpoint", 0.0) not in tail  # no hand-back: the carry was taken
        assert ("setpoint", route.whole_hand_back()[0][1]) not in tail
        assert "handed_back" not in journal[journal.index("kept_at_save") :]
    else:
        assert TAKEN_UP not in caplog.text
        assert_the_owed_hand_back_then_a_new_session(route, tail, before)
    assert_taken_up_cleanly(rig)
