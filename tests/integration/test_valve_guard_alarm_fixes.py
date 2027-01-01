"""W61.13 (``plan-w61-enough-flow.md``; the fixes after the critique of the history and the
analyses, ``research/2026-12-31-plan-w61/fixes-4-analyses.md``): the alarm of unstable ignition
through Home Assistant, both ways.

A burn the limit of open valves cut short is no lost flame — the boiler was told to stop — and a
flame really lost after a relay's opening is one, although a relay's opening began within two
minutes before it: a hold from before the burn says nothing of its end.

Written from the plan and the fixes' list, not from the code. The rig is the control tests'.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.alarms import AlarmKind
from custom_components.vtherm_smart_boiler.core.history import HoldKind

from .harness import analyse_now
from .test_control import Rig, rig  # noqa: F401
from .test_valve_guard_history import begin, history

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

HALF_DAY = 12 * 3600.0  # the flame is judged once it is known for half the day


async def judged(rig: Rig) -> Any:
    """The alarm of unstable ignition after the analysis and the monitor's next run."""
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    await analyse_now(coordinator)
    await coordinator.async_refresh()
    await rig.hass.async_block_till_done()
    return rig.state("binary_sensor", f"alarm_{AlarmKind.UNSTABLE_IGNITION.value}")


async def known_flame(rig: Rig) -> None:
    await rig.advance(HALF_DAY + 600, step=600)


async def cut_short(rig: Rig, count: int) -> None:
    """``count`` times: the valves close, the flame is lit 20 s later, the limit stops heating at
    the end of its wait (a minute) and the flame is out five seconds after: a burn of 45 s whose
    end the plugin made."""
    zones = rig.zones
    for _ in range(count):
        zones.set_valve("living", 80)
        zones.set_helper("on")
        await rig.advance(10)
        zones.set_valve("living", 20)
        await rig.advance(20)
        rig.flame = True
        await rig.advance(45)
        zones.set_helper("off")
        rig.flame = False
        await rig.advance(130)


async def test_burns_the_limit_cut_short_are_no_unstable_ignition(rig: Rig) -> None:
    """Six burns of 45 s in 15 minutes, each ended by the limit's "no": the boiler lost no flame,
    the alarm stays off — and the history says the plugin ended each."""
    rig.zones.give_valves("living", 80)
    await begin(rig, valve_guard_wait_min=1, decider=True)
    rig.zones.set_helper("off")
    await known_flame(rig)
    await cut_short(rig, 6)
    alarm = await judged(rig)
    assert alarm.state == "off"
    assert HoldKind.HELD in {sample.value for sample in history(rig).held}


async def lose_the_flame(rig: Rig, count: int) -> None:
    """``count`` times: VT calls, the valves are open, the flame is lit and lost by itself 45 s
    later — nothing of the plugin's stops it."""
    zones = rig.zones
    zones.set_valve("living", 80)
    zones.set_helper("on")
    for _ in range(count):
        await rig.advance(20)
        rig.flame = True
        await rig.advance(45)
        rig.flame = False


async def test_the_same_burns_lost_by_the_boiler_are_told(rig: Rig) -> None:
    """The control for the test above: the same short burns where nothing held heat back — the
    boiler lost the flame — raise the alarm, so that its silence above means something."""
    rig.zones.give_valves("living", 80)
    await begin(rig, valve_guard_wait_min=1, decider=True)
    rig.zones.set_helper("off")
    await known_flame(rig)
    await lose_the_flame(rig, 6)
    alarm = await judged(rig)
    assert alarm.state == "on"
    assert HoldKind.HELD not in {sample.value for sample in history(rig).held}


RELAY = "switch.fake_living_relay_0"


async def lose_the_flame_after_an_opening(rig: Rig, count: int) -> None:
    """The room calls and its relay switches on: the plugin waits the opening time (a minute).
    Then the flame is lit and lost by itself 40 s later, ``count`` times, ten seconds apart. The
    relay's opening began 105 s before the first flame went out."""
    zones = rig.zones
    zones.set_helper("on")
    rig.hass.states.async_set(RELAY, "on")
    zones.say_device_active("living", True)
    await rig.advance(65)
    for _ in range(count):
        rig.flame = True
        await rig.advance(40)
        rig.flame = False
        await rig.advance(10)


@pytest.mark.parametrize(("lost", "alarm"), [(2, "off"), (3, "on"), (4, "on")])
async def test_a_flame_lost_after_a_relays_opening_is_told(rig: Rig, lost: int, alarm: str) -> None:
    """Three flames lost 40 s into their burns, the first starting as the relay's opening time was
    over: the opening began 105 s before it went out, yet it was the boiler that lost it — a hold
    from before a burn says nothing of its end. The older rule took the opening for the plugin's
    stop and counted two: no alarm. Two lost in all are under the limit."""
    rig.zones.give_relays("living", ["off"], device_active=False)
    await begin(rig, valve_guard_opening_min=1, decider=True)
    rig.zones.set_helper("off")
    await known_flame(rig)
    await lose_the_flame_after_an_opening(rig, lost)
    kinds = {sample.value for sample in history(rig).held}
    assert HoldKind.OPENING in kinds
    assert HoldKind.HELD not in kinds
    await rig.advance(30)  # the last burn ended before "now"
    assert (await judged(rig)).state == alarm
