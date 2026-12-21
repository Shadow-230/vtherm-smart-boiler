"""I22.4: what the removed built-in "heat now" still owes. The first start of the new version puts
a hot-water setpoint the old run left raised back once — only where the user's entity still shows
it raised —, checks it against the boiler's confirmed setpoint, and otherwise raises a repair
naming the value to set by hand, which goes once the value is seen back. The old store goes once
nothing is owed; one that cannot be read writes nothing. And the option of the removed field goes
from the stored signals (minor version 33)."""

# The request tests' ``tank`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from enum import StrEnum
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, ServiceCall
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import heat_now_return as return_module
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.heat_now_return import (
    CONFIRM_WAIT_S,
    ISSUE_AFTER_S,
    Step,
)
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.heat_now_return import (
    ISSUE,
    OLD_ISSUE,
    OLD_REMOVAL_ISSUE,
    REMOVAL_ISSUE,
)

from .test_hot_water_request import (
    CELSIUS,
    CONFIRMED,
    CONTROL,
    T0,
    Tank,
    advance,
    set_up,
    settle,
    tank,  # noqa: F401
    tank_entry,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

RAISED = {
    "entity_id": CONTROL,
    "original": 55.0,
    "raised": 61.0,
    "original_c": 55.0,
    "raised_c": 61.0,
    "unit": "°C",
    "started_at": T0 - 600.0,
    "tries": 1,
}


def old_key(entry: MockConfigEntry) -> str:
    return f"{DOMAIN}.{entry.entry_id}.heat_now"


def seed(
    hass_storage: dict[str, Any], entry: MockConfigEntry, data: object, version: int = 1
) -> None:
    hass_storage[old_key(entry)] = {"version": version, "key": old_key(entry), "data": data}


def issue_of(hass: HomeAssistant, key: str, entry_id: str) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{key}_{entry_id}")


@pytest.mark.parametrize(
    ("shown", "confirmed", "written"),
    [
        (61.0, 61.0, [55.0]),  # still raised: put back once
        (55.0, 61.0, [55.0]),  # the entity back, the boiler still holding the raise
        (55.0, 55.0, []),  # back already: nothing owed
        (48.0, 61.0, []),  # the user set another value since: left as set
    ],
    ids=["raised", "boiler_raised", "back", "changed"],
)
async def test_the_first_start_finishes_what_the_old_store_owes(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    shown: float,
    confirmed: float,
    written: list[float],
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"runs": [T0 - 600.0], "pending": RAISED, "ended_at": None})
    tank.set_control(shown)
    tank.set(CONFIRMED, confirmed)
    await set_up(hass, entry)
    assert tank.written == written
    assert old_key(entry) not in hass_storage
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert entry.runtime_data.heat_now_return.owed is None
    # Only the user's own entity, through its own action.
    assert tank.foreign == (["number.set_value"] if written else [])


