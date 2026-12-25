"""J4's scenarios for a settings save that keeps control (``devenv/j4/run.py`` and ``paths.py``):
S3 on the stand-alone gateway and B7 on the gateway with a thermostat — the override held through
the save, no hand-back — and N12 on the entity path, where the same save still hands back. S3 runs
without the stand-alone instance's floor circuit behind its mixing valve — taken off first, put
back last, whatever fails — because a held valve refuses the carry by design (L57); S4 shows that
refusal with the floor's circuit in place: the same save hands back.

What each must prove is tested here against a scripted instance, not against the scenario's code:
the verdict of ``kept_through_save`` for every way the carry can fail alone, the settings put
back whatever fails, and registration. The runner's ``lib.py`` reads the test instances' access
data when imported, so a stand-in takes its place, as in ``tests/test_j4_scenarios.py``; a guard
fails any attempt to connect: nothing here reaches a host or a Home Assistant."""

from __future__ import annotations

import asyncio
import datetime as dt
import importlib
import socket
import sys
import types
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

J4 = Path(__file__).resolve().parents[1] / "devenv" / "j4"
OVERRIDE_SENSOR = "sensor.boiler_sim_persistent_writes"
SETPOINT = "number.boiler_sim_flow_setpoint"
START = 1_000_000.0
SLOPE = 0.5
STEPPED = round(SLOPE + 0.02, 2)  # what each scenario saves: the slope, a little changed
ABSENT: Any = object()  # an attribute Control state does not show
ENTRY_ID = "entry-boiler"
MIXING_FORM: dict[str, Any] = {"control": "mixing_valve"}


@pytest.fixture(autouse=True)
def no_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nothing in this file may open a connection to a host."""

    def refuse(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("the J4 tests connected to a host")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


@pytest.fixture
def j4(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, Any]]:
    """The runner's ``run`` and ``paths`` modules, loaded with a stand-in ``lib``."""
    lib = types.ModuleType("lib")
    lib.__dict__.update(
        CONTAINER="ha-test",
        DEPLOYED_COMMIT="0123456789abcdef0123456789abcdef01234567",
        HA=object,
        ROLE_ENTITY="input_text.j4_role",
        ROOT=J4.parents[1],
        SIGNALS=(),
        ssh=None,
    )
    monkeypatch.syspath_prepend(str(J4))
    before = set(sys.modules)
    monkeypatch.setitem(sys.modules, "lib", lib)
    paths = importlib.import_module("paths")
    yield sys.modules["run"], paths
    for name in set(sys.modules) - before:
        del sys.modules[name]


class Clock:
    """The runner's clock, moved only by its sleeps and waits: ``stretch`` is how many seconds
    one second of sleeping moves it, so a slow poll loop can be told from a fast one."""

    def __init__(self) -> None:
        self.now = START
        self.stretch = 1.0

    def time(self) -> float:
        return self.now


class _Asyncio:
    """``asyncio`` as the runner's modules see it, with a sleep that only moves the clock."""

    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    async def sleep(self, seconds: float) -> None:
        self._clock.now += seconds * self._clock.stretch
        await asyncio.sleep(0)  # let the other task run, as a real sleep does

    def __getattr__(self, name: str) -> Any:
        return getattr(asyncio, name)


