"""Decide what the test workflow runs, and whether a later run may confirm an earlier one.

GitHub's test workflow asks this script which tests a run needs before code reaches a house's
heating (``docs/en/development/plans/plan-w37-ci-stages.md``, W37): whether a change adds or
changes pictures alone (the one thing no test reads; a deleted file is never that), whether a pull
request into ``main`` comes from this repository's ``qas``, whether a marker of an earlier run
vouches for this exact tree, whether each job installed the same packages as that run, which share
of the tests a part runs and whether the parts' records show every test run once, whether the
required check passes, whether a new marker may be written, and which early warnings run. Wherever
it is unsure, the tests run: a missing, unreadable, malformed or contradictory input never ends as
a confirmation.

The script only decides. The workflow's own steps fetch from GitHub (``gh api``,
``actions/download-artifact``) into files; the script opens no connection, reads no token and
calls ``git`` only to list a change's files. It runs on the runner's own Python (3.12) and on the
jobs' (3.14), so it keeps to the standard library and to what 3.12 reads. CI does not call it
until the plan's step W37.4.

    ci_select.py select | pick | compare | split | check-record | gate | gather | verdict
                 | write-marker | compare-upstream  [arguments]
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

GROUPS = ("ha", "ha-minimum")
# The parts of each version's tests: ``core`` (``tests/core``) and the parts the other tests are
# dealt into, each taking every N-th test (``tests/parts.py``). The one place the count is written
# beside the workflow's matrices: the tests step asks ``split`` for its part's ``K/N``, and each
# part's record is checked against this tuple (``plan-w52-six-parts.md``, W52.1).
PARTS = ("core", "1", "2", "3", "4", "5", "6")
DEALT = tuple(part for part in PARTS if part != "core")
WORKFLOW_PATH = ".github/workflows/tests.yml"
MAX_AGE = datetime.timedelta(days=7)
# What no test reads (W37-Q4), each a full-match regular expression. The documents' test reads every
# Markdown document, also one under the pictures' folder; of a picture it checks only that a link to
# it finds the file, never what it shows. So the list names pictures by their file type, in lower
# case only, under ``docs/images/``; any other name there runs the tests, and so does a name that is
# only the suffix, as the file's own name needs a character before it. A change that adds or
# changes pictures alone is "documents only"; one that deletes or retypes any path runs the tests
# (``_changed_files``), as does anything else.
NO_TEST_READS = (r"docs/images/(?:[^/]+/)*[^/]+\.(?:png|svg|jpg|jpeg|gif|webp)",)
UPSTREAM = ("vtherm-api", "versatile_thermostat", "vtherm_smartpi", "dashboard-sdk", "dashboard")
GIT_TIMEOUT = 60
# The selection's marker per group, as the workflow hands it to a job's environment: each name in
# full, so a search finds it. The script reads no other variable but MARKER_OK, MARKER_RUN,
# MARKER_EVIDENCE_DATE, ImageOS, ImageVersion and GITHUB_STEP_SUMMARY.
DIGEST_ENV = {"ha": "MARKER_DIGEST_HA", "ha-minimum": "MARKER_DIGEST_HA_MINIMUM"}
PACKAGES_ENV = {"ha": "MARKER_PACKAGES_HA", "ha-minimum": "MARKER_PACKAGES_HA_MINIMUM"}

_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_DIGEST = re.compile(r"[0-9a-f]{64}")
_OBJECT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_PACKAGE = re.compile(r"([A-Za-z0-9][A-Za-z0-9._-]*)==([A-Za-z0-9][A-Za-z0-9.+!_-]*)")
_SEPARATORS = re.compile(r"[-_.]+")
# A whole number read from text: at most 18 digits, so int() never meets Python's limit on long
# integer strings; a longer one is not a number, and each caller's cautious outcome follows.
_DIGITS = "[0-9]{1,18}"
_FINAL = re.compile(rf"({_DIGITS}(?:\.{_DIGITS})*)(?:\.post({_DIGITS}))?")
_NPM_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.+-]+)?")
_FETCH = re.compile(r"^[ \t]*fetch[ \t]+[A-Za-z0-9_.-]+/([A-Za-z0-9_.-]+)[ \t]+(\S+)", re.MULTILINE)
_SCRIPT_VERSION = re.compile(r"^VERSION=(.*)$", re.MULTILINE)
_SCRIPT_VALUE = re.compile(r"""(["']?)([0-9][0-9A-Za-z.+-]*)\1[ \t]*(?:#.*)?""")
_PIN = re.compile(r"vtherm[-_.]api[ \t]*==[ \t]*([A-Za-z0-9][A-Za-z0-9.+!_-]*)", re.IGNORECASE)
_NAMES_PIN = re.compile(r"vtherm[-_.]api", re.IGNORECASE)
_RUN_FILE = re.compile(rf"run-({_DIGITS})\.json")
_MIXED = "packages changed during the run: re-run all jobs"
_KINDS = ("coverage.", "installed.", "confirmed.", "record.")
_RECORD_KEYS = frozenset(("part", "collected", "kept"))
_RECORD_PART = re.compile(rf"({_DIGITS})/({_DIGITS})")


@dataclass(frozen=True)
class Event:
    """What started the run, as GitHub's context names it."""

    name: str
    base: str | None
    head_branch: str | None
    head_repository_id: int | None
    repository_id: int


@dataclass(frozen=True)
class Selection:
    """The selection's outputs: exactly one of the first three is true."""

    documents_only: bool
    refused: bool
    run: bool
    marker_ok: bool
    reason: str


@dataclass(frozen=True)
class Candidate:
    """A marker's artifact and run that passed the lookup's checks."""

    artifact_id: int
    run_id: int
    created_at: datetime.datetime
    run_attempt: int


@dataclass(frozen=True)
class Marker:
    """An accepted marker: the run that tested, its evidence date, per group the packages."""

    run_id: int
    evidence_date: datetime.datetime
    digests: dict[str, str]
    packages: dict[str, dict[str, str]]


# Small readers. Each answers None for anything it does not recognise, so doubt runs the tests.


def _int(value: object, minimum: int = 1) -> int | None:
    """An int (never a bool) at least ``minimum``; else None."""
    if type(value) is int and value >= minimum:
        return value
    return None


def _text(value: object) -> str | None:
    """A non-empty string with no space around it; else None."""
    if isinstance(value, str) and value and value == value.strip():
        return value
    return None


def _digest(value: object) -> str | None:
    """A digest: 64 lower-case hexadecimal characters; else None."""
    return value if isinstance(value, str) and _DIGEST.fullmatch(value) else None


def _object_id(value: object) -> str | None:
    """A git tree or commit: 40 or 64 lower-case hexadecimal characters; else None."""
    return value if isinstance(value, str) and _OBJECT.fullmatch(value) else None


def _parse_time(value: object) -> datetime.datetime | None:
    """A time in GitHub's form, ``YYYY-MM-DDTHH:MM:SSZ``, as an aware UTC time; else None."""
    if not isinstance(value, str) or _TIME.fullmatch(value) is None:
        return None
    try:
        parsed = datetime.datetime.strptime(value, _TIME_FORMAT)
    except ValueError:
        return None
    return parsed.replace(tzinfo=datetime.UTC)


def _aware(value: object) -> datetime.datetime | None:
    """An aware time; else None."""
    if isinstance(value, datetime.datetime) and value.utcoffset() is not None:
        return value
    return None


def _format_time(value: datetime.datetime) -> str:
    """An aware time in GitHub's form."""
    return value.astimezone(datetime.UTC).strftime(_TIME_FORMAT)


def _check_now(now: object) -> datetime.datetime:
    """``now``, aware; a naive or missing one is a programming error."""
    aware = _aware(now)
    if aware is None:
        raise ValueError("now must be an aware datetime")
    return aware


def _success(results: object, *keys: str) -> bool:
    """True only where ``results`` holds every key with the value ``success``."""
    return isinstance(results, Mapping) and all(results.get(key) == "success" for key in keys)


def _base_name(name: str) -> str:
    """The last segment of a path under a downloaded folder."""
    return name.rsplit("/", 1)[-1]


# The selection.


def documents_only(files: Sequence[str] | None) -> bool:
    """True only where every changed path is an added or changed picture under ``docs/images/``
    (by its file type, see ``NO_TEST_READS``), the one kind no test reads; doubt (no list, an empty
    one, a path not exactly as listed, a Markdown file or any other name) runs the tests."""
    if files is None or isinstance(files, str) or not isinstance(files, Sequence) or not files:
        return False
    for path in files:
        if _text(path) is None or not isinstance(path, str):
            return False
        if any(part in ("", ".", "..") for part in path.split("/")):
            return False
        if not any(re.fullmatch(pattern, path) for pattern in NO_TEST_READS):
            return False
    return True


def switch_on(raw: str | None) -> bool:
    """The owner's switch ``CI_FULL_SET_EVERYWHERE``: off only where unset, empty or ``false`` in
    any case; any other value is on, which runs the full set."""
    value: object = raw
    if value is None:
        return False
    if not isinstance(value, str):
        return True
    return value.strip().lower() not in ("", "false")


def _run(marker_ok: bool, reason: str) -> Selection:
    return Selection(False, False, True, marker_ok, reason)


def select(
    event: Event, files: Sequence[str] | None, marker_ok: bool, switch: str | None
) -> Selection:
    """What the run does: documents only, refused, or run (with ``marker_ok`` passed on only for
    a pull request or a push). Anything not recognised runs the tests with no marker."""
    if switch_on(switch):
        return _run(False, "CI_FULL_SET_EVERYWHERE is on: the full set, no marker")
    given: object = event
    if not isinstance(given, Event):
        return _run(False, "the event could not be read: the full set")
    ok = marker_ok is True
    name, base = event.name, _text(event.base)
    if name == "pull_request":
        if base is None:
            return _run(False, "a pull request without its base: the full set")
        if base == "main":
            repository = _int(event.repository_id)
            if (
                event.head_branch == "qas"
                and repository is not None
                and _int(event.head_repository_id) == repository
            ):
                return _run(ok, "a pull request from qas into main")
            return Selection(False, True, False, False, "main takes pull requests from qas only")
        if documents_only(files):
            return Selection(True, False, False, False, "documents only")
        return _run(ok, f"a pull request into {base}")
    if name == "push":
        if base is None:
            return _run(False, "a push without its branch: the full set")
        if base == "qas":
            if ok:
                return _run(True, "a push to qas with a marker for its tree")
            if documents_only(files):
                return Selection(True, False, False, False, "documents only")
            return _run(False, "a push to qas")
        return _run(ok, f"a push to {base}")
    return _run(False, f"{name or 'an unknown event'}: the full set, no marker")


# The marker.


def pick_marker(
    artifacts: object,
    runs: Mapping[int, object],
    tree: str,
    repository_id: int,
    now: datetime.datetime,
) -> Candidate | None:
    """Of the markers found for this tree, the newest whose artifact and run pass (by
    ``created_at``, then the larger id); None where none passes or the lookup cannot be read."""
    now = _check_now(now)
    repository = _int(repository_id)
    if _object_id(tree) is None or repository is None or not isinstance(runs, Mapping):
        return None
    if not isinstance(artifacts, dict) or not isinstance(artifacts.get("artifacts"), list):
        return None
    best: Candidate | None = None
    for entry in artifacts["artifacts"]:
        candidate = _candidate(entry, runs, tree, repository, now)
        if candidate is not None and (
            best is None
            or (candidate.created_at, candidate.artifact_id) > (best.created_at, best.artifact_id)
        ):
            best = candidate
    return best


def _candidate(
    entry: object, runs: Mapping[int, object], tree: str, repository: int, now: datetime.datetime
) -> Candidate | None:
    """One artifact entry as a candidate, or None where any check fails."""
    if not isinstance(entry, dict):
        return None
    artifact_id = _int(entry.get("id"))
    created_at = _parse_time(entry.get("created_at"))
    workflow_run = entry.get("workflow_run")
    if (
        artifact_id is None
        or entry.get("name") != f"full-set-{tree}"
        or entry.get("expired") is not False
        or created_at is None
        or created_at > now
        or not isinstance(workflow_run, dict)
    ):
        return None
    run_id = _int(workflow_run.get("id"))
    if (
        run_id is None
        or _int(workflow_run.get("repository_id")) != repository
        or _int(workflow_run.get("head_repository_id")) != repository
    ):
        return None
    run = runs.get(run_id)
    if not isinstance(run, dict) or _int(run.get("id")) != run_id:
        return None
    run_attempt = _int(run.get("run_attempt"))
    if run.get("path") != WORKFLOW_PATH or run_attempt is None:
        return None
    return Candidate(artifact_id, run_id, created_at, run_attempt)


def accept_marker(
    candidate: Candidate | None, marker: object, tree: str, now: datetime.datetime
) -> Marker | None:
    """The candidate's marker where every check of its content passes; else None, never an
    older candidate instead (less confirmed, never less tested)."""
    now = _check_now(now)
    if not isinstance(candidate, Candidate) or not isinstance(marker, dict):
        return None
    evidence = _parse_time(marker.get("evidence_date"))
    if (
        _int(marker.get("version")) != 1
        or _object_id(tree) is None
        or marker.get("tree") != tree
        or _int(marker.get("run_id")) != candidate.run_id
        or _int(marker.get("run_attempt")) != candidate.run_attempt
        or evidence is None
        or evidence > now
        or now - evidence >= MAX_AGE
        or candidate.created_at < evidence
    ):
        return None
    groups = marker.get("groups")
    if not isinstance(groups, dict) or set(groups) != set(GROUPS):
        return None
    digests: dict[str, str] = {}
    lists: dict[str, dict[str, str]] = {}
    for group in GROUPS:
        found = _marker_group(groups[group])
        if found is None:
            return None
        digests[group], lists[group] = found
    return Marker(candidate.run_id, evidence, digests, lists)


def _marker_group(value: object) -> tuple[str, dict[str, str]] | None:
    """A marker's group: its digest and packages, where every entry is ``name==version`` and the
    digest is the fingerprint of the list; else None."""
    if not isinstance(value, dict):
        return None
    digest = _digest(value.get("digest"))
    entries = value.get("packages")
    if digest is None or not isinstance(entries, list) or not entries:
        return None
    if not all(isinstance(item, str) and _PACKAGE.fullmatch(item) for item in entries):
        return None
    listing = "\n".join(entries)
    parsed = packages(listing)
    if parsed is None or fingerprint(listing) != digest:
        return None
    return digest, parsed


def evidence_date(
    run_date: datetime.datetime,
    page_confirmed: bool,
    accepted_evidence: datetime.datetime | None,
) -> datetime.datetime | None:
    """The new marker's evidence date: the run's where every job tested, the accepted marker's
    where the page's jobs confirmed on it; None (no marker) where they confirmed on none."""
    if page_confirmed is False:
        return _aware(run_date)
    return _aware(accepted_evidence)


# The packages.


def _normalise(name: str) -> str:
    return _SEPARATORS.sub("-", name.lower())


def packages(listing: str | None) -> dict[str, str] | None:
    """A freeze listing as normalised name → version, ``pip`` left out; None where a line is not
    ``name==version``, a name comes with two versions, or nothing is left."""
    if not isinstance(listing, str):
        return None
    found: dict[str, str] = {}
    for raw in listing.split("\n"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _PACKAGE.fullmatch(line)
        if match is None:
            return None
        name, version = _normalise(match[1]), match[2]
        if name == "pip":
            continue
        if found.setdefault(name, version) != version:
            return None
    return found or None


def fingerprint(listing: str | None) -> str | None:
    """The SHA-256 of a listing's sorted, normalised ``name==version`` lines; None where the
    listing does not parse."""
    parsed = packages(listing)
    if parsed is None:
        return None
    text = "".join(f"{name}=={version}\n" for name, version in sorted(parsed.items()))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def encode(pkgs: Mapping[str, str]) -> str:
    """A package list on one line: ``name==version`` sorted by name, one space between."""
    return " ".join(f"{name}=={version}" for name, version in sorted(pkgs.items()))


def same(marker_ok: bool, marker_digest: str | None, digest: str | None) -> bool:
    """True only where a marker was accepted and the job installed exactly its packages."""
    return (
        marker_ok is True
        and _digest(marker_digest) is not None
        and _digest(digest) is not None
        and marker_digest == digest
    )


def package_changes(
    marker: Mapping[str, str], installed: Mapping[str, str]
) -> list[tuple[str, str | None, str | None]]:
    """Each package added, removed or at another version, with both sides, sorted by name."""
    names = sorted(set(marker) | set(installed))
    return [
        (name, marker.get(name), installed.get(name))
        for name in names
        if marker.get(name) != installed.get(name)
    ]


# The per-version jobs and the required check.


def _json(text: object) -> object:
    """JSON text as data, or None where it is not text or not JSON."""
    if not isinstance(text, str):
        return None
    try:
        data: object = json.loads(text)
    except ValueError:
        return None
    except RecursionError:  # nested too deep to be anything the workflow wrote
        return None
    return data


def _confirmed_file(content: object, group: str, part: str, run: int, digest: str) -> bool:
    """A confirmed file of this group and part that names this run and digest."""
    data = _json(content)
    return (
        isinstance(data, dict)
        and data.get("group") == group
        and data.get("part") == part
        and _int(data.get("marker_run")) == run
        and data.get("digest") == digest
        and isinstance(data.get("python"), str)
        and isinstance(data.get("image"), str)
    )


def confirmed_ok(
    group: str,
    marker_ok: bool,
    marker_run: int | None,
    marker_digest: str | None,
    files: Mapping[str, str | None],
) -> bool:
    """True only where a marker was accepted and the confirmed files of this group, one for each
    part of ``PARTS`` and no other, each name its run and this group's digest."""
    run, digest = _int(marker_run), _digest(marker_digest)
    given: object = files
    if marker_ok is not True or group not in GROUPS or run is None or digest is None:
        return False
    if not isinstance(given, Mapping):
        return False
    expected = {f"confirmed.{group}-{part}": part for part in PARTS}
    if set(files) != set(expected):
        return False
    return all(
        _confirmed_file(files[name], group, part, run, digest) for name, part in expected.items()
    )


def split(part: object) -> str | None:
    """A dealt part's ``K/N`` for pytest's ``--part``, N the number of parts in ``PARTS`` beside
    ``core``; None for ``core``, an empty value or a part ``PARTS`` does not hold."""
    if not isinstance(part, str) or part not in DEALT:
        return None
    return f"{part}/{len(DEALT)}"


class _RepeatedKey(ValueError):
    """A JSON object that names one key twice: it contradicts itself, so it is refused."""


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """A JSON object's pairs as a dict; a key given twice raises ``_RepeatedKey``."""
    found: dict[str, object] = {}
    for key, value in pairs:
        if key in found:
            raise _RepeatedKey(key)
        found[key] = value
    return found


def _record_json(content: object) -> tuple[object, bool]:
    """A record's JSON as data, and whether an object in it names a key twice; None where it is
    not text, not JSON or has a repeated key. ``json.loads`` alone keeps a repeat's last value."""
    if not isinstance(content, str):
        return None, False
    try:
        data: object = json.loads(content, object_pairs_hook=_unique_object)
    except _RepeatedKey:
        return None, True
    except ValueError:
        return None, False
    except RecursionError:  # nested too deep to be anything pytest's hook wrote
        return None, False
    return data, False


def read_record(content: object, part: str) -> tuple[tuple[int, int] | None, str]:
    """A dealt part's record as its ``collected`` and ``kept`` counts, with no reason, where it is
    one JSON object holding exactly ``part`` (this part's ``K/N`` of ``PARTS``), ``collected`` (a
    whole number, at least 1) and ``kept`` (exactly the part's share of ``collected`` as
    ``tests/parts.py`` deals it); else None and why. A bool is never a number here."""
    if split(part) is None:
        return None, f"part {part!r} is not a dealt part of PARTS and keeps no record"
    data, repeated = _record_json(content)
    if repeated:
        return None, "the record names a key twice and contradicts itself"
    if not isinstance(data, dict):
        return None, "the record is missing, unreadable or not one JSON object"
    if set(data) != _RECORD_KEYS:
        return None, "the record does not hold exactly part, collected and kept"
    named = data["part"]
    match = _RECORD_PART.fullmatch(named) if isinstance(named, str) else None
    if match is None:
        return None, f"the record's part {named!r} is not K/N"
    if match[1] != part:
        return None, f"the record names part {match[1]}, not part {part}"
    if match[2] != str(len(DEALT)):
        return None, f"the record's N is {match[2]}, not the count of PARTS, {len(DEALT)}"
    collected = _int(data["collected"], 1)
    if collected is None:
        return None, f"the record's collected count {data['collected']!r} is not a number from 1"
    kept = _int(data["kept"], 0)
    if kept is None or kept > collected:
        return None, f"the record's kept count {data['kept']!r} is not a number from 0 to collected"
    # The dealing is fixed (tests/parts.py): part K of N keeps the tests at positions K-1, K-1+N,
    # K-1+2N, … of the collection, so its share of ``collected`` is never free.
    share = len(range(int(part) - 1, collected, len(DEALT)))
    if kept != share:
        return None, f"part {part} kept {kept} tests, where its share of {collected} is {share}"
    return (collected, kept), ""


def _record_name(group: str, part: str) -> str:
    return f"record.{group}-{part}.json"


def _records_problem(
    group: str, files: Mapping[str, str | None], parts: Sequence[str], whole: bool
) -> str | None:
    """Why the records of these dealt parts fail, or None. Each part needs its own good record;
    where ``whole`` (every dealt part tested), all name the same ``collected`` count and their
    ``kept`` counts add up to it: every test ran once, none left out."""
    counts: list[tuple[int, int]] = []
    for part in parts:
        name = _record_name(group, part)
        if name not in files:
            return f"part {part}: tested with no record of its share of the tests"
        found, why = read_record(files[name], part)
        if found is None:
            return f"{name}: {why}"
        counts.append(found)
    if not whole:
        return None
    collected = {item[0] for item in counts}
    if len(collected) != 1:
        return "the parts' records name different collected counts"
    total, kept = collected.pop(), sum(item[1] for item in counts)
    if kept != total:
        return f"the parts kept {kept} tests of the {total} collected, not each test once"
    return None


def check_record(part: object, content: object) -> tuple[bool, str]:
    """An early warning's own record: good where it is a good record of this dealt part of
    ``PARTS`` and keeps at least one test; else False and why."""
    if not isinstance(part, str) or split(part) is None:
        return False, f"part {part!r} is not a dealt part of PARTS and keeps no record"
    found, why = read_record(content, part)
    if found is None:
        return False, why
    collected, kept = found
    if kept < 1:
        return False, f"part {part} kept no test of the {collected} collected"
    return True, f"part {part} kept {kept} tests of the {collected} collected"


def gate(selection_result: str, outputs: Mapping[str, str]) -> str:
    """The selection as the later jobs read it: ``documents_only``, ``refused`` or ``run``;
    ``broken`` where the selection failed or its outputs are not exactly one ``true``."""
    names = ("documents_only", "refused", "run")
    if selection_result != "success" or not isinstance(outputs, Mapping):
        return "broken"
    values = [outputs.get(name) for name in names]
    if any(value not in ("true", "false") for value in values) or values.count("true") != 1:
        return "broken"
    return names[values.index("true")]


def gather(
    group: str,
    results: Mapping[str, str],
    marker_ok: bool,
    marker_run: int | None,
    marker_digest: str | None,
    files: Mapping[str, str | None],
) -> tuple[str, str]:
    """A per-version job's case: ``tested`` (the floors follow), ``confirmed``, ``mixed`` or
    ``failed``, with its message. Any doubt fails it; it never passes for a part that did not."""
    if group not in GROUPS:
        return "failed", f"unknown group {group!r}"
    if not _success(results, "parts", "page", "browser"):
        return "failed", "the parts, the page or the browser did not succeed"
    if not isinstance(files, Mapping) or not all(isinstance(name, str) for name in files):
        return "failed", "the parts' files could not be read"
    expected = {f"{kind}{group}-{part}" for kind in ("coverage.", "confirmed.") for part in PARTS}
    expected |= {f"installed.{group}-{part}.txt" for part in PARTS}
    expected |= {_record_name(group, part) for part in DEALT}
    for name in files:
        if _base_name(name).startswith(_KINDS) and name not in expected:
            return "failed", f"{name}: not from this version's parts"
    cases: list[str] = []
    for part in PARTS:
        coverage = f"coverage.{group}-{part}" in files
        confirmed = f"confirmed.{group}-{part}" in files
        if confirmed and _record_name(group, part) in files:
            return "failed", f"{_record_name(group, part)}: a record beside a confirmed file"
        if coverage and not confirmed:
            cases.append("tested")
        elif confirmed and not coverage and f"installed.{group}-{part}.txt" not in files:
            cases.append("confirmed")
        else:
            return "failed", f"part {part}: neither tested nor confirmed, or both"
    tested = [part for part, case in zip(PARTS, cases, strict=True) if case == "tested"]
    whole = len(tested) == len(PARTS)
    problem = _records_problem(group, files, [part for part in tested if part in DEALT], whole)
    if problem is not None:
        return "failed", problem
    if whole:
        return "tested", "all parts tested, each test once"
    if all(case == "confirmed" for case in cases):
        confirmed_files = {
            name: files[name] for name in files if _base_name(name).startswith("confirmed.")
        }
        if confirmed_ok(group, marker_ok, marker_run, marker_digest, confirmed_files):
            return "confirmed", f"passed in full by run {marker_run}"
        return "failed", "the confirmed files do not name the accepted marker"
    return "mixed", _MIXED


def verdict(
    selection_result: str, outputs: Mapping[str, str], results: Mapping[str, str]
) -> tuple[bool, str]:
    """``Tests – full set``: pass for documents only, or for a run where every job succeeded;
    fail for a refusal, a broken selection, or any job not ``success``."""
    outcome = gate(selection_result, outputs)
    if outcome == "documents_only":
        return True, "documents only"
    if outcome == "refused":
        return False, "main takes pull requests from qas only"
    if outcome != "run":
        return False, "the selection failed or its outputs are not exactly one true"
    if _success(results, "parts", "page", "browser", "ha", "ha-minimum"):
        return True, "the full set passed"
    return False, "a job of the full set did not succeed"


# The marker a passing run writes.


def _installed(content: object, group: str, part: str) -> tuple[str, dict[str, str]] | None:
    """An installed file's digest and list, where its digest is the fingerprint of its own list
    and its group and part, where named, are these; else None."""
    if not isinstance(content, str):
        return None
    headers: dict[str, list[str]] = {}
    for line in content.split("\n"):
        key, colon, value = line.removeprefix("# ").partition(":")
        if line.startswith("# ") and colon:
            headers.setdefault(key.strip(), []).append(value.strip())
    digests = headers.get("digest", [])
    if len(digests) != 1 or _digest(digests[0]) is None:
        return None
    if any(value != group for value in headers.get("group", [])):
        return None
    if any(value != part for value in headers.get("part", [])):
        return None
    parsed = packages(content)
    if parsed is None or fingerprint(content) != digests[0]:
        return None
    return digests[0], parsed


def build_marker(
    *,
    tree: str,
    commit: str,
    run_id: int,
    run_attempt: int,
    event: str,
    run_date: datetime.datetime,
    marker_ok: bool,
    accepted_evidence: datetime.datetime | None,
    results: Mapping[str, str],
    files: Mapping[str, str | None],
) -> tuple[dict[str, object] | None, str]:
    """The marker's content where every Python job (each part of ``PARTS``, in both versions)
    tested and passed, each version's digests agree and its parts' records show every test run
    once; else None and why (no marker is a cost, never less tested)."""
    page_confirmed = marker_ok is not False
    if page_confirmed and _aware(accepted_evidence) is None:
        return None, "the page's jobs confirmed with no accepted marker"
    if not _success(results, "parts", "page", "browser", "ha", "ha-minimum", "verdict"):
        return None, "a job did not succeed"
    if (
        _object_id(tree) is None
        or _object_id(commit) is None
        or _int(run_id) is None
        or _int(run_attempt) is None
        or _text(event) is None
        or _aware(run_date) is None
    ):
        return None, "the run's tree, commit, id, attempt, event or date could not be read"
    if not isinstance(files, Mapping) or not all(isinstance(name, str) for name in files):
        return None, "the parts' files could not be read"
    expected = {
        f"{kind}{group}-{part}{suffix}"
        for group in GROUPS
        for part in PARTS
        for kind, suffix in (("coverage.", ""), ("installed.", ".txt"))
    }
    expected |= {_record_name(group, part) for group in GROUPS for part in DEALT}
    for name in files:
        if _base_name(name).startswith("confirmed."):
            return None, f"{name}: a job confirmed rather than tested"
        if _base_name(name).startswith(_KINDS) and name not in expected:
            return None, f"{name}: not from the parts"
    groups: dict[str, object] = {}
    for group in GROUPS:
        found = [
            _installed(files.get(f"installed.{group}-{part}.txt"), group, part) for part in PARTS
        ]
        if any(item is None for item in found):
            return None, f"{group}: an installed list is missing, unreadable or wrong"
        digests = {item[0] for item in found if item is not None}
        first = found[0]
        if len(digests) != 1 or first is None:
            return None, f"{group}: the parts installed different packages"
        problem = _records_problem(group, files, DEALT, whole=True)
        if problem is not None:
            return None, f"{group}: {problem}"
        groups[group] = {
            "digest": first[0],
            "packages": [f"{name}=={version}" for name, version in sorted(first[1].items())],
        }
    evidence = evidence_date(run_date, page_confirmed, accepted_evidence)
    if evidence is None or evidence > run_date:
        return None, "no evidence date, or one after the run"
    marker: dict[str, object] = {
        "version": 1,
        "tree": tree,
        "commit": commit,
        "run_id": run_id,
        "run_attempt": run_attempt,
        "event": event,
        "created": _format_time(run_date),
        "evidence_date": _format_time(evidence),
        "groups": groups,
    }
    return marker, f"marker written, evidence from {_format_time(evidence)}"


# The early warnings.


def _pyproject_pin(text: str) -> str | None:
    """The one ``vtherm-api==…`` pin of the dependency groups; None where absent, loose or two."""
    try:
        data = tomllib.loads(text)
    except ValueError:  # TOMLDecodeError too
        return None
    groups = data.get("dependency-groups")
    if not isinstance(groups, dict):
        return None
    versions: set[str] = set()
    for entries in groups.values():
        if not isinstance(entries, list):
            continue
        for item in entries:
            if not isinstance(item, str) or not _NAMES_PIN.match(item.strip()):
                continue
            match = _PIN.fullmatch(item.strip())
            if match is None:
                return None
            versions.add(match[1])
    return versions.pop() if len(versions) == 1 else None


def _action_pins(text: str) -> dict[str, str | None]:
    """VT's and SmartPI's commits from the test environment's ``fetch`` lines."""
    found: dict[str, set[str | None]] = {"versatile_thermostat": set(), "vtherm_smartpi": set()}
    for match in _FETCH.finditer(text):
        if match[1] in found:
            found[match[1]].add(_object_id(match[2]))
    return {key: next(iter(value)) if len(value) == 1 else None for key, value in found.items()}


def _lock_pin(text: str) -> str | None:
    """The dashboard SDK's installed version in the npm lock file."""
    data = _json(text)
    lock = data.get("packages") if isinstance(data, dict) else None
    entry = lock.get("node_modules/@vtherm/dashboard-sdk") if isinstance(lock, dict) else None
    version = entry.get("version") if isinstance(entry, dict) else None
    return version if isinstance(version, str) and _NPM_VERSION.fullmatch(version) else None


def _script_pin(text: str) -> str | None:
    """The dashboard zip's ``VERSION=`` in its bootstrap script."""
    values: set[str | None] = set()
    for match in _SCRIPT_VERSION.finditer(text):
        value = _SCRIPT_VALUE.fullmatch(match[1])
        values.add(value[2] if value else None)
    return values.pop() if len(values) == 1 else None


def pins_from(
    pyproject: str, action: str, lock: str, dashboard_script: str
) -> dict[str, str | None]:
    """The pins the early warnings compare: ``vtherm-api``, ``versatile_thermostat``,
    ``vtherm_smartpi``, ``dashboard-sdk``, ``dashboard``; each None where not found or malformed,
    so its warning runs."""
    actions = _action_pins(action) if isinstance(action, str) else {}
    return {
        "vtherm-api": _pyproject_pin(pyproject) if isinstance(pyproject, str) else None,
        "versatile_thermostat": actions.get("versatile_thermostat"),
        "vtherm_smartpi": actions.get("vtherm_smartpi"),
        "dashboard-sdk": _lock_pin(lock) if isinstance(lock, str) else None,
        "dashboard": _script_pin(dashboard_script) if isinstance(dashboard_script, str) else None,
    }


def newest_pypi(document: object) -> str | None:
    """The highest final or post release in PyPI's JSON that has a file not yanked; None where
    the document is malformed or nothing is left, so the warning runs."""
    if not isinstance(document, dict) or not isinstance(document.get("releases"), dict):
        return None
    best: tuple[tuple[int, ...], int] | None = None
    newest: str | None = None
    for version, files in document["releases"].items():
        if not isinstance(files, list) or not all(isinstance(item, dict) for item in files):
            return None
        match = _FINAL.fullmatch(version) if isinstance(version, str) else None
        if match is None or not files or all(item.get("yanked") is True for item in files):
            continue
        release = tuple(int(number) for number in match[1].split("."))
        while len(release) > 1 and release[-1] == 0:
            release = release[:-1]
        key = (release, -1 if match[2] is None else int(match[2]))
        if best is None or key > best:
            best, newest = key, version
    return newest


def differs(pins: Mapping[str, str | None], newest: Mapping[str, str | None]) -> dict[str, bool]:
    """Per pin, True where it or the newest is missing or empty, or they differ once a leading
    ``v`` is dropped."""
    result: dict[str, bool] = {}
    for key, pin in pins.items():
        latest = newest.get(key) if isinstance(newest, Mapping) else None
        if not isinstance(pin, str) or not pin or not isinstance(latest, str) or not latest:
            result[key] = True
        else:
            result[key] = pin.removeprefix("v") != latest.removeprefix("v")
    return result


def early_warnings(
    differ: Mapping[str, bool], event: Event, marker_ok: bool, mode: str | None
) -> dict[str, bool]:
    """Which early warnings run: all on the schedule and by hand unless ``if-newer``; those that
    differ on a pull request into ``main`` or with a marker; none otherwise. A key missing or not
    a bool counts as differing."""

    given: object = differ

    def changed(*keys: str) -> bool:
        if not isinstance(given, Mapping):
            return True
        return any(given.get(key, True) is not False for key in keys)

    compared = {
        "vtherm_api": changed("vtherm-api"),
        "vt_smartpi": changed("versatile_thermostat", "vtherm_smartpi"),
        "dashboard_sdk": changed("dashboard-sdk", "dashboard"),
    }
    every = dict.fromkeys(compared, True)
    if not isinstance(event, Event) or event.name == "schedule":
        return every
    if event.name == "workflow_dispatch":
        return compared if mode == "if-newer" else every
    if (event.name == "pull_request" and event.base == "main") or marker_ok is not False:
        return compared
    return dict.fromkeys(compared, False)


# The command line: it reads files and the environment variables named, prints ``name=value``
# lines for $GITHUB_OUTPUT and its messages to standard error and the step's summary.


def _say(message: str) -> None:
    """A message to standard error and, where GITHUB_STEP_SUMMARY names a file, to it."""
    print(message, file=sys.stderr)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        try:
            with open(summary, "a", encoding="utf-8") as handle:
                handle.write(message + "\n")
        except OSError as error:
            print(f"the step's summary could not be written: {error}", file=sys.stderr)


def _out(name: str, value: str | bool) -> None:
    if isinstance(value, bool):
        value = "true" if value else "false"
    print(f"{name}={value}")


def _read(path: str | None) -> str | None:
    """A file's text, or None where it is missing, unreadable or not UTF-8."""
    if not path:
        return None
    try:
        return Path(path).read_bytes().decode("utf-8")
    except OSError:
        return None
    except UnicodeDecodeError:
        return None


def _read_json(path: str | None) -> object:
    """A file's JSON, or None where it cannot be read."""
    return _json(_read(path))


def _read_runs(directory: str | None) -> dict[int, object]:
    """The runs the lookup fetched, ``run-<id>.json`` each; a file that cannot be read is left
    out, so its marker fails."""
    runs: dict[int, object] = {}
    if not directory:
        return runs
    try:
        paths = sorted(Path(directory).iterdir())
    except OSError:
        return runs
    for path in paths:
        match = _RUN_FILE.fullmatch(path.name)
        if match is not None:
            runs[int(match[1])] = _read_json(str(path))
    return runs


def _read_folder(directory: str | None) -> dict[str, str | None]:
    """The files under a downloaded folder by their path in it; the contents of the confirmed,
    installed and record files (None where unreadable), the others' left as None, unread."""
    files: dict[str, str | None] = {}
    if not directory or not Path(directory).is_dir():
        return files
    root = Path(directory)
    for path in sorted(root.rglob("*")):
        if path.is_file():
            name = path.relative_to(root).as_posix()
            wanted = _base_name(name).startswith(("confirmed.", "installed.", "record."))
            files[name] = _read(str(path)) if wanted else None
    return files


def _number(raw: str | None) -> int | None:
    """A positive whole number of at most 18 digits from the command line or the environment;
    else None."""
    if raw is None or not re.fullmatch(_DIGITS, raw):
        return None
    return _int(int(raw))


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC).replace(microsecond=0)


def _changed_files(event: Event, base_sha: str | None, before: str | None) -> list[str] | None:
    """The files a pull request or a push changed, a rename's both names; None on any doubt (no
    base, an all-zero or unknown ``before``, a git error) and where any path is neither added nor
    modified (deleted, a rename's old name, type-changed, unmerged): only files added or changed
    can be "documents only"; a file that is gone or has become something else may be one a
    document still links."""
    since = base_sha if event.name == "pull_request" else before
    if event.name not in ("pull_request", "push") or _object_id(since) is None or since is None:
        return None
    if set(since) == {"0"}:
        return None
    try:
        subprocess.run(
            ["git", "cat-file", "-e", f"{since}^{{commit}}"],
            capture_output=True,
            timeout=GIT_TIMEOUT,
            check=True,
        )
        done = subprocess.run(
            ["git", "diff", "--name-only", "--no-renames", "-z", since, "HEAD"],
            capture_output=True,
            timeout=GIT_TIMEOUT,
            check=True,
        )
        names = done.stdout.decode("utf-8")
        other = subprocess.run(
            ["git", "diff", "--name-only", "--no-renames", "--diff-filter=am", "-z", since, "HEAD"],
            capture_output=True,
            timeout=GIT_TIMEOUT,
            check=True,
        )
        not_added_or_modified = other.stdout.decode("utf-8")
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError) as error:
        _say(f"the changed files could not be read: {error}")
        return None
    if any(not_added_or_modified.split("\0")):
        return None
    return [name for name in names.split("\0") if name]


