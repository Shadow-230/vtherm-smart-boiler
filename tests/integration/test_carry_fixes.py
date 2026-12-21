"""I23.5 corrections (``docs/en/development/plans/plan-i23-5-settings-save.md``, R1.3, R2.4, R3.1
and R4): two things about the carry's time, on the simulator's three lapsing routes.

**The carry is dated on the monotonic clock.** The age of the last setpoint write is the loop's
age, not the wall clock's: a wall clock stepped back between the last write and the save (a time
sync, a manual change) must neither make an old write look young nor a fresh one look as if it
lay in the future. Only the plugin's own reading of the wall clock is moved (``control.dt_util``);
the simulator, the freezer and the loop keep the true time.

**A carry no setup takes.** The old run carried control through a settings save and nothing set
the entry up again (it was disabled right after the unload, say): the boiler's device lets go
by itself, so within the carry's window the plugin drops the carry and raises the persistent
"hand-back owed" issue from the store (R4.1), writing nothing to the boiler. A setup that takes
the carry in time leaves it alone; Home Assistant stopping in between raises nothing.

Every test asserts what the boiler's device was sent (the simulator's command log), whether its
override lapsed or the burner stopped, the repair issues, the journal, the log and that nothing
raises. "The whole hand-back" is ``CS=<lowest>``, ``CH=1``, ``CS=0`` on a gateway, and on
EMS-ESP's options the lowest water temperature once.
"""

# The acceptance tests' ``rig`` fixture is imported by name: each test's parameter of that name
# is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import CoreState

from custom_components import vtherm_smart_boiler as integration
from custom_components.vtherm_smart_boiler import control as control_module

from .carry_run_support import (
    HAND_BACK_OWED,
    ROUTES,
    Gate,
    Route,
    age_the_last_write,
    assert_taken_up_cleanly,
    control_changed_much,
    hold_before_the_unit,
    hold_the_next_setup,
    issue,
    kinds,
    last_setpoint,
    pass_time,
    route_ids,
    save,
    times_heating_stopped,
)
from .test_acceptance import Rig, rig  # noqa: F401
from .test_carry_lapse import TAKEN_UP, assert_the_owed_hand_back_then_a_new_session, keep_alive
from .test_carry_new_run import begin

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

CONTROL_LOGGER = "custom_components.vtherm_smart_boiler.control"
HAND_BACK_KINDS = {"handed_back", "hand_back_unconfirmed"}


@pytest.fixture(autouse=True)
def _no_wait_for_a_late_report(monkeypatch: pytest.MonkeyPatch) -> None:
    """A stop waits up to ``STOP_REPORT_WAIT_S`` for a device that reports late; under the
    frozen clock of these tests that wait would never end."""
    monkeypatch.setattr(control_module, "STOP_REPORT_WAIT_S", 0.0)


@pytest.fixture
def opened_at_the_end(request: pytest.FixtureRequest) -> Any:
    """Every gate a test holds is opened at its end, whatever happened: a failing test never
    leaves a setup held for the teardown to wait on."""

    def register(gate: Gate) -> Gate:
        request.addfinalizer(gate.open.set)
        return gate

    return register


def step_the_wall_clock(monkeypatch: pytest.MonkeyPatch, seconds: float) -> None:
    """The plugin's reading of the wall clock stepped by ``seconds`` (negative: back); the
    simulator keeps the true one. Everything the plugin reads of ``dt_util`` but ``utcnow``
    passes through."""
    real = control_module.dt_util

    class Stepped:
        def __getattr__(self, name: str) -> Any:
            return getattr(real, name)

        @staticmethod
        def utcnow() -> Any:
            return real.utcnow() + timedelta(seconds=seconds)

    monkeypatch.setattr(control_module, "dt_util", Stepped())


def age_of_the_last_write(rig: Rig, route: Route) -> float:
    raw = rig.sim.commands.gateway if route.gateway else rig.sim.commands.entity
    return rig.now() - max(t for t, kind, _value in raw if kind == "setpoint")


async def just_written(rig: Rig, route: Route, within_s: float = 10.0) -> None:
    """The clock runs until the plugin's last setpoint write is at most ``within_s`` old."""
    for _ in range(20):
        if age_of_the_last_write(rig, route) <= within_s:
            return
        await rig.advance(5, step=5.0)
    raise AssertionError("no setpoint write in a hundred seconds")


