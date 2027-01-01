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

from .cutoff_support import with_cutoff
from .guard_support import with_guard
from .harness import analyse_now
from .test_control import Rig, add_current_entry, options, rig, set_up  # noqa: F401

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
    rig: Rig, *, guard: bool = True, cutoff: bool = False, control: bool = True, **settings: Any
) -> None:
    """The entry set up with the limit of open valves and the outdoor cut-off as given, control
    switched on and let run for two steps."""
    entry_options = with_cutoff(
        with_guard(options(rig.zones), valve_guard=guard, **settings), outdoor_cutoff=cutoff
    )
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
    await begin(rig, valve_guard_wait_min=1)
    rig.zones.set_helper("off")
    await swing(rig, 16)
    alarm = await frequent_starts(rig)
    assert alarm.state == "on"
    by_trigger = alarm.attributes["starts_by_trigger"]
    assert by_trigger["hold"] > sum(by_trigger.values()) / 2
    assert alarm.attributes["cause"] == "holds"


async def test_the_same_swings_with_holds_too_short_to_count_do_not_name_the_limit(
    rig: Rig,
) -> None:
    """Negative: the holds are under two minutes — the ordinary morning start, where a room's
    valve opens and lets the guard go — so no start is the limit's and the finding never says so."""
    rig.zones.give_valves("living", 80)
    await begin(rig, valve_guard_wait_min=1)
    rig.zones.set_helper("off")
    await swing(rig, 16, held_s=50.0)
    alarm = await frequent_starts(rig)
    assert alarm.attributes.get("starts_by_trigger", {}).get("hold", 0) == 0
    assert alarm.attributes.get("cause") != "holds"
