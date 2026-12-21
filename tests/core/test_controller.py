"""The controller state machine: precedence, hand-back, data problems, heating decisions."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import replace
from itertools import pairwise

import pytest

from custom_components.vtherm_smart_boiler.core.alarms import (
    BOILER_FAULT_HOLD_S,
    fault_counts,
    fault_holds,
    fault_stops,
    follow_fault,
)
from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.comfort_rules import (
    HELD_S,
    TRIM_DAY_K,
    TRIM_MAX_K,
    RoomPace,
    StartsBaseline,
)
from custom_components.vtherm_smart_boiler.core.controller import (
    _LIMIT_REASON,
    CORRECTION_DAY_K,
    CORRECTION_LIMIT_S,
    CORRECTION_MAX_K,
    HA_STARTING,
    MAX_STEP_S,
    OUTAGE_BACK_REPEAT_S,
    OUTAGE_BACK_S,
    OUTAGE_LOST_S,
    OUTAGE_REPEAT_S,
    OUTAGE_WINDOW_S,
    SHORT_K,
    VT_DELAY_MARGIN_S,
    VT_DELAY_MAX_S,
    VT_OFF_HOLD_S,
    BoilerCommand,
    ControlConfig,
    ControlDecision,
    ControlInputs,
    ControlMode,
    ControlState,
    OutageWindow,
    Reason,
    bad_time,
    clock_due,
    clock_start,
    decide,
    fallback_setpoint,
    follow_outage,
    is_short,
    reset_correction,
    stopped_by_central_mode,
)
from custom_components.vtherm_smart_boiler.core.curve import (
    HeatingCurve,
    OutdoorSource,
    OutdoorState,
)
from custom_components.vtherm_smart_boiler.core.demand import zone_wants_heat
from custom_components.vtherm_smart_boiler.core.limits import FlowLimits, LimitCode
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.zone_watch import (
    GRACE_S,
    NO_ZONE_ISSUE_S,
    RECOGNITION_S,
    vt_unknown_issue_due,
)

MIN = 60.0
CURVE = HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.0)
CONFIG = ControlConfig(curve=CURVE, ramp_k_per_min=None)


def zone(t: float, **kw) -> ZoneState:
    kw.setdefault("heating_enabled", True)
    kw.setdefault("temperature", 20.0)
    kw.setdefault("target", 21.0)
    kw.setdefault("valve_open", 0.6)
    return ZoneState("z", reported_at=t, **kw)


def vt_count(zones: Iterable[ZoneState], t: float) -> bool:
    """VT's central boiler with its count of 1 (I12): on while a known zone calls."""
    return any(z.is_known(t, None) and zone_wants_heat(z) for z in zones)


def inputs(t: float, **kw) -> ControlInputs:
    """A step's inputs; VT's decision, unless given, as VT's central boiler with a count of 1
    would set its helper (I12)."""
    kw.setdefault("enabled", True)
    kw.setdefault("flame", False)
    kw.setdefault("dhw", False)
    kw.setdefault("outdoor_sensor", 5.0)
    kw.setdefault("zones", (zone(t),))
    kw.setdefault("starts", ())  # rule 3: the starts known, none (the flame steady)
    kw.setdefault("vt_heat", vt_count(kw["zones"], t))
    return ControlInputs(now=t, **kw)


def run(steps, config: ControlConfig = CONFIG, state: ControlState | None = None):
    """The steps from ``state``. Rule 5 judges the outdoor temperature's rate by an hour of
    readings: one without any is given the first step's reading an hour before it — the
    comfort correction's own rule 5 tests start without."""
    state = state or ControlState()
    first = steps[0].outdoor_sensor if steps else None
    if not state.outdoor_seen and first is not None:
        state = replace(state, outdoor_seen=((steps[0].now - HOUR, first),))
    decisions = []
    for step in steps:
        state, decision = decide(state, step, config)
        decisions.append(decision)
    return state, decisions


def stepped(start: float, stop: float, step: float = 10.0) -> list[float]:
    """Control's steps: every ``step`` seconds from ``start`` up to, not including, ``stop``."""
    return [start + i * step for i in range(round((stop - start) / step))]


def test_disabled_writes_nothing_and_hands_back_nothing() -> None:
    _state, [decision] = run([inputs(0.0, enabled=False)])
    assert decision.mode is ControlMode.DISABLED
    assert decision.command is None
    assert not decision.hand_back


def test_heating_follows_the_curve() -> None:
    state, [decision] = run([inputs(0.0)])
    assert decision.mode is ControlMode.HEATING
    assert decision.command == BoilerCommand(True, pytest.approx(CURVE.flow(5.0)))
    assert Reason.DEMAND in decision.reasons
    assert Reason.OUTDOOR_SENSOR in decision.reasons
    assert state.controlling


def test_switching_off_hands_back_once() -> None:
    _state, decisions = run([inputs(0.0), inputs(30.0, enabled=False), inputs(60.0, enabled=False)])
    assert [d.hand_back for d in decisions] == [False, True, False]
    assert decisions[1].command is None


def test_missing_precondition_hands_back() -> None:
    _state, decisions = run([inputs(0.0), inputs(30.0, blockers=("no_hand_back",))])
    assert decisions[1].mode is ControlMode.NOT_ALLOWED
    assert decisions[1].hand_back


def test_alarm_hand_back_is_latched_until_a_new_session() -> None:
    state, decisions = run(
        [
            inputs(0.0),
            inputs(30.0, hand_back_alarms=("pressure_low",)),
            inputs(60.0),  # the alarm cleared: still handed back
            inputs(90.0, blockers=("x",)),
            inputs(120.0),
        ]
    )
    assert decisions[1].hand_back
    # P-48: the latch comes before a blocker — the status still lists the blocker.
    assert [d.mode for d in decisions[1:]] == [ControlMode.HANDED_BACK] * 4
    assert state.latched_by == ("pressure_low",)  # the cause stays with the latch
    # Control being off does not clear it (e.g. a switch not restored after a restart): only the
    # user switching control off and on again, which starts a new session.
    state, decisions = run([inputs(150.0, enabled=False), inputs(180.0)], state=state)
    assert decisions[1].mode is ControlMode.HANDED_BACK
    assert state.latched_by == ("pressure_low",)
    _state, decisions = run([inputs(210.0)], state=ControlState())
    assert decisions[0].mode is ControlMode.HEATING


def test_an_alarm_during_a_blocker_still_latches() -> None:
    """T-49 (P-48): a step with a transient blocker and an alarm set to hand back latches, with
    the alarm as its cause; the next step, the blocker gone, stays handed back."""
    state, decisions = run(
        [
            inputs(0.0),
            inputs(30.0, blockers=("vt_central_boiler_unknown",), hand_back_alarms=("x",)),
            inputs(60.0),
        ]
    )
    assert decisions[1].hand_back
    assert decisions[1].mode is ControlMode.HANDED_BACK
    assert state.latched
    assert state.latched_by == ("x",)
    assert decisions[2].mode is ControlMode.HANDED_BACK
    assert decisions[2].command is None


def test_a_clip_holds_the_comfort_correction() -> None:
    """While the boiler holds the water lower than asked (its own limit), the correction does
    not rise: a clip is never learned (X1, principle 13)."""
    config = ControlConfig(
        curve=CURVE, ramp_k_per_min=None, decision_interval_s=60.0, comfort_correction=True
    )
    for clipped, rises in ((True, False), (False, True)):
        state = ControlState()
        t = 0.0
        while t <= 7200.0:
            short = zone(t, temperature=19.0, valve_open=1.0)
            step = inputs(t, zones=(short,), clipped=clipped, flame=True)
            state, _ = decide(state, step, config)
            t += 10.0
        assert (state.correction > 0.0) is rises


def test_vt_modes_act_through_the_zones() -> None:
    """VT applies its central mode to the zones; the plugin sees only their demand. With every
    zone stopped there is no demand: heating off and no hand-back — control goes on. A stopped
    room near freezing is not heated by the plugin, its valve closed or open: frost protection
    is VT's (I12.10, decision 4)."""

    def stopped(t: float, **kw: float) -> tuple[ZoneState, ...]:
        kw.setdefault("valve_open", 0.0)
        return (zone(t, heating_enabled=False, device_active=False, **kw),)

    _state, decisions = run(
        [
            inputs(0.0),
            inputs(10.0, zones=stopped(10.0), flame=True),
            inputs(130.0, zones=stopped(130.0, temperature=4.0), flame=True),
            inputs(140.0, zones=stopped(140.0, temperature=4.0, valve_open=1.0), flame=True),
        ]
    )
    assert [d.hand_back for d in decisions] == [False] * 4
    # VT's "off" held 2 min while the flame burns (I12.23, I17.1, I26.1)
    assert decisions[1].mode is ControlMode.HEATING
    for decision in decisions[2:]:
        assert decision.mode is ControlMode.IDLE
        assert decision.command is not None
        assert not decision.command.ch_enable


def test_stale_boiler_link_writes_nothing_and_keeps_control() -> None:
    """A stale step writes nothing; a stale spell far short of the loss (X2) keeps control, and
    the next fresh step writes at once — the minute's wait is only for a link that was lost."""
    state, decisions = run([inputs(0.0), inputs(30.0, boiler_link=False), inputs(60.0)])
    assert decisions[1].mode is ControlMode.WAITING_DATA
    assert decisions[1].command is None
    assert not decisions[1].hand_back
    assert not any(d.link_lost for d in decisions)
    assert decisions[2].command is not None  # decided again at once
    assert state.controlling


def test_control_takes_the_boiler_only_with_a_read_back_value() -> None:
    """P-21 (V5): on a gateway path control takes the boiler only once the read-back that shows
    a hand-back got through holds a value — until then nothing is written, waiting for data;
    then control takes the boiler."""
    state, decisions = run(
        [inputs(0.0, read_back_known=False), inputs(10.0, read_back_known=False), inputs(20.0)]
    )
    assert [d.mode for d in decisions[:2]] == [ControlMode.WAITING_DATA] * 2
    assert all(d.command is None and not d.hand_back for d in decisions[:2])
    assert decisions[0].reasons == (Reason.READ_BACK_UNKNOWN,)
    assert decisions[2].command is not None
    assert state.controlling


def test_a_read_back_lost_while_controlling_is_no_hand_back_by_itself() -> None:
    """P-21, negative: once controlling, a read-back that turns unknown is not judged here —
    control goes on; the boiler link (flame, flow) decides a hand-back."""
    _state, decisions = run(
        [inputs(0.0), inputs(10.0, read_back_known=False), inputs(400.0, read_back_known=False)]
    )
    assert all(d.command is not None and not d.hand_back for d in decisions)
    config = replace(CONFIG, stale_hand_back_s=300.0)
    _state, decisions = run(
        [
            inputs(0.0),
            *(inputs(t, read_back_known=False, boiler_link=False) for t in stepped(10.0, 320.0)),
        ],
        config,
    )
    assert [d.hand_back for d in decisions].count(True) == 1  # the stale link's
    assert decisions[-1].hand_back
    assert Reason.BOILER_LINK_STALE in decisions[-1].reasons


def test_no_demand_is_idle() -> None:
    _state, [decision] = run([inputs(0.0, zones=(zone(0.0, valve_open=0.0),))])
    assert decision.mode is ControlMode.IDLE
    assert decision.command is not None
    assert not decision.command.ch_enable
    assert Reason.NO_DEMAND in decision.reasons


def test_the_decision_says_whether_a_zone_calls() -> None:
    """Decision 2 of 0.2.3 (SB-01): "no sign the boiler heats" counts only while a zone calls
    — the zones' demand, whatever control does with it; unknown zones call for nothing."""
    _state, [calling] = run([inputs(0.0)])
    assert calling.calling
    _state, [satisfied] = run([inputs(0.0, zones=(zone(0.0, valve_open=0.0),))])
    assert not satisfied.calling
    _state, [off] = run([inputs(0.0, enabled=False)])
    assert off.calling  # control's own state is the control unit's to judge
    unknown = (zone(0.0, valve_open=None, temperature=None, target=None),)
    _state, [blind] = run([inputs(0.0, zones=unknown)])
    assert not blind.calling


def test_summer_and_winter_come_from_vt() -> None:
    """No summer switch of the plugin's own: a warm day with a zone calling heats; with VT's
    zones off it does not."""
    _state, [calling] = run([inputs(0.0, outdoor_sensor=25.0)])
    assert calling.command is not None
    assert calling.command.ch_enable
    off = (zone(0.0, heating_enabled=False),)
    _state, [idle] = run([inputs(0.0, outdoor_sensor=25.0, zones=off)])
    assert idle.command is not None
    assert not idle.command.ch_enable


def test_missing_outdoor_temperature_uses_the_fallback_setpoint() -> None:
    """The last effective outdoor temperature holds for an hour (the owner's decision of
    2026-11-30, from the makers' manuals); then the last day's mean of the recorded readings (the
    owner's answer, I14.11); with too little recorded, the curve's design point — never too
    little heat, the valves keep the rooms from overheating."""
    config = replace(CONFIG, decision_interval_s=60.0)
    late = 3600.0 + 60.0
    steps = [
        inputs(0.0),
        inputs(1800.0, outdoor_sensor=None, outdoor_day_mean=2.0),
        inputs(late, outdoor_sensor=None, outdoor_day_mean=2.0),
    ]
    _state, decisions = run(steps, config)
    assert Reason.OUTDOOR_HELD in decisions[1].reasons
    assert decisions[1].command == BoilerCommand(True, pytest.approx(CURVE.flow(5.0)))
    assert Reason.OUTDOOR_AVERAGE in decisions[2].reasons
    assert decisions[2].mode is ControlMode.HEATING
    assert decisions[2].command == BoilerCommand(True, pytest.approx(CURVE.flow(2.0)))
    steps = [inputs(0.0), inputs(late, outdoor_sensor=None)]
    _state, decisions = run(steps, config)
    assert Reason.OUTDOOR_UNKNOWN in decisions[1].reasons
    assert decisions[1].mode is ControlMode.FALLBACK
    assert decisions[1].command == BoilerCommand(True, pytest.approx(CURVE.design_flow))
    # I14.11 (the owner's note 17): no field — the curve's own design point, its shift in it.
    shifted = replace(CONFIG, curve=replace(CURVE, offset=2.0))
    assert fallback_setpoint(shifted) == pytest.approx(CURVE.design_flow + 2.0)


def test_the_ramp_moves_at_every_step() -> None:
    """1 K a minute spread over the steps, not one jump per decision."""
    config = replace(CONFIG, ramp_k_per_min=1.0, decision_interval_s=300.0)
    steps = [inputs(0.0, outdoor_sensor=15.0)] + [
        inputs(t * 10.0, outdoor_sensor=-10.0) for t in range(30, 37)
    ]
    _state, decisions = run(steps, config)
    first = decisions[0].command.setpoint
    raised = [d.command.setpoint - first for d in decisions[1:]]
    # The colder curve arrives with the decision at 300 s; a step counts a minute at most
    # (PB-28), so 1 K there; from there 1/6 K every 10 s step.
    assert raised == pytest.approx([k / 6.0 + 1.0 for k in range(7)], abs=1e-6)


def test_a_clock_jumping_forward_moves_the_ramp_one_step_only() -> None:
    """PB-28: a forward jump of the wall clock (a VM resumed after a backup) is no hour of ramp:
    the setpoint moves as after one minute, not to its target at once."""
    config = replace(CONFIG, ramp_k_per_min=1.0, decision_interval_s=60.0)
    _state, decisions = run(
        [inputs(0.0, outdoor_sensor=15.0), inputs(3600.0, outdoor_sensor=-10.0)], config
    )
    first = decisions[0].command
    second = decisions[1].command
    assert first is not None
    assert second is not None
    assert second.setpoint == pytest.approx(first.setpoint + 1.0)
    assert Reason.RAMP in decisions[1].reasons


def test_weather_entity_stands_in_for_the_sensor() -> None:
    _state, [decision] = run([inputs(0.0, outdoor_sensor=None, outdoor_weather=0.0)])
    assert Reason.OUTDOOR_WEATHER in decision.reasons
    assert decision.command == BoilerCommand(True, pytest.approx(CURVE.flow(0.0)))


def test_the_water_temperature_waits_for_the_interval_heating_does_not() -> None:
    _state, decisions = run(
        [
            inputs(0.0),
            inputs(60.0, outdoor_sensor=-5.0, zones=(zone(60.0, valve_open=0.0),), flame=True),
            inputs(300.0, outdoor_sensor=-5.0, zones=(zone(300.0, valve_open=0.0),)),
        ]
    )
    first, early, due = (d.command for d in decisions)
    assert first is not None
    assert early is not None
    assert due is not None
    assert early.ch_enable  # the zones satisfied: VT's "off" held, the flame burning (I26.1)
    assert not due.ch_enable  # then heating off
    assert early.setpoint == first.setpoint  # the colder curve waits for the next decision
    assert due.setpoint > first.setpoint


def test_ramp_limits_the_rise() -> None:
    config = replace(CONFIG, ramp_k_per_min=1.0, decision_interval_s=60.0)
    _state, decisions = run(
        [inputs(0.0, outdoor_sensor=15.0), inputs(60.0, outdoor_sensor=-10.0)], config
    )
    first = decisions[0].command
    second = decisions[1].command
    assert first is not None
    assert second is not None
    assert second.setpoint == pytest.approx(first.setpoint + 1.0)
    assert Reason.RAMP in decisions[1].reasons


def test_a_lowered_cap_applies_at_once() -> None:
    config = replace(CONFIG, ramp_k_per_min=0.1, decision_interval_s=60.0)
    state, decisions = run([inputs(0.0, outdoor_sensor=-10.0)], config)
    capped = replace(config, circuit_max=35.0)
    state, decisions = run([inputs(60.0, outdoor_sensor=-10.0)], capped, state)
    assert decisions[0].command.setpoint == 35.0
    assert Reason.LIMIT_CIRCUIT_MAX in decisions[0].reasons


def test_limits_apply_to_the_curve() -> None:
    config = replace(CONFIG, limits=FlowLimits(hard_min=30.0, hard_max=50.0))
    _state, [mild] = run([inputs(0.0, outdoor_sensor=15.0)], config)
    assert mild.command.setpoint == 30.0
    assert Reason.LIMIT_HARD_MIN in mild.reasons


@pytest.mark.parametrize("code", list(LimitCode))
def test_every_limit_is_shown_with_a_reason(code: LimitCode) -> None:
    assert code in _LIMIT_REASON


# --- I8.8: circuits run by other automation (decisions F3, F6) --------------------------------

MIXER = OtherAutomation("floor", requests=True, needed=40.0)
MIXED = replace(CONFIG, other_automation=(MIXER,))


def not_asking(t: float) -> ZoneState:
    """A zone in its heating mode that does not ask."""
    return zone(t, valve_open=0.0)


def test_each_decision_carries_the_demand_it_judged() -> None:
    """2026-10-14: the demand judged at the step — the zones and devices calling, the power,
    the widest opening — goes with the decision, for the control state and the water interface
    to show against the thresholds, as VT's central boiler shows its own; switched off too."""
    _state, [decision] = run([inputs(0.0)], CONFIG)
    assert decision.demand is not None
    assert (decision.demand.wanted, decision.demand.zones_wanting) == (True, 1)
    _state, [off] = run([inputs(0.0, enabled=False)], CONFIG)
    assert off.mode is ControlMode.DISABLED
    assert off.demand is not None
    assert off.demand.zones_wanting == 1


def test_a_circuit_asking_heats_and_holds_its_need() -> None:
    """A circuit run by other automation asking turns heating on by itself — no zone asks —
    and holds the water at its need over a cooler curve, nothing added (2026-10-14)."""
    step = inputs(
        0.0, outdoor_sensor=15.0, zones=(not_asking(0.0),), circuit_requests={"floor": True}
    )
    _state, [decision] = run([step], MIXED)
    assert decision.command is not None
    assert decision.command.ch_enable is True
    assert decision.command.setpoint == 40.0
    assert Reason.CIRCUIT_ASKS in decision.reasons
    assert Reason.LIMIT_CIRCUIT_NEED in decision.reasons


def test_an_unreadable_request_asks_nothing_and_says_so() -> None:
    """The user's answer of 2026-10-12: a request that cannot be read does not ask; the reasons
    say so. Its need holds nothing."""
    step = inputs(
        0.0, outdoor_sensor=15.0, zones=(not_asking(0.0),), circuit_requests={"floor": None}
    )
    _state, [decision] = run([step], MIXED)
    assert decision.command is None or decision.command.ch_enable is False
    assert Reason.CIRCUIT_ASKS not in decision.reasons
    assert Reason.CIRCUIT_REQUEST_UNKNOWN in decision.reasons


def test_a_circuit_starting_to_ask_raises_the_water_at_once() -> None:
    """The need changing is decided at once, not at the next decision interval: the zones heat
    by the curve, then the mixer asks — the water rises in the next step."""
    slow = replace(MIXED, decision_interval_s=3600.0)
    hot = replace(MIXER, needed=55.0)
    config = replace(slow, other_automation=(hot,))
    steps = [
        inputs(0.0, outdoor_sensor=15.0, circuit_requests={"floor": False}),
        inputs(10.0, outdoor_sensor=15.0, circuit_requests={"floor": True}),
    ]
    _state, [before, after] = run(steps, config)
    assert before.command is not None
    assert after.command is not None
    assert before.command.setpoint is not None
    assert before.command.setpoint < 55.0
    assert after.command.setpoint == 55.0


def test_the_relay_heats_for_a_circuit_asking_too() -> None:
    """On/off control through a relay: a circuit asking turns heating on, no water held."""
    relay = replace(MIXED, on_off=True)
    step = inputs(0.0, zones=(not_asking(0.0),), circuit_requests={"floor": True})
    _state, [decision] = run([step], relay)
    assert decision.command is not None
    assert decision.command.ch_enable is True
    unknown = inputs(0.0, zones=(not_asking(0.0),), circuit_requests={"floor": None})
    _state, [decision] = run([unknown], relay)
    assert Reason.CIRCUIT_REQUEST_UNKNOWN in decision.reasons


def test_a_split_zone_asks_in_its_circuit_whichever_device_runs() -> None:
    """I8.8b, I12.7: the zone feeds the mixer's circuit by its floor loop only, and
    ``vtherm_api`` does not tell which of its devices VT has on — the warmer side: while the zone
    wants heat the mixer's circuit is asked and holds its water; once it no longer does, not."""
    split = OtherAutomation("floor", zones=frozenset({"z"}), needed=45.0)
    config = replace(CONFIG, other_automation=(split,))
    calling = zone(0.0, device_active=True)
    _state, [decision] = run([inputs(0.0, zones=(calling,))], config)
    assert decision.command is not None
    assert decision.command.setpoint == 45.0
    quiet = replace(calling, device_active=False, valve_open=0.0, on_percent=0.0, calling=False)
    _state, [decision] = run([inputs(0.0, zones=(quiet,), vt_heat=False)], config)
    assert decision.command is not None
    assert decision.command.setpoint is None or decision.command.setpoint < 45.0


@pytest.mark.parametrize("kwargs", [{"decision_interval_s": 0.0}, {"ramp_k_per_min": 0.0}])
def test_invalid_config(kwargs: dict) -> None:
    with pytest.raises(ValueError, match="must"):
        replace(CONFIG, **kwargs)


# The comfort correction's own tests switch it on: off by default since K4.1 (2026-10-03).
WATER = replace(CONFIG, decision_interval_s=60.0, comfort_correction=True)
# VT's default cycle, 5 min: four of them are less than 30 min, so the rise keeps its fastest
# pace, 1 K per 30 min of heat flow (I13.3).
VT_CYCLE_S = 300.0


def short(t: float, zone_id: str = "z", **kw: float) -> ZoneState:
    """A zone whose valve is fully open and whose room is still a kelvin short."""
    kw.setdefault("valve_open", 1.0)
    kw.setdefault("cycle_s", VT_CYCLE_S)
    return ZoneState(zone_id, 20.0, 21.0, True, reported_at=t, **kw)


def satisfied(t: float, zone_id: str = "z", **kw: float) -> ZoneState:
    kw.setdefault("valve_open", 0.3)
    kw.setdefault("cycle_s", VT_CYCLE_S)
    return ZoneState(zone_id, 21.0, 21.0, True, reported_at=t, **kw)


def held(*zone_ids: str, at: float = 0.0, state: ControlState | None = None) -> ControlState:
    """A state whose rooms ``zone_ids`` ("z" by default) have been fully open and short for an
    hour at ``at`` already: I13.3's wait met, so the rise starts at the first decision."""
    state = state or ControlState()
    rooms = dict(state.rooms)
    for zone_id in zone_ids or ("z",):
        rooms[zone_id] = RoomPace(short_since=at - HELD_S)
    return replace(state, rooms=rooms)


def minutes(start: float, count: int, zones, **kw):
    """A step a minute; the flame burns (heat flows, S-24) unless told otherwise."""
    kw.setdefault("flame", True)
    return [inputs(start + m * 60.0, zones=zones(start + m * 60.0), **kw) for m in range(count)]


def test_comfort_correction_rises_1k_per_30_min_while_heat_flows_up_to_3k() -> None:
    """With VT's 5-min cycle, once the room has been short for an hour (I13.3): 1 K per 30 min
    of heat flow, up to its limit."""
    state, decisions = run(minutes(0.0, 31, lambda t: (short(t),)), WATER, held())
    assert state.correction == pytest.approx(1.0)
    assert decisions[-1].command.setpoint == pytest.approx(CURVE.flow(5.0) + 1.0)
    assert Reason.COMFORT_CORRECTION in decisions[-1].reasons
    state, _ = run(minutes(1860.0, 150, lambda t: (short(t),)), WATER, state)
    assert state.correction == 3.0  # the band is firm


def test_a_room_whose_temperature_is_not_trusted_judges_nothing_of_the_curve() -> None:
    """I12, decision 8: a short room in VT's safety mode, with its thermometer lost or not
    measured since the start (``room_sensor_lost``) neither makes the correction rise nor is
    named short; a too-warm one does not hold the fall. It still calls: the boiler heats."""
    blind = lambda t: (short(t, room_sensor_lost=True),)  # noqa: E731
    state, decisions = run(minutes(0.0, 31, blind), WATER, held())
    assert state.correction == 0.0
    assert state.rooms["z"].short_since is None  # not short while not trusted (I13.3)
    assert decisions[-1].short_zones == ()
    assert not decisions[-1].most_short
    assert decisions[-1].command.ch_enable  # it still calls
    state, _ = run(minutes(0.0, 31, lambda t: (short(t),)), WATER, held())
    assert state.correction == pytest.approx(1.0)
    hot = ZoneState("hot", 22.5, 21.0, True, reported_at=0.0, valve_open=0.9)
    rooms = lambda t: (short(t), replace(hot, reported_at=t, room_sensor_lost=True))  # noqa: E731
    state, _ = run(minutes(1860.0, 30, rooms), WATER, state)
    assert state.correction > 1.0  # the too-warm room is not trusted: the rise goes on


def test_comfort_correction_does_not_grow_while_no_heat_flows() -> None:
    state, _ = run(minutes(0.0, 31, lambda t: (short(t),), dhw=True), WATER)
    assert state.correction == 0.0


def test_comfort_correction_falls_twice_as_fast() -> None:
    state, _ = run(minutes(0.0, 91, lambda t: (short(t),)), WATER, held())
    assert state.correction == pytest.approx(3.0)
    state, _ = run(minutes(5460.0, 30, lambda t: (satisfied(t),)), WATER, state)
    assert state.correction == pytest.approx(1.0)  # 2 K in 30 minutes


def test_a_zone_without_opening_data_does_not_block_the_fall() -> None:
    state, _ = run(minutes(0.0, 31, lambda t: (short(t),)), WATER, held())

    def zones(t: float) -> tuple[ZoneState, ...]:
        # an over_climate zone without valve regulation: no opening at all
        return (satisfied(t), ZoneState("b", 21.0, 21.0, True, reported_at=t))

    state, _ = run(minutes(1860.0, 16, zones), WATER, state)
    assert state.correction == pytest.approx(0.0)


