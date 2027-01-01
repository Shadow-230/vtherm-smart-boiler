"""A probe, removed again: do the new tests see the fault, and what does a failing mark do."""

# ruff: noqa: F811
from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler import control as control_module

from .held_valves_support import StandInWriter, stand_in, vt14  # noqa: F401
from .test_control import FakeRelay, Rig, relay, rig  # noqa: F401
from .test_held_valves_control import burning, through_a_pause

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "stand_in")


async def test_old_rule_is_seen(rig: Rig, relay: FakeRelay, vt14: None, monkeypatch) -> None:
    real = control_module._rooms_calling

    def old(decision, control, held):
        if decision.pause.pausing and any(a for _, a in control.asked.values()):
            return True
        return real(decision, control, held)

    monkeypatch.setattr(control_module, "_rooms_calling", old)
    room = {"on_percent": 0.04, "valve_open_percent": 4, "hvac_action": "idle"}
    steps = await through_a_pause(
        rig, "water", relay, room, 0, guard=None, hold_last_valves=True
    )
    print("NOHEAT", {s.no_heat for s in steps})
    assert {s.no_heat for s in steps} == {"off"}


@pytest.mark.parametrize("name", ["held_rooms", "held_valves"])
async def test_mark_raises(rig: Rig, vt14: None, monkeypatch, name) -> None:
    house = await burning(rig)
    house.allow_error = True

    def boom(self):
        raise RuntimeError("mark")

    monkeypatch.setattr(StandInWriter, name, property(boom))
    await house.run(60)
    state = house.control_state()
    print("MARK", name, state.state, state.attributes["blockers"])
    assert state.state == "heating"
