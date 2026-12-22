"""W42, the two gaps the code's critique left (the owner's word, 2026-12-22). Tests written from
the rules G1 and G2, not from the code.

G1: a notice about a mixing valve left held never names a temperature above the circuit's maximum.
Each stored hold carries ``maximum``, the circuit's maximum that ``found`` was capped at. A hold
that is told (no circuit takes it back) names ``found`` capped at the record's own ``maximum``,
and only where both can be read: ``found`` a finite number, ``maximum`` a finite number within the
form's bounds for a circuit's maximum (20 to 90 °C), neither a boolean. Else the notice is
``mixing_left_target_unknown``. A record of an earlier version has no ``maximum``.

G2: a told hold stays in the control state, in both stores, for as long as its notice exists. Each
setup tells it again (same ID: an existing notice stays one, an ignored one stays ignored, a lost
one comes back). It leaves only when the notice goes: the user confirms it (Home Assistant's
``remove`` event for ``mixing_left_<entity>`` of the plugin's domain), or control drives the entity
again. Then both stores are saved at once.

Example values only; the helpers and the fixtures are those of ``test_mixing_left.py``.
"""

# ruff: noqa: F811

from __future__ import annotations

import logging
import re
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.installation import MixingDrive

from .test_control import (  # the rig fixture comes with them
    Rig,
    add_entry,
    control_key,
    rig,  # noqa: F401
    set_up,
    without_control,
)
from .test_control_debt import writes_failing
from .test_control_mixing import (
    FLOOR_MAX,
    FLOOR_TARGET,
    TARGET,
    VALVE,
    devices,
    mixing_options,
)
from .test_mixing_drive import drives, need, sensor, step, writes_of
from .test_mixing_left import (
    LEAVINGS,
    OLD_WALL,
    WALL_TARGET,
    assert_told_target,
    assert_told_unknown,
    assert_told_valve,
    entities_stored,
    held_for,
    held_in_store,
    hold_target,
    issue_for,
    issues_left,
    mixing_raised,
    now_options,
    other_drive_entity,
    raised,  # noqa: F401
    save,
    seed,
    shown_temperature,
    split,
    target_back,
    target_gone,
    target_record,
    valve_record,
    with_circuit,
    written_to,
)
from .test_mixing_left_critique import disable, enable

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

PLUGIN_LOGGER = "custom_components.vtherm_smart_boiler"
NOTICE = f"mixing_left_{TARGET}"
MISSING = object()  # a record key that is not there at all


# --- helpers ---------------------------------------------------------------------------------


def record_with(maximum: Any, found: Any = 60.0, entity: str = TARGET) -> dict[str, Any]:
    """A target record whose ``maximum`` is as given; ``MISSING`` leaves the key out, as a record
    of an earlier version does."""
    record = target_record(entity, found)
    if maximum is MISSING:
        del record["maximum"]
    else:
        record["maximum"] = maximum
    return record


async def seeded(
    rig: Rig, mixing: Any, *, unit: bool = False, **more: Any
) -> list[tuple[str, Any]]:
    """The last run left ``mixing``; the settings have no control (no unit runs, ``unit`` False)
    or the floor's controller on ``TARGET`` (a unit runs). Set up; the writes to the devices."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    options = mixing_options(rig, "target")
    entry = add_entry(rig, options if unit else without_control(options))
    seed(rig, entry, mixing, **more)
    await set_up(rig, entry)
    assert entry.state is ConfigEntryState.LOADED
    return writes


def main_store_entities(hass_storage: dict[str, Any], rig: Rig) -> set[str]:
    """The entities the entry store's copy of the control state holds records of."""
    assert rig.entry is not None
    data = hass_storage[f"{DOMAIN}.{rig.entry.entry_id}"]["data"]
    records = (data.get("control") or {}).get("mixing") or {}
    return {record["entity"] for record in records.values()}


async def flush_main_store(rig: Rig) -> None:
    """The entry store's copy is written with a slow delayed save: write it now."""
    assert rig.entry is not None
    await rig.entry.runtime_data.async_save_now()


async def confirm(rig: Rig, entity: str) -> None:
    """The user confirms the notice of ``entity`` through Home Assistant's own repairs fix flow:
    its end deletes the issue and fires ``repairs_issue_registry_updated`` (``action`` "remove")."""
    from homeassistant.components.repairs import DOMAIN as REPAIRS
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(rig.hass, REPAIRS, {})
    repairs = rig.hass.data[REPAIRS]  # a dict up to 2026.11, a RepairsData from 2026.12
    manager = getattr(repairs, "flow_manager", None) or repairs["flow_manager"]
    shown = await manager.async_init(DOMAIN, data={"issue_id": f"mixing_left_{entity}"})
    assert shown["step_id"] == "confirm"
    done = await manager.async_configure(shown["flow_id"], {})
    assert done["type"] == "create_entry"
    await rig.hass.async_block_till_done(wait_background_tasks=True)


