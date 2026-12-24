"""W32 (R6.2, R6.5, Q2): the Home Assistant side of a boiler that shows warmer water than asked
for — written from the plan (``plan-w32-water-by-callers.md``, Q2 and "After the approval").

A boiler with a lowest water of its own is probed once, 2 °C warmer; it follows, control goes on
and says so; another controller does not follow and control is given back. Asserted at control's
level: what is written to the boiler (the probe's value never above the highest water, never the
stored last command), what is handed back, what the user is told.

The rig is EMS-ESP's: the entity written to is itself the boiler's report.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.websocket_api import journal_view

from .probe_support import (
    FLOOR,
    RANGE,
    STEP,
    FloorNumber,
    guard,
    start_ems_esp,
    until,
    warmer,
)
from .test_control import (
    Rig,
    issue,
    rig,  # noqa: F401
    stored_control,
    unit_of,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

PROBE_K = 2.0  # the plan's: read-back + 2 °C
LOWEST_ISSUE = "boiler_lowest_water"
LATCHED_ISSUE = "control_latched"


def boiler(rig: Rig, **change: Any) -> FloorNumber:
    number = FloorNumber(rig.hass, attributes=dict(RANGE), **({"floor": FLOOR} | change))
    number.register()
    return number


def attributes(rig: Rig) -> dict[str, Any]:
    return dict(rig.state("sensor", "control_state").attributes)


def on_grid(value: float) -> bool:
    return abs(value / STEP - round(value / STEP)) < 1e-9


def kinds(rig: Rig) -> list[str]:
    assert rig.entry is not None
    view = journal_view(rig.entry.runtime_data, None)
    assert view is not None
    return [e["kind"] for e in view["entries"]]


async def found(rig: Rig, number: FloorNumber) -> float:
    """Run until the boiler's lowest water is told; returns the request asked for all along."""
    request = number.attempts[0]
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    return request


# --- a boiler's own lowest water is probed, found and told ---------------------------------------


