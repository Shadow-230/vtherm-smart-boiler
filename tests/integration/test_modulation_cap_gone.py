"""W18.2: the legacy modulation-cap release is gone (``plan-w18-modulation-cap.md``, "The tests"),
with the owner's two decisions of 2026-12-16: W18-D1 (a), the stored ``modulation_cap_entity`` stays
in the options and is read by nothing; W18-D2 (b), a control store that still says a cap may be in
force raises one persistent warning in Repairs and writes nothing to the boiler.

Written from the plan, not from the new code. Where control is involved each test asserts at
control's level: no ``set_max_modulation``, no ``MM=`` (a publish to a ``maxmodulation`` topic), no
value written to the stored cap entity — whatever the store says, at the start, in a step, in a
hand-back, at a stop — and the setpoint's and the hand-back's writes as they were.
"""

# The control tests' fixtures are imported by name: each test's parameter of that name is the
# fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.journal import Kind

from .carry_helpers import (
    TIMEOUT_ENTITY,
    Up,
    changed,
    collect_issues,
    lowered,
    route_options,
    settle_reload,
)
from .test_carry_refused import _no_wait_for_a_late_report  # noqa: F401
from .test_control import (  # the fixtures come with them
    EXPECTED,
    HAND_BACK,
    RESTORED,
    FakeNumber,
    FakeRelay,
    Rig,
    add_entry,
    blockers,
    held_entity,
    issue,
    low_setpoint_off,  # noqa: F401
    main_key,
    mqtt_gateway,
    not_started,
    options,
    ran_before,
    relay,  # noqa: F401
    relay_options,
    restorable,
    rig,  # noqa: F401
    seed_stores,
    set_up,
    started,
    stored_control,
    taken_with,
    unit_of,
    without_control,
)

pytestmark = [
    pytest.mark.usefixtures("enable_custom_integrations"),
    pytest.mark.usefixtures("low_setpoint_off"),
]

TRANSLATIONS = (
    Path(__file__).resolve().parents[2] / "custom_components/vtherm_smart_boiler/translations"
)
EN = json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8"))
PL = json.loads((TRANSLATIONS / "pl.json").read_text(encoding="utf-8"))

FLAG = "modulation_cap_in_force"
ISSUE = "modulation_cap_not_released"  # the one issue id's start, whichever text it shows
GATEWAY_KEY = "modulation_cap_not_released"  # an OTGW: its override never lapses (translation key)
DEVICE_KEY = "modulation_cap_not_released_device"  # anything else that may hold a cap
ABSENT = object()  # no flag in the store at all

# The plugin reads its flags cautiously: anything but a clear "no" is set (``const.py``).
SET_FLAGS = [True, "x", 1, [], 2.5]
SET_IDS = ["true", "text", "one", "list", "number"]
CLEAR_FLAGS = [False, 0, 0.0, None, ABSENT]
CLEAR_IDS = ["false", "zero", "zero_float", "none", "absent"]

# The routes the cap could ever have been written through, and what the warning does on each.
GATEWAY_ROUTES = ["gateway_thermostat", "mqtt_firmware"]
EXPIRING_ROUTES = ["ems_esp_one_minute", "picked_entity"]
WRITE_ROUTES = [*GATEWAY_ROUTES, *EXPIRING_ROUTES, "held_entity"]


@dataclass
class CapNumber:
    """The number entity a cap was once written to (ESPHome's maximum relative modulation, say):
    it records every value it is given, which must be none."""

    hass: HomeAssistant
    entity_id: str = "number.fake_max_modulation"
    writes: list[float] = field(default_factory=list)

    def register(self) -> None:
        async def set_value(call: ServiceCall) -> None:
            self.writes.append(float(call.data["value"]))

        self.hass.services.async_register("number", "set_value", set_value)
        self.hass.states.async_set(
            self.entity_id, "50", {"unit_of_measurement": "%", "min": 0, "max": 100, "step": 1}
        )

    def in_registry(self) -> str:
        """The entity registered, as Home Assistant's registry holds it."""
        found = er.async_get(self.hass).async_get_or_create(
            "number", "test", "cap", suggested_object_id="fake_max_modulation"
        )
        assert found.entity_id == self.entity_id
        return found.entity_id


def cap_writes(rig: Rig, cap: CapNumber | None = None) -> list[tuple[str, str, dict[str, Any]]]:
    """Every service call anyone made that is, or aims at, a modulation cap: the gateway's
    ``set_max_modulation``, a publish to a ``maxmodulation`` topic, a value for the cap's
    entity."""
    found = []
    for domain, service, data in rig.services:
        topic = str(data.get("topic", "")).lower()
        aimed = cap is not None and str(data.get("entity_id")) == cap.entity_id
        if service == "set_max_modulation" or topic.endswith("maxmodulation") or aimed:
            found.append((domain, service, data))
    if cap is not None and cap.writes:
        found.append(("number", "set_value", {"value": cap.writes}))
    return found


async def launch(
    rig: Rig,
    route: str,
    *,
    flag: Any = ABSENT,
    cap: CapNumber | None = None,
    control_on: bool = True,
    advance_s: float = 90,
    before_setup: Any = None,
) -> Up:
    """``route`` set up over a control store that holds ``flag`` (none: ``ABSENT``), and a cap
    entity stored in its options where ``cap`` is given; control switched on (or left off),
    then ``advance_s`` of the clock."""
    number: FakeNumber | None = None
    if route in ("ems_esp_one_minute", "picked_entity", "held_entity"):
        number = FakeNumber(rig.hass, value=45.0)
        number.register()
    if route == "mqtt_firmware":
        mqtt_gateway(rig)
    if route == "held_entity":
        assert number is not None
        found = options(rig.zones, **held_entity(number))
    else:
        found = route_options(rig, route, number)
    found = copy.deepcopy(found)
    if cap is not None:
        cap.register()
        found["control"]["modulation_cap_entity"] = cap.entity_id
    entry = add_entry(rig, found)
    if flag is not ABSENT:
        ran_before(rig, entry, {FLAG: flag})
    if before_setup is not None:
        before_setup(entry)
    await set_up(rig, entry)
    if control_on:
        await rig.switch(True)
    await rig.advance(advance_s)
    return Up(rig, route, number)


