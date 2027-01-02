"""W9.1 (``plan-w61-enough-flow.md``, facts 19 to 22, rules R32 to R41; the facts of VT's valve
hook, ``research/2026-12-31-plan-w61/vt14-facts.md`` sections 3 and 4): what the plugin will rely
on to hold a valve open until the boiler's pump stops, tried with VT's own code run in process, not
with a stand-in for VT.

The plugin's manager is not there: a stand-in feature manager of the test's own, registered through
``vtherm_api`` as a plugin registers its own, answers what each test tells it (a manager with
``is_configured`` true, ``async_before_valve_write`` and ``async_after_valve_command``). The room is
VT's ``over_climate`` thermostat with valve regulation; the valve is two ``number`` entities of the
test's, whose value follows what is written. A share under VT's opening threshold (10 %) is a closed
valve, and the valve stands at 44 % after a share of 50 % — the numbers are VT's own.

Each test names the fact it tries. Where VT does another thing than the plan or its facts say, the
test asserts what VT does and the docstring says "Unlike the fact". The tests that hold for VT's
hook alone run on the pinned VT as well (its hook is the same code); those that need what only VT 14
has — a valve counted by its share, a boiler decider — are skipped where the vendored VT has not.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from vtherm_api import ValveCommandCause, ValveWriteDecision
from vtherm_api.vtherm_api import VThermAPI

from .conftest import requires_vendor
from .test_vendor import vt_central, vt_central_with_boiler
from .valve_hook_bed import (
    BOILER_HELPER,
    CLOSING,
    HEAD,
    OPEN_AT_50,
    OPENING,
    OPENING_THRESHOLD,
    ROOM,
    ROOM_SENSOR,
    SECOND_CLOSING,
    SECOND_HEAD,
    SECOND_OPENING,
    Bed,
    heat,
    set_central_device_threshold,
    set_up,
    start_home_assistant,
    vt_asks_a_boiler_decider,
    vt_counts_a_held_valve_by_its_share,
    vt_has_the_valve_hook,
)

pytestmark = [requires_vendor, pytest.mark.usefixtures("enable_custom_integrations")]

CLOSED = [(OPENING, 0.0), (CLOSING, 100.0)]  # what VT writes for a closed valve
HELD = 900.0  # the seconds the stand-in announces for a hold


@pytest.fixture(autouse=True)
def fresh_api():
    yield
    VThermAPI.reset_vtherm_api()


@pytest.fixture(autouse=True)
def _a_vt_with_the_hook():
    if not vt_has_the_valve_hook():
        pytest.skip("this VT asks no feature manager before it writes a valve")


def require(condition: bool, reason: str) -> None:
    if not condition:
        pytest.skip(reason)


def holds(request: Any, settle: float | None = HELD) -> ValveWriteDecision:
    """The answer of the contract: the closed value VT would write, handled, for ``settle`` s."""
    return ValveWriteDecision(
        opening_degree=request.requested_opening_degree, handled=True, settle_sec=settle
    )


async def open_the_valve(bed: Bed) -> float:
    """A share of 50 %: VT opens the valve (the stand-in says nothing). Returns its opening."""
    await bed.demand(50)
    opened = bed.numbers.value(OPENING)
    assert opened == OPEN_AT_50
    bed.clear()
    return opened


async def hold_the_valve(bed: Bed, share: float = 4) -> None:
    """The valve is open; the stand-in holds it from now on, VT's share falls to ``share`` (under
    the threshold: a closed valve). VT asks once and the record is cleared."""
    bed.manager.answer = holds
    await bed.demand(share)
    assert len(bed.manager.requests) == 1
    bed.clear()


def causes(bed: Bed) -> list[str]:
    return [str(r.cause) for r in bed.manager.requests]


# --- Fact 19: when VT asks --------------------------------------------------------------------


async def test_fact_19_vt_asks_before_a_regulation_closing_and_not_again_while_its_demand_stays(
    hass: HomeAssistant, freezer: Any
) -> None:
    """Before it writes a valve closed VT asks the manager once: the closed value, the cause
    "regulation", the entity ids, its mode. While VT's demand does not change it asks nothing more,
    cycle after cycle."""
    bed = await set_up(hass, freezer)
    await open_the_valve(bed)
    await bed.demand(4)
    assert len(bed.manager.requests) == 1
    request = bed.manager.requests[0]
    assert request.cause == ValveCommandCause.REGULATION
    assert (request.percent_open, request.opening_degree, request.requested_opening_degree) == (
        4,
        0,
        0,
    )
    assert request.climate_entity_id == HEAD
    assert request.opening_degree_entity_id == OPENING
    assert request.closing_degree_entity_id == CLOSING
    assert request.max_opening_degree == 100
    assert request.hvac_mode == "heat"
    for _ in range(4):
        await bed.later(300)
    assert len(bed.manager.requests) == 1


# --- Facts 20 and 21: VT never closes a held valve ---------------------------------------------


async def test_fact_20_21_answered_handled_vt_writes_nothing_and_never_closes_the_valve_itself(
    hass: HomeAssistant, freezer: Any
) -> None:
    """Answered with the closed value, ``handled`` and a ``settle_sec``, VT writes neither the
    opening nor the closing entity, and the valve stays open through cycles far beyond the
    announced time: VT's repair is off by default, so nothing ever closes a held valve but the
    plugin."""
    bed = await set_up(hass, freezer)
    opened = await open_the_valve(bed)
    bed.manager.answer = holds
    await bed.demand(4)
    assert len(bed.manager.requests) == 1
    assert bed.numbers.writes == []
    for _ in range(12):  # an hour: four times the announced 15 minutes
        await bed.later(300)
    assert bed.numbers.writes == []
    assert bed.numbers.value(OPENING) == opened
    assert len(bed.manager.requests) == 1  # nor was it asked again


async def test_fact_21_the_report_after_the_answer_says_who_wrote_and_the_final_value(
    hass: HomeAssistant, freezer: Any
) -> None:
    """After a handled answer the report has ``written_by_plugin`` true and the final value (the
    closed one, and 100 minus it); after the answer ``None`` it is false, and VT wrote the closed
    value to the opening entity and 100 minus it to the closing one. A valve that may not close
    fully (a maximum closing of 90) makes the closed value 10 and shows "100 minus it"."""
    from custom_components.versatile_thermostat import const as vt

    bed = await set_up(hass, freezer, **{vt.CONF_MAX_CLOSING_DEGREE: 90})
    await open_the_valve(bed)
    bed.manager.answer = holds
    await bed.demand(4)
    report = bed.manager.commands[-1]
    assert report.written_by_plugin is True
    assert (report.opening_degree, report.closing_degree) == (10, 90)
    assert report.requested_opening_degree is None
    assert report.cause == ValveCommandCause.REGULATION
    assert bed.numbers.writes == []
    bed.manager.answer = lambda request: None
    await bed.demand(50)  # VT opens it (nothing was held back from VT's side)
    bed.clear()
    await bed.demand(4)
    report = bed.manager.commands[-1]
    assert report.written_by_plugin is False
    assert (report.opening_degree, report.closing_degree) == (10, 90)
    assert bed.numbers.written_to(OPENING, CLOSING) == [(OPENING, 10.0), (CLOSING, 90.0)]
    assert bed.numbers.value(OPENING) == 10


# --- Fact 41: the demand moves while the valve is held ----------------------------------------


async def test_fact_41_a_demand_that_moves_but_stays_closed_is_asked_again_each_time(
    hass: HomeAssistant, freezer: Any
) -> None:
    """The share moves (4, 8, 6, 0, 9 %) and stays under VT's threshold: each change is asked
    again, with the closed value, and the same answer leaves the valve where it stands."""
    bed = await set_up(hass, freezer)
    opened = await open_the_valve(bed)
    bed.manager.answer = holds
    shares = [4, 8, 6, 0, 9]
    for share in shares:
        await bed.demand(share)
    assert [r.percent_open for r in bed.manager.requests] == shares
    assert {r.opening_degree for r in bed.manager.requests} == {0}
    assert bed.numbers.writes == []
    assert bed.numbers.value(OPENING) == opened


async def test_fact_41_a_real_new_demand_while_held_is_asked_and_none_lets_vt_open(
    hass: HomeAssistant, freezer: Any
) -> None:
    """A share at or over the threshold is asked with its opening (a share of 80 % is 78 %);
    the answer ``None`` and VT writes it, the opening and 100 minus it."""
    bed = await set_up(hass, freezer)
    await open_the_valve(bed)
    await hold_the_valve(bed)
    bed.manager.answer = lambda request: None
    await bed.demand(80)
    assert len(bed.manager.requests) == 1
    request = bed.manager.requests[0]
    assert (request.percent_open, request.opening_degree) == (80, 78)
    assert request.cause == ValveCommandCause.REGULATION
    assert bed.numbers.written_to(OPENING, CLOSING) == [(OPENING, 78.0), (CLOSING, 22.0)]
    assert bed.numbers.value(OPENING) == 78
    assert bed.manager.commands[-1].written_by_plugin is False


# --- Facts 43 and 44: the room goes off ------------------------------------------------------


async def test_fact_43_a_room_turned_off_in_a_hold_with_no_demand_is_not_asked_and_not_closed(
    hass: HomeAssistant, freezer: Any
) -> None:
    """The raw demand is already 0 when the room is turned off: VT writes nothing and does not
    ask; the valve stays open. So the plugin must watch for it and close at once."""
    bed = await set_up(hass, freezer)
    opened = await open_the_valve(bed)
    bed.manager.answer = holds
    await bed.demand(0)
    bed.clear()
    await heat(hass, 21.0, "off")
    assert hass.states.get(ROOM).state == "off"
    await bed.later(300)
    assert bed.manager.requests == []
    assert bed.numbers.writes == []
    assert bed.numbers.value(OPENING) == opened


async def test_fact_44_a_room_turned_off_with_a_demand_is_asked_with_the_mode_off(
    hass: HomeAssistant, freezer: Any
) -> None:
    """The room turned off while its share is above 0 (held at 4 %): VT asks for the closing with
    ``hvac_mode`` "off" (and a share of 0, as it is off); the answer ``None`` and VT closes."""
    bed = await set_up(hass, freezer)
    await open_the_valve(bed)
    await hold_the_valve(bed)
    bed.manager.answer = lambda request: None
    await heat(hass, 21.0, "off")
    assert len(bed.manager.requests) == 1
    request = bed.manager.requests[0]
    assert request.hvac_mode == "off"
    assert (request.percent_open, request.opening_degree) == (0, 0)
    assert request.cause == ValveCommandCause.REGULATION
    assert bed.numbers.written_to(OPENING, CLOSING) == CLOSED
    assert bed.numbers.value(OPENING) == 0


async def test_fact_43_vts_central_mode_stopped_in_a_hold_is_not_asked_and_not_closed(
    hass: HomeAssistant, freezer: Any
) -> None:
    """VT's central mode "Stopped" (its central entry): as for a room turned off, with the raw
    demand already 0 VT writes nothing and does not ask. Back to "Auto" it asks nothing either:
    the valve stays as it stands until the demand changes."""
    bed = await set_up(hass, freezer, central=vt_central())
    opened = await open_the_valve(bed)
    bed.manager.answer = holds
    await bed.demand(0)
    bed.clear()

    async def central_mode(option: str) -> None:
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": "select.central_mode", "option": option},
            blocking=True,
        )
        await hass.async_block_till_done()

    await central_mode("Stopped")
    assert hass.states.get(ROOM).state == "off"
    await bed.later(300)
    assert bed.manager.requests == []
    assert bed.numbers.writes == []
    assert bed.numbers.value(OPENING) == opened
    await central_mode("Auto")
    await bed.later(300)
    assert bed.manager.requests == []
    assert bed.numbers.value(OPENING) == opened


# --- Fact 20 and 45: the first writing after a start ------------------------------------------


async def test_fact_45_a_new_thermostat_finding_the_valve_open_asks_with_startup_then_regulation(
    hass: HomeAssistant, freezer: Any
) -> None:
    """The valve found open (60 %) by a thermostat that starts, with no demand: VT asks first
    with the cause "startup" (its share is the opening threshold, the closed value 0), then with
    "regulation" (0); the answer ``None`` and VT closes. The plugin's rule "regulation only" must
    let both go."""
    bed = await set_up(hass, freezer, opening=60, start=False)
    assert bed.manager.requests == []
    await start_home_assistant(hass)
    assert causes(bed) == ["startup", "regulation"]
    first, second = bed.manager.requests
    assert (first.percent_open, first.opening_degree) == (OPENING_THRESHOLD, 0)
    assert (second.percent_open, second.opening_degree) == (0, 0)
    assert bed.numbers.written_to(OPENING, CLOSING)[:2] == CLOSED
    assert bed.numbers.value(OPENING) == 0


async def test_fact_45_a_reload_with_the_valve_open_and_no_demand_asks_to_close_it(
    hass: HomeAssistant, freezer: Any
) -> None:
    """VT's entry reloaded while its valve is held open: the new thermostat asks at its first
    cycle with the cause "regulation", the closed value and the mode heat — a new manager, which
    has to be told of the hold by the plugin's own note, not by VT."""
    bed = await set_up(hass, freezer)
    await open_the_valve(bed)
    bed.manager.answer = holds
    await bed.demand(0)
    old = bed.manager
    assert await hass.config_entries.async_reload(bed.thermostat_entry.entry_id)
    await hass.async_block_till_done()
    assert bed.manager is not old
    assert len(bed.manager.requests) == 1
    request = bed.manager.requests[0]
    assert request.cause == ValveCommandCause.REGULATION
    assert (request.percent_open, request.opening_degree, request.hvac_mode) == (0, 0, "heat")
    assert bed.numbers.written_to(OPENING, CLOSING) == CLOSED  # the new manager said nothing
    assert bed.numbers.value(OPENING) == 0


