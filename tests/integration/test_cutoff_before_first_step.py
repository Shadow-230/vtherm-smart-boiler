"""W33: before control's first step the cut-off's status is not known (``ControlStatus.cutoff`` is
``None``): the entities and the assistants say so, with nothing invented and no crash.

Written from the plan (W33-D6, "Home Assistant layer — entities, actions, texts") and the
existing interfaces. "Before the first step": the entry is set up and no time has passed, so
control has not run its step. A step then brings the status.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
from typing import Any

import pytest

from .test_control import Rig, add_current_entry, options, rig, set_up  # noqa: F401
from .test_llm import answer, expose, exposure

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ATTRIBUTES = (
    "outdoor_cutoff",
    "outdoor_cutoff_since",
    "outdoor_cutoff_threshold",
    "outdoor_cutoff_band",
)


async def before_the_first_step(rig: Rig, **control: Any) -> None:
    """The entry set up with the cut-off on (its default), control not yet switched on, no step."""
    await set_up(rig, add_current_entry(rig, options(rig.zones, **control)))
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    assert coordinator.control is not None
    assert coordinator.control.status.cutoff is None  # nothing known yet
    assert coordinator.control.status.cutoff_holds is False  # and so nothing held


async def test_the_control_state_has_the_four_attributes_empty(rig: Rig) -> None:
    """Present, each ``None``: nothing is made up before control's first step, and an automation
    or the page that reads them finds the keys."""
    await before_the_first_step(rig)
    attributes = rig.state("sensor", "control_state").attributes
    for key in ATTRIBUTES:
        assert key in attributes, key
        assert attributes[key] is None, key
    # The other attributes the page reads are there as before.
    assert "reasons" in attributes


async def test_the_binary_sensor_is_off_and_empty(rig: Rig) -> None:
    """Off (the cut-off holds nothing yet), not unknown or unavailable; its attributes empty."""
    await before_the_first_step(rig)
    sensor = rig.state("binary_sensor", "outdoor_cutoff")
    assert sensor.state == "off"
    for key in ("status", "since", "threshold", "band", "outdoor", "source"):
        assert sensor.attributes[key] is None, key


async def test_the_heat_call_does_not_name_the_cutoff_yet(rig: Rig) -> None:
    """No hold is known, so no reason is invented for the heat call or the "no heat" signal."""
    await before_the_first_step(rig)
    called = rig.state("binary_sensor", "boiler_called")
    assert called.attributes.get("call_reason") != "outdoor_cutoff"
    assert "outdoor_cutoff" not in rig.state("sensor", "control_state").attributes["reasons"]


async def test_the_assistants_tools_say_not_known(rig: Rig) -> None:
    """The boiler status tool's cut-off: the option is told, the status and the values ``None``
    — not "off", not "below" — and the settings tool's worked-out status and value likewise;
    no error, no crash."""
    await before_the_first_step(rig)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    control = (await answer(rig.hass, "boiler_status"))["control"]
    told = control["outdoor_cutoff"]
    assert told["option_on"] is True
    for key in (
        "status",
        "status_text",
        "holding",
        "would_hold",
        "since",
        "threshold",
        "band",
        "outdoor",
        "outdoor_source",
        "outdoor_source_text",
    ):
        assert told[key] is None, key
    found = await answer(rig.hass, "settings")
    json.dumps(found)  # serialisable: nothing in it is a stray object
    worked = {
        item["key"]: item
        for item in found["worked_out"]
        if str(item["key"]).startswith("outdoor_cutoff")
    }
    assert set(worked) == {"outdoor_cutoff_status", "outdoor_cutoff_outdoor"}
    assert all(item["value"] is None for item in worked.values())


async def test_the_diagnostics_say_not_known(rig: Rig) -> None:
    """The option and its numbers as control reads them; the status and the values empty."""
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    await before_the_first_step(rig)
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    json.dumps(result, default=str)  # serialisable
    told = _find(result, "outdoor_cutoff")
    assert told["on"] is True
    assert told["threshold"] == pytest.approx(20.0)
    assert told["band"] == pytest.approx(1.0)
    assert told["problem"] is None
    for key in ("status", "holding", "would_hold", "since", "outdoor", "source", "reported_at"):
        assert told[key] is None, key


def _find(tree: Any, key: str) -> dict[str, Any]:
    """The first mapping stored under ``key`` anywhere in ``tree``."""
    if isinstance(tree, dict):
        if isinstance(tree.get(key), dict):
            return tree[key]
        for value in tree.values():
            found = _find(value, key)
            if found:
                return found
    elif isinstance(tree, list):
        for value in tree:
            found = _find(value, key)
            if found:
                return found
    return {}


async def test_the_first_step_brings_the_status(rig: Rig) -> None:
    """The other side: once control's step has run, the status is known (here, no live reading
    or a reading, but never ``None`` any more) and the attributes carry it."""
    await before_the_first_step(rig)
    await rig.advance(30)
    assert rig.entry is not None
    assert rig.entry.runtime_data.control.status.cutoff is not None
    assert rig.state("sensor", "control_state").attributes["outdoor_cutoff"] is not None


async def test_with_the_option_off_there_is_no_binary_sensor_and_the_status_is_still_none(
    rig: Rig,
) -> None:
    """Negative: the option off — no entity, no crash; the Control state's attributes still empty
    before the first step."""
    await set_up(rig, add_current_entry(rig, options(rig.zones, outdoor_cutoff=False)))
    from homeassistant.helpers import entity_registry as er

    assert rig.entry is not None
    registry = er.async_get(rig.hass)
    assert (
        registry.async_get_entity_id(
            "binary_sensor", "vtherm_smart_boiler", f"{rig.entry.entry_id}_outdoor_cutoff"
        )
        is None
    )
    attributes = rig.state("sensor", "control_state").attributes
    assert all(attributes[key] is None for key in ATTRIBUTES)
