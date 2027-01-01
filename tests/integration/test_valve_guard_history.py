"""W61.9 (``docs/en/development/plans/plan-w61-enough-flow.md``, "What tells something wrong
today, and its cure"; the contract ``research/2026-12-31-plan-w61/contract-wave4.md``, sections 0,
2, 8, 10): what the plugin holds back gets into the history live, and out of it into the analyses
and the alarms.

Live, the control unit records one value of ``History.held`` at each step: ``held`` where wanted
heat was kept back (valves too closed, a valve not read, the outdoor cut-off), ``opening`` while
only a relay's opening is waited for, ``idle`` where a hold kept back heat nobody wanted, ``none``
where nothing is held — and unknown (``None``) where control does not know. With the limit of open
valves and the cut-off both off no series is kept at all. The stored copy and the rebuild from the
recorder are in ``test_valve_guard_history_copy.py``.

Written from the plan and the contract, not from the code. The rig is the control tests'.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler.core.alarms import AlarmKind
from custom_components.vtherm_smart_boiler.core.history import History, HoldKind
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .cutoff_support import with_cutoff
from .guard_support import with_guard
from .harness import BOILER_ENTITIES, analyse_now
from .test_boiler_decider import install_vt, other_decider
from .test_control import EXPECTED, Rig, add_current_entry, options, rig, set_up  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ANY_HOLD = {HoldKind.HELD, HoldKind.IDLE, HoldKind.OPENING, HoldKind.SHOWN}


def now() -> float:
    return dt_util.utcnow().timestamp()


def history(rig: Rig) -> History:
    assert rig.entry is not None
    return rig.entry.runtime_data.history


def kinds(rig: Rig) -> list[Any]:
    """The values of the held series in order, each change once."""
    return [sample.value for sample in history(rig).held]


async def begin(
    rig: Rig,
    *,
    guard: bool = True,
    cutoff: bool = False,
    control: bool = True,
    signals: tuple[Signal, ...] = (),
    decider: bool = False,
    **settings: Any,
) -> None:
    """The entry set up with the limit of open valves and the outdoor cut-off as given, control
    switched on and let run for two steps; ``signals``: more of the boiler's signals mapped.
    ``decider``: VT asks a central boiler decider and another plugin holds the place (W61.13): a
    room that calls stands for VT's call, so a helper off in a hold is the plugin's own word; with
    none, VT asks nobody and its helper off is its own "off"."""
    if decider:
        install_vt(rig.hass).register_central_boiler_decider(other_decider())
    entry_options = with_cutoff(
        with_guard(options(rig.zones), valve_guard=guard, **settings), outdoor_cutoff=cutoff
    )
    entry_options["signals"] = {
        **entry_options["signals"],
        **{signal.value: BOILER_ENTITIES[signal] for signal in signals},
    }
    await set_up(rig, add_current_entry(rig, entry_options))
    if control:
        await rig.switch(True)
    await rig.advance(30)


def heating_held(rig: Rig) -> Any:
    return rig.state("binary_sensor", "heating_held")


def heating_held_absent(rig: Rig) -> bool:
    """Whether the entry has no "Heating held" sensor now (it is not made with both options off)."""
    return not any(
        state.entity_id.endswith("heating_held")
        for state in rig.hass.states.async_all("binary_sensor")
    )


# --- the kinds, live --------------------------------------------------------------------------


async def test_valves_too_closed_while_a_room_calls_is_a_hold_that_kept_heat_back(rig: Rig) -> None:
    """Valves at 20 % with the start at 50 and the room calling: the step records "held"; the
    sensor says on with its reason; the history reads it as a hold that kept wanted heat back, for
    the analyses too. Once the valves reach the start the hold ends: "none"."""
    rig.zones.give_valves("living", 20)
    await begin(rig)
    await rig.advance(60)
    assert kinds(rig)[-1] is HoldKind.HELD
    assert heating_held(rig).state == "on"
    assert heating_held(rig).attributes["reason"] == "valves_too_closed"
    assert history(rig).hold_at(now()) is HoldKind.HELD
    assert history(rig).held_back(now())
    assert history(rig).held_wanted_s(now() - 50, now()) == pytest.approx(50, abs=12)
    rig.zones.set_valve("living", 80)
    await rig.advance(30)
    assert kinds(rig)[-1] is HoldKind.NONE
    assert heating_held(rig).state == "off"
    assert not history(rig).held_back(now())
    assert history(rig).held_wanted_s(now() - 20, now()) == 0


async def test_a_valve_not_read_while_its_room_asks_is_held_as_wanted(rig: Rig) -> None:
    """The lock (R5): a room asks and its valve cannot be read — nothing is told of it as a
    "no demand": it is a hold that kept wanted heat back, its reason the lock's."""
    rig.zones.give_valves("living", None)
    await begin(rig)
    await rig.advance(60)
    assert kinds(rig)[-1] is HoldKind.HELD
    assert heating_held(rig).attributes["reason"] == "valves_not_known"
    assert history(rig).hold_at(now()) is HoldKind.HELD
    rig.zones.set_valve("living", 80)  # read again, and enough
    await rig.advance(30)
    assert kinds(rig)[-1] is HoldKind.NONE


