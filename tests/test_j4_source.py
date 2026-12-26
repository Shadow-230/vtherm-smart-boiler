"""The J4 runner refuses to run on code that is not the code deployed (W39, Q3 (b)).

``devenv/j4/lib.py`` reads the instance's ``deployed.txt`` over ssh when it is imported, before
anything connects to Home Assistant, and ends the process (``SystemExit`` with one line) unless the
record is a GitHub one whose commit is in the checkout's git objects and every runner file — all of
``devenv/j4/`` and the three ``frontend/e2e/`` modules the dashboard scenario loads — is the
commit's own file, byte for byte (``docs/en/development/plans/plan-w39-deploy-from-github.md``, "The
runner" and R1 to R5).

Each test copies a small git repository (a commit holding a copy of the real runner files, a made-up
``devenv/local.env`` and an empty ``devenv/ssh/``) and imports ``lib`` (or ``run``) there in a
subprocess with a clean environment. A stand-in ``ssh`` first on ``PATH`` is the only "host": it
answers the record the test gives it, logs every call, and can fail, print nothing or sleep. The
subprocess also cannot open a socket. Nothing here reaches a network or a real instance.

The refusals are judged in this order, and each test names the cause it expects in the cause's own
words: ``PYTHONPATH`` or ``NODE_OPTIONS`` set; ``lib.py`` itself a link; ``TEST_HA_DIR`` empty;
``TEST_HA_SSH_USER`` missing or no user's name; the one ``ssh`` read (called with exactly the
arguments ``ssh_options`` and ``assert_read_call`` spell out), the record's form, the commit, the
files. ``lib.runner_changed()`` is asked again later in a process that stays (``Live``): it judges
the files of that moment with no second read of the host. A runner module imported after ``lib``
is compiled from its file's bytes as they are then, only where they are the commit's (``Live.load``
imports one on request); a cached file is neither read nor written.
"""

from __future__ import annotations

import ast
import json
import os
import py_compile
import re
import shlex
import shutil
import subprocess
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[1]
J4 = REPO / "devenv" / "j4"
E2E = REPO / "frontend" / "e2e"

HOST = "bench.invalid"
USER = "deploy"
DIR_ONE = "/srv/bench/one"
DIR_TWO = "/srv/bench/two"
# A commit hash no repository here holds.
ABSENT = "1234567890abcdef1234567890abcdef12345678"

# The words of each refusal's own cause, as ``lib.py`` says them (one cause, one wording).
MSG_NO_USER = "TEST_HA_SSH_USER is missing in devenv/local.env, or is not a user's name"
MSG_LINKED_LIB = "devenv/j4/lib.py is a link here"
MSG_NO_SOURCE = "does not say SOURCE=github, once"
MSG_NO_COMMIT = "names no single COMMIT of 40 hex digits"
MSG_NOT_TEXT = "is not plain text"
MSG_NO_COMMIT_HELD = "which this checkout does not hold as a commit"

BROWSER_FILES = (
    "frontend/e2e/browser.mjs",
    "frontend/e2e/checks.mjs",
    "frontend/e2e/server.mjs",
)
J4_FILES = sorted(p.name for p in J4.iterdir() if p.is_file())
RUNNER_FILES = [f"devenv/j4/{name}" for name in J4_FILES] + list(BROWSER_FILES)

GIT_ENV = {
    "PATH": os.environ["PATH"],
    "HOME": "/nonexistent",
    "LC_ALL": "C",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_TERMINAL_PROMPT": "0",
}

# What the subprocess runs: no socket can be opened, then the module is imported and what it
# exposes printed as one JSON object. A refusal prints nothing.
HARNESS = """
import json, socket, sys

def _blocked(*args, **kwargs):
    raise RuntimeError("the import reached for the network")

socket.socket.connect = _blocked
socket.socket.connect_ex = _blocked
socket.create_connection = _blocked
socket.getaddrinfo = _blocked
sys.path.insert(0, sys.argv[1])
out = {}
if sys.argv[2] == "run":
    import run
    lib = sys.modules["lib"]
    out["code"] = run.CODE
else:
    import lib
out["commit"] = lib.DEPLOYED_COMMIT
out["browser"] = list(lib.BROWSER_FILES)
print(json.dumps(out))
"""

# The same import with the same blocked sockets, then a loop: each line read on standard input
# is one ask of ``runner_changed()``, answered as one JSON line.
HARNESS_LIVE = (
    HARNESS.split("out = {}")[0]
    + """
import lib
print(json.dumps({"commit": lib.DEPLOYED_COMMIT, "first": lib.runner_changed()}), flush=True)
import importlib
for _line in sys.stdin:
    command = json.loads(_line)
    try:
        if command["op"] == "ask":
            answer = {"reason": lib.runner_changed()}
        else:
            if command["path"]:
                sys.path.insert(0, command["path"])
            module = importlib.import_module(command["name"])
            answer = {
                "imported": module.__name__,
                "loader": type(module.__spec__.loader).__name__,
                "attrs": {a: repr(getattr(module, a)) for a in command["attrs"]},
                "dont_write_bytecode": sys.flags.dont_write_bytecode,
            }
    except BaseException as error:
        answer = {"raised": type(error).__name__, "message": str(error)}
    print(json.dumps(answer), flush=True)
"""
)

STAND_IN_SSH = """#!/bin/sh
here="${0%/*}"
. "$here/config"
{
  echo CALL
  for a in "$@"; do printf 'ARG\\t%s\\n' "$a"; done
} >> "$here/log"
for last; do :; done
if [ -n "$SSH_STDERR" ]; then echo "$SSH_STDERR" >&2; fi
case "$SSH_MODE" in
  record) /bin/cat "$here/record" ;;
  fail) echo "ssh: connect to host: Connection refused" >&2; exit 255 ;;
  silent) exit 0 ;;
  partial) /bin/cat "$here/record"; exit 255 ;;
  sleep) exec /bin/sleep "$SSH_SLEEP" ;;
  slow) /bin/sleep "$SSH_SLEEP"; /bin/cat "$here/record" ;;
  shell) cd "$SSH_REMOTE" && exec /bin/sh -c "$last" ;;
esac
"""


def local_env(**overrides: str | None) -> str:
    cfg: dict[str, str | None] = {
        "TEST_HA_HOST": HOST,
        "TEST_HA_SSH_USER": USER,
        "TEST_HA_URL": f"http://{HOST}:8123",
        "TEST_HA_TOKEN": "made-up-token",
        "TEST_HA_DIR": DIR_ONE,
        "TEST_HA_URL_2": f"http://{HOST}:8124",
        "TEST_HA_DIR_2": DIR_TWO,
    }
    cfg.update(overrides)
    return "".join(f"{k}={v}\n" for k, v in cfg.items() if v is not None)


def git(repo: Path, *args: str, check: bool = True, autocrlf: str = "false") -> str:
    done = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Bench",
            "-c",
            "user.email=bench@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            f"core.autocrlf={autocrlf}",
            *args,
        ],
        capture_output=True,
        text=True,
        env=GIT_ENV,
        stdin=subprocess.DEVNULL,
        check=check,
    )
    return done.stdout.strip()


@dataclass(frozen=True)
class Facts:
    commit: str
    tree: str
    blob: str  # devenv/j4/lib.py as the commit holds it
    tag: str  # an annotated tag object that names the commit

    def fill(self, text: str) -> str:
        return text.format(
            A=self.commit,
            A7=self.commit[:7],
            A8=self.commit[:8],
            A39=self.commit[:39],
            A41=self.commit + "0",
            A64=self.commit + self.commit[:24],
            tree=self.tree,
            tree8=self.tree[:8],
            blob=self.blob,
            blob8=self.blob[:8],
            tag=self.tag,
            tag8=self.tag[:8],
            X=ABSENT,
            X8=ABSENT[:8],
        )


GOOD = (
    "DEPLOYED_AT=2026-12-20T10:00:00Z\n"
    "SOURCE=github\n"
    "BRANCH=qas\n"
    "COMMIT={A}\n"
    "TREE={tree}\n"
    "VT=1.2.3\n"
    "SMARTPI=4.5.6\n"
    "VT_NEWEST=v1.2.3\n"
    "SMARTPI_NEWEST=v4.5.6\n"
)


@pytest.fixture(scope="session")
def template(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Facts]:
    """A repository with one commit: a copy of the runner files and a note, ``local.env`` and
    ``ssh/`` beside them, untracked."""
    repo = tmp_path_factory.mktemp("j4-source-template") / "checkout"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    for rel in RUNNER_FILES:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / rel, repo / rel)
    (repo / "notes.txt").write_text("a file outside the runner\n")
    git(repo, "add", "devenv/j4", "frontend/e2e", "notes.txt")
    git(repo, "commit", "-q", "-m", "runner files")
    (repo / "devenv" / "local.env").write_text(local_env())
    (repo / "devenv" / "ssh").mkdir()
    git(repo, "tag", "-a", "-m", "bench", "bench-tag")
    facts = Facts(
        commit=git(repo, "rev-parse", "HEAD"),
        tree=git(repo, "rev-parse", "HEAD^{tree}"),
        blob=git(repo, "rev-parse", "HEAD:devenv/j4/lib.py"),
        tag=git(repo, "rev-parse", "bench-tag"),
    )
    assert (
        subprocess.run(
            ["git", "-C", str(repo), "cat-file", "-e", ABSENT], env=GIT_ENV, capture_output=True
        ).returncode
        != 0
    )
    assert git(repo, "cat-file", "-t", facts.tag) == "tag"
    return repo, facts


@dataclass
class Outcome:
    proc: subprocess.CompletedProcess[str]
    calls: list[list[str]]
    seconds: float
    root: Path  # the checkout, as lib.py resolves it

    @property
    def message(self) -> str:
        return self.proc.stderr.strip()

    @property
    def data(self) -> dict[str, Any]:
        data: dict[str, Any] = json.loads(self.proc.stdout)
        return data


