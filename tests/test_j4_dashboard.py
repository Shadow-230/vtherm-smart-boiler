"""J4's DB1 (``devenv/j4/vt_dashboard.py``), without Home Assistant: registered for every role;
not run, changing nothing, where no browser runs on the machine that runs J4 — with the real
browser script, whatever is missing here; the contributions it knows those the plugin's
frontend declares; and each of its checks finding what it is there to find. The scenario itself
runs in-process in ``tests/integration/test_j4_dashboard.py``.

The runner's ``lib.py`` reads the test instances' access data when imported, so a stand-in takes
its place here, as in ``tests/test_j4_scenarios.py``: nothing connects anywhere. It answers
``runner_changed()``, which ``browse`` asks just before it starts Node.js, with ``None``; the
tests of ``browse`` give it a reason, and stand in for Node.js, Playwright and the start of a
program, so that no start can go unnoticed."""

from __future__ import annotations

import asyncio
import copy
import importlib
import re
import shutil
import subprocess
import sys
import time
import types
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
J4 = ROOT / "devenv" / "j4"
SOURCES = ROOT / "frontend" / "src" / "dashboard"


@pytest.fixture
def j4(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, Any]]:
    """The runner's ``run`` and ``vt_dashboard`` modules, loaded with a stand-in ``lib``."""
    lib = types.ModuleType("lib")
    lib.__dict__.update(
        CONTAINER="ha-test",
        DEPLOYED_COMMIT="0123456789abcdef0123456789abcdef01234567",
        HA=object,
        ROLE_ENTITY="input_text.j4_role",
        ROOT=ROOT,
        SIGNALS=(),
        runner_changed=lambda: None,  # the runner's files are still the deployed commit's
        ssh=None,
    )
    monkeypatch.syspath_prepend(str(J4))
    before = set(sys.modules)
    monkeypatch.setitem(sys.modules, "lib", lib)
    module = importlib.import_module("vt_dashboard")
    yield sys.modules["run"], module
    for name in set(sys.modules) - before:
        del sys.modules[name]


class Untouched:
    """An instance DB1 must not reach before it knows it can run."""

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"the instance was asked {name} before the browser was known")


# --- registration and NOT RUN ---------------------------------------------------------------


def test_db1_is_registered_once_for_every_role(j4: tuple[Any, Any]) -> None:
    run, module = j4
    assert run.SCENARIOS["DB1"] is module.DB1
    assert run.scenario_roles("DB1") == {"gateway", "relay", "entity", "standalone", "starts"}
    assert run.scenario_roles("P3") == {"gateway"}  # the others keep their own
    with pytest.raises(RuntimeError, match="taken twice"):
        module._register()


