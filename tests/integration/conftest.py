"""Integration tests: Home Assistant runs inside the test process (no instance, no network)."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

VENDOR_COMPONENTS = Path(__file__).resolve().parents[2] / "vendor" / "custom_components"

# How far ahead of its clock the tests' event loop looks for due timers (W65 C). asyncio runs a
# timer due before ``time() + _clock_resolution``; the frozen clock is the date in seconds, so
# large that adding the usual 1e-9 s changes nothing, and a timer due exactly now never runs while
# the loop polls with no wait (470 684 empty turns in one worker, all for Home Assistant's delayed
# writes). 1e-5 s is about 40 times that clock's smallest step and far under any delay the plugin
# sets.
LOOP_CLOCK_RESOLUTION_S = 1e-5

requires_vendor = pytest.mark.skipif(
    not (VENDOR_COMPONENTS / "versatile_thermostat").is_dir(),
    reason="vendor/ is not set up (docs/en/development/plans/plan-0.1.md, A5)",
)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_teardown(item: pytest.Item, nextitem: pytest.Item | None) -> Iterator[None]:
    """Home Assistant stops at every test's end, and the plugin's stop then waits up to
    ``STOP_REPORT_WAIT_S`` (10 s) for a device that reports late — which the fakes never do: 38
    tests idled 5 s each at their teardown when it was 5 s (2026-11-17). The wait is 0 from the
    teardown's start, before any fixture's finalizer stops Home Assistant; a test of the stop runs
    it in its body
    and keeps the wait. Put back after, unless the teardown set it itself (a test's
    ``monkeypatch`` undone)."""
    from custom_components.vtherm_smart_boiler import control

    left = control.STOP_REPORT_WAIT_S
    control.STOP_REPORT_WAIT_S = 0.0
    try:
        return (yield)
    finally:
        if control.STOP_REPORT_WAIT_S == 0.0:
            control.STOP_REPORT_WAIT_S = left


@pytest.fixture(autouse=True)
async def _loop_clock_resolution() -> None:
    """The running loop's clock resolution, ``LOOP_CLOCK_RESOLUTION_S`` (see its comment): a
    timer due exactly at the frozen time runs on the next turn of the loop. An async fixture, so
    it acts on the loop the test runs on, sync tests too, and after the loop was made."""
    asyncio.get_running_loop()._clock_resolution = LOOP_CLOCK_RESOLUTION_S


@pytest.fixture(autouse=True)
def _no_pause_between_recorder_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    """The full read pauses a quarter of a second after each read of the recorder, so Home
    Assistant's database stays free; the stand-ins answer at once, and a real pause costs seconds
    each: none here (a yield to the event loop still). Set in the constants, which import
    nothing: importing the coordinator this early would load Home Assistant's helpers before a
    test's frozen clock, and change how its timers follow it."""
    from custom_components.vtherm_smart_boiler import const

    monkeypatch.setattr(const, "HISTORY_READ_PAUSE_S", 0.0)


@pytest.fixture(autouse=True)
def _one_entry_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    """P-125, T11: the integration allows one entry (``single_config_entry``), so a test never
    sets one up beside another that runs — Home Assistant's own flow would refuse it, and what
    only ever meets one entry would pass untested."""
    from homeassistant.config_entries import ConfigEntries, ConfigEntryState

    from custom_components.vtherm_smart_boiler.const import DOMAIN

    original = ConfigEntries.async_setup

    async def async_setup(entries: ConfigEntries, entry_id: str, *args: Any, **kwargs: Any) -> bool:
        entry = entries.async_get_entry(entry_id)
        if entry is not None and entry.domain == DOMAIN:
            running = [
                other.entry_id
                for other in entries.async_entries(DOMAIN)
                if other.entry_id != entry_id and other.state is ConfigEntryState.LOADED
            ]
            assert not running, f"a second entry of a single-entry integration beside {running}"
        return await original(entries, entry_id, *args, **kwargs)

    monkeypatch.setattr(ConfigEntries, "async_setup", async_setup)


@pytest.fixture(autouse=True)
def _monitoring_period_skippable(monkeypatch: pytest.MonkeyPatch) -> None:
    """The days of data the diagnosis needs (2026-10-08: they hold nothing back) are the plugin's
    own, 7, with no field since I14.14: the integration tests judge at once — the value is
    lowered in its one place for them, as ``low_setpoint_off`` lifts decision 11's block; a test
    of the 7 days sets it back (``seven_days_of_data``)."""
    from custom_components.vtherm_smart_boiler import config

    monkeypatch.setattr(config, "MONITORING_DAYS", 0.0)


@pytest.fixture
def seven_days_of_data(monkeypatch: pytest.MonkeyPatch) -> None:
    """The diagnosis's 7 days of data, as the plugin has them, for a test of that wait."""
    from custom_components.vtherm_smart_boiler import config

    monkeypatch.setattr(config, "MONITORING_DAYS", 7.0)


@pytest.fixture
def hass_config_dir(tmp_path: Path) -> str:
    """Home Assistant's configuration directory: a fresh, empty one for each test under its
    ``tmp_path`` (inside ``.tmp/``). A file a test or the plugin writes there — a forecast week,
    a store — never lands in the shared test configuration inside ``.venv``, and nothing an
    earlier test left there is seen (Z1)."""
    config = tmp_path / "config"
    config.mkdir()
    return str(config)


@pytest.fixture
def boiler(hass):
    from .harness import FakeBoiler

    return FakeBoiler(hass)


@pytest.fixture
def zones(hass):
    from .harness import FakeZones

    return FakeZones(hass)


@pytest.fixture
def forecasts(hass):
    from .harness import FakeForecasts

    fake = FakeForecasts(hass)
    fake.register()
    return fake


@pytest.fixture
def blocking_calls(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """TB-22: Home Assistant's blocking-call detection, enabled as in production — with the
    calls it skips in tests (``open``, ``listdir``, ``scandir``, ``import_module``, ...) — and
    every blocking call it catches in the event loop collected, whether it would raise or only
    log: the plugin may catch the error, so the test reads the list."""
    import traceback

    from homeassistant import block_async_io
    from homeassistant.util import loop

    found: list[str] = []
    original = loop.raise_for_blocking_call

    def collect(func: Any, check_allowed: Any = None, **kwargs: Any) -> None:
        if check_allowed is None or not check_allowed(kwargs):
            found.append(
                f"{func.__name__}{kwargs.get('args')}\n{''.join(traceback.format_stack())}"
            )
        original(func, check_allowed, **kwargs)

    monkeypatch.setattr(block_async_io, "_IN_TESTS", False)
    monkeypatch.setattr(loop, "_PREVIOUSLY_REPORTED", set())
    monkeypatch.setattr(loop, "raise_for_blocking_call", collect)
    assert not block_async_io._BLOCKED_CALLS.calls
    block_async_io.enable()
    try:
        yield found
    finally:
        for call in block_async_io._BLOCKED_CALLS.calls:
            setattr(call.object, call.function, call.original_func)
        block_async_io._BLOCKED_CALLS.calls.clear()
