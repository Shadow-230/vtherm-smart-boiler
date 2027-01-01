"""W9 through VT's own code (``plan-w61-enough-flow.md`` R32 to R41 and the table after them): the
plugin's own feature manager is asked by VT's real ``over_climate`` thermostat that regulates a
valve, and the plugin's writer holds and closes it.

VT, its cycle, its demand and its writings are real (``valve_hook_bed``), and so are the plugin's
manager, link and writer. The valves and what control tells are the stand-ins of
``valve_writer_house``. Here every writing comes as ``number.set_value``, VT's too, so a test looks
at all that reached the valve, in order: what VT wrote and what the plugin wrote after it.

The pinned VT 13 has the same hook as VT 14, so these run on both, the plugin told that it may hold
a valve; that it may not with VT 13 has its own test, which asks VT's true version.
"""

from __future__ import annotations

import asyncio
import copy
from collections.abc import Awaitable, Callable
from datetime import timedelta
from types import SimpleNamespace
from typing import Any, cast

import pytest
from homeassistant.core import HomeAssistant
from vtherm_api.vtherm_api import VThermAPI

from custom_components.vtherm_smart_boiler import feature_manager, vtherm_link
from custom_components.vtherm_smart_boiler.config import EntryConfig
from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.valve_hold import Cause
from custom_components.vtherm_smart_boiler.valve_writer import HoldEvent

from .conftest import requires_vendor
from .harness import FakeBoiler, FakeZones
from .test_vendor import vt_central
from .valve_hook_bed import (
    CELSIUS,
    CLOSING,
    OPEN_AT_50,
    OPENING,
    ROOM,
    ROOM_SENSOR,
    SECOND_CLOSING,
    SECOND_OPENING,
    TARGET,
    Bed,
    heat,
    set_up,
    vt_has_the_valve_hook,
)
from .valve_writer_house import (
    MINUTE,
    Disk,
    House,
    Room,
    Valves,
    new_entry,
    new_writer,
    settle,
    tear_down,
    vt_may_hold,
)

pytestmark = [requires_vendor, pytest.mark.usefixtures("enable_custom_integrations")]

CLOSED = [(OPENING, 0.0), (CLOSING, 100.0)]
OPENED = [(OPENING, 78.0), (CLOSING, 22.0)]  # what VT writes at a share of 80 %
WINDOW = "binary_sensor.hook_window"


class VtHouse(House):
    """The house with VT's real thermostat for its one room."""

    def __init__(self, bed: Bed, *args: Any, second: bool) -> None:
        super().__init__(*args)
        self.bed = bed
        pairs: list[tuple[str, str | None]] = [(OPENING, CLOSING)]
        if second:
            pairs.append((SECOND_OPENING, SECOND_CLOSING))
        self.room = Room("room", ROOM, pairs)
        self.rooms["room"] = self.room

    async def demand(self, share: float) -> None:
        """The room asks VT for ``share`` percent."""
        await self.bed.demand(share)
        await settle()

    async def opened(self) -> None:
        """The boiler burns and VT has opened the valve; nothing written counts so far."""
        await self.step()
        await self.demand(50)
        assert self.valves.value(OPENING) == OPEN_AT_50
        await self.later(60)
        self.valves.ours.clear()

    async def held(self, share: float = 4) -> None:
        """The room is warm, and the plugin holds its valve: nothing reached it."""
        await self.opened()
        await self.demand(share)
        assert self.valves.written() == []
        assert self.writer.held_valves == {OPENING}
        assert self.valves.value(OPENING) == OPEN_AT_50

    async def closed_by_now(self, seconds: float = 30) -> None:
        """The valve is shut by one closing within ``seconds``, and no more is written for a quarter
        of an hour."""
        await self.later(seconds)
        assert self.valves.written() == CLOSED
        await self.later(15 * MINUTE)
        assert self.valves.written() == CLOSED
        self.nothing_left()

    def nothing_left(self) -> None:
        assert self.writer.held_valves == frozenset()
        assert self.writer.held_rooms == frozenset()
        assert self.stored() == []

    async def falls(self) -> None:
        """The plugin's run ends with nothing done; the disk and the valves stay as they are."""
        storage = copy.deepcopy(self.storage)
        self.valves.dead = True
        await self.writer.async_stop()
        await settle()
        self.valves.dead = False
        self.storage.clear()
        self.storage.update(storage)

    async def vt_unloads(self) -> None:
        entry = self.bed.thermostat_entry
        assert await self.hass.config_entries.async_unload(entry.entry_id)
        await self.hass.async_block_till_done()

    async def vt_sets_up(self) -> None:
        entry = self.bed.thermostat_entry
        assert await self.hass.config_entries.async_setup(entry.entry_id)
        await self.hass.async_block_till_done()


