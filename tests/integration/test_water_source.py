"""W32 step 1a (R8, points 1 and 2) through ``control.py`` and Control state: in a house with a
mixing valve the plugin runs, Control state names whose water the boiler gives — ``water_basis``
("calling", "held", "nobody"), ``water_groups`` (a circuit's id, or "main" for the radiators'
curve), ``water_rooms`` and ``water_unknown_rooms`` (climate entity ids) — and tells nothing, the
four attributes absent, where control decides no water, where the house has no mixing valve the
plugin runs, and with on/off control. Step 5a: the water itself follows the same rules — a call
holds for 15 minutes or one VT cycle, the longer; a room of which nothing is known holds nothing —
and each test reads the setpoint written to the boiler with them.

The rig's curve is ``curve_of(1.0, 0.0)`` (about 42 °C at 0 °C outdoors, 37.3 °C at 5 °C, 32.3 °C at
10 °C); the floor is fixed at 30 °C, so it needs 35 °C: the curve is the higher at 0 and 5 °C
outdoors, the floor at 10 °C.
"""

# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.curve import curve_of
from custom_components.vtherm_smart_boiler.sensor import ControlStateSensor

from .harness import VT_PLATFORM
from .test_control import (
    EXPECTED,
    LOWEST,
    RESTORED,
    STRAIGHT_CIRCUIT,
    Rig,
    add_entry,
    options,
    restorable,
    rig,  # noqa: F401
    seed_stores,
    set_up,
    start,
    start_relay,
)
from .test_control_mixing import devices, mixed, mixing_options, start_mixing

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

KEYS = ("water_basis", "water_groups", "water_rooms", "water_unknown_rooms")
CURVE = curve_of(1.0, 0.0)  # the rig's own: ``options`` in tests/integration/test_control.py
FLOOR_NEED = 35.0  # fixed 30 °C plus the 5 K margin
# The boiler's setpoint is written to a tenth of a degree.
TENTH = 0.06
RAMPED = 0.5  # the end of a ramp: its last part, less than this, is not written


def written(rig: Rig, expected: float, within: float = TENTH) -> None:
    """The last setpoint written to the boiler is ``expected``."""
    assert rig.gateway.setpoints()[-1] == pytest.approx(expected, abs=within)