def position_of(log: list[tuple[str, Any]], part: list[tuple[str, Any]]) -> int | None:
    """Where ``part`` stands in ``log`` as an unbroken run, else ``None``."""
    for at in range(len(log) - len(part) + 1):
        if log[at : at + len(part)] == part:
            return at
    return None


def assert_the_boiler_was_handed_back_before_the_new_session(
    route: Route, tail: list[tuple[str, Any]], before: float
) -> None:
    """What the device was sent after the save, where the carry was not taken: at most the
    old run's keep-alive, then the hand-back — whole on a gateway; the lowest on EMS-ESP, or
    nothing where the device had lapsed by itself —, and only then the new curve's water; never
    the old command given again as the new session's."""
    assert tail, "nothing written after the save"
    new_water = [
        value
        for kind, value in tail
        if kind == "setpoint" and value not in (before, 0.0, route.whole_hand_back()[0][1])
    ]
    assert new_water, "no new session after the hand-back"
    if route.gateway:
        hand_back = route.whole_hand_back()
        at = position_of(tail, hand_back)
        assert at is not None, tail  # CS=<lowest>, CH=1, CS=0, whole
        assert tail[:at] in ([], keep_alive(route, before))  # nothing of the new options before
        after = tail[at + len(hand_back) :]
        assert after
        assert after[0][0] == "setpoint"
        assert after[0][1] != before  # the new curve's water
    else:
        assert ("setpoint", 0.0) not in tail  # no gateway release on a writable entity