Make = Callable[..., Awaitable[VtHouse]]


@pytest.fixture(autouse=True)
def _a_vt_with_the_hook():
    if not vt_has_the_valve_hook():
        pytest.skip("this VT asks no feature manager before it writes a valve")
    yield
    VThermAPI.reset_vtherm_api()


@pytest.fixture
def disk(monkeypatch: pytest.MonkeyPatch) -> Disk:
    return Disk(monkeypatch)


@pytest.fixture
async def make(
    hass: HomeAssistant,
    freezer: Any,
    hass_storage: dict[str, Any],
    disk: Disk,
    monkeypatch: pytest.MonkeyPatch,
):
    """Makes the house: the plugin first, as its factory must be there when VT starts a room, then
    VT. ``may_hold=False``: the plugin asks VT's true version."""
    made: list[VtHouse] = []

    async def build(*, may_hold: bool = True, **changes: Any) -> VtHouse:
        if may_hold:
            vt_may_hold(monkeypatch)
        boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
        boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
        entry = new_entry()
        entry.add_to_hass(hass)
        config = EntryConfig.from_options(entry.options, strict_control=False)
        coordinator = SmartBoilerCoordinator(hass, entry, config)
        events: list[HoldEvent] = []
        writer = new_writer(hass, coordinator, events)
        await writer.async_load()
        writer.start()
        feature_manager.async_attach(hass, coordinator)
        freezer.tick(timedelta(seconds=MINUTE))  # a room counts once measured after the start
        bed = await set_up(hass, freezer, **changes)
        valves = Valves(hass)  # from here on in the place of the bed's own
        zones = cast(FakeZones, SimpleNamespace(managers={}))  # VT's rooms are its own
        house = VtHouse(
            bed,
            hass,
            freezer,
            zones,
            valves,
            hass_storage,
            coordinator,
            writer,
            events,
            second=bool(changes.get("second")),
        )
        coordinator.control = house.control  # type: ignore[assignment]
        made.append(house)
        return house

    yield build
    disk.full, disk.delay = False, 0.0
    for house in made:
        await tear_down(house)


# --- held, and closed by the plugin -------------------------------------------------------------


async def test_the_last_room_is_held_and_closed_by_the_plugin_once_the_pump_stands(
    make: Make,
) -> None:
    """The last room is warm while the boiler burns: VT leaves its valve to the plugin and writes
    nothing. The burn ends, the pump runs on for 3 minutes against an open valve; a minute after
    it stopped the plugin closes the valve, once, and VT never touches it."""
    house = await make()
    await house.held()
    assert house.coordinator.link.zone(ROOM).valve_held is True
    await house.later(5 * MINUTE)
    house.boiler_stops()
    await house.later(3 * MINUTE)
    assert house.valves.written() == []
    house.pump = False
    await house.closed_by_now(80)
    assert house.causes(OPENING) == [Cause.PUMP_STOPPED]
    assert house.coordinator.link.zone(ROOM).valve_held is False


async def test_a_valve_that_may_not_close_fully_is_closed_as_far_as_vt_says(make: Make) -> None:
    """The user lets the valve close to 90 % only: the plugin closes it to 10, as VT would."""
    from custom_components.versatile_thermostat import const as vt

    house = await make(**{vt.CONF_MAX_CLOSING_DEGREE: 90})
    await house.held()
    await house.pump_stops()
    await house.later(10)
    assert house.valves.written() == [(OPENING, 10.0), (CLOSING, 90.0)]


async def test_a_valve_with_no_closing_entity_gets_its_opening_alone(make: Make) -> None:
    """A head with an opening entity only: nothing but that one is written."""
    from custom_components.versatile_thermostat import const as vt

    house = await make(**{vt.CONF_CLOSING_DEGREE_LIST: []})
    await house.held()
    await house.pump_stops()
    await house.later(10)
    assert house.valves.written() == [(OPENING, 0.0)]


