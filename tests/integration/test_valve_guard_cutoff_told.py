"""W61.13 (``plan-w61-enough-flow.md``; the fixes after the critique of the settings, the entities
and the alarm, ``research/2026-12-31-plan-w61/fixes-2-settings-told.md``, "Tests"): the outdoor
cut-off alone, with the limit of open valves off, told to a VT that asks the plugin and obeys it.

Warm: the cut-off holds heating off, VT is told "no" and turns its helper off by that word — the
reasons, the call's reason and "Gives no heat" stand as the cut-off's, whatever VT's delay. Cooler:
VT is told nothing, waits its delay once and heat comes; nothing swings. On the water path and the
relay path, with VT's delay at 0 and 120 seconds.

Written from the plan and the fixes' list, not from the code. The rig is the control tests'.
"""

# The control tests' fixtures are imported by name: each test's parameter of that name is the
# fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import pytest

from .test_control import FakeRelay, Rig, relay, rig  # noqa: F401
from .valve_guard_house import MINUTE, PATHS, obeying_vt, open_house, valve_room

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

CUTOFF = "outdoor_cutoff"
both_paths = pytest.mark.parametrize("path", PATHS)


@both_paths
@pytest.mark.parametrize("delay", [0, 120])
async def test_the_cutoff_alone_tells_a_vt_that_obeys_no_then_nothing(
    rig: Rig, relay: FakeRelay, path: str, delay: int
) -> None:
    """Guard off, the cut-off on, a warm day and a room that calls: VT is told ``False`` and its
    helper goes off by that; for twenty minutes the reason is ``outdoor_cutoff`` — not "no demand",
    not VT's delay —, "Gives no heat" and "Heating held" are on and nothing lights the boiler. The
    day turns cooler: VT is told ``None``, waits its delay once, heat comes and stays."""
    vt = obeying_vt(rig, delay=delay)
    rig.outdoor = 25.0
    rig.live()
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, guard=False, cutoff=True)
    house.before_step = vt.tick
    await house.run(30)
    warm = await house.run(20 * MINUTE)
    assert vt.answers[-1] is False
    assert rig.hass.states.get(rig.zones.helper).state == "off"  # VT obeyed
    assert {(CUTOFF in s.reasons, s.call, s.no_heat, s.held) for s in warm} == {
        (True, CUTOFF, "on", "on")
    }
    assert not any("no_demand" in s.reasons or "activation_delay" in s.reasons for s in warm)
    assert not house.lit()
    rig.outdoor = 5.0
    rig.live()
    cooler = await house.run(delay + 6 * MINUTE)
    assert vt.answers[-1] is None
    heating = [s.heats for s in cooler]
    assert heating[-1] is True
    first = heating.index(True)
    assert all(heating[first:])  # heat comes once and stays: no swing
    assert sum(1 for a, b in zip([False, *heating], heating, strict=False) if not a and b) == 1
    assert CUTOFF not in cooler[-1].reasons
    assert cooler[-1].no_heat == "off"
    assert cooler[-1].held == "off"


@both_paths
@pytest.mark.parametrize("delay", [0, 120])
async def test_a_vt_that_obeys_is_not_told_no_while_the_cutoff_lets_go_and_nobody_calls(
    rig: Rig, relay: FakeRelay, path: str, delay: int
) -> None:
    """Negative: a warm day but no room calls: the cut-off holds nothing wanted, so VT is told
    nothing to swing on and the boiler is not lit either way."""
    vt = obeying_vt(rig, delay=delay)
    rig.outdoor = 25.0
    rig.live()
    valve_room(rig, "living", 0, asks=False)
    house = await open_house(rig, path, relay, guard=False, cutoff=True)
    house.before_step = vt.tick
    steps = await house.run(10 * MINUTE)
    assert not house.lit()
    assert not any("activation_delay" in s.reasons for s in steps)
    assert not any(s.heats for s in steps)
