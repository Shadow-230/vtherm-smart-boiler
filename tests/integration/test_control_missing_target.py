"""I19.10 (the testing session's list, §3 item 5): a write target Home Assistant does not have.

On the entity path, a setpoint entity or heating switch with no state in Home Assistant — never
there, or removed after — blocks control with its own reason once Home Assistant runs: switching
control on is refused at once; a running control keeps the boiler for a short grace (an
integration reloading), then stops writing and hands the boiler back as far as it can; control
resumes once the entity is back. While Home Assistant starts, nothing is blocked early."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811
from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import CoreState
from homeassistant.exceptions import ServiceValidationError

from custom_components.vtherm_smart_boiler.control import TARGET_MISSING, TARGET_MISSING_S

from .test_control import (  # the rig fixture comes with them
    LOWEST,
    FakeNumber,
    FakeSwitch,
    Rig,
    add_entry,
    blockers,
    options,
    ran_before,
    rig,  # noqa: F401
    set_up,
    start,
    unit_of,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

# An ID Home Assistant never had, for each target.
GHOSTS = {"setpoint_entity": "input_number.not_there", "ch_entity": "input_boolean.not_there"}
FIELDS = ("setpoint_entity", "ch_entity")


def fakes(rig: Rig) -> tuple[FakeNumber, FakeSwitch]:
    """A held setpoint entity, its own read-back, and a held heating switch; each records every
    write its service gets."""
    number = FakeNumber(rig.hass)
    number.register()
    switch = FakeSwitch(rig.hass)
    switch.register()
    return number, switch


def entity_path(setpoint: str, heating_switch: str) -> dict[str, Any]:
    """The entity path through these targets — the setpoint its own read-back — handed back to
    the device's own control at 50 °C."""
    return {
        "write_path": "entity",
        "setpoint_entity": setpoint,
        "write_type": "held",
        "hand_back": "value",
        "hand_back_value": 50,
        "hand_back_value_effect": "own_control",
        "confirmed_entity": setpoint,
        "topology": "virtual",
        "ch_entity": heating_switch,
        "ch_write_type": "held",
    }


def targets(number: FakeNumber, switch: FakeSwitch) -> dict[str, str]:
    return {"setpoint_entity": number.entity_id, "ch_entity": switch.entity_id}


def written(number: FakeNumber, switch: FakeSwitch) -> int:
    return len(number.writes) + len(switch.writes)


async def refused(rig: Rig) -> str | None:
    """Control switched on: the translation key of its refusal, ``None`` where it was taken."""
    try:
        await rig.switch(True)
    except ServiceValidationError as err:
        return err.translation_key
    return None


@pytest.mark.parametrize("when", ["never_there", "removed"])
@pytest.mark.parametrize("field", FIELDS)
async def test_a_target_home_assistant_does_not_have_refuses_control_on(
    rig: Rig, field: str, when: str
) -> None:
    """Control off, the setpoint entity or the heating switch never there (picked outside the
    form) or removed: switching control on is refused at once with the reason, and nothing is
    written — neither the setpoint nor the heating switch. Once Home Assistant has run for the
    grace, control shows the blocker too. Negative: with the entity there again, control is
    switched on and writes through it."""
    number, switch = fakes(rig)
    picked = targets(number, switch)
    if when == "never_there":
        picked[field] = GHOSTS[field]
    await start(rig, **entity_path(picked["setpoint_entity"], picked["ch_entity"]))
    if when == "removed":
        rig.hass.states.async_remove(picked[field])
    await rig.advance(10)
    assert await refused(rig) == f"blocked_{TARGET_MISSING}"
    await rig.advance(TARGET_MISSING_S)
    assert TARGET_MISSING in blockers(rig)
    assert await refused(rig) == f"blocked_{TARGET_MISSING}"
    await rig.advance(60)
    assert written(number, switch) == 0
    assert not unit_of(rig).enabled
    # The entity there again — for one never there, a device that now has that ID.
    if field == "setpoint_entity":
        if when == "never_there":
            number = FakeNumber(rig.hass, entity_id=GHOSTS[field])
            number.register()
        else:
            number.publish(number.value)
    elif when == "never_there":
        switch = FakeSwitch(rig.hass, entity_id=GHOSTS[field])
        switch.register()
    else:
        switch.publish()
    await rig.advance(10)
    assert TARGET_MISSING not in blockers(rig)
    assert await refused(rig) is None
    await rig.advance(30)
    assert unit_of(rig).holding
    assert number.writes
    assert switch.writes


