"""The zones that cannot call the boiler by themselves (I16.3, the owner's decision 7 of
2026-12-01): each zone's power and device count against VT's two thresholds, read as VT 10.6.5
judges them, and how long a zone waits at full demand while VT does not call the boiler."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.history import History, ZoneSeries
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.zone_call import (
    FULL_DEMAND,
    WEEK_S,
    CallAnswer,
    VtThresholds,
    Wait,
    ZoneLoad,
    by_devices,
    by_power,
    wait_at_full_demand,
    zone_call,
    zones_call,
)

H = 3600.0
DAY = 24 * H
NOW = 30 * DAY

SWITCH = ZoneLoad("climate.office", known=True, devices=1, power_w=1500.0, staggered=True)
FLOOR = ZoneLoad("climate.floor", known=True, devices=1, power_w=300.0, staggered=True)


def test_full_demand_is_the_zones_own_saturation() -> None:
    """Full demand means one thing in the plugin: 95 % open or more (``ZONE_SATURATED``)."""
    assert FULL_DEMAND == 0.95
    assert WEEK_S == 7 * DAY


# --- the power threshold (VT 10.6.5 feature_central_boiler_manager.py 520-538) -----------------


def test_a_floor_loop_under_the_power_threshold_never_calls_alone() -> None:
    """The owner's case: 300 W against 800 W — VT sums each zone's power times its demand, so this
    zone reaches 300 W at most."""
    found = by_power(FLOOR, 800.0)
    assert (found.answer, found.from_demand) == (CallAnswer.NEVER, None)


def test_a_zone_above_the_power_threshold_calls_from_a_share_of_its_demand() -> None:
    """1500 W against 600 W: its demand times 1500 W reaches 600 W from 40 % on (``>=``)."""
    found = by_power(SWITCH, 600.0)
    assert found.answer is CallAnswer.FROM
    assert found.from_demand == pytest.approx(0.4)


def test_a_zone_exactly_at_the_power_threshold_calls_at_full_demand() -> None:
    found = by_power(ZoneLoad("climate.a", known=True, devices=1, power_w=800.0), 800.0)
    assert found.answer is CallAnswer.FROM
    assert found.from_demand == pytest.approx(1.0)


def test_a_power_threshold_of_zero_is_off() -> None:
    """VT: a threshold of 0 never lets anything call by it."""
    found = by_power(SWITCH, 0.0)
    assert (found.answer, found.off) == (CallAnswer.NEVER, True)


def test_an_unknown_power_threshold_judges_nothing() -> None:
    found = by_power(SWITCH, None)
    assert found.answer is CallAnswer.UNKNOWN


def test_a_zone_without_power_counts_nothing_towards_the_power_threshold() -> None:
    """VT skips a zone whose mean power is none or 0 (``sensor.py`` 1084-1086)."""
    for power in (None, 0.0):
        found = by_power(ZoneLoad("climate.a", known=True, devices=1, power_w=power), 800.0)
        assert found.answer is CallAnswer.NEVER


def test_a_plain_over_climate_counts_all_its_power_while_active() -> None:
    """VT 10.6.5 ``feature_power_manager.py`` 400-401: without a proportional algorithm, all of its
    power while its device is active, none otherwise."""
    big = ZoneLoad("climate.a", known=True, devices=1, power_w=900.0, follows_demand=False)
    small = ZoneLoad("climate.b", known=True, devices=1, power_w=700.0, follows_demand=False)
    assert by_power(big, 800.0).answer is CallAnswer.YES
    assert by_power(small, 800.0).answer is CallAnswer.NEVER


# --- the device threshold (feature_central_boiler_manager.py 511-517, sensor.py 920-934) --------


def test_a_device_threshold_of_one_lets_any_zone_call() -> None:
    """Each device VT holds on counts one; at a threshold of 1 one device on is enough."""
    assert by_devices(FLOOR, 1).answer is CallAnswer.YES


def test_a_zone_with_fewer_devices_than_the_threshold_never_calls_alone() -> None:
    assert by_devices(FLOOR, 2).answer is CallAnswer.NEVER


def test_staggered_switches_reach_the_device_threshold_only_above_a_share() -> None:
    """VT spreads a switch zone's devices over its cycle (``cycle_tick_logic.py`` 15-25): with 2
    devices, both are on at once only above 50 % demand — strictly, not at 50 % — ; with 3 and a
    threshold of 2, above a third."""
    two = ZoneLoad("climate.a", known=True, devices=2, power_w=0.0, staggered=True)
    three = ZoneLoad("climate.b", known=True, devices=3, power_w=0.0, staggered=True)
    found = by_devices(two, 2)
    assert found.answer is CallAnswer.ABOVE
    assert found.from_demand == pytest.approx(0.5)
    assert by_devices(three, 2).answer is CallAnswer.ABOVE
    assert by_devices(three, 2).from_demand == pytest.approx(1 / 3)


def test_from_a_share_wins_over_above_the_same_share() -> None:
    """The power threshold (``>=``) at 50 % against spread switches (``>``) above 50 %: the zone
    calls from 50 %, by power."""
    zone = ZoneLoad("climate.a", known=True, devices=2, power_w=1600.0, staggered=True)
    found = zone_call(zone, VtThresholds(devices=2, power_w=800.0))
    assert (found.answer, found.decided_by) == (CallAnswer.FROM, "power")
    assert found.from_demand == pytest.approx(0.5)
    above = zone_call(zone, VtThresholds(devices=2, power_w=1200.0))
    assert (above.answer, above.decided_by) == (CallAnswer.ABOVE, "devices")
    assert above.from_demand == pytest.approx(0.5)


def test_valves_open_together() -> None:
    """Valves and climates are not staggered: all are active together."""
    valves = ZoneLoad("climate.a", known=True, devices=2, power_w=0.0, staggered=False)
    assert by_devices(valves, 2).answer is CallAnswer.YES


def test_a_device_threshold_of_zero_is_off_and_unknown_judges_nothing() -> None:
    off = by_devices(SWITCH, 0)
    assert (off.answer, off.off) == (CallAnswer.NEVER, True)
    assert by_devices(SWITCH, None).answer is CallAnswer.UNKNOWN


def test_a_zone_not_handed_over_is_unknown() -> None:
    """A zone whose settings VT has not handed over yet: nothing is judged."""
    unknown = ZoneLoad("climate.a")
    assert by_devices(unknown, 1).answer is CallAnswer.UNKNOWN
    assert by_power(unknown, 800.0).answer is CallAnswer.UNKNOWN
    assert zone_call(unknown, VtThresholds(1, 800.0)).answer is CallAnswer.UNKNOWN


# --- the zone's answer: either threshold calls (VT: ``or``, line 234) ---------------------------


def test_either_threshold_calls() -> None:
    """The owner's floor loop: power never, but a device threshold of 1 lets it call."""
    found = zone_call(FLOOR, VtThresholds(devices=1, power_w=800.0))
    assert (found.answer, found.decided_by) == (CallAnswer.YES, "devices")
    assert found.power.answer is CallAnswer.NEVER


