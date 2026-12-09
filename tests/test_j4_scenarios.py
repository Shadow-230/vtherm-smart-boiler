"""J4's scenarios added after the run on qas 01ef0a6 (I12.27): registered for the gateway role;
V2 not run where VT's central boiler shows no device threshold, V3 and V4 where VT's entries are
not one central configuration and the three zones — changing nothing.

The runner's ``lib.py`` reads the test instances' access data when imported, so a stand-in takes
its place here, as in ``tests/test_j4_q5.py``: nothing connects anywhere."""

from __future__ import annotations

import importlib
import shutil
import subprocess
import sys
import time
import types
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from custom_components.vtherm_smart_boiler import device_template_loader as loader
from custom_components.vtherm_smart_boiler.const import CONTROL_TICK_SECONDS

J4 = Path(__file__).resolve().parents[1] / "devenv" / "j4"


@pytest.fixture
def j4(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, Any]]:
    """The runner's ``run`` and ``vt_boiler`` modules, loaded with a stand-in ``lib``."""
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
    vt_boiler = importlib.import_module("vt_boiler")
    yield sys.modules["run"], vt_boiler
    for name in set(sys.modules) - before:
        del sys.modules[name]


class FakeHA:
    def __init__(
        self, registry: list[dict[str, Any]], entries: list[dict[str, Any]] | None = None
    ) -> None:
        self.registry = registry
        self.entries = entries or []
        self.calls: list[tuple[Any, ...]] = []

    async def rest(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        assert (method, path) == ("GET", "/api/config/config_entries/entry")
        return 200, self.entries

    async def ws_cmd(self, payload: dict[str, Any]) -> list[dict[str, Any]]:
        assert payload == {"type": "config/entity_registry/list"}
        return self.registry

    async def call(self, *args: Any, **data: Any) -> None:
        self.calls.append(args)


def test_the_new_scenarios_are_registered_for_the_gateway(j4) -> None:
    run, vt_boiler = j4
    assert run.SCENARIOS["V2"] is vt_boiler.V2
    for sid in ("C7", "V2", "V3", "V4", "V5"):
        assert sid in run.SCENARIOS
        assert run.scenario_roles(sid) == {"gateway"}
    assert "M2" not in run.SCENARIOS  # I14.3: the modulation cap is gone


@pytest.mark.parametrize(
    "registry",
    [
        pytest.param([], id="empty"),
        pytest.param(
            [{"platform": "versatile_thermostat", "unique_id": "other", "entity_id": "number.x"}],
            id="another_number",
        ),
        pytest.param(
            [{"platform": "other", "unique_id": "boiler_activation_threshold", "entity_id": "n.y"}],
            id="another_platform",
        ),
    ],
)
async def test_v2_is_not_run_without_vts_device_threshold(j4, registry: list[dict]) -> None:
    run, vt_boiler = j4
    ha = FakeHA(registry)
    with pytest.raises(run.NotRun, match="device threshold"):
        await vt_boiler.V2(run.Run(ha, {}))
    assert ha.calls == []


async def test_v2_finds_vts_device_threshold_by_its_unique_id(j4) -> None:
    run, vt_boiler = j4
    registry = [
        {
            "platform": "versatile_thermostat",
            "unique_id": "boiler_activation_threshold",
            "entity_id": "number.central_configuration_number_activation_threshold",
        }
    ]
    found = await vt_boiler.vt_threshold(run.Run(FakeHA(registry), {}))
    assert found == "number.central_configuration_number_activation_threshold"


def _vt(title: str) -> dict[str, Any]:
    return {"domain": "versatile_thermostat", "title": title, "entry_id": title}


ZONES = [_vt("zone_living"), _vt("zone_bedroom"), _vt("zone_bath")]


@pytest.mark.parametrize("sid", ["V3", "V4"])
@pytest.mark.parametrize(
    "entries",
    [
        pytest.param([], id="none"),
        pytest.param(ZONES, id="no_central"),
        pytest.param([_vt("Central"), *ZONES[:2]], id="a_zone_missing"),
        pytest.param([_vt("Central"), _vt("Other"), *ZONES], id="two_others"),
    ],
)
async def test_v3_and_v4_are_not_run_without_vts_entries(j4, sid: str, entries: list[dict]) -> None:
    run, vt_boiler = j4
    ha = FakeHA([], entries)
    with pytest.raises(run.NotRun, match="central configuration"):
        await getattr(vt_boiler, sid)(run.Run(ha, {}))
    assert ha.calls == []


async def test_vts_entries_are_told_apart_by_their_titles(j4) -> None:
    run, vt_boiler = j4
    entries = [_vt("Central"), *ZONES, {"domain": "other", "title": "x", "entry_id": "x"}]
    central, zones = await vt_boiler.vt_entries(run.Run(FakeHA([], entries), {}))
    assert central["title"] == "Central"
    assert [zone["title"] for zone in zones] == ["zone_living", "zone_bedroom", "zone_bath"]


def test_the_device_file_scenarios_run_on_the_entity_instance(j4) -> None:
    """T9: N9 (EMS-ESP's lapsing setpoint) and N10 (ESPHome's held setpoint) are modes of the
    entity instance: registered for its role, and its base names the connection they change
    and put back, so an instance one of them left on another connection runs nothing."""
    run, _vt_boiler = j4
    paths = importlib.import_module("paths")
    for sid in ("N9", "N10"):
        assert run.SCENARIOS[sid] is getattr(paths, sid)
        assert run.scenario_roles(sid) == {"entity"}
    base = {"write_path": "entity", **run.BASE_EXPECT["entity"]}
    assert run.base_drift(base) == []
    assert run.base_drift(base | {"boiler.connection": "esphome"}) == [
        "boiler.connection: 'esphome', the base 'other_entity'"
    ]
    assert paths.BASE_ENTITY["connection"] == {"connection": "other_entity"}


@pytest.mark.parametrize(
    ("confirmation", "handed"),
    [
        ("confirmed", True),
        ("unverified", True),  # one entity, written and read back: by design (L41)
        ("waiting", False),
        ("not_confirmed", False),
        ("taken_by_other", False),
        ("confirmed_by_gateway", False),  # no gateway on the entity path
        (None, False),
    ],
)
def test_n10_takes_the_hand_back_as_shown_on_one_entity(
    j4, confirmation: str | None, handed: bool
) -> None:
    """L41 (J4 on qas 69ece67): N10 said "confirmed" but checked only the alarm; on one entity
    the plugin shows the hand-back unverified (``core/hand_back.py``, ``CheckSource.SELF``). N10
    now asks that it no longer waits, never that it is confirmed."""
    paths = importlib.import_module("paths")
    assert paths.hand_back_settled(confirmation) is handed


def test_the_trim_scenario_is_registered(j4) -> None:
    """Q6, the comfort correction's trim (I13.3), beside the corrections' other scenarios."""
    run, _vt_boiler = j4
    corrections = importlib.import_module("corrections")
    assert run.SCENARIOS["Q6"] is corrections.Q6
    assert run.scenario_roles("Q6") == {"gateway"}


def test_the_runner_offers_the_comfort_correction_as_the_plugin_does(j4) -> None:
    """I22 (the owner's decision of 2026-12-08): the runner's switch is the plugin's — while
    the comfort correction is not offered, the scenarios that switch it on read NOT RUN
    (``tests/test_j4_q5.py``), and neither instance 1's base nor its setup asks it, as no form
    does (``tests/integration/test_j4_walk.py``, ``test_j4_setup.py``)."""
    from custom_components.vtherm_smart_boiler.control_config import comfort_correction_offered

    run, _vt_boiler = j4
    options = importlib.import_module("options")
    setup = importlib.import_module("setup_instance")
    assert options.CORRECTION_OFFERED is comfort_correction_offered()
    assert run.CORRECTION_OFFERED is options.CORRECTION_OFFERED
    if not options.CORRECTION_OFFERED:
        assert "comfort_correction" not in options.BASE_GATEWAY
        assert "comfort_correction" not in options.BASE_STARTS
        assert "comfort_correction" not in setup.CURVE


# --- X1, the broken device file (I19.12): registered, and its commands on the test machine ----


def test_the_broken_device_file_scenario_is_registered_for_the_gateway(j4) -> None:
    run, _vt_boiler = j4
    device_files = importlib.import_module("device_files")
    assert run.SCENARIOS["X1"] is device_files.X1
    assert run.scenario_roles("X1") == {"gateway"}


def _instance(tmp_path: Path, marker: bool = True) -> Path:
    """A test instance's directory as the deploy leaves it: the plugin's device files, and the
    marker that says it is the test LXC's."""
    directory = tmp_path / "instance"
    shutil.copytree(
        loader.FOLDER, directory / "custom_components/vtherm_smart_boiler/device_templates"
    )
    if marker:
        (directory / ".vtherm-smart-boiler-test-ha").touch()
    return directory


def _on_host(command: str) -> str:
    """The command as ``lib.ssh`` sends it, in a local shell: what it printed."""
    done = subprocess.run(["bash", "-c", command], capture_output=True, text=True, check=False)
    return done.stdout.strip()


def _left_beside(directory: Path, device_files: Any) -> list[str]:
    return sorted(path.name for path in (directory / device_files.PLUGIN_DIR).iterdir())


def test_x1s_commands_break_the_gateway_file_and_put_it_back(j4, tmp_path: Path) -> None:
    """The broken copy is the shipped file with one line more, which the plugin's check refuses;
    broken again — an earlier run that stopped before its restore —, the good copy is kept; the
    restore puts the shipped file back, and again changes nothing."""
    device_files = importlib.import_module("device_files")
    directory = _instance(tmp_path)
    shipped = (loader.FOLDER / "otgw.yaml").read_text(encoding="utf-8")
    target = directory / device_files.DEVICE_FILE
    assert _on_host(device_files.break_command(str(directory))) == "broken"
    broken = target.read_text(encoding="utf-8")
    assert broken == shipped.replace("    min_c: 8\n", "    min_c: 8\n    max_c: 90\n")
    with pytest.raises(loader.TemplateError, match="max_c"):
        loader.check_template(yaml.safe_load(broken), "otgw.yaml")
    assert _on_host(device_files.break_command(str(directory))) == "broken"
    assert target.read_text(encoding="utf-8") == broken
    assert (directory / device_files.GOOD_COPY).read_text(encoding="utf-8") == shipped
    for _again in range(2):
        assert _on_host(device_files.restore_command(str(directory))) == "good"
        assert target.read_text(encoding="utf-8") == shipped
    assert _left_beside(directory, device_files) == ["device_templates"]


def test_x1s_commands_change_nothing_outside_the_test_lxc(j4, tmp_path: Path) -> None:
    device_files = importlib.import_module("device_files")
    directory = _instance(tmp_path, marker=False)
    before = (directory / device_files.DEVICE_FILE).read_bytes()
    for command in (device_files.break_command, device_files.restore_command):
        assert "not the test LXC" in _on_host(command(str(directory)))
    assert (directory / device_files.DEVICE_FILE).read_bytes() == before
    assert _left_beside(directory, device_files) == ["device_templates"]


def test_x1s_break_leaves_a_file_without_its_line_as_it_was(j4, tmp_path: Path) -> None:
    """A gateway file that no longer holds ``min_c: 8`` once — a later version's — is not
    broken some other way: nothing changes, and X1 says so."""
    device_files = importlib.import_module("device_files")
    directory = _instance(tmp_path)
    target = directory / device_files.DEVICE_FILE
    target.write_text(
        target.read_text(encoding="utf-8").replace("min_c: 8", "min_c: 9"), encoding="utf-8"
    )
    before = target.read_bytes()
    assert "nothing changed" in _on_host(device_files.break_command(str(directory)))
    assert target.read_bytes() == before
    assert _left_beside(directory, device_files) == ["device_templates"]


class FakeZonesHA:
    """VT's zones as their climates show them: duty (0–1), temperature, setpoint."""

    def __init__(self, zones: dict[str, tuple[Any, Any, Any]]) -> None:
        self.zones = zones

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        shown = self.zones.get(entity_id.removeprefix("climate."))
        if shown is None:
            return None
        duty, temperature, setpoint = shown
        return {
            "state": "heat",
            "attributes": {
                "on_percent": duty,
                "current_temperature": temperature,
                "temperature": setpoint,
            },
        }


SATISFIED = {"zone_living": (0.3, 20.6, 20.7), "zone_bedroom": (0.2, 19.5, 19.6)}


@pytest.mark.parametrize(
    ("bath", "blocked"),
    [
        pytest.param((0.4, 21.0, 21.2), None, id="holds"),
        pytest.param((0.7, 21.0, 21.2), "zone_bath 70 % open", id="open"),
        pytest.param((0.4, 20.8, 21.2), None, id="under_its_setpoint_under_70_percent"),
        pytest.param((1.0, 20.8, 21.2), "zone_bath 100 % open", id="short"),
        pytest.param((None, 21.0, 21.2), "zone_bath not shown", id="no_duty"),
    ],
)
async def test_q6s_precondition_is_the_trims(j4, bath: tuple, blocked: str | None) -> None:
    """I12.30 (L23), L30: the trim acts only while every room is under 70 % open — a room the
    plugin counts short is fully open, 70 % open already; one under its setpoint and under 70 %
    open does not stop it; Q6 checks that before it waits for a trim."""
    run, _vt_boiler = j4
    corrections = importlib.import_module("corrections")
    r = run.Run(FakeZonesHA({**SATISFIED, "zone_bath": bath}), {})
    found = await corrections.trim_blocked(r)
    if blocked is None:
        assert found is None
    else:
        assert found is not None
        assert found.startswith(blocked)


# --- L43: the clean state waits for fresh data and nothing owed ---------------------------------


class SettlingHA:
    """The plugin's connection and the control state's hand-back confirmation, each read in
    turn from its list (the last one kept), on a clock that only waits move."""

    def __init__(self, connection: list[str], confirmation: list[str | None]) -> None:
        self.connection, self.confirmation = connection, confirmation
        self.clock = 0.0

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        if entity_id == "connection":
            shown = self.connection.pop(0) if len(self.connection) > 1 else self.connection[0]
            return {"state": shown, "attributes": {}}
        if entity_id == "control_state":
            owed = self.confirmation.pop(0) if len(self.confirmation) > 1 else self.confirmation[0]
            return {"state": "disabled", "attributes": {"hand_back_confirmation": owed}}
        return None

    async def wait(self, seconds: float) -> None:
        self.clock += seconds


@pytest.fixture
def clock() -> SettlingHA:
    return SettlingHA(["on"], [None])


@pytest.mark.parametrize(
    ("connection", "confirmation", "lost", "waited"),
    [
        pytest.param(["on"], [None], False, 0.0, id="clean"),
        pytest.param(["on"], ["confirmed_by_gateway"], False, 0.0, id="handed_back_before"),
        pytest.param(["off", "off", "on"], [None], False, 20.0, id="fresh_again"),
        pytest.param(["on"], ["not_confirmed", "waiting", None], False, 20.0, id="owed"),
        # The link lost before the reset: fresh for the plugin's 10 min after a repeated loss.
        pytest.param(["off", "on"], [None], True, 10.0 + 620.0, id="lost_link"),
        pytest.param(["unknown"], [None], False, 0.0, id="no_link_mapped"),
    ],
)
async def test_the_clean_state_waits_until_settled(
    j4, clock: SettlingHA, connection, confirmation, lost: bool, waited: float
) -> None:
    run, _vt_boiler = j4
    clock.connection, clock.confirmation = connection, confirmation
    r = run.Run(clock, {})
    assert await r.settle(lost) == []
    assert clock.clock == waited


async def test_the_clean_state_gives_up_at_its_bound(j4, clock: SettlingHA) -> None:
    """Still owed, or not fresh, after ``SETTLE_LIMIT_S``: what is left, said in the notes —
    the runner does not start the next scenario on it (``Run.start_clean``)."""
    run, _vt_boiler = j4
    clock.connection, clock.confirmation = ["off"], ["not_confirmed"]
    r = run.Run(clock, {})
    left = await r.settle(False)
    assert left == [
        "the boiler's data not fresh (its connection off)",
        "a hand-back owed (not_confirmed)",
    ]
    assert run.SETTLE_LIMIT_S <= clock.clock < run.SETTLE_LIMIT_S + run.SETTLE_POLL_S
    assert any(n.startswith("     not clean after") for n in r.notes), r.notes


# --- E5: VT's "Stopped" ends heating at once (the owner, 2026-12-07; replaces L45) ---------------

CH_READ_BACK = "binary_sensor.otgw_sim_boiler_master_ch_enabled"
_WITH_CONTROL: Any = object()


class StoppedHA:
    """The instance as E5 meets it, on a clock only the runner's waits move (``time.time()`` at
    the start, plus them): control heating from ``heat_from`` seconds — its demand, and the
    gateway's CH enable read back on — until ``off_after`` seconds after VT's "Stopped", then idle
    with its CH command off, logged then; the gateway's CH enable read back off
    ``gateway_off_after`` seconds after "Stopped" — by default with control's command; None:
    never, as where the command does not reach the boiler — and on again
    ``gateway_on_again_after`` seconds after it, if given. ``heats`` False: no heating before
    "Stopped" (L49); ``ch_lasts``: the gateway's CH enable on only this long from the start, a
    start that does not hold (L50). Every read of the gateway's CH enable is kept (``reads``)."""

    def __init__(
        self,
        off_after: float | None,
        heats: bool = True,
        *,
        gateway_off_after: Any = _WITH_CONTROL,
        gateway_on_again_after: float | None = None,
        heat_from: float = 0.0,
        ch_lasts: float | None = None,
    ) -> None:
        self.heats = heats
        self.heat_from = heat_from
        self.ch_lasts = ch_lasts
        self.start = time.time()
        self.elapsed = 0.0
        self.stopped_at: float | None = None
        self.off_after = off_after
        self.gateway_off_after = (
            off_after if gateway_off_after is _WITH_CONTROL else gateway_off_after
        )
        self.gateway_on_again_after = gateway_on_again_after
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self.reads: list[tuple[float, str]] = []

    def _since_stopped(self, seconds: float | None) -> bool:
        """``seconds`` after "Stopped" have passed: never where None, nor before "Stopped"."""
        return (
            self.stopped_at is not None
            and seconds is not None
            and self.elapsed >= self.stopped_at + seconds
        )

    def _heating(self) -> bool:
        return self.heats and self.elapsed >= self.heat_from

    def _gateway_on(self) -> bool:
        if self._since_stopped(self.gateway_on_again_after):
            return True
        lapsed = self.ch_lasts is not None and self.elapsed >= self.heat_from + self.ch_lasts
        return self._heating() and not lapsed and not self._since_stopped(self.gateway_off_after)

    async def call(self, domain: str, service: str, **data: Any) -> None:
        self.calls.append((domain, service, data))
        if (domain, data.get("option")) == ("select", "Stopped"):
            self.stopped_at = self.elapsed

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        if entity_id == "control_state":
            heating = self._heating() and not self._since_stopped(self.off_after)
            reasons = ["demand"] if heating else []
            return {"state": "heating" if heating else "idle", "attributes": {"reasons": reasons}}
        if entity_id == CH_READ_BACK:
            read = "on" if self._gateway_on() else "off"
            self.reads.append((self.elapsed, read))
            return {"state": read, "attributes": {}}
        return None

    def since(self, t: float, kind: str | None = None) -> list[tuple[float, str, object]]:
        if not self._since_stopped(self.off_after) or kind not in (None, "ch"):
            return []
        assert self.stopped_at is not None
        assert self.off_after is not None
        at = self.start + self.stopped_at + self.off_after
        return [(at, "ch", False)] if at >= t else []

    async def issues(self) -> list[dict[str, Any]]:
        return []

    async def wait(self, seconds: float) -> None:
        self.elapsed += seconds

    async def until(self, predicate: Any, within: float, poll: float = 2.0) -> float | None:
        began = self.elapsed
        while self.elapsed - began < within:
            if await predicate():
                return self.elapsed - began
            self.elapsed += poll
        return None


def _e5(run: Any, ha: StoppedHA) -> Any:
    class Switched(run.Run):
        async def switch(self, on: bool, refusal_ok: bool = False) -> dict:
            return {}

    return Switched(ha, {})


def _failed(r: Any) -> list[str]:
    return [n for n in r.notes if n.startswith("FAIL")]


def _frost_room(ha: StoppedHA) -> bool:
    return any(call[2] == {"zone": "zone_living", "temperature": 4.0} for call in ha.calls)


async def test_e5_passes_where_heating_stops_at_once(j4) -> None:
    """The owner's decision of 2026-12-07 (J4 on qas e31cbda asked; it replaces L45's of the same
    day): VT's "Stopped" holds every room off by its central mode, and heating goes off at once —
    a control step after it, at the gateway as in control's command (L50). Then the room at 4 °C
    gets no heat: the gateway's CH enable stays off."""
    run, _vt_boiler = j4
    ha = StoppedHA(off_after=10.0)
    r = _e5(run, ha)
    await run.SCENARIOS["E5"](r)
    assert r.ok, r.notes
    assert _frost_room(ha)
    assert ha.stopped_at is not None
    after = [read for at, read in ha.reads if at >= ha.stopped_at + 10.0]
    assert len(after) > run.E5_FROST_S / run.E5_POLL_S, ha.reads
    assert set(after) == {"off"}
    assert run.E5_STOP_S < run.VT_OFF_HOLD_S


async def test_e5_lets_heating_run_at_the_gateway_before_stopped(j4) -> None:
    """L50 (J4 on qas d501a71): E5 pressed "Stopped" 20 ms after heating started. Now heating,
    once seen, runs ``E5_RUN_S`` first — at least two of the plugin's control steps — with the
    gateway's CH enable read back on at a read every ``E5_POLL_S``."""
    run, _vt_boiler = j4
    ha = StoppedHA(off_after=10.0, heat_from=12.0)
    r = _e5(run, ha)
    await run.SCENARIOS["E5"](r)
    assert r.ok, r.notes
    assert ha.stopped_at is not None
    seen_on = min(at for at, read in ha.reads if read == "on")
    assert seen_on >= ha.heat_from
    assert ha.stopped_at - seen_on >= run.E5_RUN_S
    before = [(at, read) for at, read in ha.reads if seen_on <= at <= ha.stopped_at]
    assert {read for _at, read in before} == {"on"}
    assert len({at for at, _read in before}) > run.E5_RUN_S / run.E5_POLL_S
    assert run.E5_RUN_S >= 2 * CONTROL_TICK_SECONDS


async def test_e5_fails_where_heating_does_not_hold_at_the_gateway_before_stopped(j4) -> None:
    """Heating seen on, then the gateway's CH enable off within ``E5_RUN_S``: a start that did not
    hold proves nothing about "Stopped" — one failure, and VT's central mode not set at all."""
    run, _vt_boiler = j4
    ha = StoppedHA(off_after=10.0, ch_lasts=5.0)
    r = _e5(run, ha)
    await run.SCENARIOS["E5"](r)
    failed = _failed(r)
    assert len(failed) == 1, r.notes
    assert failed[0].startswith(f"FAIL heating ran {run.E5_RUN_S:g} s before Stopped"), failed
    assert not any(call[0] == "select" for call in ha.calls)


@pytest.mark.parametrize("gateway_off_after", [None, 130.0], ids=["never", "after_the_hold"])
async def test_e5_fails_where_ch_stays_on_at_the_gateway(
    j4, gateway_off_after: float | None
) -> None:
    """L50: control idle with its CH command off a control step after "Stopped" — all E5 read
    before — while the gateway's CH enable stays on, never off or only after the 2-min hold:
    the boiler still heats. E5 must not pass on control's state alone — one failure, the
    gateway's, judged within ``E5_STOP_S``, and no room set to 4 °C after it."""
    run, _vt_boiler = j4
    ha = StoppedHA(off_after=10.0, gateway_off_after=gateway_off_after)
    r = _e5(run, ha)
    await run.SCENARIOS["E5"](r)
    failed = _failed(r)
    assert len(failed) == 1, r.notes
    assert failed[0].startswith("FAIL the gateway's CH enable off at once after Stopped"), failed
    assert any(n.startswith("ok   control idle with its CH command off") for n in r.notes)
    assert ha.stopped_at is not None
    assert ha.elapsed - ha.stopped_at <= run.E5_STOP_S + run.E5_POLL_S
    assert not _frost_room(ha)


async def test_e5_fails_where_control_still_heats_though_the_gateway_is_off(j4) -> None:
    """Control's state stays the second witness: the gateway's CH enable off after "Stopped"
    while control still says it heats, with no CH command off — one failure, control's."""
    run, _vt_boiler = j4
    ha = StoppedHA(off_after=None, gateway_off_after=10.0)
    r = _e5(run, ha)
    await run.SCENARIOS["E5"](r)
    failed = _failed(r)
    assert len(failed) == 1, r.notes
    assert failed[0].startswith("FAIL control idle with its CH command off"), failed
    assert not _frost_room(ha)


@pytest.mark.parametrize("off_after", [130.0, None], ids=["after_the_hold", "never"])
async def test_e5_fails_where_heating_waits_for_the_hold_or_never_stops(
    j4, off_after: float | None
) -> None:
    """Heating off only after the 2-min hold — the rule before the owner's decision — or never:
    both witnesses fail, judged within ``E5_STOP_S`` of "Stopped", and no room set to 4 °C."""
    run, _vt_boiler = j4
    ha = StoppedHA(off_after=off_after)
    r = _e5(run, ha)
    await run.SCENARIOS["E5"](r)
    failed = _failed(r)
    assert len(failed) == 2, r.notes
    assert failed[0].startswith("FAIL the gateway's CH enable off at once after Stopped"), failed
    assert failed[1].startswith("FAIL control idle with its CH command off"), failed
    assert ha.stopped_at is not None
    assert ha.elapsed - ha.stopped_at <= run.E5_STOP_S + run.E5_POLL_S
    assert not _frost_room(ha)


async def test_e5_fails_where_ch_comes_back_on_at_the_gateway_with_the_room_at_4(j4) -> None:
    """The room at 4 °C: the gateway's CH enable read every ``E5_POLL_S`` for ``E5_FROST_S`` — on
    again once, though control stays idle, is heat behind the valve VT keeps closed."""
    run, _vt_boiler = j4
    ha = StoppedHA(off_after=10.0, gateway_on_again_after=20.0)
    r = _e5(run, ha)
    await run.SCENARIOS["E5"](r)
    failed = _failed(r)
    assert len(failed) == 1, r.notes
    assert failed[0].startswith("FAIL no heat for a room at 4 °C"), failed
    assert _frost_room(ha)


async def test_e5_fails_where_heating_was_not_on_before_stopped(j4) -> None:
    """L49 (J4 on qas 26fea48): E5 passed while the boiler had not heated before "Stopped" — it
    proved nothing. Now heating on for the living room, put 2 K under its target, is checked
    first: without it E5 fails on that, within ``E5_HEAT_S``, and sets VT's central mode not at
    all."""
    run, _vt_boiler = j4
    ha = StoppedHA(off_after=10.0, heats=False)
    r = _e5(run, ha)
    await run.SCENARIOS["E5"](r)
    failed = _failed(r)
    assert len(failed) == 1, r.notes
    assert failed[0].startswith("FAIL heating on before Stopped"), failed
    assert ha.elapsed <= run.E5_HEAT_S + 5.0
    assert (
        "boiler_sim",
        "set_room_temperature",
        {"zone": "zone_living", "temperature": 18.5},
    ) in ha.calls
    assert not any(call[0] == "select" for call in ha.calls)


# --- I23: heating held through VT's activation delay (V6 on the gateway, R19 on the relay) -------

THRESHOLD = "number.central_configuration_number_activation_threshold"


class DelayHA:
    """The instance as V6 and R19 meet it, on a clock only the runner's waits move
    (``time.time()`` at the start, plus them): VT's central configuration and three zones, its
    device threshold at 1, the plugin heating on VT's call. Raised above any count, the threshold
    turns VT's helper off at once; put back, VT waits its delay of 120 s, then turns it on.
    ``holds``: the plugin holds heating through VT's wait (I23); else, as before I23, it follows
    VT's "off" once it has lasted 2 minutes, and sends its "off" then — the gateway's CH
    (``since``) and the relay (``calls``)."""

    def __init__(self, holds: bool) -> None:
        self.holds = holds
        self.start = time.time()
        self.elapsed = 0.0
        self.off_at: float | None = None
        self.wait_at: float | None = None
        self.asked: list[tuple[str, str, dict[str, Any]]] = []

    def _helper_on(self) -> bool:
        if self.off_at is None:
            return True
        return self.wait_at is not None and self.elapsed >= self.wait_at + 120.0

    def _went_off(self) -> float | None:
        """When the plugin sent "off" (seconds on the clock): never while it holds, nor where
        VT's "on" came before its 2 minutes."""
        if self.holds or self.off_at is None:
            return None
        at = self.off_at + 120.0
        if self.wait_at is not None and self.wait_at + 120.0 <= at:
            return None
        return at if self.elapsed >= at else None

    def _heating(self) -> bool:
        return self._helper_on() or self._went_off() is None

    def _reasons(self) -> list[str]:
        if self._helper_on():
            return ["outdoor_sensor", "demand"]
        if not self._heating():
            return ["outdoor_sensor", "no_demand", "activation_delay"]
        held = self.holds and self.wait_at is not None
        return ["outdoor_sensor", "activation_delay_held" if held else "demand"]

    async def ws_cmd(self, payload: dict[str, Any]) -> Any:
        if payload["type"] == "config/entity_registry/list":
            return [
                {
                    "platform": "versatile_thermostat",
                    "unique_id": "boiler_activation_threshold",
                    "entity_id": THRESHOLD,
                }
            ]
        assert payload["type"] == "vtherm_smart_boiler/journal"
        kinds = ["delay_hold"] if self.holds else ["call_off", "call_on"]
        return {"entries": [{"kind": kind} for kind in kinds]}

    async def rest(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        assert (method, path) == ("GET", "/api/config/config_entries/entry")
        return 200, [_vt("Central"), *ZONES]

    async def call(self, domain: str, service: str, **data: Any) -> None:
        self.asked.append((domain, service, data))
        if (domain, service) != ("number", "set_value"):
            return
        if data["value"] == 9:
            self.off_at = self.elapsed
        elif self.off_at is not None and self.wait_at is None:
            self.wait_at = self.elapsed

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        on = {True: "on", False: "off"}
        if entity_id == "input_boolean.j4_vt_central_boiler":
            return {"state": on[self._helper_on()], "attributes": {}}
        if entity_id == THRESHOLD:
            return {"state": "1.0", "attributes": {}}
        if entity_id == "control_state":
            shown = "heating" if self._heating() else "idle"
            return {"state": shown, "attributes": {"reasons": self._reasons()}}
        if entity_id == "boiler_called":
            return {"state": on[self._heating()], "attributes": {}}
        return None

    def since(self, t: float, kind: str | None = None) -> list[tuple[float, str, object]]:
        went = self._went_off()
        if went is None or kind not in (None, "ch"):
            return []
        at = self.start + went
        return [(at, "ch", False)] if at >= t else []

    @property
    def calls(self) -> list[tuple[float, str, str, dict[str, Any]]]:
        """What the plugin sent the relay, as the runner captures Home Assistant's calls."""
        went = self._went_off()
        if went is None:
            return []
        return [(self.start + went, "switch", "turn_off", {"entity_id": "switch.boiler_sim_relay"})]

    async def wait(self, seconds: float) -> None:
        self.elapsed += seconds

    async def until(self, predicate: Any, within: float, poll: float = 2.0) -> float | None:
        began = self.elapsed
        while self.elapsed - began < within:
            if await predicate():
                return self.elapsed - began
            self.elapsed += poll
        return None


def _hold_run(run: Any, ha: DelayHA) -> Any:
    class Switched(run.Run):
        async def switch(self, on: bool, refusal_ok: bool = False) -> dict:
            return {}

    return Switched(ha, {})


@pytest.fixture
def vt_fields(j4, monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """VT's options flow, as the scenarios save VT's fields through it: each save noted."""
    _run, vt_boiler = j4
    saved: list[dict[str, Any]] = []

    async def save(_rest: Any, entry_id: str, step: str, changes: dict[str, Any]) -> bool:
        saved.append({"entry": entry_id, "step": step, **changes})
        return True

    monkeypatch.setattr(vt_boiler, "set_vt_fields", save)
    return saved


def test_the_delay_hold_scenarios_are_registered(j4) -> None:
    """I23: V6 on the gateway, R19 on the relay path — one scenario, each path's "off"."""
    run, vt_boiler = j4
    paths = importlib.import_module("paths")
    assert run.SCENARIOS["V6"] is vt_boiler.V6
    assert run.SCENARIOS["R19"] is paths.R19
    assert run.scenario_roles("V6") == {"gateway"}
    assert run.scenario_roles("R19") == {"relay"}
    assert paths.delay_hold is vt_boiler.delay_hold
    assert vt_boiler.GAP_S < run.VT_OFF_HOLD_S  # VT waits again inside the hold of its "off"


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_the_delay_hold_passes_where_heating_is_held(
    j4, vt_fields: list[dict[str, Any]], sid: str
) -> None:
    """I23: VT's "off" at a cycle's boundary, then its wait of 120 s 20 s later — the plugin
    heating at every look, the reason ``activation_delay_held``, "Heat call" on, no "off" to the
    boiler, the journal's hold: a pass. VT's delay is set to 120 s, then put back to 0, and its
    threshold put back as it was."""
    run, _vt_boiler = j4
    importlib.import_module("paths")
    ha = DelayHA(holds=True)
    r = _hold_run(run, ha)
    await run.SCENARIOS[sid](r)
    assert r.ok, r.notes
    assert [f["central_boiler_activation_delay_sec"] for f in vt_fields] == [120, 0]
    thresholds = [data["value"] for _d, service, data in ha.asked if service == "set_value"]
    assert thresholds[:2] == [9, 1.0]
    assert thresholds[-1] == 1.0
    assert ha.off_at is not None
    assert ha.wait_at is not None
    assert ha.wait_at - ha.off_at == 20.0


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_the_delay_hold_fails_where_vts_off_stops_heating_during_its_wait(
    j4, vt_fields: list[dict[str, Any]], sid: str
) -> None:
    """I23, negative: the rule before I23 — VT's "off" followed once it has lasted 2 minutes,
    though VT waits its delay meanwhile — fails: heating off at a look, the "off" sent to the
    boiler (the gateway's CH, the relay), the journal's call off."""
    run, _vt_boiler = j4
    importlib.import_module("paths")
    ha = DelayHA(holds=False)
    r = _hold_run(run, ha)
    await run.SCENARIOS[sid](r)
    failed = [n for n in r.notes if n.startswith("FAIL")]
    assert any(n.startswith("FAIL heating at every look") for n in failed), r.notes
    assert any(n.startswith("FAIL no 'off' to the boiler") for n in failed), r.notes
    assert any(n.startswith("FAIL the journal") for n in failed), r.notes
    assert [f["central_boiler_activation_delay_sec"] for f in vt_fields] == [120, 0]


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_the_delay_hold_is_not_run_without_vts_entries(j4, sid: str) -> None:
    """Negative: VT's entries not one central configuration and the three zones — NOT RUN,
    nothing changed."""
    run, _vt_boiler = j4
    importlib.import_module("paths")
    ha = FakeHA([], ZONES)
    with pytest.raises(run.NotRun, match="central configuration"):
        await run.SCENARIOS[sid](run.Run(ha, {}))
    assert ha.calls == []


# --- L40: L1's long-burn cause against the rooms it names ---------------------------------------


def _burn(state: str, reason: str | None, zones: list[str]) -> dict[str, Any]:
    return {"state": state, "attributes": {"reason": reason, "zones": zones, "rooms": zones}}


@pytest.mark.parametrize(
    ("burn", "report"),
    [
        (
            _burn("on", "room_not_warming", ["climate.zone_bath"]),
            ("room_not_warming", ("climate.zone_bath",)),
        ),
        (
            _burn("on", "water_too_cool", ["climate.zone_living", "climate.zone_bath"]),
            ("water_too_cool", ("climate.zone_bath", "climate.zone_living")),
        ),
        (_burn("on", "power_limit", ["climate.zone_bath"]), None),  # another cause: not L1's
        (_burn("off", None, []), None),
        ({}, None),
    ],
)
def test_l1_reads_the_cause_with_the_rooms_it_names(j4, burn: dict, report: tuple | None) -> None:
    run, _vt_boiler = j4
    assert run.long_burn_report(burn) == report


def test_l1_checks_the_cause_against_the_rooms_named(j4) -> None:
    """L40 (J4 on qas 5ae24ee and 69ece67): L1 kept the first report only and took either cause,
    whatever the rooms. The plugin names one short room of the three as that room's own
    (``room_not_warming``), more as the water's (``water_too_cool``; ``core/long_run.py``): each
    report is now held to the rooms named with it at the same read."""
    run, _vt_boiler = j4
    one, two = ("climate.zone_bath",), ("climate.zone_bath", "climate.zone_living")
    right = [(174, "room_not_warming", one), (302, "water_too_cool", two)]
    assert run.cause_mismatches(right) == []
    wrong = [
        (174, "water_too_cool", one),
        (302, "room_not_warming", two),
        (400, "water_too_cool", ()),
    ]
    assert run.cause_mismatches(right + wrong) == wrong


def test_n11_runs_on_the_entity_instance(j4) -> None:
    """L48: N11, EMS-ESP's boiler data over MQTT, is a mode of the entity instance, as N9."""
    run, _vt_boiler = j4
    module = importlib.import_module("ems_esp_mqtt")
    assert run.SCENARIOS["N11"] is module.N11
    assert run.scenario_roles("N11") == {"entity"}
    with pytest.raises(RuntimeError, match="taken twice"):
        module._register()


async def test_a_start_that_does_not_settle_stops_the_batch(
    j4, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L43 (review): an instance that does not settle cost the clean state's wait twice for
    every later scenario — at its start, then after it. At the first start that does not settle
    the batch stops: no clean state after it, and the scenarios left read NOT RUN at once, with
    what was left."""
    run, _vt_boiler = j4
    ran: list[str] = []
    starts: list[str] = []
    resets: list[str] = []
    written: list[str] = []
    left = [[], ["a hand-back owed (not_confirmed)"]]

    async def start_clean(self: Any) -> None:
        starts.append("start")
        found = left.pop(0)
        if found:
            raise run.NotSettled(f"the instance did not settle (L43): {'; '.join(found)}")

    async def reset(self: Any, options: bool = False) -> list[str]:
        resets.append("reset")
        return []

    async def nothing(*_args: Any, **_kwargs: Any) -> None:
        return None

    def scenario(sid: str) -> Any:
        async def fn(r: Any) -> None:
            ran.append(sid)

        fn.__doc__ = f"stand-in {sid}"
        return fn

    monkeypatch.setattr(run.Run, "start_clean", start_clean)
    monkeypatch.setattr(run.Run, "reset", reset)
    monkeypatch.setattr(run.Run, "zones_enabled", nothing)
    monkeypatch.setattr(run, "base_problem", nothing)
    monkeypatch.setattr(run, "append_result", written.append)
    sids = ["A91", "A92", "A93", "A94"]
    for sid in sids:
        monkeypatch.setitem(run.SCENARIOS, sid, scenario(sid))

    class Entities:
        async def entities(self) -> dict[str, str]:
            return {}

    await run.run_batch(Entities(), sids)
    assert ran == ["A91"]
    assert len(starts) == 2  # A91's, A92's; none after
    assert len(resets) == 1  # after A91 only
    verdicts = [text.split("\n")[1].split(" — ")[1].split(" (")[0] for text in written]
    assert verdicts == ["PASS", "NOT RUN", "NOT RUN", "NOT RUN"]
    for text in written[1:]:
        assert "did not settle (L43): a hand-back owed (not_confirmed)" in text
    for text in written[2:]:
        assert "at A92's start; the batch stopped there" in text