async def test_a_failed_write_is_not_tried_again_and_the_repair_names_the_value(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    tank.fail = True
    await set_up(hass, entry)
    assert tank.written == [55.0]
    found = issue_of(hass, ISSUE, entry.entry_id)
    assert found is not None
    assert found.translation_placeholders == {"entity": "dhw setpoint", "value": "55 °C"}
    assert hass_storage[old_key(entry)]["data"]["pending"]["written"] is True
    # A change that leaves it raised: looked at again, nothing written.
    tank.set_control(61.2)
    tank.set(CONFIRMED, 61.0)
    await advance(hass, freezer, 900, step=60)
    assert tank.written == [55.0]
    # A restart writes nothing more either.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass)
    assert tank.written == [55.0]
    assert issue_of(hass, ISSUE, entry.entry_id) is not None
    # Set back by hand: the repair and the store go.
    tank.set_control(55.0)
    tank.set(CONFIRMED, 55.0)
    await settle(hass)
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert old_key(entry) not in hass_storage


async def test_a_write_the_boiler_does_not_confirm_raises_the_repair(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    tank.confirm = False
    await set_up(hass, entry)
    assert tank.written == [55.0]
    assert issue_of(hass, ISSUE, entry.entry_id) is None  # its 2 minutes run
    await advance(hass, freezer, 130, step=10)
    assert issue_of(hass, ISSUE, entry.entry_id) is not None
    tank.set(CONFIRMED, 55.0)  # confirmed late
    await settle(hass)
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert old_key(entry) not in hass_storage
    assert tank.written == [55.0]


async def test_an_entity_away_is_waited_for(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """The user's entity away at the start — its integration not loaded yet, or gone: nothing
    is written; after 5 minutes the repair names the value; once it comes back still raised, the
    one write goes out."""
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    hass.states.async_remove(CONTROL)
    tank.set(CONFIRMED, None)
    await set_up(hass, entry)
    await advance(hass, freezer, 240, step=30)
    assert tank.written == []
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    await advance(hass, freezer, 90, step=30)
    assert issue_of(hass, ISSUE, entry.entry_id) is not None
    assert tank.written == []
    tank.set_control(61.0)
    await settle(hass)
    assert tank.written == [55.0]
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert old_key(entry) not in hass_storage


async def test_an_entity_away_through_restarts_keeps_what_is_owed(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control("unavailable")
    await set_up(hass, entry)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass)
    assert tank.written == []
    assert hass_storage[old_key(entry)]["data"]["pending"]["entity_id"] == CONTROL


async def test_the_old_runs_spent_tries_write_nothing(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """The old run's 3 tries spent before the update: nothing more is written — the repair names
    the value at once."""
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": {**RAISED, "tries": 3}})
    tank.set_control(61.0)
    await set_up(hass, entry)
    assert tank.written == []
    assert issue_of(hass, ISSUE, entry.entry_id) is not None
    assert tank.foreign == []


async def test_a_unit_changed_since_is_converted(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(141.8, unit_of_measurement="°F", min=100, max=150)
    tank.set(CONFIRMED, 61.0)
    await set_up(hass, entry)
    assert tank.written == [pytest.approx(131.0)]


async def test_a_water_heater_is_written_through_its_own_action(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    heater = "water_heater.boiler"
    calls: list[ServiceCall] = []

    async def set_temperature(call: ServiceCall) -> None:
        calls.append(call)
        hass.states.async_set(
            heater, "eco", {"temperature": call.data["temperature"], "supported_features": 1}
        )
        tank.set(CONFIRMED, call.data["temperature"])

    hass.services.async_register("water_heater", "set_temperature", set_temperature)
    hass.states.async_set(heater, "eco", {"temperature": 61.0, "supported_features": 1})
    tank.set(CONFIRMED, 61.0)
    entry = tank_entry(tank, dhw_setpoint_control=heater)
    seed(hass_storage, entry, {"pending": {**RAISED, "entity_id": heater}})
    await set_up(hass, entry)
    assert [(c.data["entity_id"], c.data["temperature"]) for c in calls] == [(heater, 55.0)]
    assert old_key(entry) not in hass_storage


@pytest.mark.parametrize(
    ("data", "version"),
    [
        ("pending", 1),
        ({"pending": {**RAISED, "original": "fifty-five"}}, 1),
        ({"pending": {**RAISED, "raised_c": None}}, 1),
        ({"pending": "number.dhw_setpoint"}, 1),
        ({"pending": RAISED}, 2),  # a store of a newer version
    ],
    ids=["text", "value_text", "value_missing", "record_text", "newer"],
)
async def test_an_old_store_that_cannot_be_read_writes_nothing(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    data: object,
    version: int,
) -> None:
    """Nothing can be put back from it: nothing is written, the log says why, and it goes."""
    entry = tank_entry(tank)
    seed(hass_storage, entry, data, version)
    tank.set_control(61.0)
    await set_up(hass, entry)
    assert tank.written == []
    assert tank.foreign == []
    assert "old heat-now store cannot be read" in caplog.text
    assert old_key(entry) not in hass_storage
    assert issue_of(hass, ISSUE, entry.entry_id) is None


async def test_an_old_store_that_owes_nothing_goes(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"runs": [T0 - 60.0], "pending": None, "ended_at": T0 - 30.0})
    await set_up(hass, entry)
    assert old_key(entry) not in hass_storage
    assert tank.written == []


async def test_an_earlier_versions_issues_are_replaced(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """The old run's own issue goes (the start finishes what it owes); one it left after a
    removal is raised again under this version's key, its value kept."""
    entry = tank_entry(tank)
    entry.add_to_hass(hass)
    names = {"entity": "dhw setpoint", "value": "55 °C"}
    for issue_id, key in (
        (f"{OLD_ISSUE}_{entry.entry_id}", OLD_ISSUE),
        (f"{OLD_REMOVAL_ISSUE}_gone", OLD_REMOVAL_ISSUE),
    ):
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=key,
            translation_placeholders=names,
        )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)
    assert issue_of(hass, OLD_ISSUE, entry.entry_id) is None
    assert issue_of(hass, OLD_REMOVAL_ISSUE, "gone") is None
    carried = issue_of(hass, REMOVAL_ISSUE, "gone")
    assert carried is not None
    assert carried.translation_key == REMOVAL_ISSUE
    assert carried.translation_placeholders == names


@pytest.mark.parametrize(
    ("tries", "fail", "written", "issue"),
    [
        (1, False, [55.0], False),
        (1, True, [55.0], True),
        (3, False, [], True),  # no write left: named only
    ],
    ids=["written", "write_fails", "tries_spent"],
)
async def test_a_removal_puts_it_back_once_or_names_the_value(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    tries: int,
    fail: bool,
    written: list[float],
    issue: bool,
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": {**RAISED, "tries": tries}})
    tank.set_control("unavailable")  # away all through the run
    await set_up(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    tank.set_control(61.0)  # back only once the entry is unloaded: the removal looks
    tank.fail = fail
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert tank.written == written
    left = issue_of(hass, REMOVAL_ISSUE, entry.entry_id)
    assert (left is not None) is issue
    if left is not None:
        assert left.translation_placeholders == {"entity": "dhw setpoint", "value": "55 °C"}
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert old_key(entry) not in hass_storage


# -- the safety paths: what cannot be judged, written, kept or stopped ---------------------------


def stored_pending(hass_storage: dict[str, Any], entry: MockConfigEntry) -> dict[str, Any]:
    pending = hass_storage[old_key(entry)]["data"]["pending"]
    assert isinstance(pending, dict)
    return pending


@pytest.mark.parametrize(
    ("entity", "state", "attributes"),
    [
        ("water_heater.boiler", "eco", {"temperature": 61.0, "supported_features": 0}),
        ("sensor.dhw_setpoint_shown", "61.0", CELSIUS),
    ],
    ids=["water_heater_without_a_target", "another_domain"],
)
async def test_an_entity_that_cannot_take_the_value_back_is_never_written(
    hass: HomeAssistant,
    freezer: Any,
    tank: Tank,
    hass_storage: dict[str, Any],
    entity: str,
    state: str,
    attributes: dict[str, Any],
) -> None:
    """The old store names a water heater that no longer takes a target temperature, or an
    entity of a kind the plugin never writes: nothing can be judged or written. Nothing is
    written; a change meanwhile does not put the repair off — it names the value 5 minutes
    after the first look; what is owed is kept."""
    hass.states.async_set(entity, state, attributes)
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": {**RAISED, "entity_id": entity}})
    await set_up(hass, entry)
    await advance(hass, freezer, 240, step=30)
    tank.set(CONFIRMED, 60.0)  # looked at again: still nothing to write through
    await settle(hass)
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    await advance(hass, freezer, ISSUE_AFTER_S - 240 + 30, step=30)
    found = issue_of(hass, ISSUE, entry.entry_id)
    assert found is not None
    assert found.translation_placeholders is not None
    assert found.translation_placeholders["value"] == "55 °C"
    assert tank.written == []
    assert tank.foreign == []
    assert stored_pending(hass_storage, entry)["entity_id"] == entity
    assert entry.runtime_data.heat_now_return.owed is not None


@pytest.mark.parametrize("taken", [True, False], ids=["shown_back", "not_shown_back"])
async def test_without_the_boilers_confirmed_setpoint_the_entity_tells(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any], taken: bool
) -> None:
    """No confirmed hot-water setpoint picked — nor the setpoint entity, which would stand in
    for it, picked since: the one write is judged by the entity the old store names — shown
    back, nothing is owed; not shown back within the 2 minutes, the repair names the value, and
    nothing more is written."""
    if not taken:

        async def record_only(call: ServiceCall) -> None:
            tank.written.append(float(call.data["value"]))  # the entity keeps its value

        hass.services.async_register("number", "set_value", record_only)
    entry = tank_entry(tank, dhw_setpoint="", dhw_setpoint_control="")
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(61.0)
    await set_up(hass, entry)
    assert Signal.DHW_SETPOINT not in entry.runtime_data.config.signals
    assert tank.written == [55.0]
    if taken:
        assert old_key(entry) not in hass_storage
        assert issue_of(hass, ISSUE, entry.entry_id) is None
        return
    await advance(hass, freezer, CONFIRM_WAIT_S + 10, step=10)
    assert issue_of(hass, ISSUE, entry.entry_id) is not None
    tank.set_control(61.2)  # still raised: looked at again, nothing written
    await settle(hass)
    assert tank.written == [55.0]
    assert stored_pending(hass_storage, entry)["written"] is True


async def test_the_boiler_confirming_within_its_two_minutes_raises_no_repair(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """The boiler confirms the value back late, within its 2 minutes — after a value on its
    way: nothing is owed, no repair, the one write only."""
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    tank.confirm = False
    await set_up(hass, entry)
    assert tank.written == [55.0]
    await advance(hass, freezer, 20, step=10)
    tank.set(CONFIRMED, 58.0)  # a value on its way: not yet back
    await settle(hass)
    assert old_key(entry) in hass_storage
    await advance(hass, freezer, 10, step=10)
    tank.set(CONFIRMED, 55.0)  # the boiler confirms within its 2 minutes
    await settle(hass)
    assert old_key(entry) not in hass_storage
    await advance(hass, freezer, CONFIRM_WAIT_S, step=10)
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert tank.written == [55.0]
    assert entry.runtime_data.heat_now_return.owed is None


async def test_a_write_cancelled_inside_the_action_is_a_failed_write(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """The entity's action cancels itself — the plugin's look is not stopped: a failed write;
    the repair names the value, and nothing is written again."""

    async def cancelled(call: ServiceCall) -> None:
        tank.written.append(float(call.data["value"]))
        raise asyncio.CancelledError

    hass.services.async_register("number", "set_value", cancelled)
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    await set_up(hass, entry)
    assert tank.written == [55.0]
    assert issue_of(hass, ISSUE, entry.entry_id) is not None
    assert stored_pending(hass_storage, entry)["written"] is True
    tank.set_control(61.2)
    await settle(hass)
    assert tank.written == [55.0]


def hanging(hass: HomeAssistant, tank: Tank) -> asyncio.Event:
    """The entity's action takes the value and never answers until ``released``."""
    released = asyncio.Event()

    async def hang(call: ServiceCall) -> None:
        tank.written.append(float(call.data["value"]))
        await released.wait()

    hass.services.async_register("number", "set_value", hang)
    return released


async def test_a_stop_during_the_one_write_is_no_failure_and_writes_nothing_again(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """The entry unloads while the one write hangs: the look stops — no failure told, no
    repair —, the write is counted; the next start writes nothing more and names the value."""
    hanging(hass, tank)
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    await set_up(hass, entry)
    returner = entry.runtime_data.heat_now_return
    task = returner._task
    assert task is not None
    assert not task.done()
    assert tank.written == [55.0]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await settle(hass)
    assert task.cancelled()
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert stored_pending(hass_storage, entry)["written"] is True
    hass.services.async_register("number", "set_value", tank._set_value)  # answers again
    assert await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)
    assert tank.written == [55.0]
    assert issue_of(hass, ISSUE, entry.entry_id) is not None
    assert tank.foreign == ["number.set_value"]


async def test_the_stop_never_raises_where_waiting_for_the_look_fails(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The stop cancels the look and waits for it; that wait failing is logged, the stop goes
    on — and the look, cancelled all the same, writes nothing more."""
    hanging(hass, tank)
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    await set_up(hass, entry)
    returner = entry.runtime_data.heat_now_return
    task = returner._task
    assert task is not None

    async def failing(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("the wait cannot be made")

    with monkeypatch.context() as patched:
        patched.setattr(return_module.asyncio, "wait", failing)
        await returner.async_stop()
    assert "could not be stopped" in caplog.text
    await settle(hass)
    assert task.cancelled()
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert tank.written == [55.0]
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert stored_pending(hass_storage, entry)["written"] is True


async def test_a_store_that_cannot_be_written_still_writes_only_once(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The one write counted in the store fails to be saved: the write goes out all the same,
    once — counted in memory; failing, the repair names the value and nothing more is written
    while the entry runs."""

    class Unwritable(Store[dict[str, Any]]):
        async def async_save(self, data: dict[str, Any]) -> None:
            raise OSError("the disk is full")

    monkeypatch.setattr(return_module, "Store", Unwritable)
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    tank.fail = True
    await set_up(hass, entry)
    assert "cannot be written before its one write" in caplog.text
    assert tank.written == [55.0]
    assert issue_of(hass, ISSUE, entry.entry_id) is not None
    tank.set_control(61.2)
    tank.set(CONFIRMED, 61.0)
    await settle(hass)
    assert tank.written == [55.0]
    assert entry.runtime_data.heat_now_return.owed is not None


async def test_a_store_that_cannot_be_removed_leaves_nothing_raised(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The setpoint is back: nothing is owed — the store that cannot be removed is logged and
    left; the next start finds it back again and writes nothing."""

    class Unremovable(Store[dict[str, Any]]):
        async def async_remove(self) -> None:
            raise OSError("the file is locked")

    monkeypatch.setattr(return_module, "Store", Unremovable)
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(55.0)
    tank.set(CONFIRMED, 55.0)
    await set_up(hass, entry)
    assert "cannot be removed" in caplog.text
    assert entry.runtime_data.heat_now_return.owed is None
    assert old_key(entry) in hass_storage
    assert await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass)
    assert tank.written == []
    assert tank.foreign == []
    assert issue_of(hass, ISSUE, entry.entry_id) is None


async def test_after_the_stop_nothing_late_writes_or_raises_a_repair(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Once stopped, what still reaches the return — a look asked for, a look begun, a change
    Home Assistant hands to every listener it held when the change came, the 5-minute timer —
    writes nothing and raises no repair; what is owed stays for the next start."""
    watched: list[Any] = []
    track = return_module.async_track_state_change_event

    def spy(hass: HomeAssistant, entity_ids: Any, action: Any) -> Any:
        watched.append(action)
        return track(hass, entity_ids, action)

    monkeypatch.setattr(return_module, "async_track_state_change_event", spy)
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control("unavailable")  # away: looked at again when it comes back
    await set_up(hass, entry)
    returner = entry.runtime_data.heat_now_return
    assert watched  # the change listener
    assert await hass.config_entries.async_unload(entry.entry_id)
    tank.set_control(61.0)  # back, still raised
    await settle(hass)
    task = returner._task
    returner._spawn()
    assert returner._task is task  # no look begun
    await returner._async_look()
    changed = Event(
        EVENT_STATE_CHANGED,
        {"entity_id": CONTROL, "old_state": None, "new_state": hass.states.get(CONTROL)},
    )
    watched[0](changed)
    returner._raise_issue_later(dt_util.utcnow())
    await settle(hass)
    assert returner._task is task
    assert tank.written == []
    assert tank.foreign == []
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert stored_pending(hass_storage, entry)["entity_id"] == CONTROL


# -- a step the look does not know: nothing is written, nothing changes -------------------------


class Other(StrEnum):
    """A step of some other set of rules: no member of ``Step``."""

    WRITE_LATER = "write_later"


class Echo(StrEnum):
    """Another set of rules whose steps are spelled like the look's ending steps: equal to
    ``Step.DONE`` and ``Step.LEFT`` as text, but not those members."""

    FINISHED = "done"
    KEPT = "left"


def answering(answer: object, calls: list[tuple[Any, ...]]) -> Callable[..., Any]:
    """Rules that give ``answer`` whatever they see, and count the looks."""

    def step(*args: Any) -> Any:
        calls.append(args)
        return answer

    return step


def warnings_of_return(caplog: Any) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == return_module.__name__ and record.levelno == logging.WARNING
    ]


def assert_warned_of(caplog: Any, step: object) -> None:
    """One warning of the return, naming the user's entity and the step it was given (its
    ``repr``); the rest of its wording is not pinned."""
    warned = warnings_of_return(caplog)
    assert len(warned) == 1
    assert CONTROL in warned[0]
    assert repr(step) in warned[0]


def assert_held(
    hass: HomeAssistant,
    tank: Tank,
    entry: MockConfigEntry,
    hass_storage: dict[str, Any],
    caplog: Any,
    pending: dict[str, Any],
) -> None:
    """Nothing written to the boiler, the record as seeded, what is owed still owed, no repair
    raised, no error logged."""
    assert tank.written == []
    assert tank.foreign == []
    assert stored_pending(hass_storage, entry) == pending
    owed = entry.runtime_data.heat_now_return.owed
    assert owed is not None
    assert owed.entity_id == CONTROL
    assert owed.written is bool(pending.get("written", False))
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert issue_of(hass, REMOVAL_ISSUE, entry.entry_id) is None
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []


async def unload_cleanly(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_storage: dict[str, Any],
    pending: dict[str, Any],
) -> None:
    assert await hass.config_entries.async_unload(entry.entry_id)
    await settle(hass)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass_storage[old_key(entry)]["data"]["pending"] == pending


# "write", "wait", "name", "done" and "left" equal a ``Step`` member but are not that member: held
# all the same — a look-alike of an ending step must not end the return.
UNKNOWN_STEPS = [
    "other",
    "",
    None,
    7,
    True,
    Other.WRITE_LATER,
    "WRITE",
    " write",
    "write",
    "wait",
    "name",
    "done",
    "left",
    Echo.FINISHED,
    Echo.KEPT,
]
UNKNOWN_IDS = [
    "text",
    "empty",
    "none",
    "number",
    "bool",
    "other_enum",
    "upper_case",
    "padded",
    "plain_write",
    "plain_wait",
    "plain_name",
    "plain_done",
    "plain_left",
    "other_enum_done",
    "other_enum_left",
]


@pytest.mark.parametrize("answer", UNKNOWN_STEPS, ids=UNKNOWN_IDS)
async def test_a_step_the_look_does_not_know_writes_nothing_and_changes_nothing(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
    answer: object,
) -> None:
    """The entity still shows the raised value and the one write is unspent, but the rules answer
    a step the look does not know: it is no write. Nothing is written, the record is not marked
    or saved, nothing is raised, what is owed stays owed, and one warning names the entity."""
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    calls: list[tuple[Any, ...]] = []
    monkeypatch.setattr(return_module.law, "step", answering(answer, calls))
    await set_up(hass, entry)
    assert len(calls) == 1  # the rules were asked, and answered
    assert_held(hass, tank, entry, hass_storage, caplog, RAISED)
    assert_warned_of(caplog, answer)
    await unload_cleanly(hass, entry, hass_storage, RAISED)


@pytest.mark.parametrize(
    ("shown", "confirmed", "step", "set_otherwise"),
    [
        (55.0, 55.0, Step.DONE, False),  # back already: nothing owed
        (48.0, 61.0, Step.LEFT, True),  # the user set another value: left as set, and said so
    ],
    ids=["done", "left"],
)
async def test_the_real_ending_steps_still_end_the_return_with_their_own_message(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
    shown: float,
    confirmed: float,
    step: Step,
    set_otherwise: bool,
) -> None:
    """The members themselves end the return: nothing written, the store and what is owed go,
    no repair. Only ``LEFT`` warns, and with its own words (set otherwise), not the hold's."""
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(shown)
    tank.set(CONFIRMED, confirmed)
    calls: list[tuple[Any, ...]] = []
    monkeypatch.setattr(return_module.law, "step", answering(step, calls))
    await set_up(hass, entry)
    assert len(calls) == 1
    assert tank.written == []
    assert tank.foreign == []
    assert old_key(entry) not in hass_storage
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert issue_of(hass, REMOVAL_ISSUE, entry.entry_id) is None
    assert entry.runtime_data.heat_now_return.owed is None
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []
    warned = warnings_of_return(caplog)
    if set_otherwise:
        assert len(warned) == 1
        assert CONTROL in warned[0]
        assert "set otherwise" in warned[0]
    else:
        assert warned == []


@pytest.mark.parametrize("away", ["unavailable", "missing"])
async def test_a_write_step_with_the_entity_away_writes_nothing_and_does_not_crash(
    hass: HomeAssistant,
    freezer: Any,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
    away: str,
) -> None:
    """The rules never give a write for an entity that is away; if they did, nothing is written
    (no crash in the look), a warning names the entity, no repair is raised in the next 5
    minutes — and once the entity is back, the real rules put the value back once."""
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    if away == "unavailable":
        tank.set_control("unavailable")
    else:
        hass.states.async_remove(CONTROL)
    tank.set(CONFIRMED, 61.0)
    calls: list[tuple[Any, ...]] = []
    with monkeypatch.context() as patched:
        patched.setattr(return_module.law, "step", answering(Step.WRITE, calls))
        await set_up(hass, entry)
        await advance(hass, freezer, ISSUE_AFTER_S + 30, step=30)
        assert calls
        assert calls[0][0] is None  # the rules were shown an entity that is away
        assert_held(hass, tank, entry, hass_storage, caplog, RAISED)
        assert_warned_of(caplog, Step.WRITE)
    # The real rules again: it comes back raised, the one write goes out.
    tank.set_control(61.0)
    await settle(hass)
    assert tank.written == [55.0]
    assert old_key(entry) not in hass_storage
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert entry.runtime_data.heat_now_return.owed is None


@pytest.mark.parametrize("change", ["entity", "confirmed"])
@pytest.mark.parametrize(
    "answer",
    ["other", None, Other.WRITE_LATER, "done", "left", Echo.FINISHED, Echo.KEPT],
    ids=[
        "text",
        "none",
        "other_enum",
        "plain_done",
        "plain_left",
        "other_enum_done",
        "other_enum_left",
    ],
)
async def test_a_step_not_known_does_not_spend_the_one_write(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
    answer: object,
    change: str,
) -> None:
    """Mixed up: after a look that held, the real rules come back and a change makes the look
    run again — the stored value is written back exactly once and the usual end follows. The
    hold used up nothing."""
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    with monkeypatch.context() as patched:
        patched.setattr(return_module.law, "step", answering(answer, []))
        await set_up(hass, entry)
        assert_held(hass, tank, entry, hass_storage, caplog, RAISED)
    # The watch stayed: a change looks again, with the rules as they now answer.
    if change == "entity":
        tank.set_control(61.2)
    else:
        tank.set(CONFIRMED, 60.8)
    await settle(hass)
    assert tank.written == [55.0]
    assert tank.foreign == ["number.set_value"]
    assert old_key(entry) not in hass_storage  # confirmed back: the store goes
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert entry.runtime_data.heat_now_return.owed is None
    # Nothing more follows a later change.
    tank.set_control(55.2)
    await settle(hass)
    assert tank.written == [55.0]


async def test_a_wait_then_a_step_not_known_holds_the_write_but_not_the_repair(
    hass: HomeAssistant,
    freezer: Any,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Mixed up: the entity is away (the real rules wait, the repair's 5 minutes start), then it
    is back and raised, but the rules answer a step not known. Nothing is written, the record
    stays; the timer the wait set is not cancelled by the hold — when it comes due the repair
    naming the value is raised, still with nothing written. Then, with the real rules back and a
    change, the one write goes out once and the usual end follows."""
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control("unavailable")
    tank.set(CONFIRMED, 61.0)
    await set_up(hass, entry)  # the real rules: wait
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    calls: list[tuple[Any, ...]] = []
    with monkeypatch.context() as patched:
        patched.setattr(return_module.law, "step", answering("other", calls))
        tank.set_control(61.0)  # back, still raised
        await settle(hass)
        assert len(calls) == 1
        assert_held(hass, tank, entry, hass_storage, caplog, RAISED)
        assert_warned_of(caplog, "other")
        await advance(hass, freezer, ISSUE_AFTER_S + 30, step=30)
        found = issue_of(hass, ISSUE, entry.entry_id)
        assert found is not None
        assert found.translation_placeholders is not None
        assert found.translation_placeholders["value"] == "55 °C"
        assert tank.written == []
        assert tank.foreign == []
        assert stored_pending(hass_storage, entry) == RAISED
        owed = entry.runtime_data.heat_now_return.owed
        assert owed is not None
        assert owed.written is False
    tank.set_control(61.2)  # the real rules again, a change: the one write
    await settle(hass)
    assert tank.written == [55.0]
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert old_key(entry) not in hass_storage
    assert entry.runtime_data.heat_now_return.owed is None


@pytest.mark.parametrize(
    "record",
    [{"written": True}, {"tries": 3}, {"written": True, "tries": 3}],
    ids=["write_spent", "old_tries_spent", "both_spent"],
)
@pytest.mark.parametrize(
    "answer",
    ["other", None, "done", "left", Echo.FINISHED, Echo.KEPT],
    ids=["text", "none", "plain_done", "plain_left", "other_enum_done", "other_enum_left"],
)
async def test_a_step_not_known_with_the_write_spent_still_writes_nothing(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
    answer: object,
    record: dict[str, Any],
) -> None:
    """The real rules would name the value in a repair here; an unknown step does neither that
    nor a write — the record is left exactly as it was."""
    pending = {**RAISED, **record}
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": pending})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    monkeypatch.setattr(return_module.law, "step", answering(answer, []))
    await set_up(hass, entry)
    assert_held(hass, tank, entry, hass_storage, caplog, pending)
    assert_warned_of(caplog, answer)
    await unload_cleanly(hass, entry, hass_storage, pending)


async def test_repeated_steps_not_known_grow_no_state(
    hass: HomeAssistant,
    freezer: Any,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Look after look, each change the watch sees: still nothing written, no repair, the record
    as seeded; every look went through the rules (the watch stays) and warned."""
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": RAISED})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    calls: list[tuple[Any, ...]] = []
    monkeypatch.setattr(return_module.law, "step", answering("other", calls))
    await set_up(hass, entry)
    looks = len(calls)
    assert looks == 1
    for value in (61.2, 60.8, 61.0, 61.3):
        tank.set_control(value)
        await settle(hass)
        tank.set(CONFIRMED, value)
        await settle(hass)
    await advance(hass, freezer, ISSUE_AFTER_S + 30, step=30)
    assert_held(hass, tank, entry, hass_storage, caplog, RAISED)
    assert len(calls) > looks  # every change was looked at: the watch stayed
    warned = warnings_of_return(caplog)
    assert len(warned) == len(calls)
    assert all(CONTROL in message and repr("other") in message for message in warned)


# -- the removal: a step the removal does not know still names the value ---------------------------


async def removed_with(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    answer: object,
    calls: list[tuple[Any, ...]],
    *,
    record: dict[str, Any] | None = None,
    away: str | None = None,
) -> MockConfigEntry:
    """Run the entry with the entity away (the real rules wait and write nothing), unload it,
    bring the entity back raised (or keep it ``away``), and remove the entry while the rules give
    ``answer`` whatever they see."""
    entry = tank_entry(tank)
    seed(hass_storage, entry, {"pending": {**RAISED, **(record or {})}})
    tank.set_control("unavailable")
    await set_up(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    if away == "missing":
        hass.states.async_remove(CONTROL)
    elif away is None:
        tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    with monkeypatch.context() as patched:
        patched.setattr(return_module.law, "step", answering(answer, calls))
        await hass.config_entries.async_remove(entry.entry_id)
        await hass.async_block_till_done()
    return entry


def assert_removal_named(
    hass: HomeAssistant,
    tank: Tank,
    entry: MockConfigEntry,
    hass_storage: dict[str, Any],
    caplog: Any,
    *,
    named_by: str = "dhw setpoint",
) -> None:
    """Nothing written, the removal's issue names the value, the entry's own issue and the old
    store are gone, the entry is removed, no error was logged. The entity is named by its
    state's name, and by its entity ID where it has no state (``named_by``)."""
    assert tank.written == []
    assert tank.foreign == []
    left = issue_of(hass, REMOVAL_ISSUE, entry.entry_id)
    assert left is not None
    assert left.translation_placeholders == {"entity": named_by, "value": "55 °C"}
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert old_key(entry) not in hass_storage
    assert hass.config_entries.async_get_entry(entry.entry_id) is None
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []


@pytest.mark.parametrize("answer", UNKNOWN_STEPS, ids=UNKNOWN_IDS)
async def test_a_removal_with_a_step_not_known_writes_nothing_and_names_the_value(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
    answer: object,
) -> None:
    """The entity still shows the raised value and the one write is unspent, but the rules answer
    a step not known — also a plain look-alike of any of the five. Nothing is written; the
    setpoint is not left raised with no word: the issue names the value to set by hand, and one
    warning names the entity and the step."""
    calls: list[tuple[Any, ...]] = []
    entry = await removed_with(hass, tank, hass_storage, monkeypatch, answer, calls)
    assert len(calls) == 1
    assert_removal_named(hass, tank, entry, hass_storage, caplog)
    assert_warned_of(caplog, answer)


@pytest.mark.parametrize("away", ["unavailable", "missing"])
async def test_a_removal_with_a_write_step_and_the_entity_away_writes_nothing_and_names_it(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
    away: str,
) -> None:
    """The rules never give a write for an entity that is away; if they did, nothing can be
    written (no crash) and the value is named."""
    calls: list[tuple[Any, ...]] = []
    entry = await removed_with(hass, tank, hass_storage, monkeypatch, Step.WRITE, calls, away=away)
    assert len(calls) == 1
    assert calls[0][0] is None  # the rules were shown an entity that is away
    # An entity with a state is named by it; one that is not there has no name, only its ID.
    named_by = CONTROL if away == "missing" else "dhw setpoint"
    assert_removal_named(hass, tank, entry, hass_storage, caplog, named_by=named_by)
    assert_warned_of(caplog, Step.WRITE)


@pytest.mark.parametrize(
    "record",
    [{"written": True}, {"tries": 3}, {"written": True, "tries": 3}],
    ids=["write_spent", "old_tries_spent", "both_spent"],
)
@pytest.mark.parametrize(
    "answer",
    ["other", None, "done", "left", Echo.FINISHED, Echo.KEPT, Other.WRITE_LATER],
    ids=[
        "text",
        "none",
        "plain_done",
        "plain_left",
        "other_enum_done",
        "other_enum_left",
        "other_enum",
    ],
)
async def test_a_removal_with_a_step_not_known_and_the_write_spent_names_the_value(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
    answer: object,
    record: dict[str, Any],
) -> None:
    calls: list[tuple[Any, ...]] = []
    entry = await removed_with(hass, tank, hass_storage, monkeypatch, answer, calls, record=record)
    assert len(calls) == 1
    assert_removal_named(hass, tank, entry, hass_storage, caplog)
    assert_warned_of(caplog, answer)


@pytest.mark.parametrize(
    ("step", "written", "named"),
    [
        (Step.DONE, [], False),
        (Step.LEFT, [], False),
        (Step.WRITE, [55.0], False),
        (Step.WAIT, [], True),
        (Step.NAME, [], True),
    ],
    ids=["done", "left", "write", "wait", "name"],
)
async def test_a_removal_with_the_real_steps_is_as_it_was(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
    step: Step,
    written: list[float],
    named: bool,
) -> None:
    """The members themselves: DONE and LEFT end it with no write and no issue; WRITE puts the
    value back once, no issue where it goes through; WAIT and NAME name the value."""
    calls: list[tuple[Any, ...]] = []
    entry = await removed_with(hass, tank, hass_storage, monkeypatch, step, calls)
    assert len(calls) == 1
    assert tank.written == written
    assert tank.foreign == (["number.set_value"] if written else [])
    left = issue_of(hass, REMOVAL_ISSUE, entry.entry_id)
    assert (left is not None) is named
    if left is not None:
        assert left.translation_placeholders == {"entity": "dhw setpoint", "value": "55 °C"}
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert old_key(entry) not in hass_storage
    assert hass.config_entries.async_get_entry(entry.entry_id) is None
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []
    # The members are no step "not known": no warning of the "not known" kind, and none for a
    # write that went through.
    assert warnings_of_return(caplog) == []


async def test_a_removal_with_a_write_that_fails_names_the_value(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``Step.WRITE`` with the entity there: the one write is tried; where it fails the issue
    names the value."""
    tank.fail = True
    calls: list[tuple[Any, ...]] = []
    entry = await removed_with(hass, tank, hass_storage, monkeypatch, Step.WRITE, calls)
    assert len(calls) == 1
    assert tank.written == [55.0]
    assert tank.foreign == ["number.set_value"]  # tried once, through the entity's own action
    left = issue_of(hass, REMOVAL_ISSUE, entry.entry_id)
    assert left is not None
    assert left.translation_placeholders == {"entity": "dhw setpoint", "value": "55 °C"}
    assert issue_of(hass, ISSUE, entry.entry_id) is None
    assert old_key(entry) not in hass_storage
    assert hass.config_entries.async_get_entry(entry.entry_id) is None
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []
    # The failed write is told once, as a failed write: the step was known, so it is not the
    # warning of a step not known (which names the step it was given).
    warned = warnings_of_return(caplog)
    assert len(warned) == 1
    assert repr(Step.WRITE) not in warned[0]


# -- minor version 33 ---------------------------------------------------------------------------


async def _migrated(hass: HomeAssistant, tank: Tank, signals: object) -> MockConfigEntry:
    base = tank_entry(tank)
    options = {**base.options, "signals": signals}
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, version=1, minor_version=32
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)
    return entry


async def test_the_removed_fields_option_goes_from_the_signals(
    hass: HomeAssistant, tank: Tank
) -> None:
    signals = {**tank_entry(tank).options["signals"], "dhw_heat_now": "script.heat_water"}
    entry = await _migrated(hass, tank, signals)
    assert entry.minor_version == 35
    assert "dhw_heat_now" not in entry.options["signals"]
    assert entry.options["signals"] == {k: v for k, v in signals.items() if k != "dhw_heat_now"}
    assert tank.written == []
    assert tank.foreign == []


async def test_signals_without_the_option_stay_as_they_are(hass: HomeAssistant, tank: Tank) -> None:
    signals = dict(tank_entry(tank).options["signals"])
    entry = await _migrated(hass, tank, signals)
    assert entry.minor_version == 35
    assert entry.options["signals"] == signals


async def test_signals_of_another_shape_are_left_for_the_reader(
    hass: HomeAssistant, tank: Tank
) -> None:
    """Mixed up: a signals section that is no mapping is left as it is — the reader names it,
    and the entry does not start on it."""
    entry = await _migrated(hass, tank, ["dhw_heat_now"])
    assert entry.minor_version == 35
    assert entry.options["signals"] == ["dhw_heat_now"]
    assert tank.written == []