async def test_a_hold_that_kept_back_heat_nobody_wanted_is_idle_and_counts_no_wanted_time(
    rig: Rig,
) -> None:
    """The valves are too closed and no room asks: "idle" — a hold, yet no wanted heat kept back:
    it is a hold for the analyses that look at whether SB's command made a stop, and none of the
    wanted time."""
    rig.zones.give_valves("living", 20)
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await begin(rig)
    await rig.advance(120)
    assert kinds(rig)[-1] is HoldKind.IDLE
    assert HoldKind.HELD not in kinds(rig)
    assert history(rig).hold_at(now()) is HoldKind.IDLE
    assert history(rig).held_back(now())
    assert history(rig).held_wanted_s(now() - 100, now()) == 0


async def test_the_cutoff_holds_wanted_heat_in_the_same_series(rig: Rig) -> None:
    """Guard off, cut-off on: a warm day while a room calls is "held" — and the cut-off's own
    series says it too. The day cools: "none"."""
    rig.outdoor = 25.0
    rig.live()
    await begin(rig, guard=False, cutoff=True)
    await rig.advance(120)
    assert kinds(rig)[-1] is HoldKind.HELD
    last_cutoff = history(rig).outdoor_cutoff.last
    assert last_cutoff is not None
    assert last_cutoff.value is True
    assert heating_held(rig).state == "on"
    assert heating_held(rig).attributes["reason"] == "outdoor_cutoff"
    assert history(rig).held_back(now())
    assert history(rig).held_wanted_s(now() - 100, now()) == 0  # the cut-off's own left out
    rig.outdoor = 5.0
    rig.live()
    await rig.advance(130)
    assert kinds(rig)[-1] is HoldKind.NONE
    assert not history(rig).held_back(now())


async def test_the_cutoff_holding_while_no_room_calls_is_idle(rig: Rig) -> None:
    rig.outdoor = 25.0
    rig.live()
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await begin(rig, guard=False, cutoff=True)
    await rig.advance(120)
    assert kinds(rig)[-1] is HoldKind.IDLE
    assert HoldKind.HELD not in kinds(rig)


async def test_a_relay_still_opening_is_an_opening_and_it_ends_as_none(rig: Rig) -> None:
    """R12: a relay that is on for less than the opening time, its room calling, is no hold but
    a wait: "opening" — a kind of its own, heat wanted. After the time it is "none"."""
    rig.zones.give_relays("living", ["off"], device_active=False)
    await begin(rig)
    rig.hass.states.async_set("switch.fake_living_relay_0", "on")
    rig.zones.say_device_active("living", True)
    await rig.advance(30)
    assert kinds(rig)[-1] is HoldKind.OPENING
    assert heating_held(rig).state == "off"  # the sensor does not call it a hold
    assert history(rig).hold_at(now()) is HoldKind.OPENING
    await rig.advance(240)  # past the opening time of 3 minutes
    assert kinds(rig)[-1] is HoldKind.NONE
    assert history(rig).hold_at(now()) is HoldKind.NONE


async def test_nothing_held_is_recorded_as_none_and_never_as_a_hold(rig: Rig) -> None:
    rig.zones.give_valves("living", 80)
    await begin(rig)
    await rig.advance(120)
    assert set(kinds(rig)) <= {None, HoldKind.NONE}
    assert kinds(rig)[-1] is HoldKind.NONE
    assert heating_held(rig).state == "off"
    assert not history(rig).held_back(now())


