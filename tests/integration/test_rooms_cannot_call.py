"""I22.17 (the owner, 2026-12-08): a repair issue for each room VT's central boiler can never call
for on its own — raised by the running entry once it has waited 3 h at full demand over the last
week, VT's activation delay left out; gone once it can call. Information only: nothing is written
to VT or to the boiler for it. I24 (the owner, 2026-12-08): one issue per room, its ID the room's
stable key, so "Ignore" holds for each room; advice that lasts through reloads, settings saves and
restarts, and goes only when the room can call, is unticked or removed, when VT's thresholds are no
longer picked, or with the entry."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from homeassistant.config_entries import SOURCE_IGNORE, ConfigEntryDisabler
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.advice import room_key
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.advice import advice_issue_id
from custom_components.vtherm_smart_boiler.core.zone_call import (
    CannotCallRoom,
    VtThresholds,
)
from custom_components.vtherm_smart_boiler.repairs import (
    CANNOT_CALL_ISSUE,
    room_cannot_call_issue,
    room_label,
    room_labels,
)
from custom_components.vtherm_smart_boiler.websocket_api import zones_call_view

from .harness import restart_entry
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
    """A small room: a 300 W floor loop of one pump at full demand beside a
    1500 W room at 60 %; VT's thresholds 2 devices and 800 W; VT's helper off."""
    zones = rig.zones
    zones.configure(
        "living",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.living_heater"],
        device_power=1500.0,
    )
    small_room(rig, "floor", handed_over=handed_over)
    rig.hass.states.async_set("number.vt_devices", "2")
    rig.hass.states.async_set("number.vt_power", "800", {"unit_of_measurement": "W"})
    zones.set_helper("off")


def small_room(rig: Rig, zone: str, *, handed_over: bool = True, name: str | None = None) -> str:
    """A room of one 300 W pump at full demand: it can never reach VT's 2 devices or 800 W."""
    entity = rig.zones.add(zone, handed_over=handed_over, hvac_action="heating", on_percent=1.0)
    rig.zones.configure(
        zone,
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=[f"switch.{zone}_pump"],
        device_power=0.3,
        power_unit="kw",
    )
    if name is not None:
        rig.zones.thermostats[zone].name = name
    return entity


def issue_id(rig: Rig, zone: str = "floor") -> str:
    assert rig.entry is not None
    key = room_key(rig.hass, rig.zones.entities[zone])
    return advice_issue_id(CANNOT_CALL_ISSUE, rig.entry.entry_id, key)


def issue(rig: Rig, zone: str = "floor") -> ir.IssueEntry | None:
    return ir.async_get(rig.hass).async_get_issue(DOMAIN, issue_id(rig, zone))


def all_issues(rig: Rig) -> dict[str, ir.IssueEntry]:
    """Every issue of a room that cannot call, of the entry."""
    assert rig.entry is not None
    prefix = f"{CANNOT_CALL_ISSUE}_{rig.entry.entry_id}_"
    return {
        found.issue_id: found
        for (domain, _id), found in ir.async_get(rig.hass).issues.items()
        if domain == DOMAIN and found.issue_id.startswith(prefix)
    }


def ignored(found: ir.IssueEntry | None) -> bool:
    return found is not None and found.dismissed_version is not None


def check(rig: Rig) -> None:
    """The entry's look at the rooms now, as each analysis tick makes it."""
    assert rig.entry is not None
    rig.entry.runtime_data.check_rooms_cannot_call(dt_util.utcnow().timestamp())


def hours(text: str) -> float:
    assert text.endswith(" h"), text
    return float(text.removesuffix(" h"))


async def raised(rig: Rig, **control: Any) -> ir.IssueEntry:
    """The floor loop set up and left waiting past three hours: its issue."""
    floor_loop(rig)
    await start(rig, **(control or PICKED))
    await rig.advance(3.5 * H, step=300)
    found = issue(rig)
    assert found is not None
    return found


