"""W55, "The fall's own rate" through ``control.py``: the stored ``fall_k_per_min`` as control
reads it, what the page and the diagnostics tell of it, and what the boiler is written when it is
set. A wrong stored value where the setting is shown leaves control out with its repair and writes
nothing; where the setting is hidden it is kept, not read and not judged.

Written from the plan, with the rig of the other tests of water of their own: radiators on the
main curve (about 37.3 °C at 5 °C outdoors), a floor fixed at 33 °C. Which keys carry the value on
the page's view and in the diagnostics is the plan's "the value in force" (assumed:
``fall_k_per_min`` in both).
"""

# ruff: noqa: F811

from __future__ import annotations

import math
from typing import Any

import pytest

from .test_control import (  # the rig fixture comes with them
    Rig,
    add_entry,
    issue,
    options,
    rig,  # noqa: F401
    set_up,
)
from .test_own_water import FLOOR_WATER, call, house, written
from .test_websocket import connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def start(rig: Rig, fall: object, *, shown: bool = True) -> None:
    """The house of two circuits (the setting shown), or one circuit alone (hidden), with the fall
    rate stored as given."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    stored = house(rig) if shown else options(rig.zones)
    stored["control"]["fall_k_per_min"] = fall
    rig.outdoor = 5.0
    rig.live()
    await set_up(rig, add_entry(rig, stored))


def loop_of(rig: Rig):
    assert rig.entry is not None
    return rig.entry.runtime_data.config.control.loop.control


@pytest.mark.parametrize("fall", [0.1, 4.0, 10.0])
async def test_a_stored_fall_rate_is_the_one_control_runs_on(rig: Rig, fall: float) -> None:
    await start(rig, fall)
    assert rig.entry is not None
    assert rig.entry.runtime_data.config.control.configured
    assert loop_of(rig).fall_k_per_min == fall
    assert loop_of(rig).ramp_k_per_min == 1.0  # the ramp is its own setting
    assert issue(rig, "control_options_invalid") is None


@pytest.mark.parametrize("empty", [None, ""])
async def test_an_empty_fall_rate_is_the_ramp(rig: Rig, empty: object) -> None:
    await start(rig, empty)
    assert loop_of(rig).fall_k_per_min is None
    assert issue(rig, "control_options_invalid") is None


@pytest.mark.parametrize("wrong", ["fast", "nan", math.inf, 0, -1.0, 0.05, 10.1, True, [4.0]])
async def test_a_wrong_stored_fall_rate_leaves_control_out_and_writes_nothing(
    rig: Rig, wrong: object
) -> None:
    """The setting is shown here: the value is judged as every control number, and control stays
    off with the repair; the boiler is written nothing."""
    await start(rig, wrong)
    assert rig.entry is not None
    assert not rig.entry.runtime_data.config.control.configured
    assert issue(rig, "control_options_invalid") is not None
    await rig.advance(120)
    assert rig.gateway.calls == []


@pytest.mark.parametrize("wrong", ["fast", math.nan, 0, -1.0, 99.0])
async def test_a_wrong_stored_fall_rate_where_the_setting_is_hidden_changes_nothing(
    rig: Rig, wrong: object
) -> None:
    """One circuit alone has no group beside the curve: the value stays stored, unread and
    unjudged; control runs as without it."""
    await start(rig, wrong, shown=False)
    assert rig.entry is not None
    assert rig.entry.runtime_data.config.control.configured
    assert loop_of(rig).fall_k_per_min is None
    assert issue(rig, "control_options_invalid") is None
    kept = rig.entry.options["control"]["fall_k_per_min"]
    assert kept == wrong or (kept != kept and wrong != wrong)  # not touched, NaN neither


async def test_the_page_and_the_diagnostics_tell_the_value_in_force(
    rig: Rig, hass_ws_client: Any
) -> None:
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    await start(rig, 4.0)
    client = await connect(rig.hass, hass_ws_client)
    curve = (await client.ask("installation"))["result"]["curve"]
    assert curve["fall_k_per_min"] == 4.0
    assert curve["ramp_k_per_min"] == 1.0
    assert rig.entry is not None
    found = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert found["control"]["fall_k_per_min"] == 4.0


async def test_the_page_tells_no_fall_rate_where_none_is_set(rig: Rig, hass_ws_client: Any) -> None:
    await start(rig, None)
    client = await connect(rig.hass, hass_ws_client)
    curve = (await client.ask("installation"))["result"]["curve"]
    assert curve["fall_k_per_min"] is None


async def settled_after_the_radiators(rig: Rig, fall: object) -> float:
    """Both circuits call, then the radiators stop: 20 minutes on, the hold (15) is over for 4 or 5
    minutes. The last setpoint written."""
    await start(rig, fall)
    call(rig, "living", True)
    call(rig, "bath", True)
    await rig.switch(True)
    await rig.advance(60)
    call(rig, "living", False)
    await rig.advance(20 * 60)
    return rig.gateway.setpoints()[-1]


async def test_a_slow_fall_keeps_the_setpoint_up_where_the_ramp_would_have_brought_it_down(
    rig: Rig,
) -> None:
    last = await settled_after_the_radiators(rig, 0.2)
    assert last > FLOOR_WATER + 2.0


async def test_an_empty_fall_rate_brings_the_setpoint_down_at_the_ramp(rig: Rig) -> None:
    last = await settled_after_the_radiators(rig, None)
    written(rig, FLOOR_WATER, within=1.0)
    assert last <= FLOOR_WATER + 1.0
