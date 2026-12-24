"""W32 (Q2 points 5 and 7): how a probe ends, through Home Assistant — heating called off or hot
water in the middle, the request reaching the read-back, the request shown on the return, the
read-back lost while the lowest water is held, and a lowest water that moves.

Asserted at control's level: what is written to the boiler (the probe's value only while it runs,
"off" as "off"), whether control is given back, what is told.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import pytest

from .probe_support import (
    FLOOR,
    FloorNumber,
    guard,
    start_ems_esp,
    start_held,
    until,
    warmer,
)
from .test_control import Rig, issue, rig  # noqa: F401
from .test_control_probe import attributes, boiler, kinds

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

REPORT = "sensor.fake_boiler_report"


def stepped_aside(rig: Rig) -> bool:
    return rig.state("binary_sensor", "alarm_outside_change").state == "on"


async def raised(rig: Rig) -> None:
    assert await until(rig, lambda: attributes(rig).get("setpoint_probe") == "raised")


# --- a probe ends early, with no verdict ---------------------------------------------------------


async def test_heating_called_off_in_the_middle_of_a_probe_sends_off_and_ends_it(rig: Rig) -> None:
    """Q2 point 7: "off" goes out in the same step — on EMS-ESP the setpoint 0 — and the probe's
    value never again; no verdict, no hand-back, no alarm."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    await raised(rig)
    probe = max(number.attempts)
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    assert await until(rig, lambda: number.attempts[-1] == 0.0, 400)
    after_off = number.attempts[number.attempts.index(0.0) :]
    assert probe not in after_off
    assert set(after_off) == {0.0}
    await rig.advance(300)
    assert not stepped_aside(rig)
    assert rig.state("binary_sensor", "control").state == "on"
    assert "boiler_lowest_water" not in attributes(rig)  # no verdict
    assert "probe_not_followed" not in kinds(rig)
    assert guard(rig).blocked is None


async def test_off_after_a_lowest_water_was_found_is_off_and_asked_for_again_without_a_probe(
    rig: Rig,
) -> None:
    """ "Off" stays as it is: the setpoint 0 goes out whatever the boiler's own lowest water is;
    when heating is called again the request goes out, the lowest water is still the boiler's, and
    no second probe is made for it."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    request = number.attempts[0]
    probes = len(guard(rig).probes)
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    assert await until(rig, lambda: number.attempts[-1] == 0.0, 400)
    rig.zones.set("living", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    assert await until(rig, lambda: number.attempts[-1] == request, 400)
    await rig.advance(600)
    assert len(guard(rig).probes) == probes
    assert max(number.attempts) == max(v for v in number.attempts if v > request)
    assert not stepped_aside(rig)
    assert attributes(rig).get("boiler_lowest_water") == pytest.approx(FLOOR, abs=0.05)


async def test_hot_water_in_the_middle_of_a_probe_sends_the_request_again(rig: Rig) -> None:
    """Q2 point 7 and 8: a draw begins while the probe runs: its value goes, the request is sent
    again, and during the draw and the 2 minutes after it nothing is probed; control goes on."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    await raised(rig)
    request = number.attempts[0]
    rig.dhw = True
    rig.live()
    await rig.advance(30)
    assert number.attempts[-1] == request
    sent = len(number.attempts)
    await rig.advance(240)
    assert not warmer(
        FloorNumber(rig.hass, attempts=number.attempts[sent:]), request
    )  # none above the request during the draw
    assert not stepped_aside(rig)
    rig.dhw = False
    rig.live()
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None, 1500)
    assert not stepped_aside(rig)


async def test_the_request_reaching_the_read_back_ends_the_probe_with_no_lowest_water(
    rig: Rig,
) -> None:
    """The boiler lets go of its warmer value while the probe runs: the read-back shows the
    request again, so nothing is held above it. No lowest water, no repair, no alarm."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    await raised(rig)
    number.floor = None
    number.show()
    await rig.advance(900)
    assert "boiler_lowest_water" not in attributes(rig)
    assert issue(rig, "boiler_lowest_water") is None
    assert not stepped_aside(rig)
    assert rig.state("binary_sensor", "control").state == "on"
    assert number.attempts[-1] == number.attempts[0]


async def test_a_boiler_that_follows_and_then_shows_the_request_has_no_lowest_water(
    rig: Rig,
) -> None:
    """Q2 point 5: the boiler follows the probe, and asked for the request again it shows the
    request: it has no such lowest water — what held the earlier value is gone. Nothing is held
    above the request, no repair is made, and nothing is written above the probe's value."""
    number = boiler(rig)
    probe_seen: list[float] = []

    def watch(value: float) -> None:
        if value > number.attempts[0] + 1.0 and not probe_seen:
            probe_seen.append(value)
            number.floor = None  # whatever held the water let go as the probe arrives

    number.watch = watch
    await start_ems_esp(rig, number)
    await rig.advance(1200)
    assert probe_seen
    assert "boiler_lowest_water" not in attributes(rig)
    assert issue(rig, "boiler_lowest_water") is None
    assert "lowest_water_found" not in kinds(rig)
    assert max(number.attempts) == probe_seen[0]
    assert number.attempts[-1] == number.attempts[0]
    assert rig.state("binary_sensor", "control").state == "on"