def test_never_alone_with_both_thresholds_known() -> None:
    found = zone_call(FLOOR, VtThresholds(devices=2, power_w=800.0))
    assert (found.answer, found.from_demand, found.decided_by) == (CallAnswer.NEVER, None, None)
    assert found.partial is False


def test_the_lower_share_decides() -> None:
    """Two switches of 1500 W in all: by devices above 50 %, by power from 40 %."""
    zone = ZoneLoad("climate.a", known=True, devices=2, power_w=1500.0, staggered=True)
    found = zone_call(zone, VtThresholds(devices=2, power_w=600.0))
    assert (found.answer, found.decided_by) == (CallAnswer.FROM, "power")
    assert found.from_demand == pytest.approx(0.4)


def test_one_threshold_unknown_judges_on_the_other_and_says_so() -> None:
    """A threshold not picked is not judged: the answer rests on the other, marked partial —
    unless the known one already lets the zone call."""
    found = zone_call(FLOOR, VtThresholds(devices=None, power_w=800.0))
    assert (found.answer, found.partial) == (CallAnswer.NEVER, True)
    assert found.devices.answer is CallAnswer.UNKNOWN
    calls = zone_call(FLOOR, VtThresholds(devices=1, power_w=None))
    assert (calls.answer, calls.partial) == (CallAnswer.YES, False)


def test_both_thresholds_unknown_is_unknown() -> None:
    found = zone_call(FLOOR, VtThresholds())
    assert found.answer is CallAnswer.UNKNOWN


def test_both_thresholds_off_lets_nothing_call() -> None:
    """VT then never starts the boiler by its thresholds."""
    found = zone_call(SWITCH, VtThresholds(devices=0, power_w=0.0))
    assert found.answer is CallAnswer.NEVER
    assert found.devices.off
    assert found.power.off


# --- the wait at full demand while VT does not call -------------------------------------------


def zone(
    zone_id: str = "climate.floor",
    on: list[tuple[float, float | None]] | None = None,
    valve: list[tuple[float, float | None]] | None = None,
) -> ZoneSeries:
    """A zone's demand at times before ``NOW`` (hours ago, value)."""
    series = ZoneSeries(zone_id)
    for ago, value in on or []:
        series.on_percent.append(NOW - ago * H, value)
    for ago, value in valve or []:
        series.valve_open.append(NOW - ago * H, value)
    return series


def called(*samples: tuple[float, bool | None]) -> Series[bool]:
    return Series([(NOW - ago * H, value) for ago, value in samples])