async def test_a_room_that_asks_through_each_opening_reading_gives_each_kind_once_per_change(
    rig: Rig,
) -> None:
    """The series keeps a change, not each step: a hold of ten minutes is two samples in all."""
    rig.zones.give_valves("living", 20)
    await begin(rig)
    await rig.advance(600)
    assert kinds(rig).count(HoldKind.HELD) == 1
    assert kinds(rig)[-1] is HoldKind.HELD


# --- control that does not know or does not control -------------------------------------------


async def test_control_off_holds_nothing_whatever_the_valves_say(rig: Rig) -> None:
    """Control never switched on: SB holds nothing, so nothing is told as held — also with the
    valves at 20 % and a room calling. The sensor is off."""
    rig.zones.give_valves("living", 20)
    await begin(rig, control=False)
    await rig.advance(120)
    assert not set(kinds(rig)) & ANY_HOLD
    assert heating_held(rig).state == "off"
    assert not history(rig).held_back(now())


async def test_control_switched_off_in_a_hold_ends_the_hold_in_the_history(rig: Rig) -> None:
    rig.zones.give_valves("living", 20)
    await begin(rig)
    await rig.advance(60)
    assert kinds(rig)[-1] is HoldKind.HELD
    await rig.switch(False)
    await rig.advance(60)
    assert kinds(rig)[-1] is HoldKind.NONE
    assert not history(rig).held_back(now())


async def test_data_lost_in_a_hold_is_never_told_as_a_hold_and_nor_is_the_hand_back(
    rig: Rig,
) -> None:
    """The boiler's flow lost: control waits for data, then hands back after five minutes. SB
    holds nothing then — the history holds no hold through it, and after it none."""
    rig.zones.give_valves("living", 20)
    await begin(rig)
    await rig.advance(60)
    assert kinds(rig)[-1] is HoldKind.HELD
    rig.flow = None
    rig.live()
    await rig.advance(60)
    assert rig.state("sensor", "control_state").state == "waiting_data"
    assert kinds(rig)[-1] not in ANY_HOLD
    assert not history(rig).held_back(now())
    await rig.advance(300)
    assert rig.state("sensor", "control_state").state == "handed_back"
    assert kinds(rig)[-1] is HoldKind.NONE
    assert not history(rig).held_back(now())


