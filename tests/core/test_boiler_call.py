"""Whether the boiler is called for heat, and why not (the user's decisions of 2026-10-14): what
VT's central boiler shows on its binary sensor; and the house-wide "boiler gives no heat" signal
with its reason (I12.9), which SmartPI 1.0 takes as its "heating unavailable" input."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.boiler_call import (
    NO_HEAT_UNKNOWN,
    BoilerCall,
    CallReason,
    NoHeat,
    NoHeatReason,
    boiler_call,
    no_heat,
)
from custom_components.vtherm_smart_boiler.core.controller import ControlMode, Reason

CALLED = BoilerCall(True, None)
WAITING = BoilerCall(None, CallReason.WAITING_DATA)
NOT_CONTROLLING = BoilerCall(None, CallReason.NOT_CONTROLLING)


@pytest.mark.parametrize(
    ("mode", "reasons", "calling", "expected"),
    [
        (ControlMode.HEATING, (Reason.DEMAND,), 1, CALLED),
        # Heating without an outdoor temperature, on the fallback setpoint: called.
        (ControlMode.FALLBACK, (Reason.OUTDOOR_UNKNOWN, Reason.DEMAND), 1, CALLED),
        # A circuit run by other automation asking, no zone calling: called.
        (ControlMode.HEATING, (Reason.CIRCUIT_ASKS,), 0, CALLED),
        # The recognition period holding a heating command: it is in force.
        (ControlMode.HEATING, (Reason.ZONES_RECOGNITION,), 0, CALLED),
        # I23: heating held through VT's activation delay — "Heat call" stays on.
        (ControlMode.HEATING, (Reason.OUTDOOR_SENSOR, Reason.ACTIVATION_DELAY_HELD), 2, CALLED),
        (ControlMode.IDLE, (Reason.NO_DEMAND,), 0, BoilerCall(False, CallReason.NO_DEMAND)),
        # Zones calling under the thresholds (the case SmartPI asked about).
        (ControlMode.IDLE, (Reason.NO_DEMAND,), 2, BoilerCall(False, CallReason.BELOW_THRESHOLD)),
        (
            ControlMode.IDLE,
            (Reason.DEMAND, Reason.ACTIVATION_DELAY),
            1,
            BoilerCall(False, CallReason.ACTIVATION_DELAY),
        ),
        (
            ControlMode.BOILER_FAULT,
            (Reason.BOILER_FAULT,),
            1,
            BoilerCall(False, CallReason.BOILER_FAULT),
        ),
        # The recognition period holding "off", or every zone unknown: cannot be told.
        (ControlMode.IDLE, (Reason.ZONES_RECOGNITION,), 0, WAITING),
        (ControlMode.IDLE, (Reason.ZONES_UNKNOWN,), 0, WAITING),
        (ControlMode.IDLE, (Reason.VT_DECISION_UNKNOWN,), 2, WAITING),
        (ControlMode.WAITING_DATA, (Reason.BOILER_LINK_STALE,), 1, WAITING),
        (ControlMode.WAITING_DATA, (Reason.ZONES_RECOGNITION,), 0, WAITING),
        (ControlMode.DISABLED, (Reason.CONTROL_OFF,), 1, NOT_CONTROLLING),
        (ControlMode.NOT_ALLOWED, (Reason.PRECONDITION,), 1, NOT_CONTROLLING),
        (ControlMode.HANDED_BACK, (Reason.ALARM_HAND_BACK,), 1, NOT_CONTROLLING),
        (ControlMode.HANDED_BACK, (Reason.ZONES_UNKNOWN,), 0, NOT_CONTROLLING),
    ],
)
def test_the_boiler_call_follows_the_control_state(
    mode: ControlMode, reasons: tuple[Reason, ...], calling: int, expected: BoilerCall
) -> None:
    assert boiler_call(mode, reasons, calling) == expected


def test_every_mode_gives_a_call() -> None:
    """Every mode of the controller maps, so a mode added later must be placed here."""
    for mode in ControlMode:
        result = boiler_call(mode, (), 0)
        assert (result.called is True) is (result.reason is None)


def test_a_fault_comes_before_a_pending_start() -> None:
    """When several apply: the boiler's fault, then the activation delay, then the thresholds."""
    fault = boiler_call(ControlMode.BOILER_FAULT, (Reason.ACTIVATION_DELAY,), 1)
    assert fault.reason is CallReason.BOILER_FAULT
    waiting = boiler_call(ControlMode.IDLE, (Reason.NO_DEMAND, Reason.ACTIVATION_DELAY), 1)
    assert waiting.reason is CallReason.ACTIVATION_DELAY


# --- I12.9: "boiler gives no heat" ------------------------------------------------------------