class CarryHA:
    """The instance as the carry's proof reads it, scripted: the override sensor (lapsed at the
    polls named in ``lapse_at``, or absent), Control's two states, the simulator's setpoint
    commands, the plugin's journal and the Boiler page's curve; the entity path's captured service
    calls in ``calls``. Every read and write is noted; nothing connects."""

    def __init__(self, clock: Clock) -> None:
        self.clock = clock
        self.lapse_at: set[int] = set()
        self.sensor_missing = False
        self.control: object = "on"
        self.control_state: object = "heating"
        self.journal: list[str] = ["kept_at_save", "took_over"]
        self.commands: list[tuple[float, str, object]] = [
            (START + 12, "setpoint", 41.0),  # the final keep-alive of the old run
            (START + 31, "setpoint", 41.0),  # the new run's first write
            (START + 31, "ch", True),
        ]
        self.slope = SLOPE
        self.polls = 0
        self.calls: list[tuple[float, str, str, dict[str, Any]]] = []
        self.sim_calls: list[tuple[Any, ...]] = []
        self.journal_asks: list[dict[str, Any]] = []
        self.waits: list[float] = []
        self.events: list[tuple[Any, ...]] = []  # what the scenario did, in order
        self.ch_active = True  # the simulator's CH flag: False, the boiler never heats
        # Control state's ``mixing_circuits``: the states of the floor's drive, "script" for the
        # one that regulates from ``regulating_after`` seconds after START (None: never, "off"),
        # or any value to show as it is; ABSENT leaves the attribute out.
        self.mixing_circuits: Any = "script"
        self.regulating_after: float | None = 0.0
        self.drive_failed_until: float | None = None  # its write fails until then (None: never)
        self.until_asked: list[tuple[float, float]] = []  # (within, poll) of each wait

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        if entity_id == OVERRIDE_SENSOR:
            if self.sensor_missing:
                return None
            held = self.polls not in self.lapse_at
            self.polls += 1
            return {"state": "on", "attributes": {"override_active": held}}
        if entity_id == "control":
            return {"state": self.control, "attributes": {}}
        if entity_id == "control_state":
            attributes: dict[str, Any] = {}
            shown = self.mixing_circuits
            if shown == "script":
                regulating = (
                    self.regulating_after is not None
                    and self.clock.now >= START + self.regulating_after
                )
                shown = [{"drive": "valve", "state": "regulating" if regulating else "off"}]
                if self.drive_failed_until is not None:
                    # the state is set before the write: regulating, its write not through yet
                    failed = self.clock.now < START + self.drive_failed_until
                    shown[0]["drive_failed"] = failed
            if shown is not ABSENT:
                attributes["mixing_circuits"] = shown
            return {"state": self.control_state, "attributes": attributes}
        if entity_id == "binary_sensor.boiler_sim_ch_active":
            return {"state": "on" if self.ch_active else "off", "attributes": {}}
        return None

    def since(self, t: float, kind: str | None = None) -> list[tuple[float, str, object]]:
        """What the simulator has logged from ``t`` until now: a command is seen only once the
        clock has passed its time."""
        return [c for c in self.commands if t <= c[0] <= self.clock.now and kind in (None, c[1])]

    async def ws_cmd(self, payload: dict[str, Any]) -> Any:
        if payload["type"].endswith("/journal"):
            self.journal_asks.append(payload)
            return {"entries": [{"kind": kind} for kind in self.journal]}
        if payload["type"].endswith("/installation"):
            return {"curve": {"slope": self.slope}}
        raise AssertionError(f"unexpected command {payload}")

    async def call(self, *args: Any, **data: Any) -> None:
        self.sim_calls.append((*args, data))

    async def wait(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.events.append(("wait", seconds))
        self.clock.now += seconds

    async def until(self, predicate: Any, within: float, poll: float = 2.0) -> float | None:
        """The runner's wait for a state, on the scripted clock: the predicate read every
        ``poll`` seconds while the clock moves, up to ``within``; None where it never held."""
        self.until_asked.append((within, poll))
        began = self.clock.now
        while self.clock.now - began < within:
            if await predicate():
                return self.clock.now - began
            self.clock.now += poll
        return None

    async def entry(self, domain: str, title: str | None = None) -> dict[str, Any]:
        assert domain == "vtherm_smart_boiler"
        return {"entry_id": ENTRY_ID}

    async def rest(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        raise AssertionError("the floor's set-up is stubbed: nothing reads the REST API here")


class Floor:
    """The stand-alone instance's second circuit as the options show it (``form``: None where the
    entry has none) and as the scenarios take it off and put it back: each change noted in the
    run's ``events``, nothing saved anywhere."""

    def __init__(self, events: list[tuple[Any, ...]]) -> None:
        self.events = events
        self.form: dict[str, Any] | None = dict(MIXING_FORM)
        self.removal_raises = False
        self.asked: list[tuple[str, str]] = []
        # The curve save (``setup_instance.enter_mixing_curve``): the argument of each call, and
        # what it answers (True: stored, False: not stored, an exception: raised).
        self.curve_args: list[Any] = []
        self.curve_answer: Any = True

    async def shown(self, _rest: Any, entry_id: str, item: str) -> dict[str, Any] | None:
        self.asked.append((entry_id, item))
        return self.form

    async def circuit_options(self, _r: Any, changes: dict[str, Any], item: str) -> None:
        self.events.append(("remove", changes, item))
        if self.removal_raises:
            raise RuntimeError("the options did not save the removal")
        self.form = None

    async def ensure(self, _rest: Any, entry_id: str, role: str) -> bool:
        self.events.append(("add", entry_id, role))
        self.form = dict(MIXING_FORM)
        return True

    async def curve(self, page: Any) -> Any:
        self.events.append(("curve",))
        self.curve_args.append(page)
        if isinstance(self.curve_answer, Exception):
            raise self.curve_answer
        return self.curve_answer


SAVE_LINE = "The settings save hands the boiler back"


def refusal(reason: str, level: str = "WARNING") -> str:
    """A line of the plugin's log as the save's hand-back writes it."""
    return (
        f"2026-12-16 10:00:00.000 {level} (MainThread) [custom_components.vtherm_smart_boiler] "
        f"{SAVE_LINE}: {reason}"
    )


def plugin_line(reason: str) -> str:
    """The plugin's line exactly as its log writes it: an INFO, the reason in parentheses."""
    return (
        "2026-12-16 14:00:23.123 INFO (MainThread) [custom_components.vtherm_smart_boiler] "
        f"{SAVE_LINE} ({reason})"
    )


class Log:
    """The test Home Assistant's log as ``paths.save_refusals`` reads it over SSH, scripted: the
    command asked is noted, the text answered is ``text`` (``raises``: the read fails). Nothing
    connects."""

    def __init__(self) -> None:
        self.text = refusal("mixing_holding")  # the floor's valve held: the reason S4 wants
        self.raises = False
        self.commands: list[str] = []

    def ssh(self, command: str) -> str:
        self.commands.append(command)
        if self.raises:
            raise RuntimeError("the log could not be read")
        return self.text


@pytest.fixture
def world(j4: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch) -> types.SimpleNamespace:
    """The two runner modules on a clock of their own, a scripted instance and a run on it."""
    run, paths = j4
    clock = Clock()
    ha = CarryHA(clock)
    for module in (run, paths):
        monkeypatch.setattr(module, "time", types.SimpleNamespace(time=clock.time))
    monkeypatch.setattr(run, "asyncio", _Asyncio(clock))
    walks: list[dict[str, Any]] = []

    class Instance(run.Run):
        """The run, without the form walks and the reload's wait: each is only noted."""

        def __init__(self) -> None:
            super().__init__(ha, {})
            self.switched: list[bool] = []
            self.options_saved: list[dict[str, Any]] = []

        async def switch(self, on: bool, refusal_ok: bool = False) -> dict[str, Any]:
            self.switched.append(on)
            ha.events.append(("switch", on))
            return {}

        async def options(self, **changes: Any) -> dict[str, Any]:
            self.options_saved.append(changes)
            return {}

    async def rooms_calling(*_args: Any, **_kwargs: Any) -> None:
        ha.events.append(("rooms",))

    async def slope(_r: Any) -> float:
        return SLOPE

    monkeypatch.setattr(run, "page_slope", slope)
    monkeypatch.setattr(paths, "page_slope", slope)
    monkeypatch.setattr(paths, "rooms_call", rooms_calling)
    floor = Floor(ha.events)
    monkeypatch.setattr(paths, "options_shown", floor.shown)
    monkeypatch.setattr(paths, "_circuit_options", floor.circuit_options)
    monkeypatch.setattr(paths, "ensure_mixing_circuit", floor.ensure)
    monkeypatch.setattr(paths, "enter_mixing_curve", floor.curve)
    log = Log()
    monkeypatch.setattr(paths, "ssh", log.ssh)
    return types.SimpleNamespace(
        log=log,
        run=run,
        paths=paths,
        clock=clock,
        ha=ha,
        r=Instance(),
        walks=walks,
        Instance=Instance,
        floor=floor,
        events=ha.events,
    )


def failed(r: Any) -> list[str]:
    return [n for n in r.notes if n.startswith("FAIL")]


async def noop_save() -> None:
    await asyncio.sleep(0)


# --- registration --------------------------------------------------------------------------------


def test_the_carry_scenarios_are_registered_for_their_roles(j4: tuple[Any, Any]) -> None:
    run, paths = j4
    assert run.SCENARIOS["S3"] is paths.S3
    assert run.SCENARIOS["S4"] is paths.S4
    assert run.SCENARIOS["B7"] is run.B7
    assert run.SCENARIOS["N12"] is paths.N12
    assert run.scenario_roles("S3") == {"standalone"}
    assert run.scenario_roles("S4") == {"standalone"}
    assert run.scenario_roles("B7") == {"gateway"}
    assert run.scenario_roles("N12") == {"entity"}
    assert "S3" in run.STANDALONE
    assert "S4" in run.STANDALONE
    assert "B7" not in run.STANDALONE
    assert "N12" not in run.STANDALONE
    assert paths.STANDALONE_ROLE == "standalone"


@pytest.mark.parametrize(
    ("sid", "topology", "drift"),
    [
        ("S3", "gateway_standalone", False),
        ("S3", "gateway_with_thermostat", True),  # S3 on the thermostat topology: not run
        ("S4", "gateway_standalone", False),
        ("S4", "gateway_with_thermostat", True),
        ("S4", None, True),
        ("B7", "gateway_with_thermostat", False),
        ("B7", "gateway_standalone", True),
        ("S3", None, True),
    ],
)
def test_the_carry_scenarios_need_their_gateway_topology(
    j4: tuple[Any, Any], sid: str, topology: str | None, drift: bool
) -> None:
    run, _paths = j4
    control = {"write_path": "opentherm_gw", "topology": topology}
    assert bool(run.topology_drift(control, sid)) is drift


def test_the_watch_outlasts_the_simulators_lapse(j4: tuple[Any, Any]) -> None:
    """The simulator lapses the gateway's override at 60 s: a watch shorter would miss a carry
    that failed to take over in time."""
    run, _paths = j4
    assert run.CARRY_WATCH_S > 60


# --- kept_through_save's verdicts ---------------------------------------------------------------


async def test_a_kept_save_passes(world: types.SimpleNamespace) -> None:
    saved: list[str] = []

    async def save() -> None:
        saved.append("save")
        await noop_save()

    await world.run.kept_through_save(world.r, save)
    assert world.r.ok, world.r.notes
    assert failed(world.r) == []
    assert saved == ["save"]
    assert world.ha.polls >= world.run.CARRY_WATCH_S  # one poll a second through the watch
    # The log's two lines are notes, not verdicts.
    assert any(n.startswith("     setpoint commands after the save") for n in world.r.notes)


async def test_the_journal_is_read_from_the_save_on(world: types.SimpleNamespace) -> None:
    await world.run.kept_through_save(world.r, noop_save)
    (asked,) = world.ha.journal_asks
    assert asked["since"] <= START  # the save's own time, with slack: never later


@pytest.mark.parametrize("poll", [0, 1, 30, 59, 61, 89], ids=lambda p: f"lapsed_at_poll_{p}")
async def test_a_lapsed_override_at_any_poll_fails(world: types.SimpleNamespace, poll: int) -> None:
    """The boiler stopped at the lapse (the simulator's at 60 s): one poll without the override
    is the failure, early in the watch or on its last second."""
    world.ha.lapse_at = {poll}
    await world.run.kept_through_save(world.r, noop_save)
    (verdict,) = failed(world.r)
    assert verdict.startswith("FAIL the override held at every poll")
    assert not world.r.ok


async def test_no_override_sensor_fails(world: types.SimpleNamespace) -> None:
    """The sensor missing from the states reads as no override, not as a held one."""
    world.ha.sensor_missing = True
    await world.run.kept_through_save(world.r, noop_save)
    (verdict,) = failed(world.r)
    assert verdict.startswith("FAIL the override held at every poll")


async def test_polls_taken_at_half_the_rate_still_pass(world: types.SimpleNamespace) -> None:
    """The bound: at least half the polls (one every 2 s) — a slow instance is not a failure."""
    world.clock.stretch = 2.0
    await world.run.kept_through_save(world.r, noop_save)
    assert world.ha.polls == world.run.CARRY_WATCH_S // 2
    assert world.r.ok, world.r.notes


@pytest.mark.parametrize("stretch", [2.2, 3.0, 30.0, 1000.0])
async def test_too_few_polls_fail(world: types.SimpleNamespace, stretch: float) -> None:
    """Each sleep takes longer than it should: fewer than half the polls were taken, so a lapse
    between them would have gone unseen — the watch proves nothing, though every poll held."""
    world.clock.stretch = stretch
    await world.run.kept_through_save(world.r, noop_save)
    assert world.ha.polls < world.run.CARRY_WATCH_S // 2
    (verdict,) = failed(world.r)
    assert verdict.startswith("FAIL the override held at every poll")


@pytest.mark.parametrize("value", [0, 0.0])
async def test_a_setpoint_of_zero_after_the_save_fails(
    world: types.SimpleNamespace, value: float
) -> None:
    """Setpoint 0 is the hand-back's last command."""
    world.ha.commands.append((START + 20, "setpoint", value))
    await world.run.kept_through_save(world.r, noop_save)
    (verdict,) = failed(world.r)
    assert verdict.startswith("FAIL no hand-back since the save")


async def test_a_setpoint_of_zero_before_the_save_is_not_this_saves(
    world: types.SimpleNamespace,
) -> None:
    world.ha.commands.append((START - 30, "setpoint", 0))
    await world.run.kept_through_save(world.r, noop_save)
    assert world.r.ok, world.r.notes


async def test_a_zero_on_another_command_is_not_a_hand_back(world: types.SimpleNamespace) -> None:
    """Only the setpoint's 0 hands back: a CH command of off, or a modulation of 0, does not."""
    world.ha.commands += [(START + 20, "ch", False), (START + 21, "modulation", 0)]
    await world.run.kept_through_save(world.r, noop_save)
    assert world.r.ok, world.r.notes


@pytest.mark.parametrize(
    "journal",
    [
        pytest.param(["kept_at_save", "took_over", "handed_back"], id="handed_back"),
        pytest.param(["handed_back", "kept_at_save", "took_over"], id="handed_back_first"),
        pytest.param(["took_over"], id="no_kept_at_save"),
        pytest.param(["kept_at_save"], id="no_took_over"),
        pytest.param([], id="empty_journal"),
        pytest.param(["handed_back"], id="a_hand_back_only"),
        pytest.param(["call_on", "call_off"], id="other_entries_only"),
    ],
)
async def test_a_journal_that_does_not_show_the_carry_fails(
    world: types.SimpleNamespace, journal: list[str]
) -> None:
    world.ha.journal = journal
    await world.run.kept_through_save(world.r, noop_save)
    (verdict,) = failed(world.r)
    assert verdict.startswith("FAIL the journal since the save")
    assert str(journal) in verdict  # the message names what was found


async def test_other_journal_entries_beside_the_carry_pass(world: types.SimpleNamespace) -> None:
    world.ha.journal = ["call_on", "kept_at_save", "took_over", "heat_started"]
    await world.run.kept_through_save(world.r, noop_save)
    assert world.r.ok, world.r.notes


@pytest.mark.parametrize("control", ["off", "unavailable", "unknown", None])
async def test_control_not_on_fails(world: types.SimpleNamespace, control: object) -> None:
    world.ha.control = control
    await world.run.kept_through_save(world.r, noop_save)
    (verdict,) = failed(world.r)
    assert verdict.startswith("FAIL control on and not handed back")


async def test_control_in_the_handed_back_state_fails(world: types.SimpleNamespace) -> None:
    world.ha.control_state = "handed_back"
    await world.run.kept_through_save(world.r, noop_save)
    (verdict,) = failed(world.r)
    assert verdict.startswith("FAIL control on and not handed back")
    assert verdict.endswith("handed_back")


@pytest.mark.parametrize(
    "state",
    [
        None,
        "unknown",
        "unavailable",
        "idle",
        "waiting_data",
        "fallback",
        "not_allowed",
        "disabled",
        "boiler_fault",
    ],
)
async def test_control_not_heating_after_the_save_fails(
    world: types.SimpleNamespace, state: object
) -> None:
    """The rooms still call: control kept through the save reads heating, nothing else."""
    world.ha.control_state = state
    await world.run.kept_through_save(world.r, noop_save)
    (verdict,) = failed(world.r)
    assert verdict.startswith("FAIL control on and not handed back")


async def test_every_failure_is_reported_not_only_the_first(world: types.SimpleNamespace) -> None:
    world.ha.lapse_at = {10}
    world.ha.commands.append((START + 20, "setpoint", 0))
    world.ha.journal = ["handed_back"]
    world.ha.control = "off"
    world.ha.control_state = "handed_back"
    await world.run.kept_through_save(world.r, noop_save)
    assert len(failed(world.r)) == 4, world.r.notes


async def test_a_save_that_raises_stops_the_watch_and_raises(world: types.SimpleNamespace) -> None:
    """The save itself failing (a refused form, a flow that does not save) is no verdict: it
    propagates, and the poll loop does not run on in the background."""

    async def refused() -> None:
        await asyncio.sleep(0)
        raise RuntimeError("the form refused its answer")

    with pytest.raises(RuntimeError, match="refused"):
        await world.run.kept_through_save(world.r, refused)
    seen = world.ha.polls
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert world.ha.polls == seen
    assert len(asyncio.all_tasks()) == 1  # only this test's own
    assert world.r.ok  # no verdict was passed on a save that did not happen


# --- the settings put back, whatever fails ----------------------------------------------------


def _walker(world: types.SimpleNamespace, raises_first: bool = False) -> Callable[..., Any]:
    async def options_walk(r: Any, answers: dict[str, Any], strict: bool = True) -> dict[str, Any]:
        world.walks.append(answers)
        world.events.append(("walk", answers))
        if raises_first and len(world.walks) == 1:
            raise RuntimeError("the save did not take")
        return {}

    return options_walk


CHANGED = {"control_curve": {"slope": STEPPED}}
RESTORED = {"control_curve": {"slope": SLOPE}}


async def test_s3_saves_the_curve_and_puts_it_back(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))
    await world.paths.S3(world.r)
    assert world.walks == [CHANGED, RESTORED]
    assert world.r.switched == [True, False]  # on for the run, off before the floor comes back
    assert world.r.ok, world.r.notes


REMOVED = ("remove", {"remove_circuit": True}, "circuit_2")
ADDED = ("add", ENTRY_ID, "standalone")
CURVE = ("curve",)  # the floor's slope and shift stored through the Boiler page
WAIT = ("wait", 15)  # the entry reloads after the add, before the curve is stored
CURVE_NOT_STORED = "curve not stored as the set-up does"


async def test_s3_takes_the_floor_off_first_and_puts_it_back_last(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L57: the floor's circuit off before the rooms call and before control is switched on;
    after the run the slope back, control off (its hand-back let finish), then the floor back."""
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))
    await world.paths.S3(world.r)
    assert world.events == [
        REMOVED,
        ("rooms",),
        ("switch", True),
        ("walk", CHANGED),
        ("walk", RESTORED),
        ("switch", False),
        ("wait", 10),
        ADDED,
        WAIT,
        CURVE,
    ]
    assert world.floor.asked[0] == (ENTRY_ID, "circuit_2")
    assert world.floor.form == MIXING_FORM  # the floor is there again
    assert world.r.ok, world.r.notes


@pytest.mark.parametrize(
    "how", ["save_raises", "check_raises", "verdict_fails", "switch_raises", "rooms_raise"]
)
async def test_s3_puts_the_floor_back_whatever_fails_after_its_removal(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    monkeypatch.setattr(
        world.paths, "options_walk", _walker(world, raises_first=how == "save_raises")
    )
    if how == "check_raises":

        async def broken(r: Any, save: Callable[[], Any]) -> None:
            await save()
            raise RuntimeError("the check could not read the instance")

        monkeypatch.setattr(world.paths, "kept_through_save", broken)
    if how == "switch_raises":
        switch_as_it_is = world.r.switch

        async def refused(on: bool, refusal_ok: bool = False) -> dict[str, Any]:
            if on:
                raise RuntimeError("control would not switch on")
            return await switch_as_it_is(on, refusal_ok)

        monkeypatch.setattr(world.r, "switch", refused)
    if how == "rooms_raise":

        async def unreachable(*_args: Any, **_kwargs: Any) -> None:
            raise RuntimeError("the rooms could not be set")

        monkeypatch.setattr(world.paths, "rooms_call", unreachable)
    if how == "verdict_fails":
        world.ha.lapse_at = {20}
        await world.paths.S3(world.r)
        assert not world.r.ok
    else:
        with pytest.raises(RuntimeError):
            await world.paths.S3(world.r)
    assert world.events[0] == REMOVED
    assert world.events[-3:] == [ADDED, WAIT, CURVE]
    assert world.events.count(REMOVED) == 1
    assert world.events.count(ADDED) == 1
    assert world.events.count(CURVE) == 1
    assert world.floor.form == MIXING_FORM
    if how in ("save_raises", "check_raises", "verdict_fails"):
        # slope back first, then control off, then the floor
        order = [e for e in world.events if e[0] in ("walk", "switch", "add", "curve")]
        assert order[-4:] == [("walk", RESTORED), ("switch", False), ADDED, CURVE]


async def test_s3_does_not_put_back_a_floor_it_did_not_take_off(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No circuit behind a mixing valve on the instance: nothing removed, nothing added."""
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))
    world.floor.form = None
    await world.paths.S3(world.r)
    assert [e for e in world.events if e[0] in ("remove", "add", "curve")] == []
    assert world.floor.curve_args == []
    assert world.walks == [CHANGED, RESTORED]
    assert world.r.switched == [True]
    assert world.floor.form is None
    assert world.r.ok, world.r.notes


