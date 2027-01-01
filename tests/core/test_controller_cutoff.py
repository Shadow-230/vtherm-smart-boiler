"""W33: what control does while the outdoor cut-off holds heating off (the owner's decisions of
2026-12-18, ``docs/en/development/plans/plan-w33-outdoor-cutoff.md``, R3, R4, W33-D1 … D17).

Written from the plan, not from the code. Every test asserts at control's level: what is written
to the boiler (the path's "on" or "off"), the mode and the reasons, the status. "Heats" is the
path's "on" command; "off" its usual "off".

The cut-off is off in ``core/`` unless a test gives it (R1: the default lives in the settings
only), so no other core test changes. Kept in a file of its own, beside ``test_controller.py``,
so that a missing module fails only these tests.

Names beyond the plan's, for the main session to align: ``ControlState.cutoff`` is the cut-off's
state (``core.outdoor_cutoff.CutoffState``: ``holding``, ``status``).
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import replace
from itertools import pairwise

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import OtherAutomation
from custom_components.vtherm_smart_boiler.core.controller import (
    HA_STARTING,
    BoilerCommand,
    ControlConfig,
    ControlDecision,
    ControlInputs,
    ControlMode,
    ControlState,
    Reason,
    decide,
)
from custom_components.vtherm_smart_boiler.core.curve import (
    HeatingCurve,
    OutdoorSource,
    OutdoorState,
)
from custom_components.vtherm_smart_boiler.core.demand import zone_wants_heat
from custom_components.vtherm_smart_boiler.core.mixing import MixingCircuit
from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import CutoffConfig
from custom_components.vtherm_smart_boiler.core.readings import ZoneState
from custom_components.vtherm_smart_boiler.core.zone_watch import GRACE_S, RECOGNITION_S

MIN = 60.0
HOUR = 3600.0
CURVE = HeatingCurve(design_outdoor=-15.0, design_flow=55.0, room=20.0, exponent=1.0)
CONFIG = ControlConfig(curve=CURVE, ramp_k_per_min=None)
CUT = CutoffConfig(on=True, threshold=20.0, band=1.0)
CUT_CONFIG = replace(CONFIG, outdoor_cutoff=CUT)
RELAY = replace(CONFIG, on_off=True, stale_hand_back_s=None)
CUT_RELAY = replace(RELAY, outdoor_cutoff=CUT)
KEPT = BoilerCommand(True, 45.0)
FLOOR = OtherAutomation("floor", requests=True, needed=40.0)
CUT_FLOOR = replace(CUT_CONFIG, other_automation=(FLOOR,))
CUT_FLOOR_RELAY = replace(CUT_RELAY, other_automation=(FLOOR,))


def zone(t: float, **kw) -> ZoneState:
    kw.setdefault("heating_enabled", True)
    kw.setdefault("temperature", 20.0)
    kw.setdefault("target", 21.0)
    kw.setdefault("valve_open", 0.6)
    return ZoneState("z", reported_at=t, **kw)


def quiet(t: float, **kw) -> ZoneState:
    """A zone in its heating mode that does not ask."""
    return zone(t, valve_open=0.0, **kw)


def inputs(t: float, **kw) -> ControlInputs:
    """A step's inputs; warm outdoors (25 °C) and VT's central boiler calling unless told."""
    kw.setdefault("enabled", True)
    kw.setdefault("flame", False)
    kw.setdefault("dhw", False)
    kw.setdefault("outdoor_sensor", 25.0)
    kw.setdefault("zones", (zone(t),))
    kw.setdefault("starts", ())
    kw.setdefault("vt_heat", any(z.is_known(t, None) and zone_wants_heat(z) for z in kw["zones"]))
    return ControlInputs(now=t, **kw)


def lit(t: float, **kw) -> ControlInputs:
    """The flame burning, as the holds of VT's "off" and of its delay need (I26.1)."""
    kw.setdefault("flame", True)
    return inputs(t, **kw)


def run(
    steps: Iterable[ControlInputs],
    config: ControlConfig = CUT_CONFIG,
    state: ControlState | None = None,
) -> tuple[ControlState, list[ControlDecision]]:
    state = state or ControlState()
    decisions = []
    for step in steps:
        state, decision = decide(state, step, config)
        decisions.append(decision)
    return state, decisions


def off(decision: ControlDecision) -> bool:
    return decision.command is not None and decision.command.ch_enable is False


def heats(decision: ControlDecision) -> bool:
    return decision.command is not None and decision.command.ch_enable is True


def holds(state: ControlState) -> bool:
    return state.cutoff.holding is True


# --- the default and the shape -----------------------------------------------------------------


def test_the_cutoff_is_off_in_the_core_unless_given() -> None:
    """R1: ``ControlConfig.outdoor_cutoff`` defaults to none; a warm day with VT calling heats,
    as before W33; no state holds."""
    assert CONFIG.outdoor_cutoff is None
    state, [decision] = run([inputs(0.0, outdoor_sensor=30.0)], CONFIG)
    assert heats(decision)
    assert Reason.OUTDOOR_CUTOFF not in decision.reasons
    assert not holds(state)


def test_the_new_inputs_have_neutral_defaults() -> None:
    """A caller that does not give them changes nothing: the sensor is not rejected, no report
    time is known."""
    step = inputs(0.0)
    assert step.outdoor_sensor_rejected is False
    assert step.outdoor_reported_at is None


def test_the_reason_exists() -> None:
    assert Reason.OUTDOOR_CUTOFF.value == "outdoor_cutoff"


# --- holding, VT calling -----------------------------------------------------------------------


