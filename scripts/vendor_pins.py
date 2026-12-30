"""Bring this machine's VT, SmartPI and ``vtherm_api`` to the releases ``qas`` pins.

    python scripts/vendor_pins.py            says what differs; changes nothing
    python scripts/vendor_pins.py --apply    brings it in line (the owner's standing consent,
                                             2026-12-26: only to what ``qas`` already pins)

The pins are read from ``qas`` as GitHub holds it, never from the folder's own files: a branch that
moves a pin has no owner's word yet. VT and SmartPI: the ``fetch`` lines of the CI's action, by the
full release commit; ``vtherm_api``: ``pyproject.toml``. A release's folder already in ``vendor/``
is used as it is once its manifest says the pinned version (SmartPI's repository always says 0.0.0);
a missing one is fetched by its commit. Each link is replaced in one move. While tests run in the
project nothing is changed: they read the same ``vendor/`` and ``.venv/``, which every worktree
shares.

Exit code: 0 in line (or brought in line), 1 something differs, 2 refused (said why).
"""

from __future__ import annotations

import argparse
import importlib.metadata
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.request
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = "origin/qas"
ACTION = ".github/actions/test-env/action.yml"
COMPONENTS = {
    "versatile_thermostat": "jmcollin78/versatile_thermostat",
    "vtherm_smartpi": "KipK/vtherm_smartpi",
}
# The version a repository's own manifest says at every release: SmartPI's release workflow writes
# the real one into its zip only, so its tree is known by the pinned commit alone.
UNNUMBERED = {"vtherm_smartpi": "0.0.0"}
FETCH = re.compile(
    r"^\s*fetch\s+(?P<repo>[\w.-]+/[\w.-]+)\s+(?P<commit>[0-9a-f]{40})\s+"
    r"(?P<name>[a-z_]+)-(?P<version>\d+\.\d+\.\d+)\s*$",
    re.MULTILINE,
)
API_PIN = re.compile(r"vtherm-api==(\d+\.\d+\.\d+)")
TIMEOUT_S = 60
PROC = Path("/proc")


class Refused(Exception):
    """Nothing (more) is changed; the message says why."""


@dataclass(frozen=True)
class Pin:
    name: str
    version: str
    commit: str

    @property
    def folder(self) -> str:
        return f"{self.name}-{self.version}"

    @property
    def link(self) -> str:
        return f"../{self.folder}/custom_components/{self.name}"


def read_pins(action: str) -> list[Pin]:
    """The pinned VT and SmartPI, one of each and from their own repositories, or a refusal."""
    found = [m.groupdict() for m in FETCH.finditer(action.replace("\\\n", " "))]
    pins = []
    for name, repo in COMPONENTS.items():
        own = [f for f in found if f["name"] == name]
        if len(own) != 1 or own[0]["repo"] != repo:
            raise Refused(f"{ACTION} of {REF} names no single release of {name} from {repo}.")
        pins.append(Pin(name, own[0]["version"], own[0]["commit"]))
    return pins


def read_api_pin(pyproject: str) -> str:
    """The pinned ``vtherm_api``: one version for every group that names it, or a refusal."""
    try:
        groups = tomllib.loads(pyproject).get("dependency-groups", {})
    except tomllib.TOMLDecodeError as error:
        raise Refused(f"pyproject.toml of {REF} cannot be read: {error}.") from error
    named = [d for group in groups.values() for d in group if isinstance(d, str)]
    found = {m[1] for d in named if (m := API_PIN.fullmatch(d.strip()))}
    if len(found) != 1:
        raise Refused(f"pyproject.toml of {REF} pins no single vtherm-api.")
    return found.pop()


def manifest_version(folder: Path, name: str) -> str | None:
    try:
        manifest = folder / "custom_components" / name / "manifest.json"
        version = json.loads(manifest.read_text(encoding="utf-8"))["version"]
    except OSError, ValueError, KeyError, TypeError:
        return None
    return version.removeprefix("v") if isinstance(version, str) else None


def fits(version: str | None, pin: Pin) -> bool:
    """Whether a tree whose manifest says ``version`` may be the pinned release. An unnumbered
    one says nothing of its release: only what is fetched is held against the pinned commit."""
    return version is not None and version in (pin.version, UNNUMBERED.get(pin.name))


def linked(vendor: Path, pin: Pin) -> bool:
    link = vendor / "custom_components" / pin.name
    return link.is_symlink() and str(link.readlink()) == pin.link and link.is_dir()


def download(repo: str, commit: str) -> bytes:
    address = f"https://github.com/{repo}/archive/{commit}.tar.gz"
    with urllib.request.urlopen(address, timeout=TIMEOUT_S) as answer:
        return bytes(answer.read())


