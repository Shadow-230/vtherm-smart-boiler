"""W61.11: the limit of open valves in the diagnostics download — ``control.valve_guard``
(``diagnostics.py``).

Written from the plan and the contract (``research/2026-12-31-plan-w61/contract-wave5.md``, 4):
the settings as control reads them and their problem, the guard's state, the lock's alarm and who
tells VT (``decider``, ``would_call``), ``heat_wanted``; no entity ID and no name of a room, valve
or relay anywhere in the dumped file — also for one that is gone altogether, in
``control.status.guard`` too; a part that fails leaves the rest of the file; it goes through JSON.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.json import json_bytes
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control import ControlUnit
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics

from .harness import FakeBoiler
from .test_control import (  # the rig fixture comes with them
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    set_up,
)
from .test_valve_guard_journal import ASKS, GUARD

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

KEYS = {"settings", "problem", "state", "held", "held_known", "may_start", "heat_wanted", "lock"}
STATE_KEYS = {
    "status",
    "since",
    "sum",
    "start_above",
    "stop_below",
    "below_since",
    "shut_since",
    "started_at",
    "all_read",
    "not_known",
    "locked_rooms",
    "relays_on",
    "small_rooms",
    "all_pct",
    # W67: who lifts the limits now, and the rooms near freezing, in place of W66's list.
    "limits_lifted_by",
    "near_freezing",
}
# The room, its valve and its relay as the rig names them, and the names Home Assistant gives.
NAMES = ("fake_living", "fake living", "valve_0", "relay_0")


async def dumped(rig: Rig) -> dict[str, Any]:
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    json_bytes(result)  # as Home Assistant writes the download: a NaN is a null there
    return dict(result)


def guard_of(result: dict[str, Any]) -> dict[str, Any]:
    found = result["control"]["valve_guard"]
    assert set(found) >= KEYS
    return dict(found)


def nothing_personal(result: dict[str, Any], *extra: str) -> None:
    """No entity ID of the room, its valves or its relays, and no name of them, anywhere in the
    dumped file (the thermostat stand-in VT's own, listed apart, is not the room's)."""
    text = json.dumps(result)
    for needle in (*NAMES, *extra):
        assert needle not in text, needle
    assert "number.fake" not in text
    assert "switch.fake" not in text
    assert "climate.fake_living" not in text


async def running(rig: Rig, opening: Any = 30, *, on: bool = True, **control: Any) -> None:
    if opening is not None:
        rig.zones.give_valves("living", opening)
    rig.zones.set("living", **ASKS)
    await set_up(rig, add_current_entry(rig, options(rig.zones, **{**GUARD, **control})))
    if on:
        await rig.switch(True)


# --- each status ----------------------------------------------------------------------------------


async def test_the_limit_off_is_told_off(rig: Rig) -> None:
    await running(rig, 30, valve_guard=False)
    await rig.advance(200)
    told = guard_of(await dumped(rig))
    assert told["problem"] is None
    assert told["held"] is None
    assert told["lock"] is None
    assert told["state"] is None or told["state"]["status"] == "off"
    assert told["settings"] is None or told["settings"]["on"] is False


async def test_open_valves_are_told_free_with_the_settings_as_used(rig: Rig) -> None:
    await running(rig, 70)
    await rig.advance(200)
    told = guard_of(await dumped(rig))
    settings = dict(told["settings"])
    assert list(settings.pop("small_rooms")) == []  # W66: no room marked
    assert list(settings.pop("frost_kept")) == []  # W67: no room keeps the limits near freezing
    assert settings == {
        "on": True,
        "start": 50.0,
        "stop": 25.0,
        "opening_min": 3.0,
        "wait_min": 2.0,
    }
    assert list(told["state"]["small_rooms"]) == []
    assert list(told["state"]["limits_lifted_by"]) == []
    assert list(told["state"]["near_freezing"]) == []
    assert "small_near_freezing" not in told["state"]
    assert told["state"]["all_pct"] is None
    assert told["problem"] is None
    assert set(told["state"]) == STATE_KEYS
    assert told["state"]["status"] == "free"
    assert told["state"]["sum"] == 70.0
    assert (told["state"]["start_above"], told["state"]["stop_below"]) == (50.0, 25.0)
    assert told["state"]["not_known"] == []
    assert told["state"]["shut_since"] is None  # valves open: no shut moment
    assert (told["held"], told["held_known"], told["may_start"]) == (None, True, True)
    assert told["heat_wanted"] is True
    assert told["lock"] is None


async def test_closed_valves_are_told_held(rig: Rig) -> None:
    await running(rig, 30)
    await rig.advance(200)
    result = await dumped(rig)
    told = guard_of(result)
    assert told["state"]["status"] == "held"
    assert told["state"]["sum"] == 30.0
    assert (told["held"], told["held_known"], told["may_start"]) == (
        "valves_too_closed",
        True,
        False,
    )
    assert told["heat_wanted"] is True
    assert told["state"]["since"]  # since when, as a time
    nothing_personal(result)


async def test_a_valve_that_cannot_be_read_is_told_locked_and_redacted(rig: Rig) -> None:
    await running(rig, "unavailable")
    await rig.advance(900, step=30)
    result = await dumped(rig)
    told = guard_of(result)
    assert told["state"]["status"] == "locked"
    assert told["held"] == "valves_not_known"
    assert len(told["state"]["not_known"]) == 1
    assert told["state"]["not_known"][0].startswith("entity_")
    assert len(told["state"]["locked_rooms"]) == 1
    assert told["state"]["locked_rooms"][0].startswith("entity_")
    assert told["lock"] is not None
    assert set(told["lock"]) >= {"rooms", "valves", "circuits"}
    for key in ("rooms", "valves"):
        assert told["lock"][key]
        assert all(str(item).startswith("entity_") for item in told["lock"][key])
    nothing_personal(result)


async def test_a_valve_gone_altogether_is_redacted_everywhere_it_stands(rig: Rig) -> None:
    """Negative (missing): the valve's entity is in no state and not in the registry — the
    redaction still knows it from where the guard names it, also in the status' own copy."""
    rig.zones.give_valves("living", None)
    await running(rig, None)
    await rig.advance(900, step=30)
    assert rig.hass.states.get("number.fake_living_valve_0") is None
    result = await dumped(rig)
    assert guard_of(result)["state"]["status"] == "locked"
    assert result["control"]["status"]["guard"]["not_known"]
    nothing_personal(result)


