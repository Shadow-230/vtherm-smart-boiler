"""Each heating start by its trigger (I16.4, the owner's decision 5 of 2026-12-01): VT called the
boiler, the burner restarted while VT kept calling, or hot water ran just before; the trigger that
dominates names the likely cause — VT's set-up where short calls from one or two rooms dominate,
the boiler's lowest output or the water where the burner's own restarts do, hot water — and the
why kept when the frequent-starts warning or alarm comes on."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.alarms import HOUR, SUSTAINED_S, Level
from custom_components.vtherm_smart_boiler.core.controller import VT_OFF_HOLD_S
from custom_components.vtherm_smart_boiler.core.cycles import Burn, BurnKind, ClassifiedBurn
from custom_components.vtherm_smart_boiler.core.history import History, ZoneSeries
from custom_components.vtherm_smart_boiler.core.metrics import DEFAULT_SHORT_BURN_S
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.starts import (
    DOMINANT_SHARE,
    FEW_ROOMS,
    LINK_MARGIN_S,
    LINK_S,
    BoilerLoad,
    Cause,
    RoomAtCall,
    Start,
    StartSplit,
    Trigger,
    VtSetup,
    alarm_window,
    classify_starts,
    link_window,
    look_at_starts,
    split_starts,
    starts_cause,
    starts_why,
)
from custom_components.vtherm_smart_boiler.core.why import Fact, Unit
from custom_components.vtherm_smart_boiler.core.zone_call import (
    CallAnswer,
    VtThresholds,
    ZoneLoad,
    zone_call,
)

MIN = 60.0
T0 = 1_000_000.0  # the history's first moment
NOW = T0 + 4 * HOUR


def burn(start: float, end: float, kind: BurnKind = BurnKind.CH) -> ClassifiedBurn:
    return ClassifiedBurn(Burn(start, end, True, True), kind, 1.0)


def flags(*samples: tuple[float, bool | None]) -> Series[bool]:
    return Series([(T0, False), *samples])


def room(zone_id: str, *samples: tuple[float, bool, float]) -> ZoneSeries:
    """A room on a relay (TPI): its "calling" flag and its duty, from ``T0`` not calling."""
    zone = ZoneSeries(zone_id)
    zone.calling.append(T0, False)
    zone.on_percent.append(T0, 0.0)
    for t, calling, duty in samples:
        zone.calling.append(t, calling)
        zone.on_percent.append(t, duty)
    return zone


def house(
    called: Series[bool] | None = None,
    zones: tuple[ZoneSeries, ...] = (),
    dhw: Series[bool] | None = None,
    **numbers: Series[float],
) -> History:
    history = History()
    if called is not None:
        history.vt_called = called
    for zone in zones:
        history.zones[zone.zone_id] = zone
    if dhw is not None:
        history.signals[Signal.DHW_ACTIVE] = dhw
    for name, series in numbers.items():
        history.signals[Signal(name)] = series
    return history


def only(history: History, burns: list[ClassifiedBurn], link_s: float = LINK_S) -> Start:
    """The last heating start's trigger."""
    found = classify_starts(history, burns, T0, NOW, link_s)
    return found[-1]


# --- the windows ------------------------------------------------------------------------------


def test_the_windows_are_the_plugins_own() -> None:
    """ "Shortly before" and "right after": 5 min — a boiler's anti-cycling time of 3 min (most
    makers, the frequent-starts alarm's own figure) and 2 min for the control's write and the
    ignition; with the boiler's own anti-cycling time given, that time and the same 2 min, never
    under 5 min. One or two rooms are "few"; a trigger dominates with more than half the starts."""
    assert (LINK_S, LINK_MARGIN_S, FEW_ROOMS, DOMINANT_SHARE) == (5 * MIN, 2 * MIN, 2, 0.5)
    assert link_window(None) == LINK_S
    assert link_window(3.0) == LINK_S
    assert link_window(7.0) == 9 * MIN
    assert link_window(20.0) == 22 * MIN
    assert link_window(-1.0) == LINK_S


def test_the_alarms_windows() -> None:
    """The alarm judges the last hour; the warning the last 3 h."""
    assert alarm_window(Level.ALARM) == HOUR
    assert alarm_window(Level.WARNING) == SUSTAINED_S
    assert alarm_window(None) is None


# --- each trigger -----------------------------------------------------------------------------