GIVEN = NoHeat(False)
ON_BEFORE = NoHeat(True, NoHeatReason.VT_NOT_CALLING)


def on(reason: NoHeatReason) -> NoHeat:
    return NoHeat(True, reason)


@pytest.mark.parametrize(
    ("mode", "reasons", "hot_water", "expected"),
    [
        # Heating wanted, nothing in the way: heat is given.
        (ControlMode.HEATING, (Reason.DEMAND,), False, GIVEN),
        (ControlMode.HEATING, (Reason.DEMAND,), None, GIVEN),  # hot water unknown: not counted
        (ControlMode.FALLBACK, (Reason.OUTDOOR_UNKNOWN, Reason.DEMAND), None, GIVEN),
        (ControlMode.HEATING, (Reason.CIRCUIT_ASKS,), None, GIVEN),
        # The recognition period keeping a heating command: heating.
        (ControlMode.HEATING, (Reason.ZONES_RECOGNITION,), None, GIVEN),
        # I23: heating held through VT's activation delay: heat is given.
        (ControlMode.HEATING, (Reason.ACTIVATION_DELAY_HELD,), None, GIVEN),
        # Hot water while heating is wanted.
        (ControlMode.HEATING, (Reason.DEMAND,), True, on(NoHeatReason.HOT_WATER)),
        (ControlMode.FALLBACK, (Reason.DEMAND,), True, on(NoHeatReason.HOT_WATER)),
        # VT's activation delay: part of every start, not a cut (I21.3).
        (ControlMode.IDLE, (Reason.NO_DEMAND, Reason.ACTIVATION_DELAY), None, GIVEN),
        (ControlMode.IDLE, (Reason.NO_DEMAND, Reason.ACTIVATION_DELAY), True, GIVEN),
        # Heating not wanted: VT not calling.
        (ControlMode.IDLE, (Reason.NO_DEMAND,), None, on(NoHeatReason.VT_NOT_CALLING)),
        (ControlMode.IDLE, (Reason.NO_DEMAND,), True, on(NoHeatReason.VT_NOT_CALLING)),
        # The recognition period keeping "off".
        (ControlMode.IDLE, (Reason.ZONES_RECOGNITION,), None, on(NoHeatReason.VT_NOT_CALLING)),
        # The boiler's own fault, before hot water; in the recognition period too.
        (ControlMode.BOILER_FAULT, (Reason.BOILER_FAULT,), True, on(NoHeatReason.BOILER_FAULT)),
        (
            ControlMode.BOILER_FAULT,
            (Reason.ZONES_RECOGNITION, Reason.BOILER_FAULT),
            None,
            on(NoHeatReason.BOILER_FAULT),
        ),
        # The plugin cannot vouch for heat: an alarm or latch, a lost link, a blocker, nothing
        # asking with a working thermostat, VT's decision unknown with none.
        (ControlMode.HANDED_BACK, (Reason.ALARM_HAND_BACK,), None, on(NoHeatReason.HANDED_BACK)),
        (
            ControlMode.HANDED_BACK,
            (Reason.BOILER_LINK_STALE,),
            None,
            on(NoHeatReason.HANDED_BACK),
        ),
        (ControlMode.HANDED_BACK, (Reason.ZONES_UNKNOWN,), None, on(NoHeatReason.HANDED_BACK)),
        (ControlMode.NOT_ALLOWED, (Reason.PRECONDITION,), None, on(NoHeatReason.HANDED_BACK)),
        (ControlMode.IDLE, (Reason.ZONES_UNKNOWN,), None, on(NoHeatReason.HANDED_BACK)),
        (ControlMode.IDLE, (Reason.VT_DECISION_UNKNOWN,), None, on(NoHeatReason.HANDED_BACK)),
    ],
)
def test_the_no_heat_signal_follows_the_control_step(
    mode: ControlMode,
    reasons: tuple[Reason, ...],
    hot_water: bool | None,
    expected: NoHeat,
) -> None:
    assert no_heat(mode, reasons, NO_HEAT_UNKNOWN, hot_water=hot_water) == expected


def test_control_switched_off_cannot_tell() -> None:
    """Switched off by the user: unknown (shown unavailable), never on — SmartPI's learning
    would stay held for as long as control is off — whatever it showed before."""
    for previous in (NO_HEAT_UNKNOWN, GIVEN, ON_BEFORE):
        assert no_heat(ControlMode.DISABLED, (Reason.CONTROL_OFF,), previous) == NO_HEAT_UNKNOWN
        assert no_heat(ControlMode.DISABLED, (), previous, hot_water=True) == NO_HEAT_UNKNOWN