def _command_select(args: argparse.Namespace) -> int:
    now = _now()
    repository = _number(args.repository_id)
    event = Event(
        name=args.event or "",
        base=args.base or None,
        head_branch=args.head_branch or None,
        head_repository_id=_number(args.head_repository_id),
        repository_id=repository if repository is not None else 0,
    )
    accepted: Marker | None = None
    if repository is not None and _object_id(args.tree) is not None:
        runs = _read_runs(args.runs)
        candidate = pick_marker(_read_json(args.artifacts), runs, args.tree, repository, now)
        accepted = accept_marker(candidate, _read_json(args.marker), args.tree, now)
    files = _changed_files(event, args.base_sha, args.before)
    selection = select(event, files, accepted is not None, args.switch)
    _say(f"What to run: {selection.reason}.")
    marker = accepted if selection.marker_ok else None
    _out("documents_only", selection.documents_only)
    _out("refused", selection.refused)
    _out("run", selection.run)
    _out("marker_ok", marker is not None)
    _out("marker_run", str(marker.run_id) if marker else "")
    _out("marker_evidence_date", _format_time(marker.evidence_date) if marker else "")
    _out("digest_ha", marker.digests["ha"] if marker else "")
    _out("digest_ha_minimum", marker.digests["ha-minimum"] if marker else "")
    _out("packages_ha", encode(marker.packages["ha"]) if marker else "")
    _out("packages_ha_minimum", encode(marker.packages["ha-minimum"]) if marker else "")
    _out("started", _format_time(now))
    return 0


