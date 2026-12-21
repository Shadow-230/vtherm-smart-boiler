"""The J4 runner refuses to run on code that is not the code deployed (W39, Q3 (b)).

``devenv/j4/lib.py`` reads the instance's ``deployed.txt`` over ssh when it is imported, before
anything connects to Home Assistant, and ends the process (``SystemExit`` with one line) unless the
record is a GitHub one whose commit is in the checkout's git objects and every runner file — all of
``devenv/j4/`` and the three ``frontend/e2e/`` modules the dashboard scenario loads — is the
commit's own file, byte for byte (``docs/en/development/plans/plan-deploy-from-github.md``, "The
runner" and R1 to R5).

Each test copies a small git repository (a commit holding a copy of the real runner files, a made-up
``devenv/local.env`` and an empty ``devenv/ssh/``) and imports ``lib`` (or ``run``) there in a
subprocess with a clean environment. A stand-in ``ssh`` first on ``PATH`` is the only "host": it
answers the record the test gives it, logs every call, and can fail, print nothing or sleep. The
subprocess also cannot open a socket. Nothing here reaches a network or a real instance.
"""

from __future__ import annotations

import ast
import json
import os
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
    def run(
        self,
        what: str = "lib",
        *,
        env: Mapping[str, str | None] | None = None,
        instance: str = "1",
        path: str | None = None,
        timeout: int = 90,
    ) -> Outcome:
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
        return Outcome(proc, self.calls(), time.monotonic() - start)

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


@pytest.fixture
def bench(tmp_path: Path, template: tuple[Path, Facts]) -> Bench:
    source, facts = template
    root = tmp_path / "checkout"
    shutil.copytree(source, root, symlinks=True)
    return Bench(tmp_path, root, facts)


# --- what a test asserts -----------------------------------------------------------------------


def assert_one_read(out: Outcome, bench: Bench, directory: str = DIR_ONE) -> None:
    """One ssh call, to the stand-in's host, with lib.ssh()'s options, naming the directory."""
    assert len(out.calls) == 1, out.calls
    args = out.calls[0]
    assert args[-2] == f"{USER}@{HOST}"
    assert args[0:2] == ["-F", "/dev/null"]
    options = {args[i + 1] for i, a in enumerate(args) if a == "-o"}
    root = bench.root.resolve()
    assert {
        "IdentitiesOnly=yes",
        "BatchMode=yes",
        "ControlMaster=no",
        "ControlPath=none",
        "StrictHostKeyChecking=yes",
        "GlobalKnownHostsFile=/dev/null",
        f"UserKnownHostsFile={root}/devenv/ssh/known_hosts",
    } <= options
    assert args[args.index("-i") + 1] == f"{root}/devenv/ssh/id_ed25519"
    tokens = shlex.split(args[-1])
    assert "deployed.txt" in args[-1]
    assert directory in tokens or f"{directory}/deployed.txt" in tokens, args[-1]


