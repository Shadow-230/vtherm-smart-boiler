"""W67: the limits near freezing at control's level (``core.controller.decide``): what is written
to the boiler, what VT is answered and the reason, on the relay path and the water path.

Written from ``docs/en/development/plans/plan-w67-limits-near-freezing.md`` (F1 to F5, "Tests":
"Core"), not from the code. The house: ``cold`` on a valve in percent, asking, VT calling for it;
``hall`` on a valve, shut, asking nothing. X is 50, Y 25, the wait 2 minutes, a relay's opening time
3 minutes. A room near freezing (below 7 °C, until 9 °C) that asks, is not outside, is not on the
list of rooms that keep the limits and whose own valve is not surely shut (above 5 %) lifts the
limits: the boiler heats for VT's call, VT is answered no "no". VT must still call, and every other
rule stands.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.controller import (
    HA_STARTING,
    ControlConfig,
    ControlDecision,
    ControlInputs,
    ControlMode,
    HeldReason,
    Reason,
)
from custom_components.vtherm_smart_boiler.core.least_times import PauseConfig
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardStatus

from .valve_guard_support import (
    CUT,
    HOUR,
    PATHS,
    WITH_KEPT,
    guard_room,
    heats,
    off,
    relay,
    relay_zone,
    run,
    seq,
    step,
    stopped_zone,
    valve,
    with_guard,
    zone,
)

FREE = GuardStatus.FREE
TOO_CLOSED = HeldReason.VALVES_TOO_CLOSED
W_S = 120.0  # the wait before the stop


def house(
    t: float,
    *,
    cold: dict | None = None,
    cold_valve: float | None = 10.0,
    hall_valve: float | None = 0.0,
    hall_calls: bool = False,
    **kw,
) -> ControlInputs:
    """One step: ``cold`` at 6 °C asking, its valve at ``cold_valve`` (``None``: not read); the
    hall's valve at ``hall_valve``, asking while ``hall_calls``. VT calls where a room asks."""
    fields = {"temperature": 6.0} | (cold or {})
    kw.setdefault("zones", (zone(t, True, "cold", **fields), zone(t, hall_calls, "hall")))
    kw.setdefault(
        "openings",
        (
            guard_room("cold", valve("cold-v", cold_valve)),
            guard_room("hall", valve("hall-v", hall_valve)),
        ),
    )
    return step(t, **kw)


def lifts(decision: ControlDecision) -> bool:
    """Heating for VT's call with the limits lifted by the cold room, VT not answered "no"."""
    return (
        heats(decision)
        and decision.mode is ControlMode.HEATING
        and decision.guard.status is FREE
        and decision.guard.lifted_by == ("cold",)
        and Reason.DEMAND in decision.reasons
        and not {Reason.VALVES_TOO_CLOSED, Reason.VALVES_NOT_KNOWN} & set(decision.reasons)
        and decision.held is None
        and decision.may_start is True
    )


def holds(decision: ControlDecision) -> bool:
    """Off by the limit: too few valves open, VT answered "no", nothing lifted."""
    return (
        off(decision)
        and decision.mode is ControlMode.IDLE
        and Reason.VALVES_TOO_CLOSED in decision.reasons
        and decision.held is TOO_CLOSED
        and decision.may_start is False
        and decision.guard.lifted_by == ()
    )


def by_time(steps, config: ControlConfig, state=None) -> dict[float, ControlDecision]:
    _state, decisions = run(steps, config, state)
    return {one.now: d for one, d in zip(steps, decisions, strict=True)}


# --- F2, F3: a room at 6 °C, its valve at 10 %, VT calling ---------------------------------------


@PATHS
def test_a_room_at_6_with_its_valve_at_10_heats_at_once_and_for_an_hour(config) -> None:
    """The sum of 10 is far below X: with no lift nothing would start; lifted, it heats at the
    first step and goes on for an hour, although the sum stays below Y (neither wait runs)."""
    steps = seq(0.0, HOUR, house)
    found = by_time(steps, config)
    assert all(lifts(found[float(t)]) for t in range(0, 3601, 10))
    assert {d.guard.sum_pct for d in found.values()} == {10.0}
    assert {(d.guard.start, d.guard.stop) for d in found.values()} == {(50.0, 25.0)}
    assert {d.guard.small_rooms for d in found.values()} == {()}
    assert {d.guard.all_pct for d in found.values()} == {None}
    held = by_time(steps, with_guard(config, frost_kept=("cold",)))
    assert all(holds(d) for d in held.values())


@PATHS
@pytest.mark.parametrize(
    ("temperature", "lifted"),
    [(-5.0, True), (3.0, True), (6.9, True), (7.0, False), (7.1, False), (20.0, False)],
)
def test_the_edge_of_frost_is_7_from_nothing_known(config, temperature, lifted) -> None:
    _state, [decision] = run([house(0.0, cold={"temperature": temperature})], config)
    assert (lifts if lifted else holds)(decision)


