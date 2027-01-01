"""Boiler demand: VT's decision, and the zones that call (I12)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.demand import (
    Demand,
    boiler_demand,
    zone_calls,
    zone_wants_heat,
)
from custom_components.vtherm_smart_boiler.core.readings import ZoneState

NOW = 1000.0
AGE = 600.0


def zone(zid: str = "z", **kw) -> ZoneState:
    kw.setdefault("heating_enabled", True)
    kw.setdefault("reported_at", NOW)
    return ZoneState(zid, **kw)


@pytest.mark.parametrize(
    ("state", "wants"),
    [
        (zone(valve_open=0.3), True),
        (zone(valve_open=0.03), True),  # VT's rule: a valve open at all (2026-10-14)
        (zone(valve_open=0.0), False),
        (zone(on_percent=0.5), True),
        (zone(on_percent=0.03), True),  # a duty cycle above 0: it asks within its cycle
        (zone(on_percent=0.0), False),
        (zone(valve_open=0.0, on_percent=0.4), False),  # a valve's opening decides, not the cycle
        (zone(calling=True), True),  # no opening: VT's own flag decides
        (zone(calling=False), False),
        (zone(valve_open=0.0, calling=True), False),  # the opening decides
        (zone(valve_open=0.8, heating_enabled=False), False),  # sleeping or off
        # VT's own view of its devices wins: a switch on, a valve open (its minimal activation
        # time respected), a climate heating.
        (zone(valve_open=0.03, device_active=True), True),
        (zone(on_percent=0.5, device_active=False), False),
        # "auto" or heat_cool: heats only while its action says so.
        (zone(auto_mode=True, calling=True), True),
        (zone(auto_mode=True, calling=False, on_percent=0.8, device_active=True), False),
        (zone(auto_mode=True, on_percent=0.8), True),
    ],
)
def test_zone_wants_heat(state: ZoneState, wants: bool) -> None:
    assert zone_wants_heat(state) is wants


@pytest.mark.parametrize("vt", [True, False, None])
def test_vts_decision_is_the_demand_and_the_zones_are_counted(vt: bool | None) -> None:
    """VT's central boiler decides (I12): its decision is the demand, whatever the zones show —
    a room calling with VT off is "rooms call, VT does not"; the calling rooms are counted for
    the display and the call's reason."""
    zones = [zone("a", valve_open=0.5), zone("b", valve_open=0.0), zone("c", on_percent=0.2)]
    assert boiler_demand(zones, NOW, AGE, vt) == Demand(vt, 2, 3, (), 2)


def test_vt_asking_with_no_zone_calling_is_still_demand() -> None:
    """VT's own thresholds count its devices and powers, which the plugin does not see: VT's
    "on" stands even with no room calling as the plugin reads them."""
    result = boiler_demand([zone("a", valve_open=0.0)], NOW, AGE, True)
    assert (result.wanted, result.zones_wanting) == (True, 0)


def test_stale_zones_do_not_count_and_no_fresh_zone_is_unknown() -> None:
    """With no zone known nothing can ask for heat, whatever VT's helper shows (decision 3)."""
    stale = zone("a", valve_open=0.9, reported_at=NOW - 2 * AGE)
    assert boiler_demand([stale], NOW, AGE, True) == Demand(None, unknown=("a",))
    assert boiler_demand([], NOW, AGE, True) == Demand(None)
    mixed = boiler_demand([stale, zone("b", valve_open=0.0)], NOW, AGE, False)
    assert mixed == Demand(False, 0, 1, ("a",))


@pytest.mark.parametrize(
    "unknown",
    [
        zone("a", heating_enabled=None, valve_open=0.9),  # not handed over, or a mode not known
        zone("a", started=False, valve_open=0.9),  # heating, VT's first refresh still to come
        zone("a", valve_open=0.9, reported_at=NOW - 2 * AGE),  # not read within the age
    ],
)
def test_a_zone_that_is_not_known_is_never_counted(unknown: ZoneState) -> None:
    """Alone it makes demand unknown (decision 3 then decides); with others, the known ones are
    counted and VT decides."""
    assert boiler_demand([unknown], NOW, AGE, True) == Demand(None, unknown=("a",))
    other = boiler_demand([unknown, zone("b", valve_open=0.0)], NOW, AGE, True)
    assert other == Demand(True, 0, 1, ("a",))


