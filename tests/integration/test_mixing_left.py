"""W42 (``plan-w42-mixing-hand-back.md``): a mixing valve left as the plugin set it.

While a drive holds its entity, the control store keeps it (the entity, the kind of drive, the
target found, the value written). A hand-back that failed is tried again as long as the same
circuit, entity and drive are in the settings. Where they no longer are — control, the circuit,
its entity or drive has left the settings, a relay is chosen, the plugin is removed — nobody tries
again, and W42-D1 (a) is that the user is told, once and lastingly: one repair issue per entity,
``mixing_left_<entity_id>``, a warning, persistent, fixable (Home Assistant's plain
confirmation), that names the entity and what to set by hand — a controller to its old
temperature, where known; a position valve closed. The plugin never writes there again. Since
2026-12-22 (G2) the hold stays in the control state until its notice goes (the user confirms it, or
control drives that entity again), and every start tells it again. The boiler's own hand-back is
not touched and neither waits for the other.

The names are those of ``research/2026-12-21-w40-w45-build-brief.md`` (W42): ``split_stored``,
``LeftValve``, ``MixingDrives.rename_entity``, the issue's id and the keys ``mixing_left_target``
(``entity``, ``temperature``), ``mixing_left_target_unknown`` (``entity``) and ``mixing_left_valve``
(``entity``).

Groups: the split (pure), the stored target capped, the drives following a rename, the notice at
the setup (a save, a crash, a relay, a unit that only hands back, the boiler owed as well), the
settings unreadable, the entry's removal, the failing store and issue registry, the sound cases
that stay, the rename through the whole plugin, and the texts.
"""

# ruff: noqa: F811

from __future__ import annotations

import copy
import json
import logging
import re
from pathlib import Path
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control_config import MixingOptions
from custom_components.vtherm_smart_boiler.core.installation import MixingDrive

from .test_control import (  # the rig fixture comes with them
    HAND_BACK,
    Rig,
    add_entry,
    control_key,
    issue,
    relay,  # noqa: F401
    relay_options,
    rig,  # noqa: F401
    set_up,
    stored_control,
    without_control,
)
from .test_control_debt import writes_failing
from .test_control_mixing import (
    FLOOR_MAX,
    FLOOR_TARGET,
    MIXED,
    TARGET,
    VALVE,
    devices,
    mixed,
    mixing_options,
    start_mixing,
)
from .test_mixing_drive import (
    drives,
    floor,
    need,
    sensor,
    step,
    writes_of,
)
from .test_mixing_drive import (
    options as drive_options,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

MIXING_DRIVE_LOGGER = "custom_components.vtherm_smart_boiler.mixing_drive"
OTHER_TARGET = "number.other_target"
RENAMED_TARGET = "number.floor_target_renamed"
WALL = "sensor.wall_mixed"
WALL_TARGET = "number.wall_target"
TARGET_ATTRIBUTES = {"unit_of_measurement": "°C", "min": 10, "max": 60, "step": 0.5}
KEYS = ("mixing_left_target", "mixing_left_target_unknown", "mixing_left_valve")
TEMPERATURE = re.compile(r"^\s*(-?\d+(?:[.,]\d+)?)\s*°([CF])\s*$")


# --- the code under test, imported where it is used (a missing name fails that test only) -------


def split(
    raw: object, options: tuple[MixingOptions, ...]
) -> tuple[dict[str, Any], tuple[Any, ...]]:
    from custom_components.vtherm_smart_boiler.mixing_drive import split_stored

    return split_stored(raw, options)


def left_valve(entity: str, drive: MixingDrive | None, found: float | None) -> Any:
    from custom_components.vtherm_smart_boiler.mixing_drive import LeftValve

    return LeftValve(entity=entity, drive=drive, found=found)


# --- the records, the issues, the store --------------------------------------------------------


def target_record(
    entity: str = TARGET,
    found: Any = 35.0,
    written: Any = FLOOR_TARGET,
    maximum: Any = FLOOR_MAX,
) -> dict[str, Any]:
    """A record as ``MixingDrives.stored`` writes it: it carries the maximum ``found`` was capped
    at (G1, 2026-12-22)."""
    return {
        "entity": entity,
        "drive": "target",
        "found": found,
        "maximum": maximum,
        "written": written,
    }


def valve_record(
    entity: str = VALVE, written: Any = 40.0, maximum: Any = FLOOR_MAX
) -> dict[str, Any]:
    return {
        "entity": entity,
        "drive": "position",
        "found": None,
        "maximum": maximum,
        "written": written,
    }


def issue_for(hass: HomeAssistant, entity: str) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"mixing_left_{entity}")


def issues_left(hass: HomeAssistant) -> dict[str, ir.IssueEntry]:
    """Every issue of a mixing valve left, by its entity."""
    return {
        found.issue_id.removeprefix("mixing_left_"): found
        for (domain, _id), found in ir.async_get(hass).issues.items()
        if domain == DOMAIN and found.issue_id.startswith("mixing_left_")
    }


def shown_temperature(text: str) -> tuple[float, str]:
    found = TEMPERATURE.match(text)
    assert found is not None, text
    return float(found.group(1).replace(",", ".")), found.group(2)


def assert_told_target(
    hass: HomeAssistant, entity: str, found: float, unit: str = "°C"
) -> ir.IssueEntry:
    """A controller left at the plugin's temperature, whose old one is known."""
    told = issue_for(hass, entity)
    assert told is not None, f"no issue for {entity}: {list(issues_left(hass))}"
    assert told.translation_key == "mixing_left_target"
    assert told.is_persistent
    assert told.is_fixable
    assert told.severity is ir.IssueSeverity.WARNING
    holders = told.translation_placeholders
    assert holders is not None
    assert set(holders) == {"entity", "temperature"}
    assert holders["entity"] == entity
    value, shown_in = shown_temperature(holders["temperature"])
    assert shown_in == unit[-1]
    assert value == pytest.approx(found, abs=0.51)
    return told


def assert_told_unknown(hass: HomeAssistant, entity: str) -> ir.IssueEntry:
    """A controller left where its old temperature is not known."""
    told = issue_for(hass, entity)
    assert told is not None, f"no issue for {entity}: {list(issues_left(hass))}"
    assert told.translation_key == "mixing_left_target_unknown"
    assert told.is_persistent
    assert told.is_fixable
    assert told.severity is ir.IssueSeverity.WARNING
    assert told.translation_placeholders == {"entity": entity}
    return told


def assert_told_valve(hass: HomeAssistant, entity: str) -> ir.IssueEntry:
    """A position valve left part open."""
    told = issue_for(hass, entity)
    assert told is not None, f"no issue for {entity}: {list(issues_left(hass))}"
    assert told.translation_key == "mixing_left_valve"
    assert told.is_persistent
    assert told.is_fixable
    assert told.severity is ir.IssueSeverity.WARNING
    assert told.translation_placeholders == {"entity": entity}
    return told


def held_in_store(hass_storage: dict[str, Any], rig: Rig) -> Any:
    """The mixing record the control store holds now (``None``: none)."""
    return stored_control(hass_storage, rig).get("mixing")


def held_for(hass_storage: dict[str, Any], rig: Rig, entity: str) -> bool:
    """Whether the control store holds a record of ``entity`` now; a new circuit's own hold, of
    another entity, may stand beside it."""
    records = held_in_store(hass_storage, rig) or {}
    return any(record["entity"] == entity for record in records.values())


def written_to(writes: list[tuple[str, Any]], entity: str, since: int = 0) -> list[Any]:
    return [value for name, value in writes[since:] if name == entity]


def seed(rig: Rig, entry: Any, mixing: Any, **more: Any) -> None:
    """The last run left ``mixing`` (and ``more``) in the entry's control store."""
    rig.storage[control_key(entry)]["data"] |= {"mixing": mixing} | more