@pytest.mark.parametrize(
    "reasons",
    [(Reason.BOILER_LINK_STALE,), (Reason.READ_BACK_UNKNOWN,), (Reason.ZONES_RECOGNITION,)],
)
def test_waiting_for_data_keeps_the_last_value(reasons: tuple[Reason, ...]) -> None:
    """A stale link short of a loss, a read-back unknown, the recognition period with nothing
    held: nothing is written meanwhile, so the last value stands, its reason too; none before:
    unknown."""
    for previous in (GIVEN, ON_BEFORE, on(NoHeatReason.HOT_WATER), NO_HEAT_UNKNOWN):
        assert no_heat(ControlMode.WAITING_DATA, reasons, previous, hot_water=True) == previous


@pytest.mark.parametrize(
    ("mode", "reasons", "hot_water"),
    [
        (ControlMode.IDLE, (), None),  # VT not calling
        (ControlMode.HEATING, (Reason.DEMAND,), True),  # hot water with priority
        (ControlMode.BOILER_FAULT, (), None),
        (ControlMode.HANDED_BACK, (), None),
        (ControlMode.NOT_ALLOWED, (Reason.PRECONDITION,), None),
    ],
    ids=[
        "vt_not_calling",
        "hot_water",
        "boiler_fault",
        "handed_back",
        "blocked",
    ],
)
def test_no_room_calling_is_no_missing_heat(
    mode: ControlMode, reasons: tuple[Reason, ...], hot_water: bool | None
) -> None:
    """I13.1: while no room calls for heat, no room is withheld any — the signal is off, whatever
    the boiler does; a zone model learns from that rest (Hägglund and Åström 2000: learning held
    only while a controller asks for an input it does not get). With a room calling, as before;
    rooms not known (``None``), as before."""
    assert no_heat(mode, reasons, ON_BEFORE, hot_water=hot_water, rooms_calling=False) == GIVEN
    calling = no_heat(mode, reasons, ON_BEFORE, hot_water=hot_water, rooms_calling=True)
    unknown = no_heat(mode, reasons, ON_BEFORE, hot_water=hot_water)
    assert calling == unknown
    assert calling.on is True


def test_no_room_calling_still_waits_and_stays_unknown_when_off() -> None:
    """I13.1, negative: control switched off stays unknown and waiting for data keeps the last
    value — no room calling changes neither."""
    assert no_heat(ControlMode.DISABLED, (), ON_BEFORE, rooms_calling=False) == NO_HEAT_UNKNOWN
    assert no_heat(ControlMode.WAITING_DATA, (), ON_BEFORE, rooms_calling=False) == ON_BEFORE


def test_a_start_keeps_the_last_value() -> None:
    """I12.16: while the only blockers are Home Assistant starting or VT's settings not known yet,
    control is not allowed for a moment at every start — the last value stands, unknown if none,
    so a zone algorithm does not hold its integral at each start. Negative: any other blocker
    cannot vouch for heat."""
    for previous in (GIVEN, ON_BEFORE, NO_HEAT_UNKNOWN):
        assert (
            no_heat(ControlMode.NOT_ALLOWED, (Reason.PRECONDITION,), previous, starting=True)
            == previous
        )
    assert no_heat(ControlMode.NOT_ALLOWED, (Reason.PRECONDITION,), GIVEN) == on(
        NoHeatReason.HANDED_BACK
    )
    # A hand-back is not a start: the plugin cannot vouch for heat.
    assert no_heat(ControlMode.HANDED_BACK, (), GIVEN, starting=True) == on(
        NoHeatReason.HANDED_BACK
    )


@pytest.mark.parametrize("previous", [GIVEN, ON_BEFORE, NO_HEAT_UNKNOWN])
def test_vts_helper_coming_up_off_at_a_start_is_no_cut(previous: NoHeat) -> None:
    """F30 (J4 B3, code ak): a command kept through the recognition period lets control decide
    while Home Assistant starts; VT's helper came up "off" for 0.1 s until VT set it on again,
    and "gives no heat" went on, ``vt_not_calling``, for that moment. While a start's blockers
    alone stand, the last value holds whatever control decides — unknown if none."""
    for mode, reasons in (
        (ControlMode.IDLE, (Reason.NO_DEMAND,)),
        (ControlMode.HEATING, (Reason.DEMAND,)),
        (ControlMode.FALLBACK, ()),
        (ControlMode.NOT_ALLOWED, (Reason.PRECONDITION,)),
    ):
        held = no_heat(mode, reasons, previous, starting=True, rooms_calling=True)
        assert held == previous, mode
        assert no_heat(mode, reasons, previous, starting=True, rooms_calling=False) == previous


