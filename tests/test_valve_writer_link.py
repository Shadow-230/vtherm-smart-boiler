"""W9 (``plan-w61-enough-flow.md`` R32 to R41), what lies between VT and the writer of the rooms'
valves: with which VT a valve may be held (``vt_holds_valves``), what VT's thermostat tells of its
room and its valves (``VThermLink.hold_room``), the mark of a held room and valve, and the feature
manager VT asks. The writer itself is tried in ``tests/integration/test_valve_writer.py``.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from vtherm_api.valve_write import ValveWriteDecision

from custom_components.vtherm_smart_boiler import feature_manager, vtherm_link
from custom_components.vtherm_smart_boiler.core.valve_hold import wanted_shut
from custom_components.vtherm_smart_boiler.vtherm_link import VThermLink
from tests.integration.harness import FakeZones, run_now
from tests.test_vt_boundary import COMPONENT, _functions, _own_nodes

NAN = float("nan")
VALVE, CLOSING = "number.hall_opening", "number.hall_closing"
SECOND, SECOND_CLOSING = "number.hall_opening2", "number.hall_closing2"
MISSING: Any = ...  # a setting or a member VT does not give at all


# --- with which VT --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("version", "may"),
    [
        ("14.0.0", True),
        ("14.0.0-beta1", True),
        ("14.0.0b1", True),
        ("14.1.0", True),
        ("15.0.0", True),
        ("13.1.1", False),
        ("13.0.2", False),
        ("10.6.5", False),
        ("2.14.0", False),
        (None, False),
        ("", False),
        ("abc", False),
    ],
    ids=str,
)
def test_a_valve_may_be_held_with_vt_14_or_newer_only(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, version: Any, may: bool
) -> None:
    """The user's VT is 14 or newer, a pre-release of 14 too: the plugin may hold a valve. An older
    one, or one whose version nobody can read: it may not."""
    monkeypatch.setattr(vtherm_link, "vt_version", lambda hass: version)
    assert vtherm_link.vt_holds_valves(hass) is may


def test_a_version_no_number_can_be_made_of_holds_no_valve(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """VT's version begins with more digits than can be read as a number: it is not known, so no
    valve is held, and nothing crashes."""
    monkeypatch.setattr(vtherm_link, "vt_version", lambda hass: "9" * 5000 + ".1")
    assert vtherm_link.vt_holds_valves(hass) is False


def test_without_vt_no_valve_may_be_held(hass: HomeAssistant) -> None:
    """VT is not loaded at all."""
    assert vtherm_link.vt_holds_valves(hass) is False


# --- what VT tells of a room ----------------------------------------------------------------------


@pytest.fixture
def zones(hass: HomeAssistant, freezer: Any) -> FakeZones:
    made = FakeZones(hass)
    made.follow = False
    return made


@pytest.fixture
def link(hass: HomeAssistant, freezer: Any, zones: FakeZones) -> VThermLink:
    made = VThermLink(hass)
    freezer.tick(timedelta(minutes=1))  # a room counts once measured after the plugin's start
    return made


def regulated(zones: FakeZones, key: str = "hall", **settings: Any) -> str:
    """A room whose valve VT regulates, as its settings carry it; ``MISSING`` leaves one out."""
    entity = zones.add(key)
    given = {
        "thermostat_type": "thermostat_over_climate",
        "auto_regulation_mode": "auto_regulation_valve",
        "underlying_entity_ids": ["climate.hall_head"],
        "opening_degree_entity_ids": [VALVE],
        "closing_degree_entity_ids": [CLOSING],
        "max_closing_degree": 100,
        "opening_threshold_degree": 10,
        "auto_regulation_dtemp": 3,
        "cycle_min": 5,
    } | settings
    zones.thermostats[key].settings |= {k: v for k, v in given.items() if v is not MISSING}
    zones.set(key, "heat")
    return entity


def test_a_room_as_vt_tells_it(zones: FakeZones, link: VThermLink) -> None:
    """A room in heat mode at 20.4 of 21 degrees with one valve: everything the plugin must know to
    hold it, read from its thermostat."""
    hall = regulated(zones)
    zones.set("hall", "heat", current_temperature=20.4, temperature=21.0)
    told = link.hold_room(hall)
    assert told is not None
    assert (told.heats, told.window_open, told.shed) == (True, False, False)
    assert (told.temperature, told.target) == (20.4, 21.0)
    assert told.shut_at == 0
    assert told.valves == ((VALVE, CLOSING),)
    assert set(told.thresholds) == {10.0, 3.0}
    assert told.cycle_s == 300
    assert told.started is True


def _over_valve(zones: FakeZones) -> str:
    return regulated(
        zones, thermostat_type="thermostat_over_valve", underlying_entity_ids=["number.hall"]
    )


def _over_switch(zones: FakeZones) -> str:
    return regulated(zones, thermostat_type="thermostat_over_switch")


def _plain(zones: FakeZones) -> str:
    return regulated(zones, auto_regulation_mode="auto_regulation_medium")


def _no_mode(zones: FakeZones) -> str:
    return regulated(zones, auto_regulation_mode=MISSING)


def _no_type(zones: FakeZones) -> str:
    return regulated(zones, thermostat_type=MISSING)


def _not_handed_over(zones: FakeZones) -> str:
    return zones.add("hall", handed_over=False)


def _gone(zones: FakeZones) -> str:
    hall = regulated(zones)
    zones.stop("hall")
    return hall


def _somebody_elses(zones: FakeZones) -> str:
    regulated(zones)
    return "climate.the_neighbours"


@pytest.mark.parametrize(
    "room",
    [
        _over_valve,
        _over_switch,
        _plain,
        _no_mode,
        _no_type,
        _not_handed_over,
        _gone,
        _somebody_elses,
    ],
)
def test_a_room_whose_valve_vt_does_not_regulate_is_none(
    zones: FakeZones, link: VThermLink, room: Callable[[FakeZones], str]
) -> None:
    """A thermostat over a valve, over a relay, over a climate that regulates itself, or one VT
    does not hold: nothing there the plugin could hold."""
    assert link.hold_room(room(zones)) is None


@pytest.mark.parametrize("wrong", ["", None, 5])
def test_no_room_at_all_is_none(zones: FakeZones, link: VThermLink, wrong: Any) -> None:
    """Asked for what is no room: no answer and no error."""
    regulated(zones)
    assert link.hold_room(wrong) is None


@pytest.mark.parametrize(
    ("mode", "heats"),
    [
        ("heat", True),
        ("auto", False),
        ("heat_cool", False),
        ("cool", False),
        ("off", False),
        ("sleep", False),
        ("fan_only", False),
        ("unknown", False),
        ("summer", False),
    ],
)
def test_only_the_mode_heat_heats(
    zones: FakeZones, link: VThermLink, mode: str, heats: bool
) -> None:
    """The room heats in the mode heat alone: not in one that may cool as well, nor asleep."""
    hall = regulated(zones)
    zones.set("hall", mode)
    zones.thermostats["hall"].members["vtherm_hvac_mode"] = None if mode == "unknown" else mode
    told = link.hold_room(hall)
    assert told is None or told.heats is heats
    if heats:
        assert told is not None


def test_a_mode_vt_does_not_give_is_no_heating(zones: FakeZones, link: VThermLink) -> None:
    """An older or a broken VT gives no mode: the room does not count as heating."""
    hall = regulated(zones)
    del zones.thermostats["hall"].members["vtherm_hvac_mode"]
    told = link.hold_room(hall)
    assert told is None or told.heats is False


def test_an_open_window_is_seen_by_its_sensor(
    hass: HomeAssistant, zones: FakeZones, link: VThermLink
) -> None:
    """The window's sensor reads on, before VT has acted on it."""
    hall = regulated(zones)
    hass.states.async_set(zones.thermostats["hall"].window_sensor, "on")
    assert link.hold_room(hall).window_open is True