def test_no_rise_while_another_zone_is_too_warm() -> None:
    """A zone more than 1 K over its setpoint while it takes heat (S-08: its valve open)."""

    def zones(t: float) -> tuple[ZoneState, ...]:
        return (short(t), ZoneState("b", 22.5, 21.0, True, reported_at=t, valve_open=0.3))

    state, _ = run(minutes(0.0, 31, zones), WATER, held("z", "a", "b"))
    assert state.correction == 0.0


def test_comfort_correction_resets_at_hand_back() -> None:
    state, _ = run(minutes(0.0, 31, lambda t: (short(t),)), WATER, held())
    assert state.correction > 0.0
    state, _ = run([inputs(1900.0, enabled=False)], WATER, state)
    assert state.correction == 0.0


def test_comfort_correction_at_its_limit_for_hours_is_reported() -> None:
    state, decisions = run(minutes(0.0, 91, lambda t: (short(t),)), WATER, held())
    assert not decisions[-1].correction_at_limit
    _state, decisions = run(minutes(5460.0, 181, lambda t: (short(t),)), WATER, state)
    assert decisions[-1].correction_at_limit  # 3 K for three hours: the curve is probably low


def test_a_zone_vt_caps_below_full_is_not_seen_saturated() -> None:
    """I12.7: VT's cap on the duty cycle is not in ``vtherm_api``, and the request its power hook
    tells is already capped — a zone VT holds at 80 % is not taken as fully open, so the
    correction does not rise for it (no rise on a signal the plugin cannot read)."""
    state, _ = run(minutes(0.0, 31, lambda t: (short(t, valve_open=0.8),)), WATER)
    assert state.correction == 0.0


@pytest.mark.parametrize("limit", [2.0, 3.0])
def test_the_correction_rises_up_to_the_users_limit_and_says_so_there(limit: float) -> None:
    """G11 B: the limit is the user's — the correction stops at it, and three hours there are
    "at its limit", whatever the default."""
    config = replace(WATER, correction_max_k=limit)
    state, _ = run(minutes(0.0, 121, lambda t: (short(t),)), config, held())
    assert state.correction == pytest.approx(limit)
    _state, decisions = run(minutes(7260.0, 181, lambda t: (short(t),)), config, state)
    assert decisions[-1].correction_at_limit


def test_a_limit_above_3_k_is_reached_at_3_k_a_day() -> None:
    """G11 B: a limit of 5 K — the rise stays at most 3 K a day, so 3 K the first day, and the
    rest only once a day has passed since the first rises."""
    config = replace(WATER, correction_max_k=5.0)
    state, _ = run(minutes(0.0, 121, lambda t: (short(t),)), config, held())
    assert state.correction == pytest.approx(3.0)
    start = 24 * 3600.0 + 7300.0
    state, _ = run(minutes(start, 121, lambda t: (short(t),)), config, state)
    assert state.correction == pytest.approx(5.0)


def test_the_decision_names_the_rooms_short() -> None:
    """G11 B: the rooms the correction rises for — fully open and short — named for the "curve
    too low" warning; a satisfied room is not."""

    def zones(t: float) -> tuple[ZoneState, ...]:
        return (short(t, "a"), satisfied(t, "b"))

    _state, decisions = run(minutes(0.0, 2, zones), WATER)
    assert decisions[-1].short_zones == ("a",)
    assert not decisions[-1].most_short  # one of two: the room first, then the curve
    _state, decisions = run(minutes(0.0, 2, lambda t: (satisfied(t),)), WATER)
    assert decisions[-1].short_zones == ()
    assert not decisions[-1].most_short

    def most(t: float) -> tuple[ZoneState, ...]:
        return (short(t, "a"), short(t, "b"), satisfied(t, "c"))

    _state, decisions = run(minutes(0.0, 2, most), WATER)
    assert decisions[-1].most_short  # two of three: the curve first (G11, addition 3)


@pytest.mark.parametrize(("temperature", "after"), [(20.6, 1.0), (21.1, 0.0)])
def test_short_is_judged_against_vts_setpoint(temperature: float, after: float) -> None:
    """I12.9 (G11 C removed): a fully open zone is short against VT's setpoint, whatever its
    algorithm — 0.4 K under it raises the correction; 0.1 K over it counts as warm enough."""

    def zones(t: float) -> tuple[ZoneState, ...]:
        return (
            ZoneState(
                "z", temperature, 21.0, True, reported_at=t, valve_open=1.0, cycle_s=VT_CYCLE_S
            ),
        )

    state, decisions = run(minutes(0.0, 31, zones), WATER, held("z", "a", "b"))
    assert state.correction == pytest.approx(after)
    assert decisions[-1].short_zones == (("z",) if after else ())


def test_comfort_correction_can_be_off() -> None:
    state, _ = run(
        minutes(0.0, 31, lambda t: (short(t),)), replace(WATER, comfort_correction=False)
    )
    assert state.correction == 0.0


@pytest.mark.parametrize("began", [0.0, 2.0, -2.0])
@pytest.mark.parametrize("room", [short, satisfied], ids=["short", "satisfied"])
def test_the_correction_off_neither_raises_nor_trims(
    began: float, room: Callable[[float], ZoneState]
) -> None:
    """The owner's decision of 2026-12-08 (I22): the correction off — not offered in this
    version — is one flag for both ways: a room held short raises nothing above the curve, rooms
    well served trim nothing below it, and a correction carried from before (a rise or a trim) is
    0 at the next water decision. The water is the curve's, never told as corrected."""
    off = replace(WATER, comfort_correction=False)
    start = held(state=replace(ControlState(), correction=began))
    calm = lambda t: (room(t, "a"), room(t, "b"))  # noqa: E731
    state, decisions = run(minutes(0.0, 241, calm), off, start)
    assert state.correction == 0.0
    assert (state.rises, state.trims, state.starts_baseline) == ((), (), None)
    for decision in decisions:
        assert decision.correction == 0.0
        assert Reason.COMFORT_CORRECTION not in decision.reasons
        assert not decision.correction_at_limit
    assert decisions[-1].command.setpoint == pytest.approx(CURVE.flow(5.0))


def test_long_data_loss_hands_back_once_and_resumes() -> None:
    """Stale from 30 s: lost once stale steps cover five minutes (330 s), handed back once and
    shown so; the data back at 400 s, control resumes only after a minute of it without a break
    (X2), with the window cleared. Negative: without a stale hand-back time, never."""
    config = replace(CONFIG, stale_hand_back_s=300.0)
    steps = [
        inputs(0.0),
        *(inputs(t, boiler_link=False) for t in stepped(30.0, 400.0)),
        *(inputs(t) for t in stepped(400.0, 470.0)),
    ]
    state, decisions = run(steps, config)
    at = {step.now: decision for step, decision in zip(steps, decisions, strict=True)}
    assert [step.now for step, d in zip(steps, decisions, strict=True) if d.hand_back] == [330.0]
    assert at[330.0].mode is ControlMode.HANDED_BACK
    assert Reason.BOILER_LINK_STALE in at[330.0].reasons
    assert at[330.0].link_lost
    assert not at[320.0].link_lost
    for t in (340.0, 400.0, 450.0):  # stays shown until the link is back
        assert at[t].mode is ControlMode.HANDED_BACK
        assert at[t].command is None
        assert at[t].link_lost
    assert at[460.0].mode is ControlMode.HEATING  # a minute of fresh data
    assert not at[460.0].link_lost
    assert state.controlling
    assert state.link.checks == ()  # the window starts afresh
    never = replace(CONFIG, stale_hand_back_s=None)
    _state, decisions = run(
        [inputs(0.0), *(inputs(t, boiler_link=False) for t in stepped(30.0, 1200.0))], never
    )
    assert not any(d.hand_back or d.link_lost for d in decisions)


def test_heating_follows_the_zones_at_every_step_both_ways() -> None:
    """VT decides whether to heat: off once the zones have been satisfied for 2 minutes — even
    mid-burn; a shorter lull, as at VT's cycles' boundaries, is held (I12.23, I17.1) — and on
    again as soon as one calls, with no minimum burn, pause or budget, and no waiting for the
    next water-temperature decision."""

    def idle(t: float) -> tuple[ZoneState, ...]:
        return (zone(t, valve_open=0.0),)

    times = [0.0, 10.0, 70.0, 129.0, 130.0, 140.0, 150.0]
    lulls = {10.0: True, 70.0: True, 129.0: True, 130.0: True, 150.0: True}
    _state, decisions = run(
        [inputs(t, flame=True, zones=idle(t)) if lulls.get(t) else inputs(t) for t in times],
        replace(CONFIG, decision_interval_s=300.0),
    )
    on = [True, True, True, True, False, True, True]
    assert [d.command.ch_enable for d in decisions] == on
    assert [d.mode for d in decisions] == [
        ControlMode.HEATING if heats else ControlMode.IDLE for heats in on
    ]


def test_a_short_cycling_boiler_is_never_held_off() -> None:
    """An old boiler with a high minimum output cycles a lot on its own: while the zones call,
    heating stays on, whatever the starts per hour."""
    steps = [inputs(t * 10.0, flame=t % 4 < 2) for t in range(360)]  # an hour of 20 s burns
    _state, decisions = run(steps)
    assert all(d.command is not None and d.command.ch_enable for d in decisions)


HOUR = 3600.0


def test_a_steady_room_is_not_an_unknown_one() -> None:
    """T2: VT reports when its room sensor last changed (the sensor's ``last_updated``), and a
    steady room does not change for hours. With VT off in summer that must stay "no heat" —
    not "zones unknown", which heats against VT — as long as VT itself reports."""
    now = 10 * HOUR
    off = zone(now, heating_enabled=False, valve_open=0.0, temperature_at=now - 3 * HOUR)
    _state, [decision] = run([inputs(now, zones=(off,))])
    assert decision.mode is ControlMode.IDLE
    assert Reason.ZONES_UNKNOWN not in decision.reasons
    assert decision.command is not None
    assert decision.command.ch_enable is False


def test_a_clock_jumping_forward_does_not_raise_the_correction_at_once() -> None:
    """C9: an hour's jump of the wall clock counted as an hour of heat flow — +2 K of comfort
    correction in one step, past the ramp. A step counts for a minute at most."""
    cold = zone(0.0, valve_open=1.0, temperature=19.0, target=21.0)  # short, fully open
    burning = {"flame": True}
    on = replace(CONFIG, comfort_correction=True)
    state, _ = run(
        [inputs(0.0, zones=(cold,), **burning), inputs(10.0, zones=(cold,), **burning)], on
    )
    jumped = zone(3610.0, valve_open=1.0, temperature=19.0, target=21.0)
    state, _ = run([inputs(3610.0, zones=(jumped,), **burning)], on, state)
    assert 0.0 < state.correction <= 0.1  # 70 s of heat flow, not an hour


# --- V4, R8 (C9): a wall clock set back holds nothing up ---------------------------------------


def test_a_clock_set_back_does_not_hold_up_the_stale_hand_back() -> None:
    """The boiler's data went stale, then the wall clock was set back an hour: the stale samples
    later than the clock go, and the stale hand-back comes five minutes after the set-back, not
    an hour and five (X2's window). Negative: a clock that only moves forward keeps the samples
    — the hand-back five minutes after the first stale step."""
    config = replace(CONFIG, stale_hand_back_s=300.0)
    state, _ = run([inputs(10000.0), inputs(10030.0, boiler_link=False)], config)
    assert state.link.checks[-1] == (10030.0, True)
    back = [inputs(t, boiler_link=False) for t in stepped(6430.0, 6740.0)]  # an hour back
    state, decisions = run(back, config, state)
    assert [step.now for step, d in zip(back, decisions, strict=True) if d.hand_back] == [6730.0]
    assert Reason.BOILER_LINK_STALE in decisions[-1].reasons
    state, _ = run([inputs(0.0), inputs(30.0, boiler_link=False)], config)
    forward = [inputs(t, boiler_link=False) for t in stepped(40.0, 340.0)]
    state, decisions = run(forward, config, state)
    assert state.link.checks[1] == (30.0, True)  # not reset
    assert [step.now for step, d in zip(forward, decisions, strict=True) if d.hand_back] == [330.0]


def test_a_clock_set_back_makes_the_water_decision_due() -> None:
    """A water decision stamped later than now — the wall clock was set back — is due now, not
    once the clock has caught up. Negative: within the interval, without a set-back, the water
    temperature waits (as ``test_the_water_temperature_waits_for_the_interval…``)."""
    state, [first] = run([inputs(10000.0)])
    state, [early] = run([inputs(10060.0, outdoor_sensor=-5.0)], state=state)
    assert first.command is not None
    assert early.command is not None
    assert early.command.setpoint == first.command.setpoint  # waits for the interval
    state, [back] = run([inputs(9000.0, outdoor_sensor=-5.0)], state=state)
    assert back.command is not None
    assert back.command.setpoint > first.command.setpoint  # decided again at once
    assert state.decided_at == 9000.0


def test_a_clock_set_back_does_not_move_the_comfort_correction() -> None:
    """The correction's fall counts the time since the last decision; with the clock set back
    that time would be negative, and the fall a rise. It counts as none."""
    state = replace(ControlState(), correction=2.0)
    state, _ = run([inputs(10000.0, zones=(satisfied(10000.0),))], WATER, state)
    assert state.correction == 2.0
    state, _ = run([inputs(8200.0, zones=(satisfied(8200.0),))], WATER, state)  # 30 min back
    assert state.decided_at == 8200.0  # decided again
    assert state.correction == 2.0  # neither risen by the negative time nor fallen


@pytest.mark.parametrize(
    ("since", "now", "expected"),
    [(None, 100.0, 100.0), (50.0, 100.0, 50.0), (100.0, 100.0, 100.0), (500.0, 100.0, 100.0)],
    ids=["none", "earlier", "same", "later"],
)
def test_a_start_later_than_now_counts_as_now(
    since: float | None, now: float, expected: float
) -> None:
    assert clock_start(since, now) == expected


@pytest.mark.parametrize(
    ("at", "expected"),
    [(160.0, 160.0), (100.0, 100.0), (40.0, 40.0), (161.0, 100.0), (3700.0, 100.0)],
    ids=["a_minute_ahead", "now", "past", "past_the_longest", "an_hour_ahead"],
)
def test_a_moment_further_ahead_than_planned_is_due_now(at: float, expected: float) -> None:
    assert clock_due(at, 100.0, 60.0) == expected


# --- V6: a lasting outage judged over a window (the plugin's monitor; X2's link reuses it) -----


def checks(window: OutageWindow, moments: Iterable[tuple[float, bool]]) -> OutageWindow:
    """The window after a check at each moment: (time, bad)."""
    for t, bad in moments:
        window = follow_outage(window, t, bad)
    return window


def failing(start: float, stop: float, step: float = 30.0) -> list[tuple[float, bool]]:
    """A failed check every ``step`` seconds from ``start`` up to, not including, ``stop``."""
    count = round((stop - start) / step)
    return [(start + i * step, True) for i in range(count)]


def test_the_outage_values() -> None:
    """Five minutes (the user's answer I) within ten; back after a minute (provisional, K4)."""
    assert (OUTAGE_LOST_S, OUTAGE_WINDOW_S, OUTAGE_BACK_S, MAX_STEP_S) == (300, 600, 60, 60)


def test_a_check_counts_until_the_next_one_at_most_a_minute() -> None:
    assert bad_time(((0.0, True), (45.0, False)), 100.0) == 45.0
    assert bad_time(((0.0, True),), 20.0) == 20.0  # the last one until now
    assert bad_time(((0.0, True),), 100.0) == MAX_STEP_S  # nothing since: a minute at most
    assert bad_time(((0.0, False), (30.0, True)), 50.0) == 20.0
    assert bad_time(((0.0, True), (30.0, True)), 620.0) == 70.0  # only what is in the window


def test_failed_checks_covering_five_minutes_within_ten_are_a_loss() -> None:
    """Checks every 30 s, all failed: 290 s of them is no loss yet, 300 s is — judged at any
    moment, not only at a check (control steps between the monitor's refreshes)."""
    window = checks(OutageWindow(), failing(0.0, 300.0))  # the last at 270 s
    assert not window.lost
    assert not follow_outage(window, 290.0).lost
    lost = follow_outage(window, 300.0)
    assert lost.lost
    assert lost.lost_from == 0.0


def test_a_flapping_outage_is_a_loss_by_its_window() -> None:
    """Nine checks in ten fail, every 30 s: no run of failures reaches five minutes (270 s at
    most), yet together they cover five minutes within ten — a loss, from the first failure."""
    window = OutageWindow()
    lost_at = None
    for i in range(40):
        window = follow_outage(window, 30.0 * i, i % 10 != 9)
        if window.lost and lost_at is None:
            lost_at = 30.0 * i
    assert lost_at == 330.0
    assert window.lost_from == 0.0


def test_one_failed_check_every_five_minutes_is_never_a_loss() -> None:
    window = OutageWindow()
    for i in range(240):  # two hours, a check every 30 s
        window = follow_outage(window, 30.0 * i, i % 10 == 0)
        assert not window.lost


def test_a_loss_ends_after_a_minute_without_a_failure_and_clears_the_window() -> None:
    """A single good check does not end a loss; a minute of good ones without a break does, and
    the window starts afresh: one failure afterwards is no loss, though the last ten minutes held
    five of them."""
    window = checks(OutageWindow(), failing(0.0, 330.0))
    assert window.lost
    window = checks(window, [(330.0, False), (360.0, True)])  # a single good check
    assert window.lost
    window = checks(window, [(390.0, False), (420.0, False)])
    assert follow_outage(window, 449.0).lost  # good for 59 s
    back = follow_outage(window, 450.0, False)
    assert not back.lost
    assert back.checks == ()
    assert back.lost_from is None
    assert back.good_since == 390.0
    again = checks(back, [(480.0, True)])
    assert not again.lost
    assert not follow_outage(again, 600.0).lost


def test_a_second_loss_within_an_hour_needs_ten_minutes_good_to_end() -> None:
    """I13.2: a link that keeps dropping must not hand the boiler back and take it again every
    few minutes. The first loss ends after a minute good, as before; a second loss beginning
    within an hour of the first needs ten minutes good without a break (Adnan 2013: a longer
    confirmation after a repeat; provisional, K4)."""
    assert (OUTAGE_REPEAT_S, OUTAGE_BACK_REPEAT_S) == (3600, 600)
    window = checks(OutageWindow(), failing(0.0, 330.0))
    assert window.lost
    window = checks(window, [(330.0, False), (360.0, False), (390.0, False)])
    assert not window.lost  # the first: a minute good
    assert window.losses == (0.0,)
    window = checks(window, failing(420.0, 750.0))
    assert window.lost  # the second, within the hour
    good = [(750.0 + 30.0 * i, False) for i in range(21)]  # 750 s to 1350 s
    window = checks(window, good[:3])
    assert window.lost  # a minute good is not enough now
    window = checks(window, good[3:-1])  # up to 1320 s
    assert follow_outage(window, 1349.0).lost  # good for 599 s
    assert not follow_outage(window, 1350.0, False).lost  # ten minutes good


def test_a_loss_more_than_an_hour_after_the_last_ends_after_a_minute() -> None:
    """I13.2, negative: losses an hour or more apart are each the first: a minute good ends
    each."""
    window = checks(OutageWindow(), failing(0.0, 330.0))
    window = checks(window, [(330.0, False), (360.0, False), (390.0, False)])
    assert not window.lost
    later = checks(window, failing(4000.0, 4330.0))
    assert later.lost
    back = checks(later, [(4330.0, False), (4360.0, False), (4390.0, False)])
    assert not back.lost


def test_a_loss_ends_a_minute_after_the_last_good_check_without_a_new_one() -> None:
    """The monitor refreshes rarely where polling is off: a good check, then a minute without a
    failure, ends the loss."""
    window = checks(OutageWindow(), [*failing(0.0, 330.0), (330.0, False)])
    assert follow_outage(window, 389.0).lost
    assert not follow_outage(window, 390.0).lost


def test_no_checks_are_no_loss() -> None:
    """Missing input: no check yet (just after a start) counts as nothing failed."""
    assert bad_time((), 100.0) == 0.0
    assert follow_outage(OutageWindow(), 1e9) == OutageWindow()
    assert not follow_outage(OutageWindow(), 0.0, False).lost
    assert not follow_outage(OutageWindow(), 0.0, True).lost


def test_a_clock_set_back_does_not_stretch_the_window() -> None:
    """A check earlier than the last one means the wall clock was set back: the later checks go.
    A moment taken just before the last check is judged at that check."""
    window = checks(OutageWindow(), failing(10000.0, 10270.0))  # 240 s of failures
    back = follow_outage(window, 6400.0, True)  # an hour back
    assert back.checks == ((6400.0, True),)
    assert not follow_outage(back, 6430.0, True).lost
    assert follow_outage(window, 10200.0) == follow_outage(window, 10240.0)


def test_a_loss_starts_at_its_first_failure_in_the_window() -> None:
    """A failure long before does not count as the start of the loss."""
    moments = [(0.0, True), (30.0, False), *failing(700.0, 1030.0)]
    window = checks(OutageWindow(), moments)
    assert window.lost
    assert window.lost_from == 700.0
    assert window.checks[0][0] >= 1000.0 - OUTAGE_WINDOW_S - MAX_STEP_S  # old checks go


# --- X2: the boiler link judged over a window (P-08; T-26; Open after R6 #8) -------------------


def linked(start: float, stop: float, fresh: Callable[[float], bool], **kw) -> list[ControlInputs]:
    """A step every 10 s from ``start`` up to, not including, ``stop``; the link fresh at the
    steps where ``fresh(t)``."""
    return [inputs(t, boiler_link=fresh(t), **kw) for t in stepped(start, stop)]


def flapping(t: float) -> bool:
    """Fresh for one step in every 290 s: no stale run ever reaches five minutes."""
    return t % 290.0 == 0.0


def test_a_flapping_boiler_link_still_hands_back() -> None:
    """T-26 (P-08): controlling, the link fresh for one step in every 290 s for an hour. Its
    stale runs are 280 s at most, yet together they cover five minutes within ten: control hands
    back once, as soon as they do (the first stale step at 10 s; 280 s, the fresh step, then 20
    s more), says the link is lost, and stays handed back while the link keeps flapping."""
    steps = [inputs(0.0), *linked(10.0, HOUR, flapping)]
    state, decisions = run(steps)
    backs = [step.now for step, d in zip(steps, decisions, strict=True) if d.hand_back]
    assert backs == [320.0]
    first = [step.now for step in steps].index(320.0)
    assert decisions[first].link_lost
    assert decisions[first].mode is ControlMode.HANDED_BACK
    assert Reason.BOILER_LINK_STALE in decisions[first].reasons
    assert not any(d.link_lost for d in decisions[:first])
    later = decisions[first:]
    assert all(d.link_lost and d.command is None for d in later)  # no resume while it flaps
    assert all(d.mode is ControlMode.HANDED_BACK for d in later)
    assert not state.controlling


def test_one_stale_step_every_five_minutes_never_hands_back() -> None:
    """Negative: one stale step every 300 s covers 20 s within ten minutes — never lost, never
    handed back, and each fresh step writes at once (no write is held back before a loss)."""
    steps = [inputs(0.0), *linked(10.0, 2 * HOUR, lambda t: t % 300.0 != 0.0)]
    state, decisions = run(steps)
    assert not any(d.hand_back or d.link_lost for d in decisions)
    for step, decision in zip(steps, decisions, strict=True):
        assert (decision.command is None) is (not step.boiler_link)
    assert state.controlling


def test_after_a_stale_hand_back_control_resumes_after_a_minute_of_fresh_data() -> None:
    """Flapping as in T-26: handed back, and no resume. Then fresh without a break: for 59 s
    still handed back, nothing written; at 60 s the link is back, its window cleared, and
    control takes the boiler again by itself. A single stale step later is no loss."""
    state, decisions = run([inputs(0.0), *linked(10.0, 1200.0, flapping)])
    assert [d.hand_back for d in decisions].count(True) == 1
    assert not state.controlling
    state, decisions = run(linked(1200.0, 1260.0, lambda _t: True), state=state)
    assert all(d.link_lost and d.command is None and not d.hand_back for d in decisions)
    assert all(d.mode is ControlMode.HANDED_BACK for d in decisions)
    state, [back] = run([inputs(1260.0)], state=state)
    assert not back.link_lost
    assert back.command is not None
    assert back.mode is ControlMode.HEATING
    assert state.controlling
    # Cleared; the loss is remembered for an hour (I13.2).
    assert state.link == OutageWindow(good_since=1200.0, losses=(10.0,))
    steps = [inputs(1270.0, boiler_link=False), *linked(1280.0, 1500.0, lambda _t: True)]
    state, decisions = run(steps, state=state)
    assert not any(d.hand_back or d.link_lost for d in decisions)
    assert decisions[0].command is None  # nothing written at the stale step
    assert all(d.command is not None for d in decisions[1:])  # at once again
    assert state.controlling


def test_a_clock_set_back_does_not_stretch_the_link_window() -> None:
    """Negative (C9, Open after R6 #8; V6's rule for the link): stale for 270 s, then the wall
    clock set back an hour and stale for 270 s more. The samples later than now go, so the two
    spells never add up to a loss — the loss needs five stale minutes after the set-back; and no
    sample later than now stays in the window."""
    state, _ = run([inputs(10000.0), *linked(10010.0, 10280.0, lambda _t: False)])
    assert not state.link.lost
    steps = linked(6400.0, 6710.0, lambda _t: False)
    state, decisions = run(steps, state=state)
    assert all(t <= 6700.0 for t, _stale in state.link.checks)
    backs = [step.now for step, d in zip(steps, decisions, strict=True) if d.hand_back]
    assert backs == [6700.0]  # not at 6430 s, where the spells would sum to five minutes
    assert not any(d.link_lost for d in decisions[:-1])
    assert decisions[-1].link_lost


@pytest.mark.parametrize(
    "blocked",
    [
        {"enabled": False},
        {"blockers": ("vt_central_boiler_active",)},
        {"hand_back_alarms": ("pressure_low",)},
    ],
    ids=["switched_off", "blocker", "latch"],
)
def test_the_link_is_judged_whatever_holds_control(blocked: dict) -> None:
    """P-08: the link's samples are taken at every step, before control switched off, a blocker
    or a latch is looked at — the decision says the link is lost there too, after five stale
    minutes. Negative: the same steps with a fresh link, or only 290 s stale, say nothing."""
    stale = [inputs(t, boiler_link=False, **blocked) for t in stepped(0.0, 310.0)]
    _state, decisions = run(stale)
    assert not any(d.link_lost for d in decisions[:-1])
    assert decisions[-1].link_lost  # at 300 s
    assert all(d.command is None for d in decisions)
    fresh = [inputs(t, **blocked) for t in stepped(0.0, 310.0)]
    _state, decisions = run(fresh)
    assert not any(d.link_lost for d in decisions)
    _state, decisions = run(stale[:-1])
    assert not any(d.link_lost for d in decisions)


def test_the_link_is_judged_from_the_first_step_after_a_start() -> None:
    """After a restart the samples start empty: a link down from the start is lost 300 s after
    it — no sooner, whatever came before the restart. Missing input: no sample yet is no loss."""
    assert ControlState().link == OutageWindow()
    steps = [inputs(t, boiler_link=False) for t in stepped(0.0, 310.0)]
    _state, decisions = run(steps)
    assert [step.now for step, d in zip(steps, decisions, strict=True) if d.link_lost] == [300.0]
    assert decisions[0].mode is ControlMode.WAITING_DATA
    assert decisions[0].reasons == (Reason.BOILER_LINK_STALE,)
    assert not any(d.hand_back for d in decisions)  # never controlled: nothing to hand back