async def test_a_room_that_waited_three_hours_is_named_until_it_can_call(rig: Rig) -> None:
    """Two hours at full demand with VT's helper off: not yet. Past three: the floor loop has
    its issue — its wait, its power and devices against VT's 800 W and 2 devices — the 1500 W
    room none (it calls from 54 %). Persistent: Home Assistant shows it from its start. VT's
    device threshold set to 1: it can call, the issue goes."""
    floor_loop(rig)
    await start(rig, **PICKED)
    await rig.advance(2 * H, step=300)
    assert issue(rig) is None
    await rig.advance(1.5 * H, step=300)  # the analysis ticks look at the rooms themselves
    found = issue(rig)
    assert found is not None
    assert (found.translation_key, found.severity, found.is_fixable, found.is_persistent) == (
        CANNOT_CALL_ISSUE,
        ir.IssueSeverity.WARNING,
        False,
        True,
    )
    shown = dict(found.translation_placeholders or {})
    assert rig.entry is not None
    floor = rig.zones.entities["floor"]
    assert shown["room"] == room_label(rig.entry.runtime_data.link, floor)
    assert shown["entity"] == floor
    assert 3.0 <= hours(shown["waited"]) <= 3.5
    assert (shown["power"], shown["devices"]) == ("300 W", "1")
    assert (shown["threshold"], shown["device_threshold"]) == ("800 W", "2")
    assert list(all_issues(rig)) == [issue_id(rig)]
    # Nothing written to VT or to its thresholds for it.
    assert not {
        call for call in rig.plugin_calls() if call[0] in ("number", "versatile_thermostat")
    }

    rig.hass.states.async_set("number.vt_devices", "1")
    check(rig)
    assert issue(rig) is None


@pytest.mark.parametrize(
    ("vt_version", "named"),
    [
        ("13.0.0", True),  # 1.5 kW is 1500 W for VT 13: a 1200 W room cannot call alone
        ("12.1.1", False),  # VT 12 truncates it to 1 kW: 1200 W >= 1000 W, it calls
    ],
)
async def test_the_power_threshold_is_judged_as_the_running_vt_reads_it(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, vt_version: str, named: bool
) -> None:
    """VT 13's decimal kW threshold (its #2376): a room of 1200 W at full demand, which waited,
    against a power threshold of 1.5 kW and 2 devices (it is one). With VT 13 the issue names
    1500 W; with VT 12.1.1 VT reads 1 kW, the room can call, and there is no issue."""
    from custom_components.vtherm_smart_boiler import vtherm_link

    monkeypatch.setattr(vtherm_link, "vt_version", lambda hass: vt_version)
    floor_loop(rig)
    rig.zones.configure("floor", device_power=1.2)  # kW, as small_room says
    rig.hass.states.async_set("number.vt_power", "1.5", {"unit_of_measurement": "kW"})
    await start(rig, **PICKED)
    await rig.advance(3.5 * H, step=300)
    found = issue(rig)
    if not named:
        assert found is None
        assert all_issues(rig) == {}
        return
    assert found is not None
    shown = dict(found.translation_placeholders or {})
    assert (shown["power"], shown["devices"]) == ("1200 W", "1")
    assert (shown["threshold"], shown["device_threshold"]) == ("1500 W", "2")
    assert list(all_issues(rig)) == [issue_id(rig)]


async def test_each_room_has_its_own_issue_and_its_own_ignore(rig: Rig) -> None:
    """Decision 1: two rooms, two issues. One ignored stays ignored while the other is shown; a
    third room that comes to wait gets an issue of its own, shown."""
    floor_loop(rig)
    small_room(rig, "bath")
    await start(rig, **PICKED)
    await rig.advance(3.5 * H, step=300)
    assert set(all_issues(rig)) == {issue_id(rig, "floor"), issue_id(rig, "bath")}
    ir.async_ignore_issue(rig.hass, DOMAIN, issue_id(rig, "floor"), True)
    small_room(rig, "hall")
    await rig.advance(3.5 * H, step=300)
    assert ignored(issue(rig, "floor"))
    assert not ignored(issue(rig, "bath"))
    found = issue(rig, "hall")
    assert found is not None
    assert not ignored(found)