def test_an_open_window_is_seen_by_vts_reason(zones: FakeZones, link: VThermLink) -> None:
    """VT has switched the room off for its window."""
    hall = regulated(zones)
    zones.thermostats["hall"].members["hvac_off_reason"] = "hvac_off_window_detection"
    assert link.hold_room(hall).window_open is True


async def test_an_open_window_is_seen_by_vts_own_detection(
    hass: HomeAssistant, zones: FakeZones, link: VThermLink
) -> None:
    """VT found the window open by the falling temperature, and then shut again."""
    hall = regulated(zones)
    stop = link.start(dt_util.utcnow().timestamp())
    zones.vt_event("hall", "window_auto", True)
    await hass.async_block_till_done()
    assert link.hold_room(hall).window_open is True
    zones.vt_event("hall", "window_auto", False)
    await hass.async_block_till_done()
    assert link.hold_room(hall).window_open is False
    stop()


@pytest.mark.parametrize(
    ("told", "shed"), [(True, True), (False, False), (MISSING, False), (None, False), ("on", False)]
)
def test_power_shedding_as_vt_tells_it(
    zones: FakeZones, link: VThermLink, told: Any, shed: bool
) -> None:
    """VT holds the room back to save power; not told, or told as no flag: it does not."""
    hall = regulated(zones)
    if told is not MISSING:
        zones.thermostats["hall"].members["is_overpowering_detected"] = told
    assert link.hold_room(hall).shed is shed