async def test_a_role_s_base_is_noted_not_refused(
    j4: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """On a starts instance — its own curve — and a stand-alone gateway, DB1 runs: what it checks
    is the same on every configuration."""
    run, _module = j4
    stored = {
        "write_path": "opentherm_gw",
        "topology": "gateway_standalone",
        "curve.shift": 5.0,
    }
    monkeypatch.setattr(run, "stored_control", lambda: stored)
    monkeypatch.setattr(run, "BASE_READ_WAIT_S", 0.0)

    class Role:
        def __init__(self, role: str) -> None:
            self.role = role

        async def state(self, entity_id: str) -> dict[str, Any]:
            return {"state": self.role}

    async def check(role: str, sid: str) -> str | None:
        r = run.Run(Role(role), {})
        return await run.base_problem(r, sid)

    assert await check("starts", "DB1") is None
    assert await check("standalone", "DB1") is None
    assert "not in its base state" in str(await check("gateway", "P2"))


async def test_db1_is_not_run_without_a_browser(
    j4: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The real browser script, with no Chromium where Playwright looks for it — or no Node.js,
    or no Playwright, wherever this runs: not run, its reason said, the instance not asked a
    thing."""
    run, module = j4
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path / "no-browser"))
    with pytest.raises(run.NotRun, match="no browser on the machine that runs J4: ") as found:
        await module.DB1(run.Run(Untouched(), {}))
    assert re.search(r"Chromium does not start|no Node\.js|no Playwright", str(found.value))


async def test_db1_reads_not_run_in_the_results(
    j4: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """In the runner's batch: NOT RUN with the reason, never a pass. It only looks: the runner
    neither brings the instance to its clean state — control switched off — before it nor resets
    it after (J4 of 2026-12-10: that switch-off cost a starts measurement its window)."""
    run, module = j4
    written: list[str] = []
    touched: list[str] = []

    async def no_browser(plan: dict[str, Any]) -> dict[str, Any]:
        assert plan == {"probe": True}
        return {"browser": False, "why": "Chromium does not start (stand-in)"}

    async def nothing(*_args: Any, **_kwargs: Any) -> None:
        return None

    def recorded(name: str) -> Any:
        async def call(*_args: Any, **_kwargs: Any) -> None:
            touched.append(name)

        return call

    monkeypatch.setattr(module, "browse", no_browser)
    for name in ("start_clean", "reset", "zones_enabled", "switch"):
        monkeypatch.setattr(run.Run, name, recorded(name))
    monkeypatch.setattr(run, "base_problem", nothing)
    monkeypatch.setattr(run, "append_result", written.append)

    class Entities:
        async def entities(self) -> dict[str, str]:
            return {}

    await run.run_batch(Entities(), ["DB1"])
    (text,) = written
    assert "### DB1 — NOT RUN" in text
    assert "NOT RUN — no browser on the machine that runs J4: Chromium does not start" in text
    assert touched == []
    assert "DB1" in run.LOOKS_ONLY
    assert run.LOOKS_ONLY <= run.ANY_ROLE


# --- the browser script starts only on the runner's own files -------------------------------


class _Process:
    """What ``asyncio.create_subprocess_exec`` gives back for the browser script: it answers
    one JSON line."""

    returncode = 0

    def __init__(self, sent: list[bytes]) -> None:
        self._sent = sent

    async def communicate(self, data: bytes) -> tuple[bytes, bytes]:
        self._sent.append(data)
        return b'{"browser": true, "views": []}\n', b""

    def kill(self) -> None:
        raise AssertionError("the stand-in browser was killed")

    async def wait(self) -> int:
        return 0


class BrowseRig:
    """Stand-ins for what ``browse`` reaches: Node.js and Playwright where it looks, the check of
    the runner's files, and the start of a program — every start is noted, none happens."""

    def __init__(self, module: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        self.module = module
        self.events: list[str] = []
        self.started: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
        self.sent: list[bytes] = []
        self.changed: str | None = None
        self.delay = 0.0  # seconds the check takes, in the thread it runs in
        self.stamps: dict[str, float] = {}
        self.node: str | None = "/stand-in/bin/node"
        self.playwright = tmp_path / "playwright"
        self.playwright.mkdir()
        monkeypatch.setattr(module, "PLAYWRIGHT", self.playwright)
        monkeypatch.setattr(module.shutil, "which", lambda _name: self.node)
        monkeypatch.setattr(module.lib, "runner_changed", self._runner_changed)
        monkeypatch.setattr(module.asyncio, "create_subprocess_exec", self._start)

    def _runner_changed(self) -> str | None:
        self.events.append("runner_changed")
        time.sleep(self.delay)
        self.stamps["checked"] = time.monotonic()
        return self.changed

    async def _start(self, *args: Any, **kwargs: Any) -> _Process:
        self.events.append("start")
        self.stamps["started"] = time.monotonic()
        self.started.append((args, kwargs))
        return _Process(self.sent)


@pytest.fixture
def rig(
    j4: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> tuple[Any, BrowseRig]:
    return j4[1], BrowseRig(j4[1], monkeypatch, tmp_path)


async def test_browse_starts_the_browser_script_where_the_runner_is_unchanged(
    rig: tuple[Any, BrowseRig],
) -> None:
    module, stand_in = rig
    answer = await module.browse({"probe": True})
    assert answer == {"browser": True, "views": []}
    assert stand_in.events == ["runner_changed", "start"]  # asked just before Node starts
    ((args, kwargs),) = stand_in.started
    assert args == ("/stand-in/bin/node", str(module.SCRIPT))
    assert kwargs["env"]["J4_HA_URL"] == ""  # the stand-in lib names no instance
    assert kwargs["env"]["J4_HA_TOKEN"] == ""
    assert stand_in.sent == [b'{"probe": true}']


@pytest.mark.parametrize(
    "reason",
    [
        "frontend/e2e/browser.mjs here is not the file of the deployed commit 0123abcd",
        "devenv/j4/added.py is not a file of the deployed commit 0123abcd: remove it",
        "test instance 1 runs commit 0123abcd, which this checkout does not hold as a commit",
    ],
)
async def test_browse_raises_and_starts_nothing_where_the_runner_changed(
    rig: tuple[Any, BrowseRig], reason: str
) -> None:
    module, stand_in = rig
    stand_in.changed = reason
    with pytest.raises(RuntimeError) as raised:
        await module.browse({"probe": True})
    assert str(raised.value) == f"the runner's files changed since this run began: {reason}"
    assert stand_in.events == ["runner_changed"]
    assert stand_in.started == []
    assert stand_in.sent == []


async def test_browse_asks_again_at_every_start_not_once_for_the_run(
    rig: tuple[Any, BrowseRig],
) -> None:
    """DB1 starts Node several times (the probe, the views, the views after the reload): a file
    changed between two starts stops the second."""
    module, stand_in = rig
    assert await module.browse({"probe": True}) == {"browser": True, "views": []}
    stand_in.changed = "devenv/j4/vt_dashboard.mjs here is not the file of the deployed commit"
    with pytest.raises(RuntimeError, match="the runner's files changed since this run began"):
        await module.browse({"views": []})
    assert len(stand_in.started) == 1
    assert stand_in.events == ["runner_changed", "start", "runner_changed"]


async def _ticks_while(task: Any) -> int:
    """How often another task on the loop ran while ``task`` was awaited."""
    ticks = 0

    async def ticker() -> None:
        nonlocal ticks
        while True:
            await asyncio.sleep(0.01)
            ticks += 1

    side = asyncio.create_task(ticker())
    try:
        await task
    except RuntimeError:
        pass
    finally:
        side.cancel()
    return ticks


async def test_browse_does_not_hold_the_loop_while_the_files_are_compared(
    rig: tuple[Any, BrowseRig],
) -> None:
    """The comparison asks git and may take a moment: the loop goes on meanwhile — and Node
    starts only once the answer is in."""
    module, stand_in = rig
    stand_in.delay = 0.4
    ticks = await _ticks_while(asyncio.create_task(module.browse({"probe": True})))
    assert ticks >= 10, ticks  # about 40 in 0.4 s; a held loop gives none
    assert stand_in.started != []
    assert stand_in.stamps["started"] >= stand_in.stamps["checked"]
    assert stand_in.events == ["runner_changed", "start"]


async def test_browse_that_is_told_of_a_change_after_a_slow_comparison_starts_nothing(
    rig: tuple[Any, BrowseRig],
) -> None:
    module, stand_in = rig
    stand_in.delay = 0.3
    stand_in.changed = "devenv/j4/vt_dashboard.mjs here is not the file of the deployed commit"
    ticks = await _ticks_while(asyncio.create_task(module.browse({"probe": True})))
    assert ticks >= 10, ticks
    assert stand_in.started == []
    assert "start" not in stand_in.events
    assert stand_in.sent == []


async def test_db1_fails_where_the_runner_changed_it_is_not_a_not_run_and_asks_nothing(
    j4: tuple[Any, Any], rig: tuple[Any, BrowseRig]
) -> None:
    """The probe is the first start of Node: a changed runner is an error to report, never a
    quiet "no browser here", and the instance is not reached."""
    run, _module = j4
    module, stand_in = rig
    stand_in.changed = "frontend/e2e/server.mjs is missing here"
    with pytest.raises(RuntimeError, match="runner's files changed since this run began") as raised:
        await module.DB1(run.Run(Untouched(), {}))
    assert not isinstance(raised.value, run.NotRun)
    assert "frontend/e2e/server.mjs is missing here" in str(raised.value)
    assert stand_in.started == []


async def test_browse_without_node_answers_that_and_does_not_ask_about_the_files(
    rig: tuple[Any, BrowseRig],
) -> None:
    module, stand_in = rig
    stand_in.node = None
    stand_in.changed = "devenv/j4/run.py here is not the file of the deployed commit"
    answer = await module.browse({"probe": True})
    assert answer["browser"] is False
    assert answer["why"].startswith("no Node.js here")
    assert set(answer) == {"browser", "why"}
    assert stand_in.events == []  # runner_changed is not what decides
    assert stand_in.started == []


async def test_browse_without_playwright_answers_that_and_does_not_ask_about_the_files(
    rig: tuple[Any, BrowseRig], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module, stand_in = rig
    monkeypatch.setattr(module, "PLAYWRIGHT", tmp_path / "no-such-folder")
    stand_in.changed = "devenv/j4/run.py here is not the file of the deployed commit"
    answer = await module.browse({"probe": True})
    assert answer["browser"] is False
    assert answer["why"].startswith("no Playwright in frontend/node_modules")
    assert set(answer) == {"browser", "why"}
    assert stand_in.events == []
    assert stand_in.started == []


async def test_a_playwright_that_is_a_file_is_no_playwright(
    rig: tuple[Any, BrowseRig], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module, stand_in = rig
    not_a_folder = tmp_path / "a-file"
    not_a_folder.write_text("x")
    monkeypatch.setattr(module, "PLAYWRIGHT", not_a_folder)
    answer = await module.browse({"probe": True})
    assert answer["browser"] is False
    assert stand_in.events == []


# --- what DB1 knows of the plugin's frontend ------------------------------------------------


def _ids(file: str, pattern: str) -> list[str]:
    return re.findall(pattern, (SOURCES / file).read_text())


def test_the_contributions_are_those_the_frontend_declares(j4: tuple[Any, Any]) -> None:
    """``frontend/src/dashboard/``: the tab's pages in order and the settings as its last, the
    four widgets, the room's widget, Configuration's entry, the tab."""
    _run, module = j4
    plugin = "vtherm_smart_boiler"
    pages = [
        *_ids("tab.ts", r'\{ name: "(\w+)", icon'),
        *_ids("settings.ts", r"`\$\{TAB_ID\}\.(\w+)`"),
    ]
    assert module.PAGES == tuple(pages)
    widgets = _ids("widgets.ts", r"id: `\$\{WIDGET\}\.(\w+)`")
    assert module.WIDGETS == tuple(f"{plugin}.widget.{w}" for w in widgets)
    assert _ids("room.ts", r"ROOM_WIDGET_ID = `\$\{PLUGIN_ID\}\.(widget\.\w+)`") == ["widget.room"]
    assert _ids("settings.ts", r"SETTINGS_ID = `\$\{PLUGIN_ID\}\.(\w+)`") == ["settings"]
    assert _ids("tab.ts", r"TAB_ID = `\$\{PLUGIN_ID\}\.(\w+)`") == ["tab"]
    assert _ids("tags.ts", r'PLUGIN_ID = "(\w+)"') == [plugin]
    # The hooks the parts contribute to, among the SDK's (its ``HookName``).
    named = (
        r"\b(top_tab|tab_page|global_page|global_widget|general_config|thermostat_config"
        r"|thermostat_widget): "
    )
    hooks = {
        h for file in ("tab.ts", "widgets.ts", "room.ts", "settings.ts") for h in _ids(file, named)
    }
    assert hooks == set(module.CONTRIBUTIONS)


def test_the_module_path_is_the_plugin_s(j4: tuple[Any, Any]) -> None:
    _run, module = j4
    panel = (ROOT / "custom_components" / "vtherm_smart_boiler" / "panel.py").read_text()
    assert 'STATIC_URL = f"/{DOMAIN}_frontend"' in panel
    name = re.search(r'^DASHBOARD_MODULE = "([^"]+)"', panel, re.M)
    assert name is not None
    assert module.MODULE_PATH == f"/vtherm_smart_boiler_frontend/{name[1]}"


@pytest.mark.skipif(shutil.which("node") is None, reason="no Node.js here")
def test_the_browser_script_parses() -> None:
    subprocess.run(["node", "--check", str(J4 / "vt_dashboard.mjs")], check=True, timeout=60)


# --- each check finds what it is there to find ------------------------------------------------

URL = "/vtherm_smart_boiler_frontend/vtherm-smart-boiler-dashboard.js?v=0123456789ab&panel=ba98"
OURS = {
    "id": "vtherm_smart_boiler",
    "js_url": URL,
    "source": "installed",
    "state": "ready",
    "reason": None,
    "details": {},
}


def test_the_listing(j4: tuple[Any, Any]) -> None:
    _run, module = j4
    core = {"id": "core", "source": "native", "state": "ready"}
    assert module.listing_problems({"plugins": [core, OURS]}) == []
    assert module.listing_problems({"plugins": [core]}) == [
        "vtherm_smart_boiler is not listed: ['core']"
    ]
    assert module.listing_problems("refused: vtherm_dashboard/get_ui_plugins: unknown") == [
        "no plugin list: 'refused: vtherm_dashboard/get_ui_plugins: unknown'"
    ]
    failed = {**OURS, "state": "dashboard_incompatible", "reason": "too_new"}
    assert module.listing_problems({"plugins": [failed]})[0].startswith(
        "its state is 'dashboard_incompatible' ('too_new'"
    )
    for url in (
        None,
        "/vtherm_smart_boiler_frontend/vtherm-smart-boiler-dashboard.js",
        "https://x/y.js",
    ):
        assert module.listing_problems({"plugins": [{**OURS, "js_url": url}]}) == [
            f"its js_url is {url!r}, not {module.MODULE_PATH} with its version"
        ]
    assert module.listing_problems({"plugins": [OURS, OURS]}) == ["listed 2 times"]
    assert module.listing_problems({"plugins": [{**OURS, "source": "development"}]}) == [
        "its source is 'development', not installed"
    ]


SHORT = {"window": "recent", "samples": 7, "needed": 15, "hours": 72.0}
ALARMS = {
    "alarms": [
        {
            "key": "low_pressure",
            "level": "alarm",
            "entity_id": "binary_sensor.x",
            "reason": None,
            "finding": None,
            "limit": 0.8,
            "since": 1.0,
            "why": None,
        }
    ],
    "unknown": ["frequent_starts"],
    "shortfalls": {"frequent_starts": SHORT},
    "checks": [{"key": "link", "state": "ok", "codes": [], "value": None}],
}


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"checks": None}, "no list 'checks'"),
        ({"checks": []}, "no check point"),
        ({"unknown": [1], "shortfalls": {}}, "unknown: [1]"),
        ({"shortfalls": []}, "shortfalls: []"),
        ({"shortfalls": {"pressure_falling": SHORT}}, "shortfalls: "),  # not among the unknown
        ({"shortfalls": {"frequent_starts": {**SHORT, "window": "today"}}}, "shortfalls: "),
        ({"shortfalls": {"frequent_starts": {**SHORT, "samples": True}}}, "shortfalls: "),
        ({"shortfalls": {"frequent_starts": {**SHORT, "needed": 7}}}, "shortfalls: "),  # not short
        ({"shortfalls": {"frequent_starts": {**SHORT, "hours": "72"}}}, "shortfalls: "),
        ({"alarms": [{**ALARMS["alarms"][0], "level": "info"}]}, "an alarm: "),
        ({"alarms": [{**ALARMS["alarms"][0], "since": "today"}]}, "an alarm: "),
        ({"checks": [{"key": "link", "state": "fine", "codes": []}]}, "a check point: "),
        ({"checks": [{"key": "link", "state": "ok", "codes": "x"}]}, "a check point: "),
    ],
)
def test_the_alarms(j4: tuple[Any, Any], change: dict[str, Any], problem: str) -> None:
    _run, module = j4
    assert module.alarms_problems(ALARMS) == []
    found = module.alarms_problems({**ALARMS, **change})
    assert len(found) == 1
    assert found[0].startswith(problem)


ZONE = {
    "role": "room",
    "entity_id": "climate.living",
    "calling": True,
    "circuits": [{"id": "c1", "name": "Radiators", "control": "curve", "critical": True}],
    "critical": True,
    "deficit": 0.4,
    "window": "closed",
    "on_purpose": False,
    "children": [],
}


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"role": "zone"}, "role 'zone'"),
        ({"circuits": 1}, "circuits 1"),
        ({"circuits": [{"id": "c1"}]}, "a circuit: "),
        ({"children": None}, "children None"),
        ({"window": "ajar"}, "window 'ajar'"),
        ({"deficit": "0.4"}, "deficit '0.4'"),
        ({"calling": "yes"}, "calling 'yes'"),
        ({"on_purpose": None}, "on_purpose None"),
    ],
)
def test_the_zone(j4: tuple[Any, Any], change: dict[str, Any], problem: str) -> None:
    _run, module = j4
    assert module.zone_problems(ZONE) == []
    found = module.zone_problems({**ZONE, **change})
    assert len(found) == 1
    assert found[0].startswith(problem)