@PATHS
@pytest.mark.parametrize(("valve_open", "lifted"), [(0.0, False), (5.0, False), (5.1, True)])
def test_the_own_valve_must_be_above_5_percent(config, valve_open, lifted) -> None:
    _state, [decision] = run([house(0.0, cold_valve=valve_open)], config)
    assert (lifts if lifted else holds)(decision)


@PATHS
def test_a_valve_shut_at_the_closed_position_of_vt_is_no_way(config) -> None:
    opening = valve("cold-v", 30.0, shut_at=30.0)
    one = house(0.0, openings=(guard_room("cold", opening), guard_room("hall", valve("hall-v", 0))))
    _state, [decision] = run([one], config)
    assert holds(decision)


@PATHS
def test_all_valves_shut_nothing_starts_however_cold(config) -> None:
    """The cold room's own valve surely shut: no water can reach it, and the limit stands."""
    found = by_time(seq(0.0, 2 * HOUR, lambda t: house(t, cold_valve=0.0, hall_valve=0.0)), config)
    assert all(holds(d) for d in found.values())


@PATHS
def test_the_cold_rooms_valve_shut_and_another_rooms_at_10_is_held(config) -> None:
    """Another room's opening is no way for the cold one."""
    one = house(0.0, cold_valve=0.0, hall_valve=10.0, hall_calls=True)
    _state, [decision] = run([one], config)
    assert holds(decision)
    assert decision.guard.sum_pct == 10.0


@PATHS
def test_a_room_at_6_but_asking_nothing_lifts_nothing(config) -> None:
    """At its setpoint, its share 0: no water for it. Another room calls, its valve at 25 %, the
    cold valve at 10 %: 35, below X, held."""
    quiet = zone(0.0, False, "cold", temperature=6.0)
    one = house(0.0, zones=(quiet, zone(0.0, True, "hall")), hall_valve=25.0)
    _state, [decision] = run([one], config)
    assert holds(decision)
    assert decision.guard.sum_pct == 35.0


@PATHS
def test_a_room_switched_off_in_vt_at_3_degrees_lifts_nothing(config) -> None:
    off_room = zone(0.0, False, "cold", temperature=3.0, heating_enabled=False)
    one = house(0.0, zones=(off_room, zone(0.0, True, "hall")), hall_valve=25.0)
    _state, [decision] = run([one], config)
    assert holds(decision)
    stopped = replace(stopped_zone(0.0, "cold"), temperature=3.0)
    one = house(0.0, zones=(stopped, zone(0.0, True, "hall")), hall_valve=25.0)
    _state, [decision] = run([one], config)
    assert holds(decision)


@PATHS
def test_a_room_outside_the_boiler_lifts_nothing(config) -> None:
    """A garage the user took out of the boiler's rooms: never a reason to heat."""
    outside = replace(config, outside_zones=frozenset({"cold"}))
    _state, [decision] = run([house(0.0, hall_calls=True, hall_valve=25.0)], outside)
    assert decision.guard.lifted_by == ()
    assert not heats(decision)


@PATHS
def test_a_room_on_the_list_keeps_the_limits_all_winter(config) -> None:
    """The garage, always below 7 °C, on the list: the limit holds at 3 °C for four hours; with
    the room not on it, it heats at once."""
    kept = with_guard(config, frost_kept=("cold",))
    found = by_time(
        seq(0.0, 4 * HOUR, lambda t: house(t, cold={"temperature": 3.0}), every=60.0), kept
    )
    assert all(holds(d) for d in found.values())
    _state, [lifted] = run([house(0.0, cold={"temperature": 3.0})], config)
    assert lifts(lifted)


@PATHS
def test_a_list_that_names_other_rooms_keeps_nothing_of_this_one(config) -> None:
    other = with_guard(config, frost_kept=("hall", "garage"))
    _state, [decision] = run([house(0.0)], other)
    assert lifts(decision)


@PATHS
def test_one_of_two_rooms_back_at_9_the_other_lifts_alone(config) -> None:
    """``cold`` at 6 °C asks with a way; ``attic`` at 9.5 °C asks and is shut: the lift is the
    cold room's alone (the warm room is not named)."""
    attic = zone(0.0, True, "attic", temperature=9.5)
    both = house(
        0.0,
        zones=(zone(0.0, True, "cold", temperature=6.0), attic, zone(0.0, False, "hall")),
        openings=(
            guard_room("cold", valve("cold-v", 10.0)),
            guard_room("attic", valve("attic-v", 0.0)),
            guard_room("hall", valve("hall-v", 0.0)),
        ),
    )
    _state, [decision] = run([both], config)
    assert decision.guard.lifted_by == ("cold",)
    assert heats(decision)


# --- F1 in the step: 7 to 9 °C -------------------------------------------------------------------