def test_the_read_decides_freshness() -> None:
    """I12.7: VT keeps its thermostat's values live — a zone is fresh when read, however old
    VT's last measurement of the room."""
    fresh = zone(valve_open=0.5, reported_at=NOW - 10.0, temperature_at=NOW - 3 * AGE)
    assert fresh.is_fresh(NOW, AGE)
    assert not zone(reported_at=NOW - 2 * AGE, temperature_at=NOW).is_fresh(NOW, AGE)


@pytest.mark.parametrize(("started", "known"), [(False, False), (True, True)])
def test_an_off_zone_not_started_after_the_recognition(started: bool, known: bool) -> None:
    """T-17 (S-34) and SB-02: "off" is the user's "off" only on a zone VT has started — its
    manager had ``refresh_state`` (I12.7). One VT has not started stays unknown after the
    recognition period too (check C's F1)."""
    off = zone("a", heating_enabled=False, started=started, temperature=19.0)
    result = boiler_demand([off], NOW, AGE, False)
    assert result.wanted is (False if known else None)
    assert result.unknown == (() if known else ("a",))


def test_a_heating_zone_not_started_is_unknown() -> None:
    heating = zone("a", started=False, valve_open=0.6)
    assert boiler_demand([heating], NOW, AGE, True) == Demand(None, unknown=("a",))


def test_a_shed_zone_does_not_call() -> None:
    """T-45's core: VT's power shedding turns the zone's devices off — VT's own view of them
    decides, whatever duty VT applied last."""
    shed = zone("a", valve_open=0.6, device_active=False, on_percent=0.6)
    assert zone_wants_heat(shed) is False
    assert boiler_demand([shed], NOW, AGE, False) == Demand(False, 0, 1, ())


def test_a_remembered_zone_keeps_its_last_answer() -> None:
    """The grace (decision 3): a zone that stopped answering keeps its last known state, as a
    known zone — counted, and keeping VT's decision in force."""
    last = zone("a", valve_open=0.6, device_active=True)
    gone = ZoneState("a")  # unavailable now
    other = zone("b", valve_open=0.0)
    result = boiler_demand([gone, other], NOW, AGE, True, memory={"a": last})
    assert result == Demand(True, 1, 2, (), 1)
    assert boiler_demand([gone], NOW, AGE, True, memory={"a": last}).wanted is True
    assert boiler_demand([gone], NOW, AGE, True) == Demand(None, unknown=("a",))  # no memory


def test_a_zone_in_vts_safety_mode_stays_known_and_is_counted_as_vt_runs_it() -> None:
    """VT's safety mode (the room sensor gone quiet): VT keeps running the zone on its safety
    duty, its device pulsing. The zone stays known — never unknown — and calls as VT's pulses
    show; only its temperature is left out of the curve's judgement (I12, decision 8)."""
    normal = zone("a", on_percent=0.6, device_active=True, temperature=19.0)
    pulse_on = replace(normal, on_percent=0.1, device_active=True, room_sensor_lost=True)
    pulse_off = replace(pulse_on, device_active=False)
    results = [boiler_demand([z], NOW, AGE, True) for z in (normal, pulse_on, pulse_off)]
    assert [(r.zones_wanting, r.fresh_zones, r.unknown) for r in results] == [
        (1, 1, ()),
        (1, 1, ()),
        (0, 1, ()),
    ]


def test_an_open_window_switching_a_zone_off_leaves_it_known() -> None:
    """VT's window detection with its "turn off" action: the zone goes to "off" while VT keeps
    it started — known, not calling, so no "no zone known" end state follows."""
    heating = zone("a", valve_open=0.7, calling=True)
    window_off = replace(heating, heating_enabled=False, valve_open=0.0, calling=False)
    assert boiler_demand([window_off], NOW, AGE, False) == Demand(False, 0, 1, ())
    assert boiler_demand([heating], NOW, AGE, True) == Demand(True, 1, 1, (), 1)