def test_a_room_of_the_installation_is_a_room_to_the_widget(j4: tuple[Any, Any]) -> None:
    _run, module = j4
    rooms = ["climate.living"]
    assert module.room_problems(ZONE, "climate.living", rooms) == []
    unknown = {**ZONE, "role": "unknown", "entity_id": None}
    assert module.room_problems(unknown, "climate.living", rooms) == [
        "climate.living is a room of the installation, the widget's 'unknown' (None)"
    ]
    assert module.room_problems(ZONE, "climate.office", []) == [
        "a room, not in the installation: 'climate.living'"
    ]
    assert module.room_problems({**ZONE, "role": "outside"}, "climate.office", rooms) == []


FORM = {
    "step_id": "level",
    "title": "General",
    "description": "",
    "fields": [{"name": "level", "label": "Level", "helper": "", "required": True}],
    "values": {"level": "simple"},
    "errors": {},
    "error_texts": {},
    "token": "abc",
}
SETTINGS = {
    "entry_id": "e1",
    "title": "Boiler",
    "running": True,
    "level": "simple",
    "stored_level": "simple",
    "hidden_advanced": False,
    "sections": ["level"],
    "items": [
        {"item": "level", "label": "General", "state": "ok", "missing": 0, "forms": [FORM]},
        {"item": "add_circuit", "label": "Add", "state": "ok", "missing": 0, "forms": []},
    ],
    "selectors": {},
}