def call(rig: Rig, zone: str, on: bool) -> None:
    if on:
        rig.zones.set(zone, hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    else:
        rig.zones.set(zone, hvac_action="idle", valve_open_percent=0, on_percent=0.0)


def told(rig: Rig) -> dict[str, Any] | None:
    """The four attributes as Control state shows them, sorted inside the lists; ``None`` where
    all four are absent. One or two of them alone is a fault."""
    attributes = rig.state("sensor", "control_state").attributes
    present = [key for key in KEYS if key in attributes]
    if not present:
        return None
    assert present == list(KEYS), f"only {present} of {KEYS}"
    assert isinstance(attributes["water_basis"], str)
    for key in KEYS[1:]:
        assert isinstance(attributes[key], list)
        assert all(isinstance(item, str) for item in attributes[key])
    return {
        "basis": attributes["water_basis"],
        "groups": sorted(attributes["water_groups"]),
        "rooms": sorted(attributes["water_rooms"]),
        "unknown": sorted(attributes["water_unknown_rooms"]),
    }


async def hold(rig: Rig, seconds: float, step: float = 30.0) -> None:
    """Time passes with the mixed water's sensor reporting, as a live one does: a reading that
    is not renewed is lost after a few minutes, and a lost sensor closes the valve."""
    for tick in range(int(seconds / step)):
        mixed(rig, "29.0" if tick % 2 else "29.1")
        await rig.advance(step, step=step)


async def run_house(
    rig: Rig,
    *,
    living: bool,
    bath: bool,
    outdoor: float,
    switch: bool = True,
    **circuit: Any,
) -> None:
    """The house with the floor behind its valve, the rooms calling as given, the outdoor
    temperature as given; control on and settled for a minute."""
    rig.outdoor = outdoor
    rig.live()
    await start_mixing(rig, **circuit)
    call(rig, "living", living)
    call(rig, "bath", bath)
    if switch:
        await rig.switch(True)
    await hold(rig, 60)


# --- who holds the water while someone calls ---------------------------------------------------


async def test_both_calling_the_curve_the_higher_names_the_main_group(rig: Rig) -> None:
    await run_house(rig, living=True, bath=True, outdoor=0.0)
    living = rig.zones.entities["living"]
    written(rig, CURVE.flow(0.0))
    assert told(rig) == {"basis": "calling", "groups": ["main"], "rooms": [living], "unknown": []}


async def test_both_calling_the_floor_the_higher_names_the_floor(rig: Rig) -> None:
    await run_house(rig, living=True, bath=True, outdoor=10.0)
    bath = rig.zones.entities["bath"]
    assert CURVE.flow(10.0) < FLOOR_NEED
    written(rig, FLOOR_NEED)
    assert told(rig) == {"basis": "calling", "groups": ["floor"], "rooms": [bath], "unknown": []}


async def test_both_calling_with_equal_needs_names_both(rig: Rig) -> None:
    """The floor fixed so that its need is the very water the curve gives at 5 °C outdoors."""
    equal = CURVE.flow(5.0) - 5.0
    await run_house(rig, living=True, bath=True, outdoor=5.0, mixing_temperature=equal)
    rooms = sorted((rig.zones.entities["living"], rig.zones.entities["bath"]))
    written(rig, CURVE.flow(5.0))
    assert told(rig) == {
        "basis": "calling",
        "groups": ["floor", "main"],
        "rooms": rooms,
        "unknown": [],
    }


async def test_the_radiators_alone_calling_name_the_main_group(rig: Rig) -> None:
    await run_house(rig, living=True, bath=False, outdoor=10.0)
    written(rig, CURVE.flow(10.0))
    living = rig.zones.entities["living"]
    assert told(rig) == {"basis": "calling", "groups": ["main"], "rooms": [living], "unknown": []}


async def test_the_floor_alone_calling_names_the_floor(rig: Rig) -> None:
    await run_house(rig, living=False, bath=True, outdoor=0.0)
    bath = rig.zones.entities["bath"]
    written(rig, FLOOR_NEED)
    assert "mixing_only" in rig.state("sensor", "control_state").attributes["reasons"]
    assert told(rig) == {"basis": "calling", "groups": ["floor"], "rooms": [bath], "unknown": []}


# --- the hold after a call ---------------------------------------------------------------------


async def test_a_call_ended_names_the_rooms_that_called_last_until_the_hold_is_over(
    rig: Rig,
) -> None:
    await run_house(rig, living=True, bath=False, outdoor=0.0)
    living = rig.zones.entities["living"]
    call(rig, "living", False)
    await hold(rig, 10 * 60)
    assert told(rig) == {"basis": "held", "groups": ["main"], "rooms": [living], "unknown": []}
    written(rig, CURVE.flow(0.0))  # the water has not fallen
    await hold(rig, 6 * 60)  # past the 15 minutes
    assert told(rig) == {"basis": "nobody", "groups": [], "rooms": [], "unknown": []}


async def test_the_floor_takes_the_water_over_once_the_radiators_hold_is_over(rig: Rig) -> None:
    await run_house(rig, living=True, bath=True, outdoor=0.0)
    bath = rig.zones.entities["bath"]
    call(rig, "living", False)
    await hold(rig, 10 * 60)
    written(rig, CURVE.flow(0.0))  # the radiators' hold: the curve is still the higher
    found = told(rig)
    assert found is not None
    assert (found["basis"], found["groups"]) == ("held", ["main"])
    await hold(rig, 6 * 60)  # past the 15 minutes: the floor's, the water still on its way down
    assert told(rig) == {"basis": "calling", "groups": ["floor"], "rooms": [bath], "unknown": []}
    assert FLOOR_NEED < rig.gateway.setpoints()[-1] < CURVE.flow(0.0)
    await hold(rig, 8 * 60)  # 7 K at 1 K a minute
    written(rig, FLOOR_NEED, RAMPED)  # by hand: 30 + 5
    assert told(rig) == {"basis": "calling", "groups": ["floor"], "rooms": [bath], "unknown": []}


async def test_a_house_where_nobody_has_called_yet_names_nobody(rig: Rig) -> None:
    await run_house(rig, living=False, bath=False, outdoor=0.0)
    assert told(rig) == {"basis": "nobody", "groups": [], "rooms": [], "unknown": []}


# --- a room of which nothing is known ----------------------------------------------------------


async def test_an_unknown_room_holds_nothing_and_is_named_as_unknown(rig: Rig) -> None:
    """The floor calls and the radiators' only room gives nothing: the water is the floor's, the
    room told as unknown, for as long as it lasts."""
    await run_house(rig, living=False, bath=True, outdoor=0.0)
    living, bath = rig.zones.entities["living"], rig.zones.entities["bath"]
    rig.zones.set("living", "unavailable", current_temperature=None)
    for _ in range(3):
        await hold(rig, 10 * 60)
        written(rig, FLOOR_NEED)
        assert told(rig) == {
            "basis": "calling",
            "groups": ["floor"],
            "rooms": [bath],
            "unknown": [living],
        }


# --- a mixed circuit closed for safety holds nothing -------------------------------------------


async def test_a_floor_closed_for_safety_holds_nothing_and_the_curve_sets_the_water(
    rig: Rig,
) -> None:
    await run_house(rig, living=False, bath=True, outdoor=0.0)
    found = told(rig)
    assert found is not None
    assert found["groups"] == ["floor"]
    mixed(rig, "unavailable")  # the mixed water's sensor is lost: the valve closes for safety
    await rig.advance(20)
    attributes = rig.state("sensor", "control_state").attributes
    assert attributes["mixing_circuits"][0]["safety"] == "sensor_lost"
    assert told(rig) == {"basis": "nobody", "groups": [], "rooms": [], "unknown": []}
    await rig.advance(10 * 60)  # 7 K at 1 K a minute, the sensor still lost
    written(rig, CURVE.flow(0.0), RAMPED)  # the curve's water, not the floor's need
    assert told(rig) == {"basis": "nobody", "groups": [], "rooms": [], "unknown": []}


# --- no source: control decides no water -------------------------------------------------------


async def test_the_attributes_are_absent_while_control_is_off_and_after_a_hand_back(
    rig: Rig,
) -> None:
    await run_house(rig, living=True, bath=True, outdoor=0.0, switch=False)
    assert told(rig) is None  # control has never been switched on
    await rig.switch(True)
    await hold(rig, 30)
    assert told(rig) is not None
    await rig.switch(False)
    await rig.advance(20)
    assert told(rig) is None
    assert rig.gateway.calls[-1] == ("setpoint", 0.0)  # handed back, as before


async def test_a_blocker_hands_back_and_the_attributes_go(rig: Rig) -> None:
    await run_house(rig, living=True, bath=True, outdoor=0.0)
    assert told(rig) is not None
    rig.zones.set_helper(None)  # VT's helper gone: a blocker of the configuration's
    await hold(rig, 30)
    assert told(rig) is None
    assert rig.gateway.calls[-1] == ("setpoint", 0.0)
    rig.zones.set_helper("on")
    await hold(rig, 60)
    assert told(rig) is not None  # and back with control


async def test_stopped_tells_nobody_and_back_to_auto_the_source_comes_again(rig: Rig) -> None:
    """ "Stopped" still decides a water, nobody's."""
    select = er.async_get(rig.hass).async_get_or_create("select", VT_PLATFORM, "central_mode")
    rig.hass.states.async_set(select.entity_id, "Auto")
    await run_house(rig, living=True, bath=True, outdoor=0.0)
    assert told(rig) is not None
    rig.hass.states.async_set(select.entity_id, "Stopped")
    for zone in ("living", "bath"):
        rig.zones.set(
            zone, "off", hvac_action="off", valve_open_percent=0, on_percent=0.0,
            specific_states={"hvac_off_reason": "hvac_off_central_mode"},
        )  # fmt: skip
    await hold(rig, 30)
    assert told(rig) == {"basis": "nobody", "groups": [], "rooms": [], "unknown": []}
    rig.hass.states.async_set(select.entity_id, "Auto")
    for zone in ("living", "bath"):
        call(rig, zone, True)
    await hold(rig, 60)
    living = rig.zones.entities["living"]
    assert told(rig) == {"basis": "calling", "groups": ["main"], "rooms": [living], "unknown": []}


async def test_a_house_without_a_mixing_valve_has_no_source(rig: Rig) -> None:
    await start(rig)
    await rig.switch(True)
    await rig.advance(60)
    assert rig.gateway.setpoints()  # control runs
    assert told(rig) is None
    call(rig, "living", False)
    await rig.advance(5 * 60, step=30)  # and after a call: no hold is told either
    assert told(rig) is None


async def test_on_off_control_has_no_source(rig: Rig) -> None:
    await start_relay(rig)
    await rig.switch(True)
    await rig.advance(60)
    assert told(rig) is None


# --- a room gone while it holds the water ------------------------------------------------------


@pytest.mark.parametrize("how", ["unavailable", "thermostat_stopped"])
async def test_a_room_that_goes_while_it_holds_the_water_breaks_nothing(rig: Rig, how: str) -> None:
    """A room renamed or removed is, to the plugin, a room that gives nothing. The water it held
    stays as it was, the room is named for what it is, and nothing wrong is written."""
    await run_house(rig, living=True, bath=False, outdoor=0.0)
    living = rig.zones.entities["living"]
    call(rig, "living", False)
    await hold(rig, 5 * 60)
    found = told(rig)
    assert found is not None
    assert found["basis"] == "held"
    before = rig.gateway.setpoints()[-1]
    if how == "unavailable":
        rig.zones.set("living", "unavailable", current_temperature=None)
    else:
        rig.zones.stop("living")
    await hold(rig, 60)
    found = told(rig)
    assert found is not None
    assert found["groups"] == ["main"]
    assert found["basis"] == "held"  # its hold runs on; a room that says nothing calls nothing
    assert set(found["rooms"]) <= {living}
    assert set(found["unknown"]) <= {living}
    assert rig.gateway.setpoints()[-1] == pytest.approx(before)  # the water did not move
    assert rig.gateway.calls[-1][0] in ("setpoint", "ch")  # control still writes, nothing else


# --- the attributes' own bounds ----------------------------------------------------------------


def test_the_four_attributes_are_not_recorded() -> None:
    """As ``mixing_circuits`` is not: they change with every hold, and the history of the water
    is told by the curve's own entities."""
    assert set(KEYS) <= set(ControlStateSensor._unrecorded_attributes)


async def test_the_services_stay_the_same_and_the_water_is_worked_out_by_hand(
    rig: Rig,
) -> None:
    """The services the plugin calls stay those control allows, and the water after the radiators'
    hold is the floor's need, 30 + 5."""
    await run_house(rig, living=True, bath=True, outdoor=0.0)
    call(rig, "living", False)
    await hold(rig, 40 * 60)  # through the hold, to the floor's own need
    services = rig.entry.runtime_data.control.allowed_services
    assert rig.plugin_calls() <= services | {("weather", "get_forecasts")}
    written(rig, FLOOR_NEED)


# --- step 5a: a hold cut short, a restart, and the first water after a pause -------------------


async def radiators_held(rig: Rig) -> None:
    """Both called at 0 °C outdoors, the radiators' room stopped 5 minutes ago: the curve is
    held for it, the floor calls for less."""
    await run_house(rig, living=True, bath=True, outdoor=0.0)
    call(rig, "living", False)
    await hold(rig, 5 * 60)
    found = told(rig)
    assert found is not None
    assert (found["basis"], found["groups"]) == ("held", ["main"])
    written(rig, CURVE.flow(0.0))


@pytest.mark.parametrize("excess", [None, 10], ids=["reloaded", "excess_saved"])
async def test_settings_saved_within_a_hold_start_the_water_afresh_at_the_callers(
    rig: Rig, excess: float | None
) -> None:
    """A save reloads the entry: the hold is forgotten, and the first water is the callers' own,
    by the excess just saved, with no ramp from the water before."""
    await radiators_held(rig)
    rig.gateway.calls.clear()
    if excess is None:
        assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
        need = FLOOR_NEED
    else:
        radiators, floor = rig.entry.options["circuits"]
        rig.hass.config_entries.async_update_entry(
            rig.entry,
            options={
                **rig.entry.options,
                "circuits": [radiators, {**floor, "water_excess": excess}],
            },
        )
        need = 30.0 + excess
    await rig.hass.async_block_till_done()
    await hold(rig, 60)
    bath = rig.zones.entities["bath"]
    written(rig, need)
    assert told(rig) == {"basis": "calling", "groups": ["floor"], "rooms": [bath], "unknown": []}
    # only the water it had, a hand-back's two and the floor's: never a value in between
    allowed = {0.0, LOWEST, round(CURVE.flow(0.0), 1), need}
    assert {round(value, 1) for value in rig.gateway.setpoints()} <= allowed


async def test_vt_reloaded_within_a_hold_keeps_the_hold(rig: Rig) -> None:
    """VT gone and back within a minute: the rooms are unknown meanwhile, the water stays, and
    the hold ends when it would have."""
    await radiators_held(rig)
    rig.zones.withdraw()
    await hold(rig, 30)
    rig.zones.hand_over()
    await hold(rig, 60)
    found = told(rig)
    assert found is not None
    assert (found["basis"], found["groups"]) == ("held", ["main"])
    written(rig, CURVE.flow(0.0))
    await hold(rig, 10 * 60)  # 16 and a half minutes since the call
    found = told(rig)
    assert found is not None
    assert (found["basis"], found["groups"]) == ("calling", ["floor"])


async def test_a_restart_keeps_the_last_command_until_the_rooms_are_known(rig: Rig) -> None:
    """Home Assistant restarted while the plugin held the boiler at 45 °C: that command is kept
    while VT starts its thermostats, no hold is invented for a room nobody has heard, and the
    first water decided is the floor's own 35 °C at once, no ramp down from 45."""
    rig.outdoor = 0.0
    rig.live()
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    call(rig, "living", False)
    devices(rig.hass)
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=mixing_options(rig))
    entry.add_to_hass(rig.hass)
    seed_stores(rig.storage, entry, restorable(rig), "0.2.2")
    rig.zones.withdraw()
    await set_up(rig, entry)
    await hold(rig, 60)
    assert set(rig.gateway.setpoints()) == {RESTORED}
    assert told(rig) is None  # no water decided yet
    rig.zones.hand_over()
    await hold(rig, 5 * 60)
    bath = rig.zones.entities["bath"]
    written(rig, FLOOR_NEED)
    assert told(rig) == {"basis": "calling", "groups": ["floor"], "rooms": [bath], "unknown": []}
    assert {round(value, 1) for value in rig.gateway.setpoints()} == {RESTORED, FLOOR_NEED}


