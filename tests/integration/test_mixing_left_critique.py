"""W42 after the code's critique (2026-12-21), ``plan-w42-mixing-hand-back.md``, "The integration
disabled, or its setup failed with the settings read", "The entity is driven by another circuit
now" and "The entity a circuit no longer uses" (both "added likewise").

Groups: a valve left when the integration is disabled while its device is unavailable (a position
valve and a controller); a setup that fails after the control state was read; a record whose
entity another circuit drives now (in the same save, and in a later one with the notice already
up); the two drive fields of a circuit, the unused one hidden in the form (the "entity gone"
notice, a rename, the relay's field); the texts the critique changed.

Example values only; the helpers and the fixtures are those of ``test_mixing_left.py``.
"""

# ruff: noqa: F811

from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .test_control import (  # the rig fixture comes with them
    HAND_BACK,
    Rig,
    add_entry,
    rig,  # noqa: F401
    set_up,
)
from .test_control_mixing import (
    TARGET,
    VALVE,
    devices,
    mixed,
    mixing_options,
    start_mixing,
)
from .test_mixing_left import (
    EN_TEXTS,
    KEYS,
    PL_TEXTS,
    PLACEHOLDER,
    PLACEHOLDERS,
    assert_told_target,
    assert_told_valve,
    held_for,
    held_in_store,
    hold_target,
    hold_valve,
    issue_failing,
    issue_for,
    issues_left,
    left_text,
    mixing_raised,
    now_options,
    raised,  # noqa: F401
    register,
    save,
    seed,
    target_back,
    target_gone,
    target_record,
    valve_record,
    with_circuit,
    written_to,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ENTITY = {"target": TARGET, "position": VALVE}
DRIVES = pytest.mark.parametrize("drive", ["target", "position"])
VALVE_ATTRIBUTES = {"supported_features": 15}


# --- the two drives, the same way -----------------------------------------------------------------


async def hold(rig: Rig, drive: str) -> list[tuple[str, Any]]:
    """The drive holds its device: a controller at 30 with 35 found, a valve part open."""
    return await (hold_target(rig) if drive == "target" else hold_valve(rig))


def device_gone(rig: Rig, drive: str) -> None:
    if drive == "target":
        target_gone(rig)
    else:
        rig.hass.states.async_set(VALVE, "unavailable", VALVE_ATTRIBUTES)


def device_back(rig: Rig, drive: str, value: str = "35.0") -> None:
    if drive == "target":
        target_back(rig, value)
    else:
        rig.hass.states.async_set(VALVE, "open", {"current_position": 40} | VALVE_ATTRIBUTES)


def assert_told(rig: Rig, drive: str) -> ir.IssueEntry:
    if drive == "target":
        return assert_told_target(rig.hass, TARGET, 35.0)
    return assert_told_valve(rig.hass, VALVE)


def handed_back(writes: list[tuple[str, Any]], drive: str, since: int = 0) -> bool:
    """The last write to the device since ``since`` is the hand-back: the old temperature, or the
    valve closed."""
    done = written_to(writes, ENTITY[drive], since)
    return bool(done) and done[-1] == (35.0 if drive == "target" else 0)


def record(drive: str) -> dict[str, Any]:
    return target_record() if drive == "target" else valve_record()


async def disable(rig: Rig) -> None:
    assert rig.entry is not None
    await rig.hass.config_entries.async_set_disabled_by(
        rig.entry.entry_id, ConfigEntryDisabler.USER
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry.state is ConfigEntryState.NOT_LOADED
    assert rig.entry.disabled_by is ConfigEntryDisabler.USER


async def enable(rig: Rig) -> None:
    assert rig.entry is not None
    await rig.hass.config_entries.async_set_disabled_by(rig.entry.entry_id, None)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(30)
    assert rig.entry.state is ConfigEntryState.LOADED


async def settle_off(rig: Rig) -> None:
    """Control switched off (a no-op where it is off already): what it holds is handed back."""
    await rig.switch(False)
    await rig.advance(30)


def renamed_circuit(opts: dict[str, Any], new_id: str = "wall") -> dict[str, Any]:
    """The mixing circuit taken out and a new one put in on the same entity, in one save."""
    return with_circuit(opts, id=new_id)


# === the integration disabled while its device is unavailable ===================================


@DRIVES
async def test_a_disable_with_the_device_unavailable_tells_the_valve_and_keeps_the_record(
    rig: Rig, hass_storage: dict[str, Any], drive: str
) -> None:
    """The notice is up, the record stays in the store, the boiler's own hand-back is made as
    before — and nothing is written to the device that cannot be reached."""
    writes = await hold(rig, drive)
    device_gone(rig, drive)
    count = len(writes)
    await disable(rig)
    assert_told(rig, drive)
    assert held_for(hass_storage, rig, ENTITY[drive])  # the record stays
    assert rig.gateway.calls[-3:] == HAND_BACK
    assert rig.gateway.override is None
    assert written_to(writes, ENTITY[drive], count) == []


@DRIVES
async def test_enabled_again_with_the_device_back_the_valve_is_handed_back_and_the_notice_goes(
    rig: Rig, hass_storage: dict[str, Any], drive: str
) -> None:
    writes = await hold(rig, drive)
    device_gone(rig, drive)
    await disable(rig)
    assert_told(rig, drive)
    count = len(writes)
    device_back(rig, drive)
    await enable(rig)
    # Handed back, or taken back (control's stored wish may hold the valve again): the notice is
    # gone either way, and the hand-back that follows puts back what the first run found.
    assert issue_for(rig.hass, ENTITY[drive]) is None
    assert issues_left(rig.hass) == {}
    await settle_off(rig)
    assert handed_back(writes, drive, count)
    assert issues_left(rig.hass) == {}
    assert held_in_store(hass_storage, rig) is None


@DRIVES
async def test_enabled_again_with_the_device_still_gone_keeps_the_notice_and_the_record(
    rig: Rig, hass_storage: dict[str, Any], drive: str
) -> None:
    """Its circuit is in the settings: it is tried at every step, and the notice stays until
    it is taken back."""
    writes = await hold(rig, drive)
    device_gone(rig, drive)
    await disable(rig)
    count = len(writes)
    await enable(rig)
    assert written_to(writes, ENTITY[drive], count) == []
    assert held_for(hass_storage, rig, ENTITY[drive])
    device_back(rig, drive)
    await rig.advance(60)
    await settle_off(rig)
    assert handed_back(writes, drive, count)
    assert issue_for(rig.hass, ENTITY[drive]) is None
    assert held_in_store(hass_storage, rig) is None


@DRIVES
async def test_a_disable_with_the_hand_back_made_tells_nothing(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str], drive: str
) -> None:
    writes = await hold(rig, drive)
    await disable(rig)
    assert handed_back(writes, drive)
    assert issues_left(rig.hass) == {}
    assert mixing_raised(raised) == []
    assert held_in_store(hass_storage, rig) is None
    assert rig.gateway.calls[-3:] == HAND_BACK


@DRIVES
async def test_a_disable_with_nothing_held_tells_nothing(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str], drive: str
) -> None:
    writes = await start_mixing(rig, drive)  # control never switched on: nothing is held
    device_gone(rig, drive)
    await disable(rig)
    assert issues_left(rig.hass) == {}
    assert mixing_raised(raised) == []
    assert held_in_store(hass_storage, rig) is None
    assert written_to(writes, ENTITY[drive]) == []