async def test_a_boiler_with_its_own_lowest_water_is_probed_once_and_control_goes_on(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """R6.2, Q2: the read-back stays warmer than the request, so control asks once for the
    read-back + 2 °C (on the entity's step), then for its own request again; the boiler shows its
    lowest water again, control goes on, tells it, and never hands back."""
    number = boiler(rig)
    stored_at_probe: list[tuple[float, Any, Any]] = []
    request = None

    def watch(value: float) -> None:
        stored = stored_control(hass_storage, rig)
        command = stored.get("last_command") or {}
        stored_at_probe.append((value, stored.get("probe_held"), command.get("setpoint")))

    number.watch = watch
    await start_ems_esp(rig, number)
    request = await found(rig, number)

    probe = [v for v in number.attempts if v > request + 1.0]
    assert probe, "no probe was made"
    assert set(probe) == {probe[0]}  # one value, repeated like any setpoint
    assert probe[0] == pytest.approx(FLOOR + PROBE_K, abs=STEP)
    assert on_grid(probe[0])
    # What else was written is the request, and the request is what is sent again after it.
    assert set(number.attempts) == {request, probe[0]}
    assert number.attempts[-1] == request
    # The probe's value is stored before it is written, beside the request — never as the command.
    first_probe = next(row for row in stored_at_probe if row[0] == probe[0])
    assert first_probe[1] == probe[0]
    assert first_probe[2] == request
    assert all(row[2] in (request, None) for row in stored_at_probe)
    # Control goes on: not handed back, no other controller, the boiler's lowest water told.
    state = attributes(rig)
    assert state["boiler_lowest_water"] == pytest.approx(FLOOR, abs=0.05)
    assert "setpoint_probe" not in state
    assert state.get("latched_by") in (None, [])
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"
    assert rig.state("binary_sensor", "control").state == "on"
    assert unit_of(rig).stored()["last_command"]["setpoint"] == request


async def test_the_probes_value_is_told_while_it_runs_and_not_after(rig: Rig) -> None:
    """Control state says a probe runs ("raised": asked for warmer, "returning": its own again)
    with the value asked for; neither once it is over."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    request = number.attempts[0]
    assert await until(rig, lambda: attributes(rig).get("setpoint_probe") == "raised")
    state = attributes(rig)
    assert state["setpoint_probe_value"] == pytest.approx(FLOOR + PROBE_K, abs=STEP)
    assert "boiler_lowest_water" not in state
    assert await until(rig, lambda: attributes(rig).get("setpoint_probe") == "returning")
    assert number.attempts[-1] == request
    assert attributes(rig).get("setpoint_probe_value") is None or "setpoint_probe_value" in attributes(
        rig
    )
    assert await until(rig, lambda: attributes(rig).get("setpoint_probe") is None)
    assert "setpoint_probe_value" not in attributes(rig)


async def test_the_lowest_water_is_a_repair_with_its_value_that_goes_with_it(rig: Rig) -> None:
    """The information repair "lowest water of the boiler's own" carries the value, is no step
    aside, and is gone once the read-back shows the request again."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    await found(rig, number)
    raised = issue(rig, LOWEST_ISSUE)
    assert raised is not None
    assert raised.translation_key == LOWEST_ISSUE
    assert raised.is_fixable is False
    assert "43.3" in raised.translation_placeholders["value"]
    # The boiler's own lowest water goes away (its curve falls): the request shows again.
    number.floor = None
    number.show()
    assert await until(rig, lambda: issue(rig, LOWEST_ISSUE) is None, 600)
    assert "boiler_lowest_water" not in attributes(rig)
    assert rig.state("binary_sensor", "control").state == "on"


async def test_a_lowest_water_that_moves_is_told_again_and_becomes_the_accepted_one(
    rig: Rig,
) -> None:
    """Q2 point 5: a read-back below the accepted one and above the request becomes the accepted
    one; the repair says the new value. No new probe, no hand-back."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    request = await found(rig, number)
    before = len(number.attempts)
    number.floor = FLOOR - 3.0
    number.show()
    assert await until(
        rig, lambda: attributes(rig).get("boiler_lowest_water") == pytest.approx(FLOOR - 3.0, abs=0.05)
    )
    assert "40.3" in issue(rig, LOWEST_ISSUE).translation_placeholders["value"]  # type: ignore[union-attr]
    assert set(number.attempts[before:]) <= {request}  # nothing warmer asked for
    assert rig.state("binary_sensor", "control").state == "on"


async def test_an_accepted_lowest_water_raises_no_confirmation_missing(rig: Rig) -> None:
    """"No confirmation missing for an accepted lowest water": the read-back is not the request,
    for as long as one likes, and the plugin does not say the boiler fails to show its value."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    await found(rig, number)
    await rig.advance(900)
    assert issue(rig, "setpoint_not_shown") is None
    assert rig.state("binary_sensor", "alarm_write_ignored").state == "off"
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"
    assert attributes(rig).get("boiler_lowest_water") is not None


async def test_the_journal_tells_the_lowest_water_beside_the_request(rig: Rig) -> None:
    """One entry, with the boiler's value and what control asks for, as for the other guard
    events; none for a probe that found nothing."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    request = await found(rig, number)
    assert kinds(rig).count("lowest_water_found") == 1
    assert "probe_not_followed" not in kinds(rig)
    assert rig.entry is not None
    view = journal_view(rig.entry.runtime_data, None)
    assert view is not None
    entry = next(e for e in view["entries"] if e["kind"] == "lowest_water_found")
    assert entry["value"] == pytest.approx(FLOOR, abs=0.05)
    assert entry["previous"] == pytest.approx(request, abs=0.05)
    await rig.advance(600)
    assert kinds(rig).count("lowest_water_found") == 1  # told once, not at each step


# --- another controller is not taken for the boiler ----------------------------------------------


async def test_a_boiler_that_does_not_follow_is_handed_back_with_every_cause_named(
    rig: Rig,
) -> None:
    """Q2 point 6: another controller holds a value above the request and does not follow the
    probe: control is given back and stays off for the session; the message names every cause,
    the journal the value the boiler showed beside the one asked for."""
    number = boiler(rig, floor=None, forced=FLOOR)
    await start_ems_esp(rig, number)
    request = number.attempts[0]
    assert await until(
        rig, lambda: rig.state("binary_sensor", "alarm_outside_change").state == "on", 900
    )
    probe = max(number.attempts)
    assert probe == pytest.approx(FLOOR + PROBE_K, abs=STEP)
    assert await until(rig, lambda: unit_of(rig).stored()["latched"] is True, 120)
    assert "outside_change" in unit_of(rig).stored()["latched_by"]
    assert "boiler_lowest_water" not in attributes(rig)
    assert issue(rig, LOWEST_ISSUE) is None
    # The hand-back left the probe's value: what went out last is not it, and nothing more later.
    sent = len(number.attempts)
    assert number.attempts[-1] < probe
    await rig.advance(600)
    assert len(number.attempts) == sent
    latched = next(
        i for i in _issues(rig) if i.translation_key.startswith(LATCHED_ISSUE) and i.active
    )
    assert latched.translation_key == "control_latched_probe"
    assert FLOOR == pytest.approx(
        float(latched.translation_placeholders["value"].split()[0]), abs=0.05
    )
    assert "probe_not_followed" in kinds(rig)
    assert rig.entry is not None
    view = journal_view(rig.entry.runtime_data, None)
    assert view is not None
    told = next(e for e in view["entries"] if e["kind"] == "probe_not_followed")
    assert told["value"] == pytest.approx(FLOOR, abs=0.05)
    assert told["previous"] == pytest.approx(probe, abs=0.05)
    # Switched off and on, control starts afresh — the old verdict is not carried over.
    await rig.switch(False)
    await rig.switch(True)
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"
    assert request in number.attempts


def _issues(rig: Rig) -> list[Any]:
    from homeassistant.helpers import issue_registry as ir

    return list(ir.async_get(rig.hass).issues.values())