@pytest.mark.parametrize("field", FIELDS)
async def test_a_target_removed_while_control_holds_stops_writes_hands_back_and_resumes(
    rig: Rig, field: str
) -> None:
    """Control holds the boiler; the setpoint entity or the heating switch leaves Home Assistant.
    Within the grace — an integration reloading — nothing changes. Past it, control is blocked
    with the reason, stops writing — no keep-alive, no heating switch turned on at every step —
    and hands the boiler back as far as it can: what cannot go through stays owed, its alarm on.
    Once the entity is back, the blocker goes, control takes the boiler again through it, and
    nothing is owed any more."""
    number, switch = fakes(rig)
    await start(rig, **entity_path(number.entity_id, switch.entity_id))
    await rig.switch(True)
    await rig.advance(60)
    unit = unit_of(rig)
    assert unit.holding
    assert unit.controlling
    gone = targets(number, switch)[field]
    taken = (len(number.writes), len(switch.writes))
    rig.hass.states.async_remove(gone)
    await rig.advance(TARGET_MISSING_S - 10)
    assert TARGET_MISSING not in blockers(rig)
    assert unit.controlling
    await rig.advance(20)
    assert TARGET_MISSING in blockers(rig)
    assert not unit.controlling
    assert unit.enabled  # the wish stays: control resumes once the entity is back
    assert unit.hand_back_owed
    assert rig.state("binary_sensor", "alarm_hand_back_failed").state == "on"
    # The hand-back, as far as it goes: without the setpoint entity, the heating switch turned
    # back on for the device's own control; without the heating switch, the lowest water, then
    # the hand-back value.
    if field == "setpoint_entity":
        assert (number.writes[taken[0] :], switch.writes[taken[1] :]) == ([], [True])
    else:
        assert number.writes[-2:] == [LOWEST, 50.0]
        assert switch.writes[taken[1] :] == []
    handed_back = written(number, switch)
    await rig.advance(300)
    assert written(number, switch) == handed_back  # nothing more: writes stopped
    assert TARGET_MISSING in blockers(rig)
    # The entity back: control takes the boiler again through it.
    if field == "setpoint_entity":
        number.value = 45.0  # not the hand-back value, which would show it made
        number.publish(number.value)
    else:
        switch.publish()
    await rig.advance(30)
    assert TARGET_MISSING not in blockers(rig)
    assert unit.controlling
    assert not unit.hand_back_owed
    assert written(number, switch) > handed_back


async def test_a_target_back_within_the_grace_changes_nothing(rig: Rig) -> None:
    """The setpoint entity gone for less than the grace while control holds the boiler — an
    integration reloading — and back: no blocker, no hand-back; control holds on."""
    number, switch = fakes(rig)
    await start(rig, **entity_path(number.entity_id, switch.entity_id))
    await rig.switch(True)
    await rig.advance(60)
    unit = unit_of(rig)
    rig.hass.states.async_remove(number.entity_id)
    for _ in range(int(TARGET_MISSING_S / 10) - 1):
        await rig.advance(10)
        assert TARGET_MISSING not in blockers(rig)
        assert unit.controlling
    number.publish(number.value)
    for _ in range(12):
        await rig.advance(10)
        assert TARGET_MISSING not in blockers(rig)
        assert unit.controlling
    assert not unit.hand_back_owed


@pytest.mark.parametrize("loads", ["while_starting", "after_the_start"])
async def test_a_start_with_a_slow_integration_is_not_blocked(rig: Rig, loads: str) -> None:
    """Home Assistant starting, control on, and the setpoint entity of an integration still
    setting up — not in the registry, so no state at all —: while it starts, only "Home
    Assistant is starting" waits; its entity arriving then, or within the grace once Home
    Assistant runs, never shows the blocker, and control takes the boiler through it."""
    rig.hass.set_state(CoreState.starting)
    number = FakeNumber(rig.hass)
    switch = FakeSwitch(rig.hass)
    switch.register()
    entry = add_entry(rig, options(rig.zones, **entity_path(number.entity_id, switch.entity_id)))
    ran_before(rig, entry, {"enabled": True})
    await set_up(rig, entry)
    seen: set[str] = set()
    await rig.advance(30)
    seen |= set(blockers(rig))
    assert "ha_starting" in seen
    if loads == "while_starting":
        number.register()
        rig.hass.set_state(CoreState.running)
    else:
        rig.hass.set_state(CoreState.running)
        for _ in range(int(TARGET_MISSING_S / 10) - 2):
            await rig.advance(10)
            seen |= set(blockers(rig))
        number.register()
    for _ in range(12):
        await rig.advance(10)
        seen |= set(blockers(rig))
    assert TARGET_MISSING not in seen
    assert blockers(rig) == []
    assert unit_of(rig).controlling
    assert number.writes
