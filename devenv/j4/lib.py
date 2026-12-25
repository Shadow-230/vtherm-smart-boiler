"""A small async client for one test Home Assistant instance, for J4 (docs/en/development/plans/plan-0.2.md).

Everything about where it goes comes from devenv/local.env (git-ignored): the instance is
HA_INSTANCE (1 to 8, default 1), its directory TEST_HA_DIR[_N], its URL TEST_HA_URL[_N] — refused
unless it is TEST_HA_HOST on
port 8122 + N — and its token TEST_HA_TOKEN[_N], or TEST_HA_TOKEN where the instances share the
first one's login (docs/en/testing/test-environment.md, section 6). It connects to nothing else.

J4 runs only on code from GitHub, never on a local copy (the owner, 2026-12-20;
docs/en/development/plans/plan-w39-deploy-from-github.md, W39). So this module, when it is imported
and before anything connects to Home Assistant, reads the record the deploy left beside the
instance (deployed.txt) and ends the process with one line unless the record names a commit
deployed from GitHub, this checkout holds that commit, and every file of the runner — all of
devenv/j4/ and the three frontend/e2e/ modules the dashboard scenario loads — is that commit's
file, byte for byte. DEPLOYED_COMMIT is that commit; each result names it. That check sees the
files of that moment. What is read later is compared as it is read: a runner module Python
imports after this one (some are imported inside functions, minutes into a run) is compiled from
its file only where the bytes are still that commit's, never from a cached .pyc; and code that
hands a runner file to another program (the dashboard scenario's browser script) asks
runner_changed() just before.
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.machinery
import json
import os
import pathlib
import re
import shlex
import stat
import subprocess
import sys
import time
import types
from typing import NoReturn
from urllib.parse import urlsplit

import aiohttp

_REFUSED = "J4 refused: "
_RUNNER_FOLDER = "devenv/j4"


def _refuse(why: str) -> NoReturn:
    """End the process with one line; nothing has connected to Home Assistant yet."""
    line = "".join(c if c.isprintable() else "?" for c in why)
    raise SystemExit(f"{_REFUSED}{line}")


def _own_files_only() -> None:
    """Refuse what would put other code before the runner's files, or other files in their
    place. It comes before anything is read, devenv/local.env included: ROOT follows a link."""
    for name in ("PYTHONPATH", "NODE_OPTIONS"):
        if name in os.environ:
            _refuse(
                f"{name} is set: it puts other code before the runner's files, which must be"
                " the deployed commit's. Unset it"
            )
    if "PYTHONPYCACHEPREFIX" in os.environ:
        _refuse(
            "PYTHONPYCACHEPREFIX is set: Python would run cached code from another folder in"
            " place of the runner's files, which must be the deployed commit's. Unset it"
        )
    if pathlib.Path(__file__).is_symlink():
        # The files compared would be another checkout's, not the scripts' that run beside the
        # link.
        _refuse(
            f"{_RUNNER_FOLDER}/lib.py is a link here: the runner's files must lie in the"
            " checkout they are compared in. Stand on the deployed commit in a plain checkout"
        )


_own_files_only()
ROOT = pathlib.Path(__file__).resolve().parents[2]
ENV = ROOT / "devenv/local.env"
CFG = dict(
    line.split("=", 1)
    for line in ENV.read_text().splitlines()
    if "=" in line and not line.startswith("#")
)
N = os.environ.get("HA_INSTANCE", "1")
SFX = "" if N == "1" else "_" + N
URL = CFG["TEST_HA_URL" + SFX].rstrip("/")
TOKEN = CFG.get("TEST_HA_TOKEN" + SFX) or CFG["TEST_HA_TOKEN"]
_parts = urlsplit(URL)
if (_parts.scheme, _parts.hostname, _parts.port) != ("http", CFG["TEST_HA_HOST"], 8122 + int(N)):
    raise SystemExit(f"{URL} is not test instance {N} on TEST_HA_HOST: refused")
CONTAINER = "ha-test" if N == "1" else f"ha-test-{N}"
# The instance's directory in the test LXC, as scripts/deploy_test.sh uses it (J4 of 2026-11-18:
# B6 started instance 1's compose whatever the instance).
DIR = CFG.get("TEST_HA_DIR" + SFX, "")
# The modules of the page's browser tests that DB1's vt_dashboard.mjs loads: runner code that
# lives outside devenv/j4/ (tests/test_j4_source.py keeps the list equal to what that file
# reaches).
BROWSER_FILES = (
    "frontend/e2e/browser.mjs",
    "frontend/e2e/checks.mjs",
    "frontend/e2e/server.mjs",
)
_RECORD_TIMEOUT_S = 30
_PLAIN_MODES = ("100644", "100755")
_USER_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")


def _ssh_args(command: str) -> list[str]:
    """ssh to the deploy user in the test LXC (devenv/local.env's host only), with no
    configuration but these options."""
    return [
        "ssh",
        "-F",
        "/dev/null",
        "-i",
        f"{ROOT}/devenv/ssh/id_ed25519",
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "BatchMode=yes",
        "-o",
        "ControlMaster=no",
        "-o",
        "ControlPath=none",
        "-o",
        f"UserKnownHostsFile={ROOT}/devenv/ssh/known_hosts",
        "-o",
        "GlobalKnownHostsFile=/dev/null",
        "-o",
        "StrictHostKeyChecking=yes",
        f"{CFG['TEST_HA_SSH_USER']}@{CFG['TEST_HA_HOST']}",
        command,
    ]


def _record_timeout() -> int:
    """Seconds to wait for the record: J4_RECORD_TIMEOUT_S where it is a whole number above 0."""
    asked = os.environ.get("J4_RECORD_TIMEOUT_S", "")
    if re.fullmatch(r"[0-9]{1,4}", asked) and int(asked) > 0:
        return int(asked)
    return _RECORD_TIMEOUT_S


def _read_record() -> bytes:
    """The instance's deployed.txt as the host gives it: one read, nothing else asked."""
    limit = _record_timeout()
    where = f"deployed.txt of test instance {N}"
    try:
        done = subprocess.run(
            _ssh_args("cat -- " + shlex.quote(f"{DIR}/deployed.txt")),
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=limit,
            check=False,
        )
    except subprocess.TimeoutExpired:
        _refuse(f"{where} was not read in time ({limit} s): is the test host reachable?")
    except OSError as error:
        _refuse(f"{where} could not be read: ssh did not start ({type(error).__name__})")
    if done.returncode != 0:
        _refuse(
            f"{where} could not be read (ssh exit {done.returncode}): no record of a deploy"
            " there, or the host did not answer. Deploy the instance with"
            " scripts/deploy_test.sh"
        )
    return done.stdout


def _recorded_commit(record: bytes) -> str:
    """The commit of a record that says it came from GitHub. A line counts only as the deploy
    writes it: the key at the line's start, "=", the value, a Unix line end."""
    where = f"deployed.txt of test instance {N}"
    again = "deploy the instance again with scripts/deploy_test.sh"
    try:
        lines = record.decode("ascii").split("\n")
    except UnicodeDecodeError:
        _refuse(f"{where} is not plain text: {again}")
    if [line for line in lines if line.startswith("SOURCE=")] != ["SOURCE=github"]:
        _refuse(
            f"{where} does not say SOURCE=github, once: the instance was not deployed from"
            f" GitHub, or by an earlier script. {again[0].upper()}{again[1:]}"
        )
    commits = [line[len("COMMIT=") :] for line in lines if line.startswith("COMMIT=")]
    if len(commits) != 1 or re.fullmatch(r"[0-9a-f]{40}", commits[0]) is None:
        _refuse(f"{where} names no single COMMIT of 40 hex digits: {again}")
    return commits[0]


def _git(*arguments: str) -> subprocess.CompletedProcess[bytes]:
    """Git on this checkout with nothing of the caller's: no variable says which repository,
    which objects or which settings, and replaced objects are not followed."""
    env = {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": "/nonexistent",
        "LC_ALL": "C",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
        # A checkout that holds only part of its objects asks its remote for a missing one:
        # nothing is fetched for this check.
        "GIT_NO_LAZY_FETCH": "1",
    }
    try:
        return subprocess.run(
            ["git", "-C", str(ROOT), *arguments],
            capture_output=True,
            stdin=subprocess.DEVNULL,
            env=env,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        _refuse(f"git gave no answer in this checkout ({type(error).__name__})")


def _runner_files_here() -> list[str]:
    """Everything under devenv/j4/ of this checkout as repository paths, but what sits in a
    folder named __pycache__. A link is listed as what it is, never followed."""
    found: list[str] = []
    folders = [ROOT / _RUNNER_FOLDER]
    while folders:
        with os.scandir(folders.pop()) as entries:
            for entry in entries:
                if entry.is_dir(follow_symlinks=False):
                    if entry.name != "__pycache__":
                        folders.append(pathlib.Path(entry.path))
                    continue
                found.append(pathlib.Path(entry.path).relative_to(ROOT).as_posix())
    return found


def _deployed_commit() -> tuple[str, dict[str, str]]:
    """The commit the instance was deployed from, once this checkout's runner is that commit's,
    and git's name of each runner file's bytes in it.

    Order, after _own_files_only() at this module's top: the instance's directory and the host's
    user; one read of the record; the record's form; the commit in this checkout; the files."""
    if not DIR.strip():
        _refuse(
            f"TEST_HA_DIR{SFX} is empty in devenv/local.env: the directory of test instance"
            f" {N}, where its deploy record lies, is not known"
        )
    if _USER_NAME.fullmatch(CFG.get("TEST_HA_SSH_USER", "")) is None:
        _refuse(
            "TEST_HA_SSH_USER is missing in devenv/local.env, or is not a user's name: the"
            f" deploy record of test instance {N} cannot be read from the test host (the file"
            " is read as plain KEY=value lines: no quotes, no export, no comment after a value)"
        )
    commit = _recorded_commit(_read_record())
    return commit, _compare_runner(commit)


def _compare_runner(commit: str) -> dict[str, str]:
    """Refuse unless this checkout holds ``commit`` and every file of the runner here is that
    commit's file, byte for byte, with nothing added and nothing missing. Each file's blob in
    that commit, by its repository path."""
    short = commit[:8]
    kind = _git("cat-file", "-t", commit)
    if kind.returncode != 0 or kind.stdout.strip() != b"commit":
        _refuse(
            f"test instance {N} runs commit {commit}, which this checkout does not hold as a"
            f" commit ({short}): fetch the branch it was deployed from and stand on it, or"
            " deploy again"
        )
    listed = _git(
        "ls-tree", "-r", "-z", "--full-tree", commit, "--", _RUNNER_FOLDER, *BROWSER_FILES
    )
    if listed.returncode != 0:
        _refuse(f"the runner's files of the deployed commit {short} could not be listed")
    theirs: dict[str, tuple[str, str]] = {}
    for entry in listed.stdout.split(b"\0"):
        if entry:
            mode, _, blob = entry.split(b"\t", 1)[0].decode("ascii").split(" ")
            theirs[entry.split(b"\t", 1)[1].decode("utf-8", "surrogateescape")] = (mode, blob)
    try:
        here = _runner_files_here()
    except OSError as error:
        _refuse(f"{_RUNNER_FOLDER} could not be read ({type(error).__name__}): commit {short}")
    stand = f"the deployed commit {short}"
    compared: list[str] = []
    for path in sorted({*theirs, *here, *BROWSER_FILES}):
        printable = path.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
        if path not in theirs:
            if path in BROWSER_FILES:
                _refuse(f"{printable} is not in {stand}: deploy again, or stand on that commit")
            _refuse(
                f"{printable} is not a file of {stand}: the runner must be that commit's, with"
                " nothing added. Remove it, or stand on that commit"
            )
        if theirs[path][0] not in _PLAIN_MODES:
            _refuse(f"{printable} is not a plain file in {stand} (mode {theirs[path][0]})")
        try:
            plain = stat.S_ISREG(os.lstat(ROOT / path).st_mode)
        except OSError:
            _refuse(
                f"{printable} of {stand} is missing here: stand on that commit, or deploy again"
            )
        if not plain:
            _refuse(f"{printable} is not a plain file here, as {stand} has it")
        if not os.access(ROOT / path, os.R_OK):
            _refuse(f"{printable} cannot be read here: it cannot be compared with {stand}")
        compared.append(path)
    # Git's own hash of each file as it lies here, byte for byte (no line-end or other filter).
    hashed = _git("hash-object", "--no-filters", "--", *compared)
    mine = hashed.stdout.decode("ascii", "replace").split()
    if hashed.returncode != 0 or len(mine) != len(compared):
        _refuse(f"the runner's files here could not be compared with {stand}")
    for path, blob in zip(compared, mine, strict=True):
        if blob != theirs[path][1]:
            _refuse(
                f"{path} here is not the file of {stand}, the commit test instance {N} runs"
                " (a checkout with core.autocrlf changes every file): deploy again, or stand on"
                " that commit"
            )
    return {path: theirs[path][1] for path in compared}


DEPLOYED_COMMIT, _DEPLOYED_BLOBS = _deployed_commit()


class _DeployedLoader(importlib.machinery.SourceFileLoader):
    """Loads a runner module that is imported after the check above. Its code is compiled from
    the file's bytes as they are now, only where they are still the deployed commit's; a cached
    .pyc is neither read nor written."""

    def get_code(self, fullname: str) -> types.CodeType:
        path = self.get_filename(fullname)
        data = self.get_data(path)
        try:
            relative = pathlib.Path(path).resolve().relative_to(ROOT).as_posix()
        except ValueError:
            relative = path
        # Git's own name of these bytes, as _compare_runner has it from git itself.
        blob = hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()
        if _DEPLOYED_BLOBS.get(relative) != blob:
            raise ImportError(
                f"the runner's files changed since this run began: {relative} here is not the"
                f" file of the deployed commit {DEPLOYED_COMMIT[:8]}. Stand on that commit"
                " again, then repeat the scenario",
                name=fullname,
                path=path,
            )
        code: types.CodeType = self.source_to_code(data, path)
        return code


def _runner_finder(path: str) -> importlib.machinery.FileFinder:
    """Python's finder for the runner's folder alone, with the loader above; every other folder
    keeps Python's own."""
    if os.path.realpath(path or os.getcwd()) != os.path.realpath(ROOT / _RUNNER_FOLDER):
        raise ImportError("not the runner's folder")
    return importlib.machinery.FileFinder(path, (_DeployedLoader, [".py"]))


sys.path_hooks.insert(0, _runner_finder)
sys.path_importer_cache.clear()


def runner_changed() -> str | None:
    """Why the runner's files here are no longer the deployed commit's; None while they are.

    The check at import saw the files of that moment. A module Python imports later goes
    through _DeployedLoader; a file another program reads later (DB1's browser script and the
    modules it loads) is compared again here, just before that program starts. Nothing is read
    from the test host for it."""
    try:
        _compare_runner(DEPLOYED_COMMIT)
    except SystemExit as refused:
        return str(refused.code).removeprefix(_REFUSED)
    return None


# The configuration's role (devenv/config/*.yaml): gateway, relay, entity, standalone, starts.
ROLE_ENTITY = "input_text.j4_role"
SIGNALS = (
    "flame",
    "flow",
    "return",
    "modulation",
    "ch_setpoint",
    "dhw_active",
    "pressure",
    "outdoor",
    "ch_active",
    "pump_running",
    "weather",
    "gateway",
    "gateway_all",
    "thermostat_setpoint",
)
KINDS = {
    "set_control_setpoint": ("setpoint", "temperature"),
    "set_central_heating_ovrd": ("ch", "ch_override"),
    "set_hot_water_ovrd": ("hot_water", "dhw_override"),
    "set_max_modulation": ("max_modulation", "level"),
}


class HA:
    def __init__(self) -> None:
        self.gw: list[tuple[float, str, object]] = []  # (time, kind, value) of opentherm_gw calls
        self.calls: list[tuple[float, str, str, dict]] = []
        self._id = 0
        self._pending: dict[int, asyncio.Future] = {}

    async def __aenter__(self) -> HA:
        self.session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {TOKEN}"})
        await self._connect()
        return self

    async def __aexit__(self, *exc) -> None:
        self._reader.cancel()
        await self.ws.close()
        await self.session.close()

    async def _connect(self) -> None:
        self.ws = await self.session.ws_connect(
            URL.replace("http", "ws") + "/api/websocket", heartbeat=30
        )
        await self.ws.receive_json()
        await self.ws.send_json({"type": "auth", "access_token": TOKEN})
        assert (await self.ws.receive_json())["type"] == "auth_ok"
        self._reader = asyncio.create_task(self._read())
        await self.ws_cmd({"type": "subscribe_events", "event_type": "call_service"})

    async def _read(self) -> None:
        async for msg in self.ws:
            data = json.loads(msg.data)
            if data.get("type") == "event":
                ev = data["event"]["data"]
                t = time.time()
                self.calls.append(
                    (t, ev.get("domain"), ev.get("service"), ev.get("service_data") or {})
                )
                if ev.get("domain") == "opentherm_gw" and ev.get("service") in KINDS:
                    kind, key = KINDS[ev["service"]]
                    self.gw.append((t, kind, (ev.get("service_data") or {}).get(key)))
            elif data.get("id") in self._pending:
                self._pending.pop(data["id"]).set_result(data)

    async def ws_cmd(self, payload: dict) -> dict:
        self._id += 1
        payload = {**payload, "id": self._id}
        fut = asyncio.get_running_loop().create_future()
        self._pending[self._id] = fut
        await self.ws.send_json(payload)
        res = await asyncio.wait_for(fut, 60)
        if not res.get("success", True):
            raise RuntimeError(f"{payload['type']}: {res.get('error')}")
        return res.get("result")

    async def rest(self, method: str, path: str, body: dict | None = None):
        async with self.session.request(method, URL + path, json=body) as r:
            text = await r.text()
            try:
                return r.status, json.loads(text)
            except ValueError:
                return r.status, text

    async def call(self, domain: str, service: str, **data) -> dict | None:
        """A service call over the WebSocket; an error comes back as {'error': ...}."""
        try:
            return await self.ws_cmd(
                {"type": "call_service", "domain": domain, "service": service, "service_data": data}
            )
        except RuntimeError as err:
            return {"error": str(err)}

    async def states(self) -> dict[str, dict]:
        _s, st = await self.rest("GET", "/api/states")
        return {s["entity_id"]: s for s in st}

    async def state(self, entity_id: str) -> dict | None:
        s, st = await self.rest("GET", f"/api/states/{entity_id}")
        return st if s == 200 else None

    async def entities(self) -> dict[str, str]:
        """translation_key -> entity_id for the plugin's entities (the registry)."""
        reg = await self.ws_cmd({"type": "config/entity_registry/list"})
        return {
            e["translation_key"]: e["entity_id"]
            for e in reg
            if e.get("platform") == "vtherm_smart_boiler" and e.get("translation_key")
        }

    async def issues(self) -> list[dict]:
        res = await self.ws_cmd({"type": "repairs/list_issues"})
        return [
            i
            for i in res["issues"]
            if i.get("domain") == "vtherm_smart_boiler" and not i.get("dismissed_version")
        ]

    async def entry(self, domain: str, title: str | None = None) -> dict:
        _s, entries = await self.rest("GET", "/api/config/config_entries/entry")
        return next(
            e for e in entries if e["domain"] == domain and (title is None or e["title"] == title)
        )

    async def wait(self, seconds: float) -> None:
        await asyncio.sleep(seconds)

    async def until(self, predicate, within: float, poll: float = 2.0) -> float | None:
        """Seconds until ``await predicate()`` holds, or None after ``within`` seconds."""
        start = time.time()
        while time.time() - start < within:
            if await predicate():
                return time.time() - start
            await asyncio.sleep(poll)
        return None

    def since(self, t: float, kind: str | None = None) -> list[tuple[float, str, object]]:
        return [c for c in self.gw if c[0] >= t and (kind is None or c[1] == kind)]


def ssh(command: str, timeout: int = 120) -> str:
    """A command in the test LXC as the deploy user (devenv/local.env's host only)."""
    return subprocess.run(
        _ssh_args(command), capture_output=True, text=True, timeout=timeout
    ).stdout