def test_holding_with_vt_calling_is_off_with_the_reason_on_the_water_path() -> None:
    """VT's helper on, 25 °C outdoors: off as VT's "off", mode idle, reason ``outdoor_cutoff``,
    no ``activation_delay``; the water as at VT's "off" today."""
    state, [decision] = run([inputs(0.0)])
    assert decision.mode is ControlMode.IDLE
    assert off(decision)
    assert Reason.OUTDOOR_CUTOFF in decision.reasons
    assert Reason.ACTIVATION_DELAY not in decision.reasons
    assert Reason.DEMAND not in decision.reasons
    assert holds(state)
    assert state.cutoff.status == "holding"
    _state, [today] = run([inputs(0.0, zones=(quiet(0.0),))], CONFIG)
    assert today.mode is ControlMode.IDLE
    assert decision.command == today.command  # the same "off" and the same water


def test_holding_with_vt_calling_is_the_relay_off_on_the_relay_path() -> None:
    state, [decision] = run([inputs(0.0)], CUT_RELAY)
    assert decision.mode is ControlMode.IDLE
    assert decision.command == BoilerCommand(False, None)
    assert Reason.OUTDOOR_CUTOFF in decision.reasons
    assert holds(state)


@pytest.mark.parametrize("config", [CUT_CONFIG, CUT_RELAY], ids=["water", "relay"])
def test_holding_keeps_the_off_through_the_steps_and_writes_nothing_that_lights_the_burner(
    config: ControlConfig,
) -> None:
    steps = [inputs(t) for t in range(0, 3600, 30)]
    state, decisions = run(steps, config)
    assert all(off(d) for d in decisions)
    assert all(d.mode is ControlMode.IDLE for d in decisions)
    assert holds(state)


@pytest.mark.parametrize("config", [CUT_CONFIG, CUT_RELAY], ids=["water", "relay"])
def test_the_cutoff_ending_with_vt_calling_heats_at_the_same_step(config: ControlConfig) -> None:
    """The reading back at or below threshold − band: VT's "on" applies at once."""
    steps = [inputs(0.0), inputs(10.0), inputs(20.0, outdoor_sensor=18.0)]
    _state, decisions = run(steps, config)
    assert [heats(d) for d in decisions] == [False, False, True]
    assert Reason.OUTDOOR_CUTOFF not in decisions[2].reasons
    assert Reason.DEMAND in decisions[2].reasons


def test_a_reading_in_the_band_keeps_the_hold_and_below_it_heats_on() -> None:
    """The reading back at 25 °C holds, at 19.5 °C (in the band) it stays held, at 18.5 °C it
    heats."""
    steps = [inputs(0.0), inputs(10.0, outdoor_sensor=19.5)]
    _state, decisions = run(steps)
    assert all(off(d) for d in decisions)
    _state, decisions = run([*steps, inputs(20.0, outdoor_sensor=18.5)])
    assert heats(decisions[2])


# --- holding, VT's helper off ------------------------------------------------------------------


def test_holding_with_vt_not_calling_by_its_thresholds_keeps_todays_reasons() -> None:
    """VT's central boiler below its thresholds while rooms call and SB is told VT would not call
    (``vt_would_call`` False, W61 R18): the reasons as today, the status ``holding``, never
    ``outdoor_cutoff`` there.

    Brought along for W61: before, only VT's helper on counted as "VT calls"; now, where
    ``vt_would_call`` is known it says so, and where it is not the helper off with rooms calling
    does (the next test)."""
    state, [decision] = run([inputs(0.0, vt_heat=False, vt_would_call=False)])
    assert off(decision)
    assert Reason.OUTDOOR_CUTOFF not in decision.reasons
    assert Reason.NO_DEMAND in decision.reasons
    assert state.cutoff.status == "holding"
    _state, [today] = run([inputs(0.0, vt_heat=False, vt_would_call=False)], CONFIG)
    assert decision.reasons == today.reasons


def test_holding_with_rooms_calling_while_vts_helper_is_off_names_the_cutoff_r18() -> None:
    """W61 R18 mends W33: where VT's own thresholds would call (``vt_would_call`` True, or not
    known and rooms calling), the cut-off is named as the reason although VT's helper is off —
    it is SB's own "off" that is the reason the helper is off. The command and the status are
    as before."""
    for would_call in (True, None):
        state, [decision] = run(
            [inputs(0.0, vt_heat=False, vt_would_call=would_call, rooms_decide=True)]
        )
        assert off(decision)
        assert Reason.OUTDOOR_CUTOFF in decision.reasons, would_call
        assert state.cutoff.status == "holding"


def test_a_room_that_calls_stands_for_vts_call_only_where_the_rooms_decide() -> None:
    """W61.13, finding 5 (a): where VT asks no decider (before VT 14) its helper alone tells
    whether it would call — off, it does not, whatever the rooms: the cut-off is not named, the
    reasons are today's. The command is the same both ways."""
    decides, [held] = run([inputs(0.0, vt_heat=False, rooms_decide=True)])
    alone, [plain] = run([inputs(0.0, vt_heat=False, rooms_decide=False)])
    assert off(held)
    assert off(plain)
    assert Reason.OUTDOOR_CUTOFF in held.reasons
    assert Reason.OUTDOOR_CUTOFF not in plain.reasons
    assert Reason.NO_DEMAND in plain.reasons
    assert decides.cutoff.status == alone.cutoff.status == "holding"


def test_the_helper_on_is_a_call_whether_or_not_the_rooms_decide() -> None:
    for asked in (True, False):
        _state, [decision] = run([inputs(0.0, vt_heat=True, rooms_decide=asked)])
        assert off(decision)
        assert Reason.OUTDOOR_CUTOFF in decision.reasons


@pytest.mark.parametrize(
    ("helper", "decide", "wanted"),
    [
        (True, False, True),
        (True, True, True),
        (False, True, True),  # VT asks a decider: its helper is off for the hold alone
        (False, False, False),  # VT asks none: the helper off is VT's own "off", nobody called
    ],
)
def test_heat_wanted_under_the_cutoff_alone_follows_who_decides(
    helper: bool, decide: bool, wanted: bool
) -> None:
    """W61.13, finding 5 (a): what the history takes for a hold of wanted heat (``heat_wanted``,
    so a day's mark ``cutoff_held`` and ``held_long``) is given for a house with the cut-off
    alone as it was before W61 where VT asks no decider: only VT's helper on is a call."""
    _state, [decision] = run([inputs(0.0, vt_heat=helper, rooms_decide=decide)])
    assert off(decision)
    assert decision.heat_wanted is wanted