@pytest.mark.parametrize("how", ["save_raises", "verdict_fails"])
async def test_s3_adds_no_floor_where_there_was_none_even_when_it_fails(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    monkeypatch.setattr(
        world.paths, "options_walk", _walker(world, raises_first=how == "save_raises")
    )
    world.floor.form = None
    if how == "verdict_fails":
        world.ha.lapse_at = {20}
        await world.paths.S3(world.r)
        assert not world.r.ok
    else:
        with pytest.raises(RuntimeError, match="did not take"):
            await world.paths.S3(world.r)
    assert [e for e in world.events if e[0] in ("remove", "add", "curve")] == []
    assert world.floor.curve_args == []
    assert world.walks[-1] == RESTORED


async def test_s3_switches_nothing_on_where_the_removal_raises(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The floor not off, the carry would be refused by design: no rooms call, control never
    switched on, no save, and no floor put back that was not taken off."""
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))
    world.floor.removal_raises = True
    with pytest.raises(RuntimeError, match="removal"):
        await world.paths.S3(world.r)
    assert world.events == [REMOVED]
    assert world.r.switched == []
    assert world.walks == []
    assert world.floor.form == MIXING_FORM  # untouched


@pytest.mark.parametrize("control", ["heat_pump", "relay", "", None])
async def test_s3_refuses_a_circuit_of_another_kind_before_anything_else(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, control: object
) -> None:
    """Another kind of circuit at the floor's place must never be taken for the floor's: S3
    raises before it removes it, calls the rooms, switches control on or saves."""
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))
    world.floor.form = {"control": control}
    with pytest.raises(RuntimeError, match="circuit_2 is no mixing circuit"):
        await world.paths.S3(world.r)
    assert world.events == []
    assert world.walks == []
    assert world.r.switched == []


async def test_s3_refuses_a_circuit_form_with_no_kind(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))
    world.floor.form = {}
    with pytest.raises(RuntimeError, match="no mixing circuit"):
        await world.paths.S3(world.r)
    assert world.events == []


async def test_s3_runs_on_where_the_boiler_does_not_heat_and_fails_it(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The simulator's CH never active: a failed verdict, not a crash — the floor back all the
    same."""
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))
    world.ha.ch_active = False
    await world.paths.S3(world.r)
    assert any(n.startswith("FAIL the boiler heats under control") for n in failed(world.r))
    assert world.events[-3:] == [ADDED, WAIT, CURVE]