@pytest.mark.parametrize(
    ("before", "after"),
    [((True, True), (False, True)), ((False, True), (True, True))],
    ids=["down", "up"],
)
async def test_the_first_water_after_a_pause_is_the_callers_at_once(
    rig: Rig, before: tuple[bool, bool], after: tuple[bool, bool]
) -> None:
    """Nobody calls and every hold is over; the next call's water is written as it is, down from
    the curve or up from the floor's, not at 1 K a minute."""
    await run_house(rig, living=before[0], bath=before[1], outdoor=0.0)
    for zone in ("living", "bath"):
        call(rig, zone, False)
    await hold(rig, 20 * 60)
    found = told(rig)
    assert found is not None
    assert found["basis"] == "nobody"
    for zone, on in zip(("living", "bath"), after, strict=True):
        call(rig, zone, on)
    await hold(rig, 60)
    written(rig, CURVE.flow(0.0) if after[0] else FLOOR_NEED)


async def test_control_off_and_on_forgets_the_hold(rig: Rig) -> None:
    """Control handed back in a hold and taken again: the water is the floor's at once."""
    await radiators_held(rig)
    await rig.switch(False)
    await rig.advance(20)
    assert rig.gateway.calls[-1] == ("setpoint", 0.0)
    assert told(rig) is None
    await rig.switch(True)
    await hold(rig, 60)
    bath = rig.zones.entities["bath"]
    written(rig, FLOOR_NEED)
    assert told(rig) == {"basis": "calling", "groups": ["floor"], "rooms": [bath], "unknown": []}


async def test_a_blocker_within_a_hold_forgets_it(rig: Rig) -> None:
    await radiators_held(rig)
    rig.zones.set_helper(None)
    await hold(rig, 30)
    assert rig.gateway.calls[-1] == ("setpoint", 0.0)
    rig.zones.set_helper("on")
    await hold(rig, 90)
    written(rig, FLOOR_NEED)


async def test_a_house_without_a_mixing_valve_writes_what_it_did(rig: Rig) -> None:
    """The curve at 5 °C outdoors, whatever calls, stops or goes silent; and an excess left in
    its circuit's settings is nothing to it."""
    found = options(rig.zones)
    found["circuits"] = [STRAIGHT_CIRCUIT | {"water_excess": 20}]
    rig.live()
    await set_up(rig, add_entry(rig, found))
    await rig.switch(True)
    await rig.advance(60)
    call(rig, "living", False)
    await rig.advance(20 * 60, step=30)
    rig.zones.set("living", "unavailable", current_temperature=None)
    await rig.advance(5 * 60, step=30)
    call(rig, "living", True)
    await rig.advance(5 * 60, step=30)
    assert set(rig.gateway.setpoints()) == {EXPECTED}
    assert told(rig) is None