def restored(t: float) -> ControlState:
    """X3's restore after a restart: the last command held again; the samples start empty."""
    return ControlState(controlling=True, command=BoilerCommand(True, 45.0), last_step_at=t)


def test_a_link_not_yet_reported_never_turns_a_restore_into_a_hand_back() -> None:
    """X3's hook: while the restore waits, within the recognition period, for a link that has not
    reported since the start, that silence is not counted as stale — no loss, no hand-back,
    nothing written. Still silent when the wait ends (600 s), the time since the start counts as
    stale: lost at once, and the restored boiler is handed back."""
    waiting = [inputs(t, boiler_link=False, link_unreported=True) for t in stepped(0.0, 600.0)]
    state, decisions = run(waiting, state=restored(0.0))
    assert not any(d.hand_back or d.link_lost for d in decisions)
    assert all(d.command is None for d in decisions)
    assert state.controlling
    state, [end] = run([inputs(600.0, boiler_link=False)], state=state)
    assert end.link_lost
    assert end.hand_back
    assert Reason.BOILER_LINK_STALE in end.reasons


def test_a_link_that_reports_during_the_wait_starts_its_window_afresh() -> None:
    """X3's hook: the link reports 180 s after the start — the three minutes of waiting are
    forgotten: a stale spell afterwards needs five minutes of its own (from 190 s: lost at
    490 s, not at 310 s). Negative: the flag unset from the start, the same silence counts."""
    waiting = [inputs(t, boiler_link=False, link_unreported=True) for t in stepped(0.0, 180.0)]
    steps = [*waiting, inputs(180.0), *linked(190.0, 500.0, lambda _t: False)]
    _state, decisions = run(steps, state=restored(0.0))
    lost = [step.now for step, d in zip(steps, decisions, strict=True) if d.hand_back]
    assert lost == [490.0]
    counted = [
        *(inputs(t, boiler_link=False) for t in stepped(0.0, 180.0)),
        inputs(180.0),
        *linked(190.0, 500.0, lambda _t: False),
    ]
    _state, decisions = run(counted, state=restored(0.0))
    lost = [step.now for step, d in zip(counted, decisions, strict=True) if d.hand_back]
    assert lost == [310.0]


def test_the_stale_hand_back_time_is_the_link_threshold() -> None:
    """``stale_hand_back_s`` (300 s, decided) is how much stale time within the window makes the
    link lost; a shorter one hands back sooner. ``None`` never does (the negative in
    ``test_long_data_loss_hands_back_once_and_resumes``)."""
    assert ControlConfig(curve=CURVE).stale_hand_back_s == OUTAGE_LOST_S == 300.0
    steps = [inputs(0.0), *linked(10.0, 200.0, lambda _t: False)]
    _state, decisions = run(steps, replace(CONFIG, stale_hand_back_s=120.0))
    assert [step.now for step, d in zip(steps, decisions, strict=True) if d.hand_back] == [130.0]


# --- decision 3: the recognition period, each zone's grace, every zone unknown (X3) -----------

THERMOSTAT = replace(CONFIG, working_thermostat=True)
KEPT = BoilerCommand(True, 45.0)


def started(zone_id: str, t: float, **kw) -> ZoneState:
    """A zone VT has started (``is_ready`` true): heating and calling unless told otherwise."""
    kw.setdefault("heating_enabled", True)
    kw.setdefault("temperature", 20.0)
    kw.setdefault("target", 21.0)
    kw.setdefault("valve_open", 0.6)
    return ZoneState(zone_id, reported_at=t, **kw)


def placeholder(zone_id: str, t: float, **kw) -> ZoneState:
    """A thermostat VT has not started yet (no ``refresh_state`` on the manager): "off"."""
    return ZoneState(zone_id, heating_enabled=False, started=False, reported_at=t, **kw)


def away(zone_id: str) -> ZoneState:
    """Unavailable: no mode, nothing reported."""
    return ZoneState(zone_id)


def during(
    start: float, stop: float, zones: Callable[[float], tuple[ZoneState, ...]], **kw
) -> list[ControlInputs]:
    return [inputs(t, zones=zones(t), **kw) for t in stepped(start, stop)]


def test_no_new_decision_during_recognition_without_a_last_command() -> None:
    """At the start, the zones not reported yet and nothing held before: nothing is written."""
    for zones in (lambda t: (placeholder("a", t),), lambda _t: (away("a"),)):
        _state, decisions = run(during(0.0, 120.0, zones))
        assert all(d.mode is ControlMode.WAITING_DATA for d in decisions)
        assert all(d.command is None and not d.hand_back for d in decisions)
        assert all(d.reasons == (Reason.ZONES_RECOGNITION,) for d in decisions)


@pytest.mark.parametrize(
    ("kept", "mode"), [(KEPT, ControlMode.HEATING), (BoilerCommand(False, 45.0), ControlMode.IDLE)]
)
def test_a_kept_command_goes_on_during_recognition(kept: BoilerCommand, mode: ControlMode) -> None:
    """A command restored after a restart (on, 45 °C) is given at every step, with its
    keep-alives, until the recognition period ends; then control decides anew."""
    steps = [
        *during(0.0, 120.0, lambda t: (placeholder("a", t),), restored_command=kept),
        inputs(120.0, zones=(started("a", 120.0),), restored_command=kept),
    ]
    state, decisions = run(steps)
    assert all(d.command == kept for d in decisions[:-1])
    assert all(d.mode is mode for d in decisions[:-1])
    assert all(d.reasons == (Reason.ZONES_RECOGNITION,) for d in decisions[:-1])
    assert not any(d.hand_back for d in decisions)
    assert decisions[-1].command == BoilerCommand(True, pytest.approx(CURVE.flow(5.0)))
    assert Reason.DEMAND in decisions[-1].reasons
    assert state.controlling


def test_recognition_ends_when_every_zone_reported_or_after_ten_minutes() -> None:
    def reporting(t: float) -> tuple[ZoneState, ...]:
        first = started("a", t) if t >= 30.0 else placeholder("a", t)
        second = started("b", t) if t >= 90.0 else placeholder("b", t)
        return first, second

    steps = during(0.0, 100.0, reporting)
    _state, decisions = run(steps)
    first = next(s.now for s, d in zip(steps, decisions, strict=True) if d.command is not None)
    assert first == 90.0

    def one_never(t: float) -> tuple[ZoneState, ...]:
        return started("a", t), placeholder("b", t, temperature=20.0)

    steps = during(0.0, RECOGNITION_S + 10.0, one_never)
    _state, decisions = run(steps)
    first = next(s.now for s, d in zip(steps, decisions, strict=True) if d.command is not None)
    assert first == RECOGNITION_S
    assert decisions[-1].mode is ControlMode.HEATING  # "a" calls; "b" is "off"


def test_a_vt_reload_starts_a_recognition_period() -> None:
    """Every zone unknown at once after having been reported: the command held before is kept,
    nothing new is decided until they have reported again."""

    def zones(t: float) -> tuple[ZoneState, ...]:
        if 100.0 <= t < 130.0:
            return away("a"), away("b")
        if 130.0 <= t < 150.0:
            return placeholder("a", t), started("b", t, valve_open=0.0)
        return started("a", t), started("b", t, valve_open=0.0)

    steps = during(0.0, 170.0, zones, outdoor_sensor=5.0)
    steps[12:] = [replace(step, outdoor_sensor=-5.0) for step in steps[12:]]  # colder at 120 s
    _state, decisions = run(steps, replace(CONFIG, decision_interval_s=10.0))
    at = {step.now: d for step, d in zip(steps, decisions, strict=True)}
    held = at[90.0].command
    assert held == BoilerCommand(True, pytest.approx(CURVE.flow(5.0)))
    for t in (100.0, 120.0, 140.0):
        assert at[t].command == held  # kept: the colder outdoor temperature is not decided on
        assert at[t].reasons == (Reason.ZONES_RECOGNITION,)
    assert at[150.0].command == BoilerCommand(True, pytest.approx(CURVE.flow(-5.0)))
    assert not any(d.hand_back for d in decisions)


def test_a_zone_unknown_for_less_than_ten_minutes_keeps_its_last_answer() -> None:
    """ "a" answered, then went unavailable: it still counts as known 9 min 50 s later — VT's
    helper, on, still decides (I12) — and drops out at 10 min: with no zone known, decision 3's
    end state. With another zone known, "a" drops out of the count at 10 min."""
    lost = 10.0
    steps = during(
        0.0,
        lost + GRACE_S + 10.0,
        lambda t: (started("a", t) if t < lost else away("a"),),
        vt_heat=True,
    )
    _state, decisions = run(steps)
    at = {step.now: d for step, d in zip(steps, decisions, strict=True)}
    assert at[lost + GRACE_S - 10.0].command.ch_enable
    assert at[lost + GRACE_S - 10.0].mode is ControlMode.HEATING
    assert not at[lost + GRACE_S].command.ch_enable
    assert Reason.ZONES_UNKNOWN in at[lost + GRACE_S].reasons

    def zones(t: float) -> tuple[ZoneState, ...]:
        first = started("a", t) if t < lost else away("a")
        return first, started("b", t, valve_open=0.0)

    steps = during(0.0, lost + GRACE_S + 10.0, zones, vt_heat=False)
    _state, decisions = run(steps)
    at = {step.now: d for step, d in zip(steps, decisions, strict=True)}
    assert at[lost + GRACE_S - 10.0].demand.zones_wanting == 1  # its last answer
    assert at[lost + GRACE_S].demand.zones_wanting == 0
    assert Reason.NO_DEMAND in at[lost + GRACE_S].reasons


def test_a_zone_never_known_this_session_gets_no_grace() -> None:
    """ "a" never answered since the start: once the recognition period is over it counts for
    nothing, and the known zone decides at once."""
    steps = during(0.0, RECOGNITION_S + 10.0, lambda t: (away("a"), started("b", t, valve_open=0)))
    _state, decisions = run(steps)
    assert decisions[-1].mode is ControlMode.IDLE
    assert Reason.NO_DEMAND in decisions[-1].reasons


def gone_after(lost: float) -> Callable[[float], tuple[ZoneState, ...]]:
    """Two zones calling that go away one after the other, from ``lost``: each gets its grace."""

    def zones(t: float) -> tuple[ZoneState, ...]:
        return (
            started("a", t) if t < lost else away("a"),
            started("b", t) if t < lost + 10.0 else away("b"),
        )

    return zones


def test_every_zone_unknown_after_the_grace_hands_back_to_a_thermostat() -> None:
    """A working thermostat (a gateway with an OpenTherm thermostat declared): once every zone
    has dropped out, a safe hand-back at once, once, without a latch; the decision says every
    zone is unknown."""
    steps = during(0.0, 10.0 + 10.0 + GRACE_S + 30.0, gone_after(10.0))
    state, decisions = run(steps, THERMOSTAT)
    backs = [s.now for s, d in zip(steps, decisions, strict=True) if d.hand_back]
    assert backs == [20.0 + GRACE_S]
    after = [d for s, d in zip(steps, decisions, strict=True) if s.now >= 20.0 + GRACE_S]
    assert all(d.mode is ControlMode.HANDED_BACK and d.command is None for d in after)
    assert all(d.reasons == (Reason.ZONES_UNKNOWN,) for d in after)
    assert all(d.zones_unknown for d in after)
    assert not any(d.zones_unknown for d in decisions if d not in after)
    assert not state.latched


def test_every_zone_unknown_hands_back_to_the_boilers_own_room_controller_where_ticked() -> None:
    """The entity path with the tick "the boiler has its own room controller" (answer F): the
    same hand-back, to the boiler's own control. The recognition period at a VT reload leads
    there too: the command held meanwhile, the hand-back when it ends."""
    from custom_components.vtherm_smart_boiler.control_config import parse_control
    from custom_components.vtherm_smart_boiler.core.installation import (
        Boiler,
        BoilerClass,
        Circuit,
        CircuitControl,
        EmitterType,
        Installation,
        Zone,
    )

    installation = Installation(
        Boiler(BoilerClass.FLOW_SETPOINT),
        (Circuit("main", CircuitControl.UNMIXED_SHARED),),
        (Zone("a", "main", EmitterType.RADIATOR),),
    )
    options = parse_control(
        {
            "write_path": "entity",
            "setpoint_entity": "number.flow",
            "write_type": "expiring",
            "topology": "virtual",
            "hand_back": "timeout",
            "confirmed_entity": "sensor.flow_setpoint",
            "curve": {"design_flow": 55},
            "own_room_controller": True,
        },
        installation,
        None,
    )
    config = replace(options.loop.control, ramp_k_per_min=None)
    assert config.working_thermostat

    def zones(t: float) -> tuple[ZoneState, ...]:
        return (started("a", t) if t < 10.0 else away("a"),)

    steps = during(0.0, 10.0 + RECOGNITION_S + 20.0, zones)
    state, decisions = run(steps, config)
    at = {step.now: d for step, d in zip(steps, decisions, strict=True)}
    assert at[10.0 + RECOGNITION_S - 10.0].reasons == (Reason.ZONES_RECOGNITION,)
    assert at[10.0 + RECOGNITION_S - 10.0].command == at[0.0].command  # held meanwhile
    assert [s.now for s, d in zip(steps, decisions, strict=True) if d.hand_back] == [
        10.0 + RECOGNITION_S
    ]
    assert at[10.0 + RECOGNITION_S].mode is ControlMode.HANDED_BACK
    assert at[10.0 + RECOGNITION_S].reasons == (Reason.ZONES_UNKNOWN,)
    assert not state.latched


def test_every_zone_unknown_without_a_thermostat_means_the_usual_off() -> None:
    """No working thermostat (stand-alone; "device decides"; a value declared "own control"
    without the tick): the usual "off" — heating off, no hand-back — while every zone is unknown."""
    steps = during(0.0, 10.0 + 10.0 + GRACE_S + 30.0, gone_after(10.0))
    _state, decisions = run(steps, CONFIG)
    assert not any(d.hand_back for d in decisions)
    after = [d for s, d in zip(steps, decisions, strict=True) if s.now >= 20.0 + GRACE_S]
    assert all(d.mode is ControlMode.IDLE for d in after)
    assert all(d.command is not None and not d.command.ch_enable for d in after)
    assert all(Reason.ZONES_UNKNOWN in d.reasons for d in after)
    assert all(d.zones_unknown for d in after)


@pytest.mark.parametrize("config", [CONFIG, THERMOSTAT], ids=["off", "handed_back"])
def test_heating_resumes_when_a_zone_answers_again(config: ControlConfig) -> None:
    """Not a latch: the step a zone answers again, control decides on it once more."""
    back = 20.0 + GRACE_S + 60.0

    def zones(t: float) -> tuple[ZoneState, ...]:
        if t >= back:
            return started("a", t), away("b")
        return gone_after(10.0)(t)

    steps = during(0.0, back + 20.0, zones)
    state, decisions = run(steps, config)
    at = {step.now: d for step, d in zip(steps, decisions, strict=True)}
    assert Reason.ZONES_UNKNOWN in at[back - 10.0].reasons
    assert at[back].mode is ControlMode.HEATING
    assert at[back].command.ch_enable
    assert not at[back].zones_unknown
    assert state.controlling


def test_no_design_flow_heating_with_every_zone_and_the_outdoor_temperature_unknown() -> None:
    """The outdoor temperature gone for four hours and every zone unknown: no heat — never the
    design flow (the fallback serves only with zones known), and never FALLBACK."""
    config = replace(CONFIG, decision_interval_s=60.0)

    def zones(t: float) -> tuple[ZoneState, ...]:
        return (started("a", t) if t < 10.0 else away("a"),)

    steps = [
        inputs(0.0, zones=zones(0.0)),
        *(
            inputs(t, zones=zones(t), outdoor_sensor=None)
            for t in [*stepped(10.0, 700.0), *range(700, 4 * 3600 + 1, 60)]
        ),
    ]
    _state, decisions = run(steps, config)
    later = decisions[70:]  # after the recognition period
    assert all(d.command is not None and not d.command.ch_enable for d in later)
    assert all(d.mode is ControlMode.IDLE for d in later)
    assert all(d.command.setpoint != pytest.approx(CURVE.design_flow) for d in decisions)
    assert later[-1].command.setpoint == pytest.approx(config.limits.hard_min)
    assert not any(d.mode is ControlMode.FALLBACK for d in decisions)


def test_a_fallback_decided_with_zones_known_ends_with_them() -> None:
    """The outdoor temperature long gone, the zones known and calling: the fallback heats at the
    design flow (decision 9). Every zone gone at once: the recognition period keeps that command;
    the step it ends, heating goes off with the water at the lowest temperature at once — the
    design flow is not kept a moment longer."""
    config = replace(CONFIG, decision_interval_s=300.0)
    lost = 4 * 3600.0

    def zones(t: float) -> tuple[ZoneState, ...]:
        return (started("a", t) if t < lost else away("a"),)

    steps = [
        inputs(0.0, zones=zones(0.0)),
        *(inputs(t, zones=zones(t), outdoor_sensor=None) for t in range(60, int(lost), 60)),
        *(
            inputs(t, zones=zones(t), outdoor_sensor=None)
            for t in stepped(lost, lost + RECOGNITION_S + 20.0)
        ),
    ]
    _state, decisions = run(steps, config)
    at = {step.now: d for step, d in zip(steps, decisions, strict=True)}
    assert at[lost - 60.0].mode is ControlMode.FALLBACK
    assert at[lost - 60.0].command == BoilerCommand(True, pytest.approx(CURVE.design_flow))
    assert at[lost + 10.0].reasons == (Reason.ZONES_RECOGNITION,)  # held meanwhile
    end = at[lost + RECOGNITION_S]
    assert end.mode is ControlMode.IDLE
    assert end.command == BoilerCommand(False, pytest.approx(config.limits.hard_min))
    assert Reason.ZONES_UNKNOWN in end.reasons


def test_a_transient_loss_of_every_zone_does_not_start_the_boiler() -> None:
    """T-28 (S-03): summer, the only zone off; VT reloads it — unavailable for three steps, then
    its placeholder: the recognition period keeps "off", and no step switches heating on."""

    def zones(t: float) -> tuple[ZoneState, ...]:
        if 30.0 <= t < 60.0:
            return (away("a"),)
        if 60.0 <= t < 70.0:
            return (placeholder("a", t),)
        return (started("a", t, heating_enabled=False, valve_open=0.0),)

    steps = during(0.0, 120.0, zones, outdoor_sensor=25.0)
    _state, decisions = run(steps)
    assert all(d.command is not None and not d.command.ch_enable for d in decisions)
    assert not any(d.hand_back for d in decisions)
    assert decisions[-1].mode is ControlMode.IDLE


def unstarted(zone_id: str, t: float, heating_enabled: bool = False) -> ZoneState:
    """A thermostat VT cannot start (an underlying device unavailable): "off" — "heat" for
    over_valve — and VT never calls the manager's ``refresh_state``, which it does only once the
    thermostat is ready (I12.7); its room temperature fresh."""
    return ZoneState(
        zone_id,
        heating_enabled=heating_enabled,
        started=False,
        reported_at=t,
        temperature=19.0,
        valve_open=0.0,
    )


@pytest.mark.parametrize("heating_enabled", [False, True], ids=["off", "heat"])
@pytest.mark.parametrize("config", [CONFIG, THERMOSTAT], ids=["off", "handed_back"])
@pytest.mark.parametrize("how", ["restart", "one_by_one"])
def test_zones_vt_cannot_start_end_in_decision_3s_end_state(
    how: str, config: ControlConfig, heating_enabled: bool
) -> None:
    """SB-02 (decision 1 of 2026-10-05): VT cannot start any thermostat — after a restart with
    the Zigbee or Z-Wave integration down (the recognition period), or one after another (each
    zone's grace) — and never calls the manager's ``refresh_state`` for them (check C's F1;
    I12.7). After the recognition period and the grace every zone
    is unknown: the usual "off" stand-alone, a hand-back to a working thermostat — never IDLE
    with ``NO_DEMAND``."""
    if how == "restart":
        end = RECOGNITION_S

        def zones(t: float) -> tuple[ZoneState, ...]:
            return (
                unstarted("a", t, heating_enabled),
                unstarted("b", t, heating_enabled),
            )

    else:
        end = 20.0 + GRACE_S

        def zones(t: float) -> tuple[ZoneState, ...]:
            return (
                started("a", t) if t < 10.0 else unstarted("a", t, heating_enabled),
                started("b", t) if t < 20.0 else unstarted("b", t, heating_enabled),
            )

    # VT's helper still on: the graces, not VT, are what this pins (I12).
    steps = during(0.0, end + 60.0, zones, vt_heat=True)
    state, decisions = run(steps, config)
    after = [d for s, d in zip(steps, decisions, strict=True) if s.now >= end]
    before = [d for s, d in zip(steps, decisions, strict=True) if s.now < end]
    assert not any(Reason.NO_DEMAND in d.reasons for d in decisions)
    assert not any(d.zones_unknown for d in before)
    assert all(d.zones_unknown and Reason.ZONES_UNKNOWN in d.reasons for d in after)
    if config.working_thermostat:
        assert all(d.mode is ControlMode.HANDED_BACK and d.command is None for d in after)
        backs = [s.now for s, d in zip(steps, decisions, strict=True) if d.hand_back]
        assert backs == ([end] if how == "one_by_one" else [])  # at a restart nothing was taken
    else:
        assert all(d.mode is ControlMode.IDLE for d in after)
        assert all(d.command is not None and not d.command.ch_enable for d in after)
        assert not any(d.hand_back for d in decisions)
    assert not state.latched


def test_home_assistant_starting_keeps_a_restored_command_but_decides_nothing_new() -> None:
    """``ha_starting`` does not stop a command being kept or restored; the recognition period
    cannot end before Home Assistant runs. Without a command held, it blocks as before; another
    blocker stops the restore."""
    starting = (HA_STARTING,)
    steps = [
        *during(0.0, 700.0, lambda t: (started("a", t),), blockers=starting, restored_command=KEPT),
        inputs(700.0, zones=(started("a", 700.0),), restored_command=KEPT),
    ]
    _state, decisions = run(steps)
    assert all(d.command == KEPT for d in decisions[:-1])
    assert all(d.reasons == (Reason.ZONES_RECOGNITION,) for d in decisions[:-1])
    assert decisions[-1].command == BoilerCommand(True, pytest.approx(CURVE.flow(5.0)))
    _state, decisions = run(during(0.0, 60.0, lambda t: (started("a", t),), blockers=starting))
    assert all(d.mode is ControlMode.NOT_ALLOWED and d.command is None for d in decisions)
    other = (HA_STARTING, "vt_central_boiler_active")
    _state, decisions = run(
        during(0.0, 60.0, lambda t: (started("a", t),), blockers=other, restored_command=KEPT)
    )
    assert all(d.mode is ControlMode.NOT_ALLOWED and d.command is None for d in decisions)
    assert not any(d.hand_back for d in decisions)


def test_a_restore_waits_for_its_target_and_the_link_writing_nothing() -> None:
    """Until the write target and the boiler link are there, the restore waits and nothing is
    written; a link not yet reported declares no loss (X2's hook). Once both are there, the
    restored command goes out at once."""
    zones = (placeholder("a", 0.0),)
    steps = [
        inputs(0.0, zones=zones, restored_command=KEPT, target_ready=False),
        inputs(10.0, zones=zones, restored_command=KEPT, boiler_link=False, link_unreported=True),
        inputs(20.0, zones=zones, restored_command=KEPT),
    ]
    state, decisions = run(steps)
    assert [d.command for d in decisions] == [None, None, KEPT]
    assert not any(d.hand_back or d.link_lost for d in decisions)
    assert state.controlling


def test_a_restore_not_given_by_the_end_of_the_recognition_writes_nothing_then() -> None:
    """The restore still waiting when the recognition period ends: that step writes nothing new
    — the owed hand-back goes first (the control unit); the step after decides."""
    steps = [
        *during(
            0.0,
            RECOGNITION_S + 10.0,
            lambda t: (placeholder("a", t),),
            restored_command=KEPT,
            target_ready=False,
        ),
        inputs(RECOGNITION_S + 10.0, zones=(started("a", RECOGNITION_S + 10.0),)),
    ]
    state, decisions = run(steps)
    assert all(d.command is None and not d.hand_back for d in decisions[:-1])
    assert decisions[-2].reasons == (Reason.ZONES_RECOGNITION,)
    assert decisions[-1].command == BoilerCommand(True, pytest.approx(CURVE.flow(5.0)))
    assert state.controlling


def test_a_restore_whose_zones_all_report_at_once_decides_anew_at_once() -> None:
    """Every zone reported at the first step: the recognition period is over at once, and
    control decides anew — no step is lost waiting, nothing handed back first."""
    steps = [inputs(0.0, zones=(started("a", 0.0),), restored_command=KEPT)]
    state, [decision] = run(steps)
    assert decision.command == BoilerCommand(True, pytest.approx(CURVE.flow(5.0)))
    assert not decision.hand_back
    assert state.controlling


def test_vts_decision_unknown_ends_like_every_zone_unknown() -> None:
    """I12 (decision 3): VT's helper neither on nor off while the zones are known: after the
    recognition period, decision 3's end state — with a thermostat, the hand-back; without, the
    usual "off" — and the decision says VT's decision is unknown. Every zone is known meanwhile."""
    steps = during(0.0, 30.0, lambda t: (started("a", t),), vt_heat=None)
    for config, handed_back in ((CONFIG, False), (THERMOSTAT, True)):
        _state, decisions = run(steps, config)
        last = decisions[-1]
        assert not last.zones_unknown
        assert Reason.VT_DECISION_UNKNOWN in last.reasons
        assert Reason.ZONES_UNKNOWN not in last.reasons
        if handed_back:
            assert last.mode is ControlMode.HANDED_BACK
        else:
            assert last.mode is ControlMode.IDLE
            assert not last.command.ch_enable
        assert last.vt_unknown  # PB-03: its own alarm rises here


def test_vt_unknown_and_since_when_follow_the_helper() -> None:
    """PB-03, I12: zones known and VT's decision unknown. The decision says so at once, and the
    zones' watch keeps since when, for the repair issue after ``NO_ZONE_ISSUE_S``: through a
    hand-back and switched off alike. The step the helper reads on or off both end. Negative:
    never in the recognition period, nor with every zone unknown (decision 3's own case)."""
    end = NO_ZONE_ISSUE_S + 10.0
    for config, enabled in ((CONFIG, True), (THERMOSTAT, True), (CONFIG, False)):
        unknown = during(0.0, end, lambda t: (started("a", t),), enabled=enabled, vt_heat=None)
        state, decisions = run(unknown, config)
        assert all(d.vt_unknown for d in decisions)
        assert state.zones.unjudged_since == 0.0
        assert vt_unknown_issue_due(state.zones, NO_ZONE_ISSUE_S)
        assert not vt_unknown_issue_due(state.zones, NO_ZONE_ISSUE_S - 10.0)
        known = inputs(end, zones=(started("a", end),), enabled=enabled, vt_heat=False)
        state, decision = decide(state, known, config)
        assert not decision.vt_unknown
        assert state.zones.unjudged_since is None
    steps = during(0.0, 60.0, lambda t: (started("a", t),), vt_heat=None)
    state, _decisions = run(steps, CONFIG)
    reloading = inputs(60.0, zones=(away("a"),), vt_heat=None)  # VT reloads
    state, decision = decide(state, reloading, CONFIG)
    assert decision.reasons == (Reason.ZONES_RECOGNITION,)
    assert not decision.vt_unknown
    assert state.zones.unjudged_since == 0.0  # held through the recognition period
    for zones in (lambda t: (placeholder("a", t),), lambda _t: (away("a"),)):
        state, decisions = run(during(0.0, end, zones, vt_heat=None), CONFIG)
        assert not any(d.vt_unknown for d in decisions)
        assert state.zones.unjudged_since is None


def tpi_cycle(t: float, on_s: float = 120.0, period_s: float = 300.0) -> tuple[ZoneState, ...]:
    """A switch zone in "heat", its device on for ``on_s`` of every ``period_s`` (VT's TPI
    cycle): its calls start and stop."""
    on = t % period_s < on_s
    return (started("a", t, valve_open=None, on_percent=0.4, device_active=on),)