def fetch(vendor: Path, pin: Pin, get: Callable[[str, str], bytes]) -> None:
    """The release's folder, whole or not at all: unpacked beside it, checked, then renamed."""
    work = Path(tempfile.mkdtemp(prefix=".fetch-", dir=vendor))
    try:
        try:
            packed = get(COMPONENTS[pin.name], pin.commit)
            with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as archive:
                archive.extractall(work, filter="data")
        except (OSError, EOFError, zlib.error, tarfile.TarError) as error:
            raise Refused(f"{pin.folder} could not be fetched: {error}.") from error
        tops = list(work.iterdir())
        # GitHub names the folder in a commit's archive after the repository and the commit.
        whole = len(tops) == 1 and tops[0].name.endswith(f"-{pin.commit}")
        if not whole or not fits(manifest_version(tops[0], pin.name), pin):
            raise Refused(f"what GitHub gave for {pin.commit} is not {pin.folder}.")
        tops[0].rename(vendor / pin.folder)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def relink(vendor: Path, pin: Pin) -> None:
    links = vendor / "custom_components"
    links.mkdir(exist_ok=True)
    link, new = links / pin.name, links / f".{pin.name}.new"
    if link.exists() and not link.is_symlink():
        raise Refused(f"{link} is a folder, not a link: it is left alone.")
    new.unlink(missing_ok=True)
    new.symlink_to(pin.link)
    new.replace(link)


def bring_vendor(vendor: Path, pin: Pin, get: Callable[[str, str], bytes] = download) -> None:
    folder = vendor / pin.folder
    if not folder.exists():
        fetch(vendor, pin, get)
    elif not fits(version := manifest_version(folder, pin.name), pin):
        raise Refused(f"vendor/{pin.folder} says it is {version}: it is left alone.")
    relink(vendor, pin)


def tests_running() -> bool:
    """Whether a pytest works in this project, its worktrees included."""
    home = (ROOT / "vendor").resolve().parent
    for process in PROC.glob("[0-9]*"):
        try:
            words = (process / "cmdline").read_bytes().split(b"\0")
            place = (process / "cwd").readlink()
        except OSError:
            continue  # ended meanwhile, or another user's
        named = any(Path(w.decode(errors="replace")).name == "pytest" for w in words if w)
        if named and place.is_relative_to(home):
            return True
    return False


def installed_api() -> str | None:
    try:
        return importlib.metadata.version("vtherm-api")
    except importlib.metadata.PackageNotFoundError:
        return None


def git(*words: str) -> str:
    done = subprocess.run(["git", "-C", str(ROOT), *words], capture_output=True, text=True)
    if done.returncode:
        raise Refused(f"git {words[0]} failed: {done.stderr.strip()}")
    return done.stdout


def install_api(version: str) -> None:
    done = subprocess.run(
        ["uv", "pip", "install", "--python", sys.executable, f"vtherm-api=={version}"],
        capture_output=True,
        text=True,
    )
    if done.returncode:
        raise Refused(f"vtherm-api {version} was not installed: {done.stderr.strip()}")


def run(apply: bool) -> int:
    git("fetch", "--quiet", "origin", "+refs/heads/qas:refs/remotes/origin/qas")
    pins = read_pins(git("show", f"{REF}:{ACTION}"))
    api = read_api_pin(git("show", f"{REF}:pyproject.toml"))
    vendor = (ROOT / "vendor").resolve()
    if not vendor.is_dir():
        raise Refused("vendor/ is missing.")
    late = [pin for pin in pins if not linked(vendor, pin)]
    old_api = installed_api()
    if not late and old_api == api:
        print("In line with qas: " + ", ".join(f"{p.name} {p.version}" for p in pins), end="")
        print(f", vtherm_api {api}.")
        return 0
    for pin in late:
        print(f"{pin.name}: qas pins {pin.version}, vendor/ links another release or none.")
    if old_api != api:
        print(f"vtherm_api: qas pins {api}, .venv/ has {old_api or 'none'}.")
    if not apply:
        print("Bring it in line: scripts/env.sh python scripts/vendor_pins.py --apply")
        return 1
    if tests_running():
        raise Refused("tests are running in the project: try again once they have ended.")
    for pin in late:
        bring_vendor(vendor, pin)
        print(f"{pin.name}: now {pin.version}.")
    if old_api != api:
        install_api(api)
        print(f"vtherm_api: now {api}.")
    return 0


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--apply", action="store_true", help="bring this machine in line")
    try:
        return run(parser.parse_args(arguments).apply)
    except Refused as refusal:
        print(f"Refused: {refusal}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