async def test_a_disable_after_a_switch_off_with_the_device_back_tells_nothing(
    rig: Rig, raised: list[str]
) -> None:
    writes = await hold_target(rig)
    await rig.switch(False)
    await rig.advance(30)
    assert written_to(writes, TARGET)[-1] == 35.0
    await disable(rig)
    assert issues_left(rig.hass) == {}
    assert mixing_raised(raised) == []


@DRIVES
async def test_a_failure_while_raising_the_notice_stops_neither_the_unload_nor_the_boiler_hand_back(
    rig: Rig,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    drive: str,
) -> None:
    await hold(rig, drive)
    device_gone(rig, drive)
    issue_failing(monkeypatch, f"mixing_left_{ENTITY[drive]}")
    await disable(rig)  # no crash, the entry is unloaded
    assert rig.gateway.calls[-3:] == HAND_BACK
    assert rig.gateway.override is None
    assert issues_left(rig.hass) == {}  # it could not be raised
    assert held_for(hass_storage, rig, ENTITY[drive])  # the record stays: told at a later start


@DRIVES
async def test_a_notice_that_failed_at_a_disable_is_raised_by_the_next_setup_that_cannot_take_it(
    rig: Rig,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    drive: str,
) -> None:
    """The record stayed: the next setup, now with the circuit gone from the settings, tells it."""
    await hold(rig, drive)
    device_gone(rig, drive)
    issue_failing(monkeypatch, f"mixing_left_{ENTITY[drive]}")
    await disable(rig)
    monkeypatch.undo()
    assert rig.entry is not None
    rig.hass.config_entries.async_update_entry(
        rig.entry,
        options={
            **now_options(rig),
            "circuits": [c for c in now_options(rig)["circuits"] if c["id"] != "floor"],
        },
    )
    await enable(rig)
    assert_told(rig, drive)


