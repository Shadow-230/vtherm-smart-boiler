"""The test deployment (P55, W39): the files come from GitHub's ``qas``, never from a local copy.

Every run here is of a copy of the script (``scripts/deploy_test.sh``) whose addresses are
replaced by ``file://`` stand-ins; the real script is only ever read as text. GitHub stands in as
bare git repositories (the project's ``qas``, and VT's and SmartPI's upstreams with light and
annotated release tags); a stand-in ``git`` and a stand-in ``curl`` come first on ``PATH``. **The
mark** means a real ``git`` or ``curl`` would have been handed a real address (``github.com``,
``api.github.com``, anything that is not ``file://`` where an address stands): the stand-in ``git``
leaves it on any such address and the stand-in ``curl`` where it is called with no answer given.
No test may leave it (N8); every run helper checks.

The helpers below (``_deploy_root``, ``Deploy``, ``Project``, ``Upstream``, ``_go``,
``_refused`` ...) are imported by ``tests/test_deploy_releases.py``.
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
    esac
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

    def head(self) -> str:
        return _git(f"--git-dir={self.git_dir}", "rev-parse", f"refs/heads/{BRANCH}")

    def tree(self, commit: str | None = None) -> str:
        return _git(f"--git-dir={self.git_dir}", "rev-parse", f"{commit or self.head()}^{{tree}}")

    def commit(
        self,
        *,
        files: dict[str, str | bytes] | None = None,
        executable: Iterable[str] = (),
        remove: Iterable[str] = (),
        links: dict[str, str] | None = None,
        gitlinks: dict[str, str] | None = None,
        message: str = "a change",
    ) -> str:
        """A new commit on ``qas`` on top of the head: files written (``executable``: mode
        100755), paths removed (a folder whole), links (mode 120000) and gitlinks (mode 160000)
        made. Returns the new commit's hash."""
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
            BRANCH,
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
        ``fail 128``, ``half``, ``prompt 128``, ``sleep 30``, ``delay 2``), ``answer-commit`` or
        ``answer-tree`` (text: the exit code, a line break, then what ``rev-parse`` prints) or
        ``after-clone-replace`` (any text: the cloned head is replaced by another commit)."""
        (self.standin / "behave" / kind).write_text(text, encoding="utf-8")

    def commit_answer(self, which: str, printed: str, code: int = 0) -> None:
        self.behave(f"answer-{which}", f"{code}\n{printed}")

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
    ``expect_mark``, one must be, and it is taken away)."""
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


# --- What a run prints and keeps -----------------------------------------------------------------

RECORD_KEYS = ["SOURCE", "COMMIT", "TREE", "VT", "SMARTPI", "VT_NEWEST", "SMARTPI_NEWEST"]
VERSION = r"[0-9][0-9A-Za-z.+-]*|own"
RECORD_LINE = re.compile(
    r"Record: SOURCE=github COMMIT=(?P<COMMIT>[0-9a-f]{40}) TREE=(?P<TREE>[0-9a-f]{40}) "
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
    """deployed.txt: exactly eight lines, in this order, each in its form (with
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
    b"DEPLOYED_AT=old\nSOURCE=old\nCOMMIT=old\nTREE=old\nVT=old\nSMARTPI=old\n"
    b"VT_NEWEST=old\nSMARTPI_NEWEST=\xff\n"
)


# --- No run may reach a real address (N8) -------------------------------------------------------


@pytest.fixture(scope="module", autouse=True)
def no_run_reached_a_real_address() -> Iterator[None]:
    """At the end of the module: no stand-in of any test left the mark. (Part B's module imports
    this fixture by name.)"""
    yield
    left = [base for base in _BASES if (base / "standin/mark").exists()]
    assert not left, "a run reached a real address: " + ", ".join(str(b) for b in left)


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


# --- STAGE 2 ---