def _command_pick(args: argparse.Namespace) -> int:
    repository = _number(args.repository_id)
    candidate = None
    if repository is not None:
        runs = _read_runs(args.runs)
        candidate = pick_marker(_read_json(args.artifacts), runs, args.tree, repository, _now())
    _out("marker_run", str(candidate.run_id) if candidate else "")
    return 0


def _marker_env(group: str) -> tuple[bool, int | None, str | None]:
    """The selection's ``marker_ok``, its run and this group's digest, from the environment."""
    digest = (os.environ.get(DIGEST_ENV[group]) or None) if group in GROUPS else None
    return (
        os.environ.get("MARKER_OK") == "true",
        _number(os.environ.get("MARKER_RUN")),
        digest,
    )


def _command_compare(args: argparse.Namespace) -> int:
    group, part = args.group, args.part
    marker_ok, marker_run, marker_digest = _marker_env(group)
    listing = _read(args.freeze)
    digest = fingerprint(listing)
    installed = packages(listing)
    image_os, image_version = os.environ.get("ImageOS"), os.environ.get("ImageVersion")  # noqa: SIM112
    image = f"{image_os} {image_version}" if image_os and image_version else "unknown"
    python = platform.python_version()
    out_dir = Path(args.out_dir)
    is_same = same(marker_ok, marker_digest, digest) and marker_run is not None
    if is_same:
        record = {
            "group": group,
            "part": part,
            "marker_run": marker_run,
            "digest": digest,
            "python": python,
            "image": image,
        }
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"confirmed.{group}-{part}").write_text(json.dumps(record) + "\n", "utf-8")
            _say(f"{group}, part {part}: the packages of run {marker_run}; tests confirmed.")
        except OSError as error:
            _say(f"the confirmed file could not be written ({error}): the tests run")
            is_same = False
    if not is_same and digest is not None and installed is not None:
        lines = [f"# group: {group}", f"# part: {part}", f"# digest: {digest}"]
        lines += [f"# python: {python}", f"# image: {image}"]
        lines += [f"{name}=={version}" for name, version in sorted(installed.items())]
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"installed.{group}-{part}.txt").write_text("\n".join(lines) + "\n", "utf-8")
    if not is_same:
        _say(f"{group}, part {part}: the tests run.")
        if marker_ok:
            _report_changes(group, installed)
    _out("same", is_same)
    return 0


