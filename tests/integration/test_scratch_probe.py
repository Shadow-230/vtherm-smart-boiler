# ruff: noqa
from __future__ import annotations

import asyncio
import pytest

from .probe_support import *
from .test_control import Rig, rig, FakeNumber
from .test_control_probe import attributes, boiler

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.mark.parametrize("mid", [False, True])
@pytest.mark.parametrize("how", ["unload", "reload", "stop"])
async def test_unload(rig: Rig, how, mid) -> None:
    number = boiler(rig)
    await start_ems_esp(rig, number)
    if mid:
        assert await until(rig, lambda: attributes(rig).get("setpoint_probe") == "raised")
    else:
        await rig.advance(30)
    print("DBG before", how, mid, number.attempts[-3:], flush=True)
    if how == "unload":
        await ticking(rig, rig.hass.config_entries.async_unload(rig.entry.entry_id))
    elif how == "reload":
        await ticking(rig, rig.hass.config_entries.async_reload(rig.entry.entry_id))
    else:
        await ticking(rig, rig.hass.async_stop())
    print("DBG after", how, mid, number.attempts[-3:], flush=True)
    print("DBG stored", unit_of(rig).stored().get("probe_held"), unit_of(rig).stored().get("hand_back_pending"))
