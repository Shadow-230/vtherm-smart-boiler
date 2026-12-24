# ruff: noqa
from __future__ import annotations

import pytest
from homeassistant.helpers import entity_registry as er

from .probe_support import *
from .test_control import Rig, rig
from .test_control_probe import attributes, boiler

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_refused(rig: Rig) -> None:
    number = boiler(rig, refuse=45.5)
    await start_ems_esp(rig, number)
    for i in range(60):
        await rig.advance(15)
    print("DBGA", number.attempts)
    print("DBGB", attributes(rig).get("setpoint_probe"), rig.state("binary_sensor", "alarm_outside_change").state, attributes(rig).get("latched_by"))
    assert 0


async def test_plat(rig: Rig) -> None:
    number = boiler(rig, report="sensor.fake_boiler_report")
    registry = er.async_get(rig.hass)
    made = registry.async_get_or_create("sensor", "esphome", "report", suggested_object_id="fake_boiler_report")
    print("DBGR", made.entity_id, made.platform)
    await start_held(rig, number, "other_entity")
    for i in range(80):
        await rig.advance(15)
    print("DBGA", number.attempts[-5:], len(number.attempts), rig.hass.states.get("sensor.fake_boiler_report"), number.value, rig.hass.states.get(number.entity_id))
    g = guard(rig)
    print("DBGG", g.last_kind, g.warm, g.warm_steps, g.ignored, g.blocked, g.ever_confirmed, g.baseline, g.start_done, g.written, g.held_since, g.unshown_since, g.probes, g.probes_ended)
    print("DBGC",{k: v for k, v in rig.state("sensor", "control_state").attributes.items() if "reason" in k or "block" in k or "writ" in k or "setp" in k})
    print("DBGB", attributes(rig).get("state"), rig.state("sensor", "control_state").state, rig.state("binary_sensor", "alarm_outside_change").state, attributes(rig).get("latched_by"), attributes(rig).get("blockers"))
    assert 0