def test_a_thermometer_gone_gives_no_temperature(
    hass: HomeAssistant, zones: FakeZones, link: VThermLink
) -> None:
    """The room's thermometer is unavailable while VT still shows its last temperature: the plugin
    takes none."""
    hall = regulated(zones)
    hass.states.async_set(zones.thermostats["hall"].thermometer, "unavailable")
    told = link.hold_room(hall)
    assert told.temperature is None
    assert told.target == 21.0


def test_a_temperature_from_before_the_start_is_none(zones: FakeZones, link: VThermLink) -> None:
    """VT measured the room last an hour ago, before the plugin started: how warm it is now nobody
    knows."""
    hall = regulated(zones)
    zones.thermostats["hall"].measured = dt_util.utcnow() - timedelta(hours=1)
    assert link.hold_room(hall).temperature is None


@pytest.mark.parametrize("wrong", [MISSING, None, NAN, float("inf"), "20.4", True])
def test_temperatures_that_are_none_stay_unknown(
    zones: FakeZones, link: VThermLink, wrong: Any
) -> None:
    """VT gives no number for the room or its setpoint: not known, never 0 and never an error."""
    hall = regulated(zones)
    members = zones.thermostats["hall"].members
    for member in ("current_temperature", "target_temperature"):
        members.pop(member)
        if wrong is not MISSING:
            members[member] = wrong
    told = link.hold_room(hall)
    assert (told.temperature, told.target) == (None, None)


def test_a_house_in_fahrenheit_is_told_in_celsius(
    hass: HomeAssistant, zones: FakeZones, link: VThermLink
) -> None:
    """Home Assistant runs in Fahrenheit: 68 of 70 degrees are 20 of 21.1."""
    hass.config.units = US_CUSTOMARY_SYSTEM
    hall = regulated(zones)
    zones.set("hall", "heat", current_temperature=68.0, temperature=70.0)
    told = link.hold_room(hall)
    assert told.temperature == pytest.approx(20.0, abs=0.06)
    assert told.target == pytest.approx(21.1, abs=0.06)


@pytest.mark.parametrize(
    ("setting", "shut_at"),
    [
        (100, 0),
        (90, 10),
        (85.5, 14.5),
        (0, 100),
        (MISSING, 0),
        (None, 0),
        ("90", 0),
        (NAN, 0),
        (True, 0),
        (-1, 0),
        (101, 0),
    ],
    ids=str,
)
def test_where_vt_leaves_a_closed_valve(
    zones: FakeZones, link: VThermLink, setting: Any, shut_at: float
) -> None:
    """The user lets a valve close to 90 % only: closed is 10 for it. A setting that cannot be used
    means what VT takes without one: fully closed."""
    hall = regulated(zones, max_closing_degree=setting)
    assert link.hold_room(hall).shut_at == shut_at