# === a setup that fails after the control state was read ========================================


def fail_platforms_once(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """The next setup fails late, in its platforms — after the control state was read and the
    units were made."""
    original = rig.hass.config_entries.async_forward_entry_setups
    failures = [RuntimeError("the platforms could not be set up")]

    async def forward(*args: Any, **kwargs: Any) -> None:
        if failures:
            raise failures.pop()
        await original(*args, **kwargs)

    monkeypatch.setattr(rig.hass.config_entries, "async_forward_entry_setups", forward)


@DRIVES
async def test_a_setup_that_fails_with_a_valve_still_held_tells_it_and_the_next_good_one_clears_it(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch, drive: str
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    mixed(rig, "20.0")
    entry = add_entry(rig, mixing_options(rig, drive))
    seed(rig, entry, {"floor": record(drive)})
    rig.entry = entry
    device_gone(rig, drive)
    fail_platforms_once(rig, monkeypatch)
    assert not await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert_told(rig, drive)
    assert held_for(hass_storage, rig, ENTITY[drive])  # the record stays
    assert written_to(writes, ENTITY[drive]) == []  # nothing written to a device out of reach
    # The next good setup, the device back: handed back, the notice gone.
    device_back(rig, drive)
    await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(30)
    assert entry.state is ConfigEntryState.LOADED
    assert handed_back(writes, drive)
    assert issue_for(rig.hass, ENTITY[drive]) is None
    await rig.advance(30)
    assert held_in_store(hass_storage, rig) is None


@DRIVES
async def test_a_setup_that_fails_after_the_valve_was_handed_back_tells_nothing(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch, drive: str
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, drive))
    seed(rig, entry, {"floor": record(drive)})
    rig.entry = entry
    fail_platforms_once(rig, monkeypatch)
    assert not await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert issues_left(rig.hass) == {}
    assert handed_back(writes, drive)


async def test_a_failing_issue_registry_does_not_change_how_a_setup_fails(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    seed(rig, entry, {"floor": target_record()})
    rig.entry = entry
    target_gone(rig)
    fail_platforms_once(rig, monkeypatch)
    issue_failing(monkeypatch, f"mixing_left_{TARGET}")
    assert not await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR  # as without the notice: no new error
    assert issues_left(rig.hass) == {}
    assert held_for(hass_storage, rig, TARGET)


# === an entity another circuit drives now =======================================================


@DRIVES
async def test_a_circuit_taken_out_and_a_new_one_on_its_entity_in_one_save_tells_nothing(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str], drive: str
) -> None:
    """No notice, the record out of the store, the new circuit drives the entity (its writes go
    out), and its own hand-back puts back what it found itself."""
    writes = await hold(rig, drive)
    device_gone(rig, drive)
    count = len(writes)
    await save(rig, renamed_circuit(now_options(rig)))
    assert rig.entry is not None
    assert rig.entry.state is ConfigEntryState.LOADED
    assert issue_for(rig.hass, ENTITY[drive]) is None
    assert mixing_raised(raised) == []
    assert "floor" not in (held_in_store(hass_storage, rig) or {})  # the old record is out
    device_back(rig, drive, "33.0")
    await rig.switch(True)
    await rig.advance(90)
    news = written_to(writes, ENTITY[drive], count)
    assert news, "the new circuit drives its entity"
    if drive == "target":
        assert news[0] == 30.0
        assert rig.entry.runtime_data.control.stored()["mixing"]["wall"]["found"] == 33.0
    else:
        assert max(news) > 0
    assert issue_for(rig.hass, ENTITY[drive]) is None
    # Its own hand-back: what the new circuit found, never the old circuit's 35.
    await rig.switch(False)
    await rig.advance(30)
    assert written_to(writes, ENTITY[drive])[-1] == (33.0 if drive == "target" else 0)
    assert issues_left(rig.hass) == {}
    assert held_in_store(hass_storage, rig) is None


@DRIVES
async def test_the_same_in_a_later_save_with_the_notice_already_up_clears_it(
    rig: Rig, hass_storage: dict[str, Any], drive: str
) -> None:
    """First the circuit is taken out with its device unavailable: told. A later save puts a new
    circuit on the same entity: the notice goes, since the plugin writes there again."""
    writes = await hold(rig, drive)
    original = now_options(rig)
    device_gone(rig, drive)
    await save(rig, with_floor_gone(now_options(rig)))
    assert_told(rig, drive)
    assert held_for(hass_storage, rig, ENTITY[drive])  # told, held until its notice goes (G2)
    device_back(rig, drive, "33.0")
    assert_told(rig, drive)  # nothing confirmed it: still up
    count = len(writes)
    await save(rig, renamed_circuit(original))
    assert rig.entry is not None
    assert rig.entry.state is ConfigEntryState.LOADED
    assert issue_for(rig.hass, ENTITY[drive]) is None
    await rig.switch(True)
    await rig.advance(90)
    assert written_to(writes, ENTITY[drive], count)  # the new circuit's writes go out
    await rig.switch(False)
    await rig.advance(30)
    assert written_to(writes, ENTITY[drive])[-1] == (33.0 if drive == "target" else 0)
    assert issues_left(rig.hass) == {}
    assert held_in_store(hass_storage, rig) is None


def with_floor_gone(opts: dict[str, Any]) -> dict[str, Any]:
    opts["circuits"] = [c for c in opts["circuits"] if c["id"] != "floor"]
    return opts


async def test_a_notice_for_an_entity_no_circuit_drives_stays_through_a_later_save(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The counterpart: a later save that keeps the entity out of every circuit leaves the notice
    where it is, until it is confirmed."""
    await hold_target(rig)
    target_gone(rig)
    await save(rig, with_floor_gone(now_options(rig)))
    assert_told_target(rig.hass, TARGET, 35.0)
    later = now_options(rig)
    later["circuits"][0]["name"] = "Radiators"  # a save that changes something else
    await save(rig, later)
    assert_told_target(rig.hass, TARGET, 35.0)


async def test_a_notice_for_another_entity_is_not_cleared_by_a_circuit_on_this_one(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """Two notices up; a new circuit takes only one of the entities: the other stays."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    seed(
        rig,
        entry,
        {"floor": target_record(), "old": target_record("number.old_target", 33.0)},
    )
    await set_up(rig, entry)
    assert issue_for(rig.hass, "number.old_target") is not None
    assert issue_for(rig.hass, TARGET) is None  # the floor's own entity: not told
    await save(rig, renamed_circuit(now_options(rig)))
    assert issue_for(rig.hass, "number.old_target") is not None
    assert issue_for(rig.hass, TARGET) is None


# === the two drive fields of a circuit, the unused one hidden ====================================

HIDDEN_FIELD = {"position": "mixing_target_entity", "target": "mixing_valve_entity"}
USED_FIELD = {"position": "mixing_valve_entity", "target": "mixing_target_entity"}
HIDDEN_ENTITY = {"position": TARGET, "target": VALVE}


def entity_removed(rig: Rig, entity: str) -> ir.IssueEntry | None:
    assert rig.entry is not None
    return ir.async_get(rig.hass).async_get_issue(
        DOMAIN, f"entity_removed_{rig.entry.entry_id}_{entity}"
    )


async def start_with_both_fields(rig: Rig, drive: str) -> None:
    """The circuit's drive uses one field; the other, hidden in the form, still stores an entity
    (which is there, as an old choice would be). Both are in the entity registry."""
    register(rig, VALVE)
    register(rig, TARGET)
    await start_mixing(rig, drive, **{HIDDEN_FIELD[drive]: HIDDEN_ENTITY[drive]})
    assert rig.entry is not None
    [floor] = [c for c in rig.entry.options["circuits"] if c["id"] == "floor"]
    assert floor["mixing_drive"] == drive
    assert floor[HIDDEN_FIELD[drive]] == HIDDEN_ENTITY[drive]  # stored, as the form leaves it


@DRIVES
async def test_the_hidden_field_s_entity_removed_raises_no_entity_gone_notice(
    rig: Rig, drive: str
) -> None:
    await start_with_both_fields(rig, drive)
    er.async_get(rig.hass).async_remove(HIDDEN_ENTITY[drive])
    rig.hass.states.async_remove(HIDDEN_ENTITY[drive])
    await rig.hass.async_block_till_done()
    assert entity_removed(rig, HIDDEN_ENTITY[drive]) is None
    assert rig.entry is not None
    assert rig.entry.state is ConfigEntryState.LOADED


@DRIVES
async def test_the_used_field_s_entity_removed_raises_the_notice(rig: Rig, drive: str) -> None:
    await start_with_both_fields(rig, drive)
    used = ENTITY[drive]
    er.async_get(rig.hass).async_remove(used)
    rig.hass.states.async_remove(used)
    await rig.hass.async_block_till_done()
    found = entity_removed(rig, used)
    assert found is not None
    assert found.translation_key == "entity_removed"
    holders = found.translation_placeholders
    assert holders is not None
    assert holders["entity"] == used
    assert USED_FIELD[drive] in holders["field"]
    assert entity_removed(rig, HIDDEN_ENTITY[drive]) is None


@DRIVES
async def test_a_rename_of_the_used_entity_is_followed_and_the_hidden_field_stays(
    rig: Rig, drive: str
) -> None:
    await start_with_both_fields(rig, drive)
    used, renamed = ENTITY[drive], f"{ENTITY[drive]}_renamed"
    er.async_get(rig.hass).async_update_entity(used, new_entity_id=renamed)
    state = rig.hass.states.get(used)
    assert state is not None
    rig.hass.states.async_remove(used)
    rig.hass.states.async_set(renamed, state.state, state.attributes)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry is not None
    [floor] = [c for c in rig.entry.options["circuits"] if c["id"] == "floor"]
    assert floor[USED_FIELD[drive]] == renamed
    assert floor[HIDDEN_FIELD[drive]] == HIDDEN_ENTITY[drive]
    assert entity_removed(rig, used) is None


@DRIVES
async def test_a_rename_of_the_hidden_entity_changes_no_setting(rig: Rig, drive: str) -> None:
    await start_with_both_fields(rig, drive)
    assert rig.entry is not None
    before = copy.deepcopy(dict(rig.entry.options))
    hidden = HIDDEN_ENTITY[drive]
    er.async_get(rig.hass).async_update_entity(hidden, new_entity_id=f"{hidden}_renamed")
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert dict(rig.entry.options) == before
    assert rig.entry.state is ConfigEntryState.LOADED


async def test_a_circuit_without_the_mixing_valve_that_stores_both_fields_counts_neither(
    rig: Rig,
) -> None:
    """Both entities removed from the registry of a circuit that is no longer a mixing valve of
    the plugin's: no "entity gone" notice for either."""
    register(rig, VALVE)
    register(rig, TARGET)
    await start_mixing(rig, "position", mixing_target_entity=TARGET)
    assert rig.entry is not None
    opts = with_circuit(now_options(rig), control="separate")
    await save(rig, opts)
    assert rig.entry.state is ConfigEntryState.LOADED
    for entity in (VALVE, TARGET):
        er.async_get(rig.hass).async_remove(entity)
        rig.hass.states.async_remove(entity)
    await rig.hass.async_block_till_done()
    assert entity_removed(rig, VALVE) is None
    assert entity_removed(rig, TARGET) is None


# --- the relay's field ----------------------------------------------------------------------------

# Only ``climate`` is both an entity a relay can be and one a controller takes, so the two circuits'
# drive entities below are climates.
USED_CLIMATE = "climate.used_mixer"
HIDDEN_CLIMATE = "climate.old_mixer"


def relay_options(drive: str, **circuit: Any) -> dict[str, Any]:
    stored = {
        "id": "floor",
        "control": "mixing_valve",
        "max_flow": 40.0,
        "flow_entity": "sensor.floor_mixed",
        "mixing_drive": drive,
    } | circuit
    return {"circuits": [stored]}


def relay_error(hass: HomeAssistant, options: dict[str, Any], entity: str) -> str | None:
    from custom_components.vtherm_smart_boiler.config_flow import relay_entity_error

    return relay_entity_error(hass, options, entity)


async def test_the_relay_takes_an_entity_only_a_hidden_field_names(hass: HomeAssistant) -> None:
    options = relay_options(
        "position", mixing_valve_entity="valve.used_mixer", mixing_target_entity=HIDDEN_CLIMATE
    )
    assert relay_error(hass, options, HIDDEN_CLIMATE) is None
    # and the other way round: a controller whose old valve field names a relay-capable entity
    options = relay_options(
        "target", mixing_target_entity="number.used_target", mixing_valve_entity="switch.old"
    )
    assert relay_error(hass, options, "switch.old") is None


async def test_the_relay_still_refuses_an_entity_the_used_field_names(hass: HomeAssistant) -> None:
    options = relay_options(
        "target", mixing_target_entity=USED_CLIMATE, mixing_valve_entity=HIDDEN_CLIMATE
    )
    assert relay_error(hass, options, USED_CLIMATE) == "relay_in_another_role"
    assert relay_error(hass, options, HIDDEN_CLIMATE) is None


async def test_the_relay_refuses_the_used_field_whichever_the_drive(hass: HomeAssistant) -> None:
    # A position valve is a ``valve`` or a ``number``: never a relay's domain, so refused as such;
    # a stored climate in its used field still names it.
    options = relay_options("position", mixing_valve_entity="climate.stored_valve")
    assert relay_error(hass, options, "climate.stored_valve") == "relay_in_another_role"


async def test_the_relay_takes_both_fields_of_a_circuit_that_is_no_mixing_valve(
    hass: HomeAssistant,
) -> None:
    for control in ("unmixed_shared", "separate", "through_boiler"):
        options = relay_options(
            "target",
            control=control,
            mixing_target_entity=USED_CLIMATE,
            mixing_valve_entity=HIDDEN_CLIMATE,
        )
        assert relay_error(hass, options, USED_CLIMATE) is None, control
        assert relay_error(hass, options, HIDDEN_CLIMATE) is None, control


async def test_the_relay_check_does_not_crash_on_a_drive_of_another_shape(
    hass: HomeAssistant,
) -> None:
    for drive in (None, 5, "", "gremlins"):
        options = relay_options("target", mixing_target_entity=USED_CLIMATE)
        options["circuits"][0]["mixing_drive"] = drive
        relay_error(hass, options, USED_CLIMATE)  # whatever it answers, it answers


# === the texts the critique changed =============================================================

RANGE_PLACEHOLDERS = {"circuit", "entity", "lowest", "maximum"}
NO_LONGER_NAME = {"en": r"no longer name", "pl": r"nie wskazuj"}
TEXTS = {"en": EN_TEXTS, "pl": PL_TEXTS}


def range_text(texts: dict[str, Any]) -> str:
    description = texts["issues"]["mixing_controller_range"]["description"]
    assert isinstance(description, str)
    return description


@pytest.mark.parametrize("language", ["en", "pl"])
@pytest.mark.parametrize("key", KEYS)
def test_the_left_texts_keep_their_placeholders_and_do_not_say_the_settings_no_longer_name_it(
    language: str, key: str
) -> None:
    import re

    texts = TEXTS[language]
    title, description = texts["issues"][key]["title"], left_text(texts, key)
    assert description.strip()
    assert set(PLACEHOLDER.findall(description)) == set(PLACEHOLDERS[key])
    assert PLACEHOLDER.findall(title) == []
    for text in (title, description):
        assert not re.search(NO_LONGER_NAME[language], text, re.IGNORECASE), text


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_range_issue_keeps_its_placeholders_and_names_no_settings_change(
    language: str,
) -> None:
    import re

    texts = TEXTS[language]
    description = range_text(texts)
    assert set(PLACEHOLDER.findall(description)) == RANGE_PLACEHOLDERS
    assert texts["issues"]["mixing_controller_range"]["title"].strip()
    assert not re.search(NO_LONGER_NAME[language], description, re.IGNORECASE)


@pytest.mark.parametrize("key", KEYS)
def test_the_left_texts_still_say_what_to_set_by_hand(key: str) -> None:
    text = left_text(EN_TEXTS, key).lower()
    if key == "mixing_left_valve":
        assert "close" in text
    else:
        assert "temperature" in text or "target" in text
    assert "{entity}" in left_text(EN_TEXTS, key)
    assert "{entity}" in left_text(PL_TEXTS, key)