# --- the floor's circuit: shown, taken off, put back -------------------------------------------


async def test_the_floor_is_shown_where_the_circuit_is_a_mixing_valve(
    world: types.SimpleNamespace,
) -> None:
    assert await world.paths.floor_shown(world.r) == MIXING_FORM
    assert world.floor.asked == [(ENTRY_ID, "circuit_2")]


async def test_no_floor_is_shown_where_the_entry_has_no_such_item(
    world: types.SimpleNamespace,
) -> None:
    world.floor.form = None
    assert await world.paths.floor_shown(world.r) is None


@pytest.mark.parametrize(
    "form",
    [{"control": "relay"}, {"control": None}, {"control": "MIXING_VALVE"}, {"other": 1}, {}],
)
async def test_another_kind_of_circuit_is_never_taken_for_the_floor(
    world: types.SimpleNamespace, form: dict[str, Any]
) -> None:
    world.floor.form = form
    with pytest.raises(RuntimeError, match="circuit_2 is no mixing circuit"):
        await world.paths.floor_shown(world.r)
    with pytest.raises(RuntimeError, match="no mixing circuit"):
        await world.paths.floor_off(world.r)
    assert world.events == []


async def test_floor_off_removes_the_circuit_and_says_so(world: types.SimpleNamespace) -> None:
    assert await world.paths.floor_off(world.r) is True
    assert world.events == [REMOVED]


async def test_floor_off_changes_nothing_where_there_is_none(
    world: types.SimpleNamespace,
) -> None:
    world.floor.form = None
    assert await world.paths.floor_off(world.r) is False
    assert world.events == []


async def test_floor_off_lets_a_failed_removal_through(world: types.SimpleNamespace) -> None:
    world.floor.removal_raises = True
    with pytest.raises(RuntimeError, match="removal"):
        await world.paths.floor_off(world.r)


async def test_floor_back_switches_control_off_before_it_adds_the_circuit(
    world: types.SimpleNamespace,
) -> None:
    world.floor.form = None
    world.ha.control = "on"
    await world.paths.floor_back(world.r)
    assert world.events == [("switch", False), ("wait", 10), ADDED, WAIT, CURVE]
    assert world.floor.form == MIXING_FORM


@pytest.mark.parametrize("control", ["off", "unavailable", "unknown", None])
async def test_floor_back_switches_nothing_where_control_is_not_on(
    world: types.SimpleNamespace, control: object
) -> None:
    world.floor.form = None
    world.ha.control = control
    await world.paths.floor_back(world.r)
    assert world.events == [ADDED, WAIT, CURVE]
    assert world.r.switched == []