def test_vt_called_shortly_before_the_flame() -> None:
    """VT's helper on a minute before the flame, no burn between: VT called. Kept: when, how long
    the call lasted, and the room calling as it came with its duty."""
    t = T0 + HOUR
    history = house(
        flags((t - MIN, True), (t + 5 * MIN, False)),
        (room("climate.office", (t - MIN, True, 0.3), (t + 2 * MIN, False, 0.3)),),
    )
    found = only(history, [burn(t, t + 4 * MIN)])
    assert found.trigger is Trigger.CALL
    assert (found.at, found.call_at, found.call_s) == (t, t - MIN, 6 * MIN)
    assert found.rooms == (RoomAtCall("climate.office", 0.3),)
    assert found.demand == pytest.approx(0.3)


def test_a_room_calling_between_the_call_and_the_flame_counts() -> None:
    """A TPI room's relay pulses: it may be off again at the flame — calling at any moment from
    the call to the flame, it took part. A room calling only after the flame did not."""
    t = T0 + HOUR
    history = house(
        flags((t - 2 * MIN, True), (t + 3 * MIN, False)),
        (
            room("climate.a", (t - 2 * MIN, True, 0.1), (t - MIN, False, 0.1)),
            room("climate.b", (t + MIN, True, 0.5)),
        ),
    )
    found = only(history, [burn(t, t + 3 * MIN)])
    assert found.trigger is Trigger.CALL
    assert [r.zone_id for r in found.rooms] == ["climate.a"]


def test_a_call_long_before_its_first_flame_is_not_told() -> None:
    """The helper on 10 min before the flame with no burn between: the boiler waited for its own
    reason (its anti-cycling time, its water still warm) — not told; with the boiler's own 20-min
    anti-cycling time given, the window reaches it."""
    t = T0 + HOUR
    history = house(flags((t - 10 * MIN, True), (t + 10 * MIN, False)))
    burns = [burn(T0 + 10 * MIN, T0 + 20 * MIN), burn(t, t + 5 * MIN)]
    assert only(history, burns).trigger is Trigger.UNKNOWN
    assert only(history, burns, link_window(20.0)).trigger is Trigger.CALL


@pytest.mark.parametrize(
    ("delay_s", "before_s", "trigger"),
    [
        (120.0, 120.0 + 4 * MIN, Trigger.CALL),  # within the delay and the window
        (120.0, 120.0 + 6 * MIN, Trigger.UNKNOWN),  # earlier than both
        (300.0, 300.0 + 4 * MIN, Trigger.CALL),
        (300.0, 300.0 + 6 * MIN, Trigger.UNKNOWN),
        (None, 4 * MIN, Trigger.CALL),  # the delay unknown: the window alone
        (None, 120.0 + 4 * MIN, Trigger.UNKNOWN),
    ],
)
def test_vts_activation_delay_widens_the_rooms_call(
    delay_s: float | None, before_s: float, trigger: Trigger
) -> None:
    """VT waits its activation delay between the rooms reaching its threshold and its command
    (VT 10.6.5 ``feature_central_boiler_manager.py`` 255-256): where the rooms' call stands in
    for VT's helper, "shortly before" is that delay and the window; a call earlier than both,
    with no burn between, stays not told."""
    t = T0 + HOUR
    history = house(None, (room("climate.bath", (t - before_s, True, 0.6)),))
    burns = [burn(T0 + MIN, T0 + 5 * MIN), burn(t, t + 3 * MIN)]
    found = classify_starts(history, burns, T0, NOW, LINK_S, delay_s=delay_s)
    assert found[-1].trigger is trigger


def test_vts_helper_comes_on_after_its_delay() -> None:
    """VT's helper is VT's command, switched once its delay is over: a helper's call is judged by
    the window alone, whatever the delay."""
    t = T0 + HOUR
    history = house(flags((t - (120.0 + 4 * MIN), True)))
    burns = [burn(T0 + MIN, T0 + 5 * MIN), burn(t, t + 3 * MIN)]
    found = classify_starts(history, burns, T0, NOW, LINK_S, delay_s=120.0)
    assert found[-1].trigger is Trigger.UNKNOWN


def test_the_burner_restarting_while_vt_keeps_calling() -> None:
    """VT calls from 06:00; the first burn is VT's call, the second — after a 4-min pause with VT
    still calling — the burner's own restart. Kept: the pause, the flow over its setpoint and the
    modulation as the burn before stopped."""
    c = T0 + HOUR
    history = house(
        flags((c, True)),
        flow=Series([(T0, 40.0), (c + 4 * MIN, 52.5), (c + 6 * MIN, 47.0)]),
        ch_setpoint=Series([(T0, 50.0)]),
        modulation=Series([(T0, 0.0), (c + MIN, 30.0), (c + 3 * MIN, 0.0), (c + 6 * MIN, 0.0)]),
    )
    burns = [burn(c + MIN, c + 5 * MIN), burn(c + 9 * MIN, c + 12 * MIN)]
    first, second = classify_starts(history, burns, T0, NOW)
    assert first.trigger is Trigger.CALL
    assert second.trigger is Trigger.RESTART
    assert second.pause_s == 4 * MIN
    assert second.flow_over_k == pytest.approx(2.5)
    assert second.modulation == 0.0