async def test_a_need_that_moves_but_stays_small_leaves_the_hold_as_it_is(make: Make) -> None:
    """The warm room's need wanders under VT's threshold, and VT asks at each change: one hold, and
    nothing written."""
    house = await make()
    await house.held()
    for share in (8, 6, 0, 9):
        await house.demand(share)
        await house.later(60)
    assert house.valves.written() == []
    assert house.begun(OPENING) == 1
    assert house.causes(OPENING) == []


async def test_a_setpoint_lowered_for_the_night_is_held_too(make: Make) -> None:
    """The evening's schedule lowers the setpoint by 3 K and VT closes the valve: the room is no
    warmer than it was just wanted, so its valve stays open for the pump."""
    house = await make()
    await house.opened()
    await heat(house.hass, TARGET - 3)
    await settle()
    assert house.valves.written() == []
    assert house.writer.held_valves == {OPENING}
    await house.pump_stops()
    await house.closed_by_now(10)


async def test_while_heating_goes_on_the_valve_is_closed_before_vts_repair_would(
    make: Make,
) -> None:
    """VT's own repair is on, and the boiler goes on for longer than any hold: the plugin closes
    the valve within the time it told VT, so VT's repair never finds it open and writes nothing."""
    from custom_components.versatile_thermostat import const as vt

    house = await make(**{vt.CONF_REPAIR_INCORRECT_STATE: True})
    await house.held()
    waited = await house.until(lambda: house.valves.written() != [], 1500, step=10)
    assert 120 + 1200 - 20 <= waited <= 120 + 1200 + 30
    await house.closed_by_now(10)


# --- the room wants heat again ------------------------------------------------------------------


async def test_a_room_that_turns_cold_in_a_hold_gets_its_valve_at_once(make: Make) -> None:
    """The room cools down while its valve is held: VT opens it with its next look at the room, and
    when the pump stops the plugin leaves it alone."""
    house = await make()
    await house.held()
    await house.demand(80)
    assert house.valves.written() == OPENED
    assert house.coordinator.link.zone(ROOM).valve_held is False
    await house.pump_stops()
    await house.later(12 * MINUTE)
    assert house.valves.written() == OPENED
    house.nothing_left()


async def test_a_room_that_turns_cold_after_the_closing_gets_its_valve(make: Make) -> None:
    """The plugin has just closed the valve as the room cools down: VT opens it, and the plugin's
    reading back a minute later does not shut it again."""
    house = await make()
    await house.held()
    await house.pump_stops()
    await house.later(10)
    assert house.valves.written() == CLOSED
    await house.demand(80)
    await house.later(12 * MINUTE)
    assert house.valves.written() == CLOSED + OPENED
    assert house.valves.value(OPENING) == 78
    house.nothing_left()


async def test_a_room_that_turns_cold_while_the_valve_is_being_closed_ends_open(
    make: Make,
) -> None:
    """The valve's radio takes 3 seconds for the plugin's closing, and the room turns cold in
    between: VT's opening comes after it, and the valve stays open."""
    house = await make()
    await house.held()
    house.boiler_stops(pump=False)
    house.valves.slow = {OPENING: 3.0}
    await house.until(lambda: house.valves.written() != [], 100)
    house.hass.states.async_set(ROOM_SENSOR, str(TARGET - 0.8), CELSIUS)  # VT waits: no blocking
    await settle()
    await house.later(20, step=1)
    house.valves.slow = {}
    await house.later(12 * MINUTE)
    assert house.valves.value(OPENING) == 78
    assert house.valves.value(CLOSING) == 22
    assert house.valves.written(OPENING)[-1] == (OPENING, 78.0)
    house.nothing_left()


async def test_sleep_opens_the_valve_and_no_pump_stop_closes_it(make: Make) -> None:
    """VT's sleep opens the valve in full for the summer: the plugin lets go of it."""
    house = await make()
    await house.held()
    await house.hass.services.async_call(
        "versatile_thermostat", "set_hvac_mode_sleep", {"entity_id": ROOM}, blocking=True
    )
    await house.hass.async_block_till_done()
    await house.pump_stops()
    await house.later(12 * MINUTE)
    assert house.valves.written() == [(OPENING, 100.0), (CLOSING, 0.0)]
    house.nothing_left()


# --- what VT does not tell: the plugin has to see it ----------------------------------------------


async def test_a_room_switched_off_with_no_need_is_closed_by_the_plugin(make: Make) -> None:
    """The user switches the room off while its valve is held and its need is 0: VT neither asks
    nor writes, so the plugin closes the valve by itself, and at once."""
    house = await make()
    await house.held(0)
    await heat(house.hass, TARGET, "off")
    await house.closed_by_now()
    assert house.causes(OPENING) == [Cause.ROOM_OFF]