def fire(hass: HomeAssistant, data: dict[str, Any]) -> None:
    hass.bus.async_fire(ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED, data)


async def told_with_no_unit(rig: Rig) -> list[tuple[str, Any]]:
    """The floor's controller was held and cannot be reached; control is taken out by a save:
    its hold is told (35 °C) and no unit runs."""
    writes = await hold_target(rig)
    target_gone(rig)
    await save(rig, without_control(now_options(rig)))
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_for_both(rig)
    return writes


def held_for_both(rig: Rig) -> bool:
    assert rig.entry is not None
    return TARGET in (
        {r["entity"] for r in (rig.entry.runtime_data.control_state.get("mixing") or {}).values()}
    )


def plugin_errors(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.levelno >= logging.ERROR]


# === G1: the split carries the temperature a notice may name (pure) ============================


@pytest.mark.parametrize(
    ("found", "maximum", "told"),
    [
        (60.0, 40.0, 40.0),
        (35.0, 40.0, 35.0),
        (40.0, 40.0, 40.0),
        (40.0, 60.0, 40.0),  # swapped: found is the lower
        (60.0, 40, 40.0),  # a whole number
        (95.0, 90.0, 90.0),
        (60.0, 20.0, 20.0),
        (60.0, MISSING, None),
        (60.0, None, None),
        (35.0, None, None),
        (60.0, "warm", None),
        (60.0, True, None),
        (60.0, False, None),
        (60.0, float("nan"), None),
        (60.0, float("inf"), None),
        (60.0, float("-inf"), None),
        (60.0, 19.9, None),
        (60.0, 90.1, None),
        (60.0, 0.0, None),
        (60.0, -40.0, None),
        (60.0, [40.0], None),
        (None, 40.0, None),
        (float("nan"), 40.0, None),
        (float("inf"), 40.0, None),
        (True, 40.0, None),
        ("warm", 40.0, None),
    ],
    ids=[
        "above_max",
        "below_max",
        "equal",
        "swapped",
        "int_max",
        "at_upper_bound",
        "at_lower_bound",
        "no_maximum",
        "maximum_none",
        "maximum_none_found_low",
        "maximum_text",
        "maximum_true",
        "maximum_false",
        "maximum_nan",
        "maximum_inf",
        "maximum_minus_inf",
        "maximum_below_bound",
        "maximum_above_bound",
        "maximum_zero",
        "maximum_negative",
        "maximum_list",
        "found_none",
        "found_nan",
        "found_inf",
        "found_true",
        "found_text",
    ],
)
def test_the_split_carries_the_temperature_a_notice_may_name(
    found: Any, maximum: Any, told: float | None
) -> None:
    """Whatever ``LeftValve`` holds inside, the temperature of a told hold is ``found`` capped at
    the record's own maximum, or not known."""
    _, left = split({"floor": record_with(maximum, found)}, ())
    [one] = left
    assert one.entity == TARGET
    if told is None:
        assert one.found is None
    else:
        assert one.found == pytest.approx(told)


def test_a_valve_record_is_told_as_a_valve_whatever_its_maximum() -> None:
    _, left = split({"floor": valve_record(maximum="warm")}, ())
    [one] = left
    assert one.drive is MixingDrive.POSITION
    assert one.found is None


# === G1: the stored record carries the circuit's maximum ========================================


@pytest.mark.parametrize(
    ("shown", "found"),
    [("42.0", 40.0), ("40.0", 40.0), ("55.5", 40.0), ("25.0", 25.0)],
    ids=["above", "at_the_maximum", "far_above", "below"],
)
async def test_a_stored_target_hold_carries_the_circuit_s_maximum_and_found_stays_capped(
    hass: HomeAssistant, shown: str, found: float
) -> None:
    writes_of(hass)
    sensor(hass)
    hass.states.async_set(TARGET, shown, {"unit_of_measurement": "°C", "min": 10, "max": 60})
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    await step(unit, 0.0, (need(),))
    assert unit.holding
    assert unit.stored()["floor"] == {
        "entity": TARGET,
        "drive": "target",
        "found": found,
        "maximum": FLOOR_MAX,
        "written": FLOOR_TARGET,
    }