def test_the_settings(j4: tuple[Any, Any]) -> None:
    _run, module = j4
    assert module.settings_problems(SETTINGS) == []
    assert module.unanswered(SETTINGS) == ("level", "level")
    broken = copy.deepcopy(SETTINGS)
    broken["items"][0]["forms"][0]["fields"][0].pop("label")
    assert module.settings_problems(broken) == [
        "level: a field: {'name': 'level', 'helper': '', 'required': True}"
    ]
    broken = copy.deepcopy(SETTINGS)
    broken["items"][0]["state"] = "fine"
    assert module.settings_problems(broken)[0].startswith("an item: ")
    assert module.settings_problems({**SETTINGS, "running": "yes"}) == ["running 'yes'"]
    assert module.settings_problems({**SETTINGS, "items": []}) == ["items []"]
    without = {**SETTINGS, "items": SETTINGS["items"][1:]}
    assert module.settings_problems(without) == ['no "General" (level)']
    assert module.unanswered(without) is None


def test_the_refused_save(j4: tuple[Any, Any]) -> None:
    _run, module = j4
    stop = {"kind": "more", "item": "level", "form": FORM}
    assert module.save_problems({"saved": False, "stop": stop}, "level", "level") == []
    assert module.save_problems({"saved": True}, "level", "level") == ["saved: True"]
    assert module.save_problems(
        {"saved": False, "stop": {**stop, "kind": "gone"}}, "level", "level"
    )[0].startswith("stop: ")
    assert module.save_problems(
        {"saved": False, "stop": {**stop, "kind": "not_offered", "form": None}}, "level", "level"
    ) == ["stopped as 'not_offered' at 'level', not more at 'level'", "a form: None"]
    assert module.save_problems(
        {"saved": False, "stop": {**stop, "form": {**FORM, "token": None}}}, "level", "level"
    ) == ["a form's token None"]


