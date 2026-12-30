"""The script that brings this machine's VT, SmartPI and ``vtherm_api`` to the releases ``qas`` pins
(``scripts/vendor_pins.py``).

The owner's standing consent of 2026-12-26 covers only the releases ``qas`` on GitHub already
pins; a new release needs the owner's yes. So the script reads the pins from ``origin/qas`` after
a fetch (never from the folder's own files), changes nothing without ``--apply``, and refuses,
with nothing (more) changed, wherever the pins or what it would put in their place are doubtful.

Every test works on a vendor folder under ``tmp_path`` and with git, the download, the install,
the installed version and the process list replaced: the real ``vendor/`` and ``.venv/`` are
shared by every worktree and are never touched. A real download, a real ``uv`` or a real
connection fails the test.
"""

from __future__ import annotations

import gzip
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tarfile
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts/vendor_pins.py"

VT = "versatile_thermostat"
SP = "vtherm_smartpi"
VT_REPO = "jmcollin78/versatile_thermostat"
SP_REPO = "KipK/vtherm_smartpi"
VT_COMMIT = "1" * 40
SP_COMMIT = "2" * 40
VT_VERSION = "13.0.2"
SP_VERSION = "1.2.1"
API_VERSION = "0.15.0"
ACTION_PATH = ".github/actions/test-env/action.yml"

# --- loading the script ----------------------------------------------------------------------


def _load() -> ModuleType:
    name = "vtherm_smart_boiler_vendor_pins_script"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # its dataclass looks its module up there
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


@pytest.fixture(scope="module")
def vp() -> ModuleType:
    return _load()


# --- the texts the script reads ----------------------------------------------------------------


def fetch_line(repo: str, commit: str, folder: str, *, continued: bool = False) -> str:
    """One ``fetch`` line of the CI action, on one line or continued as the action has it."""
    joint = " \\\n          " if continued else " "
    return f"        fetch {repo} {commit}{joint}{folder}\n"


def action_text(*lines: str) -> str:
    """A CI action's script around the given ``fetch`` lines, as the real one is built."""
    return (
        "    - name: pinned releases\n"
        "      run: |\n"
        "        set -euo pipefail\n"
        "        fetch() {  # repository, the full commit, the folder under vendor/\n"
        '          local repo="$1" commit="$2" folder="$3"\n'
        '          mkdir -p "vendor/$folder"\n'
        "        }\n"
        + "".join(lines)
        + f"        ln -s ../{VT}-{VT_VERSION}/custom_components/{VT} \\\n"
        f"          vendor/custom_components/{VT}\n"
    )