def test_no_room_calling_is_no_call_even_where_the_rooms_decide() -> None:
    """``rooms_decide`` makes a room that calls stand for VT: none calls, none stands."""
    silent = inputs(0.0, vt_heat=False, rooms_decide=True, zones=(quiet(0.0),))
    _state, [decision] = run([silent])
    assert off(decision)
    assert Reason.OUTDOOR_CUTOFF not in decision.reasons


def test_holding_while_vt_waits_its_delay_names_the_cutoff_not_the_delay() -> None:
    """VT's helper off and ``vt_delay``, rooms calling: off, and — W61 R18 — ``outdoor_cutoff``, as
    VT would call, in place of ``activation_delay``: no heat would come once the wait is over. VT's
    helper then on: ``outdoor_cutoff`` still, still off. With the option off: today's reasons
    exactly (the helper on heats).

    Brought along for W61: this test pinned "no ``outdoor_cutoff`` while VT waits". With
    ``vt_would_call`` False the reasons are the old ones."""
    waiting = [
        inputs(t, vt_heat=False, vt_delay=True, rooms_decide=True) for t in (0.0, 10.0, 20.0)
    ]
    on = inputs(30.0, vt_heat=True, rooms_decide=True)
    _state, decisions = run([*waiting, on])
    for d in decisions[:3]:
        assert off(d)
        assert Reason.ACTIVATION_DELAY not in d.reasons
        assert Reason.OUTDOOR_CUTOFF in d.reasons
    assert off(decisions[3])
    assert Reason.OUTDOOR_CUTOFF in decisions[3].reasons
    assert Reason.ACTIVATION_DELAY not in decisions[3].reasons
    _state, today = run([*waiting, on], CONFIG)
    assert [Reason.ACTIVATION_DELAY in d.reasons for d in today] == [True, True, True, False]
    assert off(today[2])
    assert heats(today[3])
    never = [
        inputs(t, vt_heat=False, vt_delay=True, vt_would_call=False) for t in (0.0, 10.0, 20.0)
    ]
    _state, quiet = run(never)
    for with_option, without in zip(quiet, today[:3], strict=True):
        assert Reason.OUTDOOR_CUTOFF not in with_option.reasons
        assert with_option.reasons == without.reasons


def test_holding_while_vt_waits_its_delay_where_it_asks_no_decider_names_the_delay() -> None:
    """W61.13, finding 5 (a): with no decider asked (before VT 14) VT's helper alone tells; it is
    off and VT waits its delay, so the delay is the reason, as before W61, rooms calling or not."""
    waiting = [inputs(t, vt_heat=False, vt_delay=True) for t in (0.0, 10.0, 20.0)]
    _state, decisions = run(waiting)
    _state, today = run(waiting, CONFIG)
    for held, plain in zip(decisions, today, strict=True):
        assert off(held)
        assert Reason.OUTDOOR_CUTOFF not in held.reasons
        assert Reason.ACTIVATION_DELAY in held.reasons
        assert held.reasons == plain.reasons


def test_holding_with_vt_calling_and_a_delay_flag_still_says_the_cutoff() -> None:
    """VT is not waiting while its helper is on: never ``activation_delay`` there."""
    _state, [decision] = run([inputs(0.0, vt_heat=True, vt_delay=True)])
    assert off(decision)
    assert Reason.OUTDOOR_CUTOFF in decision.reasons
    assert Reason.ACTIVATION_DELAY not in decision.reasons


def test_holding_with_vts_decision_unknown_changes_nothing_of_decision_3() -> None:
    """VT's decision unknown asks for nothing, as today: the same mode and command.

    Brought along for W61 R18: this test also pinned "the cut-off adds no reason" here. Now, where
    rooms call and ``vt_would_call`` is not known, the cut-off is named (VT would call by the
    rooms); told VT would not call, it adds no reason, as before."""
    _state, [decision] = run([inputs(0.0, vt_heat=None)])
    _state, [today] = run([inputs(0.0, vt_heat=None)], CONFIG)
    assert decision.mode == today.mode
    assert decision.command == today.command
    _state, [quiet] = run([inputs(0.0, vt_heat=None, vt_would_call=False)])
    assert quiet.mode == today.mode
    assert quiet.command == today.command
    assert Reason.OUTDOOR_CUTOFF not in quiet.reasons


# --- VT's frost calls, VT's holds ----------------------------------------------------------------


def test_vts_frost_call_is_held_off_too() -> None:
    """A room at VT's frost preset calling, or VT under "Frost protection": off, reason
    ``outdoor_cutoff`` (the owner's decision: no release)."""
    cold = zone(0.0, temperature=4.0, target=7.0, valve_open=1.0)
    state, [decision] = run([inputs(0.0, zones=(cold,))])
    assert off(decision)
    assert Reason.OUTDOOR_CUTOFF in decision.reasons
    assert holds(state)


def test_the_hold_of_vts_off_ends_at_the_step_the_cutoff_starts() -> None:
    """VT's "off" at a cycle's boundary is held 2 minutes while heat flows; the cut-off starting
    meanwhile (the option switched on, so it starts at that step) is off at once."""
    before = [lit(0.0, vt_heat=True), lit(10.0, vt_heat=True), lit(20.0, vt_heat=False)]
    state, decisions = run(before, CONFIG)
    assert heats(decisions[2])  # the hold, as today
    state, [started] = run([lit(30.0, vt_heat=False)], CUT_CONFIG, state)
    assert off(started)
    assert state.vt_off_since is None


