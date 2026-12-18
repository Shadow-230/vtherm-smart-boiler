"""W33-D6: what the journal is told of the outdoor cut-off — "one entry where holding starts and
one where it ends, with the value and its source; nothing inside the band" — and when it is not
told anything (``journal._cutoff_told``).

The journal is told the cut-off only while control holds the boiler and applies it: switching
control off while holding journals no end; control switched on while the cut-off already holds
journals one start; the recognition period, writes blocked and a failed control step journal
nothing (the cut-off then only "would hold"); outdoors below the band after a hold journals one
end, its cause ``below``. Written from the plan; each scenario reads the journal as the page and
the assistants do (``journal_view``), and asserts also what is written to the boiler.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler.websocket_api import journal_view

from .test_control import (  # the rig fixture comes with them
    Rig,
    add_current_entry,
    not_started,
    options,
    rig,  # noqa: F401
    set_up,
    started,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

START, END = "cutoff_start", "cutoff_end"
SENSOR = "outdoor_cutoff"


def told(rig: Rig) -> list[dict[str, Any]]:
    """The cut-off's entries of the journal as the page and the assistants read them, in time
    order. (Read in process: a websocket kept across minutes of the frozen clock is closed.)"""
    assert rig.entry is not None
    view = journal_view(rig.entry.runtime_data, None)
    assert view is not None
    entries: list[dict[str, Any]] = view["entries"]
    return [e for e in entries if e["kind"] in (START, END)]


def kinds_told(rig: Rig) -> list[str]:
    return [e["kind"] for e in told(rig)]


def status(rig: Rig) -> str | None:
    value = rig.state("sensor", "control_state").attributes["outdoor_cutoff"]
    return None if value is None else str(value)


def lit(rig: Rig, since: int) -> bool:
    """Whether the gateway was told heating on after the call count ``since``."""
    return ("ch", True) in rig.gateway.calls[since:]


async def holding(rig: Rig, *, on: bool = True) -> Any:
    """A warm day (25 °C outdoors), the entry set up and — with ``on`` — control switched on and
    run two minutes: holding, one start journaled."""
    rig.outdoor = 25.0
    rig.live()
    entry = add_current_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    if on:
        await rig.switch(True)
        await rig.advance(130)
        assert status(rig) == "holding"
        assert rig.state("binary_sensor", SENSOR).state == "on"
        assert kinds_told(rig) == [START]
    return entry


async def test_control_switched_off_while_holding_journals_no_end(rig: Rig) -> None:
    """Off hands the boiler back as always; the journal is told no end (the cut-off is not what
    ended — control did), and switched on again in the same hold there is no second start."""
    await holding(rig)
    [first] = told(rig)
    assert (first["value"], first["threshold"], first["reasons"]) == (25.0, 20.0, ["sensor"])
    await rig.switch(False)
    await rig.advance(120)
    assert rig.state("binary_sensor", SENSOR).state == "off"  # control holds nothing off now
    assert status(rig) == "holding"  # the state is still worked out: "would hold"
    assert kinds_told(rig) == [START]
    sent = len(rig.gateway.calls)
    await rig.switch(True)
    await rig.advance(130)
    assert rig.state("binary_sensor", SENSOR).state == "on"
    assert not lit(rig, sent)  # held off again, nothing heats
    assert kinds_told(rig) == [START]


async def test_control_switched_on_while_it_already_holds_journals_one_start(rig: Rig) -> None:
    """Control off on a warm day: the cut-off would hold, and the journal is told nothing. Control
    switched on: one start — with the outdoor value, its source and the threshold — and no more
    however long it holds."""
    await holding(rig, on=False)
    await rig.advance(120)
    assert status(rig) == "holding"
    assert rig.state("binary_sensor", SENSOR).state == "off"
    assert told(rig) == []
    sent = len(rig.gateway.calls)
    await rig.switch(True)
    await rig.advance(130)
    assert rig.state("binary_sensor", SENSOR).state == "on"
    [entry] = told(rig)
    assert entry["kind"] == START
    assert entry["value"] == pytest.approx(25.0)
    assert entry["threshold"] == pytest.approx(20.0)
    assert entry["reasons"] == ["sensor"]
    await rig.advance(1800, step=60)
    assert kinds_told(rig) == [START]
    assert not lit(rig, sent)


async def test_the_recognition_period_journals_nothing(rig: Rig) -> None:
    """VT's thermostat shown as not started again: a recognition period, in which control holds
    its last command and decides nothing new — the cut-off only "would hold" (the binary sensor
    off, the reason ``zones_recognition``). The journal is told no end then, and no second start
    once the period is over: it is one hold."""
    await holding(rig)
    not_started(rig)
    sent = len(rig.gateway.calls)
    for _ in range(6):
        await rig.advance(10)
        attributes = rig.state("sensor", "control_state").attributes
        assert attributes["reasons"] == ["zones_recognition"]
        assert status(rig) == "holding"
        assert rig.state("binary_sensor", SENSOR).state == "off"
        assert kinds_told(rig) == [START]
    started(rig)
    await rig.advance(60)
    assert rig.state("binary_sensor", SENSOR).state == "on"
    assert kinds_told(rig) == [START]
    assert not lit(rig, sent)


async def test_a_reload_while_holding_journals_the_start_once_applied(rig: Rig) -> None:
    """After a reload the state starts "not holding" (nothing is stored); the first look that
    finds it holding and applied is journaled as a start — one — and still no end."""
    entry = await holding(rig)
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(300, step=10)
    assert rig.state("binary_sensor", SENSOR).state == "on"
    assert kinds_told(rig) == [START, START]


async def test_writes_blocked_journal_nothing(rig: Rig) -> None:
    """Another controller holds the boiler's setpoint: writes stop for a step and the plugin
    steps aside (the latch and the safe hand-back). The cut-off still reads warm, but control is
    not the one holding the boiler: the journal is told no end — and no start either."""
    await holding(rig)
    rig.gateway.forced = 60.0  # another controller writes and keeps its value
    seen: list[str] = []
    for _ in range(30):
        await rig.advance(10)
        seen.append(rig.state("sensor", "control_state").state)
        assert kinds_told(rig) == [START]
        if seen[-1] == "handed_back":
            break
    assert seen[-1] == "handed_back"  # it stepped aside
    assert rig.state("binary_sensor", SENSOR).state == "off"
    await rig.advance(120)
    assert kinds_told(rig) == [START]


async def test_a_failed_control_step_journals_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The step raises: control hands the boiler back and blocks until it is switched off and on.
    The cut-off is not told as ended (nor as started again) by a step that did not run."""
    await holding(rig)

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(control_module, "loop_step", broken)
    await rig.advance(10)
    assert rig.state("binary_sensor", "alarm_control_error").state == "on"
    assert rig.state("binary_sensor", SENSOR).state == "off"
    await rig.advance(120)
    assert kinds_told(rig) == [START]