def cap_issue(rig: Rig) -> ir.IssueEntry | None:
    """The warning of the entry that ran: one issue id, ``modulation_cap_not_released_<entry>``,
    whichever of its two texts (only its translation key differs)."""
    return issue(rig, ISSUE)


def no_device_id_issue(rig: Rig) -> bool:
    """No issue is ever filed under ``modulation_cap_not_released_device_<entry>``: the device
    text is a translation key, not an issue id."""
    assert rig.entry is not None
    wanted = f"{DEVICE_KEY}_{rig.entry.entry_id}"
    return all(found_id != wanted for (_domain, found_id) in ir.async_get(rig.hass).issues)


def warning_events(events: list[Any]) -> list[str]:
    """The actions the issue registry reported for any cap warning, in order."""
    return [
        e.data["action"]
        for e in events
        if str(e.data["issue_id"]).startswith("modulation_cap_not_released")
    ]


def stored_without_flag(rig: Rig, hass_storage: dict[str, Any]) -> bool:
    """Neither the control store nor the entry store's copy of it holds the flag."""
    assert rig.entry is not None
    copy_of = hass_storage[main_key(rig.entry)]["data"].get("control", {})
    return FLAG not in stored_control(hass_storage, rig) and FLAG not in copy_of


# --- nothing is written for a cap, whatever is stored ---------------------------------------


@pytest.mark.parametrize("route", WRITE_ROUTES)
@pytest.mark.parametrize("flag", [*SET_FLAGS, *CLEAR_FLAGS], ids=[*SET_IDS, *CLEAR_IDS])
async def test_no_cap_is_written_whatever_the_store_says(rig: Rig, route: str, flag: Any) -> None:
    """The start, ten minutes with control off, ten with it on, then off again — on the gateway
    through ``opentherm_gw`` and through the firmware's MQTT, and on the entity path with a cap
    entity stored in another domain than the setpoint's: no ``set_max_modulation``, no
    ``maxmodulation`` publish, no value for the cap entity. The setpoint's and the hand-back's
    writes are as ever: nothing while control is off and nothing is owed, the hand-back last."""
    cap = CapNumber(rig.hass)
    up = await launch(rig, route, flag=flag, cap=cap, control_on=False, advance_s=600)
    assert cap_writes(rig, cap) == []
    assert up.calls() == []  # control off, nothing owed: not a call, whatever the store says
    await rig.switch(True)
    await rig.advance(600)
    assert cap_writes(rig, cap) == []
    assert up.calls(), "control did not write its setpoint"
    await rig.switch(False)
    await rig.advance(30)
    assert cap_writes(rig, cap) == []
    if up.gateway:
        assert up.calls()[-3:] == HAND_BACK
    else:
        assert lowered(up.calls()), "no hand-back"


async def test_the_flag_changes_no_write_the_setpoint_and_hand_back_are_as_without_it(
    rig: Rig,
) -> None:
    """The same entry run twice over, one store with the flag set and one with none: the gateway
    gets the same calls in the same order — the setpoint's, then the hand-back's."""
    runs = []
    for flag in (True, ABSENT):
        rig.gateway.calls.clear()
        up = await launch(rig, "gateway_thermostat", flag=flag, advance_s=300)
        await rig.switch(False)
        await rig.advance(30)
        runs.append(list(rig.gateway.calls))
        assert await rig.hass.config_entries.async_remove(up.entry.entry_id)
        await rig.hass.async_block_till_done()
    assert runs[0] == runs[1]
    assert ("setpoint", EXPECTED) in runs[0]
    assert cap_writes(rig) == []


@pytest.mark.parametrize("flag", [*SET_FLAGS, *CLEAR_FLAGS], ids=[*SET_IDS, *CLEAR_IDS])
async def test_decision_3s_restore_is_the_same_with_the_flag(
    rig: Rig, hass_storage: dict[str, Any], flag: Any
) -> None:
    """Decision 3: a crashed run's last command is given again at once, no hand-back first —
    the flag neither blocks it nor delays it, and nothing is written for a cap."""
    from homeassistant.core import CoreState

    rig.hass.set_state(CoreState.starting)
    not_started(rig)
    changes = {} if flag is ABSENT else {FLAG: flag}
    entry = add_entry(rig, options(rig.zones))
    seed_stores(hass_storage, entry, restorable(rig, **changes), "0.2.2")
    await set_up(rig, entry)
    await rig.advance(10)
    assert rig.gateway.calls[:2] == [("setpoint", RESTORED), ("ch", True)]
    assert ("setpoint", 0.0) not in rig.gateway.calls  # never handed back first
    assert rig.state("binary_sensor", "control").state == "on"
    assert cap_writes(rig) == []
    rig.hass.set_state(CoreState.running)
    started(rig)
    await rig.advance(30)
    assert cap_writes(rig) == []


@pytest.mark.parametrize("flag", [True, "x", 1])
async def test_a_stored_cap_is_not_in_the_way_of_any_hand_back(rig: Rig, flag: Any) -> None:
    """Control switched off, an alarm that hands back (the flow lost), and the shutdown job at a
    stop: each hands back as ever — the lowest, CH=1, CS=0 — and writes nothing for a cap."""
    up = await launch(rig, "gateway_thermostat", flag=flag, advance_s=30)
    assert cap_writes(rig) == []
    # An alarm: the flow gone for five minutes.
    rig.flow = None
    rig.live()
    count = len(rig.gateway.calls)
    await rig.advance(310)
    assert rig.gateway.calls[count:] == HAND_BACK
    assert cap_writes(rig) == []
    rig.flow = 35.0
    await rig.advance(90)
    assert ("setpoint", EXPECTED) in rig.gateway.calls[count + 3 :]
    # Control off.
    await rig.switch(False)
    assert rig.gateway.calls[-3:] == HAND_BACK
    assert cap_writes(rig) == []
    # The stop's shutdown job.
    await rig.switch(True)
    await rig.advance(30)
    await rig.hass.async_stop()
    assert rig.gateway.calls[-1] == ("setpoint", 0.0)
    assert cap_writes(rig) == []
    assert up.entry is not None


