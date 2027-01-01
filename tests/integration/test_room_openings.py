"""W61.2: the rooms' openings for the valve guard, read from the devices VT names
(``VThermLink.openings``, ``plan-w61-enough-flow.md``: facts 5, 13a, 17, 18, R1, R2, R6, "Which
openings count"), and VT's activation delay kept while VT reloads (R2's "T comes from VT").

Written from the plan and the contract (``research/2026-12-31-plan-w61/contract-wave1.md``,
section C), not from the code: one entry for each device a room names, a valve by its own state
over its ``max`` in percent points, a relay by its own state ("inverted" respected), an opening
that cannot be read ``None`` — never 0, never a guess —; VT's closed position; what the room's
devices can add up to; the devices kept by their own state while VT holds no thermostat for the
room. The zone's W62 reading (``ZoneState.water_path``) is tested in ``test_vtherm_link.py`` and
stays as it is. Nothing here may raise, whatever VT's settings or the devices' states say.
"""

from __future__ import annotations

import math
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.vtherm_smart_boiler.core.valve_guard import Opening
from custom_components.vtherm_smart_boiler.vtherm_link import (
    VThermLink,
    register_thermostat,
    unregister_thermostat,
    vt_activation_delay,
    vt_delay_last_told,
)

from .harness import FakeVtThermostat, FakeZones, vt_central_settings

KINDS = ["over_valve", "over_climate_valve"]
NAN = float("nan")


def room_of(link: VThermLink, room_id: str) -> Any:
    """The one entry ``openings`` gives for a room asked by its ID."""
    found = [room for room in link.openings([room_id]) if room.room_id == room_id]
    assert len(found) == 1, found
    return found[0]


def percents(room: Any) -> dict[str, float | None]:
    """A room's valve readings by device."""
    return {opening.device_id: opening.percent for opening in room.openings}


def relays(room: Any) -> dict[str, bool | None]:
    """A room's relay readings by device."""
    return {opening.device_id: opening.on for opening in room.openings}


def not_told(room: Any) -> None:
    """A room that cannot tell an opening at all."""
    assert room.tells is False
    assert room.openings == ()
    assert room.reach is None
    assert room.reach_unread is False


def lone_percent(room: Any) -> float | None:
    (opening,) = room.openings
    return opening.percent


# --- A valve's reading ------------------------------------------------------------------------


@pytest.mark.parametrize("kind", KINDS)
async def test_a_valve_reads_as_its_opening_in_percent_points(
    hass: HomeAssistant, zones: FakeZones, kind: str
) -> None:
    """A valve's own state over its ``max``, in percent points (0 to 100), one entry for the
    device with VT's closed position at 0 where VT's settings say none, the way VT is told."""
    living = zones.add("living", hvac_action="heating")
    (valve,) = zones.give_valves("living", 40, kind=kind)
    room = room_of(VThermLink(hass), living)
    assert room.room_id == living
    assert room.tells is True
    (opening,) = room.openings
    assert isinstance(opening, Opening)
    assert opening.device_id == valve
    assert opening.relay is False
    assert opening.percent == pytest.approx(40.0)
    assert opening.shut_at == 0.0
    assert opening.held is False
    assert room.regulated is (kind == "over_climate_valve")
    assert room.reach == pytest.approx(100.0)
    assert room.reach_unread is False