@pytest.mark.parametrize("period_s", [300.0, 60.0], ids=["five_minutes", "thirty_seconds"])
@pytest.mark.parametrize("config", [CONFIG, THERMOSTAT], ids=["off", "handed_back"])
def test_vt_unknown_holds_through_calls_starting_and_stopping(
    config: ControlConfig, period_s: float
) -> None:
    """Check C's F2 and F3, with VT deciding: the helper unknown while the only zone's calls
    start and stop with VT's cycle. Decision 3's end state holds steadily — a working thermostat
    keeps the boiler, nothing is taken at a call's end and handed back at the next start; stand-
    alone heating stays off — and the repair issue's ten minutes run through the calls. The
    reason is VT's decision, not the zones, which are known (J4 on qas 01ef0a6, A3)."""
    end = 4 * NO_ZONE_ISSUE_S
    state, decisions = run(
        during(0.0, end, lambda t: tpi_cycle(t, period_s / 2.5, period_s), vt_heat=None), config
    )
    assert all(d.vt_unknown and Reason.VT_DECISION_UNKNOWN in d.reasons for d in decisions)
    assert not any(Reason.ZONES_UNKNOWN in d.reasons or d.zones_unknown for d in decisions)
    assert not any(Reason.NO_DEMAND in d.reasons for d in decisions)
    assert not any(d.hand_back for d in decisions)  # nothing was ever taken to hand back
    if config.working_thermostat:
        assert all(d.mode is ControlMode.HANDED_BACK and d.command is None for d in decisions)
    else:
        assert all(d.mode is ControlMode.IDLE and not d.command.ch_enable for d in decisions)
    assert state.zones.unjudged_since == 0.0
    assert vt_unknown_issue_due(state.zones, end)


def test_vt_off_is_no_demand_without_the_end_state() -> None:
    """Summer, negative: VT's helper off, the only zone "off" — no demand; no end state, no
    hand-back, no alarm, no issue."""
    off = during(0.0, 2 * NO_ZONE_ISSUE_S, lambda t: (started("a", t, heating_enabled=False),))
    for config in (CONFIG, THERMOSTAT):
        state, decisions = run(off, config)
        assert all(d.mode is ControlMode.IDLE and Reason.NO_DEMAND in d.reasons for d in decisions)
        assert not any(d.vt_unknown or d.hand_back for d in decisions)
        assert state.zones.unjudged_since is None


def test_a_steady_unknown_zone_with_an_age_limit_set_counts_as_unknown() -> None:
    """Age counts only against a limit that is set: then a zone not heard of longer is unknown,
    and alone it leads to decision 3's end state."""
    stale = started("a", -10 * 3600.0)
    config = replace(CONFIG, zone_max_age_s=7200.0)
    steps = [inputs(t, zones=(stale,)) for t in stepped(0.0, RECOGNITION_S + 10.0)]
    _state, decisions = run(steps, config)
    assert decisions[0].reasons == (Reason.ZONES_RECOGNITION,)
    assert Reason.ZONES_UNKNOWN in decisions[-1].reasons
    assert decisions[-1].zones_unknown


# --- I12: VT's central boiler decides; its activation delay is shown ---------------------------


def calling(t: float) -> ControlInputs:
    return inputs(t)


def quiet(t: float) -> ControlInputs:
    return inputs(t, zones=(zone(t, valve_open=0.0),))


def heating_at(steps: list[ControlInputs], decisions: list[ControlDecision]) -> list[float]:
    return [
        step.now
        for step, d in zip(steps, decisions, strict=True)
        if d.command is not None and d.command.ch_enable
    ]


def test_heating_follows_vts_helper_at_every_step_both_ways() -> None:
    """I12: heating on the step VT's helper turns on, off once its "off" has held 2 minutes
    (I12.23, I17.1) — whatever the rooms show: VT's thresholds count what the plugin does not
    see."""
    steps = [
        inputs(0.0, vt_heat=False),
        inputs(10.0, vt_heat=True, zones=(zone(10.0, valve_open=0.0),)),
        inputs(20.0, vt_heat=True),
        inputs(30.0, vt_heat=False, flame=True),
        inputs(150.0, vt_heat=False, flame=True),
    ]
    _state, decisions = run(steps)
    assert heating_at(steps, decisions) == [10.0, 20.0, 30.0]
    assert Reason.NO_DEMAND in decisions[0].reasons
    assert decisions[0].demand is not None
    assert decisions[0].demand.zones_wanting == 1  # a room calls; VT does not
    assert Reason.DEMAND in decisions[1].reasons
    assert [d.calling for d in decisions] == [False, True, True, True, False]


def test_vts_activation_delay_is_shown_while_its_helper_is_off() -> None:
    """VT's event said its delay runs, the helper still off: "off" with the reason
    ``activation_delay``; nothing is held or timed here — the helper turning on heats at once."""
    steps = [inputs(t, vt_heat=False, vt_delay=True) for t in (0.0, 10.0, 20.0)]
    steps.append(inputs(30.0, vt_heat=True))
    _state, decisions = run(steps)
    for d in decisions[:3]:
        assert d.mode is ControlMode.IDLE
        assert d.command is not None
        assert not d.command.ch_enable
        assert Reason.ACTIVATION_DELAY in d.reasons
    assert decisions[3].command.ch_enable
    assert Reason.ACTIVATION_DELAY not in decisions[3].reasons


@pytest.mark.parametrize(
    ("step", "mode"),
    [
        (inputs(0.0, vt_heat=True, vt_delay=True), ControlMode.HEATING),
        (inputs(0.0, vt_heat=None, vt_delay=True), ControlMode.IDLE),
    ],
    ids=["helper_on", "helper_unknown"],
)  # fmt: skip
def test_vts_delay_is_not_shown_while_heating_or_without_vts_off(
    step: ControlInputs, mode: ControlMode
) -> None:
    """Negative: the delay is VT's wait for "on" — not shown while the boiler heats (the helper
    on), nor with VT's decision unknown (decision 3's own case)."""
    _state, [decision] = run([step])
    assert decision.mode is mode
    assert Reason.ACTIVATION_DELAY not in decision.reasons


def test_a_command_restored_after_a_restart_is_kept_in_the_recognition_period() -> None:
    """Decision 3: the restored "on" goes out at once and stays while the zones report, whatever
    VT's helper reads meanwhile; once they have, VT decides — its "off" with the usual hold,
    counted from the period's end at 60 s (I23): heating off at 180 s."""
    steps = [
        *during(0.0, 60.0, lambda t: (placeholder("a", t),), restored_command=KEPT, vt_heat=None),
        *during(
            60.0,
            190.0,
            lambda t: (started("a", t),),
            restored_command=KEPT,
            vt_heat=False,
            flame=True,
        ),
    ]
    _state, decisions = run(steps)
    assert all(d.command is not None for d in decisions)
    assert all(d.command.ch_enable for d in decisions[:-1])  # up to 170 s
    assert not decisions[-1].command.ch_enable


# --- X4: fallback shown only while heating (P-47), the fixed fallback (S-26) -------------------

LOST = 3600.0 + 60.0  # past the hour the last outdoor temperature holds


def test_fallback_is_shown_only_while_heating() -> None:
    """P-47: without any outdoor temperature, FALLBACK only while heating is wanted; with the
    zones satisfied the mode is IDLE."""
    steps = [
        inputs(0.0),
        replace(quiet(LOST - VT_OFF_HOLD_S), outdoor_sensor=None),  # VT's "off" begins (I12.23)
        replace(quiet(LOST), outdoor_sensor=None),
        replace(calling(LOST + 10.0), outdoor_sensor=None),
    ]
    _state, decisions = run(steps, replace(CONFIG, decision_interval_s=60.0))
    assert decisions[2].mode is ControlMode.IDLE
    assert Reason.OUTDOOR_UNKNOWN in decisions[2].reasons
    assert decisions[3].mode is ControlMode.FALLBACK


def test_the_hold_then_the_days_mean_while_the_readings_stay_lost() -> None:
    """S-26, I14.11: the outdoor temperature lost — the curve's last value until an hour has
    passed (the owner's decision of 2026-11-30), then the last day's mean taken then, for as long
    as the readings stay lost, whatever mean comes later; a reading back ends it."""
    config = replace(CONFIG, decision_interval_s=60.0)
    steps = [inputs(0.0)]
    steps += [inputs(t, outdoor_sensor=None, outdoor_day_mean=1.0) for t in (1800.0, 3600.0)]
    steps += [inputs(t, outdoor_sensor=None, outdoor_day_mean=1.0) for t in (LOST, LOST + 60.0)]
    steps += [inputs(LOST + 3600.0, outdoor_sensor=None, outdoor_day_mean=9.0)]
    steps += [inputs(LOST + 3660.0)]
    _state, decisions = run(steps, config)
    for held in decisions[1:3]:
        assert held.command == BoilerCommand(True, pytest.approx(CURVE.flow(5.0)))
        assert Reason.OUTDOOR_HELD in held.reasons
    for mean in decisions[3:6]:
        assert mean.command == BoilerCommand(True, pytest.approx(CURVE.flow(1.0)))
        assert Reason.OUTDOOR_AVERAGE in mean.reasons
        assert mean.mode is ControlMode.HEATING
    assert Reason.OUTDOOR_SENSOR in decisions[6].reasons


def left_out(t: float, **kw) -> ControlInputs:
    """W40: the outdoor sensor is left out — it reaches the curve as no reading, with or without
    one of its own — and control says so (``outdoor_sensor_rejected``)."""
    kw.setdefault("outdoor_sensor", None)
    kw.setdefault("outdoor_sensor_rejected", True)
    return inputs(t, **kw)


def test_a_sensor_left_out_with_the_weather_lost_holds_then_follows_the_weathers_mean() -> None:
    """W40 (W40-D1 a): the sensor left out, the weather entity at −5 °C, then lost. The last
    effective value holds for the hour — 59 min and 60 min (inclusive) are still ``held``, the
    water as before —; at 61 min it is ``average_24h`` at the weather's mean the caller gives
    (−3 °C here: not the sensor's), the water the curve at that mean; days later the same, held
    whatever mean comes later; the weather back takes the curve at once; so does the sensor's
    own reading."""
    config = replace(CONFIG, decision_interval_s=60.0)
    lost = 600.0  # the weather's last reading
    steps = [left_out(lost - 600.0, outdoor_weather=-5.0), left_out(lost, outdoor_weather=-5.0)]
    steps += [left_out(lost + MIN * 59, outdoor_day_mean=-3.0)]
    steps += [left_out(lost + HOUR, outdoor_day_mean=-3.0)]
    steps += [left_out(lost + HOUR + MIN, outdoor_day_mean=-3.0)]
    steps += [left_out(lost + 3 * 86400.0, outdoor_day_mean=8.0)]
    steps += [left_out(lost + 3 * 86400.0 + 60.0, outdoor_weather=-1.0)]
    steps += [inputs(lost + 3 * 86400.0 + 120.0, outdoor_sensor=8.0, outdoor_sensor_rejected=False)]
    state, decisions = run(steps, config)
    assert Reason.OUTDOOR_WEATHER in decisions[1].reasons
    assert decisions[1].command == BoilerCommand(True, pytest.approx(CURVE.flow(-5.0)))
    for held in decisions[2:4]:  # 59 min, and exactly 60 min
        assert Reason.OUTDOOR_HELD in held.reasons
        assert held.command == BoilerCommand(True, pytest.approx(CURVE.flow(-5.0)))
    mean = decisions[4]
    assert Reason.OUTDOOR_AVERAGE in mean.reasons
    assert Reason.OUTDOOR_HELD not in mean.reasons
    assert mean.mode is ControlMode.HEATING
    assert mean.command == BoilerCommand(True, pytest.approx(CURVE.flow(-3.0)))
    later = decisions[5]  # days later, another mean offered: the held one stands
    assert Reason.OUTDOOR_AVERAGE in later.reasons
    assert later.command == BoilerCommand(True, pytest.approx(CURVE.flow(-3.0)))
    assert Reason.OUTDOOR_WEATHER in decisions[6].reasons  # the weather back: at once
    assert Reason.OUTDOOR_AVERAGE not in decisions[6].reasons
    assert Reason.OUTDOOR_SENSOR in decisions[7].reasons  # the sensor's reading changed
    assert state.outdoor.source is OutdoorSource.SENSOR


def test_a_sensor_left_out_with_too_little_of_the_weather_recorded_is_the_cold_day() -> None:
    """The weather's history shorter than 6 h (the caller then gives no mean): after the hour the
    cold-day text and the fallback — the curve at the design point — whatever the sensor read."""
    config = replace(CONFIG, decision_interval_s=60.0)
    steps = [left_out(0.0, outdoor_weather=-5.0), left_out(HOUR + MIN, outdoor_day_mean=None)]
    state, decisions = run(steps, config)
    assert Reason.OUTDOOR_UNKNOWN in decisions[1].reasons
    assert decisions[1].mode is ControlMode.FALLBACK
    assert decisions[1].command == BoilerCommand(True, pytest.approx(CURVE.design_flow))
    assert state.outdoor.source is OutdoorSource.COLD_DAY
    assert state.outdoor.effective is None


def test_a_mean_taken_before_the_update_stays_held_while_the_readings_stay_lost() -> None:
    """W40 "what it does not build": an ``average_24h`` already taken (a restart keeps it) is
    held until a reading returns — a left-out sensor's flag changes nothing of that."""
    config = replace(CONFIG, decision_interval_s=60.0)
    held = OutdoorState(average=2.0, effective=2.0, source=OutdoorSource.AVERAGE, updated_at=0.0)
    steps = [left_out(5 * HOUR, outdoor_day_mean=-9.0), left_out(9 * HOUR, outdoor_day_mean=-9.0)]
    _state, decisions = run(steps, config, ControlState(outdoor=held))
    for decision in decisions:
        assert Reason.OUTDOOR_AVERAGE in decision.reasons
        assert decision.command == BoilerCommand(True, pytest.approx(CURVE.flow(2.0)))


# --- X4: the ramp skipped only for installation caps (S-23) ------------------------------------


def test_a_falling_weather_ceiling_ramps_down() -> None:
    """S-23: the outdoor sensor back after hours at the design flow drops the curve — and its
    ceiling — by 24 K: the setpoint comes down at the ramp's rate, 1 K a minute, not at once."""
    config = replace(
        CONFIG, ramp_k_per_min=1.0, decision_interval_s=60.0, outdoor_time_constant_s=1.0
    )
    steps = [inputs(0.0, outdoor_sensor=-15.0)]
    steps += [inputs(t, outdoor_sensor=9.0) for t in stepped(60.0, 180.0)]
    _state, decisions = run(steps, config)
    assert decisions[0].command.setpoint == pytest.approx(55.0)
    assert decisions[1].target == pytest.approx(31.0)  # the ceiling now 41: 14 K below 55
    setpoints = [d.command.setpoint for d in decisions]
    drops = [a - b for a, b in pairwise(setpoints)]
    assert drops[0] == pytest.approx(1.0)  # a minute since the first step
    assert all(drop == pytest.approx(1.0 / 6.0) for drop in drops[1:])
    assert all(Reason.RAMP in d.reasons for d in decisions[1:])


@pytest.mark.parametrize(
    "cap",
    [
        {"limits": FlowLimits(hard_min=25.0, hard_max=40.0)},
        {"circuit_max": 40.0},
        {"boiler_max": 40.0},
    ],
    ids=["hard_max", "circuit_max", "boiler_max"],
)
def test_an_installation_cap_applies_at_once(cap: dict) -> None:
    """A setpoint above an installation cap — the highest water temperature, the circuit's,
    the boiler's — meets it at once, unramped."""
    config = replace(CONFIG, ramp_k_per_min=0.1, decision_interval_s=60.0)
    state, _ = run([inputs(0.0, outdoor_sensor=-10.0)], config)
    _state, [decision] = run([inputs(60.0, outdoor_sensor=-10.0)], replace(config, **cap), state)
    assert decision.command.setpoint == 40.0
    assert Reason.RAMP not in decision.reasons


# --- X4: the comfort correction (principle 13; S-08, S-24, S-25, P-46, P-38) ------------------


def test_heat_flows_by_the_flame_when_known() -> None:
    """S-24: the flame off while heating is commanded — no rise; the flame unknown — the
    command decides; hot water — no rise."""
    for kw, rises in (
        ({"flame": False}, False),
        ({"flame": None}, True),
        ({"flame": True}, True),
        ({"flame": True, "dhw": True}, False),
        ({"flame": True, "dhw": None}, True),
    ):
        state, _ = run(minutes(0.0, 31, lambda t: (short(t),), **kw), WATER, held())
        assert (state.correction == pytest.approx(1.0)) is rises, kw
        assert (state.correction == 0.0) is not rises, kw


def test_only_zones_taking_heat_stop_the_rise() -> None:
    """S-08: a zone 2 K too warm whose valve VT closed (eco) takes no heat: the rise goes on.
    One taking heat — its valve open, or its device on — stops it."""
    for other, rises in (
        ({"valve_open": 0.0}, True),
        ({"valve_open": 0.04}, True),  # below 5 %: not taking heat
        ({"valve_open": 0.5}, False),
        ({"valve_open": None, "device_active": True}, False),
    ):

        def zones(t: float, other: dict = other) -> tuple[ZoneState, ...]:
            return (short(t), ZoneState("b", 23.0, 21.0, True, reported_at=t, **other))

        state, _ = run(minutes(0.0, 31, zones), WATER, held("z", "a", "b"))
        assert (state.correction > 0.0) is rises, other


def test_the_correction_stays_while_a_cap_holds_the_setpoint() -> None:
    """T-48 (S-25): the circuit maximum equal to the curve and a saturated cold zone: 200 min
    of steps — no rise, and no "at limit". At its edge already, a cap pauses the "at limit"
    timer. Negative: without the cap the correction rises, and at its edge the timer runs."""
    capped = replace(WATER, circuit_max=CURVE.flow(5.0))
    state, decisions = run(minutes(0.0, 200, lambda t: (short(t),)), capped)
    assert state.correction == 0.0
    assert not any(d.correction_at_limit for d in decisions)
    edge = replace(ControlState(), correction=CORRECTION_MAX_K)
    state, decisions = run(minutes(0.0, 241, lambda t: (short(t),)), capped, edge)
    assert state.correction == CORRECTION_MAX_K
    assert not any(d.correction_at_limit for d in decisions)
    assert state.correction_limit_s == 0.0  # paused while the cap held
    state, decisions = run(minutes(0.0, 241, lambda t: (short(t),)), WATER, edge)
    assert decisions[-1].correction_at_limit
    assert state.correction_limit_s >= CORRECTION_LIMIT_S


def test_the_correction_does_not_rise_when_the_clock_goes_back() -> None:
    """T-18 (P-46): after a decision at 10000 s (correction 0) — one zone 1.5 K too warm,
    another at 8 °C — a step at 6400 s with the second zone at 4.5 °C: the correction stays 0,
    and no reason says comfort correction."""

    def zones(t: float, second: float) -> tuple[ZoneState, ...]:
        return (
            ZoneState("a", 22.5, 21.0, True, reported_at=t, valve_open=0.3),
            ZoneState("b", second, 21.0, True, reported_at=t, valve_open=1.0),
        )

    state, _ = run([inputs(10000.0, zones=zones(10000.0, 8.0), flame=True)], WATER)
    assert state.correction == 0.0
    state, [decision] = run([inputs(6400.0, zones=zones(6400.0, 4.5), flame=True)], WATER, state)
    assert decision.mode is ControlMode.HEATING
    assert state.correction == 0.0
    assert Reason.COMFORT_CORRECTION not in decision.reasons


def test_the_correction_rises_at_most_3_k_a_day() -> None:
    """Principle 13's daily rate (provisional, K4): 3 K up, back down, and no more rise within
    24 h of the first; a day later it rises again."""
    assert CORRECTION_DAY_K == 3.0
    state, _ = run(minutes(0.0, 91, lambda t: (short(t),)), WATER, held())
    assert state.correction == pytest.approx(3.0)
    state, _ = run(minutes(5460.0, 45, lambda t: (satisfied(t),)), WATER, state)
    assert state.correction == pytest.approx(0.0)
    state, _ = run(minutes(8220.0, 60, lambda t: (short(t),)), WATER, state)
    assert state.correction == 0.0  # the day's rise is spent
    next_day = 86400.0 + 5460.0
    state = replace(state, outdoor_seen=())  # the hour before it read (rule 5)
    state, _ = run(minutes(next_day, 30, lambda t: (short(t),)), WATER, state)
    assert state.correction == pytest.approx(1.0)


def test_the_correction_freezes_during_hot_water() -> None:
    """Principle 13 (5): neither rise nor fall while hot water runs. Negative: hot water not
    known, or not running, freezes nothing (I8.1c: foreign heat no longer freezes it)."""
    start = replace(ControlState(), correction=2.0)
    state, _ = run(minutes(0.0, 30, lambda t: (satisfied(t),), dhw=True), WATER, start)
    assert state.correction == 2.0  # no fall
    state, _ = run(minutes(0.0, 30, lambda t: (short(t),), dhw=True), WATER, start)
    assert state.correction == 2.0  # no rise
    for kw in ({"dhw": None}, {"dhw": False}):
        state, _ = run(minutes(0.0, 31, lambda t: (satisfied(t),), **kw), WATER, start)
        assert state.correction == pytest.approx(0.0), kw


def test_the_correction_does_not_rise_while_the_boiler_clips() -> None:
    """A clipped read-back holds the setpoint as a cap does: no rise, and at the edge the "at
    limit" timer pauses."""
    state, _ = run(minutes(0.0, 60, lambda t: (short(t),), clipped=True), WATER)
    assert state.correction == 0.0
    edge = replace(ControlState(), correction=3.0)
    _state, decisions = run(minutes(0.0, 241, lambda t: (short(t),), clipped=True), WATER, edge)
    assert not any(d.correction_at_limit for d in decisions)


def test_reset_correction_clears_the_value_and_its_timers() -> None:
    """Answer J: the pure reset — correction 0, the "at limit" timer and the heat counted
    cleared, the water decided anew at the next step; the rise may start again under its
    rules (the day's 3 K counts what rose before)."""
    state, _ = run(minutes(0.0, 61, lambda t: (short(t),)), WATER, held())
    assert state.correction == pytest.approx(2.0)
    reset = reset_correction(replace(state, correction_limit_s=100.0, heat_s=50.0))
    assert reset.correction == 0.0
    assert reset.correction_limit_s == 0.0
    assert reset.heat_s == 0.0
    assert reset.decided_at is None
    assert reset.rises == state.rises
    state, decisions = run(minutes(3660.0, 1, lambda t: (short(t),)), WATER, reset)
    assert Reason.COMFORT_CORRECTION not in decisions[0].reasons  # the water decided anew
    state, _ = run(minutes(3720.0, 60, lambda t: (short(t),)), WATER, state)
    assert state.correction == pytest.approx(1.0)  # what is left of the day's 3 K


def test_the_decision_carries_the_correction() -> None:
    """P-38: the correction is published — each decision carries its value; a hand-back
    resets it."""
    state, decisions = run(minutes(0.0, 31, lambda t: (short(t),)), WATER, held())
    assert decisions[-1].correction == pytest.approx(1.0) == state.correction
    _state, [off] = run([inputs(1900.0, enabled=False)], WATER, state)
    assert off.correction == 0.0


# --- Decision 11 of 0.2.3 (SB-11): principle 13's rules 3 and 5 --------------------------------


def short_with_starts(start: float, count: int, starts: tuple[float, ...]) -> list[ControlInputs]:
    """A step a minute, a zone short, the flame on; the starts seen up to each step."""
    return [
        inputs(t, zones=(short(t),), flame=True, starts=tuple(x for x in starts if x <= t))
        for t in (start + m * 60.0 for m in range(count))
    ]


def test_rule_3_the_correction_rises_while_the_starts_do_not_rise() -> None:
    """As many starts since it began as in the same hours before it — equal spans, each
    start counted once its span reaches it: it rises."""
    state, _ = run(short_with_starts(0.0, 31, (-1200.0, 1400.0)), WATER, held())
    assert state.correction == pytest.approx(1.0)
    assert state.starts_baseline is not None
    assert state.starts_baseline.before == (-1200.0,)  # the starts before it began


def test_rule_3_the_correction_steps_back_while_the_starts_rise() -> None:
    """A start after it began, none in the same hours before: it falls at its fall rate, and a
    rise after it reached 0 is judged against the same hours — no rise while they still show
    more starts."""
    state, _ = run(short_with_starts(0.0, 31, ()), WATER, held())
    assert state.correction == pytest.approx(1.0)
    began = state.starts_baseline
    assert began is not None
    state, decisions = run(short_with_starts(1860.0, 20, (1900.0,)), WATER, state)
    assert decisions[1].correction < 1.0  # stepping back from the step after the start
    assert state.correction == 0.0
    state, _ = run(short_with_starts(3060.0, 30, (1900.0,)), WATER, state)
    assert state.correction == 0.0
    assert state.starts_baseline is not None
    assert state.starts_baseline.began == began.began  # the same hours, not new ones


def test_one_step_back_after_the_limit_with_the_days_rise_spent_still_warns() -> None:
    """J4's L13 (Q1's first run), the user's decision of 2026-11-22: the correction reaches its
    limit, the day's 3 K spent; the starts rise for a moment and rule 3 steps it back; it cannot
    rise again until a day has passed, the room still short. That time counts as at its limit,
    so the warning comes after three hours, not a day later."""
    before = -92 * 60.0  # once the span since it began reaches back to it, the starts are even
    state, _ = run(short_with_starts(0.0, 91, (before,)), WATER, held())
    assert state.correction == 3.0
    state, _ = run(short_with_starts(91 * 60.0, 3, (before, 91 * 60.0)), WATER, state)
    assert state.correction < 3.0  # stepped back
    state, decisions = run(short_with_starts(94 * 60.0, 200, (before, 91 * 60.0)), WATER, state)
    assert state.correction < 3.0  # it cannot rise: the day's rise is spent
    assert decisions[-1].correction_at_limit


def test_the_days_rise_spent_without_a_room_short_is_no_warning() -> None:
    """Negative: the day's rise spent, the rooms then satisfied — the correction falls and
    nothing is at its limit."""
    state, _ = run(minutes(0.0, 91, lambda t: (short(t),)), WATER, held())
    assert state.correction == 3.0
    state, decisions = run(minutes(5460.0, 240, lambda t: (satisfied(t),)), WATER, state)
    assert state.correction < 3.0
    assert not decisions[-1].correction_at_limit
    assert state.correction_limit_s == 0.0


def test_rule_3_unknown_starts_never_raise_the_correction() -> None:
    """Negative: the starts unknown — no rise; the fall goes on."""
    state, _ = run(minutes(0.0, 31, lambda t: (short(t),), starts=None), WATER)
    assert state.correction == 0.0
    assert state.starts_baseline is None
    start = replace(ControlState(), correction=2.0)
    state, _ = run(minutes(0.0, 10, lambda t: (satisfied(t),), starts=None), WATER, start)
    assert state.correction < 2.0


def test_rules_3_and_5_change_nothing_with_the_correction_off() -> None:
    """Negative: the correction off — 0, no baseline, whatever the starts and the weather."""
    off = replace(WATER, comfort_correction=False)
    for kw in ({"starts": (100.0,)}, {"starts": None}, {"outdoor_sensor": -20.0}):
        state, _ = run(minutes(0.0, 31, lambda t: (short(t),), **kw), off)
        assert state.correction == 0.0, kw
        assert state.starts_baseline is None, kw


def hour_read(values: Callable[[float], float]) -> tuple[tuple[float, float], ...]:
    """Readings every 5 minutes over the hour before 0."""
    return tuple((t, values(t)) for t in (-3600.0 + 300.0 * k for k in range(12)))