def _report_changes(group: str, installed: dict[str, str] | None) -> None:
    """Which packages differ from the marker's, printed by a job that tests although a marker
    exists."""
    listed = os.environ.get(PACKAGES_ENV[group], "") if group in GROUPS else ""
    marker = packages("\n".join(listed.split()))
    if marker is None or installed is None:
        _say("The marker's list or this job's could not be read.")
        return
    for name, before, now in package_changes(marker, installed):
        _say(f"- {name}: marker {before or 'none'}, installed {now or 'none'}")


def _command_split(args: argparse.Namespace) -> int:
    # Its one output is the value pytest's --part takes, alone on its line, not a name=value line
    # for $GITHUB_OUTPUT: the tests step reads it as "$(… split --part="$PART")".
    dealt = split(args.part)
    if dealt is None:
        _say(f"part {args.part!r} is not a dealt part of PARTS: no K/N for it.")
        return 1
    print(dealt)
    return 0


def _command_check_record(args: argparse.Namespace) -> int:
    good, message = check_record(args.part, _read(args.record))
    if good:
        _say(f"The part's record: {message}.")
        return 0
    _say(f"The part's record fails: {message}.")
    return 1


def _outputs(args: argparse.Namespace) -> dict[str, str]:
    names = ("documents_only", "refused", "run")
    return {name: getattr(args, name) for name in names if getattr(args, name) is not None}