def test_the_start_after_an_interface_restart_is_that_restart() -> None:
    """I22.19: VT calls all along; the gateway restarts 5 min into a burn — the flame out as its
    indicator shows it — and the burner lights again 40 s later, once control's commands went
    out again: the interface's restart, not the burner's own. Kept: the pause. Home Assistant's
    restart is not looked at here."""
    c = T0 + HOUR
    history = house(flags((c, True)))
    burns = [burn(c + MIN, c + 6 * MIN), burn(c + 6 * MIN + 40, c + 20 * MIN)]
    assert classify_starts(history, burns, T0, NOW)[-1].trigger is Trigger.RESTART
    history.interface_restarts = (c + 6 * MIN + 28,)
    first, second = classify_starts(history, burns, T0, NOW)
    assert first.trigger is Trigger.CALL
    assert second.trigger is Trigger.INTERFACE_RESTART
    assert second.pause_s == 40.0
    assert (second.flow_over_k, second.modulation, second.call_at) == (None, None, None)


@pytest.mark.parametrize(
    ("shown_at", "trigger"),
    [
        (5 * MIN, Trigger.INTERFACE_RESTART),  # the flame out 1 min after it: reported late
        (4 * MIN, Trigger.RESTART),  # 2 min before the flame went out: not the restart's
        (11 * MIN, Trigger.INTERFACE_RESTART),  # 5 min after: the device's own restart
        (11 * MIN + 1, Trigger.RESTART),  # later: the burner's own
    ],
)
def test_only_a_restart_around_the_flame_off_made_the_start(
    shown_at: float, trigger: Trigger
) -> None:
    c = T0 + HOUR
    history = house(flags((c, True)))
    history.interface_restarts = (c + shown_at,)
    burns = [burn(c + MIN, c + 6 * MIN), burn(c + 12 * MIN, c + 20 * MIN)]
    assert classify_starts(history, burns, T0, NOW)[-1].trigger is trigger


def test_a_call_that_came_after_the_restarts_stop_is_vts() -> None:
    """The interface's restart stopped the burn as the rooms were satisfied; VT called again an
    hour later: that start is VT's call, the restart made only the stop."""
    c = T0 + HOUR
    history = house(flags((c, True), (c + 6 * MIN, False), (c + 66 * MIN, True)))
    history.interface_restarts = (c + 6 * MIN,)
    burns = [burn(c + MIN, c + 6 * MIN), burn(c + 67 * MIN, c + 80 * MIN)]
    assert classify_starts(history, burns, T0, NOW)[-1].trigger is Trigger.CALL


def test_a_restart_around_a_start_not_told_names_it() -> None:
    """With the call or hot water not known the start is not told — the interface's restart
    around its stop still names it; without a burn before, there is no stop to name."""
    c = T0 + HOUR
    burns = [burn(c + MIN, c + 6 * MIN), burn(c + 7 * MIN, c + 20 * MIN)]
    unknown = house()
    assert classify_starts(unknown, burns, T0, NOW)[-1].trigger is Trigger.UNKNOWN
    unknown.interface_restarts = (c + 6 * MIN,)
    assert classify_starts(unknown, burns, T0, NOW)[-1].trigger is Trigger.INTERFACE_RESTART
    alone = house()
    alone.interface_restarts = (c + MIN,)
    [first] = classify_starts(alone, [burn(c + MIN, c + 6 * MIN)], T0, NOW)
    assert first.trigger is Trigger.UNKNOWN


def held_off(
    off_s: float, control: str | None, relit_s: float
) -> tuple[History, list[ClassifiedBurn], float]:
    """VT calls from 06:00, the burner stops on its own 5 min in; VT's helper goes off 8 min in
    for ``off_s`` — at a TPI cycle's boundary — and the burner lights again ``relit_s`` after the
    off began. ``control``: control's state all along (``None``: none recorded). Also: when the
    first burn ended."""
    c = T0 + HOUR
    off = c + 8 * MIN
    history = house(flags((c, True), (off, False), (off + off_s, True)))
    if control is not None:
        history.control_state = Series([(T0, control)])
    burns = [burn(c + MIN, c + 5 * MIN), burn(off + relit_s, off + relit_s + 10 * MIN)]
    return history, burns, c + 5 * MIN


