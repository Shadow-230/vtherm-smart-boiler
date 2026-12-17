"""What Home Assistant's hassfest and HACS check before a release (P18, P54, P90, P93, P94, P98).

hassfest is not part of the installed Home Assistant package, so its rules for the manifest, the
translations and the icons (Home Assistant 2026.9.3) are written here from what they require;
HACS's from its documentation.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import string
import subprocess
import zipfile
from collections.abc import Iterator
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
import voluptuous as vol
from awesomeversion import AwesomeVersion, AwesomeVersionStrategy
from homeassistant.const import Platform
from homeassistant.helpers import config_validation as cv

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components/vtherm_smart_boiler"
TRANSLATIONS = sorted((COMPONENT / "translations").glob("*.json"))
# The newest VT (12.1.1) needs Home Assistant 2026.11.0 (its hacs.json): the plugin's minimum
# follows it (the user, 2026-11-17; the owner, 2026-12-15 — 2026.10.4 before, as VT 12.0.0 and
# 10.6.5 needed; 2026.9.0 from 2026-09-25).
MIN_HOME_ASSISTANT = "2026.11.0"


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


MANIFEST = _load(COMPONENT / "manifest.json")

# --- manifest -----------------------------------------------------------------------------


def test_manifest_keys_are_in_hassfest_order() -> None:
    """``domain`` and ``name`` first, then the rest alphabetically."""
    keys = list(MANIFEST)
    assert keys[:2] == ["domain", "name"]
    assert keys[2:] == sorted(keys[2:])


def test_manifest_holds_what_a_custom_integration_needs() -> None:
    assert MANIFEST["domain"] == COMPONENT.name
    assert MANIFEST["name"]
    assert isinstance(MANIFEST["codeowners"], list)
    assert all(isinstance(owner, str) for owner in MANIFEST["codeowners"])
    assert MANIFEST["iot_class"] in {
        "assumed_state",
        "calculated",
        "cloud_polling",
        "cloud_push",
        "local_polling",
        "local_push",
    }
    assert MANIFEST["integration_type"] in {
        "device",
        "entity",
        "hardware",
        "helper",
        "hub",
        "service",
        "system",
    }
    assert MANIFEST["config_flow"] is True
    assert (COMPONENT / "config_flow.py").is_file()
    for key in ("dependencies", "after_dependencies", "requirements"):
        assert MANIFEST[key] == sorted(set(MANIFEST[key])), key


# What Home Assistant's loader accepts for a custom integration's version (a pre-release such
# as 0.2.3-beta.1 is SemVer).
VERSION_STRATEGIES = [
    AwesomeVersionStrategy.CALVER,
    AwesomeVersionStrategy.SEMVER,
    AwesomeVersionStrategy.SIMPLEVER,
    AwesomeVersionStrategy.BUILDVER,
    AwesomeVersionStrategy.PEP440,
]


def test_manifest_version_is_the_placeholder_a_release_replaces() -> None:
    """W36: the repository holds ``0.0.0`` as SmartPI's does; the release workflow writes the
    tag's version into the zip's copy, so no file changes for a release (the owner, 2026-12-17).
    P94: Home Assistant still refuses a custom integration without a valid version."""
    assert MANIFEST["version"] == "0.0.0"
    AwesomeVersion(MANIFEST["version"], ensure_strategy=VERSION_STRATEGIES)


def test_a_pre_release_version_is_one_home_assistant_accepts() -> None:
    """T12: a beta (-beta.N), a release candidate (-rc.N) and the release are SemVer, in that
    order, the tag's leading v aside (the user, 2026-11-29); the placeholder is SemVer too."""
    versions = [AwesomeVersion(v) for v in ("0.2.3-beta.1", "0.2.3-beta.2", "0.2.3-rc.1", "0.2.3")]
    for version in versions:
        AwesomeVersion(version, ensure_strategy=[AwesomeVersionStrategy.SEMVER])
    assert all(a < b for a, b in pairwise(versions))
    assert AwesomeVersion("v0.0.0") == AwesomeVersion("0.0.0")
    AwesomeVersion("0.0.0", ensure_strategy=[AwesomeVersionStrategy.SEMVER])
    release = _release_script()
    for tag in ("v0.2.7", "v0.2.7-beta.1", "v0.2.7-rc.2", "v0.10.3"):
        version, _kind = release.version_of(tag)
        AwesomeVersion(version, ensure_strategy=[AwesomeVersionStrategy.SEMVER])
        assert AwesomeVersion(f"v{version}") == AwesomeVersion(version)


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_session_summaries_are_ignored() -> None:
    """P-108: a session summary is the user's own file and never enters the repository."""
    result = subprocess.run(
        ["git", "check-ignore", "-q", "session-summary-x.md"],
        cwd=ROOT,
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0


def test_requires_the_vtherm_api_its_contract_was_checked_on() -> None:
    # VT 10.6.5's own floor: the plugin still runs with it; the newest VT needs 0.14.1, above it.
    assert MANIFEST["requirements"] == ["vtherm_api>=0.9.0"]


def test_manifest_links_to_the_repository() -> None:
    """hassfest needs ``documentation``, HACS ``issue_tracker`` and ``codeowners`` too."""
    assert MANIFEST["documentation"].startswith("https://")
    assert MANIFEST["issue_tracker"].startswith("https://")
    assert MANIFEST["codeowners"]


def test_integrations_it_uses_are_set_up_before_it() -> None:
    """P90: when present, the integrations it reads or calls start first."""
    from custom_components.vtherm_smart_boiler.const import VT_DOMAIN
    from custom_components.vtherm_smart_boiler.transport.writers import OPENTHERM_GW

    used = {"mqtt", OPENTHERM_GW, "recorder", VT_DOMAIN, "weather"}
    assert used <= set(MANIFEST["after_dependencies"])
    # I12.9: nothing of SmartPI is read or called any more.
    assert "vtherm_smartpi" not in MANIFEST["after_dependencies"]


def test_the_vtherm_dashboard_is_never_required() -> None:
    """plan-vtherm-dashboard.md, Rules: set up first where it is installed, never needed; a
    missing after-dependency of a custom integration stops nothing (Home Assistant's
    ``requirements.py`` passes over its ``IntegrationNotFound``)."""
    from custom_components.vtherm_smart_boiler.dashboard import DASHBOARD_DOMAIN

    assert DASHBOARD_DOMAIN in MANIFEST["after_dependencies"]
    assert DASHBOARD_DOMAIN not in MANIFEST["dependencies"]


def test_gateway_integrations_stay_optional_after_dependencies() -> None:
    """PB-61: mqtt and opentherm_gw are after-dependencies, not dependencies: they start
    first where they are set up (the start order the write paths need), and the plugin sets up
    without them. Home Assistant still installs an after-dependency's own requirements (its
    ``requirements.py`` walks ``dependencies + after_dependencies``), so on an installation
    without network a failed pip install of their client packages would block the plugin's
    setup — accepted for the start order; the user guide's known limitations say so."""
    import inspect

    from homeassistant import requirements

    source = inspect.getsource(requirements.RequirementsManager._async_process_integration)
    assert "integration.dependencies + integration.after_dependencies" in source
    for domain in ("mqtt", "opentherm_gw"):
        assert domain in MANIFEST["after_dependencies"]
        assert domain not in MANIFEST["dependencies"]


def _imported_modules(tree: ast.AST) -> Iterator[str]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.module
            yield from (f"{node.module}.{alias.name}" for alias in node.names)


def test_imported_integrations_are_declared() -> None:
    """hassfest: code from another integration needs it among the (after) dependencies;
    entity platforms excepted, Home Assistant's core integrations, and an integration the plugin
    has a platform for — its ``llm.py`` for ``llm`` (``plan-mcp.md``), which Home Assistant
    gathers lazily, set-up order apart (hassfest's ``dependencies.py``, 2026.10.4 and
    2026.11.3: ``CORE_INTEGRATIONS``, "These have a platform specified in this integration")."""
    allowed = (
        {platform.value for platform in Platform}
        | {"homeassistant", "persistent_notification"}
        | {path.stem for path in COMPONENT.glob("*.py")}
        | set(MANIFEST["dependencies"])
        | set(MANIFEST["after_dependencies"])
    )
    found: set[tuple[str, str]] = set()
    for path in COMPONENT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for module in _imported_modules(tree):
            parts = module.split(".")
            if parts[:2] == ["homeassistant", "components"] and len(parts) > 2:
                found.add((path.name, parts[2]))
    assert found, "the walk found no imports"
    assert sorted(item for item in found if item[1] not in allowed) == []


def _release_problems(root: Path) -> list[str]:
    """What a release from ``root`` would wrongly carry: anything in ``custom_components/`` but
    the plugin, and a manifest of the test-only gateway stub or simulator under it."""
    components = root / "custom_components"
    problems = [
        f"{path.name} in custom_components"
        for path in sorted(components.iterdir())
        if path.name != "vtherm_smart_boiler" and path.name != "__pycache__"
    ]
    for manifest in sorted(components.rglob("manifest.json")):
        domain = _load(manifest).get("domain")
        if domain in ("opentherm_gw", "boiler_sim"):
            problems.append(f"{manifest.relative_to(root)}: {domain}")
    return problems


def test_the_release_holds_only_the_plugin() -> None:
    """TB-37: HACS installs what ``custom_components/`` holds — the plugin alone; the test-only
    ``opentherm_gw`` stub and ``boiler_sim`` stay in ``sim/`` (P-37). An ``opentherm_gw`` shipped
    there would override Home Assistant's own on the user's system."""
    assert _release_problems(ROOT) == []


def test_the_license_travels_with_the_integration() -> None:
    """The AGPL-3.0 (the owner, 2026-12-14) asks that a copy given on carries the license: HACS
    and the release's zip give the integration's folder alone, so its own LICENSE is the
    repository's, word for word."""
    folder = COMPONENT / "LICENSE"
    assert folder.read_bytes() == (ROOT / "LICENSE").read_bytes()
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in folder.read_text(encoding="utf-8")


def test_the_release_check_finds_a_stub(tmp_path: Path) -> None:
    """Negative: a stub copied in, or a gateway manifest under the plugin, is found."""
    plugin = tmp_path / "custom_components/vtherm_smart_boiler"
    plugin.mkdir(parents=True)
    (plugin / "manifest.json").write_text(json.dumps({"domain": "vtherm_smart_boiler"}))
    assert _release_problems(tmp_path) == []
    (plugin / "sub").mkdir()
    (plugin / "sub/manifest.json").write_text(json.dumps({"domain": "opentherm_gw"}))
    (tmp_path / "custom_components/boiler_sim").mkdir()
    assert _release_problems(tmp_path) == [
        "boiler_sim in custom_components",
        "custom_components/vtherm_smart_boiler/sub/manifest.json: opentherm_gw",
    ]


# --- HACS ---------------------------------------------------------------------------------


def test_hacs_manifest() -> None:
    """P54: HACS offers the release only from the Home Assistant version it was tested on."""
    hacs = _load(ROOT / "hacs.json")
    allowed = {
        "name",
        "content_in_root",
        "zip_release",
        "filename",
        "hide_default_branch",
        "country",
        "homeassistant",
        "hacs",
        "persistent_directory",
    }
    assert set(hacs) <= allowed
    assert hacs["name"] == MANIFEST["name"]
    assert hacs["homeassistant"] == MIN_HOME_ASSISTANT
    AwesomeVersion(hacs["homeassistant"], ensure_strategy=[AwesomeVersionStrategy.CALVER])


def test_hacs_installs_the_releases_zip() -> None:
    """W36: HACS and the Marketplace install the release's zip (its manifest carries the tag's
    version); the default branch stays offered, as SmartPI's does (W36-Q5, the owner,
    2026-12-17)."""
    hacs = _load(ROOT / "hacs.json")
    assert hacs["zip_release"] is True
    assert hacs["filename"] == _release_script().PACKAGE
    assert hacs["filename"].endswith(".zip")
    assert "hide_default_branch" not in hacs


def test_ci_runs_the_core_tests_on_their_own_then_the_rest_in_parts() -> None:
    """P-120: CI runs the core tests without Home Assistant's pytest plugin — layer 1, "no Home
    Assistant", sockets closed — and every other test with it. Since 2026-11-18 side by side in
    parts, for each Home Assistant version; since 2026-12-07 the core tests and four equal parts
    of the others, each every fourth test (``--part K/4``, ``tests/parts.py``), which leave out
    only the core tests — every test once; coverage with branches in each part, no floor there,
    and the floor judged once, in the job the rulesets require, over the parts combined, which it
    checks all passed. Each part lists its slowest tests."""
    workflow = _workflow("tests.yml")
    parts = workflow["jobs"]["parts"]
    assert parts["strategy"]["matrix"]["group"] == ["ha", "ha-minimum"]
    assert parts["strategy"]["matrix"]["part"] == ["core", "1", "2", "3", "4"]
    run = next(step["run"] for step in parts["steps"] if "pytest" in step.get("run", ""))
    assert "coverage=(--cov --cov-branch --cov-report= --cov-fail-under=0)" in run
    assert "slowest=(--durations=20)" in run

    def part(name: str) -> str:
        begin = run.index(f"{name})")
        return run[begin : run.index(";;", begin)]

    core = part("core")
    assert "-p no:homeassistant" in core
    assert "--disable-socket" in core
    assert core.rstrip().endswith("tests/core")
    others = part("*")
    assert "--ignore=tests/core" in others
    assert "--ignore=" not in others.replace("--ignore=tests/core", "")
    # As many parts as the matrix has beside the core tests.
    count = len(parts["strategy"]["matrix"]["part"]) - 1
    assert others.rstrip().endswith(f'--part "$PART/{count}"')
    assert f"part {{0}} of {count}" in parts["name"]
    for name in ("core", "*"):
        assert '"${coverage[@]}"' in part(name), name
        assert '"${slowest[@]}"' in part(name), name
        assert "-p no:homeassistant" not in part(name) or name == "core"
    required = workflow["jobs"]["tests"]
    # The Boiler page's job too (I10.1), and its browser tests (plan-dashboard-ui.md, U7).
    assert required["needs"] == ["changes", "parts", "page", "browser"]
    labels = [entry["label"] for entry in required["strategy"]["matrix"]["include"]]
    assert labels == [
        "Tests – supported Home Assistant version",
        "Tests – oldest supported Home Assistant version",
    ]
    checks = "\n".join(step.get("run", "") for step in required["steps"])
    assert "for part in core 1 2 3 4" in checks
    # Each version's floor over its own parts only: the group ends the artifact's name, so the
    # supported version's pattern cannot take the oldest version's "…-ha-minimum" (2026-12-07),
    # and a coverage file from elsewhere fails the check.
    upload = next(s for s in parts["steps"] if "upload-artifact" in s.get("uses", ""))
    assert upload["with"]["name"] == "coverage-${{ matrix.part }}-${{ matrix.group }}"
    download = next(s for s in required["steps"] if "download-artifact" in s.get("uses", ""))
    assert download["with"]["pattern"] == "coverage-*-${{ matrix.group }}"
    assert "Coverage not from this version's parts" in checks
    assert '"$PAGE" != success' in checks
    assert '"$BROWSER" != success' in checks
    assert "coverage combine" in checks
    assert "floors = {" in checks


def test_ci_runs_the_browser_tests_in_the_real_dashboard() -> None:
    """U7 (``plan-dashboard-ui.md``): T2 and T3 in CI — the page's packages from the lock file,
    then the browser of the Playwright it pins, the VTherm Dashboard's release through the script
    that checks its SHA-256, the page built, and the browser tests with every suite required, so
    a missing dashboard or browser fails the job instead of skipping; the screenshots are kept
    even when a view fails. Skipped, as the page's job, for a documentation-only change."""
    jobs = _workflow("tests.yml")["jobs"]
    job = jobs["browser"]
    assert job["needs"] == "changes"
    assert job["if"] == jobs["page"]["if"]
    assert job["defaults"]["run"]["working-directory"] == "frontend"
    runs = [step.get("run", "").strip() for step in job["steps"]]

    def at(text: str) -> int:
        return next(i for i, run in enumerate(runs) if text in run)

    assert runs.index("npm ci") < at("playwright install")
    assert "--only-shell chromium" in runs[at("playwright install")]
    assert at("scripts/bootstrap_dashboard.sh") < at("npm run e2e")
    assert at("npm run build") < at("npm run e2e")
    assert runs[at("npm run e2e")] == "E2E_REQUIRED=1 npm run e2e"
    upload = next(s for s in job["steps"] if "upload-artifact" in s.get("uses", ""))
    assert upload["if"] == "always()"
    assert upload["with"]["path"] == ".tmp/screenshots/"
    assert upload["with"]["include-hidden-files"] is True


def _workflow(name: str) -> dict[Any, Any]:
    import yaml

    loaded: dict[Any, Any] = yaml.safe_load(
        (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
    )
    return loaded


def test_ci_canaries_run_weekly_on_demand_and_check_types() -> None:
    """PB-85: the upstream canaries run on a weekly schedule and on demand, not only on a push;
    the newest-vtherm_api job runs mypy; a job runs the newest VT and SmartPI releases."""
    workflow = _workflow("tests.yml")
    triggers = workflow[True]  # YAML 1.1 reads the key ``on`` as true
    assert triggers["schedule"]
    assert "workflow_dispatch" in triggers
    jobs = workflow["jobs"]
    for job in ("latest-vtherm-api", "latest-vt-smartpi"):
        runs = [step.get("run", "") for step in jobs[job]["steps"]]
        assert "mypy" in [run.strip() for run in runs]
        assert any("pytest" in run for run in runs)
        # Since 2026-12-07 in the tests' parts, side by side: types and the core tests in the
        # core part, every other test in four equal parts — every test once.
        assert (
            jobs[job]["strategy"]["matrix"]["part"] == jobs["parts"]["strategy"]["matrix"]["part"]
        )
        assert jobs[job]["strategy"]["fail-fast"] is False
        mypy = next(step for step in jobs[job]["steps"] if step.get("run", "").strip() == "mypy")
        assert mypy["if"] == "matrix.part == 'core'"
        tests = next(run for run in runs if "pytest" in run)
        core = tests[tests.index("core)") : tests.index(";;")]
        assert "-p no:homeassistant" in core
        assert core.rstrip().endswith("tests/core")
        others = tests[tests.index("*)") :]
        assert '--ignore=tests/core --part "$PART/4"' in others
    newest = "\n".join(step.get("run", "") for step in jobs["latest-vt-smartpi"]["steps"])
    assert "releases/latest" in newest
    assert "vtherm-api" in newest
    assert "workflow_dispatch" in _workflow("validate.yml")[True]


def test_ci_cancels_only_an_outdated_pull_request_run() -> None:
    """A newer commit on the same pull request cancels the run it makes outdated (2026-12-07);
    a push to ``qas`` or ``main``, the schedule and a manual run are each a group of their own,
    never cancelled and never waiting on another."""
    for name in ("tests.yml", "validate.yml"):
        concurrency = _workflow(name)["concurrency"]
        assert concurrency["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"
        group = concurrency["group"]
        assert group.startswith("${{ github.workflow }}-"), name
        assert "format('pr-{0}', github.event.pull_request.number)" in group, name
        assert "format('run-{0}', github.run_id)" in group, name


def test_ci_canary_runs_the_page_with_the_newest_dashboard_sdk() -> None:
    """VD7 (``plan-vtherm-dashboard.md``): the newest VTherm Dashboard SDK, beside the pinned one,
    on the same triggers as the other canaries — a failure is a finding: the dashboard's plugin
    API changed under the plugin. The page's packages come from the lock file first, then only
    the SDK is raised; its tests and its build run; the build is not compared with the
    committed bundle, which the pinned SDK makes."""
    jobs = _workflow("tests.yml")["jobs"]
    job = jobs["latest-dashboard-sdk"]
    assert job["if"] == jobs["latest-vtherm-api"]["if"]
    assert job["defaults"]["run"]["working-directory"] == "frontend"
    runs = [step.get("run", "").strip() for step in job["steps"]]
    assert runs.index("npm ci") < next(
        i for i, run in enumerate(runs) if "@vtherm/dashboard-sdk@latest" in run
    )
    assert "npm test" in runs
    assert "npm run build" in runs
    assert not any("git status" in run for run in runs)
    # The newest SDK differs from the pinned one exactly when the canary matters: nothing in the
    # job may judge the installed version against package.json's pin (``npm ls`` does, and failed
    # on 0.3.1 before the tests ran, 2026-12-07).
    assert not any("npm ls" in run for run in runs)


def test_ci_fetches_upstream_by_full_commit_and_pins_actions() -> None:
    """PB-86: VT and SmartPI are fetched by the full commit, not by a tag that can move — in the
    shared test environment (`.github/actions/test-env`), which the parts and the newest-
    vtherm_api canary use as it is — and every action runs from a full commit, not from a branch
    or tag; only the repository's own action is used by its path. SmartPI only for the test
    bench's deploy (I12.9)."""
    import yaml

    commit = re.compile(r"[0-9a-f]{40}")
    action = yaml.safe_load(
        (ROOT / ".github/actions/test-env/action.yml").read_text(encoding="utf-8")
    )
    fetch = "\n".join(step.get("run", "") for step in action["runs"]["steps"])
    assert "archive/$commit.tar.gz" in fetch
    assert "refs/tags" not in fetch
    assert re.search(r"versatile_thermostat [0-9a-f]{40}", fetch)
    assert re.search(r"vtherm_smartpi [0-9a-f]{40}", fetch)
    tests = _workflow("tests.yml")
    for job in ("parts", "latest-vtherm-api"):
        local = [
            s for s in tests["jobs"][job]["steps"] if s.get("uses") == "./.github/actions/test-env"
        ]
        assert local, job
        assert all((s.get("with") or {}).get("vendor", "pinned") == "pinned" for s in local), job
    steps = [
        step
        for name in ("tests.yml", "validate.yml", "release.yml")
        for job in _workflow(name)["jobs"].values()
        for step in job["steps"]
    ]
    for step in steps + action["runs"]["steps"]:
        uses = step.get("uses")
        if uses is None or uses == "./.github/actions/test-env":
            continue
        assert commit.fullmatch(uses.rpartition("@")[2]), uses


def test_hacs_checks_the_brand() -> None:
    """P93: since Home Assistant 2026.3 the brand ships in the integration's ``brand/`` folder,
    which the HACS action checks — no longer ignored (the icon itself is R2)."""
    workflow = (ROOT / ".github/workflows/validate.yml").read_text(encoding="utf-8")
    assert "ignore:" not in workflow


def _release_script() -> Any:
    import importlib.util
    import sys

    name = "vtherm_smart_boiler_release_script"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts/release.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look their module up there
    spec.loader.exec_module(module)
    return module


# --- the release script (W36): a release from main with no file changed ----------------------
#
# The tests that need git make a repository of their own in ``tmp_path``: a minimal plugin folder
# whose manifest says 0.0.0, a changelog, a commit and a tag. They set a name and an email on each
# command only, never in a configuration; no test touches this repository's git.

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")

_MANIFEST_AT_TAG: dict[str, Any] = {
    "domain": "vtherm_smart_boiler",
    "name": "Smart Boiler — a test copy",
    "version": "0.0.0",
    "requirements": ["zeta>=1", "alpha>=2"],
    "codeowners": ["@someone"],
}
_INSTALLATION = (
    "- **Installation**: Home Assistant now installs each release's zip, its version written in\n"
    "  it. Before, it installed the release tag's files. Nothing to do: the update comes as\n"
    "  before."
)
_INSTALLATION_FLAT = (
    "- **Installation**: Home Assistant now installs each release's zip, its version written in "
    "it. Before, it installed the release tag's files. Nothing to do: the update comes as before."
)
_FIX = "- **Fix**: a thing is put right. Before, it went wrong."
_UNRELEASED = f"### Changed\n\n{_INSTALLATION}\n\n### Fixed\n\n{_FIX}\n"
_FILED = (
    "## [0.2.6] — 2026-12-16\n\n### Fixed\n\n- **Old**: an old fix.\n\n"
    "## [0.2.5] — 2026-12-16\n\n### Fixed\n\n- **Older**: an older fix.\n"
)
_PUBLISHED_TEXT = "v0.2.6 false\nv0.2.5 false\n"
_ERROR_PUBLISHED = "the published releases could not be read: nothing checked, nothing drafted"


def _changelog(unreleased: str = _UNRELEASED, filed: str = _FILED) -> str:
    body = f"{unreleased.strip()}\n\n" if unreleased.strip() else ""
    return f"# Changelog\n\nIntro.\n\n## [Unreleased]\n\n{body}{filed}"


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        [
            "git",
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "tag.gpgsign=false",
            *args,
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    return done.stdout.strip()


def _make_repo(
    tmp_path: Path,
    *,
    changelog: str | None = None,
    manifest: Any = _MANIFEST_AT_TAG,
    tag: str | None = "v0.2.7",
    links: dict[str, str] | None = None,
    name: str = "repo",
) -> Path:
    """A repository holding a plugin folder, a changelog and a README, one commit, one tag.
    ``manifest``: a dict (written as the plugin's own file is), a string (written as it is) or
    None (no file)."""
    repo = tmp_path / name
    component = repo / "custom_components/vtherm_smart_boiler"
    (component / "brand").mkdir(parents=True)
    (component / "translations").mkdir()
    (component / "__init__.py").write_text("VALUE = 1\n", encoding="utf-8")
    (component / "brand/icon.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\xff\x00 binary")
    (component / "translations/en.json").write_text('{"title": "Boiler"}\n', encoding="utf-8")
    (component / "LICENSE").write_text("a licence text\n", encoding="utf-8")
    if isinstance(manifest, dict):
        text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
        (component / "manifest.json").write_text(text, encoding="utf-8")
    elif manifest is not None:
        (component / "manifest.json").write_text(manifest, encoding="utf-8")
    (repo / "README.md").write_text("a readme\n", encoding="utf-8")
    (repo / "CHANGELOG.md").write_text(
        _changelog() if changelog is None else changelog, encoding="utf-8"
    )
    for link, target in (links or {}).items():
        os.symlink(target, component / link)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "a release's tree")
    if tag is not None:
        _git(repo, "tag", tag)
    return repo


def _published(*pairs: tuple[str, bool]) -> list[Any]:
    release = _release_script()
    return [release.Published(tag, pre) for tag, pre in pairs]


_REGULAR = (("v0.2.6", False), ("v0.2.5", False))


def _zip_entries(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {info.filename: archive.read(info) for info in archive.infolist()}


def _write_zip(path: Path, entries: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)


def _manifest_text(version: str, base: dict[str, Any] = _MANIFEST_AT_TAG) -> bytes:
    return (json.dumps({**base, "version": version}, indent=2, ensure_ascii=False) + "\n").encode()


# --- the tag ------------------------------------------------------------------------------

_BAD_TAGS = [
    "0.2.7",
    "v0.2",
    "v0.2.7.1",
    "v0.2.7b1",
    "v0.2.7-alpha.1",
    "v0.2.7-beta",
    "v0.2.7-beta.",
    "v0.2.7-beta.1x",
    "v0.2.7-rc",
    "v0.2.7-RC.1",
    " v0.2.7",
    "v0.2.7\n",
    "v0.02.7",
    "v00.2.7",
    "v0.2.07",
    "v0.2.7-beta.01",
    "v0.2.7-rc.007",
    "",
]


def test_a_tag_names_a_version_the_project_uses() -> None:
    release = _release_script()
    assert release.version_of("v0.2.7") == ("0.2.7", None)
    assert release.version_of("v0.2.7-beta.1") == ("0.2.7-beta.1", "beta")
    assert release.version_of("v0.2.7-rc.12") == ("0.2.7-rc.12", "rc")
    # A zero alone is a number: only a leading zero in front of other digits is refused.
    assert release.version_of("v0.2.0") == ("0.2.0", None)
    assert release.version_of("v0.10.3") == ("0.10.3", None)
    assert release.version_of("v10.0.0-beta.0")[1] == "beta"


@pytest.mark.parametrize("tag", _BAD_TAGS, ids=repr)
def test_a_tag_that_is_no_version_is_refused(tag: str) -> None:
    """Negative: wrong shape, a missing number, trailing text, a leading zero, nothing at all."""
    release = _release_script()
    with pytest.raises(release.ReleaseError, match=r"a release tag is v<MAJOR\.MINOR\.PATCH>"):
        release.version_of(tag)


# --- the published releases ----------------------------------------------------------------


def test_the_published_releases_are_read_from_the_file_gh_writes() -> None:
    """One release per line, ``<tag> <true|false>`` (the pre-release flag), a space or a tab;
    blank lines are skipped and the order does not matter."""
    release = _release_script()
    text = "v0.2.7-beta.1 true\n\nv0.2.6\tfalse\r\nv0.2.5 false\n\n"
    assert release.parse_published(text) == [
        release.Published("v0.2.7-beta.1", True),
        release.Published("v0.2.6", False),
        release.Published("v0.2.5", False),
    ]
    assert release.parse_published("v0.2.6 false") == [release.Published("v0.2.6", False)]
    # frozen: one release's record never changes under the check
    with pytest.raises(AttributeError):
        release.Published("v0.2.6", False).tag = "v0.2.7"


_BAD_PUBLISHED = {
    "nothing at all": "",
    "only blank lines": "\n\n  \n",
    "a line that is no tag": "latest true\n",
    "a bad line among good ones": "v0.2.6 false\nlatest true\nv0.2.5 false\n",
    "no flag": "v0.2.6\n",
    "a flag that is no bool": "v0.2.6 maybe\n",
    "a flag in capitals": "v0.2.6 True\n",
    "a flag that is a number": "v0.2.6 1\n",
    "a leading zero in a tag": "v0.02.6 false\n",
    "a tag listed twice": "v0.2.6 false\nv0.2.6 false\n",
    "a tag listed twice with two flags": "v0.2.7-beta.1 true\nv0.2.7-beta.1 false\n",
    "a beta marked as a release": "v0.2.7-beta.1 false\n",
    "a release candidate marked as a release": "v0.2.7-rc.1 false\n",
    "a release marked as a pre-release": "v0.2.7 true\n",
}


@pytest.mark.parametrize("text", list(_BAD_PUBLISHED.values()), ids=list(_BAD_PUBLISHED))
def test_published_releases_that_cannot_be_trusted_are_refused(text: str) -> None:
    """Negative: nothing is checked against a list that is empty, malformed, contradictory or
    that names a tag twice — the run stops and drafts nothing."""
    release = _release_script()
    with pytest.raises(release.ReleaseError, match=_ERROR_PUBLISHED):
        release.parse_published(text)


def test_the_published_releases_file_is_read(tmp_path: Path) -> None:
    release = _release_script()
    file = tmp_path / "published.txt"
    file.write_text(_PUBLISHED_TEXT, encoding="utf-8")
    assert release.read_published(file) == _published(*_REGULAR)


def test_a_published_releases_file_that_is_missing_or_unreadable_is_refused(
    tmp_path: Path,
) -> None:
    """Negative: no file named, a file that is not there, a folder in its place, an empty file."""
    release = _release_script()
    (tmp_path / "empty.txt").write_text("", encoding="utf-8")
    (tmp_path / "folder").mkdir()
    for path in (None, tmp_path / "absent.txt", tmp_path / "folder", tmp_path / "empty.txt"):
        with pytest.raises(release.ReleaseError, match=_ERROR_PUBLISHED):
            release.read_published(path)


def test_a_published_releases_file_that_is_no_text_is_refused(tmp_path: Path) -> None:
    release = _release_script()
    file = tmp_path / "published.txt"
    file.write_bytes(b"\xff\xfe\x00 not utf-8 \x80\n")
    with pytest.raises(release.ReleaseError, match=_ERROR_PUBLISHED):
        release.read_published(file)


# --- the order of the tags -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("tag", "published"),
    [
        ("v0.2.7", [("v0.2.6", False)]),
        ("v0.2.7", [("v0.2.7-rc.3", True)]),
        ("v0.2.7-rc.1", [("v0.2.7-beta.5", True)]),
        ("v0.2.7-beta.10", [("v0.2.7-beta.9", True)]),
        ("v0.10.0", [("v0.9.9", False)]),
        ("v0.2.10", [("v0.2.9", False)]),
        ("v1.0.0", [("v0.99.99", False), ("v0.2.6", False)]),
        ("v0.2.8", [("v0.2.6", False), ("v0.2.5", False)]),  # v0.2.7 refused: not published
        # the tag's own release is published already (the phone path): left out
        ("v0.2.7", [("v0.2.7", False), ("v0.2.6", False)]),
        ("v0.2.7-beta.1", [("v0.2.7-beta.1", True), ("v0.2.6", False)]),
    ],
)
def test_a_tag_newer_than_every_published_release_passes(
    tag: str, published: list[tuple[str, bool]]
) -> None:
    release = _release_script()
    assert release.check_order(tag, _published(*published)) is None


@pytest.mark.parametrize(
    ("tag", "published", "newest"),
    [
        ("v0.2.5", [("v0.2.6", False)], "v0.2.6"),
        ("v0.2.5", [("v0.2.4", False), ("v0.2.6", False), ("v0.2.3", False)], "v0.2.6"),
        ("v0.2.7-rc.1", [("v0.2.7", False), ("v0.2.6", False)], "v0.2.7"),
        ("v0.2.7-beta.2", [("v0.2.7-rc.1", True)], "v0.2.7-rc.1"),
        ("v0.2.7-beta.1", [("v0.2.7-beta.2", True)], "v0.2.7-beta.2"),
        ("v0.2.7", [("v0.2.8-beta.1", True)], "v0.2.8-beta.1"),
        ("v0.9.9", [("v0.10.0", False)], "v0.10.0"),
        ("v0.2.9", [("v0.2.10", False)], "v0.2.10"),
        ("v0.2.7", [("v0.2.7", False), ("v0.2.8", False)], "v0.2.8"),
    ],
)
def test_a_tag_not_newer_than_a_published_release_is_refused(
    tag: str, published: list[tuple[str, bool]], newest: str
) -> None:
    """Negative: older, the same version at a lower stage (an rc after the release, a beta after
    a release candidate), numbers compared as numbers, the newest of several named."""
    release = _release_script()
    with pytest.raises(release.ReleaseError) as caught:
        release.check_order(tag, _published(*published))
    assert f"{tag} is not newer than {newest}, the newest published release" in str(caught.value)


def test_the_release_before_is_the_newest_published_regular_one() -> None:
    release = _release_script()
    published = _published(
        ("v0.2.7-beta.1", True),
        ("v0.2.6", False),
        ("v0.2.5", False),
        ("v0.2.8-rc.1", True),
        ("v0.2.10", False),
        ("v0.2.9", False),
    )
    assert release.release_before("v0.2.7", published) == "v0.2.6"
    assert release.release_before("v0.2.7-rc.1", published) == "v0.2.6"
    assert release.release_before("v0.2.9", published) == "v0.2.6"
    assert release.release_before("v0.2.11", published) == "v0.2.10"
    assert release.release_before("v0.2.6", published) == "v0.2.5"
    assert release.release_before("v0.2.5", published) is None
    assert release.release_before("v0.1.0", published) is None
    # a pre-release alone, a release newer than the tag alone: none before
    assert release.release_before("v0.3.0-beta.2", _published(("v0.3.0-beta.1", True))) is None
    assert release.release_before("v0.2.5", _published(("v0.2.6", False))) is None


# --- the changelog (pure: its text and the published releases, no git, no files) -------------


def test_unreleased_is_the_text_under_its_heading() -> None:
    release = _release_script()
    assert release.unreleased(_changelog()) == _UNRELEASED.strip()
    only = "# Changelog\n\n## [Unreleased]\n\n### Fixed\n\n- An item.\n"
    assert release.unreleased(only) == "### Fixed\n\n- An item."
    assert release.unreleased("## [Unreleased]\n\nA paragraph.\n\n## [0.1.0]\n\nOld.\n") == (
        "A paragraph."
    )


_BAD_CHANGELOGS = {
    "two headings": (
        _changelog() + "\n## [Unreleased]\n\n### Fixed\n\n- Again.\n",
        r"\[Unreleased\] must be one, and first",
    ),
    "after a released section": (
        "# Changelog\n\n## [0.2.6] — 2026-12-16\n\n### Fixed\n\n- Old.\n\n"
        "## [Unreleased]\n\n### Fixed\n\n- New.\n",
        r"\[Unreleased\] must be one, and first",
    ),
    "no heading": (
        "# Changelog\n\n## [0.2.6] — 2026-12-16\n\n### Fixed\n\n- Old.\n",
        r"\[Unreleased\]",
    ),
    "empty": (_changelog(""), r"\[Unreleased\] is empty: nothing to release"),
    "only blank lines": (
        "# Changelog\n\n## [Unreleased]\n\n\n   \n\n\n" + _FILED,
        r"\[Unreleased\] is empty: nothing to release",
    ),
    "only headings": (
        _changelog("### Changed\n\n### Fixed\n"),
        r"\[Unreleased\] is empty: nothing to release",
    ),
    "last section, nothing in it": (
        "# Changelog\n\n## [Unreleased]\n",
        r"\[Unreleased\] is empty: nothing to release",
    ),
}


@pytest.mark.parametrize(
    ("text", "match"), list(_BAD_CHANGELOGS.values()), ids=list(_BAD_CHANGELOGS)
)
def test_an_unreleased_section_that_cannot_be_released_is_refused(text: str, match: str) -> None:
    """Negative: the changelog's guards, on its text alone."""
    release = _release_script()
    with pytest.raises(release.ReleaseError, match=match):
        release.unreleased(text)
    with pytest.raises(release.ReleaseError, match=match):
        release.check_changelog(text, "v0.2.7", _published(*_REGULAR))


def test_the_changelog_passes_for_the_next_tag() -> None:
    release = _release_script()
    published = _published(*_REGULAR)
    assert release.check_changelog(_changelog(), "v0.2.7", published) == _UNRELEASED.strip()
    # a beta needs no section for a beta before it (W36-Q4 (a)): only the newest regular release
    beta = _published(("v0.2.7-beta.1", True), *_REGULAR)
    assert release.check_changelog(_changelog(), "v0.2.7-rc.1", beta) == _UNRELEASED.strip()
    # the first release: no release before, no section asked for
    assert release.check_changelog(_changelog(filed=""), "v0.1.0", []) == _UNRELEASED.strip()


def test_a_version_filed_before_cannot_be_released_again() -> None:
    """Negative: ``## [0.2.7]`` is there already, with or without a date after it."""
    release = _release_script()
    published = _published(*_REGULAR)
    for heading in ("## [0.2.7] — 2026-12-10", "## [0.2.7]"):
        text = _changelog(filed=f"{heading}\n\n### Fixed\n\n- Hm.\n\n{_FILED}")
        with pytest.raises(release.ReleaseError, match=r"already has \[0\.2\.7\]: filed before"):
            release.check_changelog(text, "v0.2.7", published)


def test_the_release_before_must_be_filed_first() -> None:
    """Negative: with no section for the release before — or an empty one — its notes would be
    repeated in the next release's; a beta before it, with no section, is not asked for."""
    release = _release_script()
    published = _published(*_REGULAR)
    missing = _changelog(filed="## [0.2.5] — 2026-12-16\n\n### Fixed\n\n- x.\n")
    empty = _changelog(filed="## [0.2.6] — 2026-12-16\n\n## [0.2.5] — 2026-12-16\n\n- x.\n")
    for text in (missing, empty):
        with pytest.raises(release.ReleaseError, match=r"no section \[0\.2\.6\]"):
            release.check_changelog(text, "v0.2.7", published)
    # the same when the tag is a pre-release: its release before is the regular v0.2.6
    with pytest.raises(release.ReleaseError, match=r"no section \[0\.2\.6\]"):
        release.check_changelog(missing, "v0.2.7-beta.1", published)
    # a published beta of 0.2.6 with no section is fine: the release before is the regular one
    ok = _published(("v0.2.6-beta.1", True), *_REGULAR)
    assert release.check_changelog(_changelog(), "v0.2.7", ok) == _UNRELEASED.strip()


# --- the notes: prepare, on a repository of its own ------------------------------------------


@needs_git
def test_a_release_takes_its_notes_from_unreleased(tmp_path: Path) -> None:
    """The notes are ``[Unreleased]``'s text, its wrapped lines joined, no heading repeating the
    version (the owner, 2026-12-14), ending with the link comparing the release with the newest
    published regular release; the title is "Smart Boiler v<version>"."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    done = release.prepare("v0.2.7", _published(*_REGULAR), repo)
    assert (done.tag, done.version, done.prerelease) == ("v0.2.7", "0.2.7", False)
    assert done.title == "Smart Boiler v0.2.7"
    assert done.notes.startswith("### Changed\n\n" + _INSTALLATION_FLAT + "\n\n### Fixed\n\n")
    assert _FIX in done.notes
    assert "an old fix" not in done.notes  # a filed section is not the notes
    assert "pre-release" not in done.notes
    assert "Unreleased" not in done.notes
    assert done.notes.rstrip().endswith(
        f"**Full Changelog**: {release.REPOSITORY}/compare/v0.2.6...v0.2.7"
    )
    assert done.notes.endswith("\n")
    assert "\n\n**Full Changelog**" in done.notes  # a blank line before it, as every block


@needs_git
def test_a_beta_and_a_release_candidate_are_pre_releases_with_the_same_notes(
    tmp_path: Path,
) -> None:
    """W36-Q4 (a): a beta's and a release candidate's notes are ``[Unreleased]`` too, opened by
    the pre-release sentence; their release before is the newest regular release, whatever
    pre-releases were published between, and nothing of theirs has to be filed."""
    release = _release_script()
    repo = _make_repo(tmp_path, tag="v0.2.7-beta.2")
    _git(repo, "tag", "v0.2.7-rc.1")
    published = _published(("v0.2.7-beta.1", True), *_REGULAR)
    beta = release.prepare("v0.2.7-beta.2", published, repo)
    assert (beta.version, beta.prerelease) == ("0.2.7-beta.2", True)
    assert beta.title == "Smart Boiler v0.2.7-beta.2"
    assert beta.notes.startswith("A pre-release, for testing.")
    assert "pre-release switch" in beta.notes
    assert "/blob/v0.2.7-beta.2/docs/en/user-guide/user-guide.md#2-installation" in beta.notes
    first_block, _, rest = beta.notes.partition("\n\n")
    assert "\n" not in first_block
    assert rest.startswith("### Changed\n\n" + _INSTALLATION_FLAT)
    assert beta.notes.rstrip().endswith(
        f"**Full Changelog**: {release.REPOSITORY}/compare/v0.2.6...v0.2.7-beta.2"
    )
    rc = release.prepare(
        "v0.2.7-rc.1", [*published, release.Published("v0.2.7-beta.2", True)], repo
    )
    assert (rc.prerelease, rc.title) == (True, "Smart Boiler v0.2.7-rc.1")
    assert rc.notes.startswith("A pre-release, for testing.")
    assert _INSTALLATION_FLAT in rc.notes
    assert rc.notes.rstrip().endswith("/compare/v0.2.6...v0.2.7-rc.1")


@needs_git
def test_the_first_release_has_no_link_and_needs_no_section_before_it(tmp_path: Path) -> None:
    """With no published regular release there is none to compare with and none to have filed."""
    release = _release_script()
    repo = _make_repo(tmp_path, changelog=_changelog(filed=""), tag="v0.3.0-beta.2")
    done = release.prepare("v0.3.0-beta.2", _published(("v0.3.0-beta.1", True)), repo)
    assert "Full Changelog" not in done.notes
    assert _INSTALLATION_FLAT in done.notes


@needs_git
def test_a_release_refused_leaves_no_trace_in_the_next_one(tmp_path: Path) -> None:
    """The deadlock case: v0.2.6 is the newest published release; v0.2.7 was pushed and refused
    (or left a draft), so it is not published and blocks nothing; v0.2.8 passes, and its release
    before is v0.2.6 — the link says so."""
    release = _release_script()
    repo = _make_repo(tmp_path, tag="v0.2.8")
    published = _published(*_REGULAR)  # no v0.2.7: a draft and a refusal are not in the file
    done = release.prepare("v0.2.8", published, repo)
    assert done.notes.rstrip().endswith(
        f"**Full Changelog**: {release.REPOSITORY}/compare/v0.2.6...v0.2.8"
    )


@needs_git
def test_the_tags_own_release_published_before_the_run_is_left_out(tmp_path: Path) -> None:
    """The phone path publishes the release (with the notes and the zip Claude gives) before the
    run: it is in the list, and the tag is not refused as older than itself; the link still
    compares with the regular release before it."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    done = release.prepare("v0.2.7", _published(("v0.2.7", False), *_REGULAR), repo)
    assert done.notes.rstrip().endswith("/compare/v0.2.6...v0.2.7")
    repo = _make_repo(tmp_path, tag="v0.2.7-beta.1", name="beta")
    done = release.prepare("v0.2.7-beta.1", _published(("v0.2.7-beta.1", True), *_REGULAR), repo)
    assert done.prerelease is True
    assert done.notes.rstrip().endswith("/compare/v0.2.6...v0.2.7-beta.1")


@needs_git
def test_the_files_come_from_the_ref_not_the_working_folder(tmp_path: Path) -> None:
    """The changelog and the manifest are read from the ref's tree: a changelog edited or a
    manifest changed after the tag, uncommitted or committed, changes nothing; ``--ref`` names a
    commit (a tag is not needed) and its own changelog counts."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    (repo / "CHANGELOG.md").write_text(_changelog("", _FILED), encoding="utf-8")  # emptied now
    done = release.prepare("v0.2.7", _published(*_REGULAR), repo)
    assert _INSTALLATION_FLAT in done.notes
    (repo / "CHANGELOG.md").write_text(
        _changelog("### Fixed\n\n- **Later**: a later change.\n"), encoding="utf-8"
    )
    _git(repo, "commit", "-q", "-a", "-m", "a later change")
    later = _git(repo, "rev-parse", "HEAD")
    tagged = release.prepare("v0.2.7", _published(*_REGULAR), repo)
    assert "Later" not in tagged.notes
    from_commit = release.prepare("v0.2.7", _published(*_REGULAR), repo, ref=later)
    assert "- **Later**: a later change." in from_commit.notes
    assert _INSTALLATION_FLAT not in from_commit.notes
    # a tag that was never made is no obstacle where the ref is given
    new = release.prepare("v0.2.9", _published(*_REGULAR), repo, ref=later)
    assert new.title == "Smart Boiler v0.2.9"


@needs_git
def test_a_manifest_in_the_working_folder_does_not_stand_for_the_trees(tmp_path: Path) -> None:
    """Negative: the tag's tree has no manifest; a good one beside it, untracked, is not read."""
    release = _release_script()
    repo = _make_repo(tmp_path, manifest=None)
    component = repo / "custom_components/vtherm_smart_boiler"
    (component / "manifest.json").write_text('{"version": "0.0.0"}', encoding="utf-8")
    with pytest.raises(release.ReleaseError, match=r"manifest\.json"):
        release.prepare("v0.2.7", _published(*_REGULAR), repo)


@needs_git
def test_git_that_cannot_read_a_folder_is_an_error_not_silence(tmp_path: Path) -> None:
    """Negative: no repository here — the run refuses; it never carries on with nothing read."""
    release = _release_script()
    (tmp_path / "plain").mkdir()
    with pytest.raises(release.ReleaseError, match="git cannot read it here"):
        release.prepare("v0.2.7", _published(*_REGULAR), tmp_path / "plain")


@needs_git
def test_a_ref_that_looks_like_an_option_is_refused(tmp_path: Path) -> None:
    """Negative: ``--ref -x`` is a ref git cannot read, never an option passed to git."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    for ref in ("-x", "--output=elsewhere", "--help"):
        with pytest.raises(release.ReleaseError, match="git cannot read it here"):
            release.prepare("v0.2.7", _published(*_REGULAR), repo, ref=ref)
        with pytest.raises(release.ReleaseError, match="git cannot read it here"):
            release.package(repo, ref, tmp_path / "x.zip", "0.2.7")
    assert not (repo / "elsewhere").exists()
    assert not (tmp_path / "x.zip").exists()


# --- what is refused, through the functions and through main ------------------------------------


def _refusal(**case: Any) -> dict[str, Any]:
    case.setdefault("tag", "v0.2.7")
    case.setdefault("published", _PUBLISHED_TEXT)
    case.setdefault("repo", {})
    case.setdefault("ref", None)
    return case


_MANIFESTS = {
    "missing": None,
    "not JSON": "{not json",
    "empty": "",
    "a list": "[]",
    "a string": '"0.0.0"',
    "no version": '{"domain": "vtherm_smart_boiler"}',
    "version null": '{"version": null}',
    "version a number": '{"version": 7}',
    "version a list": '{"version": ["0.0.0"]}',
}
_REFUSALS: dict[str, dict[str, Any]] = {
    **{
        f"tag {tag!r}": _refusal(tag=tag, match=r"a release tag is v<MAJOR\.MINOR\.PATCH>")
        for tag in (
            "0.2.7",
            "v0.2.7b1",
            "v0.2.7-alpha.1",
            "v0.2.7-beta",
            "v0.2.7-beta.1x",
            "v0.02.7",
            "v0.2.7-beta.01",
            "",
        )
    },
    "no --published": _refusal(published="@none", match=_ERROR_PUBLISHED),
    "--published absent": _refusal(published="@absent", match=_ERROR_PUBLISHED),
    "--published a folder": _refusal(published="@folder", match=_ERROR_PUBLISHED),
    **{
        f"published: {name}": _refusal(published=text, match=_ERROR_PUBLISHED)
        for name, text in _BAD_PUBLISHED.items()
    },
    "older than the newest published": _refusal(
        tag="v0.2.5", match=r"v0\.2\.5 is not newer than v0\.2\.6, the newest published release"
    ),
    "the release candidate after its release": _refusal(
        tag="v0.2.7-rc.1",
        published="v0.2.7 false\nv0.2.6 false\n",
        match=r"v0\.2\.7-rc\.1 is not newer than v0\.2\.7",
    ),
    "older than a published pre-release": _refusal(
        published="v0.2.8-beta.1 true\nv0.2.6 false\n",
        match=r"v0\.2\.7 is not newer than v0\.2\.8-beta\.1",
    ),
    "the tag missing locally": _refusal(
        repo={"tag": None}, match=r"v0\.2\.7: git cannot read it here"
    ),
    "a commit git does not know": _refusal(ref="0" * 40, match="git cannot read it here"),
    "a ref that is no name": _refusal(ref="no-such-branch", match="git cannot read it here"),
    **{
        f"changelog: {name}": _refusal(repo={"changelog": text}, match=match)
        for name, (text, match) in _BAD_CHANGELOGS.items()
    },
    "the version filed before": _refusal(
        repo={"changelog": _changelog(filed="## [0.2.7] — 2026-12-10\n\n### Fixed\n\n- x.\n")},
        match=r"CHANGELOG\.md already has \[0\.2\.7\]: filed before",
    ),
    "the release before not filed": _refusal(
        repo={"changelog": _changelog(filed="## [0.2.5] — 2026-12-16\n\n### Fixed\n\n- x.\n")},
        match=r"CHANGELOG\.md has no section \[0\.2\.6\]: file 0\.2\.6's bookkeeping first",
    ),
    "the release before empty": _refusal(
        repo={"changelog": _changelog(filed="## [0.2.6] — 2026-12-16\n\n## [0.2.5]\n\n- x.\n")},
        match=r"has no section \[0\.2\.6\]",
    ),
    **{
        f"manifest {name}": _refusal(repo={"manifest": text}, match=r"manifest\.json")
        for name, text in _MANIFESTS.items()
    },
}


def _published_file(tmp_path: Path, spec: str) -> Path | None:
    """``@none``: no file named; ``@absent``: a name with no file; ``@folder``: a folder; else
    the text of the file."""
    path = tmp_path / "published.txt"
    if spec == "@none":
        return None
    if spec == "@folder":
        path.mkdir()
    elif spec != "@absent":
        path.write_text(spec, encoding="utf-8")
    return path


def _argv(tmp_path: Path, tag: str, published: Path | None, *extra: str) -> list[str]:
    argv = [tag]
    if published is not None:
        argv += ["--published", str(published)]
    argv += ["--notes", str(tmp_path / "notes.md"), "--package", str(tmp_path / "p.zip")]
    return [*argv, *extra]


def _repo_for(tmp_path: Path, case: dict[str, Any]) -> Path:
    kwargs = dict(case["repo"])
    kwargs.setdefault("tag", case["tag"] or None)
    return _make_repo(tmp_path, **kwargs)


@needs_git
@pytest.mark.parametrize("case", list(_REFUSALS.values()), ids=list(_REFUSALS))
def test_a_tag_that_cannot_be_released_raises_the_error_it_names(
    tmp_path: Path, case: dict[str, Any]
) -> None:
    """Negative: each guard of the script, called as the workflow's run does."""
    release = _release_script()
    repo = _repo_for(tmp_path, case)
    path = _published_file(tmp_path, case["published"])

    def check() -> None:
        release.prepare(case["tag"], release.read_published(path), repo, ref=case["ref"])

    with pytest.raises(release.ReleaseError, match=case["match"]):
        check()


@needs_git
@pytest.mark.parametrize("case", list(_REFUSALS.values()), ids=list(_REFUSALS))
def test_a_refused_tag_stops_the_run_with_an_error_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], case: dict[str, Any]
) -> None:
    """Negative, at the workflow's level: ``main`` returns 1 and prints ``::error::`` with the
    reason; no notes, no zip, no outputs — nothing is drafted — and the repository is untouched."""
    release = _release_script()
    repo = _repo_for(tmp_path, case)
    extra = ["--output", str(tmp_path / "outputs")]
    if case["ref"]:
        extra += ["--ref", case["ref"]]
    argv = _argv(tmp_path, case["tag"], _published_file(tmp_path, case["published"]), *extra)
    assert release.main(argv, root=repo) == 1
    out = capsys.readouterr().out
    assert "::error::" in out
    assert re.search(case["match"], out), out
    assert not (tmp_path / "notes.md").exists()
    assert not (tmp_path / "p.zip").exists()
    assert not (tmp_path / "outputs").exists()
    assert _git(repo, "status", "--porcelain") == ""


# --- the zip: the ref's tree, the tag's version in its manifest ---------------------------------

_COMPONENT = "custom_components/vtherm_smart_boiler"
_COMPONENT_FILES = [
    "LICENSE",
    "__init__.py",
    "brand/icon.png",
    "manifest.json",
    "translations/en.json",
]


@needs_git
@pytest.mark.parametrize("version", ["0.2.7", "0.2.7-beta.1"])
def test_the_zip_holds_the_trees_files_at_its_top_with_the_tags_version(
    tmp_path: Path, version: str
) -> None:
    """The integration's folder at the ref, its files at the zip's top (a manual installation
    or HACS's extract goes into ``custom_components/vtherm_smart_boiler/``), names sorted; the
    manifest is the tree's JSON with only ``version`` set — keys in their order, two-space indent,
    a final newline — and nothing outside the plugin's folder comes along."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    target = tmp_path / "out.zip"
    names = release.package(repo, "v0.2.7", target, version)
    assert names == sorted(_COMPONENT_FILES)
    entries = _zip_entries(target)
    assert list(entries) == names
    for name in names:
        if name != "manifest.json":
            assert entries[name] == (repo / _COMPONENT / name).read_bytes(), name
    assert entries["manifest.json"] == _manifest_text(version)
    parsed = json.loads(entries["manifest.json"])
    assert list(parsed) == list(_MANIFEST_AT_TAG)
    assert parsed == {**_MANIFEST_AT_TAG, "version": version}
    assert "—" in entries["manifest.json"].decode("utf-8")  # not escaped
    # the working folder is as it was: the placeholder stays, nothing was written there
    assert json.loads((repo / _COMPONENT / "manifest.json").read_text())["version"] == "0.0.0"
    assert _git(repo, "status", "--porcelain") == ""


@needs_git
def test_the_zip_is_the_tag_s_tree_not_the_working_folder(tmp_path: Path) -> None:
    """Negative: files changed, added or left behind in the working folder — a tracked file
    edited, an untracked one, compiled Python, a manifest with another name and version — and a
    commit made after the tag do not reach the zip, which equals the tag's tree."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    component = repo / _COMPONENT
    originals = {name: (component / name).read_bytes() for name in _COMPONENT_FILES}
    (component / "translations/en.json").write_text('{"title": "Later"}\n', encoding="utf-8")
    _git(repo, "commit", "-q", "-a", "-m", "after the tag")
    (component / "__init__.py").write_text("VALUE = 2\n", encoding="utf-8")
    (component / "manifest.json").write_text(
        json.dumps({**_MANIFEST_AT_TAG, "name": "Changed", "version": "9.9.9"}), encoding="utf-8"
    )
    (component / "extra.py").write_text("EXTRA = 1\n", encoding="utf-8")
    (component / "__pycache__").mkdir()
    (component / "__pycache__/extra.cpython-312.pyc").write_bytes(b"pyc")
    working = (component / "manifest.json").read_bytes()
    target = tmp_path / "out.zip"
    names = release.package(repo, "v0.2.7", target, "0.2.7")
    assert names == sorted(_COMPONENT_FILES)
    entries = _zip_entries(target)
    for name in _COMPONENT_FILES:
        if name != "manifest.json":
            assert entries[name] == originals[name], name
    assert json.loads(entries["manifest.json"]) == {**_MANIFEST_AT_TAG, "version": "0.2.7"}
    assert (component / "manifest.json").read_bytes() == working  # not rewritten
    release.verify_package(repo, "v0.2.7", target, "0.2.7")


@needs_git
def test_compiled_python_in_the_tree_is_not_zipped(tmp_path: Path) -> None:
    """A ``__pycache__`` or a ``.pyc`` that somehow entered the tree never goes into the zip."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    component = repo / _COMPONENT
    (component / "__pycache__").mkdir()
    (component / "__pycache__/x.cpython-312.pyc").write_bytes(b"pyc")
    (component / "compiled.pyc").write_bytes(b"pyc")
    _git(repo, "add", "-f", "-A")
    _git(repo, "commit", "-q", "-m", "compiled files")
    _git(repo, "tag", "v0.2.8")
    names = release.package(repo, "v0.2.8", tmp_path / "out.zip", "0.2.8")
    assert names == sorted(_COMPONENT_FILES)
    assert list(_zip_entries(tmp_path / "out.zip")) == names


@needs_git
def test_a_link_in_the_tree_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Negative: a tree entry that is no regular file (a link) would be written as what it points
    to, or as its text — the package refuses, and ``main`` leaves no zip."""
    release = _release_script()
    repo = _make_repo(tmp_path, links={"alias.py": "__init__.py"})
    with pytest.raises(release.ReleaseError, match="not a regular file in the tree"):
        release.package(repo, "v0.2.7", tmp_path / "out.zip", "0.2.7")
    published = _published_file(tmp_path, _PUBLISHED_TEXT)
    assert release.main(_argv(tmp_path, "v0.2.7", published), root=repo) == 1
    out = capsys.readouterr().out
    assert "::error::" in out
    assert "not a regular file in the tree" in out
    assert not (tmp_path / "p.zip").exists()
    assert not (tmp_path / "notes.md").exists()


@needs_git
def test_a_submodule_in_the_tree_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative: a gitlink (mode 160000) under the plugin's folder is no file to put in a zip —
    the package refuses, and ``main`` leaves no zip and no notes."""
    release = _release_script()
    repo = _make_repo(tmp_path, tag=None)
    _git(repo, "update-index", "--add", "--cacheinfo", f"160000,{'ab' * 20},{_COMPONENT}/sub")
    _git(repo, "commit", "-q", "-m", "a submodule")
    _git(repo, "tag", "v0.2.7")
    with pytest.raises(release.ReleaseError, match="not a regular file in the tree"):
        release.package(repo, "v0.2.7", tmp_path / "out.zip", "0.2.7")
    assert not (tmp_path / "out.zip").exists()
    published = _published_file(tmp_path, _PUBLISHED_TEXT)
    assert release.main(_argv(tmp_path, "v0.2.7", published), root=repo) == 1
    out = capsys.readouterr().out
    assert "::error::" in out
    assert "not a regular file in the tree" in out
    assert not (tmp_path / "p.zip").exists()
    assert not (tmp_path / "notes.md").exists()


@needs_git
def test_awkward_names_and_modes_are_zipped_as_they_are(tmp_path: Path) -> None:
    """A name with a space and non-ASCII letters, a file with the executable bit: each goes in
    with its exact name and bytes, and the zip verifies against the tree."""
    release = _release_script()
    repo = _make_repo(tmp_path, tag=None)
    component = repo / _COMPONENT
    (component / "sub dir").mkdir()
    (component / "sub dir/zażółć.py").write_bytes("NAME = 'zażółć'\n".encode())
    (component / "run.sh").write_bytes(b"#!/bin/sh\nexit 0\n")
    (component / "run.sh").chmod(0o755)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "awkward names")
    _git(repo, "tag", "v0.2.8")
    assert _git(repo, "ls-files", "-s", f"{_COMPONENT}/run.sh").startswith("100755")
    target = tmp_path / "out.zip"
    names = release.package(repo, "v0.2.8", target, "0.2.8")
    assert names == sorted([*_COMPONENT_FILES, "sub dir/zażółć.py", "run.sh"])
    entries = _zip_entries(target)
    assert list(entries) == names
    assert entries["sub dir/zażółć.py"] == "NAME = 'zażółć'\n".encode()
    assert entries["run.sh"] == b"#!/bin/sh\nexit 0\n"
    assert release.verify_package(repo, "v0.2.8", target, "0.2.8") is None


@needs_git
def test_the_repositorys_own_tree_is_zipped_as_committed(tmp_path: Path) -> None:
    """The real tree at HEAD: the zip's names are the files ``git ls-tree`` lists under the
    plugin's folder (read here, apart from the script), none compiled; every file's bytes are the
    blob's but the manifest's, which is the tree's JSON with only ``version`` set."""
    release = _release_script()
    prefix = f"{_COMPONENT}/"

    def git_out(*args: str) -> bytes:
        done = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, timeout=120, check=False
        )
        if done.returncode != 0:
            pytest.skip("the repository is not a git checkout with a commit")
        return done.stdout

    listed = git_out("ls-tree", "-r", "-z", "--name-only", "HEAD", "--", prefix)
    paths = sorted(p.decode() for p in listed.split(b"\0") if p)
    assert paths, "the plugin's folder is not in HEAD"
    expected = [p[len(prefix) :] for p in paths]
    assert not [n for n in expected if "__pycache__" in n or n.endswith(".pyc")]
    target = tmp_path / "own.zip"
    names = release.package(ROOT, "HEAD", target, "0.2.7")
    assert names == sorted(expected)
    entries = _zip_entries(target)
    assert list(entries) == names
    for path in paths:
        name = path[len(prefix) :]
        blob = git_out("cat-file", "blob", f"HEAD:{path}")
        if name == "manifest.json":
            tree = json.loads(blob)
            written = json.loads(entries[name])
            assert written == {**tree, "version": "0.2.7"}
            assert list(written) == list(tree)
        else:
            assert entries[name] == blob, name
    assert release.verify_package(ROOT, "HEAD", target, "0.2.7") is None