def test_the_hold_through_vts_activation_delay_ends_when_the_cutoff_starts() -> None:
    before = [lit(0.0, vt_heat=True), lit(10.0, vt_heat=True)]
    state, _ = run(before, CONFIG)
    wait = {"vt_heat": False, "vt_delay": True, "vt_delay_at": 15.0, "vt_delay_s": 120.0}
    state, [held] = run([lit(20.0, **wait)], CONFIG, state)
    assert heats(held)  # the hold through VT's wait, as today
    state, [started] = run([lit(30.0, **wait)], CUT_CONFIG, state)
    assert off(started)
    assert Reason.ACTIVATION_DELAY_HELD not in started.reasons


def test_the_cutoff_never_starts_a_hold_of_its_own() -> None:
    """The cut-off holding, VT's "on" dropping to "off": off throughout, no 2-minute hold —
    nothing is held where the last step did not heat."""
    steps = [lit(0.0, vt_heat=True), lit(10.0, vt_heat=False), lit(20.0, vt_heat=False)]
    state, decisions = run(steps)
    assert not any(heats(d) for d in decisions)
    assert state.vt_off_since is None


# --- a circuit run by other automation ---------------------------------------------------------


@pytest.mark.parametrize("vt_heat", [True, False], ids=["vt_calling", "vt_not_calling"])
def test_a_circuit_run_by_other_automation_asking_still_heats(vt_heat: bool) -> None:
    """On top of the cut-off as on top of VT (it may feed a tank): at its need, reason
    ``circuit_asks``, whatever VT's helper says."""
    step = inputs(0.0, vt_heat=vt_heat, circuit_requests={"floor": True})
    state, [decision] = run([step], CUT_FLOOR)
    assert decision.mode is ControlMode.HEATING
    assert decision.command is not None
    assert decision.command.ch_enable is True
    assert decision.command.setpoint == 40.0
    assert Reason.CIRCUIT_ASKS in decision.reasons
    assert Reason.DEMAND not in decision.reasons
    assert holds(state)  # the cut-off holds all the same


def test_a_circuit_asking_heats_on_the_relay_path_too() -> None:
    _state, [decision] = run([inputs(0.0, circuit_requests={"floor": True})], CUT_FLOOR_RELAY)
    assert decision.command == BoilerCommand(True, None)
    assert Reason.CIRCUIT_ASKS in decision.reasons


def test_a_circuit_not_asking_is_held_off_and_an_unreadable_request_asks_nothing() -> None:
    for request in (False, None):
        _state, [decision] = run([inputs(0.0, circuit_requests={"floor": request})], CUT_FLOOR)
        assert off(decision)
        assert Reason.CIRCUIT_ASKS not in decision.reasons


def test_with_no_mixing_circuit_and_the_claims_cleared_there_is_no_crash() -> None:
    state, decisions = run([inputs(t) for t in (0.0, 10.0)], CUT_FLOOR)
    assert state.water.called_at == {}
    assert len(decisions) == 2


# --- what comes first --------------------------------------------------------------------------


def test_the_boiler_fault_comes_first() -> None:
    """The fault's "off" and reason, not the cut-off's."""
    state, [decision] = run([inputs(0.0, boiler_fault=True)])
    assert decision.mode is ControlMode.BOILER_FAULT
    assert off(decision)
    assert Reason.BOILER_FAULT in decision.reasons
    assert Reason.OUTDOOR_CUTOFF not in decision.reasons
    assert holds(state)  # followed all the same


def test_control_off_writes_nothing_and_shows_what_it_would_hold() -> None:
    """Configured but switched off: nothing written, no hand-back; the status is told."""
    state, [decision] = run([inputs(0.0, enabled=False)])
    assert decision.mode is ControlMode.DISABLED
    assert decision.command is None
    assert not decision.hand_back
    assert holds(state)
    assert state.cutoff.status == "holding"


def test_a_latched_hand_back_writes_nothing_and_shows_what_it_would_hold() -> None:
    state, decisions = run([inputs(0.0), inputs(10.0, hand_back_alarms=("pressure_low",))])
    assert decisions[1].mode is ControlMode.HANDED_BACK
    assert decisions[1].hand_back
    assert decisions[1].command is None
    assert Reason.OUTDOOR_CUTOFF not in decisions[1].reasons
    assert holds(state)
    state, [again] = run([inputs(20.0)], CUT_CONFIG, state)
    assert again.mode is ControlMode.HANDED_BACK
    assert again.command is None


def test_a_blocker_writes_nothing_and_hands_back() -> None:
    state, decisions = run([inputs(0.0), inputs(10.0, blockers=("no_hand_back",))])
    assert decisions[1].mode is ControlMode.NOT_ALLOWED
    assert decisions[1].command is None
    assert holds(state)


def test_a_stale_boiler_link_writes_nothing_under_the_cutoff_either() -> None:
    _state, decisions = run([inputs(0.0), inputs(10.0, boiler_link=False)])
    assert decisions[1].mode is ControlMode.WAITING_DATA
    assert decisions[1].command is None


def test_the_recognition_period_keeps_its_last_command_and_the_cutoff_decides_after_it() -> None:
    """Home Assistant starting: the restored command is kept with its reason, whatever the
    outdoor says; once the period ends, the cut-off holds."""
    starting = (HA_STARTING,)
    steps = [
        inputs(t, zones=(zone(t),), blockers=starting, restored_command=KEPT)
        for t in range(0, 700, 10)
    ]
    steps.append(inputs(700.0, zones=(zone(700.0),), restored_command=KEPT))
    _state, decisions = run(steps)
    assert all(d.command == KEPT for d in decisions[:-1])
    assert all(d.reasons == (Reason.ZONES_RECOGNITION,) for d in decisions[:-1])
    assert off(decisions[-1])
    assert Reason.OUTDOOR_CUTOFF in decisions[-1].reasons