def _command_gate(args: argparse.Namespace) -> int:
    outcome = gate(args.selection_result or "", _outputs(args))
    if outcome == "refused":
        _say("main takes pull requests from qas only.")
    elif outcome == "broken":
        _say("The selection failed or its outputs are not exactly one true.")
    elif outcome == "documents_only":
        _say("Documents only: tests skipped.")
    _out("outcome", outcome)
    return 0 if outcome in ("documents_only", "run") else 1


def _command_gather(args: argparse.Namespace) -> int:
    marker_ok, marker_run, marker_digest = _marker_env(args.group)
    results = {"parts": args.parts_result, "page": args.page_result, "browser": args.browser_result}
    case, message = gather(
        args.group, results, marker_ok, marker_run, marker_digest, _read_folder(args.dir)
    )
    _say(f"{args.group}: {message}.")
    _out("case", case)
    return 0 if case in ("tested", "confirmed") else 1


def _command_verdict(args: argparse.Namespace) -> int:
    results = {
        "parts": args.parts_result,
        "page": args.page_result,
        "browser": args.browser_result,
        "ha": args.ha_result,
        "ha-minimum": args.ha_minimum_result,
    }
    passed, message = verdict(args.selection_result or "", _outputs(args), results)
    _say(f"Tests – full set: {message}.")
    return 0 if passed else 1