@pytest.mark.parametrize("kind", KINDS)
async def test_every_valve_of_a_room_has_an_entry_and_none_is_the_widest(
    hass: HomeAssistant, zones: FakeZones, kind: str
) -> None:
    """R1: one entry for each device — two valves at 20 % are two entries (the guard adds
    them), not the widest; a closed one stays an entry."""
    living = zones.add("living", hvac_action="heating")
    valves = zones.give_valves("living", [20, 30, 0], kind=kind)
    room = room_of(VThermLink(hass), living)
    assert sorted(opening.device_id for opening in room.openings) == sorted(valves)
    assert percents(room) == {
        valves[0]: pytest.approx(20.0),
        valves[1]: pytest.approx(30.0),
        valves[2]: pytest.approx(0.0),
    }


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize(
    ("state", "maximum", "expected"),
    [
        ("50", 100, 50.0),
        ("50", 200, 25.0),
        ("100", 200, 50.0),
        ("5", 10, 50.0),
        ("0", 100, 0.0),
        ("40", None, 40.0),  # no ``max``: 100
        ("40", "abc", 40.0),  # a max that is no number: 100
        ("40", 0, 40.0),  # not above 0: 100
        ("40", -10, 40.0),
        ("40", NAN, 40.0),
        ("40", float("inf"), 40.0),
        ("40", True, 40.0),  # a bool is no max
        ("40", "50", 80.0),  # a max given as text counts as the number
        ("12.5", 100, 12.5),
    ],
)
async def test_a_valves_state_is_read_over_its_max_attribute(
    hass: HomeAssistant,
    zones: FakeZones,
    kind: str,
    state: str,
    maximum: object,
    expected: float,
) -> None:
    """The valve's ``max`` is the scale (W62's rule); a ``max`` missing, of 0, negative, NaN, no
    number or a bool leaves the 100 — never an error."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", state, kind=kind, maximum=maximum)
    assert lone_percent(room_of(VThermLink(hass), living)) == pytest.approx(expected)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize(
    ("state", "maximum"),
    [
        ("unavailable", 100),
        ("unknown", 100),
        ("", 100),
        ("abc", 100),
        ("open", 100),
        ("on", 100),
        ("12 %", 100),
        ("nan", 100),
        ("inf", 100),
        ("-inf", 100),
        ("-1", 100),  # below 0
        ("-0.5", 100),
        ("101", 100),  # above its maximum
        ("100.1", 100),
        ("60", 50),  # above a maximum of its own
    ],
)
async def test_a_valve_that_cannot_be_read_has_no_opening_never_0(
    hass: HomeAssistant, zones: FakeZones, kind: str, state: str, maximum: object
) -> None:
    """Negative (wrong): unavailable, unknown, a text, NaN, infinity, below 0, above its maximum:
    ``None`` — R4 counts it 0 in the sum, but the link never says 0 for what it could not read —,
    and the room still tells by its kind."""
    living = zones.add("living", hvac_action="heating")
    (valve,) = zones.give_valves("living", state, kind=kind, maximum=maximum)
    room = room_of(VThermLink(hass), living)
    assert room.tells is True
    assert percents(room) == {valve: None}


@pytest.mark.parametrize("kind", KINDS)
async def test_a_valve_with_no_state_is_not_read_until_it_has_one(
    hass: HomeAssistant, zones: FakeZones, kind: str
) -> None:
    """Negative (missing): removed or not set up yet, it is an entry with no opening; read again
    at each call, with no cache, it follows the entity up and down."""
    living = zones.add("living", hvac_action="heating")
    (valve,) = zones.give_valves("living", None, kind=kind)
    link = VThermLink(hass)
    assert percents(room_of(link, living)) == {valve: None}
    zones.set_valve("living", 30)
    assert percents(room_of(link, living)) == {valve: pytest.approx(30.0)}
    zones.set_valve("living", "unavailable")
    assert percents(room_of(link, living)) == {valve: None}
    zones.set_valve("living", 0)
    assert percents(room_of(link, living)) == {valve: pytest.approx(0.0)}
    zones.set_valve("living", None)
    assert percents(room_of(link, living)) == {valve: None}


@pytest.mark.parametrize("kind", KINDS)
async def test_a_lost_valve_beside_a_known_one_keeps_its_own_entry(
    hass: HomeAssistant, zones: FakeZones, kind: str
) -> None:
    """Mixed: one valve lost beside an open one — W62's "widest" rule is not applied here: each
    device says what it reads, the lost one ``None`` (R4 counts it 0 in the sum, a lock needs to
    know which one is lost)."""
    living = zones.add("living", hvac_action="heating")
    valves = zones.give_valves("living", [30, "unavailable", "101"], kind=kind)
    assert percents(room_of(VThermLink(hass), living)) == {
        valves[0]: pytest.approx(30.0),
        valves[1]: None,
        valves[2]: None,
    }


async def test_the_same_valve_twice_in_a_rooms_list_reads_the_same(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Mixed-up (duplicated): an entity listed twice is the same device — every entry it has
    reads the same, and no other device appears. (Whether it is one entry or two is not fixed;
    the guard counts a device once.)"""
    living = zones.add("living", hvac_action="heating")
    (valve,) = zones.give_valves("living", 30)
    zones.configure("living", underlying_entity_ids=[valve, valve])
    room = room_of(VThermLink(hass), living)
    assert room.openings
    assert {opening.device_id for opening in room.openings} == {valve}
    assert all(opening.percent == pytest.approx(30.0) for opening in room.openings)