@pytest.mark.parametrize("route", WRITE_ROUTES)
async def test_the_stops_writes_are_those_of_a_stop_without_the_flag(rig: Rig, route: str) -> None:
    """The stop on every route, with the flag stored and a cap entity named in the options: the
    writes of the shutdown job are exactly those of the same route's stop without the flag (a
    run before it, ended by an unload), and nothing goes to a cap."""
    cap = CapNumber(rig.hass)
    up = await launch(rig, route, cap=cap, advance_s=120)
    before = len(up.calls())
    assert await rig.hass.config_entries.async_unload(up.entry.entry_id)
    await rig.hass.async_block_till_done()
    plain = up.calls()[before:]
    assert plain, "the plain stop wrote no hand-back"
    assert await rig.hass.config_entries.async_remove(up.entry.entry_id)
    await rig.hass.async_block_till_done()

    up = await launch(rig, route, flag=True, cap=cap, advance_s=120)
    before = len(up.calls())
    await rig.hass.async_stop()  # the shutdown job hands back
    assert up.calls()[before:] == plain
    assert cap_writes(rig, cap) == []


async def test_the_relays_stop_writes_are_those_of_a_stop_without_the_flag(
    rig: Rig, relay: FakeRelay
) -> None:
    """The same on a relay (the device text's route): the stop switches the relay as it does
    without the flag, and nothing goes to a cap."""
    cap = CapNumber(rig.hass)
    cap.register()
    runs: list[list[bool]] = []
    for flag in (ABSENT, True):
        entry = add_entry(rig, relay_options(rig.zones))
        if flag is not ABSENT:
            ran_before(rig, entry, {FLAG: flag})
        await set_up(rig, entry)
        await rig.switch(True)
        await rig.advance(120)
        before = len(relay.calls)
        if flag is ABSENT:
            assert await rig.hass.config_entries.async_unload(entry.entry_id)
            await rig.hass.async_block_till_done()
            runs.append(relay.calls[before:])
            assert await rig.hass.config_entries.async_remove(entry.entry_id)
            await rig.hass.async_block_till_done()
        else:
            await rig.hass.async_stop()
            runs.append(relay.calls[before:])
    assert runs[0], "the plain stop did not switch the relay"
    assert runs[1] == runs[0]
    assert cap_writes(rig, cap) == []


@pytest.mark.parametrize("route", ["ems_esp_one_minute", "picked_entity", "gateway_thermostat"])
async def test_a_save_with_the_flag_stored_is_carried_and_writes_nothing_for_a_cap(
    rig: Rig, route: str
) -> None:
    """The legacy cap no longer refuses a carry (R1.5 went with the release code): control on a
    route that lapses by itself, the flag stored and a cap entity named; a settings save that
    reloads is carried — kept at the save, no hand-back — and nothing goes to the cap. On the
    lapsing entities no cap warning is raised at either run; on the gateway the one warning of
    the start, and no second at the save's run."""
    events = collect_issues(rig)
    cap = CapNumber(rig.hass)
    up = await launch(rig, route, flag=True, cap=cap, advance_s=90)
    expected = ["create"] if route == "gateway_thermostat" else []
    assert warning_events(events) == expected
    before = len(up.calls())

    def interval(saved: dict[str, Any]) -> None:
        saved["control"]["decision_interval_min"] = 2

    rig.hass.config_entries.async_update_entry(up.entry, options=changed(up.entry, interval))
    await settle_reload(rig)
    await rig.advance(30)
    assert Kind.KEPT_AT_SAVE in up.journal_kinds()
    assert Kind.HANDED_BACK not in up.journal_kinds()
    assert lowered(up.calls()[before:]) == []
    assert rig.state("sensor", "control_state").state == "heating"
    assert cap_writes(rig, cap) == []
    assert warning_events(events) == expected  # the save's run raised none
    if route != "gateway_thermostat":
        assert cap_issue(rig) is None


@pytest.mark.parametrize("flag", [True, "x"])
async def test_a_hand_back_owed_through_the_earlier_route_is_let_go_when_made(
    rig: Rig, hass_storage: dict[str, Any], flag: Any
) -> None:
    """The boiler was taken through the gateway, the options are the entity path's now, and the
    store still says a cap may be in force: the hand-back is made through the gateway, and the
    unit that made it is let go as soon as nothing is owed — it no longer waits for a release.
    Control takes the boiler through the entity; nothing is written for a cap."""
    number = FakeNumber(rig.hass, value=45.0)
    number.register()
    entity = TIMEOUT_ENTITY | {
        "setpoint_entity": number.entity_id,
        "confirmed_entity": number.entity_id,
    }
    entry = add_entry(rig, options(rig.zones, **entity, hand_back_timeout_min=1))
    seed_stores(hass_storage, entry, restorable(rig, **{FLAG: flag}), "0.2.2")
    await set_up(rig, entry)
    await rig.advance(130)
    assert rig.gateway.calls[:3] == HAND_BACK
    assert blockers(rig) == []  # not "hand-back on the earlier route"
    assert not unit_of(rig).hand_back_owed
    assert unit_of(rig).holding
    assert number.writes[:1] == [EXPECTED]  # control took the boiler through the entity
    assert cap_writes(rig) == []
    count = len(rig.gateway.calls)
    await rig.advance(300)
    assert len(rig.gateway.calls) == count  # nothing more to the gateway, no retry of a release