def test_the_wait_counts_full_demand_while_vt_does_not_call() -> None:
    """At full demand 10 h ago to 2 h ago; VT called from 6 h ago on: 4 h waited of 8 h at full
    demand, 10 h known."""
    found = wait_at_full_demand(
        zone(on=[(10, 1.0), (2, 0.3)]), called((10, False), (6, True)), NOW - DAY, NOW
    )
    assert found == Wait(known_s=10 * H, full_s=8 * H, waiting_s=4 * H)
    assert found.share == pytest.approx(0.5)


def test_below_full_demand_is_no_wait() -> None:
    """94 % is not full demand: the zone can still open further."""
    found = wait_at_full_demand(zone(on=[(10, 0.94)]), called((10, False)), NOW - DAY, NOW)
    assert found is not None
    assert (found.full_s, found.waiting_s, found.share) == (0.0, 0.0, None)


def test_the_valve_opening_is_the_demand_where_known() -> None:
    """A valve zone's demand is its opening, as ``ZoneState.demand`` reads it."""
    found = wait_at_full_demand(
        zone(on=[(5, 0.5)], valve=[(5, 1.0)]), called((5, False)), NOW - DAY, NOW
    )
    assert found is not None
    assert found.waiting_s == 5 * H


def test_gaps_in_the_data_count_nothing() -> None:
    """The plugin not running (unknown in the history), or VT's helper unavailable: neither known
    time nor wait."""
    found = wait_at_full_demand(
        zone(on=[(10, 1.0), (8, None), (6, 1.0)]),
        called((10, False), (4, None), (3, False)),
        NOW - DAY,
        NOW,
    )
    # Known: 10→8 (2 h) and 6→4 (2 h) and 3→0 (3 h); all at full demand, VT not calling.
    assert found == Wait(known_s=7 * H, full_s=7 * H, waiting_s=7 * H)


def test_no_wait_without_vts_call_or_the_zones_demand() -> None:
    """Without the helper (monitoring only) or the zone's demand, the wait is unknown."""
    assert wait_at_full_demand(zone(on=[(5, 1.0)]), Series(), NOW - DAY, NOW) is None
    assert wait_at_full_demand(zone(), called((5, False)), NOW - DAY, NOW) is None
    nothing_known = zone(on=[(5, None)])
    assert wait_at_full_demand(nothing_known, called((5, False)), NOW - DAY, NOW) is None


def test_vts_activation_delay_is_left_out_of_each_wait() -> None:
    """The owner, 2026-12-05: VT waits its activation delay before it switches its helper on, so
    the first ``grace_s`` of each unbroken wait is VT's own, not the room's. Two waits of 1 h and
    10 min with a 15-min delay: 45 min counted, the short one not at all."""
    found = wait_at_full_demand(
        zone(on=[(10, 1.0)]),
        called((10, False), (9, True), (5, False), (5 - 10 / 60, True)),
        NOW - DAY,
        NOW,
        grace_s=15 * 60,
    )
    assert found == Wait(known_s=10 * H, full_s=10 * H, waiting_s=45 * 60)


def test_a_wait_broken_by_a_gap_is_two_waits() -> None:
    """An unknown stretch — the plugin not running — ends a wait: each part loses the delay, so
    a gap counts less, never more."""
    found = wait_at_full_demand(
        zone(on=[(10, 1.0)]),
        called((10, False), (9, None), (8, False), (7, True)),
        NOW - DAY,
        NOW,
        grace_s=30 * 60,
    )
    assert found is not None
    assert found.waiting_s == pytest.approx(2 * 30 * 60)
    # Without a delay the wait is as before: both hours.
    plain = wait_at_full_demand(
        zone(on=[(10, 1.0)]), called((10, False), (9, None), (8, False), (7, True)), NOW - DAY, NOW
    )
    assert plain is not None
    assert plain.waiting_s == 2 * H


def test_each_zone_with_its_answer_and_its_wait_over_the_day_and_the_week() -> None:
    """Every zone given, in order, with its day and week; a zone the history does not hold has
    no wait."""
    history = History(vt_called=called((3 * 24, False)))
    history.zones["climate.floor"] = zone(on=[(3 * 24, 1.0)])
    found = zones_call([FLOOR, SWITCH], VtThresholds(devices=2, power_w=800.0), history, NOW)
    assert [view.zone_id for view in found] == ["climate.floor", "climate.office"]
    floor, office = found
    assert floor.call.answer is CallAnswer.NEVER
    assert floor.day == Wait(DAY, DAY, DAY)
    assert floor.week == Wait(3 * DAY, 3 * DAY, 3 * DAY)
    assert office.call.answer is CallAnswer.FROM
    assert (office.day, office.week) == (None, None)
    # VT's activation delay, where known, leaves its first minutes out of each wait.
    delayed = zones_call([FLOOR], VtThresholds(devices=2, power_w=800.0), history, NOW, grace_s=600)
    assert delayed[0].day == Wait(DAY, DAY, DAY)  # one wait, begun before the window
    assert delayed[0].week == Wait(3 * DAY, 3 * DAY, 3 * DAY - 600)