@pytest.mark.parametrize("relit_s", [50.0, 120.0], ids=["inside_the_off", "after_it"])
@pytest.mark.parametrize("control", ["heating", "fallback"])
def test_a_restart_through_an_off_control_bridged_is_the_burners(
    control: str, relit_s: float
) -> None:
    """I17.1 (the owner's decision of 2026-12-03): while control ran, VT's "off" shorter than the
    hold it gets (``VT_OFF_HOLD_S``) did not end the boiler's call — the boiler was never told to
    stop. A burner lighting again inside such an off, or right after it, is the burner's own
    restart, the pause counted from the burn before; not VT's call."""
    history, burns, stopped = held_off(90.0, control, relit_s)
    found = only(history, burns)
    assert found.trigger is Trigger.RESTART
    assert found.pause_s == pytest.approx(8 * MIN + relit_s - (stopped - T0 - HOUR))


@pytest.mark.parametrize(
    ("off_s", "control", "relit_s", "trigger"),
    [
        (90.0, None, 120.0, Trigger.CALL),  # no control recorded: every off counts, as before
        (90.0, "disabled", 120.0, Trigger.CALL),
        (90.0, "handed_back", 120.0, Trigger.CALL),
        (90.0, "idle", 120.0, Trigger.CALL),  # control did not heat: nothing held
        (90.0, None, 50.0, Trigger.UNKNOWN),  # inside the off: no call then
        (VT_OFF_HOLD_S, "heating", VT_OFF_HOLD_S + 30.0, Trigger.CALL),  # as long as the hold
    ],
    ids=["no_control", "disabled", "handed_back", "idle", "inside_no_control", "not_shorter"],
)
def test_an_off_control_did_not_bridge_breaks_the_call(
    off_s: float, control: str | None, relit_s: float, trigger: Trigger
) -> None:
    """Negative: where control was not running or did not heat, or the off lasted the hold or
    longer, VT's "off" ended the call — today's reading: a start after it is VT's call, one
    inside it not told."""
    history, burns, _stopped = held_off(off_s, control, relit_s)
    assert only(history, burns).trigger is trigger


def test_a_restart_after_a_hot_water_burn_keeps_no_heating_stop() -> None:
    """The burn before was hot water, well before: the restart's figures at that stop are not a
    heating stop's — not kept."""
    c = T0 + HOUR
    history = house(flags((c, True)), flow=Series([(T0, 60.0)]), ch_setpoint=Series([(T0, 45.0)]))
    burns = [burn(c + MIN, c + 5 * MIN, BurnKind.DHW), burn(c + 30 * MIN, c + 40 * MIN)]
    found = only(history, burns)
    assert found.trigger is Trigger.RESTART
    assert (found.flow_over_k, found.modulation) == (None, None)


def test_the_setpoint_read_back_stands_in_for_the_ch_setpoint() -> None:
    """Under control without a CH setpoint signal: the control's read-back is the setpoint."""
    c = T0 + HOUR
    history = house(flags((c, True)), flow=Series([(T0, 48.0)]))
    history.setpoint_read_back = Series([(T0, 45.0)])
    burns = [burn(c + MIN, c + 5 * MIN), burn(c + 9 * MIN, c + 12 * MIN)]
    assert only(history, burns).flow_over_k == pytest.approx(3.0)


def test_right_after_hot_water() -> None:
    """A tank charge ends 20 s before the heating start, VT calling all along: after hot water —
    from the hot-water signal, or from a burn found to heat hot water."""
    t = T0 + HOUR
    called = flags((T0 + 10 * MIN, True))
    signal = house(called, dhw=flags((t - 10 * MIN, True), (t - 20, False)))
    found = only(signal, [burn(t - 10 * MIN, t - 20, BurnKind.DHW), burn(t, t + 5 * MIN)])
    assert found.trigger is Trigger.HOT_WATER
    assert found.hot_water_at == t - 20
    inferred = house(called)
    found = only(inferred, [burn(t - 10 * MIN, t - 30, BurnKind.DHW), burn(t, t + 5 * MIN)])
    assert (found.trigger, found.hot_water_at) == (Trigger.HOT_WATER, t - 30)


def test_a_call_that_came_after_hot_water_ended_is_vts() -> None:
    """Hot water ended 4 min before the start, VT's helper came on 1 min before it: VT called."""
    t = T0 + HOUR
    history = house(flags((t - MIN, True)), dhw=flags((t - 9 * MIN, True), (t - 4 * MIN, False)))
    found = only(history, [burn(t - 9 * MIN, t - 4 * MIN, BurnKind.DHW), burn(t, t + 5 * MIN)])
    assert found.trigger is Trigger.CALL