async def test_a_restored_hold_of_an_earlier_version_is_stored_with_the_maximum_and_capped(
    hass: HomeAssistant,
) -> None:
    """A record with the uncapped target and no maximum, taken back by its circuit: what is
    stored from then on is capped, with the circuit's maximum."""
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    unit.restore({"floor": {"entity": TARGET, "drive": "target", "found": 60.0, "written": 30.0}})
    assert unit.stored()["floor"] == {
        "entity": TARGET,
        "drive": "target",
        "found": FLOOR_MAX,
        "maximum": FLOOR_MAX,
        "written": 30.0,
    }


async def test_a_restored_valve_hold_is_stored_with_the_circuit_s_maximum(
    hass: HomeAssistant,
) -> None:
    unit = drives(hass, MixingDrive.POSITION, VALVE)
    unit.restore({"floor": {"entity": VALVE, "drive": "position", "written": 40.0}})
    assert unit.stored()["floor"]["maximum"] == FLOOR_MAX


@pytest.mark.parametrize(
    "record",
    [
        {"entity": "number.old", "drive": "target", "found": 60.0, "written": 30.0},
        {
            "entity": "number.old",
            "drive": "target",
            "found": 60.0,
            "maximum": 40.0,
            "written": 30.0,
        },
        {"entity": "number.old", "drive": "target", "found": 60.0, "maximum": "warm", "written": 1},
    ],
    ids=["earlier_version", "with_maximum", "wrong_maximum"],
)
async def test_a_hold_no_circuit_takes_back_is_stored_as_it_was_with_no_maximum_made_up(
    hass: HomeAssistant, record: dict[str, Any]
) -> None:
    """The unit keeps what it could not tell as it is: it must not put the circuit's own maximum
    on a record that never had one (that would make an old hold look capped)."""
    unit = drives(hass, MixingDrive.TARGET, TARGET)
    unit.restore({"gone": record})
    assert unit.stored() == {"gone": record}


