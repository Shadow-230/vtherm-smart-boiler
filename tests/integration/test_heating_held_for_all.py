"""The reason there is no heat, for whoever reads it (the owner, 2027-01-01).

"Heating held" is one general way to read why the plugin holds heat back: an automation or any
plugin may read it, none has to register. So it is there wherever control is set up, whatever holds
are switched on, under a unique ID that stays; and what the three sensors say while the plugin does
not control is what the user guide promises their readers (4.16).
"""

# The fixtures are imported by name: each test's parameter of that name is the fixture pytest
# hands it.
# ruff: noqa: F811
from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, async_capture_events

import custom_components.vtherm_smart_boiler.control as control_module
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .test_control import (  # the fixtures come with them
    START,
    VT_DELAY,
    FakeRelay,
    Rig,
    not_started,
    options,
    relay,  # noqa: F401
    restorable,
    rig,  # noqa: F401
    set_up,
    start_with_stored,
    without_control,
)
from .valve_guard_house import MINUTE, PATHS, House, open_house, quiet, valve_room

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

READ_BY_OTHERS = ("heating_held", "boiler_called", "no_heat")


def entity_of(rig: Rig, entry: MockConfigEntry, key: str) -> str | None:
    """The sensor as another plugin finds it: by the integration and the unique ID alone."""
    return er.async_get(rig.hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_{key}"
    )


def read(house: House) -> tuple[tuple[Any, ...], tuple[Any, ...], tuple[Any, ...]]:
    """What a reader gets: "Heating held" with its reason and ``may_start``, "Heat call" and "Gives
    no heat" with their reasons."""
    held = house.held()
    call = house.rig.state("binary_sensor", "boiler_called")
    return (
        (held.state, held.attributes.get("reason"), held.attributes.get("may_start")),
        (call.state, call.attributes.get("call_reason")),
        house.no_heat(),
    )


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize(
    "holds",
    [
        {"guard": None, "cutoff": False},
        {"guard": False, "cutoff": False},
        {"guard": False, "cutoff": True},
        {"guard": True, "cutoff": False},
        {"guard": False, "cutoff": False, "least_pause": True},
    ],
    ids=["none_stored", "all_off", "cutoff", "limit", "pause"],
)
async def test_the_reasons_can_be_read_whatever_holds_are_switched_on(
    rig: Rig, relay: FakeRelay, path: str, holds: dict[str, Any]
) -> None:
    """Every house with control set up has the three sensors, found by their unique IDs, also where
    the plugin has nothing to hold heat back with: then "Heating held" is off and gives no reason,
    while the boiler heats."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, path, relay, **holds)
    await house.run(MINUTE)
    assert rig.entry is not None
    for key in READ_BY_OTHERS:
        assert entity_of(rig, rig.entry, key) is not None, key
    assert house.heats()
    assert house.held().state == "off"
    assert house.told("reason") is None
    assert house.told("may_start") is True


@pytest.mark.parametrize("path", PATHS)
async def test_a_small_rooms_wait_reads_as_the_limits_hold_under_its_own_code(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """W66: whoever reads the three sensors finds them as in any hold of the limit, but for the
    code: a room too small to heat alone calls alone, then the same room with its mark and a valve
    that opens too little by itself."""
    valve_room(rig, "living", 0, asks=False)
    valve_room(rig, "bath", 60)
    marked = [rig.zones.entities["bath"]]
    house = await open_house(rig, path, relay, valve_guard_small_rooms=marked)
    await house.run(2 * MINUTE)
    small = read(house)
    assert small[0] == ("on", "small_rooms_wait", False)
    assert small[1][1] == "small_rooms_wait"
    assert small[2] == ("on", "small_rooms_wait")
    assert house.told("openings_sum") == 0
    assert (house.told("start_above"), house.told("stop_below")) == (50, 25)
    rig.zones.set_valve("bath", 20)
    await house.run(MINUTE)
    closed = read(house)
    assert closed == tuple(
        tuple("valves_too_closed" if item == "small_rooms_wait" else item for item in told)
        for told in small
    )
    assert not house.lit()


async def test_with_control_off_nothing_is_held_and_the_two_others_do_not_say_off(
    rig: Rig,
) -> None:
    """The guide's rule for control off: "Heating held" is off, as the plugin holds nothing back;
    "Heat call" is unknown and says why; "Gives no heat" is unavailable. Neither of these two may
    read as "off", and ``may_start`` is never "true"."""
    valve_room(rig, "living", 20)
    house = await open_house(rig)
    await house.run(MINUTE)
    assert house.held().state == "on"  # too few valves open
    await rig.switch(False)
    await house.run(MINUTE)
    assert read(house) == (
        ("off", None, None),
        ("unknown", "not_controlling"),
        ("unavailable", None),
    )


async def test_waiting_for_data_then_handed_back_none_of_them_says_heat_would_come(
    rig: Rig,
) -> None:
    """The guide's rows "waiting for data" and "handed back": the boiler's data lost while the
    boiler heats. First nobody knows: "Heating held" is unavailable, "Heat call" unknown, "Gives no
    heat" keeps its last value. Handed back, the plugin holds nothing, and "off" is no promise:
    ``may_start`` is empty and "Gives no heat" says why."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, guard=None, cutoff=False)
    await house.run(MINUTE)
    assert read(house) == (("off", None, True), ("on", None), ("off", None))
    rig.flow = None
    rig.live()
    await house.run(3 * MINUTE)
    assert house.control_state().state == "waiting_data"
    assert read(house) == (("unavailable", None, None), ("unknown", "waiting_data"), ("off", None))
    await house.run(5 * MINUTE)
    assert house.control_state().state == "handed_back"
    assert read(house) == (
        ("off", None, None),
        ("unknown", "not_controlling"),
        ("on", "handed_back"),
    )