async def test_floor_back_lets_a_refused_switch_through_and_adds_nothing(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A circuit added while control holds the boiler would be refused or carried wrongly: where
    control cannot be switched off, the floor is not put back behind its back."""

    async def refused(on: bool, refusal_ok: bool = False) -> dict[str, Any]:
        raise RuntimeError("control would not switch off")

    monkeypatch.setattr(world.r, "switch", refused)
    world.ha.control = "on"
    with pytest.raises(RuntimeError, match="switch off"):
        await world.paths.floor_back(world.r)
    assert [e for e in world.events if e[0] in ("add", "curve")] == []


async def test_floor_back_lets_a_failed_add_through(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def failing(_rest: Any, _entry_id: str, _role: str) -> bool:
        raise RuntimeError("the circuit was refused")

    monkeypatch.setattr(world.paths, "ensure_mixing_circuit", failing)
    world.ha.control = "off"
    with pytest.raises(RuntimeError, match="refused"):
        await world.paths.floor_back(world.r)
    assert world.floor.curve_args == []  # no add, no curve to store


async def test_floor_back_stores_the_curve_after_the_add_through_the_page(
    world: types.SimpleNamespace,
) -> None:
    """L61: the add stores no shift; the curve is stored as the set-up does, through the Boiler
    page's command (the run's ``ws_cmd``), once, after the circuit is there."""
    world.floor.form = None
    world.ha.control = "on"
    await world.paths.floor_back(world.r)
    assert world.floor.curve_args == [world.ha.ws_cmd]
    assert world.events.index(CURVE) == world.events.index(ADDED) + 2  # the wait between
    assert world.events.index(("switch", False)) < world.events.index(ADDED)


async def test_floor_back_waits_for_the_entrys_reload_between_the_add_and_the_curve(
    world: types.SimpleNamespace,
) -> None:
    """The entry reloads after the add: the curve is stored 15 s later, not at once."""
    world.floor.form = None
    world.ha.control = "on"
    await world.paths.floor_back(world.r)
    assert world.events.index(ADDED) < world.events.index(WAIT) < world.events.index(CURVE)
    assert world.events.count(WAIT) == 1  # the 10 s wait after control's switch is another
    assert world.ha.waits == [10, 15]


async def test_floor_back_waits_no_reload_where_the_add_raises(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def failing(_rest: Any, _entry_id: str, _role: str) -> bool:
        raise RuntimeError("the circuit was refused")

    monkeypatch.setattr(world.paths, "ensure_mixing_circuit", failing)
    world.ha.control = "off"
    with pytest.raises(RuntimeError, match="refused"):
        await world.paths.floor_back(world.r)
    assert 15 not in world.ha.waits
    assert world.floor.curve_args == []


async def test_floor_back_stores_the_curve_where_control_was_not_on(
    world: types.SimpleNamespace,
) -> None:
    world.floor.form = None
    world.ha.control = "off"
    await world.paths.floor_back(world.r)
    assert world.events == [ADDED, WAIT, CURVE]
    assert world.floor.curve_args == [world.ha.ws_cmd]


@pytest.mark.parametrize("answer", [False, None, 0])
async def test_floor_back_raises_where_the_curve_is_not_stored(
    world: types.SimpleNamespace, answer: Any
) -> None:
    world.floor.curve_answer = answer
    world.ha.control = "off"
    with pytest.raises(RuntimeError, match=CURVE_NOT_STORED):
        await world.paths.floor_back(world.r)
    assert world.events == [ADDED, WAIT, CURVE]  # the circuit is back: only its curve is not


async def test_floor_back_lets_a_curve_save_that_raises_through(
    world: types.SimpleNamespace,
) -> None:
    world.floor.curve_answer = RuntimeError("the page would not save")
    world.ha.control = "off"
    with pytest.raises(RuntimeError, match="would not save"):
        await world.paths.floor_back(world.r)
    assert world.events == [ADDED, WAIT, CURVE]


async def test_s3_raises_where_the_floors_curve_is_not_stored_after_the_slope_is_back(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))
    world.floor.curve_answer = False
    with pytest.raises(RuntimeError, match=CURVE_NOT_STORED):
        await world.paths.S3(world.r)
    assert world.walks == [CHANGED, RESTORED]  # the slope was put back first
    order = [e for e in world.events if e[0] in ("walk", "switch", "add", "curve")]
    assert order[-4:] == [("walk", RESTORED), ("switch", False), ADDED, CURVE]


async def test_s3_lets_a_curve_save_that_raises_through(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))
    world.floor.curve_answer = RuntimeError("the page would not save")
    with pytest.raises(RuntimeError, match="would not save"):
        await world.paths.S3(world.r)
    assert world.walks == [CHANGED, RESTORED]
    assert world.events[-3:] == [ADDED, WAIT, CURVE]


async def test_s3_adds_no_curve_where_the_add_raises(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))

    async def failing(_rest: Any, _entry_id: str, _role: str) -> bool:
        raise RuntimeError("the circuit was refused")

    monkeypatch.setattr(world.paths, "ensure_mixing_circuit", failing)
    with pytest.raises(RuntimeError, match="refused"):
        await world.paths.S3(world.r)
    assert world.walks == [CHANGED, RESTORED]
    assert world.floor.curve_args == []


async def test_s3_stores_the_curve_through_the_runs_page_command(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))
    await world.paths.S3(world.r)
    assert world.floor.curve_args == [world.ha.ws_cmd]


@pytest.mark.parametrize("how", ["save_raises", "check_raises", "verdict_fails"])
async def test_s3_puts_the_settings_back_even_when_it_fails(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    monkeypatch.setattr(
        world.paths, "options_walk", _walker(world, raises_first=how == "save_raises")
    )
    if how == "check_raises":

        async def broken(r: Any, save: Callable[[], Any]) -> None:
            await save()  # the fake save happens, then the check fails
            raise RuntimeError("the check could not read the instance")

        monkeypatch.setattr(world.paths, "kept_through_save", broken)
    if how == "verdict_fails":
        world.ha.lapse_at = {20}
        await world.paths.S3(world.r)
        assert not world.r.ok
    else:
        with pytest.raises(RuntimeError):
            await world.paths.S3(world.r)
    assert world.walks[-1] == RESTORED
    assert world.walks[0] == CHANGED
    assert len(world.walks) == 2


async def test_b7_saves_the_curve_and_puts_the_base_back(world: types.SimpleNamespace) -> None:
    await world.run.B7(world.r)
    assert world.r.options_saved == [{"curve": {"slope": STEPPED}}, {}]
    assert world.r.switched == [True]
    assert world.r.ok, world.r.notes
    # The rooms called for heat: every zone 3 K below its setpoint before control was switched on.
    rooms = [c for c in world.ha.sim_calls if c[:2] == ("boiler_sim", "set_room_temperature")]
    assert len(rooms) == len(world.run.ZONES)
    for (zone, target), call in zip(world.run.ZONES, rooms, strict=True):
        assert call[-1] == {"zone": zone, "temperature": target - 3.0}


async def test_b7_notes_a_failure_where_the_override_is_not_held_before_the_save(
    world: types.SimpleNamespace,
) -> None:
    world.ha.lapse_at = {0}  # B7's own look before the save
    await world.run.B7(world.r)
    (verdict,) = failed(world.r)
    assert verdict.startswith("FAIL override held before the save")
    assert world.r.options_saved[-1] == {}  # the base still put back


def _watch_b7(world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """What B7 had done, and when, at its first look at the override and at its curve's save: the
    clock then, and the notes it had made until then."""
    seen: dict[str, Any] = {"look_at": None, "save_at": None, "notes_before_save": None}
    state = world.ha.state
    options = world.r.options

    async def looking(entity_id: str) -> dict[str, Any] | None:
        if entity_id == OVERRIDE_SENSOR and seen["look_at"] is None:
            seen["look_at"] = world.clock.now
        return await state(entity_id)

    async def saving(**changes: Any) -> dict[str, Any]:
        if changes and seen["save_at"] is None:
            seen["save_at"] = world.clock.now
            seen["notes_before_save"] = list(world.r.notes)
        return await options(**changes)

    monkeypatch.setattr(world.ha, "state", looking)
    monkeypatch.setattr(world.r, "options", saving)
    return seen


def _control_heats_from(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, when: float | None
) -> None:
    """Control's state reads "idle" until ``when`` on the clock, "heating" from then on; ``None``:
    never."""
    state = world.ha.state

    async def reading(entity_id: str) -> dict[str, Any] | None:
        found = await state(entity_id)
        before = when is None or world.clock.now < when
        if entity_id == "control_state" and found is not None and before:
            return {**found, "state": "idle"}
        return found

    monkeypatch.setattr(world.ha, "state", reading)


async def test_b7_waits_a_whole_cycle_of_vt_before_its_look_and_its_save(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W32: the save no longer meets the off part of the cycle VT was in when the rooms were
    cooled: B7 waits ``TRACE`` — a whole cycle, 310 s — after switching control on, not 60 s, and
    only then looks at the override and saves."""
    assert world.run.TRACE == 310
    seen = _watch_b7(world, monkeypatch)
    await world.run.B7(world.r)
    assert world.r.ok, world.r.notes
    assert world.ha.waits[0] == world.run.TRACE
    assert world.events.index(("switch", True)) < world.events.index(("wait", world.run.TRACE))
    assert seen["look_at"] >= START + world.run.TRACE
    assert seen["save_at"] >= START + world.run.TRACE
    assert world.r.options_saved == [{"curve": {"slope": STEPPED}}, {}]


@pytest.mark.parametrize("state", ["idle", "handed_back", "unavailable", None])
async def test_b7_notes_a_failure_where_control_does_not_heat_before_the_save(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, state: object
) -> None:
    """W32: control not reading "heating" within 120 s after the wait — whatever it reads — is the
    one verdict "control heats before the save" among those before the save; the save is made all
    the same, and the base put back."""
    world.ha.control_state = state
    seen = _watch_b7(world, monkeypatch)
    await world.run.B7(world.r)
    before = [n for n in seen["notes_before_save"] if n.startswith("FAIL")]
    assert len(before) == 1, seen["notes_before_save"]
    assert before[0].startswith("FAIL control heats before the save")
    assert not world.r.ok
    assert seen["save_at"] - (START + world.run.TRACE) >= 120  # it waited the whole 120 s
    assert world.r.options_saved == [{"curve": {"slope": STEPPED}}, {}]  # the base put back


@pytest.mark.parametrize("heats_after", [0, 1, 45, 100])
async def test_b7_waits_on_until_control_heats_where_that_comes_a_little_later(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, heats_after: float
) -> None:
    """W32: control reads "heating" at some point within the 120 s after the wait: no verdict
    against it, and the save is made only from then on."""
    heats_from = START + world.run.TRACE + heats_after
    _control_heats_from(world, monkeypatch, heats_from)
    seen = _watch_b7(world, monkeypatch)
    await world.run.B7(world.r)
    assert not [n for n in seen["notes_before_save"] if n.startswith("FAIL")], world.r.notes
    assert world.r.ok, world.r.notes
    assert seen["save_at"] >= heats_from
    assert seen["save_at"] < START + world.run.TRACE + 120
    assert world.r.options_saved == [{"curve": {"slope": STEPPED}}, {}]


@pytest.mark.parametrize("heats_after", [150, 600, None])
async def test_b7_notes_a_failure_where_control_heats_only_after_its_wait_ends(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, heats_after: float | None
) -> None:
    """W32: the wait is up to 120 s, no longer: heating from later than that, or never, is the
    verdict "control heats before the save", the save and the base's put back made all the same."""
    when = None if heats_after is None else START + world.run.TRACE + heats_after
    _control_heats_from(world, monkeypatch, when)
    seen = _watch_b7(world, monkeypatch)
    await world.run.B7(world.r)
    before = [n for n in seen["notes_before_save"] if n.startswith("FAIL")]
    assert len(before) == 1, seen["notes_before_save"]
    assert before[0].startswith("FAIL control heats before the save")
    assert world.r.options_saved == [{"curve": {"slope": STEPPED}}, {}]


