"""W4 (``plan-w61-enough-flow.md``, "Restart, unload, crash"; contract
``research/2026-12-31-plan-w61/contract-pause.md``, A): the stored moment of the last stop in the
last command (``LastCommand.stopped_at``) and what a new session keeps of the pause.

Written from the plan and the contract, not from the code. The stored value is read back at a
restart, so every wrong shape of it is a boundary: it must read as "no stop known" — never raise,
never become a moment that keeps the house cold for a year.
"""

from __future__ import annotations

import math

import pytest

from custom_components.vtherm_smart_boiler.core.controller import ControlState
from custom_components.vtherm_smart_boiler.core.least_times import PauseState, PauseStatus
from custom_components.vtherm_smart_boiler.core.loop import (
    LastCommand,
    LoopState,
    new_session,
    parse_last_command,
    remember_command,
)

STOP = 1000.0
PAUSING = PauseState(PauseStatus.PAUSING, STOP, STOP + 300.0)


def stored(**changes: object) -> dict[str, object]:
    base: dict[str, object] = {"heating": False, "setpoint": 45.0, "at": 900.0, "rooms": True}
    base.update(changes)
    return base


# --- the stored form -------------------------------------------------------------------------


def test_the_last_command_stores_the_stop_and_reads_it_back() -> None:
    command = LastCommand(False, 45.0, 900.0, True, STOP)
    assert command.as_dict()["stopped_at"] == STOP
    assert parse_last_command(command.as_dict()) == command


def test_a_command_with_no_stop_stores_none() -> None:
    command = LastCommand(True, 45.0, 900.0, True)
    assert command.stopped_at is None
    assert command.as_dict()["stopped_at"] is None
    assert parse_last_command(command.as_dict()).stopped_at is None


def test_the_stop_is_the_last_field_and_the_old_keys_stay() -> None:
    keys = list(LastCommand(True, 1.0, 2.0).as_dict())
    assert keys == ["heating", "setpoint", "at", "rooms", "stopped_at"]


def test_a_store_of_an_earlier_version_has_no_stop() -> None:
    """Old stores hold no ``stopped_at``: read as "no stop known", the rest as it was."""
    old = {"heating": True, "setpoint": 45.0, "at": 900.0, "rooms": True}
    command = parse_last_command(old)
    assert command == LastCommand(True, 45.0, 900.0, True, None)
    older = {"heating": False, "setpoint": None, "at": 5.0}
    assert parse_last_command(older) == LastCommand(False, None, 5.0, None, None)


@pytest.mark.parametrize(
    "wrong",
    [
        math.nan,
        math.inf,
        -math.inf,
        "soon",
        "1000",
        "",
        True,
        False,
        [STOP],
        {"at": STOP},
        (STOP,),
        10**400,
        object(),
    ],
)
def test_a_wrong_stored_stop_reads_as_no_stop_and_the_rest_is_kept(wrong: object) -> None:
    """A stop that is no finite number is not a moment: no crash, no lost command."""
    command = parse_last_command(stored(stopped_at=wrong))
    assert command.stopped_at is None
    assert command.heating is False
    assert command.setpoint == 45.0
    assert command.at == 900.0
    assert command.rooms is True


@pytest.mark.parametrize("moment", [STOP, 0.0, -5.0, 3, 1.5e9, 1e12])
def test_a_finite_stored_stop_is_read_as_a_float(moment: float) -> None:
    """Whether it is in the past, the future or a year old is the controller's to judge."""
    command = parse_last_command(stored(stopped_at=moment))
    assert command.stopped_at == float(moment)
    assert isinstance(command.stopped_at, float)


@pytest.mark.parametrize("raw", [None, "a", 5, [], (), True, 1.5])
def test_a_last_command_that_is_no_mapping_still_raises(raw: object) -> None:
    """The stop does not loosen the rest: a store that is no mapping is refused as before."""
    with pytest.raises((TypeError, ValueError)):
        parse_last_command(raw)