def _command_write_marker(args: argparse.Namespace) -> int:
    written = False
    try:
        run_date = _parse_time(args.run_date)
        evidence_raw = os.environ.get("MARKER_EVIDENCE_DATE", "")
        accepted = _parse_time(evidence_raw) if evidence_raw else None
        run_id, run_attempt = _number(args.run_id), _number(args.run_attempt)
        if run_date is None or run_id is None or run_attempt is None:
            reason = "the run's date, id or attempt could not be read"
        elif evidence_raw and accepted is None:
            reason = "the accepted marker's evidence date could not be read"
        else:
            marker, reason = build_marker(
                tree=args.tree or "",
                commit=args.commit or "",
                run_id=run_id,
                run_attempt=run_attempt,
                event=args.event or "",
                run_date=run_date,
                marker_ok=os.environ.get("MARKER_OK") != "false",
                accepted_evidence=accepted,
                results={
                    "parts": args.parts_result,
                    "page": args.page_result,
                    "browser": args.browser_result,
                    "ha": args.ha_result,
                    "ha-minimum": args.ha_minimum_result,
                    "verdict": args.verdict_result,
                },
                files=_read_folder(args.dir),
            )
            if marker is not None:
                out = Path(args.out)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(json.dumps(marker, indent=2) + "\n", "utf-8")
                written = True
    except Exception as error:  # no marker is a cost, not a failure: said, never hidden
        reason = f"the marker could not be written: {error!r}"
        written = False
    if written:
        _say(f"Full set passed: {reason}.")
    else:
        _say(f"No marker: {reason}.")
    _out("written", written)
    return 0