@pytest.fixture
def raised(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The ID of every issue raised from now on."""
    made: list[str] = []
    original = ir.async_create_issue

    def create(hass: HomeAssistant, domain: str, issue_id: str, *args: Any, **kwargs: Any) -> Any:
        made.append(issue_id)
        return original(hass, domain, issue_id, *args, **kwargs)

    monkeypatch.setattr(ir, "async_create_issue", create)
    return made


def mixing_raised(made: list[str]) -> list[str]:
    return [issue_id for issue_id in made if issue_id.startswith("mixing_left_")]


# --- the situations ----------------------------------------------------------------------------


async def hold_target(rig: Rig) -> list[tuple[str, Any]]:
    """Drive A holds the controller: 30 written, 35 found."""
    writes = await start_mixing(rig, "target")
    await rig.switch(True)
    await rig.advance(30)
    assert writes[0] == (TARGET, FLOOR_TARGET)
    assert rig.entry is not None
    assert rig.entry.runtime_data.control.stored()["mixing"]["floor"]["found"] == 35.0
    return writes


async def hold_valve(rig: Rig) -> list[tuple[str, Any]]:
    """Drive B holds the valve, opened part way."""
    writes = await start_mixing(rig, "position")
    mixed(rig, "20.0")  # short of its water: the loop opens the valve
    await rig.switch(True)
    await rig.advance(90)
    assert written_to(writes, VALVE)[-1] > 0
    return writes


def target_gone(rig: Rig) -> None:
    rig.hass.states.async_set(TARGET, "unavailable")


def target_back(rig: Rig, value: str = "35.0") -> None:
    rig.hass.states.async_set(TARGET, value, TARGET_ATTRIBUTES)


async def save(rig: Rig, new: dict[str, Any]) -> None:
    """The settings saved: the entry reloads, as an options save does."""
    assert rig.entry is not None
    rig.hass.config_entries.async_update_entry(rig.entry, options=new)
    await rig.hass.async_block_till_done(wait_background_tasks=True)


def now_options(rig: Rig) -> dict[str, Any]:
    assert rig.entry is not None
    return copy.deepcopy(dict(rig.entry.options))


def with_circuit(opts: dict[str, Any], **changes: Any) -> dict[str, Any]:
    """The mixing circuit's settings changed."""
    [floor_circuit] = [c for c in opts["circuits"] if c["id"] == "floor"]
    floor_circuit.update(changes)
    return opts


def other_drive_entity(rig: Rig, opts: dict[str, Any]) -> dict[str, Any]:
    """The floor's controller is another entity, which is there and takes values."""
    rig.hass.states.async_set(OTHER_TARGET, "33.0", TARGET_ATTRIBUTES)
    return with_circuit(opts, mixing_target_entity=OTHER_TARGET)


def circuit_gone(rig: Rig, opts: dict[str, Any]) -> dict[str, Any]:
    opts["circuits"] = [c for c in opts["circuits"] if c["id"] != "floor"]
    return opts


def valve_instead(rig: Rig, opts: dict[str, Any]) -> dict[str, Any]:
    """The floor's drive changed from the controller to a position valve."""
    opts = with_circuit(opts, mixing_drive="position", mixing_valve_entity=VALVE)
    for circuit in opts["circuits"]:
        circuit.pop("mixing_target_entity", None)
    return opts


# What each leaving of the settings is, and what the new run then drives (entity, value) or not.
LEAVINGS = {
    "control_removed": (lambda rig, opts: without_control(opts), None),
    "circuit_removed": (circuit_gone, None),
    "entity_changed": (other_drive_entity, (OTHER_TARGET, FLOOR_TARGET)),
    "drive_changed": (valve_instead, (VALVE, None)),
}


# === the split (pure) ==========================================================================


def test_a_hold_with_its_circuit_goes_to_the_unit_and_is_not_told() -> None:
    """The same circuit, entity and drive: the record stays for the unit, nothing is told."""
    record = target_record()
    kept, told = split({"floor": record}, (drive_options(MixingDrive.TARGET, TARGET),))
    assert set(kept) == {"floor"}
    assert kept["floor"]["entity"] == TARGET
    assert kept["floor"]["written"] == FLOOR_TARGET
    assert told == ()


@pytest.mark.parametrize(
    ("record_name", "record", "option", "expected"),
    [
        (
            "other_id",
            target_record(),
            MixingOptions("wall", MIXED, MixingDrive.TARGET, TARGET, complete=True),
            ("floor", TARGET, MixingDrive.TARGET, 35.0),
        ),
        (
            "floor",
            target_record(entity="number.old"),
            drive_options(MixingDrive.TARGET, TARGET),
            ("floor", "number.old", MixingDrive.TARGET, 35.0),
        ),
        (
            "floor",
            target_record(),
            drive_options(MixingDrive.POSITION, TARGET),
            ("floor", TARGET, MixingDrive.TARGET, 35.0),
        ),
        (
            "floor",
            valve_record(),
            drive_options(MixingDrive.TARGET, VALVE),
            ("floor", VALVE, MixingDrive.POSITION, None),
        ),
        (
            "floor",
            target_record(),
            MixingOptions("floor", MIXED, MixingDrive.TARGET, TARGET, complete=False),
            ("floor", TARGET, MixingDrive.TARGET, 35.0),  # not driven: its settings are incomplete
        ),
    ],
    ids=["another_id", "another_entity", "another_drive", "drive_b_to_a", "incomplete_circuit"],
)
def test_a_hold_whose_circuit_entity_or_drive_is_not_in_the_settings_is_told(
    record_name: str, record: dict[str, Any], option: MixingOptions, expected: tuple
) -> None:
    kept, told = split({record_name: record}, (option,))
    assert kept == {}
    _circuit, entity, drive, found = expected
    assert told == (left_valve(entity, drive, found),)


def test_with_no_circuits_every_hold_is_told() -> None:
    kept, told = split({"floor": target_record(), "wall": valve_record("valve.wall")}, ())
    assert kept == {}
    assert sorted(t.entity for t in told) == sorted([TARGET, "valve.wall"])


def test_two_holds_one_with_its_circuit_the_other_told() -> None:
    raw = {"floor": target_record(), "wall": target_record("number.wall_target", 41.0)}
    kept, told = split(raw, (drive_options(MixingDrive.TARGET, TARGET),))
    assert set(kept) == {"floor"}
    # The wall's 41 °C is above its record's maximum (40): told capped (G1).
    assert told == (left_valve("number.wall_target", MixingDrive.TARGET, FLOOR_MAX),)


def test_the_records_are_never_changed_by_the_split() -> None:
    raw = {"floor": target_record(), "wall": {"entity": 5}, "x": "text"}
    before = copy.deepcopy(raw)
    split(raw, (drive_options(MixingDrive.TARGET, TARGET),))
    assert raw == before


@pytest.mark.parametrize(
    "raw",
    [None, "text", 5, 3.5, True, ["floor"], [{"entity": TARGET}], ("floor",), set()],
    ids=["none", "text", "int", "float", "bool", "list", "list_of_records", "tuple", "set"],
)
def test_a_store_of_another_shape_tells_nothing_and_holds_nothing(raw: object) -> None:
    assert split(raw, (drive_options(MixingDrive.TARGET, TARGET),)) == ({}, ())


@pytest.mark.parametrize(
    "record",
    [
        "not a mapping",
        None,
        5,
        ["number.x"],
        {},
        {"drive": "target", "found": 35.0},
        {"entity": None, "drive": "target"},
        {"entity": 5, "drive": "target"},
        {"entity": ["number.x"], "drive": "target"},
        {"entity": True, "drive": "target"},
        {"entity": {"id": "number.x"}, "drive": "position"},
    ],
    ids=[
        "text",
        "none",
        "int",
        "list",
        "empty",
        "no_entity",
        "entity_none",
        "entity_int",
        "entity_list",
        "entity_bool",
        "entity_mapping",
    ],
)
def test_a_record_that_names_no_entity_is_dropped_and_logged(
    record: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """Nothing can be said to the user about it: dropped, with a line in the log."""
    caplog.set_level(logging.DEBUG)
    kept, told = split({"floor": record}, (drive_options(MixingDrive.TARGET, TARGET),))
    assert kept == {}
    assert told == ()
    assert [r for r in caplog.records if r.name == MIXING_DRIVE_LOGGER], "a line in the log"


def test_a_dropped_record_does_not_hide_the_one_beside_it() -> None:
    raw = {"floor": {"entity": 5, "drive": "target"}, "wall": valve_record("valve.wall")}
    kept, told = split(raw, ())
    assert kept == {}
    assert told == (left_valve("valve.wall", MixingDrive.POSITION, None),)


@pytest.mark.parametrize(
    "found",
    [float("nan"), float("inf"), float("-inf"), "warm", "", True, False, None, [35.0], {"v": 1}],
    ids=["nan", "inf", "minus_inf", "text", "empty", "true", "false", "none", "list", "mapping"],
)
def test_a_target_found_that_is_no_number_is_told_without_a_temperature(found: Any) -> None:
    kept, told = split({"floor": target_record(found=found)}, ())
    assert kept == {}
    assert told == (left_valve(TARGET, MixingDrive.TARGET, None),)


def test_a_target_found_missing_is_told_without_a_temperature() -> None:
    record = target_record()
    del record["found"]
    _, told = split({"floor": record}, ())
    assert told == (left_valve(TARGET, MixingDrive.TARGET, None),)


@pytest.mark.parametrize("drive", ["three_point", "", None, 5, ["target"], {"a": 1}])
def test_a_record_of_a_drive_this_version_does_not_know_is_told_with_no_drive(drive: Any) -> None:
    """The record names an entity, so it is told; its drive is not known."""
    record = target_record() | {"drive": drive}
    kept, told = split({"floor": record}, (drive_options(MixingDrive.TARGET, TARGET),))
    assert kept == {}
    [one] = told
    assert one.entity == TARGET
    assert one.drive is None


def test_a_record_without_a_drive_key_is_told_with_no_drive() -> None:
    record = {"entity": "valve.old", "written": 40.0}
    _, told = split({"floor": record}, ())
    [one] = told
    assert one.entity == "valve.old"
    assert one.drive is None


# === the target found, stored capped at the circuit's maximum ===================================


@pytest.mark.parametrize(
    ("shown", "stored"),
    [("42.0", FLOOR_MAX), ("40.0", FLOOR_MAX), ("55.5", FLOOR_MAX), ("25.0", 25.0)],
    ids=["above", "at_the_maximum", "far_above", "below"],
)
async def test_the_target_found_is_stored_capped_at_the_circuit_s_maximum(
    hass: HomeAssistant, shown: str, stored: float
) -> None:
    writes_of(hass)
    sensor(hass)
    hass.states.async_set(TARGET, shown, {"unit_of_measurement": "°C", "min": 10, "max": 60})
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await step(unit, 0.0, (need(),))
    assert unit.holding
    assert unit.stored()["floor"]["found"] == stored
    assert unit.stored()["floor"] == {
        "entity": TARGET,
        "drive": "target",
        "found": stored,
        "maximum": FLOOR_MAX,
        "written": FLOOR_TARGET,
    }


async def test_a_found_above_the_maximum_is_put_back_at_the_maximum_after_a_restart(
    hass: HomeAssistant,
) -> None:
    """What was stored capped, restored, is what a later hand-back writes."""
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(TARGET, "42.0", {"unit_of_measurement": "°C", "min": 10, "max": 60})
    first = drives(hass, MixingDrive.TARGET, TARGET)
    await step(first, 0.0, (need(),))
    kept = first.stored()
    second = drives(hass, MixingDrive.TARGET, TARGET)
    second.restore(kept)
    await second.async_hand_back()
    assert writes[-1] == (TARGET, FLOOR_MAX)


# === the drives follow a rename ================================================================


async def test_a_held_drive_follows_the_renamed_entity(hass: HomeAssistant) -> None:
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(TARGET, "35.0", TARGET_ATTRIBUTES)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await step(unit, 0.0, (need(),))
    assert unit.holding
    assert unit.rename_entity(TARGET, RENAMED_TARGET) is True
    assert unit.stored()["floor"]["entity"] == RENAMED_TARGET
    assert unit.stored()["floor"]["found"] == 35.0  # what was found is kept
    hass.states.async_set(RENAMED_TARGET, "30.0", TARGET_ATTRIBUTES)
    await unit.async_hand_back()
    assert writes[-1] == (RENAMED_TARGET, 35.0)  # the old target, to the new name
    assert not unit.holding


async def test_a_rename_of_an_entity_no_drive_uses_changes_nothing(hass: HomeAssistant) -> None:
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(TARGET, "35.0", TARGET_ATTRIBUTES)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await step(unit, 0.0, (need(),))
    before = unit.stored()
    assert unit.rename_entity("number.never_used", "number.somewhere") is False
    assert unit.stored() == before
    await unit.async_hand_back()
    assert writes[-1] == (TARGET, 35.0)


async def test_a_rename_to_the_same_name_changes_nothing(hass: HomeAssistant) -> None:
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(TARGET, "35.0", TARGET_ATTRIBUTES)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await step(unit, 0.0, (need(),))
    before = unit.stored()
    unit.rename_entity(TARGET, TARGET)
    assert unit.stored() == before
    await unit.async_hand_back()
    assert writes[-1] == (TARGET, 35.0)


async def test_a_renamed_entity_without_a_state_keeps_the_hold_under_its_new_name(
    hass: HomeAssistant,
) -> None:
    """The new name shows nothing yet: the hand-back fails and the hold stays, stored under it,
    for the next run."""
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(TARGET, "35.0", TARGET_ATTRIBUTES)
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await step(unit, 0.0, (need(),))
    count = len(writes)
    assert unit.rename_entity(TARGET, RENAMED_TARGET)
    hass.states.async_remove(TARGET)
    await unit.async_hand_back()
    assert len(writes) == count  # nothing written to the old name, nor to a name with no state
    assert unit.holding
    assert unit.stored()["floor"]["entity"] == RENAMED_TARGET
    assert unit.stored()["floor"]["found"] == 35.0
    hass.states.async_set(RENAMED_TARGET, "30.0", TARGET_ATTRIBUTES)
    await unit.async_hand_back()
    assert writes[-1] == (RENAMED_TARGET, 35.0)
    assert not unit.holding


async def test_two_entities_renamed_at_once_are_both_followed(hass: HomeAssistant) -> None:
    writes = writes_of(hass)
    sensor(hass)
    hass.states.async_set(TARGET, "35.0", TARGET_ATTRIBUTES)
    hass.states.async_set(VALVE, "closed", {"supported_features": 15})
    unit = _two(hass)
    await step(unit, 0.0, (need(), need(circuit_id="wall")))
    assert set(unit.stored()) == {"floor", "wall"}
    assert unit.rename_entity(TARGET, RENAMED_TARGET)
    assert unit.rename_entity(VALVE, "valve.floor_mixer_renamed")
    before = len(writes)
    kept = unit.stored()
    assert kept["floor"]["entity"] == RENAMED_TARGET
    assert kept["wall"]["entity"] == "valve.floor_mixer_renamed"
    hass.states.async_set(RENAMED_TARGET, "30.0", TARGET_ATTRIBUTES)
    hass.states.async_set("valve.floor_mixer_renamed", "open", {"supported_features": 15})
    await unit.async_hand_back()
    assert (RENAMED_TARGET, 35.0) in writes
    assert ("valve.floor_mixer_renamed", 0) in writes
    assert not any(name in (TARGET, VALVE) for name, _ in writes[before:])


def _two(hass: HomeAssistant) -> Any:
    from custom_components.vtherm_smart_boiler.mixing_drive import MixingDrives

    return MixingDrives(
        hass,
        (
            drive_options(MixingDrive.TARGET, TARGET),
            drive_options(MixingDrive.POSITION, VALVE, "wall"),
        ),
        (floor(MixingDrive.TARGET), floor(MixingDrive.POSITION, "wall")),
        lambda: None,
    )


# === the notice at the setup: a hold whose circuit is not in the settings ======================


@pytest.mark.parametrize("leaving", list(LEAVINGS), ids=list(LEAVINGS))
async def test_the_outline_that_proves_the_fault_a_target_left_by_a_save_is_told(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str], leaving: str
) -> None:
    """A holds, 30 written, 35 found; its entity is unavailable; control (or its circuit, entity
    or drive) is taken out by a save: the issue names the entity and 35 °C, the store still holds
    the hold (until the notice goes, G2), nothing is written to it once it is back."""
    writes = await hold_target(rig)
    target_gone(rig)
    change, driven = LEAVINGS[leaving]
    before = len(writes)
    await save(rig, change(rig, now_options(rig)))
    assert rig.entry is not None
    assert rig.entry.state is ConfigEntryState.LOADED
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_for(hass_storage, rig, TARGET)  # told, and held until its notice goes
    assert written_to(writes, TARGET) == [FLOOR_TARGET]  # nothing more, the hand-back failed
    target_back(rig)
    if driven is not None:
        await rig.switch(True)  # control wishes on again where the new circuit is driven
    count = len(writes)
    await rig.advance(120)
    assert written_to(writes, TARGET, count) == []  # never written there again
    assert_told_target(rig.hass, TARGET, 35.0)  # until confirmed
    assert held_for(hass_storage, rig, TARGET)  # and the hold with it
    assert mixing_raised(raised) == [f"mixing_left_{TARGET}"]  # told once
    if driven is not None:
        entity, value = driven
        assert written_to(writes, entity, before), f"the new circuit is driven through {entity}"
        if value is not None:
            assert written_to(writes, entity, before)[0] == value


async def test_the_outline_for_a_valve_it_is_told_to_close(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """B holds, the valve part open; its entity is unavailable; control is taken out by a save:
    the issue says to close the valve; the store still holds the hold; nothing is written once it
    is back."""
    writes = await hold_valve(rig)
    rig.hass.states.async_set(VALVE, "unavailable", {"supported_features": 15})
    await save(rig, without_control(now_options(rig)))
    assert_told_valve(rig.hass, VALVE)
    assert held_for(hass_storage, rig, VALVE)
    assert written_to(writes, TARGET) == []
    count = len(writes)
    rig.hass.states.async_set(VALVE, "open", {"current_position": 40, "supported_features": 15})
    await rig.advance(120)
    assert written_to(writes, VALVE, count) == []


async def test_a_valve_left_by_a_circuit_taken_out_is_told(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await hold_valve(rig)
    rig.hass.states.async_set(VALVE, "unavailable", {"supported_features": 15})
    await save(rig, circuit_gone(rig, now_options(rig)))
    assert_told_valve(rig.hass, VALVE)
    assert held_for(hass_storage, rig, VALVE)


async def test_a_valve_whose_drive_changed_to_a_controller_is_told(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    writes = await hold_valve(rig)
    rig.hass.states.async_set(VALVE, "unavailable", {"supported_features": 15})
    rig.hass.states.async_set(TARGET, "36.0", TARGET_ATTRIBUTES)
    opts = with_circuit(now_options(rig), mixing_drive="target", mixing_target_entity=TARGET)
    for circuit in opts["circuits"]:
        circuit.pop("mixing_valve_entity", None)
    await save(rig, opts)
    assert_told_valve(rig.hass, VALVE)
    assert held_for(hass_storage, rig, VALVE)
    count = len(writes)
    rig.hass.states.async_set(VALVE, "open", {"current_position": 40, "supported_features": 15})
    await rig.advance(60)
    assert written_to(writes, VALVE, count) == []


async def test_a_target_whose_entity_is_gone_for_good_is_told(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await hold_target(rig)
    rig.hass.states.async_remove(TARGET)
    await save(rig, without_control(now_options(rig)))
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_for(hass_storage, rig, TARGET)


async def test_the_old_temperature_is_shown_in_home_assistants_unit(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await hold_target(rig)
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    target_gone(rig)
    await save(rig, without_control(now_options(rig)))
    told = assert_told_target(rig.hass, TARGET, 95.0, "°F")
    assert told.translation_placeholders is not None
    assert held_for(hass_storage, rig, TARGET)


async def test_the_old_temperature_above_the_maximum_is_told_capped(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The controller showed 42 °C before control, the circuit's highest water is 40: stored and
    told capped (the hand-back would write no more)."""
    writes = devices(rig.hass)
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    rig.hass.states.async_set(TARGET, "42.0", TARGET_ATTRIBUTES)
    await set_up(rig, add_entry(rig, mixing_options(rig, "target")))
    await rig.switch(True)
    await rig.advance(30)
    assert writes[0] == (TARGET, FLOOR_TARGET)
    target_gone(rig)
    await save(rig, without_control(now_options(rig)))
    assert_told_target(rig.hass, TARGET, FLOOR_MAX)


@pytest.mark.parametrize("leaving", ["control_removed", "circuit_removed", "entity_changed"])
async def test_a_crash_while_held_then_settings_that_no_longer_name_it_is_told(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str], leaving: str
) -> None:
    """The store is seeded as a crash left it; the options at the next start do not drive the
    circuit: told at that start, nothing written to the entity, the record stays (G2)."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    change, _ = LEAVINGS[leaving]
    entry = add_entry(rig, change(rig, mixing_options(rig, "target")))
    seed(rig, entry, {"floor": target_record()})
    await set_up(rig, entry)
    await rig.advance(60)
    assert_told_target(rig.hass, TARGET, 35.0)
    assert written_to(writes, TARGET) == []
    assert held_for(hass_storage, rig, TARGET)
    assert mixing_raised(raised) == [f"mixing_left_{TARGET}"]


async def test_a_crash_while_a_valve_was_held_then_settings_without_it_is_told(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, without_control(mixing_options(rig)))
    seed(rig, entry, {"floor": valve_record()})
    await set_up(rig, entry)
    assert_told_valve(rig.hass, VALVE)
    assert written_to(writes, VALVE) == []
    assert held_for(hass_storage, rig, VALVE)


async def test_a_crash_while_held_with_the_boiler_held_too_tells_both(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The last run held the boiler and the controller; the settings no longer have control: the
    boiler's own notice and the valve's both come, neither waits for the other."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry = add_entry(rig, without_control(mixing_options(rig, "target")))
    seed(rig, entry, {"floor": target_record()}, controlling=True)
    await set_up(rig, entry)
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_for(hass_storage, rig, TARGET)
    assert issue(rig, "hand_back_owed") is not None  # the boiler's own notice, as today


async def test_two_holds_that_name_one_entity_raise_one_issue(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """Mixed-up input: duplicated records. The issue is one per entity."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry = add_entry(rig, without_control(mixing_options(rig, "target")))
    seed(rig, entry, {"floor": target_record(), "wall": target_record(found=33.0)})
    await set_up(rig, entry)
    assert list(issues_left(rig.hass)) == [TARGET]
    told = issue_for(rig.hass, TARGET)
    assert told is not None
    assert told.translation_key == "mixing_left_target"
    assert set(held_in_store(hass_storage, rig)) == {"floor", "wall"}  # both stay


async def test_a_record_of_an_unknown_drive_is_told_by_its_entity_s_domain(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The drive is not known: a ``valve`` entity is a valve to close; anything else is told
    without a temperature."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, without_control(mixing_options(rig)))
    seed(
        rig,
        entry,
        {
            "a": {"entity": "valve.old_mixer", "written": 40.0},
            "b": {"entity": "number.old_target", "drive": "three_point", "found": 35.0},
        },
    )
    await set_up(rig, entry)
    assert_told_valve(rig.hass, "valve.old_mixer")
    assert_told_unknown(rig.hass, "number.old_target")
    assert writes == []
    assert set(held_in_store(hass_storage, rig)) == {"a", "b"}


async def test_a_hold_whose_entity_changed_does_not_stop_the_new_one_being_driven(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The record names TARGET; the circuit now drives another controller: the old one is told,
    the new one is taken as usual (its own target found, its own hand-back)."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    rig.hass.states.async_set(OTHER_TARGET, "33.0", TARGET_ATTRIBUTES)
    opts = with_circuit(mixing_options(rig, "target"), mixing_target_entity=OTHER_TARGET)
    entry = add_entry(rig, opts)
    seed(rig, entry, {"floor": target_record()})
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(30)
    assert_told_target(rig.hass, TARGET, 35.0)
    assert written_to(writes, TARGET) == []
    assert written_to(writes, OTHER_TARGET)[0] == FLOOR_TARGET
    assert rig.entry is not None
    assert rig.entry.runtime_data.control.stored()["mixing"]["floor"]["found"] == 33.0
    await rig.switch(False)
    await rig.advance(10)
    assert written_to(writes, OTHER_TARGET)[-1] == 33.0


async def test_a_relay_chosen_tells_a_target_left(
    rig: Rig, hass_storage: dict[str, Any], relay: Any
) -> None:
    """On a relay no mixing valve is run: the held controller is told."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    opts = relay_options(rig.zones) | {"circuits": mixing_options(rig, "target")["circuits"]}
    entry = add_entry(rig, opts)
    seed(rig, entry, {"floor": target_record()})
    await set_up(rig, entry)
    assert rig.entry is not None
    assert rig.entry.state is ConfigEntryState.LOADED
    assert_told_target(rig.hass, TARGET, 35.0)
    assert written_to(writes, TARGET) == []
    assert held_for(hass_storage, rig, TARGET)


async def test_a_relay_chosen_by_a_save_tells_a_target_left(
    rig: Rig, hass_storage: dict[str, Any], relay: Any
) -> None:
    writes = await hold_target(rig)
    target_gone(rig)
    opts = relay_options(rig.zones) | {"circuits": now_options(rig)["circuits"]}
    await save(rig, opts)
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_for(hass_storage, rig, TARGET)
    target_back(rig)
    count = len(writes)
    await rig.advance(60)
    assert written_to(writes, TARGET, count) == []


# --- the boiler owed as well, and two valves ------------------------------------------------------


async def test_the_boiler_handed_back_and_the_valve_told(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """Control taken out by a save: the boiler's own hand-back is made as today (CH=1, CS=0)
    and nothing is owed on it; the controller that cannot be reached is told."""
    await hold_target(rig)
    target_gone(rig)
    await save(rig, without_control(now_options(rig)))
    assert rig.gateway.calls[-3:] == HAND_BACK
    assert rig.gateway.override is None
    assert_told_target(rig.hass, TARGET, 35.0)
    assert issue(rig, "hand_back_owed") is None
    assert held_for(hass_storage, rig, TARGET)


async def test_the_boiler_owed_and_the_valve_handed_back(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The gateway is gone at the save, the controller is there: the controller gets its old
    temperature and is not told of; the boiler's own debt is kept and told, as today."""
    writes = await hold_target(rig)
    rig.gateway.connected = False
    rig.live()
    await save(rig, without_control(now_options(rig)))
    assert written_to(writes, TARGET)[-1] == 35.0
    assert issue_for(rig.hass, TARGET) is None
    assert held_in_store(hass_storage, rig) is None
    assert issue(rig, "hand_back_owed") is not None
    rig.gateway.connected = True
    await rig.advance(70)
    assert rig.gateway.calls[-3:] == HAND_BACK  # the boiler's retry goes on
    assert issue_for(rig.hass, TARGET) is None


async def test_the_boiler_owed_and_the_valve_told_each_with_the_other_failing(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await hold_target(rig)
    rig.gateway.connected = False
    rig.live()
    target_gone(rig)
    await save(rig, without_control(now_options(rig)))
    assert_told_target(rig.hass, TARGET, 35.0)
    assert issue(rig, "hand_back_owed") is not None
    assert held_for(hass_storage, rig, TARGET)
    rig.gateway.connected = True
    await rig.advance(70)
    assert rig.gateway.calls[-3:] == HAND_BACK  # the boiler's own retry is not stopped
    assert_told_target(rig.hass, TARGET, 35.0)  # the valve's notice stays


def two_valves(rig: Rig) -> dict[str, Any]:
    """The floor on a position valve, a wall behind a controller."""
    rig.zones.add("hall", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    opts = mixing_options(rig, "position")
    opts["circuits"].append(
        {
            "id": "wall",
            "control": "mixing_valve",
            "max_flow": 45.0,
            "flow_entity": WALL,
            "mixing_target": "fixed",
            "mixing_temperature": 32.0,
            "mixing_drive": "target",
            "mixing_target_entity": WALL_TARGET,
            "zones": [rig.zones.entities["hall"]],
        }
    )
    return opts


async def test_two_valves_one_unavailable_one_is_handed_back_and_one_told(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    rig.hass.states.async_set(WALL, "30.0", {"unit_of_measurement": "°C"})
    rig.hass.states.async_set(WALL_TARGET, "34.0", TARGET_ATTRIBUTES)
    await set_up(rig, add_entry(rig, two_valves(rig)))
    mixed(rig, "20.0")
    await rig.switch(True)
    await rig.advance(90)
    assert written_to(writes, VALVE)[-1] > 0
    assert written_to(writes, WALL_TARGET)[0] == 32.0
    rig.hass.states.async_set(WALL_TARGET, "unavailable")
    await save(rig, without_control(now_options(rig)))
    assert written_to(writes, VALVE)[-1] == 0  # the valve is handed back: closed
    assert issue_for(rig.hass, VALVE) is None
    assert_told_target(rig.hass, WALL_TARGET, 34.0)
    assert list(issues_left(rig.hass)) == [WALL_TARGET]
    assert entities_stored(hass_storage, rig) == {WALL_TARGET}  # the valve's hold is gone


async def test_two_valves_both_unavailable_are_both_told(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    rig.hass.states.async_set(WALL, "30.0", {"unit_of_measurement": "°C"})
    rig.hass.states.async_set(WALL_TARGET, "34.0", TARGET_ATTRIBUTES)
    await set_up(rig, add_entry(rig, two_valves(rig)))
    mixed(rig, "20.0")
    await rig.switch(True)
    await rig.advance(90)
    rig.hass.states.async_set(WALL_TARGET, "unavailable")
    rig.hass.states.async_set(VALVE, "unavailable", {"supported_features": 15})
    await save(rig, without_control(now_options(rig)))
    assert_told_valve(rig.hass, VALVE)
    assert_told_target(rig.hass, WALL_TARGET, 34.0)
    assert entities_stored(hass_storage, rig) == {VALVE, WALL_TARGET}


# --- a second start, a confirmation, control added back -----------------------------


async def test_a_second_start_tells_the_same_notice_again_and_leaves_one_up(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str]
) -> None:
    """G2: the hold stays until its notice goes, so every start tells it again; the ID names the
    entity, so it is the same one issue."""
    await hold_target(rig)
    target_gone(rig)
    await save(rig, without_control(now_options(rig)))
    first = assert_told_target(rig.hass, TARGET, 35.0)
    assert mixing_raised(raised) == [f"mixing_left_{TARGET}"]
    assert rig.entry is not None
    await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert set(mixing_raised(raised)) == {f"mixing_left_{TARGET}"}  # the same ID, no other
    assert held_for(hass_storage, rig, TARGET)
    second = assert_told_target(rig.hass, TARGET, 35.0)
    assert second.translation_placeholders == first.translation_placeholders
    assert list(issues_left(rig.hass)) == [TARGET]


async def test_a_confirmed_notice_is_not_raised_by_the_next_start(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str]
) -> None:
    """Home Assistant's plain confirmation deletes the issue and calls nothing of the plugin's
    flow code: the plugin hears of the removal, the hold goes, and the next start finds no record
    and raises nothing."""
    from homeassistant.components.repairs import ConfirmRepairFlow

    from custom_components.vtherm_smart_boiler.repairs import async_create_fix_flow

    await hold_target(rig)
    target_gone(rig)
    await save(rig, without_control(now_options(rig)))
    told = assert_told_target(rig.hass, TARGET, 35.0)
    flow = await async_create_fix_flow(rig.hass, told.issue_id, told.data)
    assert isinstance(flow, ConfirmRepairFlow)  # nothing of the plugin's is called by it
    ir.async_delete_issue(rig.hass, DOMAIN, told.issue_id)  # what the confirmation does
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert not held_for(hass_storage, rig, TARGET)  # G2: the hold goes with its notice
    raised.clear()
    assert rig.entry is not None
    await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issue_for(rig.hass, TARGET) is None
    assert mixing_raised(raised) == []


async def test_control_added_back_with_the_same_circuit_takes_the_told_hold_back(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """G2: a told hold stays while its notice exists, so control added back with the same
    circuit finds it and takes it back as any hold of its circuit: the notice goes, the hand-back
    puts the 35 °C found at first (never above the maximum), and the store is clear."""
    writes = await hold_target(rig)
    original = now_options(rig)
    target_gone(rig)
    await save(rig, without_control(now_options(rig)))
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_for(hass_storage, rig, TARGET)
    target_back(rig, "36.0")
    await save(rig, original)
    assert issue_for(rig.hass, TARGET) is None  # taken back: the notice goes
    await rig.switch(True)
    await rig.advance(30)
    await rig.switch(False)
    await rig.advance(30)
    assert written_to(writes, TARGET)[-1] == 35.0  # the hold's own found, not above the maximum
    assert max(v for v in written_to(writes, TARGET)) <= FLOOR_MAX
    assert issues_left(rig.hass) == {}
    assert held_in_store(hass_storage, rig) is None


# === the settings unreadable ===================================================================


async def test_unreadable_settings_tell_every_hold_and_keep_the_record(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target") | {"monitor": []})
    seed(rig, entry, {"floor": target_record(), "wall": valve_record("valve.wall")})
    assert not await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done()
    rig.entry = entry
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert_told_target(rig.hass, TARGET, 35.0)
    assert_told_valve(rig.hass, "valve.wall")
    assert len(held_in_store(hass_storage, rig)) == 2  # the record stays
    assert writes == []


async def test_unreadable_settings_then_readable_with_the_same_circuit_hand_back_and_clear(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    good = mixing_options(rig, "target")
    entry = add_entry(rig, good | {"monitor": []})
    seed(rig, entry, {"floor": target_record()})
    assert not await rig.hass.config_entries.async_setup(entry.entry_id)
    rig.entry = entry
    assert_told_target(rig.hass, TARGET, 35.0)
    rig.hass.config_entries.async_update_entry(entry, options=good)
    await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(30)
    assert entry.state is ConfigEntryState.LOADED
    assert issue_for(rig.hass, TARGET) is None  # taken back: the issue goes
    assert written_to(writes, TARGET) == [35.0]  # handed back
    await rig.advance(30)
    assert held_in_store(hass_storage, rig) is None


@pytest.mark.parametrize("leaving", ["control_removed", "circuit_removed", "entity_changed"])
async def test_unreadable_settings_then_readable_without_the_circuit_still_tell(
    rig: Rig, hass_storage: dict[str, Any], leaving: str
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    good = mixing_options(rig, "target")
    entry = add_entry(rig, good | {"monitor": []})
    seed(rig, entry, {"floor": target_record()})
    assert not await rig.hass.config_entries.async_setup(entry.entry_id)
    rig.entry = entry
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_in_store(hass_storage, rig) is not None
    change, _ = LEAVINGS[leaving]
    rig.hass.config_entries.async_update_entry(entry, options=change(rig, good))
    await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(30)
    assert entry.state is ConfigEntryState.LOADED
    assert_told_target(rig.hass, TARGET, 35.0)  # still told
    assert held_for(hass_storage, rig, TARGET)  # and held until the notice goes
    assert written_to(writes, TARGET) == []


@pytest.mark.parametrize(
    "bad", [{"monitor": []}, {"signals": ["sensor.flow"]}, {"circuits": {"id": "floor"}}]
)
async def test_unreadable_settings_of_every_kind_tell_the_valve_and_do_not_crash(
    rig: Rig, hass_storage: dict[str, Any], bad: dict[str, Any]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig) | bad)
    seed(rig, entry, {"floor": valve_record()})
    assert not await rig.hass.config_entries.async_setup(entry.entry_id)
    rig.entry = entry
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert_told_valve(rig.hass, VALVE)
    assert held_in_store(hass_storage, rig) is not None


async def test_unreadable_settings_with_a_record_of_another_shape_raise_no_issue(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig) | {"monitor": []})
    seed(rig, entry, {"floor": {"entity": 5}, "wall": "text"})
    assert not await rig.hass.config_entries.async_setup(entry.entry_id)
    rig.entry = entry
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert issues_left(rig.hass) == {}


# === the entry removed ==========================================================================


async def test_removing_the_entry_after_a_hand_back_made_tells_nothing(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    writes = await hold_target(rig)
    assert rig.entry is not None
    entry_id = rig.entry.entry_id
    await rig.hass.config_entries.async_remove(entry_id)
    await rig.hass.async_block_till_done()
    assert written_to(writes, TARGET)[-1] == 35.0
    assert issues_left(rig.hass) == {}
    assert rig.gateway.calls[-3:] == HAND_BACK  # the boiler's own hand-back, as today


async def test_removing_the_entry_after_a_hand_back_that_failed_tells_and_outlives_it(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await hold_target(rig)
    target_gone(rig)
    assert rig.entry is not None
    entry_id = rig.entry.entry_id
    await rig.hass.config_entries.async_remove(entry_id)
    await rig.hass.async_block_till_done()
    assert rig.hass.config_entries.async_get_entry(entry_id) is None
    assert_told_target(rig.hass, TARGET, 35.0)  # outlives the entry
    assert rig.gateway.calls[-3:] == HAND_BACK


async def test_removing_the_entry_after_a_valve_hand_back_that_failed_tells_it(
    rig: Rig,
) -> None:
    await hold_valve(rig)
    rig.hass.states.async_set(VALVE, "unavailable", {"supported_features": 15})
    assert rig.entry is not None
    await rig.hass.config_entries.async_remove(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert_told_valve(rig.hass, VALVE)


async def test_removing_an_entry_that_was_not_running_while_held_tells(rig: Rig) -> None:
    """The entry never started this time (its options could not be read, or it was disabled):
    its store still says what was held."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    seed(rig, entry, {"floor": target_record()})
    rig.entry = entry
    assert entry.state is ConfigEntryState.NOT_LOADED
    await rig.hass.config_entries.async_remove(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert_told_target(rig.hass, TARGET, 35.0)
    assert written_to(writes, TARGET) == []


async def test_removing_an_entry_with_two_holds_tells_each(rig: Rig) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    seed(rig, entry, {"floor": target_record(), "wall": valve_record("valve.wall")})
    rig.entry = entry
    await rig.hass.config_entries.async_remove(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert_told_target(rig.hass, TARGET, 35.0)
    assert_told_valve(rig.hass, "valve.wall")


async def test_removing_an_entry_whose_store_cannot_be_read_tells_the_boiler_only(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The control store is not a mapping: the boiler's own issue as today, no valve notice, no
    crash."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    hass_storage[control_key(entry)]["data"] = "damaged"
    rig.entry = entry
    entry_id = entry.entry_id
    await rig.hass.config_entries.async_remove(entry_id)
    await rig.hass.async_block_till_done()
    assert rig.hass.config_entries.async_get_entry(entry_id) is None
    assert issues_left(rig.hass) == {}
    assert ir.async_get(rig.hass).async_get_issue(
        DOMAIN, f"hand_back_owed_after_removal_{entry_id}"
    )


@pytest.mark.parametrize(
    "mixing",
    ["text", 5, ["floor"], {"floor": "text"}, {"floor": {"entity": 5}}, {"floor": {}}],
    ids=["text", "int", "list", "record_text", "entity_int", "empty_record"],
)
async def test_removing_an_entry_with_a_mixing_record_of_another_shape_tells_nothing(
    rig: Rig, mixing: Any
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    seed(rig, entry, mixing)
    rig.entry = entry
    await rig.hass.config_entries.async_remove(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert issues_left(rig.hass) == {}
    assert rig.hass.config_entries.async_get_entry(entry.entry_id) is None


async def test_removing_with_the_boiler_owed_and_a_valve_held_tells_both(rig: Rig) -> None:
    await hold_target(rig)
    rig.gateway.connected = False
    rig.live()
    target_gone(rig)
    assert rig.entry is not None
    entry_id = rig.entry.entry_id
    await rig.hass.config_entries.async_remove(entry_id)
    await rig.hass.async_block_till_done()
    assert_told_target(rig.hass, TARGET, 35.0)
    assert ir.async_get(rig.hass).async_get_issue(
        DOMAIN, f"hand_back_owed_after_removal_{entry_id}"
    )


# === a store or an issue registry that fails: the setup goes on ================================


async def test_a_store_that_cannot_be_saved_does_not_stop_the_setup_and_tells_again_next_time(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, without_control(mixing_options(rig, "target")))
    seed(rig, entry, {"floor": target_record()})
    rig.entry = entry
    with writes_failing(control_key(entry)):
        assert await rig.hass.config_entries.async_setup(entry.entry_id)
        await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert_told_target(rig.hass, TARGET, 35.0)
    assert written_to(writes, TARGET) == []
    assert held_in_store(hass_storage, rig) is not None  # not saved: the record is still there
    # The next start tells again, as the same issue; the hold stays until its notice goes (G2).
    await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert_told_target(rig.hass, TARGET, 35.0)
    assert list(issues_left(rig.hass)) == [TARGET]
    assert held_for(hass_storage, rig, TARGET)


async def test_an_issue_registry_that_fails_does_not_stop_the_setup(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, without_control(mixing_options(rig, "target")))
    seed(rig, entry, {"floor": target_record()})
    rig.entry = entry
    original = ir.async_create_issue

    def create(hass: HomeAssistant, domain: str, issue_id: str, *args: Any, **kwargs: Any) -> Any:
        if issue_id.startswith("mixing_left_"):
            raise RuntimeError("the issue registry failed")
        return original(hass, domain, issue_id, *args, **kwargs)

    monkeypatch.setattr(ir, "async_create_issue", create)
    assert await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert issues_left(rig.hass) == {}
    assert written_to(writes, TARGET) == []
    assert entry.runtime_data is not None  # the plugin runs


async def test_an_issue_registry_that_fails_at_removal_does_not_stop_the_removal(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    seed(rig, entry, {"floor": target_record()})
    rig.entry = entry
    original = ir.async_create_issue

    def create(hass: HomeAssistant, domain: str, issue_id: str, *args: Any, **kwargs: Any) -> Any:
        if issue_id.startswith("mixing_left_"):
            raise RuntimeError("the issue registry failed")
        return original(hass, domain, issue_id, *args, **kwargs)

    monkeypatch.setattr(ir, "async_create_issue", create)
    await rig.hass.config_entries.async_remove(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert rig.hass.config_entries.async_get_entry(entry.entry_id) is None


async def test_one_issue_that_fails_does_not_hide_the_other(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    entry = add_entry(rig, without_control(mixing_options(rig, "target")))
    seed(rig, entry, {"floor": target_record(), "wall": valve_record("valve.wall")})
    rig.entry = entry
    original = ir.async_create_issue

    def create(hass: HomeAssistant, domain: str, issue_id: str, *args: Any, **kwargs: Any) -> Any:
        if issue_id == f"mixing_left_{TARGET}":
            raise RuntimeError("the issue registry failed")
        return original(hass, domain, issue_id, *args, **kwargs)

    monkeypatch.setattr(ir, "async_create_issue", create)
    assert await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert_told_valve(rig.hass, "valve.wall")


# === the sound cases stay: handed back, no issue ===============================================


async def test_a_save_that_keeps_the_circuit_hands_back_once_and_tells_nothing(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str]
) -> None:
    writes = await hold_target(rig)
    await save(rig, with_circuit(now_options(rig), mixing_temperature=31.0))
    assert written_to(writes, TARGET)[1] == 35.0  # handed back at the save, once
    assert written_to(writes, TARGET).count(35.0) == 1
    assert issues_left(rig.hass) == {}
    assert mixing_raised(raised) == []


async def test_a_switch_off_hands_back_once_and_tells_nothing(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str]
) -> None:
    writes = await hold_target(rig)
    await rig.switch(False)
    await rig.advance(60)
    assert written_to(writes, TARGET)[-1] == 35.0
    assert written_to(writes, TARGET).count(35.0) == 1
    assert issues_left(rig.hass) == {}
    assert mixing_raised(raised) == []
    assert held_in_store(hass_storage, rig) is None


async def test_a_restart_with_the_same_circuit_hands_back_and_tells_nothing(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    seed(rig, entry, {"floor": target_record(found=42.0)})
    await set_up(rig, entry)
    await rig.advance(30)
    assert written_to(writes, TARGET) == [FLOOR_MAX]  # the target found, never above the maximum
    assert issues_left(rig.hass) == {}
    assert mixing_raised(raised) == []
    assert held_in_store(hass_storage, rig) is None


async def test_a_hand_back_that_failed_with_the_same_circuit_is_tried_again_not_told(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str]
) -> None:
    """As long as the same circuit is in the settings: control switched off, the controller
    unavailable, a save that changes something else — taken back, tried at every step, done once
    the controller is back."""
    writes = await hold_target(rig)
    target_gone(rig)
    await rig.switch(False)
    await rig.advance(30)
    assert written_to(writes, TARGET) == [FLOOR_TARGET]
    await save(rig, with_circuit(now_options(rig), mixing_temperature=31.0))
    assert issues_left(rig.hass) == {}
    assert held_in_store(hass_storage, rig) is not None  # still held, still owed
    target_back(rig)
    await rig.advance(30)
    assert written_to(writes, TARGET)[-1] == 35.0
    assert issues_left(rig.hass) == {}
    assert mixing_raised(raised) == []
    await rig.advance(30)
    assert held_in_store(hass_storage, rig) is None  # no longer held, and stored so


async def test_the_boiler_s_own_hand_back_goes_out_as_today_with_a_valve_held(
    rig: Rig,
) -> None:
    await hold_target(rig)
    await rig.switch(False)
    assert rig.gateway.calls[-3:] == HAND_BACK
    assert rig.gateway.override is None


# === the rename through the whole plugin ========================================================


def register(rig: Rig, entity: str) -> None:
    domain, name = entity.split(".")
    er.async_get(rig.hass).async_get_or_create(domain, "test", name, suggested_object_id=name)


async def test_a_control_unit_follows_a_rename_and_says_so(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The unit's own answer (``ControlUnit.rename_entity``) joins the drives': a held controller
    renamed is a change to store."""
    await hold_target(rig)
    assert rig.entry is not None
    control = rig.entry.runtime_data.control
    assert control.rename_entity(TARGET, RENAMED_TARGET) is True
    assert control.stored()["mixing"]["floor"]["entity"] == RENAMED_TARGET
    assert control.rename_entity("number.nothing_of_ours", "number.elsewhere") is False


@pytest.mark.parametrize("control_on", [True, False], ids=["control_on", "control_off"])
async def test_a_rename_while_held_puts_the_old_target_on_the_new_name(
    rig: Rig, hass_storage: dict[str, Any], control_on: bool
) -> None:
    """The entity renamed while the drive holds it (control on, or off with the hand-back not yet
    made): the save that follows the rename hands back to the new name, with the old target, not
    to the old name that is gone — and the record is not dropped."""
    writes = await hold_target(rig)
    if not control_on:
        target_gone(rig)
        await rig.switch(False)
        await rig.advance(20)
        assert written_to(writes, TARGET) == [FLOOR_TARGET]
    assert rig.entry is not None
    assert rig.entry.runtime_data.control.rename_entity(TARGET, RENAMED_TARGET)
    rig.hass.states.async_remove(TARGET)
    rig.hass.states.async_set(RENAMED_TARGET, "30.0", TARGET_ATTRIBUTES)
    opts = with_circuit(now_options(rig), mixing_target_entity=RENAMED_TARGET)
    await save(rig, opts)
    assert written_to(writes, RENAMED_TARGET)[0] == 35.0  # the old target, to the new name
    assert written_to(writes, TARGET) == [FLOOR_TARGET]  # nothing went to the old name
    assert issues_left(rig.hass) == {}


async def test_a_rename_whose_new_name_has_no_state_at_the_unload_is_handed_back_next_run(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The unload cannot write to a name that shows nothing yet: the hold is stored under it —
    taken back by the next run (its circuit is in the settings), no notice — and handed back once
    the name shows a state."""
    writes = await hold_target(rig)
    target_gone(rig)
    await rig.switch(False)
    await rig.advance(20)
    assert rig.entry is not None
    assert rig.entry.runtime_data.control.rename_entity(TARGET, RENAMED_TARGET)
    rig.hass.states.async_remove(TARGET)
    await save(rig, with_circuit(now_options(rig), mixing_target_entity=RENAMED_TARGET))
    assert issues_left(rig.hass) == {}
    assert held_in_store(hass_storage, rig)["floor"]["entity"] == RENAMED_TARGET
    assert written_to(writes, RENAMED_TARGET) == []
    rig.hass.states.async_set(RENAMED_TARGET, "30.0", TARGET_ATTRIBUTES)
    await rig.advance(30)
    assert written_to(writes, RENAMED_TARGET)[-1] == 35.0
    await rig.advance(30)
    assert held_in_store(hass_storage, rig) is None  # handed back, and stored so
    assert issues_left(rig.hass) == {}


async def test_two_held_drives_renamed_at_once_are_both_put_back_on_their_new_names(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    rig.hass.states.async_set(WALL, "30.0", {"unit_of_measurement": "°C"})
    rig.hass.states.async_set(WALL_TARGET, "34.0", TARGET_ATTRIBUTES)
    opts = two_valves(rig)
    with_circuit(opts, mixing_drive="target", mixing_target_entity=TARGET)
    [floor_circuit] = [c for c in opts["circuits"] if c["id"] == "floor"]
    floor_circuit.pop("mixing_valve_entity", None)
    await set_up(rig, add_entry(rig, opts))
    await rig.switch(True)
    await rig.advance(30)
    assert rig.entry is not None
    control = rig.entry.runtime_data.control
    assert control.rename_entity(TARGET, RENAMED_TARGET)
    assert control.rename_entity(WALL_TARGET, "number.wall_target_renamed")
    for old, new in ((TARGET, RENAMED_TARGET), (WALL_TARGET, "number.wall_target_renamed")):
        rig.hass.states.async_remove(old)
        rig.hass.states.async_set(new, "30.0", TARGET_ATTRIBUTES)
    opts = with_circuit(now_options(rig), mixing_target_entity=RENAMED_TARGET)
    [wall] = [c for c in opts["circuits"] if c["id"] == "wall"]
    wall["mixing_target_entity"] = "number.wall_target_renamed"
    await save(rig, opts)
    assert written_to(writes, RENAMED_TARGET)[0] == 35.0
    assert written_to(writes, "number.wall_target_renamed")[0] == 34.0
    assert issues_left(rig.hass) == {}


async def test_a_rename_in_the_entity_registry_is_followed_to_the_valve_s_hand_back(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The whole way: the user renames the controller's entity in Home Assistant while control
    holds it. The plugin follows (the options, what control stores for it), the reload's
    hand-back puts the old target on the new name. NOTE: this needs the registry follower to
    know the circuit's drive entity (``config._circuit_entities``), which it does not name today
    — the plan does not say it is added (see the report)."""
    register(rig, TARGET)  # in the registry before the entry starts: it follows what it names
    writes = await hold_target(rig)
    er.async_get(rig.hass).async_update_entity(TARGET, new_entity_id=RENAMED_TARGET)
    rig.hass.states.async_remove(TARGET)
    rig.hass.states.async_set(RENAMED_TARGET, "30.0", TARGET_ATTRIBUTES)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(30)
    assert rig.entry is not None
    assert rig.entry.options["circuits"][1]["mixing_target_entity"] == RENAMED_TARGET
    assert 35.0 in written_to(writes, RENAMED_TARGET)
    assert written_to(writes, TARGET) == [FLOOR_TARGET]
    assert issues_left(rig.hass) == {}


# === the texts ==================================================================================

EN_TEXTS = json.loads(
    (
        Path(__file__).resolve().parents[2]
        / "custom_components/vtherm_smart_boiler/translations/en.json"
    ).read_text(encoding="utf-8")
)
PL_TEXTS = json.loads(
    (
        Path(__file__).resolve().parents[2]
        / "custom_components/vtherm_smart_boiler/translations/pl.json"
    ).read_text(encoding="utf-8")
)
PLACEHOLDER = re.compile(r"\{(\w+)\}")
PLACEHOLDERS = {
    "mixing_left_target": ["entity", "temperature"],
    "mixing_left_target_unknown": ["entity"],
    "mixing_left_valve": ["entity"],
}


def left_text(texts: dict[str, Any], key: str) -> str:
    """What the user reads: a fixable issue's description is its confirm step's."""
    step = texts["issues"][key]["fix_flow"]["step"]["confirm"]
    assert step["title"] == texts["issues"][key]["title"]
    description = step["description"]
    assert isinstance(description, str)
    return description


@pytest.mark.parametrize("texts", [EN_TEXTS, PL_TEXTS], ids=["en", "pl"])
@pytest.mark.parametrize("key", KEYS)
def test_the_mixing_left_issues_are_translated_with_their_placeholders(
    texts: dict[str, Any], key: str
) -> None:
    title, description = texts["issues"][key]["title"], left_text(texts, key)
    assert title.strip()
    assert description.strip()
    assert PLACEHOLDER.findall(title) == []
    assert set(PLACEHOLDER.findall(description)) == set(PLACEHOLDERS[key])


@pytest.mark.parametrize("key", KEYS)
def test_the_mixing_left_texts_say_what_to_set_by_hand(key: str) -> None:
    text = left_text(EN_TEXTS, key).lower()
    if key == "mixing_left_valve":
        assert "close" in text
    else:
        assert "temperature" in text or "target" in text


def test_the_old_temperature_text_names_no_unit_of_its_own() -> None:
    """The unit comes with the placeholder, in Home Assistant's own."""
    for texts in (EN_TEXTS, PL_TEXTS):
        for key in KEYS:
            for text in (texts["issues"][key]["title"], left_text(texts, key)):
                assert not re.search(r"(\d|\})\s?°[CF]", text), (key, text)


@pytest.mark.parametrize("key", KEYS)
def test_every_mixing_left_key_has_a_polish_twin(key: str) -> None:
    assert key in PL_TEXTS["issues"]
    assert left_text(PL_TEXTS, key) != left_text(EN_TEXTS, key)


# === a valve that could not be told stays stored, to be told at the next start ==================

OLD_WALL = "number.old_wall_target"
OLD_FLOOR = "number.old_floor_target"


def entities_stored(hass_storage: dict[str, Any], rig: Rig) -> set[str]:
    """The entities the control store's mixing records name, on disk."""
    return {record["entity"] for record in (held_in_store(hass_storage, rig) or {}).values()}


def issue_failing(monkeypatch: pytest.MonkeyPatch, issue_id: str) -> None:
    """Raising this one issue fails, as an issue registry that cannot take it."""
    original = ir.async_create_issue

    def create(hass: HomeAssistant, domain: str, wanted: str, *args: Any, **kwargs: Any) -> Any:
        if wanted == issue_id:
            raise RuntimeError("the issue registry failed")
        return original(hass, domain, wanted, *args, **kwargs)

    monkeypatch.setattr(ir, "async_create_issue", create)


async def test_a_valve_that_could_not_be_told_stays_stored_while_control_runs_then_is_told(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Control is configured and runs; the notice of an old hold cannot be raised. The unit's own
    saves (taking its valve, handing it back) keep that record in the control store beside its
    own; the next start tells it, and the record stays until its notice goes (G2)."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    seed(rig, entry, {"wall": target_record(OLD_WALL, 33.0)})
    issue_failing(monkeypatch, f"mixing_left_{OLD_WALL}")
    await set_up(rig, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert issue_for(rig.hass, OLD_WALL) is None  # it could not be raised
    assert entities_stored(hass_storage, rig) == {OLD_WALL}
    await rig.switch(True)
    await rig.advance(60)
    assert written_to(writes, TARGET)[0] == FLOOR_TARGET  # control holds its own valve
    assert entities_stored(hass_storage, rig) == {TARGET, OLD_WALL}  # the old one is kept
    await rig.switch(False)
    await rig.advance(90)
    assert written_to(writes, TARGET)[-1] == 35.0  # handed back
    assert entities_stored(hass_storage, rig) == {OLD_WALL}  # still kept through the unit's saves
    assert written_to(writes, OLD_WALL) == []  # never written to
    monkeypatch.undo()
    await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(30)
    assert_told_target(rig.hass, OLD_WALL, 33.0)
    assert entities_stored(hass_storage, rig) == {OLD_WALL}  # told, it stays until confirmed
    assert written_to(writes, OLD_WALL) == []


async def test_a_valve_not_told_whose_circuit_now_holds_another_entity_is_kept_and_told_later(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The record's circuit ID is in the settings, with another entity: its notice fails, the
    circuit drives its own entity, and both stand in the store until the next start tells the
    old one. Neither hides the other."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    seed(rig, entry, {"floor": target_record(OLD_FLOOR, 33.0)})
    issue_failing(monkeypatch, f"mixing_left_{OLD_FLOOR}")
    await set_up(rig, entry)
    assert issue_for(rig.hass, OLD_FLOOR) is None
    assert entities_stored(hass_storage, rig) == {OLD_FLOOR}
    await rig.switch(True)
    await rig.advance(60)
    assert written_to(writes, TARGET)[0] == FLOOR_TARGET
    assert entities_stored(hass_storage, rig) == {TARGET, OLD_FLOOR}
    await rig.switch(False)
    await rig.advance(90)
    assert written_to(writes, TARGET)[-1] == 35.0
    assert entities_stored(hass_storage, rig) == {OLD_FLOOR}
    monkeypatch.undo()
    await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(30)
    assert_told_target(rig.hass, OLD_FLOOR, 33.0)
    assert entities_stored(hass_storage, rig) == {OLD_FLOOR}  # told, it stays until confirmed
    assert written_to(writes, OLD_FLOOR) == []
    assert issue_for(rig.hass, TARGET) is None  # the circuit's own entity is no notice


# === two valves held, one handed back while the other stays held ===============================


@pytest.mark.parametrize("unavailable", ["wall", "floor"])
async def test_a_valve_handed_back_leaves_the_store_while_another_is_still_held(
    rig: Rig, hass_storage: dict[str, Any], unavailable: str
) -> None:
    """Two valves held; control is switched off, one is handed back and the other's entity is
    unavailable, so it stays held: the store no longer holds the first, only the second."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    rig.hass.states.async_set(WALL, "30.0", {"unit_of_measurement": "°C"})
    rig.hass.states.async_set(WALL_TARGET, "34.0", TARGET_ATTRIBUTES)
    await set_up(rig, add_entry(rig, two_valves(rig)))
    mixed(rig, "20.0")
    await rig.switch(True)
    await rig.advance(90)
    assert written_to(writes, VALVE)[-1] > 0
    assert written_to(writes, WALL_TARGET)[0] == 32.0
    assert set(held_in_store(hass_storage, rig)) == {"floor", "wall"}
    if unavailable == "wall":
        rig.hass.states.async_set(WALL_TARGET, "unavailable")
        handed, kept = VALVE, "wall"
    else:
        rig.hass.states.async_set(VALVE, "unavailable", {"supported_features": 15})
        handed, kept = WALL_TARGET, "floor"
    await rig.switch(False)
    await rig.advance(90)
    assert set(held_in_store(hass_storage, rig)) == {kept}
    assert written_to(writes, handed)[-1] == (0 if handed == VALVE else 34.0)
    assert issues_left(rig.hass) == {}  # their circuits are in the settings: not told


# === a removed mixing entity: the removal notice names it ========================================


@pytest.mark.parametrize(
    ("drive", "entity", "field"),
    [("target", TARGET, "mixing_target_entity"), ("position", VALVE, "mixing_valve_entity")],
    ids=["controller", "position_valve"],
)
async def test_a_removed_mixing_entity_is_named_by_the_removal_notice(
    rig: Rig, drive: str, entity: str, field: str
) -> None:
    """The entity deleted from the registry: the "entity removed" notice names it and its field,
    for a target controller and for a position valve; the plugin goes on."""
    register(rig, entity)
    await start_mixing(rig, drive)
    assert rig.entry is not None
    er.async_get(rig.hass).async_remove(entity)
    rig.hass.states.async_remove(entity)
    await rig.hass.async_block_till_done()
    found = ir.async_get(rig.hass).async_get_issue(
        DOMAIN, f"entity_removed_{rig.entry.entry_id}_{entity}"
    )
    assert found is not None
    assert found.translation_key == "entity_removed"
    assert found.severity is ir.IssueSeverity.WARNING
    assert found.is_persistent
    assert not found.is_fixable
    holders = found.translation_placeholders
    assert holders is not None
    assert holders["entity"] == entity
    assert field in holders["field"]
    assert rig.entry.state is ConfigEntryState.LOADED
    # The field's form label is in both languages, and says something of its own.
    en = EN_TEXTS["options"]["step"]["circuit"]["data"][field]
    pl = PL_TEXTS["options"]["step"]["circuit"]["data"][field]
    assert en.strip()
    assert pl.strip()
    assert en != pl


async def test_a_mixing_entity_back_in_the_registry_clears_its_removal_notice(rig: Rig) -> None:
    register(rig, TARGET)
    await start_mixing(rig, "target")
    assert rig.entry is not None
    er.async_get(rig.hass).async_remove(TARGET)
    rig.hass.states.async_remove(TARGET)
    await rig.hass.async_block_till_done()
    issue_id = f"entity_removed_{rig.entry.entry_id}_{TARGET}"
    assert ir.async_get(rig.hass).async_get_issue(DOMAIN, issue_id) is not None
    register(rig, TARGET)
    await rig.hass.async_block_till_done()
    assert ir.async_get(rig.hass).async_get_issue(DOMAIN, issue_id) is None