def test_a_vt_restart_off_and_not_ready_then_started() -> None:
    """VT reloads: before VT calls the manager's ``refresh_state`` a thermostat may show "off".
    Such a zone is unknown, as is a heating mode VT has not started; once VT has started the
    zone, it counts as it shows."""
    placeholder = zone("a", heating_enabled=False, started=False, temperature=None)
    heat_unstarted = zone("a", valve_open=0.6, started=False)
    started = zone("a", valve_open=0.6)
    results = [boiler_demand([z], NOW, AGE, True) for z in (placeholder, heat_unstarted, started)]
    assert [(r.wanted, r.fresh_zones, r.unknown) for r in results] == [
        (None, 0, ("a",)),
        (None, 0, ("a",)),
        (True, 1, ()),
    ]


@pytest.mark.parametrize(
    "state",
    [
        zone(valve_open=0.0),  # a closed valve
        zone(on_percent=0.0),  # a duty cycle of 0
        zone(auto_mode=True, valve_open=0.0),
        zone(auto_mode=True),  # no action and no opening: nothing says it heats
    ],
)
def test_a_zone_neither_open_nor_cycling_does_not_want_heat(state: ZoneState) -> None:
    """Negative: without VT's own word, a zone wants heat only with its valve open at all, or
    without a valve its duty cycle above 0 — VT's rule (2026-10-14); closed, at 0, or with
    nothing to judge by, it does not, in "auto" alike."""
    assert zone_wants_heat(state) is False


# --- W32 (VT issue 2322): the rooms shown as calling, ``zone_calls`` and ``zones_calling`` -------


def idle_head(zid: str = "head", **kw) -> ZoneState:
    """A room whose valve VT regulates directly, its head reporting "idle" with the valve open:
    VT's action says "heating", its device is not active."""
    kw.setdefault("valve_regulated", True)
    kw.setdefault("calling", True)
    kw.setdefault("device_active", False)
    kw.setdefault("valve_open", 0.6)
    kw.setdefault("on_percent", 0.6)
    return zone(zid, **kw)


def test_an_idle_head_with_an_open_valve_is_shown_as_calling_not_as_wanting_heat() -> None:
    head = idle_head()
    assert zone_calls(head) is True
    assert zone_wants_heat(head) is False  # the boiler's call is not changed
    assert boiler_demand([head], NOW, AGE, False) == Demand(False, 0, 1, (), 1)
    assert boiler_demand([head], NOW, AGE, True) == Demand(True, 0, 1, (), 1)


def test_an_idle_head_calls_in_an_auto_mode_by_the_action_alone() -> None:
    assert zone_calls(idle_head(auto_mode=True)) is True
    # In "auto" the device's own view does not count, only the action.
    assert zone_calls(idle_head(auto_mode=True, calling=False, device_active=True)) is False
    assert zone_calls(idle_head(auto_mode=True, calling=None, device_active=True)) is False


def test_the_head_lost_does_not_call_whatever_share_was_last_applied() -> None:
    """The action is not "heating"; the opening and the duty VT applied last stay above 0."""
    for calling in (False, None):
        lost = idle_head(calling=calling, valve_open=0.6, on_percent=0.9)
        assert zone_calls(lost) is False
        assert boiler_demand([lost], NOW, AGE, False).zones_calling == 0


@pytest.mark.parametrize("enabled", [False, None])
def test_a_mode_that_does_not_heat_does_not_call_also_with_the_action_heating(enabled) -> None:
    """Off, cooling or a mode not read — a mode not read makes the room unknown, so it is not
    counted either."""
    head = idle_head(heating_enabled=enabled)
    assert zone_calls(head) is False
    assert boiler_demand([head], NOW, AGE, True).zones_calling == 0


def test_a_room_not_regulated_by_its_valve_is_judged_as_before() -> None:
    plain = idle_head(valve_regulated=False)
    assert zone_calls(plain) is zone_wants_heat(plain) is False
    assert boiler_demand([plain], NOW, AGE, False).zones_calling == 0
    active = idle_head(valve_regulated=False, device_active=True)
    assert zone_calls(active) is zone_wants_heat(active) is True