async def test_an_ignored_issue_holds_through_a_reload_a_save_and_a_restart(rig: Rig) -> None:
    """I24.1: the issue is not deleted at an unload, so a reload, a settings save and a restart
    each find it, still ignored — before any look at the rooms, from the advice store at the
    start."""
    await raised(rig)
    entry = rig.entry
    assert entry is not None
    ir.async_ignore_issue(rig.hass, DOMAIN, issue_id(rig), True)
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert ignored(issue(rig))
    before = entry.runtime_data
    boiler = {**entry.options["boiler"], "heat_source": "oil"}
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "boiler": boiler})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data is not before  # the save set the entry up again
    assert ignored(issue(rig))
    await restart_entry(rig.hass, entry)
    found = issue(rig)
    assert ignored(found)
    assert found is not None
    assert found.active
    assert found.is_persistent
    assert dict(found.translation_placeholders or {})["power"] == "300 W"
    # And the rule goes on from the store: the room still waits, still named, still ignored.
    await rig.advance(600, step=300)
    assert ignored(issue(rig))


async def test_cause_gone_then_back_is_shown_again(rig: Rig) -> None:
    """Ignored, then the room can call (its issue deleted, its "Ignore" with it), then it cannot
    again: a new issue, shown."""
    await raised(rig)
    ir.async_ignore_issue(rig.hass, DOMAIN, issue_id(rig), True)
    rig.hass.states.async_set("number.vt_devices", "1")
    check(rig)
    assert issue(rig) is None
    rig.hass.states.async_set("number.vt_devices", "2")
    check(rig)  # the week's wait is still there
    found = issue(rig)
    assert found is not None
    assert not ignored(found)


async def test_unknown_thresholds_leave_the_issue_as_it_is(rig: Rig) -> None:
    """VT's threshold entities unavailable (VT reloading its central entry): "never" cannot be
    told, so the issue is neither raised anew nor cleared — over a reload of the entry too —;
    once readable it is judged again."""
    before = await raised(rig)
    for state in ("unavailable", "unknown", "nan", "-1"):
        rig.hass.states.async_set("number.vt_power", state)
        check(rig)
        assert issue(rig) == before, state
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    check(rig)
    assert issue(rig) is not None
    rig.hass.states.async_set("number.vt_power", "200", {"unit_of_measurement": "W"})
    check(rig)
    assert issue(rig) is None  # 300 W reaches 200 W from two thirds of its demand


@pytest.mark.parametrize("unpicked", list(PICKED))
async def test_a_threshold_no_longer_picked_deletes_the_issue(rig: Rig, unpicked: str) -> None:
    """VT's threshold unpicked in the settings: "never" cannot be told any more — the issue goes
    at the setup the save makes, ignored or not."""
    await raised(rig)
    ir.async_ignore_issue(rig.hass, DOMAIN, issue_id(rig), True)
    entry = rig.entry
    assert entry is not None
    control = {k: v for k, v in entry.options["control"].items() if k != unpicked}
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "control": control})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert all_issues(rig) == {}


async def test_vt_reloading_its_thermostats_leaves_the_issue_as_it_is(rig: Rig) -> None:
    """VT holds no thermostat for a while (its reload): the rooms are not judged, and the issue
    keeps its text; handed over again, they are judged as before."""
    before = await raised(rig)
    rig.zones.withdraw()
    check(rig)
    assert issue(rig) == before
    rig.zones.hand_over()
    check(rig)
    after = issue(rig)
    assert after is not None
    assert (
        dict(after.translation_placeholders or {})["room"]
        == dict(before.translation_placeholders or {})["room"]
    )