@pytest.mark.parametrize("how", ["save_raises", "check_raises", "verdict_fails"])
async def test_b7_puts_the_base_back_even_when_it_fails(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    if how == "save_raises":
        saves: list[dict[str, Any]] = []

        async def refused(**changes: Any) -> dict[str, Any]:
            saves.append(changes)
            if changes:
                raise RuntimeError("the save did not take")
            return {}

        monkeypatch.setattr(world.r, "options", refused)
        with pytest.raises(RuntimeError):
            await world.run.B7(world.r)
        assert saves == [{"curve": {"slope": STEPPED}}, {}]
        return
    if how == "check_raises":

        async def broken(r: Any, save: Callable[[], Any]) -> None:
            await save()
            raise RuntimeError("the check could not read the instance")

        monkeypatch.setattr(world.run, "kept_through_save", broken)
        with pytest.raises(RuntimeError):
            await world.run.B7(world.r)
    else:
        world.ha.lapse_at = {40}
        await world.run.B7(world.r)
        assert not world.r.ok
    assert world.r.options_saved == [{"curve": {"slope": STEPPED}}, {}]


# --- N12: the same save on a held entity still hands back -----------------------------------------


def _handing_back_walker(
    world: types.SimpleNamespace,
    *,
    setpoint: float | None = 0.0,
    at: float = 1.0,
    journal: list[str] | None = None,
    raises: bool = False,
) -> Callable[..., Any]:
    """The first save's reload: the entity's setpoint written ``at`` seconds after it (None: not
    written) and the journal as given; the restore changes nothing the check reads."""

    async def options_walk(r: Any, answers: dict[str, Any], strict: bool = True) -> dict[str, Any]:
        world.walks.append(answers)
        world.events.append(("walk", answers))
        if len(world.walks) == 1:
            if setpoint is not None:
                world.ha.calls.append(
                    (
                        world.clock.now + at,
                        "number",
                        "set_value",
                        {"entity_id": SETPOINT, "value": setpoint},
                    )
                )
            world.ha.journal = journal if journal is not None else ["handed_back", "took_over"]
            if raises:
                raise RuntimeError("the save did not take")
        return {}

    return options_walk


async def test_n12_passes_where_the_save_hands_back(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _handing_back_walker(world))
    await world.paths.N12(world.r)
    assert world.r.ok, world.r.notes
    assert world.walks == [CHANGED, RESTORED]
    assert world.r.switched == [True]


@pytest.mark.parametrize(
    ("walker", "expected"),
    [
        pytest.param({"setpoint": None}, "FAIL the save handed back", id="no_setpoint_written"),
        pytest.param({"setpoint": 38.0}, "FAIL the save handed back", id="setpoint_not_zero"),
        pytest.param(
            {"setpoint": 0.0, "at": -20.0}, "FAIL the save handed back", id="zero_before_the_save"
        ),
        pytest.param(
            {"journal": ["took_over"]}, "FAIL the journal since the save", id="no_handed_back"
        ),
        pytest.param({"journal": []}, "FAIL the journal since the save", id="empty_journal"),
        pytest.param(
            {"journal": ["handed_back", "kept_at_save", "took_over"]},
            "FAIL the journal since the save",
            id="the_save_was_kept",
        ),
    ],
)
async def test_n12_fails_where_the_save_does_not_hand_back(
    world: types.SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    walker: dict[str, Any],
    expected: str,
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _handing_back_walker(world, **walker))
    await world.paths.N12(world.r)
    (verdict,) = failed(world.r)
    assert verdict.startswith(expected)
    assert world.walks[-1] == RESTORED


async def test_n12_puts_the_curve_back_when_the_save_raises(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _handing_back_walker(world, raises=True))
    with pytest.raises(RuntimeError, match="did not take"):
        await world.paths.N12(world.r)
    assert world.walks == [CHANGED, RESTORED]
    assert failed(world.r) == []  # no verdict on a save that did not happen


async def test_n12_puts_the_curve_back_when_a_check_cannot_read(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _handing_back_walker(world))

    async def unreadable(_since: float) -> list[str]:
        raise RuntimeError("the journal could not be read")

    monkeypatch.setattr(world.r, "journal", unreadable)
    with pytest.raises(RuntimeError, match="journal"):
        await world.paths.N12(world.r)
    assert world.walks == [CHANGED, RESTORED]


# --- S4: the same save with the floor's circuit in place hands back ------------------------------


def _hand_back_commands(world: types.SimpleNamespace, *, kind: str, value: object, at: float):
    """A command the simulator logs, ``at`` seconds from the moment the scenario starts."""
    world.ha.commands.append((world.clock.now + at, kind, value))


def _s4_save(
    world: types.SimpleNamespace,
    *,
    command: tuple[str, object] | None = ("setpoint", 0),
    at: float = 1.0,
    journal: list[str] | None = None,
    raises: bool = False,
) -> Callable[..., Any]:
    """The first save's reload as the simulator and the journal show it: ``command`` logged ``at``
    seconds after the save (None: none), the journal as given; the restore changes nothing."""

    async def options_walk(r: Any, answers: dict[str, Any], strict: bool = True) -> dict[str, Any]:
        world.walks.append(answers)
        world.events.append(("walk", answers))
        if len(world.walks) == 1:
            if command is not None:
                _hand_back_commands(world, kind=command[0], value=command[1], at=at)
            world.ha.journal = journal if journal is not None else ["handed_back", "took_over"]
            if raises:
                raise RuntimeError("the save did not take")
        return {}

    return options_walk


async def test_s4_passes_where_the_save_hands_back(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    await world.paths.S4(world.r)
    assert world.r.ok, world.r.notes
    assert world.walks == [CHANGED, RESTORED]
    assert world.r.switched == [True]
    # The floor's circuit stays: S4 never takes it off or puts it back.
    assert [e for e in world.events if e[0] in ("remove", "add", "curve")] == []
    assert world.floor.curve_args == []
    assert world.events[:3] == [("rooms",), ("switch", True), ("walk", CHANGED)]
    assert 30 in world.ha.waits  # the hand-back is given 30 s
    assert any(n.strip().startswith("control ") for n in world.r.notes)  # a note of the state


@pytest.mark.parametrize(
    ("save", "expected"),
    [
        pytest.param({"command": None}, "FAIL the save handed back", id="no_command_at_all"),
        pytest.param(
            {"command": ("setpoint", 38.0)}, "FAIL the save handed back", id="setpoint_not_zero"
        ),
        pytest.param(
            {"command": ("ch", False)}, "FAIL the save handed back", id="zero_on_another_command"
        ),
        pytest.param(
            {"command": ("setpoint", 0), "at": -20.0},
            "FAIL the save handed back",
            id="zero_before_the_save",
        ),
        pytest.param({"journal": ["took_over"]}, "FAIL the journal since", id="no_handed_back"),
        pytest.param({"journal": []}, "FAIL the journal since", id="empty_journal"),
        pytest.param(
            {"journal": ["handed_back", "kept_at_save", "took_over"]},
            "FAIL the journal since",
            id="the_save_was_kept",
        ),
        pytest.param(
            {"journal": ["kept_at_save", "took_over"]}, "FAIL the journal since", id="kept_alone"
        ),
    ],
)
async def test_s4_fails_where_the_save_does_not_hand_back(
    world: types.SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    save: dict[str, Any],
    expected: str,
) -> None:
    # The sim's older commands are before the save: only what the save brought counts.
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world, **save))
    await world.paths.S4(world.r)
    assert not world.r.ok
    assert [n for n in failed(world.r) if n.startswith(expected)], world.r.notes
    assert world.walks[-1] == RESTORED


async def test_s4_reports_both_failures_not_only_the_first(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        world.paths, "options_walk", _s4_save(world, command=None, journal=["kept_at_save"])
    )
    await world.paths.S4(world.r)
    assert len(failed(world.r)) == 2, world.r.notes


async def test_s4_fails_where_the_boiler_never_heats_before_the_save(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.ha.ch_active = False
    await world.paths.S4(world.r)
    assert not world.r.ok
    assert any(n.startswith("FAIL the boiler heats under control") for n in failed(world.r))
    assert world.walks[-1] == RESTORED


async def test_s4_is_not_run_without_a_floor(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.floor.form = None
    with pytest.raises(world.run.NotRun, match="MIXING_ROLES"):
        await world.paths.S4(world.r)
    assert world.events == []  # nothing called, switched, saved, added or removed
    assert world.walks == []
    assert world.r.switched == []


@pytest.mark.parametrize("control", ["relay", None])
async def test_s4_refuses_a_circuit_of_another_kind(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, control: object
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.floor.form = {"control": control}
    with pytest.raises(RuntimeError, match="no mixing circuit"):
        await world.paths.S4(world.r)
    assert world.events == []
    assert world.walks == []


async def test_s4_puts_the_curve_back_when_the_save_raises(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world, raises=True))
    with pytest.raises(RuntimeError, match="did not take"):
        await world.paths.S4(world.r)
    assert world.walks == [CHANGED, RESTORED]
    assert failed(world.r) == []  # no verdict on a save that did not happen
    assert [e for e in world.events if e[0] in ("remove", "add")] == []


async def test_s4_puts_the_curve_back_when_a_check_cannot_read(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))

    async def unreadable(_since: float) -> list[str]:
        raise RuntimeError("the journal could not be read")

    monkeypatch.setattr(world.r, "journal", unreadable)
    with pytest.raises(RuntimeError, match="journal"):
        await world.paths.S4(world.r)
    assert world.walks == [CHANGED, RESTORED]


# --- S4: the hand-back's time limit, the held valve first, the plugin's own reason ----------------


@pytest.mark.parametrize("at", [1.0, 15.0, 29.0])
async def test_s4_takes_a_hand_back_within_its_30_s(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, at: float
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world, at=at))
    await world.paths.S4(world.r)
    assert world.r.ok, world.r.notes