def _command_compare_upstream(args: argparse.Namespace) -> int:
    try:
        warnings = _compare_upstream(args)
    except Exception as error:  # the comparison failed: every early warning runs, said here
        _say(f"The comparison failed ({error!r}): every early warning runs.")
        warnings = dict.fromkeys(("vtherm_api", "vt_smartpi", "dashboard_sdk"), True)
    for name, value in warnings.items():
        _out(name, value)
    return 0


def _compare_upstream(args: argparse.Namespace) -> dict[str, bool]:
    """The pins against the newest releases, and which early warnings run."""
    pins = pins_from(
        _read(args.pyproject) or "",
        _read(args.action) or "",
        _read(args.lock) or "",
        _read(args.dashboard_script) or "",
    )
    fetched = _read_json(args.newest)
    newest: dict[str, str | None] = {"vtherm-api": newest_pypi(_read_json(args.pypi))}
    for key in UPSTREAM[1:]:
        value = fetched.get(key) if isinstance(fetched, dict) else None
        newest[key] = value if isinstance(value, str) else None
    differ = differs(pins, newest)
    for key in UPSTREAM:
        state = "differs or could not be compared" if differ[key] else "the same"
        _say(f"{key}: pinned {pins[key] or 'unknown'}, newest {newest[key] or 'unknown'}: {state}")
    event = Event(args.event or "", args.base or None, None, None, 0)
    marker_ok = args.marker_ok not in ("false", "", None)
    return early_warnings(differ, event, marker_ok, args.mode)


