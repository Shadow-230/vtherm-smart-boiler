"""I22.17 (the owner, 2026-12-08): the repair issue naming the rooms VT's central boiler can never
call for on their own — raised by the running entry once one has waited 3 h at full demand over
the last week, VT's activation delay left out; gone once they can call. Information only: nothing
is written to VT or to the boiler for it."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.zone_call import (
    CannotCallRoom,
    VtThresholds,
)
from custom_components.vtherm_smart_boiler.repairs import (
    CANNOT_CALL_ISSUE,
    room_label,
    room_labels,
    rooms_cannot_call_issue,
)

from .test_control import Rig, rig, start  # noqa: F401  (the rig fixture comes with them)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

H = 3600.0
TRANSLATIONS = Path(__file__).parents[2] / "custom_components/vtherm_smart_boiler/translations"
PLACEHOLDER = re.compile(r"{(\w+)}")
PICKED = {
    "vt_device_threshold_entity": "number.vt_devices",
    "vt_power_threshold_entity": "number.vt_power",
}
PICKED_NAMES: dict[str, str | None] = {"devices": "number.vt_devices", "power": "number.vt_power"}


def floor_loop(rig: Rig, *, handed_over: bool = True) -> None:
    """The owner's case, in general terms: a 300 W floor loop of one pump at full demand beside a
    1500 W room at 60 %; VT's thresholds 2 devices and 800 W; VT's helper off."""
    zones = rig.zones
    zones.configure(
        "living",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.living_heater"],
        device_power=1500.0,
    )
    zones.add("floor", handed_over=handed_over, hvac_action="heating", on_percent=1.0)
    zones.configure(
        "floor",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.floor_pump"],
        device_power=0.3,
        power_unit="kw",
    )
    rig.hass.states.async_set("number.vt_devices", "2")
    rig.hass.states.async_set("number.vt_power", "800", {"unit_of_measurement": "W"})
    zones.set_helper("off")


def issue(rig: Rig) -> ir.IssueEntry | None:
    assert rig.entry is not None
    return ir.async_get(rig.hass).async_get_issue(
        DOMAIN, f"{CANNOT_CALL_ISSUE}_{rig.entry.entry_id}"
    )


def check(rig: Rig) -> None:
    """The entry's look at the rooms now, as each analysis tick makes it."""
    assert rig.entry is not None
    rig.entry.runtime_data.check_rooms_cannot_call(dt_util.utcnow().timestamp())


def hours(text: str) -> float:
    assert text.endswith(" h"), text
    return float(text.removesuffix(" h"))


async def test_a_room_that_waited_three_hours_is_named_until_it_can_call(rig: Rig) -> None:
    """Two hours at full demand with VT's helper off: not yet. Past three: the floor loop is
    named — its wait, its power and devices against VT's 800 W and 2 devices — the 1500 W room
    not (it calls from 54 %). VT's device threshold set to 1: it can call, the issue goes."""
    floor_loop(rig)
    await start(rig, **PICKED)
    await rig.advance(2 * H, step=300)
    assert issue(rig) is None
    await rig.advance(1.5 * H, step=300)  # the analysis ticks look at the rooms themselves
    found = issue(rig)
    assert found is not None
    assert (found.translation_key, found.severity, found.is_fixable) == (
        CANNOT_CALL_ISSUE,
        ir.IssueSeverity.WARNING,
        False,
    )
    shown = dict(found.translation_placeholders or {})
    assert rig.entry is not None
    floor = rig.zones.entities["floor"]
    assert shown["rooms"] == room_label(rig.entry.runtime_data.link, floor)
    assert 3.0 <= hours(shown["waited"]) <= 3.5
    assert (shown["power"], shown["devices"]) == ("300 W", "1")
    assert (shown["threshold"], shown["device_threshold"]) == ("800 W", "2")
    # Nothing written to VT or to its thresholds for it.
    assert not {
        call for call in rig.plugin_calls() if call[0] in ("number", "versatile_thermostat")
    }

    rig.hass.states.async_set("number.vt_devices", "1")
    check(rig)
    assert issue(rig) is None