async def test_a_valve_two_rooms_name_is_in_both_rooms_with_one_reading(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Mixed-up (duplicated across rooms): each room lists the device and both read it alike;
    the guard counts it once (``follow_guard``)."""
    living = zones.add("living", hvac_action="heating")
    hall = zones.add("hall", hvac_action="heating")
    (valve,) = zones.give_valves("living", 45)
    zones.give_valves("hall", 45)
    zones.configure("hall", underlying_entity_ids=[valve])
    link = VThermLink(hass)
    assert percents(room_of(link, living)) == {valve: pytest.approx(45.0)}
    assert percents(room_of(link, hall)) == {valve: pytest.approx(45.0)}


async def test_an_over_valve_that_names_a_relay_entity_reads_no_opening(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Mixed-up (swapped): a switch among an ``over_valve``'s devices is no opening — "on" is
    no number: the device is an entry whose opening cannot be read."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 0)
    zones.configure("living", underlying_entity_ids=["switch.fake_living_relay"])
    zones.hass.states.async_set("switch.fake_living_relay", "on")
    room = room_of(VThermLink(hass), living)
    assert percents(room) == {"switch.fake_living_relay": None}


async def test_an_over_climate_valve_reads_its_opening_entities_not_the_closing_nor_the_head(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Mixed-up (swapped): VT's settings name the opening entities, the closing ones and the
    climate head together; only the opening entities are devices."""
    living = zones.add("living", hvac_action="heating")
    (opening,) = zones.give_valves("living", 35, kind="over_climate_valve")
    hass.states.async_set("number.fake_living_closing", "65", {"min": 0, "max": 100})
    hass.states.async_set("climate.fake_living_head", "heat")
    zones.configure(
        "living",
        closing_degree_entity_ids=["number.fake_living_closing"],
        underlying_entity_ids=["climate.fake_living_head"],
    )
    link = VThermLink(hass)
    assert percents(room_of(link, living)) == {opening: pytest.approx(35.0)}
    # The two lists swapped: what the opening list names is what is read.
    zones.configure(
        "living",
        opening_degree_entity_ids=["number.fake_living_closing"],
        closing_degree_entity_ids=[opening],
    )
    assert percents(room_of(link, living)) == {"number.fake_living_closing": pytest.approx(65.0)}


async def test_the_valve_list_of_the_other_kind_is_not_read(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Mixed-up (contradictory): an ``over_valve`` that also carries opening-degree entities
    reads its own list; an ``over_climate`` whose ``underlying_entity_ids`` name a number reads
    its opening-degree list."""
    living = zones.add("living", hvac_action="heating")
    (valve,) = zones.give_valves("living", 20)
    hass.states.async_set("number.fake_stale", "90", {"max": 100})
    zones.configure("living", opening_degree_entity_ids=["number.fake_stale"])
    link = VThermLink(hass)
    assert percents(room_of(link, living)) == {valve: pytest.approx(20.0)}
    (opening,) = zones.give_valves("living", 60, kind="over_climate_valve")
    hass.states.async_set("number.fake_other", "10", {"max": 100})
    zones.configure("living", underlying_entity_ids=["number.fake_other"])
    assert percents(room_of(link, living)) == {opening: pytest.approx(60.0)}


# --- VT's closed position ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("closing", "shut_at"),
    [
        (100, 0.0),  # VT's normal: closed is 0
        (90, 10.0),
        (50, 50.0),
        (0, 100.0),  # VT's closed valve is at 100: the valve never counts as open
        (99.5, 0.5),
        (90.5, 9.5),
        (None, 0.0),  # missing: as 100
        ("90", 0.0),  # a text is no number
        ("abc", 0.0),
        ("", 0.0),
        (NAN, 0.0),
        (float("inf"), 0.0),
        (float("-inf"), 0.0),
        (-1, 0.0),  # below 0
        (-0.5, 0.0),
        (101, 0.0),  # above 100
        (100.5, 0.0),
        (True, 0.0),  # a bool is no number
        (False, 0.0),
        ([90], 0.0),
        ({"a": 90}, 0.0),
    ],
)
@pytest.mark.parametrize("kind", KINDS)
async def test_vts_closed_position_is_100_minus_its_maximum_closing_degree(
    hass: HomeAssistant, zones: FakeZones, kind: str, closing: object, shut_at: float
) -> None:
    """Fact 18, "Small openings": ``shut_at`` is 100 − ``max_closing_degree`` for a valve room —
    an ``over_valve`` too (contract, changes after the first reports, 3; VT 13.0.2
    ``thermostat_valve.py``) — where that is a whole or real number from 0 to 100, not a bool;
    missing, a text, NaN, below 0, above 100, a bool: as 100, so ``shut_at`` 0. 0 makes it 100
    (the valve never counts, as in VT)."""
    living = zones.add("living", hvac_action="heating")
    (valve,) = zones.give_valves("living", [10], kind=kind)
    zones.configure("living", max_closing_degree=closing)
    room = room_of(VThermLink(hass), living)
    (opening,) = room.openings
    assert opening.device_id == valve
    assert opening.percent == pytest.approx(10.0)  # the reading itself is not touched
    assert opening.shut_at == pytest.approx(shut_at)


async def test_an_over_valve_has_vts_closed_position_for_each_of_its_valves(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """An ``over_valve`` has ``max_closing_degree`` in VT too: one number for all its valves."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", [10, 20])
    zones.configure("living", max_closing_degree=90)
    room = room_of(VThermLink(hass), living)
    assert [opening.shut_at for opening in room.openings] == [10.0, 10.0]
    assert room.regulated is False


# --- What a room's devices can add up to ------------------------------------------------------


@pytest.mark.parametrize("count", [1, 2, 3])
async def test_an_over_valve_without_a_largest_opening_can_add_up_to_100_for_each_valve(
    hass: HomeAssistant, zones: FakeZones, count: int
) -> None:
    """``reach``: 100 for each valve where VT's settings give no largest opening."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", [10] * count)
    room = room_of(VThermLink(hass), living)
    assert room.reach == pytest.approx(100.0 * count)
    assert room.reach_unread is False


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize(
    ("valves", "text", "reach"),
    [
        (1, "80", 80.0),
        (1, "100", 100.0),
        (1, "1", 1.0),
        (2, "80,100,90", 180.0),  # more numbers than valves: the extra ones are ignored
        (1, "80,100", 80.0),
        (2, "80,100", 180.0),
        (2, "100,100", 200.0),
        (2, "60,40", 100.0),
        (3, "50,60,70", 180.0),
        (2, "80", 180.0),  # a missing number: 100 for that valve
        (3, "50,60", 210.0),
        (1, None, 100.0),  # no setting at all: 100 for each
        (2, None, 200.0),
    ],
)
async def test_a_valve_room_can_add_up_to_its_own_largest_openings(
    hass: HomeAssistant, zones: FakeZones, kind: str, valves: int, text: str | None, reach: float
) -> None:
    """Fact 18: the largest opening for each valve is a text like ``"80,100"``, in the order of
    the valves, for an ``over_valve`` as for a regulated ``over_climate`` (contract, changes
    after the first reports, 3); a missing number counts 100; more numbers than valves are
    ignored, as VT does; an absent setting is no unreadable one."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", [10] * valves, kind=kind)
    zones.configure("living", max_opening_degrees=text)
    room = room_of(VThermLink(hass), living)
    assert room.reach == pytest.approx(reach)
    assert room.reach_unread is False


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize(
    "text",
    [
        *["x", "abc", "one,two", "80;100", "{}", "None", "80,x", "x,80", "80,abc", "0", "0,80"],
        *["-5", "150", "80,101", "101,80", "nan", "inf", "-inf", "80,nan", "80,0", "80,-1"],
    ],
)
async def test_a_largest_opening_that_cannot_be_read_or_is_out_of_range_makes_the_list_unread(
    hass: HomeAssistant, zones: FakeZones, kind: str, text: str
) -> None:
    """Negative (wrong, range): one bad number, or one outside 1 to 100, makes the whole text
    unread — each valve counts 100, ``reach_unread`` is set, the form names it (contract,
    changes after the first reports, 4). Never a part of it kept: "80,x" is 200, not 180."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", [10, 10], kind=kind)
    zones.configure("living", max_opening_degrees=text)
    room = room_of(VThermLink(hass), living)
    assert room.reach == pytest.approx(200.0)
    assert room.reach_unread is True


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize(
    "setting", ["", " ", ",", "80,", ",80", 80, 80.0, True, False, [], ["80"], {"a": 80}]
)
async def test_an_odd_largest_opening_never_breaks_the_reach(
    hass: HomeAssistant, zones: FakeZones, kind: str, setting: object
) -> None:
    """Negative, where the plan leaves the reading open (an empty text, an empty item, a number,
    a bool or a list instead of a text): no error, and the reach never below 0 nor above 100 for
    each valve."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", [10, 10], kind=kind)
    zones.configure("living", max_opening_degrees=setting)
    room = room_of(VThermLink(hass), living)
    assert room.tells is True
    assert room.reach is not None
    assert 0.0 <= room.reach <= 200.0
    assert isinstance(room.reach_unread, bool)