@needs_git
def test_a_zip_equal_to_the_tree_is_verified(tmp_path: Path) -> None:
    release = _release_script()
    repo = _make_repo(tmp_path)
    release.package(repo, "v0.2.7", tmp_path / "out.zip", "0.2.7")
    assert release.verify_package(repo, "v0.2.7", tmp_path / "out.zip", "0.2.7") is None


def _reversed_manifest(entries: dict[str, bytes]) -> dict[str, bytes]:
    parsed = json.loads(entries["manifest.json"])
    text = json.dumps(dict(reversed(list(parsed.items()))), indent=2, ensure_ascii=False) + "\n"
    return {**entries, "manifest.json": text.encode()}


_CRAFTED: dict[str, tuple[Any, str, tuple[str, ...]]] = {
    "a wrong version": (
        lambda e: {**e, "manifest.json": _manifest_text("0.2.8")},
        r"the zip's manifest says .*0\.2\.8",
        (),
    ),
    "the placeholder left in": (
        lambda e: {**e, "manifest.json": _manifest_text("0.0.0")},
        r"the zip's manifest says .*0\.0\.0",
        (),
    ),
    "another key's value": (
        lambda e: {
            **e,
            "manifest.json": _manifest_text("0.2.7", {**_MANIFEST_AT_TAG, "name": "Other"}),
        },
        r"(?i)manifest",
        (),
    ),
    "a key more": (
        lambda e: {
            **e,
            "manifest.json": _manifest_text("0.2.7", {**_MANIFEST_AT_TAG, "extra": True}),
        },
        r"(?i)manifest",
        (),
    ),
    "a key fewer": (
        lambda e: {
            **e,
            "manifest.json": _manifest_text(
                "0.2.7", {k: v for k, v in _MANIFEST_AT_TAG.items() if k != "codeowners"}
            ),
        },
        r"(?i)manifest",
        (),
    ),
    "the keys in another order": (_reversed_manifest, r"(?i)manifest", ()),
    "a manifest that is no JSON": (
        lambda e: {**e, "manifest.json": b"{not json"},
        r"(?i)manifest",
        (),
    ),
    "a file missing": (
        lambda e: {k: v for k, v in e.items() if k != "__init__.py"},
        r"the zip differs from v0\.2\.7's tree",
        ("__init__.py",),
    ),
    "a file more": (
        lambda e: {**e, "extra.py": b"x"},
        r"the zip differs from v0\.2\.7's tree",
        ("extra.py",),
    ),
    "a file whose bytes differ": (
        lambda e: {**e, "brand/icon.png": b"changed"},
        r"the zip differs from v0\.2\.7's tree",
        ("brand/icon.png",),
    ),
    "compiled Python": (
        lambda e: {**e, "__pycache__/x.cpython-312.pyc": b"pyc"},
        r"the zip differs from v0\.2\.7's tree",
        ("__pycache__/x.cpython-312.pyc",),
    ),
    "a .pyc at the top": (
        lambda e: {**e, "compiled.pyc": b"pyc"},
        r"the zip differs from v0\.2\.7's tree",
        ("compiled.pyc",),
    ),
    "a copy under the plugin's folder": (
        lambda e: {**e, f"{_COMPONENT}/__init__.py": e["__init__.py"]},
        r"the zip differs from v0\.2\.7's tree",
        (f"{_COMPONENT}/__init__.py",),
    ),
    "several differences, all named": (
        lambda e: {**{k: v for k, v in e.items() if k != "__init__.py"}, "LICENSE": b"other"},
        r"the zip differs from v0\.2\.7's tree",
        ("__init__.py", "LICENSE"),
    ),
}