async def test_a_relay_is_redacted_and_told_on_since_when(rig: Rig) -> None:
    rig.zones.give_relays("living", ["on"])
    await running(rig, None)
    await rig.advance(100)
    result = await dumped(rig)
    told = guard_of(result)
    assert told["state"]["status"] == "opening"
    assert len(told["state"]["relays_on"]) == 1
    (device,) = told["state"]["relays_on"]
    assert device.startswith("entity_")
    assert told["state"]["relays_on"][device]  # since when
    nothing_personal(result)


async def test_a_relay_gone_altogether_is_redacted(rig: Rig) -> None:
    rig.zones.give_relays("living", [None])
    await running(rig, None)
    await rig.advance(900, step=30)
    result = await dumped(rig)
    assert rig.hass.states.get("switch.fake_living_relay_0") is None
    nothing_personal(result)


async def test_a_stored_value_that_cannot_be_used_is_told_with_its_problem(rig: Rig) -> None:
    await running(rig, 30, valve_guard_start="abc")
    await rig.advance(300, step=30)
    result = await dumped(rig)
    told = guard_of(result)
    assert told["problem"]
    assert told["held"] is None  # it holds nothing
    assert told["state"] is None or told["state"]["status"] in ("invalid", "off")
    nothing_personal(result)


@pytest.mark.parametrize(
    "bad",
    [
        {"valve_guard_start": 150},
        {"valve_guard_start": float("nan")},
        {"valve_guard_start": True},
        {"valve_guard_stop": 80},  # above the start: swapped
        {"valve_guard_stop": "low"},
        {"valve_guard_opening_min": -1},
        {"valve_guard_wait_min": "soon"},
        {"valve_guard": "yes"},
    ],
    ids=str,
)
async def test_each_wrong_stored_value_leaves_the_file_whole_and_in_json(
    rig: Rig, bad: dict[str, Any]
) -> None:
    """Negative (wrong type, range, NaN, bool, swapped): the file is made, it is strict JSON, and
    no entity or name of the room's devices is left in it."""
    await running(rig, 30, **bad)
    await rig.advance(300, step=30)
    result = await dumped(rig)
    guard_of(result)
    nothing_personal(result)