def test_a_start_still_tells_a_fault_and_a_hand_back() -> None:
    """F30, negative: a start's blockers do not hide what is its own — the boiler's fault, a
    hand-back — and once they are gone VT not calling is told again."""
    fault = no_heat(ControlMode.BOILER_FAULT, (), GIVEN, starting=True, rooms_calling=True)
    assert fault == on(NoHeatReason.BOILER_FAULT)
    back = no_heat(ControlMode.HANDED_BACK, (), GIVEN, starting=True, rooms_calling=True)
    assert back == on(NoHeatReason.HANDED_BACK)
    after = no_heat(ControlMode.IDLE, (Reason.NO_DEMAND,), GIVEN, rooms_calling=True)
    assert after == on(NoHeatReason.VT_NOT_CALLING)


def test_vt_activation_delay_is_no_cut() -> None:
    """I21.3 (the owner's decision of 2026-12-08): VT's activation delay is part of every start,
    as a valve head's own opening time, which a zone algorithm learns as dead time — not a cut.
    SmartPI 1.0 notes each "on" it sees in a log and starts no calibration pulse in hours that
    held one on either of the two days before (``pulse_timing.py``, ``cut_expected``), so a delay
    shown as a cut at each night start would keep every calibration from starting. Off during
    the delay, with a room calling or not, whatever it showed before. Negative: the delay does not
    hide a fault, a hand-back or another controller, nor VT not calling once the delay is over."""
    delay = (Reason.NO_DEMAND, Reason.ACTIVATION_DELAY)
    for previous in (GIVEN, ON_BEFORE, NO_HEAT_UNKNOWN):
        assert no_heat(ControlMode.IDLE, delay, previous, rooms_calling=True) == GIVEN
        assert no_heat(ControlMode.IDLE, delay, previous) == GIVEN
    assert no_heat(ControlMode.BOILER_FAULT, delay, GIVEN, rooms_calling=True) == on(
        NoHeatReason.BOILER_FAULT
    )
    assert no_heat(ControlMode.HANDED_BACK, delay, GIVEN, rooms_calling=True) == on(
        NoHeatReason.HANDED_BACK
    )
    assert no_heat(ControlMode.IDLE, delay, GIVEN, writes_stopped=True) == on(
        NoHeatReason.HANDED_BACK
    )
    assert no_heat(ControlMode.IDLE, (Reason.NO_DEMAND,), GIVEN, rooms_calling=True) == on(
        NoHeatReason.VT_NOT_CALLING
    )
    assert "activation_delay" not in {reason.value for reason in NoHeatReason}


def test_writes_stopped_cannot_vouch_for_heat() -> None:
    """Another controller has the boiler: whatever control would decide, the plugin cannot vouch
    for heat."""
    assert no_heat(ControlMode.HEATING, (Reason.DEMAND,), GIVEN, writes_stopped=True) == on(
        NoHeatReason.HANDED_BACK
    )


def test_every_mode_gives_a_no_heat_value() -> None:
    """Every mode is mapped; only "switched off" and waiting for data with nothing before are
    unknown."""
    for mode in ControlMode:
        found = no_heat(mode, (), NO_HEAT_UNKNOWN)
        unknown = mode in (ControlMode.DISABLED, ControlMode.WAITING_DATA)
        assert (found.on is None) is unknown, mode
        assert (found.reason is None) is (found.on is not True), mode


# --- W33: the outdoor cut-off (the owner's decisions of 2026-12-18) -----------------------------
# The enum members are read inside the tests, so a missing one fails only these.


def test_the_cutoff_has_its_reasons() -> None:
    assert CallReason("outdoor_cutoff") is CallReason.OUTDOOR_CUTOFF
    assert NoHeatReason("outdoor_cutoff") is NoHeatReason.OUTDOOR_CUTOFF


@pytest.mark.parametrize("calling", [1, 3])
def test_the_call_while_the_cutoff_holds_and_vts_helper_is_on(calling: int) -> None:
    """The boiler is not called, and the reason is the cut-off's — whether one room or many call."""
    result = boiler_call(ControlMode.IDLE, (Reason.OUTDOOR_CUTOFF,), calling)
    assert result == BoilerCall(False, CallReason.OUTDOOR_CUTOFF)


def test_the_cutoff_reason_comes_after_the_boiler_fault() -> None:
    """A fault first: the boiler's own, even if the cut-off's reason were listed."""
    result = boiler_call(ControlMode.BOILER_FAULT, (Reason.BOILER_FAULT, Reason.OUTDOOR_CUTOFF), 1)
    assert result == BoilerCall(False, CallReason.BOILER_FAULT)