def falls_from_2k(seen: tuple[tuple[float, float], ...], **kw: float | None) -> float:
    """The correction after ten minutes with every zone satisfied, from 2 K."""
    start = ControlState(correction=2.0, outdoor_seen=seen)
    steps = minutes(0.0, 10, lambda t: (satisfied(t),), **kw)
    state, _ = run(steps, WATER, start)
    return state.correction


def rises_from_1k(seen: tuple[tuple[float, float], ...], **kw: float | None) -> float:
    """The correction after ten minutes with a zone short, from 1 K (a third of a kelvin when
    it rises)."""
    start = held(state=ControlState(correction=1.0, outdoor_seen=seen))
    state, _ = run(minutes(0.0, 11, lambda t: (short(t),), **kw), WATER, start)
    return state.correction


def too_warm(t: float) -> ZoneState:
    """A zone still taking heat (its valve wide open) with the room 1.5 K over its setpoint."""
    return ZoneState("z", 22.5, 21.0, True, reported_at=t, valve_open=0.9)


def test_rule_5_extreme_weather_freezes_only_the_rise() -> None:
    """Below the design outdoor temperature (-15 °C), or changing faster than 2 K per hour —
    falling or rising: no rise. The fall — the rooms satisfied or too warm — passes: a fast
    outdoor rise (sun on the sensor, a warm front) must not hold the water up while rooms
    overshoot (M1 of the part-2 check). Negatives: steady weather, a slow change, the design
    temperature itself — it rises."""
    steady = hour_read(lambda _t: 5.0)
    assert rises_from_1k(steady) > 1.2
    assert rises_from_1k(hour_read(lambda t: 5.0 - t / 3600.0)) > 1.2  # 1 K per hour
    design = hour_read(lambda _t: -15.0)
    assert rises_from_1k(design, outdoor_sensor=-15.0) > 1.2
    falling = hour_read(lambda t: 5.0 - 3.0 * t / 3600.0)  # 3 K per hour
    rising = hour_read(lambda t: 5.0 + 3.0 * t / 3600.0)
    cold = hour_read(lambda _t: -16.0)
    for seen, kw in ((falling, {}), (rising, {}), (cold, {"outdoor_sensor": -16.0})):
        assert rises_from_1k(seen, **kw) == 1.0  # no rise
        assert falls_from_2k(seen, **kw) < 2.0  # rooms satisfied: it falls
        start = ControlState(correction=2.0, outdoor_seen=seen)
        state, _ = run(minutes(0.0, 10, lambda t: (too_warm(t),), **kw), WATER, start)
        assert state.correction < 2.0  # rooms too warm: it falls


def test_rule_5_rule_3s_step_back_passes_the_freeze() -> None:
    """Rule 3's step back — more starts since it began — is a fall: extreme weather does not
    stop it."""
    state, _ = run(short_with_starts(0.0, 31, ()), WATER, held())
    assert state.correction == pytest.approx(1.0)
    steps = [
        replace(step, outdoor_sensor=-16.0)  # below the design outdoor temperature
        for step in short_with_starts(1860.0, 20, (1900.0,))
    ]
    state, _ = run(steps, WATER, state)
    assert state.correction < 0.5  # 20 minutes at the fall rate


def test_rule_5_unknown_weather_freezes_only_the_rise() -> None:
    """No reading, or less than an hour of readings to judge the rate by: no rise; the fall
    passes. Negative: the weather entity's reading serves without the sensor — it rises."""
    steady = hour_read(lambda _t: 5.0)
    assert rises_from_1k(steady, outdoor_sensor=None) == 1.0
    assert rises_from_1k(steady[6:]) == 1.0  # half an hour of readings
    assert rises_from_1k((), outdoor_sensor=None) == 1.0
    assert rises_from_1k(steady, outdoor_sensor=None, outdoor_weather=5.0) > 1.2
    assert falls_from_2k(steady, outdoor_sensor=None) < 2.0
    assert falls_from_2k(steady[6:]) < 2.0
    assert falls_from_2k((), outdoor_sensor=None) < 2.0


def test_rule_5_the_first_hour_after_a_start_reads_the_weather() -> None:
    """After a restart no reading is kept: the correction waits an hour of readings, then
    rises; the readings are followed whatever control does."""
    state = ControlState()
    for step in minutes(0.0, 31, lambda t: (short(t),)):
        state, _ = decide(state, step, WATER)
    assert state.correction == 0.0
    assert state.outdoor_seen[0] == (0.0, 5.0)
    for step in minutes(1860.0, 60, lambda t: (short(t),)):
        state, _ = decide(state, step, WATER)
    assert 0.5 < state.correction < 1.5  # rising from the hour on


# --- X8: on/off control through a relay (class 3) ---------------------------------------------

ON_OFF = ControlConfig(
    curve=CURVE, ramp_k_per_min=None, on_off=True, stale_hand_back_s=None, comfort_correction=False
)


def test_on_off_mode_heats_without_a_water_temperature() -> None:
    """R5: a calling zone and no outdoor temperature — heating on, no setpoint, HEATING; never
    FALLBACK, however long the outdoor temperature stays away; the curve, limits and ramp not
    used."""
    steps = [inputs(t, outdoor_sensor=None) for t in stepped(0.0, 5 * 3600.0, 60.0)]
    state, decisions = run(steps, ON_OFF)
    assert all(d.command == BoilerCommand(True, None) for d in decisions)
    assert all(d.mode is ControlMode.HEATING for d in decisions)
    assert all(d.target is None for d in decisions)
    assert all(Reason.DEMAND in d.reasons for d in decisions)
    assert not any(r.value.startswith("limit_") or r is Reason.RAMP for r in decisions[-1].reasons)
    assert state.controlling
    assert state.correction == 0.0


def test_on_off_mode_idle_and_heating() -> None:
    """No demand: IDLE, off — a cold room VT has off included (frost protection is VT's). VT
    calling: HEATING, on."""
    _state, [idle] = run([inputs(0.0, zones=(zone(0.0, valve_open=0.0),))], ON_OFF)
    assert idle.mode is ControlMode.IDLE
    assert idle.command == BoilerCommand(False, None)
    cold = zone(0.0, valve_open=0.05, temperature=4.0, heating_enabled=False)
    _state, [off] = run([inputs(0.0, zones=(cold,))], ON_OFF)
    assert off.command == BoilerCommand(False, None)
    _state, [on] = run([inputs(0.0)], ON_OFF)
    assert on.mode is ControlMode.HEATING
    assert on.command == BoilerCommand(True, None)


def irregular(start: float, span: float) -> list[float]:
    """Control's steps from ``start`` for at least ``span`` seconds, 10 to 60 s apart."""
    gaps = (10.0, 35.0, 60.0, 25.0, 45.0)
    times = [start]
    while times[-1] < start + span:
        times.append(times[-1] + gaps[len(times) % len(gaps)])
    return times


def _relay_config(**control: object) -> ControlConfig:
    """The relay path's control, parsed as the plugin does (answers F, M)."""
    from custom_components.vtherm_smart_boiler.control_config import parse_control
    from custom_components.vtherm_smart_boiler.core.installation import (
        Boiler,
        BoilerClass,
        Circuit,
        Installation,
        Zone,
    )

    installation = Installation(
        Boiler(BoilerClass.ON_OFF), (Circuit("main"),), (Zone("a", "main"), Zone("b", "main"))
    )
    data = {"write_path": "relay", "relay_entity": "switch.boiler", **control}
    return parse_control(data, installation, None).loop.control


@pytest.mark.parametrize(
    ("control", "handed_back"),
    [
        ({}, False),
        ({"own_room_controller": True, "relay_rest_state": "on"}, True),
        ({"own_room_controller": True, "relay_rest_state": "off"}, False),  # answer M
        ({"relay_rest_state": "on"}, False),  # negative: resting "on" is no working thermostat
    ],
)
def test_on_off_mode_every_zone_unknown_after_the_grace_is_off(
    control: dict[str, object], handed_back: bool
) -> None:
    """Decision 3 on the relay path: every zone unknown after the grace — the relay off, reason
    ``zones_unknown``, never its rest state; with the tick "the boiler has its own room
    controller" and the rest state "on" (the relay is its heat-demand contact) handed back to it
    instead, without a latch (answers F, M)."""
    config = _relay_config(**control)
    assert config.on_off
    assert config.working_thermostat is handed_back
    steps = during(0.0, 10.0 + 10.0 + GRACE_S + 30.0, gone_after(10.0))
    state, decisions = run(steps, config)
    after = [d for s, d in zip(steps, decisions, strict=True) if s.now >= 20.0 + GRACE_S]
    assert all(d.zones_unknown for d in after)
    assert all(d.reasons == (Reason.ZONES_UNKNOWN,) for d in after)
    if handed_back:
        backs = [s.now for s, d in zip(steps, decisions, strict=True) if d.hand_back]
        assert backs == [20.0 + GRACE_S]
        assert all(d.mode is ControlMode.HANDED_BACK and d.command is None for d in after)
    else:
        assert not any(d.hand_back for d in decisions)
        assert all(d.command == BoilerCommand(False, None) for d in after)
        assert all(d.mode is ControlMode.IDLE for d in after)
    assert not state.latched


def test_on_off_mode_never_hands_back_for_a_lost_link() -> None:
    """R6: the link is the relay; the boiler's own signals never gate a relay (the control unit
    keeps ``boiler_link`` true there), and even an hour without them hands nothing back."""
    steps = [inputs(t, boiler_link=False) for t in stepped(0.0, 3600.0, 10.0)]
    _state, decisions = run([inputs(0.0), *steps[1:]], ON_OFF)
    assert not any(d.hand_back for d in decisions)
    assert not any(d.link_lost for d in decisions)
    _state, decisions = run([inputs(t) for t in stepped(0.0, 600.0)], ON_OFF)
    assert all(d.command == BoilerCommand(True, None) for d in decisions)


def test_on_off_mode_follows_vt_and_shows_its_delay() -> None:
    """I12 on the relay path: the relay follows VT's helper; VT's activation delay is shown
    while the helper is off; a command restored after a restart is kept meanwhile."""
    steps = [
        inputs(0.0, vt_heat=False, vt_delay=True),
        inputs(10.0, vt_heat=True),
        # A relay without a flame signal: VT's "off" held by time (I26.1).
        inputs(20.0, vt_heat=False, flame=None),
        inputs(140.0, vt_heat=False, flame=None),
    ]
    _state, [waiting, on, held, off] = run(steps, ON_OFF)
    assert waiting.command == BoilerCommand(False, None)
    assert Reason.ACTIVATION_DELAY in waiting.reasons
    assert on.command == BoilerCommand(True, None)
    assert held.command == BoilerCommand(True, None)  # VT's "off" held 2 min (I12.23, I17.1)
    assert off.command == BoilerCommand(False, None)
    restored = BoilerCommand(True, None)
    _state, [kept] = run(
        [inputs(0.0, zones=(placeholder("a", 0.0),), restored_command=restored)], ON_OFF
    )
    assert kept.command == restored
    assert kept.reasons == (Reason.ZONES_RECOGNITION,)


# --- Y1: boiler protection — the boiler's own fault (a stated exception of principle 12) -------


def fault_steps(
    readings: Iterable[tuple[float, bool | None]],
    *,
    gated: bool = False,
    gate: bool | None = None,
    **kw,
) -> list[ControlInputs]:
    """Control's inputs from a fault signal's readings, the five-minute hold measured on the
    control clock as the control unit does (``core.alarms``)."""
    since: float | None = None
    steps = []
    for t, flag in readings:
        since = follow_fault(since, fault_counts(flag, gated=gated, gate=gate), t)
        steps.append(inputs(t, boiler_fault=fault_holds(since, t), **kw))
    return steps


def test_a_boiler_fault_sends_off_without_hand_back_or_latch() -> None:
    """Control holding, the boiler's own fault on for 5 min: the usual "off" — heating off,
    the water as decided — mode ``boiler_fault``, with no hand-back and no latch. When the
    fault clears, heating follows the zones in the same step."""
    assert BOILER_FAULT_HOLD_S == 300.0
    steps = fault_steps([(t, t >= 10.0) for t in stepped(0.0, 320.0)])
    steps.append(inputs(320.0))  # the fault reads off
    state, decisions = run(steps)
    at = {s.now: d for s, d in zip(steps, decisions, strict=True)}
    assert at[300.0].command == BoilerCommand(True, pytest.approx(CURVE.flow(5.0)))  # 4:50
    fault = at[310.0]  # five minutes on
    assert fault.mode is ControlMode.BOILER_FAULT
    assert fault.command == BoilerCommand(False, pytest.approx(CURVE.flow(5.0)))
    assert Reason.BOILER_FAULT in fault.reasons
    assert not any(d.hand_back for d in decisions)
    back = at[320.0]
    assert back.mode is ControlMode.HEATING
    assert back.command == BoilerCommand(True, pytest.approx(CURVE.flow(5.0)))
    assert not state.latched
    assert state.controlling


def test_the_fault_stop_ends_at_once_when_the_signal_is_unknown() -> None:
    """Unknown or unavailable counts as no fault: the stop ends in that very step, with no
    hold at its end — a broken or silent signal never keeps heating off."""
    readings = [(t, True) for t in stepped(0.0, 310.0)] + [(310.0, None), (320.0, True)]
    steps = fault_steps(readings)
    _state, decisions = run(steps)
    assert decisions[-3].mode is ControlMode.BOILER_FAULT  # 300 s
    assert decisions[-2].mode is ControlMode.HEATING  # unknown: heating at once
    assert decisions[-1].mode is ControlMode.HEATING  # on again: five more minutes first
    assert fault_counts(None, gated=False, gate=None) is False
    assert follow_fault(250.0, False, 310.0) is None


def test_the_fault_stop_holds_while_any_mapped_fault_still_counts() -> None:
    """SB-31: low pressure on for 30 min stops heating; the lockout flag comes on, the user
    refills — the stop holds while the lockout still reads on, though it has counted under
    five minutes, and ends in the step no mapped fault counts."""
    pressure: float | None = None
    lockout: float | None = None
    stopped = False
    seen: dict[float, bool] = {}
    for t in stepped(0.0, 2400.0):
        pressure = follow_fault(pressure, t < 1800.0, t)
        lockout = follow_fault(lockout, 1700.0 <= t < 2200.0, t)
        stopped = fault_stops(stopped, (pressure, lockout), t)
        seen[t] = stopped
    assert not seen[290.0]
    assert seen[300.0]
    assert seen[1800.0]  # refilled: the lockout has counted 100 s, the stop holds
    assert seen[2190.0]
    assert not seen[2200.0]  # no fault counts: heating again in that step


def test_the_fault_stop_without_a_counting_fault_ends_or_never_begins() -> None:
    """SB-31's negative: unknown flags (no ``since``) never keep or start a stop; a fault
    counting under five minutes starts none."""
    assert not fault_stops(True, (None, None), 10.0)
    assert not fault_stops(False, (), 10.0)
    assert not fault_stops(False, (5.0,), 10.0)
    assert fault_stops(True, (5.0, None), 10.0)


def test_a_fault_shorter_than_five_minutes_changes_nothing() -> None:
    """Negative: on for 4 min 59 s, then off — heating follows the zones throughout."""
    readings = [(t, True) for t in (0.0, 60.0, 120.0, 180.0, 240.0, 299.0)] + [(300.0, False)]
    _state, decisions = run(fault_steps(readings))
    assert all(d.mode is ControlMode.HEATING for d in decisions)
    assert all(d.command is not None and d.command.ch_enable for d in decisions)


def test_no_fault_signal_mapped_changes_nothing() -> None:
    """Negative: without a fault signal nothing is known of a fault — heating is decided as
    usual; an unknown flag counts as no fault, however long."""
    _state, decisions = run([inputs(t) for t in stepped(0.0, 600.0)])
    assert all(d.mode is ControlMode.HEATING for d in decisions)
    assert ControlInputs(now=0.0, enabled=True).boiler_fault is False
    _state, decisions = run(fault_steps([(t, None) for t in stepped(0.0, 600.0)]))
    assert all(d.mode is ControlMode.HEATING for d in decisions)


def test_a_gateway_fault_flag_counts_only_with_the_fault_indication_on() -> None:
    """Q3.9: a flag the OpenTherm Gateway reports may be stale — it read the fault details once
    and never after the fault cleared: it counts only while the boiler's fault indication reads
    a known "on"; off or unknown, the flag changes nothing."""
    readings = [(t, True) for t in stepped(0.0, 320.0)]
    for gate, mode in (
        (True, ControlMode.BOILER_FAULT),
        (False, ControlMode.HEATING),
        (None, ControlMode.HEATING),
    ):
        _state, decisions = run(fault_steps(readings, gated=True, gate=gate))
        assert decisions[-1].mode is mode, gate


def test_the_relay_is_switched_off_for_a_boiler_fault() -> None:
    """On the relay path "off" is the relay off (X8)."""
    steps = fault_steps([(t, True) for t in stepped(0.0, 320.0)])
    _state, decisions = run(steps, ON_OFF)
    assert decisions[-1].mode is ControlMode.BOILER_FAULT
    assert decisions[-1].command == BoilerCommand(False, None)
    assert not any(d.hand_back for d in decisions)


def test_a_boiler_fault_in_the_recognition_period_takes_nothing() -> None:
    """Decision 3: in the recognition period nothing new is taken — with a fault and no command
    held, nothing is written; a command restored after a restart goes out as "off"."""
    zones = (placeholder("a", 0.0),)
    _state, [nothing] = run([inputs(0.0, zones=zones, boiler_fault=True)])
    assert nothing.command is None
    assert Reason.BOILER_FAULT in nothing.reasons
    restored = BoilerCommand(True, 45.0)
    _state, [kept] = run([inputs(0.0, zones=zones, boiler_fault=True, restored_command=restored)])
    assert kept.command == BoilerCommand(False, 45.0)
    assert kept.mode is ControlMode.BOILER_FAULT
    assert not kept.hand_back


def test_switched_on_with_the_link_lost_control_shows_handed_back_at_once() -> None:
    """Y1 (decision 7): an allow-listed alarm active when control is switched on — after the
    allow-list only the lost boiler link can be — keeps control from writing: mode
    ``handed_back`` at once, with no latch; it resumes by itself once the link has been fresh
    for a minute (X2). A stale spell short of a loss only waits."""
    stale = [inputs(t, enabled=False, boiler_link=False) for t in stepped(0.0, 310.0)]
    state, decisions = run(stale)
    assert decisions[-1].link_lost
    state, [switched_on] = run([inputs(310.0, boiler_link=False)], state=state)
    assert switched_on.mode is ControlMode.HANDED_BACK
    assert switched_on.command is None
    assert not switched_on.hand_back
    assert not state.latched
    _state, [short] = run([inputs(0.0, boiler_link=False)])
    assert short.mode is ControlMode.WAITING_DATA


# --- P-115: the controller's precedence, as a table ---------------------------------------------
# Several conditions at once, and which one the decision follows: switched off, then a latch or
# an alarm set to hand back, then the blockers, then the boiler link, then the read-back, then a
# boiler fault, the recognition period and decision 3's end state, then the heating decision —
# where a fault beats demand, no demand and the fallback. The table the
# splits of ``_decide`` and ``_heating_decision`` must keep green: the last step's mode,
# reasons, command and whether it hands back.

_TAKEN = [inputs(0.0)]
# PB-96: stale up to 300 s, so a row's own step at 310 s is the one where the loss hands back.
_STALE = [inputs(t, boiler_link=False) for t in stepped(10.0, 310.0)]
_R = Reason
_ON, _OFF = BoilerCommand(True, 35.0), BoilerCommand(False, 35.0)
_COLD_OFF = {"temperature": 3.0, "heating_enabled": False}  # a cold room VT has off


def _cold(t: float, **kw) -> ZoneState:
    return zone(t, **(_COLD_OFF | kw))


CONTROLLER_PRECEDENCE = [
    (
        "switched off beats a latch, blockers and a lost link",
        [
            *_TAKEN,
            inputs(10.0, hand_back_alarms=("outside_change",)),
            inputs(
                20.0,
                enabled=False,
                blockers=("no_hand_back",),
                boiler_link=False,
                hand_back_alarms=("outside_change",),
            ),
        ],
        CONFIG,
        (ControlMode.DISABLED, (_R.CONTROL_OFF,), None, False),
    ),
    (
        "an alarm set to hand back latches before the blockers and the link",
        [
            *_TAKEN,
            inputs(
                10.0,
                hand_back_alarms=("outside_change",),
                blockers=("no_hand_back",),
                boiler_link=False,
            ),
        ],
        CONFIG,
        (ControlMode.HANDED_BACK, (_R.ALARM_HAND_BACK,), None, True),
    ),
    (
        "a latch holds through a blocker",
        [
            *_TAKEN,
            inputs(10.0, hand_back_alarms=("outside_change",)),
            inputs(20.0, blockers=("no_hand_back",)),
        ],
        CONFIG,
        (ControlMode.HANDED_BACK, (_R.ALARM_HAND_BACK,), None, False),
    ),
    (
        "the blockers before a lost link",
        [*_TAKEN, *_STALE, inputs(310.0, boiler_link=False, blockers=("no_hand_back",))],
        CONFIG,
        (ControlMode.NOT_ALLOWED, (_R.PRECONDITION,), None, True),
    ),
    (
        "a blocker after a lost link's hand-back",
        [
            *_TAKEN,
            *_STALE,
            inputs(310.0, boiler_link=False),
            inputs(320.0, boiler_link=False, blockers=("no_hand_back",)),
        ],
        CONFIG,
        (ControlMode.NOT_ALLOWED, (_R.PRECONDITION,), None, False),
    ),
    (
        "a link lost while controlling hands back",
        [*_TAKEN, *_STALE, inputs(310.0, boiler_link=False)],
        CONFIG,
        (ControlMode.HANDED_BACK, (_R.BOILER_LINK_STALE,), None, True),
    ),
    (
        "a stale link short of a loss waits, writing nothing",
        [*_TAKEN, inputs(10.0, boiler_link=False)],
        CONFIG,
        (ControlMode.WAITING_DATA, (_R.BOILER_LINK_STALE,), None, False),
    ),
    (
        "a read-back unknown before the take waits",
        [inputs(0.0, read_back_known=False)],
        CONFIG,
        (ControlMode.WAITING_DATA, (_R.READ_BACK_UNKNOWN,), None, False),
    ),
    (
        "a read-back unknown once controlling decides on",
        [*_TAKEN, inputs(10.0, read_back_known=False)],
        CONFIG,
        (ControlMode.HEATING, (_R.OUTDOOR_SENSOR, _R.DEMAND), _ON, False),
    ),
    (
        "Home Assistant starting alone keeps the restored command",
        during(
            0.0,
            20.0,
            lambda t: (placeholder("a", t),),
            blockers=(HA_STARTING,),
            restored_command=KEPT,
        ),
        CONFIG,
        (ControlMode.HEATING, (_R.ZONES_RECOGNITION,), KEPT, False),
    ),
    (
        "Home Assistant starting with another blocker",
        during(
            0.0,
            20.0,
            lambda t: (placeholder("a", t),),
            blockers=(HA_STARTING, "no_hand_back"),
            restored_command=KEPT,
        ),
        CONFIG,
        (ControlMode.NOT_ALLOWED, (_R.PRECONDITION,), None, False),
    ),
    (
        "a boiler fault in the recognition period keeps the command, as off",
        during(
            0.0, 20.0, lambda t: (placeholder("a", t),), restored_command=KEPT, boiler_fault=True
        ),
        CONFIG,
        (
            ControlMode.BOILER_FAULT,
            (_R.ZONES_RECOGNITION, _R.BOILER_FAULT),
            BoilerCommand(False, 45.0),
            False,
        ),
    ),
    (
        "a boiler fault beats VT's call",
        [inputs(0.0, boiler_fault=True)],
        CONFIG,
        (ControlMode.BOILER_FAULT, (_R.OUTDOOR_SENSOR, _R.BOILER_FAULT), _OFF, False),
    ),
    (
        "the recognition period keeps the command held",
        during(0.0, 20.0, lambda t: (placeholder("a", t),), restored_command=KEPT),
        CONFIG,
        (ControlMode.HEATING, (_R.ZONES_RECOGNITION,), KEPT, False),
    ),
    (
        "the recognition period decides nothing new",
        during(0.0, 20.0, lambda t: (placeholder("a", t),)),
        CONFIG,
        (ControlMode.WAITING_DATA, (_R.ZONES_RECOGNITION,), None, False),
    ),
    (
        "every zone unknown with a working thermostat: handed back",
        [inputs(t, zones=(away("a"),)) for t in stepped(0.0, RECOGNITION_S + 20.0)],
        THERMOSTAT,
        (ControlMode.HANDED_BACK, (_R.ZONES_UNKNOWN,), None, False),
    ),
    (
        "every zone unknown without one: off",
        [inputs(t, zones=(away("a"),)) for t in stepped(0.0, RECOGNITION_S + 20.0)],
        CONFIG,
        (ControlMode.IDLE, (_R.OUTDOOR_SENSOR, _R.ZONES_UNKNOWN), _OFF, False),
    ),
    (
        "a cold room VT has off is not heated: frost protection is VT's (I12.10)",
        [inputs(0.0, zones=(_cold(0.0),))],
        CONFIG,
        (ControlMode.IDLE, (_R.OUTDOOR_SENSOR, _R.NO_DEMAND), _OFF, False),
    ),
    (
        "the fallback while heating is wanted without an outdoor temperature",
        [inputs(0.0, outdoor_sensor=None)],
        CONFIG,
        (ControlMode.FALLBACK, (_R.OUTDOOR_UNKNOWN, _R.DEMAND), BoilerCommand(True, 55.0), False),
    ),
    (
        "VT's activation delay running",
        [inputs(0.0, zones=(zone(0.0, valve_open=0.0),), vt_heat=False, vt_delay=True)],
        CONFIG,
        (ControlMode.IDLE, (_R.OUTDOOR_SENSOR, _R.NO_DEMAND, _R.ACTIVATION_DELAY), _OFF, False),
    ),
    (
        "heating held through VT's activation delay (I23)",
        [
            *_TAKEN,
            inputs(10.0, vt_heat=False, flame=True),
            inputs(
                20.0, vt_heat=False, vt_delay=True, vt_delay_at=15.0, vt_delay_s=120.0, flame=True
            ),
        ],
        CONFIG,
        (ControlMode.HEATING, (_R.OUTDOOR_SENSOR, _R.ACTIVATION_DELAY_HELD), _ON, False),
    ),
    (
        "no demand",
        [inputs(0.0, zones=(zone(0.0, valve_open=0.0),))],
        CONFIG,
        (ControlMode.IDLE, (_R.OUTDOOR_SENSOR, _R.NO_DEMAND), _OFF, False),
    ),
    (
        "heating on the curve",
        [inputs(0.0)],
        CONFIG,
        (ControlMode.HEATING, (_R.OUTDOOR_SENSOR, _R.DEMAND), _ON, False),
    ),
]


@pytest.mark.parametrize(
    ("steps", "config", "expected"),
    [row[1:] for row in CONTROLLER_PRECEDENCE],
    ids=[row[0] for row in CONTROLLER_PRECEDENCE],
)
def test_the_precedence_of_the_controller(
    steps: list[ControlInputs],
    config: ControlConfig,
    expected: tuple[ControlMode, tuple[Reason, ...], BoilerCommand | None, bool],
) -> None:
    """P-115: the last step's mode, reasons, command and hand-back, for each set of conditions
    at once."""
    _state, decisions = run(steps, config)
    last = decisions[-1]
    assert (last.mode, last.reasons, last.command, last.hand_back) == expected