def test_decision_3_is_as_today() -> None:
    """Every zone unknown, a working thermostat: handed the boiler, as without the cut-off."""
    thermostat = replace(CUT_CONFIG, working_thermostat=True)
    plain = replace(CONFIG, working_thermostat=True)
    end = RECOGNITION_S + GRACE_S + 60.0
    steps = [inputs(float(t), zones=(ZoneState("a"),)) for t in range(0, int(end), 10)]
    _state, decisions = run(steps, thermostat)
    _state, today = run(steps, plain)
    assert [d.mode for d in decisions] == [d.mode for d in today]
    assert [d.command for d in decisions] == [d.command for d in today]
    assert [d.hand_back for d in decisions] == [d.hand_back for d in today]
    assert decisions[-1].mode is ControlMode.HANDED_BACK


def _stopped(t: float) -> ZoneState:
    return zone(t, heating_enabled=False, central_off=True)


def test_vts_stopped_and_the_cutoff_together_are_off_with_no_hold() -> None:
    """ "Stopped" ends every hold at once; with the cut-off holding too it is off, the hold's
    state clear."""
    before = [lit(0.0, vt_heat=True), lit(10.0, vt_heat=True)]
    state, _ = run(before, CONFIG)
    state, [decision] = run([lit(20.0, vt_heat=False, zones=(_stopped(20.0),))], CUT_CONFIG, state)
    assert off(decision)
    assert Reason.OUTDOOR_CUTOFF not in decision.reasons  # VT's helper is off
    assert state.vt_off_since is None
    assert holds(state)


def test_the_comfort_correction_is_frozen_while_holding() -> None:
    """The correction (not offered to users) is switched on in the core config, rooms short and
    fully open for two hours: it rises without the cut-off and does not while it holds."""
    base = ControlConfig(
        curve=CURVE, ramp_k_per_min=None, decision_interval_s=60.0, comfort_correction=True
    )
    corrections = {}
    for name, config in (("plain", base), ("cutoff", replace(base, outdoor_cutoff=CUT))):
        state = ControlState()
        t = 0.0
        while t <= 7200.0:
            short = zone(t, temperature=19.0, valve_open=1.0)
            state, _ = decide(state, inputs(t, zones=(short,), flame=True), config)
            t += 10.0
        corrections[name] = state.correction
    assert corrections["plain"] > 0.0  # the scenario does raise it
    assert corrections["cutoff"] == 0.0


# --- the claims --------------------------------------------------------------------------------


def test_the_claims_are_cleared_at_the_step_the_cutoff_starts() -> None:
    """I28.3 as at "Stopped": the curve's rooms' claim and the mixed circuit's are cleared, so
    drive B closes at once (nothing claims the boiler's water); the rooms still call."""
    floor = MixingCircuit("floor", maximum=40.0, fixed=25.0, zones=frozenset({"bath"}))
    mixed = replace(
        CONFIG,
        mixing=(floor,),
        elsewhere_zones=frozenset({"living"}),
        curve_zones=frozenset({"living"}),
    )

    def rooms(t: float) -> tuple[ZoneState, ...]:
        return (replace(zone(t), zone_id="living"), replace(zone(t), zone_id="bath"))

    # Warm from the first step: the cut-off compares the curve's slow mean too (hours), so a
    # jump from a cold reading would not hold at once. The option is off in this first run.
    state, [decision] = run([inputs(0.0, outdoor_sensor=25.0, zones=rooms(0.0))], mixed)
    assert set(state.water.called_at) == {"main", "floor"}
    assert decision.mixing[0].claims is True
    cutoff = replace(mixed, outdoor_cutoff=CUT)
    step = inputs(10.0, outdoor_sensor=25.0, zones=rooms(10.0))
    state, [started] = run([step], cutoff, state)
    assert started.mode is ControlMode.IDLE
    assert holds(state)
    assert state.water.called_at == {}
    assert started.mixing[0].claims is False


# --- the sensor lost, through the curve's own function -----------------------------------------


def _lost(config: ControlConfig, at_s: float, *, mean: float | None = 25.0, **kw):
    """25 °C on the sensor at 0, then the sensor lost: a step ``at_s`` later."""
    steps = [inputs(0.0), inputs(at_s, outdoor_sensor=None, outdoor_day_mean=mean, **kw)]
    return run(steps, config)


def test_the_sensor_lost_for_59_minutes_the_hold_goes_on_the_curves_hour() -> None:
    state, decisions = _lost(CUT_CONFIG, 59 * MIN)
    assert state.outdoor.source is OutdoorSource.HELD
    assert off(decisions[1])
    assert Reason.OUTDOOR_CUTOFF in decisions[1].reasons
    assert holds(state)


@pytest.mark.parametrize(
    ("mean", "water_reason"),
    [(25.0, Reason.OUTDOOR_AVERAGE), (None, Reason.OUTDOOR_UNKNOWN)],
    ids=["days_mean", "cold_day"],
)
def test_the_sensor_lost_for_61_minutes_heats_at_that_step(
    mean: float | None, water_reason: Reason
) -> None:
    """After the hour: the day's mean of 25 °C (never compared), or too little recorded (the
    curve's value at −15 °C): heating follows VT, status ``no_live_reading``. The water and the
    curve are the curve's, unchanged by the cut-off."""
    state, decisions = _lost(CUT_CONFIG, 61 * MIN, mean=mean)
    assert heats(decisions[1])
    assert Reason.OUTDOOR_CUTOFF not in decisions[1].reasons
    assert water_reason in decisions[1].reasons
    assert state.cutoff.status == "no_live_reading"
    assert not holds(state)
    _state, today = _lost(CONFIG, 61 * MIN, mean=mean)
    assert decisions[1].command == today[1].command
    assert decisions[1].mode == today[1].mode
    assert decisions[1].target == today[1].target


def test_the_sensor_lost_on_the_relay_path_heats_after_the_hour() -> None:
    _state, decisions = _lost(CUT_RELAY, 61 * MIN)
    assert decisions[1].command == BoilerCommand(True, None)


