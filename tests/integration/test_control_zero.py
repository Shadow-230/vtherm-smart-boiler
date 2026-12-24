"""W32 (R6.4): a setpoint read back as 0 for a moment is not another controller — through the whole
path, on a device that holds its value and on one whose value lapses.

Until it has lasted 2 minutes (``CONFIRM_TIMEOUT_S``) a 0 is not judged: it uses up neither the
day's one rewrite nor the count of fall-backs, ends no rewrite that waits, and is no value from
before the plugin. It is answered all the same: at its second step the setpoint and heating on/off
are sent again, once per spell. The fourth separate 0 within an hour is judged as before, however
short. Asserted at control's level: what is sent to the boiler, whether control steps aside, the
alarms; the boiler is never sent 0 for it.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import pytest

from .probe_support import FloorNumber, guard, start_ems_esp, start_held
from .test_control import (
    FakeSwitch,
    Rig,
    rig,  # noqa: F401
    unit_of,
)
from .test_control_probe import attributes, boiler

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def held_boiler(rig: Rig) -> tuple[FloorNumber, FakeSwitch, float]:
    """A device that keeps its value and a heating switch; control on and the request written.
    Nothing is warmer than asked for: the boiler has no lowest water here."""
    number = boiler(rig, floor=None)
    switch = await start_held(rig, number, "other_entity")
    await rig.advance(60)
    return number, switch, number.attempts[0]


async def zero_for(rig: Rig, number: FloorNumber, seconds: float) -> None:
    """The boiler reports 0 for ``seconds`` (whole steps of 10 s), then shows what it was given."""
    number.shown_zero = True
    number.show()
    await rig.advance(seconds)
    number.shown_zero = False
    number.show()
    await rig.advance(10)


def judged(rig: Rig) -> bool:
    """Whether control took the 0 for another controller: the day's rewrite used, a fall-back
    counted, control stepped aside."""
    state = guard(rig)
    return bool(
        state.rewritten_at is not None
        or state.fallbacks
        or rig.state("binary_sensor", "alarm_outside_change").state == "on"
    )


def stepped_aside(rig: Rig) -> bool:
    return rig.state("binary_sensor", "alarm_outside_change").state == "on"


# --- one step, 20 seconds, just under and just over 2 minutes -------------------------------------


async def test_a_zero_for_one_step_is_not_answered_nor_judged(rig: Rig) -> None:
    number, switch, _request = await held_boiler(rig)
    sent, heated = len(number.attempts), len(switch.writes)
    await zero_for(rig, number, 10)
    await rig.advance(60)
    assert number.attempts[sent:] == []  # nothing sent: it was gone before the second step
    assert len(switch.writes) == heated
    assert not judged(rig)


async def test_a_zero_for_20_seconds_sends_the_setpoint_and_heating_again_once(rig: Rig) -> None:
    """At its second step: the setpoint again, and heating on/off beside it — a device that holds
    its value would otherwise wait for its next refresh. Not another controller."""
    number, switch, request = await held_boiler(rig)
    sent, heated = len(number.attempts), len(switch.writes)
    await zero_for(rig, number, 20)
    assert number.attempts[sent:] == [request]  # once; never the 0 itself
    assert len(switch.writes) == heated + 1
    assert switch.writes[-1] is True
    assert not judged(rig)
    assert guard(rig).baseline != 0.0


@pytest.mark.parametrize("seconds", [30, 60, 110])
async def test_a_zero_just_under_2_minutes_is_answered_once_and_not_judged(
    rig: Rig, seconds: int
) -> None:
    """Once per spell of zeros, however long it lasts below the 2 minutes; the day's rewrite and
    the fall-back count stay unused, control does not step aside."""
    number, _switch, request = await held_boiler(rig)
    sent = len(number.attempts)
    await zero_for(rig, number, seconds)
    assert number.attempts[sent:] == [request]
    assert not judged(rig)
    await rig.advance(600)
    assert not judged(rig)
    assert set(number.attempts) == {request}
    assert rig.state("binary_sensor", "control").state == "on"


async def test_a_zero_that_lasts_2_minutes_is_judged_as_before(rig: Rig) -> None:
    """Just over the 2 minutes: another controller's value, written over once (the day's one
    rewrite); control does not step aside the first time."""
    number, _switch, request = await held_boiler(rig)
    number.shown_zero = True
    number.show()
    await rig.advance(130)
    assert guard(rig).rewritten_at is not None
    assert not stepped_aside(rig)
    assert request in number.attempts[-3:]
    number.shown_zero = False
    number.show()
    await rig.advance(120)
    assert rig.state("binary_sensor", "control").state == "on"
    assert 0.0 not in number.attempts


async def test_the_same_zero_on_a_device_whose_value_lapses_is_not_judged_either(rig: Rig) -> None:
    """EMS-ESP: the value is repeated like a keep-alive; a report of 0 for 20 seconds, or just
    under 2 minutes, is no other controller, and the request goes on being what is written."""
    number = boiler(rig, floor=None)
    await start_ems_esp(rig, number)
    await rig.advance(60)
    request = number.attempts[0]
    for seconds in (20, 110):
        await zero_for(rig, number, seconds)
        await rig.advance(60)
        assert not judged(rig)
    assert set(number.attempts) == {request}
    assert rig.state("binary_sensor", "control").state == "on"


# --- repeated zeros -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("gap", "judged_at_fourth"),
    [
        (60.0, True),  # a 0 of 20 s every minute: seen at the fourth
        (900.0, True),  # four within the hour
        (1300.0, False),  # the first leaves the hour before the fourth begins
    ],
)
async def test_the_fourth_separate_zero_within_an_hour_is_judged_however_short(
    rig: Rig, gap: float, judged_at_fourth: bool
) -> None:
    """Without this an automation writing 0 every minute would never be seen, as the plugin
    overwrites it within 30 seconds. The first three spells are answered and not judged."""
    number, _switch, _request = await held_boiler(rig)
    for i in range(1, 5):
        await zero_for(rig, number, 20)
        if i < 4:
            assert not judged(rig), i
            await rig.advance(gap - 30)
    await rig.advance(30)
    assert judged(rig) is judged_at_fourth
    assert 0.0 not in number.attempts
    if not judged_at_fourth:
        assert rig.state("binary_sensor", "control").state == "on"


async def test_a_zero_every_minute_without_end_is_seen_and_control_steps_aside(rig: Rig) -> None:
    """The fourth is judged, the one after that within the day gives the boiler back: the boiler
    is never left to be switched on and off without end."""
    number, _switch, _request = await held_boiler(rig)
    seen = False
    for _ in range(14):
        await zero_for(rig, number, 20)
        await rig.advance(30)
        seen = seen or stepped_aside(rig)
    assert seen
    assert unit_of(rig).stored()["latched"] is True
    assert number.attempts[-1] != 0.0  # given back below what was asked, never 0 for the fault


# --- the gateway, whose setpoint reads 0 after a reset -----------------------------------


async def gateway_zero_for(rig: Rig, seconds: float) -> None:
    rig.gateway.forced = 0.0
    rig.gateway.publish()
    await rig.advance(seconds)
    rig.gateway.forced = None
    rig.gateway.publish()
    await rig.advance(10)


@pytest.mark.parametrize("seconds", [20, 110])
async def test_a_gateway_that_reads_0_for_a_moment_is_not_another_controller(
    rig: Rig, seconds: int
) -> None:
    """A stand-alone gateway reads 0 after it restarts: under 2 minutes of it, control does not
    step aside, uses up no rewrite, and the setpoint and CH=1 are sent to it again."""
    from .test_control import start

    await start(rig)
    await rig.switch(True)
    await rig.advance(60)
    request = rig.gateway.setpoints()[0]
    sent = len(rig.gateway.calls)
    await gateway_zero_for(rig, seconds)
    again = rig.gateway.calls[sent:]
    assert ("setpoint", request) in again
    assert ("ch", True) in again
    assert 0.0 not in rig.gateway.setpoints()
    assert not judged(rig)
    await rig.advance(300)
    assert not judged(rig)
    assert rig.state("binary_sensor", "control").state == "on"


async def test_a_gateway_that_reads_0_for_2_minutes_is_judged_as_before(rig: Rig) -> None:
    from .test_control import start

    await start(rig)
    await rig.switch(True)
    await rig.advance(60)
    await gateway_zero_for(rig, 130)
    assert guard(rig).rewritten_at is not None
    assert not stepped_aside(rig)


# --- where a 0 must not count -----------------------------------------------------------------


async def test_a_zero_in_hot_water_is_not_judged_nor_answered(rig: Rig) -> None:
    """During a hot-water draw — and the 2 minutes after it — the boiler's setpoint says nothing."""
    number, switch, _request = await held_boiler(rig)
    rig.dhw = True
    rig.live()
    await rig.advance(30)
    sent, heated = len(number.attempts), len(switch.writes)
    number.shown_zero = True
    number.show()
    await rig.advance(150)  # long enough to be judged out of hot water, short of the refresh
    assert not judged(rig)
    assert number.attempts[sent:] == []
    number.shown_zero = False
    number.show()
    rig.dhw = False
    await rig.advance(300)
    assert not judged(rig)
    assert rig.state("binary_sensor", "control").state == "on"
    assert len(switch.writes) >= heated