async def test_below_the_band_after_a_hold_journals_one_end_with_its_cause(rig: Rig) -> None:
    """Inside the band (19.5 °C; threshold 20, band 1) nothing is journaled and heating stays
    held off; at 19 °C one end, its cause ``below``, with the value and the threshold; VT's call
    heats from then on. Back inside the band, nothing; above the threshold, a new start."""
    await holding(rig)
    sent = len(rig.gateway.calls)
    rig.outdoor = 19.5
    await rig.advance(180)
    assert status(rig) == "holding"
    assert not lit(rig, sent)
    assert kinds_told(rig) == [START]
    rig.outdoor = 19.0
    await rig.advance(180)
    assert status(rig) == "below"
    assert lit(rig, sent)  # VT calls: heating follows it
    assert rig.state("binary_sensor", SENSOR).state == "off"
    entries = told(rig)
    assert [e["kind"] for e in entries] == [START, END]
    ended = entries[1]
    assert ended["cause"] == "below"
    assert ended["value"] == pytest.approx(19.0)
    assert ended["threshold"] == pytest.approx(20.0)
    assert ended["reasons"] == ["sensor"]
    rig.outdoor = 19.5
    await rig.advance(180)
    assert kinds_told(rig) == [START, END]  # in the band from below: nothing
    rig.outdoor = 20.5
    await rig.advance(180)
    assert kinds_told(rig) == [START, END, START]