async def test_a_room_switched_off_with_a_need_left_is_closed_by_vt(make: Make) -> None:
    """Switched off with a small need left, VT asks and closes the valve itself: one closing, and
    the plugin has nothing to add."""
    house = await make()
    await house.held(4)
    await heat(house.hass, TARGET, "off")
    assert house.valves.written() == CLOSED
    await house.closed_by_now()


async def test_vts_stopped_closes_the_valve_and_auto_gives_it_back(make: Make) -> None:
    """The user puts VT's central mode to "Stopped" in a hold: VT writes nothing, the plugin closes
    the valve at once. Back to "Auto" and cold, VT opens it, and it stays open."""
    house = await make(central=vt_central())
    await house.held(0)

    async def central_mode(option: str) -> None:
        await house.hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": "select.central_mode", "option": option},
            blocking=True,
        )
        await house.hass.async_block_till_done()

    await central_mode("Stopped")
    await house.closed_by_now()
    await central_mode("Auto")
    await house.later(60)
    await house.demand(80)
    await house.later(12 * MINUTE)
    assert house.valves.written() == CLOSED + OPENED


@pytest.mark.parametrize("need", [0, 4])
async def test_a_window_opened_in_a_hold_closes_the_valve(make: Make, need: float) -> None:
    """A window is opened while the valve is held, whether VT asks then (a need left) or not (no
    need): the valve is shut within half a minute, by the plugin's closing and at most VT's own
    beside it, and nothing is written after."""
    from custom_components.versatile_thermostat import const as vt

    changes = {
        vt.CONF_USE_WINDOW_FEATURE: True,
        vt.CONF_WINDOW_SENSOR: WINDOW,
        vt.CONF_WINDOW_DELAY: 0,
        vt.CONF_WINDOW_OFF_DELAY: 0,
        vt.CONF_WINDOW_ACTION: vt.CONF_WINDOW_TURN_OFF,
    }
    house = await make(**changes)
    house.hass.states.async_set(WINDOW, "off")
    await house.held(need)
    house.hass.states.async_set(WINDOW, "on")
    await house.hass.async_block_till_done()
    await house.later(30)
    assert house.valves.written() in (CLOSED, CLOSED * 2)
    house.valves.ours.clear()
    house.valves.vts.clear()
    await house.later(15 * MINUTE)
    assert house.valves.written() == []
    assert house.valves.value(OPENING) == 0
    house.nothing_left()


async def test_a_thermometer_lost_in_a_hold_closes_the_valve(make: Make) -> None:
    """The room's thermometer stops answering in a hold: nobody knows how warm the room gets, and
    VT calculates nothing more. The plugin closes the valve."""
    house = await make()
    await house.held()
    house.hass.states.async_set(ROOM_SENSOR, "unavailable", CELSIUS)
    await house.hass.async_block_till_done()
    await house.closed_by_now()
    assert house.causes(OPENING) == [Cause.NOT_TRUSTED]


async def test_hot_water_in_a_hold_closes_the_valve(make: Make) -> None:
    """Somebody showers in a hold: the boiler's water goes to the tap, and the valve is shut."""
    house = await make()
    await house.held()
    house.house = {"hot_water": True}
    await house.closed_by_now()


async def test_vts_recalibration_is_vts_alone(make: Make, monkeypatch: pytest.MonkeyPatch) -> None:
    """The user has VT recalibrate the valve in a hold (fully open, then fully shut): VT leaves it
    shut, and the plugin writes nothing into it, then or later."""
    from custom_components.versatile_thermostat import thermostat_climate_valve

    async def quick(delay: float, result: Any = None) -> Any:
        await asyncio.sleep(0)
        return result

    monkeypatch.setattr(
        thermostat_climate_valve, "asyncio", SimpleNamespace(Lock=asyncio.Lock, sleep=quick)
    )
    house = await make()
    await house.held()
    await house.hass.services.async_call(
        "versatile_thermostat",
        "recalibrate_valves",
        {"entity_id": ROOM, "delay_seconds": 30},
        blocking=True,
    )
    await house.hass.async_block_till_done()
    by_vt = house.valves.written()
    assert (OPENING, 100.0) in by_vt
    assert house.valves.value(OPENING) == 0
    assert house.valves.value(CLOSING) == 100
    await house.pump_stops()
    await house.later(12 * MINUTE)
    assert house.valves.written() == by_vt
    house.nothing_left()