def test_the_call_with_vts_helper_off_is_as_today_while_the_cutoff_holds() -> None:
    """The cut-off adds no reason there: ``activation_delay`` while VT waits, ``below_threshold``
    while rooms call, ``no_demand`` while nothing does."""
    delay = (Reason.NO_DEMAND, Reason.ACTIVATION_DELAY)
    assert boiler_call(ControlMode.IDLE, delay, 2) == BoilerCall(False, CallReason.ACTIVATION_DELAY)
    assert boiler_call(ControlMode.IDLE, (Reason.NO_DEMAND,), 2) == BoilerCall(
        False, CallReason.BELOW_THRESHOLD
    )
    assert boiler_call(ControlMode.IDLE, (Reason.NO_DEMAND,), 0) == BoilerCall(
        False, CallReason.NO_DEMAND
    )


def test_a_circuit_asking_under_the_cutoff_is_a_call() -> None:
    """The circuit run by other automation still heats: called, as today."""
    assert boiler_call(ControlMode.HEATING, (Reason.CIRCUIT_ASKS,), 2) == CALLED


@pytest.mark.parametrize(
    "mode", [ControlMode.DISABLED, ControlMode.NOT_ALLOWED, ControlMode.HANDED_BACK]
)
def test_the_cutoff_reason_does_not_make_a_boiler_not_controlled_a_call(mode: ControlMode) -> None:
    """Not controlling stays "not controlling": a stray cut-off reason changes nothing."""
    assert boiler_call(mode, (Reason.OUTDOOR_CUTOFF,), 1) == NOT_CONTROLLING


@pytest.mark.parametrize("rooms_calling", [True, None])
def test_no_heat_is_on_with_the_cutoff_reason_while_vt_calls_and_the_cutoff_holds(
    rooms_calling: bool | None,
) -> None:
    """SmartPI's "heating unavailable" counts no power: on, ``outdoor_cutoff``."""
    result = no_heat(ControlMode.IDLE, (Reason.OUTDOOR_CUTOFF,), GIVEN, rooms_calling=rooms_calling)
    assert result == on(NoHeatReason.OUTDOOR_CUTOFF)


def test_no_heat_is_off_while_no_room_calls_whatever_the_cutoff_does() -> None:
    """I13.1: no room is withheld heat while none calls."""
    result = no_heat(ControlMode.IDLE, (Reason.OUTDOOR_CUTOFF,), ON_BEFORE, rooms_calling=False)
    assert result == GIVEN


def test_no_heat_with_vts_helper_off_is_as_today_while_the_cutoff_holds() -> None:
    """``vt_not_calling`` where VT's helper is off; the delay is no cut."""
    assert no_heat(ControlMode.IDLE, (Reason.NO_DEMAND,), GIVEN, rooms_calling=True) == on(
        NoHeatReason.VT_NOT_CALLING
    )
    delay = (Reason.NO_DEMAND, Reason.ACTIVATION_DELAY)
    assert no_heat(ControlMode.IDLE, delay, ON_BEFORE, rooms_calling=True) == GIVEN


def test_a_circuit_asking_under_the_cutoff_gives_heat() -> None:
    assert no_heat(ControlMode.HEATING, (Reason.CIRCUIT_ASKS,), ON_BEFORE) == GIVEN


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        (ControlMode.BOILER_FAULT, on(NoHeatReason.BOILER_FAULT)),
        (ControlMode.HANDED_BACK, on(NoHeatReason.HANDED_BACK)),
        (ControlMode.DISABLED, NO_HEAT_UNKNOWN),
    ],
)
def test_the_cutoff_reason_never_hides_a_fault_a_hand_back_or_control_off(
    mode: ControlMode, expected: NoHeat
) -> None:
    result = no_heat(mode, (Reason.OUTDOOR_CUTOFF,), GIVEN, rooms_calling=True)
    assert result == expected


def test_waiting_for_data_keeps_the_last_value_under_the_cutoff_too() -> None:
    last = on(NoHeatReason.OUTDOOR_CUTOFF)
    assert no_heat(ControlMode.WAITING_DATA, (Reason.ZONES_RECOGNITION,), last) == last


# --- W46: heating held for the hold of VT's "off" says ``vt_off_held`` -------------------------
# The new reason is read inside each test, so that a missing name fails these tests only.


def _held() -> Reason:
    return Reason("vt_off_held")


@pytest.mark.parametrize("calling", [0, 1, 3], ids=["no_room", "one_room", "rooms"])
@pytest.mark.parametrize(
    ("mode", "others"),
    [
        (ControlMode.HEATING, (Reason.OUTDOOR_SENSOR,)),
        (ControlMode.FALLBACK, (Reason.OUTDOOR_UNKNOWN,)),
    ],
    ids=["heating", "fallback"],
)
def test_heating_held_for_vts_off_is_called_whatever_the_rooms_say(
    mode: ControlMode, others: tuple[Reason, ...], calling: int
) -> None:
    """W46: the Heat call follows the mode, never the reason: called, no call reason."""
    assert boiler_call(mode, (*others, _held()), calling) == CALLED