@PATHS
def test_near_ends_at_9_and_the_burn_after_the_wait(config) -> None:
    """At 8.9 °C the burn goes on, at 9.0 °C the limit counts again at once: the sum stands below Y
    and the burn ends after the wait, not at once — the wait begins as the lift ends."""
    steps = seq(0.0, 600.0, lambda t: house(t, cold={"temperature": 6.9}))
    steps += seq(610.0, 1200.0, lambda t: house(t, cold={"temperature": 8.9}))
    steps += seq(1210.0, 1800.0, lambda t: house(t, cold={"temperature": 9.0}))
    found = by_time(steps, config)
    assert all(lifts(found[float(t)]) for t in range(0, 1210, 10))
    for t in range(1210, 1330, 10):
        assert heats(found[float(t)]), t
        assert found[float(t)].guard.lifted_by == ()
        assert found[float(t)].guard.status is FREE
    assert all(holds(found[float(t)]) for t in range(1330, 1801, 10))


@PATHS
def test_before_a_start_9_degrees_holds_at_once_and_8_9_still_heats(config) -> None:
    """Followed at every step, VT calling or not: a room that fell to 6.9 while VT was below its
    thresholds is near when VT calls at 8.9; at 9.0 the start sum is asked for."""

    def fall(t: float, temperature: float, calls: bool) -> ControlInputs:
        return house(
            t,
            cold={"temperature": temperature},
            vt_heat=calls,
            vt_would_call=calls,
            rooms_decide=True,
        )

    quiet = seq(0.0, 300.0, lambda t: fall(t, 6.9, False))
    state, decisions = run(quiet, config)
    assert not any(heats(d) for d in decisions)
    _state, [warmer] = run([fall(310.0, 8.9, True)], config, state)
    assert warmer.guard.lifted_by == ("cold",)
    assert heats(warmer)
    _state, [warm] = run([fall(310.0, 9.0, True)], config, state)
    assert holds(warm)


@PATHS
def test_vt_not_calling_nothing_heats_at_3_degrees_for_hours(config) -> None:
    """The lift takes no call into its own hands: VT below its thresholds, the reason is VT's."""
    steps = seq(
        0.0,
        2 * HOUR,
        lambda t: house(
            t, cold={"temperature": 3.0}, vt_heat=False, vt_would_call=False, rooms_decide=True
        ),
        every=60.0,
    )
    _state, decisions = run(steps, config)
    assert all(off(d) for d in decisions)
    assert {ControlMode.IDLE} == {d.mode for d in decisions}
    assert all(Reason.NO_DEMAND in d.reasons for d in decisions)
    assert not any(Reason.VALVES_TOO_CLOSED in d.reasons for d in decisions)


# --- F3: the relay ------------------------------------------------------------------------------


def on_a_relay(t: float, *, on: bool | None = True, since: float | None = 0.0, **kw):
    """The cold room on a relay, at 6 °C, asking; the hall as in ``house``."""
    cold = relay_zone(t, True, "cold", temperature=6.0)
    hall = zone(t, False, "hall")
    openings = (
        guard_room("cold", relay("cold-r", on, since)),
        guard_room("hall", valve("hall-v", 0.0)),
    )
    return step(t, zones=(cold, hall), openings=openings, **kw)


@PATHS
def test_a_relay_just_on_is_an_ordinary_start_and_then_free_in_a_burn(config) -> None:
    """Opening: off until the relay has had its 3 minutes, as at 20 °C; then it heats and goes on —
    the sum is 100 once it has opened, 0 before."""
    cold = by_time(seq(0.0, 1800.0, on_a_relay), config)
    warm = by_time(
        seq(
            0.0,
            1800.0,
            lambda t: replace(
                on_a_relay(t),
                zones=(relay_zone(t, True, "cold", temperature=20.0), zone(t, False, "hall")),
            ),
        ),
        config,
    )
    for t in range(0, 180, 10):
        assert off(cold[float(t)]), t
        assert off(warm[float(t)]), t
        assert cold[float(t)].guard.status is GuardStatus.OPENING
        assert cold[float(t)].guard.lifted_by == ("cold",)
        assert Reason.VALVES_OPENING in cold[float(t)].reasons
    assert all(heats(cold[float(t)]) for t in range(180, 1801, 10))
    assert all(heats(warm[float(t)]) for t in range(180, 1801, 10))


@PATHS
def test_a_relay_off_lifts_nothing(config) -> None:
    """Its room asks, the relay is in its off part: no water for it now."""
    _state, [decision] = run([on_a_relay(0.0, on=False)], config)
    assert decision.guard.lifted_by == ()
    assert not heats(decision)


@PATHS
def test_a_relay_not_read_cannot_tell_its_opening_and_has_a_way(config) -> None:
    """In the cold the room that cannot be read gets the heat it asks for."""
    _state, [decision] = run([on_a_relay(0.0, on=None)], config)
    assert decision.guard.lifted_by == ("cold",)
    assert decision.guard.status is FREE
    assert heats(decision)


