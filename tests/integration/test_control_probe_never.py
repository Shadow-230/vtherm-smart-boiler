"""W32 (Q2 point 8 and 9): where a probe is made, and where it never is.

A boiler that shows warmer water than asked for is probed only where the read-back is the
boiler's own report: EMS-ESP, and an entity the user picks with a read-back of its own. Never over
ESPHome, the OpenTherm gateway or a relay — whose read-back repeats the request, whoever else
writes —, never with an optimistic read-back, never while the control store fails (a crash could
forget the probe), never again once its write failed, never above the highest water allowed, and
never where the entity's steps do not hold the value. Where none is made, control reacts as it did
before: the warmer value is another controller's, and nothing above the request is ever written.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import itertools
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er

from .probe_support import (
    FLOOR,
    RANGE,
    STEP,
    FloorNumber,
    ems_esp_options,
    guard,
    start_ems_esp,
    start_held,
    until,
    warmer,
)
from .test_control import (
    Rig,
    add_entry,
    rig,  # noqa: F401
    set_up,
    unit_of,
)
from .test_control_debt import control_writes_failing
from .test_control_probe import attributes, boiler

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

REPORT = "sensor.fake_boiler_report"


def probing(rig: Rig) -> bool:
    return attributes(rig).get("setpoint_probe") is not None


async def run_without_a_probe(rig: Rig, number: FloorNumber, seconds: float = 900.0) -> float:
    """Run ``seconds`` and say that no probe was made: none shown, none sent. Returns the
    request."""
    request: float | None = None
    spent = 0.0
    while spent < seconds:
        await rig.advance(10)
        spent += 10
        request = number.attempts[0] if number.attempts else request
        assert not probing(rig), f"a probe was shown at {spent} s"
    assert request is not None
    assert not warmer(number, request), number.attempts
    assert "boiler_lowest_water" not in attributes(rig)
    return request


# --- the connections that probe -------------------------------------------------------------------


async def test_an_entity_the_user_picks_with_a_read_back_of_its_own_is_probed(rig: Rig) -> None:
    """The boiler's own module or any entity the user picks: with a read-back that is another
    entity than the one written to, a boiler's own lowest water is found as on EMS-ESP."""
    number = boiler(rig, report=REPORT)
    await start_held(rig, number, "other_entity")
    request = number.attempts[0]
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    assert warmer(number, request)
    assert max(number.attempts) == pytest.approx(FLOOR + 2.0, abs=STEP)
    assert number.attempts[-1] == request
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"


async def test_a_boiler_that_rounds_to_whole_degrees_is_probed_on_its_step(rig: Rig) -> None:
    """The probe's value is put on the entity's step (here whole degrees), and a boiler that
    reports whole degrees follows it within the tolerance."""
    number = boiler(rig, whole_degrees=True)
    number.attributes = {"min": 0, "max": 90, "step": 1}
    number.show()
    await start_ems_esp(rig, number)
    request = number.attempts[0]
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    probe = max(number.attempts)
    assert probe > request + 1.0
    assert probe == round(probe)
    assert number.attempts[-1] == request
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"


# --- the connections that never do ----------------------------------------------------------------


async def test_esphome_is_never_probed_and_the_warmer_value_is_judged_as_before(rig: Rig) -> None:
    """ESPHome's number shows the request it was given, whoever else writes: a warmer read-back
    there is another controller's, and nothing above the request is ever written."""
    number = boiler(rig, report=REPORT)
    number.attributes = dict(RANGE)
    await start_held(rig, number, "esphome", esphome_safe_start=True)
    request = number.attempts[0]
    assert await until(
        rig, lambda: rig.state("binary_sensor", "alarm_outside_change").state == "on", 1200
    )
    assert not warmer(number, request)
    assert not probing(rig)
    assert "boiler_lowest_water" not in attributes(rig)