# --- the carry is dated on the monotonic clock ------------------------------------------------


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_wall_clock_stepped_back_does_not_make_an_old_write_look_young(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    opened_at_the_end: Any,
    caplog: pytest.LogCaptureFixture,
    route: Route,
) -> None:
    """The last setpoint write is 45 s old at the save; the plugin's wall clock then steps back
    30 s, so by the wall clock the write is 15 s old. Its real age counts: the new setup is held
    back 10 s, 55 s after the write, past the window (50 s). The carry is not taken — whether the
    save carried or handed back at once, the boiler is handed back before the new session, never
    taken up on trust —, with the whole hand-back on a gateway, and control is taken up cleanly
    with no issue left."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    begun = await begin(rig, route)
    age_the_last_write(rig, route, 45.0)
    step_the_wall_clock(monkeypatch, -30.0)
    gate = opened_at_the_end(hold_before_the_unit(monkeypatch))
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    await pass_time(rig, 10, step=5.0)
    gate.open.set()
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    assert TAKEN_UP not in caplog.text  # the carry was not trusted
    assert_the_boiler_was_handed_back_before_the_new_session(
        route, begun.all_since(rig, route), begun.before
    )
    # No journal assertion: the owed hand-back a new setup makes after a stale carry is today's
    # rule after a restart, which does not journal "handed back" (as the lapse tests say).
    assert rig.sim.plant.override_active(rig.now())  # control holds the boiler again
    assert_taken_up_cleanly(rig)
    await rig.advance(180)
    assert issue(rig, HAND_BACK_OWED) is None
    assert_taken_up_cleanly(rig)


@pytest.mark.parametrize("step_s", [-30.0, 30.0], ids=["back", "forward"])
@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_write_past_the_window_is_handed_back_whichever_way_the_wall_clock_stepped(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: Route,
    step_s: float,
) -> None:
    """The last setpoint write is 55 s old at the save — past the window of 50 s, the device
    about to let go. The plugin's wall clock stepped 30 s either way (back: it reads 25 s;
    forward: 85 s). The real age decides: the save hands the boiler back at once, whole —
    nothing is carried, the journal never says "kept at save", the new run takes no carry —,
    and then control takes the boiler with the new curve's water."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    begun = await begin(rig, route)
    age_the_last_write(rig, route, 55.0)
    step_the_wall_clock(monkeypatch, step_s)
    await save(rig, control_changed_much(rig))
    await rig.advance(30)
    tail = begun.all_since(rig, route)
    assert tail[: len(route.whole_hand_back())] == route.whole_hand_back()  # at the stop
    assert_the_boiler_was_handed_back_before_the_new_session(route, tail, begun.before)
    assert TAKEN_UP not in caplog.text
    assert "kept_at_save" not in kinds(rig)
    assert HAND_BACK_KINDS & set(kinds(rig))
    assert rig.sim.plant.override_active(rig.now())
    assert_taken_up_cleanly(rig)
    await rig.advance(180)
    assert issue(rig, HAND_BACK_OWED) is None


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_wall_clock_stepped_back_past_the_last_write_is_the_cautious_hand_back(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: Route,
) -> None:
    """The last setpoint write is a few seconds old at the save; the plugin's wall clock then
    steps back 30 s, so by the wall clock the write lies in the future and its age is negative.
    A negative age is never trusted: the save hands the boiler back whole at once — nothing is
    carried, the journal never says "kept at save" —, control then takes the boiler with the new
    curve's water, and no issue is left."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    await begin(rig, route)
    await just_written(rig, route)
    before = last_setpoint(route.log(rig))
    written = len(route.log(rig))
    step_the_wall_clock(monkeypatch, -30.0)
    await save(rig, control_changed_much(rig))
    await rig.advance(30)
    tail = route.log(rig)[written:]
    assert tail[: len(route.whole_hand_back())] == route.whole_hand_back()  # at the stop
    assert_the_boiler_was_handed_back_before_the_new_session(route, tail, before)
    assert TAKEN_UP not in caplog.text
    assert "kept_at_save" not in kinds(rig)
    assert HAND_BACK_KINDS & set(kinds(rig))
    assert rig.sim.plant.override_active(rig.now())
    assert_taken_up_cleanly(rig)
    await rig.advance(180)
    assert issue(rig, HAND_BACK_OWED) is None
    assert_taken_up_cleanly(rig)


# --- a carry that no setup takes ------------------------------------------------------------


def disable_in_the_gap(monkeypatch: pytest.MonkeyPatch) -> None:
    """A disable lands between the unload and the setup: the unload ends well with the carry
    passed, then the entry reads as disabled, so Home Assistant's reload sets nothing up and the
    entry stays not loaded."""
    original = integration.async_unload_entry
    once = [True]

    async def unload(hass: Any, entry: Any) -> bool:
        unloaded = await original(hass, entry)
        if once:
            once.clear()
            object.__setattr__(entry, "disabled_by", ConfigEntryDisabler.USER)
        return unloaded

    monkeypatch.setattr(integration, "async_unload_entry", unload)


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_carry_no_setup_follows_is_dropped_and_owes_the_hand_back_at_the_windows_end(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: Route,
) -> None:
    """R4.1: the old run carried control and nothing sets the entry up again (a disable lands
    right after the unload: the entry stays not loaded). Within the carry's window no issue is
    raised and the carry waits in memory; past it the carry is dropped and the persistent
    "hand-back owed" issue is raised from the store, a stand-alone boiler's heating having
    stopped as its device let go. Nothing more is written to the boiler, meanwhile or after.
    When the entry is enabled later, the setup follows today's rules: the owed hand-back, then
    a new session, and the issue goes."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    begun = await begin(rig, route)
    assert rig.entry is not None
    disable_in_the_gap(monkeypatch)
    await save(rig, control_changed_much(rig))
    assert rig.entry.state is ConfigEntryState.NOT_LOADED
    assert list(rig.hass.data[integration.CARRY_KEY]) == [rig.entry.entry_id]
    assert issue(rig, HAND_BACK_OWED) is None  # the window has not ended
    assert begun.all_since(rig, route) == begun.keep

    demand: list[bool] = [bool(rig.sim.last.demand)]
    await pass_time(rig, 70, demand=demand)  # past the window, and the device's own lapse
    assert rig.hass.data.get(integration.CARRY_KEY, {}) == {}  # dropped, not left for a setup
    owed = issue(rig, HAND_BACK_OWED)
    assert owed is not None
    assert owed.is_persistent
    assert begun.all_since(rig, route) == begun.keep  # nothing written: no writer is left
    assert not rig.sim.plant.override_active(rig.now())  # the device let go by itself
    assert times_heating_stopped(demand) == (1 if route.stops_heating else 0)
    await pass_time(rig, 120, step=30.0)
    assert begun.all_since(rig, route) == begun.keep
    assert issue(rig, HAND_BACK_OWED) is not None  # stays until a run makes the hand-back

    await rig.hass.config_entries.async_set_disabled_by(rig.entry.entry_id, None)
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    assert rig.entry.state is ConfigEntryState.LOADED
    assert TAKEN_UP not in caplog.text
    assert_the_owed_hand_back_then_a_new_session(route, begun.tail(rig, route), begun.before)
    assert_taken_up_cleanly(rig)
    await rig.advance(180)
    assert issue(rig, HAND_BACK_OWED) is None


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_setup_held_past_the_window_leaves_the_carry_dropped_and_no_issue(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    opened_at_the_end: Any,
    caplog: pytest.LogCaptureFixture,
    route: Route,
) -> None:
    """The next setup is held back past the carry's window (a slow start). The carry is dropped
    at the window's end and this path raises no issue — the setup in progress follows today's
    rules itself. Nothing is written to the boiler meanwhile. Once the setup is let go: the owed
    hand-back, then a new session, the carry not taken, and no issue left."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    begun = await begin(rig, route)
    gate = opened_at_the_end(hold_the_next_setup(monkeypatch))
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    assert rig.entry is not None
    assert list(rig.hass.data[integration.CARRY_KEY]) == [rig.entry.entry_id]
    assert begun.all_since(rig, route) == begun.keep

    await pass_time(rig, 70)  # past the window, and the device's own lapse
    assert rig.hass.data.get(integration.CARRY_KEY, {}) == {}  # dropped, not left for the setup
    assert issue(rig, HAND_BACK_OWED) is None  # the setup in progress follows its own rules
    assert begun.all_since(rig, route) == begun.keep
    assert not rig.sim.plant.override_active(rig.now())

    gate.open.set()
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    assert TAKEN_UP not in caplog.text
    assert_the_owed_hand_back_then_a_new_session(route, begun.tail(rig, route), begun.before)
    assert_taken_up_cleanly(rig)
    await rig.advance(180)
    assert issue(rig, HAND_BACK_OWED) is None


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_carry_the_setup_takes_in_time_raises_no_issue_at_the_windows_end(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    opened_at_the_end: Any,
    caplog: pytest.LogCaptureFixture,
    route: Route,
) -> None:
    """The new setup takes the carry five seconds after the unload: no "hand-back owed" issue is
    ever raised, not at the end of the window either; nothing is handed back — no lowest water,
    no ``CS=0``, no ``CH`` other than the keep-alive's — and control holds the boiler throughout
    with one loop. The carry is gone from memory once taken."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    begun = await begin(rig, route)
    gate = opened_at_the_end(hold_before_the_unit(monkeypatch))
    rig.hass.config_entries.async_update_entry(rig.entry, options=control_changed_much(rig))
    await gate.held()
    assert rig.hass.data.get(integration.CARRY_KEY, {}) == {}  # taken at the setup's start
    await pass_time(rig, 5, step=5.0)
    gate.open.set()
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    assert TAKEN_UP in caplog.text
    assert issue(rig, HAND_BACK_OWED) is None
    await rig.advance(120)  # past the window's end, wherever the check stands
    assert issue(rig, HAND_BACK_OWED) is None
    assert rig.hass.data.get(integration.CARRY_KEY, {}) == {}
    tail = begun.tail(rig, route)
    assert ("setpoint", 0.0) not in tail
    assert ("setpoint", route.whole_hand_back()[0][1]) not in tail
    assert rig.sim.plant.override_active(rig.now())
    assert_taken_up_cleanly(rig)
    journal = kinds(rig)
    assert "handed_back" not in journal[journal.index("kept_at_save") :]


@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_home_assistant_stopping_before_the_windows_end_raises_no_issue_and_writes_nothing(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    route: Route,
) -> None:
    """R4.4: Home Assistant begins to stop while the carry waits for a setup that does not come
    (a disable landed after the unload; the writer is gone). Past the window nothing is raised
    by this path — the next start follows today's rules, which make the hand-back that is owed —
    and nothing is written to the boiler: the device lets go by itself."""
    begun = await begin(rig, route)
    assert rig.entry is not None
    disable_in_the_gap(monkeypatch)
    await save(rig, control_changed_much(rig))
    assert rig.entry.state is ConfigEntryState.NOT_LOADED
    rig.hass.set_state(CoreState.stopping)
    try:
        await pass_time(rig, 90)
        assert issue(rig, HAND_BACK_OWED) is None
        assert begun.all_since(rig, route) == begun.keep
        assert not rig.sim.plant.override_active(rig.now())  # the device let go by itself
    finally:
        rig.hass.set_state(CoreState.running)  # the fixture's own teardown stops it for good