# --- F3, F5: the lock --------------------------------------------------------------------------


@PATHS
def test_a_lock_in_another_room_lifts_with_the_cold_rooms_way_and_stands_without_it(config) -> None:
    """The hall asks and its valve cannot be read: a lock, as ever, where the cold room's own valve
    is surely shut; with it open the cold room is heated and nothing is locked."""
    blind = {"hall_valve": None, "hall_calls": True}
    _state, [shut] = run([house(0.0, cold_valve=0.0, **blind)], config)
    assert off(shut)
    assert shut.guard.status is GuardStatus.LOCKED
    assert shut.guard.lock_rooms == ("hall",)
    assert Reason.VALVES_NOT_KNOWN in shut.reasons
    assert shut.held is HeldReason.VALVES_NOT_KNOWN
    assert shut.guard.lifted_by == ()
    _state, [open_way] = run([house(0.0, **blind)], config)
    assert heats(open_way)
    assert open_way.guard.status is FREE
    assert open_way.guard.lock_rooms == ()
    assert open_way.guard.lifted_by == ("cold",)
    assert open_way.held is None


@PATHS
def test_the_lock_ends_as_the_lift_begins_also_where_vt_does_not_call(config) -> None:
    """The limit then keeps nothing back, and that VT does not call is VT's: the guard is free, with
    no lock to tell of."""
    quiet = {"vt_heat": False, "vt_would_call": False, "rooms_decide": True}
    blind = {"hall_valve": None, "hall_calls": True}
    found = by_time(
        [
            *seq(0.0, 200.0, lambda t: house(t, cold_valve=0.0, **blind, **quiet)),
            house(210.0, **blind, **quiet),
        ],
        config,
    )
    assert found[200.0].guard.status is GuardStatus.LOCKED
    lifted = found[210.0]
    assert lifted.guard.status is FREE
    assert lifted.guard.lock_rooms == ()
    assert lifted.guard.lifted_by == ("cold",)
    assert not heats(lifted)
    assert Reason.NO_DEMAND in lifted.reasons


@PATHS
def test_a_valve_of_the_cold_room_not_read_is_a_way_and_not_a_lock(config) -> None:
    """Its opening cannot be told: it may be open, and it is cold."""
    _state, [decision] = run([house(0.0, cold_valve=None)], config)
    assert lifts(decision)


# --- F5: what stays -------------------------------------------------------------------------------


@PATHS
def test_the_least_pause_still_waits(config) -> None:
    """Heat is held for the pause as ever; then the lifted room heats."""
    steps = seq(0.0, 600.0, lambda t: house(t, restored_stop=-60.0))
    pausing = replace(config, least_pause=PauseConfig(True, 5))
    found = by_time(steps, pausing)
    for t in range(0, 240, 10):
        assert off(found[float(t)])
        assert Reason.LEAST_PAUSE in found[float(t)].reasons
        assert found[float(t)].held is HeldReason.LEAST_PAUSE
    assert all(lifts(found[float(t)]) for t in range(240, 601, 10))


@PATHS
def test_the_outdoor_cutoff_still_holds(config) -> None:
    cfg = replace(config, outdoor_cutoff=CUT)
    _state, [decision] = run([house(0.0, outdoor_sensor=25.0)], cfg)
    assert off(decision)
    assert Reason.OUTDOOR_CUTOFF in decision.reasons
    assert decision.held is HeldReason.OUTDOOR_CUTOFF


@PATHS
def test_the_boilers_fault_still_stops_it(config) -> None:
    _state, [decision] = run([house(0.0, boiler_fault=True)], config)
    assert off(decision)
    assert decision.mode is ControlMode.BOILER_FAULT
    assert Reason.BOILER_FAULT in decision.reasons
    assert decision.may_start is False


@PATHS
def test_vts_stopped_still_holds_nothing_heats(config) -> None:
    cold = replace(stopped_zone(0.0, "cold"), temperature=3.0)
    one = house(0.0, zones=(cold, stopped_zone(0.0, "hall")))
    _state, [decision] = run([one], config)
    assert off(decision)
    assert Reason.NO_DEMAND in decision.reasons
    assert decision.guard.lifted_by == ()


# --- F1: no reading, the hour ------------------------------------------------------------------

SILENT = {"temperature": None, "room_sensor_lost": True}


@PATHS
def test_a_thermometer_that_goes_silent_gives_the_limits_back_after_an_hour(config) -> None:
    """Read at 6 °C until 590 s, then nothing: the burn goes on for the hour since the last reading,
    and at the step that ends it the limit counts again: the burn ends after the wait."""
    steps = seq(0.0, 590.0, house) + seq(600.0, 4800.0, lambda t: house(t, cold=SILENT))
    found = by_time(steps, config)
    assert all(heats(found[float(t)]) for t in range(0, 4310, 10))
    assert all(found[float(t)].guard.lifted_by == ("cold",) for t in range(0, 4190, 10))
    assert found[4190.0].guard.lifted_by == ()
    assert all(holds(found[float(t)]) for t in range(4310, 4801, 10))