async def test_fact_45_a_reload_with_a_demand_asks_for_that_demand_not_for_a_closing_first(
    hass: HomeAssistant, freezer: Any
) -> None:
    """The same reload while the room asks for 50 %: the first question is the opening for that
    demand (44 %), no closing before it."""
    bed = await set_up(hass, freezer)
    await open_the_valve(bed)
    assert await hass.config_entries.async_reload(bed.thermostat_entry.entry_id)
    await hass.async_block_till_done()
    assert [(r.percent_open, r.opening_degree) for r in bed.manager.requests] == [(50, OPEN_AT_50)]
    assert bed.numbers.value(OPENING) == OPEN_AT_50


async def test_fact_45_a_reload_with_no_room_temperature_asks_to_close_all_the_same(
    hass: HomeAssistant, freezer: Any
) -> None:
    """Unlike the fact ("it needs a room temperature: with none, nothing is written"): with the
    room's sensor unavailable VT's new thermostat still asks, for a share of 0, and closes the
    valve when the answer is ``None`` — it takes the share it has not calculated for 0. The
    temperature back, it goes on by the demand."""
    from .valve_hook_bed import CELSIUS

    bed = await set_up(hass, freezer)
    await open_the_valve(bed)
    bed.manager.answer = holds
    await bed.demand(0)
    hass.states.async_set(ROOM_SENSOR, "unavailable", CELSIUS)
    assert await hass.config_entries.async_reload(bed.thermostat_entry.entry_id)
    await hass.async_block_till_done()
    assert len(bed.manager.requests) == 1
    request = bed.manager.requests[0]
    assert (request.percent_open, request.opening_degree, request.hvac_mode) == (0, 0, "heat")
    assert bed.numbers.value(OPENING) == 0
    await bed.later(300)
    assert len(bed.manager.requests) == 1  # no temperature, no calculation
    await bed.demand(50)
    assert bed.manager.requests[-1].percent_open == 50
    assert bed.numbers.value(OPENING) == OPEN_AT_50