@pytest.mark.parametrize(
    ("openings", "closings", "valves"),
    [
        ([VALVE], MISSING, {VALVE: None}),
        ([VALVE], None, {VALVE: None}),
        ([VALVE], [], {VALVE: None}),
        ([VALVE], "number.hall_closing", {VALVE: None}),
        ([VALVE, SECOND], [CLOSING, SECOND_CLOSING], {VALVE: CLOSING, SECOND: SECOND_CLOSING}),
        ([VALVE, SECOND], [CLOSING], {VALVE: CLOSING, SECOND: None}),
        ([VALVE], [CLOSING, SECOND_CLOSING], {VALVE: CLOSING}),
        ([VALVE, SECOND], [None, SECOND_CLOSING], {VALVE: None, SECOND: SECOND_CLOSING}),
        ([VALVE, SECOND], [5, SECOND_CLOSING], {VALVE: None, SECOND: SECOND_CLOSING}),
        ([VALVE, SECOND], ["", SECOND_CLOSING], {VALVE: None, SECOND: SECOND_CLOSING}),
        ([VALVE], ["no entity"], {VALVE: None}),
        ((VALVE,), (CLOSING,), {VALVE: CLOSING}),
    ],
    ids=str,
)
def test_each_opening_goes_with_its_own_closing(
    zones: FakeZones, link: VThermLink, openings: Any, closings: Any, valves: dict[str, Any]
) -> None:
    """A room's valves as the user listed them in VT: the closing entity at the same place, none
    where there is none or what stands there is no entity — never the other valve's."""
    hall = regulated(zones, opening_degree_entity_ids=openings, closing_degree_entity_ids=closings)
    told = link.hold_room(hall)
    assert dict(told.valves) == valves
    assert [valve for valve, _ in told.valves] == list(valves)


def test_a_valve_listed_twice_does_not_shift_the_closings(
    zones: FakeZones, link: VThermLink
) -> None:
    """The user listed the first valve twice: the second valve still goes with its own closing
    entity, not with the first one's."""
    hall = regulated(
        zones,
        opening_degree_entity_ids=[VALVE, VALVE, SECOND],
        closing_degree_entity_ids=[CLOSING, CLOSING, SECOND_CLOSING],
    )
    told = link.hold_room(hall)
    assert dict(told.valves) == {VALVE: CLOSING, SECOND: SECOND_CLOSING}


@pytest.mark.parametrize("wrong", [MISSING, None, [], "number.hall_opening", [5], [""], ["hall"]])
def test_a_list_of_valves_that_cannot_be_used_names_none(
    zones: FakeZones, link: VThermLink, wrong: Any
) -> None:
    """VT's list of the room's valves is missing or holds no entities: there is none to hold."""
    hall = regulated(zones, opening_degree_entity_ids=wrong)
    told = link.hold_room(hall)
    assert told is None or told.valves == ()


@pytest.mark.parametrize(
    ("threshold", "step", "larger"),
    [
        (10, 3, 10),
        (3, 10, 10),
        (10, MISSING, 10),
        (MISSING, 5, 5),
        (MISSING, MISSING, 0),
        (None, "abc", 0),
        (NAN, 5, 5),
        (True, 0, 0),
    ],
    ids=str,
)
def test_a_rooms_two_thresholds(
    zones: FakeZones, link: VThermLink, threshold: Any, step: Any, larger: float
) -> None:
    """A share under the larger of VT's two thresholds is a closed valve, one at it an open one;
    a threshold that is missing or no number counts for nothing."""
    hall = regulated(zones, opening_threshold_degree=threshold, auto_regulation_dtemp=step)
    thresholds = link.hold_room(hall).thresholds
    assert wanted_shut(0.0, thresholds, 0.0) is True
    assert wanted_shut(max(larger, 1) / 100.0, thresholds, 0.0) is False
    if larger:
        assert wanted_shut((larger - 1) / 100.0, thresholds, 0.0) is True


@pytest.mark.parametrize(
    ("minutes", "seconds"),
    [(5, 300), (0.5, 30), (MISSING, None), (None, None), ("5", None), (0, None), (-5, None)],
    ids=str,
)
def test_a_rooms_cycle(
    zones: FakeZones, link: VThermLink, minutes: Any, seconds: float | None
) -> None:
    """VT's cycle in seconds; one that is no time above 0 is not known."""
    hall = regulated(zones, cycle_min=minutes)
    assert link.hold_room(hall).cycle_s == seconds