@pytest.mark.parametrize("mode", [ControlMode.HEATING, ControlMode.FALLBACK])
def test_the_hold_of_off_is_called_as_demand_is(mode: ControlMode) -> None:
    held = boiler_call(mode, (Reason.OUTDOOR_SENSOR, _held()), 0)
    demand = boiler_call(mode, (Reason.OUTDOOR_SENSOR, Reason.DEMAND), 0)
    assert held == demand == CALLED


@pytest.mark.parametrize(
    ("hot_water", "expected"),
    [(False, GIVEN), (None, GIVEN), (True, on(NoHeatReason.HOT_WATER))],
    ids=["no_hot_water", "hot_water_unknown", "hot_water"],
)
@pytest.mark.parametrize("mode", [ControlMode.HEATING, ControlMode.FALLBACK])
def test_no_heat_with_the_hold_of_off_is_as_with_demand(
    mode: ControlMode, hot_water: bool | None, expected: NoHeat
) -> None:
    """Heat is given while heating is held for VT's "off"; hot water takes it, as with demand."""
    held = no_heat(mode, (Reason.OUTDOOR_SENSOR, _held()), NO_HEAT_UNKNOWN, hot_water=hot_water)
    demand = no_heat(
        mode, (Reason.OUTDOOR_SENSOR, Reason.DEMAND), NO_HEAT_UNKNOWN, hot_water=hot_water
    )
    assert held == demand == expected


def test_no_room_calling_gives_no_missing_heat_with_the_hold_of_off() -> None:
    """The hold runs with no room calling: no room is withheld any heat — off, as I13.1 has it,
    hot water included."""
    for hot_water in (False, True, None):
        result = no_heat(
            ControlMode.HEATING, (_held(),), ON_BEFORE, hot_water=hot_water, rooms_calling=False
        )
        assert result == GIVEN, hot_water


@pytest.mark.parametrize(
    "mode",
    [
        ControlMode.IDLE,
        ControlMode.BOILER_FAULT,
        ControlMode.DISABLED,
        ControlMode.HANDED_BACK,
        ControlMode.WAITING_DATA,
    ],
)
def test_the_hold_reason_in_another_mode_never_makes_a_call(mode: ControlMode) -> None:
    """Mixed-up input: ``vt_off_held`` beside a mode that does not heat — the mode decides; the
    reason alone calls nothing."""
    assert boiler_call(mode, (_held(),), 0).called is not True


# --- W64: the boiler's own pauses (``plan-w64-boiler-pause.md``, R1, R3, R4, R6) -----------------
# ``no_heat(…, pause, pause_waited)``: control's rule says R1 holds (``pause``) and has held for
# 60 s (``pause_waited``). The reason is named by its text where a module-level value needs it,
# so that a member not there yet fails the tests that look for it, not the whole file.

PAUSE_ON = NoHeat(True, "boiler_pause")  # type: ignore[arg-type]
HEATS = [
    (ControlMode.HEATING, (Reason.DEMAND,)),
    (ControlMode.FALLBACK, (Reason.OUTDOOR_UNKNOWN, Reason.DEMAND)),
]
HEATS_IDS = ["heating", "fallback"]


def test_the_pause_has_its_reason() -> None:
    """The new reason is ``boiler_pause``."""
    assert NoHeatReason("boiler_pause") is NoHeatReason.BOILER_PAUSE


@pytest.mark.parametrize(("mode", "reasons"), HEATS, ids=HEATS_IDS)
@pytest.mark.parametrize("previous", [GIVEN, NO_HEAT_UNKNOWN], ids=["off_before", "unknown"])
def test_a_pause_that_waited_is_on_with_its_reason(
    mode: ControlMode, reasons: tuple[Reason, ...], previous: NoHeat
) -> None:
    """R1, R6: control heats, a room is known to call, the pause held and waited 60 s: on."""
    result = no_heat(
        mode, reasons, previous, rooms_calling=True, hot_water=False, pause=True, pause_waited=True
    )
    assert result == PAUSE_ON


@pytest.mark.parametrize(("mode", "reasons"), HEATS, ids=HEATS_IDS)
@pytest.mark.parametrize("previous", [GIVEN, NO_HEAT_UNKNOWN], ids=["off_before", "unknown"])
@pytest.mark.parametrize("hot_water", [None, False])
def test_a_pause_that_has_not_waited_is_off_where_the_sensor_was_off(
    mode: ControlMode, reasons: tuple[Reason, ...], previous: NoHeat, hot_water: bool | None
) -> None:
    """R2: the first 60 s of the pause are "off" where the sensor was off before."""
    result = no_heat(
        mode,
        reasons,
        previous,
        rooms_calling=True,
        hot_water=hot_water,
        pause=True,
        pause_waited=False,
    )
    assert result == GIVEN