def test_a_regulated_room_with_its_device_active_calls_also_without_the_action() -> None:
    """Not in an automatic mode, VT's own view of the device counts (there the action may say
    cooling); a device not active and no action: no call."""
    assert zone_calls(idle_head(calling=None, device_active=True)) is True
    assert zone_calls(idle_head(calling=False, device_active=True)) is True
    assert zone_calls(idle_head(calling=None, device_active=False)) is False
    assert zone_calls(idle_head(calling=None, device_active=None)) is False


def test_a_regulated_room_with_a_closed_valve_and_no_action_does_not_call() -> None:
    closed = idle_head(calling=None, device_active=None, valve_open=0.0, on_percent=0.0)
    assert zone_calls(closed) is False


def test_a_room_that_is_not_known_is_not_counted_as_calling() -> None:
    stale = idle_head("a", reported_at=NOW - 2 * AGE)
    assert boiler_demand([stale], NOW, AGE, True) == Demand(None, unknown=("a",))
    not_started = idle_head("a", started=False)
    assert boiler_demand([not_started], NOW, AGE, True) == Demand(None, unknown=("a",))
    mixed = boiler_demand([stale, zone("b", valve_open=0.0), idle_head("c")], NOW, AGE, False)
    assert mixed == Demand(False, 0, 2, ("a",), 1)


def test_the_count_adds_the_rooms_wanting_heat_and_the_regulated_ones_calling() -> None:
    """A room that wants heat and is also regulated counts once; an idle head adds one;
    ``zones_wanting`` follows the boiler's rule alone."""
    plain = zone("plain", valve_open=0.5)
    both = idle_head("both", device_active=True)
    head = idle_head("head")
    shut = zone("shut", valve_open=0.0)
    result = boiler_demand([plain, both, head, shut], NOW, AGE, True)
    assert (result.zones_wanting, result.zones_calling, result.fresh_zones) == (2, 3, 4)


def test_a_remembered_regulated_room_counts_by_its_last_known_state() -> None:
    """The grace period: the room shows nothing now, its last known state stands in the count."""
    last = idle_head("a")
    gone = ZoneState("a")
    other = zone("b", valve_open=0.0)
    result = boiler_demand([gone, other], NOW, AGE, False, memory={"a": last})
    assert result == Demand(False, 0, 2, (), 1)
    lost = idle_head("a", calling=False)  # what it showed last was a head lost: not counted
    assert boiler_demand([gone], NOW, AGE, False, memory={"a": lost}).zones_calling == 0
    assert boiler_demand([gone], NOW, AGE, False) == Demand(None, unknown=("a",))  # no memory


def test_no_room_known_has_no_rooms_calling() -> None:
    assert boiler_demand([], NOW, AGE, True).zones_calling == 0


# --- W61 (R27): VT 14's rule, a valve-regulated room outside "auto" wants heat only with a share --
#
# Written from ``plan-w61-enough-flow.md`` R27 and the wave-1 contract, section A: for a zone with
# ``valve_regulated`` True and ``auto_mode`` False, a KNOWN share (``on_percent`` not ``None``) of
# 0 or less means "no" for both ``zone_wants_heat`` and ``zone_calls``. Share ``None``: as today.
# Every other zone: as today. The share is the one VT's power hook tells (``on_percent``), never
# the opening (``valve_open``).


def _as_today_wants(z: ZoneState) -> bool:
    """What ``zone_wants_heat`` answered before R27, spelled out from the rules the existing tests
    above hold: the mode, "auto" by its action, VT's own view of the devices, then the opening or
    the duty cycle, then VT's own flag."""
    if z.heating_enabled is not True:
        return False
    open_now = (
        z.valve_open > 0.0
        if z.valve_open is not None
        else (z.on_percent is not None and z.on_percent > 0.0)
    )
    if z.auto_mode:
        return z.calling if z.calling is not None else open_now
    if z.device_active is not None:
        return z.device_active
    if z.valve_open is not None or z.on_percent is not None:
        return open_now
    return z.calling is True