async def test_unknown_thresholds_leave_the_issue_as_it_is(rig: Rig) -> None:
    """VT's threshold entities unavailable (VT reloading its central entry): "never" cannot be
    told, so the issue is neither raised anew nor cleared; once readable it is judged again."""
    floor_loop(rig)
    await start(rig, **PICKED)
    await rig.advance(3.5 * H, step=300)
    raised = issue(rig)
    assert raised is not None
    for state in ("unavailable", "unknown", "nan", "-1"):
        rig.hass.states.async_set("number.vt_power", state)
        check(rig)
        assert issue(rig) == raised, state
    rig.hass.states.async_set("number.vt_power", "200", {"unit_of_measurement": "W"})
    check(rig)
    assert issue(rig) is None  # 300 W reaches 200 W from two thirds of its demand


async def test_vt_reloading_its_thermostats_leaves_the_issue_as_it_is(rig: Rig) -> None:
    """VT holds no thermostat for a while (its reload): the rooms are not judged, and the issue
    keeps its text; handed over again, they are judged as before."""
    floor_loop(rig)
    await start(rig, **PICKED)
    await rig.advance(3.5 * H, step=300)
    raised = issue(rig)
    assert raised is not None
    rig.zones.withdraw()
    check(rig)
    assert issue(rig) == raised
    rig.zones.hand_over()
    check(rig)
    after = issue(rig)
    assert after is not None
    assert (
        dict(after.translation_placeholders or {})["rooms"]
        == dict(raised.translation_placeholders or {})["rooms"]
    )


async def test_no_issue_without_both_thresholds_picked(rig: Rig) -> None:
    """One threshold picked: a room "never" by it might call by the other — nothing raised."""
    floor_loop(rig)
    await start(rig, vt_power_threshold_entity="number.vt_power")
    await rig.advance(3.5 * H, step=300)
    assert issue(rig) is None


async def test_a_room_handed_over_late(rig: Rig) -> None:
    """A room VT has not handed over is not judged: no issue for it, however long it was cold.
    Handed over, it is judged at once, on the wait the history keeps of it — from its hand-over,
    the plugin following no room before — and named once that wait reaches three hours."""
    floor_loop(rig, handed_over=False)
    await start(rig, **PICKED)
    await rig.advance(3.5 * H, step=300)
    assert issue(rig) is None
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    rig.zones.hand("floor")
    await rig.advance(600, step=300)
    floor = rig.zones.entities["floor"]
    _thresholds, views = coordinator.zones_call(PICKED_NAMES, dt_util.utcnow().timestamp())
    (seen,) = (found for found in views if found.zone_id == floor)
    assert seen.call.answer.value == "never"
    assert seen.week is not None
    assert seen.week.waiting_s < 3 * H
    assert issue(rig) is None
    await rig.advance(3 * H, step=300)
    found = issue(rig)
    assert found is not None
    assert dict(found.translation_placeholders or {})["power"] == "300 W"


async def test_thresholds_of_zero_name_every_room_that_waited(rig: Rig) -> None:
    """Both of VT's thresholds at 0: VT never starts the boiler; the floor loop, which waited,
    is named with VT's thresholds shown as 0 — the text says 0 is off."""
    floor_loop(rig)
    rig.hass.states.async_set("number.vt_devices", "0")
    rig.hass.states.async_set("number.vt_power", "0", {"unit_of_measurement": "W"})
    await start(rig, **PICKED)
    await rig.advance(3.5 * H, step=300)
    found = issue(rig)
    assert found is not None
    shown = dict(found.translation_placeholders or {})
    assert (shown["threshold"], shown["device_threshold"]) == ("0 W", "0")
    # The 1500 W room at 60 % never waited at full demand: not named, though it cannot call.
    assert rig.entry is not None
    assert shown["rooms"] == room_label(rig.entry.runtime_data.link, rig.zones.entities["floor"])