def test_hot_water_long_before_is_no_trigger() -> None:
    t = T0 + HOUR
    history = house(
        flags((T0 + 10 * MIN, True)), dhw=flags((t - HOUR / 2, True), (t - 20 * MIN, False))
    )
    assert only(history, [burn(t, t + 5 * MIN)]).trigger is not Trigger.HOT_WATER


def test_the_rooms_stand_in_for_vts_helper() -> None:
    """Without VT's helper (monitoring only) the call is the rooms', as everywhere in the plugin
    (``History.zone_calling``): a room's call a minute before the flame is the call."""
    t = T0 + HOUR
    history = house(None, (room("climate.bath", (t - MIN, True, 0.6), (t + 4 * MIN, False, 0.6)),))
    found = only(history, [burn(t, t + 3 * MIN)])
    assert (found.trigger, found.call_s) == (Trigger.CALL, 5 * MIN)
    assert found.rooms == (RoomAtCall("climate.bath", 0.6),)


def test_a_start_without_a_call_or_with_the_call_unknown_is_not_told() -> None:
    t = T0 + HOUR
    unknown = house()
    assert only(unknown, [burn(t, t + 5 * MIN)]).trigger is Trigger.UNKNOWN
    off = house(flags())
    assert only(off, [burn(t, t + 5 * MIN)]).trigger is Trigger.UNKNOWN
    gap = house(Series([(T0, True), (t - 3 * MIN, None), (t - MIN, True)]))
    burns = [burn(T0 + MIN, T0 + 5 * MIN), burn(t, t + 5 * MIN)]
    assert only(gap, burns).trigger is Trigger.UNKNOWN  # not seen to come on, nor to hold


def test_only_heating_starts_seen_and_within_the_window_are_classed() -> None:
    t = T0 + HOUR
    history = house(flags((t - MIN, True)))
    hidden = ClassifiedBurn(Burn(t + HOUR, t + HOUR + MIN, False, True), BurnKind.CH, 1.0)
    burns = [
        burn(T0 - HOUR, T0 - HOUR + MIN),  # before the window
        burn(t, t + 5 * MIN),
        burn(t + 10 * MIN, t + 12 * MIN, BurnKind.DHW),
        burn(t + 20 * MIN, t + 22 * MIN, BurnKind.UNKNOWN),
        hidden,
    ]
    found = classify_starts(history, burns, T0, NOW)
    assert [s.at for s in found] == [t]


def test_a_call_still_on_has_no_length_yet() -> None:
    t = NOW - 2 * MIN
    history = house(flags((t - MIN, True)))
    found = only(history, [burn(t, t + MIN)])
    assert (found.trigger, found.call_s) == (Trigger.CALL, None)


# --- the split and the cause ------------------------------------------------------------------


def call(at: float, call_s: float | None, rooms: int) -> Start:
    found = tuple(RoomAtCall(f"climate.r{k}", 0.2) for k in range(rooms))
    return Start(at, Trigger.CALL, call_at=at - MIN, call_s=call_s, rooms=found)


def test_the_split_counts_each_trigger_and_the_short_calls_from_few_rooms() -> None:
    """A short call: shorter than the monitor's short burn (10 min — a start it makes cannot burn
    longer than the call), from one or two rooms; a call still on, one from three rooms, one from
    no known room and a long one are not."""
    starts = [
        call(T0, 4 * MIN, 1),
        call(T0 + 1, 9 * MIN, 2),
        call(T0 + 2, None, 1),
        call(T0 + 3, 4 * MIN, 3),
        call(T0 + 4, 4 * MIN, 0),
        call(T0 + 5, 11 * MIN, 1),
        Start(T0 + 6, Trigger.RESTART),
        Start(T0 + 7, Trigger.HOT_WATER),
        Start(T0 + 8, Trigger.UNKNOWN),
        Start(T0 + 9, Trigger.INTERFACE_RESTART, pause_s=40.0),
    ]
    split = split_starts(starts, DEFAULT_SHORT_BURN_S)
    assert split == StartSplit(
        call=6, restart=1, hot_water=1, unknown=1, short_calls=2, interface_restart=1
    )
    assert split.total == 10
    assert split + split == StartSplit(12, 2, 2, 2, 4, 2)


def test_the_split_kept_and_read_back() -> None:
    split = StartSplit(5, 2, 1, 0, 3, 1)
    assert split.to_dict() == {
        "call": 5,
        "restart": 2,
        "hot_water": 1,
        "unknown": 0,
        "short_calls": 3,
        "interface_restart": 1,
        "hold": 0,  # W61: the starts after Smart Boiler's own holds
        "pause": 0,  # W4: the starts after the least pause, last
    }
    assert StartSplit.from_dict(split.to_dict()) == split
    with pytest.raises((KeyError, TypeError, ValueError)):
        StartSplit.from_dict({"call": "many"})
    # I22.19: a split kept before the interface's restarts were counted reads them as none.
    older = {k: v for k, v in split.to_dict().items() if k != "interface_restart"}
    assert StartSplit.from_dict(older) == StartSplit(5, 2, 1, 0, 3)
    for wrong in ("many", None, [1]):
        with pytest.raises((TypeError, ValueError)):
            StartSplit.from_dict(split.to_dict() | {"interface_restart": wrong})