async def test_the_gateway_is_never_probed(rig: Rig) -> None:
    """Both OpenTherm gateway paths show the setpoint the gateway sends: a warmer value read back
    is another controller's. Through ``opentherm_gw``: no setpoint above the request goes out."""
    from .test_control import start

    await start(rig)
    await rig.switch(True)
    request = rig.gateway.setpoints()[0]
    rig.gateway.forced = request + 8.0
    rig.gateway.publish()
    assert await until(
        rig, lambda: rig.state("binary_sensor", "alarm_outside_change").state == "on", 1200
    )
    assert all(value <= request for value in rig.gateway.setpoints() if value > 0.0)
    assert not probing(rig)
    assert "boiler_lowest_water" not in attributes(rig)


@pytest.mark.parametrize("platform", ["esphome", "opentherm_gw"])
async def test_a_read_back_of_those_integrations_is_never_probed_whatever_the_connection(
    rig: Rig, platform: str
) -> None:
    """A picked entity that is itself ESPHome's or the gateway's is no boiler's own report: no
    probe, as for those connections."""
    registry = er.async_get(rig.hass)
    made = registry.async_get_or_create(
        "sensor", platform, "report", suggested_object_id="fake_boiler_report"
    )
    assert made.entity_id == REPORT
    number = boiler(rig, report=REPORT)
    await start_held(rig, number, "other_entity")
    assert await until(
        rig, lambda: rig.state("binary_sensor", "alarm_outside_change").state == "on", 1200
    )
    assert not warmer(number, number.attempts[0])
    assert not probing(rig)


async def test_a_read_back_that_is_the_entity_written_to_is_never_probed(rig: Rig) -> None:
    """Another entity than the boiler's: the picked entity's read-back is the entity itself, which
    only shows what it was given — no probe."""
    number = boiler(rig)
    await start_held(rig, number, "other_entity")
    assert await until(
        rig, lambda: rig.state("binary_sensor", "alarm_outside_change").state == "on", 1200
    )
    assert not warmer(number, number.attempts[0])
    assert not probing(rig)


async def test_an_optimistic_read_back_is_never_probed(rig: Rig) -> None:
    """An entity with ``assumed_state`` shows whatever it was given: a probe would always seem
    followed. None is made."""
    number = boiler(rig, assumed=True)
    await start_ems_esp(rig, number)
    await run_without_a_probe(rig, number, 600)


async def test_no_probe_while_the_control_store_fails(rig: Rig) -> None:
    """A crash with the probe's value on the boiler and no record of it could leave it there and
    take it for the boiler's own: with a failing store nothing is probed."""
    number = boiler(rig)
    entry = add_entry(rig, ems_esp_options(rig, number))
    await set_up(rig, entry)
    rig.entry = entry
    await rig.switch(True)
    await rig.advance(30)  # control holds the boiler, the request is written
    assert number.attempts
    with control_writes_failing(rig):
        await run_without_a_probe(rig, number, 900)


async def test_a_probe_whose_write_failed_is_not_tried_again_at_once(rig: Rig) -> None:
    """The probe's write is refused by the device: the request goes out again at the next step —
    the probe is not sent step after step —, each such probe is one of the day's ended ones (three
    at most), and after them the warmer value is judged as before: control steps aside, with the
    boiler handed back below the probe's value."""
    probe = 45.5  # the probe's value on the 0.5 step
    number = boiler(rig, refuse=probe)
    await start_ems_esp(rig, number)
    request = number.attempts[0]
    assert await until(
        rig, lambda: rig.state("binary_sensor", "alarm_outside_change").state == "on", 3600
    )
    tried = [i for i, value in enumerate(number.attempts) if value == probe]
    assert 1 <= len(tried) <= 3  # the day's probes ended without a verdict: three at most
    assert all(b - a > 1 for a, b in itertools.pairwise(tried)), number.attempts
    assert number.attempts[tried[0] + 1] == request  # the request, not the probe, at the next step
    assert number.writes.count(probe) == 0  # none of them took
    # each ended at the next step with no verdict: the five minutes did not start afresh for it
    assert len(guard(rig).probes_ended) == len(tried)
    assert guard(rig).probes == ()
    assert await until(rig, lambda: unit_of(rig).stored()["latched"] is True, 300)
    assert number.attempts[-1] < probe
    assert not probing(rig)