async def test_a_new_hold_is_stored_with_the_maximum_in_both_stores(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await hold_target(rig)
    await flush_main_store(rig)
    assert rig.entry is not None
    expected = {
        "entity": TARGET,
        "drive": "target",
        "found": 35.0,
        "maximum": FLOOR_MAX,
        "written": FLOOR_TARGET,
    }
    assert held_in_store(hass_storage, rig) == {"floor": expected}
    main = hass_storage[f"{DOMAIN}.{rig.entry.entry_id}"]["data"]
    assert main["control"]["mixing"] == {"floor": expected}


# === G1: what the notice names ==================================================================


@pytest.mark.parametrize("leaving", ["control_removed", "circuit_removed", "entity_changed"])
@pytest.mark.parametrize("found", [60.0, 35.0])
async def test_a_record_of_an_earlier_version_is_told_without_a_temperature(
    rig: Rig, hass_storage: dict[str, Any], leaving: str, found: float
) -> None:
    """0.2.7 stored the target found before control, say 60 °C, for a floor of 40 °C at most, and
    no maximum: no notice may tell the user to set it to 60."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    change, _ = LEAVINGS[leaving]
    entry = add_entry(rig, change(rig, mixing_options(rig, "target")))
    seed(rig, entry, {"floor": record_with(MISSING, found)})
    await set_up(rig, entry)
    await rig.advance(30)
    assert_told_unknown(rig.hass, TARGET)
    assert written_to(writes, TARGET) == []
    assert held_for(hass_storage, rig, TARGET)


@pytest.mark.parametrize(
    ("found", "maximum", "told"),
    [
        (60.0, 40.0, 40.0),
        (35.0, 40.0, 35.0),
        (40.0, 40.0, 40.0),
        (60.0, 40, 40.0),
        (40.0, 60.0, 40.0),  # swapped pair
        (95.0, 90.0, 90.0),
        (60.0, 20.0, 20.0),
    ],
)
async def test_a_record_with_a_maximum_is_told_at_found_capped_at_it(
    rig: Rig, found: float, maximum: Any, told: float
) -> None:
    writes = await seeded(rig, {"floor": record_with(maximum, found)})
    assert_told_target(rig.hass, TARGET, told)
    assert written_to(writes, TARGET) == []


@pytest.mark.parametrize(
    ("found", "told"), [(60.0, 104.0), (35.0, 95.0)], ids=["capped", "below_the_maximum"]
)
async def test_the_temperature_told_is_shown_in_fahrenheit_where_home_assistant_is(
    rig: Rig, found: float, told: float
) -> None:
    """The cap is made in °C, then shown: 40 °C is 104 °F, never 140 °F."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await seeded(rig, {"floor": record_with(40.0, found)})
    assert_told_target(rig.hass, TARGET, told, "°F")


@pytest.mark.parametrize(
    "maximum",
    ["warm", "", "40 °C", True, False, None, 19.0, 90.5, 0, -40.0, 1e9, [40.0], {"v": 40.0}],
    ids=[
        "text",
        "empty",
        "text_with_unit",
        "true",
        "false",
        "none",
        "below_bound",
        "above_bound",
        "zero",
        "negative",
        "huge",
        "list",
        "mapping",
    ],
)
async def test_a_maximum_that_cannot_be_read_tells_no_temperature(
    rig: Rig, hass_storage: dict[str, Any], maximum: Any
) -> None:
    writes = await seeded(rig, {"floor": record_with(maximum)})
    assert_told_unknown(rig.hass, TARGET)
    assert written_to(writes, TARGET) == []
    assert held_for(hass_storage, rig, TARGET)


async def test_the_record_s_own_maximum_caps_not_the_settings_one(rig: Rig) -> None:
    """The circuit now on another entity may allow 55 °C: the record was capped at 40 when it was
    stored, so its notice never names more."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    devices(rig.hass)
    options = mixing_options(rig, "target", max_flow=55.0, mixing_target_entity=WALL_TARGET)
    rig.hass.states.async_set(WALL_TARGET, "33.0", {"unit_of_measurement": "°C", "min": 10})
    entry = add_entry(rig, options)
    seed(rig, entry, {"floor": record_with(40.0, 60.0)})
    await set_up(rig, entry)
    assert_told_target(rig.hass, TARGET, 40.0)


@pytest.mark.parametrize("maximum", [MISSING, None, "warm", 90.5, 40.0])
async def test_a_valve_record_is_told_as_a_valve_whatever_its_maximum_in_the_store(
    rig: Rig, maximum: Any
) -> None:
    record = valve_record()
    if maximum is MISSING:
        del record["maximum"]
    else:
        record["maximum"] = maximum
    await seeded(rig, {"floor": record})
    assert_told_valve(rig.hass, VALVE)


@pytest.mark.parametrize("maximum", [MISSING, 90.0, "warm", None, True, 40.0])
async def test_a_record_its_circuit_takes_back_is_handed_back_capped_whatever_its_maximum(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str], maximum: Any
) -> None:
    """Unchanged: the hand-back caps at the circuit's own maximum, never at the record's."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    entry = add_entry(rig, mixing_options(rig, "target"))
    seed(rig, entry, {"floor": record_with(maximum, 60.0)})
    await set_up(rig, entry)
    await rig.advance(30)
    assert written_to(writes, TARGET) == [FLOOR_MAX]
    assert issues_left(rig.hass) == {}
    assert mixing_raised(raised) == []
    assert held_in_store(hass_storage, rig) is None


# === G1: the log line of a hold control drives again ===========================================


def taken_line(caplog: pytest.LogCaptureFixture, entity: str = TARGET) -> str:
    lines = [
        r.getMessage()
        for r in caplog.records
        if "was not handed back" in r.getMessage() and entity in r.getMessage()
    ]
    assert len(lines) == 1, lines
    return lines[0]


def temperature_in(line: str) -> str:
    found = re.search(r"before control: (.*)$", line)
    assert found is not None, line
    return found.group(1).strip()


@pytest.mark.parametrize(
    ("found", "maximum", "told"),
    [(60.0, 40.0, 40.0), (35.0, 40.0, 35.0), (60.0, MISSING, None), (60.0, "warm", None)],
    ids=["capped", "below", "no_maximum", "wrong_maximum"],
)
def test_the_log_line_of_a_hold_control_drives_again_names_the_capped_value_or_not_known(
    hass: HomeAssistant,
    caplog: pytest.LogCaptureFixture,
    found: float,
    maximum: Any,
    told: float | None,
) -> None:
    from custom_components.vtherm_smart_boiler import _log_taken_valve

    _, left = split({"floor": record_with(maximum, found)}, ())
    caplog.set_level(logging.WARNING, logger=PLUGIN_LOGGER)
    _log_taken_valve(hass, left[0])
    shown = temperature_in(taken_line(caplog))
    if told is None:
        assert shown == "not known"
    else:
        value, unit = shown_temperature(shown)
        assert unit == "C"
        assert value == pytest.approx(told, abs=0.51)


async def test_the_log_line_in_a_setup_names_the_temperature_that_was_stored(
    rig: Rig, caplog: pytest.LogCaptureFixture
) -> None:
    """A circuit taken out and another put on its entity in one save: the plugin writes there
    again, so only the log keeps the old temperature."""
    await hold_target(rig)
    target_gone(rig)
    caplog.set_level(logging.WARNING, logger=PLUGIN_LOGGER)
    await save(rig, with_circuit(now_options(rig), id="wall"))
    assert issue_for(rig.hass, TARGET) is None
    value, unit = shown_temperature(temperature_in(taken_line(caplog)))
    assert unit == "C"
    assert value == pytest.approx(35.0, abs=0.51)


# === G2: a told hold stays while its notice exists ============================================


@pytest.mark.parametrize("leaving", ["control_removed", "circuit_removed"])
async def test_after_a_setup_that_told_a_hold_both_stores_still_hold_it(
    rig: Rig, hass_storage: dict[str, Any], leaving: str
) -> None:
    await hold_target(rig)
    target_gone(rig)
    change, _ = LEAVINGS[leaving]
    await save(rig, change(rig, now_options(rig)))
    assert_told_target(rig.hass, TARGET, 35.0)
    await flush_main_store(rig)
    assert held_for(hass_storage, rig, TARGET)
    assert TARGET in main_store_entities(hass_storage, rig)
    await rig.advance(120)  # nothing later takes it away
    assert held_for(hass_storage, rig, TARGET)
    assert_told_target(rig.hass, TARGET, 35.0)


async def test_a_unit_s_own_saves_keep_a_told_hold_beside_its_own(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """A hold told, a unit that runs on another entity: its saves keep the told one, and the
    notice and the hold go together."""
    writes = await hold_target(rig)
    target_gone(rig)
    await save(rig, other_drive_entity(rig, now_options(rig)))
    assert_told_target(rig.hass, TARGET, 35.0)
    target_back(rig)
    await rig.switch(True)
    await rig.advance(60)
    assert written_to(writes, "number.other_target")
    assert entities_stored(hass_storage, rig) == {TARGET, "number.other_target"}
    await rig.switch(False)
    await rig.advance(90)
    assert entities_stored(hass_storage, rig) == {TARGET}  # its own is handed back, the told stays
    assert_told_target(rig.hass, TARGET, 35.0)
    assert written_to(writes, TARGET) == [FLOOR_TARGET]  # never written to again


async def test_a_restart_with_the_notice_lost_raises_it_again_with_the_same_id(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str]
) -> None:
    """Home Assistant writes its issues late: a crash can lose the notice while the control state
    kept the hold. The registry loses the issue with no event, as a crash does."""
    await told_with_no_unit(rig)
    first = issue_for(rig.hass, TARGET)
    assert first is not None
    del ir.async_get(rig.hass).issues[(DOMAIN, NOTICE)]
    assert issue_for(rig.hass, TARGET) is None
    raised.clear()
    assert rig.entry is not None
    await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    back = assert_told_target(rig.hass, TARGET, 35.0)
    assert back.issue_id == NOTICE == first.issue_id
    assert back.translation_placeholders == first.translation_placeholders
    assert mixing_raised(raised) == [NOTICE]
    assert list(issues_left(rig.hass)) == [TARGET]
    assert held_for(hass_storage, rig, TARGET)


async def test_a_restart_with_the_notice_present_leaves_one_issue(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await told_with_no_unit(rig)
    for _ in range(2):
        assert rig.entry is not None
        await rig.hass.config_entries.async_reload(rig.entry.entry_id)
        await rig.hass.async_block_till_done(wait_background_tasks=True)
        assert list(issues_left(rig.hass)) == [TARGET]
        assert_told_target(rig.hass, TARGET, 35.0)
        assert held_for(hass_storage, rig, TARGET)


async def test_an_ignored_notice_stays_ignored_through_a_restart(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """Ignoring is no confirmation: the hold stays, the notice is told again by the same ID and
    keeps its ignored state."""
    await told_with_no_unit(rig)
    ir.async_ignore_issue(rig.hass, DOMAIN, NOTICE, True)
    await rig.hass.async_block_till_done()
    ignored = issue_for(rig.hass, TARGET)
    assert ignored is not None
    assert ignored.dismissed_version is not None
    assert held_for(hass_storage, rig, TARGET)  # the update event takes nothing away
    assert rig.entry is not None
    await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    still = issue_for(rig.hass, TARGET)
    assert still is not None
    assert still.dismissed_version is not None
    assert list(issues_left(rig.hass)) == [TARGET]
    assert held_for(hass_storage, rig, TARGET)


# === G2: a confirmed notice takes its hold away =================================================


async def test_a_confirmed_notice_takes_its_hold_from_both_stores_at_once_no_unit(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await told_with_no_unit(rig)
    await flush_main_store(rig)
    assert TARGET in main_store_entities(hass_storage, rig)
    await confirm(rig, TARGET)  # no time passes after it
    assert issue_for(rig.hass, TARGET) is None
    assert not held_for(hass_storage, rig, TARGET)
    assert TARGET not in main_store_entities(hass_storage, rig)
    assert not held_for_both(rig)


async def test_after_a_confirmation_the_next_setup_raises_nothing(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str]
) -> None:
    await told_with_no_unit(rig)
    await confirm(rig, TARGET)
    raised.clear()
    assert rig.entry is not None
    await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issues_left(rig.hass) == {}
    assert mixing_raised(raised) == []
    assert not held_for(hass_storage, rig, TARGET)


async def test_a_confirmed_notice_takes_its_hold_while_a_unit_runs_and_no_save_brings_it_back(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    writes = await seeded(rig, {"wall": target_record(OLD_WALL, 33.0)}, unit=True)
    assert_told_target(rig.hass, OLD_WALL, 33.0)
    await rig.switch(True)
    await rig.advance(60)
    assert written_to(writes, TARGET)[0] == FLOOR_TARGET
    assert entities_stored(hass_storage, rig) == {TARGET, OLD_WALL}
    await flush_main_store(rig)
    assert main_store_entities(hass_storage, rig) == {TARGET, OLD_WALL}
    await confirm(rig, OLD_WALL)
    assert issue_for(rig.hass, OLD_WALL) is None
    assert entities_stored(hass_storage, rig) == {TARGET}  # saved at once, its own hold stays
    assert main_store_entities(hass_storage, rig) == {TARGET}
    assert rig.entry is not None
    assert {r["entity"] for r in rig.entry.runtime_data.control.stored()["mixing"].values()} == {
        TARGET
    }
    # The unit's next saves (handing back its own valve) never bring the confirmed hold back.
    await rig.switch(False)
    await rig.advance(90)
    assert written_to(writes, TARGET)[-1] == 35.0  # handed back
    assert held_in_store(hass_storage, rig) is None
    assert written_to(writes, OLD_WALL) == []
    assert issues_left(rig.hass) == {}


async def test_confirming_one_of_two_notices_leaves_the_other_hold_and_notice(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await seeded(rig, {"floor": target_record(), "wall": valve_record("valve.wall")})
    assert_told_target(rig.hass, TARGET, 35.0)
    assert_told_valve(rig.hass, "valve.wall")
    await flush_main_store(rig)
    assert main_store_entities(hass_storage, rig) == {TARGET, "valve.wall"}
    await confirm(rig, TARGET)
    assert issue_for(rig.hass, TARGET) is None
    assert_told_valve(rig.hass, "valve.wall")
    assert entities_stored(hass_storage, rig) == {"valve.wall"}
    assert main_store_entities(hass_storage, rig) == {"valve.wall"}
    await confirm(rig, "valve.wall")
    assert issues_left(rig.hass) == {}
    assert not held_in_store(hass_storage, rig)
    assert main_store_entities(hass_storage, rig) == set()


async def test_a_confirmation_takes_every_hold_naming_its_entity_and_no_other(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await seeded(
        rig,
        {
            "floor": target_record(),
            "wall": target_record(found=33.0),  # the same entity twice
            "other": target_record(OLD_WALL, 33.0),
        },
    )
    assert list(issues_left(rig.hass)) == sorted([TARGET, OLD_WALL])
    assert set(held_in_store(hass_storage, rig)) == {"floor", "wall", "other"}
    await confirm(rig, TARGET)
    assert set(held_in_store(hass_storage, rig)) == {"other"}
    assert_told_target(rig.hass, OLD_WALL, 33.0)
    assert issue_for(rig.hass, TARGET) is None


async def test_a_notice_cleared_because_control_drives_the_entity_again_takes_its_hold_away(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The plugin clears the notice itself (a new circuit now drives the entity): the old hold
    goes with it, from both stores, at once. The new circuit's own drive then holds the entity
    and stores a hold of its own (found 33): that one is not the left one."""
    await hold_target(rig)
    original = now_options(rig)
    target_gone(rig)
    await save(rig, with_floor_gone(now_options(rig)))
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_for(hass_storage, rig, TARGET)
    target_back(rig, "33.0")
    await save(rig, with_circuit(original, id="wall"))
    assert issue_for(rig.hass, TARGET) is None
    assert issues_left(rig.hass) == {}
    await flush_main_store(rig)
    assert rig.entry is not None
    main = hass_storage[f"{DOMAIN}.{rig.entry.entry_id}"]["data"]["control"]
    for records in (held_in_store(hass_storage, rig), main.get("mixing")):
        assert records is not None
        assert "floor" not in records  # the old hold is gone
        assert not any(r.get("found") == 35.0 for r in records.values())
        # The only record naming the entity is the new circuit's own, with what it found itself.
        named = [r for r in records.values() if r["entity"] == TARGET]
        assert [r["found"] for r in named] == [33.0]
        assert set(records) == {"wall"}


def with_floor_gone(opts: dict[str, Any]) -> dict[str, Any]:
    opts["circuits"] = [c for c in opts["circuits"] if c["id"] != "floor"]
    return opts


async def test_a_notice_confirmed_while_the_plugin_is_not_loaded_comes_back_once(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """Accepted, the cautious side: nobody hears the confirmation while the entry is disabled, the
    hold is still stored, so the next setup tells it again."""
    await told_with_no_unit(rig)
    await disable(rig)
    assert held_for(hass_storage, rig, TARGET)
    await confirm(rig, TARGET)
    assert issue_for(rig.hass, TARGET) is None
    assert held_for(hass_storage, rig, TARGET)  # no listener, no change
    await enable(rig)
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_for(hass_storage, rig, TARGET)


# === G2, negative: events that must change nothing ==============================================

REMOVE = {"action": "remove", "domain": DOMAIN, "issue_id": NOTICE}


@pytest.mark.parametrize(
    "data",
    [
        REMOVE | {"domain": "other_domain"},
        REMOVE | {"domain": ""},
        REMOVE | {"issue_id": "vt_reload_once_abc"},
        REMOVE | {"issue_id": "hand_back_owed_abc"},
        REMOVE | {"issue_id": "mixing_left_"},
        REMOVE | {"issue_id": "mixing_left_floor"},
        REMOVE | {"issue_id": "mixing_left_NUMBER.Floor_Target"},
        REMOVE | {"issue_id": "mixing_left_number.floor target"},
        REMOVE | {"issue_id": "mixing_left_ number.floor_target"},
        REMOVE | {"issue_id": "mixing_left_number.floor_target.extra"},
        REMOVE | {"issue_id": "mixing_left_number.never_held"},
        REMOVE | {"issue_id": f"x{NOTICE}"},
        REMOVE | {"issue_id": NOTICE.upper()},
        REMOVE | {"action": "create"},
        REMOVE | {"action": "update"},
        REMOVE | {"action": "REMOVE"},
        REMOVE | {"action": None},
        REMOVE | {"action": 5},
        REMOVE | {"domain": None},
        REMOVE | {"domain": 5},
        REMOVE | {"issue_id": None},
        REMOVE | {"issue_id": 5},
        REMOVE | {"issue_id": [NOTICE]},
        {"action": "remove", "domain": DOMAIN},
        {"action": "remove", "issue_id": NOTICE},
        {"domain": DOMAIN, "issue_id": NOTICE},
        {},
    ],
    ids=[
        "other_domain",
        "empty_domain",
        "other_issue_of_the_plugin",
        "hand_back_issue",
        "empty_entity",
        "no_dot",
        "uppercase",
        "space_inside",
        "leading_space",
        "three_parts",
        "entity_without_a_hold",
        "prefix_before_the_id",
        "uppercase_id",
        "create",
        "update",
        "uppercase_action",
        "action_none",
        "action_int",
        "domain_none",
        "domain_int",
        "id_none",
        "id_int",
        "id_list",
        "no_id",
        "no_domain",
        "no_action",
        "empty",
    ],
)
async def test_an_event_that_is_no_confirmation_of_a_told_hold_changes_nothing(
    rig: Rig,
    hass_storage: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
    data: dict[str, Any],
) -> None:
    await told_with_no_unit(rig)
    await flush_main_store(rig)
    caplog.clear()
    fire(rig.hass, data)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_for(hass_storage, rig, TARGET)
    assert TARGET in main_store_entities(hass_storage, rig)
    assert plugin_errors(caplog) == []
    assert rig.entry is not None
    assert rig.entry.state is ConfigEntryState.LOADED


async def test_a_real_removal_of_the_same_issue_id_in_another_domain_changes_nothing(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await told_with_no_unit(rig)
    ir.async_create_issue(
        rig.hass,
        "other_domain",
        NOTICE,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="anything",
    )
    ir.async_delete_issue(rig.hass, "other_domain", NOTICE)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_for(hass_storage, rig, TARGET)


async def test_a_real_removal_of_another_issue_of_the_plugin_changes_nothing(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    await told_with_no_unit(rig)
    for other in ("some_other_notice", "mixing_left_number.never_held", "mixing_left_"):
        ir.async_create_issue(
            rig.hass,
            DOMAIN,
            other,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="anything",
        )
        ir.async_delete_issue(rig.hass, DOMAIN, other)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert_told_target(rig.hass, TARGET, 35.0)
    assert held_for(hass_storage, rig, TARGET)


async def test_a_removal_after_the_entry_was_unloaded_is_not_heard(
    rig: Rig, hass_storage: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    """The listener lives as long as the entry is loaded: after the unload a removal event neither
    changes the stored state nor raises."""
    await told_with_no_unit(rig)
    await disable(rig)
    caplog.clear()
    fire(rig.hass, REMOVE)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert held_for(hass_storage, rig, TARGET)
    assert plugin_errors(caplog) == []


async def test_a_store_that_cannot_be_saved_at_the_confirmation_is_logged_and_tells_again(
    rig: Rig, hass_storage: dict[str, Any], raised: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    """The confirmation is heard, the save fails: no crash, the hold is still on disk, and the
    next start tells again, as the same issue (the cautious side)."""
    await told_with_no_unit(rig)
    assert rig.entry is not None
    entry = rig.entry
    with writes_failing(control_key(entry)) as failed:
        await confirm(rig, TARGET)
        assert failed, "the save was tried at once"
        assert entry.state is ConfigEntryState.LOADED
        assert any(r.levelno >= logging.WARNING for r in caplog.records)  # logged
        assert held_for(hass_storage, rig, TARGET)  # still on disk
        raised.clear()
        await rig.hass.config_entries.async_reload(entry.entry_id)
        await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert_told_target(rig.hass, TARGET, 35.0)
    assert mixing_raised(raised) == [NOTICE]
    assert held_for(hass_storage, rig, TARGET)


# === a duplicated record: a left hold naming the entity of a kept record ========================


def main_store_records(hass_storage: dict[str, Any], rig: Rig) -> dict[str, Any]:
    """The mixing records of the entry store's copy of the control state, by key."""
    assert rig.entry is not None
    data = hass_storage[f"{DOMAIN}.{rig.entry.entry_id}"]["data"]
    return (data.get("control") or {}).get("mixing") or {}


@pytest.mark.parametrize("wish", [False, True], ids=["wish_off", "wish_on"])
async def test_a_left_hold_naming_the_entity_of_a_kept_record_is_only_logged_and_leaves_both_stores(
    rig: Rig,
    hass_storage: dict[str, Any],
    raised: list[str],
    caplog: pytest.LogCaptureFixture,
    wish: bool,
) -> None:
    """Mixed-up input: record A under the "floor" circuit, which takes it back (found 42, above
    the maximum), and record B under another key naming the same entity (found 33). B is no hold
    nobody takes back: its entity is the circuit's. No notice, B leaves both stores at once, the
    hand-back writes A's found capped at the maximum, never B's, and the log names the entity."""
    caplog.set_level(logging.WARNING, logger=PLUGIN_LOGGER)
    writes = await seeded(
        rig,
        {"floor": target_record(found=42.0), "wall": target_record(found=33.0)},
        unit=True,
        enabled=wish,
    )
    # At once: before any time passes.
    assert issues_left(rig.hass) == {}
    assert mixing_raised(raised) == []
    assert set(held_in_store(hass_storage, rig)) == {"floor"}
    assert set(main_store_records(hass_storage, rig)) == {"floor"}
    assert any(r.levelno >= logging.WARNING and TARGET in r.getMessage() for r in caplog.records), (
        "a warning names the entity"
    )
    await rig.advance(30)
    await rig.switch(False)
    await rig.advance(60)
    assert 33.0 not in written_to(writes, TARGET)  # B's found is never written
    assert written_to(writes, TARGET)[-1] == FLOOR_MAX  # A's, capped at the maximum
    assert max(written_to(writes, TARGET)) <= FLOOR_MAX
    assert held_in_store(hass_storage, rig) is None
    assert issues_left(rig.hass) == {}
    # A restart raises nothing.
    raised.clear()
    assert rig.entry is not None
    await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert issues_left(rig.hass) == {}
    assert mixing_raised(raised) == []
    assert held_in_store(hass_storage, rig) is None