def test_the_reading_back_holds_at_25_and_heats_at_19_5() -> None:
    """After the release: the reading back at 25 °C, off at that step with the reason; at
    19.5 °C (in the band, from not holding) it heats on."""
    lost = [inputs(0.0), inputs(61 * MIN, outdoor_sensor=None, outdoor_day_mean=25.0)]
    for back, held in ((25.0, True), (19.5, False)):
        steps = [*lost, inputs(62 * MIN, outdoor_sensor=back)]
        state, decisions = run(steps)
        assert heats(decisions[1])
        assert off(decisions[2]) is held
        assert heats(decisions[2]) is not held
        assert (Reason.OUTDOOR_CUTOFF in decisions[2].reasons) is held
        assert holds(state) is held


def test_a_sensor_that_comes_and_goes_starts_the_boiler_at_most_once_an_hour() -> None:
    """Readings 70 minutes apart at 25 °C, VT calling throughout: at most one release and one
    hold per gap; never more than one start an hour."""
    steps = []
    for k in range(4):
        base = 70 * MIN * k
        steps.append(inputs(base))
        steps += [
            inputs(base + 5 * MIN * j, outdoor_sensor=None, outdoor_day_mean=25.0)
            for j in range(1, 14)
        ]
    _state, decisions = run(steps)
    starts = [
        s.now
        for before, s, d in zip(decisions, steps[1:], decisions[1:], strict=False)
        if heats(d) and not heats(before)
    ]
    assert len(starts) == 4  # one per gap of more than the hour
    assert all(later - earlier >= HOUR for earlier, later in pairwise(starts))


# --- the sensor lost, the weather entity standing in (W33-D16) ---------------------------------


def _weather_steps(period: int) -> list[ControlInputs]:
    """Holding on the sensor, then the sensor at 21 °C and lost for one step in turn, the
    weather entity at 18.5 °C."""
    steps = [inputs(0.0)]
    t = 0.0
    for _ in range(period):
        t += 5 * MIN
        steps.append(inputs(t, outdoor_sensor=21.0, outdoor_weather=18.5))
        t += 5 * MIN
        steps.append(inputs(t, outdoor_sensor=None, outdoor_weather=18.5))
    return steps


def test_the_sensor_lost_for_a_step_with_a_colder_weather_entity_starts_nothing() -> None:
    """The critique's case: off throughout, no start."""
    steps = _weather_steps(6)
    _state, decisions = run(steps)
    assert not any(heats(d) for d in decisions)
    assert Reason.OUTDOOR_CUTOFF in decisions[-1].reasons


def test_the_sensor_lost_for_61_minutes_with_a_colder_weather_entity_heats() -> None:
    """The weather entity decides after the hour: 18.5 ≤ 19 ends the hold at that step."""
    steps = [inputs(0.0)]
    steps += [inputs(5 * MIN * j, outdoor_sensor=None, outdoor_weather=18.5) for j in range(1, 12)]
    steps.append(inputs(59 * MIN, outdoor_sensor=None, outdoor_weather=18.5))
    steps.append(inputs(61 * MIN, outdoor_sensor=None, outdoor_weather=18.5))
    _state, decisions = run(steps)
    assert not any(heats(d) for d in decisions[:-1])
    assert heats(decisions[-1])


def test_a_stuck_sensor_gives_way_to_the_weather_entity_at_once() -> None:
    """The check rejected the sensor (the controller gets none): the weather entity is compared
    at once, as the curve takes it. A sensor merely without a reading is not."""
    base = [inputs(0.0)]
    rejected = inputs(10.0, outdoor_sensor=None, outdoor_weather=18.5, outdoor_sensor_rejected=True)
    lost = inputs(10.0, outdoor_sensor=None, outdoor_weather=18.5)
    _state, decisions = run([*base, rejected])
    assert heats(decisions[1])
    _state, decisions = run([*base, lost])
    assert off(decisions[1])


def test_a_sensor_deviating_warm_with_a_colder_weather_entity_heats_at_once() -> None:
    """Same input as a stuck one: the check's verdict is the flag, the sensor's reading is gone."""
    steps = [
        inputs(0.0),
        inputs(5 * MIN, outdoor_sensor=None, outdoor_weather=17.0, outdoor_sensor_rejected=True),
    ]
    _state, decisions = run(steps)
    assert heats(decisions[1])


def test_a_rejected_sensor_with_no_weather_reading_is_the_hour_then_the_release() -> None:
    """No weather reading: the curve's hour on ``held``, off; then released, heating follows VT."""
    flag = {"outdoor_sensor": None, "outdoor_weather": None, "outdoor_sensor_rejected": True}
    steps = [
        inputs(0.0),
        inputs(30 * MIN, outdoor_day_mean=25.0, **flag),
        inputs(61 * MIN, outdoor_day_mean=25.0, **flag),
    ]
    _state, decisions = run(steps)
    assert off(decisions[1])
    assert heats(decisions[2])


def test_a_sensor_left_out_without_a_reading_of_its_own_is_still_rejected_for_the_cutoff() -> None:
    """W40 (fact 3): the stuck sensor has no reading right now, and control still says it is left
    out — the flag, not the missing reading, makes the weather entity decide at once: 18 °C
    heats at that step, where a sensor merely lost (no flag) stays held for the hour."""
    flag = {"outdoor_sensor": None, "outdoor_weather": 18.0}
    _state, decisions = run([inputs(0.0), inputs(10.0, outdoor_sensor_rejected=True, **flag)])
    assert heats(decisions[1])
    assert decisions[1].mode is ControlMode.HEATING
    _state, decisions = run([inputs(0.0), inputs(10.0, **flag)])
    assert off(decisions[1])