class Bench:
    def __init__(self, base: Path, root: Path, facts: Facts) -> None:
        self.base = base
        self.root = root
        self.facts = facts
        self.commit = facts.commit
        self.bin = base / "bin"
        self.remote = base / "remote"
        self.bin.mkdir()
        self.remote.mkdir()
        (base / "home").mkdir()
        script = self.bin / "ssh"
        script.write_text(STAND_IN_SSH)
        script.chmod(0o755)
        self.serve_record(GOOD)

    # --- what the stand-in does ---------------------------------------------------------------
    def serve(
        self,
        content: str | bytes | None = None,
        *,
        mode: str = "record",
        sleep: int = 0,
        stderr: str = "",
    ) -> None:
        if content is not None:
            data = content.encode() if isinstance(content, str) else content
            (self.bin / "record").write_bytes(data)
        config = {
            "SSH_MODE": mode,
            "SSH_SLEEP": str(sleep),
            "SSH_STDERR": stderr,
            "SSH_REMOTE": str(self.remote),
        }
        (self.bin / "config").write_text(
            "".join(f"{k}={shlex.quote(v)}\n" for k, v in config.items())
        )

    def serve_record(self, text: str, **kwargs: Any) -> None:
        self.serve(self.facts.fill(text), **kwargs)

    def serve_from_a_directory(self, directory: Path, content: str | bytes | None) -> None:
        """The stand-in runs the command it is given in a shell, as a remote host would."""
        directory.mkdir(parents=True, exist_ok=True)
        if content is not None:
            data = content.encode() if isinstance(content, str) else content
            (directory / "deployed.txt").write_bytes(data)
        self.serve(mode="shell")
        self.write_env(TEST_HA_DIR=str(directory))

    def write_env(self, **overrides: str | None) -> None:
        (self.root / "devenv" / "local.env").write_text(local_env(**overrides))

    # --- the checkout -------------------------------------------------------------------------
    def git(self, *args: str, **kwargs: Any) -> str:
        return git(self.root, *args, **kwargs)

    def path(self, rel: str) -> Path:
        return self.root / rel

    def commit_all(self, message: str = "change") -> str:
        self.git("add", "-A", "--", "devenv/j4", "frontend/e2e", "notes.txt")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    # --- running ------------------------------------------------------------------------------
    def environ(
        self,
        env: Mapping[str, str | None] | None = None,
        instance: str = "1",
        path: str | None = None,
    ) -> dict[str, str]:
        """A clean environment: the stand-in ``ssh`` first on ``PATH``, nothing else of the
        caller's."""
        environ: dict[str, str] = {
            "PATH": path if path is not None else f"{self.bin}:{os.environ['PATH']}",
            "HOME": str(self.base / "home"),
            "LANG": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "HA_INSTANCE": instance,
        }
        for key, value in (env or {}).items():
            if value is None:
                environ.pop(key, None)
            else:
                environ[key] = value
        return environ

    def run(
        self,
        what: str = "lib",
        *,
        env: Mapping[str, str | None] | None = None,
        instance: str = "1",
        path: str | None = None,
        timeout: int = 90,
    ) -> Outcome:
        environ = self.environ(env, instance, path)
        start = time.monotonic()
        proc = subprocess.run(
            [sys.executable, "-c", HARNESS, str(self.root / "devenv" / "j4"), what],
            capture_output=True,
            text=True,
            env=environ,
            cwd=self.base,
            stdin=subprocess.DEVNULL,
            timeout=timeout,
        )
        return Outcome(proc, self.calls(), time.monotonic() - start, self.root.resolve())

    def run_script(
        self,
        script: str,
        *args: str,
        env: Mapping[str, str | None] | None = None,
        timeout: int = 90,
    ) -> Outcome:
        """A runner script as the program itself, as J4 is started: ``python
        devenv/j4/<script> <args>`` with the checkout as the working directory."""
        start = time.monotonic()
        proc = subprocess.run(
            [sys.executable, f"devenv/j4/{script}", *args],
            capture_output=True,
            text=True,
            env=self.environ(env),
            cwd=self.root,
            stdin=subprocess.DEVNULL,
            timeout=timeout,
        )
        return Outcome(proc, self.calls(), time.monotonic() - start, self.root.resolve())

    def live(self, *, env: Mapping[str, str | None] | None = None) -> Live:
        """``lib`` imported in a process that stays: it answers ``runner_changed()`` each time it
        is asked, so a test can change files between the asks."""
        return Live(self, self.environ(env))

    def calls(self) -> list[list[str]]:
        log = self.bin / "log"
        if not log.exists():
            return []
        calls: list[list[str]] = []
        for line in log.read_text().split("\n"):
            if line == "CALL":
                calls.append([])
            elif line.startswith("ARG\t"):
                calls[-1].append(line[4:])
        return calls