# --- what the browser saw ---------------------------------------------------------------------


def _seen(module: Any, expect: list[str], **change: Any) -> dict[str, Any]:
    mounted = [
        {
            "id": c,
            "failure": None,
            "rendered": True,
            "alerts": [],
            "props": sorted(module.PROPS[module.hook_of(c)]),
        }
        for c in expect
    ]
    return {
        "signed_in": True,
        "panel": True,
        "registered": True,
        "issues": [],
        "mounted": mounted,
        "texts": [],
        "errors": [],
        **change,
    }


def test_a_view_shown_as_it_should_be(j4: tuple[Any, Any]) -> None:
    _run, module = j4
    for hook, ids in module.CONTRIBUTIONS.items():
        if hook != "top_tab":
            assert module.view_problems(_seen(module, list(ids)), list(ids)) == []


def test_a_view_with_an_error_in_the_console(j4: tuple[Any, Any]) -> None:
    _run, module = j4
    widgets = list(module.WIDGETS)
    seen = _seen(module, widgets, errors=["console error: TypeError: x", "page error: y"])
    assert module.view_problems(seen, widgets) == ["console error: TypeError: x", "page error: y"]


def test_a_contribution_that_failed_or_drew_nothing(j4: tuple[Any, Any]) -> None:
    """F33's case: the host's ``language`` assigned to a read-only property — the dashboard shows
    "could not be shown"; and a mount with no ``language`` in the host's props: the case not
    exercised."""
    _run, module = j4
    widgets = list(module.WIDGETS)
    seen = _seen(module, widgets)
    alarms = seen["mounted"][0]
    alarms["failure"] = "Cannot set property language of #<AlarmsWidget> which has only a getter"
    alarms["rendered"] = False
    seen["texts"] = ["The page vtherm_smart_boiler.widget.alarms could not be shown: Cannot set"]
    seen["mounted"][1]["rendered"] = False
    seen["mounted"][3]["props"] = ["central", "hass", "narrow"]
    seen["mounted"][3]["alerts"] = ["Something went wrong: incomplete answer (zone)"]
    assert module.view_problems(seen, widgets) == [
        "vtherm_smart_boiler.widget.boiler_now drew nothing",
        "vtherm_smart_boiler.widget.last_24h: the host's props lack ['language']",
        "vtherm_smart_boiler.widget.alarms could not be shown: Cannot set property language of "
        "#<AlarmsWidget> which has only a getter",
        "vtherm_smart_boiler.widget.last_24h shows an error: ['Something went wrong: incomplete "
        "answer (zone)']",
        '"could not be shown": The page vtherm_smart_boiler.widget.alarms could not be shown: '
        "Cannot set",
    ]