def test_the_share_is_what_vt_told_since_it_started_the_room(
    zones: FakeZones, link: VThermLink
) -> None:
    """VT tells a room's share at each cycle. Before the first one nothing is known, and after VT's
    reload nothing of the old thermostat's share is left: it must not shut a room that wants heat,
    nor open one that does not."""
    hall = regulated(zones)
    manager = zones.managers["hall"]
    zones.stop("hall")
    zones.last.pop("hall")
    zones.hand("hall")
    assert zones.managers["hall"] is not manager
    told = link.hold_room(hall)
    assert (told.share, told.started) == (None, False)
    zones.set("hall", "heat", on_percent=None, valve_open_percent=4.0)
    told = link.hold_room(hall)
    assert (told.share, told.started) == (pytest.approx(0.04), True)
    zones.stop("hall")
    assert link.hold_room(hall) is None
    zones.last.pop("hall")
    zones.hand("hall")
    told = link.hold_room(hall)
    assert (told.share, told.started) == (None, False)


@pytest.mark.parametrize("wrong", [NAN, -0.1, 1.5, True, "0.5", None])
def test_a_share_that_is_none_changes_nothing(
    zones: FakeZones, link: VThermLink, wrong: Any
) -> None:
    """VT's power hook brings no share from 0 to 1: the last good one stays."""
    hall = regulated(zones)
    zones.power("hall", 0.5, "valve")
    command = SimpleNamespace(applied_on_percent=wrong, underlying_type="valve")
    run_now(zones.managers["hall"].async_on_underlying_power(command))
    assert link.hold_room(hall).share == 0.5


@pytest.mark.parametrize("infos", [None, "settings", [], 5])
def test_settings_that_cannot_be_read_are_no_room(
    zones: FakeZones, link: VThermLink, infos: Any
) -> None:
    """VT hands over settings of another form: no room to hold, and no error."""
    hall = regulated(zones)
    zones.stand_in.entry_infos = infos
    assert link.hold_room(hall) is None


# --- the mark of a held room and valve ------------------------------------------------------------


def test_nothing_is_marked_held_by_default(zones: FakeZones, link: VThermLink) -> None:
    """No writer, no hold: the rooms and their valves are as they always were."""
    hall = regulated(zones)
    zones.hass.states.async_set(VALVE, "44", {"min": 0, "max": 100})
    assert link.zone(hall).valve_held is False
    [room] = link.openings([hall])
    assert [(o.percent, o.held) for o in room.openings] == [(44.0, False)]


def test_a_held_room_and_its_valve_are_marked(zones: FakeZones, link: VThermLink) -> None:
    """One of the hall's two valves is held: the hall is a held room, that valve alone is a held
    valve, and the bath is neither."""
    hall = regulated(zones, opening_degree_entity_ids=[VALVE, SECOND])
    bath = regulated(zones, "bath", opening_degree_entity_ids=["number.bath_opening"])
    for valve in (VALVE, SECOND, "number.bath_opening"):
        zones.hass.states.async_set(valve, "44", {"min": 0, "max": 100})
    link.held = lambda: (frozenset({hall}), frozenset({VALVE}))
    assert link.zone(hall).valve_held is True
    assert link.zone(bath).valve_held is False
    held = {
        opening.device_id: opening.held
        for room in link.openings([hall, bath])
        for opening in room.openings
    }
    assert held == {VALVE: True, SECOND: False, "number.bath_opening": False}


def test_a_valve_noted_by_an_earlier_run_marks_no_room(zones: FakeZones, link: VThermLink) -> None:
    """A note of a run before, nobody has judged it: the valve does not count as open for the
    boiler, and the room still calls as it reads."""
    hall = regulated(zones)
    zones.hass.states.async_set(VALVE, "44", {"min": 0, "max": 100})
    link.held = lambda: (frozenset(), frozenset({VALVE}))
    assert link.zone(hall).valve_held is False
    assert [o.held for o in link.openings([hall])[0].openings] == [True]


# --- the manager VT asks --------------------------------------------------------------------------