def _as_today_calls(z: ZoneState) -> bool:
    if not z.valve_regulated:
        return _as_today_wants(z)
    if z.heating_enabled is not True:
        return False
    return z.calling is True or (not z.auto_mode and z.device_active is True)


def _r27_expected(z: ZoneState, today: bool) -> bool:
    share_is_zero = z.on_percent is not None and z.on_percent <= 0
    if z.valve_regulated and not z.auto_mode and share_is_zero:
        return False
    return today


@pytest.mark.parametrize("regulated", [True, False])
@pytest.mark.parametrize("auto_mode", [False, True])
@pytest.mark.parametrize("enabled", [True, False, None])
@pytest.mark.parametrize("share", [None, 0.0, 0.04, 1.0])
@pytest.mark.parametrize("device_active", [True, False, None])
@pytest.mark.parametrize("calling", [True, False, None])
@pytest.mark.parametrize("valve_open", [None, 0.0, 0.6])
def test_r27_every_kind_of_room_by_mode_share_and_device(
    regulated, auto_mode, enabled, share, device_active, calling, valve_open
) -> None:
    """R27 over the whole matrix: only a regulated room outside "auto" with a known share of 0
    changes; every other cell answers as it did."""
    z = zone(
        heating_enabled=enabled,
        valve_regulated=regulated,
        auto_mode=auto_mode,
        on_percent=share,
        device_active=device_active,
        calling=calling,
        valve_open=valve_open,
    )
    assert zone_wants_heat(z) is _r27_expected(z, _as_today_wants(z))
    assert zone_calls(z) is _r27_expected(z, _as_today_calls(z))


def test_r27_a_regulated_room_at_a_share_of_zero_neither_wants_nor_calls() -> None:
    """VT 14: "active" means a valve open, but VT calls the boiler only with a share above 0."""
    for kw in (
        {"device_active": True},  # VT's own view says active: the share still says no
        {"calling": True},  # VT's action says "heating"
        {"calling": True, "device_active": True, "valve_open": 0.6},  # the opening is not the share
    ):
        z = idle_head(on_percent=0.0, **kw)
        assert zone_wants_heat(z) is False, kw
        assert zone_calls(z) is False, kw
        assert boiler_demand([z], NOW, AGE, True) == Demand(True, 0, 1, (), 0), kw


def test_r27_a_share_of_zero_or_less_is_no_share_to_call_for() -> None:
    z = idle_head(device_active=True, on_percent=-0.2)
    assert zone_wants_heat(z) is False
    assert zone_calls(z) is False


@pytest.mark.parametrize("share", [0.01, 0.04, 0.5, 1.0])
def test_r27_a_regulated_room_with_a_share_above_zero_is_as_before(share: float) -> None:
    assert zone_wants_heat(idle_head(device_active=True, on_percent=share)) is True
    assert zone_calls(idle_head(device_active=True, on_percent=share)) is True
    head = idle_head(on_percent=share)  # the head reports "idle", the valve is open
    assert zone_wants_heat(head) is False  # still needs its device active (as up to VT 13)
    assert zone_calls(head) is True


def test_r27_a_regulated_room_whose_share_is_not_known_is_as_before() -> None:
    """Share ``None``: VT's power hook has not told one yet; nothing new is decided."""
    z = idle_head(on_percent=None, device_active=True)
    assert zone_wants_heat(z) is True
    assert zone_calls(z) is True
    z2 = idle_head(on_percent=None)
    assert zone_calls(z2) is True
    assert zone_wants_heat(z2) is False


def test_r27_an_automatic_regulated_room_is_as_before_at_a_share_of_zero() -> None:
    """ "auto" or heat_cool: its action decides, whatever the share says (it may be cooling)."""
    z = idle_head(auto_mode=True, on_percent=0.0, calling=True)
    assert zone_wants_heat(z) is True
    assert zone_calls(z) is True
    assert zone_calls(idle_head(auto_mode=True, on_percent=0.0, calling=False)) is False