@pytest.mark.parametrize("flag", [True, ABSENT], ids=["flag", "no_flag"])
async def test_the_store_saved_after_the_start_has_no_flag(
    rig: Rig, hass_storage: dict[str, Any], flag: Any
) -> None:
    """The flag is read, never stored again: after a start, ten minutes of control and a stop,
    neither the control store nor the entry store's copy holds it."""
    await launch(rig, "gateway_thermostat", flag=flag, advance_s=600)
    await rig.switch(False)
    await rig.advance(130)  # the stores' delayed writes
    assert stored_without_flag(rig, hass_storage)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert stored_without_flag(rig, hass_storage)


@pytest.mark.parametrize("flag", [True, ABSENT], ids=["flag", "no_flag"])
async def test_control_state_has_no_cap_attribute(rig: Rig, flag: Any) -> None:
    """``modulation_cap_state`` is gone from Control state's attributes, whatever the store."""
    await launch(rig, "gateway_thermostat", flag=flag, advance_s=60)
    assert "modulation_cap_state" not in rig.state("sensor", "control_state").attributes


async def test_allowed_services_name_no_cap_service(rig: Rig) -> None:
    """The control entity's allowed services: the setpoint's and heating's on the gateway; on
    the entity path with a cap entity stored in another domain, that domain's ``set_value`` is
    not among them."""
    await launch(rig, "gateway_thermostat", flag=True, advance_s=30)
    assert unit_of(rig).allowed_services == {
        ("opentherm_gw", "set_control_setpoint"),
        ("opentherm_gw", "set_central_heating_ovrd"),
    }


async def test_a_stored_cap_entity_is_not_an_allowed_service_nor_a_written_entity(
    rig: Rig,
) -> None:
    from custom_components.vtherm_smart_boiler.transport.writers import (
        writer_entities,
        writer_services,
    )

    cap = CapNumber(rig.hass)
    await launch(rig, "held_entity", flag=True, cap=cap, advance_s=60)
    control = unit_of(rig).options
    assert ("number", "set_value") not in unit_of(rig).allowed_services
    assert ("number", "set_value") not in writer_services(control)
    assert cap.entity_id not in writer_entities(control)
    assert cap_writes(rig, cap) == []


# --- P-19: the stored cap entity is no longer followed --------------------------------------


