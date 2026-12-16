"""What Home Assistant's hassfest and HACS check before a release (P18, P54, P90, P93, P94, P98).

hassfest is not part of the installed Home Assistant package, so its rules for the manifest, the
translations and the icons (Home Assistant 2026.9.3) are written here from what they require;
HACS's from its documentation.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import string
import subprocess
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
RELEASE = "0.2.6"  # "Boiler now" drawn moving with no pump signal (the owner, 2026-12-16)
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


def test_manifest_version_is_this_release() -> None:
    """P94: Home Assistant refuses a custom integration without a valid version."""
    assert MANIFEST["version"] == RELEASE
    AwesomeVersion(MANIFEST["version"], ensure_strategy=VERSION_STRATEGIES)


def test_a_pre_release_version_is_one_home_assistant_accepts() -> None:
    """T12: a beta (-beta.N), a release candidate (-rc.N) and the release are SemVer, in that
    order, the tag's leading v aside (the user, 2026-11-29)."""
    versions = [AwesomeVersion(v) for v in ("0.2.3-beta.1", "0.2.3-beta.2", "0.2.3-rc.1", "0.2.3")]
    for version in versions:
        AwesomeVersion(version, ensure_strategy=[AwesomeVersionStrategy.SEMVER])
    assert all(a < b for a, b in pairwise(versions))
    assert AwesomeVersion(f"v{RELEASE}") == AwesomeVersion(RELEASE)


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