@pytest.mark.parametrize("count", [1, 2, 3])
async def test_a_relay_can_add_up_to_100_each(
    hass: HomeAssistant, zones: FakeZones, count: int
) -> None:
    """``reach``: a relay 100 — VT's ``max_opening_degrees`` is no part of a relay room."""
    living = zones.add("living", hvac_action="heating")
    zones.give_relays("living", ["off"] * count)
    zones.configure("living", max_opening_degrees="10,10,10")
    room = room_of(VThermLink(hass), living)
    assert room.reach == pytest.approx(100.0 * count)
    assert room.reach_unread is False
    assert room.regulated is False


# --- Relays -----------------------------------------------------------------------------------


@pytest.mark.parametrize("domain", ["switch", "input_boolean"])
@pytest.mark.parametrize(
    ("state", "inverted", "on"),
    [
        ("on", False, True),
        ("off", False, False),
        ("on", True, False),  # inverted: "on" is the relay's rest
        ("off", True, True),
        ("unavailable", False, None),
        ("unknown", False, None),
        ("unavailable", True, None),
        ("unknown", True, None),
        ("ON", False, None),  # anything but "on" and "off"
        ("true", False, None),
        ("1", False, None),
        ("open", False, None),
        ("", False, None),
        ("ON", True, None),
        ("true", True, None),
        (None, False, None),  # no state at all
        (None, True, None),
    ],
)
async def test_a_relay_is_read_by_its_own_state_inverted_where_vt_inverts(
    hass: HomeAssistant,
    zones: FakeZones,
    domain: str,
    state: str | None,
    inverted: bool,
    on: bool | None,
) -> None:
    """R2: "on" is on, "off" is off — the other way where VT's ``inverse_switch_command`` is set;
    anything else (unavailable, unknown, a text, no state) is ``None``, never off."""
    living = zones.add("living", hvac_action="heating")
    (relay,) = zones.give_relays("living", [state], inverted=inverted, domain=domain)
    room = room_of(VThermLink(hass), living)
    assert room.tells is True
    (opening,) = room.openings
    assert isinstance(opening, Opening)
    assert opening.device_id == relay
    assert opening.relay is True
    assert opening.on is on
    assert opening.held is False
    assert room.regulated is False