class Writer:
    """A writer that answers what it is told to and keeps what it is asked."""

    def __init__(self, answer: Any = None, fail: Exception | None = None) -> None:
        self.answer, self.fail = answer, fail
        self.asked: list[tuple[Any, Any]] = []
        self.told: list[tuple[Any, Any]] = []
        self.gone: list[str] = []

    def _maybe_fail(self) -> None:
        if self.fail is not None:
            raise self.fail

    async def async_before_valve_write(self, thermostat: Any, request: Any) -> Any:
        self.asked.append((thermostat, request))
        self._maybe_fail()
        return self.answer

    async def async_after_valve_command(self, thermostat: Any, command: Any) -> None:
        self.told.append((thermostat, command))
        self._maybe_fail()

    def thermostat_gone(self, entity_id: str) -> None:
        self.gone.append(entity_id)
        self._maybe_fail()


HOLD = ValveWriteDecision(opening_degree=0, handled=True, settle_sec=900.0)
REQUEST, COMMAND = object(), object()


@pytest.fixture
def attach(hass: HomeAssistant):
    """Installations of the plugin, each with a writer, as the setup attaches them."""
    added: list[Any] = []

    def add(*writers: Writer) -> None:
        for number, writer in enumerate(writers):
            entry = SimpleNamespace(entry_id=f"entry_{number}")
            coordinator = SimpleNamespace(valve_writer=writer, config_entry=entry)
            feature_manager.async_attach(hass, coordinator)  # type: ignore[arg-type]
            added.append(coordinator)

    yield add
    for coordinator in added:
        feature_manager.async_detach(hass, coordinator)


def manager_of(hass: HomeAssistant, entity_id: Any = "climate.hall") -> tuple[Any, Any]:
    thermostat = SimpleNamespace(entity_id=entity_id, entry_infos={})
    return feature_manager.SmartBoilerFeatureFactory(hass).create(thermostat), thermostat


async def test_vt_finds_both_hooks_and_a_configured_manager(hass: HomeAssistant) -> None:
    """VT asks only a manager that has the hook and says it is configured."""
    manager, _ = manager_of(hass)
    assert callable(manager.async_before_valve_write)
    assert callable(manager.async_after_valve_command)
    assert manager.is_configured is True


async def test_with_no_installation_vt_is_answered_nothing(hass: HomeAssistant) -> None:
    """The plugin's entry is unloaded while VT still has its managers: VT writes as ever."""
    manager, _ = manager_of(hass)
    assert await manager.async_before_valve_write(REQUEST) is None
    assert await manager.async_after_valve_command(COMMAND) is None


async def test_the_writer_is_asked_with_the_thermostat_and_its_answer_goes_to_vt(
    hass: HomeAssistant, attach: Any
) -> None:
    """VT asks for one room: the writer learns which one from the manager, and VT gets the very
    answer it gave."""
    writer = Writer(HOLD)
    attach(writer)
    manager, thermostat = manager_of(hass)
    assert await manager.async_before_valve_write(REQUEST) is HOLD
    assert writer.asked == [(thermostat, REQUEST)]


@pytest.mark.parametrize(
    "writers",
    [
        (Writer(HOLD), Writer()),
        (Writer(), Writer(HOLD)),
        (Writer(fail=RuntimeError("broken")), Writer(HOLD)),
        (Writer(HOLD), Writer(fail=RuntimeError("broken"))),
    ],
    ids=["the_first", "the_second", "the_first_fails", "the_second_fails"],
)
async def test_of_two_installations_the_one_that_answers_is_heard(
    hass: HomeAssistant, attach: Any, writers: tuple[Writer, ...]
) -> None:
    """Two entries of the plugin, one of them holds the room's valve: its answer reaches VT,
    whatever the other one says or does."""
    attach(*writers)
    manager, _ = manager_of(hass)
    assert await manager.async_before_valve_write(REQUEST) is HOLD


async def test_an_error_in_the_writer_never_reaches_vt(hass: HomeAssistant, attach: Any) -> None:
    """Every writer fails at everything: VT is answered nothing, and is not disturbed."""
    attach(Writer(fail=RuntimeError("broken")), Writer(fail=ValueError("broken too")))
    manager, _ = manager_of(hass)
    assert await manager.async_before_valve_write(REQUEST) is None
    assert await manager.async_after_valve_command(COMMAND) is None
    assert manager.stop_listening() is None