def test_the_curve_shown_where_there_is_none(j4: tuple[Any, Any]) -> None:
    _run, module = j4
    expect = [w for w in module.WIDGETS if w != module.CURVE_WIDGET]
    assert module.view_problems(_seen(module, list(module.WIDGETS)), expect) == [
        "vtherm_smart_boiler.widget.curve mounted where it is not expected: no curve"
    ]


def test_a_view_that_did_not_load_the_plugin(j4: tuple[Any, Any]) -> None:
    _run, module = j4
    room = [module.ROOM_WIDGET]
    seen = _seen(module, [], registered=False, panel=False, signed_in=False)
    assert module.view_problems(seen, room) == [
        "not signed in: the token was refused",
        "the dashboard's panel is not there",
        "the dashboard did not load the plugin",
        "vtherm_smart_boiler.widget.room not mounted",
    ]
    assert module.view_problems(
        {"problem": "the view did not open: timeout", "errors": []}, room
    ) == ["the view did not open: timeout"]


def test_the_definition(j4: tuple[Any, Any]) -> None:
    _run, module = j4
    known = {hook: list(ids) for hook, ids in module.CONTRIBUTIONS.items()}
    assert module.definition_problems(known) == []
    assert module.definition_problems(None) == [
        "no definition of the plugin in the dashboard: None"
    ]
    less = {**known, "global_widget": list(module.WIDGETS[:2])}
    assert module.definition_problems(less) == [
        "global_widget lacks ['vtherm_smart_boiler.widget.curve', "
        "'vtherm_smart_boiler.widget.last_24h']"
    ]
    more = {**known, "global_page": ["vtherm_smart_boiler.page.x"]}
    assert module.definition_problems(more) == [
        "global_page has ['vtherm_smart_boiler.page.x'], which DB1 does not know"
    ]