# --- Fact 20: VT's repair ---------------------------------------------------------------------


async def test_fact_20_vts_repair_is_off_by_default_and_nothing_closes_the_held_valve(
    hass: HomeAssistant, freezer: Any
) -> None:
    bed = await set_up(hass, freezer)
    opened = await open_the_valve(bed)
    await hold_the_valve(bed)
    for _ in range(120):  # two hours, by the minute
        await bed.later(60)
    assert bed.manager.requests == []
    assert bed.numbers.writes == []
    assert bed.numbers.value(OPENING) == opened


async def test_fact_20_vts_repair_switched_on_asks_with_the_cause_repair_only_after_settle_sec(
    hass: HomeAssistant, freezer: Any
) -> None:
    """With VT's own repair on, a held valve that stands where VT did not put it is repaired:
    the hook is asked again, with the cause "repair", not before the announced ``settle_sec``
    (15 minutes) and within a cycle after it; the answer ``None`` and VT closes it."""
    from custom_components.versatile_thermostat import const as vt

    bed = await set_up(hass, freezer, **{vt.CONF_REPAIR_INCORRECT_STATE: True})
    await open_the_valve(bed)
    await hold_the_valve(bed)
    bed.manager.answer = lambda request: None
    waited = 0.0
    while not bed.manager.requests and waited < 3600:
        await bed.later(60)
        waited += 60
    assert HELD <= waited <= HELD + 300
    assert causes(bed) == ["repair"]
    request = bed.manager.requests[0]
    assert (request.percent_open, request.opening_degree) == (4, 0)
    assert bed.numbers.written_to(OPENING, CLOSING) == CLOSED
    assert bed.manager.commands[-1].cause == ValveCommandCause.REPAIR


