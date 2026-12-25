"""The test deployment (P55, W39): the files come from GitHub's ``qas``, never from a local copy.

Every run here is of a copy of the script (``scripts/deploy_test.sh``) whose addresses are
replaced by ``file://`` stand-ins; the real script is only ever read as text. GitHub stands in as
bare git repositories (the project's ``qas``, and VT's and SmartPI's upstreams with light and
annotated release tags); a stand-in ``git`` and a stand-in ``curl`` come first on ``PATH``. **The
mark** means a real ``git`` or ``curl`` would have been handed a real address (``github.com``,
``api.github.com``, anything that is not ``file://`` where an address stands): the stand-in ``git``
leaves it on any such address and the stand-in ``curl`` where it is called with no answer given.
No test may leave it (N8); every run helper checks.

The helpers below are imported by ``tests/test_deploy_releases.py``:

- ``_deploy_root(tmp_path, ...)`` -> ``Deploy``: the root with the copy of the script, ``vendor/``
  links of CI's form, ``local.env``, a key, the stand-in host, the stand-in project (``d.project``,
  ``Project``: ``commit(files=, remove=, links=, gitlinks=)``, ``head()``, ``tree()``, ``read()``,
  ``files()``) and upstreams (``d.upstream``, ``Upstream``: ``tag()``, ``delete_tag()``,
  ``commit()``, ``tag_commit()``), and the stand-in ``git`` and ``curl`` (``d.git_calls()``,
  ``d.curl_calls()``, ``d.ssh_calls()``, ``d.answer()``, ``d.behave()``, ``d.set_action()``).
- ``action_text(vt, smartpi, extra=...)`` and ``Pin`` (``d.pins``) write a ``action.yml``.
- ``_go``, ``_dry``, ``_deploy`` run the copy (the mark is checked after each);
  ``_refused(d, ..., mode="dry"|"deploy", contains=(...))`` asserts a refusal's outcome.
- ``_record``, ``_kept``, ``_listing``, ``_expected_stream``, ``_assert_the_stream``,
  ``_tmp_entries``, ``_snapshot``; the autouse fixture ``no_run_reached_a_real_address`` (import
  it by name into the module).
"""

from __future__ import annotations

import atexit
import functools
import io
import json
import os
import re
import shutil
import signal
import subprocess
import tarfile
import tempfile
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/deploy_test.sh"  # the real script: only ever read as text, never run
GIT = shutil.which("git")  # the real git, found before any stand-in is put on a PATH
BRANCH = "qas"
VT = "versatile_thermostat"
SMARTPI = "vtherm_smartpi"
COMPONENT_NAMES = (VT, SMARTPI)
SCRIPT_PATH = "scripts/deploy_test.sh"
ACTION_PATH = ".github/actions/test-env/action.yml"
PLUGIN = "custom_components/vtherm_smart_boiler"
SIM = "sim/custom_components"
HA_VERSION = "2026.1.1"
ALL_COMPONENTS = [
    "vtherm_smart_boiler",
    "versatile_thermostat",
    "vtherm_smartpi",
    "boiler_sim",
    "opentherm_gw",
    "j4_faults",
]
FIXED_HASH = "0123456789abcdef0123456789abcdef01234567"


def deployed_paths(config: str = "configuration") -> list[str]:
    """The paths a deploy takes from the commit."""
    return [
        "devenv/compose.yaml",
        "devenv/compose.vendored.yaml",
        f"devenv/config/{config}.yaml",
        PLUGIN,
        f"{SIM}/boiler_sim",
        f"{SIM}/opentherm_gw",
        f"{SIM}/j4_faults",
    ]


# --- The real git, used by the tests' own set-up only -----------------------------------------