# --- reloads and restarts -----------------------------------------------------------------------


@pytest.mark.parametrize("need", [0, 4])
async def test_vts_reload_in_a_hold_ends_with_the_valve_shut(make: Make, need: float) -> None:
    """VT's entry is reloaded in a hold, the room warm: whoever closes it first, the valve is shut
    at once, and the new thermostat's own closing is no new hold."""
    house = await make()
    await house.held(need)
    entry = house.bed.thermostat_entry
    assert await house.hass.config_entries.async_reload(entry.entry_id)
    await house.hass.async_block_till_done()
    await house.later(30)
    assert house.valves.value(OPENING) == 0
    assert house.valves.value(CLOSING) == 100
    assert set(house.valves.written()) == set(CLOSED)
    assert house.begun(OPENING) == 1
    await house.later(12 * MINUTE)
    assert house.valves.value(OPENING) == 0
    house.nothing_left()


async def test_vts_reload_in_a_hold_with_the_room_turned_cold_ends_with_the_valve_open(
    make: Make,
) -> None:
    """As above, and the room cools down while VT is away: the new thermostat opens the valve, and
    the plugin never shuts it after that."""
    house = await make()
    await house.held()
    await house.vt_unloads()
    await house.later(20)
    assert house.valves.value(OPENING) == 0  # the room is gone: closed
    await house.bed.room_is(TARGET - 0.8)
    await house.vt_sets_up()
    await house.later(12 * MINUTE)
    assert house.valves.written()[-2:] == OPENED
    assert house.valves.value(OPENING) == 78
    house.nothing_left()


async def test_the_plugins_fall_alone_leaves_a_valve_the_next_run_closes(make: Make) -> None:
    """Only the plugin fell in a hold; VT ran on and still wants the valve shut: the next run shuts
    it by its note, though VT asks nothing."""
    house = await make()
    await house.held()
    await house.falls()
    assert house.valves.value(OPENING) == OPEN_AT_50
    await house.starts()
    await house.closed_by_now()


@pytest.mark.parametrize(
    ("need", "opening"), [(80, 78.0), (50, OPEN_AT_50)], ids=["wider", "as_it_stood"]
)
async def test_a_valve_vt_opened_while_the_plugin_was_gone_is_left_open(
    make: Make, need: float, opening: float
) -> None:
    """Only the plugin fell; before it ran again the room turned cold and VT opened the valve, also
    to exactly where it stood: the old note shuts nothing."""
    house = await make()
    await house.held()
    await house.falls()
    await house.demand(need)
    await house.starts()
    await house.later(20 * MINUTE)
    assert house.valves.written() == []
    assert house.valves.value(OPENING) == opening
    house.nothing_left()


@pytest.mark.parametrize(
    ("need", "opening"), [(0, 0.0), (4, 0.0), (50, OPEN_AT_50), (80, 78.0)], ids=str
)
async def test_after_home_assistants_crash_the_valve_is_where_vt_wants_it(
    make: Make, need: float, opening: float
) -> None:
    """Home Assistant fell in a hold and both start anew. A warm room's valve is shut within
    minutes; one that wants heat — also exactly as much as before — keeps its valve, for good."""
    house = await make()
    await house.held()
    await house.falls()
    house.valves.dead = True
    await house.vt_unloads()
    house.valves.dead = False
    assert house.valves.value(OPENING) == OPEN_AT_50
    house.hass.states.async_set(ROOM_SENSOR, str(round(TARGET - need / 100, 3)), CELSIUS)
    await house.starts()
    await house.later(20)
    await house.vt_sets_up()
    await house.later(7 * MINUTE)
    assert house.valves.value(OPENING) == opening
    assert house.valves.value(CLOSING) == 100 - opening
    await house.later(20 * MINUTE)
    assert house.valves.value(OPENING) == opening
    if opening:
        assert not [value for _, value in house.valves.written(OPENING) if value == 0]
    house.nothing_left()


async def test_the_plugins_stop_closes_the_valve_and_vt_goes_on_alone(make: Make) -> None:
    """The plugin is unloaded in a hold: it closes the valve as it goes; from then on VT opens and
    closes it as if the plugin had never been there."""
    house = await make()
    await house.held()
    await house.writer.async_stop()
    assert house.valves.written() == CLOSED
    await house.demand(80)
    assert house.valves.written() == CLOSED + OPENED
    await house.demand(4)
    assert house.valves.written() == CLOSED + OPENED + CLOSED