def good_action(*, continued: bool = False) -> str:
    return action_text(
        fetch_line(VT_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}", continued=continued),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    )


def pyproject_text(*groups: tuple[str, list[str]], extra: str = "") -> str:
    body = "[dependency-groups]\n"
    for name, items in groups:
        body += f"{name} = [\n" + "".join(f'    "{item}",\n' for item in items) + "]\n"
    return body + extra


def good_pyproject(version: str = API_VERSION) -> str:
    return pyproject_text(("test", [f"vtherm-api=={version}", "ruff==1.0.0"]))


# --- a sandbox: a project with a worktree, a shared vendor, replaced tools ---------------------


def add(archive: tarfile.TarFile, name: str, data: bytes) -> None:
    info = tarfile.TarInfo(name)
    info.size = len(data)
    archive.addfile(info, io.BytesIO(data))


def release_archive(
    name: str,
    version: str | None,
    commit: str,
    *,
    extra: Callable[[tarfile.TarFile, str], None] | None = None,
    manifest: bytes | None = None,
) -> bytes:
    """What GitHub sends for a commit: one top folder holding the component and its manifest."""
    top = f"{name}-{commit}"
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        if manifest is not None:
            add(archive, f"{top}/custom_components/{name}/manifest.json", manifest)
        elif version is not None:
            body = json.dumps({"domain": name, "version": version}).encode()
            add(archive, f"{top}/custom_components/{name}/manifest.json", body)
        add(archive, f"{top}/custom_components/{name}/__init__.py", b"# a file\n")
        if extra is not None:
            extra(archive, top)
    return buffer.getvalue()


def snapshot(root: Path) -> dict[str, Any]:
    """Every entry under ``root`` with its content or link target; links are not followed."""
    seen: dict[str, Any] = {}
    for here, folders, files in os.walk(root, followlinks=False):
        for entry in [*folders, *files]:
            path = Path(here, entry)
            key = str(path.relative_to(root))
            if path.is_symlink():
                seen[key] = ("link", os.readlink(path))
            elif path.is_dir():
                seen[key] = ("dir",)
            else:
                seen[key] = ("file", path.read_bytes())
    return seen


class Sandbox:
    """A project folder, a worktree of it (where the script runs), and the vendor they share."""

    def __init__(self, tmp: Path, vp: ModuleType) -> None:
        self.vp = vp
        self.tmp = tmp.resolve()
        self.project = self.tmp / "project"
        self.root = self.project / ".claude/worktrees/wt"
        self.shared = self.project / "vendor"
        self.proc = self.tmp / "proc"
        self.root.mkdir(parents=True)
        (self.shared / "custom_components").mkdir(parents=True)
        self.proc.mkdir()
        (self.root / "vendor").symlink_to(self.shared)  # as a worktree's vendor is linked
        self.action = good_action()
        self.pyproject = good_pyproject()
        self.installed: str | None = API_VERSION
        self.git_calls: list[tuple[str, ...]] = []
        self.fetch_error: str | None = None
        self.downloads: list[tuple[str, str]] = []
        self.installs: list[str] = []
        self.install_error: str | None = None
        self.remote: dict[tuple[str, str], bytes] = {
            (VT_REPO, VT_COMMIT): release_archive(VT, VT_VERSION, VT_COMMIT),
            (SP_REPO, SP_COMMIT): release_archive(SP, SP_VERSION, SP_COMMIT),
        }
        self.network_error: Exception | None = None
        self.real_git = vp.git  # the script's own, for the tests that use a local repository

    # the replaced tools
    def git(self, *words: str) -> str:
        self.git_calls.append(words)
        if words[0] == "fetch":
            if self.fetch_error:
                raise self.vp.Refused(f"git fetch failed: {self.fetch_error}")
            return ""
        if words[0] == "show":
            if words[1] == f"origin/qas:{ACTION_PATH}":
                return self.action
            if words[1] == "origin/qas:pyproject.toml":
                return self.pyproject
        raise self.vp.Refused(f"git {words[0]} failed: unexpected {words}")

    def get(self, repo: str, commit: str) -> bytes:
        self.downloads.append((repo, commit))
        if self.network_error is not None:
            raise self.network_error
        try:
            return self.remote[(repo, commit)]
        except KeyError:
            raise OSError("HTTP Error 404: Not Found") from None

    def install_api(self, version: str) -> None:
        self.installs.append(version)
        if self.install_error:
            raise self.vp.Refused(f"vtherm-api {version} was not installed: {self.install_error}")
        self.installed = version

    # the state of the vendor
    def pin(self, name: str) -> Any:
        version, commit = (VT_VERSION, VT_COMMIT) if name == VT else (SP_VERSION, SP_COMMIT)
        return self.vp.Pin(name, version, commit)

    def release(self, name: str, version: str, *, manifest: bytes | None = None) -> Path:
        """``vendor/<name>-<version>`` as a release's folder, its manifest saying ``version``."""
        folder = self.shared / f"{name}-{version}"
        component = folder / "custom_components" / name
        component.mkdir(parents=True)
        text = manifest if manifest is not None else json.dumps({"version": version}).encode()
        (component / "manifest.json").write_bytes(text)
        return folder

    def link(self, name: str, target: str) -> Path:
        link = self.shared / "custom_components" / name
        link.unlink(missing_ok=True)
        link.symlink_to(target)
        return link

    def in_line(self, name: str) -> None:
        pin = self.pin(name)
        if not (self.shared / pin.folder).exists():
            self.release(name, pin.version)
        self.link(name, pin.link)

    def target(self, name: str) -> str | None:
        link = self.shared / "custom_components" / name
        return os.readlink(link) if link.is_symlink() else None

    def process(self, pid: str, command: list[str], cwd: Path | None) -> None:
        folder = self.proc / pid
        folder.mkdir()
        (folder / "cmdline").write_bytes(b"\0".join(c.encode() for c in command) + b"\0")
        if cwd is not None:
            cwd.mkdir(parents=True, exist_ok=True)
            (folder / "cwd").symlink_to(cwd)

    def leftovers(self) -> list[str]:
        """What a failed fetch or relink may leave in the vendor: work folders, ``.new`` links."""
        found = [p.name for p in self.shared.iterdir() if p.name.startswith(".")]
        found += [
            p.name for p in (self.shared / "custom_components").iterdir() if p.name.startswith(".")
        ]
        return found


@pytest.fixture
def sandbox(tmp_path: Path, vp: ModuleType, monkeypatch: pytest.MonkeyPatch) -> Sandbox:
    box = Sandbox(tmp_path, vp)
    monkeypatch.setattr(vp, "ROOT", box.root)
    monkeypatch.setattr(vp, "PROC", box.proc)  # never the real /proc: a pytest runs here
    monkeypatch.setattr(vp, "git", box.git)
    monkeypatch.setattr(vp, "installed_api", lambda: box.installed)
    monkeypatch.setattr(vp, "install_api", box.install_api)
    # ``bring_vendor`` bound the real ``download`` as its default when the script was loaded.
    monkeypatch.setattr(vp.bring_vendor, "__defaults__", (box.get,))

    def no_download(*args: object, **kwargs: object) -> bytes:
        raise AssertionError(f"a real download was asked for: {args}")

    def no_connection(*args: object, **kwargs: object) -> None:
        raise AssertionError(f"a real connection was asked for: {args}")

    monkeypatch.setattr(vp, "download", no_download)
    monkeypatch.setattr(vp.urllib.request, "urlopen", no_connection)
    real_run = subprocess.run

    def guarded_run(command: Any, *args: Any, **kwargs: Any) -> Any:
        first = command[0] if isinstance(command, (list, tuple)) else command
        if Path(str(first)).name in {"uv", "pip", "curl", "wget", "ssh"}:
            raise AssertionError(f"a real install or connection was asked for: {command}")
        return real_run(command, *args, **kwargs)

    monkeypatch.setattr(vp.subprocess, "run", guarded_run)
    return box


def run_script(vp: ModuleType, *arguments: str) -> int:
    return int(vp.main(list(arguments)))


# =============================================================================================
# The real repository: the format the script reads must be the format the files have
# =============================================================================================


def test_the_scripts_own_guard_stops_a_real_download_and_install(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    """The sandbox itself: what must never run for real fails the test, not the machine."""
    with pytest.raises(AssertionError):
        vp.download("owner/repo", "a" * 40)
    with pytest.raises(AssertionError):
        vp.urllib.request.urlopen("https://example.invalid/")
    with pytest.raises(AssertionError):
        vp.subprocess.run(["uv", "pip", "install", "vtherm-api==0.0.1"])


def test_the_action_and_pyproject_of_this_tree_are_read_without_a_refusal(vp: ModuleType) -> None:
    """A changed format of either file fails here, not in the owner's session."""
    pins = vp.read_pins((REPO / ACTION_PATH).read_text(encoding="utf-8"))
    assert [p.name for p in pins] == [VT, SP]
    for pin in pins:
        assert re.fullmatch(r"\d+\.\d+\.\d+", pin.version)
        assert re.fullmatch(r"[0-9a-f]{40}", pin.commit)
        assert pin.folder == f"{pin.name}-{pin.version}"
    api = vp.read_api_pin((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    assert re.fullmatch(r"\d+\.\d+\.\d+", api)


def test_the_links_the_script_makes_are_the_links_the_action_makes(vp: ModuleType) -> None:
    """CI links ``vendor/custom_components/<name>`` to
    ``../<name>-<version>/custom_components/<name>``; the script's link must be that very text,
    or the deploy script's check never agrees with it."""
    action = (REPO / ACTION_PATH).read_text(encoding="utf-8").replace("\\\n", " ")
    for pin in vp.read_pins(action):
        assert f"ln -s {pin.link} " in re.sub(r"\s+", " ", action) + " "


# =============================================================================================
# Reading the pins
# =============================================================================================


@pytest.mark.parametrize("continued", [False, True])
def test_the_pins_are_read_from_a_fetch_line_also_a_continued_one(
    vp: ModuleType, continued: bool
) -> None:
    pins = vp.read_pins(good_action(continued=continued))
    assert [(p.name, p.version, p.commit) for p in pins] == [
        (VT, VT_VERSION, VT_COMMIT),
        (SP, SP_VERSION, SP_COMMIT),
    ]
    assert pins[0].link == f"../{VT}-{VT_VERSION}/custom_components/{VT}"
    assert pins[1].folder == f"{SP}-{SP_VERSION}"


def test_the_order_of_the_lines_does_not_matter(vp: ModuleType) -> None:
    action = action_text(
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
        fetch_line(VT_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}"),
    )
    assert {p.name: p.version for p in vp.read_pins(action)} == {VT: VT_VERSION, SP: SP_VERSION}


def test_a_commented_out_old_pin_is_not_a_second_pin(vp: ModuleType) -> None:
    old = "# " + fetch_line(VT_REPO, "3" * 40, f"{VT}-12.0.0").lstrip()
    action = action_text(old, fetch_line(VT_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}"))
    action += fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}")
    assert {p.name: p.version for p in vp.read_pins(action)} == {VT: VT_VERSION, SP: SP_VERSION}


def _refused(vp: ModuleType, call: Callable[[], object]) -> str:
    with pytest.raises(vp.Refused) as raised:
        call()
    return str(raised.value)


BAD_ACTIONS = {
    "no fetch line at all": action_text(),
    "SmartPI missing": action_text(fetch_line(VT_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}")),
    "VT missing": action_text(fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}")),
    "VT doubled, the same release": action_text(
        fetch_line(VT_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}"),
        fetch_line(VT_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}"),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "VT twice, contradictory versions": action_text(
        fetch_line(VT_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}"),
        fetch_line(VT_REPO, "3" * 40, f"{VT}-12.0.0"),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "SmartPI doubled": action_text(
        fetch_line(VT_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}"),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
        fetch_line(SP_REPO, "4" * 40, f"{SP}-1.1.3"),
    ),
    "VT from another repository": action_text(
        fetch_line("someone/versatile_thermostat", VT_COMMIT, f"{VT}-{VT_VERSION}"),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "SmartPI from another repository": action_text(
        fetch_line(VT_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}"),
        fetch_line("someone/vtherm_smartpi", SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "the two repositories swapped": action_text(
        fetch_line(SP_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}"),
        fetch_line(VT_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "a short hash": action_text(
        fetch_line(VT_REPO, VT_COMMIT[:7], f"{VT}-{VT_VERSION}"),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "a hash one character short": action_text(
        fetch_line(VT_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}"),
        fetch_line(SP_REPO, SP_COMMIT[:39], f"{SP}-{SP_VERSION}"),
    ),
    "a hash that is not hexadecimal": action_text(
        fetch_line(VT_REPO, "g" * 40, f"{VT}-{VT_VERSION}"),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "a branch name instead of a hash": action_text(
        fetch_line(VT_REPO, "main", f"{VT}-{VT_VERSION}"),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "a version of two numbers": action_text(
        fetch_line(VT_REPO, VT_COMMIT, f"{VT}-13.0"),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "a pre-release version": action_text(
        fetch_line(VT_REPO, VT_COMMIT, f"{VT}-13.0.2-beta.1"),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "a version with a v": action_text(
        fetch_line(VT_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}"),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-v{SP_VERSION}"),
    ),
    "no version at all": action_text(
        fetch_line(VT_REPO, VT_COMMIT, VT),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "VT's folder under SmartPI's repository": action_text(
        fetch_line(SP_REPO, VT_COMMIT, f"{VT}-{VT_VERSION}"),
        fetch_line(SP_REPO, SP_COMMIT, f"{SP}-{SP_VERSION}"),
    ),
    "empty text": "",
}


@pytest.mark.parametrize("action", BAD_ACTIONS.values(), ids=BAD_ACTIONS.keys())
def test_doubtful_pins_in_the_action_are_refused(vp: ModuleType, action: str) -> None:
    assert _refused(vp, lambda: vp.read_pins(action))


def test_the_refusal_names_the_component_and_the_ref(vp: ModuleType) -> None:
    said = _refused(vp, lambda: vp.read_pins(action_text()))
    assert "origin/qas" in said
    assert VT in said


def test_the_api_pin_is_read_from_a_dependency_group(vp: ModuleType) -> None:
    assert vp.read_api_pin(good_pyproject("0.16.1")) == "0.16.1"


def test_the_same_api_pin_in_two_groups_is_one_pin(vp: ModuleType) -> None:
    text = pyproject_text(
        ("test", [f"vtherm-api=={API_VERSION}"]), ("ha", ["x==1.0.0", f"vtherm-api=={API_VERSION}"])
    )
    assert vp.read_api_pin(text) == API_VERSION


def test_a_comment_or_other_table_that_names_a_pin_does_not_count(vp: ModuleType) -> None:
    text = (
        "# once pinned: vtherm-api==0.1.0\n"
        '[project]\nname = "x"\ndependencies = ["vtherm-api==0.2.0"]\n'
        + pyproject_text(("test", [f"vtherm-api=={API_VERSION}"]))
    )
    assert vp.read_api_pin(text) == API_VERSION


BAD_PYPROJECTS = {
    "no dependency groups": '[project]\nname = "x"\n',
    "the pin only in [project]": '[project]\nname = "x"\ndependencies = ["vtherm-api==0.15.0"]\n',
    "no vtherm-api in the groups": pyproject_text(("test", ["ruff==1.0.0"])),
    "two groups, two versions": pyproject_text(
        ("test", ["vtherm-api==0.15.0"]), ("ha", ["vtherm-api==0.14.1"])
    ),
    "a range, not a pin": pyproject_text(("test", ["vtherm-api>=0.15.0"])),
    "a version of two numbers": pyproject_text(("test", ["vtherm-api==0.15"])),
    "a pre-release version": pyproject_text(("test", ["vtherm-api==0.15.0rc1"])),
    "a pin with a marker": pyproject_text(("test", ["vtherm-api==0.15.0; python_version>'3'"])),
    "a text that is not TOML": "[dependency-groups\ntest = [",
    "empty text": "",
}


@pytest.mark.parametrize("text", BAD_PYPROJECTS.values(), ids=BAD_PYPROJECTS.keys())
def test_doubtful_api_pins_are_refused(vp: ModuleType, text: str) -> None:
    assert "origin/qas" in _refused(vp, lambda: vp.read_api_pin(text))


def test_a_group_that_includes_another_group_is_not_a_crash(vp: ModuleType) -> None:
    text = (
        "[dependency-groups]\n"
        f'test = ["vtherm-api=={API_VERSION}"]\n'
        'all = [{include-group = "test"}]\n'
    )
    assert vp.read_api_pin(text) == API_VERSION


# =============================================================================================
# The manifest and the link
# =============================================================================================


@pytest.mark.parametrize(
    "manifest",
    [
        b"",
        b"{not json",
        b"[]",
        b'"13.0.2"',
        b"{}",
        b'{"version": 13}',
        b'{"version": null}',
        b'{"version": ["13.0.2"]}',
        b"\xff\xfe\x00",
    ],
    ids=[
        "empty",
        "broken json",
        "a list",
        "a string",
        "no version",
        "a number",
        "null",
        "a list as version",
        "not text",
    ],
)
def test_a_broken_manifest_has_no_version_and_no_crash(
    sandbox: Sandbox, vp: ModuleType, manifest: bytes
) -> None:
    folder = sandbox.release(VT, VT_VERSION, manifest=manifest)
    assert vp.manifest_version(folder, VT) is None


def test_a_missing_manifest_has_no_version(sandbox: Sandbox, vp: ModuleType) -> None:
    (sandbox.shared / "empty").mkdir()
    assert vp.manifest_version(sandbox.shared / "empty", VT) is None
    assert vp.manifest_version(sandbox.shared / "not-there", VT) is None


def test_a_manifest_says_the_version_it_holds(sandbox: Sandbox, vp: ModuleType) -> None:
    folder = sandbox.release(VT, "9.8.7")
    assert vp.manifest_version(folder, VT) == "9.8.7"
    assert vp.manifest_version(folder, SP) is None  # the other component's manifest is not there


def test_a_link_counts_only_when_it_is_the_pinned_one_and_leads_somewhere(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    pin = sandbox.pin(VT)
    assert not vp.linked(sandbox.shared, pin)  # no link at all
    sandbox.release(VT, VT_VERSION)
    sandbox.link(VT, pin.link)
    assert vp.linked(sandbox.shared, pin)


def test_a_dangling_link_is_not_the_pinned_one(sandbox: Sandbox, vp: ModuleType) -> None:
    pin = sandbox.pin(VT)
    sandbox.link(VT, pin.link)  # the release's folder is not there
    assert not vp.linked(sandbox.shared, pin)


def test_a_link_to_another_release_is_not_the_pinned_one(sandbox: Sandbox, vp: ModuleType) -> None:
    pin = sandbox.pin(VT)
    sandbox.release(VT, VT_VERSION)
    sandbox.release(VT, "12.0.0")
    sandbox.link(VT, f"../{VT}-12.0.0/custom_components/{VT}")
    assert not vp.linked(sandbox.shared, pin)


def test_a_link_to_the_other_component_is_not_the_pinned_one(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.in_line(SP)
    sandbox.link(VT, sandbox.pin(SP).link)
    assert not vp.linked(sandbox.shared, sandbox.pin(VT))


def test_a_real_folder_in_the_links_place_is_not_a_link(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.release(VT, VT_VERSION)
    (sandbox.shared / "custom_components" / VT).mkdir()
    assert not vp.linked(sandbox.shared, sandbox.pin(VT))


# =============================================================================================
# Bringing one component in line: the folder is there
# =============================================================================================


def test_an_existing_release_folder_whose_manifest_agrees_is_linked_not_fetched(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    folder = sandbox.release(VT, VT_VERSION)
    (folder / "mine.txt").write_text("kept")
    before = snapshot(folder)
    vp.bring_vendor(sandbox.shared, sandbox.pin(VT))
    assert sandbox.target(VT) == sandbox.pin(VT).link
    assert vp.linked(sandbox.shared, sandbox.pin(VT))
    assert (sandbox.shared / "custom_components" / VT / "manifest.json").is_file()
    assert snapshot(folder) == before
    assert sandbox.downloads == []
    assert sandbox.leftovers() == []


def test_a_link_to_an_older_release_is_moved_to_the_pinned_one(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.release(VT, "12.0.0")
    sandbox.link(VT, f"../{VT}-12.0.0/custom_components/{VT}")
    sandbox.release(VT, VT_VERSION)
    vp.bring_vendor(sandbox.shared, sandbox.pin(VT))
    assert sandbox.target(VT) == sandbox.pin(VT).link
    assert (sandbox.shared / f"{VT}-12.0.0").is_dir()  # the old release stays for who needs it
    assert sandbox.leftovers() == []


def test_a_dangling_link_is_replaced(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.link(VT, "../gone/custom_components/versatile_thermostat")
    sandbox.release(VT, VT_VERSION)
    vp.bring_vendor(sandbox.shared, sandbox.pin(VT))
    assert vp.linked(sandbox.shared, sandbox.pin(VT))


def test_a_stale_new_link_of_an_earlier_run_does_not_stop_the_next(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.release(VT, VT_VERSION)
    (sandbox.shared / "custom_components" / f".{VT}.new").symlink_to("../elsewhere")
    vp.bring_vendor(sandbox.shared, sandbox.pin(VT))
    assert vp.linked(sandbox.shared, sandbox.pin(VT))
    assert sandbox.leftovers() == []


def test_a_release_folder_whose_manifest_says_another_version_is_refused_and_left(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.release(VT, "12.0.0")
    sandbox.link(VT, f"../{VT}-12.0.0/custom_components/{VT}")
    sandbox.release(VT, VT_VERSION, manifest=json.dumps({"version": "13.0.1"}).encode())
    before = snapshot(sandbox.project)
    said = _refused(vp, lambda: vp.bring_vendor(sandbox.shared, sandbox.pin(VT)))
    assert "13.0.1" in said
    assert snapshot(sandbox.project) == before
    assert sandbox.downloads == []


@pytest.mark.parametrize(
    "manifest",
    [b"{not json", b"", b"{}", b'{"version": 13}'],
    ids=["broken", "empty", "no version", "not a text"],
)
def test_a_release_folder_with_a_broken_manifest_is_refused_and_left(
    sandbox: Sandbox, vp: ModuleType, manifest: bytes
) -> None:
    sandbox.release(VT, VT_VERSION, manifest=manifest)
    sandbox.link(VT, "../old/custom_components/versatile_thermostat")
    before = snapshot(sandbox.project)
    assert _refused(vp, lambda: vp.bring_vendor(sandbox.shared, sandbox.pin(VT)))
    assert snapshot(sandbox.project) == before
    assert sandbox.downloads == []


def test_a_release_folder_without_a_manifest_is_refused_and_left(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    (sandbox.shared / f"{VT}-{VT_VERSION}").mkdir()
    (sandbox.shared / f"{VT}-{VT_VERSION}" / "mine.txt").write_text("kept")
    before = snapshot(sandbox.project)
    assert _refused(vp, lambda: vp.bring_vendor(sandbox.shared, sandbox.pin(VT)))
    assert snapshot(sandbox.project) == before
    assert sandbox.downloads == []


def test_a_release_folder_that_is_a_file_is_refused_and_left(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    (sandbox.shared / f"{VT}-{VT_VERSION}").write_text("not a folder")
    before = snapshot(sandbox.project)
    assert _refused(vp, lambda: vp.bring_vendor(sandbox.shared, sandbox.pin(VT)))
    assert snapshot(sandbox.project) == before
    assert sandbox.downloads == []


def test_a_real_folder_in_the_links_place_is_left_alone_and_refused(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.release(VT, VT_VERSION)
    place = sandbox.shared / "custom_components" / VT
    place.mkdir()
    (place / "manifest.json").write_text('{"version": "mine"}')
    before = snapshot(place)
    said = _refused(vp, lambda: vp.bring_vendor(sandbox.shared, sandbox.pin(VT)))
    assert "left alone" in said
    assert not place.is_symlink()
    assert snapshot(place) == before
    assert sandbox.leftovers() == []


def test_a_file_in_the_links_place_is_not_overwritten_silently(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.release(VT, VT_VERSION)
    place = sandbox.shared / "custom_components" / VT
    place.write_text("mine")
    try:
        vp.bring_vendor(sandbox.shared, sandbox.pin(VT))
    except vp.Refused:
        assert place.read_text() == "mine"
    else:  # a link replaced a stray file: acceptable only as a link to the pinned release
        assert vp.linked(sandbox.shared, sandbox.pin(VT))


def test_the_other_component_is_not_touched(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.in_line(SP)
    sandbox.release(VT, VT_VERSION)
    other = {
        key: value
        for key, value in snapshot(sandbox.shared).items()
        if key.startswith(f"{SP}-") or key == f"custom_components/{SP}"
    }
    vp.bring_vendor(sandbox.shared, sandbox.pin(VT))
    after = snapshot(sandbox.shared)
    assert {k: after[k] for k in other} == other
    assert sandbox.target(SP) == sandbox.pin(SP).link


# =============================================================================================
# Bringing one component in line: the folder is fetched
# =============================================================================================


def test_a_missing_release_is_fetched_by_its_commit_and_appears_whole(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    vp.bring_vendor(sandbox.shared, sandbox.pin(VT))
    assert sandbox.downloads == [(VT_REPO, VT_COMMIT)]
    folder = sandbox.shared / f"{VT}-{VT_VERSION}"
    assert (folder / "custom_components" / VT / "manifest.json").is_file()
    assert (folder / "custom_components" / VT / "__init__.py").read_text() == "# a file\n"
    assert vp.manifest_version(folder, VT) == VT_VERSION
    assert vp.linked(sandbox.shared, sandbox.pin(VT))
    assert sandbox.leftovers() == []


def test_smartpi_is_fetched_from_its_own_repository(sandbox: Sandbox, vp: ModuleType) -> None:
    vp.bring_vendor(sandbox.shared, sandbox.pin(SP))
    assert sandbox.downloads == [(SP_REPO, SP_COMMIT)]
    assert sandbox.target(SP) == sandbox.pin(SP).link


def test_smartpis_tree_says_no_version_and_is_taken_by_its_commit(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    """SmartPI's repository says 0.0.0 at every release: only its zip carries the version."""
    sandbox.remote[(SP_REPO, SP_COMMIT)] = release_archive(SP, "0.0.0", SP_COMMIT)
    vp.bring_vendor(sandbox.shared, sandbox.pin(SP))
    assert sandbox.downloads == [(SP_REPO, SP_COMMIT)]
    assert vp.linked(sandbox.shared, sandbox.pin(SP))
    assert sandbox.leftovers() == []


def test_a_smartpi_folder_that_says_no_version_is_linked_as_it_is(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.release(SP, SP_VERSION, manifest=b'{"version": "0.0.0"}')
    vp.bring_vendor(sandbox.shared, sandbox.pin(SP))
    assert sandbox.downloads == []
    assert vp.linked(sandbox.shared, sandbox.pin(SP))


@pytest.mark.parametrize(
    ("name", "repo", "commit", "says"),
    [(SP, SP_REPO, SP_COMMIT, "0.0.0"), (VT, VT_REPO, VT_COMMIT, VT_VERSION)],
)
def test_the_tree_of_another_commit_leaves_nothing(
    sandbox: Sandbox, vp: ModuleType, name: str, repo: str, commit: str, says: str
) -> None:
    """Its manifest may say what the pinned one does — SmartPI's always does —: GitHub names the
    archive's folder after the commit, and that one is not the pinned."""
    sandbox.remote[(repo, commit)] = release_archive(name, says, "0" * 40)
    before = snapshot(sandbox.shared)
    said = _refused(vp, lambda: vp.bring_vendor(sandbox.shared, sandbox.pin(name)))
    assert f"not {sandbox.pin(name).folder}" in said
    assert snapshot(sandbox.shared) == before


@pytest.mark.parametrize("version", ["1.2.0", "0.0.1", "0.0", ""])
def test_smartpis_tree_of_another_version_leaves_nothing(
    sandbox: Sandbox, vp: ModuleType, version: str
) -> None:
    sandbox.remote[(SP_REPO, SP_COMMIT)] = release_archive(SP, version, SP_COMMIT)
    before = snapshot(sandbox.shared)
    said = _refused(vp, lambda: vp.bring_vendor(sandbox.shared, sandbox.pin(SP)))
    assert f"not {SP}-{SP_VERSION}" in said
    assert snapshot(sandbox.shared) == before


def _top(archive: tarfile.TarFile, top: str, name: str = "files.txt") -> None:
    add(archive, f"{top}/{name}", b"x")


def _second_top(archive: tarfile.TarFile, top: str) -> None:
    add(
        archive,
        "other-top/custom_components/versatile_thermostat/manifest.json",
        b'{"version": "13.0.2"}',
    )


def _loose_file(archive: tarfile.TarFile, top: str) -> None:
    add(archive, "loose.txt", b"a loose file beside the top folder")


def _escape_up(archive: tarfile.TarFile, top: str) -> None:
    add(archive, f"{top}/../../escaped.txt", b"out")


def _escape_one_up(archive: tarfile.TarFile, top: str) -> None:
    add(archive, "../escaped.txt", b"out")


def _escape_deep(archive: tarfile.TarFile, top: str) -> None:
    add(archive, f"{top}/a/../../../../escaped.txt", b"out")


def _escape_by_link(archive: tarfile.TarFile, top: str) -> None:
    info = tarfile.TarInfo(f"{top}/leaving")
    info.type = tarfile.SYMTYPE
    info.linkname = "../../../../outside"
    archive.addfile(info)


def _escape_by_absolute_link(archive: tarfile.TarFile, top: str) -> None:
    info = tarfile.TarInfo(f"{top}/leaving")
    info.type = tarfile.SYMTYPE
    info.linkname = "/etc"
    archive.addfile(info)


def _write_through_link(archive: tarfile.TarFile, top: str) -> None:
    info = tarfile.TarInfo(f"{top}/leaving")
    info.type = tarfile.SYMTYPE
    info.linkname = "../.."
    archive.addfile(info)
    add(archive, f"{top}/leaving/escaped.txt", b"out")


def _device_file(archive: tarfile.TarFile, top: str) -> None:
    info = tarfile.TarInfo(f"{top}/null")
    info.type = tarfile.CHRTYPE
    archive.addfile(info)


def _hardlink_out(archive: tarfile.TarFile, top: str) -> None:
    info = tarfile.TarInfo(f"{top}/hard")
    info.type = tarfile.LNKTYPE
    info.linkname = "../../../outside"
    archive.addfile(info)


def _fails_clean(sandbox: Sandbox, vp: ModuleType, name: str = VT, *, said: str = "") -> None:
    """The fetch was refused, nothing is left of it, and what was there is as it was."""
    before = snapshot(sandbox.tmp)
    pin = sandbox.pin(name)
    message = _refused(vp, lambda: vp.bring_vendor(sandbox.shared, pin))
    assert said in message
    assert (
        snapshot(sandbox.tmp) == before
    )  # no folder, no work folder, no file outside, link as it was
    assert sandbox.leftovers() == []


def test_a_network_error_leaves_nothing_and_the_old_link(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.release(VT, "12.0.0")
    sandbox.link(VT, f"../{VT}-12.0.0/custom_components/{VT}")
    sandbox.network_error = OSError("connection reset")
    _fails_clean(sandbox, vp, said="could not be fetched")
    assert sandbox.target(VT) == f"../{VT}-12.0.0/custom_components/{VT}"


def test_a_missing_commit_at_github_leaves_nothing(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.remote.clear()  # a 404
    _fails_clean(sandbox, vp, said="could not be fetched")


@pytest.mark.parametrize(
    "packed",
    [b"", b"not an archive at all", b"\x1f\x8b" + b"\x00" * 30],
    ids=["empty answer", "text", "a gzip header and nothing"],
)
def test_an_answer_that_is_not_an_archive_leaves_nothing(
    sandbox: Sandbox, vp: ModuleType, packed: bytes
) -> None:
    sandbox.remote[(VT_REPO, VT_COMMIT)] = packed
    _fails_clean(sandbox, vp)


def test_a_cut_off_archive_leaves_nothing(sandbox: Sandbox, vp: ModuleType) -> None:
    whole = release_archive(
        VT, VT_VERSION, VT_COMMIT, extra=lambda a, t: add(a, f"{t}/big", os.urandom(200_000))
    )
    sandbox.remote[(VT_REPO, VT_COMMIT)] = whole[: len(whole) // 2]
    _fails_clean(sandbox, vp)


def test_an_archive_with_damaged_content_leaves_nothing(sandbox: Sandbox, vp: ModuleType) -> None:
    whole = bytearray(release_archive(VT, VT_VERSION, VT_COMMIT))
    middle = len(whole) // 2
    whole[middle : middle + 8] = b"\xde\xad\xbe\xef" * 2
    sandbox.remote[(VT_REPO, VT_COMMIT)] = bytes(whole)
    _fails_clean(sandbox, vp)


def test_a_tar_that_is_not_compressed_leaves_nothing(sandbox: Sandbox, vp: ModuleType) -> None:
    plain = gzip.decompress(release_archive(VT, VT_VERSION, VT_COMMIT))
    sandbox.remote[(VT_REPO, VT_COMMIT)] = plain
    _fails_clean(sandbox, vp)


def test_an_empty_archive_leaves_nothing(sandbox: Sandbox, vp: ModuleType) -> None:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz"):
        pass
    sandbox.remote[(VT_REPO, VT_COMMIT)] = buffer.getvalue()
    _fails_clean(sandbox, vp, said=f"not {VT}-{VT_VERSION}")


def test_two_top_folders_leave_nothing(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.remote[(VT_REPO, VT_COMMIT)] = release_archive(
        VT, VT_VERSION, VT_COMMIT, extra=_second_top
    )
    _fails_clean(sandbox, vp, said=f"not {VT}-{VT_VERSION}")


def test_a_loose_file_beside_the_top_folder_leaves_nothing(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.remote[(VT_REPO, VT_COMMIT)] = release_archive(
        VT, VT_VERSION, VT_COMMIT, extra=_loose_file
    )
    _fails_clean(sandbox, vp, said=f"not {VT}-{VT_VERSION}")


@pytest.mark.parametrize("version", ["13.0.1", "14.0.0", "13.0.2-beta.1", "", "0", "0.0.0"])
def test_a_manifest_with_another_version_leaves_nothing(
    sandbox: Sandbox, vp: ModuleType, version: str
) -> None:
    sandbox.remote[(VT_REPO, VT_COMMIT)] = release_archive(VT, version, VT_COMMIT)
    _fails_clean(sandbox, vp, said=f"not {VT}-{VT_VERSION}")


def test_a_release_of_the_other_component_under_this_commit_leaves_nothing(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    """What came is SmartPI's tree where VT's was asked for: its manifest is not VT's."""
    sandbox.remote[(VT_REPO, VT_COMMIT)] = release_archive(SP, SP_VERSION, VT_COMMIT)
    _fails_clean(sandbox, vp, said=f"not {VT}-{VT_VERSION}")


@pytest.mark.parametrize(
    "manifest",
    [b"{broken", b"{}", b'{"version": 13}', b'{"version": null}'],
    ids=["broken", "no version", "a number", "null"],
)
def test_a_broken_manifest_in_the_archive_leaves_nothing(
    sandbox: Sandbox, vp: ModuleType, manifest: bytes
) -> None:
    sandbox.remote[(VT_REPO, VT_COMMIT)] = release_archive(VT, None, VT_COMMIT, manifest=manifest)
    _fails_clean(sandbox, vp)


def test_an_archive_without_a_manifest_leaves_nothing(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.remote[(VT_REPO, VT_COMMIT)] = release_archive(VT, None, VT_COMMIT)
    _fails_clean(sandbox, vp)


@pytest.mark.parametrize(
    "extra",
    [
        _escape_up,
        _escape_one_up,
        _escape_deep,
        _escape_by_link,
        _escape_by_absolute_link,
        _write_through_link,
        _hardlink_out,
    ],
)
def test_a_path_that_leaves_the_folder_is_refused_and_leaves_nothing(
    sandbox: Sandbox, vp: ModuleType, extra: Callable[[tarfile.TarFile, str], None]
) -> None:
    """The release is good in every other way: only the one member makes it refused."""
    sandbox.remote[(VT_REPO, VT_COMMIT)] = release_archive(VT, VT_VERSION, VT_COMMIT, extra=extra)
    _fails_clean(sandbox, vp)
    assert not list(sandbox.tmp.rglob("escaped.txt"))


def test_a_device_file_in_the_archive_is_not_made(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.remote[(VT_REPO, VT_COMMIT)] = release_archive(
        VT, VT_VERSION, VT_COMMIT, extra=_device_file
    )
    folder = sandbox.shared / f"{VT}-{VT_VERSION}"
    try:
        vp.bring_vendor(sandbox.shared, sandbox.pin(VT))
    except vp.Refused:
        assert not folder.exists()
    else:
        assert not (folder / "null").exists() or (folder / "null").is_file()
    assert sandbox.leftovers() == []


def test_a_failed_fetch_of_one_component_does_not_touch_the_other(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.in_line(SP)
    sandbox.remote[(VT_REPO, VT_COMMIT)] = b"garbage"
    other = snapshot(sandbox.shared / f"{SP}-{SP_VERSION}")
    _fails_clean(sandbox, vp)
    assert sandbox.target(SP) == sandbox.pin(SP).link
    assert snapshot(sandbox.shared / f"{SP}-{SP_VERSION}") == other


def test_a_fetch_that_fails_after_a_good_one_on_the_same_vendor_keeps_the_good_one(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    vp.bring_vendor(sandbox.shared, sandbox.pin(SP))
    sandbox.remote[(VT_REPO, VT_COMMIT)] = b"garbage"
    before = snapshot(sandbox.tmp)
    assert _refused(vp, lambda: vp.bring_vendor(sandbox.shared, sandbox.pin(VT)))
    assert snapshot(sandbox.tmp) == before
    assert vp.linked(sandbox.shared, sandbox.pin(SP))


# =============================================================================================
# Pytest processes
# =============================================================================================


def test_no_process_no_tests(sandbox: Sandbox, vp: ModuleType) -> None:
    assert vp.tests_running() is False


@pytest.mark.parametrize(
    "command",
    [
        ["python", "-m", "pytest", "-q"],
        ["/x/.venv/bin/python", "-m", "pytest", "tests/core"],
        ["/x/.venv/bin/pytest", "-q"],
        ["pytest"],
        ["scripts/env.sh", "python", "-m", "pytest"],
    ],
    ids=["python -m", "venv python", "venv pytest", "bare", "through env.sh"],
)
def test_a_pytest_in_this_worktree_counts(
    sandbox: Sandbox, vp: ModuleType, command: list[str]
) -> None:
    sandbox.process("4242", command, sandbox.root)
    assert vp.tests_running() is True


@pytest.mark.parametrize(
    "command",
    [
        ["python", "-X", "dev", "-m", "pytest", "-q"],
        ["python", "-W", "error", "-m", "pytest"],
        ["python", "-m", "coverage", "run", "-m", "pytest"],
    ],
    ids=["-X dev", "-W error", "under coverage"],
)
def test_a_pytest_started_with_interpreter_options_counts(
    sandbox: Sandbox, vp: ModuleType, command: list[str]
) -> None:
    """The word ``pytest`` is not always among the first four words of the command."""
    sandbox.process("4243", command, sandbox.root)
    assert vp.tests_running() is True


def test_a_pytest_in_another_worktree_or_the_main_folder_counts(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.process("11", ["python", "-m", "pytest"], sandbox.project / ".claude/worktrees/other")
    assert vp.tests_running() is True


def test_a_pytest_in_the_main_folder_counts(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.process("12", ["python", "-m", "pytest"], sandbox.project)
    assert vp.tests_running() is True


def test_a_pytest_in_a_subfolder_of_the_project_counts(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.process("13", ["pytest"], sandbox.project / "frontend")
    assert vp.tests_running() is True


def test_a_pytest_elsewhere_does_not_count(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.process("21", ["python", "-m", "pytest"], sandbox.tmp / "elsewhere")
    assert vp.tests_running() is False


def test_a_pytest_in_a_folder_named_like_the_project_does_not_count(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.process("22", ["python", "-m", "pytest"], sandbox.tmp / "project-other")
    sandbox.process("23", ["python", "-m", "pytest"], sandbox.tmp)
    assert vp.tests_running() is False


def test_another_process_in_the_project_does_not_count(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.process("31", ["python", "scripts/vendor_pins.py"], sandbox.root)
    sandbox.process("32", ["/bin/bash"], sandbox.project)
    sandbox.process("33", ["python", "-m", "http.server"], sandbox.root)
    assert vp.tests_running() is False


def test_a_process_whose_files_cannot_be_read_does_not_count_and_does_not_crash(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.process("41", ["python", "-m", "pytest"], None)  # no cwd to read
    (sandbox.proc / "42").mkdir()  # no cmdline either
    (sandbox.proc / "43").mkdir()
    (sandbox.proc / "43" / "cmdline").mkdir()  # a cmdline that cannot be read as a file
    (sandbox.proc / "44").mkdir()
    (sandbox.proc / "44" / "cmdline").write_bytes(b"")  # a process with no command at all
    (sandbox.proc / "44" / "cwd").symlink_to(sandbox.root)
    (sandbox.proc / "45").mkdir()
    (sandbox.proc / "45" / "cmdline").write_bytes(b"python\0-m\0pytest\0")
    (sandbox.proc / "45" / "cwd").symlink_to(sandbox.tmp / "gone-since")  # a dangling cwd
    assert vp.tests_running() is False


def test_entries_of_proc_that_are_not_processes_do_not_count(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.process("self", ["python", "-m", "pytest"], sandbox.root)
    sandbox.process("net", ["pytest"], sandbox.root)
    assert vp.tests_running() is False


def test_one_readable_pytest_among_unreadable_processes_is_found(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.process("51", ["python", "-m", "pytest"], None)
    (sandbox.proc / "52").mkdir()
    sandbox.process("53", ["python", "-m", "pytest"], sandbox.root)
    assert vp.tests_running() is True


# =============================================================================================
# The whole run
# =============================================================================================


def put_all_in_line(sandbox: Sandbox) -> None:
    sandbox.in_line(VT)
    sandbox.in_line(SP)


def asked_nothing(sandbox: Sandbox) -> None:
    """Neither a release was downloaded nor the api installed."""
    assert sandbox.downloads == []
    assert sandbox.installs == []


def tree(sandbox: Sandbox) -> dict[str, Any]:
    return snapshot(sandbox.tmp)


def test_in_line_says_so_and_changes_nothing(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    put_all_in_line(sandbox)
    before = tree(sandbox)
    for arguments in ([], ["--apply"]):
        assert run_script(vp, *arguments) == 0
        out = capsys.readouterr()
        assert "In line with qas" in out.out
        assert f"{VT} {VT_VERSION}" in out.out
        assert f"{SP} {SP_VERSION}" in out.out
        assert f"vtherm_api {API_VERSION}" in out.out
        assert out.err == ""
    assert tree(sandbox) == before
    asked_nothing(sandbox)


def test_qas_is_fetched_before_its_files_are_read_and_nothing_else_is_read(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    put_all_in_line(sandbox)
    assert run_script(vp) == 0
    words = [call[0] for call in sandbox.git_calls]
    assert words[0] == "fetch"
    assert "origin" in sandbox.git_calls[0]
    assert any("qas" in w for w in sandbox.git_calls[0])
    assert set(words[1:]) == {"show"}
    shown = {call[1] for call in sandbox.git_calls if call[0] == "show"}
    assert shown == {f"origin/qas:{ACTION_PATH}", "origin/qas:pyproject.toml"}
    assert not any(w in {"push", "merge", "reset", "checkout", "pull", "commit"} for w in words)


def test_without_apply_it_says_what_differs_and_changes_nothing_exit_1(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    sandbox.in_line(SP)  # VT is not linked, vtherm_api is of another version
    sandbox.installed = "0.14.1"
    before = tree(sandbox)
    assert run_script(vp) == 1
    out = capsys.readouterr()
    assert f"{VT}: qas pins {VT_VERSION}" in out.out
    assert SP not in out.out.split("vtherm_api")[0].replace("--apply", "")  # SmartPI is in line
    assert f"qas pins {API_VERSION}" in out.out
    assert "0.14.1" in out.out
    assert "--apply" in out.out  # says how to bring it in line
    assert out.err == ""
    assert tree(sandbox) == before
    asked_nothing(sandbox)


def test_only_the_api_differs(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    put_all_in_line(sandbox)
    sandbox.installed = None  # not installed at all
    before = tree(sandbox)
    assert run_script(vp) == 1
    out = capsys.readouterr().out
    assert "vtherm_api" in out
    assert "none" in out
    assert VT not in out.replace("vtherm_api", "")
    assert tree(sandbox) == before
    assert sandbox.installs == []


def test_an_api_newer_than_the_pin_differs_too(sandbox: Sandbox, vp: ModuleType) -> None:
    put_all_in_line(sandbox)
    sandbox.installed = "0.16.0"
    assert run_script(vp) == 1
    assert run_script(vp, "--apply") == 0
    assert sandbox.installs == [API_VERSION]  # the pin, not the newest


def test_a_dangling_link_counts_as_differing(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    put_all_in_line(sandbox)
    sandbox.link(VT, sandbox.pin(VT).link)
    (sandbox.shared / f"{VT}-{VT_VERSION}" / "custom_components" / VT / "manifest.json").unlink()
    (sandbox.shared / f"{VT}-{VT_VERSION}" / "custom_components" / VT).rmdir()
    assert not (sandbox.shared / "custom_components" / VT).exists()
    assert run_script(vp) == 1
    assert VT in capsys.readouterr().out


def test_a_link_to_another_release_counts_as_differing_and_apply_moves_it(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    put_all_in_line(sandbox)
    sandbox.release(VT, "12.0.0")
    sandbox.link(VT, f"../{VT}-12.0.0/custom_components/{VT}")
    assert run_script(vp) == 1
    assert sandbox.target(VT) == f"../{VT}-12.0.0/custom_components/{VT}"
    assert run_script(vp, "--apply") == 0
    assert sandbox.target(VT) == sandbox.pin(VT).link
    assert run_script(vp) == 0


def test_no_link_at_all_is_brought_in_line_by_apply(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    sandbox.release(VT, VT_VERSION)
    sandbox.release(SP, SP_VERSION)
    assert run_script(vp, "--apply") == 0
    out = capsys.readouterr().out
    assert f"{VT}: now {VT_VERSION}" in out
    assert f"{SP}: now {SP_VERSION}" in out
    assert sandbox.downloads == []
    assert run_script(vp) == 0


def test_apply_fetches_what_is_missing_links_it_and_installs_the_api(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    sandbox.installed = "0.14.1"
    assert run_script(vp, "--apply") == 0
    out = capsys.readouterr().out
    assert sandbox.downloads == [(VT_REPO, VT_COMMIT), (SP_REPO, SP_COMMIT)]
    assert sandbox.installs == [API_VERSION]
    assert f"vtherm_api: now {API_VERSION}" in out
    assert sandbox.target(VT) == sandbox.pin(VT).link
    assert sandbox.target(SP) == sandbox.pin(SP).link
    assert sandbox.leftovers() == []
    # the worktree reaches them through the shared vendor
    assert (sandbox.root / "vendor/custom_components" / VT / "manifest.json").is_file()
    assert run_script(vp) == 0


def test_the_other_component_is_not_touched_by_apply(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.in_line(SP)
    keep = {k: v for k, v in tree(sandbox).items() if SP in k}
    assert run_script(vp, "--apply") == 0
    after = tree(sandbox)
    assert {k: after[k] for k in keep} == keep
    assert sandbox.downloads == [(VT_REPO, VT_COMMIT)]
    assert sandbox.installs == []  # the api is in line, so it is not installed again


def test_the_api_is_installed_only_where_the_version_differs(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    sandbox.installed = API_VERSION
    assert run_script(vp, "--apply") == 0  # vendor differs, the api does not
    assert sandbox.installs == []


def test_the_api_alone_is_installed_where_only_it_differs(sandbox: Sandbox, vp: ModuleType) -> None:
    put_all_in_line(sandbox)
    sandbox.installed = None
    before = snapshot(sandbox.shared)
    assert run_script(vp, "--apply") == 0
    assert sandbox.installs == [API_VERSION]
    assert sandbox.downloads == []
    assert snapshot(sandbox.shared) == before


def test_a_failed_install_is_refused(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    put_all_in_line(sandbox)
    sandbox.installed = "0.14.1"
    sandbox.install_error = "no matching distribution"
    assert run_script(vp, "--apply") == 2
    out = capsys.readouterr()
    assert out.err.startswith("Refused: ")
    assert "no matching distribution" in out.err
    assert f"vtherm_api: now {API_VERSION}" not in out.out
    assert sandbox.installed == "0.14.1"


def test_the_real_install_asks_for_the_pinned_version_of_this_interpreter(
    vp: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[list[str]] = []

    def fake(command: list[str], *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        asked.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(vp.subprocess, "run", fake)
    vp.install_api("0.15.0")
    assert len(asked) == 1
    assert asked[0][:3] == ["uv", "pip", "install"]
    assert "vtherm-api==0.15.0" in asked[0]
    assert sys.executable in asked[0]


def test_the_real_install_refuses_a_failure_and_says_why(
    vp: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake(command: list[str], *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 1, "", "  no such version  ")

    monkeypatch.setattr(vp.subprocess, "run", fake)
    with pytest.raises(vp.Refused, match="no such version"):
        vp.install_api("0.15.0")


def test_a_failed_fetch_of_vt_stops_the_run_nothing_installed(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    sandbox.release(VT, "12.0.0")
    sandbox.link(VT, f"../{VT}-12.0.0/custom_components/{VT}")
    sandbox.installed = "0.14.1"
    sandbox.remote[(VT_REPO, VT_COMMIT)] = b"garbage"
    before = tree(sandbox)
    assert run_script(vp, "--apply") == 2
    assert capsys.readouterr().err.startswith("Refused: ")
    assert tree(sandbox) == before
    assert sandbox.installs == []


def test_a_network_error_in_the_run_is_a_refusal_not_a_crash(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    sandbox.network_error = TimeoutError("timed out")
    sandbox.installed = "0.14.1"
    before = tree(sandbox)
    assert run_script(vp, "--apply") == 2
    assert "Refused: " in capsys.readouterr().err
    assert tree(sandbox) == before
    assert sandbox.installs == []


def test_a_real_folder_in_the_links_place_refuses_the_run(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    sandbox.in_line(SP)
    sandbox.release(VT, VT_VERSION)
    place = sandbox.shared / "custom_components" / VT
    place.mkdir()
    (place / "mine.txt").write_text("mine")
    sandbox.installed = "0.14.1"
    before = snapshot(place)
    assert run_script(vp) == 1  # reported as differing
    assert run_script(vp, "--apply") == 2
    assert "left alone" in capsys.readouterr().err
    assert snapshot(place) == before
    assert not place.is_symlink()
    assert sandbox.installs == []
    assert sandbox.target(SP) == sandbox.pin(SP).link


def test_a_release_folder_of_another_version_refuses_the_run_and_is_left(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    put_all_in_line(sandbox)
    sandbox.link(VT, "../old/custom_components/versatile_thermostat")
    folder = sandbox.shared / f"{VT}-{VT_VERSION}"
    (folder / "custom_components" / VT / "manifest.json").write_text('{"version": "13.0.0"}')
    sandbox.installed = "0.14.1"
    before = tree(sandbox)
    assert run_script(vp, "--apply") == 2
    assert "13.0.0" in capsys.readouterr().err
    assert tree(sandbox) == before
    assert sandbox.installs == []
    assert sandbox.downloads == []


def test_a_missing_vendor_is_refused(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    (sandbox.root / "vendor").unlink()
    assert run_script(vp, "--apply") == 2
    assert "Refused: vendor/ is missing" in capsys.readouterr().err
    asked_nothing(sandbox)


def test_a_dangling_vendor_link_is_refused(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    (sandbox.root / "vendor").unlink()
    (sandbox.root / "vendor").symlink_to(sandbox.tmp / "nowhere")
    assert run_script(vp, "--apply") == 2
    assert "vendor/ is missing" in capsys.readouterr().err
    assert not (sandbox.tmp / "nowhere").exists()


def test_a_vendor_that_is_a_file_is_refused(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    (sandbox.root / "vendor").unlink()
    (sandbox.root / "vendor").write_text("a file")
    assert run_script(vp, "--apply") == 2
    assert "Refused: " in capsys.readouterr().err


# --- doubtful pins in a whole run: refused, nothing changed, whatever the flag -----------------


@pytest.mark.parametrize("flag", [[], ["--apply"]])
@pytest.mark.parametrize("action", BAD_ACTIONS.values(), ids=BAD_ACTIONS.keys())
def test_doubtful_pins_refuse_the_run_and_change_nothing(
    sandbox: Sandbox,
    vp: ModuleType,
    capsys: pytest.CaptureFixture[str],
    action: str,
    flag: list[str],
) -> None:
    sandbox.action = action
    sandbox.installed = "0.14.1"
    before = tree(sandbox)
    assert run_script(vp, *flag) == 2
    out = capsys.readouterr()
    assert out.err.startswith("Refused: ")
    assert "origin/qas" in out.err
    assert tree(sandbox) == before
    asked_nothing(sandbox)


@pytest.mark.parametrize("flag", [[], ["--apply"]])
@pytest.mark.parametrize("text", BAD_PYPROJECTS.values(), ids=BAD_PYPROJECTS.keys())
def test_doubtful_api_pins_refuse_the_run_and_change_nothing(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str], text: str, flag: list[str]
) -> None:
    sandbox.pyproject = text
    before = tree(sandbox)
    assert run_script(vp, *flag) == 2
    assert capsys.readouterr().err.startswith("Refused: ")
    assert tree(sandbox) == before
    asked_nothing(sandbox)


def test_a_failed_git_fetch_is_a_refusal_and_nothing_is_read_or_changed(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    """An old ``origin/qas`` is never used in place of the real one: no fetch, no pins."""
    sandbox.fetch_error = "could not resolve host"
    before = tree(sandbox)
    for arguments in ([], ["--apply"]):
        assert run_script(vp, *arguments) == 2
        assert "could not resolve host" in capsys.readouterr().err
    assert [call[0] for call in sandbox.git_calls] == ["fetch", "fetch"]
    assert tree(sandbox) == before
    asked_nothing(sandbox)


def test_the_pins_of_the_working_folder_are_never_read(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    """A branch that moves a pin has no owner's word yet: only ``origin/qas`` counts."""
    action = sandbox.root / ACTION_PATH
    action.parent.mkdir(parents=True)
    action.write_text(
        action_text(
            fetch_line(VT_REPO, "9" * 40, f"{VT}-99.0.0"),
            fetch_line(SP_REPO, "8" * 40, f"{SP}-98.0.0"),
        )
    )
    (sandbox.root / "pyproject.toml").write_text(good_pyproject("99.0.0"))
    put_all_in_line(sandbox)
    assert run_script(vp) == 0
    assert "99.0.0" not in capsys.readouterr().out
    assert run_script(vp, "--apply") == 0
    asked_nothing(sandbox)


# --- the tests' own processes ----------------------------------------------------------------


def test_apply_waits_while_tests_run_in_the_project_nothing_changes(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    sandbox.installed = "0.14.1"
    sandbox.process(
        "777", ["python", "-m", "pytest", "-q"], sandbox.project / ".claude/worktrees/another"
    )
    before = tree(sandbox)
    assert run_script(vp, "--apply") == 2
    assert "tests are running" in capsys.readouterr().err
    assert tree(sandbox) == before
    asked_nothing(sandbox)


def test_a_report_without_apply_is_given_while_tests_run(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    sandbox.process("777", ["pytest"], sandbox.root)
    assert run_script(vp) == 1
    assert VT in capsys.readouterr().out


def test_a_pytest_elsewhere_does_not_stop_apply(sandbox: Sandbox, vp: ModuleType) -> None:
    sandbox.process("778", ["python", "-m", "pytest"], sandbox.tmp / "elsewhere")
    sandbox.process("779", ["pytest"], None)  # whose files cannot be read
    assert run_script(vp, "--apply") == 0
    assert vp.linked(sandbox.shared, sandbox.pin(VT))


def test_the_tests_are_looked_for_after_the_report_but_before_any_change(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    """Even a link that only needs moving (no download) waits for the tests to end."""
    sandbox.release(VT, VT_VERSION)
    sandbox.in_line(SP)
    sandbox.process("780", ["pytest"], sandbox.project)
    assert run_script(vp, "--apply") == 2
    assert not (sandbox.shared / "custom_components" / VT).is_symlink()
    assert "Refused: " in capsys.readouterr().err


# --- the command line --------------------------------------------------------------------------


def test_an_unknown_argument_is_refused_before_anything_is_done(
    sandbox: Sandbox, vp: ModuleType
) -> None:
    before = tree(sandbox)
    with pytest.raises(SystemExit) as raised:
        vp.main(["--force"])
    assert raised.value.code == 2
    assert sandbox.git_calls == []
    assert tree(sandbox) == before


def test_a_refusal_goes_to_standard_error_alone(
    sandbox: Sandbox, vp: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    sandbox.action = ""
    assert vp.main([]) == 2
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.startswith("Refused: ")
    assert out.err.count("\n") == 1


# =============================================================================================
# With real git, on local repositories only: the pins come from origin/qas after a fetch
# =============================================================================================


def _git(where: Path, *words: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(where), *words], capture_output=True, text=True, check=True
    )
    return done.stdout


@pytest.fixture
def real_git(
    sandbox: Sandbox, vp: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Callable[..., None]:
    """The sandbox's worktree made a real repository whose origin is a local bare one."""
    for name, value in {
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
        "GIT_TERMINAL_PROMPT": "0",
    }.items():
        monkeypatch.setenv(name, value)
    bare = sandbox.tmp / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "qas", str(bare)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "qas", str(sandbox.root)], check=True)
    _git(sandbox.root, "remote", "add", "origin", str(bare))
    assert "://" not in _git(sandbox.root, "remote", "get-url", "origin")  # a path, never a host

    def commit(
        where: Path, action: str | None, pyproject: str | None, *, push: bool = True
    ) -> None:
        for name, text in ((ACTION_PATH, action), ("pyproject.toml", pyproject)):
            if text is not None:
                path = where / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
                _git(where, "add", name)
        _git(where, "commit", "-q", "-m", "pins", "--allow-empty")
        if push:
            _git(where, "push", "-q", "origin", "qas")

    monkeypatch.setattr(
        vp, "git", sandbox.real_git
    )  # the script's own git, on the local repository
    return commit


def test_the_pins_come_from_origin_qas_after_a_fetch_not_from_the_working_folder(
    sandbox: Sandbox,
    vp: ModuleType,
    real_git: Callable[..., None],
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = sandbox.root
    old_action = action_text(
        fetch_line(VT_REPO, "5" * 40, f"{VT}-12.0.0"), fetch_line(SP_REPO, "6" * 40, f"{SP}-1.0.2")
    )
    real_git(root, old_action, good_pyproject("0.14.1"))
    # what qas holds on GitHub meanwhile: pushed from another clone, not yet in this one
    other = sandbox.tmp / "other"
    subprocess.run(["git", "clone", "-q", str(sandbox.tmp / "origin.git"), str(other)], check=True)
    real_git(other, good_action(), good_pyproject())
    # this folder's own files move to pins nobody approved
    (root / ACTION_PATH).write_text(
        action_text(
            fetch_line(VT_REPO, "7" * 40, f"{VT}-99.0.0"),
            fetch_line(SP_REPO, "8" * 40, f"{SP}-98.0.0"),
        )
    )
    (root / "pyproject.toml").write_text(good_pyproject("99.0.0"))
    sandbox.in_line(SP)
    sandbox.installed = API_VERSION
    assert run_script(vp) == 1
    out = capsys.readouterr().out
    assert f"{VT}: qas pins {VT_VERSION}" in out  # the newest of origin/qas, fetched now
    assert "99.0.0" not in out
    assert "12.0.0" not in out
    assert f"{SP}: qas pins" not in out  # SmartPI is in line with origin/qas
    assert "vtherm_api: qas pins" not in out
    asked_nothing(sandbox)
    # and with --apply the release of origin/qas is fetched by its commit
    assert run_script(vp, "--apply") == 0
    assert sandbox.downloads == [(VT_REPO, VT_COMMIT)]
    assert sandbox.installs == []


def test_a_repository_without_an_origin_is_refused(
    sandbox: Sandbox,
    vp: ModuleType,
    real_git: Callable[..., None],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _git(sandbox.root, "remote", "remove", "origin")
    before = snapshot(sandbox.shared)
    assert run_script(vp, "--apply") == 2
    assert capsys.readouterr().err.startswith("Refused: git fetch failed")
    assert snapshot(sandbox.shared) == before
    asked_nothing(sandbox)


def test_a_qas_without_the_action_file_is_refused(
    sandbox: Sandbox,
    vp: ModuleType,
    real_git: Callable[..., None],
    capsys: pytest.CaptureFixture[str],
) -> None:
    real_git(sandbox.root, None, good_pyproject())
    assert run_script(vp, "--apply") == 2
    assert capsys.readouterr().err.startswith("Refused: git show failed")
    asked_nothing(sandbox)


def test_a_qas_without_pyproject_is_refused(
    sandbox: Sandbox,
    vp: ModuleType,
    real_git: Callable[..., None],
    capsys: pytest.CaptureFixture[str],
) -> None:
    real_git(sandbox.root, good_action(), None)
    assert run_script(vp, "--apply") == 2
    assert capsys.readouterr().err.startswith("Refused: git show failed")
    asked_nothing(sandbox)
