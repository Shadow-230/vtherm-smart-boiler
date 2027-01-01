"""P-19 (W67, F7): what the setup's clean-up of "entity removed" repairs leaves alone. An issue of
an entity the options still name in a field that is told stays while the entity is gone — over a
reload too —; an issue of another entry, or of another integration, is never its to delete.

Written from the rules, not from the code: a repair of Home Assistant that is not this entry's
removal repair is not touched by a setup of this entry.
"""

# The control tests' fixtures are imported by name: each test's parameter of that name is the
# fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import pytest
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .carry_helpers import settle_reload
from .test_control import Rig, low_setpoint_off, rig  # noqa: F401
from .test_modulation_cap_gone import launch

pytestmark = [
    pytest.mark.usefixtures("enable_custom_integrations"),
    pytest.mark.usefixtures("low_setpoint_off"),
]

NAMED = "input_number.fake_boiler_flow"  # the setpoint entity the options name
OTHER_ENTRY = "another_entry_id"
FOREIGN = "some_other_integration"


def removal(rig: Rig, domain: str, entry_id: str, entity: str) -> None:
    ir.async_create_issue(
        rig.hass,
        domain,
        f"entity_removed_{entry_id}_{entity}",
        is_fixable=False,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="entity_removed",
        translation_placeholders={"field": "x", "entity": entity},
    )


async def test_a_removal_repair_of_a_named_entity_stays_over_setup_and_reload_while_it_is_gone(
    rig: Rig,
) -> None:
    def raise_issues(entry: MockConfigEntry) -> None:
        removal(rig, DOMAIN, entry.entry_id, NAMED)
        removal(rig, DOMAIN, OTHER_ENTRY, NAMED)  # another entry's
        removal(rig, FOREIGN, entry.entry_id, NAMED)  # another integration's, the same id

    # control left off: a reload then has no hand-back to wait for on the test clock
    up = await launch(rig, "ems_esp_one_minute", before_setup=raise_issues, control_on=False)
    entry_id = up.entry.entry_id
    registry = ir.async_get(rig.hass)
    mine = f"entity_removed_{entry_id}_{NAMED}"
    for _ in range(2):
        assert registry.async_get_issue(DOMAIN, mine) is not None
        assert registry.async_get_issue(DOMAIN, f"entity_removed_{OTHER_ENTRY}_{NAMED}") is not None
        assert registry.async_get_issue(FOREIGN, mine) is not None
        # the reload is scheduled, as an options save does: a hand-back waits on the test clock
        rig.hass.config_entries.async_schedule_reload(entry_id)
        await settle_reload(rig)


async def test_a_removal_repair_of_an_entity_no_field_names_goes_at_setup_and_others_stay(
    rig: Rig,
) -> None:
    """Negative of the above: the entity no field of the options names (or one only the list of
    rooms that keep the limits names, which is told for none) has its repair deleted; the foreign
    ones stay."""

    def raise_issues(entry: MockConfigEntry) -> None:
        removal(rig, DOMAIN, entry.entry_id, "input_number.nobody_names_this")
        removal(rig, FOREIGN, entry.entry_id, "input_number.nobody_names_this")

    up = await launch(rig, "ems_esp_one_minute", before_setup=raise_issues)
    registry = ir.async_get(rig.hass)
    gone = f"entity_removed_{up.entry.entry_id}_input_number.nobody_names_this"
    assert registry.async_get_issue(DOMAIN, gone) is None
    assert registry.async_get_issue(FOREIGN, gone) is not None
