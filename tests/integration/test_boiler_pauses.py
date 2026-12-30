"""W64 at control's level (``docs/en/development/plans/plan-w64-boiler-pause.md``, "Tests", "At
control's level"): "Gives no heat" in the boiler's own pauses writes nothing.

One house, one run of a boiler that burns, gives its pump a run-on, pauses with its pump standing
and burns again — made on the gateway's path and on a relay's, with the switch "Count the boiler's
own pauses" off, on, and on with the pump's signal lost, stale or stuck. All the runs give **the
same service calls at the same steps**, the same mode, reasons, setpoint, heat call and alarms:
only "Gives no heat" differs. Beside it: the sensor's state, ``reason`` and ``boiler_pauses``
through the run, a draw with priority in a pause, a Threshold helper of Home Assistant as the
pump, a restart in a pause, and the wrong inputs of the pump's signal.

The rig — the gateway, VT's zones and the boiler signals as fakes — is the control tests'. A run
is made on a fresh entry in the same Home Assistant, the clock set back to its start; the plugin's
service calls are counted at each step of 10 s, so that "the same calls at the same times" is
read, not assumed. A real VT with its activation delay is ``test_boiler_pauses_vt.py``.
"""

# The control tests' fixtures are imported by name: each test's parameter of that name is the
# fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import BOILER_ENTITIES
from .test_control import (  # noqa: F401
    SIGNALS,
    START,
    FakeRelay,
    Rig,
    add_entry,
    calling,
    options,
    relay,
    relay_options,
    rig,
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

PUMP = BOILER_ENTITIES[Signal.PUMP_RUNNING]
FLAME = BOILER_ENTITIES[Signal.FLAME]
HEATING_ACTIVE = BOILER_ENTITIES[Signal.CH_ACTIVE]
POWER = "sensor.pump_plug_power"  # a metering plug's power, for the Threshold helper
HELPER = "binary_sensor.pump_power_threshold"  # the helper made on it (its title's slug)
WATTS = {"unit_of_measurement": "W", "device_class": "power"}
STEP_S = 10

Script = tuple[tuple[str, int, bool, str], ...]
# The run of the boiler, in steps of 10 s: (name, seconds, flame, the boiler's own pump: "on" or
# "off"). A burn for heating, the pump's run-on after it (its overrun), then the boiler waits
# before it lights again with its pump standing, and burns once more.
SCRIPT: Script = (
    ("burn", 300, True, "on"),
    ("overrun", 90, False, "on"),
    ("pause", 780, False, "off"),
    ("burn_again", 120, True, "on"),
)
# The pause is told after a minute of both off (6 steps): these are the steps this file allows
# for the control step and the coordinator's look, either side of it.
OFF_FOR = 5  # steps of the pause in which the sensor is still off
ON_FROM = 9  # steps of the pause from which it is on

Extra = Callable[[Rig, str, int], Awaitable[None]]


def phases(script: Script) -> Iterator[tuple[str, bool, str]]:
    for name, seconds, flame, pump in script:
        for _ in range(seconds // STEP_S):
            yield name, flame, pump


@dataclass
class Run:
    """What one run showed, step by step."""

    calls: list[tuple[str, str, dict[str, Any]]] = field(default_factory=list)
    timing: list[int] = field(default_factory=list)  # the plugin's calls so far, at each step
    control: list[dict[str, Any]] = field(default_factory=list)  # all but "Gives no heat"
    sensor: list[tuple[str, str | None, str | None]] = field(default_factory=list)
    phase: list[str] = field(default_factory=list)
    attribute_present: list[bool] = field(default_factory=list)

    def told(self, name: str) -> list[tuple[str, str | None, str | None]]:
        return [s for s, p in zip(self.sensor, self.phase, strict=True) if p == name]

    def states(self, name: str) -> list[tuple[str, str | None]]:
        return [(s, r) for s, r, _ in self.told(name)]

    def history(self) -> list[tuple[str, str | None]]:
        """The sensor's state and reason, each change once."""
        found: list[tuple[str, str | None]] = []
        for state, reason, _ in self.sensor:
            if not found or found[-1] != (state, reason):
                found.append((state, reason))
        return found


PAUSE_ON = ("on", "boiler_pause")
OFF = ("off", None)


def alarms(rig: Rig) -> dict[str, str]:
    assert rig.entry is not None
    registry = er.async_get(rig.hass)
    found = {}
    for item in er.async_entries_for_config_entry(registry, rig.entry.entry_id):
        if "_alarm_" in item.unique_id and item.domain == "binary_sensor":
            state = rig.hass.states.get(item.entity_id)
            key = item.unique_id.split("_alarm_", 1)[1]
            found[key] = state.state if state is not None else "missing"
    return found


def snapshot(rig: Rig) -> dict[str, Any]:
    """Everything control shows but "Gives no heat": its mode, reasons, setpoint and whether
    heating is on, the heat call and every alarm."""
    state = rig.state("sensor", "control_state")
    return {
        "mode": state.state,
        "reasons": tuple(state.attributes["reasons"]),
        "target": state.attributes["target"],
        "heating_on": state.attributes["heating_on"],
        "called": rig.state("binary_sensor", "boiler_called").state,
        "alarms": alarms(rig),
    }


def with_pump(
    entry_options: dict[str, Any],
    count: Any,
    *,
    pump_entity: str = PUMP,
    swap: bool = False,
    **boiler: Any,
) -> dict[str, Any]:
    """The entry's options with the boiler's pump mapped, hot water with priority, and the
    switch: ``count`` ``None`` leaves it out, as an entry from before the update has it.
    ``swap``: the flame's entity picked as the pump and the pump's as the flame."""
    signals = entry_options["signals"]
    signals[Signal.PUMP_RUNNING.value] = pump_entity
    if swap:
        signals[Signal.FLAME.value], signals[Signal.PUMP_RUNNING.value] = (
            signals[Signal.PUMP_RUNNING.value],
            signals[Signal.FLAME.value],
        )
    entry_options["boiler"] |= {"type": "combi", "dhw_priority": True} | boiler
    if count is not None:
        entry_options["boiler"]["count_pauses"] = count
    return entry_options


def write_pump(rig: Rig, reading: str | None, via: str, entity: str = PUMP) -> None:
    """The pump's signal as the boiler's own pump says ``reading``, or as the variant spoils it:
    ``None`` writes nothing (a source gone silent). ``via``: the pump's entity itself, or the
    power of a plug the Threshold helper reads (45 W the pump, 3 W standing)."""
    if reading is None:
        return
    if via == "entity":
        rig.hass.states.async_set(entity, {"lost": "unavailable"}.get(reading, reading))
        return
    value = {"on": "45.0", "off": "3.0", "lost": "unavailable"}.get(reading, reading)
    rig.hass.states.async_set(POWER, value, WATTS)


def spoiled(variant: str, name: str, pump: str, index: int) -> str | None:
    """What the pump's signal reads at a step of a phase in each variant, the boiler's own pump
    being ``pump``."""
    if variant == "ok":
        return pump
    if variant == "lost":
        return "lost"
    if variant == "stuck_off":
        return "off"
    if variant == "stuck_on":
        return "on"
    if variant == "stale":  # it reports until the overrun is over, then goes silent
        return pump if name in ("burn", "overrun") else None
    if variant == "stale_in_pause":  # it reports "off" for a minute of the pause, then is silent
        return None if name == "pause" and index >= OFF_FOR + 1 else pump
    raise AssertionError(variant)


class Session:
    """A run in pieces: ``start`` an entry with the pump mapped and control on, ``go`` through a
    script — more than once, with something done between —, ``finish`` with control off and the
    entry gone."""

    def __init__(
        self,
        rig: Rig,
        count: Any,
        *,
        path: str = "gateway",
        variant: str = "ok",
        via: str = "entity",
        pump_entity: str = PUMP,
        swap: bool = False,
        heating_active: bool = False,
        priority: bool = True,
        unmapped: tuple[Signal, ...] = (),
        boiler: dict[str, Any] | None = None,
    ) -> None:
        self.rig, self.count, self.path = rig, count, path
        self.variant, self.via, self.pump_entity = variant, via, pump_entity
        self.swap, self.heating_active, self.priority = swap, heating_active, priority
        self.unmapped, self.boiler = unmapped, boiler or {}
        self.run = Run()
        self.entry: MockConfigEntry | None = None

    async def start(self, *, switch: bool = True) -> None:
        rig = self.rig
        rig.freezer.move_to(START)
        rig.gateway.calls.clear()
        assert rig.spy is not None
        rig.spy.calls.clear()
        rig.spy.contexts.clear()
        rig.flame, rig.dhw = False, False
        calling(rig, True)
        rig.zones.set_helper("on")
        rig.hass.states.async_set(PUMP, "off")
        rig.hass.states.async_set(POWER, "3.0", WATTS)
        rig.hass.states.async_set(HEATING_ACTIVE, "off")
        flame_entity = PUMP if self.swap else FLAME
        if self.path == "gateway":
            made = options(rig.zones)
        else:
            made = relay_options(rig.zones, (*SIGNALS, Signal.PUMP_RUNNING))
        if self.heating_active:
            made["signals"][Signal.CH_ACTIVE.value] = HEATING_ACTIVE
        with_pump(
            made,
            self.count,
            pump_entity=self.pump_entity,
            swap=self.swap,
            dhw_priority=self.priority,
            **self.boiler,
        )
        assert made["signals"][Signal.FLAME.value] == flame_entity
        for gone in self.unmapped:  # a signal taken out of the settings later
            made["signals"].pop(gone.value, None)
        self.entry = add_entry(rig, made)
        if self.path == "gateway":
            await set_up(rig, self.entry)
        else:
            assert await rig.hass.config_entries.async_setup(self.entry.entry_id)
            await rig.hass.async_block_till_done()
            rig.entry = self.entry
        if switch:
            await rig.switch(True)

    async def go(self, script: Script, extra: Extra | None = None) -> None:
        rig = self.rig
        assert rig.entry is not None
        assert rig.spy is not None
        seen: dict[str, int] = {}
        for name, flame, pump in phases(script):
            index = seen.get(name, 0)
            seen[name] = index + 1
            rig.flame = flame
            reading = spoiled(self.variant, name, pump, index)
            # With the entities swapped the plugin reads this entity as the flame and the rig's
            # flame entity as the pump: the boiler's truth is written as it always is.
            write_pump(rig, reading, self.via, self.pump_entity)
            if self.heating_active:
                rig.hass.states.async_set(HEATING_ACTIVE, "on" if flame else "off")
            if extra is not None:
                await extra(rig, name, index)
            await rig.entry.runtime_data.async_refresh()
            await rig.advance(STEP_S)
            self.record(name)

    def record(self, name: str) -> None:
        rig = self.rig
        assert rig.spy is not None
        self.run.phase.append(name)
        self.run.timing.append(len(rig.spy.plugin_calls()))
        self.run.control.append(snapshot(rig))
        sensor = rig.state("binary_sensor", "no_heat")
        self.run.sensor.append(
            (sensor.state, sensor.attributes.get("reason"), sensor.attributes.get("boiler_pauses"))
        )
        self.run.attribute_present.append("boiler_pauses" in sensor.attributes)

    async def finish(self) -> Run:
        rig = self.rig
        assert rig.spy is not None
        assert self.entry is not None
        self.run.calls = rig.spy.plugin_calls()
        await rig.switch(False)
        await rig.hass.config_entries.async_remove(self.entry.entry_id)
        await rig.hass.async_block_till_done()
        return self.run


async def play(
    rig: Rig, count: Any, script: Script = SCRIPT, extra: Extra | None = None, **kw: Any
) -> Run:
    """One whole run on a fresh entry."""
    session = Session(rig, count, **kw)
    await session.start()
    await session.go(script, extra)
    return await session.finish()


def told_as_planned(run: Run) -> None:
    """What the sensor says through ``SCRIPT`` with the pump believed in time: off in the burn,
    in the run-on (``counted`` once the pump was seen on after the burn) and in the pause's first
    minute; on, ``boiler_pause``, from a minute into the pause and without a gap until the burner
    lights; off at once with it."""
    assert set(run.states("burn")) == {OFF}
    assert {s[2] for s in run.told("burn")[3:]} == {"waiting_for_pump"}
    assert set(run.states("overrun")) == {OFF}
    assert run.told("overrun")[0][2] == "waiting_for_pump"
    assert run.told("overrun")[-1][2] == "counted"
    pause = run.states("pause")
    assert set(pause[:OFF_FOR]) == {OFF}
    assert set(pause[ON_FROM:]) == {PAUSE_ON}, pause
    assert all(s[2] == "counted" for s in run.told("pause")[ON_FROM:])
    assert pause.index(PAUSE_ON) >= 1
    assert OFF not in pause[pause.index(PAUSE_ON) :]  # never "off" in between
    again = run.told("burn_again")
    assert {(s, r) for s, r, _ in again[2:]} == {OFF}
    assert {c for _, _, c in again[2:]} == {"counted"}


# --- the switch writes nothing and changes no status ---------------------------------------

VARIANTS = ["ok", "lost", "stale", "stale_in_pause", "stuck_off", "stuck_on"]


@pytest.mark.parametrize("path", ["gateway", "relay"])
@pytest.mark.parametrize("variant", VARIANTS)
async def test_the_switch_changes_no_write_and_no_status_but_the_sensor(
    rig: Rig, relay: FakeRelay, path: str, variant: str
) -> None:
    """R7: the same run — a burn, its run-on, a pause with the pump standing, a burn —, made with
    the switch off and with it on, with the pump's signal good, lost, stale or stuck: **the same
    service calls at the same steps**, the same mode, reasons, setpoint, heat call and alarms. The
    pause goes into the sensor and nowhere else."""
    off = await play(rig, False, path=path, variant=variant)
    on = await play(rig, True, path=path, variant=variant)
    assert off.calls
    assert on.calls == off.calls
    assert on.timing == off.timing
    assert on.control == off.control
    assert {s[:2] for s in off.sensor} == {OFF}, "nothing is told with the switch off"
    assert not any(off.attribute_present)
    assert all(on.attribute_present)


@pytest.mark.parametrize("path", ["gateway", "relay"])
async def test_a_run_is_repeatable_on_a_fresh_entry(rig: Rig, relay: FakeRelay, path: str) -> None:
    """The comparison above rests on it: the same run twice, the switch off, gives the same calls
    at the same steps and the same status."""
    first = await play(rig, False, path=path)
    second = await play(rig, False, path=path)
    assert first.calls
    assert (first.calls, first.timing, first.control, first.sensor) == (
        second.calls,
        second.timing,
        second.control,
        second.sensor,
    )


# --- the sensor, its reason and ``boiler_pauses`` through the run ------------------------------


@pytest.mark.parametrize("path", ["gateway", "relay"])
async def test_the_pause_is_told_after_a_minute_and_ends_with_the_burner(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R1, R2, R4, R5, R8: the pump seen running on after the first burn — ``boiler_pauses`` turns
    ``counted`` — the pause is told 60 s into it, as ``boiler_pause``, with no "off" between, and
    ends with the burner."""
    told_as_planned(await play(rig, True, path=path))


@pytest.mark.parametrize("count", [False, None])
@pytest.mark.parametrize("path", ["gateway", "relay"])
async def test_with_the_switch_off_nothing_is_told_and_there_is_no_attribute(
    rig: Rig, relay: FakeRelay, path: str, count: bool | None
) -> None:
    """R8, the default: the switch off, or an entry from before the update (no such option):
    "Gives no heat" never says ``boiler_pause`` and has no ``boiler_pauses`` attribute."""
    run = await play(rig, count, path=path)
    assert {s[:2] for s in run.sensor} == {OFF}
    assert {s[2] for s in run.sensor} == {None}
    assert not any(run.attribute_present)


@pytest.mark.parametrize("variant", ["lost", "stuck_off"])
async def test_a_pump_that_never_shows_a_run_on_leaves_the_sensor_as_today(
    rig: Rig, variant: str
) -> None:
    """R5, R8: a pump signal lost, or stuck at "off": no overrun is ever seen, the sensor is as
    today — off — through the whole run, and says so: ``waiting_for_pump``."""
    run = await play(rig, True, variant=variant)
    assert {s[:2] for s in run.sensor} == {OFF}
    assert {s[2] for s in run.sensor[3:]} == {"waiting_for_pump"}


@pytest.mark.parametrize("variant", ["stale", "stuck_on"])
async def test_a_pump_stale_or_stuck_on_is_never_a_pause(rig: Rig, variant: str) -> None:
    """R1, R4: a pump that goes silent after the overrun, or reads "on" for ever: never a pause."""
    run = await play(rig, True, variant=variant)
    assert {s[:2] for s in run.sensor} == {OFF}


async def test_a_stale_pump_in_a_pause_ends_it(rig: Rig) -> None:
    """R4: the pump reports "off" for a minute of the pause and then goes silent: the pause is told,
    and ends when its last word is older than the limit the source has earned — "not known" is not
    "off"; it does not stay on to the burner."""
    run = await play(rig, True, variant="stale_in_pause")
    pause = run.states("pause")
    assert PAUSE_ON in pause
    assert pause[-1] == OFF, pause
    assert OFF not in pause[pause.index(PAUSE_ON) :][:20]


@pytest.mark.parametrize("path", ["gateway", "relay"])
async def test_the_sensor_is_unavailable_while_control_is_off(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """The sensor does not exist for control off: unavailable, with the switch on too — and again
    after control is switched off."""
    session = Session(rig, True, path=path)
    await session.start(switch=False)
    await rig.advance(30)
    assert rig.state("binary_sensor", "no_heat").state == "unavailable"
    await rig.switch(True)
    await rig.advance(30)
    assert rig.state("binary_sensor", "no_heat").state == "off"
    await rig.switch(False)
    await rig.advance(30)
    assert rig.state("binary_sensor", "no_heat").state == "unavailable"
    await session.finish()


# --- hot water with priority in a pause --------------------------------------------------------


async def draw_in(rig: Rig, name: str, index: int) -> None:
    rig.dhw = name == "draw"


async def test_a_draw_whose_end_finds_both_off_leaves_the_pause_told_as_one(rig: Rig) -> None:
    """R3: a pause told, a draw with priority (``hot_water``), and its end finds the burner and the
    pump both off: the sensor's history has no "off" between the pause and the pause."""
    script: Script = (
        ("burn", 300, True, "on"),
        ("overrun", 90, False, "on"),
        ("pause", 240, False, "off"),
        ("draw", 60, True, "on"),
        ("after", 240, False, "off"),
    )
    run = await play(rig, True, script, draw_in)
    start = run.history().index(PAUSE_ON)
    assert run.history()[start:] == [PAUSE_ON, ("on", "hot_water"), PAUSE_ON], run.history()
    assert PAUSE_ON in run.states("pause")
    assert set(run.states("after")) == {PAUSE_ON}


async def test_a_draw_followed_by_the_pump_running_on_is_off_and_then_a_minute(rig: Rig) -> None:
    """The plan's table: after the draw the pump still runs on: off — the water still warms —, and
    the pause is told a minute after the pump stops."""
    script: Script = (
        ("burn", 300, True, "on"),
        ("overrun", 90, False, "on"),
        ("pause", 240, False, "off"),
        ("draw", 60, True, "on"),
        ("run_on", 90, False, "on"),
        ("after", 240, False, "off"),
    )
    run = await play(rig, True, script, draw_in)
    assert set(run.states("run_on")[1:]) == {OFF}
    after = run.states("after")
    assert set(after[:OFF_FOR]) == {OFF}
    assert set(after[ON_FROM:]) == {PAUSE_ON}


async def test_hot_water_without_priority_is_off_and_the_pause_counts_after_it(rig: Rig) -> None:
    """The plan's table: hot water without priority: the rooms keep their heat, the sensor stays
    off as today; the pause is told a minute after it."""
    script: Script = (
        ("burn", 300, True, "on"),
        ("overrun", 90, False, "on"),
        ("draw", 60, True, "on"),
        ("after", 240, False, "off"),
    )
    session = Session(rig, True, priority=False)
    await session.start()
    await session.go(script, draw_in)
    run = await session.finish()
    assert set(run.states("draw")) == {OFF}
    after = run.states("after")
    assert set(after[:OFF_FOR]) == {OFF}
    assert set(after[ON_FROM:]) == {PAUSE_ON}


# --- the wrong inputs of the pump's signal -----------------------------------------------------


async def test_heating_active_off_beside_the_pump_changes_nothing(rig: Rig) -> None:
    """R4: "Heating active" follows the flame on some boilers and never says the pump runs: with
    it mapped, off through the run-on and the pause, the pause is told as without it — and the
    switch writes nothing more."""
    plain = await play(rig, True)
    beside = await play(rig, True, heating_active=True)
    told_as_planned(beside)
    assert beside.sensor == plain.sensor
    assert beside.calls == plain.calls


async def test_the_flames_and_the_pumps_entities_swapped_tell_no_pause(rig: Rig) -> None:
    """R5, mixed-up: the user picked the flame's entity as the pump and the pump's as the flame.
    The pump then follows the burner, never runs on after it: never believed, no pause — and, as
    with the switch off, the same writes."""
    off = await play(rig, False, swap=True)
    on = await play(rig, True, swap=True)
    assert on.calls == off.calls
    assert on.timing == off.timing
    assert on.control == off.control
    assert {s[:2] for s in on.sensor} == {OFF}
    assert {s[2] for s in on.sensor[3:]} == {"waiting_for_pump"}


# --- signals taken out of the settings after the switch was turned on --------------------------


@pytest.mark.parametrize(
    "gone",
    [(Signal.PUMP_RUNNING,), (Signal.DHW_ACTIVE,), (Signal.PUMP_RUNNING, Signal.DHW_ACTIVE)],
)
async def test_a_signal_removed_later_leaves_the_stored_switch_with_no_effect(
    rig: Rig, gone: tuple[Signal, ...]
) -> None:
    """The settings show the switch only while the signals are there; one removed later leaves
    a stored "on" behind: it must tell no pause and write nothing more than with the switch
    off."""
    off = await play(rig, False, unmapped=gone)
    on = await play(rig, True, unmapped=gone)
    assert on.calls == off.calls
    assert on.timing == off.timing
    assert on.control == off.control
    assert PAUSE_ON not in {s[:2] for s in on.sensor}
    assert "boiler_pause" not in {s[1] for s in on.sensor}


async def test_a_pump_signal_removed_later_says_it_waits_for_the_pump(rig: Rig) -> None:
    """R8: without the pump's signal no overrun is ever seen: ``waiting_for_pump``."""
    run = await play(rig, True, unmapped=(Signal.PUMP_RUNNING,))
    assert {s[:2] for s in run.sensor} == {OFF}
    assert {s[2] for s in run.sensor[3:]} == {"waiting_for_pump"}


async def test_a_boiler_that_heats_no_hot_water_needs_no_hot_water_signal(rig: Rig) -> None:
    """R1: hot water known off — a boiler that heats none (and so maps no hot-water signal) is
    known off for good. The pause is told as with the signal on a combi."""
    run = await play(rig, True, unmapped=(Signal.DHW_ACTIVE,), boiler={"type": "single"})
    told_as_planned(run)


async def test_a_combi_without_a_hot_water_signal_tells_no_pause(rig: Rig) -> None:
    """R4: hot water is not known on a boiler that may heat it and has no signal for it: not
    known is not off — no pause, and the sensor says it waits (``waiting_for_pump``)."""
    run = await play(rig, True, unmapped=(Signal.DHW_ACTIVE,))
    assert PAUSE_ON not in {s[:2] for s in run.sensor}
    assert "boiler_pause" not in {s[1] for s in run.sensor}


# --- a Threshold helper as the pump ------------------------------------------------------------


async def add_threshold(rig: Rig, upper: float = 20.0) -> None:
    """A Threshold helper of Home Assistant on the plug's power: on above ``upper`` watts, with
    hysteresis 0 — what the plan's recipe says for a boiler that reports no pump."""
    rig.hass.states.async_set(POWER, "3.0", WATTS)
    entry = MockConfigEntry(
        domain="threshold",
        title="Pump power threshold",
        version=1,
        minor_version=2,
        options={"entity_id": POWER, "hysteresis": 0.0, "lower": None, "upper": upper},
    )
    entry.add_to_hass(rig.hass)
    assert await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert rig.hass.states.get(HELPER) is not None


async def test_the_threshold_helper_reads_the_plugs_power_as_the_pump(rig: Rig) -> None:
    """Home Assistant's helper on the plug's power, as the recipe has it: above the limit "on",
    below "off", an unreadable power "unknown" (no stale "off")."""
    await add_threshold(rig)
    states = rig.hass.states
    assert states.get(HELPER).state == "off"
    states.async_set(POWER, "45.0", WATTS)
    await rig.hass.async_block_till_done()
    assert states.get(HELPER).state == "on"
    for unreadable in ("unavailable", "unknown", "hello"):
        states.async_set(POWER, unreadable, WATTS)
        await rig.hass.async_block_till_done()
        assert states.get(HELPER).state in ("unknown", "unavailable"), unreadable
    states.async_set(POWER, "3.0", WATTS)
    await rig.hass.async_block_till_done()
    assert states.get(HELPER).state == "off"


@pytest.mark.parametrize("path", ["gateway", "relay"])
async def test_a_threshold_helper_on_a_power_sensor_serves_as_the_pump(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """D4: the helper picked as **Pump running**: the run above is told as with a pump entity of
    its own — and writes what it wrote with the switch off."""
    await add_threshold(rig)
    off = await play(rig, False, path=path, via="helper", pump_entity=HELPER)
    on = await play(rig, True, path=path, via="helper", pump_entity=HELPER)
    told_as_planned(on)
    assert (on.calls, on.timing, on.control) == (off.calls, off.timing, off.control)
    assert {s[:2] for s in off.sensor} == {OFF}


@pytest.mark.parametrize("bad", ["unavailable", "unknown", "hello", ""])
async def test_a_power_that_turns_unreadable_in_a_pause_ends_it_and_a_minute_begins_anew(
    rig: Rig, bad: str
) -> None:
    """R4: the plug's power unavailable, unknown or text for two steps in a pause: the helper turns
    unknown, the sensor is off at that step — "not known" is not "off" — and the pause is told
    again a minute after the power is back."""

    async def spoil(rig: Rig, name: str, index: int) -> None:
        if name == "pause" and index in (30, 31):
            rig.hass.states.async_set(POWER, bad, WATTS)

    await add_threshold(rig)
    run = await play(rig, True, extra=spoil, via="helper", pump_entity=HELPER)
    pause = run.states("pause")
    assert pause[29] == PAUSE_ON
    assert pause[31] == OFF, pause[28:40]
    assert set(pause[32 : 32 + OFF_FOR]) == {OFF}, pause[28:50]
    assert set(pause[32 + ON_FROM :]) == {PAUSE_ON}


async def test_a_steady_power_for_hours_keeps_the_pause_told(rig: Rig) -> None:
    """The recipe, "no age limit": the plug writes the same power for six hours — the helper is
    not written again — and the pause stays told: a steady standby power is never stale."""
    await add_threshold(rig)
    session = Session(rig, True, via="helper", pump_entity=HELPER)
    await session.start()
    await session.go((SCRIPT[0], SCRIPT[1], ("pause", 150, False, "off")))
    assert session.run.states("pause")[-1] == PAUSE_ON
    await rig.advance(6 * 3600, step=60)
    session.record("hours")
    assert session.run.states("hours") == [PAUSE_ON]
    assert rig.state("binary_sensor", "no_heat").attributes["boiler_pauses"] == "counted"
    await session.finish()


# --- control switched off, a restart -----------------------------------------------------------


async def test_switching_control_off_forgets_that_the_pump_was_seen(rig: Rig) -> None:
    """R5: belief is in memory only and cleared when control is switched off: after the pump had
    been seen running on, control off and on again — the pause is not told until an overrun was
    seen again, and ``boiler_pauses`` says ``waiting_for_pump``."""
    session = Session(rig, True)
    await session.start()
    await session.go(SCRIPT[:2])
    assert session.run.told("overrun")[-1][2] == "counted"
    await rig.switch(False)
    await rig.advance(30)
    await rig.switch(True)
    await session.go((("quiet", 600, False, "off"),))
    assert {s[:2] for s in session.run.told("quiet")} == {OFF}
    assert {s[2] for s in session.run.told("quiet")[3:]} == {"waiting_for_pump"}
    await session.go((("burn2", 120, True, "on"), ("over2", 90, False, "on")))
    assert session.run.told("over2")[-1][2] == "counted"
    await session.go((("pause2", 240, False, "off"),))
    assert set(session.run.states("pause2")[ON_FROM:]) == {PAUSE_ON}
    await session.finish()


async def test_a_restart_in_a_pause_is_as_today_until_an_overrun_is_seen(rig: Rig) -> None:
    """R5, the plan's "restart in a pause": the plugin reloaded while the pause is told — the
    sensor is not on at once (unknown until the start is over, then off) and says
    ``waiting_for_pump``; it is told again only after an overrun was seen and a minute of the
    pause."""
    session = Session(rig, True)
    await session.start()
    await session.go((*SCRIPT[:2], ("pause", 240, False, "off")))
    assert session.run.told("pause")[-1][:2] == PAUSE_ON
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert rig.state("binary_sensor", "no_heat").state != "on"
    await session.go((("restarted", 600, False, "off"),))
    restarted = session.run.told("restarted")
    assert {s[:2] for s in restarted[3:]} == {OFF}
    assert {s[2] for s in restarted[3:]} == {"waiting_for_pump"}
    await session.go(
        (("burn2", 120, True, "on"), ("over2", 90, False, "on"), ("pause2", 240, False, "off"))
    )
    assert session.run.told("over2")[-1][2] == "counted"
    assert set(session.run.states("pause2")[ON_FROM:]) == {PAUSE_ON}
    await session.finish()


# --- a long pause, a draw, VT's stop and a hand-back: the same writes (R7) -----------------------

LONG: Script = (
    ("burn", 300, True, "on"),
    ("overrun", 90, False, "on"),
    ("pause", 1860, False, "off"),  # over 30 minutes: "no sign the boiler heats" rises
    ("draw", 90, True, "on"),
    ("after", 300, False, "off"),
    ("vt_stop", 120, False, "off"),  # VT's central boiler stops calling
    ("vt_back", 300, False, "off"),
    ("burn2", 120, True, "on"),
    ("over2", 60, False, "on"),
    ("handed", 400, False, "off"),  # another controller takes the setpoint: handed back
)
NO_SIGN = "boiler_not_responding"  # the alarm "no sign the boiler heats"


# The alarm of the starts in the last hour reads the flame's known seconds of the hour, which the
# run before it in the same Home Assistant leaves behind: two runs with the switch off differ in
# it, whichever comes second. It says nothing of the switch, so it is left out of a comparison
# between runs — every other alarm, and the rest of control's status, is compared.
RUN_HISTORY_ALARMS = frozenset({"frequent_starts"})


def first_difference(a: Run, b: Run) -> tuple[int, str, dict[str, Any]] | None:
    """The first step at which two runs' control differs, with what differs there."""
    for index, (x, y) in enumerate(zip(a.control, b.control, strict=True)):
        found = {key: (x[key], y[key]) for key in x if x[key] != y[key] and key != "alarms"}
        found |= {
            f"alarm {key}": (x["alarms"][key], y["alarms"].get(key))
            for key in x["alarms"]
            if x["alarms"][key] != y["alarms"].get(key) and key not in RUN_HISTORY_ALARMS
        }
        if found:
            return index, a.phase[index], found
    return None


async def long_events(rig: Rig, name: str, index: int) -> None:
    if name == "burn" and index == 0:
        rig.flow = 30.0  # below the curve's setpoint: no sign of heat while the flame is out
    rig.dhw = name == "draw"
    if name == "vt_stop":
        calling(rig, False)
    if name == "vt_back" and index == 0:
        calling(rig, True)
    if name == "handed" and index == 3:
        assert rig.gateway is not None
        rig.gateway.forced = 60.0
    if name == "handed" and index == 30:
        assert rig.gateway is not None
        rig.gateway.forced = None  # the other controller is gone: the stop's hand-back can finish


async def test_the_long_run_is_repeatable_on_a_fresh_entry(rig: Rig) -> None:
    """The comparison below rests on it: the long run twice with the switch off gives the same
    calls at the same steps and the same status, alarms included."""
    first = await play(rig, False, LONG, long_events)
    second = await play(rig, False, LONG, long_events)
    assert first.calls
    assert first.calls == second.calls
    assert first.timing == second.timing
    assert first_difference(first, second) is None


async def test_a_long_pause_a_draw_vts_stop_and_a_hand_back_write_the_same_with_the_switch_on(
    rig: Rig,
) -> None:
    """R7, over the run's whole length: the pause held for over 30 minutes (the alarm "no sign the
    boiler heats" up in both runs, alike), a hot-water draw, VT's stop and its call again, a
    burn, and a hand-back: with the switch on the same service calls at the same steps, the same
    mode, reasons, setpoint, heat call and alarms as with it off. Only the sensor differs."""
    off = await play(rig, False, LONG, long_events)
    on = await play(rig, True, LONG, long_events)
    assert off.calls
    assert on.calls == off.calls
    assert on.timing == off.timing
    assert first_difference(off, on) is None
    for run in (off, on):
        paused = [c for c, p in zip(run.control, run.phase, strict=True) if p == "pause"]
        assert paused[-1]["alarms"][NO_SIGN] == "on"
        assert paused[0]["alarms"][NO_SIGN] == "off"
        assert [c["mode"] for c in run.control][-1] == "handed_back"
    history = on.history()
    assert PAUSE_ON in history
    assert ("on", "hot_water") in history
    assert ("on", "handed_back") in history
    assert PAUSE_ON not in off.history()
    assert {s[2] for s in on.told("pause")[ON_FROM:]} == {"counted"}


async def test_a_pause_over_30_minutes_is_told_on_through_the_whole_time(rig: Rig) -> None:
    """R3 with the alarm up: the sensor stays on, one gap, for the pause's whole 31 minutes."""
    on = await play(rig, True, LONG[:3], long_events)
    pause = on.states("pause")
    assert set(pause[ON_FROM:]) == {PAUSE_ON}
    assert on.control[-1]["alarms"][NO_SIGN] == "on"


# --- a control step that fails (R5, R7) --------------------------------------------------------


async def test_a_failed_control_step_forgets_what_was_believed(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R5: a control step that fails hands control back and what the pump's signal showed is no
    longer known: the sensor follows (``handed_back``) and ``boiler_pauses`` says
    ``waiting_for_pump``. While control stays stopped nothing counts; switched off and on, the
    next good overrun earns the belief again and the pause is told."""
    session = Session(rig, True)
    await session.start()
    await session.go((*SCRIPT[:2], ("pause", 240, False, "off")))
    assert session.run.told("pause")[-1][:2] == PAUSE_ON
    assert rig.state("binary_sensor", "no_heat").attributes["boiler_pauses"] == "counted"
    unit = rig.entry.runtime_data.control
    original = type(unit)._async_step

    async def broken(self: Any, now: float) -> None:
        raise RuntimeError("a bug")

    monkeypatch.setattr(type(unit), "_async_step", broken)
    await rig.advance(20)
    failed = rig.state("binary_sensor", "no_heat")
    assert (failed.state, failed.attributes["reason"]) == ("on", "handed_back")
    assert failed.attributes["boiler_pauses"] == "waiting_for_pump"
    monkeypatch.setattr(type(unit), "_async_step", original)
    # The step works again, control stays stopped: a burn and its run-on count for nothing.
    await session.go((("burn2", 120, True, "on"), ("over2", 90, False, "on")))
    still = rig.state("binary_sensor", "no_heat")
    assert still.attributes["boiler_pauses"] == "waiting_for_pump"
    assert still.state == "on"
    await rig.switch(False)
    await rig.advance(30)
    await rig.switch(True)
    await session.go(
        (("burn3", 120, True, "on"), ("over3", 90, False, "on"), ("pause3", 240, False, "off"))
    )
    assert session.run.told("over3")[0][2] == "waiting_for_pump"
    assert session.run.told("over3")[-1][2] == "counted"
    assert set(session.run.states("pause3")[ON_FROM:]) == {PAUSE_ON}
    await session.finish()