async def test_a_short_zero_never_becomes_the_value_from_before_the_plugin(rig: Rig) -> None:
    """Once the plugin has sent, a 0 is the boiler's value from before only after 2 minutes of it;
    a short one is not. The hand-back after it does not release to 0."""
    number, _switch, _request = await held_boiler(rig)
    baseline = guard(rig).baseline
    await zero_for(rig, number, 20)
    assert guard(rig).baseline == baseline
    assert guard(rig).baseline != 0.0
    await rig.switch(False)
    assert number.attempts[-1] != 0.0


async def test_a_zero_that_turns_into_another_value_is_judged_for_that_value(rig: Rig) -> None:
    """0 for a moment, then 41 °C that stays: the 0 is not judged, the 41 is (another controller:
    written over once). The two do not add up to a hand-back."""
    number, _switch, _request = await held_boiler(rig)
    number.shown_zero = True
    number.show()
    await rig.advance(30)
    assert not judged(rig)
    number.shown_zero = False
    number.forced = 41.0
    number.show()
    await rig.advance(120)
    assert guard(rig).rewritten_at is not None
    assert not stepped_aside(rig)


async def test_a_zero_does_not_end_a_rewrite_that_waits_to_be_read_back(rig: Rig) -> None:
    """Another controller's value is written over once; before the boiler shows the rewrite it
    reports 0 for a moment (a reset). The rewrite still waits for the next real value: the day's
    one rewrite is not used twice, and control does not step aside for it."""
    number, _switch, _request = await held_boiler(rig)
    number.forced = 41.0
    number.show()
    await rig.advance(60)
    assert guard(rig).rewritten_at is not None  # the rewrite is out
    rewritten = guard(rig).rewritten_at
    number.forced = None
    number.shown_zero = True
    number.show()
    await rig.advance(30)
    number.shown_zero = False
    number.show()  # then it shows what it was given
    await rig.advance(600)
    assert guard(rig).rewritten_at == rewritten
    assert not stepped_aside(rig)
    assert rig.state("binary_sensor", "control").state == "on"