@pytest.mark.parametrize(("mode", "reasons"), HEATS, ids=HEATS_IDS)
@pytest.mark.parametrize("before", list(NoHeatReason))
@pytest.mark.parametrize("waited", [True, False])
def test_a_gap_is_told_as_one_the_pause_keeps_the_sensor_on_whatever_it_said(
    mode: ControlMode, reasons: tuple[Reason, ...], before: NoHeatReason, waited: bool
) -> None:
    """R3: where the sensor is already on, for whatever reason, and the pause holds, it stays on
    and only its reason changes — waited 60 s or not."""
    result = no_heat(
        mode,
        reasons,
        NoHeat(True, before),
        rooms_calling=True,
        pause=True,
        pause_waited=waited,
    )
    assert result == PAUSE_ON


@pytest.mark.parametrize(("mode", "reasons"), HEATS, ids=HEATS_IDS)
@pytest.mark.parametrize("before", [None, *NoHeatReason])
@pytest.mark.parametrize("waited", [True, False])
def test_no_pause_ends_it_whatever_the_sensor_said(
    mode: ControlMode, reasons: tuple[Reason, ...], before: NoHeatReason | None, waited: bool
) -> None:
    """R4, R5: the pause does not hold (the flame or the pump on or not known, the pump not
    believed): off — also where the sensor was on, the pause itself included. ``pause_waited``
    alone changes nothing."""
    previous = NO_HEAT_UNKNOWN if before is None else NoHeat(True, before)
    result = no_heat(mode, reasons, previous, rooms_calling=True, pause=False, pause_waited=waited)
    assert result == GIVEN


@pytest.mark.parametrize(("mode", "reasons"), HEATS, ids=HEATS_IDS)
@pytest.mark.parametrize("rooms_calling", [False, None])
@pytest.mark.parametrize("previous", [GIVEN, PAUSE_ON, on(NoHeatReason.VT_NOT_CALLING)])
def test_a_pause_with_no_room_known_to_call_is_off(
    mode: ControlMode,
    reasons: tuple[Reason, ...],
    rooms_calling: bool | None,
    previous: NoHeat,
) -> None:
    """R1, R4, I13.1: no room calling is off whatever the boiler does; a room not known is not
    "calling" — off, not a pause."""
    result = no_heat(
        mode, reasons, previous, rooms_calling=rooms_calling, pause=True, pause_waited=True
    )
    assert result == GIVEN


@pytest.mark.parametrize(("mode", "reasons"), HEATS, ids=HEATS_IDS)
@pytest.mark.parametrize("waited", [True, False])
def test_hot_water_with_priority_comes_before_the_pause(
    mode: ControlMode, reasons: tuple[Reason, ...], waited: bool
) -> None:
    """R6: hot water takes the rooms' heat: ``hot_water``, not the pause."""
    result = no_heat(
        mode,
        reasons,
        PAUSE_ON,
        hot_water=True,
        rooms_calling=True,
        pause=True,
        pause_waited=waited,
    )
    assert result == on(NoHeatReason.HOT_WATER)


@pytest.mark.parametrize("previous", [GIVEN, PAUSE_ON, on(NoHeatReason.HOT_WATER)])
@pytest.mark.parametrize("waited", [True, False])
def test_the_pause_never_hides_what_stands_above_it(previous: NoHeat, waited: bool) -> None:
    """R6: the order — control off, waiting for data, no room calling, handed back, the boiler's
    fault, hot water; then the pause. Each of those wins over it, with the pause flags set."""
    flags = {"pause": True, "pause_waited": waited}
    assert no_heat(ControlMode.DISABLED, (), previous, rooms_calling=True, **flags) == (
        NO_HEAT_UNKNOWN
    )
    assert (
        no_heat(ControlMode.WAITING_DATA, (Reason.BOILER_LINK_STALE,), previous, **flags)
        == previous
    )
    assert no_heat(ControlMode.HANDED_BACK, (), previous, rooms_calling=True, **flags) == on(
        NoHeatReason.HANDED_BACK
    )
    assert no_heat(
        ControlMode.NOT_ALLOWED, (Reason.PRECONDITION,), previous, rooms_calling=True, **flags
    ) == on(NoHeatReason.HANDED_BACK)
    assert no_heat(ControlMode.BOILER_FAULT, (), previous, rooms_calling=True, **flags) == on(
        NoHeatReason.BOILER_FAULT
    )
    assert no_heat(
        ControlMode.HEATING,
        (Reason.DEMAND,),
        previous,
        rooms_calling=True,
        writes_stopped=True,
        **flags,
    ) == on(NoHeatReason.HANDED_BACK)
    for reason in (Reason.ZONES_UNKNOWN, Reason.VT_DECISION_UNKNOWN):
        assert no_heat(ControlMode.HEATING, (reason,), previous, rooms_calling=True, **flags) == on(
            NoHeatReason.HANDED_BACK
        )
    assert no_heat(ControlMode.HEATING, (), previous, rooms_calling=False, **flags) == GIVEN


