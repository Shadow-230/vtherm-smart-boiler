"""J4's scenarios added after the run on qas 01ef0a6 (I12.27): registered for the gateway role;
V2 not run where VT's central boiler shows no device threshold, V3 and V4 where VT's entries are
not one central configuration and the three zones — changing nothing.

The runner's ``lib.py`` reads the test instances' access data when imported, so a stand-in takes
its place here, as in ``tests/test_j4_q5.py``: nothing connects anywhere."""

from __future__ import annotations

import importlib
import math
import re
import shutil
import subprocess
import sys
import time
import types
from collections.abc import Iterator
from datetime import UTC, datetime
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


PIN_C = {"sensor.private": {"suggested_unit_of_measurement": "°C"}}


async def test_registry_options_keeps_only_the_plugin_s_entities_by_entity_id(j4) -> None:
    run, _vt_boiler = j4
    registry = [
        {"platform": "vtherm_smart_boiler", "entity_id": "sensor.a", "options": PIN_C},
        {"platform": "versatile_thermostat", "entity_id": "sensor.vt", "options": PIN_C},
        {"platform": "mqtt", "entity_id": "sensor.m", "options": PIN_C},
        {"entity_id": "sensor.no_platform", "options": PIN_C},
        {"platform": None, "entity_id": "sensor.none_platform", "options": PIN_C},
        {"platform": "vtherm_smart_boiler_other", "entity_id": "sensor.near", "options": PIN_C},
        {"platform": "vtherm_smart_boiler", "entity_id": "sensor.b", "options": {"sensor": {}}},
    ]
    found = await run._registry_options(run.Run(FakeHA(registry), {}))
    assert found == {"sensor.a": PIN_C, "sensor.b": {"sensor": {}}}


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param({"platform": "vtherm_smart_boiler", "entity_id": "sensor.a"}, id="missing"),
        pytest.param(
            {"platform": "vtherm_smart_boiler", "entity_id": "sensor.a", "options": None},
            id="none",
        ),
        pytest.param(
            {"platform": "vtherm_smart_boiler", "entity_id": "sensor.a", "options": {}}, id="empty"
        ),
    ],
)
async def test_registry_options_of_an_entity_without_options_are_empty(
    j4, entry: dict[str, Any]
) -> None:
    run, _vt_boiler = j4
    found = await run._registry_options(run.Run(FakeHA([entry]), {}))
    assert found == {"sensor.a": {}}


@pytest.mark.parametrize("registry", [[], None])
async def test_registry_options_of_an_empty_or_no_answer_is_nothing(
    j4, registry: list[dict[str, Any]] | None
) -> None:
    run, _vt_boiler = j4
    found = await run._registry_options(run.Run(FakeHA(registry), {}))  # type: ignore[arg-type]
    assert found == {}


@pytest.mark.parametrize("missing", ["absent", None, ""])
async def test_registry_options_skips_an_entry_without_an_entity_id(j4, missing: Any) -> None:
    run, _vt_boiler = j4
    bad: dict[str, Any] = {"platform": "vtherm_smart_boiler", "options": PIN_C}
    if missing != "absent":
        bad["entity_id"] = missing
    good = {"platform": "vtherm_smart_boiler", "entity_id": "sensor.a", "options": PIN_C}
    found = await run._registry_options(run.Run(FakeHA([bad, good]), {}))
    assert found == {"sensor.a": PIN_C}
    assert await run._registry_options(run.Run(FakeHA([bad]), {})) == {}


async def test_registry_options_of_only_other_platforms_is_nothing(j4) -> None:
    run, _vt_boiler = j4
    registry = [{"platform": "versatile_thermostat", "entity_id": "sensor.vt", "options": PIN_C}]
    assert await run._registry_options(run.Run(FakeHA(registry), {})) == {}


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


def test_the_runner_names_the_cutoffs_fields_as_the_plugin_keys_them(j4) -> None:
    """L62: the three fields G2 and X1 look for in "Control mode" are the plugin's own keys, in
    the form's order, and the cut-off's scenarios use the same names."""
    from custom_components.vtherm_smart_boiler.control_config import (
        CUTOFF_KEYS,
        OUTDOOR_CUTOFF,
        OUTDOOR_CUTOFF_BAND,
        OUTDOOR_CUTOFF_TEMPERATURE,
    )

    _run, _vt_boiler = j4
    options = importlib.import_module("options")
    cutoff = importlib.import_module("cutoff")
    assert options.CUTOFF_FIELDS == (
        OUTDOOR_CUTOFF,
        OUTDOOR_CUTOFF_TEMPERATURE,
        OUTDOOR_CUTOFF_BAND,
    )
    assert set(options.CUTOFF_FIELDS) == set(CUTOFF_KEYS)
    assert len(set(options.CUTOFF_FIELDS)) == 3
    assert (cutoff.THRESHOLD, cutoff.BAND) == (OUTDOOR_CUTOFF_TEMPERATURE, OUTDOOR_CUTOFF_BAND)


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
    (``since``) and the relay (``calls``).

    W47, VT 12.1 and later: ``fresh`` — VT cancels its wait and announces a fresh one at each of
    these seconds after its first announcement (each lasts 120 s; VT's helper goes on at the end
    of the last). Control state shows ``activation_at``, the plugin's announced end (the newest
    announcement's, ISO with its time zone) while the plugin counts the wait as running — until
    VT's helper is on, or 60 s after that end — else ``None``. ``shown`` says how: ``iso``, or
    what an older or a wrong plugin shows: ``missing`` (no attribute), ``x`` and ``empty`` (text
    that is no moment), ``naive`` (ISO without a time zone), ``number`` (a bare timestamp).
    ``hidden_until``: a fresh announcement is shown only that many seconds after the first.
    ``off_lag``: VT's helper goes off that many seconds after the threshold is raised (60 or
    more: not at once). ``start``: the clock's start, a fixed one where a test needs exact
    moments."""

    def __init__(
        self,
        holds: bool,
        *,
        fresh: tuple[float, ...] = (),
        shown: str = "iso",
        hidden_until: float | None = None,
        off_lag: float = 0.0,
        start: float | None = None,
    ) -> None:
        self.holds = holds
        self.fresh = fresh
        self.shown = shown
        self.hidden_until = hidden_until
        self.off_lag = off_lag
        self.start = time.time() if start is None else start
        self.elapsed = 0.0
        self.off_at: float | None = None
        self.wait_at: float | None = None
        self.asked: list[tuple[str, str, dict[str, Any]]] = []

    def _helper_on(self) -> bool:
        if self.off_at is None or self.elapsed < self.off_at + self.off_lag:
            return True
        last = max((0.0, *self.fresh))  # VT's wait ends 120 s after its newest announcement
        return self.wait_at is not None and self.elapsed >= self.wait_at + last + 120.0

    def _announced_end(self) -> float | None:
        """The end (seconds on the clock) of the wait the plugin counts as running: VT's newest
        announcement shown, 120 s on; none once VT's helper is on or 60 s past that end."""
        if self.wait_at is None or self._helper_on():
            return None
        since = self.elapsed - self.wait_at
        shown = [
            a
            for a in (0.0, *self.fresh)
            if a <= since and (a == 0.0 or self.hidden_until is None or since >= self.hidden_until)
        ]
        end = max(shown) + 120.0
        return self.wait_at + end if since < end + 60.0 else None

    def _activation_at(self) -> Any:
        end = self._announced_end()
        if end is None:
            return None
        moment = datetime.fromtimestamp(self.start + end, tz=UTC)
        return {
            "iso": moment.isoformat(),
            "x": "x",
            "empty": "",
            "naive": moment.replace(tzinfo=None).isoformat(),
            "number": self.start + end,
        }[self.shown]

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
        # W46: VT's "off" held says ``vt_off_held`` (``demand`` before it), VT's wait the other
        return ["outdoor_sensor", "activation_delay_held" if held else "vt_off_held"]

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
            attributes: dict[str, Any] = {"reasons": self._reasons()}
            if self.shown != "missing":
                attributes["activation_at"] = self._activation_at()
            return {"state": shown, "attributes": attributes}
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


# --- W47: VT's fresh activation delay in V6 and R19 (J4's note L69; plan-w47) ---------------------

BACK = 1_768_200_000.0  # a put-back of VT's threshold, on the runner's clock
DELAY = 120.0  # VT's activation delay in V6 and R19 (``DELAY_S``)
CAP = 720.0  # ``ON_WAIT_MAX_S``: 3 x (DELAY_S + 120)
NOON = datetime(2026, 12, 22, 10, 0, 0, tzinfo=UTC).timestamp()


def test_the_wait_for_vts_on_has_its_numbers(j4) -> None:
    """W47-D2: the cap is three of today's windows, and the two clocks may differ by a minute."""
    _run, vt_boiler = j4
    assert vt_boiler.DELAY_S == DELAY
    assert vt_boiler.ON_WAIT_MAX_S == CAP == 3 * (vt_boiler.DELAY_S + 120)
    assert vt_boiler.SKEW_S == 60


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026-12-22T10:00:00+00:00", NOON),
        ("2026-12-22T10:00:00.250000+00:00", NOON + 0.25),
        ("2026-12-22T10:00:00Z", NOON),
        ("2026-12-22T11:00:00+01:00", NOON),  # another time zone: the same instant
        ("2026-12-22T05:00:00-05:00", NOON),
    ],
)
def test_moment_reads_an_iso_string_with_its_time_zone(j4, value: str, expected: float) -> None:
    _run, vt_boiler = j4
    assert vt_boiler.moment(value) == pytest.approx(expected)


@pytest.mark.parametrize(
    "value",
    [
        "2026-12-22T10:00:00",  # no time zone
        "2026-12-22",
        "2026-12-22T10:00:00+25:00",  # an offset no zone has
        "x",
        "",
        " ",
        None,
        0,
        1766397600.0,  # a bare timestamp is no ISO string
        float("nan"),
        True,
        False,
        [],
        ["2026-12-22T10:00:00+00:00"],
        {},
        b"2026-12-22T10:00:00+00:00",
    ],
    ids=lambda v: repr(v)[:30],
)
def test_moment_is_none_for_what_is_no_moment(j4, value: object) -> None:
    """Negative: a wrong type, no time zone, an unreadable string, a missing value: no moment —
    never a crash, never a guess."""
    _run, vt_boiler = j4
    assert vt_boiler.moment(value) is None


def test_moment_reads_the_year_9999_as_a_far_moment_for_the_window_to_refuse(j4) -> None:
    _run, vt_boiler = j4
    far = vt_boiler.moment("9999-12-31T23:59:59+00:00")
    assert isinstance(far, float)
    assert far > BACK + 10**9


def _looks(vt_boiler: Any, *ends: object) -> list[Any]:
    """Looks one second apart showing these ``activation_at`` moments, the first at BACK."""
    return [
        vt_boiler.Look(BACK + i, "off", "heating", [], "on", True, activation_at=end)
        for i, end in enumerate(ends)
    ]


def test_fresh_ends_of_no_looks_or_no_moment_is_empty(j4) -> None:
    _run, vt_boiler = j4
    assert vt_boiler.fresh_ends([], BACK) == []
    assert vt_boiler.fresh_ends(_looks(vt_boiler, None, None, None), BACK) == []
    assert vt_boiler.fresh_ends(_looks(vt_boiler, None), BACK) == []


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_fresh_ends_drops_a_moment_that_is_no_finite_number(j4, bad: float) -> None:
    _run, vt_boiler = j4
    ends = vt_boiler.fresh_ends(_looks(vt_boiler, bad, BACK + 120, bad), BACK)
    assert ends == [BACK + 120]