@pytest.mark.parametrize(("room", "after"), [(20.75, 1.0), (20.7, 2.0)], ids=["0.25K", "0.3K"])
def test_the_correction_rises_only_for_a_zone_short_by_short_k(room: float, after: float) -> None:
    """TB-19: the correction at 1 K, the one zone fully open (none below 70 %) and its room
    0.25 K short of 21 °C — under ``SHORT_K``: neither short nor satisfied, 30 min of heat flow
    leave the correction at 1 K; 0.3 K short, it rises to 2 K."""
    state, _ = run(minutes(0.0, 31, lambda t: (short(t),)), WATER, held())
    assert state.correction == pytest.approx(1.0)

    def near(t: float) -> tuple[ZoneState, ...]:
        return (
            ZoneState("z", room, 21.0, True, reported_at=t, valve_open=1.0, cycle_s=VT_CYCLE_S),
        )

    state, _ = run(minutes(1860.0, 30, near), WATER, state)
    assert state.correction == pytest.approx(after)


@pytest.mark.parametrize("cap", [80.0, 31.0], ids=["below_cap", "target_at_the_cap"])
def test_the_ramp_lands_exactly_on_its_target_and_never_passes_it(cap: float) -> None:
    """TB-28: 1 K a minute in 10-s steps from 30 °C towards 31 °C — and towards a target equal
    to the circuit's maximum: eight steps rise by 1/6 K each, land exactly on 31 °C and stay."""
    from custom_components.vtherm_smart_boiler.core.controller import _ramp

    setpoint = 30.0
    seen = []
    for _ in range(8):
        setpoint, held = _ramp(setpoint, 31.0, cap, 10.0, 1.0)
        seen.append((setpoint, held))
    assert [s for s, _h in seen] == pytest.approx(
        [30.0 + k / 6.0 for k in range(1, 6)] + [31.0] * 3
    )
    assert all(s <= 31.0 for s, _h in seen)
    assert seen[-3:] == [(31.0, False)] * 3  # exactly the target, no longer held back
    assert all(held for _s, held in seen[:5])
    # 1.5 K a minute: 0.25 K a step, exact in binary — the fourth step's gap equals the step
    # and lands on the target, no longer held back.
    exact = [_ramp(30.0 + k * 0.25, 31.0, cap, 10.0, 1.5) for k in range(4)]
    assert exact == [(30.25, True), (30.5, True), (30.75, True), (31.0, False)]


def test_no_zone_configured_is_not_every_zone_unknown() -> None:
    """TB-29: with no zone configured nothing is unknown — no "every zone unknown" issue."""
    _state, [decision] = run([inputs(0.0, zones=())])
    assert decision.zones_unknown is False


def test_the_last_grace_ending_in_a_fallback_sets_the_lowest_water_at_once() -> None:
    """TB-29 (decision 3): the outdoor unknown, the zones calling — the fallback at the design
    flow, decided at 0, 300 and 600 s. The last zone's grace ends at 620 s: the lowest water
    temperature that step, not at the next decision (900 s)."""
    end = 20.0 + GRACE_S
    steps = during(0.0, end + 30.0, gone_after(10.0), outdoor_sensor=None, vt_heat=True)
    _state, decisions = run(steps)
    at = {step.now: d for step, d in zip(steps, decisions, strict=True)}
    assert at[end - 10.0].command == BoilerCommand(True, fallback_setpoint(CONFIG))
    assert at[end].command == BoilerCommand(False, CONFIG.limits.hard_min)
    assert at[end].zones_unknown


# --- Mutation testing (2026-10-12): the controller's surviving mutants --------------------------


def test_a_decision_interval_of_one_second_is_accepted() -> None:
    """Any positive decision interval is valid, one second and less included. Negative: 0 is
    refused."""
    assert ControlConfig(curve=CURVE, decision_interval_s=1.0).decision_interval_s == 1.0
    assert ControlConfig(curve=CURVE, decision_interval_s=0.5).decision_interval_s == 0.5
    with pytest.raises(ValueError, match="decision interval"):
        ControlConfig(curve=CURVE, decision_interval_s=0.0)


def test_a_failure_outside_the_window_covers_no_time() -> None:
    """Negative: a failed check whose minute ended before the window, or one made just now,
    covers no time in it."""
    assert bad_time(((0.0, True),), 1000.0) == 0.0
    assert bad_time(((100.0, True),), 100.0) == 0.0


def unjudged(moments: Iterable[tuple[float, bool]]) -> OutageWindow:
    """The window after a check at each moment, no loss declared meanwhile — as while a restore
    waits for a boiler link not yet reported (X2)."""
    window = OutageWindow()
    for t, bad in moments:
        window = follow_outage(window, t, bad, lost_s=math.inf)
    return window


def test_a_moment_just_before_the_last_check_is_judged_at_that_check() -> None:
    """Negative: judged at 990 s, ten seconds before its last check, the window still ends at
    that check — [400, 1000]: the failures from 390 to 690 s cover 290 s of it, no loss."""
    window = unjudged([*failing(390.0, 690.0), (690.0, False), (1000.0, False)])
    assert follow_outage(window, 990.0) == follow_outage(window, 1000.0)
    assert not follow_outage(window, 990.0).lost


def test_a_loss_judged_late_begins_at_its_first_failure_inside_the_window() -> None:
    """Judged at 640 s with five minutes as the limit, the failures from 100 to 400 s cover
    five minutes of [40, 640]: a loss, from 100 s — the first minute of the window counts.
    Negative: the failure whose span ended exactly at the window's start, and the good check
    before the first failure, do not move the loss's start earlier."""
    window = unjudged([(0.0, True), (40.0, False), *failing(100.0, 400.0), (400.0, False)])
    assert not window.lost
    lost = follow_outage(window, 640.0, False)
    assert lost.lost
    assert lost.lost_from == 100.0


def test_a_failure_that_left_the_window_does_not_return_with_a_clock_set_back() -> None:
    """C9, negative: at 660 s the failure at 0 s (its span over at 30 s) has left the window
    [60, 660] and goes. The clock then set back to 600 s, it does not count again: the 270 s
    of failures since 330 s are no loss."""
    moments = [(0.0, True), (30.0, False), *failing(330.0, 570.0), (610.0, False), (660.0, False)]
    window = checks(OutageWindow(), moments)
    assert not window.lost
    assert window.checks[0] == (30.0, False)
    assert not follow_outage(window, 600.0, True).lost


def test_a_clock_set_back_during_a_loss_does_not_end_it_early() -> None:
    """C9, negative: lost, then the clock set back and one good check: the minute without a
    failure counts from that check — ten seconds later the loss holds, a minute later not."""
    lost = checks(OutageWindow(), failing(0.0, 330.0))
    assert lost.lost
    back = follow_outage(lost, 100.0, False)
    assert back.lost
    assert follow_outage(back, 110.0).lost
    assert not follow_outage(back, 160.0).lost


def test_a_loss_found_at_a_good_check_counts_the_minute_back_from_it() -> None:
    """The good check that completes five minutes of failures finds the loss; the minute
    without a failure counts from that check, so a good check a minute later ends it."""
    window = checks(OutageWindow(), [*failing(0.0, 300.0), (300.0, False)])
    assert window.lost
    assert window.good_since == 300.0
    assert not follow_outage(window, 360.0, False).lost


def test_the_run_of_good_checks_is_kept_while_nothing_is_lost() -> None:
    """The first check of the current run of good ones is kept (the monitor's "works since");
    a failure clears it. Negative: nothing lost, no start of a loss."""
    window = checks(OutageWindow(), [(0.0, False), (30.0, False)])
    assert window.good_since == 0.0
    assert window.lost_from is None
    window = checks(window, [(60.0, True), (90.0, False)])
    assert window.good_since == 90.0
    assert window.lost_from is None


RAMPED = replace(CONFIG, ramp_k_per_min=1.0)


def fed(t: float, **kw) -> ControlInputs:
    """A zone calling, VT's helper on: demand known."""
    return inputs(t, zones=(started("a", t),), vt_heat=True, **kw)


def blind(t: float, **kw) -> ControlInputs:
    """The same zone, VT's helper unknown: decision 3's end state."""
    return inputs(t, zones=(started("a", t),), vt_heat=None, **kw)


@pytest.mark.parametrize(
    ("between", "shown"),
    [
        ([], ControlMode.HANDED_BACK),
        ([blind(10.0, boiler_link=False)], ControlMode.HANDED_BACK),
        ([fed(10.0, read_back_known=False)], ControlMode.WAITING_DATA),
        ([inputs(10.0, zones=(away("a"),))], ControlMode.WAITING_DATA),
    ],
    ids=["at_once", "stale_before", "read_back", "vt_reloading"],
)
def test_a_stale_step_after_a_hand_back_shows_what_control_did_last(
    between: list[ControlInputs], shown: ControlMode
) -> None:
    """Decision 3 handing the boiler to a working thermostat, then a stale step short of a loss
    (decision 7): "handed back" while nothing else has run since — another stale step
    included; "waiting for data" once control has waited for something else since — the
    read-back, the zones' recognition. Nothing is written."""
    steps = [blind(0.0), *between, blind(20.0, boiler_link=False)]
    _state, decisions = run(steps, THERMOSTAT)
    assert decisions[0].mode is ControlMode.HANDED_BACK
    assert decisions[-1].mode is shown
    assert decisions[-1].command is None


def test_every_heating_decision_carries_the_effective_outdoor_temperature() -> None:
    """The decision publishes the outdoor temperature it was made with: heating by the curve,
    VT's activation delay running, and on the relay path."""
    waiting = inputs(0.0, vt_heat=False, vt_delay=True)
    for step, config in ((inputs(0.0), CONFIG), (waiting, CONFIG), (inputs(0.0), ON_OFF)):
        _state, [decision] = run([step], config)
        assert decision.effective_outdoor == 5.0


@pytest.mark.parametrize("fault", [False, True], ids=["kept", "kept_off_for_a_fault"])
def test_a_kept_command_counts_its_steps_and_keeps_its_target(fault: bool) -> None:
    """Decision 3 with a 1 K/min ramp: a command restored at 45 °C is kept in the recognition
    period — as "off" while the boiler reports its own fault (Y1) — its target the restored
    setpoint. The zone reports 10 s later: the curve's 35 °C, ramped down from 45 °C by that
    step's 10 s. VT then reloads: the command goes on with its target, the curve's, not the
    ramped setpoint; back 10 s later, the water decided at 10 s holds — the outdoor sensor
    gone meanwhile is not decided on before the interval — and the ramp goes on."""
    steps = [
        inputs(0.0, zones=(placeholder("a", 0.0),), restored_command=KEPT, boiler_fault=fault),
        inputs(10.0, zones=(started("a", 10.0),)),
        inputs(20.0, zones=(away("a"),)),
        inputs(30.0, zones=(started("a", 30.0),), outdoor_sensor=None),
    ]
    _state, [kept, reported, reloading, back] = run(steps, RAMPED)
    assert kept.command == (replace(KEPT, ch_enable=False) if fault else KEPT)
    assert kept.target == 45.0
    assert reported.target == pytest.approx(CURVE.flow(5.0))
    assert reported.command.setpoint == pytest.approx(45.0 - 1.0 / 6.0)
    assert reloading.reasons == (Reason.ZONES_RECOGNITION,)
    assert reloading.command == reported.command
    assert reloading.target == pytest.approx(CURVE.flow(5.0))
    assert back.command.setpoint == pytest.approx(45.0 - 2.0 / 6.0)
    assert Reason.OUTDOOR_SENSOR in back.reasons


def test_home_assistant_starting_keeps_a_command_already_taken_over() -> None:
    """Decision 3: the restored command, once given, is control's own — Home Assistant still
    starting and the restore no longer offered, it goes on unchanged; nothing is handed
    back."""
    starting = (HA_STARTING,)
    steps = [
        inputs(0.0, zones=(started("a", 0.0),), blockers=starting, restored_command=KEPT),
        *during(10.0, 60.0, lambda t: (started("a", t),), blockers=starting),
    ]
    _state, decisions = run(steps)
    assert all(d.command == KEPT and not d.hand_back for d in decisions)
    assert all(d.reasons == (Reason.ZONES_RECOGNITION,) for d in decisions)


def test_vts_decision_unknown_is_not_flagged_during_the_recognition() -> None:
    """PB-03 (decision 3), negative: while the zones still report, VT's decision unknown is not
    flagged; once every zone has reported, it is."""
    steps = [
        *during(0.0, 30.0, lambda t: (started("a", t), placeholder("b", t)), vt_heat=None),
        inputs(
            30.0,
            zones=(started("a", 30.0), started("b", 30.0, heating_enabled=False)),
            vt_heat=None,
        ),
    ]
    _state, decisions = run(steps)
    assert not any(d.vt_unknown for d in decisions[:-1])
    assert decisions[-1].vt_unknown


def test_the_water_is_decided_anew_after_a_stale_step() -> None:
    """Decision 6: a stale step writes nothing, and the next fresh one decides the water anew
    at once — naming the held outdoor temperature, its sensor gone since — rather than keeping
    the decision made before."""
    steps = [inputs(0.0), inputs(10.0, boiler_link=False), inputs(20.0, outdoor_sensor=None)]
    _state, decisions = run(steps)
    assert decisions[1].command is None
    assert Reason.OUTDOOR_HELD in decisions[-1].reasons


def test_nothing_asking_with_an_outdoor_temperature_decides_the_water_at_its_interval() -> None:
    """Decision 3's "off" with an outdoor temperature known: the water follows the decision
    interval — the lowest water temperature at once only where none is known. Negative: the
    sensor gone at 10 s, the held reading is not decided on yet."""
    steps = [blind(0.0), blind(10.0, outdoor_sensor=None)]
    _state, decisions = run(steps)
    assert all(Reason.VT_DECISION_UNKNOWN in d.reasons for d in decisions)
    assert Reason.OUTDOOR_SENSOR in decisions[-1].reasons


def test_a_circuits_steady_need_does_not_decide_the_water_at_every_step() -> None:
    """I8 (F3): the need held while a circuit asks is decided at once when it changes, not at
    every step it stays. Negative: the sensor gone at 10 s, the held reading is not decided on
    yet."""
    asking = {"floor": True}
    steps = [
        inputs(0.0, circuit_requests=asking),
        inputs(10.0, circuit_requests=asking, outdoor_sensor=None),
    ]
    _state, decisions = run(steps, MIXED)
    assert Reason.LIMIT_CIRCUIT_NEED in decisions[0].reasons
    assert Reason.OUTDOOR_SENSOR in decisions[-1].reasons


def test_a_circuits_zone_known_but_not_asking_does_not_make_it_ask() -> None:
    """I8.8b, negative: a circuit run by other automation asks through its zones only while one
    of them wants heat — its known zone not asking leaves it silent: heating off."""
    floor = OtherAutomation("floor", zones=frozenset({"z"}), needed=35.0)
    config = replace(CONFIG, other_automation=(floor,))
    _state, [decision] = run([inputs(0.0, zones=(not_asking(0.0),))], config)
    assert decision.mode is ControlMode.IDLE
    assert Reason.CIRCUIT_ASKS not in decision.reasons


def test_the_heating_reason_follows_the_outdoor_one_and_precedes_the_limits() -> None:
    """The reasons in order, each once: the outdoor temperature's source, why heating is on,
    then the water temperature's limits."""
    _state, [decision] = run([inputs(0.0)], replace(CONFIG, circuit_max=30.0))
    assert decision.reasons == (Reason.OUTDOOR_SENSOR, Reason.DEMAND, Reason.LIMIT_CIRCUIT_MAX)


def test_a_hand_back_forgets_the_heat_counted_towards_a_rise() -> None:
    """Principle 13 (5): a hand-back resets the comfort correction with the heat flow and the
    step counted towards its next rise — four minutes of heat flowed before it (decisions
    every five minutes), and the first decision after control resumes adds nothing."""
    config = replace(WATER, decision_interval_s=300.0)
    steps = [
        *minutes(0.0, 5, lambda t: (short(t),)),
        inputs(250.0, enabled=False),
        inputs(260.0, zones=(short(260.0),), flame=True),
    ]
    _state, decisions = run(steps, config)
    assert decisions[-1].command.ch_enable
    assert decisions[-1].correction == 0.0
    assert Reason.COMFORT_CORRECTION not in decisions[-1].reasons


def test_hot_water_between_two_decisions_is_no_heat_flow() -> None:
    """S-24: heat flows while the flame burns without hot water. Decisions every five minutes,
    the flame on throughout, hot water from 60 to 240 s: only the last minute counts towards
    the rise — 1/30 K."""
    config = replace(WATER, decision_interval_s=300.0)
    steps = [replace(s, dhw=0.0 < s.now < 300.0) for s in minutes(0.0, 6, lambda t: (short(t),))]
    _state, decisions = run(steps, config, held())
    assert decisions[-1].correction == pytest.approx(1.0 / 30.0)


def test_the_correction_stays_while_the_boilers_maximum_holds_the_setpoint() -> None:
    """S-25: the boiler's own maximum equal to the curve holds the setpoint, as the circuit's
    does — no rise."""
    capped = replace(WATER, boiler_max=CURVE.flow(5.0))
    state, _ = run(minutes(0.0, 61, lambda t: (short(t),)), capped)
    assert state.correction == 0.0


@pytest.mark.parametrize(
    "other",
    [
        ZoneState("b", 22.0, 21.0, True, valve_open=0.3, cycle_s=VT_CYCLE_S),
        ZoneState("b", 22.5, 21.0, True, valve_open=0.05, cycle_s=VT_CYCLE_S),
        # I16.1: 16.1 − 15.1 is 1.0000000000000018 in binary; as read it is exactly 1 K.
        ZoneState("b", 16.1, 15.1, True, valve_open=0.3, cycle_s=VT_CYCLE_S),
    ],
    ids=["one_kelvin_over", "open_five_percent", "one_kelvin_over_as_read"],
)
def test_a_zone_at_the_edge_of_too_warm_does_not_stop_the_rise(other: ZoneState) -> None:
    """S-08, negative: the rise stops for a zone more than 1 K over its setpoint that takes heat
    — an opening above 5 %. One exactly 1 K over, or 1.5 K over and open exactly 5 %, does not
    stop it."""

    def zones(t: float) -> tuple[ZoneState, ...]:
        return (short(t), replace(other, reported_at=t))

    state, _ = run(minutes(0.0, 31, zones), WATER, held("z", "a", "b"))
    assert state.correction == pytest.approx(1.0)


def test_rooms_open_exactly_70_percent_are_not_clearly_satisfied() -> None:
    """Negative: the correction falls once every zone with an opening is below 70 % — a room at
    its setpoint open exactly 70 % holds it."""

    def level(t: float) -> tuple[ZoneState, ...]:
        return (ZoneState("z", 21.0, 21.0, True, reported_at=t, valve_open=0.7),)

    state, _ = run(minutes(0.0, 30, level), WATER, replace(ControlState(), correction=2.0))
    assert state.correction == 2.0


def test_a_room_exactly_0_3_k_short_counts_as_short() -> None:
    """G11 C: short by at least ``SHORT_K`` — exactly 0.3 K counts (0.5 − 0.2 is exact in
    binary). Negative: 0.2 K does not."""
    assert is_short(ZoneState("z", 0.2, 0.5, True, valve_open=1.0))
    assert not is_short(ZoneState("z", 0.3, 0.5, True, valve_open=1.0))


def test_a_deficit_of_0_3_as_read_counts_whatever_the_rounding() -> None:
    """I16.1: readings come in tenths, and 20.9 − 20.6 is 0.29999… in binary — a deficit of 0.3
    as read is short (``READING_TOLERANCE_K``). Negative: 0.29 is not."""
    assert 20.9 - 20.6 < SHORT_K
    assert is_short(ZoneState("z", 20.6, 20.9, True, valve_open=1.0))
    assert not is_short(ZoneState("z", 20.61, 20.9, True, valve_open=1.0))


def test_the_days_rise_counts_on_a_wall_clock_of_today() -> None:
    """Principle 13's daily rate at a real clock's time (seconds since 1970): 3 K up, back
    down, and no more rise within the day."""
    t0 = 1_760_000_000.0
    state, _ = run(minutes(t0, 91, lambda t: (short(t),)), WATER, held(at=t0))
    assert state.correction == pytest.approx(3.0)
    state, _ = run(minutes(t0 + 5460.0, 45, lambda t: (satisfied(t),)), WATER, state)
    assert state.correction == pytest.approx(0.0)
    state, _ = run(
        minutes(t0 + 8220.0, 60, lambda t: (short(t),)), WATER, held(at=t0 + 8220.0, state=state)
    )
    assert state.correction == 0.0


def test_a_rise_a_day_old_no_longer_counts() -> None:
    """Principle 13's daily rate: 3 K risen at 0 s still count a minute before a day has
    passed — no rise — and no longer at exactly a day: the correction rises again."""
    day = 24 * HOUR
    spent = held(at=day - 120.0, state=replace(ControlState(), rises=((0.0, CORRECTION_DAY_K),)))
    _state, decisions = run(minutes(day - 120.0, 3, lambda t: (short(t),)), WATER, spent)
    assert decisions[1].correction == 0.0
    assert decisions[2].correction > 0.0


def test_the_correction_does_not_rise_on_a_clock_set_back_before_it_began() -> None:
    """Rule 3 (decision 11 of 0.2.3): the rise needs the clock not before the correction's
    beginning. Negative: set back past it, the heat counted before is not risen on."""
    config = replace(WATER, decision_interval_s=300.0)
    state, _ = run(minutes(10000.0, 7, lambda t: (short(t),)), config, held(at=10000.0))
    began = state.correction
    assert began > 0.0
    step = inputs(10200.0, zones=(short(10200.0),), flame=True)
    state, [decision] = run([step], config, state)
    assert decision.correction == began


def test_the_days_rise_counts_only_what_the_correction_rose() -> None:
    """Principle 13: the day's 3 K counts what the band let through — a 0.5 K band reached,
    the hours of heat after it spend nothing: having fallen back, the correction rises again
    the same day — once the room has been short for an hour again (I13.3)."""
    config = replace(WATER, correction_max_k=0.5)
    state, _ = run(minutes(0.0, 121, lambda t: (short(t),)), config, held())
    assert state.correction == pytest.approx(0.5)
    assert sum(k for _t, k in state.rises) == pytest.approx(0.5)
    state, _ = run(minutes(7260.0, 8, lambda t: (satisfied(t),)), config, state)
    assert state.correction == 0.0
    state, _ = run(minutes(7740.0, 60, lambda t: (short(t),)), config, state)
    assert state.correction == 0.0  # short again, not for an hour yet
    state, _ = run(minutes(11340.0, 31, lambda t: (short(t),)), config, state)
    assert state.correction == pytest.approx(0.5)


def test_the_at_limit_timer_starts_at_the_edge_and_reports_at_three_hours() -> None:
    """Principle 13 (6): below the band's edge the "at limit" timer stays at 0; at the edge it
    counts the decisions' time and reports at three hours exactly — not a minute before."""
    state, _ = run(minutes(0.0, 31, lambda t: (short(t),)), WATER, held())
    assert 0.0 < state.correction < CORRECTION_MAX_K
    assert state.correction_limit_s == 0.0
    edge = replace(ControlState(), correction=CORRECTION_MAX_K)
    _state, decisions = run(minutes(0.0, 181, lambda t: (short(t),)), WATER, edge)
    assert not decisions[179].correction_at_limit
    assert decisions[180].correction_at_limit


def test_a_setpoint_exactly_at_the_cap_follows_a_lower_target_at_the_ramps_rate() -> None:
    """S-23, negative: only a cap that fell below the last setpoint applies at once — one equal
    to it is not below it, so a lower target is followed at 1 K a minute."""
    from custom_components.vtherm_smart_boiler.core.controller import _ramp

    assert _ramp(60.0, 30.0, 60.0, 30.0, 1.0) == (59.5, True)


# --- I13.3: the correction's pace and its trim ------------------------------------------------


def neither(t: float, zone_id: str = "z", **kw: float) -> ZoneState:
    """A room at its setpoint, 80 % open: neither short nor clearly satisfied."""
    kw.setdefault("temperature", 21.0)
    kw.setdefault("target", 21.0)
    kw.setdefault("valve_open", 0.8)
    kw.setdefault("cycle_s", VT_CYCLE_S)
    return ZoneState(zone_id, heating_enabled=True, reported_at=t, **kw)


def test_a_room_counts_as_short_only_after_an_hour_without_a_break() -> None:
    """I13.3: fully open and short from 0 s, VT's 5-min cycle: nothing for the first hour, then
    1 K per 30 min of heat flow. One look not short breaks the run: the hour starts again."""
    state, _ = run(minutes(0.0, 60, lambda t: (short(t),)), WATER)
    assert state.correction == 0.0
    assert state.rooms["z"].short_since == 0.0
    state, _ = run(minutes(3600.0, 31, lambda t: (short(t),)), WATER, state)
    assert state.correction == pytest.approx(1.0)
    steps = [
        *minutes(0.0, 50, lambda t: (short(t),)),
        *minutes(3000.0, 1, lambda t: (neither(t),)),
        *minutes(3060.0, 60, lambda t: (short(t),)),
    ]
    state, _ = run(steps, WATER)
    assert state.correction == 0.0  # short again since 3060 s: not an hour yet
    state, _ = run(minutes(6660.0, 31, lambda t: (short(t),)), WATER, state)
    assert state.correction == pytest.approx(1.0)


def test_a_slow_room_waits_two_of_its_cycles_and_rises_a_kelvin_in_four() -> None:
    """I13.3: a 45-min cycle — the wait is two of them, 90 min; the rise one kelvin per four,
    3 h of heat flow."""
    slow = lambda t: (short(t, cycle_s=2700.0),)  # noqa: E731
    state, _ = run(minutes(0.0, 90, slow), WATER)
    assert state.correction == 0.0
    state, _ = run(minutes(5400.0, 91, slow), WATER, state)
    assert state.correction == pytest.approx(0.5)


@pytest.mark.parametrize(
    ("other", "expected"),
    [
        (None, 0.5),  # the short room's own cycle not known: 15 min, 1 K an hour
        (1800.0, 0.25),  # a room of 30-min cycles beside it: 1 K in 2 h
    ],
    ids=["cycle_unknown", "slowest_room"],
)
def test_the_slowest_room_judged_sets_the_pace(other: float | None, expected: float) -> None:
    """I13.3: the rise takes four cycles of the slowest room the correction judges per kelvin —
    a room whose cycle is not known counts as 15 min."""

    def rooms(t: float) -> tuple[ZoneState, ...]:
        if other is None:
            return (short(t, cycle_s=None),)
        return (short(t), neither(t, "b", cycle_s=other))

    state, _ = run(minutes(0.0, 31, rooms), WATER, held("z"))
    assert state.correction == pytest.approx(expected)


def recovery(t: float, raised: bool = True, stall_at: float = math.inf) -> ZoneState:
    """A room kept at 19 °C, its setpoint raised to 21 °C at 0 s (a morning setback's end):
    from then fully open and warming 0.02 K a minute, up to ``stall_at``. ``raised`` false: its
    setpoint was 21 °C all along — the same room, no raise."""
    if t < 0.0:
        return neither(t, temperature=19.0, target=19.0 if raised else 21.0)
    warmed = 19.0 + 0.02 * min(t, stall_at) / 60.0
    return ZoneState("z", warmed, 21.0, True, reported_at=t, valve_open=1.0, cycle_s=VT_CYCLE_S)


def test_no_rise_while_a_room_warms_back_after_its_setpoint_was_raised() -> None:
    """I13.3: a morning recovery — short from the raise on, an hour and more, but warming 0.6 K
    every half hour until it is within 0.3 K: the correction does not rise. Negative: the same
    room with no raise — its setpoint 21 °C all along — makes it rise after the hour."""
    steps = minutes(-600.0, 100, lambda t: (recovery(t),))
    _state, decisions = run(steps, WATER)
    assert max(d.correction for d in decisions) == 0.0
    plain = minutes(-600.0, 100, lambda t: (recovery(t, raised=False),))
    _state, decisions = run(plain, WATER)
    assert max(d.correction for d in decisions) > 0.5