@pytest.mark.parametrize("previous", [GIVEN, PAUSE_ON, NO_HEAT_UNKNOWN])
def test_a_start_keeps_the_last_value_a_pause_included(previous: NoHeat) -> None:
    """R6, I12.16: while the only blockers are a start's, the last value stands, whatever the
    pause flags say."""
    for mode, reasons in HEATS:
        result = no_heat(
            mode,
            reasons,
            previous,
            starting=True,
            rooms_calling=True,
            pause=True,
            pause_waited=True,
        )
        assert result == previous


@pytest.mark.parametrize("waited", [True, False])
def test_the_pause_never_hides_vt_not_calling_the_cutoff_or_the_delay(waited: bool) -> None:
    """R6: the controller does not heat then (VT's call, the cut-off, its delay): whatever the
    pause flags say — a stale one, a bug — the sensor says its own reason, as before."""
    flags = {"pause": True, "pause_waited": waited, "rooms_calling": True}
    assert no_heat(ControlMode.IDLE, (Reason.NO_DEMAND,), PAUSE_ON, **flags) == on(
        NoHeatReason.VT_NOT_CALLING
    )
    assert no_heat(ControlMode.IDLE, (Reason.OUTDOOR_CUTOFF,), PAUSE_ON, **flags) == on(
        NoHeatReason.OUTDOOR_CUTOFF
    )
    delay = (Reason.NO_DEMAND, Reason.ACTIVATION_DELAY)
    assert no_heat(ControlMode.IDLE, delay, PAUSE_ON, **flags) == GIVEN


def test_every_mode_and_reason_gives_the_pause_only_where_control_heats() -> None:
    """R6, as a sweep: over every mode, a few reasons, hot water in its three states and the last
    values, the pause flags change the answer only where control heats, no hot water takes the
    rooms' heat, a room is known to call — and then it is the pause or "off", nothing else."""
    previous_values = [NO_HEAT_UNKNOWN, GIVEN, PAUSE_ON, *(on(r) for r in NoHeatReason)]
    reason_sets: list[tuple[Reason, ...]] = [
        (),
        (Reason.DEMAND,),
        (Reason.NO_DEMAND,),
        (Reason.OUTDOOR_CUTOFF,),
        (Reason.NO_DEMAND, Reason.ACTIVATION_DELAY),
        (Reason.ZONES_UNKNOWN,),
        (Reason.ZONES_RECOGNITION,),
        (Reason.BOILER_LINK_STALE,),
    ]
    for mode in ControlMode:
        for reasons in reason_sets:
            for previous in previous_values:
                for hot_water in (None, False, True):
                    for rooms in (None, False, True):
                        for starting in (False, True):
                            base = no_heat(
                                mode,
                                reasons,
                                previous,
                                hot_water=hot_water,
                                rooms_calling=rooms,
                                starting=starting,
                            )
                            for waited in (False, True):
                                found = no_heat(
                                    mode,
                                    reasons,
                                    previous,
                                    hot_water=hot_water,
                                    rooms_calling=rooms,
                                    starting=starting,
                                    pause=True,
                                    pause_waited=waited,
                                )
                                key = (mode, reasons, previous, hot_water, rooms, starting, waited)
                                if found != base:
                                    assert mode in (ControlMode.HEATING, ControlMode.FALLBACK), key
                                    assert rooms is True, key
                                    assert hot_water is not True, key
                                    assert not starting, key
                                    assert found == PAUSE_ON, key
                                    assert base == GIVEN, key
                                if found.reason == "boiler_pause" and previous != PAUSE_ON:
                                    assert found != base, key


def test_the_pause_flags_off_change_nothing() -> None:
    """The defaults: with no pause given, ``no_heat`` is what it was — the switch off hands it
    nothing."""
    for mode in ControlMode:
        for previous in (NO_HEAT_UNKNOWN, GIVEN, PAUSE_ON):
            plain = no_heat(mode, (Reason.DEMAND,), previous, rooms_calling=True)
            off = no_heat(
                mode,
                (Reason.DEMAND,),
                previous,
                rooms_calling=True,
                pause=False,
                pause_waited=False,
            )
            assert plain == off
            waited_alone = no_heat(
                mode, (Reason.DEMAND,), previous, rooms_calling=True, pause_waited=True
            )
            assert waited_alone == plain
