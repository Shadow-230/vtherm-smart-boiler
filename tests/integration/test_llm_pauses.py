"""W64.4 (``docs/en/development/plans/plan-w64-boiler-pause.md``): the assistants' tool
``boiler_status`` tells, in its ``control`` part, whether "Gives no heat" is on (``no_heat``), why
(``no_heat_reason`` with ``no_heat_reason_text`` in Home Assistant's language) and, with the
switch on, how the boiler's own pauses stand (``boiler_pauses`` with ``boiler_pauses_text``).
Kept apart from ``test_llm.py``, which another change touches."""

# The control tests' fixtures are imported by name: each test's parameter of that name is the
# fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from .test_boiler_pauses import (
    ON_FROM,
    SCRIPT,
    Session,
)
from .test_control import Rig, rig  # noqa: F401
from .test_llm import answer, expose, exposed_rig, exposure

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

KEYS = (
    "no_heat",
    "no_heat_reason",
    "no_heat_reason_text",
    "boiler_pauses",
    "boiler_pauses_text",
)


async def control_of(rig: Rig) -> dict[str, Any]:
    status = await answer(rig.hass, "boiler_status")
    control = status["control"]
    assert control is not None
    return control


def sensor_of(control: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(control[key] for key in KEYS)


async def test_unknown_while_control_is_off_tells_none_of_it(rig: Rig) -> None:
    """The sensor unavailable while control is off: ``no_heat`` and the rest are ``None`` — not
    "off", not a reason, no text."""
    await exposed_rig(rig)
    control = await control_of(rig)
    assert control["state"] == "disabled"
    assert rig.state("binary_sensor", "no_heat").state == "unavailable"
    assert control["no_heat"] is None
    assert control["no_heat_reason"] is None
    assert control["no_heat_reason_text"] is None
    assert control["boiler_pauses"] is None
    assert control["boiler_pauses_text"] is None


async def test_with_the_switch_on_and_control_off_the_pauses_are_none_as_no_heat_is(
    rig: Rig,
) -> None:
    """The switch "Count the boiler's own pauses" on while control is off — also after control
    has run and seen the pump: ``boiler_pauses`` and its text are ``None``, as ``no_heat`` is."""
    session = Session(rig, True)
    await session.start(switch=False)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    try:
        await rig.advance(30)
        control = await control_of(rig)
        assert control["state"] == "disabled"
        assert control["no_heat"] is None
        assert control["boiler_pauses"] is None
        assert control["boiler_pauses_text"] is None
        # Control runs and sees the pump's run-on, then is switched off again.
        await rig.switch(True)
        await session.go(SCRIPT[:2])
        assert (await control_of(rig))["boiler_pauses"] == "counted"
        await rig.switch(False)
        await rig.advance(30)
        control = await control_of(rig)
        assert control["state"] == "disabled"
        assert control["no_heat"] is None
        assert control["boiler_pauses"] is None
        assert control["boiler_pauses_text"] is None
    finally:
        await session.finish()


async def test_off_while_the_boiler_heats_the_rooms(rig: Rig) -> None:
    """Off is ``False`` with no reason and no text; the switch off — the default — gives no
    ``boiler_pauses`` and no text."""
    await exposed_rig(rig)
    await rig.switch(True)
    await rig.advance(60)
    control = await control_of(rig)
    assert control["no_heat"] is False
    assert control["no_heat_reason"] is None
    assert control["no_heat_reason_text"] is None
    assert control["boiler_pauses"] is None
    assert control["boiler_pauses_text"] is None
    assert rig.state("binary_sensor", "no_heat").state == "off"


async def test_on_with_its_reason_and_the_reasons_text(rig: Rig) -> None:
    """On is ``True`` with the sensor's reason code and its text in Home Assistant's language —
    the very code the entity shows."""
    await exposed_rig(rig)
    await rig.switch(True)
    await rig.advance(30)
    rig.zones.set_helper("off")  # VT's central boiler holds back
    rig.zones.set("living", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    await rig.advance(30)
    shown = rig.state("binary_sensor", "no_heat")
    assert (shown.state, shown.attributes["reason"]) == ("on", "vt_not_calling")
    control = await control_of(rig)
    assert control["no_heat"] is True
    assert control["no_heat_reason"] == "vt_not_calling"
    assert isinstance(control["no_heat_reason_text"], str)
    assert control["no_heat_reason_text"]
    assert control["boiler_pauses"] is None  # the switch is off
    assert control["boiler_pauses_text"] is None


async def test_the_answer_follows_the_entity_through_the_reasons(rig: Rig) -> None:
    """Whatever the sensor says — on, off — the tool says the same, step by step."""
    await exposed_rig(rig)
    await rig.switch(True)
    for helper, action in (("on", "heating"), ("off", "heating"), ("on", "heating")):
        rig.zones.set_helper(helper)
        rig.zones.set("living", hvac_action=action, valve_open_percent=60, on_percent=0.6)
        await rig.advance(30)
        shown = rig.state("binary_sensor", "no_heat")
        control = await control_of(rig)
        assert control["no_heat"] is (shown.state == "on")
        assert control["no_heat_reason"] == shown.attributes.get("reason")


async def test_the_pauses_are_told_with_the_switch_on_in_both_values(rig: Rig) -> None:
    """R8: with the switch on, ``boiler_pauses`` is ``waiting_for_pump`` until a run-on was seen
    and ``counted`` after; each with a text of its own. In a pause told as "Gives no heat" on, the
    sensor's reason ``boiler_pause`` comes with its text."""
    seen: dict[str, dict[str, Any]] = {}

    async def look(rig: Rig, name: str, index: int) -> None:
        if (name, index) in (("burn", 20), ("pause", ON_FROM + 3)):
            seen[f"{name}:{index}"] = await control_of(rig)

    session = Session(rig, True)
    await session.start()
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    await session.go(SCRIPT, look)
    await session.finish()

    early = seen["burn:20"]
    assert early["boiler_pauses"] == "waiting_for_pump"
    assert early["no_heat"] is False
    assert isinstance(early["boiler_pauses_text"], str)
    assert early["boiler_pauses_text"]

    paused = seen[f"pause:{ON_FROM + 3}"]
    assert paused["no_heat"] is True
    assert paused["no_heat_reason"] == "boiler_pause"
    assert paused["boiler_pauses"] == "counted"
    assert isinstance(paused["no_heat_reason_text"], str)
    assert paused["no_heat_reason_text"]
    assert isinstance(paused["boiler_pauses_text"], str)
    assert paused["boiler_pauses_text"]
    assert paused["boiler_pauses_text"] != early["boiler_pauses_text"]


async def test_the_pause_with_the_switch_off_is_never_told(rig: Rig) -> None:
    """The same run with the switch off: the tool never says ``boiler_pause`` nor any
    ``boiler_pauses``."""
    seen: list[dict[str, Any]] = []

    async def look(rig: Rig, name: str, index: int) -> None:
        if name == "pause" and index in (2, ON_FROM + 3):
            seen.append(await control_of(rig))

    session = Session(rig, False)
    await session.start()
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    await session.go(SCRIPT, look)
    await session.finish()
    assert len(seen) == 2
    for control in seen:
        assert control["no_heat_reason"] != "boiler_pause"
        assert control["boiler_pauses"] is None
        assert control["boiler_pauses_text"] is None


async def test_the_pause_counted_from_a_lost_pump_signal_is_waiting_for_the_pump(rig: Rig) -> None:
    """A pump signal lost: ``boiler_pauses`` says ``waiting_for_pump`` for good, ``no_heat``
    off."""
    seen: list[dict[str, Any]] = []

    async def look(rig: Rig, name: str, index: int) -> None:
        if name == "pause" and index == ON_FROM + 3:
            seen.append(await control_of(rig))

    session = Session(rig, True, variant="lost")
    await session.start()
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))
    await session.go(SCRIPT, look)
    await session.finish()
    (control,) = seen
    assert control["no_heat"] is False
    assert control["boiler_pauses"] == "waiting_for_pump"
    assert control["no_heat_reason"] != "boiler_pause"