@PATHS
def test_a_room_never_known_near_is_not_made_near_by_silence(config) -> None:
    """At 20 °C and then silent for hours: nothing known, never near."""
    steps = seq(0.0, 590.0, lambda t: house(t, cold={"temperature": 20.0}))
    steps += seq(600.0, 4800.0, lambda t: house(t, cold=SILENT), every=60.0)
    _state, decisions = run(steps, config)
    assert all(holds(d) for d in decisions)


@PATHS
def test_a_thermometer_that_hangs_and_still_shows_a_value_is_believed_while_vt_believes_it(
    config,
) -> None:
    """One that still shows 6 °C, trusted, fresh: it is taken as any reading — the guide says so."""
    found = by_time(seq(0.0, 5 * HOUR, house, every=60.0), config)
    assert all(lifts(d) for d in found.values())


@PATHS
@pytest.mark.parametrize("temperature", [float("nan"), float("inf"), -31.0, 46.0, None])
def test_a_reading_that_is_no_room_temperature_lifts_nothing_from_nothing_known(
    config, temperature
) -> None:
    _state, [decision] = run([house(0.0, cold={"temperature": temperature})], config)
    assert holds(decision)


@PATHS
def test_a_reading_not_fresh_is_no_reading(config) -> None:
    """Read 3 °C a quarter of an hour ago and more: nothing known before, no lift; fresh, it
    lifts."""
    cfg = replace(config, zone_max_age_s=900.0)
    one = house(0.0, cold={"temperature": 3.0})
    cold, hall = one.zones
    old = replace(one, zones=(replace(cold, reported_at=-901.0), hall))
    _state, [decision] = run([old], cfg)
    assert not heats(decision)
    assert decision.guard.lifted_by == ()
    _state, [fresh] = run([one], cfg)
    assert lifts(fresh)


@WITH_KEPT
def test_a_restart_in_a_burn_goes_on_for_a_cold_room_measured_before_it(config, kept) -> None:
    """F1: 6 °C, VT measured it ten minutes before the start and not since: the kept "heat" goes on
    through the start. Measured two hours before, nothing is known: the burn ends after the wait."""

    def after(t: float, measured: float) -> ControlInputs:
        cold = {"temperature": 6.0, "room_sensor_lost": True, "temperature_at": measured}
        extra = {"blockers": (HA_STARTING,)} if t < 120.0 else {}
        return house(t, cold=cold, restored_command=kept, restored_rooms=True, **extra)

    cfg = with_guard(config, wait_min=10)
    _state, decisions = run(seq(0.0, 1800.0, lambda t: after(t, -600.0)), cfg)
    assert all(heats(d) for d in decisions)
    assert decisions[-1].guard.lifted_by == ("cold",)
    found = by_time(seq(0.0, 1800.0, lambda t: after(t, -7200.0)), cfg)
    assert heats(found[590.0])
    assert all(off(found[float(t)]) for t in range(600, 1801, 10))
    assert all(found[float(t)].guard.lifted_by == () for t in range(0, 1801, 10))


# --- the marks: none counts while lifted --------------------------------------------------------


@PATHS
def test_a_marked_room_heats_alone_while_it_lifts_and_waits_on_the_list(config) -> None:
    """W66's mark does not count where the room lifts; with the room on the list it does."""
    marked = with_guard(config, small_rooms=("cold",))

    def bath(t: float) -> ControlInputs:
        return on_a_relay(t)

    found = by_time(seq(0.0, 600.0, bath), marked)
    assert all(heats(found[float(t)]) for t in range(180, 601, 10))
    assert all(found[float(t)].guard.small_rooms == () for t in range(0, 601, 10))
    kept = with_guard(config, small_rooms=("cold",), frost_kept=("cold",))
    found = by_time(seq(0.0, 600.0, bath), kept)
    assert not any(heats(d) for d in found.values())
    assert {d.guard.status for d in found.values()} == {GuardStatus.SMALL_ROOMS}
    assert all(Reason.SMALL_ROOMS_WAIT in d.reasons for d in found.values())


# --- a relay that cycles, a way only opening in a burn ------------------------------------------


def cycling(t: float, on_s: float, period: float, hall_percent: float, **kw) -> ControlInputs:
    """The cold room (6 °C, asking) on a relay that is on for the first ``on_s`` seconds of every
    ``period``; the hall asks with its valve at ``hall_percent``."""
    phase = t % period
    on = phase < on_s
    changed = t - phase + (0.0 if on else on_s)
    cold = relay_zone(t, True, "cold", temperature=6.0)
    hall = zone(t, True, "hall", valve_open=hall_percent / 100.0)
    openings = (
        guard_room("cold", relay("cold-r", on, changed)),
        guard_room("hall", valve("hall-v", hall_percent)),
    )
    return step(t, zones=(cold, hall), openings=openings, **kw)