@pytest.mark.parametrize(
    ("attributes_of_entity", "highest_probe"),
    [
        # Steps count from the entity's own lowest value (``step_base``), not from 0: the probe is
        # made and lies on that grid, whether or not 0 is on it.
        ({"min": 0.25, "max": 90, "step": 0.5}, 45.25),
        ({"min": 5, "max": 90, "step": 0.3}, 45.2),
        ({"min": 1, "max": 90, "step": 1}, 45.0),  # whole degrees from 1
        ({"min": 0, "max": 90, "step": 0.1}, 45.3),
        # An entity whose maximum is below what control may write blocks control (the settings'
        # check), so its own maximum cannot be a probe's cap here: that is the circuit's highest
        # water (below) and, in the core, ``probe_value``.
    ],
)
async def test_the_probe_lies_on_the_entitys_own_steps_counted_from_its_lowest_value(
    rig: Rig, attributes_of_entity: dict[str, Any], highest_probe: float
) -> None:
    """The water's read-back is 43.3: 2 °C above it is 45.3, put on the grid ``min + n * step`` and
    inside the entity's maximum. Every value written is on that grid (but the hand-back's own, the
    user's), and none above the maximum."""
    number = boiler(rig, report=REPORT)
    number.attributes = dict(attributes_of_entity)
    number.show()
    await start_held(rig, number, "other_entity")
    base, step = attributes_of_entity["min"], attributes_of_entity["step"]
    await rig.advance(900)
    for value in number.attempts:
        if value > 0.0 and value < 50.0:  # the hand-back's own value is the user's
            assert abs((value - base) / step - round((value - base) / step)) < 1e-6, value
        assert value <= attributes_of_entity["max"] + 1e-9
    request = number.attempts[0]
    assert warmer(number, request)
    assert max(number.attempts) == pytest.approx(highest_probe, abs=1e-6)
    assert max(number.attempts) - FLOOR > 1.0  # a probe, not a nudge
    assert attributes(rig).get("boiler_lowest_water") == pytest.approx(FLOOR, abs=0.1)
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"


# --- never above the highest water ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("highest", "probed"),
    [
        (50.0, True),  # room for it
        (45.0, True),  # the read-back + 2 °C is exactly the highest water: allowed
        (44.9, False),  # a hair above it: no probe
        (43.5, False),  # the read-back itself is near the limit
    ],
)
async def test_a_probe_never_passes_the_highest_water(
    rig: Rig, highest: float, probed: bool
) -> None:
    """Q2 point 8: no probe where read-back + 2 °C would pass the highest water allowed — here the
    circuit's, which caps the boiler (the floor's is the same limit) —; exactly at it, one is
    made. Whatever is written, nothing goes above it."""
    number = boiler(rig, floor=43.0)
    circuit = {"id": "main", "control": "unmixed_shared", "unmixed_underfloor": "no"}
    entry_options = ems_esp_options(rig, number)
    entry_options["circuits"] = [circuit | {"max_flow": highest}]
    await set_up(rig, add_entry(rig, entry_options))
    await rig.switch(True)
    await rig.advance(900)
    assert max(number.attempts) <= highest + 1e-9, number.attempts
    assert warmer(number, number.attempts[0]) is probed
    if probed:
        assert max(number.attempts) == pytest.approx(45.0, abs=1e-9)
    else:
        assert guard(rig).probe is None
        assert not probing(rig)


async def test_a_lowest_water_above_the_highest_water_is_never_accepted(rig: Rig) -> None:
    """Q2 point 5: a read-back above the highest water allowed is never taken for the boiler's
    lowest water. One that is accepted and then moves above the limit is judged as another
    controller's: control steps aside."""
    number = boiler(rig, floor=40.0)
    circuit = {"id": "main", "control": "unmixed_shared", "unmixed_underfloor": "no"}
    entry_options = ems_esp_options(rig, number)
    entry_options["circuits"] = [circuit | {"max_flow": 46.0}]
    await set_up(rig, add_entry(rig, entry_options))
    await rig.switch(True)
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") == 40.0)
    number.floor = 52.0  # above the highest water
    number.show()
    assert await until(
        rig, lambda: rig.state("binary_sensor", "alarm_outside_change").state == "on", 1800
    )
    assert max(number.attempts) <= 46.0 + 1e-9, number.attempts
    assert "boiler_lowest_water" not in attributes(rig)
