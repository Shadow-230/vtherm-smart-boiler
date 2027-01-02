"""W62: the low-flow warning reads the valves and relays as they stand (``plan-0.3.md``,
section B), through Home Assistant: the warning raised after 3 minutes of the burner burning (5
from the flame going out or never known, 8 of the stretch at the latest; the owner, 2027-01-01)
with relays and valves together all closed and the pump on, cleared by one relay on or one valve
above 5 %, held while a valve is lost — its entity still available —, and a boiler under control
that gets the very same writes whatever the valves read when the limit of open valves is "alarm
only": the warning only informs. With "hold heating and alarm" the same closed valves turn heating
off at 3 minutes too, and the warning comes.

The rig — the gateway, VT's zones and the boiler signals as fakes — is the control tests'.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.alarms import (
    HELD,
    LOW_FLOW_HOLD_S,
    UNKNOWN_HOLD_S,
    Alarm,
    AlarmKind,
)
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import BOILER_ENTITIES
from .test_control import (  # the rig fixture comes with them
    EXPECTED,
    STRAIGHT_CIRCUIT,
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
)
from .valve_guard_house import House, lose, open_house, valve_room

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

PUMP = BOILER_ENTITIES[Signal.PUMP_RUNNING]
MINUTE = 60.0


def with_pump(rig: Rig, **control: Any) -> dict[str, Any]:
    """The rig's entry options with the pump's signal mapped, and the pump reported on — an
    entity with no state before the set-up would leave the feature inactive for the pump."""
    rig.hass.states.async_set(PUMP, "on")
    entry_options = options(rig.zones, **control)
    entry_options["signals"][Signal.PUMP_RUNNING.value] = PUMP
    return entry_options


async def run(rig: Rig, seconds: float, pump: bool = True) -> None:
    """The clock on in half-minute steps, the pump's signal reported each time and the
    coordinator's alarms read each time."""
    assert rig.entry is not None
    for _ in range(int(seconds // 30)):
        rig.hass.states.async_set(PUMP, "on" if pump else "off")
        await rig.advance(30, step=30)
        await rig.entry.runtime_data.async_refresh()
        await rig.hass.async_block_till_done()


def low_flow(rig: Rig) -> Alarm:
    assert rig.entry is not None
    return rig.entry.runtime_data.data.alarms[AlarmKind.LOW_FLOW]


def features(rig: Rig) -> dict[str, Any]:
    return dict(rig.state("sensor", "features").attributes)


def lost(index: int, reading: str | None) -> Callable[[Rig, list[str]], None]:
    """What happens to one device of the house (0 the relay, 1 the valve, 2 the regulated valve)
    before the set-up: its entity reads ``reading``, or has no state at all."""

    def change(rig: Rig, entities: list[str]) -> None:
        if reading is None:
            rig.hass.states.async_remove(entities[index])
        else:
            rig.hass.states.async_set(entities[index], reading, {"min": 0, "max": 100})

    return change


async def closed_house(
    rig: Rig, before: Callable[[Rig, list[str]], None] | None = None
) -> list[str]:
    """Three rooms, none taking water: one on a valve at 0, one on a valve VT regulates, held at
    2 % of its opening (a minimum opening: the share VT tells is of no matter), and one on a
    relay that is off, VT saying no device is active. The pump runs and the burner burns (with
    the flame out or not known the warning waits 5 minutes from then, not 3). Returns the relay's
    and both valves' entities."""
    rig.flame = True
    zones = rig.zones
    zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    (valve,) = zones.give_valves("living", 0)
    zones.add("den", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    (regulated,) = zones.give_valves("den", 2, kind="over_climate_valve")
    zones.add("bath", hvac_action="idle", on_percent=0.0)
    (relay,) = zones.give_relays("bath", ["off"], device_active=False)
    entities = [relay, valve, regulated]
    if before is not None:
        before(rig, entities)  # a device lost from the start, before the first judgement
    await set_up(rig, add_entry(rig, with_pump(rig)))
    return entities


def flame_before_start(flame: bool | None) -> Callable[[Rig, list[str]], None]:
    """What happens to the flame before the set-up: it reads ``flame`` from the start."""

    def change(rig: Rig, _entities: list[str]) -> None:
        rig.flame = flame

    return change


async def test_closed_valves_and_relays_together_raise_the_warning_after_three_minutes(
    rig: Rig,
) -> None:
    """Valves and relays are one set: all closed with the pump on and the burner burning, the
    warning waits 3 minutes (``LOW_FLOW_BURNING_S``) and then comes — an alarm entity on, a
    warning, with the widest way (here 2 %)."""
    from custom_components.vtherm_smart_boiler.core import alarms

    await closed_house(rig)
    assert features(rig)["low_flow"] == "available"
    await run(rig, 2.5 * MINUTE)
    waiting = low_flow(rig)
    assert (waiting.active, waiting.reason) == (False, None)
    assert waiting.value == pytest.approx(0.02)
    assert rig.state("binary_sensor", "alarm_low_flow").state == "off"
    await run(rig, MINUTE)
    assert alarms.LOW_FLOW_BURNING_S == 3 * MINUTE
    assert LOW_FLOW_HOLD_S == 5 * MINUTE
    on = low_flow(rig)
    assert on.active is True
    assert rig.state("binary_sensor", "alarm_low_flow").state == "on"


async def test_a_flame_that_goes_out_gives_five_minutes_from_the_flame_going_out(
    rig: Rig,
) -> None:
    """The burner burned a minute over shut ways and went out, the pump running on: the warning
    comes 5 minutes after the flame went out, not 3 from the start and not 5 from it."""
    await closed_house(rig)
    await run(rig, MINUTE)
    assert low_flow(rig).active is False
    rig.flame = False
    await run(rig, 4.5 * MINUTE)
    assert low_flow(rig).active is False
    await run(rig, MINUTE)
    assert low_flow(rig).active is True


async def test_a_flame_lost_in_the_middle_of_a_burn_leaves_the_three_minutes_as_they_were(
    rig: Rig,
) -> None:
    """The flame's entity goes unavailable a minute into the burn: not known is neither lit nor
    out, the phase goes on as it was — the warning still at 3 minutes."""
    await closed_house(rig)
    await run(rig, MINUTE)
    rig.flame = None
    await run(rig, 1.5 * MINUTE)
    assert low_flow(rig).active is False
    await run(rig, MINUTE)
    assert low_flow(rig).active is True


async def test_a_flame_that_is_never_known_gives_five_minutes(rig: Rig) -> None:
    """No flame reading at all: the 5 minutes of the rule, as before — not 3."""
    await closed_house(rig, flame_before_start(None))
    await run(rig, 4.5 * MINUTE)
    assert low_flow(rig).active is False
    await run(rig, MINUTE)
    assert low_flow(rig).active is True


@pytest.mark.parametrize("reading", ["abc", "nan", "1.5", "maybe", "-3", "unavailable", "unknown"])
async def test_a_flame_reading_that_is_no_on_or_off_gives_five_minutes_not_three(
    rig: Rig, reading: str
) -> None:
    """The flame's entity says something that is neither on nor off: not known, so the 5 minutes
    of the rule — the warning is not early on a guess that the burner burns."""

    def junk(rig: Rig, _entities: list[str]) -> None:
        rig.flame_reported = False  # the rig's own reports leave the flame's entity alone
        rig.hass.states.async_set(BOILER_ENTITIES[Signal.FLAME], reading)

    await closed_house(rig, junk)
    await run(rig, 4.5 * MINUTE)
    assert low_flow(rig).active is False
    await run(rig, MINUTE)
    assert low_flow(rig).active is True


async def test_a_flame_that_lights_after_a_run_on_gets_three_minutes_from_the_light(
    rig: Rig,
) -> None:
    """Out from the start for 4 minutes (under the 5), then the burner lights over shut ways: a
    new phase, 3 minutes from the light — not at once, and not 5 from the start."""
    await closed_house(rig, flame_before_start(False))
    await run(rig, 4 * MINUTE)
    assert low_flow(rig).active is False
    rig.flame = True
    await run(rig, 1.5 * MINUTE)
    assert low_flow(rig).active is False
    await run(rig, 2 * MINUTE)
    assert low_flow(rig).active is True


async def test_a_flame_that_goes_on_and_off_every_minute_gives_the_warning_at_eight_minutes(
    rig: Rig,
) -> None:
    """No phase lasts its own time; the whole stretch's 8 minutes bring the warning — not
    before."""
    await closed_house(rig)
    for minute in range(7):
        rig.flame = minute % 2 == 0
        await run(rig, MINUTE)
    assert low_flow(rig).active is False
    for minute in range(7, 9):
        rig.flame = minute % 2 == 0
        await run(rig, MINUTE)
    assert low_flow(rig).active is True


async def test_a_warning_given_stays_while_the_flame_goes_out_and_is_lost(rig: Rig) -> None:
    await closed_house(rig)
    await run(rig, 4 * MINUTE)
    given = low_flow(rig)
    assert given.active is True
    for flame in (False, None, True):
        rig.flame = flame
        await run(rig, MINUTE)
        now = low_flow(rig)
        assert (now.active, now.since) == (True, given.since)


@pytest.mark.parametrize(
    ("flame", "wait_min"), [(True, 3), (False, 5), (None, 5)], ids=["burning", "out", "unknown"]
)
async def test_hot_water_over_closed_ways_is_never_a_low_flow_and_the_wait_begins_after_it(
    rig: Rig, flame: bool | None, wait_min: int
) -> None:
    """L71: every valve shut, the pump running, the boiler heats water for 10 minutes — longer than
    the warning's longest stretch (8 minutes). The warning's alarm is not on at any moment of it,
    and not once the draw ends: it comes only after its own time, counted from the end of the draw
    (3 minutes of a burning flame, else 5), not from the start of the stretch."""
    await closed_house(rig)
    rig.flame = flame
    rig.dhw = True
    await run(rig, 30)
    for _ in range(20):
        await run(rig, 30)
        assert rig.state("binary_sensor", "alarm_low_flow").state != "on"
        assert low_flow(rig).active is not True
    assert low_flow(rig).reason in (HELD, "hot_water")  # held as it was, then not judged
    assert features(rig)["low_flow"] == "available"
    rig.dhw = False
    await run(rig, (wait_min - 0.5) * MINUTE)
    assert rig.state("binary_sensor", "alarm_low_flow").state != "on"
    assert low_flow(rig).active is not True
    await run(rig, MINUTE)
    assert low_flow(rig).active is True
    assert rig.state("binary_sensor", "alarm_low_flow").state == "on"


async def test_hot_water_that_comes_and_goes_keeps_the_warning_from_ever_being_judged_long(
    rig: Rig,
) -> None:
    """L71, mixed up: a draw of a minute in every two and a half, for fifty minutes, over closed
    ways. The wait begins anew at each end of a draw and never reaches its 3 minutes: no warning.
    Once the draws stop, the warning comes 3 minutes after the last."""
    await closed_house(rig)
    for _ in range(20):
        rig.dhw = True
        await run(rig, MINUTE)
        rig.dhw = False
        await run(rig, 1.5 * MINUTE)
        assert rig.state("binary_sensor", "alarm_low_flow").state != "on"
    assert low_flow(rig).active is not True
    await run(rig, 2.5 * MINUTE)
    assert low_flow(rig).active is True


@pytest.mark.parametrize("dhw", ["unavailable", "unknown", "abc"])
async def test_hot_water_that_cannot_be_read_is_not_a_low_flow_either(rig: Rig, dhw: str) -> None:
    """A boiler with hot water whose hot-water signal cannot be read: nobody can say the closed
    ways are no draw's: the warning never comes."""
    await closed_house(rig)
    rig.hass.states.async_set(BOILER_ENTITIES[Signal.DHW_ACTIVE], dhw)
    rig.dhw = None  # the rig's own reports leave the signal alone
    for _ in range(20):
        rig.hass.states.async_set(BOILER_ENTITIES[Signal.DHW_ACTIVE], dhw)
        await run(rig, MINUTE)
        assert rig.state("binary_sensor", "alarm_low_flow").state != "on"
    assert low_flow(rig).active is not True


@pytest.mark.parametrize("how", ["relay_on", "valve_above", "regulated_valve_above"])
async def test_one_relay_on_or_one_valve_above_five_percent_clears_the_warning(
    rig: Rig, how: str
) -> None:
    relay, valve, regulated = await closed_house(rig)
    await run(rig, 6 * MINUTE)
    assert low_flow(rig).active is True
    if how == "relay_on":
        rig.hass.states.async_set(relay, "on")
        rig.zones.say_device_active("bath", True)
    elif how == "valve_above":
        rig.hass.states.async_set(valve, "6", {"min": 0, "max": 100})
    else:
        rig.hass.states.async_set(regulated, "6", {"min": 0, "max": 100})
    await run(rig, 30)
    cleared = low_flow(rig)
    assert (cleared.active, cleared.since) == (False, None)
    assert rig.state("binary_sensor", "alarm_low_flow").state == "off"


async def test_a_valve_at_exactly_five_percent_is_still_closed(rig: Rig) -> None:
    """The limit is unchanged: above 5 % is open, 5 % is not."""
    _, valve, _ = await closed_house(rig)
    rig.hass.states.async_set(valve, "5", {"min": 0, "max": 100})
    await run(rig, 6 * MINUTE)
    assert low_flow(rig).active is True


async def test_a_valve_share_that_says_open_over_a_closed_valve_does_not_hide_the_warning(
    rig: Rig,
) -> None:
    """The missed warning of 0.3.0: VT's share (here 60 %, the rig's own) says open while the
    valve VT really sends stands closed (an opening threshold holds a small share back). The
    warning reads the valve."""
    await closed_house(rig)
    rig.zones.set("living", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    await run(rig, 6 * MINUTE)
    assert low_flow(rig).active is True


async def test_a_valve_open_over_a_share_of_zero_clears_the_warning(rig: Rig) -> None:
    """The false warning of 0.3.0: VT's share 0 over a valve that stands open (a maximum closing
    keeps a floor under it, a minimum opening lifts it)."""
    _, valve, _ = await closed_house(rig)
    await run(rig, 6 * MINUTE)
    assert low_flow(rig).active is True
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    rig.hass.states.async_set(valve, "40", {"min": 0, "max": 100})
    await run(rig, 30)
    assert low_flow(rig).active is False


async def test_a_valve_lost_holds_the_warning_with_its_entity_still_available(rig: Rig) -> None:
    """A valve or relay unavailable for a while leaves the feature available and the alarm held
    as it was — on, with its first ``since`` —, never off and never unavailable; after an hour it
    is unknown. Back at 0, it is the same warning, not a new wait."""
    relay, valve, _ = await closed_house(rig)
    await run(rig, 6 * MINUTE)
    before = low_flow(rig)
    assert before.active is True
    rig.hass.states.async_set(valve, "unavailable")
    await run(rig, 5 * MINUTE)
    held = low_flow(rig)
    assert (held.active, held.reason, held.since) == (True, HELD, before.since)
    assert features(rig)["low_flow"] == "available"
    assert rig.state("binary_sensor", "alarm_low_flow").state == "on"
    rig.hass.states.async_set(valve, "0", {"min": 0, "max": 100})
    await run(rig, 30)
    again = low_flow(rig)
    assert (again.active, again.since) == (True, before.since)
    rig.hass.states.async_set(relay, "unavailable")
    await run(rig, UNKNOWN_HOLD_S + 2 * MINUTE)
    gone = low_flow(rig)
    assert (gone.active, gone.reason) == (None, "zone_without_valve")
    assert features(rig)["low_flow"] == "available"
    assert rig.state("binary_sensor", "alarm_low_flow").state != "unavailable"


async def test_a_valve_lost_beside_an_open_one_does_not_hold_the_warning(rig: Rig) -> None:
    """An open way settles it: the warning clears at once though another valve is lost — until
    now a lost valve kept its last share and the warning stayed an hour with a valve wide open."""
    _, valve, regulated = await closed_house(rig)
    await run(rig, 6 * MINUTE)
    assert low_flow(rig).active is True
    rig.hass.states.async_set(valve, "unavailable")
    rig.hass.states.async_set(regulated, "30", {"min": 0, "max": 100})
    await run(rig, 30)
    cleared = low_flow(rig)
    assert (cleared.active, cleared.reason) == (False, None)


@pytest.mark.parametrize("reading", ["unavailable", "unknown", "abc", "nan", "-3", "101", None])
async def test_a_valve_lost_from_the_start_never_raises_the_warning_from_the_closed_rooms(
    rig: Rig, reading: str | None
) -> None:
    """Negative: the lost valve may be the open one — the others closed, however long, the
    warning is never raised: not judged, nothing known before, so unknown at once, with its
    reason."""
    await closed_house(rig, lost(1, reading))
    await run(rig, 20 * MINUTE)
    alarm = low_flow(rig)
    assert (alarm.active, alarm.reason) == (None, "zone_without_valve")
    assert features(rig)["low_flow"] == "available"


@pytest.mark.parametrize("reading", ["unavailable", "unknown", None])
async def test_a_relay_lost_never_closes_the_way_and_never_raises_the_warning(
    rig: Rig, reading: str | None
) -> None:
    """Negative: VT says "none active" also of a relay it cannot read — a relay lost, or one on
    that VT does not see, is a way not known, not a closed one."""
    relay, _, _ = await closed_house(rig, lost(0, reading))
    await run(rig, 20 * MINUTE)
    assert low_flow(rig).active is None
    rig.hass.states.async_set(relay, "on")  # on while VT says none is active: still not known
    await run(rig, 20 * MINUTE)
    assert low_flow(rig).active is None


async def outside_house(rig: Rig, device: str) -> list[str]:
    """One room on a valve at 0, and a thermostat outside the boiler on purpose — a radiator the
    user left open as the circuit's bypass, marked on its circuit — on a relay (``relay_on`` /
    ``relay_off``) or on a valve that cannot be read (``valve_lost``). The pump runs, the burner
    burns."""
    rig.flame = True
    zones = rig.zones
    zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    zones.give_valves("living", 0)
    stairs = zones.add("stairs", hvac_action="idle", on_percent=0.0)
    zones.configure("stairs", used_by_controls_central_boiler=False)
    if device == "valve_lost":
        zones.give_valves("stairs", "unavailable")
    else:
        zones.give_relays("stairs", ["on" if device == "relay_on" else "off"])
        zones.say_device_active("stairs", device == "relay_on")
    entry_options = with_pump(rig)
    entry_options["circuits"] = [{**STRAIGHT_CIRCUIT, "outside_boiler": [stairs]}]
    await set_up(rig, add_entry(rig, entry_options))
    return [stairs]


async def test_an_outside_relay_that_is_on_is_a_way_for_the_water(rig: Rig) -> None:
    """A thermostat outside the boiler on purpose, on a relay that VT says is active, is an open
    way: with the room's valve closed the warning does not come."""
    await outside_house(rig, "relay_on")
    await run(rig, 17 * MINUTE)
    alarm = low_flow(rig)
    assert (alarm.active, alarm.reason) == (False, None)
    assert alarm.value == 1.0


async def test_an_outside_relay_that_is_off_is_a_closed_way(rig: Rig) -> None:
    """The same relay off, VT saying no device is active and the relay reading its own "off":
    closed with the rest — the warning comes after 3 minutes of the burner burning."""
    await outside_house(rig, "relay_off")
    await run(rig, 2 * MINUTE)
    assert low_flow(rig).active is False
    await run(rig, 1.5 * MINUTE)
    assert low_flow(rig).active is True


async def test_an_outside_valve_that_cannot_be_read_leaves_the_warning_unjudged(rig: Rig) -> None:
    """Negative: the open radiator's valve lost — it may be the open way — and the room's valve
    closed: not judged, never raised."""
    await outside_house(rig, "valve_lost")
    await run(rig, 20 * MINUTE)
    alarm = low_flow(rig)
    assert (alarm.active, alarm.reason) == (None, "zone_without_valve")


async def test_a_pump_that_is_off_raises_no_warning_over_closed_ways(rig: Rig) -> None:
    await closed_house(rig)
    await run(rig, 20 * MINUTE, pump=False)
    assert low_flow(rig).active is False


async def test_a_pump_that_stops_clears_the_warning_even_with_a_valve_lost(rig: Rig) -> None:
    """A pump known to stand still settles it as no low flow, whatever cannot be read: the
    raised warning clears at once, not held."""
    _, valve, _ = await closed_house(rig)
    await run(rig, 6 * MINUTE)
    assert low_flow(rig).active is True
    rig.hass.states.async_set(valve, "unavailable")
    await run(rig, MINUTE, pump=False)
    cleared = low_flow(rig)
    assert (cleared.active, cleared.reason) == (False, None)


async def test_a_room_that_cannot_tell_leaves_the_feature_inactive(rig: Rig) -> None:
    """A plain thermostat head (an ``over_climate`` whose valve VT does not regulate) gives no
    opening and no relay: the warning is inactive for the house, as before — however the other
    rooms read."""
    zones = rig.zones
    zones.give_valves("living", 0)
    zones.add("head", hvac_action="idle", on_percent=0.0)
    zones.configure(
        "head",
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=["climate.fake_head_trv"],
    )
    await set_up(rig, add_entry(rig, with_pump(rig)))
    attributes = features(rig)
    assert attributes["low_flow"] == "inactive"
    assert attributes["low_flow_missing"] == ["valve_openings"]
    assert rig.state("binary_sensor", "alarm_low_flow").state == "unavailable"


async def test_a_valve_lost_at_the_start_leaves_the_feature_available(rig: Rig) -> None:
    """The feature is judged by the rooms' kinds, never by the reading of the moment: a valve
    unavailable at the start is a room that can tell."""
    rig.zones.give_valves("living", "unavailable")
    await set_up(rig, add_entry(rig, with_pump(rig)))
    attributes = features(rig)
    assert attributes["low_flow"] == "available"
    assert "low_flow_missing" not in attributes or attributes["low_flow_missing"] == []


async def test_a_boiler_under_control_gets_the_very_same_writes_whatever_the_valves_read(
    rig: Rig,
) -> None:
    """The warning only informs: the same rooms — the rig's, calling by VT's share — with the
    pump running and the valve closed past the 5 minutes (the warning is on), then the valve
    entity open, unavailable, nonsense, gone, or with a ``max`` too large for a float, give the
    boiler the same writes, minute by minute: the curve's setpoint kept alive, heating on."""
    rig.flame = True
    rig.zones.give_valves("living", 0)
    await set_up(rig, add_entry(rig, with_pump(rig)))
    await rig.switch(True)
    assert rig.gateway.calls[:2] == [("setpoint", EXPECTED), ("ch", True)]
    await run(rig, 6 * MINUTE)
    assert low_flow(rig).active is True  # the warning is on while control heats
    assert rig.state("sensor", "control_state").state == "heating"
    phases: list[list[tuple[str, Any]]] = []
    readings: list[tuple[str | None, object]] = [
        ("0", 100),
        ("60", 100),
        ("unavailable", 100),
        ("abc", 100),
        ("-5", 100),
        ("101", 100),
        (None, 100),
        ("40", 10**400),
        ("0", 100),
    ]
    for reading, maximum in readings:
        if reading is None:
            rig.hass.states.async_remove("number.fake_living_valve_0")
        else:
            rig.zones.valve_maximum["living"] = maximum
            rig.zones.set_valve("living", reading)
        mark = len(rig.gateway.calls)
        await run(rig, MINUTE)
        phases.append(rig.gateway.calls[mark:])
        assert rig.state("sensor", "control_state").state == "heating", reading
    assert phases[0], "control wrote nothing"
    assert all(call in (("setpoint", EXPECTED), ("ch", True)) for call in phases[0])
    for phase in phases[1:]:
        assert phase == phases[0]
    assert rig.gateway.setpoints()
    assert set(rig.gateway.setpoints()) == {EXPECTED}


# --- the limit of open valves as a choice: what the boiler is written (2027-01-01) ----------------
#
# The same closed valves over a burning boiler, the limit's wait W at 10 minutes (as with relays):
# "hold heating and alarm" turns heating off at 3 minutes — the time the alarm comes — and not at
# W; "alarm only" writes the boiler exactly as before and the alarm comes at 3 minutes.


async def watch(rig: Rig, seconds: float, every: float = 10.0) -> None:
    """The clock on, the pump's signal reported each step and the alarms read each step."""
    assert rig.entry is not None
    for _ in range(int(seconds // every)):
        rig.hass.states.async_set(PUMP, "on")
        await rig.advance(every, step=every)
        await rig.entry.runtime_data.async_refresh()
        await rig.hass.async_block_till_done()


async def burning_house(rig: Rig, *, hold: bool, rooms: int = 1) -> House:
    """The burner burns on the valves' 60 %, VT calling, the pump running, the limit's wait 10
    minutes, and the limit chosen as ``hold`` says (stored ``True``: hold and alarm)."""
    rig.flame = True
    rig.hass.states.async_set(PUMP, "on")
    valve_room(rig, "living", 60)
    if rooms == 2:
        valve_room(rig, "den", 60)

    def map_pump(entry_options: dict[str, Any]) -> None:
        entry_options["signals"][Signal.PUMP_RUNNING.value] = PUMP

    house = await open_house(rig, "water", guard=hold, wait=10, change=map_pump)
    await watch(rig, MINUTE)
    assert house.heats()
    assert low_flow(rig).active is False
    return house


async def test_all_shut_while_it_burns_with_hold_and_alarm_turns_heating_off_at_three_minutes(
    rig: Rig,
) -> None:
    """The only valve shuts in a burn, VT still calling, W 10 minutes: heating goes off at 3
    minutes of it — not at 10 — and the alarm comes at the same time. Nothing is written to light
    the boiler again, and nothing beyond the plugin's own calls."""
    house = await burning_house(rig, hold=True)
    rig.zones.set_valve("living", 0)
    await watch(rig, 2.5 * MINUTE)
    assert house.heats()  # not yet: under 3 minutes
    assert low_flow(rig).active is False
    await watch(rig, MINUTE)
    assert not house.heats()  # held at 3 minutes, though W is 10
    assert low_flow(rig).active is True
    assert house.held().state == "on"
    assert "valves_too_closed" in house.reasons()
    sent = house.mark()
    await watch(rig, 5 * MINUTE)
    assert not house.lit(sent)
    assert not house.heats()
    assert low_flow(rig).active is True
    house.only_own_calls()


async def test_all_shut_while_it_burns_with_alarm_only_keeps_heating_and_warns_at_three_minutes(
    rig: Rig,
) -> None:
    """The same house with "alarm only": the alarm comes at 3 minutes and the boiler is written
    as before — heating goes on, nothing turns it off."""
    house = await burning_house(rig, hold=False)
    sent = house.mark()
    rig.zones.set_valve("living", 0)
    await watch(rig, 2.5 * MINUTE)
    assert house.heats()
    assert low_flow(rig).active is False
    await watch(rig, MINUTE)
    assert low_flow(rig).active is True
    assert house.heats()
    await watch(rig, 6 * MINUTE)
    assert house.heats()
    assert low_flow(rig).active is True
    assert ("ch", False) not in house.record()[sent:]  # nothing turned the heating off
    house.only_own_calls()


async def test_with_a_valve_that_cannot_be_read_the_hold_waits_for_w_and_no_alarm_is_judged(
    rig: Rig,
) -> None:
    """Negative: one room shut, the other's valve lost — it may be the open way: no hold at 3
    minutes (W alone, 10), and the alarm is not judged; at W the hold comes all the same."""
    house = await burning_house(rig, hold=True, rooms=2)
    rig.zones.set_valve("living", 0)
    lose(rig, "den")
    await watch(rig, 5 * MINUTE)
    assert house.heats()
    assert low_flow(rig).active is not True  # not judged: held as it was, never raised
    await watch(rig, 6 * MINUTE)
    assert not house.heats()


# --- a circuit run by other automation with its own way for the water --------------------------


async def circuit_house(
    rig: Rig,
    *,
    asks: str | None = "on",
    way: str | None = None,
    own_way: bool = True,
    control: bool = False,
    opening: float = 0.0,
) -> None:
    """One room on a valve at ``opening`` (nobody calls through it), the pump running, the burner
    burning, and a tank run by other automation that asks by its entity (``asks``: its state,
    ``None``: no state) and is ticked "Has its own way for the water" (``own_way``), its way open
    read from the entity ``way`` (its state: given as ``way``, ``None``: no entity named)."""
    from .test_control import FLOOR_ASKS
    from .valve_guard_house import WAY, with_tank

    rig.flame = True
    valve_room(rig, "living", opening, asks=False)
    if asks is None:
        rig.hass.states.async_remove(FLOOR_ASKS)
    else:
        rig.hass.states.async_set(FLOOR_ASKS, asks)
    more: dict[str, Any] = {"own_way": own_way}
    if way is not None:
        rig.hass.states.async_set(WAY, way)
        more["own_way_entity"] = WAY
    entry_options = with_pump(rig)
    entry_options["circuits"] = with_tank(**more)
    listed = entry_options["circuits"][0]["id"]
    entry_options["zones"] = [
        {"entity_id": entity, "circuit": listed} for entity in rig.zones.entities.values()
    ]
    await set_up(rig, add_entry(rig, entry_options))
    if control:
        await rig.switch(True)


both = pytest.mark.parametrize("control", [False, True], ids=["control_off", "control_on"])


@both
@pytest.mark.parametrize("way", [None, "on", "open"], ids=["no_entity", "on", "open"])
async def test_a_circuit_that_asks_with_its_own_way_open_leaves_shut_rooms_unjudged(
    rig: Rig, control: bool, way: str | None
) -> None:
    """Every room shut, the pump running, the burner burning, and a tank that asks has its own
    way for the water (no entity to say otherwise, or one that says open): the water has a way,
    no warning comes however long — not judged, and the reason says why."""
    await circuit_house(rig, way=way, control=control)
    await run(rig, 12 * MINUTE)
    alarm = low_flow(rig)
    assert alarm.active is not True
    assert (alarm.active, alarm.reason) == (None, "circuit_own_way")


@both
@pytest.mark.parametrize(
    ("asks", "way", "own_way"),
    [
        ("on", "off", True),  # its way is shut
        ("on", "closed", True),
        ("on", "opening", True),  # "opening" is not open yet
        ("on", "unavailable", True),  # its way cannot be read
        ("on", "unknown", True),
        ("off", None, True),  # it does not ask
        ("off", "on", True),
        ("unavailable", None, True),  # its request cannot be read
        ("unknown", None, True),
        (None, None, True),  # its request entity is gone
        ("on", None, False),  # it asks but is not ticked
        ("on", "on", False),  # an entity's open way alone passes nothing
    ],
    ids=str,
)
async def test_a_circuit_that_does_not_pass_leaves_the_warning_as_before(
    rig: Rig, control: bool, asks: str | None, way: str | None, own_way: bool
) -> None:
    """Its way shut, its way or request unreadable, not asking, or not ticked: judged as before —
    the warning after 3 minutes of the burner burning, never the circuit's reason."""
    await circuit_house(rig, asks=asks, way=way, own_way=own_way, control=control)
    await run(rig, 2.5 * MINUTE)
    assert low_flow(rig).active is False
    assert low_flow(rig).reason != "circuit_own_way"
    await run(rig, MINUTE)
    assert low_flow(rig).active is True


@both
async def test_a_room_with_an_open_way_settles_it_beside_a_circuit_that_asks(
    rig: Rig, control: bool
) -> None:
    await circuit_house(rig, control=control, opening=60.0)
    await run(rig, 6 * MINUTE)
    alarm = low_flow(rig)
    assert (alarm.active, alarm.reason) == (False, None)


@both
async def test_a_pump_that_stands_still_is_off_beside_a_circuit_that_asks(
    rig: Rig, control: bool
) -> None:
    await circuit_house(rig, control=control)
    await run(rig, 6 * MINUTE, pump=False)
    alarm = low_flow(rig)
    assert alarm.active is False
    assert alarm.reason != "circuit_own_way"


@both
async def test_a_warning_already_on_is_held_while_the_circuit_asks_and_the_wait_begins_anew(
    rig: Rig, control: bool
) -> None:
    """The warning given at 3 minutes. The tank begins to ask with its way open: held (on, reason
    ``held``), as with hot water. It stops: the warning is the same stretch's, given and still on
    (PB-64: a warning once given stays to the end of its stretch, it is never raised afresh)."""
    from .test_control import FLOOR_ASKS

    await circuit_house(rig, asks="off", control=control)
    await run(rig, 3.5 * MINUTE)
    given = low_flow(rig)
    assert given.active is True
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    await run(rig, 2 * MINUTE)
    held = low_flow(rig)
    assert (held.active, held.reason) == (True, HELD)
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    await run(rig, 2 * MINUTE)
    after = low_flow(rig)
    assert (after.active, after.reason) == (True, None)
    assert after.since == given.since  # the same stretch's warning, not a new one


async def test_a_circuit_that_stops_asking_lets_the_warning_come_again(rig: Rig) -> None:
    from .test_control import FLOOR_ASKS

    await circuit_house(rig)
    await run(rig, 10 * MINUTE)
    assert low_flow(rig).reason == "circuit_own_way"
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    await run(rig, 2.5 * MINUTE)
    assert low_flow(rig).active is False
    await run(rig, MINUTE)
    assert low_flow(rig).active is True


async def test_a_way_that_closes_lets_the_warning_come_again(rig: Rig) -> None:
    from .valve_guard_house import WAY

    await circuit_house(rig, way="on")
    await run(rig, 10 * MINUTE)
    assert low_flow(rig).reason == "circuit_own_way"
    rig.hass.states.async_set(WAY, "off")
    await run(rig, 2.5 * MINUTE)
    assert low_flow(rig).active is False
    await run(rig, MINUTE)
    assert low_flow(rig).active is True
