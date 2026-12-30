"""The event loop's clock under a frozen time (W65 C, ``plan-w65-faster-tests.md``).

asyncio runs a timer due before ``time() + _clock_resolution``. The tests freeze the clock at the
date in seconds, so large that adding the usual 1e-9 s changes nothing: a timer due exactly now
never runs, and the loop polls again with no wait — empty turns, one worker made 470 684 of them,
all for Home Assistant's delayed writes. The integration tests' conftest puts the loop's
resolution at ``LOOP_CLOCK_RESOLUTION_S`` for every test.

Everything here counts turns of the loop (``asyncio.sleep(0)``), never waits for a time: the
clock is frozen, so a timer that is not due stays not due however many turns pass. Every timer is
cancelled at the end, and each test is bounded.
"""

from __future__ import annotations

import asyncio
import math
from datetime import datetime
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from .conftest import LOOP_CLOCK_RESOLUTION_S

pytestmark = pytest.mark.timeout(60)

# What asyncio sets on a loop of its own: the resolution of the monotonic clock, 1 ns on Linux.
PYTHON_CLOCK_RESOLUTION_S = 1e-9
FAULT_TURNS = 1000
PROMPT_TURNS = 10


async def turns(count: int) -> None:
    """``count`` turns of the running loop, counted, no wait."""
    for _ in range(count):
        await asyncio.sleep(0)


def frozen_now(loop: asyncio.AbstractEventLoop) -> float:
    """The loop's time, which must stand still under the frozen clock, or a test of a timer due
    exactly now would mean nothing."""
    now = loop.time()
    assert loop.time() == now, "the loop's clock is not frozen"
    return now


def test_the_constant_is_above_the_frozen_clocks_step_and_far_under_a_millisecond() -> None:
    """A resolution under the frozen clock's smallest step would change nothing again; one near a
    millisecond would run timers early. The date in seconds is about 1.8e9: its step is ~2.4e-7."""
    step = math.ulp(1.8e9)
    assert LOOP_CLOCK_RESOLUTION_S > 10 * step
    assert LOOP_CLOCK_RESOLUTION_S > PYTHON_CLOCK_RESOLUTION_S
    assert LOOP_CLOCK_RESOLUTION_S <= 1e-4


async def test_the_loop_a_test_runs_on_holds_the_resolution(hass: HomeAssistant) -> None:
    """After Home Assistant's own set-up made its instance on the loop, the loop still has it."""
    assert hass.loop is asyncio.get_running_loop()
    assert hass.loop._clock_resolution == LOOP_CLOCK_RESOLUTION_S  # type: ignore[attr-defined]


async def test_a_plain_async_test_has_it_too() -> None:
    loop = asyncio.get_running_loop()
    assert loop._clock_resolution == LOOP_CLOCK_RESOLUTION_S  # type: ignore[attr-defined]


def test_a_sync_test_has_it_too() -> None:
    """The fixture is an async one, yet sync tests run on its loop: the loop they would use."""
    loop = asyncio.get_event_loop()
    assert loop._clock_resolution == LOOP_CLOCK_RESOLUTION_S  # type: ignore[attr-defined]


@pytest.mark.parametrize("ago", [0.0, 1.0], ids=["exactly_now", "already_due"])
async def test_a_timer_due_at_the_frozen_time_runs_within_ten_turns(
    hass: HomeAssistant, freezer: Any, ago: float
) -> None:
    loop = hass.loop
    now = frozen_now(loop)
    fired: list[str] = []
    handle = loop.call_at(now - ago, fired.append, "ran")
    try:
        await turns(PROMPT_TURNS)
        assert fired == ["ran"]
    finally:
        handle.cancel()


async def test_home_assistants_call_later_of_no_delay_runs_within_ten_turns(
    hass: HomeAssistant, freezer: Any
) -> None:
    """Home Assistant's own timer helper, which the plugin uses, with no delay: due exactly at the
    frozen time. Its action is a callback, run on the loop: a plain function would go to a worker
    thread, whose end no number of turns waits for."""
    frozen_now(hass.loop)
    fired: list[str] = []

    @callback
    def ran(_now: datetime) -> None:
        fired.append("ran")

    cancel = async_call_later(hass, 0, ran)
    try:
        await turns(PROMPT_TURNS)
        assert fired == ["ran"]
    finally:
        cancel()


async def test_the_fault_itself_with_the_usual_resolution_a_timer_due_now_never_runs(
    hass: HomeAssistant, freezer: Any
) -> None:
    """With 1e-9 put back, the timer due exactly now has not run after 1000 turns. If this ever
    fails, Python or freezegun has cured the fault and the fix in the conftest can go."""
    loop = hass.loop
    loop._clock_resolution = PYTHON_CLOCK_RESOLUTION_S  # type: ignore[attr-defined]
    now = frozen_now(loop)
    fired: list[str] = []
    handle = loop.call_at(now, fired.append, "ran")
    try:
        await turns(FAULT_TURNS)
        assert fired == [], "the fault is cured: the fix of W65 C is not needed"
    finally:
        handle.cancel()


@pytest.mark.parametrize("later", [0.001, 0.01, 1.0, 60.0], ids=lambda s: f"{s}s")
async def test_a_timer_due_later_than_the_frozen_time_has_not_run_after_1000_turns(
    hass: HomeAssistant, freezer: Any, later: float
) -> None:
    """Negative: the fix runs nothing early — a timer due 1 ms or more after the frozen time stays
    waiting, however many turns pass."""
    loop = hass.loop
    now = frozen_now(loop)
    fired: list[str] = []
    handle = loop.call_at(now + later, fired.append, "ran")
    try:
        await turns(FAULT_TURNS)
        assert fired == []
        assert not handle.cancelled()
    finally:
        handle.cancel()


async def test_a_timer_due_later_runs_once_the_clock_reaches_it(
    hass: HomeAssistant, freezer: Any
) -> None:
    """The fix keeps the timer, only not early: the clock moved to its time, it runs."""
    loop = hass.loop
    now = frozen_now(loop)
    fired: list[str] = []
    handle = loop.call_at(now + 5.0, fired.append, "ran")
    try:
        await turns(PROMPT_TURNS)
        assert fired == []
        freezer.tick(5.0)
        await turns(PROMPT_TURNS)
        assert fired == ["ran"]
    finally:
        handle.cancel()


async def test_a_cancelled_timer_due_now_never_runs(hass: HomeAssistant, freezer: Any) -> None:
    """Negative: a timer cancelled before its turn is not run by the fix."""
    loop = hass.loop
    now = frozen_now(loop)
    fired: list[str] = []
    handle = loop.call_at(now, fired.append, "ran")
    handle.cancel()
    await turns(PROMPT_TURNS)
    assert fired == []