async def test_before_control_knows_nothing_is_told_as_held_or_not(rig: Rig) -> None:
    """Control waiting for the boiler's data: the hold is not known — ``held_known`` false — and
    no figure is made up."""
    rig.flow = None
    rig.live()
    await running(rig, 30)
    await rig.advance(60, step=20)
    assert rig.state("sensor", "control_state").state == "waiting_data"
    told = guard_of(await dumped(rig))
    assert told["held_known"] is False
    assert told["held"] is None
    assert told["may_start"] is None


async def test_who_tells_vt_is_told(rig: Rig) -> None:
    await running(rig, 30)
    await rig.advance(200)
    told = guard_of(await dumped(rig))
    assert set(told["decider"]) == {"state", "would_call"}
    assert isinstance(told["decider"]["state"], str)
    assert told["decider"]["would_call"] in (True, False, None)


async def test_the_dump_tells_heat_wanted_by_whether_a_room_asks(rig: Rig) -> None:
    await running(rig, 30)
    await rig.advance(200)
    assert guard_of(await dumped(rig))["heat_wanted"] is True
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.advance(200)
    assert guard_of(await dumped(rig))["heat_wanted"] is False


async def test_without_control_there_is_no_valve_guard_and_no_crash(hass: HomeAssistant) -> None:
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0})
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", options={"signals": boiler.mapping()})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await async_get_config_entry_diagnostics(hass, entry)
    json.dumps(result, allow_nan=False)
    assert result["control"] is None


# --- a part that fails ----------------------------------------------------------------------


async def test_a_part_that_fails_does_not_break_the_file(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative: the lock's figures cannot be read; the file is still made, strict JSON, with the
    rest of control in it and nothing personal."""
    await running(rig, "unavailable")
    await rig.advance(900, step=30)

    def failing(self: object) -> Any:
        raise RuntimeError("the lock's figures could not be read")

    monkeypatch.setattr(ControlUnit, "lock_told", property(failing))
    result = await dumped(rig)
    assert result["control"]["enabled"] is True
    assert "status" in result["control"]
    assert result["control"]["valve_guard"] == {"failed": True}
    nothing_personal(result)


async def test_a_failed_part_and_a_valve_gone_altogether_leave_its_id_nowhere_in_the_file(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative (missing and failing at once): the section cannot be read and the valve's entity
    is in no state and not in the registry. The section says failed, and the valve's ID and the
    names are nowhere in the file — the control status' own copy of the guard included."""
    rig.zones.give_valves("living", None)
    await running(rig, None)
    await rig.advance(900, step=30)
    assert rig.hass.states.get("number.fake_living_valve_0") is None

    def failing(self: object) -> Any:
        raise RuntimeError("the lock's figures could not be read")

    monkeypatch.setattr(ControlUnit, "lock_told", property(failing))
    result = await dumped(rig)
    assert result["control"]["valve_guard"] == {"failed": True}
    assert result["control"]["status"]["guard"]["not_known"]  # the status still names it
    nothing_personal(result)


async def test_a_decider_that_fails_does_not_break_the_file(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    from custom_components.vtherm_smart_boiler.boiler_decider import BoilerDecider

    await running(rig, 30)
    await rig.advance(200)

    def failing(self: object) -> Any:
        raise RuntimeError("VT's helper could not be read")

    monkeypatch.setattr(BoilerDecider, "would_call", property(failing))
    result = await dumped(rig)
    assert result["control"]["enabled"] is True
    assert "status" in result["control"]
    nothing_personal(result)