@needs_git
@pytest.mark.parametrize("case", list(_CRAFTED.values()), ids=list(_CRAFTED))
def test_a_zip_that_differs_from_the_tree_is_refused_naming_what_differs(
    tmp_path: Path, case: tuple[Any, str, tuple[str, ...]]
) -> None:
    """Negative: ``verify_package`` reopens the zip; a wrong version, any other change to the
    manifest, a file missing, extra, changed or compiled is found, each file named."""
    mutate, match, named = case
    release = _release_script()
    repo = _make_repo(tmp_path)
    good = tmp_path / "good.zip"
    release.package(repo, "v0.2.7", good, "0.2.7")
    bad = tmp_path / "bad.zip"
    _write_zip(bad, mutate(_zip_entries(good)))
    with pytest.raises(release.ReleaseError, match=match) as caught:
        release.verify_package(repo, "v0.2.7", bad, "0.2.7")
    for name in named:
        assert name in str(caught.value), name


@needs_git
def test_a_zip_that_is_missing_or_no_zip_is_refused(tmp_path: Path) -> None:
    """Negative: nothing to reopen, or something that is no archive."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    with pytest.raises(release.ReleaseError, match="the zip cannot be read"):
        release.verify_package(repo, "v0.2.7", tmp_path / "absent.zip", "0.2.7")
    (tmp_path / "junk.zip").write_bytes(b"not a zip at all")
    with pytest.raises(release.ReleaseError, match="the zip cannot be read"):
        release.verify_package(repo, "v0.2.7", tmp_path / "junk.zip", "0.2.7")


# --- main -----------------------------------------------------------------------------------


@needs_git
def test_main_writes_the_notes_the_zip_and_the_outputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The workflow reads the title and whether it is a pre-release from the step's outputs
    (appended to the file ``--output`` names), drafts with the notes and the zip."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    published = _published_file(tmp_path, _PUBLISHED_TEXT)
    outputs = tmp_path / "outputs"
    outputs.write_text("earlier=1\n", encoding="utf-8")
    argv = _argv(tmp_path, "v0.2.7", published, "--output", str(outputs))
    assert release.main(argv, root=repo) == 0
    assert outputs.read_text(encoding="utf-8").splitlines() == [
        "earlier=1",
        "title=Smart Boiler v0.2.7",
        "prerelease=false",
    ]
    notes = (tmp_path / "notes.md").read_text(encoding="utf-8")
    assert notes == release.prepare("v0.2.7", _published(*_REGULAR), repo).notes
    entries = _zip_entries(tmp_path / "p.zip")
    assert json.loads(entries["manifest.json"])["version"] == "0.2.7"
    assert sorted(entries) == sorted(_COMPONENT_FILES)
    assert "::error::" not in capsys.readouterr().out
    assert _git(repo, "status", "--porcelain") == ""


@needs_git
def test_main_prints_the_outputs_without_an_output_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    release = _release_script()
    repo = _make_repo(tmp_path, tag="v0.2.7-rc.1")
    published = _published_file(tmp_path, "v0.2.6 false\nv0.2.5 false\nv0.2.7-beta.1 true\n")
    assert release.main(_argv(tmp_path, "v0.2.7-rc.1", published), root=repo) == 0
    assert capsys.readouterr().out == "title=Smart Boiler v0.2.7-rc.1\nprerelease=true\n"
    assert (tmp_path / "notes.md").read_text(encoding="utf-8").startswith("A pre-release")
    version = json.loads(_zip_entries(tmp_path / "p.zip")["manifest.json"])["version"]
    assert version == "0.2.7-rc.1"


@needs_git
def test_main_builds_a_release_from_a_commit_with_no_tag(tmp_path: Path) -> None:
    """``--ref``: the release shown to the owner before the tag is pushed, from main's commit."""
    release = _release_script()
    repo = _make_repo(tmp_path, tag=None)
    sha = _git(repo, "rev-parse", "HEAD")
    published = _published_file(tmp_path, _PUBLISHED_TEXT)
    assert release.main(_argv(tmp_path, "v0.2.7", published, "--ref", sha), root=repo) == 0
    assert json.loads(_zip_entries(tmp_path / "p.zip")["manifest.json"])["version"] == "0.2.7"
    assert _INSTALLATION_FLAT in (tmp_path / "notes.md").read_text(encoding="utf-8")