def cycle_config(config: ControlConfig) -> ControlConfig:
    return with_guard(config, wait_min=10)


@PATHS
def test_a_relay_on_a_minute_and_a_half_in_five_never_opens_and_the_burn_is_held(config) -> None:
    """F3: a burn started by the hall's valve at 60 %, then at 8 %, which keeps the call up below
    Y. The cold room's relay is on 1.5 minutes of every 5, never long enough to open: the wait of
    10 minutes runs through the on parts, and once it is over the burn is held in an off part, and
    nothing starts again."""

    def make(t: float) -> ControlInputs:
        return cycling(t, 90.0, 300.0, 60.0 if t < 100.0 else 8.0)

    found = by_time(seq(0.0, HOUR, make), cycle_config(config))
    assert all(heats(found[float(t)]) for t in range(0, 700, 10))
    assert off(found[700.0])
    assert found[700.0].held is TOO_CLOSED
    assert found[700.0].may_start is False
    assert not any(heats(found[float(t)]) for t in range(700, 3601, 10))


@PATHS
def test_a_relay_on_five_minutes_in_ten_opens_and_the_burn_goes_on(config) -> None:
    """The same house, the relay on 5 of every 10 minutes: it has opened after 3, the wait ends
    at each opening and the off parts are shorter than the wait: the burn goes on."""

    def make(t: float) -> ControlInputs:
        return cycling(t, 300.0, 600.0, 60.0 if t < 100.0 else 8.0)

    found = by_time(seq(0.0, HOUR, make), cycle_config(config))
    assert all(heats(found[float(t)]) for t in range(0, 3601, 10))


@PATHS
def test_a_burn_that_ends_while_the_relay_is_still_opening_is_judged_opening(config) -> None:
    """The step that ends the burn (VT stops calling) is judged twice, the second time as no burn:
    the cold room's relay has been on a minute, its way is only opening, the sum is 8: opening."""

    def make(t: float) -> ControlInputs:
        return cycling(t, 600.0, 1200.0, 60.0 if t < 20.0 else 8.0, vt_heat=t < 70.0)

    found = by_time(seq(0.0, 90.0, make), config)
    assert heats(found[60.0])
    assert found[60.0].guard.status is FREE
    assert off(found[70.0])
    assert found[70.0].guard.status is GuardStatus.OPENING
    assert found[70.0].guard.lifted_by == ("cold",)


# --- L63: several cold rooms on relays that take turns -----------------------------------------
#
# A way that is only opening (a relay on for less than its opening time) puts the hold off by one
# opening time at most (plan W67, F3, W68.7): relays that take turns, none on long enough, must not
# keep the burn together for ever against shut valves.

OPEN_S = 180.0  # a relay's opening time, 3 minutes
BURN_AT = 100.0  # from here the third room's valve is at its low opening


def last_change(t: float, begin: float, on_s: float, period: float) -> float:
    """When a relay that is on for ``on_s`` seconds from ``begin`` of every ``period`` last
    changed, at ``t``."""
    phase = t % period
    base = t - phase
    if phase >= begin + on_s:
        return base + begin + on_s
    if phase >= begin:
        return base + begin
    return base - period + begin + on_s


def turns(t: float, rooms: int, on_s: float, period: float, low: float, **kw) -> ControlInputs:
    """``rooms`` cold rooms (6 °C, asking) on relays that are on for ``on_s`` seconds of every
    ``period``, each after the one before it; the third room (20 °C, asking) on a valve at 60 % and
    from ``BURN_AT`` at ``low`` percent. VT calls throughout: a room that asks calls."""
    zones, openings = [], []
    for index in range(rooms):
        begin = index * on_s
        on = begin <= t % period < begin + on_s
        name = f"cold{index}"
        zones.append(relay_zone(t, True, name, temperature=6.0))
        changed = last_change(t, begin, on_s, period)
        openings.append(guard_room(name, relay(f"{name}-r", on, changed)))
    percent = 60.0 if t < BURN_AT else low
    zones.append(zone(t, True, "hall", valve_open=percent / 100.0))
    openings.append(guard_room("hall", valve("hall-v", percent)))
    return step(t, zones=tuple(zones), openings=tuple(openings), **kw)


TURNS = pytest.mark.parametrize(
    ("rooms", "on_s", "period"),
    [(2, 90.0, 180.0), (3, 100.0, 300.0), (2, 150.0, 300.0)],
    ids=["two 90 of 180", "three 100 of 300", "two 150 of 300"],
)
WAITS = pytest.mark.parametrize("wait_min", [2, 10], ids=["wait 2", "wait 10"])
LOW = pytest.mark.parametrize("low", [8.0, 0.0], ids=["third valve 8", "third valve 0"])


