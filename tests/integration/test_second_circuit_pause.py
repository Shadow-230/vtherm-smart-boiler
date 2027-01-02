"""W4 (``docs/en/development/plans/plan-w61-enough-flow.md``, R15, "Who wins"): the least pause
after heating where only the circuit the boiler mixes itself is heating, through ``control.py``,
over ESPHome and on EMS-ESP without the boiler's control unit.

Written from the plan, not from the code. The pure rule is tested in
``tests/core/test_controller_least_pause.py``; here what the second circuit is sent is asserted:
after the floor stops calling and calls again, its switch is not turned on, and the boiler is not
asked to heat for it, until the pause is over.
"""

# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler import control as control_module

from .second_circuit_support import (
    CH,
    EMS_ESP,
    ESPHOME,
    FLOOR_WATER,
    FLOW,
    SWITCH2,
    WATER2,
    devices,
    room,
    second_options,
    second_state,
    to,
    until,
    writes,
)
from .test_control import (  # the rig fixture comes with them
    Rig,
    add_current_entry,
    rig,  # noqa: F401
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

BOTH = pytest.mark.parametrize("connection", [ESPHOME, EMS_ESP])
PAUSE_S = 5 * 60.0


@pytest.fixture(autouse=True)
def _no_wait_for_a_late_report(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(control_module, "STOP_REPORT_WAIT_S", 0.0)


def now(rig: Rig) -> float:
    return float(rig.freezer.time_to_freeze.timestamp())


async def floor_alone(rig: Rig, connection: str, **control: Any) -> None:
    """The floor's room calls and the radiators' room does not; control on, the pause on."""
    devices(rig)
    room(rig, "living", False)
    found = second_options(rig, connection)
    found["level"] = "advanced"
    found["control"] = {**found["control"], "least_pause": True, "least_pause_min": 5, **control}
    await set_up(rig, add_current_entry(rig, found))
    await rig.switch(True)
    await rig.advance(120)
    assert to(rig, SWITCH2)[-1] is True


@BOTH
async def test_the_floor_alone_is_held_by_the_pause_after_its_own_stop(
    rig: Rig, connection: str
) -> None:
    """P9, R15: the floor is the only circuit heating; it stops calling, its circuit is switched
    off, and it calls again ten seconds later. Its switch is not turned on, no more water than
    the floor's own is sent to it and the boiler is not asked to heat for it before the five
    minutes after its stop; then the circuit is taken again, within a minute."""
    await floor_alone(rig, connection)
    room(rig, "bath", False)
    await until(rig, lambda: to(rig, SWITCH2)[-1] is False, 1200)
    stopped = now(rig)
    mark = len(writes(rig))
    await rig.advance(10)
    room(rig, "bath", True)
    await rig.advance(PAUSE_S - (now(rig) - stopped) - 20)
    assert True not in to(rig, SWITCH2, since=mark)
    assert all(value <= FLOOR_WATER for value in to(rig, WATER2, since=mark))
    if connection == ESPHOME:
        assert True not in to(rig, CH, since=mark)  # circuit 1's heating stays off
    else:
        assert all(value <= 0 for value in to(rig, FLOW, since=mark))  # no water asked of the pump
    assert second_state(rig)["phase"] != "heating"
    await until(rig, lambda: to(rig, SWITCH2)[-1] is True, 120)
    assert PAUSE_S <= now(rig) - stopped <= PAUSE_S + 60


@BOTH
async def test_the_option_off_the_floor_is_taken_again_at_once(rig: Rig, connection: str) -> None:
    """What the pause above is measured against: without the option the same floor, stopping and
    calling again, has its switch turned on again within a couple of minutes."""
    await floor_alone(rig, connection, least_pause=False)
    room(rig, "bath", False)
    await until(rig, lambda: to(rig, SWITCH2)[-1] is False, 1200)
    stopped = now(rig)
    await rig.advance(10)
    room(rig, "bath", True)
    await until(rig, lambda: to(rig, SWITCH2)[-1] is True, 240)
    assert now(rig) - stopped < PAUSE_S