async def test_a_failing_look_leaves_the_issue_and_the_analysis(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A failure in the look at the rooms is logged once, leaves the issue as it is and never
    reaches the analysis tick's caller."""
    floor_loop(rig)
    await start(rig, **PICKED)
    await rig.advance(3.5 * H, step=300)
    raised = issue(rig)
    assert raised is not None
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data

    def broken(*_args: Any) -> Any:
        raise RuntimeError("broken")

    monkeypatch.setattr(coordinator, "zones_call", broken)
    check(rig)
    check(rig)
    assert issue(rig) == raised
    assert caplog.text.count("cannot start the boiler alone failed; tried again") == 1


async def test_the_issue_goes_with_the_entry(rig: Rig) -> None:
    """Unloaded, the entry takes its issue with it; the next setup judges afresh."""
    floor_loop(rig)
    await start(rig, **PICKED)
    await rig.advance(3.5 * H, step=300)
    assert issue(rig) is not None
    assert rig.entry is not None
    await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert issue(rig) is None


class Names:
    """Room names as the link gives them."""

    def zone_name(self, entity_id: str) -> str:
        return {"climate.a": "Bath", "climate.b": "Hall"}.get(entity_id, entity_id)

    def thermostat_name(self, entity_id: str) -> str:
        return {"climate.b": "Hall floor"}.get(entity_id, entity_id)


def test_the_text_names_each_room_in_order_and_what_is_not_known() -> None:
    """Each room's figures in the rooms' order; a wait to the half hour; "—" for what is not
    known; a room without a name by its entity. No room: the issue goes."""
    rooms = (
        CannotCallRoom("climate.a", 5.8 * H, 450.0, 1),
        CannotCallRoom("climate.b", 3.1 * H, None, None),
    )
    names = {"climate.a": "Bath"}
    key, shown = rooms_cannot_call_issue(rooms, VtThresholds(2, 800.0), names) or ("", {})
    assert key == CANNOT_CALL_ISSUE
    assert shown == {
        "rooms": "Bath, climate.b",
        "waited": "6 h, 3 h",
        "power": "450 W, —",
        "devices": "1, —",
        "threshold": "800 W",
        "device_threshold": "2",
    }
    assert rooms_cannot_call_issue((), VtThresholds(2, 800.0), names) is None
    # Wrong figures — not finite, below 0 — show as not known, never as a number.
    wrong = (CannotCallRoom("climate.a", float("nan"), float("inf"), -1),)
    _key, odd = rooms_cannot_call_issue(wrong, VtThresholds(None, float("nan")), names) or (
        "",
        {},
    )
    assert (odd["waited"], odd["power"], odd["devices"]) == ("—", "—", "—")
    assert (odd["threshold"], odd["device_threshold"]) == ("—", "—")


def test_a_room_keeps_its_name_while_vt_does_not_hold_it() -> None:
    """Named as the page names it — a thermostat under a parent by both names — while VT holds
    its thermostat; while VT does not (its reload), by the name it had, so the text stays."""
    rooms = (
        CannotCallRoom("climate.a", 4 * H, 300.0, 1),
        CannotCallRoom("climate.b", 4 * H, 300.0, 1),
    )
    fresh = room_labels(Names(), rooms, {"climate.a", "climate.b"}, {})
    assert fresh == {"climate.a": "Bath", "climate.b": "Hall (Hall floor)"}
    last = {"climate.a": "Old bath", "climate.b": "Old hall"}
    assert room_labels(Names(), rooms, {"climate.a"}, last) == {
        "climate.a": "Bath",
        "climate.b": "Old hall",
    }
    # Never named before and not held: what the link gives.
    assert room_labels(Names(), rooms, set(), {}) == fresh


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_issue_is_translated_with_every_placeholder(language: str) -> None:
    """The issue's text in each language holds exactly the placeholders the code fills in."""
    texts = json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))
    found = texts["issues"][CANNOT_CALL_ISSUE]
    assert found["title"]
    rooms = (CannotCallRoom("climate.a", 4 * H, 300.0, 1),)
    _key, shown = rooms_cannot_call_issue(rooms, VtThresholds(2, 800.0), {}) or ("", {})
    assert set(PLACEHOLDER.findall(found["description"])) == set(shown)