@pytest.mark.parametrize(
    "wrong",
    [
        {"heating": "yes", "at": 1.0, "stopped_at": STOP},
        {"heating": None, "at": 1.0, "stopped_at": STOP},
        {"heating": 1, "at": 1.0, "stopped_at": STOP},
        {"heating": True, "at": math.nan, "stopped_at": STOP},
        {"heating": True, "at": "x", "stopped_at": STOP},
        {"heating": True, "stopped_at": STOP},
        {"heating": True, "at": 1.0, "setpoint": math.inf, "stopped_at": STOP},
    ],
)
def test_a_good_stop_does_not_save_a_command_that_is_wrong_otherwise(wrong: dict) -> None:
    with pytest.raises((TypeError, ValueError)):
        parse_last_command(wrong)


# --- remembering it --------------------------------------------------------------------------


def test_a_stop_given_is_kept_in_the_command() -> None:
    command, _ = remember_command(None, False, 45.0, 1000.0, True, STOP)
    assert command.stopped_at == STOP


def test_a_first_command_is_stored_at_once() -> None:
    assert remember_command(None, False, 45.0, 10.0, True, STOP)[1] is True


def test_a_new_stop_is_stored_at_once() -> None:
    """Heating goes off: the moment must reach the store before a crash (R17)."""
    before = LastCommand(True, 45.0, 0.0, True, None)
    command, save_now = remember_command(before, False, 45.0, 10.0, True, 10.0)
    assert save_now is True
    assert command.stopped_at == 10.0


def test_another_stop_is_stored_at_once_though_the_rest_is_the_same() -> None:
    before = LastCommand(False, 45.0, 0.0, True, 5.0)
    assert remember_command(before, False, 45.0, 20.0, True, 19.0)[1] is True


def test_the_same_stop_again_is_not_stored_again() -> None:
    before = LastCommand(False, 45.0, 0.0, True, STOP)
    command, save_now = remember_command(before, False, 45.0, 1100.0, True, STOP)
    assert save_now is False
    assert command.stopped_at == STOP


def test_the_stop_cleared_when_heat_comes_back_is_stored_at_once() -> None:
    """A stored stop with the boiler heating again would restart a pause that is over."""
    before = LastCommand(False, 45.0, 0.0, True, STOP)
    command, save_now = remember_command(before, True, 45.0, 1400.0, True, None)
    assert save_now is True
    assert command.stopped_at is None


def test_a_call_that_names_no_stop_is_as_it_was() -> None:
    """The old call (five arguments) stores no stop, and a ramp's small steps are as before."""
    before = LastCommand(True, 45.0, 0.0, True)
    command, save_now = remember_command(before, True, 45.5, 10.0, True)
    assert command.stopped_at is None
    assert save_now is False
    assert remember_command(before, True, 46.0, 10.0, True)[1] is True


# --- a new session ---------------------------------------------------------------------------


def test_a_new_session_keeps_the_pause_that_runs() -> None:
    """Control switched off and on inside a pause waits for its rest only (R16)."""
    state = LoopState(control=ControlState(pause=PAUSING))
    fresh = new_session(state, STOP + 100.0)
    assert fresh.control.pause == PAUSING
    assert fresh.control.pause.pausing


def test_a_new_session_keeps_the_pause_that_is_over_or_off() -> None:
    for pause in (
        PauseState(PauseStatus.FREE, STOP, None),
        PauseState(PauseStatus.OFF),
        PauseState(PauseStatus.INVALID),
    ):
        state = LoopState(control=ControlState(pause=pause))
        assert new_session(state, STOP + 100.0).control.pause == pause


def test_a_new_session_does_not_start_a_pause() -> None:
    fresh = new_session(LoopState(), 10.0)
    assert fresh.control.pause == PauseState()
    assert fresh.control.pause.stopped_at is None
    assert not fresh.control.pause.pausing