async def test_a_relay_that_is_on_tells_since_when_from_its_states_last_change(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """``on_since`` is the state's ``last_changed``: a new "on" starts it anew, a state written
    again with another attribute does not move it, and it is read fresh at every call."""
    living = zones.add("living", hvac_action="heating")
    (relay,) = zones.give_relays("living", ["off"])
    link = VThermLink(hass)
    assert relays(room_of(link, living)) == {relay: False}
    hass.states.async_set(relay, "on")
    since = hass.states.get(relay).last_changed.timestamp()  # type: ignore[union-attr]
    (opening,) = room_of(link, living).openings
    assert (opening.on, opening.on_since) == (True, pytest.approx(since))
    hass.states.async_set(relay, "on", {"note": "rewritten"})  # the same state: no new change
    (opening,) = room_of(link, living).openings
    assert (opening.on, opening.on_since) == (True, pytest.approx(since))
    hass.states.async_set(relay, "off")
    assert relays(room_of(link, living)) == {relay: False}
    hass.states.async_set(relay, "on")
    again = hass.states.get(relay).last_changed.timestamp()  # type: ignore[union-attr]
    (opening,) = room_of(link, living).openings
    assert (opening.on, opening.on_since) == (True, pytest.approx(again))
    assert again >= since


async def test_each_relay_of_a_room_has_its_own_entry(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """One entry for each device: two on, one off, one lost — four entries."""
    living = zones.add("living", hvac_action="heating")
    relay_ids = zones.give_relays("living", ["on", "off", "on", "unavailable"])
    assert relays(room_of(VThermLink(hass), living)) == dict(
        zip(relay_ids, [True, False, True, None], strict=True)
    )


@pytest.mark.parametrize("inverse", ["yes", "true", "False", 0, 1, None, [], {}])
async def test_a_wrong_inverse_setting_is_not_an_inverted_relay(
    hass: HomeAssistant, zones: FakeZones, inverse: object
) -> None:
    """Negative (wrong type): only a true ``inverse_switch_command`` turns a relay round; an odd
    value leaves it as it is — as W62 reads it."""
    living = zones.add("living", hvac_action="heating")
    (relay,) = zones.give_relays("living", ["on"])
    zones.configure("living", inverse_switch_command=inverse)
    link = VThermLink(hass)
    assert relays(room_of(link, living)) == {relay: True}
    hass.states.async_set(relay, "off")
    assert relays(room_of(link, living)) == {relay: False}


@pytest.mark.parametrize(
    "entities",
    [
        ["climate.fake_living_trv"],
        ["switch.fake_living_relay_0", "climate.fake_living_trv"],
        ["light.fake_living"],
        ["number.fake_living_valve"],
        ["fake_living_relay"],
    ],
)
async def test_a_relay_room_whose_devices_are_not_all_switches_cannot_tell(
    hass: HomeAssistant, zones: FakeZones, entities: list[str]
) -> None:
    """Negative (wrong, mixed up): a device that is no ``switch`` or ``input_boolean`` makes the
    room one that cannot tell — whatever its other relays read."""
    living = zones.add("living", hvac_action="heating")
    zones.give_relays("living", ["on"])
    for entity in entities:
        if "." in entity:
            hass.states.async_set(entity, "on")
    zones.configure("living", underlying_entity_ids=entities)
    not_told(room_of(VThermLink(hass), living))


# --- What cannot tell -------------------------------------------------------------------------


async def test_a_plain_over_climate_cannot_tell_an_opening(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """A radiator head's thermostat (an ``over_climate`` VT does not regulate by valve): it tells
    nothing, whatever it is called to do — ``tells`` False, no entry, no reach."""
    living = zones.add("living", hvac_action="heating", on_percent=0.6)
    zones.configure(
        "living",
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=["climate.fake_living_trv"],
    )
    hass.states.async_set("climate.fake_living_trv", "heat")
    room = room_of(VThermLink(hass), living)
    not_told(room)
    assert room.regulated is False


@pytest.mark.parametrize("mode", [None, "auto_regulation_none", "auto_regulation_slow", 7, ""])
async def test_an_over_climate_whose_valve_vt_does_not_regulate_cannot_tell(
    hass: HomeAssistant, zones: FakeZones, mode: object
) -> None:
    """The regulation is not the valve one: whatever opening entities the settings still hold,
    the room cannot tell and VT does not regulate it."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 40, kind="over_climate_valve")
    zones.configure("living", auto_regulation_mode=mode)
    room = room_of(VThermLink(hass), living)
    not_told(room)
    assert room.regulated is False


@pytest.mark.parametrize("kind", [None, "", 7, "thermostat_over_nothing", "central_configuration"])
async def test_a_thermostat_of_no_known_type_cannot_tell(
    hass: HomeAssistant, zones: FakeZones, kind: object
) -> None:
    """Negative (missing, wrong): no type, or one the plugin does not know."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 40)
    zones.configure("living", thermostat_type=kind)
    not_told(room_of(VThermLink(hass), living))


async def test_a_room_with_no_devices_at_all_cannot_tell(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """The harness's default zone: no type, no devices."""
    living = zones.add("living", hvac_action="heating", valve_open_percent=60)
    not_told(room_of(VThermLink(hass), living))


@pytest.mark.parametrize("listed", [None, [], "number.fake_living_valve_0", 7, {"a": "number.x"}])
@pytest.mark.parametrize("kind", ["over_valve", "over_climate_valve", "over_switch"])
async def test_a_room_with_no_usable_list_of_devices_cannot_tell(
    hass: HomeAssistant, zones: FakeZones, kind: str, listed: object
) -> None:
    """Negative (missing, wrong type): no list, an empty one, a text, a number or a mapping
    instead of a list of devices, for each kind of thermostat: it cannot tell — never an
    opening of 0."""
    living = zones.add("living", hvac_action="heating")
    if kind == "over_switch":
        zones.give_relays("living", ["on"])
        zones.configure("living", underlying_entity_ids=listed)
    elif kind == "over_valve":
        zones.give_valves("living", 40)
        zones.configure("living", underlying_entity_ids=listed)
    else:
        zones.give_valves("living", 40, kind="over_climate_valve")
        zones.configure("living", opening_degree_entity_ids=listed)
    not_told(room_of(VThermLink(hass), living))


@pytest.mark.parametrize("junk", ["", 7, None, ["x"], "not an entity id", "Switch.Upper"])
@pytest.mark.parametrize("kind", ["valve", "relay"])
async def test_a_list_holding_an_item_that_is_no_entity_id_cannot_tell(
    hass: HomeAssistant, zones: FakeZones, kind: str, junk: object
) -> None:
    """Negative (wrong type): an item that is no entity ID is a device that cannot be read and
    could be the open one — the room cannot tell, whatever the device beside it reads; with
    nothing else named, likewise."""
    living = zones.add("living", hvac_action="heating")
    if kind == "valve":
        (entity,) = zones.give_valves("living", 40)
    else:
        (entity,) = zones.give_relays("living", ["on"])
    zones.configure("living", underlying_entity_ids=[junk, entity])
    not_told(room_of(VThermLink(hass), living))
    zones.configure("living", underlying_entity_ids=[junk])
    not_told(room_of(VThermLink(hass), living))


async def test_a_thermostat_vt_has_not_handed_over_gives_no_devices(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Negative (missing): a room VT has not handed over, or one never heard of, is no error and
    gives no device — so no opening that was never read."""
    late = zones.add("late", handed_over=False, hvac_action="heating")
    zones.give_valves("late", 40)
    link = VThermLink(hass)
    for room_id in (late, "climate.never_registered", ""):
        assert all(room.openings == () for room in link.openings([room_id]))
    assert all(room.openings == () for room in link.openings())


# --- Which rooms, in what shape ---------------------------------------------------------------


async def test_the_rooms_asked_for_are_the_rooms_given_and_none_is_every_room(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """``rooms=None`` is every room of ``rooms()``; a list is those only; an empty one is none."""
    living = zones.add("living", hvac_action="heating")
    bedroom = zones.add("bedroom", hvac_action="heating")
    garage = zones.add("garage", hvac_action="heating")
    zones.configure("garage", used_by_controls_central_boiler=False)  # no room of the plugin's
    valves = zones.give_valves("living", 10)
    zones.give_valves("bedroom", 20)
    zones.give_valves("garage", 30)
    link = VThermLink(hass)
    everything = link.openings()
    assert isinstance(everything, tuple)
    assert {room.room_id for room in everything} == {living, bedroom}
    assert len(everything) == 2  # each room once
    assert {room.room_id for room in link.openings([living])} == {living}
    assert {room.room_id for room in link.openings(iter([bedroom, living]))} == {living, bedroom}
    assert link.openings([]) == ()
    assert link.openings(()) == ()
    (only,) = link.openings([living])
    assert percents(only) == {valves[0]: pytest.approx(10.0)}
    assert garage not in {room.room_id for room in everything}


async def test_a_room_is_given_once_however_often_it_is_asked_for(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """Mixed-up (duplicated): the same room twice in the list."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 10)
    found = VThermLink(hass).openings([living, living])
    assert {room.room_id for room in found} == {living}
    assert len(found) >= 1


async def test_a_parent_over_other_vt_thermostats_is_not_counted_twice(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """``zone_loads`` leaves a parent out (I14.8: VT's central boiler counts its children);
    so do the openings by default: the valve its child names is in the child's entry only, even
    where the parent is ticked for the boiler and names the same valve."""
    child = zones.add("child", hvac_action="heating")
    (valve,) = zones.give_valves("child", 40)
    parent = zones.add("parent", hvac_action="heating")
    zones.give_valves("parent", 40, kind="over_climate_valve")
    zones.configure(
        "parent",
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[child],
        opening_degree_entity_ids=[valve],
        auto_regulation_mode="auto_regulation_valve",
    )
    link = VThermLink(hass)
    assert parent in link.rooms()  # ticked: a room of the boiler's, but a parent
    found = link.openings()
    assert parent not in {room.room_id for room in found}
    assert child in {room.room_id for room in found}
    holders = [room.room_id for room in found if valve in percents(room)]
    assert holders == [child]
    # Left out also where asked for by name.
    assert all(room.room_id != parent for room in link.openings([parent]))
    assert all(room.room_id != parent for room in link.openings([parent, child]))
    assert {room.room_id for room in link.openings([parent, child])} == {child}
    # An unticked parent, as VT's flow leaves it, is none either.
    zones.configure("parent", used_by_controls_central_boiler=False)
    assert parent not in {room.room_id for room in VThermLink(hass).openings()}


@pytest.mark.parametrize(
    ("cycle", "seconds"),
    [
        *[(5, 300.0), (10, 600.0), (15.0, 900.0), (0.5, 30.0), (None, None), (0, None)],
        *[(-5, None), ("10", None), ("abc", None), (True, None), (NAN, None), ([10], None)],
    ],
)
async def test_the_rooms_cycle_is_told_in_seconds_or_not_at_all(
    hass: HomeAssistant, zones: FakeZones, cycle: object, seconds: float | None
) -> None:
    """``cycle_s`` is VT's ``cycle_min`` in seconds; missing, no number, a bool, NaN, not above
    0: ``None`` — never a made-up cycle."""
    living = zones.add("living", hvac_action="heating")
    zones.give_relays("living", ["on"])
    zones.configure("living", cycle_min=cycle)
    room = room_of(VThermLink(hass), living)
    if seconds is None:
        assert room.cycle_s is None
    else:
        assert room.cycle_s == pytest.approx(seconds)


# --- VT's reload, a room leaving, new devices, wrong settings ---------------------------------


async def test_the_devices_named_last_go_on_being_read_while_vt_holds_no_thermostat(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """R6, the contract: VT reloads its thermostats — none held for the room — and the devices
    last named stay, with their closed position, reach, cycle and regulation, read by their own
    state: a valve's opening, a lost one ``None``, never the last value."""
    living = zones.add("living", hvac_action="heating")
    valves = zones.give_valves("living", [20, 35], kind="over_climate_valve")
    zones.configure("living", max_closing_degree=90, max_opening_degrees="80,60", cycle_min=5)
    link = VThermLink(hass)
    before = room_of(link, living)
    assert link.rooms() == [living]
    zones.withdraw()
    after = room_of(link, living)
    assert after.tells is True
    assert after.regulated is True
    assert after.reach == pytest.approx(140.0) == pytest.approx(before.reach)
    assert after.reach_unread is False
    assert after.cycle_s == pytest.approx(300.0)
    assert {o.device_id: o.shut_at for o in after.openings} == {
        valves[0]: pytest.approx(10.0),
        valves[1]: pytest.approx(10.0),
    }
    assert percents(after) == percents(before)
    zones.set_valve("living", 70, 0)  # read by its own state, not as last told
    zones.set_valve("living", "unavailable", 1)
    assert percents(room_of(link, living)) == {valves[0]: pytest.approx(70.0), valves[1]: None}
    zones.set_valve("living", None, 0)
    assert percents(room_of(link, living)) == {valves[0]: None, valves[1]: None}
    assert {room.room_id for room in link.openings()} == {living}


async def test_a_relay_is_read_by_its_own_state_while_vt_reloads(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """R6: a relay found on goes on reading on, with the time its state changed (``on_since``),
    while VT holds no thermostat — inverted as VT had it — and off, or lost, as its state says."""
    living = zones.add("living", hvac_action="heating")
    (relay,) = zones.give_relays("living", ["off"], inverted=True)
    link = VThermLink(hass)
    assert relays(room_of(link, living)) == {relay: True}
    assert link.rooms() == [living]
    zones.withdraw()
    assert relays(room_of(link, living)) == {relay: True}
    hass.states.async_set(relay, "on")  # inverted: off now
    assert relays(room_of(link, living)) == {relay: False}
    hass.states.async_set(relay, "off")
    since = hass.states.get(relay).last_changed.timestamp()  # type: ignore[union-attr]
    (opening,) = room_of(link, living).openings
    assert (opening.on, opening.on_since) == (True, pytest.approx(since))
    assert room_of(link, living).reach == pytest.approx(100.0)
    hass.states.async_set(relay, "unavailable")
    assert relays(room_of(link, living)) == {relay: None}
    hass.states.async_remove(relay)
    assert relays(room_of(link, living)) == {relay: None}


async def test_a_thermostat_handed_over_again_is_read_again_by_its_own_settings(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """After VT's reload the new thermostat's settings rule: its devices are read, and the
    kept ones are dropped once it names other devices — a valve no longer named adds nothing."""
    living = zones.add("living", hvac_action="heating")
    (old,) = zones.give_valves("living", 40)
    link = VThermLink(hass)
    assert percents(room_of(link, living)) == {old: pytest.approx(40.0)}
    assert link.rooms() == [living]
    zones.withdraw()
    hass.states.async_set("number.fake_new_valve", "25", {"max": 100})
    zones.configure("living", underlying_entity_ids=["number.fake_new_valve"])
    zones.hand_over()
    room = room_of(link, living)
    assert percents(room) == {"number.fake_new_valve": pytest.approx(25.0)}
    zones.withdraw()  # reloads again: the new devices are the ones kept
    assert percents(room_of(link, living)) == {"number.fake_new_valve": pytest.approx(25.0)}
    assert old not in {opening.device_id for room in link.openings() for opening in room.openings}


async def test_a_thermostat_handed_over_that_names_no_devices_keeps_none_of_the_old(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """A new thermostat of another type — one that cannot tell — is not read as the old one:
    the room cannot tell, and after another reload it still cannot."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 40)
    link = VThermLink(hass)
    assert room_of(link, living).tells is True
    assert link.rooms() == [living]
    zones.withdraw()
    zones.configure("living", thermostat_type="thermostat_over_climate", underlying_entity_ids=None)
    zones.hand_over()
    not_told(room_of(link, living))
    zones.withdraw()
    not_told(room_of(link, living))


async def test_a_room_that_leaves_the_plugins_rooms_is_forgotten(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """R6: the devices are kept for a room that stays a room; once VT's central boiler no longer
    counts it (or the room is gone), they are forgotten — and VT's reload afterwards brings
    nothing back."""
    living = zones.add("living", hvac_action="heating")
    bedroom = zones.add("bedroom", hvac_action="heating")
    zones.give_valves("living", 40)
    bedroom_valves = zones.give_valves("bedroom", 30)
    link = VThermLink(hass)
    assert {room.room_id for room in link.openings()} == {living, bedroom}
    zones.configure("living", used_by_controls_central_boiler=False)  # unticked in VT
    assert {room.room_id for room in link.openings()} == {bedroom}
    zones.withdraw()
    assert {room.room_id for room in link.openings()} == {bedroom}
    assert all(room.openings == () for room in link.openings([living]))
    assert percents(room_of(link, bedroom)) == {bedroom_valves[0]: pytest.approx(30.0)}


async def test_a_room_removed_from_home_assistant_is_forgotten_after_vts_reload(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """R6: a room whose climate entity is removed while VT holds no thermostat for it is no
    room — its devices go."""
    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 40)
    link = VThermLink(hass)
    assert link.rooms() == [living]
    assert percents(room_of(link, living))
    zones.withdraw()
    er.async_get(hass).async_remove(living)
    assert link.openings() == ()
    assert all(room.openings == () for room in link.openings([living]))


@pytest.mark.parametrize("infos", [None, [], "text", 7, ("a", 1)])
async def test_entry_infos_that_is_no_mapping_is_no_error_and_no_invented_opening(
    hass: HomeAssistant, zones: FakeZones, infos: object
) -> None:
    """Negative (wrong type): VT's ``entry_infos`` a thermostat hands over is no mapping — the
    room is no room (its tick is unread), nothing raises, no opening is made up."""
    living = zones.add("living", hvac_action="heating")
    valves = zones.give_valves("living", 40)
    link = VThermLink(hass)
    assert percents(room_of(link, living)) == {valves[0]: pytest.approx(40.0)}
    zones.stand_in.entry_infos = infos  # type: ignore[assignment]
    found = link.openings()
    assert isinstance(found, tuple)
    for room in found:
        for opening in room.openings:  # what is given is read from the device, not made up
            assert opening.percent in (None, pytest.approx(40.0))
    room = room_of(link, living)
    assert room.room_id == living


async def test_entry_infos_that_fails_is_no_error(hass: HomeAssistant, zones: FakeZones) -> None:
    """Negative (failing property): a thermostat VT hands over whose ``entry_infos`` raises —
    the room has no readable devices, nothing raises."""
    from custom_components.vtherm_smart_boiler.vtherm_link import unregister_thermostat

    living = zones.add("living", hvac_action="heating")
    zones.give_valves("living", 40)
    link = VThermLink(hass)
    assert link.rooms() == [living]
    assert room_of(link, living).tells is True

    class Broken:
        entity_id = living
        unique_id = "broken"
        name = "broken"

        @property
        def entry_infos(self) -> dict:
            raise RuntimeError("VT's property failed")

    zones.withdraw()
    broken = Broken()
    register_thermostat(hass, broken)
    found = link.openings()
    assert isinstance(found, tuple)
    for room in found:
        for opening in room.openings:
            assert opening.percent in (None, pytest.approx(40.0))
    assert isinstance(link.openings([living]), tuple)
    unregister_thermostat(hass, broken)


async def test_the_readings_are_fresh_at_each_call(hass: HomeAssistant, zones: FakeZones) -> None:
    """No cache between two calls: every change of a device shows at the next."""
    living = zones.add("living", hvac_action="heating")
    (valve,) = zones.give_valves("living", 10)
    link = VThermLink(hass)
    for value in (10, 0, 100, 50.5):
        zones.set_valve("living", value)
        assert percents(room_of(link, living)) == {valve: pytest.approx(float(value))}


# --- VT's activation delay (R2: T comes from VT) ----------------------------------------------


@pytest.mark.parametrize("delay", [0, 10, 180, 300, 310, 600, 90.5])
async def test_vts_activation_delay_is_told_as_it_stands(hass: HomeAssistant, delay: float) -> None:
    """R2, fact 13a: VT's delay in seconds as VT holds it, 0 to 600 — the plugin's 5-minute
    limit is the guard's (``opening_time_s``), not the reading's."""
    thermostat = FakeVtThermostat(
        entry_infos=vt_central_settings(central_boiler_activation_delay_sec=delay)
    )
    register_thermostat(hass, thermostat)
    assert vt_activation_delay(hass) == pytest.approx(float(delay))
    assert VThermLink(hass).activation_delay() == pytest.approx(float(delay))
    unregister_thermostat(hass, thermostat)


@pytest.mark.parametrize(
    "delay", [None, "60", "", "abc", NAN, float("inf"), -10, -0.5, True, False, [60], {"a": 1}]
)
async def test_a_delay_that_is_wrong_is_none_not_0(hass: HomeAssistant, delay: object) -> None:
    """Negative (wrong type, range): a text, NaN, infinity, below 0, a bool, a list: none told —
    never 0, which would switch VT's delay off in the guard's reckoning."""
    thermostat = FakeVtThermostat(
        entry_infos=vt_central_settings(central_boiler_activation_delay_sec=delay)
    )
    register_thermostat(hass, thermostat)
    assert vt_activation_delay(hass) is None
    assert VThermLink(hass).activation_delay() is None
    unregister_thermostat(hass, thermostat)


async def test_a_delay_that_is_missing_from_the_settings_is_none(hass: HomeAssistant) -> None:
    """Negative (missing): a thermostat whose settings hold no delay, and none at all."""
    assert vt_activation_delay(hass) is None
    settings = vt_central_settings()
    del settings["central_boiler_activation_delay_sec"]
    thermostat = FakeVtThermostat(entry_infos=settings)
    register_thermostat(hass, thermostat)
    assert vt_activation_delay(hass) is None
    unregister_thermostat(hass, thermostat)


@pytest.mark.parametrize("delay", [0, 10, 180, 600])
async def test_the_last_delay_told_is_kept_while_vt_holds_no_thermostat(
    hass: HomeAssistant, delay: float
) -> None:
    """R2, "while VT reloads, as last told": after the thermostats are gone the last number
    told in this run stands — 0 too: VT told it, it is no "none"."""
    thermostat = FakeVtThermostat(
        entry_infos=vt_central_settings(central_boiler_activation_delay_sec=delay)
    )
    register_thermostat(hass, thermostat)
    assert vt_activation_delay(hass) == pytest.approx(float(delay))
    assert vt_delay_last_told(hass) == pytest.approx(float(delay))
    unregister_thermostat(hass, thermostat)
    assert vt_delay_last_told(hass) == pytest.approx(float(delay))
    assert VThermLink(hass).delay_last_told() == pytest.approx(float(delay))
    # W61.13: only the guard's opening time takes it; every other reader sees none.
    assert vt_activation_delay(hass) is None
    assert VThermLink(hass).activation_delay() is None


async def test_a_delay_never_told_is_none_while_vt_holds_no_thermostat(
    hass: HomeAssistant,
) -> None:
    """Nothing told in this run, nothing kept: ``None`` — the guard then uses its own field."""
    assert vt_activation_delay(hass) is None
    assert vt_delay_last_told(hass) is None
    thermostat = FakeVtThermostat(
        entry_infos=vt_central_settings(central_boiler_activation_delay_sec=None)
    )
    register_thermostat(hass, thermostat)
    assert vt_delay_last_told(hass) is None
    unregister_thermostat(hass, thermostat)
    assert vt_activation_delay(hass) is None
    assert vt_delay_last_told(hass) is None


async def test_the_newly_handed_over_delay_replaces_the_kept_one(hass: HomeAssistant) -> None:
    """VT reloads with a changed delay: the new number is told as soon as it is handed over, and
    is the one kept afterwards."""
    first = FakeVtThermostat(
        entry_infos=vt_central_settings(central_boiler_activation_delay_sec=120), unique_id="a"
    )
    register_thermostat(hass, first)
    assert vt_delay_last_told(hass) == pytest.approx(120.0)
    unregister_thermostat(hass, first)
    assert vt_delay_last_told(hass) == pytest.approx(120.0)
    second = FakeVtThermostat(
        entry_infos=vt_central_settings(central_boiler_activation_delay_sec=30), unique_id="b"
    )
    register_thermostat(hass, second)
    assert vt_delay_last_told(hass) == pytest.approx(30.0)
    assert vt_activation_delay(hass) == pytest.approx(30.0)
    unregister_thermostat(hass, second)
    assert vt_delay_last_told(hass) == pytest.approx(30.0)
    assert vt_activation_delay(hass) is None


@pytest.mark.parametrize("told", [None, "60", NAN, -10, True])
async def test_a_thermostat_handed_over_that_tells_no_delay_leaves_none_not_the_kept_one(
    hass: HomeAssistant, told: object
) -> None:
    """R2: where a thermostat is held and tells none — the user took the delay away, or VT's
    setting is wrong — the answer is ``None``, not the number told before: the field rules."""
    first = FakeVtThermostat(
        entry_infos=vt_central_settings(central_boiler_activation_delay_sec=180), unique_id="a"
    )
    register_thermostat(hass, first)
    assert vt_delay_last_told(hass) == pytest.approx(180.0)
    unregister_thermostat(hass, first)
    assert vt_delay_last_told(hass) == pytest.approx(180.0)  # VT reloading: as last told
    second = FakeVtThermostat(
        entry_infos=vt_central_settings(central_boiler_activation_delay_sec=told), unique_id="b"
    )
    register_thermostat(hass, second)
    assert vt_activation_delay(hass) is None
    assert vt_delay_last_told(hass) is None
    assert VThermLink(hass).activation_delay() is None
    assert VThermLink(hass).delay_last_told() is None
    unregister_thermostat(hass, second)
    assert vt_delay_last_told(hass) is None  # nothing told now: no earlier number stands


@pytest.mark.parametrize("infos", [None, [], "text"])
async def test_a_thermostat_whose_settings_are_no_mapping_tells_no_delay_and_no_error(
    hass: HomeAssistant, infos: object
) -> None:
    """Negative (wrong type): ``entry_infos`` that is no mapping is read as none."""
    thermostat = FakeVtThermostat(entry_infos=infos)  # type: ignore[arg-type]
    register_thermostat(hass, thermostat)
    assert vt_activation_delay(hass) is None
    unregister_thermostat(hass, thermostat)


async def test_the_delay_is_kept_through_a_reload_of_the_rooms_too(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """With the harness's rooms: VT's delay carried in every thermostat's settings is told, kept
    while the rooms are withdrawn, and the room's openings are read meanwhile."""
    living = zones.add("living", hvac_action="heating")
    (relay,) = zones.give_relays("living", ["on"])
    zones.stand_in.entry_infos = vt_central_settings(central_boiler_activation_delay_sec=180)
    link = VThermLink(hass)
    assert link.activation_delay() == pytest.approx(180.0)
    assert link.delay_last_told() == pytest.approx(180.0)
    assert link.rooms() == [living]
    assert relays(room_of(link, living)) == {relay: True}
    zones.withdraw()
    assert link.delay_last_told() == pytest.approx(180.0)
    assert link.activation_delay() is None  # every other reader: none while VT holds nothing
    assert relays(room_of(link, living)) == {relay: True}
    assert not math.isnan(link.delay_last_told() or 0.0)