def test_short_calls_from_few_rooms_name_vts_set_up() -> None:
    """Most starts are VT's calls, most of those short from one or two rooms: VT's set-up."""
    assert starts_cause(StartSplit(call=8, restart=2, short_calls=5), None) is Cause.VT_SETUP


def test_vts_calls_that_are_not_mostly_short_from_few_rooms() -> None:
    assert starts_cause(StartSplit(call=8, restart=2, short_calls=4), None) is Cause.VT_CALLS


def test_the_burners_own_restarts_point_to_the_lowest_output_or_the_water() -> None:
    """Restarts dominate: the boiler's lowest output above the house's load now — the outdoor
    above the temperature from which the house needs less — or else the water above what the
    rooms take; with the load not known, both are named."""
    split = StartSplit(call=2, restart=7, hot_water=1)
    assert starts_cause(split, True) is Cause.BOILER_MINIMUM
    assert starts_cause(split, False) is Cause.WATER
    assert starts_cause(split, None) is Cause.RESTARTS


def test_the_interfaces_restarts_dominating_point_to_the_interface() -> None:
    """I22.19: most starts after the interface's restarts — a gateway restarting again and
    again: the interface, nothing in VT or the boiler; half is no majority."""
    split = StartSplit(call=2, restart=1, interface_restart=4)
    assert starts_cause(split, True) is Cause.INTERFACE_RESTARTS
    assert starts_cause(StartSplit(call=2, interface_restart=2), None) is Cause.MIXED


def test_hot_water_unknown_and_mixed() -> None:
    assert starts_cause(StartSplit(call=1, hot_water=4), None) is Cause.HOT_WATER
    assert starts_cause(StartSplit(call=1, unknown=4), None) is Cause.UNKNOWN
    assert starts_cause(StartSplit(call=2, restart=2, hot_water=1), None) is Cause.MIXED
    assert starts_cause(StartSplit(call=2, restart=2), None) is Cause.MIXED  # half is no majority
    assert starts_cause(StartSplit(), None) is None


def test_the_load_now_against_the_lowest_output() -> None:
    assert BoilerLoad(5.0, 8.0, 10.0).minimum_above_load is True
    assert BoilerLoad(5.0, 8.0, 8.0).minimum_above_load is False
    assert BoilerLoad(5.0, None, 10.0).minimum_above_load is None
    assert BoilerLoad(5.0, 8.0, None).minimum_above_load is None


def test_the_look_over_the_alarms_window() -> None:
    """The starts of the window only, split, with their cause."""
    starts = [call(NOW - 2 * HOUR, 4 * MIN, 1)] + [
        call(NOW - k * MIN, 4 * MIN, 1) for k in (50, 40, 30)
    ]
    look = look_at_starts(starts, NOW, HOUR, None)
    assert look.split == StartSplit(call=3, short_calls=3)
    assert look.cause is Cause.VT_SETUP
    assert [s.at for s in look.starts] == [NOW - 50 * MIN, NOW - 40 * MIN, NOW - 30 * MIN]
    assert look.window_s == HOUR


# --- the why ----------------------------------------------------------------------------------


def facts(found: tuple[Fact, ...]) -> dict[str, object]:
    return {fact.key: fact.value for fact in found}


OFFICE = ZoneLoad(
    "climate.office",
    known=True,
    devices=1,
    power_w=1500.0,
    staggered=True,
    cycle_s=300.0,
    min_on_s=10.0,
)
FLOOR = ZoneLoad(
    "climate.floor", known=True, devices=1, power_w=300.0, staggered=True, cycle_s=900.0
)
LIVING = ZoneLoad("climate.living", known=True, devices=2, power_w=2000.0, staggered=True)


def vt_setup(thresholds: VtThresholds, delay_s: float | None = 0.0) -> VtSetup:
    zones = (OFFICE, FLOOR, LIVING)
    return VtSetup(thresholds, delay_s, {z.zone_id: (z, zone_call(z, thresholds)) for z in zones})


NAMES = {"climate.office": "Office", "climate.floor": "Floor", "climate.living": "Living"}