def test_the_views_opened(j4: tuple[Any, Any]) -> None:
    """At each window: the Overview, the tab's nine pages, each room's overview, Configuration."""
    _run, module = j4
    rooms = [{"id": "e1", "name": "Living room"}, {"id": "e2", "name": "Bedroom"}]
    views = module.views_plan(rooms)
    assert len(views) == 2 * (1 + 9 + 2 + 1)
    assert {(v["width"], v["lang"]) for v in views} == {(1280, "en"), (390, "pl")}
    paths = [v["path"] for v in views[:13]]
    assert paths[0] == "/vtherm"
    assert paths[1] == "/vtherm/vtherm_smart_boiler.tab/vtherm_smart_boiler.tab.overview"
    assert paths[10] == "/vtherm/core.top.thermostats/e1/core.page.thermostat_overview"
    assert paths[12] == "/vtherm/core.top.configuration/vtherm_smart_boiler.settings"
    assert views[10]["name"] == "Living room's overview"
    assert views[10]["expect"] == [module.ROOM_WIDGET]
    # The Overview expects the four widgets, in the page's order, the curve's between.
    assert [v["expect"] for v in views if v["name"] == "the Overview"] == [list(module.WIDGETS)] * 2
    assert [w.rsplit(".", 1)[1] for w in module.WIDGETS] == [
        "alarms",
        "boiler_now",
        "curve",
        "last_24h",
    ]


def test_the_overview_of_an_installation_without_a_curve(j4: tuple[Any, Any]) -> None:
    """W57: where the plugin has no curve (control sets no water) the curve's widget is not shown,
    so the Overview expects the other three; every other view is the same."""
    _run, module = j4
    rooms = [{"id": "e1", "name": "Living room"}]
    with_curve = module.views_plan(rooms)
    without = module.views_plan(rooms, curve=False)
    assert len(without) == len(with_curve)
    expected = [w for w in module.WIDGETS if not w.endswith(".widget.curve")]
    assert len(expected) == 3
    for seen, full in zip(without, with_curve, strict=True):
        if seen["name"] == "the Overview":
            assert seen["expect"] == expected
        else:
            assert seen == full
    # The default is an installation with a curve; the room's and the tab's views never lose one.
    assert module.views_plan(rooms, curve=True) == with_curve