async def test_a_room_handed_over_late_after_a_restart_keeps_its_issue(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """A restart whose rooms' store was lost: VT has not handed the room over yet, so the plugin
    does not know it — its issue is kept as it was, not deleted; handed over, it is judged."""
    await raised(rig)
    entry = rig.entry
    assert entry is not None
    ir.async_ignore_issue(rig.hass, DOMAIN, issue_id(rig), True)
    rig.zones.stop("floor")
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await rig.hass.async_block_till_done()
    hass_storage.pop(f"{DOMAIN}.{entry.entry_id}.rooms", None)
    assert await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    floor = rig.zones.entities["floor"]
    assert floor not in entry.runtime_data.link.rooms()
    check(rig)
    assert ignored(issue(rig))
    rig.zones.hand("floor")
    check(rig)
    assert ignored(issue(rig))


async def test_a_room_handed_over_late(rig: Rig) -> None:
    """A room VT has not handed over is not judged: no issue for it, however long it was cold.
    Handed over, it is judged at once, on the wait the history keeps of it — from its hand-over,
    the plugin following no room before — and named once that wait reaches three hours."""
    floor_loop(rig, handed_over=False)
    await start(rig, **PICKED)
    await rig.advance(3.5 * H, step=300)
    assert all_issues(rig) == {}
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


async def test_a_room_renamed_keeps_its_issue(rig: Rig) -> None:
    """Its name changed in VT: the same issue — its ID is the room's key, never its name — with
    the new name; its entity renamed in Home Assistant: the same issue too, as the registry
    keeps the entry, with the new entity named."""
    await raised(rig)
    ir.async_ignore_issue(rig.hass, DOMAIN, issue_id(rig), True)
    first = issue_id(rig)
    rig.zones.thermostats["floor"].name = "Floor loop"
    check(rig)
    found = issue(rig)
    assert found is not None
    assert issue_id(rig) == first
    assert dict(found.translation_placeholders or {})["room"] == "Floor loop"
    assert ignored(found)
    old = rig.zones.entities["floor"]
    new = "climate.floor_loop"
    er.async_get(rig.hass).async_update_entity(old, new_entity_id=new)
    rig.zones.stop("floor")
    rig.zones.entities["floor"] = new
    rig.zones.thermostats["floor"].entity_id = new
    rig.zones.hand("floor")
    check(rig)
    assert issue_id(rig) == first
    found = issue(rig)
    assert found is not None
    assert ignored(found)
    assert dict(found.translation_placeholders or {})["entity"] == new


async def test_a_room_removed_or_unticked_loses_its_issue(rig: Rig) -> None:
    """Unticked in VT ("used by central boiler" off): no room, its issue goes. Removed from Home
    Assistant: its issue goes too — at the next look, and at a start."""
    await raised(rig)
    small_room(rig, "bath")
    await rig.advance(3.5 * H, step=300)
    assert issue(rig, "bath") is not None
    bath = issue_id(rig, "bath")
    rig.zones.configure("floor", used_by_controls_central_boiler=False)
    check(rig)
    assert issue(rig) is None
    rig.zones.stop("bath")
    er.async_get(rig.hass).async_remove(rig.zones.entities["bath"])
    check(rig)
    assert ir.async_get(rig.hass).async_get_issue(DOMAIN, bath) is None


async def test_a_room_whose_entity_is_disabled_loses_its_issue(rig: Rig) -> None:
    """A room whose thermostat's registry entry is disabled is gone, as a removed one: VT holds
    it no more, and it does not come back while disabled — its issue goes at the next look, and
    at a start (review of I24, finding 4)."""
    await raised(rig)
    small_room(rig, "bath")
    await rig.advance(3.5 * H, step=300)
    bath = issue_id(rig, "bath")
    assert issue(rig, "bath") is not None
    registry = er.async_get(rig.hass)
    rig.zones.stop("floor")
    registry.async_update_entity(
        rig.zones.entities["floor"], disabled_by=er.RegistryEntryDisabler.USER
    )
    check(rig)
    assert issue(rig) is None
    assert ir.async_get(rig.hass).async_get_issue(DOMAIN, bath) is not None
    entry = rig.entry
    assert entry is not None
    rig.zones.stop("bath")
    registry.async_update_entity(
        rig.zones.entities["bath"], disabled_by=er.RegistryEntryDisabler.USER
    )
    await restart_entry(rig.hass, entry)
    assert ir.async_get(rig.hass).async_get_issue(DOMAIN, bath) is None


async def test_two_rooms_of_one_name_have_an_issue_each(rig: Rig) -> None:
    """Mixed up: two rooms named alike are two rooms: an issue each, told apart by their
    entities."""
    floor_loop(rig)
    small_room(rig, "upstairs", name="Bedroom")
    small_room(rig, "downstairs", name="Bedroom")
    await start(rig, **PICKED)
    await rig.advance(3.5 * H, step=300)
    up, down = issue(rig, "upstairs"), issue(rig, "downstairs")
    assert up is not None
    assert down is not None
    assert up.issue_id != down.issue_id
    shown_up = dict(up.translation_placeholders or {})
    shown_down = dict(down.translation_placeholders or {})
    assert shown_up["room"] == shown_down["room"] == "Bedroom"
    assert {shown_up["entity"], shown_down["entity"]} == {
        rig.zones.entities["upstairs"],
        rig.zones.entities["downstairs"],
    }


async def test_no_issue_without_both_thresholds_picked(rig: Rig) -> None:
    """One threshold picked: a room "never" by it might call by the other — nothing raised."""
    floor_loop(rig)
    await start(rig, vt_power_threshold_entity="number.vt_power")
    await rig.advance(3.5 * H, step=300)
    assert all_issues(rig) == {}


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
    assert list(all_issues(rig)) == [issue_id(rig)]


@pytest.mark.parametrize("domain", ["vtherm_zone_boiler_demand", "vtherm_fine_grained_demand"])
async def test_with_zone_boiler_demand_no_room_is_checked(rig: Rig, domain: str) -> None:
    """The owner, 2026-12-27: where Zone Boiler Demand is set up, also under its first name, it
    decides which room calls. The issue there was goes and the page lists no room; the thresholds
    stay read. Disabled or removed, everything is as before."""
    await raised(rig)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    now = dt_util.utcnow().timestamp()
    assert coordinator.zones_call(PICKED_NAMES, now)[1]

    other = MockConfigEntry(domain=domain)
    other.add_to_hass(rig.hass)
    await rig.advance(600, step=300)  # the analysis tick looks by itself
    assert all_issues(rig) == {}
    assert coordinator.zones_call(PICKED_NAMES, now) == (VtThresholds(2, 800.0), ())
    view = zones_call_view(coordinator, PICKED_NAMES)
    assert (view["devices"], view["power_w"], view["zones"]) == (2, 800.0, [])

    await rig.hass.config_entries.async_set_disabled_by(other.entry_id, ConfigEntryDisabler.USER)
    check(rig)
    assert issue(rig) is not None
    assert coordinator.zones_call(PICKED_NAMES, now)[1]


async def test_an_ignored_zone_boiler_demand_is_not_set_up(rig: Rig) -> None:
    """An entry the user only chose to ignore runs nothing: the rooms are checked as before."""
    MockConfigEntry(domain="vtherm_zone_boiler_demand", source=SOURCE_IGNORE).add_to_hass(rig.hass)
    await raised(rig)


async def test_a_failing_look_leaves_the_issue_and_the_analysis(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A failure in the look at the rooms is logged once, leaves the issue as it is and never
    reaches the analysis tick's caller."""
    before = await raised(rig)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data

    def broken(*_args: Any) -> Any:
        raise RuntimeError("broken")

    monkeypatch.setattr(coordinator, "zones_call", broken)
    check(rig)
    check(rig)
    assert issue(rig) == before
    assert caplog.text.count("cannot start the boiler alone failed; tried again") == 1


async def test_the_issue_stays_through_an_unload_and_goes_with_the_entry(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """Unloaded, the entry leaves its issue (I24.1); removed, it takes every issue it raised and
    its advice store with it."""
    await raised(rig)
    entry = rig.entry
    assert entry is not None
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert issue(rig) is not None
    assert f"{DOMAIN}.{entry.entry_id}.advice" in hass_storage
    await rig.hass.config_entries.async_remove(entry.entry_id)
    await rig.hass.async_block_till_done()
    left = [
        issue_id
        for domain, issue_id in ir.async_get(rig.hass).issues
        if domain == DOMAIN and entry.entry_id in issue_id and "after_removal" not in issue_id
    ]
    assert left == []
    assert f"{DOMAIN}.{entry.entry_id}.advice" not in hass_storage


async def test_the_old_issue_for_all_rooms_goes_at_the_update(rig: Rig) -> None:
    """I24.3: the one issue an earlier version raised for all rooms is deleted once, at the
    first start of this version — ignored or not."""
    from .test_control import add_entry, options, set_up

    floor_loop(rig)
    entry = add_entry(rig, options(rig.zones, **PICKED))
    old = f"rooms_cannot_call_{entry.entry_id}"
    ir.async_create_issue(
        rig.hass,
        DOMAIN,
        old,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="rooms_cannot_call",
    )
    ir.async_ignore_issue(rig.hass, DOMAIN, old, True)
    await set_up(rig, entry)
    assert ir.async_get(rig.hass).async_get_issue(DOMAIN, old) is None


class Names:
    """Room names as the link gives them."""

    def zone_name(self, entity_id: str) -> str:
        return {"climate.a": "Bath", "climate.b": "Hall"}.get(entity_id, entity_id)

    def thermostat_name(self, entity_id: str) -> str:
        return {"climate.b": "Hall floor"}.get(entity_id, entity_id)


def test_the_text_names_the_room_and_what_is_not_known() -> None:
    """The room's name and entity, its wait to the half hour, "—" for what is not known; a room
    without a name by its entity. Its ID ends in the key given; its state is its figures."""
    room = CannotCallRoom("climate.a", 5.8 * H, 450.0, 1)
    found = room_cannot_call_issue(room, VtThresholds(2, 800.0), "Bath", "key-a")
    assert (found.key, found.translation_key, found.subject) == (
        CANNOT_CALL_ISSUE,
        CANNOT_CALL_ISSUE,
        "key-a",
    )
    assert found.issue_id("entry") == f"{CANNOT_CALL_ISSUE}_entry_key-a"
    assert found.placeholders == {
        "room": "Bath",
        "entity": "climate.a",
        "waited": "6 h",
        "power": "450 W",
        "devices": "1",
        "threshold": "800 W",
        "device_threshold": "2",
    }
    assert found.state == {
        "zone": "climate.a",
        "waiting_s": 5.8 * H,
        "power_w": 450.0,
        "devices": 1,
    }
    unnamed = room_cannot_call_issue(
        CannotCallRoom("climate.b", 3.1 * H, None, None), VtThresholds(2, 800.0), "", "key-b"
    )
    assert (unnamed.placeholders["room"], unnamed.placeholders["waited"]) == ("climate.b", "3 h")
    assert (unnamed.placeholders["power"], unnamed.placeholders["devices"]) == ("—", "—")
    # Wrong figures — not finite, below 0 — show as not known, never as a number.
    wrong = CannotCallRoom("climate.a", float("nan"), float("inf"), -1)
    odd = room_cannot_call_issue(wrong, VtThresholds(None, float("nan")), "Bath", "key-a")
    shown = odd.placeholders
    assert (shown["waited"], shown["power"], shown["devices"]) == ("—", "—", "—")
    assert (shown["threshold"], shown["device_threshold"]) == ("—", "—")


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
    room = CannotCallRoom("climate.a", 4 * H, 300.0, 1)
    shown = room_cannot_call_issue(room, VtThresholds(2, 800.0), "Bath", "k").placeholders
    assert set(PLACEHOLDER.findall(found["title"])) <= set(shown)
    assert set(PLACEHOLDER.findall(found["description"])) == set(shown)
    assert "rooms_cannot_call" not in texts["issues"]  # I24.3: the old one for all rooms