# --- two valves in a room -----------------------------------------------------------------------


async def test_of_a_rooms_two_valves_one_is_held(make: Make) -> None:
    """A room with two heads gets warm: VT closes the first, as the other is still open, and the
    plugin holds the second until the pump stands."""
    house = await make(second=True)
    await house.opened()
    await house.demand(4)
    assert house.valves.written() == CLOSED
    assert house.writer.held_valves == {SECOND_OPENING}
    assert house.valves.value(SECOND_OPENING) == OPEN_AT_50
    await house.pump_stops()
    await house.later(10)
    assert house.valves.written() == [*CLOSED, (SECOND_OPENING, 0.0), (SECOND_CLOSING, 100.0)]
    await house.later(12 * MINUTE)
    assert len(house.valves.ours) == 4
    house.nothing_left()


async def test_a_room_with_two_valves_that_turns_cold_gets_both(make: Make) -> None:
    """One of the two is held as the room cools down: VT opens both, and the plugin closes none."""
    house = await make(second=True)
    await house.opened()
    await house.demand(4)
    assert house.writer.held_valves == {SECOND_OPENING}
    await house.demand(80)
    await house.pump_stops()
    await house.later(12 * MINUTE)
    assert house.valves.value(OPENING) == house.valves.value(SECOND_OPENING) == 78
    assert house.valves.value(CLOSING) == house.valves.value(SECOND_CLOSING) == 22
    house.nothing_left()


# --- valves and disks that do not do their part ---------------------------------------------------


async def test_a_deaf_valve_is_told_again_until_it_closes(make: Make) -> None:
    """The head does not hear the plugin's closing, and VT, which thinks it closed, never repeats
    it: the plugin does, until the valve reads closed. Cold later, VT opens it."""
    house = await make()
    await house.held()
    house.valves.deaf = {OPENING, CLOSING}
    await house.pump_stops()
    await house.later(3 * MINUTE)
    assert house.valves.value(OPENING) == OPEN_AT_50
    assert len(house.valves.written(OPENING)) >= 3
    house.valves.deaf = set()
    await house.later(5 * MINUTE)
    assert house.valves.value(OPENING) == 0
    assert set(house.valves.written()) == set(CLOSED)
    house.nothing_left()
    await house.demand(80)
    await house.later(12 * MINUTE)
    assert house.valves.value(OPENING) == 78


async def test_a_disk_that_hangs_leaves_the_closing_to_vt_in_time(make: Make, disk: Disk) -> None:
    """The disk does not take the plugin's note: VT hears so within 3 seconds, long before it
    would give up, and closes the valve itself."""
    house = await make()
    await house.opened()
    disk.delay = 30.0
    house.hass.states.async_set(ROOM_SENSOR, str(TARGET - 0.04), CELSIUS)
    await settle()
    await house.later(3, step=0.5)
    assert house.valves.written() == CLOSED
    await house.later(40)
    disk.delay = 0.0
    await house.later(12 * MINUTE)
    assert house.valves.written() == CLOSED
    house.nothing_left()


# --- off ------------------------------------------------------------------------------------------


async def test_with_the_option_off_vt_closes_as_it_always_did(make: Make) -> None:
    """The option off: VT closes the valve in the burn, the plugin writes nothing and keeps
    nothing on the disk."""
    house = await make()
    house.house = {"on": False}
    await house.opened()
    await house.demand(4)
    assert house.valves.written() == CLOSED
    await house.pump_stops()
    await house.closed_by_now()
    assert house.events == []


async def test_only_vt_14_or_newer_lets_the_plugin_hold(make: Make) -> None:
    """VT 13 asks the plugin just the same, and with VT 13 the plugin takes nothing over, the option
    on or not: what it may do hangs on VT's true version alone."""
    house = await make(may_hold=False)
    version = vtherm_link.vt_version(house.hass)
    assert version is not None
    may = int(version.split(".")[0]) >= 14
    assert vtherm_link.vt_holds_valves(house.hass) is may
    house.house = {"on": vtherm_link.vt_holds_valves(house.hass)}
    await house.opened()
    await house.demand(4)
    assert house.valves.written() == ([] if may else CLOSED)
    assert bool(house.writer.held_valves) is may