@PATHS
@TURNS
@WAITS
@LOW
def test_cold_rooms_on_relays_that_take_turns_end_the_burn_at_the_wait_plus_one_opening_time(
    config, rooms, on_s, period, wait_min, low
) -> None:
    """No relay is ever on for 3 minutes, so none opens a valve: the sum stays below Y. The burn
    goes on for the whole wait, is held by the wait and one opening time at the latest, and nothing
    lights it again for the rest of the hour. What the boiler is sent: "heat" until then, "off"
    after, never "heat" again."""
    cfg = with_guard(config, wait_min=wait_min)
    found = by_time(seq(0.0, HOUR, lambda t: turns(t, rooms, on_s, period, low)), cfg)
    wait_s = wait_min * 60.0
    never_cut = BURN_AT + wait_s - 10.0
    latest = BURN_AT + wait_s + OPEN_S
    assert all(heats(found[float(t)]) for t in range(0, int(never_cut) + 1, 10))
    assert all(found[float(t)].guard.lifted_by for t in range(0, 3601, 10))
    for t in range(int(latest), 3601, 10):
        decision = found[float(t)]
        assert off(decision), t
        assert decision.mode is ControlMode.IDLE, t
        assert decision.guard.status is GuardStatus.OPENING, t
        assert Reason.VALVES_OPENING in decision.reasons, t
    assert not any(heats(found[float(t)]) for t in range(int(latest), 3601, 10))
    assert {d.guard.sum_pct for t, d in found.items() if t >= BURN_AT} == {low}


@PATHS
@TURNS
def test_the_same_house_with_warm_rooms_ends_the_burn_at_the_wait_alone(
    config, rooms, on_s, period
) -> None:
    """The contrast: the rooms at 20 °C take turns the same way, and the burn ends at the wait, no
    later: the opening time is added only where a cold room's way is opening."""

    def warm(t: float) -> ControlInputs:
        one = turns(t, rooms, on_s, period, 8.0)
        return replace(one, zones=tuple(replace(z, temperature=20.0) for z in one.zones))

    found = by_time(seq(0.0, HOUR, warm), config)
    assert all(heats(found[float(t)]) for t in range(0, int(BURN_AT + W_S), 10))
    assert off(found[BURN_AT + W_S])
    assert not any(heats(found[float(t)]) for t in range(int(BURN_AT + W_S), 3601, 10))
    assert {d.guard.lifted_by for d in found.values()} == {()}


def with_a_steady_relay(t: float, switched_on: float) -> ControlInputs:
    """``turns`` for two rooms 90 seconds of 180 with the third valve at 8 %, and one more cold
    room whose relay is on from ``switched_on`` for good."""
    base = turns(t, 2, 90.0, 180.0, 8.0)
    on = t >= switched_on
    steady = relay_zone(t, True, "steady", temperature=6.0)
    opening = guard_room("steady", relay("steady-r", on, switched_on if on else t))
    return replace(base, zones=(*base.zones, steady), openings=(*base.openings, opening))


@PATHS
@WAITS
def test_a_relay_that_stays_on_for_its_whole_opening_time_keeps_the_burn(config, wait_min) -> None:
    """The other side: one cold room's relay is switched on just before the wait ends and stays
    on. It has opened by the end of the wait and one opening time, so a way is there, no wait runs
    and the burn goes on for the hour: every step is sent "heat"."""
    cfg = with_guard(config, wait_min=wait_min)
    on_at = BURN_AT + wait_min * 60.0 - 10.0
    found = by_time(seq(0.0, HOUR, lambda t: with_a_steady_relay(t, on_at)), cfg)
    assert all(heats(d) for d in found.values())
    assert all(d.guard.status is FREE for d in found.values())
    for t, decision in found.items():
        if t >= on_at + OPEN_S:
            assert decision.guard.below_since is None, t
            assert "steady" in decision.guard.lifted_by, t


@PATHS
@WAITS
def test_a_relay_that_opens_after_the_hold_lights_the_boiler_again(config, wait_min) -> None:
    """A relay switched on only after the wait: the burn is held at the wait and one opening time;
    the relay opens ten seconds later, the valves add up to more than X, and the boiler is lit
    again and goes on. Off once, then "heat" to the end."""
    cfg = with_guard(config, wait_min=wait_min)
    on_at = BURN_AT + wait_min * 60.0 + 10.0
    found = by_time(seq(0.0, HOUR, lambda t: with_a_steady_relay(t, on_at)), cfg)
    held_at = BURN_AT + wait_min * 60.0 + OPEN_S
    opened = on_at + OPEN_S
    assert opened == held_at + 10.0
    assert all(heats(found[float(t)]) for t in range(0, int(held_at), 10))
    assert off(found[held_at])
    assert found[held_at].guard.status is GuardStatus.OPENING
    assert all(heats(found[float(t)]) for t in range(int(opened), 3601, 10))