def test_r27_a_room_not_regulated_by_its_valve_is_as_before_at_a_share_of_zero() -> None:
    z = zone(valve_regulated=False, device_active=True, on_percent=0.0)
    assert zone_wants_heat(z) is True  # VT's own view of its devices decides, as in the table above
    assert zone_calls(z) is True
    z_switch = zone(valve_regulated=False, calling=True, on_percent=None)
    assert zone_wants_heat(z_switch) is True


def test_r27_the_counts_leave_out_the_rooms_at_a_share_of_zero() -> None:
    at_zero = idle_head("zero", device_active=True, on_percent=0.0)
    at_share = idle_head("share", device_active=True, on_percent=0.3)
    plain = zone("plain", valve_open=0.5)
    result = boiler_demand([at_zero, at_share, plain], NOW, AGE, True)
    assert (result.zones_wanting, result.zones_calling, result.fresh_zones) == (2, 2, 3)


def test_r27_a_remembered_room_is_judged_by_the_share_it_last_showed() -> None:
    gone = ZoneState("a")
    last_at_zero = idle_head("a", device_active=True, on_percent=0.0)
    last_at_share = idle_head("a", device_active=True, on_percent=0.2)
    assert boiler_demand([gone], NOW, AGE, True, memory={"a": last_at_zero}) == Demand(
        True, 0, 1, (), 0
    )
    assert boiler_demand([gone], NOW, AGE, True, memory={"a": last_at_share}) == Demand(
        True, 1, 1, (), 1
    )


@pytest.mark.parametrize("junk", [float("nan"), float("inf"), float("-inf")])
def test_r27_a_share_that_is_not_a_usable_number_never_raises(junk: float) -> None:
    z = idle_head(device_active=True, on_percent=junk)
    assert isinstance(zone_wants_heat(z), bool)
    assert isinstance(zone_calls(z), bool)
    assert isinstance(boiler_demand([z], NOW, AGE, True), Demand)


# --- W9: a room whose valve the plugin only holds open for the pump ------------------------------


def held_room(zid: str = "z", **kw) -> ZoneState:
    """A warm room whose valve the plugin holds open: VT still shows its device at work."""
    kw.setdefault("device_active", True)
    kw.setdefault("valve_open", 0.3)
    return zone(zid, valve_held=True, **kw)


@pytest.mark.parametrize(
    "state",
    [
        held_room(),
        held_room(valve_open=1.0),
        held_room(valve_open=None, on_percent=0.8),
        held_room(valve_open=None, device_active=None, calling=True),
        held_room(valve_regulated=True, on_percent=0.4),
        held_room(valve_regulated=True, device_active=False, calling=True, on_percent=0.4),
        held_room(auto_mode=True, calling=True),
    ],
)
def test_w9_a_room_held_open_for_the_pump_wants_and_calls_nothing(state: ZoneState) -> None:
    """Whatever VT shows of it, a valve open only for the pump is no call; the same room calls the
    moment its valve is no longer held."""
    assert zone_wants_heat(state) is False
    assert zone_calls(state) is False
    assert zone_calls(replace(state, valve_held=False)) is True


def test_w9_the_counts_leave_out_the_held_rooms_and_keep_them_known() -> None:
    """Three rooms, one held: two of them call, all three are known, and VT's own word stands."""
    zones = [held_room("held"), zone("a", valve_open=0.5), zone("b", valve_open=0.2)]
    result = boiler_demand(zones, NOW, AGE, True)
    assert (result.wanted, result.zones_wanting, result.zones_calling) == (True, 2, 2)
    assert result.fresh_zones == 3


def test_w9_a_held_room_that_falls_silent_is_remembered_as_not_calling() -> None:
    """The held room's thermostat drops out of VT: its last word is that of a held room."""
    gone = ZoneState("z")
    assert boiler_demand([gone], NOW, AGE, True, memory={"z": held_room()}) == Demand(
        True, 0, 1, (), 0
    )


def test_w9_a_room_is_not_held_unless_told_so() -> None:
    """A room of which nothing is said of a hold calls as it always did."""
    assert ZoneState("z").valve_held is False
    assert zone_calls(zone(valve_open=0.3)) is True