def test_the_hold_after_a_raise_ends_once_the_room_stops_warming() -> None:
    """I13.3: the room stalls at 20.0 °C, 50 min after the raise: once it has risen less than
    0.2 K over half an hour (at about 70 min), the correction rises for it — short since the
    raise, so at once."""
    steps = minutes(-600.0, 100, lambda t: (recovery(t, stall_at=3000.0),))
    _state, decisions = run(steps, WATER)
    early = [d.correction for s, d in zip(steps, decisions, strict=True) if s.now <= 4140.0]
    assert max(early) == 0.0
    assert decisions[-1].correction > 0.4


def test_a_hand_back_starts_the_hour_again() -> None:
    """I13.3: a room short under another controller's water says nothing of the curve — after a
    hand-back its hour starts again with control."""
    state, _ = run([inputs(0.0, zones=(short(0.0),), enabled=False)], WATER, held())
    assert state.rooms["z"].short_since is None
    state, _ = run(minutes(60.0, 60, lambda t: (short(t),)), WATER, state)
    assert state.correction == 0.0
    state, _ = run(minutes(3660.0, 31, lambda t: (short(t),)), WATER, state)
    assert state.correction == pytest.approx(1.0)


def test_the_trim_lowers_the_water_while_every_room_is_clearly_satisfied() -> None:
    """I13.3: every room under 70 % open while heat flows — the water trims below the curve,
    1 K per 2 h of heat flow, shown with its sign; never past 3 K, nor more than 3 K a day."""
    assert (TRIM_MAX_K, TRIM_DAY_K) == (3.0, 3.0)
    calm = lambda t: (satisfied(t, "a"), satisfied(t, "b"))  # noqa: E731
    state, decisions = run(minutes(0.0, 121, calm), WATER)
    assert state.correction == pytest.approx(-1.0)
    assert decisions[-1].correction == pytest.approx(-1.0)
    assert decisions[-1].command.setpoint == pytest.approx(CURVE.flow(5.0) - 1.0)
    assert Reason.COMFORT_CORRECTION in decisions[-1].reasons
    state, _ = run(minutes(7260.0, 300, lambda t: (satisfied(t),)), WATER, state)
    assert state.correction == -TRIM_MAX_K
    assert sum(k for _t, k in state.trims) == pytest.approx(TRIM_DAY_K)
    state, _ = run(minutes(25260.0, 45, lambda t: (neither(t, valve_open=0.7),)), WATER, state)
    assert state.correction == pytest.approx(0.0)  # back at 1 K per 15 min
    state, _ = run(minutes(27960.0, 60, lambda t: (satisfied(t),)), WATER, state)
    assert state.correction == pytest.approx(0.0)  # the day's trim is spent
    assert state.rises == ()  # the way back is no rise


def test_the_trim_goes_back_as_soon_as_a_room_is_short_or_70_percent_open() -> None:
    """I13.3: from −2 K, 15 min with a room short — however briefly — or open 70 %: back 1 K,
    the fall's rate; with the starts risen since it began (rule 3), likewise."""
    start = replace(ControlState(), correction=-2.0)
    for room in (short, lambda t: neither(t, valve_open=0.7)):
        state, _ = run(minutes(0.0, 16, lambda t, room=room: (room(t),)), WATER, start)
        assert state.correction == pytest.approx(-1.0)
    rule_3 = replace(start, starts_baseline=StartsBaseline(-600.0, ()))
    state, _ = run(minutes(0.0, 16, lambda t: (satisfied(t),), starts=(-300.0,)), WATER, rule_3)
    assert state.correction == pytest.approx(-1.0)


@pytest.mark.parametrize(
    "other",
    [
        lambda t: ZoneState("b", 21.0, 21.0, True, reported_at=t),  # no opening known
        lambda t: satisfied(t, "b", room_sensor_lost=True),  # its temperature not trusted
    ],
    ids=["no_opening", "not_trusted"],
)
def test_a_room_that_cannot_be_judged_holds_the_trim(other: Callable[[float], ZoneState]) -> None:
    """I13.3: a room the plugin cannot see satisfied holds the trim — no deeper, no way back:
    the cautious side."""
    for correction in (0.0, -1.0):
        start = replace(ControlState(), correction=correction)
        rooms = lambda t: (satisfied(t), other(t))  # noqa: E731
        state, _ = run(minutes(0.0, 61, rooms), WATER, start)
        assert state.correction == correction


@pytest.mark.parametrize(
    "config",
    [
        replace(WATER, limits=FlowLimits(hard_min=CURVE.flow(5.0))),  # the lowest water
        replace(WATER, circuit_max=CURVE.flow(5.0) - 1.0),  # a cap below the curve
    ],
    ids=["lowest_water", "cap"],
)
def test_no_deeper_trim_while_a_limit_holds_the_setpoint(config: ControlConfig) -> None:
    """I13.3: the lowest water temperature or a cap already holds the setpoint — a deeper trim
    could not show: none."""
    state, decisions = run(minutes(0.0, 61, lambda t: (satisfied(t),)), config)
    assert state.correction == 0.0
    assert Reason.COMFORT_CORRECTION not in decisions[-1].reasons


def test_the_lowest_water_temperature_holds_under_the_trim() -> None:
    """I13.3: a trim deeper than the room between the curve and the lowest water temperature —
    the setpoint stays at the lowest, and says so."""
    config = replace(WATER, limits=FlowLimits(hard_min=CURVE.flow(5.0) - 1.0))
    start = replace(ControlState(), correction=-2.0)
    _state, decisions = run(minutes(0.0, 1, lambda t: (neither(t),)), config, start)
    assert decisions[-1].command.setpoint == pytest.approx(CURVE.flow(5.0) - 1.0)
    assert Reason.LIMIT_HARD_MIN in decisions[-1].reasons


def test_no_deeper_trim_in_extreme_weather_without_the_starts_or_during_hot_water() -> None:
    """I13.3, rules 5 and 3 and principle 13 (5): below the design outdoor temperature, the
    starts not known, or hot water running — the trim holds where it is."""
    start = replace(ControlState(), correction=-1.0)
    cold = hour_read(lambda _t: -16.0)
    for kw, seen in (
        ({"outdoor_sensor": -16.0}, cold),
        ({"starts": None}, ()),
        ({"dhw": True}, ()),
    ):
        steps = minutes(0.0, 61, lambda t: (satisfied(t),), **kw)
        state, _ = run(steps, WATER, replace(start, outdoor_seen=seen))
        assert state.correction == -1.0, kw
    state, _ = run(minutes(0.0, 15, lambda t: (short(t),), dhw=True), WATER, start)
    assert state.correction == -1.0  # hot water: no way back either


def test_the_trim_is_no_deeper_than_the_users_limit() -> None:
    """I13.3: the user's limit of 1 K above the curve bounds the trim below it too."""
    config = replace(WATER, correction_max_k=1.0)
    state, _ = run(minutes(0.0, 241, lambda t: (satisfied(t),)), config)
    assert state.correction == -1.0


def test_a_fall_to_0_and_the_trim_are_two_decisions() -> None:
    """I13.3: the correction falling from above the curve stops at 0 at that decision; the trim
    begins at the next one."""
    start = replace(ControlState(), correction=0.03)
    _state, decisions = run(minutes(0.0, 3, lambda t: (satisfied(t),)), WATER, start)
    assert decisions[1].correction == 0.0
    assert decisions[2].correction < 0.0


def test_a_hand_back_resets_the_trim() -> None:
    state, _ = run(minutes(0.0, 61, lambda t: (satisfied(t),)), WATER)
    assert state.correction < 0.0
    state, [off] = run([inputs(3660.0, enabled=False)], WATER, state)
    assert state.correction == 0.0 == off.correction
    assert state.trims  # the day's trims stay


# --- I12.23: VT's "off" followed once it has held -----------------------------------------------


def lit(t: float, **kw) -> ControlInputs:
    """A step's inputs with the flame burning, unless given: the holds of VT's "off" and of VT's
    delay apply only while heat flows (I26.1) — the tests of the holds themselves burn."""
    kw.setdefault("flame", True)
    return inputs(t, **kw)


@pytest.mark.parametrize("gap_s", [0.1, 5.0, 25.0])
def test_a_short_drop_of_vts_decision_does_not_stop_the_boiler(gap_s: float) -> None:
    """I12.23 (the user's decision of 2026-11-28, from the literature): VT's central boiler drops
    for 0.1–5 s at a TPI cycle's boundary, as one room's valve closes just before another's
    opens. Its "off" is followed only once it has held ``VT_OFF_HOLD_S``: heating stays on
    through the drop, and VT's "on" after it ends the hold."""
    steps = [
        lit(0.0, vt_heat=True),
        lit(10.0, vt_heat=True),
        lit(20.0, vt_heat=False),
        lit(20.0 + gap_s, vt_heat=True),
        lit(40.0 + gap_s, vt_heat=False),
    ]
    state, decisions = run(steps)
    assert all(d.mode is ControlMode.HEATING for d in decisions)
    assert state.vt_off_since == 40.0 + gap_s  # a new drop holds from its own start


def test_vts_off_is_held_two_minutes() -> None:
    """I17.1 (the owner's decision of 2026-12-03): the hold is 2 minutes. J4 on qas 9924a54 at
    VT's 15-min cycle: 75 of VT's offs lasted 30 s or more and 67 stopped the burner after the
    30-s hold; 2 min would have bridged 59 of them."""
    assert VT_OFF_HOLD_S == 120.0


@pytest.mark.parametrize(
    ("off_s", "stops"), [(30.0, False), (119.0, False), (121.0, True)], ids=["30s", "119s", "121s"]
)
def test_vts_off_is_followed_only_past_the_hold(off_s: float, stops: bool) -> None:
    """I17.1: VT's "off" from 20 s for ``off_s``, then "on" again, with control's 10-s steps and
    one a second before VT comes back. Through 30 s and 119 s heating stays on at every step; at
    121 s it goes off at the first step 2 minutes after the "off" began (140 s) — never sooner —
    and back on with VT's "on" at once."""
    back = 20.0 + off_s
    times = sorted({*stepped(0.0, back), back - 1.0, back, back + 10.0})
    steps = [lit(t, vt_heat=not 20.0 <= t < back) for t in times]
    _state, decisions = run(steps)
    modes = dict(zip(times, (d.mode for d in decisions), strict=True))
    idle = [t for t, mode in modes.items() if mode is ControlMode.IDLE]
    if not stops:
        assert not idle
        assert set(modes.values()) == {ControlMode.HEATING}
        return
    assert idle == [140.0]  # 120 s after the "off" began; the step at 141 s has VT's "on"
    assert all(modes[t] is ControlMode.HEATING for t in times if t < 140.0)
    assert modes[back] is ControlMode.HEATING  # "on" at once
    assert Reason.NO_DEMAND in decisions[times.index(140.0)].reasons


def test_vts_off_is_followed_once_it_has_held() -> None:
    """I12.23: VT's "off" for good: heating goes off at the first step at least ``VT_OFF_HOLD_S``
    after it began, never sooner."""
    times = stepped(0.0, 20.0 + VT_OFF_HOLD_S + 30.0)
    steps = [lit(t, vt_heat=t < 20.0) for t in times]
    _state, decisions = run(steps)
    held = [t < 20.0 + VT_OFF_HOLD_S for t in times]
    assert [d.mode for d in decisions] == [
        ControlMode.HEATING if h else ControlMode.IDLE for h in held
    ]
    assert Reason.NO_DEMAND in decisions[held.index(False)].reasons


def _held_since_20(t: float, **kw) -> list:
    """Heating on VT's call, then VT's "off" from 20 s held at every 10-s step up to ``t``, where
    the step's inputs take ``kw``."""
    steps = [lit(s, vt_heat=s < 20.0) for s in stepped(0.0, t)]
    return [*steps, lit(t, **{"vt_heat": False, **kw})]


@pytest.mark.parametrize(
    ("change", "mode"),
    [
        ({"boiler_fault": True}, ControlMode.BOILER_FAULT),
        ({"enabled": False}, ControlMode.DISABLED),
        ({"boiler_link": False}, ControlMode.WAITING_DATA),
        ({"vt_heat": None}, None),
    ],
    ids=["boiler_fault", "control_off", "link_stale", "vt_unknown"],
)
def test_nothing_else_is_held_with_vts_off(change: dict, mode: ControlMode | None) -> None:
    """I17.1, negative (unchanged by the longer hold): 90 s into a hold — past the old 30 s, inside
    the 2 minutes — a boiler fault, control switched off, a stale boiler link and VT's decision
    turning unknown each act at once: no heating "on" is written for any of them."""
    _state, decisions = run(_held_since_20(110.0, **change))
    assert all(d.mode is ControlMode.HEATING for d in decisions[:-1])  # the hold, 90 s of it
    last = decisions[-1]
    assert last.mode is not ControlMode.HEATING
    assert last.command is None or last.command.ch_enable is False
    if mode is not None:
        assert last.mode is mode
    else:
        assert Reason.VT_DECISION_UNKNOWN in last.reasons


def test_a_lost_link_is_never_held() -> None:
    """I17.1, negative: the boiler link lost while VT's "off" would still be held hands the boiler
    back at once — the loss at 60 s stale here, so it falls inside the 2 minutes."""
    config = replace(CONFIG, stale_hand_back_s=60.0)
    steps = [lit(t, vt_heat=t < 20.0, boiler_link=t < 40.0) for t in stepped(0.0, 130.0)]
    _state, decisions = run(steps, config)
    assert all(d.mode is ControlMode.HEATING for d in decisions[:4])
    lost = next(i for i, d in enumerate(decisions) if d.hand_back)
    assert steps[lost].now < 20.0 + VT_OFF_HOLD_S
    assert decisions[lost].mode is ControlMode.HANDED_BACK
    assert Reason.BOILER_LINK_STALE in decisions[lost].reasons
    assert all(d.command is None for d in decisions[4:])


def test_vts_off_is_followed_at_once_while_it_did_not_heat() -> None:
    """I12.23, negative: nothing is held where VT had not asked for heat; and VT's decision
    becoming unknown during a hold is decision 3's end state at once, not held."""
    _state, [first] = run([lit(0.0, vt_heat=False)])
    assert first.mode is ControlMode.IDLE
    steps = [lit(0.0, vt_heat=True), lit(10.0, vt_heat=False), lit(15.0, vt_heat=None)]
    _state, decisions = run(steps)
    assert decisions[1].mode is ControlMode.HEATING
    assert Reason.VT_DECISION_UNKNOWN in decisions[2].reasons
    assert decisions[2].mode is not ControlMode.HEATING


def test_a_clock_set_back_restarts_the_hold_from_now() -> None:
    """I12.23 (C9): a step earlier than the drop's start counts the hold from that step."""
    steps = [lit(100.0, vt_heat=True), lit(110.0, vt_heat=False), lit(50.0, vt_heat=False)]
    state, decisions = run(steps)
    assert decisions[-1].mode is ControlMode.HEATING
    assert state.vt_off_since == 50.0


def _stopped(t: float, **kw) -> ZoneState:
    """A zone VT holds off by its central mode ("Stopped"): off, with that reason."""
    return zone(t, heating_enabled=False, central_off=True, **kw)


def test_vts_central_mode_stopped_ends_heating_at_once() -> None:
    """The owner's decision of 2026-12-07 (a question of J4's on qas): VT's "Stopped" is not a
    drop at a TPI cycle's boundary, the one the 2-minute hold bridges (I12.23, I17.1) — VT holds
    every room off by its central mode (``hvac_off_central_mode``), and its central boiler goes
    off. Heating goes off at the first step with VT's "off", not 2 minutes later."""
    steps = [
        lit(0.0, vt_heat=True),
        lit(10.0, vt_heat=True),
        lit(20.0, vt_heat=False, zones=(_stopped(20.0),)),
        lit(30.0, vt_heat=False, zones=(_stopped(30.0),)),
    ]
    state, decisions = run(steps)
    assert [d.mode for d in decisions] == [ControlMode.HEATING] * 2 + [ControlMode.IDLE] * 2
    assert Reason.NO_DEMAND in decisions[2].reasons
    assert decisions[2].command is not None
    assert decisions[2].command.ch_enable is False
    assert state.vt_off_since is None


def test_stopped_during_a_hold_ends_it() -> None:
    """A hold already running — VT's "off" at a cycle's boundary from 20 s — ends at the step
    where every room is off by VT's central mode, 30 s into it."""
    steps = [
        *[lit(t, vt_heat=t < 20.0) for t in stepped(0.0, 50.0)],
        lit(50.0, vt_heat=False, zones=(_stopped(50.0),)),
    ]
    _state, decisions = run(steps)
    assert all(d.mode is ControlMode.HEATING for d in decisions[:-1])
    assert decisions[-1].mode is ControlMode.IDLE


@pytest.mark.parametrize(
    "zones",
    [
        # One room stopped by VT's central mode, another still heating (it does not follow the
        # central mode): VT's "off" may be a cycle's boundary — held as ever.
        lambda t: (_stopped(t), replace(zone(t), zone_id="other")),
        # The reason without the mode: a room VT still lets heat (a reason left over, mixed-up
        # input) is not stopped.
        lambda t: (zone(t, central_off=True),),
        # Another reason for "off" — the user's own, a window — is not VT's central mode.
        lambda t: (zone(t, heating_enabled=False, window_open=True),),
        # No room VT has started: nothing tells that VT stopped them.
        lambda t: (_stopped(t, started=False),),
    ],
    ids=["one_of_two", "reason_while_heating", "other_reason", "not_started"],
)
def test_only_every_room_stopped_by_vts_central_mode_ends_the_hold(
    zones: Callable[[float], tuple[ZoneState, ...]],
) -> None:
    """Negative, mixed-up input: the hold of VT's "off" is skipped only while every room VT has
    started is off by its central mode — at least one. Otherwise heating stays on for the 2
    minutes, as the owner's decision of 2026-12-03 has it."""
    steps = [
        *[lit(t, vt_heat=True) for t in stepped(0.0, 20.0)],
        *[lit(t, vt_heat=False, zones=zones(t)) for t in stepped(20.0, 20.0 + VT_OFF_HOLD_S)],
    ]
    _state, decisions = run(steps)
    assert all(d.mode is ControlMode.HEATING for d in decisions)


def test_stopped_rooms_with_vts_on_still_heat() -> None:
    """VT's "on" applies at once whatever its rooms say: the exception only shortens the hold of
    an "off", it never turns heating off by itself."""
    _state, decisions = run(
        [lit(0.0, vt_heat=True), lit(10.0, vt_heat=True, zones=(_stopped(10.0),))]
    )
    assert decisions[-1].mode is ControlMode.HEATING


def test_stopped_by_central_mode_needs_a_started_room() -> None:
    """No room at all, or none VT has started, tells nothing of VT's central mode."""
    assert stopped_by_central_mode(()) is False
    assert stopped_by_central_mode((_stopped(0.0, started=False),)) is False
    assert stopped_by_central_mode((_stopped(0.0), _stopped(0.0, started=False))) is True


def test_nothing_is_held_into_a_session_from_steps_without_control() -> None:
    """I12.23, negative: steps with control off still follow VT's helper; switched on with VT's
    helper off, heating is off at once — the last step did not heat, so nothing is held."""
    steps = [
        lit(0.0, vt_heat=True, enabled=False),
        lit(10.0, vt_heat=True, enabled=False),
        lit(20.0, vt_heat=False),
    ]
    _state, decisions = run(steps)
    assert decisions[1].mode is ControlMode.DISABLED
    assert decisions[2].mode is ControlMode.IDLE


# --- I23: heating held through VT's activation delay (the owner's decision of 2026-12-08) ------

DELAY = 120.0  # VT's activation delay as configured in these tests


def waiting(t: float, at: float | None, **kw) -> ControlInputs:
    """VT's central boiler waiting its activation delay, announced at ``at``, its helper off;
    the delay as configured ``DELAY`` unless given."""
    kw.setdefault("vt_delay_s", DELAY)
    return lit(t, vt_heat=False, vt_delay=True, vt_delay_at=at, **kw)


def heating_times(times: list[float], decisions: list[ControlDecision]) -> list[float]:
    return [
        t
        for t, d in zip(times, decisions, strict=True)
        if d.command is not None and d.command.ch_enable
    ]


def gap(t: float, wait_from: float, on_at: float, **kw) -> ControlInputs:
    """A gap at a cycle's boundary: VT's "on" until 20 s, its "off" with no room calling until
    ``wait_from``, its wait from then, its "on" again from ``on_at``."""
    if t < 20.0 or t >= on_at:
        return lit(t, vt_heat=True)
    if t < wait_from:
        return lit(t, vt_heat=False)
    return waiting(t, wait_from, **kw)


@pytest.mark.parametrize("wait_from", [30.0, 100.0, 139.0, 140.0])
def test_a_gap_at_a_cycles_boundary_is_held_through_vts_delay(wait_from: float) -> None:
    """I23 (the owner's decision of 2026-12-08), the chain: VT's "off" from 20 s with no room
    calling, then from ``wait_from`` VT's wait of 120 s once the rooms call again. Heating stays
    on through both, with no step between them where the burner could stop: the hold of "off",
    which would end at 140 s, ends only into the hold through VT's delay — at 140 s itself too.
    VT's "on" at the delay's end goes on at once; "Heat call" stays on all along."""
    on_at = wait_from + DELAY
    times = sorted({*stepped(0.0, on_at + 30.0), wait_from, on_at})
    steps = [gap(t, wait_from, on_at) for t in times]
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == times
    assert all(d.mode is ControlMode.HEATING for d in decisions)
    assert all(d.calling for d in decisions)
    held = [
        t for t, d in zip(times, decisions, strict=True) if _R.ACTIVATION_DELAY_HELD in d.reasons
    ]
    assert held == [t for t in times if wait_from <= t < on_at]
    assert not any(_R.ACTIVATION_DELAY in d.reasons for d in decisions)
    assert _R.DEMAND in decisions[times.index(on_at)].reasons
    assert _R.ACTIVATION_DELAY_HELD not in decisions[-1].reasons


def test_the_hold_through_vts_delay_shows_why_heating_goes_on() -> None:
    """I23.2: while held through VT's delay the reason says so — in place of "VT's central
    boiler asks for heat", which it does not; the water as ever."""
    steps = [lit(0.0, vt_heat=True), lit(10.0, vt_heat=False), waiting(20.0, 15.0)]
    state, decisions = run(steps)
    assert decisions[-1].reasons == (_R.OUTDOOR_SENSOR, _R.ACTIVATION_DELAY_HELD)
    assert decisions[-1].command == decisions[0].command
    assert state.vt_delay_held
    assert state.vt_wait_since == 15.0


def test_vts_delay_after_its_off_was_followed_holds_nothing() -> None:
    """I23, negative: VT's "off" lasted past its hold — heating went off at 140 s — and only then
    VT waits its delay: as before I23, heating stays off, with the reason ``activation_delay``,
    until VT turns its helper on; the valves open first."""
    times = stepped(0.0, 300.0)
    steps = [gap(t, 150.0, 270.0) for t in times]
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == [t for t in times if t < 140.0 or t >= 270.0]
    for t, d in zip(times, decisions, strict=True):
        assert (_R.ACTIVATION_DELAY in d.reasons) is (150.0 <= t < 270.0), t
        assert _R.ACTIVATION_DELAY_HELD not in d.reasons


@pytest.mark.parametrize(
    ("delay_s", "off_at"),
    [(120.0, 30.0 + 120.0 + 30.0), (60.0, 20.0 + VT_OFF_HOLD_S), (3600.0, 30.0 + 600.0 + 30.0)],
    ids=["as_configured", "shorter_than_the_hold_of_off", "beyond_vts_600s"],
)
def test_the_hold_through_vts_delay_is_bounded(delay_s: float, off_at: float) -> None:
    """I23, negative: VT says it waits from 30 s and never turns its helper on — a delay that
    never ends, or longer than configured (its event said more than VT's settings). Heating goes
    off at the first step ``VT_DELAY_MARGIN_S`` past the delay as configured — at most VT's
    600 s — after the wait was announced, never later. Where that comes before the hold of "off"
    from 20 s ends, that hold goes on to its own end, as usual."""
    assert VT_DELAY_MARGIN_S == 30.0
    assert VT_DELAY_MAX_S == 600.0
    times = stepped(0.0, off_at + 60.0)
    steps = [gap(t, 30.0, math.inf, vt_delay_s=delay_s) for t in times]
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == [t for t in times if t < off_at]
    first_off = decisions[times.index(off_at)]
    assert first_off.mode is ControlMode.IDLE
    assert first_off.reasons == (_R.OUTDOOR_SENSOR, _R.NO_DEMAND, _R.ACTIVATION_DELAY)


@pytest.mark.parametrize(
    "delay_s",
    [None, 0.0, -10.0, math.nan, math.inf],
    ids=["unknown", "0", "negative", "nan", "inf"],
)
def test_nothing_is_held_through_vts_delay_without_its_length(delay_s: float | None) -> None:
    """I23, negative: VT's delay as configured not known, 0 (VT then waits nothing), or no finite
    positive number (mixed-up input): the hold of VT's "off" from 20 s ends at 140 s as before
    I23 — heating off, with the reason ``activation_delay`` — though VT says it waits."""
    times = stepped(0.0, 200.0)
    steps = [gap(t, 30.0, math.inf, vt_delay_s=delay_s) for t in times]
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == [t for t in times if t < 140.0]
    assert not any(_R.ACTIVATION_DELAY_HELD in d.reasons for d in decisions)
    assert _R.ACTIVATION_DELAY in decisions[times.index(140.0)].reasons


@pytest.mark.parametrize(
    ("vt_heat", "mode", "reason"),
    [(True, ControlMode.HEATING, _R.DEMAND), (None, ControlMode.IDLE, _R.VT_DECISION_UNKNOWN)],
    ids=["helper_on", "helper_unknown"],
)
def test_a_delay_event_without_vts_off_holds_nothing(
    vt_heat: bool | None, mode: ControlMode, reason: Reason
) -> None:
    """I23, negative: VT's event says it waits while its helper is on (the event mixed up with
    VT's command) — heating as VT says, no hold shown; or its helper unknown — decision 3's end
    state at once, never held."""
    steps = [
        lit(0.0, vt_heat=True),
        lit(10.0, vt_heat=False),
        replace(waiting(20.0, 15.0), vt_heat=vt_heat),
    ]
    _state, decisions = run(steps)
    assert decisions[-1].mode is mode
    assert reason in decisions[-1].reasons
    assert _R.ACTIVATION_DELAY_HELD not in decisions[-1].reasons


def test_vts_stopped_during_its_delay_ends_heating_at_once() -> None:
    """I23, negative: VT's "Stopped" — every room off by its central mode — 30 s into the hold
    through VT's delay ends heating at that step (the owner's decision of 2026-12-07)."""
    steps = [
        *[gap(t, 30.0, math.inf) for t in stepped(0.0, 60.0)],
        waiting(60.0, 30.0, zones=(_stopped(60.0),)),
    ]
    _state, decisions = run(steps)
    assert all(d.mode is ControlMode.HEATING for d in decisions[:-1])
    assert decisions[-1].mode is ControlMode.IDLE
    assert decisions[-1].command is not None
    assert decisions[-1].command.ch_enable is False


@pytest.mark.parametrize(
    ("change", "mode"),
    [
        ({"boiler_fault": True}, ControlMode.BOILER_FAULT),
        ({"enabled": False}, ControlMode.DISABLED),
        ({"hand_back_alarms": ("pressure_low",)}, ControlMode.HANDED_BACK),
        ({"boiler_link": False}, ControlMode.WAITING_DATA),
        ({"vt_heat": None}, None),
    ],
    ids=["boiler_fault", "control_off", "hand_back", "link_stale", "vt_unknown"],
)
def test_nothing_else_is_held_through_vts_delay(change: dict, mode: ControlMode | None) -> None:
    """I23, negative: 150 s into the chain — past the hold of "off", inside the hold through VT's
    delay — a boiler fault, control switched off, an alarm handing back, a stale boiler link and
    VT's decision turning unknown each act at once: no heating "on" is written for any of them."""
    steps = [
        *[gap(t, 30.0, math.inf) for t in stepped(0.0, 170.0)],
        replace(waiting(170.0, 30.0), **change),
    ]
    _state, decisions = run(steps)
    assert all(d.mode is ControlMode.HEATING for d in decisions[:-1])
    last = decisions[-1]
    assert last.mode is not ControlMode.HEATING
    assert last.command is None or last.command.ch_enable is False
    assert _R.ACTIVATION_DELAY_HELD not in last.reasons
    if mode is not None:
        assert last.mode is mode
    else:
        assert _R.VT_DECISION_UNKNOWN in last.reasons