def test_the_weathers_mean_is_never_compared_while_the_sensor_is_left_out() -> None:
    """W40: the sensor stuck at 25 °C and left out, the weather lost: the hour's hold on the
    last value, then the weather's day mean — 3 °C here, whatever it is, never compared: the
    status ``no_live_reading``, heating follows VT, never the stuck 25 °C."""
    left = {"outdoor_sensor": None, "outdoor_sensor_rejected": True}
    steps = [
        inputs(0.0, outdoor_weather=3.0, **left),
        inputs(30 * MIN, outdoor_day_mean=3.0, **left),
        inputs(62 * MIN, outdoor_day_mean=3.0, **left),
        inputs(3 * 24 * HOUR, outdoor_day_mean=3.0, **left),
    ]
    state, decisions = run(steps)
    assert all(heats(d) for d in decisions)
    assert not holds(state)
    assert state.cutoff.status == "no_live_reading"
    assert state.outdoor.source is OutdoorSource.AVERAGE
    assert state.outdoor.effective == 3.0


def test_property_a_sensor_stuck_above_the_threshold_never_holds_heating_off() -> None:
    """W40, the item's aim at control's level: over generated days (fixed seeds) the sensor sits
    stuck at 25 °C — above the cut-off's 20 °C — while the weather entity reads 3 °C or is lost
    for long stretches and the analysis says stuck, unknown, ok or nothing in turn. The kept
    rejection leaves it out at every step: the cut-off never holds, heating is never off by it,
    and every setpoint written is the curve at 3 °C, never the curve at 25 °C."""
    import random

    from custom_components.vtherm_smart_boiler.core.curve import day_mean, day_mean_readings
    from custom_components.vtherm_smart_boiler.core.history import History
    from custom_components.vtherm_smart_boiler.core.series import Series
    from custom_components.vtherm_smart_boiler.core.signal_check import (
        NOT_REJECTED,
        OutdoorCheck,
        OutdoorStatus,
        curve_sensor,
        follow_rejection,
    )
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    config = replace(CUT_CONFIG, decision_interval_s=60.0)
    history = History(
        signals={Signal.OUTDOOR: Series([(-100 * HOUR, 25.0)])},
        weather=Series([(-100 * HOUR, 3.0)]),
    )
    stuck = OutdoorCheck(
        OutdoorStatus.STUCK, 22.0, 86400.0, stuck_value=25.0, stuck_since=-50 * HOUR
    )
    checks = [
        stuck,
        None,
        OutdoorCheck(OutdoorStatus.UNKNOWN),
        OutdoorCheck(OutdoorStatus.OK, 0.0, 86400.0),
    ]
    for seed in range(12):
        rng = random.Random(seed)
        rejection = NOT_REJECTED
        state = ControlState()
        for step in range(150):
            t = step * 10 * MIN
            fresh = step < 3 or rng.random() < 0.15
            check = stuck if step == 0 else rng.choice(checks)
            reading = rng.choice([25.0, 25.04, 24.96, None])
            rejection = follow_rejection(rejection, check, reading, weather_fresh=fresh, now=t)
            weather = 3.0 if fresh else None
            assert curve_sensor(check, rejection, reading, weather) is None, (seed, step)
            day = None if fresh else day_mean(day_mean_readings(history, left_out=True), t)
            step_inputs = inputs(
                t,
                outdoor_sensor=None,
                outdoor_weather=weather,
                outdoor_day_mean=day,
                outdoor_sensor_rejected=True,
            )
            state, decision = decide(state, step_inputs, config)
            tag = (seed, step)
            assert not holds(state), tag
            assert Reason.OUTDOOR_CUTOFF not in decision.reasons, tag
            assert state.outdoor.effective in (None, 3.0), tag
            assert state.outdoor.source is not OutdoorSource.SENSOR, tag
            command = decision.command
            if command is not None and command.setpoint is not None:
                assert command.setpoint == pytest.approx(CURVE.flow(3.0)) or (
                    decision.mode is ControlMode.FALLBACK
                ), tag


# --- a frozen reading (W33-D17) ----------------------------------------------------------------


def test_a_frozen_reading_is_let_go_after_6_hours_and_a_report_brings_the_hold_back() -> None:
    """Holding at 25 °C on the sensor, VT calling, no report for 6 h 01 min: heats at that step,
    ``no_live_reading``; a report then at 25 °C: off at that step."""
    quiet_steps = [
        inputs(t * 1800.0, outdoor_reported_at=0.0) for t in range(0, 12)
    ]  # up to 5 h 30
    steps = [
        *quiet_steps,
        inputs(5 * HOUR + 59 * MIN, outdoor_reported_at=0.0),
        inputs(6 * HOUR + 1 * MIN, outdoor_reported_at=0.0),
        inputs(6 * HOUR + 11 * MIN, outdoor_reported_at=6 * HOUR + 11 * MIN),
    ]
    state, decisions = run(steps)
    assert not any(heats(d) for d in decisions[:-2])
    assert heats(decisions[-2])
    assert Reason.OUTDOOR_CUTOFF not in decisions[-2].reasons
    assert off(decisions[-1])
    assert Reason.OUTDOOR_CUTOFF in decisions[-1].reasons
    assert holds(state)
    state, _ = run(steps[:-1])
    assert state.cutoff.status == "no_live_reading"


@pytest.mark.parametrize("bad", [None, math.nan, math.inf, -math.inf], ids=str)
def test_no_usable_report_time_never_lets_go(bad: float | None) -> None:
    """Missing or not a number: treated as none — the cut-off acts by the band, nothing is
    released, no crash."""
    steps = [inputs(t * HOUR, outdoor_reported_at=bad) for t in range(0, 10)]
    state, decisions = run(steps)
    assert all(off(d) for d in decisions)
    assert holds(state)


# --- a restart ---------------------------------------------------------------------------------


def _restored(effective: float, source: OutdoorSource, age_s: float, at: float) -> ControlState:
    """The outdoor state kept across a restart (I12.22); the cut-off's is never stored."""
    return ControlState(outdoor=OutdoorState(effective, effective, source, at - age_s, effective))


