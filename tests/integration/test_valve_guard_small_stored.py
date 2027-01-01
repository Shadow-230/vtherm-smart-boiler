"""W66 (``docs/en/development/plans/plan-w66-small-rooms.md``, S5): what a stored list of small
rooms, or (W67, F7) a stored list of rooms that keep the limits near freezing, that cannot be
used does to the boiler; W66's old tick is read by nobody.

Written from the plan, not from the code. Whatever is stored, the limit of open valves itself goes
on and no repair issue comes up: losing the boiler's protection for a bad list would be worse. Each
row is a run: the bathroom's relay calls alone, and the boiler heats or does not. What was left out
is in the log; with the limit off neither is read.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import logging
import math
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState

from .guard_support import issue
from .small_rooms_support import WAIT_REASON, small_house
from .test_control import Rig, rig  # noqa: F401
from .valve_guard_house import MINUTE, TOO_CLOSED, asking, quiet

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

BATH = "climate.fake_bath"
# W67 (F7): the rooms that keep the limits near freezing; W66's tick is read by nobody now.
KEPT, OLD_TICK = "valve_guard_frost_kept", "valve_guard_small_frost"
# Past the relay's opening time of 3 minutes: with no mark that counts, the bathroom has started.
OPEN = 5 * MINUTE


def told_in_log(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The plugin's own lines on the small rooms, at a level a user's log shows."""
    return [
        record.getMessage()
        for record in caplog.records
        if "vtherm_smart_boiler" in record.name
        and record.levelno >= logging.WARNING
        and "small" in record.getMessage().lower()
    ]


@pytest.mark.parametrize(
    ("stored", "alone", "log"),
    [
        (None, True, False),
        ([], True, False),
        ([BATH], False, False),
        (BATH, True, True),  # a text, though it names the room
        (7, True, True),
        (True, True, True),
        (math.nan, True, True),
        ({BATH: True}, True, True),
        ([None, 7, "", "  "], True, True),
        ([None, 7, "  ", BATH], False, True),  # the rest counts
        ([[BATH]], True, True),
        # No entity ID Home Assistant accepts, however near to the room's: left out, and logged.
        (["Climate.Fake_Bath"], True, True),
        ([f" {BATH} "], True, True),
        (["climate.fake bath"], True, True),
        (["climate.fake__bath"], True, True),
        (["Fake bath"], True, True),
        (["fake_bath"], True, True),
        (["Bathroom", BATH], False, True),
        ([BATH, BATH], False, False),  # the same twice counts once: nothing left out
        (["climate.gone"], True, False),  # a room that is no more: its mark does nothing
        (["sensor.fake_bath_temperature"], True, False),  # a foreign entity likewise
        (["climate.gone", BATH], False, False),
    ],
    ids=repr,
)
async def test_each_stored_list_and_whether_the_bathroom_may_heat_alone(
    rig: Rig, caplog: pytest.LogCaptureFixture, stored: Any, alone: bool, log: bool
) -> None:
    house = await small_house(rig, marked=stored)
    assert rig.entry is not None
    assert rig.entry.state is ConfigEntryState.LOADED
    await house.run(OPEN)
    assert house.heats() is alone
    assert house.lit() is alone
    assert house.held().state == ("off" if alone else "on")
    if not alone:
        assert house.told("reason") == WAIT_REASON
    assert issue(rig) is None  # the limit's own repair: nothing of it is out of use
    assert bool(told_in_log(caplog)) is log
    # The limit itself goes on: the relay off and a valve at 10 % hold as on any day.
    rig.hass.states.async_set("switch.fake_bath_relay_0", "off")
    rig.zones.set_valve("living", 10)
    asking(rig, "living")
    await house.run(3 * MINUTE)
    assert not house.heats()
    # The bathroom asks in its relay's off part: with no mark its relay would do, with it not.
    assert house.told("reason") == (TOO_CLOSED if alone else WAIT_REASON)
    quiet(rig, "bath")
    await house.run(3 * MINUTE)
    assert not house.heats()
    assert house.told("reason") == TOO_CLOSED  # now it is the one valve, mark or no mark
    house.only_own_calls()


def told_of_exceptions(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The plugin's own lines on the list of rooms that keep the limits near freezing."""
    return [
        record.getMessage()
        for record in caplog.records
        if "vtherm_smart_boiler" in record.name
        and record.levelno >= logging.WARNING
        and "near freezing" in record.getMessage().lower()
    ]


@pytest.mark.parametrize(
    ("stored", "alone", "log"),
    [
        (None, True, False),  # never written: every room lifts the limits near freezing
        ([], True, False),
        ([BATH], False, False),  # the bathroom keeps them: its mark holds as on any day
        (["climate.gone"], True, False),  # a room that is no more: nothing to keep
        (BATH, True, True),  # a text is no list: no exception, and it is told
        (7, True, True),
        (True, True, True),
        (math.nan, True, True),
        ({BATH: True}, True, True),
        ([None, 7, "", BATH], False, True),  # the rest counts
        (["Bathroom"], True, True),
    ],
    ids=repr,
)
async def test_each_stored_exception_list_and_whether_the_bathroom_heats_near_freezing(
    rig: Rig, caplog: pytest.LogCaptureFixture, stored: Any, alone: bool, log: bool
) -> None:
    """W67 (F7): below 7 °C a marked room that asks lifts the limits unless it is on the list of
    rooms that keep them; a list that cannot be used names none (the room lifts them) and the
    limit itself goes on."""

    def cold() -> None:
        asking(rig, "bath", 1.0, current_temperature=6.0, temperature=20.0)

    house = await small_house(rig, more=cold, **{KEPT: stored})
    await house.run(OPEN)
    assert house.heats() is alone
    assert house.lit() is alone
    assert bool(told_of_exceptions(caplog)) is log
    assert told_in_log(caplog) == []
    assert issue(rig) is None


async def test_the_old_tick_is_read_by_nobody(rig: Rig) -> None:
    """W66's stored "no" near freezing no longer keeps the mark (no migration): the room lifts
    the limits unless it is on the exception list."""

    def cold() -> None:
        asking(rig, "bath", 1.0, current_temperature=6.0, temperature=20.0)

    house = await small_house(rig, more=cold, **{OLD_TICK: False})
    await house.run(OPEN)
    assert house.heats()
    assert issue(rig) is None


@pytest.mark.parametrize("stored", [BATH, 7, [None, 7], [BATH]], ids=repr)
async def test_with_the_limit_off_neither_is_read_and_nothing_is_logged(
    rig: Rig, caplog: pytest.LogCaptureFixture, stored: Any
) -> None:
    house = await small_house(rig, marked=stored, guard=False, **{KEPT: stored})
    await house.run(OPEN)
    assert house.heats()
    assert told_in_log(caplog) == []
    assert issue(rig) is None


async def test_a_limit_that_cannot_be_used_holds_nothing_whatever_the_list_says(rig: Rig) -> None:
    """Mixed up: a good list beside a start sum that is no number: as today, no limit at all and
    its repair, not half of one."""
    house = await small_house(rig, start="high")
    await house.run(OPEN)
    assert house.heats()
    assert issue(rig) is not None