def test_a_fault_that_ends_during_vts_delay_does_not_start_a_hold() -> None:
    """I23, negative: the boiler's fault stopped heating during VT's wait; it ends while VT still
    waits — the last step did not heat, so nothing is held: off, VT's wait shown."""
    steps = [
        *[gap(t, 30.0, math.inf) for t in stepped(0.0, 60.0)],
        waiting(60.0, 30.0, boiler_fault=True),
        waiting(70.0, 30.0),
    ]
    _state, decisions = run(steps)
    assert decisions[-2].mode is ControlMode.BOILER_FAULT
    assert decisions[-1].mode is ControlMode.IDLE
    assert _R.ACTIVATION_DELAY in decisions[-1].reasons


@pytest.mark.parametrize("announced", [True, False], ids=["announced", "first_seen"])
def test_a_clock_set_back_counts_the_hold_through_vts_delay_from_that_step(
    announced: bool,
) -> None:
    """I23 (C9), negative: a step earlier than the wait's start — VT's announcement, or the first
    step that saw it — means the wall clock was set back: the hold counts from that step, never
    from a moment still to come, and lasts at most the delay and the margin from there."""
    at = 1020.0 if announced else None
    steps = [
        lit(1000.0, vt_heat=True),
        lit(1010.0, vt_heat=False),
        waiting(1020.0, at),
        waiting(500.0, at),
    ]
    state, decisions = run(steps)
    assert decisions[-1].mode is ControlMode.HEATING
    assert state.vt_wait_since == 500.0
    state, [held, off] = run([waiting(640.0, at), waiting(650.0, at)], state=state)
    assert held.mode is ControlMode.HEATING
    assert off.mode is ControlMode.IDLE


def test_the_first_step_that_saw_vts_wait_stands_without_its_announcement() -> None:
    """I23: VT's wait without the moment it was announced counts from the first step that saw
    it; a new announcement — VT starting a wait again — counts from its own moment, and its
    bound from there."""
    steps = [
        lit(0.0, vt_heat=True),
        lit(10.0, vt_heat=False),
        *[waiting(t, None) for t in stepped(20.0, 160.0)],
    ]
    first, decisions = run(steps)
    assert first.vt_wait_since == 20.0
    assert decisions[-1].mode is ControlMode.HEATING  # 150 s: 130 s into the wait
    state, [held, off] = run([waiting(160.0, None), waiting(170.0, None)], state=first)
    assert (held.mode, off.mode) == (ControlMode.HEATING, ControlMode.IDLE)
    steps = [waiting(160.0, 155.0), waiting(300.0, 155.0), waiting(310.0, 155.0)]
    state, decisions = run(steps, state=first)
    assert [d.mode for d in decisions] == [ControlMode.HEATING] * 2 + [ControlMode.IDLE]
    assert state.vt_wait_since == 155.0


def _restarted(t: float, kept: BoilerCommand, vt_on_at: float = math.inf) -> ControlInputs:
    """A Home Assistant restart while the plugin heated: the command V3 stored given again,
    every zone reported from 40 s; VT, starting, keeps its helper off and waits its delay from
    2 s, its helper on from ``vt_on_at``."""
    zones = (placeholder("a", t),) if t < 40.0 else (started("a", t),)
    if t >= vt_on_at:
        return lit(t, zones=zones, restored_command=kept, vt_heat=True)
    if t < 2.0:
        return lit(t, zones=zones, restored_command=kept, vt_heat=False)
    return waiting(t, 2.0, zones=zones, restored_command=kept)


def test_heating_kept_after_a_restart_is_held_through_vts_own_start() -> None:
    """I23, the restart case: Home Assistant restarted while the plugin heated. The recognition
    period gives the stored "on" again; VT, starting, keeps its helper off and waits its delay of
    120 s; every zone has reported at 40 s. Heating stays on through the recognition period, then
    through VT's delay — no step with heating off, so no extra burner start — and goes on with
    VT's "on" at 122 s."""
    times = sorted({*stepped(0.0, 150.0), 122.0})
    steps = [_restarted(t, KEPT, vt_on_at=122.0) for t in times]
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == times
    for t, d in zip(times, decisions, strict=True):
        if t < 40.0:
            assert d.reasons == (_R.ZONES_RECOGNITION,), t
        elif t < 122.0:
            assert _R.ACTIVATION_DELAY_HELD in d.reasons, t
        else:
            assert _R.DEMAND in d.reasons, t


def test_a_restart_where_vt_does_not_heat_after_its_delay_ends_heating() -> None:
    """I23, negative: after the restart VT's delay ends without its "on" (the rooms no longer
    call): heating goes off at the first step the delay and the margin after VT's announcement
    at 2 s — the hold of "off" from the first held step (10 s) is over by then."""
    times = stepped(0.0, 200.0)
    _state, decisions = run([_restarted(t, KEPT) for t in times])
    assert heating_times(times, decisions) == [t for t in times if t < 160.0]


def _after_start(
    t: float, kept: BoilerCommand | None = KEPT, wait_from: float = math.inf, **kw
) -> ControlInputs:
    """A start: the command V3 stored given again (``kept``), every zone reported from 40 s —
    the recognition period ends then —, VT's helper off all along, its wait announced from
    ``wait_from``, its "on" 120 s after that."""
    zones = (placeholder("a", t),) if t < 40.0 else (started("a", t),)
    kw = {"zones": zones, "restored_command": kept, **kw}
    if t >= wait_from + DELAY:
        return lit(t, vt_heat=True, **kw)
    if t >= wait_from:
        return waiting(t, wait_from, **kw)
    return lit(t, vt_heat=False, **kw)


def test_the_kept_heat_meets_vts_off_with_the_usual_hold_at_the_recognitions_end() -> None:
    """I23 (the owner's decision of 2026-12-08, on the open point of the same day): at the end of
    the recognition period after a start, the "heat" it kept counts as heated: VT's "off" then is
    held ``VT_OFF_HOLD_S``, counted from the period's end (40 s) — not from when VT's helper went
    off during it (0 s). VT staying off without a wait, heating goes off at 160 s: at most the
    2 minutes after the period's end."""
    times = stepped(0.0, 200.0)
    _state, decisions = run([_after_start(t) for t in times])
    assert heating_times(times, decisions) == [t for t in times if t < 40.0 + VT_OFF_HOLD_S]
    assert decisions[times.index(160.0)].reasons[1] is _R.NO_DEMAND


@pytest.mark.parametrize("wait_from", [50.0, 150.0], ids=["soon", "at_the_holds_end"])
def test_vts_wait_announced_after_the_recognition_period_is_held_through(
    wait_from: float,
) -> None:
    """I23: VT announces its wait only after the recognition period ended (40 s) — 10 s later, or
    as the hold of its "off" from the period's end is about to end: that hold ends into the hold
    through VT's delay, never into an "off" between them, and VT's "on" goes on at once."""
    on_at = wait_from + DELAY
    times = sorted({*stepped(0.0, on_at + 30.0), wait_from})
    _state, decisions = run([_after_start(t, wait_from=wait_from) for t in times])
    assert heating_times(times, decisions) == times
    assert _R.ACTIVATION_DELAY_HELD in decisions[times.index(wait_from)].reasons
    assert _R.DEMAND in decisions[-1].reasons


@pytest.mark.parametrize(
    ("change", "mode"),
    [
        ({"zones": (_stopped(40.0),)}, ControlMode.IDLE),
        ({"boiler_fault": True}, ControlMode.BOILER_FAULT),
        ({"enabled": False}, ControlMode.DISABLED),
        ({"boiler_link": False}, ControlMode.WAITING_DATA),
        ({"vt_heat": None}, ControlMode.IDLE),
    ],
    ids=["stopped", "boiler_fault", "control_off", "link_stale", "vt_unknown"],
)
def test_nothing_is_held_against_these_at_the_recognitions_end(
    change: dict, mode: ControlMode
) -> None:
    """I23, negative: at the step the recognition period ends, VT's "Stopped", the boiler's fault,
    control switched off, a stale boiler link and VT's decision unknown each act at once — no
    heating "on" written —, and the next step, VT's "off" as before, holds nothing."""
    steps = [*[_after_start(t) for t in stepped(0.0, 40.0)], replace(_after_start(40.0), **change)]
    steps.append(_after_start(50.0))
    _state, decisions = run(steps)
    assert all(d.mode is ControlMode.HEATING for d in decisions[:-2])
    end, after = decisions[-2], decisions[-1]
    assert end.mode is mode
    assert end.command is None or end.command.ch_enable is False
    assert after.mode is not ControlMode.HEATING


@pytest.mark.parametrize(
    ("kept", "fault"),
    [(None, False), (BoilerCommand(False, 45.0), False), (KEPT, True)],
    ids=["nothing_kept", "off_kept", "kept_as_off_for_a_fault"],
)
def test_nothing_is_held_at_the_recognitions_end_without_a_kept_heat(
    kept: BoilerCommand | None, fault: bool
) -> None:
    """I23, negative: nothing kept, "off" kept, or "on" kept as "off" while the boiler reported
    its fault (the fault gone as the period ends): VT's "off" at the period's end applies at
    once."""
    steps = [_after_start(t, kept, boiler_fault=fault) for t in stepped(0.0, 40.0)]
    steps.append(_after_start(40.0, kept))
    _state, decisions = run(steps)
    assert decisions[-1].mode is ControlMode.IDLE
    assert decisions[-1].command is not None
    assert decisions[-1].command.ch_enable is False


def test_a_clock_set_back_after_the_recognitions_end_counts_the_hold_from_that_step() -> None:
    """I23 (C9), negative: the period ended at 40 s; a step at 10 s — the wall clock set back —
    counts the hold of VT's "off" from that step: on at 120 s, off at 130 s."""
    steps = [
        *[_after_start(t) for t in stepped(0.0, 50.0)],
        replace(_after_start(10.0), zones=(started("a", 10.0),)),
        _after_start(120.0),
        _after_start(130.0),
    ]
    _state, decisions = run(steps)
    assert [d.mode for d in decisions[-3:]] == [ControlMode.HEATING] * 2 + [ControlMode.IDLE]


def test_a_vt_reloads_recognition_period_keeps_the_usual_hold_of_vts_off() -> None:
    """I23, negative: the rule is the start's. A recognition period VT's reload began — the
    plugin heating on VT's "on" before, VT's helper off from 60 s, every zone back at 100 s —
    ends with the usual hold, counted from when VT's "off" began: heating off at 180 s, not
    2 minutes after the period's end."""

    def step(t: float) -> ControlInputs:
        zones = (away("z"),) if 60.0 <= t < 100.0 else (zone(t),)
        return lit(t, zones=zones, vt_heat=t < 60.0)

    times = stepped(0.0, 240.0)
    _state, decisions = run([step(t) for t in times])
    assert all(d.reasons == (_R.ZONES_RECOGNITION,) for d in decisions[6:10])  # 60–90 s
    assert heating_times(times, decisions) == [t for t in times if t < 60.0 + VT_OFF_HOLD_S]


def test_a_restart_holding_off_waits_vts_delay() -> None:
    """I23, negative: the command kept after the restart is "off" — the plugin was not heating —
    so VT's delay works as before: off, with the reason ``activation_delay``, the valves first."""
    off = BoilerCommand(False, 45.0)
    times = stepped(0.0, 150.0)
    steps = [_restarted(t, off, vt_on_at=122.0) for t in times]
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == [t for t in times if t >= 122.0]
    assert _R.ACTIVATION_DELAY in decisions[times.index(40.0)].reasons


@pytest.mark.parametrize("announced_again", [True, False], ids=["announced_again", "not_again"])
def test_vt_reloading_during_its_delay(announced_again: bool) -> None:
    """I23, negative: VT reloads 30 s into its wait — every zone goes away at once, and the
    recognition period keeps "on" — and is back at 100 s. Announcing a new wait (its own start)
    at 90 s, it is held through to that wait's "on" at 210 s; without a new announcement the old
    wait holds only to its bound, 30 + 150 s: heating off then, the hold of "off" from 20 s long
    over."""

    def step(t: float) -> ControlInputs:
        zones = (away("z"),) if 60.0 <= t < 100.0 else (zone(t),)
        if t < 20.0:
            return lit(t, zones=zones, vt_heat=True)
        if t < 30.0:
            return lit(t, zones=zones, vt_heat=False)
        if announced_again and t >= 210.0:
            return lit(t, zones=zones, vt_heat=True)
        return waiting(t, 90.0 if announced_again and t >= 90.0 else 30.0, zones=zones)

    times = stepped(0.0, 230.0)
    _state, decisions = run([step(t) for t in times])
    assert all(d.reasons == (_R.ZONES_RECOGNITION,) for d in decisions[6:10])  # 60–90 s
    if announced_again:
        assert heating_times(times, decisions) == times
    else:
        assert heating_times(times, decisions) == [t for t in times if t < 180.0]


def test_the_relay_path_holds_through_vts_delay_too() -> None:
    """I23 on the relay path (X8): the same chain keeps the relay on through VT's "off" and its
    wait, then VT's "on"."""
    times = stepped(0.0, 260.0)
    steps = [gap(t, 100.0, 220.0) for t in times]
    _state, decisions = run(steps, ON_OFF)
    assert all(d.command == BoilerCommand(True, None) for d in decisions)
    assert _R.ACTIVATION_DELAY_HELD in decisions[times.index(150.0)].reasons
    assert _R.ACTIVATION_DELAY_HELD not in decisions[-1].reasons


# --- I26.1: the holds never light the burner (the owner's decision of 2026-12-09) ---------------


def test_a_call_that_ends_before_the_burner_lights_starts_nothing() -> None:
    """I26.1, the owner's case of 2026-12-09: VT calls for 15 s and turns off before the burner
    lit — three times in 16 h on 0.2.3-beta.6 the hold kept heating on and the burner lit during
    it. Now heating goes off at VT's "off": the hold only lets a burn that runs go on."""
    times = [0.0, 5.0, 15.0, 25.0, 60.0, 130.0]
    steps = [inputs(t, vt_heat=t < 15.0) for t in times]  # the flame never lit
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == [0.0, 5.0]
    assert decisions[2].mode is ControlMode.IDLE
    assert decisions[2].reasons == (_R.OUTDOOR_SENSOR, _R.NO_DEMAND)


def test_vts_off_while_the_flame_burns_is_held() -> None:
    """I26.1: the flame burning without hot water at VT's "off": held as before (I12.23)."""
    times = stepped(0.0, 160.0)
    _state, decisions = run([lit(t, vt_heat=t < 20.0) for t in times])
    assert heating_times(times, decisions) == [t for t in times if t < 20.0 + VT_OFF_HOLD_S]


@pytest.mark.parametrize(
    ("flame", "dhw"),
    [(False, False), (False, None), (True, True), (None, True), (False, True)],
    ids=["flame_off", "flame_off_dhw_unknown", "hot_water", "flame_unknown_hot_water", "both"],
)
def test_nothing_is_held_where_heat_does_not_flow(flame: bool | None, dhw: bool | None) -> None:
    """I26.1, negative: at VT's "off" the flame off, or hot water on (the flame known or not):
    no heat flows for the rooms — VT's "off" applies at once, no heating "on" is written."""
    steps = [lit(0.0, vt_heat=True), lit(10.0, vt_heat=False, flame=flame, dhw=dhw)]
    state, decisions = run(steps)
    first = decisions[0].command
    assert first is not None
    assert decisions[-1].mode is ControlMode.IDLE
    assert decisions[-1].command == BoilerCommand(False, first.setpoint)
    assert state.vt_off_since is None


@pytest.mark.parametrize("change", [{"flame": False}, {"dhw": True}], ids=["flame_out", "dhw"])
def test_the_flame_going_out_or_hot_water_starting_ends_the_hold(change: dict) -> None:
    """I26.1: the flame going out, or hot water starting, 40 s into the hold ends it at that
    step; the flame burning again a step later — or hot water ending — starts no hold again: the
    last step did not heat."""
    steps = [lit(t, vt_heat=t < 20.0) for t in stepped(0.0, 60.0)]
    steps += [
        lit(60.0, vt_heat=False, **change),
        lit(70.0, vt_heat=False),
        lit(80.0, vt_heat=False),
    ]
    state, decisions = run(steps)
    assert all(d.mode is ControlMode.HEATING for d in decisions[:6])
    assert [d.mode for d in decisions[6:]] == [ControlMode.IDLE] * 3
    assert all(d.command is not None and not d.command.ch_enable for d in decisions[6:])
    assert state.vt_off_since is None


def test_a_flickering_flame_never_starts_the_hold_again() -> None:
    """I26.1, negative: the flame flickering on and off between steps through VT's "off" — the
    hold ends at the first step it is out and never starts again."""
    flames = [True, True, True, False, True, False, True, True]
    times = stepped(0.0, 80.0)
    steps = [lit(t, vt_heat=t < 20.0, flame=f) for t, f in zip(times, flames, strict=True)]
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == [0.0, 10.0, 20.0]


@pytest.mark.parametrize("dhw", [False, None], ids=["no_hot_water", "hot_water_unknown"])
def test_the_flame_unknown_holds_by_time(dhw: bool | None) -> None:
    """I26.1: the flame not known — no signal picked, unavailable, stale past its age limit: the
    hold works by time, as before; hot water not known counts as none, as for the step."""
    times = stepped(0.0, 160.0)
    steps = [lit(t, vt_heat=t < 20.0, flame=True if t < 20.0 else None, dhw=dhw) for t in times]
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == [t for t in times if t < 20.0 + VT_OFF_HOLD_S]


def test_hot_water_unknown_with_the_flame_burning_holds() -> None:
    """I26.1: the flame burning, hot water not known: as the step reads "heat flows" (S-24)."""
    times = stepped(0.0, 160.0)
    steps = [lit(t, vt_heat=t < 20.0, dhw=None) for t in times]
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == [t for t in times if t < 20.0 + VT_OFF_HOLD_S]


def test_vts_wait_seen_with_the_flame_off_holds_nothing() -> None:
    """I26.1, negative: VT's "off", then its wait seen while the flame is out — nothing held: off
    at once, with VT's wait shown, until VT turns its helper on."""
    steps = [
        lit(0.0, vt_heat=True),
        waiting(10.0, 5.0, flame=False),
        waiting(20.0, 5.0, flame=False),
        lit(130.0, vt_heat=True),
    ]
    _state, decisions = run(steps)
    assert [d.mode for d in decisions] == [
        ControlMode.HEATING,
        ControlMode.IDLE,
        ControlMode.IDLE,
        ControlMode.HEATING,
    ]
    assert _R.ACTIVATION_DELAY in decisions[1].reasons
    assert not any(_R.ACTIVATION_DELAY_HELD in d.reasons for d in decisions)


@pytest.mark.parametrize("out_at", [60.0, 120.0], ids=["between_the_holds", "in_vts_delay"])
def test_the_chained_holds_end_when_the_flame_goes_out(out_at: float) -> None:
    """I26.1: the chain of I23 — VT's "off" from 20 s, its wait from 100 s — with the flame going
    out before the wait (60 s) or inside it (120 s): heating goes off at that step, and VT's wait
    after it holds nothing."""
    times = stepped(0.0, 250.0)
    steps = [replace(gap(t, 100.0, 220.0), flame=t < out_at or t >= 220.0) for t in times]
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == [t for t in times if t < out_at or t >= 220.0]
    for t, d in zip(times, decisions, strict=True):
        if out_at <= t and 100.0 <= t < 220.0:
            assert _R.ACTIVATION_DELAY in d.reasons, t
            assert _R.ACTIVATION_DELAY_HELD not in d.reasons, t


@pytest.mark.parametrize(
    ("flame", "held"), [(True, True), (False, False), (None, True)], ids=["lit", "out", "unknown"]
)
def test_the_kept_heat_at_the_recognitions_end_needs_heat_to_flow(
    flame: bool | None, held: bool
) -> None:
    """I26.1: the recognition period's kept "on" after a start meets VT's "off" at its end (40 s)
    like any other: held while the flame burns, or by time where it is not known; at once where
    the flame is out."""
    times = stepped(0.0, 200.0)
    steps = [_after_start(t, flame=flame) for t in times]
    _state, decisions = run(steps)
    last = 40.0 + VT_OFF_HOLD_S if held else 40.0
    assert heating_times(times, decisions) == [t for t in times if t < last]


@pytest.mark.parametrize(
    ("hold_s", "off_at"),
    [
        (60.0, 80.0),
        (30.0, 50.0),
        (20.0, 40.0),  # on its way to no hold, 30 s a day
        (180.0, 200.0),
        (0.0, 20.0),  # no hold: VT's "off" at once
        (-60.0, 20.0),  # below nothing: none
        (1000.0, 200.0),  # above the longest: 180 s
        (math.nan, 140.0),  # no finite number: the default
        (math.inf, 140.0),
    ],
    ids=["60", "30", "20", "180", "0", "negative", "1000", "nan", "inf"],
)
def test_the_hold_in_force_is_the_one_given(hold_s: float, off_at: float) -> None:
    """I26.2: VT's "off" from 20 s is held the hold in force (``ControlInputs.vt_off_hold_s``);
    0 s — no hold — follows it at once; negative: a hold below nothing is none, one above 180 s
    180 s, one that is no finite number the default — never a hold without end."""
    times = stepped(0.0, 230.0)
    steps = [lit(t, vt_heat=t < 20.0, vt_off_hold_s=hold_s) for t in times]
    _state, decisions = run(steps)
    assert heating_times(times, decisions) == [t for t in times if t < off_at]


@pytest.mark.parametrize("wait_from", [30.0, 100.0], ids=["a_step_later", "later"])
def test_no_hold_chains_into_nothing(wait_from: float) -> None:
    """I26.2, the owner's decision of 2026-12-09: a hold of 0 s — VT's "off" followed at once,
    the flame burning — leaves no step heating, so VT's wait announced after it holds nothing
    either: off from VT's "off" until VT's "on", with VT's wait shown."""
    times = stepped(0.0, 250.0)
    steps = [replace(gap(t, wait_from, 220.0), vt_off_hold_s=0.0) for t in times]
    state, decisions = run(steps)
    assert heating_times(times, decisions) == [t for t in times if t < 20.0 or t >= 220.0]
    assert not any(_R.ACTIVATION_DELAY_HELD in d.reasons for d in decisions)
    assert _R.ACTIVATION_DELAY in decisions[times.index(wait_from)].reasons
    assert state.vt_off_since is None


def test_the_relay_path_holds_only_while_the_flame_burns() -> None:
    """I26.1 on the relay path (X8): a flame signal picked and out at VT's "off" — the relay goes
    off at once."""
    steps = [lit(0.0, vt_heat=True), lit(10.0, vt_heat=False, flame=False)]
    _state, decisions = run(steps, ON_OFF)
    assert [d.command for d in decisions] == [BoilerCommand(True, None), BoilerCommand(False, None)]


def lost_with_warm(warm: float | None, *, late: bool = False, **kw) -> ControlDecision:
    """W40, rule 1: the outdoor sensor read 5 °C at time 0, then is lost and the weather entity
    gives nothing; a sensor kept as reading warm shows ``warm``. The decision 30 min later (held),
    or 61 min later with the day's mean 2 °C (``late``)."""
    config = replace(CONFIG, decision_interval_s=60.0)
    t = 3660.0 if late else 1800.0
    first = inputs(0.0)
    step = inputs(t, outdoor_sensor=None, outdoor_day_mean=2.0, outdoor_warm_sensor=warm, **kw)
    _state, decisions = run([first, step], config)
    return decisions[1]


def test_a_colder_warm_sensor_lowers_the_water_while_the_weather_is_lost() -> None:
    """W40, rule 1: the curve follows the colder warm sensor — held value and day's mean alike —
    and the reason stays the stand-in's."""
    held = lost_with_warm(-5.0)
    assert Reason.OUTDOOR_HELD in held.reasons
    assert held.effective_outdoor == -5.0
    assert held.command == BoilerCommand(True, pytest.approx(CURVE.flow(-5.0)))
    mean = lost_with_warm(-5.0, late=True)
    assert Reason.OUTDOOR_AVERAGE in mean.reasons
    assert mean.effective_outdoor == -5.0
    assert mean.command == BoilerCommand(True, pytest.approx(CURVE.flow(-5.0)))


@pytest.mark.parametrize("warm", [None, math.nan, math.inf, -math.inf, 5.0, 12.0])
def test_a_warm_sensor_that_is_not_colder_changes_nothing_in_the_decision(
    warm: float | None,
) -> None:
    """W40, rule 1: NaN, infinity, no reading, an equal or a warmer one: exactly the decision
    without the sensor, and the water stays on the stand-in."""
    for late, stand_in in ((False, 5.0), (True, 2.0)):
        plain = lost_with_warm(None, late=late)
        assert lost_with_warm(warm, late=late) == plain
        assert plain.command == BoilerCommand(True, pytest.approx(CURVE.flow(stand_in)))


def test_the_water_goes_back_to_the_stand_in_when_the_warm_sensor_reads_warmer_again() -> None:
    """W40, rule 1, no ratchet at control's level: colder, then warmer, then colder again."""
    config = replace(CONFIG, decision_interval_s=60.0)
    steps = [inputs(0.0)]
    for t, warm in ((600.0, -5.0), (1200.0, 9.0), (1800.0, -8.0), (2400.0, None)):
        steps.append(inputs(t, outdoor_sensor=None, outdoor_warm_sensor=warm))
    _state, decisions = run(steps, config)
    flows = [d.command.setpoint for d in decisions[1:] if d.command is not None]
    assert flows == [pytest.approx(CURVE.flow(value)) for value in (-5.0, 5.0, -8.0, 5.0)]


@pytest.mark.parametrize("warm", [-20.0, 30.0, math.nan])
def test_a_live_outdoor_reading_ignores_the_warm_sensor_in_the_decision(warm: float) -> None:
    """W40, rule 1: with a live sensor or weather reading the warm sensor is not used."""
    _state, [plain] = run([inputs(0.0, outdoor_sensor=5.0)])
    _state, [sensor] = run([inputs(0.0, outdoor_sensor=5.0, outdoor_warm_sensor=warm)])
    assert sensor == plain
    _state, [plain] = run([inputs(0.0, outdoor_sensor=None, outdoor_weather=3.0)])
    _state, [weather] = run(
        [inputs(0.0, outdoor_sensor=None, outdoor_weather=3.0, outdoor_warm_sensor=warm)]
    )
    assert weather == plain
    assert weather.command == BoilerCommand(True, pytest.approx(CURVE.flow(3.0)))


@pytest.mark.parametrize("warm", [-20.0, 30.0, None])
def test_the_cold_day_value_is_not_changed_by_the_warm_sensor_in_the_decision(
    warm: float | None,
) -> None:
    """W40, rule 1: no mean yet and the hour over: the fallback as without a warm sensor."""
    config = replace(CONFIG, decision_interval_s=60.0)
    late = 3660.0
    steps = [inputs(0.0), inputs(late, outdoor_sensor=None, outdoor_warm_sensor=warm)]
    _state, decisions = run(steps, config)
    _state, plain = run([inputs(0.0), inputs(late, outdoor_sensor=None)], config)
    assert decisions[1] == plain[1]
    assert Reason.OUTDOOR_UNKNOWN in decisions[1].reasons
    assert decisions[1].command == BoilerCommand(True, pytest.approx(CURVE.design_flow))