def assert_loaded(
    out: Outcome,
    bench: Bench,
    *,
    what: str = "lib",
    commit: str | None = None,
    directory: str = DIR_ONE,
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
    assert_one_read(out, bench, directory)


def assert_refused(
    out: Outcome,
    *,
    calls: int,
    all_of: tuple[str, ...] = (),
    any_of: tuple[str, ...] = (),
    none_of: tuple[str, ...] = (),
) -> None:
    """The process ended with status 1 and one line, printed nothing, and asked ssh only what
    the order of the checks allows."""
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
    assert all(call[-2] == f"{USER}@{HOST}" for call in out.calls)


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
    assert_refused(out, calls=0, all_of=(variable,))


def test_both_variables_name_the_first_checked_and_leave_ssh_alone(bench: Bench) -> None:
    bench.write_env(TEST_HA_DIR=None)
    out = bench.run(env={"PYTHONPATH": "x", "NODE_OPTIONS": "--no-warnings"})
    assert_refused(out, calls=0, any_of=("PYTHONPATH", "NODE_OPTIONS"))


def test_the_variables_come_before_the_directory(bench: Bench) -> None:
    bench.write_env(TEST_HA_DIR="")
    out = bench.run(env={"PYTHONPATH": "x"})
    assert_refused(out, calls=0, all_of=("PYTHONPATH",), none_of=("TEST_HA_DIR",))


@pytest.mark.parametrize("value", ["", None], ids=["empty", "absent"])
def test_an_instance_without_a_directory_is_refused_before_ssh(
    bench: Bench, value: str | None
) -> None:
    bench.write_env(TEST_HA_DIR=value)
    out = bench.run()
    assert_refused(out, calls=0, all_of=("TEST_HA_DIR",))


def test_the_first_instances_directory_does_not_stand_in_for_the_seconds(bench: Bench) -> None:
    bench.write_env(TEST_HA_DIR_2=None)
    out = bench.run(instance="2")
    assert_refused(out, calls=0, all_of=("TEST_HA_DIR",))


def test_the_directory_comes_before_the_record(bench: Bench) -> None:
    bench.write_env(TEST_HA_DIR="")
    bench.serve("garbage\n")
    out = bench.run()
    assert_refused(out, calls=0, all_of=("TEST_HA_DIR",))


# --- the read of the record ---------------------------------------------------------------------


def test_the_record_is_one_ssh_call_that_reads_the_directorys_file(bench: Bench) -> None:
    out = bench.run()
    assert_one_read(out, bench)
    assert "deployed.txt" in out.calls[0][-1]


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


def test_a_directory_without_the_file_is_refused(bench: Bench) -> None:
    bench.serve_from_a_directory(bench.base / "remote-dirs" / "empty", None)
    out = bench.run()
    assert_refused(out, calls=1, any_of=("deployed.txt", "deploy_test.sh"))


def test_a_directory_that_does_not_exist_is_refused(bench: Bench) -> None:
    bench.serve(mode="shell")
    bench.write_env(TEST_HA_DIR=str(bench.base / "no-such-directory"))
    out = bench.run()
    assert_refused(out, calls=1, any_of=("deployed.txt", "deploy_test.sh"))


def test_a_file_that_is_a_directory_is_refused(bench: Bench) -> None:
    folder = bench.base / "remote-dirs" / "tricky"
    (folder / "deployed.txt").mkdir(parents=True)
    bench.serve(mode="shell")
    bench.write_env(TEST_HA_DIR=str(folder))
    out = bench.run()
    assert_refused(out, calls=1, any_of=("deployed.txt", "deploy_test.sh"))


def test_ssh_that_fails_is_refused_with_one_call(bench: Bench) -> None:
    bench.serve(mode="fail")
    out = bench.run()
    assert_refused(out, calls=1, any_of=("deployed.txt", "ssh"))


def test_ssh_that_fails_after_printing_a_good_record_is_refused(bench: Bench) -> None:
    """A non-zero exit is no read, whatever came out before it."""
    bench.serve(mode="partial")
    out = bench.run()
    assert_refused(out, calls=1, any_of=("deployed.txt", "ssh"))


def test_ssh_that_prints_nothing_is_refused(bench: Bench) -> None:
    bench.serve(mode="silent")
    out = bench.run()
    assert_refused(out, calls=1, any_of=("deployed.txt", "deploy_test.sh"))


def test_an_ssh_that_takes_too_long_is_refused_at_the_limit(bench: Bench) -> None:
    bench.serve(mode="sleep", sleep=25)
    out = bench.run(env={"J4_RECORD_TIMEOUT_S": "1"})
    assert_refused(out, calls=1, any_of=("time", "deployed.txt"))
    assert out.seconds < 20, out.seconds


def test_a_missing_ssh_is_refused(bench: Bench, tmp_path: Path) -> None:
    only_git = tmp_path / "only-git"
    only_git.mkdir()
    (only_git / "git").symlink_to(shutil.which("git") or "git")
    out = bench.run(path=str(only_git))
    assert_refused(out, calls=0, any_of=("ssh", "deployed.txt"))


def test_a_missing_git_is_refused_after_the_one_read(bench: Bench) -> None:
    out = bench.run(path=str(bench.bin))
    assert_refused(out, calls=1, any_of=("git", bench.commit[:8]))


# --- the record's form ---------------------------------------------------------------------------

# (id, record, words one of which the message holds). A record that is not a GitHub one says to
# deploy again with scripts/deploy_test.sh.
NOT_GITHUB = ("deploy_test.sh",)
BAD_RECORDS = [
    pytest.param("", (*NOT_GITHUB, "deployed.txt"), id="empty"),
    pytest.param("\n\n   \n", (*NOT_GITHUB, "deployed.txt"), id="blank"),
    pytest.param("not a record at all\n", (*NOT_GITHUB, "deployed.txt"), id="garbage"),
    pytest.param('{{"SOURCE": "github", "COMMIT": "{A}"}}\n', NOT_GITHUB, id="json"),
    pytest.param(
        "DEPLOYED_AT=2026-12-20T10:00:00Z\nCOMMIT={A}\nTREE={tree}\nCHANGES=0\n",
        NOT_GITHUB,
        id="earlier-shape-without-source",
    ),
    pytest.param("SOURCE=github\nTREE={tree}\n", ("COMMIT",), id="no-commit"),
    pytest.param("COMMIT={A}\n", NOT_GITHUB, id="no-source"),
    pytest.param("SOURCE=local\nCOMMIT={A}\n", NOT_GITHUB, id="source-local"),
    pytest.param("SOURCE=own\nCOMMIT={A}\n", NOT_GITHUB, id="source-own"),
    pytest.param("SOURCE=GitHub\nCOMMIT={A}\n", NOT_GITHUB, id="source-capitalised"),
    pytest.param("SOURCE=GITHUB\nCOMMIT={A}\n", NOT_GITHUB, id="source-upper"),
    pytest.param("SOURCE=\nCOMMIT={A}\n", NOT_GITHUB, id="source-empty"),
    pytest.param("SOURCE=github.com\nCOMMIT={A}\n", NOT_GITHUB, id="source-a-host"),
    pytest.param("SOURCE=githubx\nCOMMIT={A}\n", NOT_GITHUB, id="source-longer"),
    pytest.param("SOURCE=github \nCOMMIT={A}\n", (*NOT_GITHUB, "SOURCE"), id="source-trailing"),
    pytest.param(" SOURCE=github\nCOMMIT={A}\n", (*NOT_GITHUB, "SOURCE"), id="source-leading"),
    pytest.param("source=github\nCOMMIT={A}\n", NOT_GITHUB, id="source-key-lower"),
    pytest.param("SOURCE = github\nCOMMIT={A}\n", NOT_GITHUB, id="source-spaced"),
    pytest.param("SOURCE:github\nCOMMIT={A}\n", NOT_GITHUB, id="source-colon"),
    pytest.param(
        "SOURCE=github\nSOURCE=github\nCOMMIT={A}\n", (*NOT_GITHUB, "SOURCE"), id="source-twice"
    ),
    pytest.param(
        "SOURCE=github\nSOURCE=local\nCOMMIT={A}\n",
        (*NOT_GITHUB, "SOURCE"),
        id="source-two-values",
    ),
    pytest.param(
        "SOURCE=local\nSOURCE=github\nCOMMIT={A}\n",
        (*NOT_GITHUB, "SOURCE"),
        id="source-two-reversed",
    ),
    pytest.param("SOURCE=github\nCOMMIT=unknown\n", ("COMMIT",), id="github-and-unknown"),
    pytest.param("SOURCE=github\nCOMMIT=\n", ("COMMIT",), id="commit-empty"),
    pytest.param("SOURCE={A}\nCOMMIT=github\n", ("COMMIT", "SOURCE", *NOT_GITHUB), id="swapped"),
    pytest.param("SOURCE=github\nCOMMIT={A7}\n", ("COMMIT",), id="commit-7-digits"),
    pytest.param("SOURCE=github\nCOMMIT={A39}\n", ("COMMIT",), id="commit-39-digits"),
    pytest.param("SOURCE=github\nCOMMIT={A41}\n", ("COMMIT",), id="commit-41-digits"),
    pytest.param("SOURCE=github\nCOMMIT={A64}\n", ("COMMIT",), id="commit-64-digits"),
    pytest.param(
        "SOURCE=github\nCOMMIT=ABCDEF0123456789ABCDEF0123456789ABCDEF01\n",
        ("COMMIT",),
        id="commit-capitals",
    ),
    pytest.param("SOURCE=github\nCOMMIT=" + "g" * 40 + "\n", ("COMMIT",), id="commit-not-hex"),
    pytest.param("SOURCE=github\nCOMMIT=0x{A39}\n", ("COMMIT",), id="commit-0x-prefix"),
    pytest.param("SOURCE=github\nCOMMIT={A} \n", ("COMMIT",), id="commit-trailing-space"),
    pytest.param("SOURCE=github\n COMMIT={A}\n", ("COMMIT",), id="commit-leading-space"),
    pytest.param("SOURCE=github\nCOMMIT= {A}\n", ("COMMIT",), id="commit-space-after-equals"),
    pytest.param("SOURCE=github\nCOMMIT = {A}\n", ("COMMIT",), id="commit-spaced"),
    pytest.param("SOURCE=github\ncommit={A}\n", ("COMMIT",), id="commit-key-lower"),
    pytest.param("SOURCE=github\nCOMMIT:{A}\n", ("COMMIT",), id="commit-colon"),
    pytest.param("SOURCE=github\nCOMMIT={A} # note\n", ("COMMIT",), id="commit-with-comment"),
    pytest.param("SOURCE=github\nCOMMIT={A}^\n", ("COMMIT",), id="commit-caret"),
    pytest.param("SOURCE=github\nCOMMIT=main\n", ("COMMIT",), id="commit-branch-name"),
    pytest.param("SOURCE=github\nCOMMIT=qas\n", ("COMMIT",), id="commit-another-branch-name"),
    pytest.param("SOURCE=github\nCOMMIT=HEAD\n", ("COMMIT",), id="commit-head"),
    pytest.param("SOURCE=github\nCOMMIT=refs/heads/main\n", ("COMMIT",), id="commit-ref"),
    pytest.param("SOURCE=github\nCOMMIT=bench-tag\n", ("COMMIT",), id="commit-tag-name"),
    pytest.param("SOURCE=github\nCOMMIT={A}\nCOMMIT={A}\n", ("COMMIT",), id="commit-twice"),
    pytest.param("SOURCE=github\nCOMMIT={A}\nCOMMIT={X}\n", ("COMMIT",), id="commit-two-values"),
    pytest.param("SOURCE=github\nCOMMIT={X}\nCOMMIT={A}\n", ("COMMIT",), id="commit-two-reversed"),
    pytest.param(
        "SOURCE=github\nCOMMIT={A}\nCOMMIT=unknown\n", ("COMMIT",), id="commit-and-unknown"
    ),
]


@pytest.mark.parametrize(("record", "words"), BAD_RECORDS)
def test_a_record_that_will_not_do_is_refused_after_one_read(
    bench: Bench, record: str, words: tuple[str, ...]
) -> None:
    bench.serve_record(record)
    out = bench.run()
    assert_refused(out, calls=1, any_of=words)


@pytest.mark.parametrize("what", ["lib", "run"])
def test_a_record_with_windows_line_ends_is_refused(bench: Bench, what: str) -> None:
    """Not exactly 40 lowercase digits, nor exactly the word: the record is the script's own, a
    Linux file."""
    bench.serve_record(GOOD.replace("\n", "\r\n"))
    out = bench.run(what)
    assert_refused(out, calls=1, any_of=("COMMIT", "SOURCE", "deploy_test.sh"))


def test_a_record_that_is_not_text_is_refused_not_a_crash(bench: Bench) -> None:
    bench.serve(bytes(range(128, 256)) * 3)
    out = bench.run()
    assert_refused(out, calls=1, any_of=("deployed.txt", "deploy_test.sh", "COMMIT"))


def test_a_record_with_a_nul_byte_in_its_commit_is_refused(bench: Bench) -> None:
    bench.serve(f"SOURCE=github\nCOMMIT={bench.commit}\x00\n".encode())
    out = bench.run()
    assert_refused(out, calls=1, any_of=("COMMIT",))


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
    data[len(data) // 2] ^= 0x01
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