def test_fresh_ends_of_one_end_is_that_end(j4) -> None:
    _run, vt_boiler = j4
    assert vt_boiler.fresh_ends(_looks(vt_boiler, BACK + 120), BACK) == [BACK + 120]


def test_fresh_ends_keeps_the_same_end_once_and_rounds_under_a_second_away(j4) -> None:
    """The same end shown at every look, and one 0.5 s later (rounding): one wait, one end."""
    _run, vt_boiler = j4
    shown = _looks(vt_boiler, BACK + 120, BACK + 120, BACK + 120.5, BACK + 120)
    assert vt_boiler.fresh_ends(shown, BACK) == [BACK + 120]


def test_fresh_ends_takes_a_later_end_for_a_fresh_announcement(j4) -> None:
    _run, vt_boiler = j4
    shown = _looks(vt_boiler, BACK + 120, BACK + 120, BACK + 235, BACK + 235)
    assert vt_boiler.fresh_ends(shown, BACK) == [BACK + 120, BACK + 235]
    shown = _looks(vt_boiler, BACK + 120, BACK + 122)  # 2 s: a fresh one, not rounding
    assert vt_boiler.fresh_ends(shown, BACK) == [BACK + 120, BACK + 122]


def test_fresh_ends_goes_on_through_a_look_that_shows_no_end(j4) -> None:
    """The plugin clears its end 60 s after it: the end going ``None`` between two is no end."""
    _run, vt_boiler = j4
    shown = _looks(vt_boiler, BACK + 120, None, None, BACK + 400, None)
    assert vt_boiler.fresh_ends(shown, BACK) == [BACK + 120, BACK + 400]


def test_fresh_ends_drops_an_end_earlier_than_the_one_kept(j4) -> None:
    """Home Assistant's clock set back, or a wrong value: an earlier end is no fresh delay, and the
    next later one is compared with the one kept."""
    _run, vt_boiler = j4
    shown = _looks(vt_boiler, BACK + 120, BACK + 235, BACK + 150, BACK + 235, BACK + 300)
    assert vt_boiler.fresh_ends(shown, BACK) == [BACK + 120, BACK + 235, BACK + 300]


@pytest.mark.parametrize(
    "outside",
    [
        datetime(2000, 1, 1, tzinfo=UTC).timestamp(),  # far in the past
        datetime(9999, 12, 31, 23, 59, 59, tzinfo=UTC).timestamp(),  # year 9999
        BACK - 120 - 60 - 1,  # 1 s before the window: back_at - DELAY_S - SKEW_S
        BACK + 720 + 120 + 1,  # 1 s after it: back_at + ON_WAIT_MAX_S + DELAY_S
    ],
    ids=["year-2000", "year-9999", "before-the-window", "after-the-window"],
)
def test_fresh_ends_drops_an_end_outside_the_window_and_it_stretches_nothing(
    j4, outside: float
) -> None:
    _run, vt_boiler = j4
    assert vt_boiler.fresh_ends(_looks(vt_boiler, outside), BACK) == []
    # nor does it hide the plausible ends around it
    shown = _looks(vt_boiler, BACK + 120, outside, BACK + 235)
    assert vt_boiler.fresh_ends(shown, BACK) == [BACK + 120, BACK + 235]
    assert vt_boiler.on_deadline(BACK, vt_boiler.fresh_ends(_looks(vt_boiler, outside), BACK)) == (
        BACK + 240
    )


@pytest.mark.parametrize(
    "inside", [BACK - 10, BACK - 179, BACK + 839], ids=["10-before", "-179", "839"]
)
def test_fresh_ends_keeps_an_end_inside_the_window(j4, inside: float) -> None:
    """10 s before the put-back is inside (the clocks' skew); so are the window's inner edges."""
    _run, vt_boiler = j4
    assert vt_boiler.fresh_ends(_looks(vt_boiler, inside), BACK) == [inside]


@pytest.mark.parametrize(
    ("ends", "deadline"),
    [
        ([], BACK + 240),  # no moment seen: today's window
        ([BACK - 300], BACK + 240),  # an end before the put-back never shortens it
        ([BACK - 10], BACK + 240),
        ([BACK + 100], BACK + 240),  # within today's window
        ([BACK + 120], BACK + 240),  # the first wait's end: today's own
        ([BACK + 140], BACK + 260),  # 20 s past today's: that end and 120 s
        ([BACK + 120, BACK + 260], BACK + 380),  # the J4 failure of efc68e8c, now awaited
        ([BACK + 120, BACK + 235, BACK + 349], BACK + 469),  # the last end counts
        ([BACK + 700], BACK + 720),  # past the cap
        ([BACK + 120, BACK + 9_999], BACK + 720),
        ([BACK + 600], BACK + 720),  # exactly at the cap: its end and 120 s
        ([BACK + 599], BACK + 719),
    ],
)
def test_on_deadline_is_todays_window_or_the_newest_end_and_120_s_under_the_cap(
    j4, ends: list[float], deadline: float
) -> None:
    _run, vt_boiler = j4
    assert vt_boiler.on_deadline(BACK, ends) == pytest.approx(deadline)


@pytest.mark.parametrize(
    ("ahead", "late"),
    [
        (28, False),  # the hold goes on for certain
        (29, True),
        (30, True),
        (31, True),
        (120, True),
        (0, False),
        (-5, False),  # a fresh end announced before the earlier one's end
    ],
)
def test_late_fresh_is_a_fresh_announcement_29_s_or_more_after_the_earlier_end(
    j4, ahead: float, late: bool
) -> None:
    """W47-D3: with ``e`` the earlier end, an announcement at ``e + 29`` (the end less VT's 120 s)
    or later may have found the plugin's hold over by its own rule."""
    _run, vt_boiler = j4
    e = BACK + 120
    f = e + ahead + DELAY
    assert vt_boiler.late_fresh([e, f]) == ((e, f) if late else None)


def test_late_fresh_finds_nothing_where_no_fresh_end_came(j4) -> None:
    _run, vt_boiler = j4
    assert vt_boiler.late_fresh([]) is None
    assert vt_boiler.late_fresh([BACK + 120]) is None
    assert vt_boiler.late_fresh([BACK + 120, BACK + 120]) is None
    assert vt_boiler.late_fresh([BACK + 235, BACK + 120]) is None  # one before: not a fresh delay


def test_late_fresh_names_the_first_pair_that_is_late(j4) -> None:
    _run, vt_boiler = j4
    a, b, c, d = BACK + 120, BACK + 250, BACK + 400, BACK + 700
    assert vt_boiler.late_fresh([a, b, c]) == (b, c)  # only the second pair is late
    assert vt_boiler.late_fresh([a, b, c, d]) == (b, c)  # two are: the first
    assert vt_boiler.late_fresh([a, c]) == (a, c)


# --- V6 and R19 on VT's fresh delays (the fake's ``fresh``) -------------------------------------


def _timed(j4, monkeypatch: pytest.MonkeyPatch, **options: Any) -> tuple[Any, Any]:
    """The fake on a fixed start whose clock is the runner's too, as ``delay_hold`` reads it."""
    run, vt_boiler = j4
    importlib.import_module("paths")
    ha = DelayHA(True, start=BACK, **options)
    monkeypatch.setattr(
        vt_boiler, "time", types.SimpleNamespace(time=lambda: ha.start + ha.elapsed)
    )
    return ha, _hold_run(run, ha)


def _put_back(ha: DelayHA, vt_fields: list[dict[str, Any]]) -> None:
    """VT's delay set to 120 s and put back to 0, its threshold raised and put back as it was."""
    assert [f["central_boiler_activation_delay_sec"] for f in vt_fields] == [120, 0]
    thresholds = [data["value"] for _d, service, data in ha.asked if service == "set_value"]
    assert thresholds[:2] == [9, 1.0]
    assert thresholds[-1] == 1.0


def _fails(r: Any) -> list[str]:
    return [n for n in r.notes if n.startswith("FAIL")]


def _on_after(r: Any, ha: DelayHA) -> None:
    """The check that VT's "on" came passed."""
    assert ha.wait_at is not None
    assert any(n.startswith("ok   ") and "VT's 'on'" in n for n in r.notes), r.notes


@pytest.mark.parametrize("sid", ["V6", "R19"])
@pytest.mark.parametrize(
    "fresh",
    [(140.0,), (100.0, 200.0), (100.0, 200.0, 300.0, 400.0, 480.0), (148.0,)],
    ids=["efc68e8c-20-s-past", "two-fresh", "up-to-the-cap", "announced-28-s-after-the-end"],
)
async def test_the_delay_hold_waits_through_vts_fresh_delays_and_judges_as_today(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, sid: str, fresh: tuple
) -> None:
    """W47, J4's note L69: VT cancels its wait and announces a fresh one (VT 12.1 and later), so
    its "on" comes past the old window of 240 s — awaited, and the hold judged as before: heating at
    every look, the reason ``activation_delay_held``, "Heat call" on, no "off" to the boiler."""
    run, _vt_boiler = j4
    ha, r = _timed(j4, monkeypatch, fresh=fresh)
    await run.SCENARIOS[sid](r)
    assert r.ok, r.notes
    assert not _fails(r)
    _on_after(r, ha)
    assert ha.elapsed - ha.wait_at >= max(fresh) + 120  # waited to VT's last end
    assert any(n.startswith("ok   heating at every look") for n in r.notes), r.notes
    assert any(n.startswith("ok   the reason activation_delay_held") for n in r.notes), r.notes
    assert any(n.startswith("ok   Heat call on at every look") for n in r.notes), r.notes
    _put_back(ha, vt_fields)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_the_delay_hold_runs_as_today_where_no_fresh_delay_comes(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, sid: str
) -> None:
    run, _vt_boiler = j4
    ha, r = _timed(j4, monkeypatch)
    await run.SCENARIOS[sid](r)
    assert r.ok, r.notes
    _on_after(r, ha)
    assert ha.elapsed - ha.wait_at < 240 + 60 + 10  # VT's "on" at 120 s: no wait beyond the window
    _put_back(ha, vt_fields)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_the_delay_hold_fails_where_vts_on_comes_past_the_cap(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, sid: str
) -> None:
    """W47-D2: a fresh delay every 100 s, the last ending at 820 s: VT's "on" not seen within the
    cap of 720 s — the failure names the cap and the ends seen, and is not waited out."""
    run, _vt_boiler = j4
    fresh = (100.0, 200.0, 300.0, 400.0, 500.0, 600.0, 700.0)
    ha, r = _timed(j4, monkeypatch, fresh=fresh)
    await run.SCENARIOS[sid](r)
    fails = _fails(r)
    assert len(fails) == 1, r.notes
    assert fails[0].startswith("FAIL VT's 'on' not seen within"), fails
    seen = re.search(r"not seen within (\d+(?:\.\d+)?) s", fails[0])
    assert seen is not None, fails
    assert CAP <= float(seen.group(1)) <= CAP + 10, fails
    assert re.search(r"cap 720(?:\.0)? s", fails[0]), fails
    tail = fails[0].split("announced to end at", 1)[1]
    for end in ("120", "220", "820"):
        assert end in tail, fails
    assert not r.ok
    assert ha.elapsed - ha.wait_at < 820  # not waited out to VT's late "on"
    assert not ha._helper_on()
    _put_back(ha, vt_fields)