async def test_at_the_boilers_fault_heating_held_is_off_and_may_start_is_false(rig: Rig) -> None:
    """The guide's row "the boiler reports a fault": the plugin holds nothing, and no call would
    heat."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    low, fault = "binary_sensor.fake_low_water", "binary_sensor.fake_fault"
    rig.hass.states.async_set(low, "off")
    rig.hass.states.async_set(fault, "off")

    def faults(entry_options: dict[str, Any]) -> None:
        entry_options["signals"] |= {
            Signal.LOW_PRESSURE_FAULT.value: low,
            Signal.FAULT_INDICATION.value: fault,
        }

    house = await open_house(rig, guard=None, cutoff=False, change=faults)
    await house.run(MINUTE)
    rig.hass.states.async_set(fault, "on")
    rig.hass.states.async_set(low, "on")
    await house.run(6 * MINUTE)
    assert read(house) == (("off", None, False), ("off", "boiler_fault"), ("on", "boiler_fault"))


async def test_while_home_assistant_starts_none_of_them_says_heat_would_come(rig: Rig) -> None:
    """The guide's row "Home Assistant starts, and there is no such command": ``may_start`` is never
    "true", and the two others do not say "off"."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    rig.hass.set_state(CoreState.starting)
    house = await open_house(rig, guard=None, cutoff=False)
    for _ in range(6):
        await house.run(20)
        assert read(house) == (
            ("off", None, None),
            ("unknown", "not_controlling"),
            ("unavailable", None),
        )
        assert not house.lit()


@pytest.mark.parametrize(
    ("heating", "may_start", "call"),
    [(True, True, ("on", None)), (False, False, ("unknown", "waiting_data"))],
    ids=["heat", "off"],
)
async def test_after_a_restart_the_last_command_goes_on_and_is_told(
    rig: Rig,
    hass_storage: dict[str, Any],
    heating: bool,
    may_start: bool,
    call: tuple[str, str | None],
) -> None:
    """The guide's row "after a restart, while the plugin goes on with its last command": VT's rooms
    are not there yet. "Heat call" is on with a command to heat, else not known, and "Gives no
    heat" waits for the end of Home Assistant's start."""
    rig.hass.set_state(CoreState.starting)
    not_started(rig)
    command = {"heating": heating, "setpoint": 45.0, "at": START.timestamp()}
    await start_with_stored(rig, hass_storage, restorable(rig, last_command=command), "0.2.2")
    house = House(rig, "water")
    for _ in range(3):
        await house.run(20)
        assert read(house) == (("off", None, may_start), call, ("unavailable", None))


async def test_a_step_that_fails_leaves_none_of_them_as_it_was(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The guide's row "control fails by an error of its own": the boiler heated and is handed
    back. "Heat call" stays "on" no more — it is no longer the plugin's call —, and the event says
    so once; "Heating held" is not known, and "Gives no heat" says why none can be promised."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(rig, guard=None, cutoff=False)
    await house.run(MINUTE)
    assert read(house) == (("off", None, True), ("on", None), ("off", None))
    told = async_capture_events(rig.hass, f"{DOMAIN}_boiler_call")

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(control_module, "loop_step", broken)
    house.allow_error = True
    await house.run(MINUTE)
    assert read(house) == (
        ("unavailable", None, None),
        ("unknown", "not_controlling"),
        ("on", "handed_back"),
    )
    assert [(e.data["boiler_called"], e.data["call_reason"]) for e in told] == [
        (None, "not_controlling")
    ]


@pytest.mark.parametrize("delay", [300, 420], ids=["as_long", "longer"])
async def test_a_pause_no_longer_than_vts_delay_is_told_by_may_start_alone(
    rig: Rig, delay: int
) -> None:
    """The guide's rule of the least pause: "Heating held" goes off one of VT's delays before the
    end, so with a delay as long as the pause it never says it; ``may_start`` does, to the end."""
    valve_room(rig, "living", 60)
    rig.zones.stand_in.entry_infos[VT_DELAY] = delay
    rig.zones.set_helper("on")
    house = await open_house(rig, guard=None, cutoff=False, least_pause=True, least_pause_min=5)
    await house.run(MINUTE)
    assert house.heats()
    quiet(rig, "living")
    rig.zones.set_helper("off")
    assert await house.off_within(10 * MINUTE) is not None
    for _ in range(14):
        await house.run(20)
        assert read(house)[0] == ("off", None, False)
    await house.run(MINUTE)
    assert read(house)[0] == ("off", None, True)


async def test_monitoring_alone_has_none_of_them(rig: Rig) -> None:
    """Without control the plugin holds nothing and cannot tell: no sensor, rather than one that
    always says "off"."""
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=without_control(options(rig.zones))
    )
    entry.add_to_hass(rig.hass)
    await set_up(rig, entry)
    for key in READ_BY_OTHERS:
        assert entity_of(rig, entry, key) is None, key