def office_calls() -> list[Start]:
    office = (RoomAtCall("climate.office", 0.8),)
    with_living = (RoomAtCall("climate.office", 0.9), RoomAtCall("climate.living", 0.6))
    found = [
        Start(NOW - k * 5 * MIN, Trigger.CALL, NOW - k * 5 * MIN - 30, 3 * MIN, office)
        for k in range(1, 9)
    ]
    found.append(Start(NOW - 50 * MIN, Trigger.CALL, NOW - 51 * MIN, 4 * MIN, with_living))
    found.append(
        Start(NOW - 55 * MIN, Trigger.RESTART, pause_s=4 * MIN, flow_over_k=2.0, modulation=0.0)
    )
    return sorted(found, key=lambda s: s.at)


def test_the_why_names_vts_set_up_with_what_is_known_of_it() -> None:
    """Short calls from the office dominate: the why names VT's set-up — its thresholds as read
    (the power in watts), its activation delay — and each room in the calls, and each room that
    cannot call alone: how many calls it took part in, how many alone, its answer, its cycle and
    its minimal activation; every start of the window, with its trigger."""
    starts = office_calls()
    why = starts_why(
        starts, HOUR, setup=vt_setup(VtThresholds(2, 1000.0)), load=BoilerLoad(), names=NAMES
    )
    assert why is not None
    told = facts(why.facts)
    assert told["finding"] == Cause.VT_SETUP.value
    assert told["advice"] == Cause.VT_SETUP.value
    assert (told["window"], told["starts"]) == (HOUR, 10.0)
    assert (told["by_call"], told["by_restart"], told["by_hot_water"], told["by_unknown"]) == (
        9.0,
        1.0,
        0.0,
        0.0,
    )
    assert told["short_calls"] == 9.0
    assert (told["vt_devices"], told["vt_power"], told["vt_delay"]) == (2.0, 1000.0, 0.0)
    assert "min_power" not in told  # the restarts' figures only where they are the cause
    assert (told["rule_link"], told["rule_short_call"], told["rule_few_rooms"]) == (
        LINK_S,
        DEFAULT_SHORT_BURN_S,
        2.0,
    )
    assert told["rule_dominant"] == 50.0
    rows = {row.key: (row.label, facts(row.facts)) for row in why.rows}
    assert list(rows) == ["climate.office", "climate.living", "climate.floor"]
    label, office = rows["climate.office"]
    assert label == "Office"
    assert (office["calls"], office["alone"]) == (9.0, 8.0)
    assert office["demand"] == pytest.approx(100 * (8 * 0.8 + 0.9) / 9)
    assert (office["answer"], office["cycle"], office["min_on"]) == ("from", 300.0, 10.0)
    assert office["from"] == pytest.approx(100 * 1000 / 1500)
    _label, floor = rows["climate.floor"]
    assert (floor["calls"], floor["answer"]) == (0.0, CallAnswer.NEVER.value)
    assert floor["min_on"] is None  # not given: "—"
    assert len(why.starts) == 10
    first = facts(why.starts[0].facts)
    assert (first["at"], first["trigger"]) == (NOW - 55 * MIN, "restart")
    assert (first["pause"], first["flow_over"], first["modulation"]) == (4 * MIN, 2.0, 0.0)
    last = facts(why.starts[-1].facts)
    assert (last["trigger"], last["call"], last["rooms"], last["demand"]) == (
        "call",
        3 * MIN,
        1.0,
        80.0,
    )


def test_vts_set_up_named_without_its_thresholds_known() -> None:
    """The thresholds not picked: VT's set-up is still named, its thresholds "—"; the rooms'
    answers unknown."""
    why = starts_why(office_calls(), HOUR, setup=VtSetup(), load=BoilerLoad(), names=NAMES)
    assert why is not None
    told = facts(why.facts)
    assert told["finding"] == Cause.VT_SETUP.value
    assert (told["vt_devices"], told["vt_power"], told["vt_delay"]) == (None, None, None)
    rows = {row.key: facts(row.facts) for row in why.rows}
    assert list(rows) == ["climate.office", "climate.living"]
    assert rows["climate.office"]["answer"] is None


def test_the_why_of_restarts_carries_the_load_and_the_water() -> None:
    """Restarts dominate: the boiler's lowest output, the outdoor temperature from which the house
    needs less, the outdoor now, and the stops' mean flow over its setpoint and modulation; no
    rooms."""
    starts = [
        Start(NOW - k * 6 * MIN, Trigger.RESTART, pause_s=3 * MIN, flow_over_k=over, modulation=mod)
        for k, over, mod in ((1, 3.0, 0.0), (2, 1.0, 10.0), (3, None, None))
    ]
    why = starts_why(starts, HOUR, setup=VtSetup(), load=BoilerLoad(4.8, 9.5, 11.0), names={})
    assert why is not None
    told = facts(why.facts)
    assert told["finding"] == Cause.BOILER_MINIMUM.value
    assert (told["min_power"], told["crossover"], told["outdoor"]) == (4800.0, 9.5, 11.0)
    assert told["stop_flow_over"] == pytest.approx(2.0)
    assert told["stop_modulation"] == pytest.approx(5.0)
    assert "vt_devices" not in told
    assert why.rows == ()
    assert len(why.facts) <= 20