def _parser() -> argparse.ArgumentParser:
    # The workflow passes every value as --name=value, so an empty value or one that begins with
    # a dash is still a value. Only the full option names are taken: no abbreviation.
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0] if __doc__ else None, allow_abbrev=False
    )
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name: str, *options: str) -> argparse.ArgumentParser:
        command = commands.add_parser(name, allow_abbrev=False)
        for option in options:
            command.add_argument(option)
        return command

    results = ("--parts-result", "--page-result", "--browser-result")
    outputs = ("--documents-only", "--refused", "--run")
    add(
        "select",
        "--event",
        "--base",
        "--head-branch",
        "--head-repository-id",
        "--repository-id",
        "--tree",
        "--base-sha",
        "--before",
        "--switch",
        "--artifacts",
        "--runs",
        "--marker",
    )
    add("pick", "--artifacts", "--runs", "--repository-id", "--tree")
    compare = add("compare", "--freeze")
    compare.add_argument("--out-dir", required=True)
    compare.add_argument("--group", required=True, choices=GROUPS)
    compare.add_argument("--part", required=True, choices=PARTS)
    add("split", "--part")
    add("check-record", "--part", "--record")
    add("gate", "--selection-result", *outputs)
    gather_command = add("gather", "--dir", *results)
    gather_command.add_argument("--group", required=True, choices=GROUPS)
    add("verdict", "--selection-result", *outputs, *results, "--ha-result", "--ha-minimum-result")
    write = add(
        "write-marker",
        "--dir",
        "--tree",
        "--commit",
        "--run-id",
        "--run-attempt",
        "--event",
        "--run-date",
        *results,
        "--ha-result",
        "--ha-minimum-result",
        "--verdict-result",
    )
    write.add_argument("--out", required=True)
    add(
        "compare-upstream",
        "--pyproject",
        "--action",
        "--lock",
        "--dashboard-script",
        "--pypi",
        "--newest",
        "--event",
        "--base",
        "--marker-ok",
        "--mode",
    )
    return parser


_COMMANDS = {
    "select": _command_select,
    "pick": _command_pick,
    "compare": _command_compare,
    "split": _command_split,
    "check-record": _command_check_record,
    "gate": _command_gate,
    "gather": _command_gather,
    "verdict": _command_verdict,
    "write-marker": _command_write_marker,
    "compare-upstream": _command_compare_upstream,
}


def main(argv: Sequence[str] | None = None) -> int:
    """Run one sub-command; its outputs on standard output, its messages on standard error."""
    args = _parser().parse_args(None if argv is None else list(argv))
    return _COMMANDS[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