@needs_git
def test_a_zip_that_fails_its_check_is_deleted_and_nothing_is_drafted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Negative: ``main`` checks the zip it wrote against the tree; a mismatch leaves no zip, no
    notes and no outputs, and the run stops with an error."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    real = release.package

    def tampered(root: Path, ref: str, target: Path, version: str) -> list[str]:
        names: list[str] = real(root, ref, target, version)
        with zipfile.ZipFile(target, "a") as archive:
            archive.writestr("extra.py", "EXTRA = 1\n")
        return names

    monkeypatch.setattr(release, "package", tampered)
    published = _published_file(tmp_path, _PUBLISHED_TEXT)
    argv = _argv(tmp_path, "v0.2.7", published, "--output", str(tmp_path / "outputs"))
    assert release.main(argv, root=repo) == 1
    out = capsys.readouterr().out
    assert "::error::" in out
    assert "extra.py" in out
    assert not (tmp_path / "p.zip").exists()
    assert not (tmp_path / "notes.md").exists()
    assert not (tmp_path / "outputs").exists()


@needs_git
@pytest.mark.parametrize(
    "name",
    [
        "older than the newest published",
        "no --published",
        "published: nothing at all",
        "manifest missing",
        "manifest version a number",
        "the tag missing locally",
    ],
)
def test_a_refusal_removes_the_notes_and_the_zip_an_earlier_run_left(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    """Negative: a refused run leaves nothing at the paths it was given, not even what an earlier
    run wrote there — the step that drafts must never find notes or a zip of another tag."""
    release = _release_script()
    case = _REFUSALS[name]
    repo = _repo_for(tmp_path, case)
    (tmp_path / "notes.md").write_text("notes of an earlier run\n", encoding="utf-8")
    (tmp_path / "p.zip").write_bytes(b"a zip of an earlier run")
    argv = _argv(tmp_path, case["tag"], _published_file(tmp_path, case["published"]))
    assert release.main(argv, root=repo) == 1
    assert "::error::" in capsys.readouterr().out
    assert not (tmp_path / "notes.md").exists()
    assert not (tmp_path / "p.zip").exists()


@needs_git
@pytest.mark.parametrize(
    ("unreleased", "absent"),
    [
        (f"### Changed\n\n### Fixed\n\n{_FIX}\n", "### Changed"),
        (f"### Changed\n\n\n### Added\n\n### Fixed\n\n{_FIX}\n", "### Added"),
        (f"### Fixed\n\n{_FIX}\n\n### Added\n", "### Added"),
    ],
    ids=["empty first", "two empty before", "empty last"],
)
def test_a_heading_with_no_item_is_left_out_of_the_notes(
    tmp_path: Path, unreleased: str, absent: str
) -> None:
    release = _release_script()
    repo = _make_repo(tmp_path, changelog=_changelog(unreleased))
    notes = release.prepare("v0.2.7", _published(*_REGULAR), repo).notes
    assert absent not in notes
    assert "### Fixed" in notes
    assert _FIX in notes
    assert notes.startswith("### Fixed\n\n" + _FIX)


@needs_git
def test_a_package_path_that_is_a_folder_stops_the_run_with_an_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative: ``--package`` naming a folder — return 1 and ``::error::``, no traceback, no
    notes (the zip cannot be written, so nothing may be drafted)."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    (tmp_path / "p.zip").mkdir()
    published = _published_file(tmp_path, _PUBLISHED_TEXT)
    assert release.main(_argv(tmp_path, "v0.2.7", published), root=repo) == 1
    out = capsys.readouterr().out
    assert "::error::" in out
    assert "Traceback" not in out
    assert not (tmp_path / "notes.md").exists()


def _patched(path: Path, mutate: Any) -> None:
    data = bytearray(path.read_bytes())
    mutate(data)
    path.write_bytes(bytes(data))


def _unsupported_method(data: bytearray) -> None:
    """Set every member's compression method to an id no reader knows, in both headers."""
    for signature, offset in ((b"PK\x03\x04", 8), (b"PK\x01\x02", 10)):
        at = data.find(signature)
        while at != -1:
            data[at + offset : at + offset + 2] = b"\x63\x00"
            at = data.find(signature, at + 4)


def _corrupt_deflate(data: bytearray) -> None:
    """Spoil the first compressed byte of the first member: an invalid deflate block."""
    name_length = int.from_bytes(data[26:28], "little")
    extra_length = int.from_bytes(data[28:30], "little")
    start = 30 + name_length + extra_length
    data[start : start + 4] = b"\xff\xff\xff\xff"


def _flip_a_stored_byte(data: bytearray) -> None:
    """Change a stored member's text, its checksum left as it was."""
    at = data.find(b"VALUE = 1")
    data[at : at + 9] = b"VALUE = 2"


@needs_git
@pytest.mark.parametrize("damage", ["method", "deflate", "crc"])
def test_a_zip_whose_member_cannot_be_read_back_is_refused(tmp_path: Path, damage: str) -> None:
    """Negative: a member with an unknown compression method, an invalid deflate stream or a bad
    checksum is a ``ReleaseError`` — never a raw exception out of the zip library."""
    release = _release_script()
    repo = _make_repo(tmp_path)
    bad = tmp_path / "bad.zip"
    if damage == "crc":
        with zipfile.ZipFile(bad, "w", zipfile.ZIP_STORED) as archive:
            for name, data in _zip_entries_of_tree(release, repo, tmp_path).items():
                archive.writestr(name, data)
        _patched(bad, _flip_a_stored_byte)
    else:
        release.package(repo, "v0.2.7", bad, "0.2.7")
        _patched(bad, _unsupported_method if damage == "method" else _corrupt_deflate)
    with pytest.raises(release.ReleaseError, match="the zip cannot be read"):
        release.verify_package(repo, "v0.2.7", bad, "0.2.7")


def _zip_entries_of_tree(release: Any, repo: Path, tmp_path: Path) -> dict[str, bytes]:
    release.package(repo, "v0.2.7", tmp_path / "good.zip", "0.2.7")
    return _zip_entries(tmp_path / "good.zip")


# --- the bookkeeping: ``--file <tag> --date <date>`` ----------------------------------------

_INSTALL_ITEM = (
    "- **Installation**: Home Assistant now installs the zip.\n  Before, the tag's files."
)
_PAGES_ITEM = "- **Pages**: a second item right below the first."
_FIX_ITEM = "- **Fix**: a fix at the tag."
_LATE_ITEM = "- **Late**: added after the tag.\n  With a wrapped line."
_DIAG_ITEM = "- **Attribute**: a new one, added after the tag."
_AT_TAG = f"### Changed\n\n{_INSTALL_ITEM}\n{_PAGES_ITEM}\n\n### Fixed\n\n{_FIX_ITEM}\n"
_NOW = f"{_AT_TAG}{_LATE_ITEM}\n\n### Diagnostics\n\n{_DIAG_ITEM}\n"


def _parse_changelog(text: str) -> dict[str, dict[str, list[str]]]:
    """Section heading → ``###`` heading → items (an item: its lines, joined with newlines)."""
    sections: dict[str, dict[str, list[str]]] = {}
    headings: dict[str, list[str]] = {}
    items: list[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            headings = sections.setdefault(line, {})
        elif line.startswith("### "):
            items = headings.setdefault(line, [])
        elif line.startswith("- "):
            items.append(line)
        elif line.startswith("  ") and items:
            items[-1] += "\n" + line
    return sections


def _file_repo(
    tmp_path: Path,
    *,
    at_tag: str = _AT_TAG,
    now: str = _NOW,
    filed: str = _FILED,
    now_filed: str | None = None,
    tag: str | None = "v0.2.7",
) -> Path:
    """A repository whose tag holds ``at_tag`` under ``[Unreleased]``; the changelog in the
    working folder (not committed) holds ``now``."""
    repo = _make_repo(tmp_path, changelog=_changelog(at_tag, filed), tag=tag)
    (repo / "CHANGELOG.md").write_text(
        _changelog(now, filed if now_filed is None else now_filed), encoding="utf-8"
    )
    return repo


@needs_git
def test_filing_moves_each_item_held_at_the_tag_and_keeps_the_later_ones(tmp_path: Path) -> None:
    """W36.2: the items ``[Unreleased]`` held at the tag go, one by one, under the same headings
    in ``## [<version>] — <date>`` right after it; a heading left empty goes; an item added since
    stays under its heading; the sections below and the text above are untouched."""
    release = _release_script()
    repo = _file_repo(tmp_path)
    before = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    release.file_release(repo, "v0.2.7", "2026-12-17")
    text = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    sections = _parse_changelog(text)
    assert list(sections) == [
        "## [Unreleased]",
        "## [0.2.7] — 2026-12-17",
        "## [0.2.6] — 2026-12-16",
        "## [0.2.5] — 2026-12-16",
    ]
    assert list(sections["## [Unreleased]"]) == ["### Fixed", "### Diagnostics"]
    assert sections["## [Unreleased]"]["### Fixed"] == [_LATE_ITEM]
    assert sections["## [Unreleased]"]["### Diagnostics"] == [_DIAG_ITEM]
    assert "### Changed" not in sections["## [Unreleased]"]
    filed = sections["## [0.2.7] — 2026-12-17"]
    assert list(filed) == ["### Changed", "### Fixed"]
    assert filed["### Changed"] == [_INSTALL_ITEM, _PAGES_ITEM]
    assert filed["### Fixed"] == [_FIX_ITEM]
    assert text.startswith("# Changelog\n\nIntro.\n\n## [Unreleased]\n")
    assert text.endswith(_FILED)  # the sections below are untouched
    assert before.endswith(_FILED)
    assert "\n\n\n" not in text
    assert text.endswith("\n")
    # the next release passes the changelog's guards: [0.2.7] is filed, [Unreleased] holds the rest
    published = _published(("v0.2.7", False), *_REGULAR)
    assert "Late" in release.check_changelog(text, "v0.2.8", published)


@needs_git
def test_filing_everything_leaves_unreleased_empty(tmp_path: Path) -> None:
    """Nothing added since the tag: ``[Unreleased]`` is left with no heading at all, the new
    section follows it after one blank line."""
    release = _release_script()
    repo = _file_repo(tmp_path, now=_AT_TAG)
    release.file_release(repo, "v0.2.7", "2026-12-17")
    text = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert text.startswith(
        "# Changelog\n\nIntro.\n\n## [Unreleased]\n\n## [0.2.7] — 2026-12-17\n\n### Changed\n\n"
    )
    sections = _parse_changelog(text)
    assert sections["## [Unreleased]"] == {}
    assert sections["## [0.2.7] — 2026-12-17"] == {
        "### Changed": [_INSTALL_ITEM, _PAGES_ITEM],
        "### Fixed": [_FIX_ITEM],
    }
    assert text.endswith(_FILED)
    assert "\n\n\n" not in text


@needs_git
def test_main_files_a_release(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    release = _release_script()
    repo = _file_repo(tmp_path)
    assert release.main(["--file", "v0.2.7", "--date", "2026-12-17"], root=repo) == 0
    assert "::error::" not in capsys.readouterr().out
    sections = _parse_changelog((repo / "CHANGELOG.md").read_text(encoding="utf-8"))
    assert "## [0.2.7] — 2026-12-17" in sections
    assert sections["## [Unreleased]"]["### Fixed"] == [_LATE_ITEM]


_FILE_REFUSALS: dict[str, dict[str, Any]] = {
    "an item at the tag gone now": {"now": _NOW.replace(f"{_PAGES_ITEM}\n", "")},
    "an item at the tag worded another way now": {
        "now": _NOW.replace("a second item", "another item")
    },
    "an item at the tag wrapped another way now": {
        "now": _NOW.replace(
            "Home Assistant now installs the zip.\n  Before,",
            "Home Assistant now installs the zip. Before,",
        )
    },
    "all the items filed by hand": {"now": ""},
    "the section already there": {
        "now_filed": f"## [0.2.7] — 2026-12-10\n\n### Fixed\n\n- Hand-filed.\n\n{_FILED}"
    },
    "a beta tag": {"tag": "v0.2.7-beta.1"},
    "a release candidate tag": {"tag": "v0.2.7-rc.2"},
    "the tag missing locally": {"repo_tag": "v0.2.7", "tag": "v0.2.9"},
    "nothing in the tag's unreleased": {"at_tag": ""},
    "only headings in the tag's unreleased": {"at_tag": "### Changed\n\n### Fixed\n"},
    "a tag that is no version": {"repo_tag": None, "tag": "0.2.7"},
    "a tag with a leading zero": {"repo_tag": None, "tag": "v0.02.7"},
    "no date": {"date": ""},
    "a month that is none": {"date": "2026-13-01"},
    "a day that is none": {"date": "2026-02-30"},
    "day first": {"date": "17.12.2026"},
    "slashes": {"date": "2026/12/17"},
    "words": {"date": "tomorrow"},
}


def _file_case(tmp_path: Path, case: dict[str, Any]) -> tuple[Path, str, str]:
    kwargs = {k: v for k, v in case.items() if k in {"at_tag", "now", "now_filed"}}
    tag = case.get("tag", "v0.2.7")
    kwargs["tag"] = case.get("repo_tag", tag)
    return _file_repo(tmp_path, **kwargs), tag, case.get("date", "2026-12-17")


@needs_git
@pytest.mark.parametrize("case", list(_FILE_REFUSALS.values()), ids=list(_FILE_REFUSALS))
def test_a_release_that_cannot_be_filed_changes_nothing(
    tmp_path: Path, case: dict[str, Any]
) -> None:
    """Negative: an item at the tag missing from the current ``[Unreleased]`` (it was filed or
    reworded by hand), the section already there, a beta or a release candidate (W36-Q4 (a): they
    are not filed), a tag missing here, nothing to file, a date that is none — the error says why
    and the changelog is as it was, byte for byte, with no file left beside it."""
    release = _release_script()
    repo, tag, date = _file_case(tmp_path, case)
    before = (repo / "CHANGELOG.md").read_bytes()
    state = _git(repo, "status", "--porcelain")
    with pytest.raises(release.ReleaseError) as caught:
        release.file_release(repo, tag, date)
    assert str(caught.value)
    assert (repo / "CHANGELOG.md").read_bytes() == before
    assert _git(repo, "status", "--porcelain") == state


@needs_git
@pytest.mark.parametrize("case", list(_FILE_REFUSALS.values()), ids=list(_FILE_REFUSALS))
def test_filing_refused_stops_main_with_an_error_and_the_changelog_unchanged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], case: dict[str, Any]
) -> None:
    release = _release_script()
    repo, tag, date = _file_case(tmp_path, case)
    before = (repo / "CHANGELOG.md").read_bytes()
    assert release.main(["--file", tag, "--date", date], root=repo) == 1
    assert "::error::" in capsys.readouterr().out
    assert (repo / "CHANGELOG.md").read_bytes() == before


@needs_git
def test_filing_without_a_date_argument_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Negative: ``--file <tag>`` alone — the script refuses (1, or the argument parser's 2),
    and nothing is filed under a date it had to guess."""
    release = _release_script()
    repo = _file_repo(tmp_path)
    before = (repo / "CHANGELOG.md").read_bytes()
    try:
        code = release.main(["--file", "v0.2.7"], root=repo)
    except SystemExit as stop:
        code = stop.code
    assert code in (1, 2)
    capsys.readouterr()
    assert (repo / "CHANGELOG.md").read_bytes() == before


def test_release_notes_join_the_changelogs_wrapped_lines() -> None:
    """GitHub shows every line break of a release's notes, so the lines the changelog wraps at
    100 characters are joined; headings, list items, tables and code keep their own lines (the
    user, 2026-11-29)."""
    release = _release_script()
    text = "\n".join(
        [
            "A first paragraph",
            "wrapped here.",
            "",
            "**Monitor**",
            "",
            "- An item",
            "  wrapped, with a 2026.",
            "  - a nested item",
            "1. A numbered one",
            "   wrapped.",
            "### A heading",
            "| a | b |",
            "|---|---|",
            "```",
            "code line one",
            "code line two",
            "```",
            "After the code",
            "joined.",
        ]
    )
    assert release.unwrap(text).splitlines() == [
        "A first paragraph wrapped here.",
        "",
        "**Monitor**",
        "",
        "- An item wrapped, with a 2026.",
        "  - a nested item",
        "1. A numbered one wrapped.",
        "### A heading",
        "| a | b |",
        "|---|---|",
        "```",
        "code line one",
        "code line two",
        "```",
        "After the code joined.",
    ]


def test_the_changelog_is_ready_for_the_next_release() -> None:
    """The repository's own changelog: ``[Unreleased]`` is its first section and every section
    heading appears once; where ``[Unreleased]`` holds items, they unwrap with no line left over
    and the changelog's guards pass for the next patch tag after the newest section — that
    section's tag given as the newest published release. Right after a release's bookkeeping
    ``[Unreleased]`` is empty, and this never fails for that."""
    release = _release_script()
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    headings = [line for line in text.splitlines() if line.startswith("## [")]
    assert headings[0].startswith("## [Unreleased]")
    names = [heading.split("]")[0] for heading in headings]
    assert len(names) == len(set(names)), "a section heading appears twice"
    lines = text.splitlines()
    start = lines.index(headings[0])
    end = lines.index(headings[1])
    body = "\n".join(lines[start + 1 : end]).strip()
    held = [line for line in body.splitlines() if line.strip() and not line.startswith("###")]
    if not held:
        return
    notes = release.unwrap(body)
    # No continuation line left: an indented line is a nested list item, never a wrapped one.
    left = [
        x for x in notes.splitlines() if x.startswith(" ") and not release.BLOCK.match(x.strip())
    ]
    assert left == []
    newest = re.fullmatch(r"## \[(\d+)\.(\d+)\.(\d+)\].*", headings[1])
    assert newest is not None, f"the newest section is no release: {headings[1]}"
    major, minor, patch = (int(part) for part in newest.groups())
    published = _published((f"v{major}.{minor}.{patch}", False))
    assert release.check_changelog(text, f"v{major}.{minor}.{patch + 1}", published) == body


def test_the_release_workflow_drafts_from_a_tag_on_main() -> None:
    """The release workflow runs only on a pushed version tag, writes only with its own job's
    token, refuses a tag that is not on main, reads the published releases, checks the tag
    against them with scripts/release.py and makes a draft — the owner publishes; a release
    already made with GitHub's form gets the zip only (W36: the zip carries the tag's version)."""
    workflow = _workflow("release.yml")
    triggers = workflow[True]  # YAML 1.1 reads the key ``on`` as true
    assert list(triggers) == ["push"]
    assert triggers["push"] == {
        "tags": [
            "v[0-9]+.[0-9]+.[0-9]+",
            "v[0-9]+.[0-9]+.[0-9]+-beta.[0-9]+",
            "v[0-9]+.[0-9]+.[0-9]+-rc.[0-9]+",
        ]
    }
    assert workflow["permissions"] == {}
    (job,) = workflow["jobs"].values()
    assert job["permissions"] == {"contents": "write"}
    runs = "\n".join(step.get("run", "") for step in job["steps"])
    assert 'git merge-base --is-ancestor "$GITHUB_SHA" origin/main' in runs
    assert job["steps"][0]["with"]["fetch-depth"] == 0
    assert "python3 scripts/release.py" in runs
    assert "flags=(--draft --verify-tag)" in runs
    assert "flags+=(--prerelease)" in runs
    assert "gh release upload" in runs
    assert "gh release edit" not in runs
    assert "--draft=false" not in runs
    assert _release_script().PACKAGE in runs  # the zip the draft carries is the one built
    # The published releases are read first, drafts left out, into the file the check reads; a
    # failed read stops the run (a plain redirect under the default ``bash -e``: no pipe, no
    # ``|| true``, no ``continue-on-error``), so nothing is checked against an empty list.
    steps = job["steps"]
    names = [step.get("name") for step in steps]
    read = steps[names.index("The published releases")]
    check = next(s for s in steps if "scripts/release.py" in s.get("run", ""))
    assert steps.index(read) < steps.index(check)
    assert steps.index(read) > next(
        i for i, s in enumerate(steps) if "is-ancestor" in s.get("run", "")
    )
    assert read["env"]["GH_TOKEN"] == "${{ github.token }}"
    command = " ".join(read["run"].split())
    assert 'gh api "repos/$GITHUB_REPOSITORY/releases" --paginate' in command
    assert "select(.draft | not)" in command
    assert '> "$RUNNER_TEMP/published.txt"' in command
    assert not command.rstrip().endswith("|")
    assert "||" not in command  # the jq filter's own pipes are single
    assert "set +e" not in command
    for step in (read, check):
        assert "shell" not in step
        assert "continue-on-error" not in step
    assert '--published "$RUNNER_TEMP/published.txt"' in check["run"]
    # The draft step: where the release exists, a published one that lists the zip is left as it
    # is (``--clobber`` deletes the old file before it uploads, and a failed upload would leave
    # the release every update installs with none); otherwise the zip is uploaded; a new release
    # is a draft, a pre-release where the check says so.
    draft = next(s for s in steps if "gh release create" in s.get("run", ""))["run"]
    order = [
        draft.index('gh release view "$GITHUB_REF_NAME"'),
        draft.index("--json isDraft"),
        draft.index("--json assets"),
        draft.index(_release_script().PACKAGE, draft.index("--json assets")),
        draft.index("exit 0"),
        draft.index("gh release upload"),
        draft.index("--clobber", draft.index("gh release upload")),  # not the comment's
        draft.index("flags=(--draft --verify-tag)"),
        draft.index("gh release create"),
    ]
    assert order == sorted(order), "the draft step's checks are out of order"
    assert draft.count("gh release upload") == 1
    upload = draft[draft.index("gh release upload") :].splitlines()[0]
    assert "--clobber" in upload
    assert "flags+=(--prerelease)" in draft
    assert "--verify-tag" in draft
    # The runner's own Python runs the script: 3.12 on ubuntu-latest.
    script = (ROOT / "scripts/release.py").read_text(encoding="utf-8")
    ast.parse(script, feature_version=(3, 12))


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def test_the_brand_images_meet_home_assistants_sizes() -> None:
    """K1: the icon square at 256 and 512 pixels; the logo's shortest side 128-256 pixels, its
    @2x 256-512 (Home Assistant's brand rules)."""
    brand = ROOT / "custom_components/vtherm_smart_boiler/brand"
    assert _png_size(brand / "icon.png") == (256, 256)
    assert _png_size(brand / "icon@2x.png") == (512, 512)
    assert 128 <= min(_png_size(brand / "logo.png")) <= 256
    assert 256 <= min(_png_size(brand / "logo@2x.png")) <= 512


# --- translations -------------------------------------------------------------------------

# Keys hassfest checks as translation keys: lower case letters and digits, joined by single
# hyphens or underscores; slugs (entity domains, exception keys) take underscores only.
TRANSLATION_KEY = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")
SLUG = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")
REFERENCE = re.compile(r"\[%key:[^%\]]+%\]")
URL = re.compile(r"\b[a-z][a-z0-9+.-]*://|\bwww\.", re.IGNORECASE)

TOP_KEYS = {
    "title", "config", "options", "selector", "device", "entity", "exceptions", "issues",
    "services",  # I11.2: the action for automations
}  # fmt: skip
FLOW_KEYS = {"step", "error", "abort", "progress", "create_entry"}
STEP_KEYS = {
    "title",
    "description",
    "data",
    "data_description",
    "menu_options",
    "menu_option_descriptions",
    "submit",
    "sections",
}
SELECTOR_KEYS = {"choices", "options", "unit_of_measurement", "fields"}
ENTITY_KEYS = {"name", "state", "state_attributes", "unit_of_measurement"}
ATTRIBUTE_KEYS = {"name", "state"}


class _Checker:
    """Collects every break of hassfest's translation rules, with where it is."""

    def __init__(self) -> None:
        self.problems: list[str] = []

    def keys(self, where: str, mapping: object, allowed: set[str]) -> dict[str, Any]:
        if not isinstance(mapping, dict):
            self.problems.append(f"{where}: not an object")
            return {}
        if extra := sorted(set(mapping) - allowed):
            self.problems.append(f"{where}: unknown keys {extra}")
        return mapping

    def key(self, where: str, key: str, form: re.Pattern[str] = TRANSLATION_KEY) -> None:
        if not form.fullmatch(key):
            self.problems.append(f"{where}: key {key!r} is not in translation-key form")

    def text(self, where: str, value: object, placeholders: bool = True) -> None:
        if not isinstance(value, str) or not value:
            self.problems.append(f"{where}: not a text")
            return
        try:
            cv.string_with_no_html(value)
        except vol.Invalid:
            self.problems.append(f"{where}: reads as HTML")
        if value != value.strip():
            self.problems.append(f"{where}: leading or trailing space")
        if re.search(r"'\{\w+\}'", value):
            self.problems.append(f"{where}: a placeholder in single quotes")
        try:
            fields = [field for _, field, _, _ in string.Formatter().parse(value) if field]
        except ValueError:
            self.problems.append(f"{where}: an unmatched brace")
            fields = []
        if fields and not placeholders:
            self.problems.append(f"{where}: placeholders are not allowed here")
        for field in fields:
            if not field.isidentifier():
                self.problems.append(f"{where}: placeholder {field!r} is not an identifier")
        if "[%" in value or "%]" in value:
            # P-128: Home Assistant resolves ``[%key:…%]`` references only in a core
            # integration's strings.json, when it builds its translations; a custom
            # integration's translation files are read as they are, so any reference — even a
            # whole value — would reach the user as its raw text.
            kind = "a whole-value reference" if REFERENCE.fullmatch(value) else "a reference"
            self.problems.append(f"{where}: {kind}, which Home Assistant leaves unresolved here")
        if URL.search(value):
            self.problems.append(f"{where}: a URL (use a placeholder)")

    def texts(self, where: str, mapping: object, placeholders: bool = True) -> None:
        if not isinstance(mapping, dict):
            self.problems.append(f"{where}: not an object")
            return
        for key, value in mapping.items():
            self.text(f"{where}.{key}", value, placeholders)

    def flow(self, where: str, flow: object) -> None:
        flow = self.keys(where, flow, FLOW_KEYS)
        steps = flow.get("step")
        if not isinstance(steps, dict):
            self.problems.append(f"{where}.step: not an object")
            steps = {}
        for step_id, step in steps.items():
            at = f"{where}.step.{step_id}"
            step = self.keys(at, step, STEP_KEYS)
            for key in ("title", "description", "submit"):
                if key in step:
                    self.text(f"{at}.{key}", step[key])
            for key in ("data", "data_description", "menu_options", "menu_option_descriptions"):
                if key in step:
                    self.texts(f"{at}.{key}", step[key])
        for key in FLOW_KEYS - {"step"}:
            if key in flow:
                self.texts(f"{where}.{key}", flow[key])

    def strings(self, strings: object) -> list[str]:
        strings = self.keys("", strings, TOP_KEYS)
        for flow in ("config", "options"):
            if flow in strings:
                self.flow(flow, strings[flow])
        for name, selector in strings.get("selector", {}).items():
            self.key("selector", name, SLUG)
            selector = self.keys(f"selector.{name}", selector, SELECTOR_KEYS)
            for part in ("choices", "options", "unit_of_measurement"):
                for key, value in selector.get(part, {}).items():
                    self.key(f"selector.{name}.{part}", key)
                    self.text(f"selector.{name}.{part}.{key}", value)
        for domain, entities in strings.get("entity", {}).items():
            self.key("entity", domain, SLUG)
            for key, entity in entities.items():
                at = f"entity.{domain}.{key}"
                self.key(f"entity.{domain}", key)
                entity = self.keys(at, entity, ENTITY_KEYS)
                if "name" in entity:
                    self.text(f"{at}.name", entity["name"])
                if "unit_of_measurement" in entity:
                    self.text(f"{at}.unit_of_measurement", entity["unit_of_measurement"], False)
                for state, value in entity.get("state", {}).items():
                    self.key(f"{at}.state", state)
                    self.text(f"{at}.state.{state}", value, placeholders=False)
                for attribute, texts in entity.get("state_attributes", {}).items():
                    where = f"{at}.state_attributes.{attribute}"
                    self.key(f"{at}.state_attributes", attribute)
                    texts = self.keys(where, texts, ATTRIBUTE_KEYS)
                    if "name" in texts:
                        self.text(f"{where}.name", texts["name"], placeholders=False)
                    for state, value in texts.get("state", {}).items():
                        self.key(f"{where}.state", state)
                        self.text(f"{where}.state.{state}", value, placeholders=False)
        for key, device in strings.get("device", {}).items():
            # hassfest: a device's translated name only (verified 2026-10-06, PB-83).
            self.key("device", key)
            device = self.keys(f"device.{key}", device, {"name"})
            if "name" in device:
                self.text(f"device.{key}.name", device["name"], placeholders=False)
        for key, action in strings.get("services", {}).items():
            # hassfest: an action's name and description, and each field's (I11.2).
            self.key("services", key, SLUG)
            action = self.keys(f"services.{key}", action, {"name", "description", "fields"})
            for part in ("name", "description"):
                if part in action:
                    self.text(f"services.{key}.{part}", action[part], placeholders=False)
            for field, texts in action.get("fields", {}).items():
                where = f"services.{key}.fields.{field}"
                self.key(f"services.{key}.fields", field, SLUG)
                texts = self.keys(where, texts, {"name", "description", "example"})
                for part in ("name", "description"):
                    if part in texts:
                        self.text(f"{where}.{part}", texts[part], placeholders=False)
        for key, exception in strings.get("exceptions", {}).items():
            self.key("exceptions", key, SLUG)
            exception = self.keys(f"exceptions.{key}", exception, {"message"})
            if "message" in exception:
                self.text(f"exceptions.{key}.message", exception["message"])
        for key, issue in strings.get("issues", {}).items():
            where = f"issues.{key}"
            issue = self.keys(where, issue, {"title", "description", "fix_flow"})
            self.text(f"{where}.title", issue.get("title"))
            if ("description" in issue) == ("fix_flow" in issue):
                self.problems.append(f"{where}: a description or a fix flow, one of the two")
            if "description" in issue:
                self.text(f"{where}.description", issue["description"])
            if "fix_flow" in issue:
                self.flow(f"{where}.fix_flow", issue["fix_flow"])
        return self.problems


@pytest.mark.parametrize("path", TRANSLATIONS, ids=lambda path: path.name)
def test_translations_follow_hassfest_rules(path: Path) -> None:
    """P18, P98: no HTML (``<prefix>`` reads as a tag), no URLs, no stray spaces or braces,
    placeholders only where Home Assistant fills them, keys in translation-key form."""
    assert _Checker().strings(_load(path)) == []


def test_the_checker_catches_what_hassfest_rejects() -> None:
    """The rules above are not vacuous: each break is reported."""
    broken = {
        "config": {
            "step": {
                "user": {
                    "title": "Topic <prefix>/set",
                    "description": " Leading space",
                    "data": {"a": "See https://example.org", "b": "Quoted '{name}'"},
                    "data_descriptions": {},
                }
            }
        },
        "entity": {
            "sensor": {
                "Bad-Key": {"name": "x", "state": {"on": "On {value}"}},
            }
        },
        "exceptions": {"e": {"message": "Unmatched { brace"}},
        "issues": {
            "i": {"title": "Mixed [%key:common::x%] text", "description": "ok"},
            "j": {"title": "[%key:common::state::on%]", "description": "ok"},
        },
    }
    problems = "\n".join(_Checker().strings(broken))
    for expected in (
        "user.title: reads as HTML",
        "user.description: leading or trailing space",
        "data.a: a URL",
        "data.b: a placeholder in single quotes",
        "unknown keys ['data_descriptions']",
        "key 'Bad-Key' is not in translation-key form",
        "state.on: placeholders are not allowed here",
        "message: an unmatched brace",
        "i.title: a reference, which Home Assistant leaves unresolved here",
        "j.title: a whole-value reference, which Home Assistant leaves unresolved here",
    ):
        assert expected in problems, expected


# --- icons --------------------------------------------------------------------------------


def test_icons_follow_hassfest_rules() -> None:
    """Material Design icons only; a state icon differs from the default it replaces."""
    icons = _load(COMPONENT / "icons.json")
    checker = _Checker()
    checker.keys("", icons, {"entity"})

    def icon(where: str, value: object) -> None:
        if not isinstance(value, str) or not value.startswith("mdi:"):
            checker.problems.append(f"{where}: not a Material Design icon")

    for domain, entities in icons.get("entity", {}).items():
        checker.key("entity", domain, SLUG)
        for key, entry in entities.items():
            at = f"entity.{domain}.{key}"
            checker.key(f"entity.{domain}", key)
            entry = checker.keys(at, entry, {"default", "state"})
            icon(f"{at}.default", entry.get("default"))
            for state, value in entry.get("state", {}).items():
                checker.key(f"{at}.state", state)
                icon(f"{at}.state.{state}", value)
                if value == entry.get("default"):
                    checker.problems.append(f"{at}.state.{state}: the same as the default")
    assert checker.problems == []


def test_ci_builds_the_boiler_page_as_committed() -> None:
    """I10.1 (``docs/en/development/plans/plan-0.2-i10.md``): CI installs the page's packages
    from the lock file, runs its tests, builds it — its types checked first — and fails where
    the files committed beside the plugin differ from what the source builds; with the Node.js
    version ``scripts/bootstrap_node.sh`` puts on the developer's machine. The build makes both
    modules — the page's and the VTherm Dashboard's (plan-vtherm-dashboard.md, VD2) — and the
    licenses of what either bundles (``frontend/scripts/build.mjs``)."""
    import re

    workflow = _workflow("tests.yml")
    page = workflow["jobs"]["page"]
    assert page["needs"] == "changes"
    assert page["if"] == "needs.changes.outputs.only != 'true'"
    assert page["defaults"]["run"]["working-directory"] == "frontend"
    setup = next(s for s in page["steps"] if s.get("uses", "").startswith("actions/setup-node@"))
    script = (ROOT / "scripts" / "bootstrap_node.sh").read_text(encoding="utf-8")
    pinned = re.search(r'^VERSION="v([0-9.]+)"', script, re.MULTILINE)
    assert pinned is not None
    assert str(setup["with"]["node-version"]) == pinned.group(1)
    runs = [s.get("run", "") for s in page["steps"]]
    assert runs[2:5] == ["npm ci", "npm test", "npm run build"]
    assert "git status --porcelain -- ../custom_components/vtherm_smart_boiler/frontend" in runs[5]
    package = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    assert package["scripts"]["build"] == "tsc --noEmit && node scripts/build.mjs"