@pytest.mark.parametrize("sid", ["V6", "R19"])
@pytest.mark.parametrize(
    ("ahead", "number"), [(149.0, 29), (150.0, 30), (200.0, 80)], ids=["e+29", "e+30", "e+80"]
)
async def test_the_delay_hold_is_not_run_where_a_fresh_delay_comes_past_the_plugins_bound(
    j4,
    vt_fields: list[dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    sid: str,
    ahead: float,
    number: int,
) -> None:
    """W47-D3: a fresh delay announced 29 s or more after the end of the one before: the plugin's
    hold (its end and 30 s) may have ended by its rule, so the run is not judged — NOT RUN, saying
    why, the number of seconds positive; VT's threshold and delay put back."""
    run, _vt_boiler = j4
    ha, r = _timed(j4, monkeypatch, fresh=(ahead,))
    with pytest.raises(run.NotRun, match="not judged") as stopped:
        await run.SCENARIOS[sid](r)
    said = re.search(r"announced (\d+) s after the end of the one before", str(stopped.value))
    assert said, str(stopped.value)
    assert int(said.group(1)) == number >= 29
    assert "30 s" in str(stopped.value)  # the bound: the end and 30 s
    assert not _fails(r), r.notes
    _put_back(ha, vt_fields)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_a_fresh_delay_28_s_after_the_end_is_judged_not_skipped(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, sid: str
) -> None:
    """The edge under the bound: at 28 s the hold goes on for certain; a plugin that then stops
    heating fails (here the fake is the old rule, which holds nothing through VT's wait)."""
    run, vt_boiler = j4
    ha = DelayHA(False, start=BACK, fresh=(148.0,))
    importlib.import_module("paths")
    monkeypatch.setattr(
        vt_boiler, "time", types.SimpleNamespace(time=lambda: ha.start + ha.elapsed)
    )
    r = _hold_run(run, ha)
    await run.SCENARIOS[sid](r)  # no NotRun: judged
    assert any(n.startswith("FAIL heating at every look") for n in _fails(r)), r.notes
    _put_back(ha, vt_fields)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_a_late_fresh_delay_is_a_note_where_a_check_failed_before(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, sid: str
) -> None:
    """W47-D3: "VT's helper off at once" failed (VT's helper goes off 70 s late): NOT RUN would hide
    that failure, so the late fresh delay is a note and the verdict is FAIL."""
    run, _vt_boiler = j4
    ha, r = _timed(j4, monkeypatch, fresh=(200.0,), off_lag=70.0)
    await run.SCENARIOS[sid](r)  # no NotRun raised
    assert not r.ok
    fails = _fails(r)
    assert fails, r.notes
    assert fails[0].startswith("FAIL VT's helper off at once"), r.notes
    notes = [n for n in r.notes if "fresh delay was announced" in n]
    assert len(notes) == 1, r.notes
    assert not notes[0].startswith("FAIL")
    assert "not judged" in notes[0]
    _put_back(ha, vt_fields)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_a_late_fresh_delay_and_vts_on_missed_together_fail_and_the_late_one_is_a_note(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, sid: str
) -> None:
    """W47-D3: the wait's check fails first (VT's "on" at 820 s, past the cap), so the run is
    not "ok" and the late fresh delay (the second announced 29 s after the first's end) is a
    note."""
    run, _vt_boiler = j4
    fresh = (149.0, 260.0, 370.0, 480.0, 590.0, 700.0)
    ha, r = _timed(j4, monkeypatch, fresh=fresh)
    await run.SCENARIOS[sid](r)  # no NotRun raised
    assert not r.ok
    assert any(n.startswith("FAIL VT's 'on' not seen within") for n in r.notes), r.notes
    notes = [n for n in r.notes if "fresh delay was announced" in n]
    assert len(notes) == 1, r.notes
    assert not notes[0].startswith("FAIL")
    assert "29 s after the end" in notes[0]
    _put_back(ha, vt_fields)


@pytest.mark.parametrize("sid", ["V6", "R19"])
@pytest.mark.parametrize("shown", ["missing", "x", "empty", "naive", "number"])
async def test_without_a_readable_moment_the_delay_hold_passes_as_today(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, sid: str, shown: str
) -> None:
    """Negative: ``activation_at`` missing (an older plugin), text that is no moment, an ISO
    string with no time zone, a bare number: VT's "on" inside today's window — a pass, as today."""
    run, _vt_boiler = j4
    ha, r = _timed(j4, monkeypatch, shown=shown)
    await run.SCENARIOS[sid](r)
    assert r.ok, r.notes
    _on_after(r, ha)
    _put_back(ha, vt_fields)


@pytest.mark.parametrize("sid", ["V6", "R19"])
@pytest.mark.parametrize("shown", ["missing", "x", "empty", "naive", "number"])
async def test_without_a_readable_moment_a_later_on_fails_as_today(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, sid: str, shown: str
) -> None:
    """Negative: no moment, no longer wait — VT's "on" at 260 s fails the window of 240 s."""
    run, _vt_boiler = j4
    ha, r = _timed(j4, monkeypatch, shown=shown, fresh=(140.0,))
    await run.SCENARIOS[sid](r)  # no NotRun: no moment, no late fresh delay
    fails = _fails(r)
    assert len(fails) == 1, r.notes
    assert fails[0].startswith("FAIL VT's 'on' not seen within"), fails
    seen = re.search(r"not seen within (\d+(?:\.\d+)?) s", fails[0])
    assert seen is not None, fails
    assert 240 <= float(seen.group(1)) <= 250, fails
    _put_back(ha, vt_fields)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_a_fresh_end_first_seen_at_the_look_that_crosses_todays_window_extends_the_wait(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, sid: str
) -> None:
    """The fresh delay (announced 20 s after the first's end, ending at 260 s) is shown only from
    240 s — the look that crosses today's window sees it first, and the wait goes on to its end and
    120 s, where it would have ended at 240 s."""
    run, _vt_boiler = j4
    ha, r = _timed(j4, monkeypatch, fresh=(140.0,), hidden_until=240.0)
    await run.SCENARIOS[sid](r)
    assert r.ok, r.notes
    _on_after(r, ha)
    assert ha.elapsed - ha.wait_at >= 260
    _put_back(ha, vt_fields)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_vts_on_at_the_look_that_crosses_todays_window_ends_the_wait_there(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, sid: str
) -> None:
    """VT's "on" at 240 s, at the look that crosses today's window (its fresh end, announced at
    120 s, is shown from 240 s): the wait ends there with VT's "on" seen — a pass, not a failure
    of the wait."""
    run, _vt_boiler = j4
    ha, r = _timed(j4, monkeypatch, fresh=(120.0,), hidden_until=240.0)
    await run.SCENARIOS[sid](r)
    assert r.ok, r.notes
    _on_after(r, ha)
    _put_back(ha, vt_fields)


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


# --- L58, L59 (J4 on qas 67dc3dee): VT's delay on the relay path; where the reason was held -----

RELAY = "switch.boiler_sim_relay"
VT_HELPER = "input_boolean.j4_vt_central_boiler"
CLOCK0 = 1_000_000.0


def _paths(j4) -> Any:
    run, _vt_boiler = j4
    assert run is sys.modules["run"]
    return importlib.import_module("paths")


def test_r18_runs_vts_delay_on_the_relay_path(j4) -> None:
    """R18 is V3's body, shared, on the relay: it no longer raises NotRun at its start."""
    run, vt_boiler = j4
    paths = _paths(j4)
    assert paths.delay_start is vt_boiler.delay_start
    assert run.SCENARIOS["R18"] is paths.R18
    assert run.scenario_roles("R18") == {"relay"}
    assert run.scenario_roles("V3") == {"gateway"}


async def test_r6_is_not_run_and_points_to_r18(j4) -> None:
    run, _vt_boiler = j4
    paths = _paths(j4)
    ha = FakeHA([], ZONES)
    with pytest.raises(run.NotRun) as why:
        await paths.R6(run.Run(ha, {}))
    assert str(why.value).endswith("R18 runs VT's delay on the relay path")
    assert ha.calls == []  # nothing changed


# --- relay_on_times: the path's "on" commands to the relay ----------------------------------------


def _calls(*calls: tuple[float, str, str, Any]) -> Any:
    return types.SimpleNamespace(ha=types.SimpleNamespace(calls=list(calls)))


def _on(at: float, entity: Any = RELAY, domain: str = "switch", service: str = "turn_on") -> Any:
    return (at, domain, service, {"entity_id": entity})


@pytest.mark.parametrize(
    ("calls", "since", "expected"),
    [
        pytest.param([_on(110.0)], 100.0, [110.0], id="one_on"),
        pytest.param([_on(110.0), _on(130.0)], 100.0, [110.0, 130.0], id="every_on_in_order"),
        pytest.param([_on(110.0, [RELAY])], 100.0, [110.0], id="a_list_of_one"),
        pytest.param(
            [_on(110.0, ["switch.other", RELAY])], 100.0, [110.0], id="a_list_with_the_relay"
        ),
        pytest.param([_on(100.0)], 100.0, [100.0], id="exactly_at_since"),
        pytest.param([_on(99.9)], 100.0, [], id="before_since"),
        pytest.param([_on(110.0, service="turn_off")], 100.0, [], id="turn_off"),
        pytest.param([_on(110.0, service="toggle")], 100.0, [], id="toggle"),
        pytest.param([_on(110.0, domain="light")], 100.0, [], id="another_domain"),
        pytest.param([_on(110.0, domain="input_boolean")], 100.0, [], id="a_helper"),
        pytest.param([_on(110.0, "switch.other")], 100.0, [], id="another_entity"),
        pytest.param([_on(110.0, ["switch.other"])], 100.0, [], id="a_list_without_the_relay"),
        pytest.param([_on(110.0, [])], 100.0, [], id="an_empty_list"),
        pytest.param([_on(110.0, "switch.boiler_sim_relay_2")], 100.0, [], id="a_longer_name"),
        pytest.param([_on(110.0, RELAY.upper())], 100.0, [], id="another_case"),
        pytest.param([], 100.0, [], id="no_calls"),
        pytest.param(
            [_on(95.0), _on(110.0, service="turn_off"), _on(120.0), _on(130.0, "switch.other")],
            100.0,
            [120.0],
            id="a_mix",
        ),
    ],
)
def test_relay_on_times_takes_the_relays_on_commands_since_the_moment(
    j4, calls: list[Any], since: float, expected: list[float]
) -> None:
    paths = _paths(j4)
    assert paths.relay_on_times(_calls(*calls), since) == expected


def test_relay_on_times_reads_a_call_with_no_target_as_none(j4) -> None:
    """A call whose data names no entity is no "on" to the relay: no crash."""
    paths = _paths(j4)
    r = _calls((110.0, "switch", "turn_on", {}))
    assert paths.relay_on_times(r, 100.0) == []


# --- judge_start: the verdict on the relay's "on" commands ------------------------------------


def _verdict(j4, ons: list[float], helper_off_at: list[float], since: float = 1000.0) -> Any:
    run, vt_boiler = j4
    r = run.Run(FakeHA([]), {})
    vt_boiler.judge_start(r, ons, helper_off_at, since)
    return r


def _early(r: Any) -> str:
    (note,) = [n for n in r.notes if "'on' to the boiler while VT waits" in n]
    return note


def _after(r: Any) -> str:
    (note,) = [n for n in r.notes if "once VT's helper is on" in n]
    return note


OFF_LOOKS = [1000.0, 1005.0, 1010.0, 1115.0]  # the last look that saw VT's helper off: 1115


def test_a_start_after_vts_wait_passes(j4) -> None:
    r = _verdict(j4, [1121.0], OFF_LOOKS)
    assert r.ok, r.notes
    assert _early(r).startswith("ok   no 'on' to the boiler while VT waits")
    assert _after(r).startswith("ok   an 'on' to the boiler once VT's helper is on")


def test_more_than_one_on_after_vts_wait_passes(j4) -> None:
    assert _verdict(j4, [1121.0, 1151.0, 1181.0], OFF_LOOKS).ok


def test_an_on_while_vt_waits_fails_the_first_check_only(j4) -> None:
    r = _verdict(j4, [1060.0, 1121.0], OFF_LOOKS)
    assert _early(r).startswith("FAIL no 'on' to the boiler while VT waits")
    assert _after(r).startswith("ok   an 'on'")
    assert not r.ok


def test_an_on_at_exactly_the_last_off_look_counts_as_early(j4) -> None:
    """VT's helper was off when the look was made: an "on" at that very moment came while VT
    waited. Another "on" after it passes the second check alone."""
    r = _verdict(j4, [1115.0, 1121.0], OFF_LOOKS)
    assert _early(r).startswith("FAIL no 'on' to the boiler while VT waits")
    assert _after(r).startswith("ok   an 'on'")


def test_an_on_just_after_the_last_off_look_is_not_early(j4) -> None:
    assert _verdict(j4, [1115.001], OFF_LOOKS).ok


def test_an_on_before_the_last_off_look_is_early(j4) -> None:
    r = _verdict(j4, [1114.9, 1121.0], OFF_LOOKS)
    assert _early(r).startswith("FAIL")
    assert _after(r).startswith("ok   an 'on'")


def test_an_on_before_the_delay_was_first_shown_is_early_too(j4) -> None:
    """``ons`` are taken since the moment the delay was shown; one at or before it still fails."""
    assert _early(_verdict(j4, [1000.0, 1121.0], OFF_LOOKS)).startswith("FAIL")
    assert _early(_verdict(j4, [990.0, 1121.0], OFF_LOOKS)).startswith("FAIL")


def test_no_on_after_vts_wait_fails_the_second_check_only(j4) -> None:
    r = _verdict(j4, [], OFF_LOOKS)
    assert _early(r).startswith("ok   no 'on'")
    assert _after(r).startswith("FAIL an 'on' to the boiler once VT's helper is on")
    assert not r.ok


def test_only_an_early_on_fails_both_checks_and_both_are_reported(j4) -> None:
    r = _verdict(j4, [1060.0], OFF_LOOKS)
    assert _early(r).startswith("FAIL")
    assert _after(r).startswith("FAIL")
    assert len([n for n in r.notes if n.startswith("FAIL")]) == 2


def test_no_look_that_saw_vts_helper_off_fails_the_first_check(j4) -> None:
    """The wait was never seen: an "on" after the delay was shown proves nothing about it."""
    r = _verdict(j4, [1050.0], [])
    assert _early(r).startswith("FAIL no 'on' to the boiler while VT waits")
    assert _after(r).startswith("ok   an 'on'")  # later than the moment the delay was shown
    assert not r.ok


def test_no_look_and_no_on_fail_both(j4) -> None:
    r = _verdict(j4, [], [])
    assert len([n for n in r.notes if n.startswith("FAIL")]) == 2


def test_with_no_look_an_on_at_the_moment_the_delay_was_shown_is_early(j4) -> None:
    r = _verdict(j4, [1000.0], [])
    assert _early(r).startswith("FAIL")
    assert _after(r).startswith("FAIL")


def test_a_time_that_is_not_a_number_is_no_on_after_the_wait(j4) -> None:
    """A time that cannot be told from another proves no start: not a pass."""
    r = _verdict(j4, [math.nan], OFF_LOOKS)
    assert _after(r).startswith("FAIL")
    assert not r.ok


# --- delay_start: R18 and V3 on a scripted instance --------------------------------------------


class StartHA:
    """The instance as ``delay_start`` meets it, on a clock only its waits and polls move: VT's
    central configuration and three zones; with no room calling VT's helper is off and the plugin
    idle; once the rooms call, VT waits ``wait_s`` (helper off, reason ``activation_delay``, "Gives
    no heat" off), then its helper is on and the plugin heats. ``sent``: what the plugin sent
    through the captured calls, each ``(seconds after VT's helper turned on, domain, service,
    entity)`` — in the runner it is the event of the call, so one may come after the state it
    set. ``slow_read``: reading VT's helper takes that long, the clock moving after the value was
    taken."""

    def __init__(
        self,
        sent: list[tuple[float, str, str, Any]] | None = None,
        wait_s: float = 120.0,
        slow_read: float = 0.0,
        show_lag: float = 0.0,
    ) -> None:
        self.now = CLOCK0
        self.wait_s = wait_s
        self.slow_read = slow_read
        self.show_lag = show_lag  # the delay is shown (the reason) this long after the call
        self.sent = [(0.0, "switch", "turn_on", RELAY)] if sent is None else sent
        self.calling = False
        self.call_at: float | None = None
        self.off_reads: list[tuple[float, float]] = []  # (taken at, read done at) where "off"

    def _on(self) -> bool:
        return self.calling and self.call_at is not None and self.now >= self.call_at + self.wait_s

    async def rest(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        assert (method, path) == ("GET", "/api/config/config_entries/entry")
        return 200, [_vt("Central"), *ZONES]

    async def call(self, domain: str, service: str, **data: Any) -> None:
        if (domain, service) != ("climate", "set_temperature"):
            return
        if data["temperature"] == 15.0:
            self.calling = False
        elif not self.calling:
            self.calling, self.call_at = True, self.now

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        if entity_id == VT_HELPER:
            taken = self.now
            on = self._on()
            self.now += self.slow_read
            if not on:
                self.off_reads.append((taken, self.now))
            return {"state": "on" if on else "off", "attributes": {}}
        if entity_id == "control_state":
            if self._on():
                return {"state": "heating", "attributes": {"reasons": ["demand"]}}
            shown = self.calling and self.now >= (self.call_at or 0.0) + self.show_lag
            reasons = ["no_demand", "activation_delay"] if shown else []
            return {"state": "idle", "attributes": {"reasons": reasons}}
        if entity_id == "no_heat":
            return {"state": "off", "attributes": {}}
        return None

    @property
    def calls(self) -> list[tuple[float, str, str, dict[str, Any]]]:
        """What was captured so far, as the runner's ``calls``: (time, domain, service, data)."""
        if self.call_at is None:
            return []
        out = []
        for offset, domain, service, entity in self.sent:
            at = self.call_at + self.wait_s + offset
            if at <= self.now:
                out.append((at, domain, service, {"entity_id": entity}))
        return out

    async def wait(self, seconds: float) -> None:
        self.now += seconds

    async def until(self, predicate: Any, within: float, poll: float = 2.0) -> float | None:
        began = self.now
        while self.now - began < within:
            if await predicate():
                return self.now - began
            self.now += poll
        return None


def _start_run(j4, monkeypatch: pytest.MonkeyPatch, ha: StartHA) -> Any:
    run, vt_boiler = j4
    paths = _paths(j4)
    monkeypatch.setattr(vt_boiler, "time", types.SimpleNamespace(time=lambda: ha.now))

    class Switched(run.Run):
        async def switch(self, on: bool, refusal_ok: bool = False) -> dict:
            return {}

    return Switched(ha, {}), paths


def _fails(r: Any) -> list[str]:
    return [n for n in r.notes if n.startswith("FAIL")]


async def test_r18_passes_where_the_relay_is_switched_on_only_after_vts_wait(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _vt_boiler = j4
    ha = StartHA()
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    assert r.ok, r.notes
    assert any(n.startswith("ok   no 'on' to the boiler while VT waits") for n in r.notes)
    assert any(n.startswith("ok   an 'on' to the boiler once VT's helper is on") for n in r.notes)
    # VT's delay is set to 120 s for the run and put back to 0.
    assert [f["central_boiler_activation_delay_sec"] for f in vt_fields] == [120, 0]


async def test_r18_fails_where_the_relay_is_switched_on_while_vt_waits(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The plugin sends "on" to the relay as soon as the rooms call, VT's helper still off: the
    start did not wait VT's delay."""
    run, _vt_boiler = j4
    ha = StartHA(sent=[(-110.0, "switch", "turn_on", RELAY), (0.0, "switch", "turn_on", RELAY)])
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    (fail,) = _fails(r)
    assert fail.startswith("FAIL no 'on' to the boiler while VT waits")
    assert [f["central_boiler_activation_delay_sec"] for f in vt_fields] == [120, 0]


async def test_r18_fails_where_the_only_on_came_while_vt_waited(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _vt_boiler = j4
    ha = StartHA(sent=[(-100.0, "switch", "turn_on", RELAY)])
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    assert len(_fails(r)) == 2, r.notes  # an early "on" and none after: both said


async def test_r18_fails_where_no_on_ever_comes(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _vt_boiler = j4
    ha = StartHA(sent=[])
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    (fail,) = _fails(r)
    assert fail.startswith("FAIL an 'on' to the boiler once VT's helper is on")
    # It waited the "on" for ON_SEEN_S, and no longer, before it gave its verdict.
    assert ha.now >= CLOCK0 + 120  # the wait ran


@pytest.mark.parametrize("late", [0.0, 1.0, 3.0, 12.0, 29.0])
async def test_r18_passes_where_the_ons_event_arrives_after_heating_is_shown(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, late: float
) -> None:
    """The call's event reaches the runner apart from the state it set: the runner waits it."""
    run, vt_boiler = j4
    assert late < vt_boiler.ON_SEEN_S
    ha = StartHA(sent=[(late, "switch", "turn_on", RELAY)])
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    assert r.ok, r.notes


async def test_r18_fails_where_the_ons_event_arrives_after_the_runner_gave_up(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    run, vt_boiler = j4
    ha = StartHA(sent=[(vt_boiler.ON_SEEN_S + 20.0, "switch", "turn_on", RELAY)])
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    assert any(n.startswith("FAIL an 'on' to the boiler once") for n in r.notes), r.notes


@pytest.mark.parametrize(
    "sent",
    [
        pytest.param([(0.0, "switch", "turn_off", RELAY)], id="only_an_off"),
        pytest.param([(0.0, "switch", "turn_on", "switch.other")], id="another_entity"),
        pytest.param([(0.0, "light", "turn_on", RELAY)], id="another_domain"),
    ],
)
async def test_r18_takes_no_other_call_for_the_relays_on(
    j4,
    vt_fields: list[dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
    sent: list[tuple[float, str, str, Any]],
) -> None:
    run, _vt_boiler = j4
    ha = StartHA(sent=sent)
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    assert any(n.startswith("FAIL an 'on' to the boiler once") for n in r.notes), r.notes


async def test_r18_takes_no_early_off_for_an_early_on(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """An "off" while VT waits is no start; the "on" after the wait is: a pass."""
    run, _vt_boiler = j4
    ha = StartHA(sent=[(-100.0, "switch", "turn_off", RELAY), (0.0, "switch", "turn_on", RELAY)])
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    assert r.ok, r.notes


async def test_r18_counts_an_on_at_the_last_off_look_as_early(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The looks are 5 s apart: the last that saw VT's helper off is 5 s before it turned on, and
    an "on" sent then is VT's wait still running."""
    run, _vt_boiler = j4
    ha = StartHA(sent=[(-5.0, "switch", "turn_on", RELAY), (0.0, "switch", "turn_on", RELAY)])
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    (fail,) = _fails(r)
    assert fail.startswith("FAIL no 'on' to the boiler while VT waits")


async def test_r18_judges_an_on_sent_between_the_rooms_call_and_the_delay_shown(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The "on" judged are those since the rooms' call, not since the delay was first shown: one
    sent while the delay is still to appear is the start not waiting VT's delay. The first check
    names it, in seconds from the moment the delay was shown (before it: negative)."""
    run, _vt_boiler = j4
    # The delay shows 8 s after the call (the runner's look at 10 s); an "on" 4 s after the call.
    ha = StartHA(
        sent=[(4.0 - 120.0, "switch", "turn_on", RELAY), (0.0, "switch", "turn_on", RELAY)],
        show_lag=8.0,
    )
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    (fail,) = _fails(r)
    assert fail.startswith("FAIL no 'on' to the boiler while VT waits")
    assert "'on' at [-6] s" in fail
    assert [f["central_boiler_activation_delay_sec"] for f in vt_fields] == [120, 0]


async def test_r18_judges_an_on_at_the_moment_of_the_rooms_call(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _vt_boiler = j4
    ha = StartHA(sent=[(-120.0, "switch", "turn_on", RELAY), (0.0, "switch", "turn_on", RELAY)])
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    (fail,) = _fails(r)
    assert fail.startswith("FAIL no 'on' to the boiler while VT waits")


async def test_r18_does_not_judge_an_on_from_before_the_rooms_call(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """An "on" of the run before: no part of this start, whatever the wait ends with."""
    run, _vt_boiler = j4
    ha = StartHA(sent=[(-150.0, "switch", "turn_on", RELAY), (0.0, "switch", "turn_on", RELAY)])
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    assert r.ok, r.notes
    assert any("'on' at [] s" in n for n in r.notes)  # none early


async def test_r18_with_only_an_on_from_before_the_rooms_call_finds_no_start(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _vt_boiler = j4
    ha = StartHA(sent=[(-150.0, "switch", "turn_on", RELAY)])
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["R18"](r)
    (fail,) = _fails(r)
    assert fail.startswith("FAIL an 'on' to the boiler once VT's helper is on")


async def test_r18_takes_the_looks_time_before_it_reads_vts_helper(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A read of VT's helper takes time. An "on" sent the moment the helper turned on is after the
    last look that saw it off, whatever the read took: a look's time is taken before the read. The
    waits differ by a second, so that some look's read straddles the moment the helper turned on —
    a time taken after the read would then see the "on" as early."""
    run, _vt_boiler = j4
    straddled = 0
    for wait_s in range(112, 128):
        ha = StartHA(sent=[(0.0, "switch", "turn_on", RELAY)], wait_s=float(wait_s), slow_read=2.0)
        r, _paths_module = _start_run(j4, monkeypatch, ha)
        await run.SCENARIOS["R18"](r)
        assert r.ok, (wait_s, r.notes)
        on_at = ha.call_at + wait_s  # type: ignore[operator]
        straddled += any(taken < on_at <= done for taken, done in ha.off_reads)
    assert straddled, "no wait made a read straddle the helper's turning on: the script is idle"


async def test_v3_still_judges_only_its_own_checks(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """V3 does not gain R18's two checks: the relay's calls are not read, whatever they hold."""
    run, vt_boiler = j4
    ha = StartHA(sent=[(-100.0, "switch", "turn_on", RELAY)])  # an "on" while VT waits
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await vt_boiler.V3(r)
    assert r.ok, r.notes
    assert not any("'on' to the boiler" in n for n in r.notes)
    ha_r18 = StartHA()
    r18, _m = _start_run(j4, monkeypatch, ha_r18)
    await run.SCENARIOS["R18"](r18)
    assert len(r18.notes) == len(r.notes) + 2  # the two verdicts, nothing else
    assert [f["central_boiler_activation_delay_sec"] for f in vt_fields] == [120, 0, 120, 0]


async def test_v3_registered_and_passes_the_same_way(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    run, vt_boiler = j4
    ha = StartHA()
    r, _paths_module = _start_run(j4, monkeypatch, ha)
    await run.SCENARIOS["V3"](r)
    assert r.ok, r.notes
    assert any(n.startswith("ok   VT's delay shown") for n in r.notes)
    assert any(n.startswith("ok   then the boiler heats") for n in r.notes)
    assert vt_boiler.V3.__name__ == "V3"


async def test_r18_puts_vts_delay_back_when_the_run_fails(
    j4, vt_fields: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _vt_boiler = j4
    ha = StartHA()
    r, _paths_module = _start_run(j4, monkeypatch, ha)

    def broken(_r: Any, _since: float) -> list[float]:
        raise RuntimeError("the calls could not be read")

    monkeypatch.setattr(_paths_module, "relay_on_times", broken)
    with pytest.raises(RuntimeError, match="could not be read"):
        await run.SCENARIOS["R18"](r)
    assert [f["central_boiler_activation_delay_sec"] for f in vt_fields] == [120, 0]


# --- held_where and the two messages that print it ---------------------------------------------


def _looks(vt_boiler: Any, rows: list[tuple[float, list[str]]]) -> list[Any]:
    return [
        vt_boiler.Look(at, "off", "heating", reasons, "on", True, 40.0, 50.0)
        for at, reasons in rows
    ]


HELD = "activation_delay_held"


def test_held_where_reports_a_reason_held_only_in_later_looks(j4) -> None:
    """L59: the reason came after the first three looks, which are not what was printed."""
    _run, vt_boiler = j4
    rows = [(1000.0 + 5.0 * k, ["demand"]) for k in range(3)]
    rows += [(1040.4, [HELD]), (1050.0, [HELD]), (1059.6, [HELD])]
    assert vt_boiler.held_where(_looks(vt_boiler, rows), 1000.0) == (
        "at 3 of 6 looks, 40 to 60 s after VT's 'off'"
    )


def test_held_where_counts_a_reason_among_others(j4) -> None:
    _run, vt_boiler = j4
    rows = [(1010.0, ["outdoor_sensor", HELD]), (1020.0, ["demand"]), (1030.0, [HELD, "x"])]
    assert vt_boiler.held_where(_looks(vt_boiler, rows), 1000.0) == (
        "at 2 of 3 looks, 10 to 30 s after VT's 'off'"
    )


def test_held_where_at_every_look_and_at_one_look(j4) -> None:
    _run, vt_boiler = j4
    every = [(1000.0, [HELD]), (1010.0, [HELD])]
    assert vt_boiler.held_where(_looks(vt_boiler, every), 1000.0) == (
        "at 2 of 2 looks, 0 to 10 s after VT's 'off'"
    )
    one = [(1000.0, ["demand"]), (1030.0, [HELD]), (1040.0, ["demand"])]
    assert vt_boiler.held_where(_looks(vt_boiler, one), 1000.0) == (
        "at 1 of 3 looks, 30 to 30 s after VT's 'off'"
    )


def test_held_where_says_the_reasons_seen_where_none_was_held(j4) -> None:
    _run, vt_boiler = j4
    rows = [
        (1000.0, ["demand"]),
        (1005.0, ["demand"]),
        (1010.0, ["demand"]),
        (1015.0, ["demand", "x"]),
        (1020.0, ["demand", "x"]),
        (1025.0, []),
    ]
    assert vt_boiler.held_where(_looks(vt_boiler, rows), 1000.0) == (
        "at none of 6 looks; the reasons seen: demand 3 times, demand, x 2 times, none 1 times"
    )


def test_held_where_counts_each_run_of_the_same_reasons_apart(j4) -> None:
    _run, vt_boiler = j4
    rows = [(1000.0, ["a"]), (1005.0, ["b"]), (1010.0, ["a"])]
    assert vt_boiler.held_where(_looks(vt_boiler, rows), 1000.0) == (
        "at none of 3 looks; the reasons seen: a 1 times, b 1 times, a 1 times"
    )


def test_held_where_takes_a_similar_reason_for_none_held(j4) -> None:
    """``activation_delay`` (VT waits, nothing held) is not ``activation_delay_held``."""
    _run, vt_boiler = j4
    rows = [(1000.0, ["activation_delay"]), (1005.0, ["activation_delay"])]
    said = vt_boiler.held_where(_looks(vt_boiler, rows), 1000.0)
    assert said == "at none of 2 looks; the reasons seen: activation_delay 2 times"


def test_held_where_without_looks_says_none_not_a_crash(j4) -> None:
    _run, vt_boiler = j4
    assert vt_boiler.held_where([], 1000.0) == "at none of 0 looks; the reasons seen: none"


def test_held_where_takes_no_reasons_at_a_look_as_none(j4) -> None:
    _run, vt_boiler = j4
    looks = [vt_boiler.Look(1000.0, "off", "idle", [], "off", None)]
    assert vt_boiler.held_where(looks, 1000.0) == (
        "at none of 1 looks; the reasons seen: none 1 times"
    )


def _held_run(j4, rows: list[tuple[float, list[str]]], since: float = 1000.0) -> Any:
    """``judge_held`` on looks where heat flows at every look: only the reason may fail."""
    run, vt_boiler = j4
    r = run.Run(FakeHA([]), {})
    vt_boiler.judge_held(r, _looks(vt_boiler, rows), lambda _since: [], since, ["delay_hold"])
    return r


def test_judge_held_prints_where_the_reason_was_held(j4) -> None:
    rows = [(1000.0 + 5.0 * k, ["demand"]) for k in range(3)] + [(1040.0, [HELD]), (1060.0, [HELD])]
    r = _held_run(j4, rows)
    assert r.ok, r.notes
    assert (
        "ok   the reason activation_delay_held while VT waits: "
        "at 2 of 5 looks, 40 to 60 s after VT's 'off'"
    ) in r.notes


def test_judge_held_fails_with_the_reasons_seen_where_it_was_never_held(j4) -> None:
    rows = [(1000.0 + 5.0 * k, ["demand"]) for k in range(4)]
    r = _held_run(j4, rows)
    (fail,) = _fails(r)
    assert fail == (
        "FAIL the reason activation_delay_held while VT waits: "
        "at none of 4 looks; the reasons seen: demand 4 times"
    )


def _unheld_run(j4, rows: list[tuple[float, list[str]]], since: float = 1000.0) -> Any:
    run, vt_boiler = j4
    r = run.Run(FakeHA([]), {})
    looks = [
        vt_boiler.Look(at, "off", "idle", reasons, "off", False, 40.0, 50.0) for at, reasons in rows
    ]
    vt_boiler.judge_unheld(r, looks, lambda _since: [("ch", False)], since)
    return r


def test_judge_unheld_prints_the_reasons_where_nothing_was_held(j4) -> None:
    rows = [(1000.0 + 10.0 * k, ["no_demand", "activation_delay"]) for k in range(6)]
    r = _unheld_run(j4, rows)
    assert r.ok, r.notes
    assert (
        "ok   nothing held through VT's wait: activation_delay_held "
        "at none of 6 looks; the reasons seen: no_demand, activation_delay 6 times"
    ) in r.notes


def test_judge_unheld_fails_with_the_count_and_span_where_a_look_held_it(j4) -> None:
    rows = [(1000.0 + 10.0 * k, ["no_demand"]) for k in range(5)] + [(1070.0, [HELD])]
    r = _unheld_run(j4, rows)
    assert (
        "FAIL nothing held through VT's wait: activation_delay_held "
        "at 1 of 6 looks, 70 to 70 s after VT's 'off'"
    ) in r.notes


# G2's outdoor cut-off checks (W33, L62): the fields shown before and after, hidden in
# monitoring only; the runner's form reads and the control mode's saving are stubs.
CUTOFF_VALUES = {
    "outdoor_cutoff": True,
    "outdoor_cutoff_temperature": 16.0,
    "outdoor_cutoff_band": 1.0,
}


def _g2(
    j4,
    monkeypatch: pytest.MonkeyPatch,
    shown: list[dict[str, Any]],
    refused_by_form: bool = False,
) -> tuple[Any, list[Any]]:
    """G2 run on a stand-in: ``cutoff_shown`` answers ``shown`` in turn (before, then in
    monitoring only if the form took it, then after), ``control_mode`` answers the form's
    ``errors`` where it refuses monitoring only. Returns the runner and the calls made."""
    run, _vt_boiler = j4
    calls: list[Any] = []
    answers = iter(shown)

    async def cutoff_shown(r: Any) -> dict[str, Any]:
        calls.append(("shown",))
        return next(answers)

    async def control_mode(r: Any, mode: str, strict: bool = True) -> dict[str, Any]:
        calls.append(("mode", mode, strict))
        if refused_by_form and mode == "monitor":
            return {"errors": {"control_mode": "refused"}}
        return {}

    async def refused(r: Any, label: str, d: dict[str, Any]) -> None:
        calls.append(("refused", label, bool(d.get("errors"))))

    async def options(*args: Any, **kwargs: Any) -> None:
        calls.append(("options",))

    monkeypatch.setattr(run, "cutoff_shown", cutoff_shown)
    monkeypatch.setattr(run, "control_mode", control_mode)
    monkeypatch.setattr(run, "_refused", refused)
    r = run.Run(FakeHA([]), {})
    r.options = options
    return r, calls


async def test_g2_passes_where_the_fields_are_shown_hidden_and_shown_again(
    j4, monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _vt_boiler = j4
    r, calls = _g2(j4, monkeypatch, [CUTOFF_VALUES, {}, CUTOFF_VALUES])
    await run.G2(r)
    assert r.ok, r.notes
    assert [c for c in calls if c[0] in ("mode", "refused")] == [
        ("mode", "monitor", False),
        ("refused", "monitoring only", False),
        ("mode", "full", True),
    ]
    assert len([c for c in calls if c == ("shown",)]) == 3
    assert calls[-1] == ("options",)
    assert sum(note.startswith("ok") for note in r.notes) == 3


async def test_g2_fails_where_the_round_trip_changes_the_values(
    j4, monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _vt_boiler = j4
    changed = CUTOFF_VALUES | {"outdoor_cutoff_temperature": 15.0}
    r, _calls = _g2(j4, monkeypatch, [CUTOFF_VALUES, {}, changed])
    await run.G2(r)
    assert not r.ok
    failures = [note for note in r.notes if note.startswith("FAIL")]
    assert len(failures) == 1
    assert "values kept" in failures[0]


async def test_g2_fails_where_the_values_are_back_with_a_field_missing(
    j4, monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _vt_boiler = j4
    missing = {k: v for k, v in CUTOFF_VALUES.items() if k != "outdoor_cutoff_band"}
    r, _calls = _g2(j4, monkeypatch, [CUTOFF_VALUES, {}, missing])
    await run.G2(r)
    assert not r.ok
    assert any(note.startswith("FAIL") and "values kept" in note for note in r.notes)


async def test_g2_fails_where_a_field_is_missing_in_full_control_to_begin_with(
    j4, monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _vt_boiler = j4
    before = {"outdoor_cutoff": True}
    r, _calls = _g2(j4, monkeypatch, [before, {}, before])
    await run.G2(r)
    assert not r.ok
    assert any(note.startswith("FAIL") and "fields shown" in note for note in r.notes)


async def test_g2_does_not_look_for_hidden_fields_where_the_form_refuses_monitoring_only(
    j4, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A form that refuses "monitoring only" (its ``errors``) saved nothing: the fields are not
    asked for in monitoring only, and no failure appears for want of that check."""
    run, _vt_boiler = j4
    r, calls = _g2(j4, monkeypatch, [CUTOFF_VALUES, CUTOFF_VALUES], refused_by_form=True)
    await run.G2(r)
    assert r.ok, r.notes
    assert len([c for c in calls if c == ("shown",)]) == 2
    assert ("refused", "monitoring only", True) in calls
    assert not any("monitoring only: no cut-off field" in note for note in r.notes)


async def test_g2_fails_where_a_field_is_still_shown_in_monitoring_only(
    j4, monkeypatch: pytest.MonkeyPatch
) -> None:
    run, _vt_boiler = j4
    r, _calls = _g2(j4, monkeypatch, [CUTOFF_VALUES, {"outdoor_cutoff": True}, CUTOFF_VALUES])
    await run.G2(r)
    assert not r.ok
    failures = [note for note in r.notes if note.startswith("FAIL")]
    assert len(failures) == 1
    assert "monitoring only" in failures[0]


class JournalHA:
    """The runner's ``HA`` as ``_journal_once_running`` uses it: the journal's answers in turn
    (an exception is raised), and each wait noted."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.asked: list[dict[str, Any]] = []
        self.waited: list[float] = []

    async def ws_cmd(self, payload: dict[str, Any]) -> Any:
        self.asked.append(payload)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, BaseException):
            raise answer
        return answer

    async def wait(self, seconds: float) -> None:
        self.waited.append(seconds)


async def _journal(run: Any, ha: JournalHA, since: float = 100.0) -> list[dict]:
    return await run._journal_once_running(types.SimpleNamespace(ha=ha), since)


async def test_the_journal_is_read_with_its_since(j4) -> None:
    run, _vt_boiler = j4
    entries = [{"kind": "settings"}]
    ha = JournalHA({"entries": entries})
    assert await _journal(run, ha, 42.5) == entries
    assert ha.asked == [{"type": "vtherm_smart_boiler/journal", "since": 42.5}]
    assert ha.waited == []


async def test_the_journal_is_read_again_while_the_plugin_is_not_running(j4) -> None:
    run, _vt_boiler = j4
    walk = sys.modules["walk"]
    not_running = RuntimeError("not_running: the entry is not running")
    ha = JournalHA(not_running, not_running, {"entries": [{"kind": "settings"}]})
    assert await _journal(run, ha) == [{"kind": "settings"}]
    assert len(ha.asked) == 3
    assert ha.waited == [walk.PAGE_WAIT_S, walk.PAGE_WAIT_S]


async def test_the_journal_read_gives_up_when_the_last_try_is_not_running_too(j4) -> None:
    run, _vt_boiler = j4
    walk = sys.modules["walk"]
    ha = JournalHA(RuntimeError("not_running"))
    with pytest.raises(RuntimeError, match="not_running"):
        await _journal(run, ha)
    assert len(ha.asked) == walk.PAGE_TRIES
    assert len(ha.waited) == walk.PAGE_TRIES - 1  # none after the last try


async def test_the_journal_read_raises_another_error_at_once(j4) -> None:
    run, _vt_boiler = j4
    ha = JournalHA(RuntimeError("unknown_error: boom"))
    with pytest.raises(RuntimeError, match="boom"):
        await _journal(run, ha)
    assert len(ha.asked) == 1
    assert ha.waited == []


async def test_the_journal_read_does_not_hide_an_error_after_a_not_running(j4) -> None:
    run, _vt_boiler = j4
    ha = JournalHA(RuntimeError("not_running"), RuntimeError("unauthorized"))
    with pytest.raises(RuntimeError, match="unauthorized"):
        await _journal(run, ha)
    assert len(ha.asked) == 2
    assert len(ha.waited) == 1


@pytest.mark.parametrize(
    "answer",
    [None, {}, {"entries": None}, {"entries": []}],
    ids=["none", "no_entries", "entries_none", "entries_empty"],
)
async def test_the_journal_read_without_entries_is_an_empty_list(j4, answer: Any) -> None:
    run, _vt_boiler = j4
    assert await _journal(run, JournalHA(answer)) == []


async def test_the_journal_read_returns_a_list_whatever_the_answer_holds(j4) -> None:
    run, _vt_boiler = j4
    entries = ({"kind": "settings"}, {"kind": "start"})
    result = await _journal(run, JournalHA({"entries": entries}))
    assert isinstance(result, list)
    assert result == list(entries)


# --- W46: Boiler now's three states — what the page's words and the Overview read ---------------
#
# ``now_problems`` (``page_checks.py``) judges one look at the plugin's entities by its phase:
# ``calls`` (VT calls, rooms call), ``held`` (VT's "off", held by the plugin) and ``none`` (nothing
# calls). ``now_verdict`` (``vt_boiler.py``) judges V11's looks over time. Both are pure.

THREE_ROOMS = ["climate.zone_a", "climate.zone_b", "climate.zone_c"]


def _page_checks(j4) -> Any:
    """``page_checks``, loaded while the fixture has the runner's folder on the path."""
    return importlib.import_module("page_checks")


def _reading(phase: str, **changes: Any) -> dict[str, Any]:
    """What the plugin shows in ``phase`` when all is well, with ``changes`` over it."""
    shown: dict[str, Any] = {
        "calls": {
            "helper": "on",
            "state": "heating",
            "reasons": ["outdoor_sensor", "demand"],
            "unknown_zones": [],
            "call_reason": None,  # while the boiler is called: ``BoilerCall(True, None)``
            "called": "on",
            "count": "3",
            "calling_zones": list(THREE_ROOMS),
            "calling_circuits": ["circuit_a"],
        },
        "held": {
            "helper": "off",
            "state": "heating",
            "reasons": ["outdoor_sensor", "vt_off_held"],
            "unknown_zones": [],
            "call_reason": None,
            "called": "on",
            "count": "0",
            "calling_zones": [],
            "calling_circuits": [],
        },
        "none": {
            "helper": "off",
            "state": "idle",
            "reasons": ["outdoor_sensor", "no_demand"],
            "unknown_zones": [],
            "call_reason": "no_demand",
            "called": "off",
            "count": "0",
            "calling_zones": [],
            "calling_circuits": [],
        },
    }[phase]
    return {**shown, **changes}


@pytest.mark.parametrize("phase", ["calls", "held", "none"])
def test_now_problems_passes_the_right_readings(j4, phase: str) -> None:
    assert _page_checks(j4).now_problems(phase, _reading(phase)) == []


@pytest.mark.parametrize(
    ("phase", "changes"),
    [
        ("calls", {"count": 3}),
        ("calls", {"count": 3.0}),
        ("calls", {"count": "1"}),
        ("calls", {"reasons": ["demand"]}),
        ("held", {"count": 0}),
        ("held", {"count": 0.0}),
        ("held", {"reasons": ["vt_off_held"]}),
        ("none", {"count": 0}),
        ("none", {"reasons": ["no_demand"]}),
    ],
)
def test_now_problems_takes_a_number_as_the_plugin_or_home_assistant_gives_it(
    j4, phase: str, changes: dict[str, Any]
) -> None:
    """A number's state may be a string; a whole number may come as an int or a float."""
    assert _page_checks(j4).now_problems(phase, _reading(phase, **changes)) == []


@pytest.mark.parametrize("phase", ["calls", "held", "none"])
def test_now_problems_ignores_readings_it_does_not_judge(j4, phase: str) -> None:
    shown = _reading(phase, something_else="x", flame="on")
    assert _page_checks(j4).now_problems(phase, shown) == []


@pytest.mark.parametrize("phase", ["calls", "held", "none"])
def test_now_problems_does_not_change_what_it_is_given(j4, phase: str) -> None:
    shown = _reading(phase)
    kept = {k: list(v) if isinstance(v, list) else v for k, v in shown.items()}
    _page_checks(j4).now_problems(phase, shown)
    assert shown == kept


@pytest.mark.parametrize(
    ("phase", "changes", "word"),
    [
        # VT's helper
        ("calls", {"helper": "off"}, None),
        ("calls", {"helper": "unavailable"}, None),
        ("calls", {"helper": "unknown"}, None),
        ("calls", {"helper": None}, None),
        ("held", {"helper": "on"}, None),
        ("held", {"helper": "unavailable"}, None),
        ("held", {"helper": "unknown"}, None),
        ("held", {"helper": None}, None),
        ("none", {"helper": "on"}, None),
        ("none", {"helper": "unavailable"}, None),
        ("none", {"helper": None}, None),
        # Control state
        ("calls", {"state": "idle"}, None),
        ("calls", {"state": "unavailable"}, None),
        ("calls", {"state": None}, None),
        ("held", {"state": "idle"}, None),
        ("held", {"state": "unknown"}, None),
        ("none", {"state": "heating"}, None),
        ("none", {"state": "unavailable"}, None),
        # the reasons: the fault J4 saw, and each reason in the wrong phase
        ("held", {"reasons": ["outdoor_sensor", "demand"]}, "demand"),
        ("held", {"reasons": ["outdoor_sensor", "vt_off_held", "demand"]}, "demand"),
        ("held", {"reasons": ["outdoor_sensor"]}, "vt_off_held"),
        ("held", {"reasons": []}, "vt_off_held"),
        ("held", {"reasons": ["vt_off_held", "activation_delay_held"]}, "activation_delay_held"),
        ("calls", {"reasons": ["outdoor_sensor", "demand", "vt_off_held"]}, "vt_off_held"),
        ("calls", {"reasons": ["outdoor_sensor"]}, "demand"),
        ("calls", {"reasons": []}, "demand"),
        ("none", {"reasons": ["outdoor_sensor", "no_demand", "vt_off_held"]}, "vt_off_held"),
        ("none", {"reasons": ["outdoor_sensor", "no_demand", "demand"]}, "demand"),
        ("none", {"reasons": ["outdoor_sensor"]}, "no_demand"),
        ("none", {"reasons": []}, "no_demand"),
        # the reasons not a list (a string holding the word is not a list holding it)
        ("held", {"reasons": "vt_off_held"}, None),
        ("held", {"reasons": None}, None),
        ("held", {"reasons": 1}, None),
        ("held", {"reasons": {"vt_off_held": True}}, None),
        ("calls", {"reasons": "demand"}, None),
        ("calls", {"reasons": None}, None),
        ("none", {"reasons": "no_demand"}, None),
        ("none", {"reasons": None}, None),
        # the Heat call
        ("calls", {"called": "off"}, None),
        ("calls", {"called": "unavailable"}, None),
        ("calls", {"called": None}, None),
        ("held", {"called": "off"}, None),
        ("held", {"called": "unavailable"}, None),
        ("held", {"called": "unknown"}, None),
        ("held", {"called": None}, None),
        ("none", {"called": "on"}, None),
        ("none", {"called": "unavailable"}, None),
        ("none", {"called": None}, None),
        ("none", {"call_reason": "demand"}, None),
        ("none", {"call_reason": "vt_off_held"}, None),
        ("none", {"call_reason": None}, None),
        ("none", {"call_reason": "unavailable"}, None),
        # Calling for heat: its number
        ("calls", {"count": "0"}, None),
        ("calls", {"count": 0}, None),
        ("calls", {"count": "-1"}, None),
        ("calls", {"count": "unavailable"}, None),
        ("calls", {"count": "unknown"}, None),
        ("calls", {"count": None}, None),
        ("calls", {"count": "three"}, None),
        ("calls", {"count": ""}, None),
        ("calls", {"count": True}, None),
        ("calls", {"count": float("nan")}, None),
        ("calls", {"count": float("inf")}, None),
        ("calls", {"count": "nan"}, None),
        ("calls", {"count": "inf"}, None),
        ("calls", {"count": [3]}, None),
        ("held", {"count": "1"}, None),
        ("held", {"count": 3}, None),
        ("held", {"count": "unavailable"}, None),
        ("held", {"count": "unknown"}, None),
        ("held", {"count": None}, None),
        ("held", {"count": "none"}, None),
        ("held", {"count": False}, None),
        ("held", {"count": True}, None),
        ("held", {"count": float("nan")}, None),
        ("held", {"count": "nan"}, None),
        ("held", {"count": -0.5}, None),
        ("held", {"count": [0]}, None),
        ("none", {"count": "2"}, None),
        ("none", {"count": "unavailable"}, None),
        ("none", {"count": "unknown"}, None),
        ("none", {"count": None}, None),
        ("none", {"count": "x"}, None),
        ("none", {"count": False}, None),
        ("none", {"count": float("nan")}, None),
        # the lists of Calling for heat: rooms calling, circuits asking, rooms unknown
        ("held", {"calling_zones": ["climate.zone_a"]}, None),
        ("held", {"calling_zones": None}, None),
        ("held", {"calling_zones": "none"}, None),
        ("held", {"calling_zones": 0}, None),
        ("held", {"calling_circuits": ["circuit_a"]}, None),
        ("held", {"calling_circuits": None}, None),
        ("held", {"calling_circuits": {}}, None),
        ("held", {"unknown_zones": ["climate.zone_a"]}, None),
        ("held", {"unknown_zones": None}, None),
        ("held", {"unknown_zones": "climate.zone_a"}, None),
        ("none", {"calling_zones": ["climate.zone_a"]}, None),
        ("none", {"calling_zones": None}, None),
        ("none", {"calling_zones": ""}, None),
        ("none", {"calling_circuits": ["circuit_a"]}, None),
        ("none", {"calling_circuits": None}, None),
        ("none", {"unknown_zones": ["climate.zone_a"]}, None),
        ("none", {"unknown_zones": None}, None),
        ("none", {"unknown_zones": 0}, None),
    ],
)
def test_now_problems_names_each_wrong_reading(
    j4, phase: str, changes: dict[str, Any], word: str | None
) -> None:
    problems = _page_checks(j4).now_problems(phase, _reading(phase, **changes))
    assert problems, (phase, changes)
    assert all(isinstance(p, str) and p for p in problems), problems
    if word is not None:
        assert any(word in p for p in problems), (word, problems)


@pytest.mark.parametrize(
    ("phase", "key"),
    [
        *[("calls", k) for k in ("helper", "state", "reasons", "called", "count")],
        *[
            ("held", k)
            for k in (
                "helper",
                "state",
                "reasons",
                "called",
                "count",
                "calling_zones",
                "calling_circuits",
                "unknown_zones",
            )
        ],
        *[
            ("none", k)
            for k in (
                "helper",
                "state",
                "reasons",
                "call_reason",
                "called",
                "count",
                "calling_zones",
                "calling_circuits",
                "unknown_zones",
            )
        ],
    ],
)
def test_now_problems_names_a_reading_that_is_missing(j4, phase: str, key: str) -> None:
    shown = _reading(phase)
    del shown[key]
    assert _page_checks(j4).now_problems(phase, shown), key


@pytest.mark.parametrize("phase", ["calls", "held", "none"])
def test_now_problems_of_nothing_read_names_problems_and_does_not_crash(j4, phase: str) -> None:
    assert _page_checks(j4).now_problems(phase, {})


@pytest.mark.parametrize("phase", ["calls", "held", "none"])
def test_now_problems_of_every_reading_unavailable_names_problems(j4, phase: str) -> None:
    shown = dict.fromkeys(_reading(phase), "unavailable")
    assert _page_checks(j4).now_problems(phase, shown)


@pytest.mark.parametrize("phase", ["held", "none"])
def test_now_problems_does_not_take_the_other_phases_reading(j4, phase: str) -> None:
    """Contradictory: the calling reading is wrong in the other two phases, and each of those
    wrong in the calling one."""
    checks = _page_checks(j4)
    assert checks.now_problems(phase, _reading("calls"))
    assert checks.now_problems("calls", _reading(phase))
    other = "none" if phase == "held" else "held"
    assert checks.now_problems(other, _reading(phase))


@pytest.mark.parametrize("phase", ["", "call", "CALLS", "hold", "idle", "later", None, 1])
def test_now_problems_refuses_a_phase_it_does_not_know(j4, phase: Any) -> None:
    with pytest.raises(ValueError, match="no such phase"):
        _page_checks(j4).now_problems(phase, _reading("calls"))


# --- ``now_verdict``: V11's looks over time ----------------------------------------------------


def _now_verdict(j4) -> Any:
    _run, vt_boiler = j4
    return vt_boiler.now_verdict


def _look(j4, at: float, shown: dict[str, Any], flows: bool | None = True) -> Any:
    _run, vt_boiler = j4
    return vt_boiler.NowLook(at=at, shown=shown, flows=flows)


def _timeline(
    j4,
    hold_flows: bool | None = True,
    flows_at: dict[int, bool | None] | None = None,
    **per_look: Any,
) -> list[Any]:
    """The good run: VT calls (0 s and 5 s), VT's helper off from 10 s with the hold from then on
    (the first looks of it as the step before may have run), the hold to 120 s, idle from 125 s.
    ``per_look``: ``at_<seconds>=<changes to the reading at that look>``; ``flows_at``: whether
    heat flows at a look of the hold, by its second, over ``hold_flows``."""

    def reading(at: int, phase: str) -> dict[str, Any]:
        return _reading(phase, **per_look.get(f"at_{at}", {}))

    looks = [
        _look(j4, 0.0, reading(0, "calls")),
        _look(j4, 5.0, reading(5, "calls")),
    ]
    for at in range(10, 125, 5):
        flows = (flows_at or {}).get(at, hold_flows)
        looks.append(_look(j4, float(at), reading(at, "held"), flows))
    looks.append(_look(j4, 125.0, reading(125, "none"), False))
    looks.append(_look(j4, 130.0, reading(130, "none"), False))
    return looks


def _with(looks: list[Any], *more: Any) -> list[Any]:
    """The looks with ``more`` among them, in the order of the runner's clock."""
    return sorted([*looks, *more], key=lambda look: look.at)


def test_now_verdict_passes_the_good_run(j4) -> None:
    assert _now_verdict(j4)(_timeline(j4)) == []


def test_now_verdict_of_no_looks_is_not_run(j4) -> None:
    run, _vt_boiler = j4
    with pytest.raises(run.NotRun):
        _now_verdict(j4)([])


def test_now_verdict_names_a_look_of_the_hold_that_says_demand(j4) -> None:
    looks = _timeline(j4, at_60={"reasons": ["outdoor_sensor", "demand"]})
    problems = _now_verdict(j4)(looks)
    assert problems
    assert any("demand" in p for p in problems), problems


def test_now_verdict_names_a_look_of_the_hold_without_vt_off_held(j4) -> None:
    looks = _timeline(j4, at_60={"reasons": ["outdoor_sensor"]})
    problems = _now_verdict(j4)(looks)
    assert problems
    assert any("vt_off_held" in p for p in problems), problems


def test_now_verdict_names_vt_off_held_while_vt_s_helper_is_on(j4) -> None:
    """The hold's reason with VT calling: two readings contradict each other."""
    wrong = _look(j4, 7.0, _reading("calls", reasons=["outdoor_sensor", "demand", "vt_off_held"]))
    problems = _now_verdict(j4)(_with(_timeline(j4), wrong))
    assert any("vt_off_held" in p for p in problems), problems


def test_now_verdict_judges_the_first_run_of_looks_at_once(j4) -> None:
    """A look of the helper's first state is judged however soon it comes after the first."""
    wrong = _look(j4, 1.0, _reading("calls", reasons=["outdoor_sensor", "demand", "vt_off_held"]))
    assert _now_verdict(j4)(_with(_timeline(j4), wrong))


def _after_a_blip(j4, *on_at: float) -> list[Any]:
    """The hold to 45 s, then VT's helper back on at each time of ``on_at`` with the hold's reason
    still shown (the step after the change not yet run), then the helper off and idle at 70, 75 and
    85 s (85 s: 15 s after its change)."""
    hold = [look for look in _timeline(j4) if look.at < 45.0]
    wrong = [
        _look(j4, at, _reading("calls", reasons=["outdoor_sensor", "vt_off_held"])) for at in on_at
    ]
    idle = [_look(j4, at, _reading("none"), False) for at in (70.0, 75.0, 85.0)]
    return [*hold, *wrong, *idle]


def test_now_verdict_does_not_judge_a_return_to_the_first_state_within_the_settle_time(j4) -> None:
    """Every change of VT's helper the looks saw starts a fresh ``SETTLE_S`` — a return to the
    first look's state included: the helper back on with ``vt_off_held`` still shown, within 15 s
    of the return, is not judged."""
    assert _now_verdict(j4)(_after_a_blip(j4, 47.0, 52.0, 57.0)) == []


def test_now_verdict_judges_a_return_to_the_first_state_at_the_settle_time(j4) -> None:
    """At 15 s after the return (47 s) the helper on with ``vt_off_held`` is judged: wrong."""
    problems = _now_verdict(j4)(_after_a_blip(j4, 47.0, 52.0, 57.0, 62.0))
    assert any("vt_off_held" in p and "helper" in p for p in problems), problems
    just_before = _now_verdict(j4)(_after_a_blip(j4, 47.0, 52.0, 61.9))
    assert just_before == []


def test_now_verdict_judges_a_return_to_the_first_state_that_shows_the_calling_reading(j4) -> None:
    """The helper back on, the step after the change run: the calling reading is right."""
    hold = [look for look in _timeline(j4) if look.at < 45.0]
    back = [_look(j4, at, _reading("calls")) for at in (47.0, 52.0, 62.0)]
    idle = [_look(j4, at, _reading("none"), False) for at in (70.0, 75.0, 85.0)]
    assert _now_verdict(j4)([*hold, *back, *idle]) == []


@pytest.mark.parametrize("at", [60, 130])
@pytest.mark.parametrize(
    ("reasons", "word"),
    [
        (["outdoor_sensor", "no_demand", "vt_off_held"], "vt_off_held"),
        (["outdoor_sensor", "no_demand", "demand"], "demand"),
        (["outdoor_sensor", "vt_off_held"], "vt_off_held"),
        (["outdoor_sensor", "demand"], "demand"),
    ],
)
def test_now_verdict_names_an_idle_look_that_holds_the_reason(
    j4, at: int, reasons: list[str], word: str
) -> None:
    """An idle look with ``vt_off_held`` or ``demand``: wrong — the hold is over there."""
    looks = _timeline(j4, **{f"at_{at}": {"reasons": reasons, "state": "idle", "called": "off"}})
    problems = _now_verdict(j4)(looks)
    assert any(word in p for p in problems), problems


def test_now_verdict_does_not_judge_a_look_before_the_step_after_the_change_ran(j4) -> None:
    """Within 15 s of VT's helper changing, as the looks saw it: ``demand`` there still passes."""
    stale = {"reasons": ["outdoor_sensor", "demand"], "call_reason": "demand"}
    looks = _timeline(j4, at_10=stale, at_15=stale, at_20=stale)
    assert _now_verdict(j4)(looks) == []


def test_now_verdict_judges_a_look_at_exactly_the_settle_time(j4) -> None:
    """The look 15 s after the first look of the run (10 s) is judged: ``demand`` there fails; a
    look just before it (the same look at 24.9 s) is not."""
    _run, vt_boiler = j4
    assert vt_boiler.SETTLE_S == 15.0
    stale = {"reasons": ["outdoor_sensor", "demand"], "call_reason": "demand"}
    assert _now_verdict(j4)(_timeline(j4, at_20=stale)) == []
    assert _now_verdict(j4)(_timeline(j4, at_25=stale))
    just_before = _look(j4, 24.9, _reading("held", reasons=["outdoor_sensor", "demand"]))
    assert _now_verdict(j4)(_with(_timeline(j4), just_before)) == []
    at_it = _look(j4, 25.0, _reading("held", reasons=["outdoor_sensor", "demand"]))
    assert _now_verdict(j4)(_with(_timeline(j4), at_it))


def test_now_verdict_counts_the_run_from_the_first_look_with_that_state(j4) -> None:
    """The settle time runs from the first look of the helper's present state, not from the look
    before it: looks every 5 s do not keep moving it."""
    stale = {"reasons": ["outdoor_sensor", "demand"]}
    assert _now_verdict(j4)(_timeline(j4, at_30=stale))


def test_now_verdict_is_not_run_where_no_look_of_the_hold_had_heat_flowing(j4) -> None:
    """VT's helper went off but heat never flowed in a hold look: nothing to judge — a result of
    its own, not a pass."""
    run, _vt_boiler = j4
    with pytest.raises(run.NotRun):
        _now_verdict(j4)(_timeline(j4, hold_flows=False))


def test_now_verdict_is_not_run_where_only_an_unsettled_look_had_heat_flowing(j4) -> None:
    """Heat flowed only in the first 15 s of the hold, which are not judged: nothing to judge."""
    run, _vt_boiler = j4
    looks = _timeline(j4, hold_flows=False, flows_at={10: True, 15: True, 20: True})
    with pytest.raises(run.NotRun):
        _now_verdict(j4)(looks)


def test_now_verdict_is_not_run_where_heat_flowed_only_in_a_look_that_was_judged(j4) -> None:
    """The look at 60 s alone had heat flowing, and passes: no NotRun, nothing wrong."""
    looks = _timeline(j4, hold_flows=False, flows_at={60: True})
    assert _now_verdict(j4)(looks) == []


def test_now_verdict_gives_the_problems_before_not_run_where_something_is_wrong(j4) -> None:
    """No hold look with heat flowing, one hold look says ``demand``: the problem, not NotRun."""
    looks = _timeline(j4, hold_flows=False, at_60={"reasons": ["outdoor_sensor", "demand"]})
    problems = _now_verdict(j4)(looks)
    assert any("demand" in p for p in problems), problems


def test_now_verdict_counts_unknown_flow_as_flowing(j4) -> None:
    """The flame not shown: ``None`` is not ``False``."""
    assert _now_verdict(j4)(_timeline(j4, hold_flows=None)) == []


def test_now_verdict_needs_one_hold_look_that_passes_in_full(j4) -> None:
    """Calling for heat above 0 in every hold look but one: one passing look is enough."""
    wrong = {"count": "1", "calling_zones": ["climate.zone_a"], "calling_circuits": ["c"]}
    changes = {f"at_{at}": wrong for at in range(10, 125, 5) if at != 60}
    assert _now_verdict(j4)(_timeline(j4, **changes)) == []


def test_now_verdict_names_the_last_look_where_no_hold_look_passes_in_full(j4) -> None:
    checks = _page_checks(j4)
    changes = {}
    for at in range(10, 125, 5):
        changes[f"at_{at}"] = {"count": str(at), "calling_zones": [f"climate.at_{at}"]}
    looks = _timeline(j4, **changes)
    problems = _now_verdict(j4)(looks)
    assert problems
    last = looks[-3]  # the last look of the hold, 120 s
    earlier = looks[5]  # a judged look of the hold, 25 s, with other values
    assert (last.at, earlier.at) == (120.0, 25.0)
    wanted = checks.now_problems("held", last.shown)
    assert wanted
    assert all(any(w in p for p in problems) for w in wanted), (wanted, problems)
    only_the_earlier = [
        p for p in checks.now_problems("held", earlier.shown) if p not in set(wanted)
    ]
    assert not any(e in p for e in only_the_earlier for p in problems), problems


def test_now_verdict_does_not_count_a_look_with_no_heat_flowing_for_the_hold_check(j4) -> None:
    """The hold's passing look is one with heat flowing; a good-looking one without it does not
    stand for it."""
    wrong = {"count": "1", "calling_zones": ["climate.zone_a"], "calling_circuits": ["c"]}
    changes = {f"at_{at}": wrong for at in range(10, 125, 5) if at != 60}
    assert _now_verdict(j4)(_timeline(j4, flows_at={60: False}, **changes))


def test_now_verdict_names_a_last_look_that_is_not_idle(j4) -> None:
    looks = _timeline(j4, at_130={"state": "heating", "called": "on"})
    assert _now_verdict(j4)(looks)


def test_now_verdict_names_a_last_look_that_does_not_pass_none(j4) -> None:
    for changes in (
        {"called": "on"},
        {"count": "2"},
        {"call_reason": "demand"},
        {"calling_zones": ["climate.zone_a"]},
        {"unknown_zones": ["climate.zone_a"]},
        {"helper": "on"},
    ):
        looks = _timeline(j4, at_130=changes)
        assert _now_verdict(j4)(looks), changes


def test_now_verdict_names_a_last_look_that_was_not_settled(j4) -> None:
    """The last look within 15 s of VT's helper changing: not judged, which is a fault of its own
    — the run ended too soon after the hold to show it over."""
    hold = [look for look in _timeline(j4) if look.at < 115.0]
    blip = _look(j4, 115.0, _reading("calls"))  # VT calls again for a look: the first state
    over = [_look(j4, at, _reading("none"), False) for at in (120.0, 125.0)]
    assert _now_verdict(j4)(
        [*hold, blip, *over]
    )  # idle and right, but 5 s after the helper's change
    later = _look(j4, 135.0, _reading("none"), False)
    assert _now_verdict(j4)([*hold, blip, *over, later]) == []


def test_now_verdict_names_a_first_look_that_does_not_pass_calls(j4) -> None:
    for changes in (
        {"count": "0"},
        {"state": "idle"},
        {"called": "off"},
        {"reasons": ["outdoor_sensor", "vt_off_held"]},
        {"helper": "off"},
    ):
        looks = _timeline(j4, at_0=changes)
        assert _now_verdict(j4)(looks), changes


def test_now_verdict_leaves_a_look_through_vt_s_delay_to_the_hold_of_its_own(j4) -> None:
    """A look through VT's wait (``activation_delay_held``, no ``vt_off_held``) is not a look of
    the hold, so it is not faulted for lacking ``vt_off_held``."""
    through = {"reasons": ["outdoor_sensor", "activation_delay_held"]}
    assert _now_verdict(j4)(_timeline(j4, at_60=through)) == []


def test_now_verdict_does_not_change_the_looks_it_is_given(j4) -> None:
    looks = _timeline(j4)
    before = [(look.at, dict(look.shown), look.flows) for look in looks]
    _now_verdict(j4)(looks)
    assert [(look.at, dict(look.shown), look.flows) for look in looks] == before


def test_now_verdict_of_one_look_names_it_and_does_not_crash(j4) -> None:
    """A run of one look cannot have shown the hold: never a pass."""
    run, _vt_boiler = j4
    looks = [_look(j4, 0.0, _reading("calls"))]
    try:
        problems = _now_verdict(j4)(looks)
    except run.NotRun:
        return
    assert problems