def test_a_restart_above_the_threshold_holds_once_the_recognition_period_ends() -> None:
    starting = (HA_STARTING,)
    state = _restored(21.0, OutdoorSource.SENSOR, 60.0, 0.0)
    steps = [
        inputs(float(t), outdoor_sensor=21.0, blockers=starting, restored_command=KEPT)
        for t in range(0, 700, 10)
    ]
    steps.append(inputs(700.0, outdoor_sensor=21.0, restored_command=KEPT))
    _state, decisions = run(steps, state=state)
    assert all(d.command == KEPT for d in decisions[:-1])
    assert off(decisions[-1])
    assert Reason.OUTDOOR_CUTOFF in decisions[-1].reasons


def test_a_restart_in_the_band_starts_not_holding_and_heats_where_vt_calls() -> None:
    """No stored state: inside the band the cut-off starts not holding."""
    state = _restored(19.5, OutdoorSource.SENSOR, 60.0, 0.0)
    state, [decision] = run([inputs(0.0, outdoor_sensor=19.5)], state=state)
    assert heats(decision)
    assert not holds(state)
    assert state.cutoff.status == "below"


def test_a_restart_with_the_readings_lost_holds_on_the_hour_then_releases() -> None:
    """The last reading 30 minutes before: ``held``, holds; released 30 minutes later."""
    at = 100_000.0
    state = _restored(25.0, OutdoorSource.SENSOR, 30 * MIN, at)
    lost = {"outdoor_sensor": None, "outdoor_day_mean": 25.0}
    state, [first] = run([inputs(at, **lost)], state=state)
    assert state.outdoor.source is OutdoorSource.HELD
    assert off(first)
    assert Reason.OUTDOOR_CUTOFF in first.reasons
    state, [later] = run([inputs(at + 31 * MIN, **lost)], state=state)
    assert heats(later)
    assert state.cutoff.status == "no_live_reading"


def test_a_restart_with_the_last_reading_two_hours_before_releases_at_once() -> None:
    at = 100_000.0
    state = _restored(25.0, OutdoorSource.SENSOR, 2 * HOUR, at)
    state, [decision] = run([inputs(at, outdoor_sensor=None, outdoor_day_mean=25.0)], state=state)
    assert heats(decision)
    assert not holds(state)
    assert state.cutoff.status == "no_live_reading"


# --- every outdoor source, at control's level --------------------------------------------------


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf], ids=["nan", "inf", "minus_inf"])
def test_an_outdoor_value_that_is_no_finite_number_never_holds_and_never_crashes(
    bad: float,
) -> None:
    """Negative: the readings are checked before control (``core.signals``); should a value get
    through, the cut-off lets go — heating follows VT."""
    for config in (CUT_CONFIG, CUT_RELAY):
        state, [decision] = run([inputs(0.0, outdoor_sensor=bad, outdoor_day_mean=None)], config)
        assert not holds(state)
        assert Reason.OUTDOOR_CUTOFF not in decision.reasons
        assert decision.command is not None


@pytest.mark.parametrize("config", [CUT_CONFIG, CUT_RELAY], ids=["water", "relay"])
def test_no_outdoor_source_at_all_never_holds(config: ControlConfig) -> None:
    """None picked, or none yet: no hold, ``no_live_reading``, heating follows VT."""
    state, [decision] = run(
        [inputs(0.0, outdoor_sensor=None, outdoor_weather=None, outdoor_day_mean=None)], config
    )
    assert heats(decision)
    assert not holds(state)
    assert state.cutoff.status == "no_live_reading"


def test_the_weather_entity_alone_holds_by_the_threshold() -> None:
    """No outdoor sensor picked, the weather entity at 25 °C: compared at every step."""
    steps = [
        inputs(0.0, outdoor_sensor=None, outdoor_weather=25.0),
        inputs(10.0, outdoor_sensor=None, outdoor_weather=18.5),
    ]
    _state, decisions = run(steps)
    assert off(decisions[0])
    assert Reason.OUTDOOR_CUTOFF in decisions[0].reasons
    assert heats(decisions[1])


@pytest.mark.parametrize("outdoor", [10.0, 15.0, 19.9, 20.0], ids=lambda v: f"{v}")
def test_at_or_below_the_threshold_vt_heats(outdoor: float) -> None:
    """Strictly above holds: at the threshold itself, and below, VT's call heats."""
    _state, [decision] = run([inputs(0.0, outdoor_sensor=outdoor)])
    assert heats(decision)


def test_the_option_off_after_a_hold_heats_at_once() -> None:
    state, [held] = run([inputs(0.0)])
    assert off(held)
    state, [freed] = run([inputs(10.0)], CONFIG, state)
    assert heats(freed)
    state, [again] = run([inputs(20.0)], CUT_CONFIG, state)
    assert off(again)


def test_a_reading_that_is_stale_in_the_clock_does_not_crash() -> None:
    """The wall clock set back: a step earlier than the one before — no crash, no hold lost, the
    boiler still off."""
    state, _ = run([inputs(10_000.0)])
    state, [decision] = run([inputs(5_000.0)], CUT_CONFIG, state)
    assert off(decision)
    assert holds(state)


@pytest.mark.parametrize("level", [24, 26, 29, 30])
def test_every_warm_day_with_vt_calling_is_off(level: int) -> None:
    warm = float(level)
    _state, [on_warm] = run([inputs(0.0, outdoor_sensor=warm)])
    assert off(on_warm)
    assert Reason.OUTDOOR_CUTOFF in on_warm.reasons


def test_without_the_option_the_same_steps_heat_on_a_warm_day() -> None:
    """The control for every test above: with no option, the same steps heat."""
    steps: list[ControlInputs] = [inputs(float(t)) for t in range(0, 100, 10)]
    _state, decisions = run(steps, CONFIG)
    assert all(heats(d) for d in decisions)