@pytest.mark.parametrize("at", [31.0, 35.0, 40.0, 300.0])
async def test_s4_fails_a_hand_back_that_comes_after_its_30_s(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, at: float
) -> None:
    """The simulator logs the command, but only once the clock has passed its time: the check
    after the 30 s wait does not see it."""
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world, at=at))
    await world.paths.S4(world.r)
    (fail,) = failed(world.r)
    assert fail.startswith("FAIL the save handed back")
    assert world.walks[-1] == RESTORED


def test_the_floors_hold_is_awaited_for_five_minutes(j4: tuple[Any, Any]) -> None:
    _run, paths = j4
    assert paths.FLOOR_HELD_S == 300
    assert paths.HELD_VALVE == "mixing_holding"
    assert paths.SAVE_HANDS_BACK == "The settings save hands the boiler back"


async def test_s4_waits_for_the_floors_valve_before_it_saves(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The drive regulates 120 s after the boiler heats: S4 waits it, polling every 5 s, then
    saves — never before."""
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.ha.regulating_after = 120.0
    await world.paths.S4(world.r)
    assert world.r.ok, world.r.notes
    assert (300, 5) in world.ha.until_asked
    assert world.clock.now >= START + 120.0 + 30.0  # the wait, then the save's 30 s
    assert world.walks == [CHANGED, RESTORED]


async def test_s4_saves_where_the_valve_regulates_just_inside_the_wait(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.ha.regulating_after = 290.0
    await world.paths.S4(world.r)
    assert world.r.ok, world.r.notes
    assert world.walks == [CHANGED, RESTORED]


@pytest.mark.parametrize(
    "shown",
    [
        pytest.param([{"drive": "valve", "state": "off"}], id="off"),
        pytest.param([{"drive": "valve", "state": "holding"}], id="another_state"),
        pytest.param([{"drive": "valve", "state": None}], id="no_state"),
        pytest.param([{"drive": "valve"}], id="item_without_state"),
        pytest.param([], id="empty_list"),
        pytest.param(None, id="none"),
        pytest.param(ABSENT, id="attribute_missing"),
        pytest.param([{"drive": "valve", "state": "Regulating"}], id="another_case"),
        pytest.param(
            [{"drive": "a", "state": "off"}, {"drive": "b", "state": "regulating"}],
            id="not_the_first",
        ),
        pytest.param(
            [{"drive": "valve", "state": "regulating", "drive_failed": True}],
            id="regulating_its_write_failed",
        ),
        pytest.param(
            [{"drive": "valve", "state": "regulating", "drive_failed": 1}],
            id="regulating_its_write_failed_as_a_number",
        ),
        pytest.param(
            [{"drive": "valve", "state": "regulating", "drive_failed": "yes"}],
            id="regulating_its_write_failed_as_text",
        ),
        pytest.param(["regulating"], id="item_is_a_string"),
        pytest.param([5], id="item_is_a_number"),
        pytest.param([None], id="item_is_none"),
        pytest.param([["state", "regulating"]], id="item_is_a_list"),
        pytest.param("regulating", id="attribute_is_a_string"),
        pytest.param(5, id="attribute_is_a_number"),
        pytest.param({"state": "regulating"}, id="attribute_is_a_mapping"),
    ],
)
async def test_s4_does_not_save_where_the_floors_valve_is_never_held(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, shown: Any
) -> None:
    """No hold of the valve, so the save's refusal would be another or none: one failed check,
    nothing saved, the slope untouched, the log never read."""
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.ha.mixing_circuits = shown
    await world.paths.S4(world.r)
    (fail,) = failed(world.r)
    assert fail.startswith("FAIL the floor's valve held first")
    assert world.walks == []
    assert world.r.switched == [True]
    assert world.log.commands == []
    assert world.ha.journal_asks == []
    assert world.clock.now >= START + 300  # it waited the whole time before it gave up


@pytest.mark.parametrize("failed_flag", [False, None, ABSENT])
async def test_s4_saves_where_the_drive_regulates_with_no_failed_write(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, failed_flag: Any
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    drive: dict[str, Any] = {"drive": "valve", "state": "regulating"}
    if failed_flag is not ABSENT:
        drive["drive_failed"] = failed_flag
    world.ha.mixing_circuits = [drive]
    await world.paths.S4(world.r)
    assert world.r.ok, world.r.notes
    assert world.walks == [CHANGED, RESTORED]


async def test_s4_waits_until_the_drives_write_is_through(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regulating from the start, but its write fails until 120 s: S4 saves only after it."""
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.ha.drive_failed_until = 120.0
    await world.paths.S4(world.r)
    assert world.r.ok, world.r.notes
    assert world.clock.now >= START + 120.0 + 30.0
    assert world.walks == [CHANGED, RESTORED]


async def test_s4_does_not_save_where_the_drives_write_never_goes_through(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.ha.drive_failed_until = 10_000.0
    await world.paths.S4(world.r)
    (fail,) = failed(world.r)
    assert fail.startswith("FAIL the floor's valve held first")
    assert "drive_failed" in fail  # the message shows the drive's mapping, not only its state
    assert world.walks == []
    assert world.log.commands == []


async def test_s4_says_the_drive_as_shown_where_the_valve_is_not_held(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.ha.mixing_circuits = [{"drive": "valve", "state": "off", "reason": "idle"}]
    await world.paths.S4(world.r)
    (fail,) = failed(world.r)
    assert "'state': 'off'" in fail
    assert "'reason': 'idle'" in fail


async def test_s4_does_not_save_where_the_valve_regulates_only_after_the_wait(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.ha.regulating_after = 400.0
    await world.paths.S4(world.r)
    (fail,) = failed(world.r)
    assert fail.startswith("FAIL the floor's valve held first")
    assert world.walks == []


async def test_s4_reports_the_boiler_not_heating_and_the_valve_not_held_apart(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.ha.ch_active = False
    world.ha.regulating_after = None
    await world.paths.S4(world.r)
    first, second = failed(world.r)
    assert first.startswith("FAIL the boiler heats under control")
    assert second.startswith("FAIL the floor's valve held first")
    assert world.walks == []


# --- S4: the plugin's own reason, read from its log ---------------------------------------------


async def test_s4_reads_the_log_since_the_save_for_the_hand_back_lines(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved_at: list[float] = []
    walker = _s4_save(world)

    async def noting(r: Any, answers: dict[str, Any], strict: bool = True) -> dict[str, Any]:
        saved_at.append(world.clock.now)
        return await walker(r, answers, strict)

    monkeypatch.setattr(world.paths, "options_walk", noting)
    await world.paths.S4(world.r)
    assert world.r.ok, world.r.notes
    when = dt.datetime.fromtimestamp(saved_at[0] - 5, dt.UTC)  # the save, a few seconds of slack
    assert world.log.commands == [
        world.paths.diagnosis_log(when, world.paths.CONTAINER, world.paths.SAVE_HANDS_BACK)
    ]
    assert world.log.commands[0].count("docker logs") == 1


async def test_s4_passes_where_the_valve_held_is_the_reason(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.log.text = "\n".join(
        [refusal("last_write_old"), refusal("mixing_holding"), refusal("not_lapsing")]
    )
    await world.paths.S4(world.r)
    assert world.r.ok, world.r.notes


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(plugin_line("not_lapsing"), id="the_plugins_exact_line_another_reason"),
        pytest.param(refusal("not_lapsing"), id="another_reason_not_lapsing"),
        pytest.param(refusal("last_write_old"), id="another_reason_last_write_old"),
        pytest.param(
            refusal("not_lapsing") + "\n" + refusal("last_write_old"), id="two_other_reasons"
        ),
        pytest.param("", id="no_line_at_all"),
        pytest.param("\n  \n", id="blank_lines"),
        pytest.param(
            "2026-12-16 10:00:00 WARNING [custom_components.vtherm_smart_boiler] "
            "the valve is mixing_holding",
            id="a_warning_of_another_kind_naming_the_reason",
        ),
        pytest.param(
            "2026-12-16 10:00:00 WARNING [custom_components.vtherm_smart_boiler] Some other "
            "warning\n" + refusal("not_lapsing"),
            id="other_warnings_beside_another_reason",
        ),
        pytest.param(refusal("MIXING_HOLDING"), id="another_case"),
        pytest.param(refusal("mixing hold"), id="a_similar_reason"),
    ],
)
async def test_s4_fails_where_the_plugins_reason_is_not_the_held_valve(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch, text: str
) -> None:
    """The save did hand back — the journal and the setpoint say so — but for another reason, or
    the log says nothing: the held valve was not the cause."""
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.log.text = text
    await world.paths.S4(world.r)
    (fail,) = failed(world.r)
    assert "mixing_holding" in fail
    assert world.walks[-1] == RESTORED


async def test_s4_passes_on_the_plugins_exact_line(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.log.text = plugin_line("mixing_holding")
    await world.paths.S4(world.r)
    assert world.r.ok, world.r.notes


async def test_s4_takes_the_held_valve_in_any_line_that_names_the_save(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.log.text = refusal("mixing_holding", level="INFO") + "\nnoise"
    await world.paths.S4(world.r)
    assert world.r.ok, world.r.notes


async def test_s4_raises_and_puts_the_curve_back_where_the_log_cannot_be_read(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.log.raises = True
    with pytest.raises(RuntimeError, match="log could not be read"):
        await world.paths.S4(world.r)
    assert world.walks == [CHANGED, RESTORED]


async def test_s4_does_not_read_the_log_where_the_floor_is_not_shown(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world.paths, "options_walk", _s4_save(world))
    world.floor.form = None
    with pytest.raises(world.run.NotRun):
        await world.paths.S4(world.r)
    assert world.log.commands == []


def test_a_failed_s3_or_s4_keeps_the_plugins_reason_for_a_save_that_handed_back(
    j4: tuple[Any, Any],
) -> None:
    run, paths = j4
    assert run.DIAGNOSIS_LINES["S3"] == run.DIAGNOSIS_LINES["S4"] == paths.SAVE_HANDS_BACK
    assert paths.SAVE_HANDS_BACK == "The settings save hands the boiler back"
    assert "S1" not in run.DIAGNOSIS_LINES


def test_the_diagnosis_command_keeps_the_save_lines_beside_warnings(j4: tuple[Any, Any]) -> None:
    run, paths = j4
    when = dt.datetime.fromtimestamp(START, dt.UTC)
    command = run.diagnosis_log(when, "ha-test", run.DIAGNOSIS_LINES["S4"])
    assert "docker logs --since 1970-01-12T13:46:40Z ha-test" in command
    assert paths.SAVE_HANDS_BACK in command
    assert "WARNING|ERROR" in command


# --- the floor's circuit as the base: a standalone or entity instance without it is refused ----


@pytest.mark.parametrize("role", ["standalone", "entity"])
def test_the_base_wants_the_floor_on_the_roles_that_hold_it(j4: tuple[Any, Any], role: str) -> None:
    run, _paths = j4
    assert run.floor_drift({"mixing.control": "mixing_valve"}, role) == []
    for control in (
        {},
        {"mixing.control": None},
        {"mixing.control": "relay"},
        {"mixing.control": ""},
        {"mixing.control": "MIXING_VALVE"},
        {"mixing.max_flow": 45.0},
    ):
        drift = run.floor_drift(control, role)
        assert len(drift) == 1, control
        assert "floor" in drift[0]
        # both steps of putting it back: the circuit, then its curve
        assert "ensure_mixing_circuit" in drift[0]
        assert "enter_mixing_curve" in drift[0]
        assert drift[0].index("ensure_mixing_circuit") < drift[0].index("enter_mixing_curve")


@pytest.mark.parametrize("role", ["gateway", "relay", "starts", None, "other"])
def test_the_base_wants_no_floor_on_the_other_roles(j4: tuple[Any, Any], role: str | None) -> None:
    run, _paths = j4
    assert run.floor_drift({}, role) == []
    assert run.floor_drift({"mixing.control": None}, role) == []
    assert run.floor_drift({"mixing.control": "mixing_valve"}, role) == []


def test_the_floor_is_read_from_a_stored_mixing_circuit(j4: tuple[Any, Any]) -> None:
    run, _paths = j4
    floor = {"id": "circuit_2", "control": "mixing_valve", "max_flow": 45.0}
    flat = run.flat_options({"control": {}, "circuits": [{"id": "main"}, floor]})
    assert flat["mixing.control"] == "mixing_valve"
    assert run.floor_drift(flat, "standalone") == []
    plain = run.flat_options({"control": {}, "circuits": [{"id": "main"}]})
    assert "mixing.control" not in plain
    assert len(run.floor_drift(plain, "standalone")) == 1
    other = run.flat_options({"control": {}, "circuits": [{"id": "main"}, {"id": "c2"}]})
    assert len(run.floor_drift(other, "standalone")) == 1


@pytest.mark.parametrize(
    ("circuits", "clean"),
    [
        ([{"id": "main"}], True),
        ([{"id": "main", "water_choice": "main_curve", "floor_choice": "main_curve"}], True),
        ([{"id": "main"}, {"id": "circuit_2", "control": "unmixed_shared"}], False),  # WC2 to WC6
        ([{"id": "main", "water_choice": "fixed", "water_temperature": 30.0}], False),
        ([{"id": "main", "floor_choice": "fixed", "floor_temperature": 30.0}], False),  # WC5
        ([{"id": "main", "water_choice": "own_curve"}], False),
    ],
)
def test_a_gateway_left_with_other_circuits_or_water_is_not_in_its_base(
    j4: tuple[Any, Any], circuits: list[dict[str, Any]], clean: bool
) -> None:
    """L74: a W32 scenario that broke off before it put its circuits back."""
    run, _paths = j4
    flat = run.flat_options({"control": {}, "circuits": circuits})
    assert (run.water_drift(flat, "gateway") == []) is clean
    assert run.water_drift(flat, "standalone") == []  # its floor's circuit is judged on its own


class _Role:
    def __init__(self, role: object) -> None:
        self.role = role

    async def state(self, entity_id: str) -> dict[str, Any]:
        return {"state": self.role}


async def _base(
    run: Any, monkeypatch: pytest.MonkeyPatch, role: str, sid: str, stored: dict[str, object]
) -> str | None:
    monkeypatch.setattr(run, "stored_control", lambda: stored)
    monkeypatch.setattr(run, "BASE_READ_WAIT_S", 0.0)
    return await run.base_problem(run.Run(_Role(role), {}), sid)


STAND_ALONE = {"write_path": "opentherm_gw", "topology": "gateway_standalone"}


async def test_a_stand_alone_instance_without_the_floor_is_refused_for_s1(
    j4: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """S3 takes the floor off for its run: one that failed before it put it back must not leave
    the next scenario to run on an instance of another base."""
    run, _paths = j4
    problem = await _base(run, monkeypatch, "standalone", "S1", dict(STAND_ALONE))
    assert problem is not None
    assert "not in its base state" in problem
    assert "floor" in problem


async def test_a_stand_alone_instance_with_the_floor_is_in_its_base(
    j4: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _paths = j4
    stored = {**STAND_ALONE, "mixing.control": "mixing_valve"}
    assert await _base(run, monkeypatch, "standalone", "S1", stored) is None


async def test_an_entity_instance_without_the_floor_is_refused(
    j4: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _paths = j4
    stored = {"write_path": "entity"}
    problem = await _base(run, monkeypatch, "entity", "N12", stored)
    assert problem is not None
    assert "floor" in problem
    assert (
        await _base(run, monkeypatch, "entity", "N12", {**stored, "mixing.control": "mixing_valve"})
        is None
    )


async def test_a_gateway_without_a_floor_is_in_its_base(
    j4: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _paths = j4
    stored = {"write_path": "opentherm_gw", "topology": "gateway_with_thermostat"}
    assert await _base(run, monkeypatch, "gateway", "B7", stored) is None


async def test_a_scenario_of_any_role_does_not_ask_for_the_floor(
    j4: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Such a scenario takes each role's base as it is: only noted, never refused."""
    run, _paths = j4
    monkeypatch.setattr(run, "ANY_ROLE", {"DB1"})
    assert await _base(run, monkeypatch, "standalone", "DB1", dict(STAND_ALONE)) is None


# --- nothing connects ---------------------------------------------------------------------------


def test_the_guard_refuses_a_connection() -> None:
    """The guard these tests run under: a connect attempt fails the test."""
    with pytest.raises(AssertionError, match="connected to a host"):
        socket.create_connection(("192.0.2.1", 8123))


async def test_the_scenarios_run_on_the_stand_in_without_a_host(
    world: types.SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S3, B7 and N12 each run to their end on the scripted instance, under the guard."""
    monkeypatch.setattr(world.paths, "options_walk", _walker(world))
    await world.paths.S3(world.r)
    await world.run.B7(world.r)
    monkeypatch.setattr(world.paths, "options_walk", _handing_back_walker(world))
    world.ha.journal = ["kept_at_save", "took_over"]
    await world.paths.N12(world.r)
    assert world.ha.sim_calls  # the scenarios drove the scripted instance, nothing else
