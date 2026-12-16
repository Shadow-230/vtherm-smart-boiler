"""J4's scenarios for a settings save that keeps control (``devenv/j4/run.py`` and ``paths.py``):
S3 on the stand-alone gateway and B7 on the gateway with a thermostat — the override held through
the save, no hand-back — and N12 on the entity path, where the same save still hands back.

What each must prove is tested here against a scripted instance, not against the scenario's code:
the verdict of ``kept_through_save`` for every way the carry can fail alone, the settings put
back whatever fails, and registration. The runner's ``lib.py`` reads the test instances' access
data when imported, so a stand-in takes its place, as in ``tests/test_j4_scenarios.py``; a guard
fails any attempt to connect: nothing here reaches a host or a Home Assistant."""

from __future__ import annotations

import asyncio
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
            return {"state": self.control_state, "attributes": {}}
        if entity_id == "binary_sensor.boiler_sim_ch_active":
            return {"state": "on", "attributes": {}}
        return None

    def since(self, t: float, kind: str | None = None) -> list[tuple[float, str, object]]:
        return [c for c in self.commands if c[0] >= t and kind in (None, c[1])]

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
        self.clock.now += seconds

    async def until(self, predicate: Any, within: float, poll: float = 2.0) -> float | None:
        return 5.0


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
            return {}

        async def options(self, **changes: Any) -> dict[str, Any]:
            self.options_saved.append(changes)
            return {}

    async def nothing(*_args: Any, **_kwargs: Any) -> None:
        return None

    async def slope(_r: Any) -> float:
        return SLOPE

    monkeypatch.setattr(run, "page_slope", slope)
    monkeypatch.setattr(paths, "page_slope", slope)
    monkeypatch.setattr(paths, "rooms_call", nothing)
    return types.SimpleNamespace(
        run=run, paths=paths, clock=clock, ha=ha, r=Instance(), walks=walks, Instance=Instance
    )


def failed(r: Any) -> list[str]:
    return [n for n in r.notes if n.startswith("FAIL")]


async def noop_save() -> None:
    await asyncio.sleep(0)


# --- registration --------------------------------------------------------------------------------


def test_the_carry_scenarios_are_registered_for_their_roles(j4: tuple[Any, Any]) -> None:
    run, paths = j4
    assert run.SCENARIOS["S3"] is paths.S3
    assert run.SCENARIOS["B7"] is run.B7
    assert run.SCENARIOS["N12"] is paths.N12
    assert run.scenario_roles("S3") == {"standalone"}
    assert run.scenario_roles("B7") == {"gateway"}
    assert run.scenario_roles("N12") == {"entity"}
    assert "S3" in run.STANDALONE
    assert "B7" not in run.STANDALONE
    assert "N12" not in run.STANDALONE


@pytest.mark.parametrize(
    ("sid", "topology", "drift"),
    [
        ("S3", "gateway_standalone", False),
        ("S3", "gateway_with_thermostat", True),  # S3 on the thermostat topology: not run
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
    assert world.r.switched == [True]
    assert world.r.ok, world.r.notes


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