async def test_vts_report_and_a_room_that_goes_reach_every_installation(
    hass: HomeAssistant, attach: Any
) -> None:
    """What VT wrote, and that it takes the room away, every entry hears, one that fails first or
    not; and the thermostat is forgotten."""
    writers = (Writer(fail=RuntimeError("broken")), Writer(), Writer())
    attach(*writers)
    manager, thermostat = manager_of(hass)
    await manager.async_after_valve_command(COMMAND)
    assert vtherm_link.holds_thermostats(hass) is True
    manager.stop_listening()
    for writer in writers:
        assert writer.told == [(thermostat, COMMAND)]
        assert writer.gone == ["climate.hall"]
    assert vtherm_link.holds_thermostats(hass) is False


async def test_a_thermostat_without_a_name_goes_without_an_error(
    hass: HomeAssistant, attach: Any
) -> None:
    """VT takes away a thermostat whose entity was never made: nothing breaks, and it is
    forgotten."""
    writer = Writer()
    attach(writer)
    manager, _ = manager_of(hass, None)
    assert manager.stop_listening() is None
    assert vtherm_link.holds_thermostats(hass) is False


# --- nobody else writes a room's valve ------------------------------------------------------------

_PICKED = "the boiler's setpoint the user picks, or its hand-back"
# Where the plugin calls ``set_value``, and whose entity it is there.
SET_VALUE: dict[tuple[str, str], str] = {
    ("heat_now_return.py", "async_write"): "the hot-water setpoint entity the user picked",
    ("mixing_drive.py", "<module>"): "a mixing valve's drive the user picks; no room's valve",
    ("second_drive.py", "second_services"): "the second circuit's setpoint the user picks",
    ("second_drive.py", "SecondDrive._async_set"): "the same setpoint",
    ("transport/writers.py", "writer_services"): _PICKED,
    ("transport/writers.py", "EntityWriter.write_setpoint"): _PICKED,
    ("transport/writers.py", "EntityWriter._set_value"): _PICKED,
}
WRITER = "valve_writer.py"


def _modules(*words: str) -> dict[str, ast.Module]:
    """The plugin's modules that hold one of ``words``, parsed (the others cannot matter)."""
    sources = {
        path.relative_to(COMPONENT).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(COMPONENT.rglob("*.py"))
    }
    return {
        name: ast.parse(source)
        for name, source in sources.items()
        if any(word in source for word in words)
    }


def _places(module: ast.Module, found: Callable[[ast.AST], bool]) -> set[str]:
    return {name for name, function in _functions(module) if any(map(found, _own_nodes(function)))}


def _sets_a_value(node: ast.AST) -> bool:
    return (isinstance(node, ast.Constant) and node.value == "set_value") or (
        isinstance(node, ast.Name | ast.alias)
        and getattr(node, "id", getattr(node, "name", "")).endswith("SERVICE_SET_VALUE")
    )


def test_only_the_writer_sets_a_rooms_valve() -> None:
    """A valve two modules write would be opened by one and shut by the other. Every place that
    sets a number is pinned with whose entity it sets; whoever adds one says so here."""
    places = {
        (name, place)
        for name, module in _modules("set_value", "SERVICE_SET_VALUE").items()
        if name != WRITER
        for place in _places(module, _sets_a_value)
    }
    assert places == set(SET_VALUE)


def test_only_the_writer_learns_which_valves_and_closings_a_room_has() -> None:
    """The closing entities are needed for nothing but closing a valve: only the link reads them
    from VT's settings, and only the writer asks the link for them."""
    asks, reads = set(), set()
    for name, module in _modules("hold_room", "closing_degree_entity_ids").items():
        for node in ast.walk(module):
            if isinstance(node, ast.Attribute) and node.attr == "hold_room":
                asks.add(name)
            if isinstance(node, ast.Constant) and node.value == "closing_degree_entity_ids":
                reads.add(name)
    assert asks == {WRITER}
    assert reads == {"vtherm_link.py"}


@pytest.mark.parametrize(
    "source",
    [
        'async def f(hass):\n    await hass.services.async_call("number", "set_value", {})\n',
        "from homeassistant.components.number import SERVICE_SET_VALUE\n",
        "class C:\n    async def f(self):\n        await self.call(SERVICE_SET_VALUE)\n",
    ],
)
def test_the_guard_finds_a_planted_writing(source: str) -> None:
    """The guard is no empty one."""
    assert _places(ast.parse(source), _sets_a_value)