# --- a 0 that is the plugin's own ----------------------------------------------------------------


async def test_the_plugins_own_zero_is_never_taken_for_a_fault(rig: Rig) -> None:
    """Heating off on EMS-ESP is the setpoint 0: read back, it is the plugin's own value, no
    spell of zeros and nothing sent again for it."""
    number = boiler(rig, floor=None)
    await start_ems_esp(rig, number)
    await rig.advance(30)
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.advance(180)  # VT's "off" is held 2 minutes first
    assert number.attempts[-1] == 0.0
    await rig.advance(600)
    assert not judged(rig)
    assert guard(rig).zeros == ()
    assert attributes(rig).get("setpoint_probe") is None
    assert rig.state("binary_sensor", "control").state == "on"


# --- a 0 with the read-back unknown between ---------------------------------------------------

REPORT = "sensor.fake_boiler_report"


async def zero_with_a_gap(rig: Rig, unknown_s: float, then_s: float) -> FloorNumber:
    """The boiler's own report (a sensor of its own) reads 0 for one step, is unknown for
    ``unknown_s``, then reads 0 again for ``then_s``; the device keeps its value throughout."""
    number = boiler(rig, floor=None, report=REPORT)
    await start_held(rig, number, "other_entity")
    await rig.advance(60)
    number.shown_zero = True
    number.show()
    await rig.advance(10, 10)
    rig.hass.states.async_set(REPORT, "unavailable", {"unit_of_measurement": "°C"})
    await rig.advance(unknown_s, 10)
    number.show()
    await rig.advance(then_s, 10)
    return number


async def test_a_0_with_a_short_gap_of_unknown_is_one_zero_whose_two_minutes_run_on(
    rig: Rig,
) -> None:
    """10 s of 0, 40 s unknown, then 0 again: 140 s of it since it began, so it is judged as before
    — as if the read-back had been known throughout."""
    number = await zero_with_a_gap(rig, 40, 90)
    assert judged(rig)
    assert len(guard(rig).zeros) == 1
    assert not stepped_aside(rig)
    assert 0.0 not in number.attempts


async def test_a_0_after_an_outage_of_a_minute_or_more_has_its_two_minutes_afresh(
    rig: Rig,
) -> None:
    """The boiler's report is lost for 70 s and comes back with a 0 (a gateway that restarted): not
    another controller yet — it is judged only once the 0 has lasted two minutes since it came
    back —, and the same zero is counted once."""
    number = await zero_with_a_gap(rig, 70, 90)
    assert not judged(rig)
    assert len(guard(rig).zeros) == 1
    await rig.advance(60)
    assert judged(rig)
    assert len(guard(rig).zeros) == 1
    assert not stepped_aside(rig)
    assert 0.0 not in number.attempts


async def test_a_0_that_ends_in_the_outage_costs_nothing(rig: Rig) -> None:
    """The report returns with the request itself after an outage: nothing was written over and
    control is not given back."""
    number = boiler(rig, floor=None, report=REPORT)
    await start_held(rig, number, "other_entity")
    await rig.advance(60)
    request = number.attempts[0]
    number.shown_zero = True
    number.show()
    await rig.advance(10, 10)
    rig.hass.states.async_set(REPORT, "unavailable", {"unit_of_measurement": "°C"})
    await rig.advance(120, 10)
    number.shown_zero = False
    number.show()
    await rig.advance(600)
    assert not judged(rig)
    assert set(number.attempts) == {request}
    assert rig.state("binary_sensor", "control").state == "on"