class Live:
    """A subprocess that imported ``lib`` in a checkout and then answers, line by line, what
    ``lib.runner_changed()`` says now. A ``SystemExit`` or any other exception it raises is
    reported as ``raised``, not hidden."""

    def __init__(self, bench: Bench, environ: dict[str, str]) -> None:
        self.bench = bench
        self.environ = environ
        self.proc: subprocess.Popen[str] | None = None
        self.first: dict[str, Any] = {}

    def __enter__(self) -> Live:
        self.proc = subprocess.Popen(
            [sys.executable, "-c", HARNESS_LIVE, str(self.bench.root / "devenv" / "j4")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=self.environ,
            cwd=self.bench.base,
        )
        self.first = self._answer()
        return self

    def __exit__(self, *exc: object) -> None:
        proc = self.proc
        assert proc is not None
        if proc.poll() is None:
            if proc.stdin is not None:
                proc.stdin.close()
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            if stream is not None:
                stream.close()

    def _answer(self) -> dict[str, Any]:
        proc = self.proc
        assert proc is not None
        assert proc.stdout is not None
        line = proc.stdout.readline()
        if not line:
            proc.wait(timeout=20)
            assert proc.stderr is not None
            raise AssertionError(f"no answer (exit {proc.returncode}): {proc.stderr.read()}")
        answer: dict[str, Any] = json.loads(line)
        return answer

    def command(self, **fields: Any) -> dict[str, Any]:
        proc = self.proc
        assert proc is not None
        assert proc.stdin is not None
        proc.stdin.write(json.dumps(fields) + "\n")
        proc.stdin.flush()
        return self._answer()

    def ask(self) -> dict[str, Any]:
        """``{"reason": ...}`` where ``runner_changed()`` returned, ``{"raised": ...}`` where it
        raised."""
        return self.command(op="ask")

    def load(self, name: str, *attrs: str, path: str | None = None) -> dict[str, Any]:
        """Import ``name`` now, in the process that imported ``lib`` earlier. ``path``: a folder
        put first on ``sys.path`` before. The answer: ``{"imported": ..., "attrs": {...}}`` where
        it loaded, ``{"raised": <class name>, "message": ...}`` where it did not."""
        return self.command(op="import", name=name, attrs=list(attrs), path=path)

    def loaded(self, name: str, *attrs: str, path: str | None = None) -> dict[str, Any]:
        answer = self.load(name, *attrs, path=path)
        assert "raised" not in answer, answer
        assert answer["imported"] == name, answer
        return answer

    def refused_import(self, name: str, rel: str) -> dict[str, Any]:
        """The import fails with an ImportError that says why: the runner changed since the run
        began, the file's repository path and the deployed commit's first eight digits."""
        answer = self.load(name)
        assert answer.get("raised") == "ImportError", answer
        message = answer["message"]
        assert "the runner's files changed since this run began" in message, message
        assert rel in message, message
        assert self.bench.commit[:8] in message, message
        return answer

    def reason(self) -> str | None:
        """What ``runner_changed()`` returned: a text or ``None``; it raised nothing."""
        answer = self.ask()
        assert list(answer) == ["reason"], answer
        reason = answer["reason"]
        assert reason is None or isinstance(reason, str), answer
        return reason


@pytest.fixture
def bench(tmp_path: Path, template: tuple[Path, Facts]) -> Bench:
    source, facts = template
    root = tmp_path / "checkout"
    shutil.copytree(source, root, symlinks=True)
    return Bench(tmp_path, root, facts)


# --- what a test asserts -----------------------------------------------------------------------


def ssh_options(root: Path, user: str = USER) -> list[str]:
    """Every argument of the read but the remote command: no configuration file, the bench's
    own key and known-hosts file, no other identity, no prompt, no shared connection, the host
    key checked, then the user and the host from ``local.env``."""
    return [
        "-F",
        "/dev/null",
        "-i",
        f"{root}/devenv/ssh/id_ed25519",
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "BatchMode=yes",
        "-o",
        "ControlMaster=no",
        "-o",
        "ControlPath=none",
        "-o",
        f"UserKnownHostsFile={root}/devenv/ssh/known_hosts",
        "-o",
        "GlobalKnownHostsFile=/dev/null",
        "-o",
        "StrictHostKeyChecking=yes",
        f"{user}@{HOST}",
    ]


def assert_read_call(
    call: list[str], root: Path, directory: str = DIR_ONE, user: str = USER
) -> None:
    """One ssh call, exactly: the options above, then one last argument — ``cat -- `` and the
    directory's ``deployed.txt``, quoted for the remote shell — and nothing more, nothing else."""
    assert call[:-1] == ssh_options(root, user), call
    remote = call[-1]
    path = f"{directory}/deployed.txt"
    # The quoting may be of the whole path or of the directory alone; either is one word.
    assert remote in (
        f"cat -- {shlex.quote(path)}",
        f"cat -- {shlex.quote(directory)}/deployed.txt",
    ), remote
    assert shlex.split(remote) == ["cat", "--", path], remote
    if re.fullmatch(r"[A-Za-z0-9_./-]+", directory):
        assert remote == f"cat -- {path}", remote


def assert_one_read(out: Outcome, bench: Bench, directory: str = DIR_ONE, user: str = USER) -> None:
    """Exactly one ssh call, and it is the read of the record."""
    assert len(out.calls) == 1, out.calls
    assert_read_call(out.calls[0], out.root, directory, user)
    assert out.root == bench.root.resolve()


def assert_loaded(
    out: Outcome,
    bench: Bench,
    *,
    what: str = "lib",
    commit: str | None = None,
    directory: str = DIR_ONE,
    user: str = USER,
) -> None:
    commit = commit or bench.commit
    assert out.proc.returncode == 0, out.proc.stderr
    assert out.proc.stderr.strip() == ""
    data = out.data
    assert data["commit"] == commit
    assert re.fullmatch(r"[0-9a-f]{40}", data["commit"])
    if what == "run":
        assert data["code"] == commit[:8]
    assert tuple(data["browser"]) == tuple(read_browser_files())
    assert_one_read(out, bench, directory, user)


def assert_refused(
    out: Outcome,
    *,
    calls: int,
    all_of: tuple[str, ...] = (),
    any_of: tuple[str, ...] = (),
    none_of: tuple[str, ...] = (),
    directory: str = DIR_ONE,
    user: str = USER,
) -> None:
    """The process ended with status 1 and one line, printed nothing, and asked ssh only what
    the order of the checks allows: ``calls`` times, each the exact read of the record.
    ``any_of`` only where two causes are both right (a comment says why at the call)."""
    assert out.proc.returncode == 1, (out.proc.returncode, out.proc.stdout, out.proc.stderr)
    assert out.proc.stdout == "", out.proc.stdout
    lines = [line for line in out.proc.stderr.splitlines() if line.strip()]
    assert len(lines) == 1, out.proc.stderr
    assert "Traceback" not in out.proc.stderr
    message = lines[0]
    for needle in all_of:
        assert needle in message, message
    if any_of:
        assert any(needle in message for needle in any_of), message
    for needle in none_of:
        assert needle not in message, message
    assert len(out.calls) == calls, out.calls
    for call in out.calls:
        assert_read_call(call, out.root, directory, user)


def assert_differs(
    out: Outcome, bench: Bench, rel: str, *, commit: str | None = None, bytes_differ: bool = True
) -> None:
    """A commit that differs: it names the recorded commit and the file."""
    commit = commit or bench.commit
    all_of = [commit[:8], rel]
    if bytes_differ:
        all_of += ["core.autocrlf", "deploy again, or stand on that commit"]
    assert_refused(out, calls=1, all_of=tuple(all_of))


def read_browser_files() -> tuple[str, ...]:
    """``lib.BROWSER_FILES`` as the real ``lib.py`` spells it, read as text."""
    tree = ast.parse((J4 / "lib.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "BROWSER_FILES" for t in node.targets
        ):
            return tuple(ast.literal_eval(node.value))
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "BROWSER_FILES"
            and node.value is not None
        ):
            return tuple(ast.literal_eval(node.value))
    raise AssertionError("lib.py defines no BROWSER_FILES")


# --- R1: the record, the commit and the files agree --------------------------------------------


@pytest.mark.parametrize("what", ["lib", "run"])
def test_a_matching_record_loads_and_names_the_code(bench: Bench, what: str) -> None:
    out = bench.run(what)
    assert_loaded(out, bench, what=what)


def test_a_file_of_the_commit_other_than_head_still_loads(bench: Bench) -> None:
    """HEAD is another commit with the same runner files: the record's commit is the one
    compared."""
    bench.path("notes.txt").write_text("a later note\n")
    head = bench.commit_all("a note")
    assert head != bench.commit
    out = bench.run("run")
    assert_loaded(out, bench, what="run")


def test_changes_outside_the_runner_files_do_not_matter(bench: Bench) -> None:
    bench.path("notes.txt").write_text("changed, not committed\n")
    bench.path("stray.txt").write_text("untracked\n")
    (bench.root / "devenv" / "other.txt").write_text("untracked beside the runner\n")
    (bench.root / "frontend" / "e2e" / "chart.mjs").write_text("// not the dashboard's\n")
    (bench.root / "frontend" / "e2e" / "fixtures").mkdir()
    (bench.root / "frontend" / "e2e" / "fixtures" / "one.json").write_text("{}\n")
    out = bench.run("run")
    assert_loaded(out, bench, what="run")
    assert out.data["code"] == bench.commit[:8]  # no "+changes", whatever the tree holds


@pytest.mark.parametrize(
    "branch",
    ["claude/w32-l75-code", "claude/topic", "feature_x-1", "main", "a.b/c"],
)
def test_a_record_naming_another_branch_loads_where_the_checkout_holds_its_commit(
    bench: Bench, branch: str
) -> None:
    """L75: a deploy of a branch the owner named (``BRANCH=<name>``, the branch's own commit):
    the runner judges the commit and the files, not the branch's name — the checkout stands on
    another branch of its own and holds the recorded commit."""
    bench.git("switch", "-q", "-c", "another-local-branch")
    bench.path("notes.txt").write_text("a later note\n")
    bench.commit_all("a later commit on another branch")
    record = GOOD.replace("BRANCH=qas", f"BRANCH={branch}")
    assert f"BRANCH={branch}\n" in record
    bench.serve_record(record)
    out = bench.run("run")
    assert_loaded(out, bench, what="run")


def test_a_record_naming_another_branch_still_needs_its_commit_in_the_checkout(
    bench: Bench,
) -> None:
    """The branch's name is no help where the commit is not held: refused, one line, and the
    words say to fetch the branch the instance was deployed from, not ``qas`` alone."""
    bench.serve_record(
        GOOD.replace("BRANCH=qas", "BRANCH=claude/w32-l75-code").replace("{A}", "{X}")
    )
    out = bench.run("run")
    assert_refused(out, calls=1, all_of=(ABSENT[:8], MSG_NO_COMMIT_HELD))
    assert "fetch the branch it was deployed from" in out.message
    assert "fetch qas" not in out.message


def test_the_record_may_name_a_commit_held_only_as_an_object(bench: Bench) -> None:
    """In the objects is enough: no branch needs to reach it."""
    tree = bench.git("write-tree")
    dangling = bench.git("commit-tree", tree, "-m", "dangling")
    assert dangling != bench.commit
    bench.serve_record(GOOD.replace("{A}", dangling))
    out = bench.run()
    assert_loaded(out, bench, commit=dangling)


@pytest.mark.parametrize(
    "record",
    [
        pytest.param(
            "COMMIT={A}\nSOURCE=github\nDEPLOYED_AT=2026-12-20T10:00:00Z\n", id="other-order"
        ),
        pytest.param(GOOD.rstrip("\n"), id="no-final-newline"),
        pytest.param("\n\nSOURCE=github\n\nCOMMIT={A}\n\n", id="blank-lines"),
        pytest.param(
            GOOD + "PREV_COMMIT={X}\nCOMMIT_NEWEST={X}\nXSOURCE=local\nNOTE=SOURCE=local\n",
            id="look-alike-keys",
        ),
        pytest.param(
            "DEPLOYED_AT=x\nSOURCE=github\nCOMMIT={A}\nTREE={tree}\n"
            "VT=own\nSMARTPI=own\nVT_NEWEST=own\nSMARTPI_NEWEST=own\n",
            id="own-vt",
        ),
    ],
)
def test_a_record_of_the_right_shape_loads_in_any_spelling_of_the_rest(
    bench: Bench, record: str
) -> None:
    bench.serve_record(record)
    out = bench.run()
    assert_loaded(out, bench)


def test_ssh_noise_on_standard_error_does_not_matter(bench: Bench) -> None:
    bench.serve(mode="record", stderr="Warning: Permanently added a host key")
    out = bench.run()
    assert_loaded(out, bench)


def test_a_slow_answer_inside_the_limit_loads(bench: Bench) -> None:
    bench.serve(mode="slow", sleep=2)
    out = bench.run(env={"J4_RECORD_TIMEOUT_S": "20"})
    assert_loaded(out, bench)
    assert out.seconds >= 2


@pytest.mark.parametrize("value", ["0", "-1", "abc", "", "nan"])
def test_a_limit_that_is_no_positive_number_is_the_default(bench: Bench, value: str) -> None:
    """A "0" or "-1" taken as the limit would end the read at once: a refusal, not a load."""
    bench.serve(mode="slow", sleep=1)
    out = bench.run(env={"J4_RECORD_TIMEOUT_S": value})
    assert_loaded(out, bench)


def test_instance_two_reads_its_own_directory(bench: Bench) -> None:
    out = bench.run(instance="2")
    assert_loaded(out, bench, directory=DIR_TWO)


def test_the_callers_git_variables_do_not_change_what_a_right_checkout_passes(
    bench: Bench, tmp_path: Path
) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    git(elsewhere, "init", "-q", "-b", "main")
    assert git(elsewhere, "rev-parse", "--git-dir") == ".git"
    objects = str(elsewhere / ".git" / "objects")
    for env in (
        {"GIT_DIR": str(elsewhere / ".git")},
        {"GIT_DIR": str(tmp_path / "no-such-folder")},
        {"GIT_OBJECT_DIRECTORY": objects},
        {"GIT_ALTERNATE_OBJECT_DIRECTORIES": objects},
        {"GIT_WORK_TREE": str(elsewhere), "GIT_INDEX_FILE": str(elsewhere / "index")},
    ):
        (bench.bin / "log").unlink(missing_ok=True)
        out = bench.run(env=env)
        assert_loaded(out, bench)


def test_a_pycache_folder_and_what_is_in_it_is_ignored(bench: Bench) -> None:
    cache = bench.path("devenv/j4/__pycache__")
    cache.mkdir()
    (cache / "lib.cpython-314.pyc").write_bytes(b"\x00\x01")
    (cache / "notes.txt").write_text("not a runner file\n")
    out = bench.run("run")
    assert_loaded(out, bench, what="run")


# --- before ssh: the caller's environment and the instance's directory -------------------------


@pytest.mark.parametrize("variable", ["PYTHONPATH", "NODE_OPTIONS"])
@pytest.mark.parametrize("value", ["a-folder", ""])
@pytest.mark.parametrize("what", ["lib", "run"])
def test_a_variable_that_adds_code_is_refused_before_ssh(
    bench: Bench, variable: str, value: str, what: str
) -> None:
    """Set, even to nothing: PYTHONPATH and NODE_OPTIONS put code before the files checked."""
    out = bench.run(what, env={variable: value})
    assert_refused(out, calls=0, all_of=(f"{variable} is set",))


def test_both_variables_name_one_and_leave_ssh_alone(bench: Bench) -> None:
    bench.write_env(TEST_HA_DIR=None)
    out = bench.run(env={"PYTHONPATH": "x", "NODE_OPTIONS": "--no-warnings"})
    # Either refusal is right where both are set: which comes first is not the point, that the
    # line names one of them and nothing else is asked is.
    assert_refused(out, calls=0, any_of=("PYTHONPATH is set", "NODE_OPTIONS is set"))
    assert ("PYTHONPATH" in out.message) != ("NODE_OPTIONS" in out.message), out.message


def test_the_variables_come_before_the_directory(bench: Bench) -> None:
    bench.write_env(TEST_HA_DIR="")
    out = bench.run(env={"PYTHONPATH": "x"})
    assert_refused(out, calls=0, all_of=("PYTHONPATH is set",), none_of=("TEST_HA_DIR",))


@pytest.mark.parametrize("value", ["", None], ids=["empty", "absent"])
def test_an_instance_without_a_directory_is_refused_before_ssh(
    bench: Bench, value: str | None
) -> None:
    bench.write_env(TEST_HA_DIR=value)
    out = bench.run()
    assert_refused(out, calls=0, all_of=("TEST_HA_DIR is empty in devenv/local.env",))


def test_the_first_instances_directory_does_not_stand_in_for_the_seconds(bench: Bench) -> None:
    bench.write_env(TEST_HA_DIR_2=None)
    out = bench.run(instance="2")
    assert_refused(out, calls=0, all_of=("TEST_HA_DIR_2 is empty in devenv/local.env",))


def test_the_directory_comes_before_the_record(bench: Bench) -> None:
    bench.write_env(TEST_HA_DIR="")
    bench.serve("garbage\n")
    out = bench.run()
    assert_refused(out, calls=0, all_of=("TEST_HA_DIR is empty in devenv/local.env",))


# --- before ssh: the link, the host's user, and the order they are judged in --------------------


def second_copy(bench: Bench) -> Bench:
    """A second, complete checkout beside the bench's, with a stand-in ssh of its own: one that
    passes by itself."""
    base = bench.base / "second-bench"
    base.mkdir()
    shutil.copytree(bench.root, base / "checkout", symlinks=True)
    other = Bench(base, base / "checkout", bench.facts)
    assert_loaded(other.run(), other)  # the other copy would pass its own import
    (other.bin / "log").unlink()
    return other


def link_lib_to(bench: Bench, target: Path) -> None:
    lib_py = bench.path("devenv/j4/lib.py")
    lib_py.unlink()
    lib_py.symlink_to(target)
    assert lib_py.is_symlink()


@pytest.mark.parametrize("what", ["lib", "run"])
def test_a_linked_lib_is_refused_though_the_other_copy_it_points_to_would_pass(
    bench: Bench, what: str
) -> None:
    """``lib.py`` finds its checkout through its own path, which a link leads elsewhere: the
    files compared would be the other copy's, not the scripts that run beside the link."""
    other = second_copy(bench)
    link_lib_to(bench, other.path("devenv/j4/lib.py"))
    out = bench.run(what)
    assert_refused(out, calls=0, all_of=(MSG_LINKED_LIB,))
    assert other.calls() == []  # and nothing asked the other copy's host either


@pytest.mark.parametrize("what", ["lib", "run"])
def test_a_linked_lib_whose_target_lies_in_no_checkout_is_refused_with_the_one_line(
    bench: Bench, tmp_path: Path, what: str
) -> None:
    """The link leads to a folder that holds no ``devenv/local.env``: the link is judged before
    that file is read, so the line is the refusal, not a traceback."""
    target = tmp_path / "lib-copy.py"
    shutil.copyfile(bench.path("devenv/j4/lib.py"), target)
    link_lib_to(bench, target)
    out = bench.run(what)
    assert_refused(out, calls=0, all_of=(MSG_LINKED_LIB,))


def break_local_env(bench: Bench, how: str) -> None:
    env_file = bench.path("devenv/local.env")
    if how == "absent":
        env_file.unlink()
    else:
        env_file.chmod(0)


@pytest.mark.parametrize("how", ["absent", "unreadable"])
def test_the_variables_are_judged_before_local_env_is_read(bench: Bench, how: str) -> None:
    if how == "unreadable" and os.geteuid() == 0:
        pytest.skip("root reads any file")
    break_local_env(bench, how)
    try:
        out = bench.run(env={"PYTHONPATH": "x"})
        assert_refused(out, calls=0, all_of=("PYTHONPATH is set",))
        out = bench.run(env={"NODE_OPTIONS": ""})
        assert_refused(out, calls=0, all_of=("NODE_OPTIONS is set",))
    finally:
        if how == "unreadable":
            bench.path("devenv/local.env").chmod(0o644)


@pytest.mark.parametrize("how", ["absent", "unreadable"])
def test_a_linked_lib_is_judged_before_local_env_is_read(bench: Bench, how: str) -> None:
    if how == "unreadable" and os.geteuid() == 0:
        pytest.skip("root reads any file")
    other = second_copy(bench)
    link_lib_to(bench, other.path("devenv/j4/lib.py"))
    # lib.py's root is where the link leads (the other copy), so that copy's file is the one
    # that would be read; the bench's own is broken too
    break_local_env(other, how)
    break_local_env(bench, how)
    try:
        out = bench.run()
        assert_refused(out, calls=0, all_of=(MSG_LINKED_LIB,))
    finally:
        if how == "unreadable":
            for copy in (bench, other):
                copy.path("devenv/local.env").chmod(0o644)


def test_a_link_to_a_file_beside_it_is_refused_too(bench: Bench) -> None:
    shutil.copyfile(bench.path("devenv/j4/lib.py"), bench.path("devenv/j4/lib_real.py"))
    link_lib_to(bench, Path("lib_real.py"))
    out = bench.run()
    assert_refused(out, calls=0, all_of=(MSG_LINKED_LIB,))


BAD_USERS = [
    pytest.param(None, id="missing"),
    pytest.param("", id="empty"),
    pytest.param(" ", id="a-space"),
    pytest.param("-oProxyCommand=x", id="an-option"),
    pytest.param("a b", id="a-space-inside"),
    pytest.param("a@b", id="an-at-sign"),
    pytest.param("a/b", id="a-slash"),
]


@pytest.mark.parametrize("user", BAD_USERS)
@pytest.mark.parametrize("what", ["lib", "run"])
def test_a_user_that_is_no_user_name_is_refused_before_ssh(
    bench: Bench, user: str | None, what: str
) -> None:
    bench.write_env(TEST_HA_SSH_USER=user)
    out = bench.run(what)
    assert_refused(out, calls=0, all_of=(MSG_NO_USER,))
    assert "KeyError" not in out.proc.stderr
    if user is not None and user.strip():
        assert user not in out.message  # a value that could be an option is not echoed


@pytest.mark.parametrize("user", ["deploy.user_2-x9", "_a", "9lives", "a", "A-b.c"])
def test_a_plain_user_name_with_dots_underscores_dashes_and_digits_passes(
    bench: Bench, user: str
) -> None:
    bench.write_env(TEST_HA_SSH_USER=user)
    out = bench.run()
    assert_loaded(out, bench, user=user)


def test_the_instances_user_is_the_one_in_the_file_for_every_instance(bench: Bench) -> None:
    """One key for the host's user: instance 2 reads it as instance 1 does."""
    bench.write_env(TEST_HA_SSH_USER="second.user")
    out = bench.run(instance="2")
    assert_loaded(out, bench, directory=DIR_TWO, user="second.user")


def test_the_variables_come_before_a_bad_user(bench: Bench) -> None:
    bench.write_env(TEST_HA_SSH_USER="-oProxyCommand=x")
    out = bench.run(env={"PYTHONPATH": "x"})
    assert_refused(out, calls=0, all_of=("PYTHONPATH is set",), none_of=("TEST_HA_SSH_USER",))
    out = bench.run(env={"NODE_OPTIONS": ""})
    assert_refused(out, calls=0, all_of=("NODE_OPTIONS is set",), none_of=("TEST_HA_SSH_USER",))


def test_an_empty_directory_comes_before_a_bad_user(bench: Bench) -> None:
    bench.write_env(TEST_HA_DIR="", TEST_HA_SSH_USER="a b")
    out = bench.run()
    assert_refused(
        out,
        calls=0,
        all_of=("TEST_HA_DIR is empty in devenv/local.env",),
        none_of=("TEST_HA_SSH_USER",),
    )


def test_a_link_comes_before_an_empty_directory_and_a_bad_user(bench: Bench) -> None:
    other = second_copy(bench)
    link_lib_to(bench, other.path("devenv/j4/lib.py"))
    bench.write_env(TEST_HA_DIR="", TEST_HA_SSH_USER="a b")
    out = bench.run()
    assert_refused(out, calls=0, all_of=(MSG_LINKED_LIB,), none_of=("TEST_HA_DIR", "USER"))


def test_the_variables_come_before_a_link(bench: Bench) -> None:
    other = second_copy(bench)
    link_lib_to(bench, other.path("devenv/j4/lib.py"))
    out = bench.run(env={"PYTHONPATH": "x"})
    assert_refused(out, calls=0, all_of=("PYTHONPATH is set",), none_of=("link",))


def test_a_bad_user_comes_before_the_read_of_the_record(bench: Bench) -> None:
    """Nothing is asked of the host where the user is wrong, whatever the record would say."""
    bench.write_env(TEST_HA_SSH_USER="a@b")
    bench.serve("garbage\n")
    out = bench.run()
    assert_refused(out, calls=0, all_of=(MSG_NO_USER,), none_of=(MSG_NO_SOURCE,))


# --- a checkout that is no git repository, and a script started as the program ------------------


def test_a_copy_that_is_no_git_repository_is_refused_with_one_line(bench: Bench) -> None:
    """The record is read (one call); then the commit is looked for in a folder with no objects
    of its own — a folder above it may hold some, which never hold this commit."""
    shutil.rmtree(bench.path(".git"))
    out = bench.run("run")
    assert_refused(out, calls=1, all_of=(bench.commit[:8], MSG_NO_COMMIT_HELD))
    assert "fetch the branch it was deployed from" in out.message
    assert "devenv/j4" not in out.message  # the files were never compared


@pytest.mark.parametrize("script", ["vt_cycle.py", "run.py"])
def test_a_runner_script_started_as_the_program_ends_with_one_line_where_the_record_is_wrong(
    bench: Bench, script: str
) -> None:
    """As J4 is started (``python devenv/j4/<script>`` in the checkout): the refusal comes before
    anything of the script runs — one ssh read, no git, no other program, no output but the
    line."""
    real_git = shutil.which("git")
    assert real_git is not None
    stand_in_git = bench.bin / "git"
    stand_in_git.write_text(
        f'#!/bin/sh\necho "$@" >> "{bench.bin}/git-log"\nexec {real_git} "$@"\n'
    )
    stand_in_git.chmod(0o755)
    bench.serve_record("SOURCE=local\nCOMMIT={A}\n")
    out = bench.run_script(script, "5")
    assert_refused(out, calls=1, all_of=(MSG_NO_SOURCE, "deployed.txt of test instance 1"))
    assert not (bench.bin / "git-log").exists()  # git was never started


@pytest.mark.parametrize("script", ["vt_cycle.py", "run.py"])
def test_a_runner_script_started_as_the_program_is_refused_where_a_file_differs(
    bench: Bench, script: str
) -> None:
    """A file the script has not loaded yet (``walk.py``) is judged before it can be."""
    edit_by_one_byte(bench.path("devenv/j4/walk.py"))
    out = bench.run_script(script, "5")
    assert_differs(out, bench, "devenv/j4/walk.py")


# --- the read of the record ---------------------------------------------------------------------


def test_the_record_is_one_ssh_call_that_reads_the_directorys_file(bench: Bench) -> None:
    out = bench.run()
    assert_one_read(out, bench)
    assert "deployed.txt" in out.calls[0][-1]


def test_the_one_call_is_exactly_these_arguments(bench: Bench) -> None:
    """The whole list, written out: nothing before the options, nothing between, nothing after
    the remote command; the user and the host from ``local.env``."""
    out = bench.run()
    root = str(bench.root.resolve())
    assert out.calls == [
        [
            "-F",
            "/dev/null",
            "-i",
            f"{root}/devenv/ssh/id_ed25519",
            "-o",
            "IdentitiesOnly=yes",
            "-o",
            "BatchMode=yes",
            "-o",
            "ControlMaster=no",
            "-o",
            "ControlPath=none",
            "-o",
            f"UserKnownHostsFile={root}/devenv/ssh/known_hosts",
            "-o",
            "GlobalKnownHostsFile=/dev/null",
            "-o",
            "StrictHostKeyChecking=yes",
            f"{USER}@{HOST}",
            f"cat -- {DIR_ONE}/deployed.txt",
        ]
    ]


def test_the_second_instances_call_differs_only_in_its_directory(bench: Bench) -> None:
    one = bench.run()
    (bench.bin / "log").unlink()
    two = bench.run(instance="2")
    assert one.calls[0][:-1] == two.calls[0][:-1]
    assert two.calls[0][-1] == f"cat -- {DIR_TWO}/deployed.txt"


@pytest.mark.parametrize(
    "directory",
    [
        "/srv/dir with space",
        "/srv/it's here",
        '/srv/double"quote',
        "/srv/semi;colon",
        "/srv/dollar$(touch PWNED)",
        "/srv/back`touch PWNED`tick",
        "/srv/amp&and|pipe",
        "/srv/-dash-first",
    ],
)
def test_the_directory_stays_one_word_of_one_command_whatever_it_holds(
    bench: Bench, directory: str
) -> None:
    """Without a shell here: the last argument, as the remote shell will split it, is ``cat``,
    ``--`` and one path — never a second command."""
    bench.write_env(TEST_HA_DIR=directory)
    out = bench.run()
    assert_loaded(out, bench, directory=directory)
    remote = out.calls[0][-1]
    assert shlex.split(remote) == ["cat", "--", f"{directory}/deployed.txt"]
    assert remote.startswith("cat -- ")
    lexer = shlex.shlex(remote, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    assert list(lexer) == ["cat", "--", f"{directory}/deployed.txt"]  # no operator left bare


@pytest.mark.parametrize(
    "name",
    [
        "dir with space",
        "it's here",
        "semi;colon",
        "dollar$(touch PWNED)",
        "back`touch PWNED`tick",
        'double"quote',
        "star*glob",
    ],
)
def test_the_directory_is_quoted_for_the_shell(bench: Bench, name: str) -> None:
    """Run by a real shell: a directory name is a name, never a command."""
    folder = bench.base / "remote-dirs" / name
    bench.serve_from_a_directory(folder, bench.facts.fill(GOOD))
    out = bench.run()
    assert_loaded(out, bench, directory=str(folder))
    assert not (bench.remote / "PWNED").exists()
    assert not any(bench.base.rglob("PWNED"))


READ_FAILED = (
    "deployed.txt of test instance 1 could not be read (ssh exit {code}): no record of a deploy"
)


def test_a_directory_without_the_file_is_refused(bench: Bench) -> None:
    """``cat`` of a missing file exits 1: the remote shell's answer, passed on."""
    folder = bench.base / "remote-dirs" / "empty"
    bench.serve_from_a_directory(folder, None)
    out = bench.run()
    assert_refused(
        out,
        calls=1,
        all_of=(READ_FAILED.format(code=1), "scripts/deploy_test.sh"),
        directory=str(folder),
    )


def test_a_directory_that_does_not_exist_is_refused(bench: Bench) -> None:
    """The stand-in cannot enter it: its shell exits 1 before ``cat``."""
    bench.serve(mode="shell")
    folder = bench.base / "no-such-directory"
    bench.write_env(TEST_HA_DIR=str(folder))
    out = bench.run()
    assert_refused(out, calls=1, all_of=(READ_FAILED.format(code=1),), directory=str(folder))


def test_a_file_that_is_a_directory_is_refused(bench: Bench) -> None:
    folder = bench.base / "remote-dirs" / "tricky"
    (folder / "deployed.txt").mkdir(parents=True)
    bench.serve(mode="shell")
    bench.write_env(TEST_HA_DIR=str(folder))
    out = bench.run()
    assert_refused(out, calls=1, all_of=(READ_FAILED.format(code=1),), directory=str(folder))


def test_ssh_that_fails_is_refused_with_one_call(bench: Bench) -> None:
    bench.serve(mode="fail")
    out = bench.run()
    assert_refused(out, calls=1, all_of=(READ_FAILED.format(code=255),))


def test_ssh_that_fails_after_printing_a_good_record_is_refused(bench: Bench) -> None:
    """A non-zero exit is no read, whatever came out before it."""
    bench.serve(mode="partial")
    out = bench.run()
    assert_refused(out, calls=1, all_of=(READ_FAILED.format(code=255),))
    assert MSG_NO_SOURCE not in out.message  # the record's text was never judged


def test_ssh_that_prints_nothing_is_refused(bench: Bench) -> None:
    """Exit 0 and no bytes: a read, of nothing — the record's form is what refuses it."""
    bench.serve(mode="silent")
    out = bench.run()
    assert_refused(out, calls=1, all_of=(MSG_NO_SOURCE, "deployed.txt of test instance 1"))


def test_an_ssh_that_takes_too_long_is_refused_at_the_limit(bench: Bench) -> None:
    bench.serve(mode="sleep", sleep=25)
    out = bench.run(env={"J4_RECORD_TIMEOUT_S": "1"})
    assert_refused(
        out,
        calls=1,
        all_of=("deployed.txt of test instance 1 was not read in time (1 s)",),
    )
    assert out.seconds < 20, out.seconds


def test_a_missing_ssh_is_refused(bench: Bench, tmp_path: Path) -> None:
    only_git = tmp_path / "only-git"
    only_git.mkdir()
    (only_git / "git").symlink_to(shutil.which("git") or "git")
    out = bench.run(path=str(only_git))
    assert_refused(
        out,
        calls=0,
        all_of=("deployed.txt of test instance 1 could not be read: ssh did not start",),
    )


def test_a_missing_git_is_refused_after_the_one_read(bench: Bench) -> None:
    out = bench.run(path=str(bench.bin))
    assert_refused(out, calls=1, all_of=("git gave no answer in this checkout",))


# --- the record's form ---------------------------------------------------------------------------

# (id, record, the cause the message names). The source is judged first: a record that does not
# say SOURCE=github exactly once is refused for that, whatever its commit line holds; one that
# does, for its COMMIT line unless that is exactly one commit of 40 lowercase hex digits.
SRC = MSG_NO_SOURCE
COM = MSG_NO_COMMIT
BAD_RECORDS = [
    pytest.param("", SRC, id="empty"),
    pytest.param("\n\n   \n", SRC, id="blank"),
    pytest.param("not a record at all\n", SRC, id="garbage"),
    pytest.param('{{"SOURCE": "github", "COMMIT": "{A}"}}\n', SRC, id="json"),
    pytest.param(
        "DEPLOYED_AT=2026-12-20T10:00:00Z\nCOMMIT={A}\nTREE={tree}\nCHANGES=0\n",
        SRC,
        id="earlier-shape-without-source",
    ),
    pytest.param("SOURCE=github\nTREE={tree}\n", COM, id="no-commit"),
    pytest.param("COMMIT={A}\n", SRC, id="no-source"),
    pytest.param("SOURCE=local\nCOMMIT={A}\n", SRC, id="source-local"),
    pytest.param("SOURCE=own\nCOMMIT={A}\n", SRC, id="source-own"),
    pytest.param("SOURCE=GitHub\nCOMMIT={A}\n", SRC, id="source-capitalised"),
    pytest.param("SOURCE=GITHUB\nCOMMIT={A}\n", SRC, id="source-upper"),
    pytest.param("SOURCE=\nCOMMIT={A}\n", SRC, id="source-empty"),
    pytest.param("SOURCE=github.com\nCOMMIT={A}\n", SRC, id="source-a-host"),
    pytest.param("SOURCE=githubx\nCOMMIT={A}\n", SRC, id="source-longer"),
    pytest.param("SOURCE=github \nCOMMIT={A}\n", SRC, id="source-trailing"),
    pytest.param(" SOURCE=github\nCOMMIT={A}\n", SRC, id="source-leading"),
    pytest.param("source=github\nCOMMIT={A}\n", SRC, id="source-key-lower"),
    pytest.param("SOURCE = github\nCOMMIT={A}\n", SRC, id="source-spaced"),
    pytest.param("SOURCE:github\nCOMMIT={A}\n", SRC, id="source-colon"),
    pytest.param("SOURCE=github\nSOURCE=github\nCOMMIT={A}\n", SRC, id="source-twice"),
    pytest.param("SOURCE=github\nSOURCE=local\nCOMMIT={A}\n", SRC, id="source-two-values"),
    pytest.param("SOURCE=local\nSOURCE=github\nCOMMIT={A}\n", SRC, id="source-two-reversed"),
    pytest.param("SOURCE=github\nCOMMIT=unknown\n", COM, id="github-and-unknown"),
    pytest.param("SOURCE=github\nCOMMIT=\n", COM, id="commit-empty"),
    pytest.param("SOURCE={A}\nCOMMIT=github\n", SRC, id="swapped"),
    pytest.param("SOURCE=github\nCOMMIT={A7}\n", COM, id="commit-7-digits"),
    pytest.param("SOURCE=github\nCOMMIT={A39}\n", COM, id="commit-39-digits"),
    pytest.param("SOURCE=github\nCOMMIT={A41}\n", COM, id="commit-41-digits"),
    pytest.param("SOURCE=github\nCOMMIT={A64}\n", COM, id="commit-64-digits"),
    pytest.param(
        "SOURCE=github\nCOMMIT=ABCDEF0123456789ABCDEF0123456789ABCDEF01\n",
        COM,
        id="commit-capitals",
    ),
    pytest.param("SOURCE=github\nCOMMIT=" + "g" * 40 + "\n", COM, id="commit-not-hex"),
    pytest.param("SOURCE=github\nCOMMIT=0x{A39}\n", COM, id="commit-0x-prefix"),
    pytest.param("SOURCE=github\nCOMMIT={A} \n", COM, id="commit-trailing-space"),
    pytest.param("SOURCE=github\n COMMIT={A}\n", COM, id="commit-leading-space"),
    pytest.param("SOURCE=github\nCOMMIT= {A}\n", COM, id="commit-space-after-equals"),
    pytest.param("SOURCE=github\nCOMMIT = {A}\n", COM, id="commit-spaced"),
    pytest.param("SOURCE=github\ncommit={A}\n", COM, id="commit-key-lower"),
    pytest.param("SOURCE=github\nCOMMIT:{A}\n", COM, id="commit-colon"),
    pytest.param("SOURCE=github\nCOMMIT={A} # note\n", COM, id="commit-with-comment"),
    pytest.param("SOURCE=github\nCOMMIT={A}^\n", COM, id="commit-caret"),
    pytest.param("SOURCE=github\nCOMMIT=main\n", COM, id="commit-branch-name"),
    pytest.param("SOURCE=github\nCOMMIT=qas\n", COM, id="commit-another-branch-name"),
    pytest.param("SOURCE=github\nCOMMIT=HEAD\n", COM, id="commit-head"),
    pytest.param("SOURCE=github\nCOMMIT=refs/heads/main\n", COM, id="commit-ref"),
    pytest.param("SOURCE=github\nCOMMIT=bench-tag\n", COM, id="commit-tag-name"),
    pytest.param("SOURCE=github\nCOMMIT={A}\nCOMMIT={A}\n", COM, id="commit-twice"),
    pytest.param("SOURCE=github\nCOMMIT={A}\nCOMMIT={X}\n", COM, id="commit-two-values"),
    pytest.param("SOURCE=github\nCOMMIT={X}\nCOMMIT={A}\n", COM, id="commit-two-reversed"),
    pytest.param("SOURCE=github\nCOMMIT={A}\nCOMMIT=unknown\n", COM, id="commit-and-unknown"),
]


@pytest.mark.parametrize(("record", "cause"), BAD_RECORDS)
def test_a_record_that_will_not_do_is_refused_after_one_read(
    bench: Bench, record: str, cause: str
) -> None:
    bench.serve_record(record)
    out = bench.run()
    assert_refused(out, calls=1, all_of=(cause, "deployed.txt of test instance 1"))
    # one cause is named, not both
    other = MSG_NO_COMMIT if cause == MSG_NO_SOURCE else MSG_NO_SOURCE
    assert other not in out.message


@pytest.mark.parametrize("what", ["lib", "run"])
def test_a_record_with_windows_line_ends_is_refused(bench: Bench, what: str) -> None:
    """Not exactly 40 lowercase digits, nor exactly the word: the record is the script's own, a
    Linux file. The source line is judged first: ``SOURCE=github`` with a carriage return is not
    the word."""
    bench.serve_record(GOOD.replace("\n", "\r\n"))
    out = bench.run(what)
    assert_refused(out, calls=1, all_of=(MSG_NO_SOURCE,))


def test_a_record_that_is_not_text_is_refused_not_a_crash(bench: Bench) -> None:
    bench.serve(bytes(range(128, 256)) * 3)
    out = bench.run()
    assert_refused(out, calls=1, all_of=(f"deployed.txt of test instance 1 {MSG_NOT_TEXT}",))


def test_a_record_with_a_nul_byte_in_its_commit_is_refused(bench: Bench) -> None:
    bench.serve(f"SOURCE=github\nCOMMIT={bench.commit}\x00\n".encode())
    out = bench.run()
    assert_refused(out, calls=1, all_of=(MSG_NO_COMMIT,))


def test_the_record_is_judged_before_git_and_the_files(bench: Bench) -> None:
    bench.path("devenv/j4/run.py").write_bytes(bench.path("devenv/j4/run.py").read_bytes() + b"\n")
    bench.serve_record("COMMIT={A}\n")
    out = bench.run()
    assert_refused(out, calls=1, all_of=("deploy_test.sh",), none_of=("devenv/j4/run.py",))


# --- git: the commit must be in the checkout's own objects --------------------------------------


def test_a_commit_that_is_not_in_the_objects_is_refused(bench: Bench) -> None:
    bench.serve_record("SOURCE=github\nCOMMIT={X}\n")
    out = bench.run("run")
    assert_refused(out, calls=1, all_of=(ABSENT[:8],))


@pytest.mark.parametrize(
    ("record", "needle"),
    [
        pytest.param("SOURCE=github\nCOMMIT={tree}\n", "{tree8}", id="a-tree"),
        pytest.param("SOURCE=github\nCOMMIT={blob}\n", "{blob8}", id="a-blob"),
        pytest.param("SOURCE=github\nCOMMIT={tag}\n", "{tag8}", id="a-tag-object"),
    ],
)
def test_an_object_that_is_no_commit_is_refused(bench: Bench, record: str, needle: str) -> None:
    bench.serve_record(record)
    out = bench.run()
    assert_refused(out, calls=1, all_of=(bench.facts.fill(needle),))


def test_the_commit_is_looked_up_in_the_checkout_not_in_the_callers_repository(
    bench: Bench, tmp_path: Path
) -> None:
    """A commit with the same tree as the files, held only by another repository the caller
    names: not in this checkout's objects."""
    other = tmp_path / "other"
    subprocess.run(
        ["git", "clone", "-q", str(bench.root), str(other)],
        check=True,
        env=GIT_ENV,
        capture_output=True,
    )
    git(other, "commit", "-q", "--allow-empty", "-m", "only here")
    foreign = git(other, "rev-parse", "HEAD")
    assert foreign != bench.commit
    assert git(other, "rev-parse", "HEAD^{tree}") == bench.facts.tree
    assert (
        subprocess.run(
            ["git", "-C", str(bench.root), "cat-file", "-e", foreign], env=GIT_ENV
        ).returncode
        != 0
    )
    objects = str(other / ".git" / "objects")
    for env in (
        {"GIT_DIR": str(other / ".git")},
        {"GIT_OBJECT_DIRECTORY": objects},
        {"GIT_ALTERNATE_OBJECT_DIRECTORIES": objects},
        {"GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(bench.root)},
    ):
        (bench.bin / "log").unlink(missing_ok=True)
        bench.serve(GOOD.replace("{A}", foreign).replace("{tree}", bench.facts.tree))
        out = bench.run(env=env)
        assert_refused(out, calls=1, all_of=(foreign[:8],))
    # without those variables the same record is refused too: the foreign commit is not here
    (bench.bin / "log").unlink(missing_ok=True)
    assert_refused(bench.run(), calls=1, all_of=(foreign[:8],))


def test_a_replaced_commit_is_not_followed(bench: Bench) -> None:
    """``git replace`` makes the recorded commit read as another one: the files, edited to match
    that other commit, must not pass for the recorded one."""
    run_py = bench.path("devenv/j4/run.py")
    run_py.write_bytes(run_py.read_bytes() + b"\n# edited after the deploy\n")
    edited = bench.commit_all("edited run.py")
    bench.serve_record(GOOD.replace("{A}", edited))
    assert_loaded(bench.run(), bench, commit=edited)  # the edited commit, as such, passes
    bench.git("replace", bench.commit, edited)
    (bench.bin / "log").unlink(missing_ok=True)
    bench.serve_record(GOOD)  # the record names the original commit
    out = bench.run()
    assert_differs(out, bench, "devenv/j4/run.py")


# --- the files ----------------------------------------------------------------------------------


def edit_by_one_byte(path: Path) -> None:
    path.write_bytes(path.read_bytes() + b"\n")


@pytest.mark.parametrize("rel", RUNNER_FILES)
def test_one_byte_more_in_any_runner_file_is_refused(bench: Bench, rel: str) -> None:
    edit_by_one_byte(bench.path(rel))
    out = bench.run()
    assert_differs(out, bench, rel)


@pytest.mark.parametrize("rel", ["devenv/j4/run.py", "frontend/e2e/browser.mjs"])
@pytest.mark.parametrize("what", ["lib", "run"])
def test_one_byte_changed_in_place_is_refused(bench: Bench, rel: str, what: str) -> None:
    data = bytearray(bench.path(rel).read_bytes())
    # In a Python file inside its docstring: elsewhere the byte may break the syntax, and Python
    # refuses the file before the runner's own check can.
    at = data.index(b'"""') + 4 if rel.endswith(".py") else len(data) // 2
    data[at] ^= 0x01
    bench.path(rel).write_bytes(bytes(data))
    out = bench.run(what)
    assert_differs(out, bench, rel)


@pytest.mark.parametrize("rel", ["devenv/j4/run.py", "frontend/e2e/server.mjs"])
def test_an_emptied_runner_file_is_refused(bench: Bench, rel: str) -> None:
    bench.path(rel).write_bytes(b"")
    out = bench.run()
    assert_differs(out, bench, rel)


def test_the_record_naming_another_commit_whose_lib_differs_is_refused(bench: Bench) -> None:
    """R2: the record names B; lib.py of B is not the file on disk."""
    lib_py = bench.path("devenv/j4/lib.py")
    original = lib_py.read_bytes()
    lib_py.write_bytes(original + b"\n# the next commit's lib\n")
    later = bench.commit_all("another lib")
    lib_py.write_bytes(original)  # the checkout stays as it was at the first commit
    bench.serve_record(GOOD.replace("{A}", later))
    out = bench.run("run")
    assert_differs(out, bench, "devenv/j4/lib.py", commit=later)


def test_the_checkout_on_a_later_commit_than_the_record_is_refused_where_files_differ(
    bench: Bench,
) -> None:
    """The record names the first commit; the checkout stands on a later one that changed a
    runner file."""
    vt = bench.path("devenv/j4/vt_cycle.py")
    vt.write_bytes(vt.read_bytes() + b"\n# a later change\n")
    bench.commit_all("later")
    out = bench.run("run")
    assert_differs(out, bench, "devenv/j4/vt_cycle.py")


@pytest.mark.parametrize(
    "rel",
    ["devenv/j4/run.py", "devenv/j4/vt_cycle.py", "devenv/j4/vt_dashboard.mjs", *BROWSER_FILES],
)
def test_a_missing_runner_file_is_refused(bench: Bench, rel: str) -> None:
    bench.path(rel).unlink()
    out = bench.run()
    assert_refused(out, calls=1, all_of=(bench.commit[:8], rel))


@pytest.mark.parametrize("rel", ["devenv/j4/run.py", "frontend/e2e/browser.mjs"])
def test_a_directory_in_a_files_place_is_refused(bench: Bench, rel: str) -> None:
    bench.path(rel).unlink()
    bench.path(rel).mkdir()
    out = bench.run()
    assert_refused(out, calls=1, all_of=(bench.commit[:8], rel))


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads any file")
def test_an_unreadable_runner_file_is_refused(bench: Bench) -> None:
    bench.path("frontend/e2e/checks.mjs").chmod(0)
    try:
        out = bench.run()
    finally:
        bench.path("frontend/e2e/checks.mjs").chmod(0o644)
    assert_refused(out, calls=1, all_of=(bench.commit[:8], "frontend/e2e/checks.mjs"))


@pytest.mark.parametrize(
    "rel",
    [
        "devenv/j4/stray.py",
        "devenv/j4/lib.pyc",
        "devenv/j4/.hidden",
        "devenv/j4/run.py.orig",
        "devenv/j4/sub/inner.py",
        "devenv/j4/sub/deeper/inner.mjs",
    ],
)
def test_a_file_the_commit_does_not_name_in_the_runner_folder_is_refused(
    bench: Bench, rel: str
) -> None:
    bench.path(rel).parent.mkdir(parents=True, exist_ok=True)
    bench.path(rel).write_text("print('not the commit')\n")
    out = bench.run("run")
    assert_refused(out, calls=1, all_of=(bench.commit[:8], rel))


def test_a_stray_link_in_the_runner_folder_is_refused(bench: Bench) -> None:
    bench.path("devenv/j4/stray.py").symlink_to("no-such-file")
    out = bench.run()
    assert_refused(out, calls=1, all_of=(bench.commit[:8], "devenv/j4/stray.py"))


def test_a_file_a_later_commit_added_is_still_not_the_recorded_commits(bench: Bench) -> None:
    bench.path("devenv/j4/added.py").write_text("x = 1\n")
    bench.commit_all("adds a runner file")
    out = bench.run()
    assert_refused(out, calls=1, all_of=(bench.commit[:8], "devenv/j4/added.py"))


def test_a_browser_file_the_commit_lacks_is_refused(bench: Bench) -> None:
    """The record names a commit older than the module: the file on disk is not its."""
    bench.git("rm", "-q", "--cached", "frontend/e2e/server.mjs")
    bench.git("commit", "-q", "-m", "without server.mjs")
    removed = bench.git("rev-parse", "HEAD")
    assert bench.git("ls-tree", "-r", "--name-only", removed, "--", "frontend/e2e/server.mjs") == ""
    bench.serve_record(GOOD.replace("{A}", removed))
    out = bench.run()
    assert_refused(out, calls=1, all_of=(removed[:8], "frontend/e2e/server.mjs"))


@pytest.mark.parametrize(
    "rel", ["devenv/j4/run.py", "devenv/j4/vt_dashboard.mjs", "frontend/e2e/browser.mjs"]
)
def test_a_link_in_a_plain_files_place_is_refused_though_the_bytes_are_the_same(
    bench: Bench, rel: str, tmp_path: Path
) -> None:
    target = tmp_path / "copy-elsewhere"
    shutil.copyfile(bench.path(rel), target)
    bench.path(rel).unlink()
    bench.path(rel).symlink_to(target)
    assert bench.path(rel).read_bytes() == target.read_bytes()
    out = bench.run()
    assert_refused(out, calls=1, all_of=(bench.commit[:8], rel))


def make_link_commit(bench: Bench, rel: str, target: str) -> str:
    """A commit that holds ``rel`` as a link (mode 120000) to ``target``."""
    bench.path(rel).unlink()
    bench.path(rel).symlink_to(target)
    return bench.commit_all("a link")


def test_a_file_the_commit_holds_as_a_link_is_refused_where_the_checkout_has_the_link(
    bench: Bench,
) -> None:
    rel = "devenv/j4/vt_cycle.py"
    linked = make_link_commit(bench, rel, "tank.py")
    assert bench.git("ls-tree", linked, "--", rel).startswith("120000")
    bench.serve_record(GOOD.replace("{A}", linked))
    out = bench.run()
    assert_refused(out, calls=1, all_of=(linked[:8], rel))


def test_a_file_the_commit_holds_as_a_link_is_refused_where_the_checkout_has_its_text(
    bench: Bench,
) -> None:
    """A plain file holding the link's target text hashes to the link's blob: the mode decides."""
    rel = "devenv/j4/vt_cycle.py"
    linked = make_link_commit(bench, rel, "tank.py")
    bench.path(rel).unlink()
    bench.path(rel).write_bytes(b"tank.py")
    assert bench.git("hash-object", "--no-filters", rel) == bench.git(
        "rev-parse", f"{linked}:{rel}"
    )
    bench.serve_record(GOOD.replace("{A}", linked))
    out = bench.run()
    assert_refused(out, calls=1, all_of=(linked[:8], rel))


def test_files_checked_out_with_crlf_are_refused_and_the_message_names_the_setting(
    bench: Bench,
) -> None:
    for rel in RUNNER_FILES:
        bench.path(rel).unlink()
    bench.git("checkout", "--", "devenv/j4", "frontend/e2e", autocrlf="true")
    assert b"\r\n" in bench.path("devenv/j4/run.py").read_bytes()
    out = bench.run("run")
    assert_refused(
        out,
        calls=1,
        all_of=(bench.commit[:8], "core.autocrlf", "deploy again, or stand on that commit"),
    )
    assert "/" in out.message  # a path, not only a name


# --- the order of the checks ---------------------------------------------------------------------


def test_git_is_judged_before_the_files(bench: Bench) -> None:
    edit_by_one_byte(bench.path("devenv/j4/run.py"))
    bench.serve_record("SOURCE=github\nCOMMIT={X}\n")
    out = bench.run()
    assert_refused(out, calls=1, all_of=(ABSENT[:8],), none_of=("devenv/j4/run.py",))


def test_nothing_connects_after_a_refusal(bench: Bench) -> None:
    """One ssh call at most, whatever refused, and the import never reached the network (the
    harness would have failed on a socket)."""
    edit_by_one_byte(bench.path("devenv/j4/vt_cycle.py"))
    out = bench.run("run")
    assert_refused(out, calls=1)
    assert "made-up-token" not in out.proc.stderr + out.proc.stdout
    assert HOST not in out.proc.stdout


# --- runner_changed(): the files are judged again where a program reads them later ---------------

CHANGEABLE = [
    "frontend/e2e/browser.mjs",
    "frontend/e2e/checks.mjs",
    "frontend/e2e/server.mjs",
    "devenv/j4/vt_dashboard.mjs",
    "devenv/j4/vt_cycle.py",
    "devenv/j4/lib.py",
]


def assert_a_reason(bench: Bench, reason: str | None, rel: str) -> None:
    """A text of one line that names the file and is no import refusal; the host was asked once,
    at the import, and never again."""
    assert isinstance(reason, str), reason
    assert rel in reason, reason
    assert "\n" not in reason.strip(), reason
    assert not reason.startswith("J4 refused"), reason
    assert reason.strip() != ""
    assert len(bench.calls()) == 1, bench.calls()


def test_runner_changed_is_none_straight_after_a_passing_import(bench: Bench) -> None:
    with bench.live() as live:
        assert live.first["commit"] == bench.commit
        assert live.first["first"] is None
        assert live.reason() is None
        assert live.reason() is None
    assert len(bench.calls()) == 1


@pytest.mark.parametrize("rel", CHANGEABLE)
def test_runner_changed_names_a_file_changed_by_one_byte_and_is_none_again_once_it_is_back(
    bench: Bench, rel: str
) -> None:
    path = bench.path(rel)
    original = path.read_bytes()
    with bench.live() as live:
        assert live.reason() is None
        path.write_bytes(original + b"\n")
        reason = live.reason()
        assert_a_reason(bench, reason, rel)
        assert live.reason() == reason  # asking again changes nothing
        path.write_bytes(original)
        assert live.reason() is None
    assert len(bench.calls()) == 1


@pytest.mark.parametrize("rel", CHANGEABLE)
def test_runner_changed_names_a_byte_changed_in_place_not_only_one_added(
    bench: Bench, rel: str
) -> None:
    path = bench.path(rel)
    original = path.read_bytes()
    data = bytearray(original)
    data[len(data) // 2] ^= 0x01
    with bench.live() as live:
        path.write_bytes(bytes(data))
        assert_a_reason(bench, live.reason(), rel)
        path.write_bytes(original)
        assert live.reason() is None


@pytest.mark.parametrize("rel", CHANGEABLE)
def test_runner_changed_names_a_file_removed_and_is_none_again_once_it_is_put_back(
    bench: Bench, rel: str
) -> None:
    path = bench.path(rel)
    original = path.read_bytes()
    with bench.live() as live:
        path.unlink()
        assert_a_reason(bench, live.reason(), rel)
        path.write_bytes(original)
        assert live.reason() is None


@pytest.mark.parametrize(
    "rel", ["devenv/j4/added.py", "devenv/j4/sub/inner.mjs", "devenv/j4/.hidden"]
)
def test_runner_changed_names_a_file_added_under_the_runner_folder(bench: Bench, rel: str) -> None:
    path = bench.path(rel)
    with bench.live() as live:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("print('added')\n")
        assert_a_reason(bench, live.reason(), rel)
        path.unlink()
        assert live.reason() is None


@pytest.mark.parametrize("rel", CHANGEABLE)
def test_runner_changed_names_a_file_replaced_by_a_link_to_the_same_bytes(
    bench: Bench, rel: str, tmp_path: Path
) -> None:
    path = bench.path(rel)
    original = path.read_bytes()
    target = tmp_path / "same-bytes"
    target.write_bytes(original)
    with bench.live() as live:
        path.unlink()
        path.symlink_to(target)
        assert path.read_bytes() == original
        assert_a_reason(bench, live.reason(), rel)
        path.unlink()
        path.write_bytes(original)
        assert live.reason() is None


def test_a_pycache_folder_added_later_does_not_count(bench: Bench) -> None:
    with bench.live() as live:
        cache = bench.path("devenv/j4/__pycache__")
        cache.mkdir(exist_ok=True)
        (cache / "lib.cpython-314.pyc").write_bytes(b"\x00\x01")
        (cache / "stray.py").write_text("print('in a cache folder')\n")
        assert live.reason() is None
    assert len(bench.calls()) == 1


def test_files_outside_the_runner_may_change_after_the_import(bench: Bench) -> None:
    with bench.live() as live:
        bench.path("notes.txt").write_text("changed later\n")
        (bench.root / "stray.txt").write_text("untracked\n")
        (bench.root / "frontend" / "e2e" / "chart.mjs").write_text("// not the dashboard's\n")
        assert live.reason() is None


def test_runner_changed_says_so_where_the_commit_is_gone_and_does_not_raise(bench: Bench) -> None:
    with bench.live() as live:
        shutil.rmtree(bench.path(".git"))
        reason = live.reason()
        assert isinstance(reason, str)
        assert bench.commit[:8] in reason
        assert MSG_NO_COMMIT_HELD in reason
        assert not reason.startswith("J4 refused")
        assert "\n" not in reason.strip()
    assert len(bench.calls()) == 1


def test_runner_changed_gives_the_reason_the_refusal_at_import_would(bench: Bench) -> None:
    """The same words: a file that differs is worded alike at the import and later."""
    rel = "frontend/e2e/checks.mjs"
    with bench.live() as live:
        edit_by_one_byte(bench.path(rel))
        later = live.reason()
    assert later is not None
    imported = bench.run()  # the same change, seen by the import
    assert imported.proc.stderr.strip() == f"J4 refused: {later}"


def test_runner_changed_never_asks_the_host_even_where_the_host_would_now_refuse(
    bench: Bench,
) -> None:
    with bench.live() as live:
        bench.serve(mode="fail")
        bench.serve_record("SOURCE=local\nCOMMIT={A}\n")
        assert live.reason() is None  # the host is not asked: the import read it once
        assert len(bench.calls()) == 1


# --- modules imported after lib: compared as they are read ---------------------------------------

OPTIONS = "devenv/j4/options.py"
OPTIONS_VALUE = "VT_OFF_HOLD_S"  # 120.0 in the real file
LATE_MODULES = ["run", "base", "setup_instance", "tank", "restart", "cutoff"]


def side_effect(marker: Path) -> bytes:
    return f"\nopen({str(marker)!r}, 'w').write('ran')\n".encode()


def skip_if_missing_package(answer: dict[str, Any]) -> None:
    if answer.get("raised") == "ModuleNotFoundError":
        pytest.skip(f"the copy cannot satisfy a package this module needs: {answer['message']}")


def test_an_unchanged_runner_module_imported_after_lib_loads_with_the_files_values(
    bench: Bench,
) -> None:
    with bench.live() as live:
        answer = live.loaded("options", OPTIONS_VALUE)
        assert answer["attrs"][OPTIONS_VALUE] == "120.0"
        assert live.reason() is None
    assert len(bench.calls()) == 1


def test_a_module_outside_the_runner_folder_loads_by_pythons_own_loader(
    bench: Bench, tmp_path: Path
) -> None:
    """The standard library, and a folder added to ``sys.path`` in the process (bytes no commit
    holds): neither is the runner's."""
    extra = tmp_path / "extra"
    extra.mkdir()
    (extra / "extra_mod.py").write_text("VALUE = 7\n")
    with bench.live() as live:
        std = live.loaded("colorsys", "ONE_THIRD")
        assert std["loader"] == "SourceFileLoader"
        assert std["attrs"]["ONE_THIRD"].startswith("0.3333")
        mine = live.loaded("extra_mod", "VALUE", path=str(extra))
        assert mine["loader"] == "SourceFileLoader"
        assert mine["attrs"]["VALUE"] == "7"
        assert live.reason() is None


@pytest.mark.parametrize("how", ["appended", "flipped"])
@pytest.mark.parametrize("name", ["options", "walk", "vt_cycle"])
def test_a_runner_module_changed_after_the_import_of_lib_is_refused_and_does_not_run(
    bench: Bench, tmp_path: Path, name: str, how: str
) -> None:
    rel = f"devenv/j4/{name}.py"
    path = bench.path(rel)
    original = path.read_bytes()
    marker = tmp_path / "ran.txt"
    with bench.live() as live:
        if how == "appended":
            path.write_bytes(original + side_effect(marker))
        else:
            data = bytearray(original)
            data[len(data) // 2] ^= 0x01
            path.write_bytes(bytes(data))
        live.refused_import(name, rel)
        assert not marker.exists()
        assert "reason" in live.ask()  # the process goes on
        live.refused_import(name, rel)  # and refuses again: nothing half-loaded is kept
        path.write_bytes(original)
        assert live.ask() == {"reason": None}
        live.loaded(name)
        assert not marker.exists()


def test_a_file_added_to_the_runner_folder_after_the_import_cannot_be_imported(
    bench: Bench, tmp_path: Path
) -> None:
    rel = "devenv/j4/added_mod.py"
    marker = tmp_path / "ran.txt"
    with bench.live() as live:
        bench.path(rel).write_bytes(b"VALUE = 1" + side_effect(marker))
        live.refused_import("added_mod", rel)
        assert not marker.exists()
        assert "reason" in live.ask()
        bench.path(rel).unlink()
        assert live.ask() == {"reason": None}
        live.loaded("options")


def test_a_module_replaced_by_a_link_to_other_bytes_cannot_be_imported(
    bench: Bench, tmp_path: Path
) -> None:
    marker = tmp_path / "ran.txt"
    other = tmp_path / "other-options.py"
    other.write_bytes(bench.path(OPTIONS).read_bytes() + side_effect(marker))
    original = bench.path(OPTIONS).read_bytes()
    with bench.live() as live:
        bench.path(OPTIONS).unlink()
        bench.path(OPTIONS).symlink_to(other)
        live.refused_import("options", OPTIONS)
        assert not marker.exists()
        bench.path(OPTIONS).unlink()
        bench.path(OPTIONS).write_bytes(original)
        assert live.ask() == {"reason": None}
        live.loaded("options")
        assert not marker.exists()


def stale_pyc(bench: Bench, name: str, old: bytes, new: bytes) -> Path:
    """A cached file of ``new`` bytes (same size) whose header carries the source's time and
    size, with the source put back as ``old`` and its time as it was: Python's own loader takes
    the cache, whatever the bytes."""
    source = bench.path(f"devenv/j4/{name}.py")
    original = source.read_bytes()
    assert old in original
    changed = original.replace(old, new)
    assert len(changed) == len(original)
    source.write_bytes(changed)
    cached = source.parent / "__pycache__" / f"{name}.{sys.implementation.cache_tag}.pyc"
    py_compile.compile(
        str(source),
        cfile=str(cached),
        doraise=True,
        invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP,
    )
    seen = source.stat()
    source.write_bytes(original)
    os.utime(source, ns=(seen.st_atime_ns, seen.st_mtime_ns))
    return cached


def test_a_stale_cached_file_is_not_used_by_a_module_loaded_after_lib(bench: Bench) -> None:
    cached = stale_pyc(bench, "options", b"120.0", b"121.0")
    # Proof that Python's own loader would run the cache: a plain process, no lib.
    plain = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; sys.path.insert(0, sys.argv[1]); import options;"
            " print(options.VT_OFF_HOLD_S)",
            str(bench.path("devenv/j4")),
        ],
        capture_output=True,
        text=True,
        env=bench.environ(),
        cwd=bench.base,
        stdin=subprocess.DEVNULL,
    )
    assert plain.stdout.strip() == "121.0", (plain.stdout, plain.stderr)
    before = cached.read_bytes()
    with bench.live() as live:
        answer = live.loaded("options", OPTIONS_VALUE)
        assert answer["attrs"][OPTIONS_VALUE] == "120.0"  # the file's, not the cache's
    assert cached.read_bytes() == before  # and the cache is left alone, not rewritten


@pytest.mark.parametrize("name", ["options", "walk"])
def test_no_cached_file_is_written_for_a_module_loaded_after_lib(bench: Bench, name: str) -> None:
    """Also where Python is not told to write none: the caches of the runner's modules are not
    written."""
    with bench.live(env={"PYTHONDONTWRITEBYTECODE": None}) as live:
        answer = live.loaded(name)
        assert answer["dont_write_bytecode"] == 0  # Python would have written one
        assert live.reason() is None
    folder = bench.path("devenv/j4/__pycache__")
    assert not list(folder.glob(f"{name}.*")) if folder.exists() else True


@pytest.mark.parametrize("name", LATE_MODULES)
def test_a_late_import_of_the_runners_own_module_loads_where_nothing_changed(
    bench: Bench, name: str
) -> None:
    with bench.live() as live:
        answer = live.load(name)
        skip_if_missing_package(answer)
        assert "raised" not in answer, answer


@pytest.mark.parametrize("name", LATE_MODULES)
def test_a_late_import_of_a_module_changed_since_lib_is_refused(bench: Bench, name: str) -> None:
    rel = f"devenv/j4/{name}.py"
    with bench.live() as live:
        bench.path(rel).write_bytes(bench.path(rel).read_bytes() + b"\n# edited later\n")
        live.refused_import(name, rel)


@pytest.mark.parametrize(
    ("name", "changed"),
    [
        ("run", "options"),
        ("cutoff", "options"),
        ("base", "walk"),
        ("tank", "upgrade_stores"),
        ("restart", "history_copy"),
    ],
)
def test_a_module_a_late_import_pulls_in_is_compared_too(
    bench: Bench, name: str, changed: str
) -> None:
    rel = f"devenv/j4/{changed}.py"
    with bench.live() as live:
        bench.path(rel).write_bytes(bench.path(rel).read_bytes() + b"\n# edited later\n")
        answer = live.load(name)
        skip_if_missing_package(answer)
        assert answer.get("raised") == "ImportError", answer
        assert "the runner's files changed since this run began" in answer["message"]
        assert rel in answer["message"]


def test_the_imports_inside_run_are_refused_once_their_files_changed(bench: Bench) -> None:
    """``run`` loaded as J4 loads it; then the modules its functions import on demand
    (``setup_instance`` and ``cutoff``) are changed: importing them is refused, by name."""
    with bench.live() as live:
        live.loaded("run")
        for name in ("setup_instance", "cutoff"):
            rel = f"devenv/j4/{name}.py"
            bench.path(rel).write_bytes(bench.path(rel).read_bytes() + b"\n# edited later\n")
            live.refused_import(name, rel)


# --- PYTHONPYCACHEPREFIX ------------------------------------------------------------------------


@pytest.mark.parametrize("value", ["a-folder", ""])
@pytest.mark.parametrize("what", ["lib", "run"])
def test_a_cache_prefix_is_refused_before_anything_is_read(
    bench: Bench, value: str, what: str
) -> None:
    break_local_env(bench, "absent")
    out = bench.run(what, env={"PYTHONPYCACHEPREFIX": value})
    assert_refused(out, calls=0, all_of=("PYTHONPYCACHEPREFIX is set",))


def test_a_cache_prefix_alone_is_refused_with_the_settings_in_place(bench: Bench) -> None:
    out = bench.run(env={"PYTHONPYCACHEPREFIX": "x"})
    assert_refused(out, calls=0, all_of=("PYTHONPYCACHEPREFIX is set",))


@pytest.mark.parametrize("other", ["PYTHONPATH", "NODE_OPTIONS"])
def test_the_other_two_variables_come_before_the_cache_prefix(bench: Bench, other: str) -> None:
    break_local_env(bench, "absent")
    out = bench.run(env={other: "x", "PYTHONPYCACHEPREFIX": "y"})
    assert_refused(out, calls=0, all_of=(f"{other} is set",), none_of=("PYTHONPYCACHEPREFIX",))


def test_the_cache_prefix_comes_before_a_linked_lib(bench: Bench) -> None:
    other = second_copy(bench)
    link_lib_to(bench, other.path("devenv/j4/lib.py"))
    out = bench.run(env={"PYTHONPYCACHEPREFIX": "y"})
    assert_refused(out, calls=0, all_of=("PYTHONPYCACHEPREFIX is set",), none_of=("link",))


# --- the host's user: what the file's reading means ----------------------------------------------


def test_a_quoted_user_is_refused_and_the_line_says_how_the_file_is_read(bench: Bench) -> None:
    bench.write_env(TEST_HA_SSH_USER='"deploy"')
    out = bench.run()
    assert_refused(out, calls=0, all_of=(MSG_NO_USER, "plain KEY=value lines"))
    bench.write_env(TEST_HA_SSH_USER="'deploy'")
    assert_refused(bench.run(), calls=0, all_of=(MSG_NO_USER, "plain KEY=value lines"))


@pytest.mark.parametrize("user", BAD_USERS)
def test_every_refused_user_gets_the_hint_on_the_files_form(bench: Bench, user: str | None) -> None:
    bench.write_env(TEST_HA_SSH_USER=user)
    out = bench.run()
    assert_refused(out, calls=0, all_of=(MSG_NO_USER, "plain KEY=value lines"))


# --- git: nothing of the caller's, no lazy fetch -------------------------------------------------

EXPECTED_GIT_ENV = {
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_NO_REPLACE_OBJECTS": "1",
    "GIT_OPTIONAL_LOCKS": "0",
    "GIT_NO_LAZY_FETCH": "1",
    "HOME": "/nonexistent",
    "LC_ALL": "C",
}


def logging_git(bench: Bench) -> None:
    """A ``git`` first on ``PATH`` that notes its arguments and the variables it was given, then
    runs the real one."""
    real = shutil.which("git")
    assert real is not None
    script = bench.bin / "git"
    script.write_text(
        "#!/bin/sh\n"
        f'here="{bench.bin}"\n'
        '{ echo "GIT $*"; env | grep -E "^(GIT_|HOME=|LC_ALL=)" | sort; echo END; }'
        ' >> "$here/git-log"\n'
        f'exec {real} "$@"\n'
    )
    script.chmod(0o755)


def git_environments(bench: Bench) -> list[tuple[str, dict[str, str]]]:
    log = bench.bin / "git-log"
    found: list[tuple[str, dict[str, str]]] = []
    if not log.exists():
        return found
    for block in log.read_text().split("END\n"):
        lines = block.splitlines()
        if not lines:
            continue
        assert lines[0].startswith("GIT "), lines
        env = dict(line.split("=", 1) for line in lines[1:])
        found.append((lines[0], env))
    return found


def test_every_git_call_of_the_check_has_exactly_this_environment(bench: Bench) -> None:
    logging_git(bench)
    out = bench.run(
        env={
            "GIT_DIR": str(bench.base / "no-such-folder"),
            "GIT_OBJECT_DIRECTORY": str(bench.base / "nowhere"),
            "GIT_LAZY_FETCH_SOMETHING": "1",
        }
    )
    assert_loaded(out, bench)
    calls = git_environments(bench)
    assert len(calls) >= 3, calls
    assert {c.split()[3] for c, _ in calls} >= {"cat-file", "ls-tree", "hash-object"}
    for call, env in calls:
        assert env == EXPECTED_GIT_ENV, (call, env)


def test_runner_changed_runs_git_with_the_same_environment(bench: Bench) -> None:
    logging_git(bench)
    with bench.live() as live:
        before = len(git_environments(bench))
        edit_by_one_byte(bench.path("devenv/j4/vt_cycle.py"))
        assert isinstance(live.reason(), str)
    later = git_environments(bench)[before:]
    assert later, "runner_changed asked git nothing"
    for call, env in later:
        assert env == EXPECTED_GIT_ENV, (call, env)


# --- R5: lib's list of the dashboard's files is the imports' -------------------------------------

RELATIVE = re.compile(r"""["'](\.{1,2}/[^"']*\.mjs)["']""")
STATIC_IMPORT = re.compile(
    r"""(?:^|[;\s}])import\s*(?:[\w*${}\s,]+?\s*from\s*)?["']([^"']+)["']""", re.M
)
EXPORT_FROM = re.compile(
    r"""\bexport\s*(?:\*|\{[^}]*\})\s*(?:as\s+\w+\s*)?from\s*["']([^"']+)["']"""
)
DYNAMIC_LITERAL = re.compile(r"""\bimport\(\s*["']([^"']+)["']\s*\)""")
DYNAMIC_ANY = re.compile(r"""\bimport\(""")


def strip_comments(source: str) -> str:
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", source)


def relative_modules(path: Path) -> set[Path]:
    """The files a module reaches by a relative path: its imports and the relative ``.mjs``
    paths it spells out; ``node:`` modules and bare package names are not files."""
    text = strip_comments(path.read_text())
    names = set(STATIC_IMPORT.findall(text) + EXPORT_FROM.findall(text))
    names |= set(DYNAMIC_LITERAL.findall(text))
    names |= set(RELATIVE.findall(text))
    found: set[Path] = set()
    for name in names:
        if not name.startswith(("./", "../")):
            continue
        target = (path.parent / name).resolve()
        assert target.is_file(), f"{path.relative_to(REPO)} imports {name}: no such file"
        found.add(target)
    return found


def reached_from(start: Path) -> set[Path]:
    seen: set[Path] = set()
    todo = [start.resolve()]
    while todo:
        current = todo.pop()
        if current in seen:
            continue
        seen.add(current)
        todo.extend(relative_modules(current))
    seen.discard(start.resolve())
    return seen


def test_the_browser_files_are_the_modules_the_dashboard_scenario_reaches() -> None:
    reached = reached_from(J4 / "vt_dashboard.mjs")
    outside = {p.relative_to(REPO).as_posix() for p in reached if J4 not in p.parents}
    # the reading found something (a pattern that matched nothing would pass an empty list)
    assert {"frontend/e2e/browser.mjs", "frontend/e2e/checks.mjs", "frontend/e2e/server.mjs"} <= (
        outside
    )
    assert set(read_browser_files()) == outside


def test_a_module_the_dashboard_reaches_holds_no_import_the_guard_cannot_follow() -> None:
    """An import whose name is built at run time would hide a file from the list above."""
    for module in reached_from(J4 / "vt_dashboard.mjs") | {(J4 / "vt_dashboard.mjs").resolve()}:
        text = strip_comments(module.read_text())
        literal = len(DYNAMIC_LITERAL.findall(text))
        every = len(DYNAMIC_ANY.findall(text))
        if module.name == "vt_dashboard.mjs":
            # the one dynamic import: the browser module, by the path its constant holds
            assert every - literal == 1, module
            assert "../../frontend/e2e/browser.mjs" in text
        else:
            assert every == literal, f"{module.relative_to(REPO)} imports by a computed name"


def test_the_browser_files_are_a_tuple_of_distinct_repository_paths() -> None:
    files = read_browser_files()
    assert isinstance(files, tuple)
    assert len(files) == len(set(files)) > 0
    for rel in files:
        assert isinstance(rel, str)
        assert not rel.startswith(("/", "devenv/j4/"))
        assert ".." not in rel.split("/")
        assert (REPO / rel).is_file(), rel


def test_lib_exposes_the_browser_files_it_checks(bench: Bench) -> None:
    out = bench.run()
    assert_loaded(out, bench)
    assert tuple(out.data["browser"]) == read_browser_files()
    assert set(BROWSER_FILES) <= set(out.data["browser"])


def test_every_runner_file_of_the_dashboard_is_checked_in_the_bench_too(bench: Bench) -> None:
    """The bench's commit holds every file the real list names: one the bench lacks would be a
    refusal of the right checkout."""
    for rel in read_browser_files():
        assert bench.git("ls-tree", bench.commit, "--", rel).endswith(rel)


# --- no test here reaches a host -----------------------------------------------------------------


def test_the_only_host_is_the_stand_ins_and_it_is_a_reserved_name(bench: Bench) -> None:
    out = bench.run()
    assert_loaded(out, bench)
    assert HOST.endswith(".invalid")
    assert {call[-2] for call in out.calls} == {f"{USER}@{HOST}"}
    this_file = Path(__file__).read_text()
    # no address of a real instance is written in this file
    assert re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", this_file) == []