def count_setups(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every setup of the plugin's entry from now on: a reload is one more."""
    import custom_components.vtherm_smart_boiler as plugin

    setups: list[str] = []
    real = plugin.async_setup_entry

    async def counted(hass: HomeAssistant, entry: Any) -> bool:
        setups.append(entry.entry_id)
        return await real(hass, entry)

    monkeypatch.setattr(plugin, "async_setup_entry", counted)
    return setups


async def held_with_cap(rig: Rig, **launching: Any) -> tuple[Up, CapNumber]:
    """The entity path holding the boiler, the registry knowing its setpoint entity and a stored
    cap entity."""
    registry = er.async_get(rig.hass)
    registry.async_get_or_create(
        "input_number", "test", "flow", suggested_object_id="fake_boiler_flow"
    )
    cap = CapNumber(rig.hass)
    cap.in_registry()  # before its state exists: the registry gives it the ID wanted
    up = await launch(rig, "ems_esp_one_minute", cap=cap, **launching)
    assert up.entry.options["control"]["modulation_cap_entity"] == cap.entity_id
    return up, cap


async def test_a_rename_of_the_stored_cap_entity_changes_nothing(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """P-19: the entity renamed in Home Assistant: the options are not saved (the old ID is
    kept), the entry is not reloaded, nothing is handed back, and the options the boiler was
    taken with keep the old ID."""
    up, cap = await held_with_cap(rig)
    options_before = copy.deepcopy(dict(up.entry.options))
    setups = count_setups(monkeypatch)
    before = len(up.calls())
    er.async_get(rig.hass).async_update_entity(cap.entity_id, new_entity_id="number.renamed_cap")
    await rig.advance(60)  # a reload would wait for the clock: it moves on in steps
    assert dict(up.entry.options) == options_before
    assert up.entry.options["control"]["modulation_cap_entity"] == cap.entity_id
    assert setups == []  # no reload
    assert up.entry.state is ConfigEntryState.LOADED
    since = up.calls()[before:]
    assert lowered(since) == []  # nothing handed back
    assert Kind.HANDED_BACK not in up.journal_kinds()
    assert rig.state("binary_sensor", "control").state == "on"
    assert stored_control(hass_storage, rig)["taken_with"]["modulation_cap_entity"] == (
        cap.entity_id
    )
    assert cap_writes(rig, cap) == []


async def test_the_removal_of_the_stored_cap_entity_is_not_reported(rig: Rig) -> None:
    """P-19: the entity removed from the registry: no ``entity_removed`` issue for it, and
    control goes on as before. (Negative: the setpoint's own entity removed is still reported.)"""
    up, cap = await held_with_cap(rig)
    er.async_get(rig.hass).async_remove(cap.entity_id)
    await rig.advance(60)
    entry_id = up.entry.entry_id
    registry = ir.async_get(rig.hass)
    assert registry.async_get_issue(DOMAIN, f"entity_removed_{entry_id}_{cap.entity_id}") is None
    removed = [
        issue_id
        for (domain, issue_id) in registry.issues
        if domain == DOMAIN and issue_id.startswith(f"entity_removed_{entry_id}")
    ]
    assert removed == []
    assert up.entry.state is ConfigEntryState.LOADED
    assert rig.state("binary_sensor", "control").state == "on"
    assert blockers(rig) == []
    assert lowered(up.calls()[-3:]) == []
    # The setpoint's entity is still followed for its removal.
    er.async_get(rig.hass).async_remove(up.number.entity_id if up.number else "")
    await rig.advance(30)
    assert (
        registry.async_get_issue(DOMAIN, f"entity_removed_{entry_id}_input_number.fake_boiler_flow")
        is not None
    )


async def test_the_setpoints_rename_is_still_followed(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The change takes out the cap's key only: the setpoint's entity renamed is followed — the
    options saved with its new ID, one reload — while the stored cap entity keeps its value."""
    up, cap = await held_with_cap(rig)
    setups = count_setups(monkeypatch)
    old = up.number.entity_id if up.number else ""
    new = "input_number.boiler_flow"
    er.async_get(rig.hass).async_update_entity(old, new_entity_id=new)
    rig.hass.states.async_remove(old)  # the device's entity shows under its new ID
    assert up.number is not None
    up.number.entity_id = new
    up.number.publish(up.number.value)
    await rig.advance(60)  # the save's reload waits for the clock
    assert up.entry.options["control"]["setpoint_entity"] == new
    assert up.entry.options["control"]["modulation_cap_entity"] == cap.entity_id
    assert len(setups) == 1  # one reload


async def test_an_entity_removed_issue_left_for_the_cap_by_an_earlier_version_goes_at_setup(
    rig: Rig,
) -> None:
    """0.2.4 may have raised ``entity_removed_<entry>_<cap entity>`` for a removed cap entity:
    the next setup deletes it — the options no longer name that entity as one control reads.
    Negative: an issue of the same kind for an entity the options do name stays."""
    cap = CapNumber(rig.hass)  # not in the registry: removed since
    stale = ir.async_get(rig.hass)

    def raise_stale(entry: MockConfigEntry) -> None:
        for entity in (cap.entity_id, "input_number.fake_boiler_flow"):
            ir.async_create_issue(
                rig.hass,
                DOMAIN,
                f"entity_removed_{entry.entry_id}_{entity}",
                is_fixable=False,
                is_persistent=True,
                severity=ir.IssueSeverity.WARNING,
                translation_key="entity_removed",
                translation_placeholders={"field": "x", "entity": entity},
            )

    up = await launch(rig, "ems_esp_one_minute", cap=cap, before_setup=raise_stale)
    entry_id = up.entry.entry_id
    assert stale.async_get_issue(DOMAIN, f"entity_removed_{entry_id}_{cap.entity_id}") is None
    assert (
        stale.async_get_issue(DOMAIN, f"entity_removed_{entry_id}_input_number.fake_boiler_flow")
        is not None
    )


async def test_a_restart_after_a_rename_does_not_refuse_decision_3s_restore(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """A stored cap entity the registry no longer knows under that ID (renamed, the options
    never changed): the options and the ``taken_with`` of the store both name the old ID, so
    they still compare equal and the last command is given again at once — no hand-back
    first. Negative: the same where the stored cap entity is no entity at all."""
    from homeassistant.core import CoreState

    for stored in ("number.gone_since", "", 5):
        rig.gateway.calls.clear()
        rig.hass.set_state(CoreState.starting)
        not_started(rig)
        entry = add_entry(rig, options(rig.zones, modulation_cap_entity=stored))
        seed_stores(
            hass_storage,
            entry,
            restorable(rig, taken_with=taken_with(rig, modulation_cap_entity=stored)),
            "0.2.2",
        )
        await set_up(rig, entry)
        await rig.advance(10)
        assert rig.gateway.calls[:2] == [("setpoint", RESTORED), ("ch", True)], stored
        assert ("setpoint", 0.0) not in rig.gateway.calls, stored
        assert blockers(rig) == [] or "ha_starting" in blockers(rig)
        assert cap_writes(rig) == []
        assert await rig.hass.config_entries.async_remove(entry.entry_id)
        await rig.hass.async_block_till_done()


# --- W18-D2 (b): a store that still says a cap may be in force -------------------------------


def assert_warning(rig: Rig, key: str) -> None:
    """The one issue ``modulation_cap_not_released_<entry>`` is up with translation key ``key``
    (not the other text's), persistent, not fixable, a warning; none under the device key's own
    id."""
    found = cap_issue(rig)
    assert found is not None
    assert found.translation_key == key
    assert found.translation_key != (DEVICE_KEY if key == GATEWAY_KEY else GATEWAY_KEY)
    assert no_device_id_issue(rig)
    assert found.is_persistent
    assert not found.is_fixable
    assert found.severity is ir.IssueSeverity.WARNING
    assert found.domain == DOMAIN
    assert found.translation_key in EN["issues"]


@pytest.mark.parametrize("flag", SET_FLAGS, ids=SET_IDS)
@pytest.mark.parametrize(
    ("route", "key"),
    [
        ("gateway_thermostat", GATEWAY_KEY),
        ("mqtt_firmware", GATEWAY_KEY),
        ("held_entity", DEVICE_KEY),
    ],
)
async def test_a_set_flag_raises_one_persistent_warning_by_the_write_path(
    rig: Rig, route: str, key: str, flag: Any
) -> None:
    """An OTGW (``opentherm_gw`` and the firmware's MQTT): its key is
    ``modulation_cap_not_released``; an entity whose values do not lapse: the ``_device`` one.
    Persistent, not fixable, a warning — raised once for the start and the minutes after it,
    and nothing is written for the cap."""
    events = collect_issues(rig)
    await launch(rig, route, flag=flag, advance_s=600)
    assert_warning(rig, key)
    assert warning_events(events) == ["create"]
    assert cap_writes(rig) == []


@pytest.mark.parametrize("flag", SET_FLAGS, ids=SET_IDS)
async def test_a_relay_gets_the_device_warning(rig: Rig, relay: FakeRelay, flag: Any) -> None:
    """A relay never had a cap, but who the last version ran with cannot be known: the
    warning's device text, written nothing."""
    entry = add_entry(rig, relay_options(rig.zones))
    ran_before(rig, entry, {FLAG: flag})
    await set_up(rig, entry)
    await rig.advance(30)
    assert_warning(rig, DEVICE_KEY)
    assert cap_writes(rig) == []


@pytest.mark.parametrize("flag", SET_FLAGS, ids=SET_IDS)
@pytest.mark.parametrize("route", EXPIRING_ROUTES)
async def test_an_entity_whose_values_lapse_raises_no_warning(
    rig: Rig, route: str, flag: Any
) -> None:
    """EMS-ESP's ``selburnpow`` lapses by itself within about a minute: a cap left there is
    gone — no warning, nothing written."""
    events = collect_issues(rig)
    cap = CapNumber(rig.hass)
    await launch(rig, route, flag=flag, cap=cap, advance_s=600)
    assert cap_issue(rig) is None
    assert warning_events(events) == []
    assert cap_writes(rig, cap) == []


@pytest.mark.parametrize("flag", CLEAR_FLAGS, ids=CLEAR_IDS)
@pytest.mark.parametrize("route", WRITE_ROUTES)
async def test_a_clear_flag_raises_nothing_on_any_route(rig: Rig, route: str, flag: Any) -> None:
    """A clear "no" (false, zero, none) or no flag at all: no warning, on any route."""
    events = collect_issues(rig)
    await launch(rig, route, flag=flag, advance_s=60)
    assert cap_issue(rig) is None
    assert warning_events(events) == []
    assert cap_writes(rig) == []


@pytest.mark.parametrize("flag", CLEAR_FLAGS, ids=CLEAR_IDS)
async def test_a_clear_flag_raises_nothing_on_a_relay(
    rig: Rig, relay: FakeRelay, flag: Any
) -> None:
    events = collect_issues(rig)
    entry = add_entry(rig, relay_options(rig.zones))
    if flag is not ABSENT:
        ran_before(rig, entry, {FLAG: flag})
    await set_up(rig, entry)
    await rig.advance(30)
    assert cap_issue(rig) is None
    assert warning_events(events) == []
    assert cap_writes(rig) == []


@pytest.mark.parametrize(
    "bad_control",
    [["opentherm_gw"], "opentherm_gw", {"write_path": "opentherm_gw", "hard_min": "nan"}],
    ids=["list", "text", "nan"],
)
async def test_options_that_cannot_be_read_get_the_device_warning(
    rig: Rig, bad_control: Any
) -> None:
    """The control section cannot be used (the cautious side of D2): the plugin cannot say where
    a cap could be, so the device text — and nothing is written."""
    entry = add_entry(rig, options(rig.zones) | {"control": bad_control})
    ran_before(rig, entry, {FLAG: True})
    await set_up(rig, entry)
    await rig.advance(60)
    assert entry.state is ConfigEntryState.LOADED
    assert not entry.runtime_data.config.control.configured
    assert_warning(rig, DEVICE_KEY)
    assert cap_writes(rig) == []


@pytest.mark.parametrize("flag", [True, "x"])
async def test_the_earlier_units_route_decides_the_text(
    rig: Rig, hass_storage: dict[str, Any], flag: Any
) -> None:
    """The boiler taken through the gateway, the options now the entity path's with values that
    lapse: the earlier unit holds the flag, its gateway route decides — the gateway text, one
    warning, once."""
    events = collect_issues(rig)
    number = FakeNumber(rig.hass, value=45.0)
    number.register()
    entity = TIMEOUT_ENTITY | {
        "setpoint_entity": number.entity_id,
        "confirmed_entity": number.entity_id,
    }
    entry = add_entry(rig, options(rig.zones, **entity, hand_back_timeout_min=1))
    seed_stores(hass_storage, entry, restorable(rig, **{FLAG: flag}), "0.2.2")
    await set_up(rig, entry)
    await rig.advance(130)
    assert_warning(rig, GATEWAY_KEY)
    assert warning_events(events) == ["create"]
    assert cap_writes(rig) == []


async def test_the_earlier_unit_that_lapses_raises_no_warning_whatever_the_options_say(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The mirror: the boiler taken through a lapsing entity, the options now the gateway's. The
    unit that holds the flag is the earlier one, an entity whose values lapse: no warning."""
    number = FakeNumber(rig.hass, value=45.0)
    number.register()
    entity = TIMEOUT_ENTITY | {
        "setpoint_entity": number.entity_id,
        "confirmed_entity": number.entity_id,
    }
    entry = add_entry(rig, options(rig.zones))
    taken = taken_with(rig, **entity, hand_back_timeout_min=1)
    seed_stores(
        hass_storage,
        entry,
        restorable(rig, taken_with=taken, **{FLAG: True, "hand_back_pending": True}),
        "0.2.2",
    )
    await set_up(rig, entry)
    await rig.advance(130)
    assert cap_issue(rig) is None
    assert cap_writes(rig) == []


@pytest.mark.parametrize(
    ("taken", "key"),
    [("gateway", GATEWAY_KEY), ("held", DEVICE_KEY), ("lapsing", None)],
)
async def test_a_unit_left_only_to_hand_back_raises_its_routes_warning_once(
    rig: Rig, hass_storage: dict[str, Any], taken: str, key: str | None
) -> None:
    """Control left the options while a hand-back is owed: the unit built from the options the
    boiler was taken with holds the flag — its route decides (the gateway, an entity that
    holds, an entity that lapses), and the warning comes once, not a second time."""
    events = collect_issues(rig)
    number = FakeNumber(rig.hass, value=45.0)
    number.register()
    if taken == "gateway":
        control = taken_with(rig)
    elif taken == "held":
        control = taken_with(rig, **held_entity(number))
    else:
        entity = TIMEOUT_ENTITY | {
            "setpoint_entity": number.entity_id,
            "confirmed_entity": number.entity_id,
        }
        control = taken_with(rig, **entity, hand_back_timeout_min=1)
    state = {"controlling": True, "hand_back_pending": True, FLAG: True, "taken_with": control}
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=without_control(options(rig.zones))
    )
    entry.add_to_hass(rig.hass)
    seed_stores(hass_storage, entry, state, "0.2.2")
    await set_up(rig, entry)
    await rig.advance(180)
    if key is None:
        assert cap_issue(rig) is None
        assert warning_events(events) == []
    else:
        assert_warning(rig, key)
        assert warning_events(events) == ["create"]
    assert cap_writes(rig) == []


async def assert_second_start_is_quiet(
    rig: Rig, hass_storage: dict[str, Any], events: list[Any], owed: dict[str, Any] | None = None
) -> None:
    """After a first start that raised the warning: the stores no longer hold the flag — and, where
    a hand-back is owed, still say it is — so the issue deleted, a reload and then an unload and
    a setup (as after Home Assistant's restart) raise nothing and report no issue change."""
    assert rig.entry is not None
    entry = rig.entry
    assert stored_without_flag(rig, hass_storage)
    if owed is not None:
        stored = stored_control(hass_storage, rig)
        assert {key: stored.get(key) for key in owed} == owed  # still owed, as it was
    ir.async_delete_issue(rig.hass, DOMAIN, f"{ISSUE}_{entry.entry_id}")
    events.clear()
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(120)
    assert cap_issue(rig) is None
    assert warning_events(events) == []
    assert stored_without_flag(rig, hass_storage)
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(120)
    assert cap_issue(rig) is None
    assert warning_events(events) == []
    if owed is not None:
        stored = stored_control(hass_storage, rig)
        assert {key: stored.get(key) for key in owed} == owed


@pytest.mark.parametrize("flag", SET_FLAGS, ids=SET_IDS)
async def test_control_out_of_the_options_with_nothing_owed_still_warns_once(
    rig: Rig, hass_storage: dict[str, Any], flag: Any
) -> None:
    """No control section, no hand-back owed, no unit that restores: the store's flag still says
    a cap may be in force — the cautious side, the device text, once, nothing written."""
    events = collect_issues(rig)
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=without_control(options(rig.zones))
    )
    entry.add_to_hass(rig.hass)
    seed_stores(hass_storage, entry, {FLAG: flag}, "0.2.2")
    await set_up(rig, entry)
    await rig.advance(180)
    assert_warning(rig, DEVICE_KEY)
    assert warning_events(events) == ["create"]
    assert rig.gateway.calls == []  # nothing written to the boiler
    assert cap_writes(rig) == []
    # The flag is not stored again: a second start raises nothing new.
    await assert_second_start_is_quiet(rig, hass_storage, events)
    assert rig.gateway.calls == []
    assert cap_writes(rig) == []


@pytest.mark.parametrize("flag", CLEAR_FLAGS, ids=CLEAR_IDS)
async def test_control_out_of_the_options_with_a_clear_flag_raises_nothing(
    rig: Rig, hass_storage: dict[str, Any], flag: Any
) -> None:
    events = collect_issues(rig)
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=without_control(options(rig.zones))
    )
    entry.add_to_hass(rig.hass)
    seed_stores(hass_storage, entry, {} if flag is ABSENT else {FLAG: flag}, "0.2.2")
    await set_up(rig, entry)
    await rig.advance(180)
    assert cap_issue(rig) is None
    assert warning_events(events) == []
    assert rig.gateway.calls == []


@pytest.mark.parametrize(
    "unreadable",
    [{"write_path": "nonsense"}, ["opentherm_gw"], "opentherm_gw", {"write_path": 5}],
    ids=["unknown_path", "list", "text", "number"],
)
async def test_a_hand_back_owed_with_unreadable_taken_options_warns_once(
    rig: Rig, hass_storage: dict[str, Any], unreadable: Any
) -> None:
    """A hand-back owed with control out of the options and the options that took the boiler
    unreadable — no unit restores: the plugin cannot say where a cap could be, so the device
    text, once, never a second warning, and nothing written for the cap."""
    events = collect_issues(rig)
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=without_control(options(rig.zones))
    )
    entry.add_to_hass(rig.hass)
    state = {"controlling": True, "hand_back_pending": True, FLAG: True, "taken_with": unreadable}
    seed_stores(hass_storage, entry, state, "0.2.2")
    await set_up(rig, entry)
    await rig.advance(180)
    assert_warning(rig, DEVICE_KEY)
    assert warning_events(events) == ["create"]
    assert cap_writes(rig) == []
    # The flag is not stored again, and the hand-back stays owed, with the options it is owed by.
    owed = {"controlling": True, "hand_back_pending": True, "taken_with": unreadable}
    await assert_second_start_is_quiet(rig, hass_storage, events, owed)
    assert cap_writes(rig) == []


@pytest.mark.parametrize(
    "unreadable",
    [["x"], "x", {"write_path": "nonsense"}, {"write_path": 5}],
    ids=["list", "text", "unknown_path", "number"],
)
async def test_a_units_own_unknown_route_gets_the_device_warning_once(
    rig: Rig, hass_storage: dict[str, Any], unreadable: Any
) -> None:
    """Control in the options (a gateway entry), a hand-back owed, the flag set and the options
    that took the boiler unreadable: the unit goes through its own options but cannot know
    where a cap could have been — the device text, never the gateway's, once, and nothing is
    written for a cap."""
    events = collect_issues(rig)
    entry = add_entry(rig, options(rig.zones))
    state = {"controlling": True, "hand_back_pending": True, FLAG: True, "taken_with": unreadable}
    seed_stores(hass_storage, entry, state, "0.2.2")
    await set_up(rig, entry)
    await rig.advance(180)
    assert_warning(rig, DEVICE_KEY)
    assert warning_events(events) == ["create"]
    assert cap_writes(rig) == []


async def test_a_unit_that_restores_raises_the_warning_and_nothing_else_a_second(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """Control in the options and the store's flag set: the unit's restore raises the warning, so
    the path for "no unit restores" adds none — one creation, never an update, the gateway's
    text, across the start and ten minutes."""
    events = collect_issues(rig)
    entry = add_entry(rig, options(rig.zones))
    seed_stores(hass_storage, entry, {FLAG: True}, "0.2.2")
    await set_up(rig, entry)
    await rig.advance(600)
    assert_warning(rig, GATEWAY_KEY)
    assert warning_events(events) == ["create"]


async def test_a_second_start_raises_nothing_new(rig: Rig, hass_storage: dict[str, Any]) -> None:
    """The flag is not stored again: once the user has dealt with the warning (here, the issue
    deleted), a reload and a restart of the entry raise none."""
    events = collect_issues(rig)
    up = await launch(rig, "gateway_thermostat", flag=True, advance_s=300)
    assert_warning(rig, GATEWAY_KEY)
    assert warning_events(events) == ["create"]
    await rig.switch(False)
    await rig.advance(130)
    assert stored_without_flag(rig, hass_storage)
    ir.async_delete_issue(rig.hass, DOMAIN, f"{ISSUE}_{up.entry.entry_id}")
    events.clear()
    assert await rig.hass.config_entries.async_reload(up.entry.entry_id)
    await rig.hass.async_block_till_done()
    await rig.advance(120)
    assert cap_issue(rig) is None
    assert warning_events(events) == []
    # And a start from the stores as they are now, as after Home Assistant's restart.
    assert await rig.hass.config_entries.async_unload(up.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert await rig.hass.config_entries.async_setup(up.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(60)
    assert cap_issue(rig) is None
    assert warning_events(events) == []
    assert cap_writes(rig) == []


async def test_removing_the_entry_deletes_the_warning(rig: Rig) -> None:
    """``async_remove_entry`` deletes the issue with the plugin's other issues — for each text."""
    for route, key in (("gateway_thermostat", GATEWAY_KEY), ("held_entity", DEVICE_KEY)):
        up = await launch(rig, route, flag=True, advance_s=60)
        issue_id = f"{ISSUE}_{up.entry.entry_id}"
        registry = ir.async_get(rig.hass)
        found = registry.async_get_issue(DOMAIN, issue_id)
        assert found is not None
        assert found.translation_key == key
        await rig.switch(False)
        assert await rig.hass.config_entries.async_remove(up.entry.entry_id)
        await rig.hass.async_block_till_done()
        assert registry.async_get_issue(DOMAIN, issue_id) is None
        left = [
            found
            for (domain, found_id), found in registry.issues.items()
            if domain == DOMAIN and found_id.startswith("modulation_cap_not_released")
        ]
        assert left == []
        rig.gateway.calls.clear()


# --- the warning's texts ----------------------------------------------------------------------


def plain(text: str) -> str:
    """The text with Home Assistant's curly quotes as straight ones: the plan types its quotes
    straight; the words, dashes and the minus sign are compared as they are."""
    for curly, straight in ((0x201C, '"'), (0x201D, '"'), (0x2019, "'")):
        text = text.replace(chr(curly), straight)
    return text


TITLE = "A modulation cap may still limit the boiler"
GATEWAY_TEXT = (
    "An earlier version (0.2.3-beta.1) may have left a maximum-modulation override in the "
    "OpenTherm Gateway, and this version no longer removes it: the boiler may not reach its "
    "full power. Clear the gateway's override — in Home Assistant, the OpenTherm Gateway "
    'action "Set maximum modulation" with level −1 — or switch the gateway off and on '
    "again, which drops it. Do not set it to 100 %: that override never lapses and takes the "
    "place of a room thermostat's own maximum. Then ignore this message."
)
DEVICE_TEXT = (
    "An earlier version (0.2.3-beta.1) may have left a lower maximum modulation on the boiler "
    "or on the device that writes to it, and this version no longer removes it: the boiler may "
    "not reach its full power. Set the device's maximum modulation back to its own value, "
    "usually 100 %; on an OpenTherm Gateway, clear its override instead (100 % there never "
    "lapses). Then ignore this message."
)


@pytest.mark.parametrize(("key", "text"), [(GATEWAY_KEY, GATEWAY_TEXT), (DEVICE_KEY, DEVICE_TEXT)])
def test_the_english_warning_texts_are_the_plans_word_for_word(key: str, text: str) -> None:
    found = EN["issues"][key]
    assert plain(found["title"]) == TITLE
    assert plain(found["description"]) == text
    assert set(found) == {"title", "description"}  # not fixable: no flow


def test_the_gateway_text_names_the_clear_level_and_the_never_lapsing_override() -> None:
    description = plain(EN["issues"][GATEWAY_KEY]["description"])
    assert "−1" in description
    assert "never lapses" in description
    assert "Do not set it to 100 %" in description
    assert "never lapses" in plain(EN["issues"][DEVICE_KEY]["description"])


@pytest.mark.parametrize("key", [GATEWAY_KEY, DEVICE_KEY])
def test_the_polish_warning_texts_are_there_in_the_same_shape(key: str) -> None:
    """Key parity with English: a title and a description, none empty, the same placeholders
    (none). The gateway's names the level to clear."""
    found = PL["issues"][key]
    assert set(found) == set(EN["issues"][key])
    assert all(isinstance(text, str) and text.strip() for text in found.values())
    assert "{" not in found["description"]
    if key == GATEWAY_KEY:
        assert "−1" in found["description"] or "-1" in found["description"]


@pytest.mark.parametrize("texts", [EN, PL], ids=["en", "pl"])
def test_the_removed_attribute_has_no_text(texts: dict[str, Any]) -> None:
    """P-76: a text nothing uses is a fault — the attribute's name goes with it; the others
    stay."""
    attributes = texts["entity"]["sensor"]["control_state"]["state_attributes"]
    assert "modulation_cap_state" not in attributes
    assert attributes, "the other attributes keep their names"
    assert "modulation_cap_not_released_device" in texts["issues"]