# --- the read-back lost while the water is held above the request -------------------------------


@pytest.mark.parametrize("lost", ["unavailable", "unknown"])
async def test_a_lost_read_back_while_the_lowest_water_is_held_gives_nothing_back(
    rig: Rig, lost: str
) -> None:
    """A lost read-back never gives control back by itself: the request goes on being written,
    no probe is made from nothing, no other controller is found; when it returns showing the same
    water, the lowest water is still the boiler's."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    request = number.attempts[0]
    sent = len(number.attempts)
    rig.hass.states.async_set(number.entity_id, lost, {"unit_of_measurement": "°C"})
    await rig.advance(900)
    assert not stepped_aside(rig)
    assert set(number.attempts[sent:]) <= {request}
    assert rig.state("binary_sensor", "control").state == "on"
    number.show()  # the report comes back
    await rig.advance(300)
    assert not stepped_aside(rig)
    assert attributes(rig).get("boiler_lowest_water") == pytest.approx(FLOOR, abs=0.05)
    assert set(number.attempts[sent:]) <= {request}


async def test_a_read_back_that_comes_and_goes_every_step_gets_no_probe_and_no_hand_back(
    rig: Rig,
) -> None:
    """The warmer value never shows two steps running — unknown between each — so no probe is
    made for it: nothing above the request is written, control is not given back, and nothing
    is told of a lowest water."""
    number = boiler(rig, report=REPORT)
    await start_held(rig, number, "other_entity")
    request = number.attempts[0]
    for step in range(120):
        if step % 2:
            number.show()
        else:
            rig.hass.states.async_set(REPORT, "unavailable", {"unit_of_measurement": "°C"})
        await rig.advance(10, 10)
    assert set(number.attempts) == {request}
    assert not stepped_aside(rig)
    assert rig.state("binary_sensor", "control").state == "on"
    assert "setpoint_probe" not in attributes(rig)
    assert "boiler_lowest_water" not in attributes(rig)


async def test_a_read_back_lost_during_a_probe_gives_no_verdict_and_no_hand_back(rig: Rig) -> None:
    """Q2 point 4: nothing read by the end of the probe's 5 minutes: no verdict — a lost
    read-back never gives control back by itself."""
    number = boiler(rig, report=REPORT)  # the report is a sensor of its own, lost alone
    await start_held(rig, number, "other_entity")
    await raised(rig)
    rig.hass.states.async_set(REPORT, "unavailable", {"unit_of_measurement": "°C"})
    await rig.advance(900)
    assert not stepped_aside(rig)
    assert "probe_not_followed" not in kinds(rig)
    assert rig.state("binary_sensor", "control").state == "on"
    assert number.attempts[-1] == number.attempts[0]  # its own request, not the probe's value


# --- a lowest water that moves -------------------------------------------------------------------


async def test_a_lowest_water_that_moves_by_more_than_2_k_gets_a_new_probe(rig: Rig) -> None:
    """Q2 point 5: a move within 2 °C is accepted; a larger one gets a new probe, not a hand-back
    at once."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    first = max(number.attempts)
    number.floor = FLOOR + 3.7
    number.show()
    assert await until(
        rig,
        lambda: attributes(rig).get("boiler_lowest_water") == pytest.approx(FLOOR + 3.7, abs=0.05),
        1500,
    )
    assert max(number.attempts) > first + 2.0  # asked for 2 °C above the new value
    assert max(number.attempts) == pytest.approx(FLOOR + 3.7 + 2.0, abs=0.5)
    assert not stepped_aside(rig)
    assert len(guard(rig).probes) == 2


async def test_a_move_of_just_under_2_k_is_accepted_without_a_probe(rig: Rig) -> None:
    number = boiler(rig)
    await start_ems_esp(rig, number)
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    sent = len(number.attempts)
    number.floor = FLOOR + 1.9
    number.show()
    assert await until(
        rig,
        lambda: attributes(rig).get("boiler_lowest_water") == pytest.approx(FLOOR + 1.9, abs=0.05),
        600,
    )
    assert set(number.attempts[sent:]) <= {number.attempts[0]}  # no probe
    assert not stepped_aside(rig)
    assert len(guard(rig).probes) == 1


async def test_after_three_probes_a_larger_move_is_judged_as_before(rig: Rig) -> None:
    """At most three probes in 24 hours: a fourth larger move is another controller's — control
    steps aside — so that two controllers do not fight without end. The water never goes above
    the last probe's value."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    floor = FLOOR
    for _ in range(3):  # the first lowest water, then two larger moves: three probes
        assert await until(
            rig,
            lambda want=floor: (
                attributes(rig).get("boiler_lowest_water") == pytest.approx(want, abs=0.05)
            ),
            1500,
        )
        floor += 3.7 if len(guard(rig).probes) < 3 else 0.0
        if len(guard(rig).probes) < 3:
            number.floor = floor
            number.show()
    assert len(guard(rig).probes) == 3
    highest_asked = max(number.attempts)
    number.floor = floor + 4.0
    number.show()
    assert await until(rig, lambda: stepped_aside(rig), 1800)
    assert max(number.attempts) == highest_asked  # no fourth probe
    assert len(guard(rig).probes) == 3