@PATHS
@TURNS
def test_with_an_opening_time_of_zero_a_relay_that_is_on_is_a_way_and_the_burn_goes_on(
    config, rooms, on_s, period
) -> None:
    """Opening time 0 minutes (the field's lowest): a relay that is on is open at once, so one is
    always a way where the rooms take turns; nothing is held, and every step is sent "heat". No
    time is added to any wait, as no way is ever only opening."""
    cfg = with_guard(config, opening_min=0)
    found = by_time(seq(0.0, HOUR, lambda t: turns(t, rooms, on_s, period, 8.0)), cfg)
    assert all(heats(d) for d in found.values())
    assert all(d.guard.status is FREE for d in found.values())
    assert all(d.guard.lifted_by for d in found.values())
    assert {d.guard.below_since for t, d in found.items() if t > BURN_AT} == {None}


@PATHS
def test_the_burn_of_cold_rooms_that_take_turns_ends_once_in_four_hours(config) -> None:
    """Four hours, the third valve shut: the boiler is sent "heat" no more after the hold."""
    found = by_time(seq(0.0, 4 * HOUR, lambda t: turns(t, 2, 90.0, 180.0, 0.0)), config)
    assert not any(heats(d) for t, d in found.items() if t >= BURN_AT + W_S + OPEN_S)
    assert sum(1 for d in found.values() if off(d)) > 1000


# --- L56: a cold room that never tells its opening ----------------------------------------------


def plain_cold(t: float, *, tells: bool, **kw) -> ControlInputs:
    """The only room that asks is a cold one (6.5 °C) on a plain head: VT tells no share and no
    valve, it heats. ``tells``: whether its type could tell an opening at all; the hall is shut."""
    cold = zone(t, True, "cold", temperature=6.5, valve_open=None, on_percent=None, calling=True)
    openings = (guard_room("cold", tells=tells), guard_room("hall", valve("hall-v", 0.0)))
    return step(t, zones=(cold, zone(t, False, "hall")), openings=openings, **kw)


@PATHS
@pytest.mark.parametrize("tells", [False, True], ids=["plain head", "names no device"])
def test_a_cold_room_that_never_tells_its_opening_lifts_the_limits_and_is_heated(
    config, tells
) -> None:
    """Its opening cannot be told, and it is cold and asks: the guard cannot say that its way is
    shut, so it is heated, not locked; the hour through."""
    found = by_time(seq(0.0, HOUR, lambda t: plain_cold(t, tells=tells), every=30.0), config)
    for decision in found.values():
        assert heats(decision)
        assert decision.guard.status is FREE
        assert decision.guard.lifted_by == ("cold",)
        assert decision.guard.lock_rooms == ()
        assert Reason.VALVES_NOT_KNOWN not in decision.reasons
        assert decision.held is None
        assert decision.may_start is True


@PATHS
@pytest.mark.parametrize("tells", [False, True], ids=["plain head", "names no device"])
def test_the_same_room_on_the_list_of_rooms_that_keep_the_limits_is_locked(config, tells) -> None:
    """On the list nothing is lifted: the room that asks and cannot tell its opening locks heating,
    and nothing is sent but "off"; VT is answered no, with the lock's reason."""
    kept = with_guard(config, frost_kept=("cold",))
    found = by_time(seq(0.0, HOUR, lambda t: plain_cold(t, tells=tells), every=30.0), kept)
    for decision in found.values():
        assert off(decision)
        assert decision.guard.status is GuardStatus.LOCKED
        assert decision.guard.lock_rooms == ("cold",)
        assert decision.guard.lifted_by == ()
        assert Reason.VALVES_NOT_KNOWN in decision.reasons
        assert decision.held is HeldReason.VALVES_NOT_KNOWN
        assert decision.may_start is False


@PATHS
def test_a_room_that_never_tells_and_is_not_cold_is_locked_as_ever(config) -> None:
    """At 7.0 °C and up, nothing known before, the limits stand and the lock with them."""
    for degrees in (7.0, 12.0):
        one = plain_cold(0.0, tells=False)
        cold = replace(one.zones[0], temperature=degrees)
        _state, [decision] = run([replace(one, zones=(cold, one.zones[1]))], config)
        assert off(decision)
        assert decision.guard.status is GuardStatus.LOCKED
        assert decision.guard.lifted_by == ()


# --- a list of rooms wrongly given --------------------------------------------------------------


@PATHS
@pytest.mark.parametrize("kept", [("",), ("Cold",), ("climate.cold",), ("cold ", "cold2")])
def test_a_list_that_names_no_room_of_the_house_keeps_nothing(config, kept) -> None:
    _state, [decision] = run([house(0.0)], with_guard(config, frost_kept=kept))
    assert lifts(decision)


@PATHS
def test_the_limit_off_or_unusable_has_nothing_to_lift(config) -> None:
    for broken in (
        with_guard(config, on=False),
        with_guard(config, start=float("nan")),
        replace(config, valve_guard=None),
    ):
        _state, [decision] = run([house(0.0)], broken)
        assert heats(decision)
        assert decision.guard.lifted_by == ()