def _release_root(tmp_path: Path, version: str, changelog: str) -> Path:
    component = tmp_path / "custom_components/vtherm_smart_boiler"
    (component / "brand").mkdir(parents=True)
    (component / "manifest.json").write_text(json.dumps({"version": version}), encoding="utf-8")
    (component / "brand/icon.png").write_bytes(b"png")
    (component / "__pycache__").mkdir()
    (component / "__pycache__/x.cpython-314.pyc").write_bytes(b"pyc")
    (tmp_path / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    return tmp_path


_CHANGELOG = """# Changelog

## [Unreleased]

Nothing yet.

## [0.2.3-beta.1] — 2026-11-29 — beta

The first beta.

## [0.2.3] — later

The release.
"""


def test_a_release_tag_is_checked_against_the_manifest_and_the_changelog(tmp_path: Path) -> None:
    """The release workflow drafts only a tag v<version> the project uses (-beta.N, -rc.N), the
    manifest's version, with its own section of the changelog as the notes; a beta or a release
    candidate is a pre-release whose notes say how to get it (the user, 2026-11-29). Every title is
    "Smart Boiler v<version>", no kind in brackets (the owner, 2026-12-14), and the notes begin with
    their sections, no heading repeating the version."""
    release = _release_script()
    root = _release_root(tmp_path, "0.2.3-beta.1", _CHANGELOG)
    beta = release.prepare("v0.2.3-beta.1", root)
    assert (beta.version, beta.prerelease) == ("0.2.3-beta.1", True)
    assert beta.title == "Smart Boiler v0.2.3-beta.1"
    assert beta.notes.startswith("A pre-release, for testing.")
    assert "pre-release switch" in beta.notes
    assert "The first beta." in beta.notes
    assert "The release." not in beta.notes
    assert "Nothing yet." not in beta.notes
    root = _release_root(tmp_path / "rc", "0.2.3-rc.2", _CHANGELOG + "\n## [0.2.3-rc.2]\n\nRC.\n")
    rc = release.prepare("v0.2.3-rc.2", root)
    assert (rc.prerelease, rc.title) == (True, "Smart Boiler v0.2.3-rc.2")
    root = _release_root(tmp_path / "final", "0.2.3", _CHANGELOG)
    final = release.prepare("v0.2.3", root)
    assert (final.prerelease, final.title) == (False, "Smart Boiler v0.2.3")
    assert final.notes.startswith("The release.")  # its sections at once: the title has the version
    assert "pre-release switch" not in final.notes
    assert "The release." in final.notes
    assert "The first beta." not in final.notes
    for tag in ("0.2.3-beta.1", "v0.2.3b1", "v0.2.3-alpha.1", "v0.2.3-beta", "v0.2.3-beta.1x"):
        with pytest.raises(release.ReleaseError):
            release.version_of(tag)
    with pytest.raises(release.ReleaseError, match=r"manifest\.json"):
        release.prepare("v0.2.3-beta.2", _release_root(tmp_path / "m", "0.2.3-beta.1", _CHANGELOG))
    with pytest.raises(release.ReleaseError, match="no section"):
        release.prepare("v0.2.4", _release_root(tmp_path / "c", "0.2.4", _CHANGELOG))
    empty = "## [0.2.4]\n\n## [0.2.3]\n\nThe release.\n"
    with pytest.raises(release.ReleaseError, match="empty"):
        release.prepare("v0.2.4", _release_root(tmp_path / "e", "0.2.4", empty))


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
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    notes = release.unwrap(release.changelog_section(changelog, RELEASE))
    # No continuation line left: an indented line is a nested list item, never a wrapped one.
    left = [
        x for x in notes.splitlines() if x.startswith(" ") and not release.BLOCK.match(x.strip())
    ]
    assert left == []


def test_release_notes_compare_with_the_version_before() -> None:
    """The notes end with a link comparing the release with the newest version tag before it, of
    any kind — a beta, then a release candidate, then the release; the first release has none."""
    release = _release_script()
    tags = ["v0.2.3-beta.1", "v0.2.3-beta.2", "v0.2.3-rc.1", "v0.2.3", "v0.2.4-beta.1", "other"]
    assert release.previous_tag("v0.2.3-beta.1", tags) is None
    assert release.previous_tag("v0.2.3-beta.2", tags) == "v0.2.3-beta.1"
    assert release.previous_tag("v0.2.3-beta.10", tags) == "v0.2.3-beta.2"
    assert release.previous_tag("v0.2.3-rc.1", tags) == "v0.2.3-beta.2"
    assert release.previous_tag("v0.2.3", tags) == "v0.2.3-rc.1"
    assert release.previous_tag("v0.2.4-beta.1", tags) == "v0.2.3"
    assert release.previous_tag("v0.2.4", tags) == "v0.2.4-beta.1"
    assert release.previous_tag("v1.0.0", ["v0.10.0", "v0.9.9"]) == "v0.10.0"
    first = release.prepare(f"v{RELEASE}")
    assert "Full Changelog" not in first.notes
    later = release.prepare(f"v{RELEASE}", tags=["v0.0.1"])
    assert later.notes.rstrip().endswith(
        f"**Full Changelog**: {release.REPOSITORY}/compare/v0.0.1...v{RELEASE}"
    )


def test_this_release_can_be_tagged() -> None:
    """The tag of the version in the manifest passes the release workflow's check: the changelog
    holds its section."""
    release = _release_script()
    prepared = release.prepare(f"v{RELEASE}")
    assert prepared.version == RELEASE
    assert prepared.prerelease == ("-" in RELEASE)


def test_the_release_package_holds_the_integration_folder(tmp_path: Path) -> None:
    """The zip on a release is the integration's folder, its files at the top, for a manual
    installation into custom_components/vtherm_smart_boiler/; no compiled Python."""
    import zipfile

    release = _release_script()
    names = release.package(_release_root(tmp_path, "0.2.3-beta.1", _CHANGELOG), tmp_path / "a.zip")
    assert names == ["brand/icon.png", "manifest.json"]
    with zipfile.ZipFile(tmp_path / "a.zip") as archive:
        assert archive.namelist() == names
    names = release.package(ROOT, tmp_path / "b.zip")
    for name in (
        "manifest.json",
        "__init__.py",
        "frontend/vtherm-smart-boiler-panel.js",
        "LICENSE",
    ):
        assert name in names
    assert not [n for n in names if "__pycache__" in n or n.startswith("custom_components/")]


def test_release_script_writes_the_outputs(tmp_path: Path) -> None:
    """The workflow reads the title and whether it is a pre-release from the step's outputs; a
    tag that fails the check stops it with an error and writes nothing."""
    release = _release_script()
    output = tmp_path / "output"
    args = ["--notes", str(tmp_path / "notes.md"), "--package", str(tmp_path / "p.zip")]
    assert release.main([f"v{RELEASE}", *args, "--output", str(output)]) == 0
    assert output.read_text(encoding="utf-8").splitlines() == [
        f"title={release.prepare(f'v{RELEASE}').title}",
        f"prerelease={str('-' in RELEASE).lower()}",
    ]
    assert (tmp_path / "notes.md").is_file()
    assert (tmp_path / "p.zip").is_file()
    assert release.main(["v9.9.9", "--notes", str(tmp_path / "n2"), "--package", "x"]) == 1
    assert not (tmp_path / "n2").exists()


def test_the_release_workflow_drafts_from_a_tag_on_main() -> None:
    """The release workflow runs only on a pushed version tag, writes only with its own job's
    token, refuses a tag that is not on main, checks it with scripts/release.py and makes a
    draft — the owner publishes; a release already made with GitHub's form gets the zip only."""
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
    # The runner's own Python runs the script: 3.12 on ubuntu-latest.
    script = (ROOT / "scripts/release.py").read_text(encoding="utf-8")
    ast.parse(script, feature_version=(3, 12))


def test_hacs_installs_the_tag_not_a_zip() -> None:
    """HACS and the Marketplace install a release's own files: with zip_release, a repository
    with only a pre-release could not be installed at all — its first install takes main, which
    has no zip, and the pre-release switch comes only after an install (Home Assistant 2026.11.3,
    ``marketplace/repositories/base.py``, ``switch.py``; read 2026-11-29)."""
    hacs = _load(ROOT / "hacs.json")
    assert "zip_release" not in hacs
    assert "filename" not in hacs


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