def _plain_env() -> dict[str, str]:
    """The calling environment without any git variable, and no global or system git
    configuration: a test's own git never depends on the machine's settings."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_CONFIG_GLOBAL"] = "/dev/null"
    env["GIT_CONFIG_SYSTEM"] = "/dev/null"
    return env


def _identity_env(when: int = 1_700_000_000) -> dict[str, str]:
    return {
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_AUTHOR_DATE": f"{when} +0000",
        "GIT_COMMITTER_DATE": f"{when} +0000",
    }


def _git(
    *arguments: str, input_bytes: bytes | None = None, env: dict[str, str] | None = None
) -> str:
    """The real git on a local folder, with an invented identity; the output, stripped."""
    assert GIT, "git is needed for the deploy tests"
    done = subprocess.run(
        [GIT, *arguments],
        capture_output=True,
        input=input_bytes,
        env={**_plain_env(), **_identity_env(), **(env or {})},
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr.decode(errors="replace")
    return done.stdout.decode().strip()


def _blob(mode: str, path: str, data: bytes) -> bytes:
    if mode == "160000":
        return f"M 160000 {data.decode()} {path}\n".encode()
    return f"M {mode} inline {path}\ndata {len(data)}\n".encode() + data + b"\n"


def _commit_on(
    git_dir: Path,
    branch: str,
    *,
    files: Iterable[tuple[str, str, bytes]] = (),
    deletes: Iterable[str] = (),
    message: str = "change",
    when: int = 1_700_000_000,
) -> str:
    """One commit on ``branch`` of a bare repository by ``git fast-import``: ``files`` are
    (mode, path, data) — mode 100644, 100755, 120000 (data: the link's target) or 160000 (data:
    the commit's hash) — ``deletes`` paths (a folder goes whole). The new commit's hash."""
    ref = f"refs/heads/{branch}"
    probe = subprocess.run(
        [str(GIT), f"--git-dir={git_dir}", "rev-parse", "--verify", "--quiet", ref],
        capture_output=True,
        text=True,
        env=_plain_env(),
        check=False,
    )
    parent = probe.stdout.strip()
    text = message.encode()
    stream = bytearray(f"commit {ref}\n".encode())
    stream += f"committer Test <test@example.invalid> {when} +0000\n".encode()
    stream += f"data {len(text)}\n".encode() + text + b"\n"
    if parent:
        stream += f"from {parent}\n".encode()
    for path in deletes:
        stream += f"D {path}\n".encode()
    for mode, path, data in files:
        stream += _blob(mode, path, data)
    _git(f"--git-dir={git_dir}", "fast-import", "--quiet", input_bytes=bytes(stream))
    return _git(f"--git-dir={git_dir}", "rev-parse", ref)


def _tar_files(data: bytes) -> dict[str, tuple[str, bytes]]:
    """A tar stream's regular files and links: path -> (git mode, content or link target)."""
    found: dict[str, tuple[str, bytes]] = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for member in archive:
            if member.isreg():
                handle = archive.extractfile(member)
                assert handle
                mode = "100755" if member.mode & 0o111 else "100644"
                found[member.name] = (mode, handle.read())
            elif member.issym():
                found[member.name] = ("120000", member.linkname.encode())
    return found


# --- The stand-ins for GitHub: the templates, built once per process ---------------------------


@dataclass(frozen=True)
class Pin:
    """One component's pin as the tests' ``action.yml`` states it."""

    name: str
    owner: str
    version: str
    commit: str
    tag: str  # the release's tag upstream
    annotated: bool  # whether that tag is an annotated one

    @property
    def folder(self) -> str:
        return f"{self.name}-{self.version}"

    @property
    def link_target(self) -> str:
        return f"../{self.folder}/custom_components/{self.name}"

    def line(self, *, split: bool = False) -> str:
        """The ``fetch`` line; ``split``: the folder on the next line after a backslash."""
        head = f"fetch {self.owner}/{self.name} {self.commit}"
        if split:
            return f"{head} \\\n          {self.folder}"
        return f"{head} {self.folder}"


@dataclass(frozen=True)
class Template:
    folder: Path
    project: Path  # a bare repository: branch qas, the HEAD files of the deployed paths
    upstream: Path  # <owner>/<name> bare repositories
    pins: dict[str, Pin]


UPSTREAM_OWNERS = {VT: "vt-author", SMARTPI: "smartpi-author"}
UPSTREAM_RELEASES = {VT: ("12.1.1", "v12.1.1", True), SMARTPI: ("1.1.3", "1.1.3", False)}


def _init_bare(path: Path, branch: str) -> None:
    _git("init", "-q", "--bare", "-b", branch, str(path))


@functools.cache
def _template() -> Template:
    folder = Path(tempfile.mkdtemp(prefix="deploy-template-"))
    atexit.register(shutil.rmtree, folder, True)
    assert GIT, "git is needed for the deploy tests"
    project = folder / "project.git"
    _init_bare(project, BRANCH)
    archive = subprocess.run(
        [
            GIT,
            "-C",
            str(ROOT),
            "archive",
            "--format=tar",
            "HEAD",
            "--",
            "devenv/compose.yaml",
            "devenv/compose.vendored.yaml",
            "devenv/config",
            PLUGIN,
            SIM,
        ],
        capture_output=True,
        env=_plain_env(),
        timeout=60,
        check=False,
    )
    assert archive.returncode == 0, archive.stderr.decode(errors="replace")
    files = [(mode, path, data) for path, (mode, data) in _tar_files(archive.stdout).items()]
    _commit_on(project, BRANCH, files=files, message="the files of the deployed paths")
    pins: dict[str, Pin] = {}
    for name in COMPONENT_NAMES:
        owner = UPSTREAM_OWNERS[name]
        version, tag, annotated = UPSTREAM_RELEASES[name]
        bare = folder / "upstream" / owner / name
        bare.parent.mkdir(parents=True, exist_ok=True)
        _init_bare(bare, "main")
        manifest = json.dumps({"domain": name, "version": version}).encode()
        commit = _commit_on(
            bare,
            "main",
            files=[("100644", f"custom_components/{name}/manifest.json", manifest)],
            message=f"release {version}",
        )
        if annotated:
            _git(f"--git-dir={bare}", "tag", "-a", "-m", f"release {version}", tag, commit)
        else:
            _git(f"--git-dir={bare}", "tag", tag, commit)
        pins[name] = Pin(name, owner, version, commit, tag, annotated)
    return Template(folder, project, folder / "upstream", pins)


def action_text(
    vt: Pin | None, smartpi: Pin | None, *, extra: str = "", split_vt: bool = True
) -> str:
    """A ``.github/actions/test-env/action.yml`` as CI's is shaped: a ``fetch`` function, one
    ``fetch`` line per component (VT's split by a backslash), the ``ln -s`` lines, ``extra``
    lines at the end of the script. A component given as None has no line."""
    lines = [
        "name: Test environment",
        "runs:",
        "  using: composite",
        "  steps:",
        "    - name: VT and SmartPI by their release commits",
        "      shell: bash",
        "      run: |",
        "        set -euo pipefail",
        "        fetch() {  # repository, the full commit, the folder under vendor/",
        '          local repo="$1" commit="$2" folder="$3"',
        '          mkdir -p "vendor/$folder"',
        '          curl -fsSL "https://example.invalid/$repo/archive/$commit.tar.gz" \\',
        '            | tar -xz -C "vendor/$folder" --strip-components=1',
        "        }",
        "        mkdir -p vendor/custom_components",
    ]
    for pin, split in ((vt, split_vt), (smartpi, False)):
        if pin:
            lines.append("        " + pin.line(split=split))
    for pin in (vt, smartpi):
        if pin:
            lines.append(f"        ln -s {pin.link_target} \\")
            lines.append(f"          vendor/custom_components/{pin.name}")
    if extra:
        lines.extend("        " + line for line in extra.splitlines())
    return "\n".join(lines) + "\n"


# --- The stand-in tools ------------------------------------------------------------------------

_STANDIN_HEADER = """#!/bin/sh
LOG='@LOG@'
BEHAVE='@BEHAVE@'
MARK='@MARK@'
REAL='@REAL@'
ANSWERS='@ANSWERS@'
n=1
while ! mkdir "$LOG/$n" 2>/dev/null; do n=$((n + 1)); done
call="$LOG/$n"
if [ "$#" -gt 0 ]; then printf '%s\\0' "$@" > "$call/args"; else : > "$call/args"; fi
env -0 > "$call/env"
pwd > "$call/cwd"
"""

_GIT_STANDIN = (
    _STANDIN_HEADER
    + """
for arg in "$@"; do
    case "$arg" in
        file://*) ;;
        *://* | *github.com*)
            printf 'git %s\\n' "$arg" >> "$MARK"
            echo "stand-in git: a real address was given: $arg" >&2
            exit 97
            ;;
    esac
done
sub=
last=
skip=0
for arg in "$@"; do
    last=$arg
    if [ -n "$sub" ]; then continue; fi
    if [ "$skip" = 1 ]; then skip=0; continue; fi
    case "$arg" in
        -c) skip=1 ;;
        --*=*) ;;
        *) sub=$arg ;;
    esac
done
if [ "$sub" = clone ] && [ -f "$BEHAVE/clone" ]; then
    read -r kind value < "$BEHAVE/clone"
    case "$kind" in
        fail)
            echo "fatal: unable to access the repository" >&2
            exit "${value:-128}"
            ;;
        none) exit 0 ;;
        half)
            mkdir -p "$last"
            echo 'ref: refs/heads/qas' > "$last/HEAD"
            exit 0
            ;;
        prompt)
            printf "Username for 'https://host.invalid': "
            printf "Username for 'https://host.invalid': " >&2
            exit "${value:-128}"
            ;;
        sleep)
            mkdir -p "$last"
            echo partial > "$last/partial"
            : > "$BEHAVE/clone.started"
            exec sleep "${value:-30}"
            ;;
        delay) sleep "$value" ;;
        children)
            mkdir -p "$last"
            : > "$BEHAVE/clone.started"
            (
                trap '' TERM INT HUP
                i=0
                while [ "$i" -lt "${value:-40}" ]; do
                    echo late > "$last/late.$i" 2> /dev/null
                    i=$((i + 1))
                    sleep 0.1
                done
                : > "$BEHAVE/clone.child-done"
            ) > /dev/null 2>&1 &
            wait
            exit 0
            ;;
        say)
            if [ -f "$BEHAVE/clone-stdout" ]; then cat "$BEHAVE/clone-stdout"; fi
            if [ -f "$BEHAVE/clone-stderr" ]; then cat "$BEHAVE/clone-stderr" >&2; fi
            exit "${value:-128}"
            ;;
    esac
fi
if [ "$sub" = fetch ] && [ -f "$BEHAVE/fetch" ]; then
    read -r kind value < "$BEHAVE/fetch"
    case "$kind" in
        fail)
            echo "fatal: unable to access the repository" >&2
            exit "${value:-128}"
            ;;
    esac
fi
if [ "$sub" = ls-remote ] && [ -d "$BEHAVE/ls-remote" ]; then
    address=
    for arg in "$@"; do
        case "$arg" in file://*) address=$arg ;; esac
    done
    answer="$BEHAVE/ls-remote/${address##*/}"
    if [ -f "$answer" ]; then
        { read -r code; cat; } < "$answer"
        exit "$code"
    fi
fi
if [ "$sub" = rev-parse ]; then
    case "$last" in
        *'^{commit}') answer="$BEHAVE/answer-commit" ;;
        *'^{tree}') answer="$BEHAVE/answer-tree" ;;
        *) answer= ;;
    esac
    if [ -n "$answer" ] && [ -f "$answer" ]; then
        { read -r code; cat; } < "$answer"
        exit "$code"
    fi
fi
if [ "$sub" = clone ] && [ -f "$BEHAVE/after-clone-replace" ]; then
    "$REAL" "$@"
    code=$?
    if [ "$code" = 0 ]; then
        commit=$("$REAL" --git-dir="$last" rev-parse refs/heads/qas)
        empty=$("$REAL" --git-dir="$last" mktree < /dev/null)
        decoy=$(GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.invalid \\
            GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.invalid \\
            "$REAL" --git-dir="$last" commit-tree "$empty" -m decoy)
        "$REAL" --git-dir="$last" replace "$commit" "$decoy"
    fi
    exit "$code"
fi
exec "$REAL" "$@"
"""
)

_CURL_STANDIN = (
    _STANDIN_HEADER
    + """
out=
addr=
prev=
format=
for arg in "$@"; do
    if [ "$prev" = -o ]; then out=$arg; prev=; continue; fi
    if [ "$prev" = -w ]; then format=$arg; prev=; continue; fi
    case "$arg" in
        -o | -w) prev=$arg ;;
        *://*) addr=$arg ;;
    esac
done
key=
case "$addr" in
    https://api.github.com/repos/*/releases/latest)
        key=${addr#https://api.github.com/repos/}
        key=${key%/releases/latest}
        ;;
esac
dir="$ANSWERS/$key"
if [ -z "$key" ] || [ ! -d "$dir" ]; then
    printf 'curl %s\\n' "$*" >> "$MARK"
    echo "stand-in curl: no answer given for: $addr" >&2
    exit 97
fi
if [ -f "$dir/delay" ]; then sleep "$(cat "$dir/delay")"; fi
code=0
if [ -f "$dir/exit" ]; then code=$(cat "$dir/exit"); fi
if [ -f "$dir/status" ]; then
    status=$(cat "$dir/status")
elif [ "$code" = 0 ]; then
    status=200
else
    status=000
fi
if [ "$code" = 0 ] && [ -n "$out" ]; then
    if [ -f "$dir/body" ]; then cat "$dir/body" > "$out"; else : > "$out"; fi
fi
if [ "$format" = '%{http_code}' ]; then printf '%s' "$status"; fi
exit "$code"
"""
)

_SSH_STANDIN = """#!/bin/sh
echo "ssh $*" >> '@SSH_LOG@'
for last; do :; done
exec sh -c "$last"
"""

_OTHER_REMOTE_STANDIN = """#!/bin/sh
echo "@NAME@ $*" >> '@SSH_LOG@'
exit 97
"""


def _fill(text: str, **values: object) -> str:
    for key, value in values.items():
        text = text.replace(f"@{key.upper()}@", str(value))
    return text


_BASES: list[Path] = []  # every deploy root's base made in this process: no mark may be left


class Call(NamedTuple):
    """One call a stand-in recorded: its arguments, the environment it saw, its folder."""

    args: list[str]
    env: dict[str, str]
    cwd: str

    @property
    def clean_env(self) -> dict[str, str]:
        """What the caller gave, without what the shell that runs the stand-in adds itself."""
        return {k: v for k, v in self.env.items() if k not in {"PWD", "OLDPWD", "SHLVL", "_"}}

    @property
    def settings(self) -> list[str]:
        """The ``-c name=value`` settings that stand before the subcommand."""
        found: list[str] = []
        index = 0
        while index + 1 < len(self.args) and self.args[index] == "-c":
            found.append(self.args[index + 1])
            index += 2
        return found

    @property
    def subcommand(self) -> str:
        index = 2 * len(self.settings)
        while (
            index < len(self.args) and self.args[index].startswith("--") and "=" in self.args[index]
        ):
            index += 1
        return self.args[index] if index < len(self.args) else ""

    @property
    def last(self) -> str:
        return self.args[-1] if self.args else ""


def release_json(tag: str, *, draft: bool = False, prerelease: bool = False) -> str:
    """The body of GitHub's ``releases/latest`` answer, as far as the deploy reads it."""
    return json.dumps({"tag_name": tag, "name": tag, "draft": draft, "prerelease": prerelease})


class Project:
    """The stand-in for the project's repository on GitHub: a bare repository, branch ``qas``."""

    def __init__(self, git_dir: Path) -> None:
        self.git_dir = git_dir
        self.address = f"file://{git_dir}"
        self._clock = 1_700_000_100

    def head(self, branch: str = BRANCH) -> str:
        return _git(f"--git-dir={self.git_dir}", "rev-parse", f"refs/heads/{branch}")

    def tree(self, commit: str | None = None, *, branch: str = BRANCH) -> str:
        return _git(
            f"--git-dir={self.git_dir}", "rev-parse", f"{commit or self.head(branch)}^{{tree}}"
        )

    def branch(self, name: str, at: str | None = None) -> str:
        """A new branch ``name`` at ``at`` (qas's head by default); the commit it points to."""
        target = at or self.head()
        _git(f"--git-dir={self.git_dir}", "update-ref", f"refs/heads/{name}", target)
        return target

    def move(self, name: str, to: str) -> None:
        """Move a branch to a commit, whatever it was: what it held before is no longer its."""
        _git(f"--git-dir={self.git_dir}", "update-ref", f"refs/heads/{name}", to)

    def commit(
        self,
        *,
        files: dict[str, str | bytes] | None = None,
        executable: Iterable[str] = (),
        remove: Iterable[str] = (),
        links: dict[str, str] | None = None,
        gitlinks: dict[str, str] | None = None,
        message: str = "a change",
        branch: str = BRANCH,
    ) -> str:
        """A new commit on ``branch`` (``qas``) on top of its head: files written
        (``executable``: mode 100755), paths removed (a folder whole), links (mode 120000) and
        gitlinks (mode 160000) made. Returns the new commit's hash."""
        self._clock += 1
        entries: list[tuple[str, str, bytes]] = []
        modes = set(executable)
        for path, data in (files or {}).items():
            body = data.encode() if isinstance(data, str) else data
            entries.append(("100755" if path in modes else "100644", path, body))
        for path, target in (links or {}).items():
            entries.append(("120000", path, target.encode()))
        for path, commit in (gitlinks or {}).items():
            entries.append(("160000", path, commit.encode()))
        return _commit_on(
            self.git_dir,
            branch,
            files=entries,
            deletes=list(remove),
            message=message,
            when=self._clock,
        )

    def read(self, path: str, commit: str | None = None) -> bytes:
        found = subprocess.run(
            [
                str(GIT),
                f"--git-dir={self.git_dir}",
                "cat-file",
                "blob",
                f"{commit or self.head()}:{path}",
            ],
            capture_output=True,
            env=_plain_env(),
            timeout=60,
            check=True,
        )
        return found.stdout

    def files(self, paths: Iterable[str], commit: str | None = None) -> dict[str, bytes]:
        """The regular files under ``paths`` in a commit (the head unless given)."""
        done = subprocess.run(
            [
                str(GIT),
                f"--git-dir={self.git_dir}",
                "archive",
                "--format=tar",
                commit or self.head(),
                "--",
                *paths,
            ],
            capture_output=True,
            env=_plain_env(),
            timeout=60,
            check=True,
        )
        return {path: data for path, (_mode, data) in _tar_files(done.stdout).items()}


class Upstream:
    """The stand-ins for VT's and SmartPI's repositories: bare repositories under one base."""

    def __init__(self, base: Path, pins: dict[str, Pin]) -> None:
        self.base = base
        self.address = f"file://{base}"
        self.pins = pins
        self._clock = 1_700_000_100

    def git_dir(self, name: str, owner: str | None = None, repo: str | None = None) -> Path:
        pin = self.pins[name]
        return self.base / (owner or pin.owner) / (repo or pin.name)

    def commit(self, name: str, message: str = "after the release") -> str:
        """A new commit on the upstream's main branch; its hash."""
        self._clock += 1
        return _commit_on(
            self.git_dir(name),
            "main",
            files=[("100644", "NOTES.txt", message.encode())],
            message=message,
            when=self._clock,
        )

    def tag(
        self,
        name: str,
        tag: str,
        *,
        commit: str | None = None,
        annotated: bool = False,
        force: bool = False,
    ) -> None:
        target = commit or self.pins[name].commit
        gd = f"--git-dir={self.git_dir(name)}"
        flags = ["-f"] if force else []
        if annotated:
            _git(gd, "tag", *flags, "-a", "-m", f"release {tag}", tag, target)
        else:
            _git(gd, "tag", *flags, tag, target)

    def delete_tag(self, name: str, tag: str) -> None:
        _git(f"--git-dir={self.git_dir(name)}", "tag", "-d", tag)

    def tag_commit(self, name: str, tag: str) -> str:
        return _git(f"--git-dir={self.git_dir(name)}", "rev-parse", f"refs/tags/{tag}^{{commit}}")


@dataclass
class Deploy:
    """One test's world: the deploy root with a copy of the script, the stand-in host, the stand-in
    GitHub and the stand-in ``git`` and ``curl``. ``base`` holds everything of the test."""

    base: Path
    root: Path
    script: Path
    instance: Path
    log: Path  # what the stand-in docker was asked
    project: Project
    upstream: Upstream
    pins: dict[str, Pin]
    script_text: str
    notes: dict[str, str] = field(default_factory=dict)

    @property
    def repository(self) -> str:
        return self.project.address

    @property
    def standin(self) -> Path:
        return self.base / "standin"

    @property
    def ssh_log(self) -> Path:
        return self.standin / "ssh.log"

    @property
    def mark_file(self) -> Path:
        return self.standin / "mark"

    @property
    def tmp(self) -> Path:
        return self.root / ".tmp"

    def calls(self, tool: str) -> list[Call]:
        folder = self.standin / tool
        found: list[Call] = []
        for entry in sorted((p for p in folder.iterdir() if p.is_dir()), key=lambda p: int(p.name)):
            raw = (entry / "args").read_bytes()
            args = [item.decode() for item in raw.split(b"\0")[:-1]] if raw else []
            env: dict[str, str] = {}
            for item in (entry / "env").read_bytes().split(b"\0"):
                if item:
                    key, _, value = item.decode().partition("=")
                    env[key] = value
            found.append(Call(args, env, (entry / "cwd").read_text().strip()))
        return found

    def git_calls(self) -> list[Call]:
        return self.calls("git")

    def curl_calls(self) -> list[Call]:
        return self.calls("curl")

    def ssh_calls(self) -> list[str]:
        if not self.ssh_log.exists():
            return []
        return self.ssh_log.read_text(encoding="utf-8").splitlines()

    def network_calls(self) -> int:
        """How many times a stand-in ``git`` or ``curl`` ran."""
        return len(self.git_calls()) + len(self.curl_calls())

    def answer(
        self,
        name: str,
        *,
        tag: str | None = None,
        body: str | bytes | None = None,
        status: str | None = None,
        code: int = 0,
        delay: float = 0,
        owner: str | None = None,
        repo: str | None = None,
    ) -> None:
        """What the stand-in ``curl`` answers for a component's ``releases/latest``: the body
        (a release naming ``tag``, or the text given), the HTTP status it prints, its exit code
        and a delay in seconds. Without ``status``: 200 (000 where the exit code is not 0)."""
        pin = self.pins[name]
        folder = self.standin / "answers" / (owner or pin.owner) / (repo or pin.name)
        folder.mkdir(parents=True, exist_ok=True)
        if tag is not None:
            body = release_json(tag)
        if body is not None:
            data = body.encode() if isinstance(body, str) else body
            (folder / "body").write_bytes(data)
        for key, value in (("status", status), ("exit", code or None), ("delay", delay or None)):
            path = folder / key
            if value is None:
                path.unlink(missing_ok=True)
            else:
                path.write_text(f"{value}\n", encoding="utf-8")

    def forget_answer(self, name: str) -> None:
        pin = self.pins[name]
        shutil.rmtree(self.standin / "answers" / pin.owner / pin.name, ignore_errors=True)

    def behave(self, kind: str, text: str) -> None:
        """Make the stand-in ``git`` misbehave for one kind of call: ``clone`` (text:
        ``fail 128``, ``half`` (exit 0, a folder with only ``HEAD``), ``none`` (exit 0, nothing
        made), ``prompt 128``, ``sleep 30`` (half a folder, then asleep), ``delay 2`` (then a
        real clone)), ``answer-commit`` or
        ``answer-tree`` (text: the exit code, a line break, then what ``rev-parse`` prints) or
        ``after-clone-replace`` (any text: the cloned head is replaced by another commit)."""
        (self.standin / "behave" / kind).write_text(text, encoding="utf-8")

    def commit_answer(self, which: str, printed: str, code: int = 0) -> None:
        self.behave(f"answer-{which}", f"{code}\n{printed}")

    def clone_says(self, stderr: str | bytes, *, stdout: str | bytes = "", code: int = 128) -> None:
        """The stand-in ``git`` fails the clone with ``code``, having printed exactly these
        bytes on its two streams (a clone that goes wrong in git's own words)."""
        for stream, text in (("stdout", stdout), ("stderr", stderr)):
            data = text.encode() if isinstance(text, str) else text
            (self.standin / "behave" / f"clone-{stream}").write_bytes(data)
        self.behave("clone", f"say {code}")

    def ls_remote(self, name: str, lines: str, code: int = 0) -> None:
        """What the stand-in ``git`` prints (and exits with) for ``ls-remote`` of a component's
        upstream: the lines as given, instead of the stand-in repository's own refs. Needed where
        the commit must be one the stand-in upstream cannot hold (the real pins' commits)."""
        folder = self.standin / "behave" / "ls-remote"
        folder.mkdir(exist_ok=True)
        (folder / self.pins[name].name).write_text(f"{code}\n{lines}", encoding="utf-8")

    def check_mark(self, *, expect: bool = False) -> None:
        if expect:
            assert self.mark_file.exists(), "the stand-in did not leave the mark"
            self.mark_file.unlink()
        else:
            assert not self.mark_file.exists(), (
                "a real address reached a stand-in: " + self.mark_file.read_text(encoding="utf-8")
            )

    def set_action(self, text: str) -> str:
        return self.project.commit(files={ACTION_PATH: text}, message="the pins")

    def add_instance(self, number: int) -> Path:
        """A second (third ...) stand-in instance named in ``local.env``."""
        folder = self.base / f"instance{number}"
        folder.mkdir()
        (folder / ".vtherm-smart-boiler-test-ha").write_text("", encoding="utf-8")
        local = self.root / "devenv/local.env"
        local.write_text(
            local.read_text(encoding="utf-8") + f"TEST_HA_DIR_{number}='{folder}'\n",
            encoding="utf-8",
        )
        return folder


def _script_copy(text: str, repository: str, upstream_git: str) -> str:
    """The script with its addresses replaced by ``file://`` stand-ins: the lines
    ``REPOSITORY=``, ``UPSTREAM_GIT=`` and ``GIT_PROTOCOLS=``; ``BRANCH`` and ``UPSTREAM_API``
    stay as they are."""
    for name in ("REPOSITORY", "BRANCH", "GIT_PROTOCOLS", "UPSTREAM_GIT", "UPSTREAM_API"):
        found = re.findall(rf"^{name}='[^']*'$", text, flags=re.MULTILINE)
        assert len(found) == 1, f"the script has no single line {name}='...' (W39.2 not merged?)"
    for name, value in (
        ("REPOSITORY", repository),
        ("GIT_PROTOCOLS", "file"),
        ("UPSTREAM_GIT", upstream_git),
    ):
        assert "'" not in value
        text = re.sub(rf"^{name}='[^']*'$", f"{name}='{value}'", text, flags=re.MULTILINE)
    return text


# What the stand-ins' own tests run instead of the script: they test the stand-ins, not the script,
# so they stand on a file that only has the five settings the interface names.
STAND_IN_SCRIPT = """#!/usr/bin/env bash
set -euo pipefail
REPOSITORY='https://github.com/example-owner/example-repository'
BRANCH='qas'
GIT_PROTOCOLS='https'
UPSTREAM_GIT='https://github.com'
UPSTREAM_API='https://api.github.com'
exit 0
"""


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _executable(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


def _deploy_root(
    tmp_path: Path,
    *,
    vendor: bool = True,
    root_parent: Path | None = None,
    local_env: str | None = None,
    test_ha_dir: str | None = None,
    extra_env: str = "",
    key: bool = True,
    action: str | None = None,
    script_source: str | None = None,
) -> Deploy:
    """The deploy's world in ``tmp_path``: the copy of the script as the root's
    ``scripts/deploy_test.sh`` (and as the same file in the stand-in project's ``qas``, with the
    ``action.yml`` of ``action``, by default the two well-formed pins), ``vendor/`` links of CI's
    form onto stub folders (with ``vendor``), ``devenv/local.env`` (naming an instance folder
    here, or ``local_env``), a dummy key (with ``key``), and the stand-in ``ssh``, ``docker``,
    ``git`` and ``curl`` in ``tmp_path/bin``. The stand-in ``curl`` answers, for each component,
    that its newest release is the pin's own. Nothing connects anywhere. ``root_parent``: a folder
    to put the root in (``root_parent/root``)."""
    template = _template()
    base = tmp_path
    _BASES.append(base)
    gh = base / "gh"
    shutil.copytree(template.project, gh / "project.git")
    shutil.copytree(template.upstream, gh / "upstream")
    project = Project(gh / "project.git")
    upstream = Upstream(gh / "upstream", template.pins)
    source = script_source if script_source is not None else SCRIPT.read_text(encoding="utf-8")
    text = _script_copy(source, project.address, upstream.address)
    root = (root_parent or base) / "root"
    script = root / "scripts/deploy_test.sh"
    _write(root, "scripts/deploy_test.sh", text)
    pins = template.pins
    if vendor:
        (root / "vendor/custom_components").mkdir(parents=True)
        for name in COMPONENT_NAMES:
            pin = pins[name]
            stub = root / "vendor" / pin.folder / "custom_components" / name
            _write(stub, "manifest.json", '{"version": "vendored"}')
            _write(stub, "__init__.py", "")
            _write(stub, "__pycache__/stub.cpython-314.pyc", "compiled")
            (root / "vendor/custom_components" / name).symlink_to(pin.link_target)
    instance = base / "instance"
    instance.mkdir()
    (instance / ".vtherm-smart-boiler-test-ha").write_text("", encoding="utf-8")
    directory = test_ha_dir if test_ha_dir is not None else str(instance)
    _write(
        root,
        "devenv/local.env",
        local_env
        if local_env is not None
        else (
            f"TEST_HA_HOST=host.invalid\nTEST_HA_SSH_USER=nobody\nTEST_HA_DIR='{directory}'\n"
            + extra_env
        ),
    )
    if key:
        _write(root, "devenv/ssh/id_ed25519", "not a key\n")
    standin = base / "standin"
    for tool in ("git", "curl"):
        (standin / tool).mkdir(parents=True)
    (standin / "behave").mkdir()
    (standin / "answers").mkdir()
    bin_dir = base / "bin"
    bin_dir.mkdir()
    ssh_log = standin / "ssh.log"
    values = {
        "behave": standin / "behave",
        "mark": standin / "mark",
        "real": GIT or "git",
        "answers": standin / "answers",
        "ssh_log": ssh_log,
    }
    _executable(bin_dir / "git", _fill(_GIT_STANDIN, log=standin / "git", **values))
    _executable(bin_dir / "curl", _fill(_CURL_STANDIN, log=standin / "curl", **values))
    _executable(bin_dir / "ssh", _fill(_SSH_STANDIN, **values))
    for name in ("scp", "rsync", "sftp"):
        _executable(bin_dir / name, _fill(_OTHER_REMOTE_STANDIN, name=name, **values))
    log = base / "docker.log"
    _executable(bin_dir / "docker", f'#!/bin/sh\necho "$@" >> "{log}"\n')
    deploy = Deploy(base, root, script, instance, log, project, upstream, pins, text)
    project.commit(
        files={
            SCRIPT_PATH: text,
            ACTION_PATH: action if action is not None else action_text(pins[VT], pins[SMARTPI]),
        },
        message="the script and the pins",
    )
    for name in COMPONENT_NAMES:
        deploy.answer(name, tag=pins[name].tag)
    return deploy


# --- Running it ---------------------------------------------------------------------------------


def _run_env(d: Deploy, env: dict[str, str] | None, path: str | None) -> dict[str, str]:
    run_env = _plain_env()
    run_env["PATH"] = path or f"{d.base / 'bin'}{os.pathsep}{os.environ['PATH']}"
    run_env.update(env or {})
    return run_env


def _skip_unless_the_instance_path_is_plain(d: Deploy) -> None:
    """Skip a test that deploys to the stand-in instance where the instance's path (under the
    checkout's ``.tmp/pytest``) is not one the script accepts for ``TEST_HA_DIR``."""
    if re.fullmatch(r"[A-Za-z0-9._/-]+", str(d.instance)):
        return
    local_env = (d.root / "devenv/local.env").read_text(encoding="utf-8")
    if str(d.instance) in local_env:
        pytest.skip(f"the stand-in instance's path is not a plain one: {d.instance}")


def _go(
    d: Deploy,
    *arguments: str,
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
    path: str | None = None,
    script: Path | None = None,
    expect_mark: bool = False,
    timeout: float = 120,
) -> subprocess.CompletedProcess[str]:
    """Run the copy of the script with the stand-ins first in PATH, no git variable of the calling
    environment, and ``env`` added. The mark is checked after: none may be left (or, with
    ``expect_mark``, one must be, and it is taken away). A real deploy to the stand-in instance
    is skipped where the instance's path is not a plain one (the script's own check of
    ``TEST_HA_DIR``: letters, digits, ``.``, ``_``, ``/``, ``-``), as in a checkout whose folder
    holds a space."""
    if "--dry-run" not in arguments:
        _skip_unless_the_instance_path_is_plain(d)
    result = subprocess.run(
        ["bash", str(script or d.script), *arguments],
        capture_output=True,
        text=True,
        env=_run_env(d, env, path),
        cwd=cwd,
        timeout=timeout,
        check=False,
    )
    d.check_mark(expect=expect_mark)
    return result


def _dry(d: Deploy, *arguments: str, **kwargs: object) -> subprocess.CompletedProcess[str]:
    return _go(d, "--dry-run", *arguments, **kwargs)  # type: ignore[arg-type]


def _deploy(d: Deploy, *arguments: str, **kwargs: object) -> subprocess.CompletedProcess[str]:
    """A real deploy (to the stand-in host) with the Home Assistant version given."""
    return _go(d, "--ha", HA_VERSION, *arguments, **kwargs)  # type: ignore[arg-type]


def _env(instance: Path) -> dict[str, str]:
    lines = (instance / ".env").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines)


def _snapshot(base: Path) -> dict[str, object]:
    found: dict[str, object] = {}
    for path in sorted(base.rglob("*")):
        key = str(path.relative_to(base))
        if path.is_symlink():
            found[key] = ("link", os.readlink(path))
        elif path.is_dir():
            found[key] = ("dir",)
        else:
            found[key] = (path.read_bytes(), path.stat().st_mtime_ns)
    return found


def _tmp_entries(d: Deploy) -> list[str]:
    """What is in the root's ``.tmp/`` (nothing where it is not a folder)."""
    if d.tmp.is_dir() and not d.tmp.is_symlink():
        return sorted(p.name for p in d.tmp.iterdir())
    return []


def _refused(
    d: Deploy,
    *arguments: str,
    mode: str = "deploy",
    contains: Iterable[str] = (),
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
    tmp: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run (``mode``: ``deploy`` or ``dry``) and assert a refusal's outcome: exit 6, exactly one
    line on standard error that begins ``Refused: `` and ends ``Nothing was sent to the test
    host.`` and holds each text of ``contains``, nothing printed as done, the stand-in ``ssh``
    never called, no container started, the instance's files and ``deployed.txt`` as they were,
    and (``tmp``) nothing of the run left in ``.tmp/``."""
    before = _snapshot(d.instance)
    tmp_before = _tmp_entries(d)
    result = (_dry if mode == "dry" else _deploy)(d, *arguments, env=env, cwd=cwd)
    assert result.returncode == 6, (result.returncode, result.stdout, result.stderr)
    lines = result.stderr.splitlines()
    assert len(lines) == 1, result.stderr
    assert lines[0].startswith("Refused: "), lines[0]
    assert lines[0].endswith("Nothing was sent to the test host."), lines[0]
    for text in contains:
        assert text in lines[0], (text, lines[0])
    assert "Record:" not in result.stdout
    assert "Deployed to" not in result.stdout
    assert d.ssh_calls() == []
    assert not d.log.exists()
    assert _snapshot(d.instance) == before
    if tmp:
        assert _tmp_entries(d) == tmp_before
    return result


def with_modes(cases: Iterable[object]) -> list[object]:
    """Parameters ``(case, mode)`` for ``@pytest.mark.parametrize(("case", "mode"), ...)``: the path
    from the start to a refusal is the same in the dry run and in the deploy, so the first case of
    a family runs in both and every other in the deploy only (where "the host was not contacted"
    says most). No input is dropped, only the doubled mode."""
    found: list[object] = []
    for index, case in enumerate(cases):
        for mode in ("dry", "deploy") if index == 0 else ("deploy",):
            found.append(pytest.param(case, mode, id=f"{case}-{mode}"))
    return found


# --- What a run prints and keeps -----------------------------------------------------------------

RECORD_KEYS = ["SOURCE", "BRANCH", "COMMIT", "TREE", "VT", "SMARTPI", "VT_NEWEST", "SMARTPI_NEWEST"]
VERSION = r"[0-9][0-9A-Za-z.+-]*|own"
BRANCH_FORM = r"[0-9A-Za-z][0-9A-Za-z_-]*(?:[./][0-9A-Za-z][0-9A-Za-z_-]*)*"
RECORD_LINE = re.compile(
    rf"Record: SOURCE=github BRANCH=(?P<BRANCH>{BRANCH_FORM}) "
    r"COMMIT=(?P<COMMIT>[0-9a-f]{40}) TREE=(?P<TREE>[0-9a-f]{40}) "
    rf"VT=(?P<VT>{VERSION}) SMARTPI=(?P<SMARTPI>{VERSION}) "
    rf"VT_NEWEST=(?P<VT_NEWEST>v?(?:{VERSION})) SMARTPI_NEWEST=(?P<SMARTPI_NEWEST>v?(?:{VERSION}))"
)


def _record(stdout: str) -> dict[str, str]:
    """The one ``Record:`` line of the output, as a dict (``SOURCE`` first)."""
    lines = [line for line in stdout.splitlines() if line.startswith("Record:")]
    assert len(lines) == 1, stdout
    found = RECORD_LINE.fullmatch(lines[0])
    assert found, lines[0]
    return {"SOURCE": "github", **found.groupdict()}


def _kept(instance: Path, *, unknown_time: bool = False) -> dict[str, str]:
    """deployed.txt: exactly nine lines, in this order, each in its form (with
    ``unknown_time``, the time says "unknown" instead of a time near now)."""
    text = (instance / "deployed.txt").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert [line.split("=", 1)[0] for line in lines] == ["DEPLOYED_AT", *RECORD_KEYS], text
    kept = dict(line.split("=", 1) for line in lines)
    if unknown_time:
        assert kept["DEPLOYED_AT"] == "unknown", text
    else:
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", kept["DEPLOYED_AT"]), text
        stamp = datetime.strptime(kept["DEPLOYED_AT"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        assert abs((datetime.now(UTC) - stamp).total_seconds()) < 120, text
    assert kept["SOURCE"] == "github", text
    assert re.fullmatch(BRANCH_FORM, kept["BRANCH"]), text
    assert re.fullmatch(r"[0-9a-f]{40}", kept["COMMIT"]), text
    assert re.fullmatch(r"[0-9a-f]{40}", kept["TREE"]), text
    return kept


def _listing(stdout: str) -> dict[str, tuple[str, int]]:
    """The stream's listing (``tar -t -v``, after the ``Record:`` line): name -> (the type
    letter of its mode, its size)."""
    lines = stdout.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("Record:"))
    found: dict[str, tuple[str, int]] = {}
    for line in lines[start + 1 :]:
        fields = line.split()
        found[fields[-1]] = (fields[0][0], int(fields[2]))
    return found


def _expected_stream(
    d: Deploy, *, config: str = "configuration", commit: str | None = None
) -> dict[str, bytes]:
    """The files the stream must hold, by name in the stream: the commit's files of the deployed
    paths (the configuration as ``config/configuration.yaml``), the local ``vendor/`` links' files
    followed; ``__pycache__`` and ``*.pyc`` left out."""
    found: dict[str, bytes] = {}
    head = d.project.files(deployed_paths(config), commit)
    for path, data in head.items():
        if path == "devenv/compose.yaml":
            found["compose.yaml"] = data
        elif path == "devenv/compose.vendored.yaml":
            found["compose.vendored.yaml"] = data
        elif path == f"devenv/config/{config}.yaml":
            found["config/configuration.yaml"] = data
        elif path.startswith("sim/"):
            found[path.removeprefix("sim/")] = data
        else:
            found[path] = data
    vendor = d.root / "vendor/custom_components"
    if vendor.is_dir():
        for name in COMPONENT_NAMES:
            for file in (vendor / name).resolve().rglob("*"):
                if file.is_file():
                    relative = file.relative_to((vendor / name).resolve())
                    found[f"custom_components/{name}/{relative}"] = file.read_bytes()
    return {
        path: data
        for path, data in found.items()
        if "__pycache__" not in path.split("/") and not path.endswith(".pyc")
    }


def _instance_files(instance: Path) -> dict[str, bytes]:
    """What a deploy put in the instance's folder: every file but the ones the host's command
    writes itself (``.env``, ``deployed.txt``, the marker)."""
    skip = {".env", "deployed.txt", ".vtherm-smart-boiler-test-ha"}
    return {
        str(path.relative_to(instance)): path.read_bytes()
        for path in sorted(instance.rglob("*"))
        if path.is_file() and str(path.relative_to(instance)) not in skip
    }


OLD_COMPOSE = (
    "services:\n  homeassistant:\n"
    "    image: ghcr.io/home-assistant/home-assistant:2026.9.3"
    "  # the version the plugin is built on\n"
)
OLD_RECORD = (
    b"DEPLOYED_AT=old\nSOURCE=old\nBRANCH=old\nCOMMIT=old\nTREE=old\nVT=old\nSMARTPI=old\n"
    b"VT_NEWEST=old\nSMARTPI_NEWEST=\xff\n"
)


# --- No run may reach a real address (N8) -------------------------------------------------------


# The test process's own PATH begins with a folder whose ``git``, ``curl`` and ``ssh`` refuse a real
# address (a second guard, for a run that has no stand-ins first on its PATH: the stand-ins are
# put before it, so a run with them never meets it) and otherwise hand over to the real tool,
# found before the folder was put in front.
_GUARD: dict[str, Path] = {}

_GUARD_ADDRESS = """#!/bin/sh
for arg in "$@"; do
    case "$arg" in
        file://*) ;;
        *://* | *github.com*)
            printf '%s %s\\n' '@TOOL@' "$arg" >> '@MARK@'
            echo "test guard: a real address was given to @TOOL@: $arg (tests use file:// only)" >&2
            exit 97
            ;;
    esac
done
exec '@REAL@' "$@"
"""

_GUARD_NEVER = """#!/bin/sh
printf '%s %s\\n' '@TOOL@' "$*" >> '@MARK@'
echo "test guard: @TOOL@ was called ($*): a test never connects to a host" >&2
exit 97
"""


def _guard_tool_text(tool: str, mark: Path) -> str:
    if tool == "ssh":
        return _fill(_GUARD_NEVER, tool=tool, mark=mark)
    real = shutil.which(tool) or "/nonexistent/" + tool
    return _fill(_GUARD_ADDRESS, tool=tool, mark=mark, real=real)


@pytest.fixture(scope="module", autouse=True)
def no_run_reached_a_real_address() -> Iterator[None]:
    """For the module: the guard folder first on the process's PATH; at its end, no stand-in of
    any test and not the guard left the mark. (Part B's module imports this fixture by name.)"""
    folder = Path(tempfile.mkdtemp(prefix="deploy-guard-"))
    mark = folder / "mark"
    mark_dir = folder / "tools"
    mark_dir.mkdir()
    for tool in ("git", "curl", "ssh"):
        _executable(mark_dir / tool, _guard_tool_text(tool, mark))
    _GUARD.update(folder=mark_dir, mark=mark)
    patch = pytest.MonkeyPatch()
    patch.setenv("PATH", f"{mark_dir}{os.pathsep}{os.environ['PATH']}")
    try:
        yield
        left = [base for base in _BASES if (base / "standin/mark").exists()]
        assert not left, "a run reached a real address: " + ", ".join(str(b) for b in left)
        assert not mark.exists(), "the guard stopped a call: " + mark.read_text(encoding="utf-8")
    finally:
        patch.undo()
        _GUARD.clear()
        shutil.rmtree(folder, ignore_errors=True)


# --- The stand-ins themselves ---------------------------------------------------------------------


def _world(tmp_path: Path, **kwargs: bool) -> Deploy:
    return _deploy_root(tmp_path, script_source=STAND_IN_SCRIPT, **kwargs)


def _gh_git(
    d: Deploy, *arguments: str, protocols: str = "file", cwd: Path | None = None
) -> subprocess.CompletedProcess[str]:
    """``git`` called as the script's ``GIT_GH`` array calls it (the interface's words), through
    the stand-in first on PATH; the protocols allowed are ``file`` only."""
    return subprocess.run(
        [
            "env", "-i", f"PATH={d.base / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "HOME=/nonexistent", "LC_ALL=C", "GIT_CONFIG_GLOBAL=/dev/null",
            "GIT_CONFIG_NOSYSTEM=1", "GIT_TERMINAL_PROMPT=0", f"GIT_ALLOW_PROTOCOL={protocols}",
            "GIT_NO_REPLACE_OBJECTS=1",
            "git", "-c", "credential.helper=", "-c", "core.askPass=", "-c",
            "http.followRedirects=false", *arguments,
        ],
        capture_output=True,
        text=True,
        cwd=cwd,
        timeout=60,
        check=False,
    )  # fmt: skip


def _gh_curl(d: Deploy, address: str, body: Path) -> subprocess.CompletedProcess[str]:
    """``curl`` called as the script's ``READ_LATEST`` array calls it, through the stand-in."""
    return subprocess.run(
        [
            "env", "-i", f"PATH={d.base / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "HOME=/nonexistent", "LC_ALL=C",
            "curl", "-q", "--silent", "--proto", "=https", "--max-time", "60", "-w",
            "%{http_code}", "-o", str(body), address,
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )  # fmt: skip


def _api(name: str, owner: str) -> str:
    return f"https://api.github.com/repos/{owner}/{name}/releases/latest"


def test_the_stand_in_project_is_cloned_by_the_scripts_own_call(tmp_path: Path) -> None:
    """The interface's clone call and options, through the stand-in git: the clone holds the
    head, and the stand-in saw exactly the eight variables and the three settings."""
    d = _world(tmp_path)
    folder = tmp_path / "clone"
    result = _gh_git(
        d, "clone", "--bare", "--depth", "1", "--single-branch", "--branch", BRANCH, "--no-tags",
        d.repository, str(folder),
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    head = _git(f"--git-dir={folder}", "rev-parse", f"refs/heads/{BRANCH}^{{commit}}")
    assert head == d.project.head()
    (call,) = d.git_calls()
    assert call.subcommand == "clone"
    assert call.settings == ["credential.helper=", "core.askPass=", "http.followRedirects=false"]
    assert call.args[-2:] == [d.repository, str(folder)]
    assert call.clean_env == {
        "PATH": f"{d.base / 'bin'}{os.pathsep}{os.environ['PATH']}",
        "HOME": "/nonexistent",
        "LC_ALL": "C",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ALLOW_PROTOCOL": "file",
        "GIT_NO_REPLACE_OBJECTS": "1",
    }
    d.check_mark()


def test_the_stand_in_project_holds_the_heads_files_the_script_and_the_pins(
    tmp_path: Path,
) -> None:
    d = _world(tmp_path)
    real = subprocess.run(
        [str(GIT), "-C", str(ROOT), "ls-tree", "-r", "--name-only", "HEAD", "--",
         *deployed_paths()],
        capture_output=True,
        text=True,
        env=_plain_env(),
        check=True,
    ).stdout.split()  # fmt: skip
    mine = set(d.project.files(deployed_paths()))
    assert mine == set(real)
    assert d.project.read(SCRIPT_PATH).decode() == d.script_text == d.script.read_text()
    assert d.project.read(ACTION_PATH).decode().count("fetch ") >= 2
    assert re.fullmatch(r"[0-9a-f]{40}", d.project.head())
    assert re.fullmatch(r"[0-9a-f]{40}", d.project.tree())
    for setting in ("REPOSITORY", "UPSTREAM_GIT", "GIT_PROTOCOLS"):
        assert f"{setting}='" in d.script_text
    assert f"REPOSITORY='{d.repository}'" in d.script_text
    assert "GIT_PROTOCOLS='file'" in d.script_text
    assert "UPSTREAM_API='https://api.github.com'" in d.script_text
    assert f"BRANCH='{BRANCH}'" in d.script_text


def test_a_commit_to_the_stand_in_project_changes_its_files(tmp_path: Path) -> None:
    d = _world(tmp_path)
    first = d.project.head()
    second = d.project.commit(
        files={f"{PLUGIN}/new.py": "x = 1\n", "devenv/config/other.yaml": "{}\n"},
        executable=[f"{PLUGIN}/new.py"],
        remove=["devenv/compose.vendored.yaml", f"{SIM}/j4_faults"],
        links={f"{PLUGIN}/link": "/etc/passwd"},
        gitlinks={f"{SIM}/boiler_sim/sub": FIXED_HASH},
    )
    assert second == d.project.head() != first
    listing = _git(
        f"--git-dir={d.project.git_dir}", "ls-tree", "-r", second, "--", *deployed_paths()
    )
    modes = {line.split("\t")[1]: line.split()[0] for line in listing.splitlines()}
    assert modes[f"{PLUGIN}/new.py"] == "100755"
    assert modes[f"{PLUGIN}/link"] == "120000"
    assert modes[f"{SIM}/boiler_sim/sub"] == "160000"
    assert "devenv/compose.vendored.yaml" not in modes
    assert not [path for path in modes if path.startswith(f"{SIM}/j4_faults")]
    assert modes["devenv/compose.yaml"] == "100644"
    other = d.project.commit(files={SCRIPT_PATH: d.script_text + "# one more\n"})
    assert d.project.read(SCRIPT_PATH, other).decode().endswith("# one more\n")
    assert d.script.read_text() == d.script_text  # the running copy is as it was


def test_the_upstreams_have_a_light_and_an_annotated_tag_at_the_pins_commit(
    tmp_path: Path,
) -> None:
    d = _world(tmp_path)
    for name in COMPONENT_NAMES:
        pin = d.pins[name]
        address = f"{d.upstream.address}/{pin.owner}/{pin.name}"
        result = _gh_git(
            d, f"--git-dir={d.project.git_dir}", "ls-remote", address, f"refs/tags/{pin.tag}",
            f"refs/tags/{pin.tag}^{{}}",
        )  # fmt: skip
        assert result.returncode == 0, result.stderr
        lines = [line.split() for line in result.stdout.splitlines()]
        refs = {ref: commit for commit, ref in lines}
        if pin.annotated:  # an annotated tag: its own object and the peeled line
            assert refs[f"refs/tags/{pin.tag}^{{}}"] == pin.commit
            assert refs[f"refs/tags/{pin.tag}"] != pin.commit
        else:  # a light tag: the commit itself, no peeled line
            assert refs == {f"refs/tags/{pin.tag}": pin.commit}
        assert d.upstream.tag_commit(name, pin.tag) == pin.commit
    assert {pin.annotated for pin in d.pins.values()} == {True, False}


def test_the_default_world_is_the_happy_case(tmp_path: Path) -> None:
    """The links equal the pins (CI's form), the pins' commits are the upstreams' and each newest
    release's tag is at its pin's commit: every step of the deploy can pass."""
    d = _world(tmp_path)
    action = d.project.read(ACTION_PATH).decode()
    for name in COMPONENT_NAMES:
        pin = d.pins[name]
        assert os.readlink(d.root / "vendor/custom_components" / name) == pin.link_target
        assert re.fullmatch(rf"\.\./{name}-[0-9.]+/custom_components/{name}", pin.link_target)
        assert (d.root / "vendor/custom_components" / name / "manifest.json").is_file()
        assert pin.commit in action
        assert pin.folder in action
        assert d.upstream.tag_commit(name, pin.tag) == pin.commit
        body = tmp_path / f"{name}.json"
        done = _gh_curl(d, _api(name, pin.owner), body)
        assert done.returncode == 0
        assert done.stdout == "200"
        assert json.loads(body.read_text())["tag_name"] == pin.tag
    assert d.network_calls() == 2
    assert d.root.joinpath(".tmp").exists() is False
    assert not (d.root / ".git").exists()  # the root is no repository
    d.check_mark()


def test_the_stand_in_git_leaves_the_mark_on_a_real_address_and_contacts_nothing(
    tmp_path: Path,
) -> None:
    """Addresses that are not ``file://`` — tried with only the ``file`` protocol allowed and a
    stand-in that never hands them on, so nothing is contacted."""
    d = _world(tmp_path)
    cases = [
        ("clone", "https://github.com/some-owner/some-repo", str(tmp_path / "c1")),
        ("ls-remote", "https://elsewhere.example/some-owner/some-repo", "refs/tags/v1"),
        ("clone", "git@github.com:some-owner/some-repo.git", str(tmp_path / "c2")),
        ("ls-remote", "ssh://host.example/some-repo", "refs/tags/v1"),
    ]
    for sub, address, last in cases:
        result = _gh_git(d, sub, address, last)
        assert result.returncode == 97
        assert "real address" in result.stderr
        d.check_mark(expect=True)
    assert not (tmp_path / "c1").exists()
    assert not (tmp_path / "c2").exists()
    assert len(d.git_calls()) == len(cases)  # recorded, though not run
    clean = _gh_git(d, "ls-remote", f"{d.upstream.address}/{d.pins[VT].owner}/{VT}", "HEAD")
    assert clean.returncode == 0
    d.check_mark()


def test_the_stand_in_curl_answers_from_its_file_and_records(tmp_path: Path) -> None:
    d = _world(tmp_path)
    pin = d.pins[VT]
    d.answer(VT, tag="v99.0.0")
    body = tmp_path / "body.json"
    done = _gh_curl(d, _api(VT, pin.owner), body)
    assert (done.returncode, done.stdout) == (0, "200")
    assert json.loads(body.read_text())["tag_name"] == "v99.0.0"
    d.answer(VT, body="not json", status="403")
    done = _gh_curl(d, _api(VT, pin.owner), body)
    assert (done.returncode, done.stdout, body.read_text()) == (0, "403", "not json")
    d.answer(VT, body="", status=None, code=28)
    done = _gh_curl(d, _api(VT, pin.owner), tmp_path / "none.json")
    assert (done.returncode, done.stdout) == (28, "000")
    d.answer(VT, status=None, code=0, delay=0.5)
    started = time.monotonic()
    assert _gh_curl(d, _api(VT, pin.owner), body).returncode == 0
    assert time.monotonic() - started >= 0.4
    first = d.curl_calls()[0]
    assert first.args[0] == "-q"
    assert first.args[-3:-1] == ["-o", str(body)]
    assert first.args[-1] == _api(VT, pin.owner)
    assert first.clean_env.keys() == {"PATH", "HOME", "LC_ALL"}
    d.check_mark()


def test_the_stand_in_curl_leaves_the_mark_where_it_has_no_answer(tmp_path: Path) -> None:
    d = _world(tmp_path)
    d.forget_answer(SMARTPI)
    pin = d.pins[SMARTPI]
    for address in (
        _api(SMARTPI, pin.owner),  # no answer given for this component
        _api(SMARTPI, "another-owner"),
        "https://api.github.com/repos/x/y/releases",
        "https://example.invalid/anything",
    ):
        done = _gh_curl(d, address, tmp_path / "body.json")
        assert done.returncode == 97
        assert done.stdout == ""
        assert not (tmp_path / "body.json").exists()
        d.check_mark(expect=True)


@pytest.mark.parametrize(
    ("kind", "text", "code", "check"),
    [
        ("clone", "fail 128", 128, "unable to access"),
        ("clone", "fail 1", 1, "unable to access"),
        ("clone", "prompt 128", 128, "Username for"),
        ("clone", "half", 0, ""),
    ],
)
def test_the_stand_in_git_can_fail_or_half_do_the_clone(
    tmp_path: Path, kind: str, text: str, code: int, check: str
) -> None:
    d = _world(tmp_path)
    d.behave(kind, text)
    folder = tmp_path / "clone"
    done = _gh_git(d, "clone", "--bare", d.repository, str(folder))
    assert done.returncode == code
    assert check in done.stdout + done.stderr
    if text == "half":
        assert [p.name for p in folder.iterdir()] == ["HEAD"]
    else:
        assert not folder.exists()


def test_the_stand_in_git_can_answer_one_rev_parse_question_with_given_text(
    tmp_path: Path,
) -> None:
    d = _world(tmp_path)
    folder = tmp_path / "clone"
    assert _gh_git(d, "clone", "--bare", d.repository, str(folder)).returncode == 0
    gd = f"--git-dir={folder}"
    d.commit_answer("tree", "not a hash\n", 0)
    tree = _gh_git(d, gd, "rev-parse", "--verify", "--quiet", f"{d.project.head()}^{{tree}}")
    commit = _gh_git(d, gd, "rev-parse", "--verify", "--quiet", f"refs/heads/{BRANCH}^{{commit}}")
    assert (tree.returncode, tree.stdout) == (0, "not a hash\n")
    assert commit.stdout.strip() == d.project.head()  # the other question is answered truly
    d.commit_answer("commit", "", 1)
    failing = _gh_git(d, gd, "rev-parse", "--verify", "--quiet", f"refs/heads/{BRANCH}^{{commit}}")
    assert (failing.returncode, failing.stdout) == (1, "")


def test_the_stand_in_git_can_fail_the_clone_in_given_words(tmp_path: Path) -> None:
    d = _world(tmp_path)
    d.clone_says(b"fatal: odd \xff words\n", stdout="to the output\n", code=3)
    done = subprocess.run(
        ["env", "-i", f"PATH={d.base / 'bin'}:{os.environ['PATH']}", "GIT_ALLOW_PROTOCOL=file",
         "git", "clone", "--bare", d.repository, str(tmp_path / "clone")],
        capture_output=True,
        timeout=60,
        check=False,
    )  # fmt: skip
    assert (done.returncode, done.stdout, done.stderr) == (
        3,
        b"to the output\n",
        b"fatal: odd \xff words\n",
    )
    assert not (tmp_path / "clone").exists()


def test_the_stand_in_git_can_answer_ls_remote_with_given_lines(tmp_path: Path) -> None:
    d = _world(tmp_path)
    pin = d.pins[VT]
    address = f"{d.upstream.address}/{pin.owner}/{pin.name}"
    ask = ("ls-remote", address, f"refs/tags/{pin.tag}")
    d.ls_remote(VT, f"{FIXED_HASH}\trefs/tags/{pin.tag}\n")
    done = _gh_git(d, *ask)
    assert (done.returncode, done.stdout) == (0, f"{FIXED_HASH}\trefs/tags/{pin.tag}\n")
    d.ls_remote(VT, "", 2)
    failing = _gh_git(d, *ask)
    assert (failing.returncode, failing.stdout) == (2, "")
    other = d.pins[SMARTPI]  # a component with no answer given: the stand-in repository's own
    own = _gh_git(
        d, "ls-remote", f"{d.upstream.address}/{other.owner}/{other.name}", f"refs/tags/{other.tag}"
    )
    assert own.returncode == 0
    assert own.stdout.split()[0] == other.commit
    d.check_mark()


def test_the_stand_in_git_can_sleep_during_the_clone(tmp_path: Path) -> None:
    d = _world(tmp_path)
    d.behave("clone", "sleep 30")
    process = subprocess.Popen(
        ["env", "-i", f"PATH={d.base / 'bin'}:{os.environ['PATH']}", "GIT_ALLOW_PROTOCOL=file",
         "git", "clone", "--bare", d.repository, str(tmp_path / "clone")],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )  # fmt: skip
    try:
        started = tmp_path / "standin/behave/clone.started"
        deadline = time.monotonic() + 20
        while not started.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert started.exists()
        assert process.poll() is None  # still asleep
    finally:
        process.send_signal(signal.SIGKILL)
        process.communicate()


def test_the_stand_in_git_can_replace_the_cloned_head_by_another_commit(tmp_path: Path) -> None:
    """For the replaced-commit test: after the clone, a replacement for the head commit points
    at a commit with an empty tree — seen by a git that does not set GIT_NO_REPLACE_OBJECTS."""
    d = _world(tmp_path)
    d.behave("after-clone-replace", "yes\n")
    folder = tmp_path / "clone"
    assert _gh_git(d, "clone", "--bare", d.repository, str(folder)).returncode == 0
    head = d.project.head()
    plain = subprocess.run(
        [str(GIT), f"--git-dir={folder}", "rev-parse", f"{head}^{{tree}}"],
        capture_output=True, text=True, env=_plain_env(), check=True,
    ).stdout.strip()  # fmt: skip
    assert plain == "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # the empty tree: replaced
    honest = subprocess.run(
        [str(GIT), f"--git-dir={folder}", "rev-parse", f"{head}^{{tree}}"],
        capture_output=True, text=True, env={**_plain_env(), "GIT_NO_REPLACE_OBJECTS": "1"},
        check=True,
    ).stdout.strip()  # fmt: skip
    assert honest == d.project.tree()


def test_a_deploy_root_is_what_the_interface_says_it_needs_locally(tmp_path: Path) -> None:
    """``scripts/deploy_test.sh``, the ``vendor/`` links, ``devenv/local.env`` and the key: no
    devenv/compose*.yaml, no devenv/config/, no plugin, no simulator and no repository."""
    d = _world(tmp_path)
    found = {str(p.relative_to(d.root)) for p in d.root.rglob("*") if p.is_file() or p.is_symlink()}
    assert {
        "scripts/deploy_test.sh",
        "devenv/local.env",
        "devenv/ssh/id_ed25519",
        "vendor/custom_components/versatile_thermostat",
        "vendor/custom_components/vtherm_smartpi",
    } <= found
    assert not [p for p in found if p.startswith(("devenv/compose", "devenv/config", "sim/"))]
    assert not [p for p in found if p.startswith("custom_components/")]
    (tmp_path / "own").mkdir()
    own = _world(tmp_path / "own", vendor=False)
    assert not (own.root / "vendor").exists()


# --- The dry run, the arguments and the local checks (P3; adapted from before W39) --------------


def _local_root(tmp_path: Path, test_ha_dir: str, extra: str = "") -> Deploy:
    """A deploy root with a ``local.env`` naming an unreachable host and the given directory
    (``extra``: more lines of it), and no key — so a run that got past the directory check
    would still stop at the missing key before any connection."""
    return _deploy_root(tmp_path, test_ha_dir=test_ha_dir, extra_env=extra, key=False)


def test_the_dry_run_lists_files_and_connects_nowhere(tmp_path: Path) -> None:
    """P3: the dry run's list of what would go, from the commit and the local ``vendor/``
    links; the stand-in host is never called and nothing of the run is left."""
    d = _deploy_root(tmp_path)
    result = _dry(d)
    assert result.returncode == 0, result.stderr
    assert d.ssh_calls() == []
    assert result.stderr == ""
    assert result.stdout.splitlines()[0] == "Would deploy to the test HA named in devenv/local.env:"
    entries = _listing(result.stdout)
    for expected in (
        "compose.yaml",
        "compose.vendored.yaml",
        "config/configuration.yaml",
        "custom_components/vtherm_smart_boiler/manifest.json",
        "custom_components/versatile_thermostat/manifest.json",
        "custom_components/vtherm_smartpi/manifest.json",
        "custom_components/boiler_sim/manifest.json",
        "custom_components/boiler_sim/plant.py",
        "custom_components/opentherm_gw/manifest.json",
        "custom_components/opentherm_gw/translations/en.json",
        "custom_components/j4_faults/manifest.json",
    ):
        assert expected in entries, expected
    assert "l" not in {kind for kind, _size in entries.values()}, "links in the archive"
    assert not [name for name in entries if "__pycache__" in name or name.endswith(".pyc")]
    assert not [name for name in entries if name.startswith(("sim/", "vendor/", "plugin/"))]
    assert _tmp_entries(d) == []


def test_the_dry_run_reads_no_private_file(tmp_path: Path) -> None:
    """P-107, P3: the dry run lists what would go, and reads nothing private — a
    ``devenv/local.env`` that fails when sourced does not stop it, and no host from it is
    printed; there is no key either."""
    d = _deploy_root(
        tmp_path,
        key=False,
        local_env="TEST_HA_HOST=leaked.example\necho POISONED >&2\nexit 42\n",
    )
    result = _dry(d)
    assert result.returncode == 0, result.stderr
    assert "POISONED" not in result.stderr
    assert "leaked.example" not in result.stdout + result.stderr
    assert result.stdout.splitlines()[0] == "Would deploy to the test HA named in devenv/local.env:"
    assert d.ssh_calls() == []


def test_an_unknown_argument_is_refused(tmp_path: Path) -> None:
    """PB-90: a run from a root with no ``devenv/local.env`` content and no key, with stand-in
    ssh, scp, rsync and sftp that leave a mark — so a regression in the argument check could
    never reach the test HA from a plain test run — and no ``git`` or ``curl`` call either."""
    d = _local_root(tmp_path, "/srv/test-ha")
    result = _go(d, "--now")
    assert result.returncode == 2
    assert "usage" in result.stderr
    assert d.ssh_calls() == []
    assert d.network_calls() == 0


def test_ssh_reads_no_configuration_but_its_own() -> None:
    """T7: ~/.ssh/config or /etc/ssh/ssh_config could send the deploy elsewhere (a Host alias, a
    ProxyJump) or reuse a connection; only devenv/local.env says where it goes."""
    script = SCRIPT.read_text(encoding="utf-8")
    for option in (
        "-F /dev/null",
        "IdentitiesOnly=yes",
        "BatchMode=yes",
        "ControlMaster=no",
        "ControlPath=none",
        "GlobalKnownHostsFile=/dev/null",
    ):
        assert option in script, option
    assert "unset TEST_HA_HOST" in script  # nothing from the calling environment


def test_the_stub_goes_only_where_compose_mounts_it() -> None:
    """P-37: the test-only gateway stub is packed and mounted for the test Home Assistant, as
    every other integration under test, and the script names it among those it replaces."""
    compose = (ROOT / "devenv/compose.yaml").read_text(encoding="utf-8")
    assert "./custom_components/opentherm_gw:/config/custom_components/opentherm_gw:ro" in compose
    script = SCRIPT.read_text(encoding="utf-8")
    assert "boiler_sim opentherm_gw j4_faults)" in script
    assert "sim/custom_components/opentherm_gw" in script
    assert "./custom_components/j4_faults:/config/custom_components/j4_faults:ro" in compose


@pytest.mark.parametrize(
    "test_ha_dir",
    ["/opt/", "/opt/..", "/opt/./", "//etc", "/opt/./ha", "/srv/ha/", "/opt/../etc", "/opt/h a"],
)
def test_a_directory_that_only_looks_deeper_is_refused(tmp_path: Path, test_ha_dir: str) -> None:
    """PB-87: "/opt/.." is "/", "//etc" is "/etc"; such a TEST_HA_DIR, a trailing slash and an
    unusual character are refused before anything else happens — before any git or curl call."""
    d = _local_root(tmp_path, test_ha_dir)
    result = _go(d)
    assert result.returncode == 1
    assert "TEST_HA_DIR must be" in result.stderr
    assert d.network_calls() == 0
    assert d.ssh_calls() == []


def test_a_plain_directory_passes_the_check(tmp_path: Path) -> None:
    """The check refuses only what it should: a plain path goes on, and stops at the missing
    key (the root has none), so nothing connects."""
    d = _local_root(tmp_path, "/srv/test-ha")
    result = _go(d)
    assert result.returncode == 1
    assert "id_ed25519 is missing" in result.stderr
    assert d.network_calls() == 0
    assert d.ssh_calls() == []


def test_the_host_must_show_the_test_marker_before_anything_changes() -> None:
    """PB-87: on the host, the marker the user creates at J2 is checked before anything is
    unpacked, replaced or restarted, and a missing directory is not created."""
    script = SCRIPT.read_text(encoding="utf-8")
    remote = script[script.index('"${SSH[@]}" "set -eu') :]
    marker = remote.index("if [ ! -f '$MARKER' ]")
    assert "MARKER=.vtherm-smart-boiler-test-ha" in script
    for change in ("rm -rf", "tar -x", "mv ", "> .env", "docker compose"):
        assert remote.index(change) > marker, change
    assert "mkdir -p '$TEST_HA_DIR'" not in script


def test_the_stream_is_packed_into_a_file_before_the_host_is_asked() -> None:
    """No pipe leads from ``pack`` into ``ssh``: the stream is made first (a file tar cannot read
    stops the run before anything is sent), and the host's command reads the packed file."""
    script = SCRIPT.read_text(encoding="utf-8")
    code = "\n".join(line for line in script.splitlines() if not line.lstrip().startswith("#"))
    assert not re.search(r"\bpack\b[^\n]*\|[^\n]*SSH", code)
    assert not re.search(r"\bpack\s*\|", code)
    assert re.search(r"\bpack\s*>\s*\"\$STREAM\"", code)
    assert re.search(r"<\s*\"\$STREAM\"\s*$", code, flags=re.MULTILINE)
    assert code.index("pack >") < code.index('"${SSH[@]}" "set -eu')


@pytest.mark.parametrize(
    "arguments",
    [["--instance", "9"], ["--instance", "0"], ["--instance"], ["--instance", "2x"]],
)
def test_an_unknown_instance_is_refused(tmp_path: Path, arguments: list[str]) -> None:
    """Test instances 1 to 8 exist: anything else is refused before anything is read."""
    d = _local_root(tmp_path, "/srv/test-ha")
    result = _go(d, *arguments)
    assert result.returncode == 2
    assert "usage" in result.stderr
    assert d.network_calls() == 0


@pytest.mark.parametrize(
    ("instance", "extra", "message"),
    [
        ("2", "", "TEST_HA_DIR_2 is empty"),
        ("4", "TEST_HA_DIR_2=/srv/test-ha-2\n", "TEST_HA_DIR_4 is empty"),
        ("2", "TEST_HA_DIR_2=/srv/test-ha\n", "TEST_HA_DIR_2 must not be TEST_HA_DIR"),
        ("2", "TEST_HA_DIR_2=/srv/test-ha/\n", "TEST_HA_DIR_2 must not be TEST_HA_DIR"),
        (
            "3",
            "TEST_HA_DIR_2=/srv/test-ha-2\nTEST_HA_DIR_3=/srv/test-ha-2\n",
            "TEST_HA_DIR_3 must not be TEST_HA_DIR_2",
        ),
        ("1", "TEST_HA_DIR_4=/srv/test-ha\n", "TEST_HA_DIR must not be TEST_HA_DIR_4"),
        ("5", "TEST_HA_DIR_5=/srv/test-ha/\n", "TEST_HA_DIR_5 must not be TEST_HA_DIR"),
        (
            "8",
            "TEST_HA_DIR_8=/srv/test-ha-8\nTEST_HA_DIR_6=/srv/test-ha-8\n",
            "TEST_HA_DIR_8 must not be TEST_HA_DIR_6",
        ),
        ("2", "TEST_HA_DIR_2=/srv/..\n", "TEST_HA_DIR must be"),
        ("3", "TEST_HA_DIR_3=/srv/test-ha-3\n", "id_ed25519 is missing"),
    ],
    ids=[
        "missing",
        "missing_4",
        "same_as_first",
        "same_with_slash",
        "same_as_second",
        "first_same_as_fourth",
        "fifth_same_as_first",
        "eighth_same_as_sixth",
        "looks_deeper",
        "plain",
    ],
)
def test_each_instance_has_a_directory_of_its_own(
    tmp_path: Path, instance: str, extra: str, message: str
) -> None:
    """No instance deploys into another one's directory, and each directory passes the same
    check; a plain one goes on and stops at the missing key, so nothing connects."""
    d = _local_root(tmp_path, "/srv/test-ha", extra)
    result = _go(d, "--instance", instance)
    assert result.returncode == 1
    assert message in result.stderr
    assert d.network_calls() == 0


def test_each_instance_gets_its_own_container_and_port() -> None:
    """The first instance stays ha-test on 8123; instance N = 2-8 is ha-test-N on 8122 + N. The
    script writes them into the .env beside compose.yaml, which compose reads for the name and
    the published port."""
    compose = (ROOT / "devenv/compose.yaml").read_text(encoding="utf-8")
    assert "container_name: ${HA_CONTAINER:-ha-test}" in compose
    assert '"${HA_PORT:-8123}:8123"' in compose
    script = SCRIPT.read_text(encoding="utf-8")
    assert "    CONTAINER=ha-test\n    DIR_VAR=TEST_HA_DIR\n" in script
    assert '    CONTAINER="ha-test-$INSTANCE"\n    DIR_VAR="TEST_HA_DIR_$INSTANCE"\n' in script
    assert "PORT=$((8122 + INSTANCE))" in script
    assert "HA_CONTAINER=%s" in script
    assert "HA_PORT=%s" in script


def test_a_chosen_configuration_goes_as_configuration_yaml(tmp_path: Path) -> None:
    """P2: ``--config starts`` sends the commit's devenv/config/starts.yaml as the instance's
    configuration.yaml — the size listed is that file's — and nothing else under config/; the dry
    run connects nowhere."""
    d = _deploy_root(tmp_path)
    result = _dry(d, "--instance", "2", "--config", "starts")
    assert result.returncode == 0, result.stderr
    assert d.ssh_calls() == []
    configs = {name: size for name, (_kind, size) in _listing(result.stdout).items()
               if name.startswith("config/") and name != "config/"}  # fmt: skip
    assert list(configs) == ["config/configuration.yaml"]
    assert configs["config/configuration.yaml"] == len(d.project.read("devenv/config/starts.yaml"))
    assert configs["config/configuration.yaml"] != len(
        d.project.read("devenv/config/configuration.yaml")
    )


def test_a_configuration_only_the_commit_has_goes_too(tmp_path: Path) -> None:
    """P2: a configuration that exists in the commit and nowhere in the root — the root holds
    no ``devenv/config/`` at all — is sent as ``config/configuration.yaml``, in the dry run's
    list and in a real deploy."""
    d = _deploy_root(tmp_path)
    d.project.commit(files={"devenv/config/onlyhere.yaml": "only: here\n"})
    assert not (d.root / "devenv/config").exists()
    listed = _listing(_dry(d, "--config", "onlyhere").stdout)
    assert listed["config/configuration.yaml"][1] == len("only: here\n")
    result = _deploy(d, "--config", "onlyhere")
    assert result.returncode == 0, result.stderr
    assert (d.instance / "config/configuration.yaml").read_text() == "only: here\n"
    assert sorted(p.name for p in (d.instance / "config").iterdir()) == ["configuration.yaml"]


@pytest.mark.parametrize("name", ["../configuration", "Starts", "", "a b", "x.yaml"])
def test_a_configuration_name_of_a_wrong_form_is_a_usage_error(tmp_path: Path, name: str) -> None:
    """Only a plain name is taken (lower case, digits, ``_``, ``-``): anything else is a usage
    error before anything is read or called."""
    d = _local_root(tmp_path, "/srv/test-ha")
    result = _dry(d, "--config", name)
    assert result.returncode == 2
    assert "usage" in result.stderr
    assert d.network_calls() == 0


@pytest.mark.parametrize("mode", ["dry", "deploy"])
@pytest.mark.parametrize("where", ["nowhere", "only_in_the_root"])
def test_a_configuration_the_commit_does_not_have_is_refused(
    tmp_path: Path, mode: str, where: str
) -> None:
    """N3: whether ``--config NAME`` exists is the commit's to say: a name in the right form that
    is not in it is refused (6) — also where the root has such a file — naming the file."""
    d = _deploy_root(tmp_path)
    if where == "only_in_the_root":
        _write(d.root, "devenv/config/localonly.yaml", "local: only\n")
    name = "missing" if where == "nowhere" else "localonly"
    _refused(d, "--config", name, mode=mode, contains=(f"devenv/config/{name}.yaml", "is not in"))


def test_the_starts_configuration_is_the_in_process_comparisons_house() -> None:
    """J4's starts criterion in the test HA runs the house of tests/sim/test_control_loop.py's
    comparison: the large condensing boiler on its own regulation without a wall thermostat,
    three radiator zones on switch valves, and a ±3 K daily swing around a mean set per run."""
    text = (ROOT / "devenv/config/starts.yaml").read_text(encoding="utf-8")
    for expected in (
        "boiler: condensing_large",
        "zones: radiators",
        "valves: switch",
        "topology: with_thermostat",
        "action: boiler_sim.set_outdoor",
        "input_number.j4_outdoor_mean",
        "+ 3 * cos(2 * pi * (hour - 15) / 24)",
    ):
        assert expected in text, expected
    assert "wall_thermostat" not in text.split("boiler_sim:")[1].split("input_number:")[0]


def test_the_fault_injector_is_never_part_of_the_release() -> None:
    """J4's fault injector reaches into the plugin: it lives with the simulator, outside the
    plugin's folder — the only one a release ships — and the test configuration names it."""
    assert (ROOT / "sim/custom_components/j4_faults/manifest.json").is_file()
    assert not (ROOT / "custom_components/j4_faults").exists()
    plugin = (ROOT / "custom_components/vtherm_smart_boiler").rglob("*.py")
    assert not [p for p in plugin if "j4_faults" in p.read_text(encoding="utf-8")]
    assert "\nj4_faults:\n" in (ROOT / "devenv/config/configuration.yaml").read_text(
        encoding="utf-8"
    )
    assert "j4_faults" not in (ROOT / "devenv/config/starts.yaml").read_text(encoding="utf-8")
    for name in ("relay", "entity", "standalone"):
        text = (ROOT / f"devenv/config/{name}.yaml").read_text(encoding="utf-8")
        assert "\nj4_faults:\n" in text, name


# --- Versions only on the user's word (2026-11-17): --own-vt and --ha, the remote part run here --


def test_a_deploy_keeps_the_home_assistant_version_the_instance_runs(tmp_path: Path) -> None:
    """Versions change only on the user's word: without --ha, an instance deployed before keeps
    the image its compose.yaml named, then the one its .env keeps; VT and SmartPI as vendored,
    their compose file in COMPOSE_FILE."""
    d = _deploy_root(tmp_path)
    (d.instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    result = _go(d)
    assert result.returncode == 0, result.stderr
    env = _env(d.instance)
    assert env["HA_VERSION"] == "2026.9.3"
    assert env["COMPOSE_FILE"] == "compose.yaml:compose.vendored.yaml"
    assert (d.instance / "custom_components/versatile_thermostat/manifest.json").is_file()
    assert "${HA_VERSION:?" in (d.instance / "compose.yaml").read_text(encoding="utf-8")
    assert d.log.read_text(encoding="utf-8").splitlines() == [
        "compose up -d",
        "compose restart homeassistant",
    ]
    again = _go(d)
    assert again.returncode == 0, again.stderr
    assert _env(d.instance)["HA_VERSION"] == "2026.9.3"  # from its .env now


def test_ha_sets_the_version_on_the_users_word(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    (d.instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    result = _go(d, "--ha", "2026.11.1")
    assert result.returncode == 0, result.stderr
    assert _env(d.instance)["HA_VERSION"] == "2026.11.1"
    kept = _go(d)
    assert kept.returncode == 0, kept.stderr
    assert _env(d.instance)["HA_VERSION"] == "2026.11.1"


def test_an_unknown_version_stops_the_deploy_before_anything_changes(tmp_path: Path) -> None:
    """A new instance without --ha: neither a .env nor a compose.yaml to keep a version from —
    the deploy stops, nothing unpacked, written or started, and nothing of the run is left."""
    d = _deploy_root(tmp_path)
    result = _go(d)
    assert result.returncode == 4
    assert "--ha VERSION" in result.stderr
    assert sorted(path.name for path in d.instance.iterdir()) == [".vtherm-smart-boiler-test-ha"]
    assert not d.log.exists()
    assert _tmp_entries(d) == []


def test_own_vt_sends_neither_vt_nor_smartpi_and_mounts_the_instances_own(
    tmp_path: Path,
) -> None:
    """--own-vt (the user, 2026-11-17): VT and SmartPI are neither sent nor mounted — vendor/
    is not even needed — and COMPOSE_FILE leaves compose.vendored.yaml out, so the instance runs
    those installed in its own config/custom_components; the plugin and the simulator go as
    always."""
    d = _deploy_root(tmp_path, vendor=False)
    (d.instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    for name in COMPONENT_NAMES:
        own = d.instance / "config/custom_components" / name
        own.mkdir(parents=True)
        (own / "manifest.json").write_text('{"version": "own"}', encoding="utf-8")
    dry = _dry(d, "--own-vt")
    assert dry.returncode == 0, dry.stderr
    assert "versatile_thermostat" not in dry.stdout
    assert "vtherm_smartpi" not in dry.stdout
    assert "VT and SmartPI: the instance's own (--own-vt)." in dry.stdout.splitlines()
    result = _go(d, "--own-vt")
    assert result.returncode == 0, result.stderr
    assert _env(d.instance)["COMPOSE_FILE"] == "compose.yaml"
    assert not (d.instance / "custom_components/versatile_thermostat").exists()
    assert (d.instance / "custom_components/vtherm_smart_boiler/manifest.json").is_file()
    for name in COMPONENT_NAMES:
        manifest = d.instance / "config/custom_components" / name / "manifest.json"
        assert manifest.read_text(encoding="utf-8") == '{"version": "own"}'
    assert "compose up -d" in d.log.read_text(encoding="utf-8")


def test_own_vt_without_vt_in_the_instance_stops_before_anything_changes(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path, vendor=False)
    (d.instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    result = _go(d, "--own-vt")
    assert result.returncode == 5
    assert "versatile_thermostat of its own" in result.stderr
    assert (d.instance / "compose.yaml").read_text(encoding="utf-8") == OLD_COMPOSE
    assert not (d.instance / ".env").exists()
    assert not (d.instance / ".incoming").exists()
    assert not d.log.exists()
    assert _tmp_entries(d) == []


@pytest.mark.parametrize(
    "arguments", [["--ha"], ["--ha", "--own-vt"], ["--ha", "2026.11;rm"], ["--ha", "a b"]]
)
def test_a_bad_home_assistant_version_is_refused(tmp_path: Path, arguments: list[str]) -> None:
    d = _deploy_root(tmp_path)
    result = _go(d, *arguments)
    assert result.returncode == 2
    assert "usage" in result.stderr
    assert not d.log.exists()
    assert d.network_calls() == 0


# --- The stream is the stand-in head's files (P1), and the record (P1, P5) -----------------------

CHECKOUT_FILES = [
    "devenv/compose.yaml",
    "devenv/compose.vendored.yaml",
    "devenv/config/configuration.yaml",
    f"{PLUGIN}/manifest.json",
    f"{SIM}/boiler_sim/manifest.json",
    f"{SIM}/opentherm_gw/manifest.json",
    f"{SIM}/j4_faults/manifest.json",
]


def _checkout(d: Deploy) -> str:
    """Make the root a checkout "on an older commit plus one local commit": local files in the
    deployed paths unlike the stand-in head's, a local commit, then a changed, a staged, an
    untracked and an ignored file — and a second repository's worth of state besides. Returns the
    checkout's own HEAD."""
    root = d.root
    for path in CHECKOUT_FILES:
        _write(root, path, f"LOCAL older {path}\n")
    _write(root, ".gitignore", "*.ignored\n.tmp/\nvendor/\ndevenv/local.env\ndevenv/ssh/\n")
    _git("-C", str(root), "init", "-q", "-b", "main")
    add = [".gitignore", "scripts", "devenv/compose.yaml", "devenv/compose.vendored.yaml"]
    add += ["devenv/config", "custom_components", "sim"]
    commit = ["-c", "commit.gpgsign=false", "commit", "-q", "-m"]
    _git("-C", str(root), "add", *add)
    _git("-C", str(root), *commit, "older")
    _write(root, "devenv/compose.yaml", "LOCAL local commit\n")
    _git("-C", str(root), "add", "devenv/compose.yaml")
    _git("-C", str(root), *commit, "a local commit")
    with (root / "devenv/compose.vendored.yaml").open("a", encoding="utf-8") as handle:
        handle.write("LOCAL changed\n")
    _write(root, f"{PLUGIN}/manifest.json", "LOCAL staged\n")
    _git("-C", str(root), "add", f"{PLUGIN}/manifest.json")
    _write(root, f"{PLUGIN}/untracked.py", "LOCAL untracked\n")
    _write(root, f"{SIM}/boiler_sim/untracked.py", "LOCAL untracked\n")
    _write(root, f"{PLUGIN}/cache.ignored", "LOCAL ignored\n")
    return _git("-C", str(root), "rev-parse", "HEAD")


def _assert_the_stream(
    d: Deploy,
    result: subprocess.CompletedProcess[str],
    mode: str,
    *,
    config: str = "configuration",
    commit: str | None = None,
) -> None:
    """The dry run's list, or what a real deploy put in the instance, is exactly the stand-in
    head's files of the deployed paths (``commit``: those of that commit instead; and the local
    ``vendor/`` files), none of the checkout's."""
    assert result.returncode == 0, result.stderr
    expected = _expected_stream(d, config=config, commit=commit)
    assert expected["compose.yaml"]
    if mode == "dry":
        listed = _listing(result.stdout)
        assert {kind for kind, _size in listed.values()} <= {"-", "d"}
        files = {name: size for name, (kind, size) in listed.items() if kind == "-"}
        assert files == {path: len(data) for path, data in expected.items()}
    else:
        assert _instance_files(d.instance) == expected


@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_the_stream_is_the_stand_in_heads_files_and_nothing_of_the_checkout(
    tmp_path: Path, mode: str
) -> None:
    """P1: the checkout on an older commit plus one local commit, with a changed, staged,
    untracked and ignored file in the deployed paths: the stream is exactly the stand-in head's
    files there; the record is ``SOURCE=github`` with the stand-in head's ``COMMIT`` and
    ``TREE`` — never the checkout's; the checkout's own repository is left as it was."""
    d = _deploy_root(tmp_path)
    local_head = _checkout(d)
    assert local_head != d.project.head()
    git_folder = _snapshot(d.root / ".git")
    result = (_dry if mode == "dry" else _deploy)(d)
    _assert_the_stream(d, result, mode)
    record = _record(result.stdout)
    assert (record["COMMIT"], record["TREE"]) == (d.project.head(), d.project.tree())
    assert local_head not in result.stdout + result.stderr
    assert result.stderr == ""
    if mode == "deploy":
        kept = _kept(d.instance)
        assert (kept["COMMIT"], kept["TREE"]) == (d.project.head(), d.project.tree())
        everything = b"".join(_instance_files(d.instance).values())
        assert b"LOCAL" not in everything
        assert not (d.instance / f"{PLUGIN}/untracked.py").exists()
        assert not (d.instance / f"{PLUGIN}/cache.ignored").exists()
    assert _snapshot(d.root / ".git") == git_folder  # no question to the checkout's own git
    assert _tmp_entries(d) == []


def test_the_dry_run_names_the_stand_in_heads_commit_and_tree(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    result = _dry(d)
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0] == "Would deploy to the test HA named in devenv/local.env:"
    head, tree = d.project.head(), d.project.tree()
    assert len(head) == 40
    assert f"Source: qas on GitHub ({d.repository}), commit {head}." in lines
    assert "Home Assistant: the version the instance runs." in lines
    assert "VT and SmartPI: as vendored." not in lines  # gone with W39
    record = _record(result.stdout)
    assert (record["COMMIT"], record["TREE"]) == (head, tree)
    assert {"compose.yaml", f"{PLUGIN}/manifest.json"} <= set(_listing(result.stdout))
    assert "deployed.txt" not in _listing(result.stdout)
    assert result.stderr == ""
    assert "DEPLOYED_AT" not in result.stdout  # the time is in the kept file only


def test_the_dry_run_shows_the_new_head_after_a_commit_there(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    first = _record(_dry(d).stdout)
    new_commit = d.project.commit(files={f"{PLUGIN}/added.py": "x = 1\n"})
    result = _dry(d)
    assert result.returncode == 0, result.stderr
    record = _record(result.stdout)
    assert record["COMMIT"] == new_commit != first["COMMIT"]
    assert record["TREE"] == d.project.tree(new_commit) != first["TREE"]
    assert f"{PLUGIN}/added.py" in _listing(result.stdout)
    _assert_the_stream(d, result, "dry")


def test_a_deploy_keeps_the_record_beside_the_instance(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    result = _deploy(d)
    assert result.returncode == 0, result.stderr
    kept = _kept(d.instance)
    assert (kept["COMMIT"], kept["TREE"]) == (d.project.head(), d.project.tree())
    assert (kept["VT"], kept["SMARTPI"]) == (d.pins[VT].version, d.pins[SMARTPI].version)
    assert kept["VT_NEWEST"].removeprefix("v") == d.pins[VT].version
    assert kept["SMARTPI_NEWEST"].removeprefix("v") == d.pins[SMARTPI].version
    lines = result.stdout.splitlines()
    deployed = next(i for i, line in enumerate(lines) if line.startswith("Deployed to "))
    printed = next(i for i, line in enumerate(lines) if line.startswith("Record:"))
    assert printed > deployed
    assert lines[deployed] == (
        "Deployed to host.invalid (container ha-test, port 8123); Home Assistant is restarting."
    )
    assert _record(result.stdout) == {key: kept[key] for key in RECORD_KEYS}
    assert "DEPLOYED_AT" not in result.stdout
    assert "CHANGES" not in result.stdout + (d.instance / "deployed.txt").read_text()
    assert "Uncommitted" not in result.stdout + result.stderr
    # The record is its own file: the instance's .env keeps its five settings, nothing more.
    assert set(_env(d.instance)) == {
        "HA_CONTAINER",
        "HA_PORT",
        "TZ",
        "HA_VERSION",
        "COMPOSE_FILE",
    }
    assert (d.instance / PLUGIN / "manifest.json").is_file()
    assert _tmp_entries(d) == []


def test_the_dry_run_and_the_deploy_record_the_same_state(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    _checkout(d)  # whatever the checkout holds changes nothing
    dry = _dry(d)
    real = _deploy(d)
    assert dry.returncode == 0, dry.stderr
    assert real.returncode == 0, real.stderr
    assert _record(dry.stdout) == _record(real.stdout)
    record_lines = [
        line for line in dry.stdout.splitlines() + real.stdout.splitlines() if "Record:" in line
    ]
    assert len(record_lines) == 2
    assert record_lines[0] == record_lines[1]  # the one line, word for word, in both
    kept = _kept(d.instance)
    assert {key: kept[key] for key in RECORD_KEYS} == _record(dry.stdout)


def test_the_deploy_time_is_utc_whatever_the_machines_zone(tmp_path: Path) -> None:
    """DEPLOYED_AT is the deploying machine's UTC time: a zone far from UTC, set in the
    environment and in the local file, does not move it."""
    d = _deploy_root(tmp_path)
    local = d.root / "devenv/local.env"
    local.write_text(local.read_text(encoding="utf-8") + "export TZ=UTC-14\n", encoding="utf-8")
    result = _deploy(d, env={"TZ": "UTC-14"})
    assert result.returncode == 0, result.stderr
    assert _kept(d.instance)["DEPLOYED_AT"].endswith("Z")  # _kept checks it is near UTC now


@pytest.mark.parametrize("name", ["a b", "it's"])
def test_a_root_whose_path_has_a_space_or_a_quote_is_recorded(tmp_path: Path, name: str) -> None:
    parent = tmp_path / name
    parent.mkdir()
    d = _deploy_root(tmp_path, root_parent=parent)
    result = _dry(d)
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout)["COMMIT"] == d.project.head()
    real = _deploy(d)
    assert real.returncode == 0, real.stderr
    assert _kept(d.instance)["COMMIT"] == d.project.head()
    assert _tmp_entries(d) == []


def test_a_root_reached_through_a_link_is_recorded(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    link = tmp_path / "link"
    link.symlink_to(d.root, target_is_directory=True)
    result = _dry(d, script=link / d.script.relative_to(d.root))  # the copy, through the link
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout)["COMMIT"] == d.project.head()
    assert _tmp_entries(d) == []  # the folder was made in the root itself, and is gone


def test_the_record_does_not_depend_on_the_working_directory(tmp_path: Path) -> None:
    """The script is run from another repository: the record is still the stand-in head's."""
    d = _deploy_root(tmp_path)
    other = tmp_path / "elsewhere"
    other.mkdir()
    _write(other, "file.txt", "other\n")
    _git("-C", str(other), "init", "-q")
    _git("-C", str(other), "add", "file.txt")
    _git("-C", str(other), "-c", "commit.gpgsign=false", "commit", "-q", "-m", "other")
    result = _dry(d, cwd=other)
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout)["COMMIT"] == d.project.head()
    assert not (other / ".tmp").exists()  # the run's folder is the root's, not the caller's
    assert sorted(p.name for p in other.iterdir()) == [".git", "file.txt"]


# --- Each deploy's record, and the stops ---------------------------------------------------------


def test_each_deploy_replaces_the_record(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    first = _deploy(d)
    assert first.returncode == 0, first.stderr
    one = _kept(d.instance)
    assert (one["COMMIT"], one["TREE"]) == (d.project.head(), d.project.tree())
    new_commit = d.project.commit(files={f"{PLUGIN}/added.py": "x = 1\n"})
    second = _deploy(d)
    assert second.returncode == 0, second.stderr
    two = _kept(d.instance)  # still eight lines: replaced, not appended to
    assert (two["COMMIT"], two["TREE"]) == (new_commit, d.project.tree(new_commit))
    assert new_commit != one["COMMIT"]
    assert two["TREE"] != one["TREE"]
    assert (d.instance / PLUGIN / "added.py").is_file()


def test_each_instance_keeps_its_own_record(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    second = d.add_instance(2)
    first_commit = d.project.head()
    assert _deploy(d).returncode == 0
    new_commit = d.project.commit(files={f"{PLUGIN}/added.py": "x = 1\n"})
    result = _deploy(d, "--instance", "2")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout)["COMMIT"] == new_commit
    assert _kept(d.instance)["COMMIT"] == first_commit
    assert _kept(second)["COMMIT"] == new_commit
    assert (d.instance / ".env").read_text() != (second / ".env").read_text()
    assert not (d.instance / PLUGIN / "added.py").exists()
    assert (second / PLUGIN / "added.py").is_file()


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
@pytest.mark.parametrize("case", ["no_marker", "unknown_version", "own_vt_without_vt"])
def test_a_deploy_that_stops_before_anything_changes_leaves_the_record_as_it_was(
    tmp_path: Path, case: str, earlier: bool
) -> None:
    d = _deploy_root(tmp_path, vendor=case != "own_vt_without_vt")
    arguments: tuple[str, ...] = ()
    if case == "no_marker":
        (d.instance / ".vtherm-smart-boiler-test-ha").unlink()
        arguments, code = ("--ha", HA_VERSION), 3
    elif case == "unknown_version":
        code = 4
    else:
        (d.instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
        arguments, code = ("--own-vt",), 5
    if earlier:
        (d.instance / "deployed.txt").write_bytes(OLD_RECORD)
    result = _go(d, *arguments)
    assert result.returncode == code, result.stderr
    assert "Deployed to" not in result.stdout
    assert "Record:" not in result.stdout
    if earlier:
        assert (d.instance / "deployed.txt").read_bytes() == OLD_RECORD
    else:
        assert not (d.instance / "deployed.txt").exists()
    assert _tmp_entries(d) == []


# --- The dry run changes nothing -----------------------------------------------------------------


def test_the_dry_run_writes_nothing_not_even_into_the_checkout(tmp_path: Path) -> None:
    """The dry run leaves every byte and time under the root, the checkout's own repository
    included, as it was (``.tmp/`` may be made; what the run put in it is gone), and writes no
    deployed.txt anywhere."""
    d = _deploy_root(tmp_path)
    _checkout(d)
    tracked = d.root / "devenv/compose.yaml"
    later = tracked.stat().st_mtime + 10
    os.utime(tracked, (later, later))  # same content, another time

    def outside_tmp() -> dict[str, object]:
        return {k: v for k, v in _snapshot(d.root).items() if k != ".tmp"}

    before = outside_tmp()
    instance_before = _snapshot(d.instance)
    result = _dry(d)
    assert result.returncode == 0, result.stderr
    assert outside_tmp() == before
    assert _snapshot(d.instance) == instance_before
    assert _tmp_entries(d) == []
    assert not list(tmp_path.rglob("deployed.txt"))


# --- The record's life on the host (unchanged by W39 but for the record's fields) ----------------


def _standin(
    base: Path,
    name: str,
    *,
    in_dir: Path,
    fail_on: str | None = None,
    log: Path | None = None,
    only: str | None = None,
    before_failing: str = "",
) -> None:
    """A stand-in for a tool the host's command uses, first in PATH. It hands every call on to
    the real tool, except: calls not made in ``in_dir`` (the instance's folder: the host's
    command runs there) or not matching ``only`` are never touched; with ``log`` each call is
    written down with whether deployed.txt is there at that moment; a call whose arguments
    contain ``fail_on`` runs ``before_failing`` and exits 1."""
    real = shutil.which(name)
    assert real, name
    lines = ["#!/bin/sh", f'[ "$PWD" = "{in_dir}" ] || exec "{real}" "$@"']
    if only:
        lines.append(f'case " $*" in {only}) ;; *) exec "{real}" "$@" ;; esac')
    if log:
        lines.append(
            "if [ -e deployed.txt ] || [ -L deployed.txt ]; then state=present; "
            "else state=absent; fi"
        )
        lines.append(f'echo "{name} $state $*" >> "{log}"')
    if fail_on:
        before = f"{before_failing}; " if before_failing else ""
        lines.append(f'case "$*" in *"{fail_on}"*) {before}exit 1 ;; esac')
    lines.append(f'exec "{real}" "$@"')
    _executable(base / "bin" / name, "\n".join(lines) + "\n")


def _docker_standin(base: Path, log: Path, *, fail_on: str | None = None) -> None:
    """Writes each call with whether deployed.txt is there; fails where the arguments hold
    ``fail_on``."""
    lines = [
        "#!/bin/sh",
        "if [ -f deployed.txt ]; then r=present; else r=absent; fi",
        f'echo "$* record=$r" >> "{log}"',
    ]
    if fail_on:
        lines.append(f'case "$*" in *"{fail_on}"*) exit 1 ;; esac')
    _executable(base / "bin" / "docker", "\n".join(lines) + "\n")


def _unlock(folder: Path) -> None:
    if folder.exists():
        for path in [folder, *folder.rglob("*")]:
            if path.is_dir() and not path.is_symlink():
                path.chmod(0o755)


def _needs_permissions() -> None:
    if os.geteuid() == 0:
        pytest.skip("root ignores directory permissions: this case cannot be brought about")


def _assert_stopped(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode != 0
    assert "Deployed to" not in result.stdout
    assert "Record:" not in result.stdout


def _no_record(instance: Path) -> bool:
    path = instance / "deployed.txt"
    return not path.exists() and not path.is_symlink()


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
def test_the_earlier_record_goes_after_the_unpacking_and_before_the_first_replacement(
    tmp_path: Path, earlier: bool
) -> None:
    d = _deploy_root(tmp_path)
    steps = tmp_path / "steps.log"
    docker_log = tmp_path / "docker-state.log"
    _standin(tmp_path, "tar", log=steps, only='*" -x"*', in_dir=d.instance)
    _standin(tmp_path, "mv", log=steps, in_dir=d.instance)
    _docker_standin(tmp_path, docker_log)
    if earlier:
        (d.instance / "deployed.txt").write_bytes(OLD_RECORD)
    result = _deploy(d)
    assert result.returncode == 0, result.stderr
    entries = steps.read_text(encoding="utf-8").splitlines()
    assert entries[0].startswith("tar present " if earlier else "tar absent "), entries
    moves = [line for line in entries if line.startswith("mv ")]
    assert moves
    assert all(line.startswith("mv absent ") for line in moves), entries
    started = docker_log.read_text(encoding="utf-8").splitlines()
    assert len(started) == 2
    assert all(line.endswith("record=present") for line in started), started
    kept = _kept(d.instance)
    assert (kept["COMMIT"], kept["TREE"]) == (d.project.head(), d.project.tree())


def test_an_earlier_record_with_other_content_is_replaced_whole(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    (d.instance / "deployed.txt").write_bytes(OLD_RECORD * 20 + b"no end of line")
    result = _deploy(d)
    assert result.returncode == 0, result.stderr
    kept = _kept(d.instance)  # exactly eight lines
    assert kept["COMMIT"] == d.project.head()
    assert b"old" not in (d.instance / "deployed.txt").read_bytes()


def test_a_read_only_earlier_record_is_replaced(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    (d.instance / "deployed.txt").write_bytes(OLD_RECORD)
    (d.instance / "deployed.txt").chmod(0o444)
    result = _deploy(d)
    assert result.returncode == 0, result.stderr
    assert _kept(d.instance)["COMMIT"] == d.project.head()


def test_an_earlier_record_that_is_a_link_is_replaced_not_followed(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    elsewhere = tmp_path / "elsewhere.txt"
    elsewhere.write_text("keep\n", encoding="utf-8")
    (d.instance / "deployed.txt").symlink_to(elsewhere)
    result = _deploy(d)
    assert result.returncode == 0, result.stderr
    assert not (d.instance / "deployed.txt").is_symlink()
    assert elsewhere.read_text(encoding="utf-8") == "keep\n"
    assert _kept(d.instance)["COMMIT"] == d.project.head()


BREAKAGES = {
    "read_only_config_folder": None,
    "read_only_components_folder": None,
    "mv_fails_on_the_configuration": "config/configuration.yaml",
    "mv_fails_on_the_first_component": "custom_components/vtherm_smart_boiler",
    "mv_fails_on_the_last_component": "custom_components/j4_faults",
}


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
@pytest.mark.parametrize("breakage", list(BREAKAGES))
def test_a_deploy_that_breaks_off_half_way_leaves_no_record_at_all(
    tmp_path: Path, breakage: str, earlier: bool
) -> None:
    """Some files are replaced, not all: the host holds a mix, so neither the earlier record
    (it names the earlier files) nor a new one (the new files are not all there) may stand."""
    d = _deploy_root(tmp_path)
    instance = d.instance
    locked: Path | None = None
    if breakage.startswith("read_only"):
        _needs_permissions()
        locked = instance / ("config" if "config" in breakage else "custom_components")
        locked.mkdir()
        locked.chmod(0o555)
    else:
        _standin(tmp_path, "mv", fail_on=BREAKAGES[breakage] or "", in_dir=instance)
    if earlier:
        (instance / "deployed.txt").write_bytes(OLD_RECORD)
    try:
        result = _deploy(d)
    finally:
        if locked:
            locked.chmod(0o755)
    assert (instance / "compose.yaml").is_file()  # the break came after the first replacement
    _assert_stopped(result)
    assert _no_record(instance)
    assert not (instance / ".env").exists()
    assert not d.log.exists()  # no container was started
    assert _tmp_entries(d) == []


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
@pytest.mark.parametrize("failing", ["up", "restart"])
def test_a_failed_start_of_the_containers_keeps_the_new_record(
    tmp_path: Path, failing: str, earlier: bool
) -> None:
    d = _deploy_root(tmp_path)
    docker_log = tmp_path / "docker-state.log"
    _docker_standin(tmp_path, docker_log, fail_on=f"compose {failing}")
    if earlier:
        (d.instance / "deployed.txt").write_bytes(OLD_RECORD)
    result = _deploy(d)
    assert result.returncode != 0
    assert "Deployed to" not in result.stdout
    kept = _kept(d.instance)
    assert (kept["COMMIT"], kept["TREE"]) == (d.project.head(), d.project.tree())
    for name in ALL_COMPONENTS:  # the files the record names are all in place
        assert (d.instance / "custom_components" / name / "manifest.json").is_file(), name
    assert (d.instance / "compose.yaml").is_file()
    assert (d.instance / "config/configuration.yaml").is_file()
    started = docker_log.read_text(encoding="utf-8").splitlines()
    assert started[0].startswith("compose up")
    assert started[0].endswith("record=present")
    assert any(line.startswith(f"compose {failing}") for line in started)
    assert _tmp_entries(d) == []


# --- A failed unpacking stops the deploy ---


STALE_TEXT = "STALE-INCOMING-FILE\n"  # a word no plugin file holds


def _stale_incoming(instance: Path) -> None:
    """What an earlier deploy left in .incoming: a whole tree that would be put in place if the
    host's command went on."""
    stale = instance / ".incoming"
    for relative in ("compose.yaml", "compose.vendored.yaml", "config/configuration.yaml"):
        _write(stale, relative, STALE_TEXT)
    for name in ALL_COMPONENTS:
        _write(stale, f"custom_components/{name}/manifest.json", STALE_TEXT)


def _without_incoming(instance: Path) -> dict[str, object]:
    return {k: v for k, v in _snapshot(instance).items() if not k.startswith(".incoming")}


def _assert_nothing_replaced(
    result: subprocess.CompletedProcess[str], d: Deploy, before: dict[str, object]
) -> None:
    _assert_stopped(result)
    assert _without_incoming(d.instance) == before  # files, .env and deployed.txt as they were
    assert not d.log.exists()  # no container was started


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
@pytest.mark.parametrize("locked", ["whole_folder", "folder_inside"])
def test_an_old_incoming_folder_that_cannot_be_removed_stops_the_deploy(
    tmp_path: Path, locked: str, earlier: bool
) -> None:
    _needs_permissions()
    d = _deploy_root(tmp_path)
    instance = d.instance
    _stale_incoming(instance)
    (instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    if earlier:
        (instance / "deployed.txt").write_bytes(OLD_RECORD)
    before = _without_incoming(instance)
    target = instance / ".incoming" / ("custom_components" if locked == "folder_inside" else "")
    target.chmod(0o555)
    try:
        result = _deploy(d)
    finally:
        _unlock(instance / ".incoming")
    _assert_nothing_replaced(result, d, before)
    assert (instance / "compose.yaml").read_text(encoding="utf-8") == OLD_COMPOSE


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
@pytest.mark.parametrize("step", ["removing", "making", "extracting", "extracting_half"])
def test_each_step_of_the_unpacking_stops_the_deploy_when_it_fails(
    tmp_path: Path, step: str, earlier: bool
) -> None:
    d = _deploy_root(tmp_path)
    instance = d.instance
    (instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    if step == "removing":
        _stale_incoming(instance)  # writable: only the stand-in refuses to remove it
        _standin(tmp_path, "rm", fail_on=".incoming", in_dir=instance)
    elif step == "making":
        _standin(tmp_path, "mkdir", fail_on=".incoming", in_dir=instance)
    elif step == "extracting":
        _standin(
            tmp_path,
            "tar",
            only='*" -x"*',
            fail_on="-x",
            before_failing="cat > /dev/null",
            in_dir=instance,
        )
    else:
        _standin(
            tmp_path,
            "tar",
            only='*" -x"*',
            fail_on="-x",
            before_failing=(
                "cat > /dev/null; printf 'PARTIAL-INCOMING-FILE\\n' > .incoming/compose.yaml"
            ),
            in_dir=instance,
        )
    if earlier:
        (instance / "deployed.txt").write_bytes(OLD_RECORD)
    before = _without_incoming(instance)
    result = _deploy(d)
    _assert_nothing_replaced(result, d, before)
    for path in instance.rglob("*"):
        if ".incoming" not in path.parts and path.is_file():
            assert b"STALE-INCOMING-FILE" not in path.read_bytes()
            assert b"PARTIAL-INCOMING-FILE" not in path.read_bytes()
    assert _tmp_entries(d) == []


def test_an_old_incoming_folder_that_can_be_removed_is_no_problem(tmp_path: Path) -> None:
    """Left by a deploy that broke off: removed, its files never put in place."""
    d = _deploy_root(tmp_path)
    _stale_incoming(d.instance)
    _write(d.instance / ".incoming", "extra/other.txt", STALE_TEXT)
    (d.instance / "deployed.txt").write_bytes(OLD_RECORD)
    result = _deploy(d)
    assert result.returncode == 0, result.stderr
    assert not (d.instance / ".incoming").exists()
    for path in d.instance.rglob("*"):
        if path.is_file():
            assert b"STALE-INCOMING-FILE" not in path.read_bytes(), path
    assert not (d.instance / "extra").exists()
    kept = _kept(d.instance)
    assert (kept["COMMIT"], kept["TREE"]) == (d.project.head(), d.project.tree())


# --- The time of the record ---

GOOD_TIME = "2026-12-20T19:50:26Z"
DATE_ANSWERS = {
    "fails": ("", 1),
    "fails_after_a_valid_time": (f"{GOOD_TIME}\n", 1),
    "prints_nothing": ("", 0),
    "other_form_text": ("Sun Dec 20 19:50:26 UTC 2026\n", 0),
    "other_form_space": ("2026-12-20 19:50:26\n", 0),
    "other_form_offset": ("2026-12-20T19:50:26+00:00\n", 0),
    "no_zone_mark": ("2026-12-20T19:50:26\n", 0),
    "lower_case_z": ("2026-12-20T19:50:26z\n", 0),
    "quote": ("'; touch {inj}; '\n", 0),
    "command_substitution": ("$(touch {inj})\n", 0),
    "backticks": ("`touch {inj}`\n", 0),
    "two_lines": (f"{GOOD_TIME}\n2026-12-20T19:50:27Z\n", 0),
    "valid_then_command": (f"{GOOD_TIME}\ntouch {{inj}}\n", 0),
    "valid_then_semicolon": (f"{GOOD_TIME}; touch {{inj}}\n", 0),
}


def _date_standin(base: Path, text: str, code: int) -> None:
    (base / "bin/date-answer.txt").write_text(text, encoding="utf-8")
    _executable(base / "bin/date", f'#!/bin/sh\ncat "{base}/bin/date-answer.txt"\nexit {code}\n')


@pytest.mark.parametrize("answer", list(DATE_ANSWERS))
def test_a_time_that_is_not_in_the_form_says_unknown_and_the_deploy_goes_on(
    tmp_path: Path, answer: str
) -> None:
    d = _deploy_root(tmp_path)
    text, code = DATE_ANSWERS[answer]
    _date_standin(tmp_path, text.replace("{inj}", str(tmp_path / "INJECTED")), code)
    dry = _dry(d)
    assert dry.returncode == 0, dry.stderr
    assert not list(tmp_path.rglob("deployed.txt"))
    real = _deploy(d)
    assert real.returncode == 0, real.stderr
    assert "Deployed to host.invalid" in real.stdout
    assert _record(real.stdout) == _record(dry.stdout)
    kept = _kept(d.instance, unknown_time=True)
    assert (kept["COMMIT"], kept["TREE"]) == (d.project.head(), d.project.tree())
    assert not list(tmp_path.rglob("INJECTED"))
    assert sorted(path.name for path in d.instance.iterdir()) == [
        ".env",
        ".vtherm-smart-boiler-test-ha",
        "compose.vendored.yaml",
        "compose.yaml",
        "config",
        "custom_components",
        "deployed.txt",
    ]


def test_a_time_in_the_form_is_kept_as_the_machine_gives_it(tmp_path: Path) -> None:
    """The other side of the boundary: a stand-in that answers in the form is taken whole."""
    d = _deploy_root(tmp_path)
    _date_standin(tmp_path, f"{GOOD_TIME}\n", 0)
    result = _deploy(d)
    assert result.returncode == 0, result.stderr
    assert (d.instance / "deployed.txt").read_text(encoding="utf-8").splitlines()[0] == (
        f"DEPLOYED_AT={GOOD_TIME}"
    )


# --- P4: the real script, read as text -----------------------------------------------------------

GIT_GH_WORDS = (
    'GIT_GH=(env -i PATH="$PATH" HOME=/nonexistent LC_ALL=C GIT_CONFIG_GLOBAL=/dev/null '
    "GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0"
    ' GIT_ALLOW_PROTOCOL="$GIT_PROTOCOLS" GIT_NO_REPLACE_OBJECTS=1 '
    "git -c credential.helper= -c core.askPass= -c http.followRedirects=false)"
)
READ_LATEST_WORDS = (
    'READ_LATEST=(env -i PATH="$PATH" HOME=/nonexistent LC_ALL=C '
    "curl -q --silent --proto =https --max-time 60 -w '%{http_code}')"
)
SETTINGS = [
    "REPOSITORY='https://github.com/Shadow-230/vtherm-smart-boiler'",
    "BRANCH='qas'",
    "GIT_PROTOCOLS='https'",
    "UPSTREAM_GIT='https://github.com'",
    "UPSTREAM_API='https://api.github.com'",
]


def _words(text: str) -> str:
    """The text with every run of blanks and line breaks one space (a backslash-newline gone)."""
    return " ".join(text.replace("\\\n", " ").split())


def _code(text: str) -> str:
    """The script without its comment lines and its quoted strings."""
    lines = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
    code = "\n".join(lines)
    code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', code, flags=re.DOTALL)
    return re.sub(r"'[^']*'", "''", code)


def test_the_script_names_its_addresses_in_five_settings() -> None:
    """P4: fact 6's address, ``https`` only, branch ``qas``; the API's address; each setting on a
    line of its own, once, after ``set -euo pipefail`` — the lines a test's copy replaces."""
    lines = SCRIPT.read_text(encoding="utf-8").splitlines()
    start = lines.index("set -euo pipefail")
    for setting in SETTINGS:
        assert lines.count(setting) == 1, setting
        assert lines.index(setting) > start, setting
    # ... and no other code line names an address: they come only through these settings.
    # The text is read with its quoted strings (an address is almost always quoted): comment
    # lines and the five setting lines are the only ones left out.
    addressed = _addressed_lines(SCRIPT.read_text(encoding="utf-8"))
    assert addressed == [], addressed
    assert 'GIT_ALLOW_PROTOCOL="$GIT_PROTOCOLS"' in SCRIPT.read_text(encoding="utf-8")


def _addressed_lines(text: str) -> list[str]:
    """The lines that hold an address, in the text without comment lines and without the five
    setting lines — quoted strings included (``python3 -c 'urlopen("https://…")'``, ``wget``)."""
    lines = [
        line
        for line in text.splitlines()
        if not line.lstrip().startswith("#") and line not in SETTINGS
    ]
    return [line for line in lines if "://" in line or "github.com" in line]


@pytest.mark.parametrize(
    "line",
    [
        "python3 -c 'import urllib.request as u; u.urlopen(\"https://example.invalid/x\")'",
        'wget "https://example.invalid/x"',
        "curl 'http://example.invalid/x'",
        'echo "see github.com"',
        "  REPOSITORY2='https://github.com/x/y'",
    ],
)
def test_the_address_check_sees_a_quoted_address(line: str) -> None:
    assert _addressed_lines("set -e\n" + line + "\n") == [line]


def test_the_address_check_leaves_comments_and_the_five_settings_alone() -> None:
    text = "# see https://github.com/x\n" + "\n".join(SETTINGS) + "\n   # github.com\nexit 0\n"
    assert _addressed_lines(text) == []


def test_the_script_clones_one_branch_one_commit_deep_with_no_tags() -> None:
    words = _words(SCRIPT.read_text(encoding="utf-8"))
    assert (
        'clone --bare --depth 1 --single-branch --branch "$BRANCH" --no-tags "$REPOSITORY"' in words
    )
    # the two calls that name the address: the clone, and the fetch of an earlier commit's history
    # (--commit), which reads the branch only and never asks for a commit by its hash
    assert words.count('"$REPOSITORY"') == 2
    assert (
        '--git-dir="$CLONE" fetch --depth 2147483647 --no-tags "$REPOSITORY"'
        ' "+refs/heads/$BRANCH:refs/heads/$BRANCH"' in words
    )
    assert "$UPSTREAM_GIT/" in words
    assert "$UPSTREAM_API/repos/" in words
    assert "/releases/latest" in words


def test_git_runs_with_only_the_listed_variables_and_the_three_settings() -> None:
    """The ``env -i`` list: only PATH, HOME=/nonexistent, LC_ALL=C and git's listed variables; the
    three ``-c`` settings (no credential helper, no askpass, no redirects followed)."""
    words = _words(SCRIPT.read_text(encoding="utf-8"))
    assert GIT_GH_WORDS in words
    assert words.count("GIT_GH=(") == 1


def test_curl_reads_the_release_with_the_listed_options_only() -> None:
    """``curl -q`` first, ``https`` only, 60 s, the status apart from the body (``-w``, the body
    in a file); no ``--fail``, ``-L``, ``-n``, header, user or config file."""
    text = SCRIPT.read_text(encoding="utf-8")
    words = _words(text)
    assert READ_LATEST_WORDS in words
    assert words.count("READ_LATEST=(") == 1
    call = words[words.index("READ_LATEST=(") :].split(")")[0].split()
    for refused in (
        "--fail", "-f", "-L", "--location", "-n", "--netrc", "-H", "--header", "-u", "--user",
        "-K", "--config", "--insecure", "-k", "-x", "--proxy",
    ):  # fmt: skip
        assert refused not in call, refused
    assert call[call.index("curl") + 1] == "-q"
    assert re.search(r'"\$\{READ_LATEST\[@\]\}"\s+-o\s', text), "the body goes to a file"


def test_git_and_curl_are_called_by_name_and_only_in_their_arrays() -> None:
    """The stand-ins catch every call only if ``git`` and ``curl`` are found on PATH: never a
    path, and the command word stands in the one array each."""
    text = SCRIPT.read_text(encoding="utf-8")
    code = _code(text)
    assert not re.search(r"/(?:usr/)?(?:local/)?s?bin/(?:git|curl)\b", text)
    assert not re.search(r"\$\(command -v (?:git|curl)\)|\$\(which (?:git|curl)\)", text)
    assert len(re.findall(r"(?<![\w./$-])git(?![\w./-])", code)) == 1
    assert len(re.findall(r"(?<![\w./$-])curl(?![\w./-])", code)) == 1
    assert re.search(r"(?<![\w./$-])python3 -I", text)  # by name too, in isolated mode
    for local in ("git_here", "rev-parse --show-toplevel", "status --porcelain", "git -C"):
        assert local not in text, local  # no question to the checkout's own git


def test_every_call_of_git_and_curl_has_the_interfaces_form(tmp_path: Path) -> None:
    """P4 by behaviour: every ``git`` call sees only the eight variables and begins with the three
    settings; the one clone names the stand-in address and the options; every ``curl`` call sees
    only PATH, HOME and LC_ALL and is ``-q`` first, the address last, no refused option."""
    d = _deploy_root(tmp_path)
    for mode in ("dry", "deploy"):
        assert (_dry if mode == "dry" else _deploy)(d).returncode == 0
    _assert_calls_are_as_listed(d)
    clones = [call for call in d.git_calls() if call.subcommand == "clone"]
    assert len(clones) == 2  # one per run
    for clone in clones:
        words = clone.args[2 * len(clone.settings) :]
        assert words[:8] == [
            "clone", "--bare", "--depth", "1", "--single-branch", "--branch", BRANCH, "--no-tags",
        ]  # fmt: skip
        assert words[8] == d.repository
        assert re.fullmatch(r".*/\.tmp/deploy\.[A-Za-z0-9]+(/.*)?", words[9])
    assert [call.last for call in d.curl_calls()[:2]] == [
        _api(VT, d.pins[VT].owner),
        _api(SMARTPI, d.pins[SMARTPI].owner),
    ]  # VT's first
    for call in d.git_calls():
        if call.subcommand != "clone":
            assert call.args[2 * len(call.settings)].startswith("--git-dir="), call.args


GIT_VARIABLES = {
    "PATH",
    "HOME",
    "LC_ALL",
    "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_NOSYSTEM",
    "GIT_TERMINAL_PROMPT",
    "GIT_ALLOW_PROTOCOL",
    "GIT_NO_REPLACE_OBJECTS",
}
CURL_REFUSED = {
    "--fail", "-f", "-L", "--location", "-n", "--netrc", "-H", "--header", "-u", "--user", "-K",
    "--config", "-k", "--insecure", "-x", "--proxy", "-A", "-e", "-b", "--cookie",
}  # fmt: skip


def _assert_calls_are_as_listed(d: Deploy, *, path: str | None = None) -> None:
    run_path = path or f"{d.base / 'bin'}{os.pathsep}{os.environ['PATH']}"
    assert d.git_calls(), "no git call was made"
    for call in d.git_calls():
        assert call.clean_env == {
            "PATH": run_path,
            "HOME": "/nonexistent",
            "LC_ALL": "C",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ALLOW_PROTOCOL": "file",
            "GIT_NO_REPLACE_OBJECTS": "1",
        }, call.args
        assert call.settings == [
            "credential.helper=",
            "core.askPass=",
            "http.followRedirects=false",
        ], call.args
    for call in d.curl_calls():
        assert call.clean_env == {"PATH": run_path, "HOME": "/nonexistent", "LC_ALL": "C"}
        assert call.args[0] == "-q"
        assert {"--proto", "=https", "--max-time", "60", "-w", "%{http_code}", "-o"} <= set(
            call.args
        )
        assert call.args[call.args.index("--proto") + 1] == "=https"
        assert call.args[call.args.index("--max-time") + 1] == "60"
        assert call.args[call.args.index("-w") + 1] == "%{http_code}"
        assert not CURL_REFUSED & set(call.args), call.args
        assert call.last.startswith("https://api.github.com/repos/")
        assert call.args[call.args.index("-o") + 1] != call.last


# --- N1: GitHub does not answer ------------------------------------------------------------------

# kind, text, git's exit code (None: the clone "worked"), how git's quoted words begin
CLONE_TROUBLES = {
    "fails_128": ("clone", "fail 128", 128, "fatal: unable to access the repository"),
    "fails_1": ("clone", "fail 1", 1, "fatal: unable to access the repository"),
    "login_prompt": ("clone", "prompt 128", 128, "Username for"),
    "half_a_folder": ("clone", "half", None, ""),
    "no_folder": ("clone", "none", None, ""),
}


@pytest.mark.parametrize(("trouble", "mode"), with_modes(CLONE_TROUBLES))
def test_a_clone_that_goes_wrong_is_refused(tmp_path: Path, trouble: str, mode: str) -> None:
    """N1: the stand-in ``git`` failing the clone, exiting 0 with half a folder or none, or
    printing a login prompt: refused. Where git failed, the one line holds ``could not be
    copied``, ``git clone: exit <code>`` and git's first ``fatal:`` line (else its last line)
    quoted; nothing of git's goes to standard output. Where git said nothing wrong (exit 0), the
    cause is the head's missing hash and no word of git's is quoted."""
    d = _deploy_root(tmp_path)
    kind, text, code, quoted = CLONE_TROUBLES[trouble]
    d.behave(kind, text)
    if code is None:
        result = _refused(d, mode=mode, contains=("commit", "not a full hash"))
        assert "git clone" not in result.stderr
        assert "fatal" not in result.stdout + result.stderr
    else:
        result = _refused(
            d,
            mode=mode,
            contains=("could not be copied", f"git clone: exit {code}", f'"{quoted}'),
        )
    assert "Username" not in result.stdout
    assert "fatal" not in result.stdout
    assert d.curl_calls() == []  # no later step was reached


def _quoted_text(line: str, code: int = 128) -> str:
    """The words of git the refusal's line quotes: ``(git clone: exit <code>, "<text>")``."""
    found = re.search(rf'\(git clone: exit {code}, "(.*)"\)', line)
    assert found, line
    return found.group(1)


# what git printed on its error stream, and how the words the line quotes of it begin
CLONE_WORDS = {
    "the_first_fatal_line_not_the_first_line": (
        "warning: first\nfatal: the right one\nerror: after\nhint: last\n",
        "fatal: the right one",
    ),
    "two_fatal_lines_the_first": ("fatal: one\nfatal: two\n", "fatal: one"),
    "no_fatal_line_the_last_line": ("error: first\nhint: the last one\n", "hint: the last one"),
    "no_fatal_line_no_final_break": ("error: first\nhint: no break at the end", "hint: no break"),
    "a_fatal_line_after_blank_lines": ("\n\nfatal: late\n\n", "fatal: late"),
    "the_login_prompt_without_a_break": ("Username for 'https://x.invalid': ", "Username for"),
}


@pytest.mark.parametrize(("case", "mode"), with_modes(CLONE_WORDS))
def test_a_refused_clone_quotes_gits_first_fatal_line_or_its_last(
    tmp_path: Path, case: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    said, expected = CLONE_WORDS[case]
    d.clone_says(said)
    result = _refused(d, mode=mode, contains=("could not be copied", "git clone: exit 128"))
    quoted = _quoted_text(result.stderr.splitlines()[0])
    assert quoted.startswith(expected), (quoted, expected)
    for other in ("warning: first", "error: after", "error: first", "fatal: two"):
        if other not in expected:
            assert other not in quoted, (quoted, other)
    assert result.stderr.count("\n") == 1
    assert d.curl_calls() == []


def test_a_clone_that_says_nothing_is_refused_with_its_exit_code_only(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    d.clone_says("", code=128)
    result = _refused(d, contains=("could not be copied", "(git clone: exit 128)"))
    assert 'exit 128, "' not in result.stderr


def test_what_git_prints_on_standard_output_stays_off_standard_output(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    d.clone_says("fatal: said on the error stream\n", stdout="said on the output stream\n")
    result = _refused(d, mode="dry", contains=("fatal: said on the error stream",))
    assert "said on the output stream" not in result.stdout + result.stderr
    assert "fatal" not in result.stdout


@pytest.mark.parametrize(("length", "mode"), with_modes([10, 150, 199, 200, 201, 500, 5000]))
def test_a_long_line_of_git_is_cut_at_200_characters(
    tmp_path: Path, length: int, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    words = ("fatal: " + "x" * length)[:length]
    d.clone_says(words + "\n")
    result = _refused(d, mode=mode, contains=("could not be copied", "git clone: exit 128"))
    quoted = _quoted_text(result.stderr.splitlines()[0])
    assert quoted == words[:200]
    assert len(quoted) == min(length, 200)
    assert d.curl_calls() == []


CONTROL_WORDS = {
    "escape_bell_tab_delete": (
        b"fatal: bad\x1b[31m red\x07 tab\there\x7f end\n",
        "fatal: bad?[31m red? tab?here? end",
    ),
    "carriage_returns": (b"fatal: first\rsecond\r\n", "fatal: first?second"),
    "a_form_feed_and_a_vertical_tab": (b"fatal: a\x0cb\x0bc\n", "fatal: a?b?c"),
    "unit_and_record_separators": (b"fatal: a\x1cb\x1ec\n", "fatal: a?b?c"),
    "bytes_that_are_no_text": (b"fatal: bad \xff\xfe bytes\n", "fatal: bad "),
    "a_whole_line_of_control_characters": (b"fatal: \x01\x02\x03\n", "fatal: ???"),
}


@pytest.mark.parametrize(("case", "mode"), with_modes(CONTROL_WORDS))
def test_control_characters_in_gits_words_are_made_plain(
    tmp_path: Path, case: str, mode: str
) -> None:
    """Still one line, ending in one line break: no escape, bell, tab, delete, carriage return or
    other break from git reaches the terminal."""
    d = _deploy_root(tmp_path)
    said, expected = CONTROL_WORDS[case]
    d.clone_says(said)
    result = _refused(d, mode=mode, contains=("could not be copied", "git clone: exit 128"))
    line = result.stderr.splitlines()[0]
    assert result.stderr.count("\n") == 1
    assert result.stderr.endswith("\n")
    for bad in map(chr, (0x1B, 0x07, 0x09, 0x7F, 0x0D, 0x0B, 0x0C, 0x00, 0x1C, 0x1E, 0x85, 0x2028)):
        assert bad not in result.stderr, repr(bad)
    assert all(c.isprintable() for c in line), repr(line)
    assert _quoted_text(line).startswith(expected), (_quoted_text(line), expected)


@pytest.mark.parametrize("mode", ["dry", "deploy"])
@pytest.mark.parametrize("trouble", ["no_repository", "no_branch"])
def test_a_repository_or_branch_that_is_not_there_is_refused(
    tmp_path: Path, trouble: str, mode: str
) -> None:
    """N1: no repository at the address (the real git fails to clone), or none holding ``qas``."""
    d = _deploy_root(tmp_path)
    if trouble == "no_repository":
        shutil.rmtree(d.project.git_dir)
    else:
        _git(f"--git-dir={d.project.git_dir}", "update-ref", "-d", f"refs/heads/{BRANCH}")
    _refused(d, mode=mode, contains=("could not be copied",))
    assert d.curl_calls() == []


# --- N2: a head or a tree that is not a hash -----------------------------------------------------

BAD_HASHES = {
    "short": (f"{FIXED_HASH[:7]}\n", 0),
    "sixty_four_digits": (f"{FIXED_HASH}{FIXED_HASH[:24]}\n", 0),
    "forty_one_digits": (f"{FIXED_HASH}0\n", 0),
    "capitals": (f"{FIXED_HASH.upper()}\n", 0),
    "a_word": ("not an object\n", 0),
    "empty": ("", 0),
    "fails": ("", 1),
    "two_lines": (f"{FIXED_HASH}\n{FIXED_HASH}\n", 0),
    "hash_and_text": (f"{FIXED_HASH} extra\n", 0),
    "quote": ("abc'; touch {inj}; echo '\n", 0),
    "command_substitution": ("$(touch {inj})\n", 0),
    "hash_then_command": (f"{FIXED_HASH}\ntouch {{inj}}\n", 0),
}


@pytest.mark.parametrize(("answer", "mode"), with_modes(BAD_HASHES))
@pytest.mark.parametrize("question", ["commit", "tree"])
def test_a_head_or_tree_that_is_not_a_hash_is_refused(
    tmp_path: Path, question: str, answer: str, mode: str
) -> None:
    """N2: the stand-in ``git`` answers one ``rev-parse`` question (the head's commit, or its
    tree) with text that is no full hash; the other is answered truly. Refused naming which, and
    nothing in the answer is ever run."""
    d = _deploy_root(tmp_path)
    text, code = BAD_HASHES[answer]
    d.commit_answer(question, text.replace("{inj}", str(tmp_path / "INJECTED")), code)
    _refused(d, mode=mode, contains=(question, "not a full hash"))
    assert not list(tmp_path.rglob("INJECTED"))


# --- N3: the commit lacks a deployed path, or holds what is not a plain file ---------------------


@pytest.mark.parametrize(("path", "mode"), with_modes(deployed_paths()))
def test_a_deployed_path_that_is_not_in_the_commit_is_refused(
    tmp_path: Path, path: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    d.project.commit(remove=[path])
    _refused(d, mode=mode, contains=("is not in", path))


NOT_PLAIN = {
    "link_inside_the_plugin": (
        {"links": {f"{PLUGIN}/link.py": "/etc/passwd"}},
        f"{PLUGIN}/link.py",
    ),
    "link_deep_in_the_simulator": (
        {"links": {f"{SIM}/boiler_sim/translations/link.json": "../../../../../etc/hostname"}},
        f"{SIM}/boiler_sim/translations/link.json",
    ),
    "link_for_a_whole_file": (
        {"remove": ["devenv/compose.yaml"], "links": {"devenv/compose.yaml": "/etc/hostname"}},
        "devenv/compose.yaml",
    ),
    "link_for_the_configuration": (
        {
            "remove": ["devenv/config/configuration.yaml"],
            "links": {"devenv/config/configuration.yaml": "../../../secret"},
        },
        "devenv/config/configuration.yaml",
    ),
    "link_beside_the_plugin_files": (
        {"links": {f"{SIM}/opentherm_gw/other": "manifest.json"}},
        f"{SIM}/opentherm_gw/other",
    ),
    "a_submodule": (
        {"gitlinks": {f"{SIM}/j4_faults/sub": FIXED_HASH}},
        f"{SIM}/j4_faults/sub",
    ),
}


@pytest.mark.parametrize(("case", "mode"), with_modes(NOT_PLAIN))
def test_a_link_or_a_non_plain_file_under_the_deployed_paths_is_refused(
    tmp_path: Path, case: str, mode: str
) -> None:
    """N3: a link would let ``tar --dereference`` send a local file; refused naming the path."""
    d = _deploy_root(tmp_path)
    changes, path = NOT_PLAIN[case]
    d.project.commit(**changes)
    _refused(d, mode=mode, contains=("not a plain file", path))


WRONG_KIND = {
    "the_plugin_folder_as_a_link": (
        {"remove": [PLUGIN], "links": {PLUGIN: "/etc"}},
        PLUGIN,
        "is not a folder",
    ),
    "the_plugin_folder_as_a_file": (
        {"remove": [PLUGIN], "files": {PLUGIN: "not a folder\n"}},
        PLUGIN,
        "is not a folder",
    ),
    "a_simulator_folder_as_a_link": (
        {"remove": [f"{SIM}/boiler_sim"], "links": {f"{SIM}/boiler_sim": "../../.."}},
        f"{SIM}/boiler_sim",
        "is not a folder",
    ),
    "a_simulator_folder_as_a_submodule": (
        {"remove": [f"{SIM}/j4_faults"], "gitlinks": {f"{SIM}/j4_faults": FIXED_HASH}},
        f"{SIM}/j4_faults",
        "is not in",  # a submodule's commit is not in the clone: the path is as good as missing
    ),
    "compose_as_a_folder_with_a_file": (
        {"remove": ["devenv/compose.yaml"], "files": {"devenv/compose.yaml/inner.txt": "x\n"}},
        "devenv/compose.yaml",
        "is not a plain file",
    ),
    "the_configuration_as_a_folder": (
        {
            "remove": ["devenv/config/configuration.yaml"],
            "files": {"devenv/config/configuration.yaml/inner.txt": "x\n"},
        },
        "devenv/config/configuration.yaml",
        "is not a plain file",
    ),
}


@pytest.mark.parametrize(("case", "mode"), with_modes(WRONG_KIND))
def test_a_path_of_the_wrong_kind_is_refused_with_its_own_message(
    tmp_path: Path, case: str, mode: str
) -> None:
    """N3: a folder committed as a link (or a file), a file committed as a folder: the two checks
    of the path's kind (file or folder) each stop the run, naming the path and what it should be."""
    d = _deploy_root(tmp_path)
    changes, path, words = WRONG_KIND[case]
    d.project.commit(**changes)
    result = _refused(d, mode=mode, contains=(path, words))
    for other in ("is not a folder", "is not a plain file", "is not in"):
        assert (other in result.stderr) == (other == words), (other, result.stderr)


def test_an_executable_file_is_a_plain_file(tmp_path: Path) -> None:
    """The other side of the boundary: mode 100755 passes, and goes."""
    d = _deploy_root(tmp_path)
    d.project.commit(files={f"{PLUGIN}/run.sh": "#!/bin/sh\n"}, executable=[f"{PLUGIN}/run.sh"])
    result = _deploy(d)
    assert result.returncode == 0, result.stderr
    assert (d.instance / PLUGIN / "run.sh").read_text() == "#!/bin/sh\n"


@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_a_link_outside_the_deployed_paths_is_no_matter(tmp_path: Path, mode: str) -> None:
    """Only the deployed paths are looked at: a link in a document's folder changes nothing."""
    d = _deploy_root(tmp_path)
    d.project.commit(links={"docs/link": "/etc/hostname", "tests/link": "x"})
    result = (_dry if mode == "dry" else _deploy)(d)
    _assert_the_stream(d, result, mode)


@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_a_commit_without_the_pins_file_is_refused(tmp_path: Path, mode: str) -> None:
    d = _deploy_root(tmp_path)
    d.project.commit(remove=[ACTION_PATH])
    _refused(d, mode=mode, contains=(ACTION_PATH, "is not in"))


# --- N4: the running script is not the commit's --------------------------------------------------

DIFFERENT_SCRIPTS = {
    "one_byte_more": lambda text: text + "#",
    "one_line_more": lambda text: text + "# one more line\n",
    "last_newline_gone": lambda text: text.rstrip("\n"),
    "line_ends_changed": lambda text: text.replace("\n", "\r\n"),
    "one_byte_changed": lambda text: text.replace("set -euo pipefail", "set -euo pipefaiL", 1),
    "a_space_added": lambda text: text.replace("set -euo pipefail", "set -euo  pipefail", 1),
}


@pytest.mark.parametrize(("change", "mode"), with_modes(DIFFERENT_SCRIPTS))
def test_a_script_that_differs_from_the_commits_by_a_byte_is_refused(
    tmp_path: Path, change: str, mode: str
) -> None:
    """N4: a checkout behind on that file updates first: the commit's copy of the script is
    one byte off the running one; refused before the stream is made."""
    d = _deploy_root(tmp_path)
    different = DIFFERENT_SCRIPTS[change](d.script_text)
    assert different != d.script_text
    d.project.commit(files={SCRIPT_PATH: different})
    _refused(d, mode=mode, contains=(SCRIPT_PATH, "differs"))
    assert d.script.read_text() == d.script_text
    assert d.curl_calls() == []  # no later step was reached


@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_a_commit_without_the_script_is_refused(tmp_path: Path, mode: str) -> None:
    d = _deploy_root(tmp_path)
    d.project.commit(remove=[SCRIPT_PATH])
    _refused(d, mode=mode, contains=(SCRIPT_PATH,))


# --- N5: the caller's environment ----------------------------------------------------------------


def _other_repository(tmp_path: Path) -> Path:
    other = tmp_path / "other"
    other.mkdir()
    _write(other, "file.txt", "other\n")
    _git("-C", str(other), "init", "-q")
    _git("-C", str(other), "add", "file.txt")
    _git("-C", str(other), "-c", "commit.gpgsign=false", "commit", "-q", "-m", "other")
    return other


def _hostile(tmp_path: Path) -> dict[str, dict[str, str]]:
    other = _other_repository(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    (home / ".gitconfig").write_text(
        '[url "file:///nonexistent-rewrite/"]\n\tinsteadOf = file://\n'
        "[credential]\n\thelper = !echo password=SECRET-GITCONFIG\n"
        "[core]\n\taskPass = /nonexistent/askpass\n",
        encoding="utf-8",
    )
    (home / ".curlrc").write_text('header = "Authorization: Bearer SECRET-CURLRC"\n', "utf-8")
    proxy = "http://proxy.invalid:3128"
    # GNU tar puts TAR_OPTIONS before its own options: a list of further local files, a renaming.
    extra = tmp_path / "tar-extra"
    extra.mkdir()
    (extra / "local-only.txt").write_text("a local file, never to be sent\n", encoding="utf-8")
    listing = tmp_path / "tar-list.txt"
    listing.write_text(f"{extra / 'local-only.txt'}\n", encoding="utf-8")
    other_scripts = tmp_path / "cdpath-folder"
    (other_scripts / "scripts").mkdir(parents=True)
    (other_scripts / "devenv").mkdir()
    (other_scripts / "sim").mkdir()
    return {
        "tar_options_more_files": {"TAR_OPTIONS": f"-T {listing}"},
        "tar_options_rename": {"TAR_OPTIONS": "--transform=s,^,renamed/,"},
        "cdpath": {"CDPATH": f"{other_scripts}:{tmp_path}:."},
        "git_dir_other": {"GIT_DIR": f"{other}/.git"},
        "git_dir_missing": {"GIT_DIR": f"{other}/missing"},
        "work_tree_and_index": {"GIT_WORK_TREE": str(other), "GIT_INDEX_FILE": f"{other}/.git/x"},
        "alternates": {"GIT_ALTERNATE_OBJECT_DIRECTORIES": f"{other}/.git/objects:/nonexistent"},
        "object_directory": {"GIT_OBJECT_DIRECTORY": f"{other}/missing"},
        "askpass": {"GIT_ASKPASS": "/nonexistent/askpass", "SSH_ASKPASS": "/nonexistent/ssh-ask"},
        "exec_path": {"GIT_EXEC_PATH": "/nonexistent/exec-path"},
        "ssl": {"GIT_SSL_NO_VERIFY": "true", "GIT_SSL_CAINFO": "/nonexistent/ca.pem"},
        "trace": {"GIT_TRACE_CURL": "1", "GIT_TRACE": "1", "GIT_CURL_VERBOSE": "1"},
        "template_dir": {"GIT_TEMPLATE_DIR": "/nonexistent/templates"},
        "config_parameters": {
            "GIT_CONFIG_PARAMETERS": "'url.file:///nonexistent-rewrite/.insteadof'='file://'"
        },
        "config_count": {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "url.file:///nonexistent-rewrite/.insteadOf",
            "GIT_CONFIG_VALUE_0": "file://",
        },
        "config_global": {"GIT_CONFIG_GLOBAL": f"{home}/.gitconfig", "GIT_CONFIG_NOSYSTEM": "0"},
        "namespace_and_replace": {"GIT_NAMESPACE": "other", "GIT_REPLACE_REF_BASE": "refs/x/"},
        "tokens": {"GH_TOKEN": "SECRET-GH-TOKEN", "GITHUB_TOKEN": "SECRET-GITHUB-TOKEN"},
        "curl_home": {"CURL_HOME": str(home)},
        "proxy": {
            "HTTPS_PROXY": proxy, "https_proxy": proxy, "HTTP_PROXY": proxy, "ALL_PROXY": proxy,
            "http_proxy": proxy, "all_proxy": proxy, "NO_PROXY": "",
        },
        "home_with_configs": {"HOME": str(home), "XDG_CONFIG_HOME": str(home)},
    }  # fmt: skip


HOSTILE_CASES = [
    "git_dir_other", "git_dir_missing", "work_tree_and_index", "alternates", "object_directory",
    "askpass", "exec_path", "ssl", "trace", "template_dir", "config_parameters", "config_count",
    "config_global", "namespace_and_replace", "tokens", "curl_home", "proxy", "home_with_configs",
    "tar_options_more_files", "tar_options_rename", "cdpath",
]  # fmt: skip


@pytest.mark.parametrize("mode", ["dry", "deploy"])
@pytest.mark.parametrize("case", HOSTILE_CASES)
def test_the_calling_environment_reaches_neither_git_nor_curl(
    tmp_path: Path, case: str, mode: str
) -> None:
    """N5: the caller's git variables, tokens, a proxy, a ``HOME`` with a ``.gitconfig``
    (``insteadOf``, a credential helper) and a ``.curlrc`` (a header): ``git`` and ``curl`` see
    only their lists and settings — no token or header goes out — and the run is as without."""
    d = _deploy_root(tmp_path)
    env = _hostile(tmp_path)[case]
    result = (_dry if mode == "dry" else _deploy)(d, env=env)
    _assert_the_stream(d, result, mode)
    record = _record(result.stdout)
    assert (record["COMMIT"], record["TREE"]) == (d.project.head(), d.project.tree())
    run_path = f"{d.base / 'bin'}{os.pathsep}{os.environ['PATH']}"
    _assert_calls_are_as_listed(d, path=run_path)
    seen = json.dumps([call._asdict() for call in d.git_calls() + d.curl_calls()])
    seen += result.stdout + result.stderr
    if mode == "deploy":
        seen += (d.instance / "deployed.txt").read_text()
    for secret in ("SECRET", "proxy.invalid", "nonexistent-rewrite", "nonexistent/askpass"):
        assert secret not in seen, secret


def test_every_hostile_case_is_tried(tmp_path: Path) -> None:
    assert sorted(_hostile(tmp_path)) == sorted(HOSTILE_CASES)


# --- N6: the run's folder in .tmp/ ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("case", "mode"),
    with_modes(
        ["a_file", "a_link", "a_dangling_link", "not_writable", "the_root_takes_no_new_folder"]
    ),
)
def test_a_tmp_that_cannot_hold_the_folder_is_refused_before_github(
    tmp_path: Path, case: str, mode: str
) -> None:
    """N6: ``.tmp`` a file, a link (even to a folder that exists), not writable, or not there and
    not to be made (the root takes no new folder): refused before any git or curl call, naming
    ``.tmp``; what is there is left as it was."""
    d = _deploy_root(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    locked = False
    if case == "the_root_takes_no_new_folder":
        _needs_permissions()
        assert not d.tmp.exists()
        d.root.chmod(0o555)
        try:
            _refused(d, mode=mode, contains=(".tmp",), tmp=False)
        finally:
            d.root.chmod(0o755)
        assert d.network_calls() == 0
        assert not d.tmp.exists()
        return
    if case == "a_file":
        d.tmp.write_text("a file, not a folder\n", encoding="utf-8")
    elif case == "a_link":
        elsewhere.mkdir()
        d.tmp.symlink_to(elsewhere, target_is_directory=True)
    elif case == "a_dangling_link":
        d.tmp.symlink_to(elsewhere, target_is_directory=True)
    else:
        _needs_permissions()
        d.tmp.mkdir()
        d.tmp.chmod(0o555)
        locked = True
    try:
        _refused(d, mode=mode, contains=(".tmp",), tmp=False)
    finally:
        if locked:
            d.tmp.chmod(0o755)
    assert d.network_calls() == 0
    if case == "a_file":
        assert d.tmp.read_text(encoding="utf-8") == "a file, not a folder\n"
    elif case == "a_link":
        assert os.readlink(d.tmp) == str(elsewhere)
        assert list(elsewhere.iterdir()) == []
    elif case == "a_dangling_link":
        assert os.readlink(d.tmp) == str(elsewhere)
        assert not elsewhere.exists()
    else:
        assert list(d.tmp.iterdir()) == []


def _wait_for(path: Path, seconds: float = 30) -> None:
    deadline = time.monotonic() + seconds
    while not path.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert path.exists(), f"{path} did not come"


@pytest.mark.parametrize("mode", ["dry", "deploy"])
@pytest.mark.parametrize(
    ("sent", "code"),
    [(signal.SIGTERM, 143), (signal.SIGINT, 130), (signal.SIGHUP, 129)],
    ids=["TERM", "INT", "HUP"],
)
def test_a_signal_during_the_clone_stops_it_and_removes_the_folder(
    tmp_path: Path, sent: signal.Signals, code: int, mode: str
) -> None:
    """N6: ``TERM``, ``INT`` or ``HUP`` while the clone runs (the stand-in ``git`` sleeps and
    leaves half a folder): the script kills it, removes its folder and exits 143, 130 or 129; the
    host is not contacted and the instance is as it was."""
    d = _deploy_root(tmp_path)
    if mode == "deploy":
        _skip_unless_the_instance_path_is_plain(d)
    d.behave("clone", "sleep 60")
    before = _snapshot(d.instance)
    arguments = ["--dry-run"] if mode == "dry" else ["--ha", HA_VERSION]
    process = subprocess.Popen(
        ["bash", str(d.script), *arguments],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=_run_env(d, None, None),
        start_new_session=True,
    )
    try:
        _wait_for(d.standin / "behave/clone.started")
        assert [p.name for p in d.tmp.glob("deploy.*")], (
            "the run's folder is there during the clone"
        )
        process.send_signal(sent)
        stdout, stderr = process.communicate(timeout=30)
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
    d.check_mark()
    assert process.returncode == code, (process.returncode, stdout, stderr)
    assert _tmp_entries(d) == []
    assert d.ssh_calls() == []
    assert not d.log.exists()
    assert _snapshot(d.instance) == before
    assert "Record:" not in stdout
    assert d.curl_calls() == []


@pytest.mark.parametrize(
    ("sent", "code", "mode"),
    [
        (signal.SIGTERM, 143, "dry"),
        (signal.SIGTERM, 143, "deploy"),
        (signal.SIGINT, 130, "deploy"),
        (signal.SIGHUP, 129, "dry"),
    ],
    ids=["TERM-dry", "TERM-deploy", "INT-deploy", "HUP-dry"],
)
def test_a_signal_while_a_child_of_the_clone_keeps_writing_still_removes_the_folder(
    tmp_path: Path, sent: signal.Signals, code: int, mode: str
) -> None:
    """N6: git's own helpers can outlive the clone for a moment (here a child that ignores the
    signal and goes on writing into the folder for four seconds): the folder is gone all the same
    — also once the child is done — and the exit code is the signal's."""
    d = _deploy_root(tmp_path)
    if mode == "deploy":
        _skip_unless_the_instance_path_is_plain(d)
    d.behave("clone", "children 40")
    before = _snapshot(d.instance)
    arguments = ["--dry-run"] if mode == "dry" else ["--ha", HA_VERSION]
    process = subprocess.Popen(
        ["bash", str(d.script), *arguments],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=_run_env(d, None, None),
        start_new_session=True,
    )
    try:
        _wait_for(d.standin / "behave/clone.started")
        assert [p.name for p in d.tmp.glob("deploy.*")]
        process.send_signal(sent)
        stdout, stderr = process.communicate(timeout=30)
        assert process.returncode == code, (process.returncode, stdout, stderr)
        assert _tmp_entries(d) == []  # at once
        _wait_for(d.standin / "behave/clone.child-done")
        assert _tmp_entries(d) == []  # and when the child has stopped writing
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
    d.check_mark()
    assert d.ssh_calls() == []
    assert not d.log.exists()
    assert _snapshot(d.instance) == before
    assert "Record:" not in stdout
    assert d.curl_calls() == []


@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_a_folder_left_by_another_run_is_left_alone_and_named(tmp_path: Path, mode: str) -> None:
    """N6: a ``deploy.*`` folder already in ``.tmp`` (another deploy, or one killed) is not
    touched, and one line on standard error that begins ``Left alone:`` names it; the deploy goes
    on."""
    d = _deploy_root(tmp_path)
    for name in ("deploy.OLD111", "deploy.OLD222"):
        _write(d.tmp / name, "file.txt", f"an earlier run {name}\n")
    result = (_dry if mode == "dry" else _deploy)(d)
    _assert_the_stream(d, result, mode)
    lines = result.stderr.splitlines()
    assert len(lines) == 1, result.stderr
    assert lines[0].startswith("Left alone:")
    assert "deploy.OLD111" in lines[0]
    assert "deploy.OLD222" in lines[0]
    assert _tmp_entries(d) == ["deploy.OLD111", "deploy.OLD222"]
    for name in ("deploy.OLD111", "deploy.OLD222"):
        assert (d.tmp / name / "file.txt").read_text() == f"an earlier run {name}\n"


def test_two_deploys_at_once_to_two_instances_keep_their_own_folder_and_record(
    tmp_path: Path,
) -> None:
    """N6: two runs from one root at once, to two stand-in instances: each has a folder of its
    own while both are cloning, each instance gets its own record, and nothing is left."""
    d = _deploy_root(tmp_path)
    _skip_unless_the_instance_path_is_plain(d)
    second = d.add_instance(2)
    d.behave("clone", "delay 3")
    runs = [
        subprocess.Popen(
            ["bash", str(d.script), "--ha", HA_VERSION, *extra],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=_run_env(d, None, None),
            start_new_session=True,
        )
        for extra in ([], ["--instance", "2"])
    ]
    seen_together = False
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and all(run.poll() is None for run in runs):
            if len(list(d.tmp.glob("deploy.*"))) == 2:
                seen_together = True
                break
            time.sleep(0.05)
        outputs = [run.communicate(timeout=60) for run in runs]
    finally:
        for run in runs:
            if run.poll() is None:
                os.killpg(run.pid, signal.SIGKILL)
                run.communicate()
    d.check_mark()
    assert seen_together, "the two runs never held a folder each at the same time"
    for run, (stdout, stderr) in zip(runs, outputs, strict=True):
        assert run.returncode == 0, stderr
        assert stdout.count("Record:") == 1
    first_kept, second_kept = _kept(d.instance), _kept(second)
    assert first_kept["COMMIT"] == second_kept["COMMIT"] == d.project.head()
    assert _env(d.instance)["HA_CONTAINER"] == "ha-test"
    assert _env(second)["HA_CONTAINER"] == "ha-test-2"
    assert _instance_files(d.instance) == _expected_stream(d)
    assert _instance_files(second) == _expected_stream(d)
    assert _tmp_entries(d) == []


# --- N7: a vendor/ link that is missing, before git runs -----------------------------------------


@pytest.mark.parametrize(
    ("case", "mode"), with_modes(["link_missing", "link_dangling", "link_to_a_file"])
)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_vendor_link_that_leads_nowhere_stops_the_run_before_git(
    tmp_path: Path, case: str, name: str, mode: str
) -> None:
    """N7: without ``--own-vt``, ``vendor/custom_components/<name>`` must be a folder: a link
    missing, left dangling or pointing at a file is a local stop (1) before any git or curl
    call; nothing is sent."""
    d = _deploy_root(tmp_path)
    link = d.root / "vendor/custom_components" / name
    target = (link.parent / os.readlink(link)).resolve()
    if case == "link_missing":
        link.unlink()
    elif case == "link_dangling":
        shutil.rmtree(target)
    else:
        shutil.rmtree(target)
        target.write_text("not a folder\n", encoding="utf-8")
    before = _snapshot(d.instance)
    result = (_dry if mode == "dry" else _deploy)(d)
    assert result.returncode == 1, (result.stdout, result.stderr)
    assert "vendor" in result.stderr
    assert d.network_calls() == 0
    assert d.ssh_calls() == []
    assert _snapshot(d.instance) == before
    assert _tmp_entries(d) == []
    assert not d.log.exists()


@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_own_vt_needs_no_vendor_links_at_all(tmp_path: Path, mode: str) -> None:
    """The other side of N7: with ``--own-vt`` nothing of ``vendor/`` is looked at."""
    d = _deploy_root(tmp_path, vendor=False)
    for name in COMPONENT_NAMES:
        own = d.instance / "config/custom_components" / name
        own.mkdir(parents=True)
        (own / "manifest.json").write_text("{}", encoding="utf-8")
    (d.instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    result = (_dry if mode == "dry" else _go)(d, "--own-vt")
    assert result.returncode == 0, result.stderr


# --- python3 is needed to read GitHub's answers (not with --own-vt) ------------------------------


def _link_programs_but_python(folder: Path, directories: Iterable[str]) -> None:
    """Links in ``folder`` to every program of the given directories but those called ``python*``,
    each name once (the first directory's wins, whatever its target: ``/bin`` is often a link to
    ``/usr/bin``, so a name comes twice, and a program may be a link that leads nowhere)."""
    for directory in directories:
        try:
            entries = list(os.scandir(directory))
        except OSError:  # not there, not a folder, or not readable: it holds nothing to link
            continue
        for entry in entries:
            link = folder / entry.name
            if entry.name.startswith("python") or os.path.lexists(link):
                continue
            link.symlink_to(entry.path)


def _path_without_python(d: Deploy) -> str:
    """The stand-ins, then a folder of links to every other program on the process's PATH."""
    folder = d.base / "no-python"
    folder.mkdir()
    _link_programs_but_python(folder, os.environ["PATH"].split(os.pathsep))
    return f"{d.base / 'bin'}{os.pathsep}{folder}"


def test_the_path_without_python_is_built_from_folders_that_overlap_and_dangle(
    tmp_path: Path,
) -> None:
    """Two folders, one a link to the other, holding a link that leads nowhere, a ``python3`` and a
    plain program: no ``python*`` in the result, each name once, nothing raised."""
    real = tmp_path / "real"
    real.mkdir()
    (real / "plain").write_text("#!/bin/sh\n", encoding="utf-8")
    (real / "python3").write_text("#!/bin/sh\n", encoding="utf-8")
    (real / "python3.14").symlink_to("python3")
    (real / "leads-nowhere").symlink_to("/nonexistent/at/all")
    alias = tmp_path / "alias"
    alias.symlink_to(real, target_is_directory=True)
    out = tmp_path / "out"
    out.mkdir()
    _link_programs_but_python(out, [str(real), str(alias), str(tmp_path / "absent"), str(real)])
    assert sorted(p.name for p in out.iterdir()) == ["leads-nowhere", "plain"]
    assert os.path.lexists(out / "leads-nowhere")
    assert not (out / "leads-nowhere").exists()  # still a link that leads nowhere
    assert (out / "plain").is_file()


@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_a_missing_python3_stops_the_run_before_any_call_naming_it(
    tmp_path: Path, mode: str
) -> None:
    """Without ``python3`` on the PATH the answers of GitHub cannot be read: a local precondition,
    exit 1, the line names ``python3``, before any ``git``, ``curl`` or ``ssh`` call."""
    d = _deploy_root(tmp_path)
    path = _path_without_python(d)
    assert shutil.which("python3", path=path) is None
    before = _snapshot(d.instance)
    result = (_dry if mode == "dry" else _deploy)(d, path=path)
    assert result.returncode == 1, (result.stdout, result.stderr)
    assert "python3" in result.stderr
    assert result.stderr.count("\n") == 1
    assert d.network_calls() == 0
    assert d.ssh_calls() == []
    assert not d.log.exists()
    assert _snapshot(d.instance) == before
    assert _tmp_entries(d) == []
    assert "Record:" not in result.stdout


def test_python3_is_not_needed_with_own_vt(tmp_path: Path) -> None:
    """With ``--own-vt`` no answer of GitHub's is read: the run goes on without ``python3``."""
    d = _deploy_root(tmp_path, vendor=False)
    for name in COMPONENT_NAMES:
        own = d.instance / "config/custom_components" / name
        own.mkdir(parents=True)
        (own / "manifest.json").write_text("{}", encoding="utf-8")
    (d.instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    path = _path_without_python(d)
    result = _dry(d, "--own-vt", path=path)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert d.curl_calls() == []


# --- A file tar cannot read stops the run before the host is asked --------------------------------

PACK_TROUBLES = [
    ("dangling_link", VT, "dry"),
    ("dangling_link", VT, "deploy"),
    ("dangling_link", SMARTPI, "deploy"),
    ("unreadable_file", VT, "deploy"),
    ("unreadable_file", SMARTPI, "dry"),
]


@pytest.mark.parametrize(("case", "name", "mode"), PACK_TROUBLES)
def test_a_file_tar_cannot_read_stops_the_run_before_anything_is_printed_or_sent(
    tmp_path: Path, case: str, name: str, mode: str
) -> None:
    """Inside the ``vendor/`` release folder: a link that leads nowhere, or a file that cannot be
    read. The stream is packed first: one refusal line (``could not be packed``, tar's first line
    quoted and made plain), exit 6, nothing printed on standard output, the host never asked
    (before, the host unpacked a stream that lacked the file and wrote its record)."""
    if case == "unreadable_file" and os.geteuid() == 0:
        pytest.skip("root can read any file")
    d = _deploy_root(tmp_path)
    folder = d.root / "vendor" / d.pins[name].folder / "custom_components" / name
    if case == "dangling_link":
        (folder / "leads_nowhere.py").symlink_to("../../nowhere/at/all.py")
    else:
        locked = folder / "locked.py"
        locked.write_text("x = 1\n", encoding="utf-8")
        locked.chmod(0o000)
    (d.instance / "deployed.txt").write_text("the earlier record\n", encoding="utf-8")
    try:
        result = _refused(d, mode=mode, contains=("could not be packed", '("tar: '))
    finally:
        if case == "unreadable_file":
            locked.chmod(0o644)
    assert result.stdout == ""
    quoted = result.stderr.split('("tar: ', 1)[1]
    assert all(char.isprintable() for char in quoted.rstrip("\n"))
    assert (d.instance / "deployed.txt").read_text(encoding="utf-8") == "the earlier record\n"


def test_a_file_that_tar_can_read_goes_through_with_the_stream_of_the_head(tmp_path: Path) -> None:
    """The other side: a readable file and a link that leads somewhere: the instance holds exactly
    the head's files and the (followed) ``vendor/`` files."""
    d = _deploy_root(tmp_path)
    folder = d.root / "vendor" / d.pins[VT].folder / "custom_components" / VT
    (folder / "real.py").write_text("x = 1\n", encoding="utf-8")
    (folder / "alias.py").symlink_to("real.py")
    result = _deploy(d)
    _assert_the_stream(d, result, "deploy")
    assert (d.instance / "custom_components" / VT / "alias.py").read_text() == "x = 1\n"


# --- N8: no test reaches a real address ----------------------------------------------------------

_RUNNERS = {
    "run", "Popen", "check_call", "check_output", "call", "getoutput", "getstatusoutput", "system",
    "execv", "execve", "execvp", "spawnv", "_go", "_dry", "_deploy", "_run",
}  # fmt: skip


def runs_of_the_real_script(source: str) -> list[int]:
    """The line numbers where a test runs the real ``scripts/deploy_test.sh`` itself: a call that
    starts a process (``subprocess.run`` ..., or this module's run helpers) with the module's
    ``SCRIPT`` or the file's own name among its arguments. Reading it as text is not a run."""
    import ast

    found: list[int] = []
    tree = ast.parse(source)

    def holds_the_name(value: ast.AST) -> bool:
        return any(
            isinstance(part, ast.Constant) and "deploy_test.sh" in str(part.value)
            for part in ast.walk(value)
        )

    # The names that stand for the script: ``SCRIPT`` where the file does not assign it (another
    # file's ``SCRIPT`` may name another script), and every module-level name bound to text that
    # holds the file's name, then every module-level name derived from one of those
    # (``SCRIPT_PATH``, ``ROOT / SCRIPT_PATH`` ...), to a fixed point.
    assignments = [
        (target.id, node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    ]
    assigned_anywhere = {
        target.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    script_names = {"SCRIPT"} - assigned_anywhere
    script_names |= {name for name, value in assignments if holds_the_name(value)}
    changed = True
    while changed:
        changed = False
        for name, value in assignments:
            names_in = {part.id for part in ast.walk(value) if isinstance(part, ast.Name)}
            if name not in script_names and names_in & script_names:
                script_names.add(name)
                changed = True
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if name not in _RUNNERS:
            continue
        for part in ast.walk(node):
            named = isinstance(part, ast.Name) and part.id in script_names
            if named or holds_the_name(part):
                found.append(node.lineno)
                break
    return found


def test_no_test_runs_the_real_script_itself() -> None:
    """N8: a scan of ``tests/`` for a run (``bash``, ``subprocess``, a run helper) of
    ``scripts/deploy_test.sh`` itself: only copies with the stand-ins' addresses are run."""
    found = {}
    for path in sorted((ROOT / "tests").rglob("*.py")):
        lines = runs_of_the_real_script(path.read_text(encoding="utf-8"))
        if lines:
            found[str(path.relative_to(ROOT))] = lines
    assert found == {}


@pytest.mark.parametrize(
    "source",
    [
        'subprocess.run(["bash", str(SCRIPT), "--dry-run"])',
        'subprocess.run(["bash", str(ROOT / "scripts/deploy_test.sh")])',
        "subprocess.Popen([str(SCRIPT)])",
        'result = _go(d, "--dry-run", script=SCRIPT)',
        'subprocess.check_output(f"bash {SCRIPT} --dry-run", shell=True)',
        'os.system("scripts/deploy_test.sh --dry-run")',
    ],
)
def test_the_scan_finds_a_run_of_the_real_script(source: str) -> None:
    assert runs_of_the_real_script(source) == [1]


@pytest.mark.parametrize(
    "source",
    [
        'SCRIPT_PATH = "scripts/deploy_test.sh"\n'
        'subprocess.run(["bash", str(ROOT / SCRIPT_PATH), "--dry-run"])',
        'SCRIPT_PATH = "scripts/deploy_test.sh"\nREAL = ROOT / SCRIPT_PATH\n_go(d, script=REAL)',
        'FIRST = "scripts/deploy_test.sh"\nSECOND = FIRST\nTHIRD = [SECOND]\n'
        'subprocess.run(["bash", *THIRD])',
        'NAME = "deploy_test.sh"\nsubprocess.Popen(["bash", f"scripts/{NAME}"])',
        'SCRIPT = ROOT / "scripts/deploy_test.sh"\nCOPY = SCRIPT\nsubprocess.run([str(COPY)])',
    ],
)
def test_the_scan_follows_names_bound_to_the_scripts_name(source: str) -> None:
    """A name bound (at module level) to text that holds ``deploy_test.sh``, and every name
    derived from one, stands for the script: a run that holds it is a run of the real script."""
    assert runs_of_the_real_script(source) == [source.count("\n") + 1]


@pytest.mark.parametrize(
    "source",
    [
        'SCRIPT_PATH = "scripts/deploy_test.sh"\nproject.commit(files={SCRIPT_PATH: text})',
        'SCRIPT_PATH = "scripts/deploy_test.sh"\ndata = d.project.read(SCRIPT_PATH)',
        'SCRIPT_PATH = "scripts/deploy_test.sh"\nsubprocess.run(["bash", str(d.script)])',
        'OTHER = "scripts/other.sh"\nsubprocess.run(["bash", OTHER])',
        'SCRIPT = ROOT / "scripts/ci_select.py"\nsubprocess.run(["python", str(SCRIPT)])',
    ],
)
def test_the_scan_leaves_other_uses_of_those_names_alone(source: str) -> None:
    assert runs_of_the_real_script(source) == []


@pytest.mark.parametrize(
    "source",
    [
        'text = SCRIPT.read_text(encoding="utf-8")',
        'subprocess.run(["bash", str(d.script), "--dry-run"])',
        '_write(root, "scripts/deploy_test.sh", text)',
        "words = _words(SCRIPT.read_text())",
    ],
)
def test_the_scan_leaves_a_copy_and_a_read_alone(source: str) -> None:
    assert runs_of_the_real_script(source) == []


def _take_the_guards_mark() -> str:
    """What the guard wrote (and the mark taken away, so that the module's end finds none)."""
    mark = _GUARD["mark"]
    assert mark.exists(), "the guard did not leave its mark"
    text = mark.read_text(encoding="utf-8")
    mark.unlink()
    return text


def _on_the_process_path(*command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command, capture_output=True, text=True, env=dict(os.environ), timeout=60, check=False
    )


def test_the_process_path_begins_with_the_guard() -> None:
    assert os.environ["PATH"].split(os.pathsep)[0] == str(_GUARD["folder"])
    for tool in ("git", "curl", "ssh"):
        assert shutil.which(tool) == str(_GUARD["folder"] / tool)


@pytest.mark.parametrize(
    "command",
    [
        ("git", "ls-remote", "https://github.com/some-owner/some-repo", "HEAD"),
        ("git", "clone", "git@github.com:some-owner/some-repo.git"),
        ("git", "ls-remote", "ssh://host.example/some-repo"),
        ("curl", "-q", "https://api.github.com/repos/some-owner/some-repo/releases/latest"),
        ("curl", "https://elsewhere.example/anything"),
        ("ssh", "-i", "key", "someone@host.example", "true"),
        ("ssh", "-V"),
    ],
)
def test_the_guard_refuses_a_real_address_and_any_ssh_call(command: tuple[str, ...]) -> None:
    done = _on_the_process_path(*command)
    assert done.returncode == 97
    assert "test guard" in done.stderr
    assert command[0] in _take_the_guards_mark()


def test_the_guard_hands_over_to_the_real_tools_for_local_addresses(tmp_path: Path) -> None:
    """The helpers that build ``file://`` repositories keep working with the guard in front."""
    bare = tmp_path / "bare.git"
    _init_bare(bare, BRANCH)
    _commit_on(bare, BRANCH, files=[("100644", "a.txt", b"a\n")])
    done = _on_the_process_path("git", "ls-remote", f"file://{bare}")
    assert done.returncode == 0, done.stderr
    assert f"refs/heads/{BRANCH}" in done.stdout
    assert _git("--version").startswith("git version")
    if shutil.which("curl", path=os.environ["PATH"].split(os.pathsep, 1)[1]):
        (tmp_path / "page.txt").write_text("hello\n", encoding="utf-8")
        got = _on_the_process_path("curl", "--silent", f"file://{tmp_path / 'page.txt'}")
        assert (got.returncode, got.stdout) == (0, "hello\n")
    assert not _GUARD["mark"].exists()


def test_a_run_of_the_script_without_stand_ins_is_stopped_by_the_guard(tmp_path: Path) -> None:
    """A copy of the script whose address is a harmless fake one on a real-looking host, run with
    the process's own PATH (no stand-ins in front of it): the guard stops the clone, the run
    ends in a refusal, and nothing reached any host. (The real script is never run.)"""
    d = _deploy_root(tmp_path)
    fake = "https://github.com/example-owner/example-repository"
    copy = _script_copy(d.script_text, fake, "https://github.com")
    assert fake in copy
    d.script.write_text(copy, encoding="utf-8")
    result = _dry(d, path=os.environ["PATH"])
    assert result.returncode == 6, (result.stdout, result.stderr)
    assert "could not be copied" in result.stderr
    assert "test guard" in result.stderr  # git's words, quoted: the guard's message
    assert "git" in _take_the_guards_mark()
    assert d.network_calls() == 0  # the stand-ins were never in the way
    assert d.ssh_calls() == []
    d.check_mark()


def test_no_run_so_far_left_the_mark() -> None:
    """N8: every stand-in of every run made in this process so far is without the mark (the
    module's fixture checks the same once more at the end)."""
    for base in _BASES:
        assert not (base / "standin/mark").exists(), base


# --- A replaced commit is not followed -----------------------------------------------------------


@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_a_replaced_head_commit_in_the_clone_is_not_followed(tmp_path: Path, mode: str) -> None:
    """After the clone, a replacement for the head commit points at a commit with an empty
    tree (the stand-in ``git`` makes it): the record names the head's real commit and that
    commit's real tree, and the stream is the real files — never the other one's."""
    d = _deploy_root(tmp_path)
    d.behave("after-clone-replace", "yes\n")
    empty_tree = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
    assert d.project.tree() != empty_tree
    result = (_dry if mode == "dry" else _deploy)(d)
    _assert_the_stream(d, result, mode)
    record = _record(result.stdout)
    assert (record["COMMIT"], record["TREE"]) == (d.project.head(), d.project.tree())
    if mode == "deploy":
        assert empty_tree not in (d.instance / "deployed.txt").read_text(encoding="utf-8")
    assert _tmp_entries(d) == []


# --- L75: a branch the owner names (--owner-branch), an earlier commit of it (--commit) ---------

TOPIC = "claude/w32-topic"
BRANCH_NAMES = ["claude/w32-topic", "topic", "release-1.2", "a_b", "Feature/X-1/y.z", "7"]


def _run_mode(d: Deploy, mode: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    return (_dry if mode == "dry" else _deploy)(d, *arguments)


def _topic(d: Deploy, name: str = TOPIC) -> str:
    """A branch of the stand-in project that leaves qas where it is: one commit more on it, which
    adds a file qas does not have. Returns that commit."""
    d.project.branch(name)
    return d.project.commit(
        files={f"{PLUGIN}/on_the_branch.py": "on = 1\n"}, branch=name, message="on the branch"
    )


def _history(d: Deploy, name: str = TOPIC) -> list[str]:
    """A branch with three commits of its own, each adding a file (the second also takes the
    first's away) — the branch has moved on past the first two."""
    d.project.branch(name)
    one = d.project.commit(files={f"{PLUGIN}/one.py": "1\n"}, branch=name, message="one")
    two = d.project.commit(
        files={f"{PLUGIN}/two.py": "2\n"}, remove=[f"{PLUGIN}/one.py"], branch=name, message="two"
    )
    three = d.project.commit(files={f"{PLUGIN}/three.py": "3\n"}, branch=name, message="three")
    return [one, two, three]


def _the_calls_naming(d: Deploy, text: str) -> list[list[str]]:
    return [call.args for call in d.git_calls() if any(text in word for word in call.args)]


def _assert_sent_from(
    d: Deploy,
    result: subprocess.CompletedProcess[str],
    mode: str,
    *,
    name: str,
    commit: str,
    owner_word: bool = True,
    config: str = "configuration",
) -> None:
    """What a deploy of ``commit`` of branch ``name`` says and sends: its files (not any other
    branch's), the record with ``BRANCH`` and that commit and tree, the two lines of the source
    (the second only where the owner's word was given), nothing on standard error."""
    _assert_the_stream(d, result, mode, commit=commit, config=config)
    assert result.stderr == ""
    lines = result.stdout.splitlines()
    assert f"Source: {name} on GitHub ({d.repository}), commit {commit}." in lines
    said = f"Not qas's newest: {name} on the owner's word (--owner-branch)."
    assert (said in lines) is owner_word
    record = _record(result.stdout)
    assert record["BRANCH"] == name
    assert (record["COMMIT"], record["TREE"]) == (commit, d.project.tree(commit))
    record_line = next(line for line in lines if line.startswith("Record:"))
    assert record_line.startswith(f"Record: SOURCE=github BRANCH={name} COMMIT={commit} TREE=")
    if mode == "deploy":
        kept = _kept(d.instance)
        assert (kept["BRANCH"], kept["COMMIT"], kept["TREE"]) == (
            name,
            commit,
            d.project.tree(commit),
        )
    assert _tmp_entries(d) == []


# --- Positive: the branch in place of qas ---


@pytest.mark.parametrize(("name", "mode"), with_modes(BRANCH_NAMES))
def test_an_owner_branch_is_sent_in_place_of_qas(tmp_path: Path, name: str, mode: str) -> None:
    """The branch's newest commit: its files, tree and record; qas, which has moved on with a
    file of its own, is not sent. One clone of that branch, no fetch."""
    d = _deploy_root(tmp_path)
    on_branch = _topic(d, name)
    d.project.commit(files={f"{PLUGIN}/only_on_qas.py": "qas = 1\n"})
    assert d.project.head() != on_branch
    result = _run_mode(d, mode, "--owner-branch", name)
    _assert_sent_from(d, result, mode, name=name, commit=on_branch)
    sent = _expected_stream(d, commit=on_branch)
    assert f"{PLUGIN}/on_the_branch.py" in sent
    assert f"{PLUGIN}/only_on_qas.py" not in sent
    if mode == "deploy":
        assert (d.instance / PLUGIN / "on_the_branch.py").is_file()
        assert not (d.instance / PLUGIN / "only_on_qas.py").exists()
    (clone,) = [call for call in d.git_calls() if call.subcommand == "clone"]
    words = clone.args[2 * len(clone.settings) :]
    assert words[:8] == [
        "clone", "--bare", "--depth", "1", "--single-branch", "--branch", name, "--no-tags",
    ]  # fmt: skip
    assert words[8] == d.repository
    assert not [call for call in d.git_calls() if call.subcommand == "fetch"]
    _assert_calls_are_as_listed(d)


@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_without_an_owner_branch_qas_is_sent_and_the_record_says_qas(
    tmp_path: Path, mode: str
) -> None:
    """As before, but for the record's ``BRANCH=qas``: no word of the owner's, no fetch, one
    clone of qas, whatever other branches the repository holds."""
    d = _deploy_root(tmp_path)
    _topic(d)
    result = _run_mode(d, mode)
    _assert_sent_from(d, result, mode, name=BRANCH, commit=d.project.head(), owner_word=False)
    assert "--owner-branch" not in result.stdout
    assert [call.subcommand for call in d.git_calls()].count("fetch") == 0
    (clone,) = [call for call in d.git_calls() if call.subcommand == "clone"]
    assert clone.args[clone.args.index("--branch") + 1] == BRANCH


@pytest.mark.parametrize("order", ["owner_branch_first", "commit_first"])
def test_the_two_options_may_come_in_either_order_and_among_the_others(
    tmp_path: Path, order: str
) -> None:
    d = _deploy_root(tmp_path)
    one, _two, _three = _history(d)
    own = ["--owner-branch", TOPIC]
    asked = ["--commit", one]
    arguments = [*own, *asked] if order == "owner_branch_first" else [*asked, *own]
    result = _deploy(d, "--instance", "1", *arguments)
    _assert_sent_from(d, result, "deploy", name=TOPIC, commit=one)


# --- Positive: an earlier commit of the branch (--commit) ---


@pytest.mark.parametrize("which", ["oldest", "middle", "shared_with_qas", "the_newest"])
@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_an_earlier_commit_of_the_branch_is_sent_as_it_was(
    tmp_path: Path, which: str, mode: str
) -> None:
    """The branch has moved on: the commit named is sent, with its files (the first commit's
    file there, the later ones' not), its tree and its hash in the record. Its history is read
    by one fetch of the branch, never by asking GitHub for the commit by its hash; the branch's
    newest commit, named by its own hash, needs no fetch."""
    d = _deploy_root(tmp_path)
    shared = d.project.head()
    one, two, three = _history(d)
    asked = {"oldest": one, "middle": two, "shared_with_qas": shared, "the_newest": three}[which]
    result = _run_mode(d, mode, "--owner-branch", TOPIC, "--commit", asked)
    _assert_sent_from(d, result, mode, name=TOPIC, commit=asked)
    sent = _expected_stream(d, commit=asked)
    assert (f"{PLUGIN}/three.py" in sent) is (which == "the_newest")
    assert (f"{PLUGIN}/one.py" in sent) is (which == "oldest")
    if mode == "deploy":
        assert (d.instance / PLUGIN / "three.py").exists() is (which == "the_newest")
    fetches = [call for call in d.git_calls() if call.subcommand == "fetch"]
    if which == "the_newest":
        assert fetches == []
    else:
        (fetch,) = fetches
        words = fetch.args[2 * len(fetch.settings) :]
        assert words[0].startswith("--git-dir=")
        assert words[0].endswith("/repo.git")
        assert words[1:] == [
            "fetch", "--depth", "2147483647", "--no-tags", d.repository,
            f"+refs/heads/{TOPIC}:refs/heads/{TOPIC}",
        ]  # fmt: skip
    # GitHub is never asked for the commit by its hash: no call that names the address names it
    for args in _the_calls_naming(d, d.repository):
        assert not [word for word in args if asked in word], args
    _assert_calls_are_as_listed(d)


def test_an_earlier_commit_of_qas_itself_is_sent_too(tmp_path: Path) -> None:
    """``--owner-branch qas --commit <an earlier commit of qas>``: the history of qas is read the
    same way."""
    d = _deploy_root(tmp_path)
    earlier = d.project.commit(files={f"{PLUGIN}/earlier.py": "e = 1\n"})
    d.project.commit(files={f"{PLUGIN}/later.py": "l = 1\n"}, remove=[f"{PLUGIN}/earlier.py"])
    result = _deploy(d, "--owner-branch", BRANCH, "--commit", earlier)
    _assert_the_stream(d, result, "deploy", commit=earlier)
    kept = _kept(d.instance)
    assert (kept["BRANCH"], kept["COMMIT"]) == (BRANCH, earlier)
    assert (d.instance / PLUGIN / "earlier.py").is_file()
    assert not (d.instance / PLUGIN / "later.py").exists()


def test_an_earlier_commit_replaces_what_the_newest_put_there(tmp_path: Path) -> None:
    """A branch deployed at its newest commit, then again at an earlier one after it moved on:
    the instance holds the earlier commit's files and record, none of the later ones."""
    d = _deploy_root(tmp_path)
    one, two, three = _history(d)
    first = _deploy(d, "--owner-branch", TOPIC)
    _assert_sent_from(d, first, "deploy", name=TOPIC, commit=three)
    assert (d.instance / PLUGIN / "three.py").is_file()
    d.project.commit(files={f"{PLUGIN}/four.py": "4\n"}, branch=TOPIC, message="four")
    second = _deploy(d, "--owner-branch", TOPIC, "--commit", two)
    _assert_sent_from(d, second, "deploy", name=TOPIC, commit=two)
    assert (d.instance / PLUGIN / "two.py").is_file()
    for later in ("three.py", "four.py", "one.py"):
        assert not (d.instance / PLUGIN / later).exists(), later
    third = _deploy(d, "--owner-branch", TOPIC, "--commit", one)
    _assert_sent_from(d, third, "deploy", name=TOPIC, commit=one)
    assert (d.instance / PLUGIN / "one.py").is_file()
    assert not (d.instance / PLUGIN / "two.py").exists()


def test_the_script_and_the_pins_are_those_of_the_commit_asked_for(tmp_path: Path) -> None:
    """The earlier commit holds the running script and the pins; the branch's newest does not (its
    script differs): the deploy of the earlier commit goes on, the newest is refused."""
    d = _deploy_root(tmp_path)
    d.project.branch(TOPIC)
    good = d.project.commit(files={f"{PLUGIN}/good.py": "g = 1\n"}, branch=TOPIC)
    d.project.commit(files={SCRIPT_PATH: d.script_text + "# newer\n"}, branch=TOPIC)
    _refused(d, "--owner-branch", TOPIC, contains=("differs from the one in", TOPIC))
    result = _deploy(d, "--owner-branch", TOPIC, "--commit", good)
    _assert_sent_from(d, result, "deploy", name=TOPIC, commit=good)


def test_an_earlier_commit_whose_script_differs_is_refused(tmp_path: Path) -> None:
    """The branch's newest commit has the running script again, the earlier one a script that
    differs: asked for by its hash, it is refused for that, naming it."""
    d = _deploy_root(tmp_path)
    d.project.branch(TOPIC)
    old = d.project.commit(files={SCRIPT_PATH: d.script_text + "# older\n"}, branch=TOPIC)
    d.project.commit(files={SCRIPT_PATH: d.script_text}, branch=TOPIC)
    result = _refused(
        d, "--owner-branch", TOPIC, "--commit", old, contains=("differs from the one in", old)
    )
    assert TOPIC in result.stderr
    assert d.curl_calls() == []


def test_a_broken_qas_does_not_stop_a_good_branch(tmp_path: Path) -> None:
    """Everything is read from the branch's commit: qas lost a deployed file after the branch left
    it, and the branch is sent all the same."""
    d = _deploy_root(tmp_path)
    on_branch = _topic(d)
    d.project.commit(remove=["devenv/compose.yaml"])
    _refused(d)  # qas itself is refused
    result = _deploy(d, "--owner-branch", TOPIC)
    _assert_sent_from(d, result, "deploy", name=TOPIC, commit=on_branch)


# --- Positive: with the other options ---


@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_an_owner_branch_takes_the_configuration_the_branch_holds(
    tmp_path: Path, mode: str
) -> None:
    """``--config`` names a file of the branch's commit: one only the branch has is sent, and qas
    (without it) is refused for it."""
    d = _deploy_root(tmp_path)
    d.project.branch(TOPIC)
    on_branch = d.project.commit(files={"devenv/config/branch_only.yaml": "{}\n"}, branch=TOPIC)
    _refused(d, "--config", "branch_only", contains=("branch_only.yaml", "is not in", BRANCH))
    result = _run_mode(d, mode, "--owner-branch", TOPIC, "--config", "branch_only")
    _assert_sent_from(d, result, mode, name=TOPIC, commit=on_branch, config="branch_only")


def test_an_owner_branch_goes_to_the_instance_asked_for_and_to_no_other(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    second = d.add_instance(2)
    on_branch = _topic(d)
    result = _deploy(d, "--instance", "2", "--owner-branch", TOPIC)
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout)["COMMIT"] == on_branch
    assert (second / PLUGIN / "on_the_branch.py").is_file()
    assert not (d.instance / "deployed.txt").exists()
    assert not (d.instance / PLUGIN).exists()
    kept = _kept(second)
    assert (kept["BRANCH"], kept["COMMIT"]) == (TOPIC, on_branch)


# --- Negative: wrong arguments end with 2, before anything ---

BAD_NAMES = {
    "empty": "",
    "an_option": "-x",
    "a_long_option": "--dry-run",
    "a_dash_first": "-a",
    "a_part_after_a_slash_with_a_dash_first": "a/-b",
    "dot_dot_inside": "a..b",
    "dot_dot_alone": "..",
    "a_dot_alone": ".",
    "a_parent_part": "a/../b",
    "double_slash": "a//b",
    "a_space": "a b",
    "a_space_at_the_end": "a ",
    "a_single_quote": "a'b",
    "a_double_quote": 'a"b',
    "a_command_substitution": "a$(touch x)b",
    "backticks": "`touch x`",
    "a_variable": "$HOME",
    "a_line_break_inside": "a\nb",
    "a_line_break_at_the_end": "a\n",
    "a_tab": "a\tb",
    "a_leading_slash": "/a",
    "a_trailing_slash": "a/",
    "a_leading_dot": ".a",
    "a_dot_slash": "./a",
    "a_part_with_a_leading_dot": "a/.b",
    "a_trailing_dot": "a.",
    "a_semicolon": "a;b",
    "a_star": "a*b",
    "a_colon": "a:b",
    "a_tilde": "a~b",
    "a_caret": "a^b",
    "a_question_mark": "a?b",
    "a_bracket": "a[b",
    "a_backslash": "a\\b",
    "an_at_brace": "a@{b",
    "a_pipe": "a|b",
    "an_ampersand": "a&b",
    "a_non_ascii_letter": "zażółć",
}


def _usage(d: Deploy, *arguments: str, mode: str = "deploy") -> None:
    """A wrong argument: exit 2 and the usage (which names the new options) on standard error,
    before any call of the stand-in git or curl; no host call, no container, the instance and
    ``.tmp/`` as they were."""
    before = _snapshot(d.instance)
    tmp_before = _tmp_entries(d)
    result = (_dry if mode == "dry" else _deploy)(d, *arguments)
    assert result.returncode == 2, (arguments, result.returncode, result.stdout, result.stderr)
    assert result.stdout == ""
    assert "usage" in result.stderr.lower()
    assert "--owner-branch NAME [--commit HASH]" in result.stderr
    assert d.network_calls() == 0
    assert d.ssh_calls() == []
    assert not d.log.exists()
    assert _snapshot(d.instance) == before
    assert _tmp_entries(d) == tmp_before


@pytest.mark.parametrize(("case", "mode"), with_modes(BAD_NAMES))
def test_a_branch_name_that_is_not_a_plain_name_is_a_usage_error(
    tmp_path: Path, case: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    _usage(d, "--owner-branch", BAD_NAMES[case], mode=mode)


@pytest.mark.parametrize("name", ["a", "a.b", "a/b", "a-b", "a_b", "A1", "1.2/x-y_z"])
def test_a_plain_name_that_is_no_branch_is_refused_not_a_usage_error(
    tmp_path: Path, name: str
) -> None:
    """The other side of the boundary: the name passes the form, and the branch not being there
    is a refusal (6) of the copy, naming it, not a usage error (2); nothing is sent."""
    d = _deploy_root(tmp_path)
    result = _refused(d, "--owner-branch", name, contains=("could not be copied", name))
    assert "usage" not in result.stderr.lower()


H = FIXED_HASH
BAD_ARGUMENTS = {
    "no_name": ["--owner-branch"],
    "a_name_that_is_the_next_option": ["--owner-branch", "--commit", H],
    "a_name_that_is_the_other_option": ["--owner-branch", "--own-vt"],
    "the_name_twice": ["--owner-branch", TOPIC, "--owner-branch", TOPIC],
    "two_names": ["--owner-branch", TOPIC, "--owner-branch", "other"],
    "a_commit_without_a_branch": ["--commit", H],
    "a_commit_without_a_branch_with_another_option": ["--commit", H, "--own-vt"],
    "no_hash": ["--owner-branch", TOPIC, "--commit"],
    "an_empty_hash": ["--owner-branch", TOPIC, "--commit", ""],
    "a_short_hash": ["--owner-branch", TOPIC, "--commit", H[:7]],
    "a_hash_of_39_digits": ["--owner-branch", TOPIC, "--commit", H[:39]],
    "a_hash_of_41_digits": ["--owner-branch", TOPIC, "--commit", H + "0"],
    "a_hash_in_capitals": ["--owner-branch", TOPIC, "--commit", H.upper()],
    "a_hash_that_is_not_hex": ["--owner-branch", TOPIC, "--commit", "g" * 40],
    "a_hash_with_a_prefix": ["--owner-branch", TOPIC, "--commit", "0x" + H[:38]],
    "a_hash_with_a_space": ["--owner-branch", TOPIC, "--commit", H + " "],
    "a_hash_with_a_line_break": ["--owner-branch", TOPIC, "--commit", H + "\n"],
    "a_name_for_a_hash": ["--owner-branch", TOPIC, "--commit", "HEAD"],
    "a_branch_for_a_hash": ["--owner-branch", TOPIC, "--commit", BRANCH],
    "a_ref_for_a_hash": ["--owner-branch", TOPIC, "--commit", "refs/heads/qas"],
    "an_ancestor_expression": ["--owner-branch", TOPIC, "--commit", H + "~1"],
    "a_command_substitution_for_a_hash": ["--owner-branch", TOPIC, "--commit", "$(touch x)"],
    "the_hash_twice": ["--owner-branch", TOPIC, "--commit", H, "--commit", H],
    "two_hashes": ["--owner-branch", TOPIC, "--commit", H, "--commit", "a" * 40],
}


@pytest.mark.parametrize(("case", "mode"), with_modes(BAD_ARGUMENTS))
def test_wrong_arguments_of_the_two_options_end_with_a_usage_error(
    tmp_path: Path, case: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    _topic(d)
    _usage(d, *BAD_ARGUMENTS[case], mode=mode)


# --- Negative: a refusal (6) sends nothing, and the host is not contacted ---


@pytest.mark.parametrize(
    ("case", "mode"), with_modes(["no_branch", "only_a_tag", "a_hash_as_name"])
)
def test_a_branch_that_is_not_there_is_refused(tmp_path: Path, case: str, mode: str) -> None:
    """No such branch, or a name that is only a tag (a clone of a branch takes a tag too): refused
    before any check of VT or SmartPI, naming it; qas is not sent in its place."""
    d = _deploy_root(tmp_path)
    name = {"no_branch": "no/such-branch", "only_a_tag": "v-only", "a_hash_as_name": H}[case]
    if case == "only_a_tag":
        _git(f"--git-dir={d.project.git_dir}", "tag", name, d.project.head())
    result = _refused(d, "--owner-branch", name, mode=mode, contains=(name,))
    assert "Source:" not in result.stdout
    assert d.curl_calls() == []
    assert not [call for call in d.git_calls() if call.subcommand == "fetch"]


@pytest.mark.parametrize("mode", ["dry", "deploy"])
def test_a_branch_that_is_not_there_is_refused_whatever_the_commit_asked(
    tmp_path: Path, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    _refused(
        d, "--owner-branch", "gone", "--commit", d.project.head(), mode=mode, contains=("gone",)
    )
    assert d.curl_calls() == []


def _other_history(d: Deploy) -> dict[str, str]:
    """Commits that are in the stand-in project but not in the history of TOPIC."""
    d.project.branch(TOPIC)
    on_topic = d.project.commit(files={f"{PLUGIN}/t.py": "t\n"}, branch=TOPIC)
    d.project.branch("other-branch")
    on_other = d.project.commit(files={f"{PLUGIN}/o.py": "o\n"}, branch="other-branch")
    orphan = _commit_on(d.project.git_dir, "orphan-history", files=[("100644", "a.txt", b"a\n")])
    later = d.project.commit(files={f"{PLUGIN}/later.py": "l\n"}, branch=TOPIC)
    d.project.move(TOPIC, on_topic)  # the branch no longer holds `later`
    return {
        "a_commit_of_another_branch": on_other,
        "the_head_of_qas_after_the_branch_left_it": d.project.commit(
            files={f"{PLUGIN}/q.py": "q\n"}
        ),
        "an_orphan_commit": orphan,
        "a_commit_the_branch_no_longer_holds": later,
        "an_unknown_hash": FIXED_HASH,
        "the_hash_of_a_tree": d.project.tree(on_topic),
        "the_hash_of_a_file": _git(
            f"--git-dir={d.project.git_dir}", "rev-parse", f"{on_topic}:{PLUGIN}/t.py"
        ),
    }


@pytest.mark.parametrize(
    "case",
    [
        "a_commit_of_another_branch",
        "the_head_of_qas_after_the_branch_left_it",
        "an_orphan_commit",
        "a_commit_the_branch_no_longer_holds",
        "an_unknown_hash",
        "the_hash_of_a_tree",
        "the_hash_of_a_file",
    ],
)
def test_a_commit_that_is_not_in_the_branchs_history_is_refused(tmp_path: Path, case: str) -> None:
    """Exit 6 and one line that names the commit and the branch; the history was read (a fetch)
    but nothing of the commit was asked of GitHub by its hash; nothing sent, no VT or SmartPI
    read after it."""
    d = _deploy_root(tmp_path)
    asked = _other_history(d)[case]
    _refused(
        d,
        "--owner-branch",
        TOPIC,
        "--commit",
        asked,
        contains=(asked, "is not in the history of", TOPIC),
    )
    assert d.curl_calls() == []
    assert len([call for call in d.git_calls() if call.subcommand == "fetch"]) == 1
    for args in _the_calls_naming(d, d.repository):
        assert not [word for word in args if asked in word], args


def test_a_commit_not_in_the_history_is_refused_in_the_dry_run_too(tmp_path: Path) -> None:
    d = _deploy_root(tmp_path)
    asked = _other_history(d)["an_orphan_commit"]
    _refused(
        d,
        "--owner-branch",
        TOPIC,
        "--commit",
        asked,
        mode="dry",
        contains=(asked, "is not in the history of", TOPIC),
    )


@pytest.mark.parametrize(("code", "mode"), with_modes([128, 1]))
def test_a_history_that_cannot_be_read_is_refused(tmp_path: Path, code: int, mode: str) -> None:
    """The fetch of the branch's history fails (GitHub does not answer): refused with git's exit
    code and its first ``fatal:`` line quoted, as for the clone; no commit is taken on trust."""
    d = _deploy_root(tmp_path)
    one, _two, _three = _history(d)
    d.behave("fetch", f"fail {code}")
    result = _refused(
        d,
        "--owner-branch",
        TOPIC,
        "--commit",
        one,
        mode=mode,
        contains=(
            f"the history of {TOPIC} could not be read",
            f"git fetch: exit {code}",
            '"fatal: unable to access the repository"',
        ),
    )
    assert "fatal" not in result.stdout
    assert d.curl_calls() == []


def test_no_history_is_read_where_the_newest_commit_is_named(tmp_path: Path) -> None:
    """The branch's own newest hash needs no history: where a fetch would fail, none is made."""
    d = _deploy_root(tmp_path)
    _one, _two, three = _history(d)
    d.behave("fetch", "fail 128")
    result = _deploy(d, "--owner-branch", TOPIC, "--commit", three)
    _assert_sent_from(d, result, "deploy", name=TOPIC, commit=three)


BRANCH_FAULTS = {
    "script_differs": (
        lambda d: {"files": {SCRIPT_PATH: d.script_text + "# one more\n"}},
        ("differs from the one in", "bring the script up to"),
    ),
    "no_vt_pin": (
        lambda d: {"files": {ACTION_PATH: action_text(None, d.pins[SMARTPI])}},
        (VT, "has no pin"),
    ),
    "no_smartpi_pin": (
        lambda d: {"files": {ACTION_PATH: action_text(d.pins[VT], None)}},
        (SMARTPI, "has no pin"),
    ),
    "compose_missing": (lambda d: {"remove": ["devenv/compose.yaml"]}, ("is not in",)),
    "plugin_missing": (lambda d: {"remove": [PLUGIN]}, ("is not in",)),
    "a_link_in_the_plugin": (
        lambda d: {"links": {f"{PLUGIN}/link": "/etc/passwd"}},
        ("is not a plain file",),
    ),
    "a_gitlink_in_the_simulator": (
        lambda d: {"gitlinks": {f"{SIM}/boiler_sim/sub": FIXED_HASH}},
        ("is not a plain file",),
    ),
}


@pytest.mark.parametrize(("case", "mode"), with_modes(BRANCH_FAULTS))
def test_a_branch_is_judged_by_its_own_commit_not_by_qas(
    tmp_path: Path, case: str, mode: str
) -> None:
    """Every check of the commit — its files, the script byte for byte, the pins — is made on the
    branch's commit, and its refusal names the branch (qas, which is fine, is not named)."""
    d = _deploy_root(tmp_path)
    d.project.branch(TOPIC)
    make, words = BRANCH_FAULTS[case]
    commit = d.project.commit(branch=TOPIC, message=case, **make(d))
    result = _refused(d, "--owner-branch", TOPIC, mode=mode, contains=(TOPIC, commit, *words))
    assert f"{BRANCH}'s" not in result.stderr
    assert _deploy(d).returncode == 0  # qas, untouched, goes on


@pytest.mark.parametrize("case", ["script_differs", "no_vt_pin", "compose_missing"])
def test_an_earlier_commit_is_judged_by_its_own_files_too(tmp_path: Path, case: str) -> None:
    """The earlier commit is faulty and the branch's newest is good: asked for by its hash, the
    earlier one is refused, naming it."""
    d = _deploy_root(tmp_path)
    d.project.branch(TOPIC)
    make, words = BRANCH_FAULTS[case]
    bad = d.project.commit(branch=TOPIC, message=case, **make(d))
    d.project.commit(
        branch=TOPIC,
        files={
            SCRIPT_PATH: d.script_text,
            ACTION_PATH: action_text(d.pins[VT], d.pins[SMARTPI]),
            "devenv/compose.yaml": d.project.read("devenv/compose.yaml", d.project.head()).decode(),
        },
        message="repaired",
    )
    _refused(d, "--owner-branch", TOPIC, "--commit", bad, contains=(bad, *words))
    assert d.curl_calls() == []


# --- The script's text ---


def test_the_usage_names_the_two_options() -> None:
    words = _words(SCRIPT.read_text(encoding="utf-8"))
    assert words.count("[--owner-branch NAME [--commit HASH]]") >= 2  # the header and usage()


def test_nothing_asks_github_for_a_commit_by_its_hash() -> None:
    """A commit of a stranger's fork is served by its hash too: the hash given is only ever
    compared with the history of the branch fetched, and no call that reaches the network names
    it (the clone and the fetch name the branch; the tag reads name tags)."""
    words = _words(SCRIPT.read_text(encoding="utf-8"))
    network = re.findall(r'waited "\$\{GIT_GH\[@\]\}"([^>]*)>', words)
    assert len(network) >= 3  # the clone, the fetch, the tag reads
    for call in network:
        assert "COMMIT_ASKED" not in call, call
        assert "$COMMIT" not in call, call
    assert 'merge-base --is-ancestor "$COMMIT_ASKED" "refs/heads/$BRANCH"' in words