def test_the_why_of_hot_water_and_none_without_starts() -> None:
    starts = [
        Start(NOW - k * 10 * MIN, Trigger.HOT_WATER, hot_water_at=NOW - k * 10 * MIN - 20)
        for k in (1, 2)
    ]
    why = starts_why(starts, SUSTAINED_S, setup=VtSetup(), load=BoilerLoad(), names={})
    assert why is not None
    assert facts(why.facts)["finding"] == Cause.HOT_WATER.value
    row = facts(why.starts[0].facts)
    assert (row["trigger"], row["after"]) == ("hot_water", 20.0)
    assert starts_why([], HOUR, setup=VtSetup(), load=BoilerLoad(), names={}) is None


def test_the_why_of_interface_restarts() -> None:
    """I22.19: the starts after the interface's restarts, counted, each with its pause."""
    starts = [Start(NOW - k * 10 * MIN, Trigger.INTERFACE_RESTART, pause_s=40.0) for k in (1, 2)]
    why = starts_why(starts, SUSTAINED_S, setup=VtSetup(), load=BoilerLoad(), names={})
    assert why is not None
    told = facts(why.facts)
    assert (told["finding"], told["by_interface_restart"]) == ("interface_restarts", 2.0)
    row = facts(why.starts[0].facts)
    assert (row["trigger"], row["pause"]) == ("interface_restart", 40.0)


def test_the_units_of_the_why() -> None:
    why = starts_why(
        office_calls(),
        HOUR,
        setup=vt_setup(VtThresholds(2, 1000.0)),
        load=BoilerLoad(),
        names=NAMES,
    )
    assert why is not None
    units = {fact.key: fact.unit for fact in why.facts}
    assert units["starts"] is Unit.COUNT
    assert units["vt_power"] is Unit.POWER
    assert units["vt_delay"] is Unit.DURATION
    assert units["finding"] is Unit.CODE


# --- W33: the outdoor cut-off's spans leave "heat asked of the boiler" (W33-D14) ---------------
# ``History.outdoor_cutoff`` is the plan's series: True while the cut-off held heating off.


def _after_a_held_day(cutoff: Series[bool] | None) -> tuple[History, list[ClassifiedBurn]]:
    """VT's call standing from 30 min after the start; a burn from 1 h to 1 h 10 min; the boiler
    off 8 h (the cut-off holding, if it does); a burn 30 s after the hold ends."""
    ends = T0 + 9 * HOUR + 10 * MIN
    history = house(flags((T0 + 30 * MIN, True)))
    if cutoff is not None:
        history.outdoor_cutoff = cutoff
    burns = [burn(T0 + HOUR, T0 + HOUR + 10 * MIN), burn(ends + 30.0, ends + 10 * MIN)]
    return history, burns


def _last_start(history: History, burns: list[ClassifiedBurn]) -> Start:
    found = classify_starts(history, burns, T0, T0 + 12 * HOUR, LINK_S)
    return found[-1]


def test_a_start_after_a_cutoff_hold_is_not_the_burner_restarting_under_a_call() -> None:
    """With no cut-off, VT's call stood all the while: the burner restarted under it. While the
    cut-off held, nothing asked the boiler: that is not a restart, and the hold's spans cause no
    start of their own."""
    plain_history, burns = _after_a_held_day(None)
    assert _last_start(plain_history, burns).trigger is Trigger.RESTART
    held = Series([(T0, False), (T0 + HOUR + 10 * MIN, True), (T0 + 9 * HOUR + 10 * MIN, False)])
    history, burns = _after_a_held_day(held)
    start = _last_start(history, burns)
    assert start.trigger is not Trigger.RESTART


def test_a_cutoff_series_that_tells_nothing_leaves_the_starts_as_before() -> None:
    """Negative: unknown throughout, dated in the future, empty or never holding."""
    plain_history, burns = _after_a_held_day(None)
    expected = _last_start(plain_history, burns)
    for series in (
        Series([(T0, None)]),
        Series([(T0 + 100 * HOUR, True)]),
        Series(),
        Series([(T0, False)]),
    ):
        history, burns = _after_a_held_day(series)
        assert _last_start(history, burns) == expected