async def test_a_step_that_fails_in_a_hold_is_not_known_and_the_hold_does_not_last(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A step of control that fails: the sensor is unavailable and the history says "not known"
    from then on — never the hold kept standing, never "none". The analyses read no hold there."""
    rig.zones.give_valves("living", 20)
    await begin(rig)
    await rig.advance(60)
    assert kinds(rig)[-1] is HoldKind.HELD

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(control_module, "loop_step", broken)
    await rig.advance(30)
    assert heating_held(rig).state == "unavailable"
    assert kinds(rig)[-1] is None
    assert history(rig).hold_at(now()) is None
    assert not history(rig).held_back(now())
    assert history(rig).held_wanted_s(now() - 20, now()) == 0


# --- the limit and the cut-off, on and off ----------------------------------------------------


@pytest.mark.parametrize(
    ("guard", "cutoff", "kept"),
    [(True, False, True), (False, True, True), (True, True, True), (False, False, False)],
    ids=["guard", "cutoff", "both", "neither"],
)
async def test_the_series_is_kept_where_the_guard_or_the_cutoff_is_on_and_not_at_all_else(
    rig: Rig, guard: bool, cutoff: bool, kept: bool
) -> None:
    """Both off: no series at all — nothing is named, every analysis reads as before W61 — and
    the sensor "Heating held" is not made. One of them on: a sample at each change."""
    rig.zones.give_valves("living", 80)
    await begin(rig, guard=guard, cutoff=cutoff)
    await rig.advance(60)
    assert (len(history(rig).held) > 0) is kept
    assert history(rig).holds_told is kept  # the series says something only where it is kept
    assert not set(kinds(rig)) & ANY_HOLD
    if not kept:
        assert len(history(rig).holds(now() - 3600, now())) == 0
        assert heating_held_absent(rig)


async def test_both_off_records_nothing_even_where_valves_are_shut_and_a_room_calls(
    rig: Rig,
) -> None:
    rig.zones.give_valves("living", 20)
    await begin(rig, guard=False, cutoff=False)
    await rig.advance(300)
    assert len(history(rig).held) == 0
    assert not history(rig).held_back(now())


async def test_the_guard_switched_on_in_the_middle_starts_the_series_and_off_ends_its_hold(
    rig: Rig,
) -> None:
    """Both off: no series. The limit saved on (the entry reloads): its holds come in. Saved off
    again in the middle of a hold: the hold does not stand on — the history says it ended."""
    rig.zones.give_valves("living", 20)
    await begin(rig, guard=False, cutoff=False)
    await rig.advance(60)
    assert len(history(rig).held) == 0
    assert rig.entry is not None
    on = with_guard(dict(rig.entry.options), valve_guard=True)
    rig.hass.config_entries.async_update_entry(rig.entry, options=on)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(250)  # heating was on: the limit stops it once the sum stays low for its wait
    assert kinds(rig)[-1] is HoldKind.HELD
    assert history(rig).hold_at(now()) is HoldKind.HELD
    off = with_guard(dict(rig.entry.options), valve_guard=False)
    rig.hass.config_entries.async_update_entry(rig.entry, options=off)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(90)
    assert kinds(rig)[-1:] in ([], [HoldKind.NONE], [None])  # the hold does not stand on
    assert not history(rig).held_back(now())
    assert heating_held_absent(rig)


async def test_the_cutoff_switched_off_in_the_middle_of_its_hold_does_not_leave_it_standing(
    rig: Rig,
) -> None:
    rig.outdoor = 25.0
    rig.live()
    await begin(rig, guard=False, cutoff=True)
    await rig.advance(120)
    assert kinds(rig)[-1] is HoldKind.HELD
    assert rig.entry is not None
    off = with_cutoff(dict(rig.entry.options), outdoor_cutoff=False)
    rig.hass.config_entries.async_update_entry(rig.entry, options=off)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(90)
    assert not history(rig).held_back(now())
    assert kinds(rig)[-1:] in ([], [HoldKind.NONE], [None])  # the hold does not stand on


# --- the analyses --------------------------------------------------------------------------------


async def swing(rig: Rig, count: int, *, held_s: float = 130.0, wait_min: int = 1) -> None:
    """``count`` times: the valves too closed, heating held ``held_s`` with VT's helper off by SB's
    "no"; the valves open, VT calls, the flame comes ten seconds after and burns 45 s; the valves
    close, the limit stops heating after its wait, the helper goes off and the flame out."""
    zones = rig.zones
    for _ in range(count):
        zones.set_valve("living", 20)
        await rig.advance(held_s)
        zones.set_valve("living", 80)
        zones.set_helper("on")
        await rig.advance(10)
        rig.flame = True
        await rig.advance(45)
        zones.set_valve("living", 20)
        await rig.advance(wait_min * 60 + 5)
        zones.set_helper("off")
        rig.flame = False
        await rig.advance(10)


async def frequent_starts(rig: Rig) -> Any:
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    await analyse_now(coordinator)
    await coordinator.async_refresh()
    await rig.hass.async_block_till_done()
    return rig.state("binary_sensor", f"alarm_{AlarmKind.FREQUENT_STARTS.value}")


async def test_starts_the_limit_makes_are_named_as_its_own_and_the_finding_names_the_limit(
    rig: Rig,
) -> None:
    """Sixteen swings in 70 minutes, each start coming after a hold of over two minutes that let
    go: the frequent-starts finding says the limit makes them (cause "holds"), most starts are
    counted as after a hold, and VT's setup is not blamed."""
    rig.zones.give_valves("living", 80)
    await begin(rig, valve_guard_wait_min=1, decider=True)
    rig.zones.set_helper("off")
    await swing(rig, 16)
    alarm = await frequent_starts(rig)
    assert alarm.state == "on"
    by_trigger = alarm.attributes["starts_by_trigger"]
    assert by_trigger["hold"] > sum(by_trigger.values()) / 2
    assert alarm.attributes["cause"] == "holds"
    # A burn the limit cut is a short burn all the same: the boiler wears whoever ended it.
    short = rig.state("sensor", "short_burn_share")
    assert float(short.state) > 50.0
    assert float(short.attributes["under_3_min"]) > 50.0


async def test_the_same_swings_with_holds_too_short_to_count_do_not_name_the_limit(
    rig: Rig,
) -> None:
    """Negative: the holds are under two minutes — the ordinary morning start, where a room's
    valve opens and lets the guard go — so no start is the limit's and the finding never says so."""
    rig.zones.give_valves("living", 80)
    await begin(rig, valve_guard_wait_min=1, decider=True)
    rig.zones.set_helper("off")
    await swing(rig, 16, held_s=50.0)
    alarm = await frequent_starts(rig)
    assert alarm.attributes.get("starts_by_trigger", {}).get("hold", 0) == 0
    assert alarm.attributes.get("cause") != "holds"


async def test_the_finding_names_the_limit_only_where_its_holds_are_most_of_the_starts(
    rig: Rig,
) -> None:
    """Mixed: sixteen swings of which one in three follows a long hold and the others the short
    kind. The long ones are counted as the limit's — and are a minority: the finding does not
    name the limit."""
    rig.zones.give_valves("living", 80)
    await begin(rig, valve_guard_wait_min=1, decider=True)
    rig.zones.set_helper("off")
    for index in range(16):
        await swing(rig, 1, held_s=130.0 if index % 3 == 0 else 50.0)
    alarm = await frequent_starts(rig)
    by_trigger = alarm.attributes["starts_by_trigger"]
    assert 0 < by_trigger["hold"] < sum(by_trigger.values()) / 2
    assert alarm.attributes.get("cause") != "holds"


# --- the long burn -----------------------------------------------------------------------------


def short_room(rig: Rig) -> None:
    """The living room fully open and two kelvin short of its setpoint, not warming."""
    rig.zones.set(
        "living",
        current_temperature=19.0,
        temperature=21.0,
        hvac_action="heating",
        valve_open_percent=100,
        on_percent=1.0,
    )


async def run_for(rig: Rig, seconds: float, step: float = 60.0) -> None:
    """A look every ``step`` seconds: the room short, the flow at the setpoint control wrote, the
    modulation high — a burn that does not reach the rooms."""
    elapsed = 0.0
    while elapsed < seconds:
        short_room(rig)
        assert rig.entry is not None
        requested = rig.entry.runtime_data.control.status.requested
        rig.flow = requested if requested else EXPECTED
        rig.boiler.set(Signal.MODULATION, 60.0)
        await rig.advance(step, step=step)
        await rig.entry.runtime_data.async_refresh()
        elapsed += step


def long_burn(rig: Rig) -> Any:
    found = [
        state
        for state in rig.hass.states.async_all("binary_sensor")
        if state.entity_id.endswith("long_burn_without_warming")
    ]
    assert len(found) == 1
    return found[0]


def long_run(rig: Rig) -> Any:
    assert rig.entry is not None
    return rig.entry.runtime_data.long_run


async def burning(rig: Rig, valve: int = 100) -> None:
    """The limit on with its wait at one minute, the valves open, VT calling, the flame on."""
    rig.zones.give_valves("living", valve)
    short_room(rig)
    await begin(rig, valve_guard_wait_min=1, signals=(Signal.MODULATION,), decider=True)
    rig.zones.set_helper("on")
    rig.flame = True


async def held_through(rig: Rig, hold_s: float) -> None:
    """The valves close: the limit turns heating off after its wait, VT's helper goes off by
    SB's own "no" and the boiler stops; ``hold_s`` later they open, VT calls, the flame is back
    a minute after."""
    rig.zones.set_valve("living", 20)
    await run_for(rig, 90)
    rig.zones.set_helper("off")
    rig.flame = False
    await run_for(rig, hold_s - 90)
    rig.zones.set_valve("living", 100)
    rig.zones.set_helper("on")
    await run_for(rig, 60)
    rig.flame = True


async def test_a_real_long_burn_is_still_told_with_the_limit_on(rig: Rig) -> None:
    """The room short for three hours of flame, the water at its setpoint: the finding comes —
    the limit changes nothing of a burn that nothing held."""
    await burning(rig)
    await run_for(rig, 2.75 * 3600)
    assert long_burn(rig).state == "off"
    await run_for(rig, 0.75 * 3600)
    assert long_burn(rig).state == "on"
    assert long_burn(rig).attributes["reason"] == "water_too_cool"


@pytest.mark.parametrize(
    ("before_h", "hold_min", "after_min", "told"),
    [
        (2.75, 20, 25, True),  # 2 h 45 + 25 min of flame: over three hours, the hold not counted
        (2.5, 20, 25, False),  # the same wall time, the hold counted out: 2 h 55 — under
        (2.75, 40, 25, False),  # a hold over its half hour ends the run: 25 min of a new one
    ],
    ids=["run_goes_on", "hold_not_counted", "run_ended_by_a_long_hold"],
)
async def test_a_hold_in_a_burn_ends_no_run_adds_nothing_to_it_and_over_half_an_hour_ends_it(
    rig: Rig, before_h: float, hold_min: int, after_min: int, told: bool
) -> None:
    """The limit stops heating in a burn and VT's helper goes off by SB's own "no": it is no end of
    the request. A hold up to half an hour in all leaves the run standing and out of its length; a
    longer one ends it, as rooms that cooled through it must not be told as the water too cool."""
    await burning(rig)
    await run_for(rig, before_h * 3600)
    await held_through(rig, hold_min * 60)
    # The run stands through a hold of up to half an hour; a longer one has ended it.
    assert (long_run(rig).burning_since is not None) is (hold_min <= 30)
    await run_for(rig, after_min * 60)
    assert (long_burn(rig).state == "on") is told


@pytest.mark.parametrize(
    ("holds", "told"),
    [(2, True), (3, False)],
    ids=["twice_in_all_under_half_an_hour", "three_times_over_it"],
)
async def test_the_limit_letting_go_and_holding_again_counts_its_held_time_in_all(
    rig: Rig, holds: int, told: bool
) -> None:
    """A burn that the limit holds back again and again, twelve minutes each, five minutes of
    flame between: the run goes on while the held time in all is under half an hour (two holds:
    the finding comes); a third hold takes it over and ends the run (nothing told)."""
    await burning(rig)
    await run_for(rig, 2.75 * 3600)
    for _ in range(holds - 1):
        await held_through(rig, 12 * 60)
        await run_for(rig, 5 * 60)
    await held_through(rig, 12 * 60)
    await run_for(rig, 25 * 60)
    assert (long_burn(rig).state == "on") is told


async def test_vts_delay_after_a_hold_is_no_end_of_the_run(rig: Rig) -> None:
    """After a hold the valves open, yet VT's helper stays off through its activation delay (it
    announced 120 s) and the flame is out: the run stands through it, as through the hold — the
    burn before and after it is one, and the finding comes."""
    await burning(rig)
    await run_for(rig, 2.75 * 3600)
    rig.zones.set_valve("living", 20)
    await run_for(rig, 90)
    rig.zones.set_helper("off")
    rig.flame = False
    await run_for(rig, 10 * 60)
    rig.zones.set_valve("living", 100)  # the limit lets go; VT waits its delay anew
    rig.hass.bus.async_fire(
        "versatile_thermostat_central_boiler_event", {"delayed_activation_sec": 120}
    )
    await run_for(rig, 120)
    assert long_run(rig).burning_since is not None  # the run stands through the delay
    rig.zones.set_helper("on")
    await run_for(rig, 60)
    rig.flame = True
    await run_for(rig, 25 * 60)
    assert long_burn(rig).state == "on"


async def test_a_hold_without_a_flame_is_no_long_burn_and_a_real_burn_after_it_still_is(
    rig: Rig,
) -> None:
    """Four hours held, the rooms cold and short, nothing burning: no finding — a hold is not a
    burn. The valves open and the boiler burns three and a half hours without reaching the
    rooms: the finding comes, as it does after any hold."""
    rig.zones.give_valves("living", 20)
    short_room(rig)
    await begin(rig, valve_guard_wait_min=1, signals=(Signal.MODULATION,))
    rig.zones.set_helper("off")
    await run_for(rig, 4 * 3600)
    assert long_burn(rig).state == "off"
    assert long_run(rig).burning_since is None
    rig.zones.set_valve("living", 100)
    rig.zones.set_helper("on")
    await run_for(rig, 60)
    rig.flame = True
    await run_for(rig, 3.5 * 3600)
    assert long_burn(rig).state == "on"