# --- Fact 47: recalibration --------------------------------------------------------------------


async def test_fact_47_a_recalibration_is_not_asked_and_is_reported_with_its_cause(
    hass: HomeAssistant, freezer: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """VT's valve recalibration turns the room off, opens the valve fully, closes it fully and
    restores the room. Its own two writings (open fully, close fully) are not asked; each is
    reported to ``async_after_valve_command`` with the cause "recalibration", never as the
    plugin's write, and the last one is the opening entity at 0 and the closing one at 100. The
    hook is asked around it: at the room's turn-off (mode "off") and at the restoring (mode
    heat), both with the cause "regulation"."""
    from custom_components.versatile_thermostat import thermostat_climate_valve

    async def quick(delay: float, result: Any = None) -> Any:
        await asyncio.sleep(0)
        return result

    monkeypatch.setattr(
        thermostat_climate_valve,
        "asyncio",
        SimpleNamespace(Lock=asyncio.Lock, sleep=quick),
    )
    bed = await set_up(hass, freezer)
    await open_the_valve(bed)
    await hold_the_valve(bed)
    await hass.services.async_call(
        "versatile_thermostat",
        "recalibrate_valves",
        {"entity_id": ROOM, "delay_seconds": 30},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert causes(bed) == ["regulation", "regulation"]
    assert [r.hvac_mode for r in bed.manager.requests] == ["off", "heat"]
    recalibration = [c for c in bed.manager.commands if c.cause == ValveCommandCause.RECALIBRATION]
    assert [(c.percent_open, c.opening_degree, c.closing_degree) for c in recalibration] == [
        (100, 100, 0),
        (0, 0, 100),
    ]
    assert all(c.written_by_plugin is False for c in recalibration)
    assert all(c.requested_opening_degree is None for c in recalibration)
    assert bed.manager.commands.index(recalibration[-1]) < len(bed.manager.commands) - 1
    assert bed.numbers.written_to(OPENING, CLOSING) == [
        (OPENING, 100.0),
        (CLOSING, 0.0),
        (OPENING, 0.0),
        (CLOSING, 100.0),
    ]


# --- Fact 48: sleep -----------------------------------------------------------------------------


async def test_fact_48_sleep_while_held_asks_for_the_opening_to_100_percent(
    hass: HomeAssistant, freezer: Any
) -> None:
    """VT's sleep mode opens the valve in full: the hook is asked for that write (the mode
    "sleep", a share and an opening of 100); the answer ``None`` and VT opens it."""
    bed = await set_up(hass, freezer)
    await open_the_valve(bed)
    await hold_the_valve(bed)
    bed.manager.answer = lambda request: None
    await hass.services.async_call(
        "versatile_thermostat", "set_hvac_mode_sleep", {"entity_id": ROOM}, blocking=True
    )
    await hass.async_block_till_done()
    assert len(bed.manager.requests) == 1
    request = bed.manager.requests[0]
    assert (request.hvac_mode, request.percent_open, request.opening_degree) == ("sleep", 100, 100)
    assert request.cause == ValveCommandCause.REGULATION
    assert bed.numbers.written_to(OPENING, CLOSING) == [(OPENING, 100.0), (CLOSING, 0.0)]


# --- Fact 22: a held valve in VT 14's count ---------------------------------------------------


async def boiler_helper_is(bed: Bed, state: str) -> bool:
    """Whether VT's boiler helper comes to ``state`` within a few minutes."""
    for _ in range(10):
        if bed.hass.states.get(BOILER_HELPER).state == state:
            return True
        await bed.later(30)
    return bed.hass.states.get(BOILER_HELPER).state == state


async def test_fact_22_a_held_valve_with_a_small_share_keeps_vt_calling_and_a_share_of_0_does_not(
    hass: HomeAssistant, freezer: Any
) -> None:
    """VT 14: a valve that stands open counts as a device calling for the boiler while the room's
    share is above 0 — also when it is held open and VT thinks it closed (4 % under a threshold
    of 10). At a share of exactly 0 it does not call, and VT's boiler goes off; at 4 % again it
    calls again. VT's own count names the valve."""
    require(
        vt_counts_a_held_valve_by_its_share(),
        "this VT counts every open valve, whatever the room's share (VT 13.1 and before)",
    )
    bed = await set_up(hass, freezer, central=vt_central_with_boiler(BOILER_HELPER))
    await set_central_device_threshold(hass, 1)
    await open_the_valve(bed)
    assert await boiler_helper_is(bed, "on")
    bed.manager.answer = holds

    def counted() -> list[str]:
        state = hass.states.get("sensor.central_number_of_active_devices_for_boiler")
        assert state is not None
        return list(state.attributes["active_device_ids"])

    await bed.demand(4)
    await bed.later(60)
    assert bed.numbers.value(OPENING) == OPEN_AT_50  # held: VT wrote nothing
    assert counted() == [OPENING]
    assert hass.states.get(BOILER_HELPER).state == "on"
    await bed.demand(0)
    assert await boiler_helper_is(bed, "off")
    assert counted() == []
    await bed.demand(4)
    assert await boiler_helper_is(bed, "on")
    assert counted() == [OPENING]


async def test_fact_22_the_decider_saying_no_turns_vts_boiler_off_though_a_held_valve_calls(
    hass: HomeAssistant, freezer: Any
) -> None:
    """VT 14 asks the decider ``vtherm_api`` lets a plugin register before it switches its
    boiler: a "no" turns VT's helper off although a held valve at a small share still counts
    (the question carries what VT's thresholds say, and that the boiler is on); the decider
    taken away, VT's thresholds decide again and the helper goes on. VT's Auto-TPI learns from no
    cycle in whose heating phase VT's boiler was never on (``was_on_between``): held, it was not."""
    from custom_components.versatile_thermostat.vtherm_central_api import (
        VersatileThermostatAPI,
    )

    require(vt_asks_a_boiler_decider(), "this VT asks no central boiler decider")
    bed = await set_up(hass, freezer, central=vt_central_with_boiler(BOILER_HELPER))
    await set_central_device_threshold(hass, 1)
    await open_the_valve(bed)
    bed.manager.answer = holds
    await bed.demand(4)
    assert await boiler_helper_is(bed, "on")
    asked: list[Any] = []

    class No:
        def decide_central_boiler(self, request: Any) -> bool:
            asked.append(request)
            return False

    api = VersatileThermostatAPI.get_vtherm_api(hass)
    await bed.later(30)
    called_from = dt_util.now() - timedelta(seconds=20)
    remove = api.register_central_boiler_decider(No())
    await hass.async_block_till_done()
    assert hass.states.get(BOILER_HELPER).state == "off"
    held_from = dt_util.now()
    assert (asked[0].threshold_decision, asked[0].is_on) == (True, True)
    await bed.later(300)
    assert hass.states.get(BOILER_HELPER).state == "off"
    assert bed.numbers.value(OPENING) == OPEN_AT_50  # the valve is not the decider's concern
    ran = api.central_boiler_manager.was_on_between
    assert ran(called_from, held_from) is True
    assert ran(held_from, dt_util.now()) is False
    remove()
    await hass.async_block_till_done()
    assert await boiler_helper_is(bed, "on")


# --- A valve VT cannot read ----------------------------------------------------------------------


@pytest.mark.parametrize("which", ["opening", "closing"])
async def test_a_valve_entity_unavailable_since_the_start_keeps_vt_from_starting_the_room(
    hass: HomeAssistant, freezer: Any, which: str
) -> None:
    """The opening (or the closing) entity unavailable at the start: VT does not start the
    thermostat — its manager is never refreshed, nothing is asked and nothing written. The valve
    readable again, the room starts and VT asks as it does at any start."""
    bed = await set_up(hass, freezer, start=False)
    entity = OPENING if which == "opening" else CLOSING
    hass.states.async_set(entity, "unavailable", {"min": 0, "max": 100, "step": 1})
    await start_home_assistant(hass)
    await heat(hass, 21.0)
    await bed.later(300)
    assert bed.manager.refreshes == 0
    assert bed.manager.requests == []
    assert bed.numbers.writes == []
    bed.numbers.add(entity, 0 if which == "opening" else 100)
    await hass.async_block_till_done()
    await bed.later(300)
    assert bed.manager.refreshes > 0
    assert len(bed.manager.requests) >= 1


# --- What VT does with an answer that is no decision ------------------------------------------


class Boom(RuntimeError):
    pass


NAN = float("nan")

BAD_ANSWERS: list[Any] = [
    pytest.param(Boom("the manager fails"), CLOSED, False, id="raises"),
    pytest.param("closed", CLOSED, False, id="text"),
    pytest.param(True, CLOSED, False, id="boolean"),
    pytest.param({"handled": True}, CLOSED, False, id="dict"),
    pytest.param(ValveWriteDecision(opening_degree=NAN), CLOSED, False, id="opening_nan"),
    pytest.param(ValveWriteDecision(settle_sec=NAN), CLOSED, False, id="settle_nan"),
    pytest.param(ValveWriteDecision(settle_sec=-1), CLOSED, False, id="settle_negative"),
    pytest.param(ValveWriteDecision(opening_degree=-5), CLOSED, False, id="opening_negative"),
    pytest.param(
        ValveWriteDecision(opening_degree=500),
        [(OPENING, 100.0), (CLOSING, 0.0)],
        False,
        id="opening_over_the_max_is_the_max",
    ),
    pytest.param(
        ValveWriteDecision(opening_degree=NAN, handled=True),
        [],
        True,
        id="handled_with_a_nan_opening_is_still_handled",
    ),
]


@pytest.mark.parametrize(("answer", "written", "by_plugin"), BAD_ANSWERS)
async def test_an_answer_that_is_no_decision_leaves_vt_to_write_its_own_value(
    hass: HomeAssistant, freezer: Any, answer: Any, written: list[Any], by_plugin: bool
) -> None:
    """The manager raises, or answers a text, a boolean, a dict, a decision with a value that is
    not a number or out of range: VT logs it and writes its own closed value, and its report says
    the plugin did not write. Unlike what one would hope: a decision that says ``handled`` is
    taken as handled whatever else is wrong in it — VT then writes nothing (an unusable opening
    is ignored, the closed value stays), and a valve opening above the entity's largest is cut to
    it, so a closing asked for can come out as a full opening."""
    bed = await set_up(hass, freezer)
    await open_the_valve(bed)
    if isinstance(answer, BaseException):
        bed.manager.fail = answer
    else:
        bed.manager.answer = lambda request: answer
    await bed.demand(4)
    assert len(bed.manager.requests) == 1
    assert bed.numbers.written_to(OPENING, CLOSING) == written
    assert bed.manager.commands[-1].written_by_plugin is by_plugin


async def test_a_manager_that_does_not_answer_in_time_leaves_vt_to_write_its_own_value(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """VT cuts the call after its limit (10 s; shortened here, on the real clock) and writes its
    own closed value."""
    from custom_components.versatile_thermostat import external_manager

    monkeypatch.setattr(external_manager, "UNDERLYING_HOOK_TIMEOUT_SEC", 0.05)
    bed = await set_up(hass, None)
    await open_the_valve(bed)

    async def hangs(request: Any) -> None:
        bed.manager.requests.append(request)
        await asyncio.sleep(30)

    bed.manager.async_before_valve_write = hangs  # type: ignore[method-assign]
    await bed.demand(4)
    assert len(bed.manager.requests) == 1
    assert bed.numbers.written_to(OPENING, CLOSING) == CLOSED
    assert bed.manager.commands[-1].written_by_plugin is False


# --- Fact 34: two valves in a room ---------------------------------------------------------------


async def test_fact_34_two_valves_in_one_room_are_asked_once_each_with_their_own_entities(
    hass: HomeAssistant, freezer: Any
) -> None:
    """A room with two valves: VT asks once for each, in turn, with each one's own opening,
    closing and head entity. Held for the first and ``None`` for the second: VT writes the second
    closed and the first stays open; the reports say which was whose."""
    bed = await set_up(hass, freezer, second=True)
    await bed.demand(50)
    assert bed.numbers.value(OPENING) == bed.numbers.value(SECOND_OPENING) == OPEN_AT_50
    bed.clear()

    def first_only(request: Any) -> ValveWriteDecision | None:
        return holds(request) if request.opening_degree_entity_id == OPENING else None

    bed.manager.answer = first_only
    await bed.demand(4)
    assert [
        (r.opening_degree_entity_id, r.closing_degree_entity_id, r.climate_entity_id)
        for r in bed.manager.requests
    ] == [(OPENING, CLOSING, HEAD), (SECOND_OPENING, SECOND_CLOSING, SECOND_HEAD)]
    assert bed.numbers.written_to(OPENING, CLOSING) == []
    assert bed.numbers.written_to(SECOND_OPENING, SECOND_CLOSING) == [
        (SECOND_OPENING, 0.0),
        (SECOND_CLOSING, 100.0),
    ]
    assert bed.numbers.value(OPENING) == OPEN_AT_50
    assert bed.numbers.value(SECOND_OPENING) == 0
    assert [(c.opening_degree_entity_id, c.written_by_plugin) for c in bed.manager.commands] == [
        (OPENING, True),
        (SECOND_OPENING, False),
    ]
