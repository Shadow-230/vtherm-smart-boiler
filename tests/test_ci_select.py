"""W37.3: the script that decides which tests GitHub runs (``scripts/ci_select.py``).

Written from the plan's "The script's interface (W37.3)" and "The tests"
(``docs/en/development/plans/plan-w37-ci-stages.md``), not from the script. The outcome every
negative test asserts is CI's equivalent of control's: doubt never makes less run — the full set
(``run`` with ``marker_ok`` false, ``same`` false, not documents only), a warning that runs, a
refusal or a failed gathering, never a confirmation. All names, ids, versions and digests below are
invented.

The script is loaded by path, as ``tests/test_release.py`` loads ``release.py``, inside the ``ci``
fixture: a missing script fails these tests, never the collection of the others.
"""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Callable, Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/ci_select.py"
UTC = dt.UTC

# --- loading the script --------------------------------------------------------------------


def _load_script() -> Any:
    import importlib.util

    name = "vtherm_smart_boiler_ci_select_script"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # its dataclasses look their module up there
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


@pytest.fixture
def ci() -> Any:
    assert SCRIPT.is_file(), "scripts/ci_select.py is missing"
    return _load_script()


needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")

# --- invented data and builders ------------------------------------------------------------

MISSING: Any = object()
NOW = dt.datetime(2026, 12, 20, 12, 0, 0, tzinfo=UTC)
CREATED = NOW - dt.timedelta(hours=1)
EVIDENCE = NOW - dt.timedelta(hours=2)
REPO_ID = 4242
FORK_ID = 9999
RUN_ID = 777
ART_ID = 55
TREE = "0123456789abcdef0123456789abcdef01234567"
OTHER_TREE = "fedcba9876543210fedcba9876543210fedcba98"
COMMIT = "89abcdef0123456789abcdef0123456789abcdef"
WORKFLOW = ".github/workflows/tests.yml"
GROUP_NAMES = ("ha", "ha-minimum")
# W52-Q1 (a): the core tests and six parts of the others (plan-w52-six-parts.md).
PART_NAMES = ("core", "1", "2", "3", "4", "5", "6")
DEALT = PART_NAMES[1:]  # the parts dealt by `--part K/N`, each with its record
LAST = PART_NAMES[-1]
BEYOND = str(len(DEALT) + 1)  # a part the count does not hold
COLLECTED = 61  # the tests every part collected before they were dealt (invented)
LISTS = {
    "ha": ["alpha==1.0", "beta==2.0.1", "gamma-delta==3.1+cpu"],
    "ha-minimum": ["alpha==0.9", "beta==2.0.1", "epsilon==5"],
}
CODE = ["custom_components/vtherm_smart_boiler/climate.py"]
# Documents no test reads: since DC5 only the pictures (the list's one pattern).
DOCS = ["docs/images/boiler/screen.png", "docs/images/a.png"]
# Every Markdown file is read by `tests/test_docs.py`, so each changes the tests' run.
FORMER_MEMBERS = [
    "docs/en/development/plan.md",
    "docs/en/development/plans/plan-w37-ci-stages.md",
    "docs/pl/development/plans/plan-dc-docs-corrections.md",
    "docs/en/testing/reports/unreleased.md",
    "docs/pl/testing/reports/0.2.7.md",
    "docs/en/technical/technical.md",
    "docs/pl/technical/technical.md",
    "docs/en/README.md",
    "docs/pl/README.md",
    "README.md",
    "README.pl.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "devenv/README.md",
]


def ts(moment: dt.datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def norm_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def digest_of(lines: Iterable[str]) -> str:
    """The plan's fingerprint, written here independently of the script."""
    pairs = sorted((norm_name(n), v) for n, _, v in (line.partition("==") for line in lines))
    body = "".join(f"{n}=={v}\n" for n, v in pairs)
    return hashlib.sha256(body.encode()).hexdigest()


DIGESTS = {group: digest_of(lines) for group, lines in LISTS.items()}


def good_marker(
    *,
    tree: str = TREE,
    created: dt.datetime = CREATED,
    evidence: dt.datetime = EVIDENCE,
    **over: Any,
) -> dict[str, Any]:
    marker: dict[str, Any] = {
        "version": 1,
        "tree": tree,
        "commit": COMMIT,
        "run_id": RUN_ID,
        "run_attempt": 1,
        "event": "pull_request",
        "created": ts(created),
        "evidence_date": ts(evidence),
        "groups": {
            group: {"digest": DIGESTS[group], "packages": sorted(LISTS[group])}
            for group in GROUP_NAMES
        },
    }
    marker.update(over)
    return marker


def good_entry(
    *, tree: str = TREE, created: dt.datetime = CREATED, art_id: int = ART_ID
) -> dict[str, Any]:
    return {
        "id": art_id,
        "name": f"full-set-{tree}",
        "expired": False,
        "created_at": ts(created),
        "size_in_bytes": 1234,
        "workflow_run": {
            "id": RUN_ID,
            "repository_id": REPO_ID,
            "head_repository_id": REPO_ID,
        },
    }


def good_run(*, run_id: int = RUN_ID, attempt: int = 1) -> dict[str, Any]:
    return {"id": run_id, "path": WORKFLOW, "run_attempt": attempt, "status": "completed"}


def set_key(target: dict[str, Any], key: str, value: Any) -> None:
    if value is MISSING:
        target.pop(key, None)
    else:
        target[key] = value


def entry_set(key: str, value: Any = MISSING) -> Callable[..., None]:
    return lambda entry, run, runs: set_key(entry, key, value)


def wrun_set(key: str, value: Any = MISSING) -> Callable[..., None]:
    return lambda entry, run, runs: set_key(entry["workflow_run"], key, value)


def run_set(key: str, value: Any = MISSING) -> Callable[..., None]:
    return lambda entry, run, runs: set_key(run, key, value)


def pick(
    ci: Any,
    entries: list[Any] | None = None,
    runs: Any = MISSING,
    *,
    tree: str = TREE,
    now: dt.datetime = NOW,
    artifacts: Any = MISSING,
) -> Any:
    if entries is None:
        entries = [good_entry()]
    if runs is MISSING:
        runs = {RUN_ID: good_run()}
    if artifacts is MISSING:
        artifacts = {"total_count": len(entries), "artifacts": entries}
    return ci.pick_marker(artifacts, runs, tree, REPO_ID, now)


def candidate(ci: Any, *, attempt: int = 1, created: dt.datetime = CREATED) -> Any:
    return ci.Candidate(artifact_id=ART_ID, run_id=RUN_ID, created_at=created, run_attempt=attempt)


def accept(ci: Any, marker: Any, *, cand: Any = MISSING, now: dt.datetime = NOW) -> Any:
    if cand is MISSING:
        cand = candidate(ci)
    return ci.accept_marker(cand, marker, TREE, now)


def make_event(
    ci: Any,
    name: str = "pull_request",
    base: str | None = "qas",
    head: str | None = "claude/topic",
    head_repo: int | None = REPO_ID,
    repo: int = REPO_ID,
) -> Any:
    return ci.Event(
        name=name,
        base=base,
        head_branch=head,
        head_repository_id=head_repo,
        repository_id=repo,
    )


def listing(lines: Iterable[str]) -> str:
    return "\n".join(lines) + "\n"


def installed_text(group: str, part: str, lines: Iterable[str], digest: str | None = None) -> str:
    own = digest if digest is not None else digest_of(lines)
    header = [
        f"# group: {group}",
        f"# part: {part}",
        f"# digest: {own}",
        "# python: 3.14.11",
        "# image: ubuntu24 20261215.1",
    ]
    return listing([*header, *sorted(lines)])


def confirmed_text(
    group: str, part: str, run: Any = RUN_ID, digest: Any = None, **over: Any
) -> str:
    body: dict[str, Any] = {
        "group": group,
        "part": part,
        "marker_run": run,
        "digest": DIGESTS[group] if digest is None else digest,
        "python": "3.14.11",
        "image": "ubuntu24 20261215.1",
    }
    body.update(over)
    return json.dumps(body)


def confirmed_files(group: str, **kw: Any) -> dict[str, str | None]:
    return {f"confirmed.{group}-{part}": confirmed_text(group, part, **kw) for part in PART_NAMES}


def kept_of(index: int, count: int, collected: int = COLLECTED) -> int:
    """How many of `collected` tests part `index` of `count` keeps: every count-th from the
    index-th (written here from the plan, not from `tests/parts.py`)."""
    return len(range(index - 1, collected, count))


def record_text(
    part: str,
    *,
    spec: Any = None,
    collected: Any = COLLECTED,
    kept: Any = MISSING,
    **over: Any,
) -> str:
    """A part's record as the tests step leaves it: `{"part": "K/N", "collected", "kept"}`, N the
    number of parts beside the core, kept that part's share of the collected tests."""
    count = len(DEALT)
    body: dict[str, Any] = {
        "part": f"{part}/{count}" if spec is None else spec,
        "collected": collected,
        "kept": kept_of(int(part), count) if kept is MISSING else kept,
    }
    body.update(over)
    return json.dumps(body)


def record_name(group: str, part: str) -> str:
    return f"record.{group}-{part}.json"


def record_files(group: str, parts: Iterable[str] = DEALT) -> dict[str, str | None]:
    return {record_name(group, part): record_text(part) for part in parts}


def coverage_files(group: str) -> dict[str, str | None]:
    files: dict[str, str | None] = {}
    for part in PART_NAMES:
        files[f"coverage.{group}-{part}"] = "binary coverage data"
        files[f"installed.{group}-{part}.txt"] = installed_text(group, part, LISTS[group])
    files.update(record_files(group))
    return files


def both_groups_tested() -> dict[str, str | None]:
    return {**coverage_files("ha"), **coverage_files("ha-minimum")}


GOOD_RESULTS = {"parts": "success", "page": "success", "browser": "success"}
ALL_RESULTS = {**GOOD_RESULTS, "ha": "success", "ha-minimum": "success", "verdict": "success"}


def one_true(which: str) -> dict[str, str]:
    return {k: ("true" if k == which else "false") for k in ("documents_only", "refused", "run")}


# --- the constants -------------------------------------------------------------------------


def test_constants(ci: Any) -> None:
    """The contract's constants: the groups, the parts (W52-Q1: the core and six), the
    workflow's path, the 7 days."""
    assert tuple(ci.GROUPS) == GROUP_NAMES
    assert tuple(ci.PARTS) == PART_NAMES
    assert PART_NAMES == ("core", *(str(k) for k in range(1, 7)))
    assert ci.WORKFLOW_PATH == WORKFLOW
    assert ci.MAX_AGE == dt.timedelta(days=7)


PICTURE_SUFFIXES = (".png", ".svg", ".jpg", ".jpeg", ".gif", ".webp")
# Names the list must never take as a picture: whatever the pattern's text, each runs the tests.
NOT_PICTURES = [
    # A name that is only the suffix names no picture: doubt, so the tests run.
    "docs/images/.png",
    "docs/images/sub/.svg",
    "docs/images/README.md",
    "docs/images/sub/x.md",
    "docs/images/no-extension",
    "docs/images/a b",
    "docs/images/.hidden",
    "docs/images/sub/.hidden",
    "docs/images/a.PNG",
    "docs/images/a.Png",
    "docs/images/a.JPG",
    "docs/images/a.JPEG",
    "docs/images/a.png.md",
    "docs/images/a.svg.md",
    "docs/images/a.png~",
    "docs/images/a.png.bak",
    "docs/images/a.pngx",
    "docs/images/a.svgz",
    "docs/images/a.jpegx",
    "docs/images/a.webp2",
    "docs/images/a.png.",
    "docs/images/apng",
    "docs/images/png",
    "docs/images/a.bmp",
    "docs/images/a.tiff",
    "docs/images/a.ico",
    "docs/images/a.pdf",
    "docs/images/a.py",
    "docs/images/a.json",
    "docs/images/sub/a.txt",
]


def _no_test_reads_patterns(ci: Any) -> list[str]:
    return [getattr(p, "pattern", p) for p in ci.NO_TEST_READS]


def test_no_test_reads_list(ci: Any) -> None:
    """The list of documents no test reads is exactly one full-match pattern, and it names the
    pictures by file type: the six suffixes under `docs/images/`, at any depth, and nothing else.
    Every Markdown document is read by the documents' test (DC5, DC-D10 (a)). Asserted on
    behaviour, not on the pattern's text."""
    patterns = _no_test_reads_patterns(ci)
    assert len(patterns) == 1
    pattern = patterns[0]
    for suffix in PICTURE_SUFFIXES:
        for path in (
            f"docs/images/a{suffix}",
            f"docs/images/boiler/screen{suffix}",
            f"docs/images/deep/er/still{suffix}",
            f"docs/images/a b{suffix}",
            f"docs/images/.hidden{suffix}",
        ):
            assert re.fullmatch(pattern, path), path
    for path in NOT_PICTURES:
        assert not re.fullmatch(pattern, path), path
    for path in ("docs/images", "docs/images/", "docs/en/a.png", "a.png", "images/a.png", ""):
        assert not re.fullmatch(pattern, path), path


def test_groups_are_the_dependency_groups_of_pyproject(ci: Any) -> None:
    """GROUPS names groups that exist in pyproject.toml, and the workflow file exists."""
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    for group in ci.GROUPS:
        assert group in pyproject["dependency-groups"]
    assert (ROOT / ci.WORKFLOW_PATH).is_file()


# --- documents_only ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        "docs/images/a.png",
        "docs/images/boiler/screen.png",
        "docs/images/deep/er/still.jpg",
        "docs/images/a.svg",
        "docs/images/a.jpg",
        "docs/images/a.jpeg",
        "docs/images/a.gif",
        "docs/images/sub/a.webp",
        "docs/images/.hidden.png",
        "docs/images/a b.png",
        "docs/images/a.png.png",
        "docs/images/a.md.png",
    ],
)
def test_documents_no_test_reads_are_documents_only(ci: Any, path: str) -> None:
    """Positive: a change to a picture alone — a name under `docs/images/` that ends in one of the
    six picture suffixes, the one thing no test reads — runs no test."""
    assert ci.documents_only([path]) is True


def test_many_documents_no_test_reads_together(ci: Any) -> None:
    """Positive: several pictures together are documents only."""
    assert ci.documents_only(["docs/images/a.png", "docs/images/sub/b.svg"]) is True
    every = [f"docs/images/p{n}{s}" for n, s in enumerate(PICTURE_SUFFIXES)]
    assert ci.documents_only(every) is True
    for event in ("pull_request", "push"):
        sel = ci.select(make_event(ci, event, "qas", "claude/t", REPO_ID), every, False, None)
        assert sel.documents_only is True
        assert sel.run is False


@pytest.mark.parametrize("path", NOT_PICTURES)
def test_a_file_in_the_pictures_folder_that_is_no_picture_runs_the_tests(
    ci: Any, path: str
) -> None:
    """Negative: the pictures are named by file type, not by folder. A Markdown file under
    `docs/images/` (the documents' test reads it), a file with no extension, a hidden file without a
    picture ending, an upper-case ending, a picture's name with something after the suffix
    (`a.png.md`, `a.png~`, `a.pngx`) or a type not in the list runs the tests — alone, beside a real
    picture, in either order, and at the selection on both paths that decide it."""
    assert ci.documents_only([path]) is False
    assert ci.documents_only(["docs/images/a.png", path]) is False
    assert ci.documents_only([path, "docs/images/a.png"]) is False
    assert ci.documents_only([path, path]) is False
    for event in ("pull_request", "push"):
        for files in ([path], ["docs/images/a.png", path], [path, "docs/images/a.png"]):
            sel = ci.select(make_event(ci, event, "qas", "claude/t", REPO_ID), files, False, None)
            assert sel.run is True, (event, files)
            assert sel.documents_only is False, (event, files)
            assert sel.refused is False, (event, files)


@pytest.mark.parametrize("path", FORMER_MEMBERS)
def test_a_former_member_of_the_list_alone_now_runs_the_tests(ci: Any, path: str) -> None:
    """Negative: each document the old list covered — a plan, a report, the technical document in
    each language, a map, the READMEs, `CLAUDE.md`, `CONTRIBUTING.md`, the devenv README — is read
    by the documents' test now, so alone it is not documents only."""
    assert ci.documents_only([path]) is False


@pytest.mark.parametrize("path", FORMER_MEMBERS)
@pytest.mark.parametrize("event", ["pull_request", "push"])
def test_a_former_member_alone_runs_the_tests_at_the_selection(
    ci: Any, path: str, event: str
) -> None:
    """Negative, at the selection's level: a pull request into qas or a push to qas that changes
    only such a document runs the tests (run, not documents only, not refused)."""
    sel = ci.select(make_event(ci, event, "qas", "claude/t", REPO_ID), [path], False, None)
    assert sel.run is True
    assert sel.documents_only is False
    assert sel.refused is False


@pytest.mark.parametrize("path", FORMER_MEMBERS)
def test_a_picture_with_a_markdown_file_runs_the_tests(ci: Any, path: str) -> None:
    """Negative: a picture beside any Markdown file (either order) is not documents only."""
    assert ci.documents_only(["docs/images/a.png", path]) is False
    assert ci.documents_only([path, "docs/images/a.png"]) is False
    sel = ci.select(
        make_event(ci, "pull_request", "qas", "claude/t", REPO_ID),
        ["docs/images/a.png", path],
        False,
        None,
    )
    assert sel.run is True
    assert sel.documents_only is False


@pytest.mark.parametrize(
    "path",
    [
        "docs/images",
        "docs/images/",
        "xdocs/images/a.png",
        "docs/imagesx/a.png",
        "docs/image/a.png",
        "docs/Images/a.png",
        "docs/en/images/a.png",
        "/docs/images/a.png",
        "./docs/images/a.png",
        "docs/images/../x.md",
        "docs/images/../README.md",
        "docs/images/./a.png",
        "docs/images//a.png",
        "docs//images/a.png",
        "docs/images/a.png/",
        " docs/images/a.png",
        "docs/images/a.png ",
        "docs/images/a.png\n",
        "docs\\images\\a.png",
        "",
    ],
)
def test_a_path_that_only_looks_like_a_picture_runs_the_tests(ci: Any, path: str) -> None:
    """Negative: the list's one pattern is matched in full and the path must be clean — a bare
    folder, a prefixed or misspelt one, a `..` that leaves it, an empty segment or name is not a
    picture, so it is not documents only (alone, beside a picture, and at the selection)."""
    assert ci.documents_only([path]) is False
    assert ci.documents_only(["docs/images/a.png", path]) is False
    sel = ci.select(make_event(ci, "pull_request", "qas", "claude/t", REPO_ID), [path], False, None)
    assert sel.documents_only is False
    assert sel.run is True


@pytest.mark.parametrize(
    "path",
    [
        "CHANGELOG.md",
        "LICENSE",
        "docs/pl/specification/device-template.yaml",
        "docs/en/specification/device-connections.md",
        "docs/en/user-guide/hot-water.md",
        "notes.md",
        "docs/en/notes.md",
        ".gitignore",
        "foo/bar.py",
        "./README.md",
        "README.md ",
        " README.md",
        "README.md\n",
        "README.MD",
        "Readme.md",
        "readme.md",
        "docs/README.md",
        "docs/en/sub/README.md",
        "docs/en/development",
        "docs/en/development/",
        "docs/en/developmentx/a.md",
        "docs/images/",
        "docs/images",
        "devenv/j4/runner.py",
        "devenv/README.md/x",
        ".github/workflows/tests.yml",
        ".github/rulesets/main.json",
        "hacs.json",
        "pyproject.toml",
        "scripts/ci_select.py",
        "custom_components/vtherm_smart_boiler/climate.py",
        "frontend/src/main.ts",
        "",
    ],
)
def test_other_paths_are_not_documents_only(ci: Any, path: str) -> None:
    """Negative: any path outside the list (or spelt a little differently) runs the full set."""
    assert ci.documents_only([path]) is False


@pytest.mark.parametrize(
    "files",
    [
        None,
        [],
        (),
        "",
        "README.md",
        [None],
        [5],
        [b"README.md"],
        [["README.md"]],
        ["README.md", None],
        ["docs/images/a.png", "CHANGELOG.md"],
        ["docs/images/a.png", ".github/workflows/tests.yml"],
        ["docs/images/a.png", "docs/en/user-guide/hot-water.md"],
        ["docs/images/a.png", "custom_components/vtherm_smart_boiler/climate.py"],
        ["custom_components/vtherm_smart_boiler/climate.py", "docs/images/a.png"],
        ["docs/images/a.png", "README.md"],
        ["docs/en/development/x.md", "docs/images/a.png"],
    ],
    ids=lambda f: repr(f)[:60],
)
def test_documents_only_doubt_runs_everything(ci: Any, files: Any) -> None:
    """Negative: no list, an empty one, wrong types, or one path outside the list is not
    documents only (a rename counts both names, a deleted file its name)."""
    assert ci.documents_only(files) is False


# --- switch_on -----------------------------------------------------------------------------


@pytest.mark.parametrize("raw", [None, "", " ", "false", "FALSE", "False", " false ", "\tfalse\n"])
def test_switch_is_off(ci: Any, raw: str | None) -> None:
    """The owner's variable unset, empty or false (any case, spaces ignored) is off."""
    assert ci.switch_on(raw) is False


@pytest.mark.parametrize("raw", ["true", "TRUE", "True", "1", "yes", "on", "0", "no", "falsey"])
def test_switch_is_on_for_anything_else(ci: Any, raw: str) -> None:
    """Anything but off counts as on: more tests run, never fewer."""
    assert ci.switch_on(raw) is True


# --- select --------------------------------------------------------------------------------

GUIDE = ["docs/images/a.png", "docs/en/user-guide/hot-water.md"]
REN = ["docs/images/moved.png", "custom_components/vtherm_smart_boiler/old.py"]
EV = "pull_request"

# (id, event name, base, head branch, head repository id, files, marker_ok, switch, kind)
SELECT_CASES: list[tuple[Any, ...]] = [
    ("pr-qas-code", EV, "qas", "claude/t", REPO_ID, CODE, False, None, "run"),
    ("pr-qas-code-marker", EV, "qas", "claude/t", REPO_ID, CODE, True, None, "run+ok"),
    ("pr-dev-code-marker", EV, "dev", "claude/t", REPO_ID, CODE, True, "", "run+ok"),
    ("pr-other-base", EV, "feature/x", "claude/t", REPO_ID, CODE, False, "false", "run"),
    ("pr-qas-docs", EV, "qas", "claude/t", REPO_ID, DOCS, False, None, "docs"),
    ("pr-qas-docs-marker-given", EV, "qas", "claude/t", REPO_ID, DOCS, True, None, "docs"),
    ("pr-dev-docs", EV, "dev", "claude/t", REPO_ID, DOCS, False, None, "docs"),
    ("pr-qas-no-files", EV, "qas", "claude/t", REPO_ID, None, False, None, "run"),
    ("pr-qas-no-files-marker", EV, "qas", "claude/t", REPO_ID, None, True, None, "run+ok"),
    ("pr-qas-empty-files", EV, "qas", "claude/t", REPO_ID, [], False, None, "run"),
    ("pr-qas-guide", EV, "qas", "claude/t", REPO_ID, GUIDE, False, None, "run"),
    ("pr-qas-rename", EV, "qas", "claude/t", REPO_ID, REN, False, None, "run"),
    ("pr-main-from-qas-code", EV, "main", "qas", REPO_ID, CODE, False, None, "run"),
    ("pr-main-from-qas-marker", EV, "main", "qas", REPO_ID, CODE, True, None, "run+ok"),
    ("pr-main-from-qas-docs", EV, "main", "qas", REPO_ID, DOCS, False, None, "run"),
    ("pr-main-from-qas-docs-marker", EV, "main", "qas", REPO_ID, DOCS, True, None, "run+ok"),
    ("pr-main-from-qas-no-files", EV, "main", "qas", REPO_ID, None, False, None, "run"),
    ("pr-main-from-work", EV, "main", "claude/t", REPO_ID, CODE, False, None, "refused"),
    ("pr-main-from-work-marker", EV, "main", "claude/t", REPO_ID, CODE, True, None, "refused"),
    ("pr-main-from-work-docs", EV, "main", "claude/t", REPO_ID, DOCS, False, None, "refused"),
    ("pr-main-from-fork-qas", EV, "main", "qas", FORK_ID, CODE, False, None, "refused"),
    ("pr-main-from-fork-qas-marker", EV, "main", "qas", FORK_ID, DOCS, True, None, "refused"),
    ("pr-main-no-head-repo", EV, "main", "qas", None, CODE, False, None, "refused"),
    ("pr-main-no-head-branch", EV, "main", None, REPO_ID, CODE, True, None, "refused"),
    ("pr-main-head-QAS", EV, "main", "QAS", REPO_ID, CODE, False, None, "refused"),
    ("pr-main-head-qas-suffix", EV, "main", "qas/x", REPO_ID, CODE, False, None, "refused"),
    ("pr-main-head-feature-qas", EV, "main", "feature/qas", REPO_ID, CODE, False, None, "refused"),
    ("pr-main-head-qas-space", EV, "main", "qas ", REPO_ID, CODE, False, None, "refused"),
    ("push-qas-marker", "push", "qas", None, None, CODE, True, None, "run+ok"),
    ("push-qas-marker-docs", "push", "qas", None, None, DOCS, True, None, "run+ok"),
    ("push-qas-docs", "push", "qas", None, None, DOCS, False, None, "docs"),
    ("push-qas-code", "push", "qas", None, None, CODE, False, None, "run"),
    ("push-qas-no-files", "push", "qas", None, None, None, False, None, "run"),
    ("push-qas-empty-files", "push", "qas", None, None, [], False, None, "run"),
    ("push-qas-guide", "push", "qas", None, None, GUIDE, False, None, "run"),
    ("push-main", "push", "main", None, None, CODE, False, None, "run"),
    ("push-main-marker", "push", "main", None, None, CODE, True, None, "run+ok"),
    ("push-main-docs", "push", "main", None, None, DOCS, False, None, "run"),
    ("push-other", "push", "feature/x", None, None, DOCS, False, None, "run"),
    ("push-no-ref", "push", None, None, None, DOCS, False, None, "run"),
    ("dispatch-code", "workflow_dispatch", "qas", None, None, CODE, False, None, "run"),
    ("dispatch-marker-given", "workflow_dispatch", "qas", None, None, DOCS, True, None, "run"),
    ("schedule", "schedule", "main", None, None, DOCS, False, None, "run"),
    ("schedule-marker-given", "schedule", "main", None, None, CODE, True, None, "run"),
    ("unknown-event", "issue_comment", "qas", None, None, DOCS, False, None, "run"),
    ("unknown-event-marker", "pull_request_target", "qas", None, None, DOCS, True, None, "run"),
    ("empty-event", "", None, None, None, DOCS, True, None, "run"),
    ("switch-true-pr-docs", EV, "qas", "claude/t", REPO_ID, DOCS, True, "true", "run"),
    ("switch-TRUE-pr", EV, "qas", "claude/t", REPO_ID, DOCS, True, "TRUE", "run"),
    ("switch-1-pr", EV, "qas", "claude/t", REPO_ID, CODE, True, "1", "run"),
    ("switch-yes-push", "push", "qas", None, None, DOCS, True, "yes", "run"),
    ("switch-true-pr-main", EV, "main", "qas", REPO_ID, CODE, True, "true", "run"),
    ("switch-true-push-main", "push", "main", None, None, CODE, True, "true", "run"),
    ("switch-false-normal", EV, "qas", "claude/t", REPO_ID, DOCS, False, "false", "docs"),
    ("switch-FALSE-normal", EV, "qas", "claude/t", REPO_ID, DOCS, True, "FALSE", "docs"),
    ("switch-padded-false-normal", EV, "qas", "claude/t", REPO_ID, CODE, True, " false ", "run+ok"),
    ("switch-empty-normal", "push", "qas", None, None, DOCS, False, "", "docs"),
]


def check_selection(sel: Any, kind: str) -> None:
    flags = {"documents_only": sel.documents_only, "refused": sel.refused, "run": sel.run}
    assert all(isinstance(v, bool) for v in (*flags.values(), sel.marker_ok))
    assert sum(flags.values()) == 1, f"exactly one outcome must be true, got {flags}"
    want = {"docs": "documents_only", "refused": "refused", "run": "run", "run+ok": "run"}[kind]
    assert flags[want], f"expected {want}, got {flags}"
    assert sel.marker_ok is (kind == "run+ok")
    assert isinstance(sel.reason, str)


@pytest.mark.parametrize(
    ("name", "base", "head", "head_repo", "files", "marker_ok", "switch", "kind"),
    [pytest.param(*case[1:], id=case[0]) for case in SELECT_CASES],
)
def test_select(
    ci: Any,
    name: str,
    base: str | None,
    head: str | None,
    head_repo: int | None,
    files: Any,
    marker_ok: bool,
    switch: str | None,
    kind: str,
) -> None:
    """The plan's rules for each event, with doubt (no files, no head, unknown event) running."""
    sel = ci.select(make_event(ci, name, base, head, head_repo), files, marker_ok, switch)
    check_selection(sel, kind)


@pytest.mark.parametrize("base", [None, ""])
@pytest.mark.parametrize("files", [DOCS, None, CODE])
def test_pull_request_without_a_base_never_runs_nothing(
    ci: Any, base: str | None, files: Any
) -> None:
    """Negative: a pull request whose base is missing is never confirmed as documents only
    (the cautious reading: it could be `main`), and a missing base is not a marker either."""
    sel = ci.select(make_event(ci, EV, base), files, False, None)
    assert not sel.documents_only
    assert sel.run or sel.refused
    assert sel.marker_ok is False


_EVENTS = [
    ("pull_request", "qas", "claude/t", REPO_ID),
    ("pull_request", "dev", "claude/t", REPO_ID),
    ("pull_request", None, None, None),
    ("pull_request", "main", "qas", REPO_ID),
    ("pull_request", "main", "claude/t", REPO_ID),
    ("pull_request", "main", "qas", FORK_ID),
    ("pull_request", "main", None, None),
    ("push", "qas", None, None),
    ("push", "main", None, None),
    ("push", "feature/x", None, None),
    ("push", None, None, None),
    ("workflow_dispatch", "qas", None, None),
    ("schedule", "main", None, None),
    ("something_new", "qas", None, None),
    ("", None, None, None),
]
_FILES = [None, [], CODE, DOCS, GUIDE, REN, [*DOCS, *CODE], ["README.MD"]]


@pytest.mark.parametrize(
    ("event", "files", "marker_ok", "switch"),
    list(itertools.product(_EVENTS, _FILES, [False, True], [None, "", "false", "true", "x"])),
)
def test_selection_invariant(
    ci: Any, event: tuple[Any, ...], files: Any, marker_ok: bool, switch: str | None
) -> None:
    """In every case exactly one of documents_only, refused, run is true, and marker_ok is true
    only with run — never a confirmation beside a refusal or a documents-only skip."""
    name, base, head, head_repo = event
    sel = ci.select(make_event(ci, name, base, head, head_repo), files, marker_ok, switch)
    assert [sel.documents_only, sel.refused, sel.run].count(True) == 1
    if sel.marker_ok:
        assert sel.run
        assert marker_ok
    if ci.switch_on(switch):
        assert sel.run
        assert not sel.marker_ok
    if name == "pull_request" and base == "main" and (head != "qas" or head_repo != REPO_ID):
        assert not sel.run or ci.switch_on(switch)
    if files is None or files == [] or "README.MD" in (files or []):
        assert not sel.documents_only


# --- pick_marker ---------------------------------------------------------------------------


def test_pick_marker_takes_a_good_marker(ci: Any) -> None:
    """Positive: this repository's, this workflow's, unexpired marker for the tree is picked."""
    got = pick(ci)
    assert got is not None
    assert got.artifact_id == ART_ID
    assert got.run_id == RUN_ID
    assert got.created_at == CREATED
    assert got.run_attempt == 1


def test_pick_marker_returns_the_runs_current_attempt(ci: Any) -> None:
    """Positive: the candidate carries the run's current attempt, read with the run."""
    got = pick(ci, runs={RUN_ID: good_run(attempt=3)})
    assert got is not None
    assert got.run_attempt == 3


BAD_ENTRIES = [
    pytest.param(entry_set("name", "full-set-" + OTHER_TREE), id="name-other-tree"),
    pytest.param(entry_set("name", "marker-" + TREE), id="name-other-prefix"),
    pytest.param(entry_set("name", ""), id="name-empty"),
    pytest.param(entry_set("name", None), id="name-null"),
    pytest.param(entry_set("name"), id="name-missing"),
    pytest.param(entry_set("expired", True), id="expired"),
    pytest.param(entry_set("expired"), id="expired-missing"),
    pytest.param(entry_set("expired", None), id="expired-null"),
    pytest.param(entry_set("expired", "false"), id="expired-text"),
    pytest.param(entry_set("expired", 0), id="expired-zero"),
    pytest.param(entry_set("created_at", ts(NOW + dt.timedelta(minutes=1))), id="created-future"),
    pytest.param(entry_set("created_at"), id="created-missing"),
    pytest.param(entry_set("created_at", None), id="created-null"),
    pytest.param(entry_set("created_at", 1700000000), id="created-number"),
    pytest.param(entry_set("created_at", "yesterday"), id="created-text"),
    pytest.param(entry_set("created_at", "2026-12-20"), id="created-date-only"),
    pytest.param(entry_set("created_at", "2026-12-20T10:00:00"), id="created-naive"),
    pytest.param(entry_set("created_at", "2026-12-20T10:00:00+00:00"), id="created-offset-form"),
    pytest.param(entry_set("created_at", "2026-12-20 10:00:00Z"), id="created-space"),
    pytest.param(entry_set("created_at", ["2026-12-20T10:00:00Z"]), id="created-list"),
    pytest.param(entry_set("id"), id="id-missing"),
    pytest.param(entry_set("id", "55"), id="id-text"),
    pytest.param(entry_set("id", True), id="id-bool"),
    pytest.param(entry_set("id", None), id="id-null"),
    pytest.param(entry_set("workflow_run"), id="no-workflow-run"),
    pytest.param(entry_set("workflow_run", None), id="workflow-run-null"),
    pytest.param(entry_set("workflow_run", []), id="workflow-run-list"),
    pytest.param(entry_set("workflow_run", "x"), id="workflow-run-text"),
    pytest.param(wrun_set("id"), id="workflow-run-id-missing"),
    pytest.param(wrun_set("id", str(RUN_ID)), id="workflow-run-id-text"),
    pytest.param(wrun_set("id", None), id="workflow-run-id-null"),
    pytest.param(wrun_set("repository_id", FORK_ID), id="other-repository"),
    pytest.param(wrun_set("repository_id"), id="repository-missing"),
    pytest.param(wrun_set("repository_id", str(REPO_ID)), id="repository-text"),
    pytest.param(wrun_set("repository_id", True), id="repository-bool"),
    pytest.param(wrun_set("head_repository_id", FORK_ID), id="fork-head"),
    pytest.param(wrun_set("head_repository_id"), id="head-repository-missing"),
    pytest.param(wrun_set("head_repository_id", None), id="head-repository-null"),
    pytest.param(wrun_set("head_repository_id", str(REPO_ID)), id="head-repository-text"),
    pytest.param(lambda entry, run, runs: runs.clear(), id="run-not-found"),
    pytest.param(
        lambda entry, run, runs: runs.update({RUN_ID + 1: runs.pop(RUN_ID)}), id="run-other-id"
    ),
    pytest.param(lambda entry, run, runs: runs.update({RUN_ID: None}), id="run-null"),
    pytest.param(lambda entry, run, runs: runs.update({RUN_ID: [run]}), id="run-list"),
    pytest.param(lambda entry, run, runs: runs.update({RUN_ID: "x"}), id="run-text"),
    pytest.param(run_set("id", RUN_ID + 1), id="run-document-of-another-run"),
    pytest.param(run_set("id"), id="run-id-missing"),
    pytest.param(run_set("path", ".github/workflows/validate.yml"), id="another-workflow"),
    pytest.param(run_set("path", "./" + WORKFLOW), id="path-dot-slash"),
    pytest.param(run_set("path", WORKFLOW + "@refs/heads/main"), id="path-with-ref"),
    pytest.param(run_set("path", WORKFLOW.upper()), id="path-upper"),
    pytest.param(run_set("path"), id="path-missing"),
    pytest.param(run_set("path", None), id="path-null"),
    pytest.param(run_set("run_attempt", 0), id="attempt-zero"),
    pytest.param(run_set("run_attempt", -1), id="attempt-negative"),
    pytest.param(run_set("run_attempt", "1"), id="attempt-text"),
    pytest.param(run_set("run_attempt", True), id="attempt-bool"),
    pytest.param(run_set("run_attempt", 1.0), id="attempt-float"),
    pytest.param(run_set("run_attempt", None), id="attempt-null"),
    pytest.param(run_set("run_attempt"), id="attempt-missing"),
]


@pytest.mark.parametrize("mutate", BAD_ENTRIES)
def test_pick_marker_refuses_a_bad_entry(ci: Any, mutate: Callable[..., None]) -> None:
    """Negative: an entry failing any one check gives no candidate, so no marker (the full set)."""
    entry = good_entry()
    run = good_run()
    runs: dict[Any, Any] = {RUN_ID: run}
    mutate(entry, run, runs)
    assert pick(ci, [entry], runs) is None


@pytest.mark.parametrize(
    "artifacts",
    [
        None,
        [],
        "artifacts",
        5,
        {},
        {"artifacts": None},
        {"artifacts": {}},
        {"artifacts": "x"},
        {"artifacts": 3},
        {"artifacts": []},
        {"artifacts": [None, 5, "x", []]},
    ],
    ids=lambda a: repr(a)[:40],
)
def test_pick_marker_refuses_a_lookup_it_cannot_read(ci: Any, artifacts: Any) -> None:
    """Negative: a missing, empty or malformed lookup answer (API error, rate limit) gives none."""
    assert pick(ci, artifacts=artifacts) is None


@pytest.mark.parametrize("runs", [None, [], "x", 5, {}])
def test_pick_marker_refuses_runs_it_cannot_read(ci: Any, runs: Any) -> None:
    """Negative: no runs, or runs of the wrong type, give no candidate and no exception."""
    assert pick(ci, runs=runs) is None


def test_pick_marker_ignores_markers_of_other_trees(ci: Any) -> None:
    """Negative: a good marker of another tree is not this tree's."""
    other = good_entry(tree=OTHER_TREE)
    assert pick(ci, [other]) is None
    got = pick(ci, [other, good_entry(art_id=ART_ID + 1)])
    assert got is not None
    assert got.artifact_id == ART_ID + 1


def test_pick_marker_skips_a_bad_entry_and_takes_the_good_one(ci: Any) -> None:
    """Negative: one bad entry (and junk) beside a good one → only the good one."""
    bad = good_entry(art_id=ART_ID + 1, created=CREATED + dt.timedelta(minutes=5))
    bad["expired"] = True
    got = pick(ci, [None, "x", bad, good_entry()])
    assert got is not None
    assert got.artifact_id == ART_ID


def test_pick_marker_takes_the_newest_by_created_at(ci: Any) -> None:
    """Of two passing markers for one tree, the newer by created_at, wherever it stands."""
    older = good_entry(art_id=10, created=CREATED - dt.timedelta(hours=3))
    newer = good_entry(art_id=11, created=CREATED)
    for order in ([older, newer], [newer, older]):
        got = pick(ci, order)
        assert got is not None
        assert got.artifact_id == 11
        assert got.created_at == CREATED


def test_pick_marker_equal_times_take_the_larger_id(ci: Any) -> None:
    """Equal created_at: the larger artifact id."""
    for order in (
        [good_entry(art_id=3), good_entry(art_id=9)],
        [good_entry(art_id=9), good_entry(art_id=3)],
    ):
        got = pick(ci, order)
        assert got is not None
        assert got.artifact_id == 9


def test_pick_marker_a_newer_failing_one_gives_way_to_an_older_passing_one(ci: Any) -> None:
    """A newer artifact whose run fails the checks is skipped; the older passing one is taken."""
    newer = good_entry(art_id=11, created=CREATED)
    newer["workflow_run"]["id"] = RUN_ID + 1
    older = good_entry(art_id=10, created=CREATED - dt.timedelta(hours=3))
    runs = {RUN_ID: good_run(), RUN_ID + 1: {**good_run(run_id=RUN_ID + 1), "path": "other.yml"}}
    got = pick(ci, [newer, older], runs)
    assert got is not None
    assert got.artifact_id == 10


def test_pick_marker_naive_now_is_a_programming_error(ci: Any) -> None:
    """The one exception a pure function raises: a naive `now`."""
    with pytest.raises(ValueError):  # noqa: PT011 - the contract names the type only
        pick(ci, now=dt.datetime(2026, 12, 20, 12, 0, 0))


# --- accept_marker -------------------------------------------------------------------------


def test_accept_marker_takes_a_good_marker(ci: Any) -> None:
    """Positive: the marker of this tree and run, young enough, its digests the fingerprints."""
    got = accept(ci, good_marker())
    assert got is not None
    assert got.run_id == RUN_ID
    assert got.evidence_date == EVIDENCE
    assert got.digests == DIGESTS
    assert got.packages == {
        group: {norm_name(n): v for n, _, v in (line.partition("==") for line in LISTS[group])}
        for group in GROUP_NAMES
    }


def test_accept_marker_boundaries_that_pass(ci: Any) -> None:
    """Positive: evidence just under 7 days old, or exactly the artifact's creation, passes."""
    young_enough = NOW - dt.timedelta(days=7) + dt.timedelta(seconds=1)
    assert accept(ci, good_marker(evidence=young_enough)) is not None
    assert accept(ci, good_marker(evidence=CREATED)) is not None


def mark_set(key: str, value: Any = MISSING) -> Callable[[dict[str, Any]], None]:
    return lambda marker: set_key(marker, key, value)


def group_set(group: str, key: str, value: Any = MISSING) -> Callable[[dict[str, Any]], None]:
    return lambda marker: set_key(marker["groups"][group], key, value)


def swap_digests(marker: dict[str, Any]) -> None:
    ha, minimum = marker["groups"]["ha"], marker["groups"]["ha-minimum"]
    ha["digest"], minimum["digest"] = minimum["digest"], ha["digest"]


def drop_group(name: str) -> Callable[[dict[str, Any]], None]:
    return lambda marker: marker["groups"].pop(name)


def add_group(marker: dict[str, Any]) -> None:
    marker["groups"]["third"] = dict(marker["groups"]["ha"])


def at(offset: dt.timedelta) -> str:
    return ts(NOW + offset)


BAD_MARKERS = [
    pytest.param(mark_set("version", 2), id="version-2"),
    pytest.param(mark_set("version", "1"), id="version-text"),
    pytest.param(mark_set("version", True), id="version-bool"),
    pytest.param(mark_set("version"), id="version-missing"),
    pytest.param(mark_set("tree", OTHER_TREE), id="tree-other"),
    pytest.param(mark_set("tree"), id="tree-missing"),
    pytest.param(mark_set("tree", None), id="tree-null"),
    pytest.param(mark_set("tree", 5), id="tree-number"),
    pytest.param(mark_set("run_id", RUN_ID + 1), id="run-other"),
    pytest.param(mark_set("run_id", str(RUN_ID)), id="run-text"),
    pytest.param(mark_set("run_id", None), id="run-null"),
    pytest.param(mark_set("run_id"), id="run-missing"),
    pytest.param(mark_set("run_attempt", 2), id="attempt-other"),
    pytest.param(mark_set("run_attempt", "1"), id="attempt-text"),
    pytest.param(mark_set("run_attempt", True), id="attempt-bool"),
    pytest.param(mark_set("run_attempt"), id="attempt-missing"),
    pytest.param(mark_set("evidence_date"), id="evidence-missing"),
    pytest.param(mark_set("evidence_date", None), id="evidence-null"),
    pytest.param(mark_set("evidence_date", 1766232000), id="evidence-number"),
    pytest.param(mark_set("evidence_date", [ts(EVIDENCE)]), id="evidence-list"),
    pytest.param(mark_set("evidence_date", {}), id="evidence-object"),
    pytest.param(mark_set("evidence_date", "not a date"), id="evidence-text"),
    pytest.param(mark_set("evidence_date", ""), id="evidence-empty"),
    pytest.param(mark_set("evidence_date", "2026-12-20"), id="evidence-date-only"),
    pytest.param(mark_set("evidence_date", "2026-12-20T10:00:00"), id="evidence-naive"),
    pytest.param(mark_set("evidence_date", "2026-12-20T10:00:00+00:00"), id="evidence-offset-form"),
    pytest.param(mark_set("evidence_date", at(dt.timedelta(hours=1))), id="evidence-future"),
    pytest.param(
        mark_set("evidence_date", at(-dt.timedelta(days=7))), id="evidence-exactly-7-days"
    ),
    pytest.param(mark_set("evidence_date", at(-dt.timedelta(days=8))), id="evidence-8-days"),
    pytest.param(mark_set("evidence_date", at(-dt.timedelta(days=30))), id="evidence-30-days"),
    pytest.param(
        mark_set("evidence_date", ts(CREATED + dt.timedelta(minutes=1))),
        id="evidence-after-created",
    ),
    pytest.param(mark_set("groups"), id="groups-missing"),
    pytest.param(mark_set("groups", None), id="groups-null"),
    pytest.param(mark_set("groups", []), id="groups-list"),
    pytest.param(mark_set("groups", {}), id="groups-empty"),
    pytest.param(drop_group("ha"), id="no-ha-group"),
    pytest.param(drop_group("ha-minimum"), id="no-minimum-group"),
    pytest.param(add_group, id="third-group"),
    pytest.param(mark_set("groups", {"ha": None, "ha-minimum": None}), id="groups-null-values"),
    pytest.param(mark_set("groups", {"ha": [], "ha-minimum": []}), id="groups-list-values"),
    pytest.param(group_set("ha", "digest"), id="ha-digest-missing"),
    pytest.param(group_set("ha-minimum", "digest"), id="minimum-digest-missing"),
    pytest.param(group_set("ha", "digest", 5), id="digest-number"),
    pytest.param(group_set("ha", "digest", [DIGESTS["ha"]]), id="digest-list"),
    pytest.param(group_set("ha", "digest", None), id="digest-null"),
    pytest.param(group_set("ha", "digest", ""), id="digest-empty"),
    pytest.param(group_set("ha", "digest", DIGESTS["ha"][:63]), id="digest-63"),
    pytest.param(group_set("ha", "digest", DIGESTS["ha"] + "0"), id="digest-65"),
    pytest.param(group_set("ha", "digest", DIGESTS["ha"].upper()), id="digest-upper-case"),
    pytest.param(group_set("ha", "digest", "g" * 64), id="digest-not-hex"),
    pytest.param(group_set("ha", "digest", " " + DIGESTS["ha"]), id="digest-padded"),
    pytest.param(group_set("ha", "digest", "0" * 64), id="digest-not-the-fingerprint"),
    pytest.param(swap_digests, id="digests-swapped"),
    pytest.param(group_set("ha", "packages"), id="packages-missing"),
    pytest.param(group_set("ha", "packages", None), id="packages-null"),
    pytest.param(group_set("ha", "packages", "alpha==1.0"), id="packages-text"),
    pytest.param(group_set("ha", "packages", {"alpha": "1.0"}), id="packages-object"),
    pytest.param(group_set("ha", "packages", []), id="packages-empty"),
    pytest.param(group_set("ha", "packages", [5]), id="packages-number-entry"),
    pytest.param(group_set("ha", "packages", [None]), id="packages-null-entry"),
    pytest.param(group_set("ha", "packages", ["alpha"]), id="packages-no-version"),
    pytest.param(group_set("ha", "packages", ["alpha>=1.0"]), id="packages-range"),
    pytest.param(group_set("ha", "packages", ["-e ."]), id="packages-editable"),
    pytest.param(
        group_set("ha", "packages", ["alpha @ https://example.invalid/a.whl"]), id="packages-url"
    ),
    pytest.param(
        group_set("ha", "packages", [*LISTS["ha"], "alpha==2.0"]), id="packages-name-twice"
    ),
    pytest.param(
        group_set("ha", "packages", [*LISTS["ha"][:-1], "gamma-delta==9.9"]),
        id="packages-another-list-than-the-digest",
    ),
    pytest.param(
        group_set("ha", "packages", [*LISTS["ha"], "not a line"]), id="packages-one-bad-line"
    ),
]


@pytest.mark.parametrize("mutate", BAD_MARKERS)
def test_accept_marker_refuses_a_bad_marker(ci: Any, mutate: Callable[..., None]) -> None:
    """Negative: each wrong, missing or mixed-up field gives no marker (the full set)."""
    marker = good_marker()
    mutate(marker)
    assert accept(ci, marker) is None


@pytest.mark.parametrize("marker", [None, [], "x", 5, True, [good_marker()]], ids=repr)
def test_accept_marker_refuses_what_is_not_an_object(ci: Any, marker: Any) -> None:
    """Negative: a marker that is not a JSON object (a failed or empty download) gives none."""
    assert accept(ci, marker) is None


def test_accept_marker_without_a_candidate(ci: Any) -> None:
    """Negative: no candidate (nothing picked) accepts nothing, whatever the content."""
    assert accept(ci, good_marker(), cand=None) is None


def test_accept_marker_candidate_of_another_attempt(ci: Any) -> None:
    """Negative: a marker of attempt 1 where the run's current attempt is 2 (a later re-run that
    failed or wrote none) is refused."""
    assert accept(ci, good_marker(), cand=candidate(ci, attempt=2)) is None
    assert accept(ci, good_marker(run_attempt=2), cand=candidate(ci, attempt=2)) is not None


def test_accept_marker_candidate_created_before_the_evidence(ci: Any) -> None:
    """Negative: an artifact created before its own evidence date contradicts itself."""
    early = candidate(ci, created=EVIDENCE - dt.timedelta(minutes=1))
    assert accept(ci, good_marker(), cand=early) is None


def test_accept_marker_second_of_a_chain_is_refused_by_the_first_evidence(ci: Any) -> None:
    """The second marker's age is its evidence date's: created a minute ago, tested 8 days ago →
    refused; the same marker with evidence 6 days old passes."""
    created = NOW - dt.timedelta(minutes=1)
    old = good_marker(created=created, evidence=NOW - dt.timedelta(days=8))
    assert accept(ci, old, cand=candidate(ci, created=created)) is None
    fresh = good_marker(created=created, evidence=NOW - dt.timedelta(days=6))
    assert accept(ci, fresh, cand=candidate(ci, created=created)) is not None


def test_accept_marker_naive_now_is_a_programming_error(ci: Any) -> None:
    """The one exception a pure function raises: a naive `now`."""
    with pytest.raises(ValueError):  # noqa: PT011 - the contract names the type only
        accept(ci, good_marker(), now=dt.datetime(2026, 12, 20, 12, 0, 0))


def test_a_newer_marker_with_bad_content_is_not_replaced_by_the_older(ci: Any) -> None:
    """Negative: pick takes the newer artifact; its content failing, no marker — never the older
    (less confirmed, never less tested)."""
    older = good_entry(art_id=10, created=CREATED - dt.timedelta(hours=3))
    newer = good_entry(art_id=11, created=CREATED)
    picked = pick(ci, [older, newer])
    assert picked is not None
    assert picked.artifact_id == 11
    bad = good_marker()
    swap_digests(bad)
    assert ci.accept_marker(picked, bad, TREE, NOW) is None


# --- evidence_date -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("page_confirmed", "accepted", "want"),
    [
        (False, None, NOW),
        (False, EVIDENCE, NOW),
        (True, EVIDENCE, EVIDENCE),
    ],
    ids=["every-job-tested", "tested-ignores-an-accepted-date", "page-confirmed"],
)
def test_evidence_date(
    ci: Any, page_confirmed: bool, accepted: dt.datetime | None, want: dt.datetime
) -> None:
    """Every job tested → the run's date; the page's jobs confirmed → the accepted marker's, so a
    chain of confirmations never renews the 7 days."""
    assert ci.evidence_date(NOW, page_confirmed, accepted) == want


def test_evidence_date_confirmed_without_a_marker_writes_none(ci: Any) -> None:
    """Negative: confirmed with no accepted marker → no date, so no marker is written."""
    assert ci.evidence_date(NOW, True, None) is None


def test_a_chain_of_two_markers_ends_7_days_after_the_first_test(ci: Any) -> None:
    """The second marker carries the first one's evidence date: refused 7 days after it."""
    first_test = NOW
    second = ci.evidence_date(first_test + dt.timedelta(days=5), True, first_test)
    assert second == first_test
    later = first_test + dt.timedelta(days=7, minutes=1)
    created = later - dt.timedelta(minutes=1)
    marker = good_marker(created=created, evidence=second)
    assert accept(ci, marker, cand=candidate(ci, created=created), now=later) is None


# --- packages, fingerprint, encode ---------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("alpha==1.0\n", {"alpha": "1.0"}),
        ("alpha==1.0", {"alpha": "1.0"}),
        ("alpha==1.0\r\nbeta==2\r\n", {"alpha": "1.0", "beta": "2"}),
        ("  alpha==1.0  \n", {"alpha": "1.0"}),
        ("# a comment\n\nalpha==1.0\n   \n# another\n", {"alpha": "1.0"}),
        ("Foo_Bar==1.0\n", {"foo-bar": "1.0"}),
        ("foo.bar==1.0\n", {"foo-bar": "1.0"}),
        ("Foo__Bar..baz--qux==1\n", {"foo-bar-baz-qux": "1"}),
        ("alpha==1.0\npip==25.0\n", {"alpha": "1.0"}),
        ("PIP==25.0\nalpha==1.0\n", {"alpha": "1.0"}),
        ("alpha==1.0\nalpha==1.0\n", {"alpha": "1.0"}),
        ("Foo_Bar==1\nfoo-bar==1\n", {"foo-bar": "1"}),
        (
            "alpha==1.0+cpu\nbeta==1!2.0\ngamma==2.0.post1\ndelta==1.0rc1\n",
            {"alpha": "1.0+cpu", "beta": "1!2.0", "gamma": "2.0.post1", "delta": "1.0rc1"},
        ),
    ],
    ids=repr,
)
def test_packages_parses_a_listing(ci: Any, text: str, want: dict[str, str]) -> None:
    """Positive: lines stripped, blanks and comments skipped, names normalised, pip dropped."""
    assert ci.packages(text) == want


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "   \n\n",
        "# only a comment\n",
        "pip==25.0\n",
        "-e .\n",
        "-e git+https://example.invalid/x.git#egg=x\n",
        "alpha @ https://example.invalid/a.whl\n",
        "alpha>=1\n",
        "alpha~=1.0\n",
        "alpha===1.0\n",
        "alpha==\n",
        "==1.0\n",
        "alpha\n",
        "alpha == 1.0\n",
        "alpha[extra]==1.0\n",
        "alpha==1.0 ; python_version < '3.13'\n",
        "_alpha==1.0\n",
        "älpha==1.0\n",
        "alpha==1.\ufffd\n",
        "alpha==1.0\x00\n",
        "alpha==1.0\nnot a package line\n",
        "alpha==1.0\n-e .\n",
        "alpha==1.0\nalpha==2.0\n",
        "Foo_Bar==1\nfoo-bar==2\n",
        "foo.bar==1\nFoo-Bar==2\n",
        b"alpha==1.0\n",
        5,
        ["alpha==1.0"],
    ],
    ids=repr,
)
def test_packages_refuses_what_it_cannot_read(ci: Any, text: Any) -> None:
    """Negative: nothing left, any other line, or one name at two versions → None."""
    assert ci.packages(text) is None
    assert ci.fingerprint(text) is None


def test_fingerprint_is_the_sha256_of_the_sorted_lines(ci: Any) -> None:
    """Positive: the fingerprint equals the independently computed digest, 64 lower-case hex."""
    got = ci.fingerprint(listing(LISTS["ha"]))
    assert got == DIGESTS["ha"]
    assert re.fullmatch(r"[0-9a-f]{64}", got)


def test_fingerprint_does_not_depend_on_form(ci: Any) -> None:
    """Positive: order, blank lines, comments, a pip line, and name spelling do not change it."""
    plain = ci.fingerprint("alpha==1.0\nfoo-bar==2\n")
    assert plain is not None
    for variant in (
        "foo-bar==2\nalpha==1.0\n",
        "\n# note\nalpha==1.0\n\nfoo-bar==2\n\n",
        "alpha==1.0\nfoo-bar==2\npip==25.1\n",
        "pip==25.1\nAlpha==1.0\nFoo_Bar==2\n",
        "alpha==1.0\nfoo.bar==2\n",
        "alpha==1.0\r\nfoo-bar==2\r\n",
    ):
        assert ci.fingerprint(variant) == plain, variant


def test_fingerprint_changes_with_the_packages(ci: Any) -> None:
    """A changed version, an added or a removed package changes the digest."""
    base = ci.fingerprint("alpha==1.0\nbeta==2\n")
    assert ci.fingerprint("alpha==1.1\nbeta==2\n") != base
    assert ci.fingerprint("alpha==1.0\nbeta==2\ngamma==1\n") != base
    assert ci.fingerprint("alpha==1.0\n") != base
    assert ci.fingerprint("alpha==1.0\ngamma==2\n") != base


def test_encode_is_one_sorted_line(ci: Any) -> None:
    """The list on one line: sorted name==version, one space between; empty is empty."""
    assert ci.encode({"b": "2", "a": "1", "c-d": "3.0+x"}) == "a==1 b==2 c-d==3.0+x"
    assert ci.encode({}) == ""
    assert ci.packages(ci.encode({"b": "2", "a": "1"}).replace(" ", "\n")) == {"a": "1", "b": "2"}


# --- same, confirmed_ok --------------------------------------------------------------------

D1 = DIGESTS["ha"]
D2 = DIGESTS["ha-minimum"]


def test_same_only_where_marker_ok_and_the_digests_are_equal(ci: Any) -> None:
    """Positive: marker_ok and two equal valid digests → true."""
    assert ci.same(True, D1, D1) is True


@pytest.mark.parametrize(
    ("marker_ok", "marker_digest", "digest"),
    [
        (False, D1, D1),
        (False, None, None),
        (True, None, D1),
        (True, D1, None),
        (True, None, None),
        (True, "", D1),
        (True, D1, ""),
        (True, "", ""),
        (True, D1, D2),
        (True, D2, D1),
        (True, D1.upper(), D1.upper()),
        (True, D1[:63], D1[:63]),
        (True, "g" * 64, "g" * 64),
        (True, " " + D1, " " + D1),
        (True, D1, D1.upper()),
        (True, 5, 5),
        (True, [D1], [D1]),
    ],
    ids=lambda v: repr(v)[:20],
)
def test_same_is_false_on_any_doubt(
    ci: Any, marker_ok: bool, marker_digest: Any, digest: Any
) -> None:
    """Negative: no marker, a missing, empty, invalid or different digest → false, so it tests."""
    assert ci.same(marker_ok, marker_digest, digest) is False


def test_marker_digests_swapped_between_versions_are_not_the_same(ci: Any) -> None:
    """Negative: each version's jobs compare their own digest; swapped, neither matches."""
    assert ci.same(True, D2, ci.fingerprint(listing(LISTS["ha"]))) is False
    assert ci.same(True, D1, ci.fingerprint(listing(LISTS["ha-minimum"]))) is False


def confirmed_ok(
    ci: Any,
    files: Any,
    *,
    group: str = "ha",
    marker_ok: bool = True,
    run: Any = RUN_ID,
    digest: Any = D1,
) -> Any:
    return ci.confirmed_ok(group, marker_ok, run, digest, files)


def test_confirmed_ok_where_every_parts_file_names_the_marker(ci: Any) -> None:
    """Positive: marker_ok and every part's good file naming the accepted run and digest → true."""
    assert len(confirmed_files("ha")) == len(PART_NAMES)
    assert confirmed_ok(ci, confirmed_files("ha")) is True
    got = ci.confirmed_ok("ha-minimum", True, RUN_ID, D2, confirmed_files("ha-minimum"))
    assert got is True


def test_confirmed_ok_without_marker_ok(ci: Any) -> None:
    """Negative: every part's good file does not confirm where no marker was accepted."""
    assert confirmed_ok(ci, confirmed_files("ha"), marker_ok=False) is False


@pytest.mark.parametrize("run", [None, RUN_ID + 1, str(RUN_ID), True, 0])
def test_confirmed_ok_with_another_accepted_run(ci: Any, run: Any) -> None:
    """Negative: files naming another run than the accepted one (or a bad run) → false."""
    assert confirmed_ok(ci, confirmed_files("ha"), run=run) is False


@pytest.mark.parametrize("digest", [None, "", D2, D1.upper(), D1[:63], 5])
def test_confirmed_ok_with_another_accepted_digest(ci: Any, digest: Any) -> None:
    """Negative: the files carry D1; another version's digest or a bad one accepted → false."""
    assert confirmed_ok(ci, confirmed_files("ha"), digest=digest) is False


def edit_file(file_part: str, /, **over: Any) -> Callable[[dict[str, Any]], None]:
    """Replace one confirmed file by one whose JSON fields (marker_run, digest, ...) differ."""

    def edit(files: dict[str, Any]) -> None:
        body = json.loads(confirmed_text("ha", file_part))
        body.update(over)
        files[f"confirmed.ha-{file_part}"] = json.dumps(body)

    return edit


def put_file(name: str, value: Any) -> Callable[[dict[str, Any]], None]:
    return lambda files: files.__setitem__(name, value)


BAD_CONFIRMED = [
    pytest.param(lambda f: f.pop("confirmed.ha-3"), id="one-file-fewer"),
    pytest.param(lambda f: f.pop(f"confirmed.ha-{LAST}"), id="the-last-part-missing"),
    pytest.param(
        lambda f: [f.pop(f"confirmed.ha-{part}") for part in PART_NAMES[5:]],
        id="a-four-part-runs-files-only",
    ),
    pytest.param(lambda f: f.clear(), id="no-files"),
    pytest.param(put_file("confirmed.ha-2", None), id="file-unreadable"),
    pytest.param(put_file("confirmed.ha-2", ""), id="file-empty"),
    pytest.param(put_file("confirmed.ha-2", "not json"), id="file-not-json"),
    pytest.param(put_file("confirmed.ha-2", "[1, 2]"), id="file-a-list"),
    pytest.param(put_file("confirmed.ha-2", '"text"'), id="file-a-string"),
    pytest.param(put_file("confirmed.ha-2", "null"), id="file-null"),
    pytest.param(put_file("confirmed.ha-2", "{"), id="file-cut"),
    pytest.param(edit_file("2", marker_run=RUN_ID + 1), id="file-another-run"),
    pytest.param(edit_file("2", marker_run=str(RUN_ID)), id="file-run-text"),
    pytest.param(edit_file("2", marker_run=None), id="file-run-null"),
    pytest.param(edit_file("2", marker_run=True), id="file-run-bool"),
    pytest.param(edit_file("2", digest=D2), id="file-another-versions-digest"),
    pytest.param(edit_file("2", digest="0" * 64), id="file-unknown-digest"),
    pytest.param(edit_file("2", digest=D1.upper()), id="file-digest-upper-case"),
    pytest.param(edit_file("2", group="ha-minimum"), id="file-another-group"),
    pytest.param(edit_file("2", group=5), id="file-group-number"),
    pytest.param(edit_file("2", part="3"), id="file-another-part"),
    pytest.param(edit_file("2", part=2), id="file-part-number"),
    pytest.param(
        lambda f: f.update({"confirmed.ha-2": json.dumps({"group": "ha", "part": "2"})}),
        id="file-without-run-and-digest",
    ),
    pytest.param(edit_file(LAST, marker_run=RUN_ID + 1), id="the-last-part-another-run"),
    pytest.param(edit_file(LAST, digest=D2), id="the-last-part-another-digest"),
    pytest.param(
        put_file(f"confirmed.ha-{BEYOND}", confirmed_text("ha", BEYOND)),
        id="a-file-beyond-the-count",
    ),
    pytest.param(
        lambda f: (
            f.pop(f"confirmed.ha-{LAST}"),
            f.update({f"confirmed.ha-{BEYOND}": confirmed_text("ha", BEYOND)}),
        ),
        id="a-part-that-does-not-exist",
    ),
    pytest.param(put_file(record_name("ha", "2"), record_text("2")), id="a-record-beside"),
    pytest.param(
        lambda f: f.update({"confirmed.ha-minimum-core": confirmed_text("ha-minimum", "core")}),
        id="another-versions-file-beside",
    ),
    pytest.param(
        lambda f: f.update({"coverage.ha-core": "binary coverage data"}),
        id="a-coverage-file-beside",
    ),
]


@pytest.mark.parametrize("mutate", BAD_CONFIRMED)
def test_confirmed_ok_refuses_a_bad_file_set(ci: Any, mutate: Callable[..., Any]) -> None:
    """Negative: a file fewer (a four-part run's files among them), an empty or unreadable one,
    another run or digest, a mix-up of version or part, a part beyond the count, or an extra file
    (a record too) → false, so the per-version job fails rather than passes."""
    files = confirmed_files("ha")
    mutate(files)
    assert confirmed_ok(ci, files) is False


@pytest.mark.parametrize("group", ["", "x", "HA", "ha-min", None])
def test_confirmed_ok_with_an_unknown_group(ci: Any, group: Any) -> None:
    """Negative: a group that is not one of the two → false."""
    assert confirmed_ok(ci, confirmed_files("ha"), group=group) is False


def test_confirmed_ok_files_of_the_other_version(ci: Any) -> None:
    """Negative: the other version's good files do not confirm this version."""
    assert confirmed_ok(ci, confirmed_files("ha-minimum")) is False
    assert confirmed_ok(ci, confirmed_files("ha-minimum"), digest=D2) is False


# --- gate and verdict ----------------------------------------------------------------------


@pytest.mark.parametrize("which", ["documents_only", "refused", "run"])
def test_gate_names_the_one_true_output(ci: Any, which: str) -> None:
    """Positive: a successful selection with exactly one true output."""
    assert ci.gate("success", one_true(which)) == which


@pytest.mark.parametrize("selection", ["failure", "skipped", "cancelled", "", "Success", "SUCCESS"])
def test_gate_broken_where_the_selection_did_not_succeed(ci: Any, selection: str) -> None:
    """Negative: the selection job failed, was skipped or cancelled → broken, never a pass."""
    for which in ("documents_only", "refused", "run"):
        assert ci.gate(selection, one_true(which)) == "broken"


@pytest.mark.parametrize(
    "outputs",
    [
        {"documents_only": "false", "refused": "false", "run": "false"},
        {"documents_only": "true", "refused": "true", "run": "false"},
        {"documents_only": "true", "refused": "false", "run": "true"},
        {"documents_only": "true", "refused": "true", "run": "true"},
        {"documents_only": "", "refused": "", "run": ""},
        {"documents_only": "True", "refused": "false", "run": "false"},
        {"documents_only": "false", "refused": "false", "run": "TRUE"},
        {"documents_only": "false", "refused": "false", "run": "1"},
        {"documents_only": "false", "refused": "false"},
        {"refused": "false", "run": "true"},
        {},
    ],
    ids=repr,
)
def test_gate_broken_where_the_outputs_are_not_exactly_one_true(
    ci: Any, outputs: dict[str, str]
) -> None:
    """Negative: none, two or three true, other spellings of true, or a missing output → broken."""
    assert ci.gate("success", outputs) == "broken"


def test_verdict_passes(ci: Any) -> None:
    """Positive: documents only passes with no jobs; run passes where all five are success."""
    assert ci.verdict("success", one_true("documents_only"), {})[0] is True
    ok, message = ci.verdict(
        "success", one_true("run"), {**GOOD_RESULTS, "ha": "success", "ha-minimum": "success"}
    )
    assert ok is True
    assert isinstance(message, str)


@pytest.mark.parametrize("job", ["parts", "page", "browser", "ha", "ha-minimum"])
@pytest.mark.parametrize("value", ["failure", "skipped", "cancelled", "", "Success", MISSING])
def test_verdict_fails_unless_every_job_succeeded(ci: Any, job: str, value: Any) -> None:
    """Negative: with `run`, any of the five jobs not exactly `success` (or missing) → fail."""
    results = {**GOOD_RESULTS, "ha": "success", "ha-minimum": "success"}
    set_key(results, job, value)
    ok, message = ci.verdict("success", one_true("run"), results)
    assert ok is False
    assert isinstance(message, str)
    assert message


@pytest.mark.parametrize("selection", ["failure", "skipped", "cancelled", ""])
def test_verdict_fails_where_the_selection_did_not_succeed(ci: Any, selection: str) -> None:
    """Negative: a broken selection fails the required check, whatever the jobs say."""
    results = {**GOOD_RESULTS, "ha": "success", "ha-minimum": "success"}
    for which in ("documents_only", "run"):
        assert ci.verdict(selection, one_true(which), results)[0] is False


def test_verdict_refused_and_broken_outputs_fail(ci: Any) -> None:
    """Negative: refused fails with a message; two true outputs fail."""
    results = {**GOOD_RESULTS, "ha": "success", "ha-minimum": "success"}
    ok, message = ci.verdict("success", one_true("refused"), results)
    assert ok is False
    assert message
    assert (
        ci.verdict(
            "success", {"documents_only": "true", "refused": "false", "run": "true"}, results
        )[0]
        is False
    )
    assert ci.verdict("success", {}, results)[0] is False


# --- gather --------------------------------------------------------------------------------


def gather(
    ci: Any,
    files: dict[str, Any],
    *,
    group: str = "ha",
    results: Mapping[str, str] = GOOD_RESULTS,
    marker_ok: bool = True,
    run: Any = RUN_ID,
    digest: Any = D1,
) -> tuple[str, str]:
    return ci.gather(group, results, marker_ok, run, digest, files)


def part_files(group: str, kinds: Mapping[str, str]) -> dict[str, str | None]:
    """kinds: part → tested, confirmed, both or none; a part dealt by `--part` that tested has
    its record beside its coverage, as the tests step leaves it."""
    files: dict[str, str | None] = {}
    for part, kind in kinds.items():
        if kind in ("tested", "both"):
            files[f"coverage.{group}-{part}"] = "binary coverage data"
            files[f"installed.{group}-{part}.txt"] = installed_text(group, part, LISTS[group])
            if part != "core":
                files[record_name(group, part)] = record_text(part)
        if kind in ("confirmed", "both"):
            files[f"confirmed.{group}-{part}"] = confirmed_text(group, part)
    return files


@pytest.mark.parametrize("marker_ok", [False, True])
def test_gather_all_tested(ci: Any, marker_ok: bool) -> None:
    """Positive: every part's coverage file with its record and no confirmed one → tested (the
    floors follow)."""
    case, message = gather(ci, coverage_files("ha"), marker_ok=marker_ok)
    assert case == "tested"
    assert isinstance(message, str)


def test_the_good_records_add_up_to_the_collected_tests() -> None:
    """The invented records hold what a good run leaves: N the count, kept adding up."""
    records = [json.loads(str(text)) for text in record_files("ha").values()]
    assert [r["part"] for r in records] == [f"{k}/6" for k in DEALT]
    assert sum(r["kept"] for r in records) == COLLECTED
    assert {r["collected"] for r in records} == {COLLECTED}


def test_gather_all_tested_for_the_oldest_version(ci: Any) -> None:
    """Positive: the same for the second group, whose names carry the group's hyphen."""
    case, _ = gather(ci, coverage_files("ha-minimum"), group="ha-minimum", digest=D2)
    assert case == "tested"


def test_gather_all_confirmed(ci: Any) -> None:
    """Positive: every part's confirmed file naming the accepted run and digest, marker_ok →
    confirmed (a confirmed part has no record)."""
    assert gather(ci, confirmed_files("ha"))[0] == "confirmed"
    case, _ = gather(ci, confirmed_files("ha-minimum"), group="ha-minimum", digest=D2)
    assert case == "confirmed"


@pytest.mark.parametrize("job", ["parts", "page", "browser"])
@pytest.mark.parametrize("value", ["failure", "skipped", "cancelled", "", MISSING])
@pytest.mark.parametrize("kind", ["tested", "confirmed"])
def test_gather_fails_where_a_result_is_not_success(
    ci: Any, job: str, value: Any, kind: str
) -> None:
    """Negative: artifacts outlive an attempt, so files alone prove nothing: the parts', page's
    or browser's result not success → failed, with every part's files in place."""
    results = dict(GOOD_RESULTS)
    set_key(results, job, value)
    files = coverage_files("ha") if kind == "tested" else confirmed_files("ha")
    case, message = gather(ci, files, results=results)
    assert case == "failed"
    assert message


def test_gather_mixed_asks_for_all_jobs_to_run_again(ci: Any) -> None:
    """Negative: some parts tested, some confirmed (a package released during the start) → mixed,
    and the message says to re-run all jobs."""
    kinds = {**dict.fromkeys(PART_NAMES, "confirmed"), "core": "tested", "1": "tested"}
    files = part_files("ha", kinds)
    case, message = gather(ci, files)
    assert case == "mixed"
    assert "re-run all jobs" in message
    one = part_files("ha", {**dict.fromkeys(PART_NAMES, "confirmed"), "core": "tested"})
    assert gather(ci, one)[0] == "mixed"
    last = part_files("ha", {**dict.fromkeys(PART_NAMES, "tested"), LAST: "confirmed"})
    assert gather(ci, last)[0] == "mixed"


@pytest.mark.parametrize(
    ("marker_ok", "run", "digest"),
    [
        (False, RUN_ID, D1),
        (True, RUN_ID + 1, D1),
        (True, RUN_ID, D2),
        (True, None, D1),
        (True, RUN_ID, None),
    ],
    ids=["no-marker", "another-run", "another-digest", "no-run", "no-digest"],
)
def test_gather_confirmed_without_the_marker_it_names_fails(
    ci: Any, marker_ok: bool, run: Any, digest: Any
) -> None:
    """Negative: every part's confirmed file passes only with marker_ok and each naming the
    accepted run and this version's digest."""
    case, message = gather(ci, confirmed_files("ha"), marker_ok=marker_ok, run=run, digest=digest)
    assert case == "failed"
    assert message


BAD_PART_SETS = [
    pytest.param({**dict.fromkeys(PART_NAMES, "tested"), "3": "none"}, id="one-part-missing"),
    pytest.param({**dict.fromkeys(PART_NAMES, "tested"), LAST: "none"}, id="the-last-part-missing"),
    pytest.param({**dict.fromkeys(PART_NAMES, "tested"), "3": "both"}, id="one-part-both"),
    pytest.param(dict.fromkeys(PART_NAMES, "both"), id="all-both"),
    pytest.param(dict.fromkeys(PART_NAMES, "none"), id="no-files"),
    pytest.param(
        {**dict.fromkeys(PART_NAMES, "confirmed"), "core": "none"}, id="confirmed-and-none"
    ),
    pytest.param({**dict.fromkeys(PART_NAMES, "confirmed"), LAST: "both"}, id="confirmed-and-both"),
    pytest.param(
        {**dict.fromkeys(PART_NAMES, "confirmed"), LAST: "none"}, id="confirmed-the-last-missing"
    ),
]


@pytest.mark.parametrize("kinds", BAD_PART_SETS)
def test_gather_fails_where_a_part_has_both_files_or_neither(
    ci: Any, kinds: dict[str, str]
) -> None:
    """Negative: a part with its coverage and its confirmed file, or with neither → failed."""
    case, message = gather(ci, part_files("ha", kinds))
    assert case == "failed"
    assert message


@pytest.mark.parametrize(
    "name",
    [
        "coverage.ha-minimum-core",
        f"coverage.ha-{BEYOND}",
        "coverage.ha",
        "coverage.other-core",
        "coverage.ha-",
        "installed.ha-minimum-1.txt",
        f"installed.ha-{BEYOND}.txt",
        "installed.other-2.txt",
        "confirmed.ha-minimum-core",
        f"confirmed.ha-{BEYOND}",
        "confirmed.other-3",
        f"record.ha-{BEYOND}.json",
        "record.ha-minimum-1.json",
        "record.other-1.json",
        "record.ha-core.json",
        "record.ha-0.json",
        "record.ha-2",
        "record.ha-2.txt",
        "record.ha.json",
    ],
)
@pytest.mark.parametrize("kind", ["tested", "confirmed"])
def test_gather_fails_on_a_file_of_another_version_or_part(ci: Any, name: str, kind: str) -> None:
    """Negative: a coverage, installed, confirmed or record file not of this group's parts
    (the other version's, another part's, the core's record, a part beyond the count) → failed,
    even where every part's files are in place."""
    files = coverage_files("ha") if kind == "tested" else confirmed_files("ha")
    files[name] = record_text("1") if name.startswith("record.") else "x"
    assert gather(ci, files)[0] == "failed"


# The record (W52, "The number checked at run time"): each part dealt by `--part K/N` that tested
# leaves `record.<group>-<part>.json`; the gathering refuses a missing or unreadable one, K other
# than its part, N other than the count, `collected` differing between parts, or `kept` figures
# that do not add up to `collected` — so a command at the wrong N never passes with tests unrun.


def every_record(**kw: Callable[[str], Any]) -> Callable[[dict[str, Any]], None]:
    """Every part's record rewritten, each field from a function of the part."""

    def edit(files: dict[str, Any]) -> None:
        for part in DEALT:
            files[record_name("ha", part)] = record_text(
                part, **{name: make(part) for name, make in kw.items()}
            )

    return edit


def one_record(part: str, text: Any) -> Callable[[dict[str, Any]], None]:
    return lambda files: files.__setitem__(record_name("ha", part), text)


def one_record_with(part: str, **over: Any) -> Callable[[dict[str, Any]], None]:
    return one_record(part, record_text(part, **over))


def drop_record(part: str) -> Callable[[dict[str, Any]], None]:
    return lambda files: files.pop(record_name("ha", part))


def swap_records(first: str, second: str) -> Callable[[dict[str, Any]], None]:
    def edit(files: dict[str, Any]) -> None:
        a, b = record_name("ha", first), record_name("ha", second)
        files[a], files[b] = files[b], files[a]

    return edit


def four_part_run(files: dict[str, Any]) -> None:
    """What a run at `--part K/4` leaves under six-part PARTS: the core and parts 1–4 tested,
    their records saying `K/4` and adding up; parts 5 and 6 never ran."""
    for part in PART_NAMES[5:]:
        for name in (f"coverage.ha-{part}", f"installed.ha-{part}.txt", record_name("ha", part)):
            files.pop(name)
    for part in PART_NAMES[1:5]:
        files[record_name("ha", part)] = record_text(
            part, spec=f"{part}/4", kept=kept_of(int(part), 4)
        )


def a_command_at_four(files: dict[str, Any]) -> None:
    """Every part of six ran, but its command said `/4` (the critic's case): N too small, and
    parts 5 and 6 cannot be K of 4."""
    every_record(spec=lambda p: f"{p}/4", kept=lambda p: kept_of(int(p), 4) if int(p) <= 4 else 0)(
        files
    )


def counts_that_hold_as_numbers(collected: Any, kept: Any) -> Callable[[dict[str, Any]], None]:
    """Six records whose kept add up to collected only if a bool or a float counts as a whole
    number: six tests, one per part."""

    def edit(files: dict[str, Any]) -> None:
        for part in DEALT:
            files[record_name("ha", part)] = record_text(part, collected=collected, kept=kept)

    return edit


BAD_RECORDS = [
    # N other than the count, K other than the part.
    pytest.param(every_record(spec=lambda p: f"{p}/4"), id="n-too-small-everywhere"),
    pytest.param(a_command_at_four, id="a-command-at-four"),
    pytest.param(four_part_run, id="a-four-part-run-only"),
    pytest.param(every_record(spec=lambda p: f"{p}/8"), id="n-too-large-everywhere"),
    pytest.param(
        every_record(spec=lambda p: f"{p}/8", kept=lambda p: kept_of(int(p), 8)),
        id="n-too-large-its-own-shares",
    ),
    pytest.param(every_record(spec=lambda p: f"{p}/5"), id="n-one-fewer-everywhere"),
    pytest.param(one_record_with("3", spec="3/4"), id="n-wrong-in-one-part"),
    pytest.param(one_record_with(LAST, spec=f"{LAST}/7"), id="n-wrong-in-the-last-part"),
    pytest.param(one_record_with("2", spec="3/6"), id="k-other-than-its-part"),
    pytest.param(swap_records("2", "3"), id="k-two-records-swapped"),
    pytest.param(every_record(spec=lambda p: "1/6"), id="k-every-record-says-part-1"),
    pytest.param(one_record_with("2", spec="0/6"), id="k-zero"),
    pytest.param(one_record_with("2", spec=f"{BEYOND}/6"), id="k-beyond-n"),
    # The form of `part`.
    pytest.param(one_record_with("2", spec="2"), id="part-without-n"),
    pytest.param(one_record_with("2", spec="2/6/1"), id="part-three-numbers"),
    pytest.param(one_record_with("2", spec=" 2/6"), id="part-with-a-space"),
    pytest.param(one_record_with("2", spec="2/6\n"), id="part-with-a-line-end"),
    pytest.param(one_record_with("2", spec=""), id="part-empty"),
    pytest.param(one_record_with("2", spec=2), id="part-a-number"),
    pytest.param(
        one_record("2", json.dumps({"part": None, "collected": COLLECTED, "kept": kept_of(2, 6)})),
        id="part-null",
    ),
    pytest.param(one_record_with("2", spec=["2", "6"]), id="part-a-list"),
    # Missing or unreadable.
    pytest.param(drop_record("3"), id="a-record-missing"),
    pytest.param(drop_record(LAST), id="the-last-record-missing"),
    pytest.param(lambda f: [f.pop(record_name("ha", p)) for p in DEALT], id="no-record-at-all"),
    pytest.param(one_record("2", None), id="record-unreadable"),
    pytest.param(one_record("2", ""), id="record-empty"),
    pytest.param(one_record("2", "not json"), id="record-not-json"),
    pytest.param(one_record("2", "{"), id="record-cut"),
    pytest.param(one_record("2", "[1, 2]"), id="record-a-list"),
    pytest.param(one_record("2", '"2/6"'), id="record-a-string"),
    pytest.param(one_record("2", "null"), id="record-null"),
    pytest.param(one_record("2", "{}"), id="record-an-empty-object"),
    pytest.param(
        one_record("2", json.dumps({"part": "2/6", "kept": kept_of(2, 6)})), id="no-collected"
    ),
    pytest.param(
        one_record("2", json.dumps({"part": "2/6", "collected": COLLECTED})), id="no-kept"
    ),
    pytest.param(
        one_record("2", json.dumps({"collected": COLLECTED, "kept": kept_of(2, 6)})),
        id="no-part",
    ),
    # The counts: wrong type, NaN, range.
    pytest.param(one_record_with("2", collected=str(COLLECTED)), id="collected-as-text"),
    pytest.param(one_record_with("2", kept=str(kept_of(2, 6))), id="kept-as-text"),
    pytest.param(one_record_with("2", collected=None), id="collected-null"),
    pytest.param(one_record_with("2", kept=None), id="kept-null"),
    pytest.param(
        one_record("2", f'{{"part": "2/6", "collected": NaN, "kept": {kept_of(2, 6)}}}'),
        id="collected-nan",
    ),
    pytest.param(
        one_record("2", f'{{"part": "2/6", "collected": {COLLECTED}, "kept": NaN}}'),
        id="kept-nan",
    ),
    pytest.param(
        one_record("2", f'{{"part": "2/6", "collected": Infinity, "kept": {kept_of(2, 6)}}}'),
        id="collected-infinite",
    ),
    pytest.param(counts_that_hold_as_numbers(6, True), id="kept-as-true-adding-up"),
    pytest.param(counts_that_hold_as_numbers(6.0, 1.0), id="counts-as-floats-adding-up"),
    pytest.param(counts_that_hold_as_numbers(True, 1), id="collected-as-true"),
    # A key more than the three, or one written twice (as text: a dict cannot hold it).
    pytest.param(one_record_with("2", stale=True), id="an-extra-key"),
    pytest.param(
        one_record(
            "2",
            f'{{"part": "3/6", "part": "2/6", "collected": {COLLECTED}, "kept": {kept_of(2, 6)}}}',
        ),
        id="part-twice",
    ),
    pytest.param(
        one_record(
            "2",
            f'{{"part": "2/6", "collected": {COLLECTED + 1}, "collected": {COLLECTED}, '
            f'"kept": {kept_of(2, 6)}}}',
        ),
        id="collected-twice",
    ),
    # Contradictory: `collected` differs, `kept` does not add up.
    pytest.param(one_record_with("3", collected=COLLECTED + 1), id="collected-differs-in-one"),
    pytest.param(
        every_record(collected=lambda p: COLLECTED + int(p)), id="collected-differs-everywhere"
    ),
    pytest.param(one_record_with("2", kept=kept_of(2, 6) - 1), id="kept-adding-up-to-less"),
    pytest.param(one_record_with("2", kept=kept_of(2, 6) + 1), id="kept-adding-up-to-more"),
    pytest.param(
        every_record(collected=lambda p: COLLECTED * 2), id="collected-twice-what-was-kept"
    ),
    pytest.param(
        lambda f: (
            one_record_with("2", kept=-1)(f),
            one_record_with("3", kept=kept_of(3, 6) + kept_of(2, 6) + 1)(f),
        ),
        id="kept-negative-the-sum-holding",
    ),
    pytest.param(
        lambda f: (
            one_record_with("2", kept=0)(f),
            one_record_with("3", kept=kept_of(3, 6) + kept_of(2, 6))(f),
        ),
        id="one-part-kept-all-of-anothers-the-sum-holding",
    ),
]


@pytest.mark.parametrize("mutate", BAD_RECORDS)
def test_gather_fails_on_a_record_that_does_not_prove_every_test_ran_once(
    ci: Any, mutate: Callable[..., Any]
) -> None:
    """Negative: every part tested, but a record missing, unreadable or of the wrong form, N or K
    wrong (a command at `/4` or `/8`), `collected` differing, or `kept` not adding up → failed,
    never tested: the floors are not reached and no marker follows."""
    files = coverage_files("ha")
    mutate(files)
    case, message = gather(ci, files)
    assert case == "failed"
    assert message


def test_gather_fails_where_no_test_was_collected(ci: Any) -> None:
    """Negative (the cautious reading; the plan names it for `check-record` only): every record
    says nothing was collected and nothing kept — the sum holds, yet no test ran → failed."""
    files = coverage_files("ha")
    for part in DEALT:
        files[record_name("ha", part)] = record_text(part, collected=0, kept=0)
    assert gather(ci, files)[0] == "failed"


@pytest.mark.parametrize(
    "name", [record_name("ha", "2"), record_name("ha", LAST), record_name("ha", "core")]
)
def test_gather_a_record_beside_a_confirmed_file_is_a_stray_file(ci: Any, name: str) -> None:
    """Negative: a confirmed part ran no test, so a record beside it (or one for the core) is a
    stray file → failed, never confirmed."""
    files = confirmed_files("ha")
    files[name] = record_text("2")
    case, message = gather(ci, files)
    assert case == "failed"
    assert message


def test_gather_a_record_for_the_core_beside_tested_parts_fails(ci: Any) -> None:
    files = coverage_files("ha")
    files[record_name("ha", "core")] = record_text("1")
    assert gather(ci, files)[0] == "failed"


def test_gather_fails_on_the_other_versions_files_sent_here(ci: Any) -> None:
    """Negative: asked for `ha`, given only the other version's files → failed."""
    assert gather(ci, coverage_files("ha-minimum"))[0] == "failed"
    assert gather(ci, confirmed_files("ha-minimum"))[0] == "failed"


def test_gather_fails_on_an_unreadable_confirmed_file(ci: Any) -> None:
    """Negative: a confirmed file unreadable (None) → failed, not confirmed."""
    files = confirmed_files("ha")
    files["confirmed.ha-1"] = None
    assert gather(ci, files)[0] == "failed"


@pytest.mark.parametrize("group", ["", "x", "HA", None])
def test_gather_fails_for_an_unknown_group(ci: Any, group: Any) -> None:
    """Negative: a group that is not one of the two → failed."""
    assert gather(ci, coverage_files("ha"), group=group)[0] == "failed"


def test_gather_fails_on_no_files(ci: Any) -> None:
    """Negative: an empty download folder → failed."""
    assert gather(ci, {})[0] == "failed"


# --- build_marker --------------------------------------------------------------------------


def build(ci: Any, **over: Any) -> tuple[Any, str]:
    kwargs: dict[str, Any] = {
        "tree": TREE,
        "commit": COMMIT,
        "run_id": 901,
        "run_attempt": 2,
        "event": "pull_request",
        "run_date": NOW,
        "marker_ok": False,
        "accepted_evidence": None,
        "results": dict(ALL_RESULTS),
        "files": both_groups_tested(),
    }
    kwargs.update(over)
    return ci.build_marker(**kwargs)


def test_build_marker_where_every_job_tested(ci: Any) -> None:
    """Positive: the marker carries the tree, commit, run, attempt, event, dates, and per version
    its digest and sorted list; the evidence date is the run's."""
    marker, message = build(ci)
    assert isinstance(message, str)
    assert marker is not None
    assert marker["version"] == 1
    assert marker["tree"] == TREE
    assert marker["commit"] == COMMIT
    assert marker["run_id"] == 901
    assert marker["run_attempt"] == 2
    assert marker["event"] == "pull_request"
    assert marker["created"] == ts(NOW)
    assert marker["evidence_date"] == ts(NOW)
    assert set(marker["groups"]) == set(GROUP_NAMES)
    for group in GROUP_NAMES:
        assert marker["groups"][group]["digest"] == DIGESTS[group]
        assert marker["groups"][group]["packages"] == sorted(LISTS[group])
    json.dumps(marker)  # JSON-serialisable


def test_build_marker_page_confirmed_takes_the_accepted_evidence_date(ci: Any) -> None:
    """Positive: with a marker accepted, the evidence date is the accepted marker's."""
    marker, _ = build(ci, marker_ok=True, accepted_evidence=EVIDENCE)
    assert marker is not None
    assert marker["created"] == ts(NOW)
    assert marker["evidence_date"] == ts(EVIDENCE)


def test_build_marker_round_trips_through_accept_marker(ci: Any) -> None:
    """The marker the script writes is one the script accepts (same tree, run, attempt)."""
    marker, _ = build(ci)
    assert marker is not None
    cand = ci.Candidate(artifact_id=1, run_id=901, created_at=NOW, run_attempt=2)
    got = ci.accept_marker(cand, marker, TREE, NOW + dt.timedelta(minutes=5))
    assert got is not None
    assert got.digests == DIGESTS


def test_build_marker_ignores_a_pip_line_and_comments_in_the_files(ci: Any) -> None:
    """Positive: pip in an installed file does not change the list the marker carries."""
    files = both_groups_tested()
    text = files["installed.ha-core.txt"]
    assert text is not None
    files["installed.ha-core.txt"] = text + "pip==25.0\n"
    marker, _ = build(ci, files=files)
    assert marker is not None
    assert marker["groups"]["ha"]["packages"] == sorted(LISTS["ha"])


def _drop_file(name: str) -> Callable[[dict[str, Any]], None]:
    return lambda files: files.pop(name)


def _put(name: str, value: Any) -> Callable[[dict[str, Any]], None]:
    return lambda files: files.__setitem__(name, value)


def _another_list(name: str, group: str, part: str) -> Callable[[dict[str, Any]], None]:
    other = [*LISTS[group], "zeta==9"]
    return lambda files: files.__setitem__(name, installed_text(group, part, other))


BAD_BUILDS = [
    pytest.param(_put("confirmed.ha-core", confirmed_text("ha", "core")), id="a-confirmed-file"),
    pytest.param(
        _put(f"confirmed.ha-minimum-{LAST}", confirmed_text("ha-minimum", LAST)),
        id="a-confirmed-file-2",
    ),
    pytest.param(_drop_file("installed.ha-core.txt"), id="installed-missing"),
    pytest.param(_drop_file("installed.ha-minimum-3.txt"), id="installed-minimum-missing"),
    pytest.param(_drop_file(f"installed.ha-{LAST}.txt"), id="the-last-parts-list-missing"),
    pytest.param(
        _drop_file(f"installed.ha-minimum-{LAST}.txt"), id="the-last-minimum-list-missing"
    ),
    pytest.param(
        _put(f"installed.ha-{LAST}.txt", installed_text("ha", LAST, [*LISTS["ha"], "zeta==9"])),
        id="the-last-parts-digest-differs",
    ),
    pytest.param(_drop_file(record_name("ha", LAST)), id="the-last-record-missing"),
    pytest.param(_drop_file(record_name("ha-minimum", LAST)), id="the-last-minimum-record-missing"),
    pytest.param(_put(record_name("ha-minimum", "2"), None), id="a-record-unreadable"),
    pytest.param(_put(record_name("ha", "2"), "{"), id="a-record-cut"),
    pytest.param(_put(record_name("ha", "core"), record_text("1")), id="a-record-for-the-core"),
    pytest.param(_put(record_name("ha", BEYOND), record_text("1")), id="a-record-beyond-the-count"),
    pytest.param(_put("installed.ha-1.txt", None), id="installed-unreadable"),
    pytest.param(_put("installed.ha-1.txt", ""), id="installed-empty"),
    pytest.param(_put("installed.ha-1.txt", "# digest: " + D1 + "\n"), id="installed-no-packages"),
    pytest.param(_put("installed.ha-1.txt", "alpha==1.0\n"), id="installed-no-digest"),
    pytest.param(
        _put("installed.ha-1.txt", installed_text("ha", "1", LISTS["ha"], digest="0" * 64)),
        id="digest-not-its-fingerprint",
    ),
    pytest.param(
        _put("installed.ha-2.txt", installed_text("ha", "2", LISTS["ha"], digest=D2)),
        id="digest-of-the-other-version",
    ),
    pytest.param(
        _put("installed.ha-2.txt", installed_text("ha", "2", LISTS["ha"]) + "-e .\n"),
        id="installed-an-editable-line",
    ),
    pytest.param(_another_list("installed.ha-3.txt", "ha", "3"), id="one-part-another-list"),
    pytest.param(
        _another_list("installed.ha-minimum-core.txt", "ha-minimum", "core"),
        id="one-minimum-part-another-list",
    ),
]


@pytest.mark.parametrize("mutate", BAD_BUILDS)
def test_build_marker_writes_none_on_a_bad_file(ci: Any, mutate: Callable[..., Any]) -> None:
    """Negative: a confirmed file, a missing or unreadable installed file or record, a digest
    that is not its own fingerprint, or parts' digests that differ → no marker, and a reason."""
    files = both_groups_tested()
    mutate(files)
    marker, message = build(ci, files=files)
    assert marker is None
    assert message


@pytest.mark.parametrize("mutate", BAD_RECORDS)
@pytest.mark.parametrize("group", GROUP_NAMES)
def test_build_marker_writes_none_on_a_record_that_does_not_prove_every_test_ran_once(
    ci: Any, mutate: Callable[..., Any], group: str
) -> None:
    """Negative: either version's records with N too small or too large, K wrong, `kept` not
    adding up, or missing or unreadable → no marker, and a reason (the gathering's cases, as
    the marker's writer must not trust that the gathering ran)."""
    own = coverage_files("ha")
    mutate(own)
    other = "ha-minimum" if group == "ha" else "ha"
    files = {**coverage_files(other), **as_group(own, group)}
    marker, message = build(ci, files=files)
    assert marker is None
    assert message


def as_group(files: Mapping[str, str | None], group: str) -> dict[str, str | None]:
    """The first group's tested files as `group`'s: the same parts and records, each part's
    coverage and list written for `group` itself."""
    out: dict[str, str | None] = {}
    for name, text in files.items():
        found = re.fullmatch(r"(coverage|installed|record)\.ha-([^.]+)(?:\.txt|\.json)?", name)
        assert found is not None, name
        kind, part = found.groups()
        if kind == "record":
            out[record_name(group, part)] = text
        elif kind == "coverage":
            out[f"coverage.{group}-{part}"] = text
        else:
            out[f"installed.{group}-{part}.txt"] = installed_text(group, part, LISTS[group])
    return out


def test_build_marker_where_every_job_tested_with_good_records(ci: Any) -> None:
    """Positive: both versions' every part tested, its list and its record good → a marker."""
    files = both_groups_tested()
    assert sum(name.startswith("record.") for name in files) == 2 * len(DEALT)
    marker, _ = build(ci, files=files)
    assert marker is not None
    assert as_group(coverage_files("ha"), "ha-minimum") == coverage_files("ha-minimum")


def test_build_marker_confirmed_without_an_accepted_evidence_date(ci: Any) -> None:
    """Negative: a marker accepted but no evidence date to carry → none."""
    marker, message = build(ci, marker_ok=True, accepted_evidence=None)
    assert marker is None
    assert message


@pytest.mark.parametrize("job", ["parts", "page", "browser", "ha", "ha-minimum", "verdict"])
@pytest.mark.parametrize("value", ["failure", "skipped", "cancelled", "", MISSING])
def test_build_marker_writes_none_unless_every_job_succeeded(ci: Any, job: str, value: Any) -> None:
    """Negative: any of the six results not success (or missing) → no marker."""
    results = dict(ALL_RESULTS)
    set_key(results, job, value)
    marker, message = build(ci, results=results)
    assert marker is None
    assert message


def test_build_marker_with_no_files(ci: Any) -> None:
    """Negative: no downloaded files at all → no marker."""
    marker, message = build(ci, files={})
    assert marker is None
    assert message


def test_build_marker_one_group_only(ci: Any) -> None:
    """Negative: only one version's files came in → no marker."""
    marker, _ = build(ci, files=coverage_files("ha"))
    assert marker is None


# --- package_changes -----------------------------------------------------------------------


def test_package_changes_names_added_removed_and_changed(ci: Any) -> None:
    """Positive: each differing name with the marker's and the installed version, sorted."""
    marker = {"a": "1", "b": "1", "c": "1", "same": "3"}
    installed = {"a": "1", "b": "2", "d": "1", "same": "3"}
    assert ci.package_changes(marker, installed) == [
        ("b", "1", "2"),
        ("c", "1", None),
        ("d", None, "1"),
    ]


def test_package_changes_of_equal_and_empty_lists(ci: Any) -> None:
    """No difference → nothing; against an empty marker every installed name is added."""
    assert ci.package_changes({"a": "1"}, {"a": "1"}) == []
    assert ci.package_changes({}, {}) == []
    assert ci.package_changes({}, {"b": "1", "a": "2"}) == [("a", None, "2"), ("b", None, "1")]


# --- pins_from, newest_pypi, differs, early_warnings ---------------------------------------

VT_COMMIT = "0123456789abcdef0123456789abcdef01234567"
SP_COMMIT = "fedcba9876543210fedcba9876543210fedcba98"
PYPROJECT = (
    '[dependency-groups]\ntest = [\n    "vtherm-api==7.8.9",\n    "ruff==1.0.0",\n]\n'
    'ha = ["pytest-homeassistant==2026.1.1"]\n'
)
ACTION = (
    "runs:\n  using: composite\n  steps:\n    - run: |\n"
    "        fetch jmcollin78/versatile_thermostat {vt} \\\n          versatile_thermostat-1.2.3\n"
    "        fetch KipK/vtherm_smartpi {sp} vtherm_smartpi-4.5.6\n"
)
LOCK = json.dumps(
    {
        "name": "page",
        "lockfileVersion": 3,
        "packages": {
            "": {"dependencies": {"@vtherm/dashboard-sdk": "2.3.4", "lit": "3.3.3"}},
            "node_modules/@vtherm/dashboard-sdk": {
                "version": "2.3.4",
                "resolved": "https://registry.example.invalid/sdk-2.3.4.tgz",
            },
        },
    },
    indent=2,
)
DASH = '#!/usr/bin/env bash\nset -euo pipefail\n\nVERSION="5.6.7"\nSHA256="{sha}"\n'
GOOD_PINS = {
    "vtherm-api": "7.8.9",
    "versatile_thermostat": VT_COMMIT,
    "vtherm_smartpi": SP_COMMIT,
    "dashboard-sdk": "2.3.4",
    "dashboard": "5.6.7",
}


def pins(ci: Any, **over: str) -> dict[str, str | None]:
    texts = {
        "pyproject": PYPROJECT,
        "action": ACTION.format(vt=VT_COMMIT, sp=SP_COMMIT),
        "lock": LOCK,
        "dashboard_script": DASH.format(sha="a" * 64),
    }
    texts.update(over)
    return ci.pins_from(
        texts["pyproject"], texts["action"], texts["lock"], texts["dashboard_script"]
    )


def test_pins_from_finds_every_pin(ci: Any) -> None:
    """Positive: the five pins from the four files' forms."""
    assert pins(ci) == GOOD_PINS


def test_pins_from_the_real_repository_finds_every_pin(ci: Any) -> None:
    """The real files' form: every pin found (not None), and equal to what an independent read of
    each file says — so a change of those files' form shows here."""
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    action = (ROOT / ".github/actions/test-env/action.yml").read_text(encoding="utf-8")
    lock = (ROOT / "frontend/package-lock.json").read_text(encoding="utf-8")
    script = (ROOT / "scripts/bootstrap_dashboard.sh").read_text(encoding="utf-8")
    found = ci.pins_from(pyproject, action, lock, script)
    assert set(found) == set(GOOD_PINS)
    assert all(found[key] for key in GOOD_PINS), found
    api = [
        r.partition("==")[2]
        for r in tomllib.loads(pyproject)["dependency-groups"]["test"]
        if isinstance(r, str) and r.startswith("vtherm-api==")
    ]
    assert found["vtherm-api"] == api[0]
    commits = re.findall(r"fetch \S+/(versatile_thermostat|vtherm_smartpi) ([0-9a-f]{40})", action)
    assert found["versatile_thermostat"] == dict(commits)["versatile_thermostat"]
    assert found["vtherm_smartpi"] == dict(commits)["vtherm_smartpi"]
    sdk = json.loads(lock)["packages"]["node_modules/@vtherm/dashboard-sdk"]["version"]
    assert found["dashboard-sdk"] == sdk
    assert found["dashboard"] == re.search(r'^VERSION="([^"]+)"', script, re.M).group(1)  # type: ignore[union-attr]


@pytest.mark.parametrize(
    ("override", "lost"),
    [
        ({"pyproject": PYPROJECT.replace("==7.8.9", ">=7.8.9")}, "vtherm-api"),
        ({"pyproject": PYPROJECT.replace('"vtherm-api==7.8.9",', "")}, "vtherm-api"),
        ({"pyproject": PYPROJECT.replace("==7.8.9", "==")}, "vtherm-api"),
        ({"pyproject": PYPROJECT.replace("==7.8.9", "==not a version")}, "vtherm-api"),
        ({"pyproject": "[dependency-groups\ntest = ["}, "vtherm-api"),
        ({"pyproject": ""}, "vtherm-api"),
        (
            {
                "pyproject": PYPROJECT.replace(
                    '"vtherm-api==7.8.9",', '"vtherm-api==7.8.9", "vtherm-api==7.8.8",'
                )
            },
            "vtherm-api",
        ),
        ({"action": ACTION.format(vt="abc123", sp=SP_COMMIT)}, "versatile_thermostat"),
        ({"action": ACTION.format(vt=VT_COMMIT + "0", sp=SP_COMMIT)}, "versatile_thermostat"),
        ({"action": ACTION.format(vt="v1.2.3", sp=SP_COMMIT)}, "versatile_thermostat"),
        ({"action": ACTION.format(vt=VT_COMMIT, sp="main")}, "vtherm_smartpi"),
        ({"action": ACTION.format(vt=VT_COMMIT, sp="")}, "vtherm_smartpi"),
        (
            {
                "action": ACTION.format(vt=VT_COMMIT, sp=SP_COMMIT).replace(
                    "fetch KipK/", "# fetch KipK/"
                )
            },
            "vtherm_smartpi",
        ),
        ({"action": ""}, "versatile_thermostat+vtherm_smartpi"),
        ({"lock": "not json"}, "dashboard-sdk"),
        ({"lock": ""}, "dashboard-sdk"),
        ({"lock": "[]"}, "dashboard-sdk"),
        ({"lock": json.dumps({"packages": {}})}, "dashboard-sdk"),
        ({"lock": LOCK.replace('"version": "2.3.4"', '"version": ""')}, "dashboard-sdk"),
        ({"lock": LOCK.replace('"version": "2.3.4"', '"version": 5')}, "dashboard-sdk"),
        ({"lock": LOCK.replace('"version": "2.3.4"', '"version": "latest"')}, "dashboard-sdk"),
        ({"dashboard_script": "#!/bin/sh\n"}, "dashboard"),
        ({"dashboard_script": DASH.format(sha="x").replace('"5.6.7"', '""')}, "dashboard"),
        ({"dashboard_script": DASH.format(sha="x").replace('"5.6.7"', '"5 6"')}, "dashboard"),
        ({"dashboard_script": DASH.format(sha="x").replace("VERSION", "# VERSION")}, "dashboard"),
        ({"dashboard_script": ""}, "dashboard"),
    ],
    ids=lambda v: repr(v)[:50] if not isinstance(v, dict) else next(iter(v)),
)
def test_pins_from_a_pin_not_found_or_malformed_is_none(
    ci: Any, override: dict[str, str], lost: str
) -> None:
    """Negative: a pin not found or malformed is None (so its early warning runs), and the
    others are still found (an empty action file loses both pins it holds: `a+b`)."""
    got = pins(ci, **override)
    lost_keys = lost.split("+")
    for key in lost_keys:
        assert got[key] is None, key
    assert {k: v for k, v in got.items() if k not in lost_keys} == {
        k: v for k, v in GOOD_PINS.items() if k not in lost_keys
    }


def pypi(**releases: Any) -> dict[str, Any]:
    return {"info": {"version": "0"}, "releases": releases}


FILE_OK = [{"filename": "x.whl", "yanked": False}]
FILE_YANKED = [{"filename": "x.whl", "yanked": True}]


def test_newest_pypi_takes_the_highest_final_release(ci: Any) -> None:
    """Positive: a numeric comparison (1.10 over 1.9), post releases above their base."""
    doc = pypi(**{"1.9": FILE_OK, "1.10": FILE_OK, "1.2": FILE_OK, "0.14.1": FILE_OK})
    assert ci.newest_pypi(doc) == "1.10"
    assert ci.newest_pypi(pypi(**{"1.0": FILE_OK, "1.0.post1": FILE_OK})) == "1.0.post1"
    assert ci.newest_pypi(pypi(**{"2": FILE_OK, "1.5.3": FILE_OK})) == "2"


def test_newest_pypi_skips_pre_releases_and_yanked_ones(ci: Any) -> None:
    """Positive: a newer pre-release, or a newer yanked release, is not the newest."""
    doc = pypi(
        **{
            "1.0": FILE_OK,
            "2.0rc1": FILE_OK,
            "2.0a1": FILE_OK,
            "2.0b2": FILE_OK,
            "2.0.dev1": FILE_OK,
            "1.5": FILE_YANKED,
        }
    )
    assert ci.newest_pypi(doc) == "1.0"


def test_newest_pypi_a_release_with_one_file_left_counts(ci: Any) -> None:
    """Positive: not every file yanked → the release counts; a file with no `yanked` key too."""
    both = [{"yanked": True}, {"yanked": False}]
    assert ci.newest_pypi(pypi(**{"1.0": FILE_OK, "1.1": both})) == "1.1"
    assert ci.newest_pypi(pypi(**{"1.0": FILE_OK, "1.1": [{"filename": "x"}]})) == "1.1"


@pytest.mark.parametrize(
    "document",
    [
        None,
        [],
        "x",
        5,
        {},
        {"releases": None},
        {"releases": []},
        {"releases": {}},
        {"releases": "1.0"},
        {"releases": {"1.0": "x"}},
        {"releases": {"1.0": None}},
        {"releases": {"1.0": []}},
        {"releases": {"1.0": {}}},
        {"releases": {"1.0": FILE_YANKED}},
        {"releases": {"1.0": [{"yanked": True}, {"yanked": True}]}},
        {"releases": {"2.0rc1": FILE_OK, "2.0a1": FILE_OK}},
        {"releases": {"1.0": FILE_YANKED, "2.0rc1": FILE_OK}},
        {"releases": {"abc": FILE_OK, "v1.0": FILE_OK, "1.0-1": FILE_OK, "": FILE_OK}},
        {"releases": {"1.0": ["x"]}},
        {"info": {"version": "9.9"}},
    ],
    ids=lambda d: repr(d)[:50],
)
def test_newest_pypi_finds_nothing_in_a_bad_or_empty_document(ci: Any, document: Any) -> None:
    """Negative: malformed, or only pre-releases or yanked releases, → None (no newer release
    found; the comparison then fails and the warning runs)."""
    assert ci.newest_pypi(document) is None


def test_differs_equal_is_no_warning_and_any_difference_is(ci: Any) -> None:
    """Positive: equal → False; newer or older → True; a leading v is dropped."""
    pin = {"a": "1.0", "b": "1.0", "c": "v2.0", "d": VT_COMMIT}
    newest = {"a": "1.0", "b": "1.1", "c": "2.0", "d": SP_COMMIT}
    assert ci.differs(pin, newest) == {"a": False, "b": True, "c": False, "d": True}
    assert ci.differs({"a": "1.0"}, {"a": "0.9"}) == {"a": True}
    assert ci.differs({"a": "1.0"}, {"a": "v1.0"}) == {"a": False}


@pytest.mark.parametrize(
    ("pin", "newest"),
    [
        (None, "1.0"),
        ("1.0", None),
        (None, None),
        ("", "1.0"),
        ("1.0", ""),
        ("", ""),
        ("1.0", "1.0 "),
        ("1.0", "vv1.0"),
    ],
)
def test_differs_missing_or_empty_side_runs_the_warning(
    ci: Any, pin: str | None, newest: str | None
) -> None:
    """Negative: a side missing, empty or oddly spelt counts as different → the warning runs."""
    assert ci.differs({"a": pin}, {"a": newest}) == {"a": True}


def test_differs_a_pin_with_no_newest_entry_runs_its_warning(ci: Any) -> None:
    """Negative: a key the newest mapping lacks is a difference, and extra keys are ignored."""
    assert ci.differs({"a": "1", "b": "2"}, {"a": "1", "z": "9"}) == {"a": False, "b": True}


ALL_FALSE = {"vtherm_api": False, "vt_smartpi": False, "dashboard_sdk": False}
ALL_TRUE = {"vtherm_api": True, "vt_smartpi": True, "dashboard_sdk": True}
NO_DIFF = dict.fromkeys(GOOD_PINS, False)


def warn(
    ci: Any,
    differ: Mapping[str, bool],
    *,
    event: str = "pull_request",
    base: str | None = "qas",
    marker_ok: bool = False,
    mode: str | None = None,
) -> dict[str, bool]:
    return ci.early_warnings(differ, make_event(ci, event, base), marker_ok, mode)


def test_early_warnings_on_the_schedule_every_one_runs(ci: Any) -> None:
    """Positive: the schedule runs every early warning, whatever differs."""
    assert warn(ci, NO_DIFF, event="schedule", base="main") == ALL_TRUE
    assert warn(ci, NO_DIFF, event="schedule", base="main", marker_ok=True) == ALL_TRUE


def test_early_warnings_by_hand(ci: Any) -> None:
    """Positive: by hand `if-newer` runs those that differ; anything else runs every one."""
    one = {**NO_DIFF, "versatile_thermostat": True}
    got = warn(ci, one, event="workflow_dispatch", base="qas", mode="if-newer")
    assert got == {"vtherm_api": False, "vt_smartpi": True, "dashboard_sdk": False}
    assert warn(ci, NO_DIFF, event="workflow_dispatch", mode="if-newer") == ALL_FALSE


@pytest.mark.parametrize(
    "mode", [None, "", "always", "IF-NEWER", "If-Newer", " if-newer", "newer", "x", "1"]
)
def test_early_warnings_by_hand_any_other_mode_is_always(ci: Any, mode: str | None) -> None:
    """Negative: an unknown value of the manual run's input counts as `always`."""
    assert warn(ci, NO_DIFF, event="workflow_dispatch", mode=mode) == ALL_TRUE


def test_early_warnings_aggregate_vt_and_smartpi_and_the_sdk_and_zip(ci: Any) -> None:
    """vt_smartpi is VT or SmartPI differing; dashboard_sdk is the SDK or the zip."""
    kw = {"event": "workflow_dispatch", "mode": "if-newer"}
    assert warn(ci, {**NO_DIFF, "vtherm_smartpi": True}, **kw) == {**ALL_FALSE, "vt_smartpi": True}
    assert warn(ci, {**NO_DIFF, "dashboard": True}, **kw) == {**ALL_FALSE, "dashboard_sdk": True}
    assert warn(ci, {**NO_DIFF, "dashboard-sdk": True}, **kw) == {
        **ALL_FALSE,
        "dashboard_sdk": True,
    }
    assert warn(ci, {**NO_DIFF, "vtherm-api": True}, **kw) == {**ALL_FALSE, "vtherm_api": True}


def test_early_warnings_on_a_pull_request_into_main_or_with_a_marker(ci: Any) -> None:
    """Positive: a pull request into main, or any run that accepted a marker, runs those that
    differ; other runs run none."""
    one = {**NO_DIFF, "vtherm-api": True}
    only_api = {**ALL_FALSE, "vtherm_api": True}
    assert warn(ci, one, base="main") == only_api
    assert warn(ci, NO_DIFF, base="main") == ALL_FALSE
    assert warn(ci, one, base="qas", marker_ok=True) == only_api
    assert warn(ci, one, event="push", base="qas", marker_ok=True) == only_api
    assert warn(ci, one, event="push", base="main", marker_ok=True) == only_api
    assert warn(ci, one, base="qas", marker_ok=False) == ALL_FALSE
    assert warn(ci, one, event="push", base="qas", marker_ok=False) == ALL_FALSE
    assert warn(ci, one, event="push", base="main", marker_ok=False) == ALL_FALSE


@pytest.mark.parametrize("event", ["schedule", "workflow_dispatch"])
@pytest.mark.parametrize("marker_ok", [False, True])
def test_early_warnings_comparison_failed_runs_every_warning(
    ci: Any, event: str, marker_ok: bool
) -> None:
    """Negative: a comparison that gave nothing (every key missing) runs every warning where the
    event would run those that differ."""
    got = warn(ci, {}, event=event, marker_ok=marker_ok, mode="if-newer")
    assert got == ALL_TRUE


def test_early_warnings_missing_keys_count_as_different(ci: Any) -> None:
    """Negative: a key missing in `differ` counts as True, per warning."""
    partial = {k: v for k, v in NO_DIFF.items() if k != "dashboard"}
    assert warn(ci, partial, base="main") == {**ALL_FALSE, "dashboard_sdk": True}
    assert warn(ci, {}, base="main") == ALL_TRUE
    partial = {k: v for k, v in NO_DIFF.items() if k != "vtherm_smartpi"}
    assert warn(ci, partial, base="qas", marker_ok=True) == {**ALL_FALSE, "vt_smartpi": True}


def test_early_warnings_upstream_release_beside_a_good_marker_runs_that_warning(ci: Any) -> None:
    """An upstream release other than a pin, with a good marker → that warning runs, and the
    marker stays as the marker says (the selection does not read upstream)."""
    sel = ci.select(make_event(ci), CODE, True, None)
    assert sel.marker_ok is True
    one = {**NO_DIFF, "dashboard-sdk": True}
    assert warn(ci, one, marker_ok=sel.marker_ok) == {**ALL_FALSE, "dashboard_sdk": True}


# --- the command line ----------------------------------------------------------------------

ENV_NAMES = [
    "MARKER_OK",
    "MARKER_RUN",
    "MARKER_DIGEST_HA",
    "MARKER_DIGEST_HA_MINIMUM",
    "MARKER_PACKAGES_HA",
    "MARKER_PACKAGES_HA_MINIMUM",
    "MARKER_EVIDENCE_DATE",
    "ImageOS",
    "ImageVersion",
    "GITHUB_STEP_SUMMARY",
    "GH_TOKEN",
    "GITHUB_TOKEN",
]


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """No step-environment variable of the job running these tests leaks into a command."""
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


class Out:
    def __init__(self, code: int, out: str, err: str) -> None:
        self.code = code
        self.text = out
        self.err = err
        self.lines = out.splitlines()
        self.values: dict[str, str] = {}
        for line in self.lines:
            name, sep, value = line.partition("=")
            assert sep == "=", f"not a name=value line: {line!r}"
            assert re.fullmatch(r"[a-z_]+", name), line
            assert name not in self.values, f"{name} printed twice"
            self.values[name] = value
            if value in ("True", "False", "TRUE", "FALSE"):
                raise AssertionError(f"booleans are lower case only: {line!r}")


def equals_form(argv: list[str]) -> list[str]:
    """`--name value` pairs as `--name=value`, as the workflow passes them: an empty value or
    one that begins with a dash is then still a value, never an option. The helpers build
    `name, value` pairs after the sub-command; a stray token stays as it is."""
    if not argv:
        return argv
    out = [argv[0]]
    rest = argv[1:]
    index = 0
    while index < len(rest):
        if rest[index].startswith("--") and "=" not in rest[index] and index + 1 < len(rest):
            out.append(f"{rest[index]}={rest[index + 1]}")
            index += 2
        else:
            out.append(rest[index])
            index += 1
    return out


def cli(ci: Any, capsys: pytest.CaptureFixture[str], argv: list[str], *, raw: bool = False) -> Out:
    capsys.readouterr()
    if not raw:
        argv = equals_form(argv)
    try:
        code = ci.main(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
    except Exception as exc:  # a crash: non-zero, never a pass
        code = 70
        print(f"crashed: {exc!r}", file=sys.stderr)
    captured = capsys.readouterr()
    return Out(code, captured.out, captured.err)


SELECT_KEYS = {
    "documents_only",
    "refused",
    "run",
    "marker_ok",
    "marker_run",
    "marker_evidence_date",
    "digest_ha",
    "digest_ha_minimum",
    "packages_ha",
    "packages_ha_minimum",
    "started",
}


def test_main_is_typed_as_the_interface_says(ci: Any, capsys: pytest.CaptureFixture[str]) -> None:
    """`main(argv)` returns an int and takes `None` for the process's arguments."""
    res = cli(
        ci,
        capsys,
        [
            "gate",
            "--selection-result",
            "success",
            "--documents-only",
            "false",
            "--refused",
            "false",
            "--run",
            "true",
        ],
    )
    assert isinstance(res.code, int)


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["bogus"],
        ["gate", "--nonsense", "x"],
        ["gate", "--selection-result"],
        ["select", "--event"],
    ],
    ids=repr,
)
def test_a_wrong_command_line_exits_2(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, argv: list[str]
) -> None:
    """Negative: no sub-command, an unknown one, an unknown option or a missing value → argparse's
    exit 2, with nothing on standard output."""
    res = cli(ci, capsys, argv)
    assert res.code == 2
    assert res.text == ""


# -- gate --


def gate_argv(selection: str, which: str | None, **over: str) -> list[str]:
    flags = {k: ("true" if k == which else "false") for k in ("documents_only", "refused", "run")}
    flags.update(over)
    return [
        "gate",
        "--selection-result",
        selection,
        "--documents-only",
        flags["documents_only"],
        "--refused",
        flags["refused"],
        "--run",
        flags["run"],
    ]


@pytest.mark.parametrize(("which", "code"), [("documents_only", 0), ("run", 0), ("refused", 1)])
def test_cli_gate(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, which: str, code: int
) -> None:
    """The gate prints `outcome=<which>`; exit 0 for documents_only and run, 1 for refused."""
    res = cli(ci, capsys, gate_argv("success", which))
    assert res.lines == [f"outcome={which}"]
    assert res.code == code


@pytest.mark.parametrize(
    "argv",
    [
        gate_argv("failure", "run"),
        gate_argv("skipped", "documents_only"),
        gate_argv("success", None),
        gate_argv("success", "run", refused="true"),
        gate_argv("success", "run", documents_only="true", refused="true"),
        gate_argv("success", "run", run="True"),
        gate_argv("success", "run", run="1"),
        gate_argv("success", "run", run=""),
    ],
    ids=lambda a: " ".join(a[2:]),
)
def test_cli_gate_broken_exits_1(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, argv: list[str]
) -> None:
    """Negative: a failed selection or outputs that are not exactly one `true` → `outcome=broken`
    and exit 1 (never a pass) — or a refusal of the command line itself (exit 2)."""
    res = cli(ci, capsys, argv)
    assert res.code in (1, 2)
    assert res.values.get("outcome", "broken") == "broken"


# -- verdict --


def verdict_argv(selection: str, which: str, **over: str) -> list[str]:
    results = {
        "parts": "success",
        "page": "success",
        "browser": "success",
        "ha": "success",
        "ha-minimum": "success",
    }
    results.update({k.replace("_", "-"): v for k, v in over.items()})
    flags = {k: ("true" if k == which else "false") for k in ("documents_only", "refused", "run")}
    return [
        "verdict",
        "--selection-result",
        selection,
        "--documents-only",
        flags["documents_only"],
        "--refused",
        flags["refused"],
        "--run",
        flags["run"],
        "--parts-result",
        results["parts"],
        "--page-result",
        results["page"],
        "--browser-result",
        results["browser"],
        "--ha-result",
        results["ha"],
        "--ha-minimum-result",
        results["ha-minimum"],
    ]


def test_cli_verdict_passes(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch
) -> None:
    """Positive: run with every job success, and documents only, exit 0; nothing on stdout."""
    for which in ("run", "documents_only"):
        res = cli(ci, capsys, verdict_argv("success", which))
        assert res.code == 0
        assert res.text == ""


@pytest.mark.parametrize("job", ["parts", "page", "browser", "ha", "ha_minimum"])
@pytest.mark.parametrize("value", ["failure", "skipped", "cancelled", ""])
def test_cli_verdict_fails_unless_every_job_succeeded(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, job: str, value: str
) -> None:
    """Negative: with `run`, one job not success → exit 1 (the required check fails)."""
    res = cli(ci, capsys, verdict_argv("success", "run", **{job: value}))
    assert res.code == 1


def test_cli_verdict_fails_on_refusal_and_a_broken_selection(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch
) -> None:
    """Negative: refused, or a selection that failed, → exit 1."""
    assert cli(ci, capsys, verdict_argv("success", "refused")).code == 1
    assert cli(ci, capsys, verdict_argv("failure", "run")).code == 1
    assert cli(ci, capsys, verdict_argv("skipped", "documents_only")).code == 1


# -- compare --


def freeze_file(tmp_path: Path, text: str | bytes, name: str = "freeze.txt") -> Path:
    path = tmp_path / name
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")
    return path


def marker_env(
    env: pytest.MonkeyPatch, *, ok: str = "true", run: str = str(RUN_ID), **over: str
) -> None:
    values = {
        "MARKER_OK": ok,
        "MARKER_RUN": run,
        "MARKER_DIGEST_HA": D1,
        "MARKER_DIGEST_HA_MINIMUM": D2,
        "MARKER_PACKAGES_HA": " ".join(sorted(LISTS["ha"])),
        "MARKER_PACKAGES_HA_MINIMUM": " ".join(sorted(LISTS["ha-minimum"])),
        "ImageOS": "ubuntu24",
        "ImageVersion": "20261215.1",
    }
    values.update(over)
    for name, value in values.items():
        env.setenv(name, value)


def compare_argv(freeze: Path, out_dir: Path, group: str = "ha", part: str = "core") -> list[str]:
    return [
        "compare",
        "--group",
        group,
        "--part",
        part,
        "--freeze",
        str(freeze),
        "--out-dir",
        str(out_dir),
    ]


def written(out_dir: Path) -> list[str]:
    return sorted(p.name for p in out_dir.iterdir()) if out_dir.exists() else []


def test_cli_compare_same_confirms_and_writes_the_confirmed_file(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: marker_ok and the same packages (pip and comments aside) → `same=true` and a
    confirmed file naming the marker's run and digest; no installed file."""
    marker_env(env)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    freeze = freeze_file(
        tmp_path, "# freeze\n" + listing(["Gamma_Delta==3.1+cpu", *LISTS["ha"][:2], "pip==25.0"])
    )
    res = cli(ci, capsys, compare_argv(freeze, out_dir))
    assert res.code == 0
    assert res.lines == ["same=true"]
    assert written(out_dir) == ["confirmed.ha-core"]
    body = json.loads((out_dir / "confirmed.ha-core").read_text(encoding="utf-8"))
    assert body["group"] == "ha"
    assert body["part"] == "core"
    assert body["marker_run"] == RUN_ID
    assert isinstance(body["marker_run"], int)
    assert body["digest"] == D1
    assert isinstance(body["python"], str)
    assert "ubuntu24" in body["image"]


def test_cli_compare_oldest_version_uses_its_own_digest(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: group ha-minimum compares with MARKER_DIGEST_HA_MINIMUM."""
    marker_env(env)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    res = cli(
        ci,
        capsys,
        compare_argv(
            freeze_file(tmp_path, listing(LISTS["ha-minimum"])), out_dir, "ha-minimum", "3"
        ),
    )
    assert res.lines == ["same=true"]
    assert written(out_dir) == ["confirmed.ha-minimum-3"]


def test_cli_compare_without_a_marker_writes_the_installed_file(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: no marker → `same=false`, and the installed file with its header, its sorted
    list without pip, and a digest that is the list's fingerprint."""
    marker_env(env, ok="false", run="", MARKER_DIGEST_HA="", MARKER_PACKAGES_HA="")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    freeze = freeze_file(tmp_path, listing(["pip==25.0", "Gamma_Delta==3.1+cpu", *LISTS["ha"][:2]]))
    res = cli(ci, capsys, compare_argv(freeze, out_dir, "ha", "2"))
    assert res.code == 0
    assert res.lines == ["same=false"]
    assert written(out_dir) == ["installed.ha-2.txt"]
    lines = (out_dir / "installed.ha-2.txt").read_text(encoding="utf-8").splitlines()
    assert "# group: ha" in lines
    assert "# part: 2" in lines
    assert f"# digest: {D1}" in lines
    assert any(line.startswith("# python: ") for line in lines)
    assert any(line.startswith("# image: ") for line in lines)
    assert [line for line in lines if not line.startswith("#")] == sorted(LISTS["ha"])


def test_cli_compare_names_the_changed_packages_in_the_summary(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: a job that tests although a marker exists prints which packages differ."""
    marker_env(env)
    summary = tmp_path / "summary.md"
    env.setenv("GITHUB_STEP_SUMMARY", str(summary))
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    changed = ["alpha==1.1", "beta==2.0.1", "zeta==1", "gamma-delta==3.1+cpu"]
    res = cli(ci, capsys, compare_argv(freeze_file(tmp_path, listing(changed)), out_dir))
    assert res.lines == ["same=false"]
    text = summary.read_text(encoding="utf-8")
    assert "alpha" in text
    assert "zeta" in text
    assert written(out_dir) == ["installed.ha-core.txt"]


def test_cli_compare_missing_image_is_unknown(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The runner's image variables missing → `unknown`, information only, no failure."""
    marker_env(env, ok="false")
    env.delenv("ImageOS")
    env.delenv("ImageVersion")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    res = cli(ci, capsys, compare_argv(freeze_file(tmp_path, listing(LISTS["ha"])), out_dir))
    assert res.lines == ["same=false"]
    assert "# image: unknown" in (out_dir / "installed.ha-core.txt").read_text(encoding="utf-8")


def assert_no_confirmation(res: Out, out_dir: Path) -> None:
    assert "same=true" not in res.lines
    assert not [n for n in written(out_dir) if n.startswith("confirmed.")]
    if res.code == 0:
        assert res.lines == ["same=false"]


BAD_FREEZES = [
    pytest.param("", id="empty"),
    pytest.param("\n\n   \n", id="blank"),
    pytest.param("# only a comment\n", id="comments-only"),
    pytest.param("pip==25.0\n", id="only-pip"),
    pytest.param(listing([*LISTS["ha"], "-e /work/plugin"]), id="editable"),
    pytest.param(listing([*LISTS["ha"], "plugin @ https://example.invalid/p.whl"]), id="url"),
    pytest.param(listing([*LISTS["ha"], "extra>=1"]), id="range"),
    pytest.param(listing([*LISTS["ha"], "alpha==2.0"]), id="name-twice"),
    pytest.param(listing([*LISTS["ha"], "Foo_Bar==1", "foo-bar==2"]), id="name-twice-spelt-apart"),
    pytest.param(b"\xff\xfe\x00alpha==1.0\n", id="not-utf8"),
    pytest.param(listing(LISTS["ha-minimum"]), id="the-other-versions-list"),
    pytest.param(listing([*LISTS["ha"], "zeta==1"]), id="an-added-package"),
    pytest.param(listing(LISTS["ha"][:2]), id="a-removed-package"),
]


@pytest.mark.parametrize("text", BAD_FREEZES)
def test_cli_compare_a_freeze_that_does_not_match_never_confirms(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    text: str | bytes,
) -> None:
    """Negative: an unreadable or malformed freeze, or other packages → no `same=true` and no
    confirmed file (the job tests); the step does not fail on it."""
    marker_env(env)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    res = cli(ci, capsys, compare_argv(freeze_file(tmp_path, text), out_dir))
    assert_no_confirmation(res, out_dir)
    if text in ("", "\n\n   \n", "# only a comment\n", "pip==25.0\n") or isinstance(text, bytes):
        assert not [n for n in written(out_dir) if n.startswith("installed.")]


def test_cli_compare_a_missing_freeze_never_confirms(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: no freeze file at all (the freeze failed) → no confirmation, nothing written."""
    marker_env(env)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    res = cli(ci, capsys, compare_argv(tmp_path / "nothing.txt", out_dir))
    assert_no_confirmation(res, out_dir)
    assert written(out_dir) == []


@pytest.mark.parametrize(
    "over",
    [
        {"ok": "false"},
        {"ok": ""},
        {"ok": "1"},
        {"ok": "yes"},
        {"ok": "maybe"},
        {"run": ""},
        {"run": "abc"},
        {"MARKER_DIGEST_HA": ""},
        {"MARKER_DIGEST_HA": D1.upper()},
        {"MARKER_DIGEST_HA": D1[:63]},
        {"MARKER_DIGEST_HA": "g" * 64},
        {"MARKER_DIGEST_HA": D2},
        {"MARKER_DIGEST_HA": "0" * 64},
    ],
    ids=repr,
)
def test_cli_compare_a_marker_that_does_not_hold_never_confirms(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    over: dict[str, str],
) -> None:
    """Negative: marker_ok not `true`, no or a bad run, or a missing, invalid or other digest in
    the environment (the digests swapped between versions) → `same=false`, no confirmed file."""
    marker_env(env, **over)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    res = cli(ci, capsys, compare_argv(freeze_file(tmp_path, listing(LISTS["ha"])), out_dir))
    assert_no_confirmation(res, out_dir)


def test_cli_compare_no_marker_variables_at_all(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: none of the MARKER_* variables set → `same=false`, the installed file written."""
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    res = cli(ci, capsys, compare_argv(freeze_file(tmp_path, listing(LISTS["ha"])), out_dir))
    assert res.code == 0
    assert res.lines == ["same=false"]
    assert written(out_dir) == ["installed.ha-core.txt"]


def test_cli_compare_swapped_digests_between_versions(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: the marker's two digests swapped → each version's job finds its digest
    different and tests."""
    marker_env(env, MARKER_DIGEST_HA=D2, MARKER_DIGEST_HA_MINIMUM=D1)
    for group in GROUP_NAMES:
        out_dir = tmp_path / group
        out_dir.mkdir()
        freeze = freeze_file(tmp_path, listing(LISTS[group]), f"{group}.txt")
        res = cli(ci, capsys, compare_argv(freeze, out_dir, group))
        assert_no_confirmation(res, out_dir)


@pytest.mark.parametrize("part", [LAST, "5"])
def test_cli_compare_takes_the_new_parts(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    part: str,
) -> None:
    """Positive: `--part 6` (and 5) are parts now: the same packages confirm, the file names it."""
    marker_env(env)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    res = cli(
        ci, capsys, compare_argv(freeze_file(tmp_path, listing(LISTS["ha"])), out_dir, part=part)
    )
    assert res.code == 0
    assert res.lines == ["same=true"]
    assert written(out_dir) == [f"confirmed.ha-{part}"]
    body = json.loads((out_dir / f"confirmed.ha-{part}").read_text(encoding="utf-8"))
    assert body["part"] == part


@pytest.mark.parametrize(
    "extra",
    [
        ["--group", "nope"],
        ["--part", "9"],
        ["--part", ""],
        ["--part", BEYOND],
        ["--part", "0"],
        ["--part", "6/6"],
    ],
    ids=repr,
)
def test_cli_compare_an_unknown_group_or_part_never_confirms(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    extra: list[str],
) -> None:
    """Negative: a group or part outside the plan's → refused by the command line or no
    confirmation, and no confirmed file."""
    marker_env(env)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    argv = compare_argv(freeze_file(tmp_path, listing(LISTS["ha"])), out_dir)
    argv += extra
    res = cli(ci, capsys, argv)
    assert "same=true" not in res.lines
    assert not [n for n in written(out_dir) if n.startswith("confirmed.")]


# -- gather --


def gather_argv(directory: Path, group: str = "ha", **over: str) -> list[str]:
    results = {"parts": "success", "page": "success", "browser": "success"}
    results.update(over)
    return [
        "gather",
        "--group",
        group,
        "--dir",
        str(directory),
        "--parts-result",
        results["parts"],
        "--page-result",
        results["page"],
        "--browser-result",
        results["browser"],
    ]


def put_dir(directory: Path, files: Mapping[str, str | None]) -> Path:
    directory.mkdir(exist_ok=True)
    for name, text in files.items():
        if text is not None:
            (directory / name).write_text(text, encoding="utf-8")
    return directory


def test_cli_gather_tested(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: every part's coverage file and its record (read under its name, in the folder)
    → `case=tested`, exit 0."""
    marker_env(env, ok="false")
    res = cli(ci, capsys, gather_argv(put_dir(tmp_path / "d", coverage_files("ha"))))
    assert res.lines == ["case=tested"]
    assert res.code == 0


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(drop_record(LAST), id="the-last-record-missing"),
        pytest.param(every_record(spec=lambda p: f"{p}/4"), id="n-too-small"),
        pytest.param(every_record(spec=lambda p: f"{p}/8"), id="n-too-large"),
        pytest.param(swap_records("2", "3"), id="k-swapped"),
        pytest.param(one_record_with("2", kept=kept_of(2, 6) + 1), id="kept-adding-up-to-more"),
        pytest.param(one_record_with("3", collected=COLLECTED - 1), id="collected-differs"),
        pytest.param(four_part_run, id="a-four-part-run-only"),
    ],
)
def test_cli_gather_a_bad_record_exits_1(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    mutate: Callable[..., Any],
) -> None:
    """Negative: the records in the folder do not prove every test ran once → failed, exit 1,
    with a reason on standard error."""
    marker_env(env, ok="false")
    files = coverage_files("ha")
    mutate(files)
    res = cli(ci, capsys, gather_argv(put_dir(tmp_path / "d", files)))
    assert res.lines == ["case=failed"]
    assert res.code == 1
    assert res.err.strip()


def test_cli_gather_an_unreadable_record_exits_1(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: a record that is not valid UTF-8, or a folder in its place → failed, exit 1."""
    marker_env(env, ok="false")
    directory = put_dir(tmp_path / "d", coverage_files("ha"))
    (directory / record_name("ha", "2")).write_bytes(b"\xff\xfe\x00")
    res = cli(ci, capsys, gather_argv(directory))
    assert res.lines == ["case=failed"]
    assert res.code == 1
    other = put_dir(tmp_path / "e", coverage_files("ha"))
    (other / record_name("ha", LAST)).unlink()
    (other / record_name("ha", LAST)).mkdir()
    res = cli(ci, capsys, gather_argv(other))
    assert res.values.get("case", "failed") == "failed"
    assert res.code != 0


def test_cli_gather_confirmed(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: every part's confirmed file naming the marker, marker_ok → `case=confirmed`,
    exit 0."""
    marker_env(env)
    res = cli(ci, capsys, gather_argv(put_dir(tmp_path / "d", confirmed_files("ha"))))
    assert res.lines == ["case=confirmed"]
    assert res.code == 0


def test_cli_gather_the_oldest_version(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: the second group reads MARKER_DIGEST_HA_MINIMUM."""
    marker_env(env)
    files = confirmed_files("ha-minimum")
    res = cli(ci, capsys, gather_argv(put_dir(tmp_path / "d", files), "ha-minimum"))
    assert res.lines == ["case=confirmed"]


def test_cli_gather_mixed_exits_1(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: some parts tested and some confirmed → `case=mixed`, exit 1, re-run advised."""
    marker_env(env)
    kinds = {**dict.fromkeys(PART_NAMES, "confirmed"), "core": "tested"}
    res = cli(ci, capsys, gather_argv(put_dir(tmp_path / "d", part_files("ha", kinds))))
    assert res.lines == ["case=mixed"]
    assert res.code == 1
    assert "re-run all jobs" in res.err


@pytest.mark.parametrize("job", ["parts", "page", "browser"])
@pytest.mark.parametrize("kind", ["tested", "confirmed"])
def test_cli_gather_a_result_not_success_exits_1(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    job: str,
    kind: str,
) -> None:
    """Negative: a failed parts, page or browser job with every part's files in place → failed,
    exit 1."""
    marker_env(env)
    files = coverage_files("ha") if kind == "tested" else confirmed_files("ha")
    res = cli(ci, capsys, gather_argv(put_dir(tmp_path / "d", files), **{job: "failure"}))
    assert res.lines == ["case=failed"]
    assert res.code == 1


def test_cli_gather_confirmed_without_the_marker_exits_1(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: every part's confirmed file and marker_ok false → failed, exit 1."""
    marker_env(env, ok="false")
    res = cli(ci, capsys, gather_argv(put_dir(tmp_path / "d", confirmed_files("ha"))))
    assert res.lines == ["case=failed"]
    assert res.code == 1


def test_cli_gather_confirmed_naming_another_run_or_digest_exits_1(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: the files name another run, or the other version's digest → failed."""
    marker_env(env, run=str(RUN_ID + 1))
    res = cli(ci, capsys, gather_argv(put_dir(tmp_path / "a", confirmed_files("ha"))))
    assert res.lines == ["case=failed"]
    marker_env(env, MARKER_DIGEST_HA=D2)
    res = cli(ci, capsys, gather_argv(put_dir(tmp_path / "b", confirmed_files("ha"))))
    assert res.lines == ["case=failed"]
    assert res.code == 1


def test_cli_gather_an_unreadable_confirmed_file_exits_1(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: a confirmed file that is not valid UTF-8 reads as unreadable → failed, 1."""
    marker_env(env)
    directory = put_dir(tmp_path / "d", confirmed_files("ha"))
    (directory / "confirmed.ha-2").write_bytes(b"\xff\xfe\x00")
    res = cli(ci, capsys, gather_argv(directory))
    assert res.lines == ["case=failed"]
    assert res.code == 1


def test_cli_gather_an_empty_or_missing_folder_exits_1(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: no downloaded files, or no folder → never tested or confirmed; exit non-zero."""
    marker_env(env)
    (tmp_path / "empty").mkdir()
    for folder in (tmp_path / "empty", tmp_path / "missing"):
        res = cli(ci, capsys, gather_argv(folder))
        assert res.code != 0
        assert res.values.get("case", "failed") == "failed"


def test_cli_gather_files_of_the_other_version_exit_1(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: a folder holding the other version's files (a wrong download pattern) → failed."""
    marker_env(env)
    files = {**coverage_files("ha"), **coverage_files("ha-minimum")}
    res = cli(ci, capsys, gather_argv(put_dir(tmp_path / "d", files)))
    assert res.lines == ["case=failed"]
    assert res.code == 1


# -- write-marker --


def write_marker_argv(directory: Path, out: Path, **over: str) -> list[str]:
    values = {
        "tree": TREE,
        "commit": COMMIT,
        "run-id": "901",
        "run-attempt": "1",
        "event": "pull_request",
        "run-date": ts(NOW),
        "parts-result": "success",
        "page-result": "success",
        "browser-result": "success",
        "ha-result": "success",
        "ha-minimum-result": "success",
        "verdict-result": "success",
    }
    values.update({k.replace("_", "-"): v for k, v in over.items()})
    argv = ["write-marker", "--dir", str(directory), "--out", str(out)]
    for name, value in values.items():
        argv += [f"--{name}", value]
    return argv


def test_cli_write_marker_writes_the_marker(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: every job tested and passed → the file, `written=true`, exit 0."""
    env.setenv("MARKER_OK", "false")
    out = tmp_path / "marker.json"
    res = cli(ci, capsys, write_marker_argv(put_dir(tmp_path / "d", both_groups_tested()), out))
    assert res.code == 0
    assert res.lines == ["written=true"]
    marker = json.loads(out.read_text(encoding="utf-8"))
    assert marker["version"] == 1
    assert marker["tree"] == TREE
    assert marker["run_id"] == 901
    assert marker["run_attempt"] == 1
    assert marker["evidence_date"] == ts(NOW)
    assert marker["groups"]["ha"]["digest"] == D1
    assert marker["groups"]["ha-minimum"]["digest"] == D2


def test_cli_write_marker_carries_the_accepted_evidence_date(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: with a marker accepted, the evidence date is MARKER_EVIDENCE_DATE."""
    marker_env(env, MARKER_EVIDENCE_DATE=ts(EVIDENCE))
    out = tmp_path / "marker.json"
    res = cli(ci, capsys, write_marker_argv(put_dir(tmp_path / "d", both_groups_tested()), out))
    assert res.lines == ["written=true"]
    assert json.loads(out.read_text(encoding="utf-8"))["evidence_date"] == ts(EVIDENCE)


def assert_not_written(res: Out, out: Path) -> None:
    assert res.code == 0, "no marker is a cost, not a failure"
    assert res.lines == ["written=false"]
    assert not out.exists()


def test_cli_write_marker_a_confirmed_file_writes_none(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: a confirmed file among the downloaded ones → no marker, exit 0."""
    env.setenv("MARKER_OK", "false")
    files = both_groups_tested()
    files["confirmed.ha-core"] = confirmed_text("ha", "core")
    files.pop("coverage.ha-core")
    out = tmp_path / "marker.json"
    assert_not_written(cli(ci, capsys, write_marker_argv(put_dir(tmp_path / "d", files), out)), out)


@pytest.mark.parametrize("job", ["parts", "page", "browser", "ha", "ha-minimum", "verdict"])
def test_cli_write_marker_a_job_not_success_writes_none(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path, job: str
) -> None:
    """Negative: any one of the six results not success → no marker, exit 0."""
    env.setenv("MARKER_OK", "false")
    out = tmp_path / "marker.json"
    argv = write_marker_argv(
        put_dir(tmp_path / "d", both_groups_tested()), out, **{f"{job}-result": "failure"}
    )
    assert_not_written(cli(ci, capsys, argv), out)


@pytest.mark.parametrize("evidence", ["", "not a date", "2026-12-20", "2026-12-20T10:00:00+00:00"])
def test_cli_write_marker_confirmed_without_a_usable_evidence_date_writes_none(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    evidence: str,
) -> None:
    """Negative: a marker accepted but its evidence date empty or malformed → no marker."""
    marker_env(env, MARKER_EVIDENCE_DATE=evidence)
    out = tmp_path / "marker.json"
    assert_not_written(
        cli(ci, capsys, write_marker_argv(put_dir(tmp_path / "d", both_groups_tested()), out)), out
    )


def test_cli_write_marker_without_the_files_writes_none(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: an empty or missing download folder, or one version's files only → no marker."""
    env.setenv("MARKER_OK", "false")
    (tmp_path / "empty").mkdir()
    for index, folder in enumerate([tmp_path / "empty", tmp_path / "missing"]):
        out = tmp_path / f"m{index}.json"
        assert_not_written(cli(ci, capsys, write_marker_argv(folder, out)), out)
    out = tmp_path / "one.json"
    assert_not_written(
        cli(ci, capsys, write_marker_argv(put_dir(tmp_path / "half", coverage_files("ha")), out)),
        out,
    )


def test_cli_write_marker_a_bad_run_date_writes_none(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: the run date is not a date → no marker, exit 0."""
    env.setenv("MARKER_OK", "false")
    out = tmp_path / "marker.json"
    argv = write_marker_argv(put_dir(tmp_path / "d", both_groups_tested()), out, run_date="soon")
    assert_not_written(cli(ci, capsys, argv), out)


def test_cli_write_marker_digests_that_differ_within_a_version_write_none(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: one part of a version installed another list → no marker."""
    env.setenv("MARKER_OK", "false")
    files = both_groups_tested()
    files["installed.ha-3.txt"] = installed_text("ha", "3", [*LISTS["ha"], "zeta==9"])
    out = tmp_path / "marker.json"
    assert_not_written(cli(ci, capsys, write_marker_argv(put_dir(tmp_path / "d", files), out)), out)


@pytest.mark.parametrize(
    "edit",
    [
        pytest.param(lambda f: f.pop(record_name("ha", LAST)), id="the-last-record-missing"),
        pytest.param(
            lambda f: f.update(
                {record_name("ha-minimum", p): record_text(p, spec=f"{p}/4") for p in DEALT}
            ),
            id="n-too-small",
        ),
        pytest.param(
            lambda f: f.update(
                {record_name("ha", p): record_text(p, spec=f"{p}/8") for p in DEALT}
            ),
            id="n-too-large",
        ),
        pytest.param(
            lambda f: f.update({record_name("ha", "2"): record_text("2", kept=0)}),
            id="kept-not-adding-up",
        ),
    ],
)
def test_cli_write_marker_a_record_that_does_not_hold_writes_none(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    edit: Callable[[dict[str, Any]], Any],
) -> None:
    """Negative: in the folder the marker's writer reads, a record missing, N too small or too
    large, or kept not adding up → no marker, exit 0."""
    env.setenv("MARKER_OK", "false")
    files = both_groups_tested()
    edit(files)
    out = tmp_path / "marker.json"
    assert_not_written(cli(ci, capsys, write_marker_argv(put_dir(tmp_path / "d", files), out)), out)


# -- split, check-record (W52: the parts' K/N from one place, and its record checked) --


class Raw:
    def __init__(self, code: int, out: str, err: str) -> None:
        self.code = code
        self.text = out
        self.err = err


def raw_cli(ci: Any, capsys: pytest.CaptureFixture[str], argv: list[str]) -> Raw:
    """As `cli`, for the two commands whose standard output is not `name=value` lines."""
    capsys.readouterr()
    try:
        code = ci.main(equals_form(argv))
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
    except Exception as exc:  # a crash: non-zero, never a pass
        code = 70
        print(f"crashed: {exc!r}", file=sys.stderr)
    captured = capsys.readouterr()
    return Raw(code, captured.out, captured.err)


@pytest.mark.parametrize("part", DEALT)
def test_cli_split_prints_k_of_the_count(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, part: str
) -> None:
    """Positive: `split --part=K` prints `K/N` and a line end, N the number of parts beside the
    core — six —, and exits 0."""
    res = raw_cli(ci, capsys, ["split", "--part", part])
    assert res.code == 0, res.err
    assert res.text == f"{part}/{len(DEALT)}\n"
    assert res.text == f"{part}/{len(ci.PARTS) - 1}\n"


@pytest.mark.parametrize(
    "part", ["core", "0", BEYOND, "", "9", "1/6", "01", " 1", "1 ", "-1", "a", "CORE"]
)
def test_cli_split_refuses_the_core_and_unknown_parts(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, part: str
) -> None:
    """Negative: the core part, an empty value or a part PARTS does not hold → nothing on
    standard output (so the step's `--part "$part"` gets no K/N) and a non-zero exit."""
    res = raw_cli(ci, capsys, ["split", "--part", part])
    assert res.code != 0
    assert res.text == ""


@pytest.mark.parametrize(
    "argv",
    [["split"], ["split", "--part"], ["split", "--part=1", "--part-count=6"]],
    ids=repr,
)
def test_cli_split_a_wrong_command_line_prints_nothing(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, argv: list[str]
) -> None:
    capsys.readouterr()
    try:
        code = ci.main(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
    assert code != 0
    assert capsys.readouterr().out == ""


def test_split_runs_as_a_program_as_the_tests_step_calls_it(tmp_path: Path) -> None:
    """`part="$(python scripts/ci_select.py split --part="$PART")"`: the last part prints
    `6/6`; the core prints nothing and exits non-zero, so `set -e` stops the step."""
    clean = {k: v for k, v in os.environ.items() if k not in ENV_NAMES}

    def run(part: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "split", f"--part={part}"],
            capture_output=True,
            text=True,
            env=clean,
            timeout=60,
            check=False,
            cwd=tmp_path,
        )

    good = run(LAST)
    assert good.returncode == 0, good.stderr
    assert good.stdout == f"{LAST}/{LAST}\n"
    for part in ("core", BEYOND, ""):
        bad = run(part)
        assert bad.returncode != 0, part
        assert bad.stdout == "", part


def check_record(
    ci: Any, capsys: pytest.CaptureFixture[str], tmp_path: Path, part: str, text: str | bytes | None
) -> Raw:
    path = tmp_path / "record.json"
    if isinstance(text, bytes):
        path.write_bytes(text)
    elif text is not None:
        path.write_text(text, encoding="utf-8")
    return raw_cli(ci, capsys, ["check-record", "--part", part, "--record", str(path)])


@pytest.mark.parametrize("part", DEALT)
def test_cli_check_record_passes_a_good_record(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path, part: str
) -> None:
    """Positive: the record names this part of six and keeps at least one test → exit 0."""
    res = check_record(ci, capsys, tmp_path, part, record_text(part))
    assert res.code == 0, res.err


BAD_SINGLE_RECORDS = [
    pytest.param("2", record_text("2", spec="2/4"), id="n-too-small"),
    pytest.param(LAST, record_text(LAST, spec=f"{LAST}/4"), id="the-last-part-of-four"),
    pytest.param("2", record_text("2", spec="2/8"), id="n-too-large"),
    pytest.param("2", record_text("2", spec="2/5"), id="n-one-fewer"),
    pytest.param("2", record_text("3"), id="k-of-another-part"),
    pytest.param("2", record_text("2", spec="2"), id="part-without-n"),
    pytest.param("2", record_text("2", spec=2), id="part-a-number"),
    pytest.param("2", record_text("2", spec=" 2/6"), id="part-with-a-space"),
    pytest.param("2", record_text("2", kept=0), id="no-test-kept"),
    pytest.param("2", record_text("2", collected=0, kept=0), id="nothing-collected"),
    pytest.param("2", record_text("2", kept=-1), id="kept-negative"),
    pytest.param("2", record_text("2", kept=COLLECTED + 1), id="kept-more-than-collected"),
    pytest.param("2", record_text("2", kept="10"), id="kept-as-text"),
    pytest.param("2", record_text("2", kept=True), id="kept-as-true"),
    pytest.param("2", record_text("2", kept=10.0), id="kept-as-a-float"),
    pytest.param("2", record_text("2", stale=True), id="an-extra-key"),
    pytest.param(
        "2",
        '{"part": "3/6", "part": "2/6", "collected": 61, "kept": 10}',
        id="part-twice",
    ),
    pytest.param(
        "2",
        '{"part": "2/6", "collected": 62, "collected": 61, "kept": 10}',
        id="collected-twice",
    ),
    pytest.param("2", record_text("2", collected=None), id="collected-null"),
    pytest.param("2", '{"part": "2/6", "collected": NaN, "kept": 10}', id="collected-nan"),
    pytest.param("2", '{"part": "2/6", "collected": 61, "kept": NaN}', id="kept-nan"),
    pytest.param("2", json.dumps({"part": "2/6", "collected": 61}), id="no-kept"),
    pytest.param("2", json.dumps({"collected": 61, "kept": 10}), id="no-part"),
    pytest.param("2", None, id="missing"),
    pytest.param("2", "", id="empty"),
    pytest.param("2", "not json", id="not-json"),
    pytest.param("2", "{", id="cut"),
    pytest.param("2", "[1, 2]", id="a-list"),
    pytest.param("2", "null", id="null"),
    pytest.param("2", b"\xff\xfe\x00", id="not-utf8"),
]


@pytest.mark.parametrize(("part", "text"), BAD_SINGLE_RECORDS)
def test_cli_check_record_fails_a_record_that_does_not_hold(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    part: str,
    text: str | bytes | None,
) -> None:
    """Negative: N too small or too large, K wrong, no test kept, a count of the wrong type,
    NaN or out of range, a missing or unreadable record → the early warning's job fails (exit
    1), saying why on standard error."""
    res = check_record(ci, capsys, tmp_path, part, text)
    assert res.code == 1, (res.code, res.err)
    assert res.err.strip()


def test_cli_check_record_a_folder_in_the_records_place_fails(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "record.json").mkdir()
    res = raw_cli(
        ci, capsys, ["check-record", "--part", "1", "--record", str(tmp_path / "record.json")]
    )
    assert res.code != 0


@pytest.mark.parametrize("part", ["core", BEYOND, "0", "", "1/6", "9"])
def test_cli_check_record_refuses_the_core_and_unknown_parts(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path, part: str
) -> None:
    """Negative: asked for the core, an empty value or a part PARTS does not hold, even beside a
    record that is good for part 1 → never exit 0."""
    res = check_record(ci, capsys, tmp_path, part, record_text("1"))
    assert res.code != 0


# -- the texts --

_COUNTED = re.compile(
    r"\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fourteen|twenty|[0-9]+)"
    r"\s+(?:\w+\s+)?(?:parts?|files|Python jobs)\b"
    r"|\bpart\s+[0-9]+\s+of\s+[0-9]+",
    re.IGNORECASE,
)


@pytest.mark.parametrize(
    "text",
    [
        "all five parts tested",
        "the five parts installed different packages",
        "the five confirmed files of this group",
        "all ten Python jobs tested",
        "part 2 of 6",
        "the 6 parts",
    ],
)
def test_the_texts_check_finds_a_count(text: str) -> None:
    assert _COUNTED.search(text)


def test_no_message_of_the_script_names_a_number_of_parts() -> None:
    """W52 ("The texts stop counting"): no message, docstring or other text of the script counts
    the parts, their files or the Python jobs, so that a later change of the count touches only
    PARTS and the matrices."""
    found = [
        node.value
        for node in ast.walk(script_tree())
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and _COUNTED.search(node.value)
    ]
    for node in ast.walk(script_tree()):
        if isinstance(node, ast.JoinedStr):
            text = "".join(v.value for v in node.values if isinstance(v, ast.Constant))
            if _COUNTED.search(text):
                found.append(text)
    assert found == []


# -- pick, select --


def real_now() -> dt.datetime:
    return dt.datetime.now(UTC).replace(microsecond=0)


def write_world(
    tmp_path: Path,
    tree: str,
    *,
    marker: Any = MISSING,
    entry_over: Callable[[dict[str, Any]], None] | None = None,
    run_over: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, str]:
    """The lookup's, the runs' and the download's files for a marker made minutes ago."""
    now = real_now()
    created, evidence = now - dt.timedelta(minutes=5), now - dt.timedelta(minutes=10)
    entry = good_entry(tree=tree, created=created)
    run = good_run()
    if entry_over is not None:
        entry_over(entry)
    if run_over is not None:
        run_over(run)
    runs = tmp_path / "runs"
    runs.mkdir(exist_ok=True)
    (runs / f"run-{RUN_ID}.json").write_text(json.dumps(run), encoding="utf-8")
    artifacts = tmp_path / "artifacts.json"
    artifacts.write_text(json.dumps({"total_count": 1, "artifacts": [entry]}), encoding="utf-8")
    body = (
        good_marker(tree=tree, created=created, evidence=evidence) if marker is MISSING else marker
    )
    marker_file = tmp_path / "marker.json"
    marker_file.write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")
    return {
        "artifacts": str(artifacts),
        "runs": str(runs),
        "marker": str(marker_file),
        "evidence": ts(evidence),
    }


def pick_argv(files: Mapping[str, str], tree: str = TREE, repo_id: int = REPO_ID) -> list[str]:
    return [
        "pick",
        "--artifacts",
        files["artifacts"],
        "--runs",
        files["runs"],
        "--repository-id",
        str(repo_id),
        "--tree",
        tree,
    ]


def test_cli_pick_names_the_run_of_a_good_marker(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: a good marker → `marker_run=<run>`, exit 0."""
    res = cli(ci, capsys, pick_argv(write_world(tmp_path, TREE)))
    assert res.lines == [f"marker_run={RUN_ID}"]
    assert res.code == 0


def test_cli_pick_prints_an_empty_value_where_none_passes(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: another tree, another repository, an expired marker, a fork's run or a run of
    another workflow → `marker_run=` (nothing is downloaded), exit 0."""
    files = write_world(tmp_path, TREE)
    for argv in (pick_argv(files, tree=OTHER_TREE), pick_argv(files, repo_id=FORK_ID)):
        res = cli(ci, capsys, argv)
        assert res.lines == ["marker_run="]
        assert res.code == 0
    cases = {
        "expired": {"entry_over": lambda e: e.__setitem__("expired", True)},
        "fork": {
            "entry_over": lambda e: e["workflow_run"].__setitem__("head_repository_id", FORK_ID)
        },
        "other-workflow": {"run_over": lambda r: r.__setitem__("path", ".github/workflows/x.yml")},
        "old-attempt-run": {"run_over": lambda r: r.pop("run_attempt")},
    }
    for name, over in cases.items():
        folder = tmp_path / name
        folder.mkdir()
        res = cli(ci, capsys, pick_argv(write_world(folder, TREE, **over)))
        assert res.lines == ["marker_run="], name
        assert res.code == 0


@pytest.mark.parametrize("kind", ["missing", "empty", "not-json", "a-list", "null"])
def test_cli_pick_a_lookup_file_it_cannot_read_gives_none(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path, kind: str
) -> None:
    """Negative: the lookup's file missing or empty (API error, rate limit, missing token) or not
    JSON → `marker_run=`, exit 0."""
    files = write_world(tmp_path, TREE)
    target = Path(files["artifacts"])
    if kind == "missing":
        target.unlink()
    else:
        target.write_text({"empty": "", "not-json": "<html>", "a-list": "[]", "null": "null"}[kind])
    res = cli(ci, capsys, pick_argv(files))
    assert res.lines == ["marker_run="]
    assert res.code == 0


@pytest.mark.parametrize("kind", ["no-folder", "empty-folder", "not-json", "wrong-run-file"])
def test_cli_pick_runs_it_cannot_read_give_none(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path, kind: str
) -> None:
    """Negative: the run's document missing, unreadable, or filed under another run's name
    → `marker_run=`."""
    files = write_world(tmp_path, TREE)
    runs = Path(files["runs"])
    document = runs / f"run-{RUN_ID}.json"
    if kind == "no-folder":
        shutil.rmtree(runs)
    elif kind == "empty-folder":
        document.unlink()
    elif kind == "not-json":
        document.write_text("{")
    else:
        document.rename(runs / f"run-{RUN_ID + 1}.json")
    res = cli(ci, capsys, pick_argv(files))
    assert res.lines == ["marker_run="]
    assert res.code == 0


@pytest.fixture
def repo_factory(tmp_path: Path) -> Callable[..., tuple[Path, str, str]]:
    """Makes a small repository: a base commit and one change; returns (repo, base sha, tree)."""

    def run_git(repo: Path, *args: str) -> str:
        done = subprocess.run(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        )
        return done.stdout.strip()

    def make(change: str, name: str = "repo") -> tuple[Path, str, str]:
        repo = tmp_path / name
        repo.mkdir()
        base = {
            "custom_components/x.py": "print(1)\n" * 20,
            "docs/en/development/plan.md": "plan\n" * 20,
            "README.md": "readme\n",
            "docs/en/user-guide/guide.md": "guide\n",
            "docs/images/a.png": "picture a\n",
            "docs/images/b.png": "picture b\n",
        }
        for path, text in base.items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).write_text(text, encoding="utf-8")
        run_git(repo, "init", "-q", "-b", "main")
        run_git(repo, "add", "-A")
        run_git(repo, "commit", "-q", "-m", "base")
        base_sha = run_git(repo, "rev-parse", "HEAD")
        if change == "code":
            (repo / "custom_components/x.py").write_text("print(2)\n", encoding="utf-8")
        elif change == "docs":
            (repo / "docs/images/a.png").write_text("new picture a\n", encoding="utf-8")
            (repo / "docs/images/b.png").write_text("new picture b\n", encoding="utf-8")
        elif change == "plan":
            (repo / "docs/en/development/plan.md").write_text("new plan\n", encoding="utf-8")
        elif change == "readme":
            (repo / "README.md").write_text("new readme\n", encoding="utf-8")
        elif change == "picture-and-readme":
            (repo / "docs/images/a.png").write_text("new picture a\n", encoding="utf-8")
            (repo / "README.md").write_text("new readme\n", encoding="utf-8")
        elif change == "guide":
            (repo / "docs/en/user-guide/guide.md").write_text("new guide\n", encoding="utf-8")
        elif change == "changelog":
            (repo / "CHANGELOG.md").write_text("changes\n", encoding="utf-8")
        elif change == "code-to-docs":
            run_git(repo, "mv", "custom_components/x.py", "docs/images/moved.png")
        elif change == "delete-code":
            run_git(repo, "rm", "-q", "custom_components/x.py")
        elif change == "docs-and-code":
            # A file no test reads (a picture) beside code: the code alone runs the tests.
            (repo / "docs/images/a.png").write_text("new picture a\n", encoding="utf-8")
            (repo / "custom_components/x.py").write_text("print(3)\n", encoding="utf-8")
        elif change == "add-picture-and-code":
            (repo / "docs/images/new.png").write_text("new picture\n", encoding="utf-8")
            (repo / "custom_components/x.py").write_text("print(3)\n", encoding="utf-8")
        elif change == "add-picture":
            (repo / "docs/images/new.png").write_text("new picture\n", encoding="utf-8")
        elif change == "add-nested-picture":
            (repo / "docs/images/boiler").mkdir()
            (repo / "docs/images/boiler/new.webp").write_text("new picture\n", encoding="utf-8")
        elif change == "delete-picture":
            run_git(repo, "rm", "-q", "docs/images/a.png")
        elif change == "delete-all-pictures":
            run_git(repo, "rm", "-q", "docs/images/a.png", "docs/images/b.png")
        elif change == "rename-picture":
            run_git(repo, "mv", "docs/images/a.png", "docs/images/renamed.png")
        elif change == "rename-picture-to-code":
            run_git(repo, "mv", "docs/images/a.png", "custom_components/y.py")
        elif change == "rename-plan-to-picture":
            run_git(repo, "mv", "docs/en/development/plan.md", "docs/images/plan.png")
        elif change == "delete-and-add-picture":
            run_git(repo, "rm", "-q", "docs/images/a.png")
            (repo / "docs/images/new.png").write_text("new picture\n", encoding="utf-8")
        elif change == "delete-and-modify-picture":
            run_git(repo, "rm", "-q", "docs/images/a.png")
            (repo / "docs/images/b.png").write_text("new picture b\n", encoding="utf-8")
        elif change in ("picture-to-symlink", "picture-to-symlink-and-add-picture"):
            # A type change (git's status T): the tracked picture becomes a link to no file.
            (repo / "docs/images/a.png").unlink()
            try:
                (repo / "docs/images/a.png").symlink_to("missing-target.png")
            except OSError:
                pytest.skip("the filesystem keeps no symbolic links")
            if change.endswith("add-picture"):
                (repo / "docs/images/new.png").write_text("new picture\n", encoding="utf-8")
        elif change == "picture-to-folder":
            # The old name is gone; a folder of that name holds a picture of another name.
            (repo / "docs/images/a.png").unlink()
            (repo / "docs/images/a.png").mkdir()
            (repo / "docs/images/a.png/inner.png").write_text("inner\n", encoding="utf-8")
        elif change == "picture-mode-change":
            (repo / "docs/images/a.png").chmod(0o755)
            if not run_git(repo, "status", "--porcelain").strip():
                pytest.skip("the filesystem keeps no execute bit")
        elif change == "add-markdown-in-pictures-folder":
            (repo / "docs/images/README.md").write_text("about the pictures\n", encoding="utf-8")
        elif change == "add-picture-without-suffix":
            (repo / "docs/images/new").write_text("new picture\n", encoding="utf-8")
        elif change == "add-picture-and-markdown-in-pictures-folder":
            (repo / "docs/images/new.png").write_text("new picture\n", encoding="utf-8")
            (repo / "docs/images/README.md").write_text("about the pictures\n", encoding="utf-8")
        else:
            raise AssertionError(change)
        run_git(repo, "add", "-A")
        run_git(repo, "commit", "-q", "-m", "change")
        return repo, base_sha, run_git(repo, "rev-parse", "HEAD^{tree}")

    return make


def select_argv(
    files: Mapping[str, str] | None,
    *,
    event: str = "pull_request",
    base: str = "qas",
    head: str = "claude/topic",
    head_repo: str = str(REPO_ID),
    repo_id: str = str(REPO_ID),
    tree: str = TREE,
    base_sha: str = "",
    before: str = "",
    switch: str = "",
    tmp_path: Path | None = None,
) -> list[str]:
    nothing = str((tmp_path or Path("/nonexistent-dir")) / "nothing")
    return [
        "select",
        "--event",
        event,
        "--base",
        base,
        "--head-branch",
        head,
        "--head-repository-id",
        head_repo,
        "--repository-id",
        repo_id,
        "--tree",
        tree,
        "--base-sha",
        base_sha,
        "--before",
        before,
        "--switch",
        switch,
        "--artifacts",
        files["artifacts"] if files else nothing + ".json",
        "--runs",
        files["runs"] if files else nothing + "-runs",
        "--marker",
        files["marker"] if files else nothing + "-marker.json",
    ]


def check_select_output(res: Out, kind: str, *, data_empty: bool = True) -> None:
    assert res.code == 0
    assert set(res.values) == SELECT_KEYS
    for name in ("documents_only", "refused", "run", "marker_ok"):
        assert res.values[name] in ("true", "false"), res.lines
    flags = [res.values[n] == "true" for n in ("documents_only", "refused", "run")]
    assert flags.count(True) == 1, res.lines
    if res.values["marker_ok"] == "true":
        assert res.values["run"] == "true"
    want = {"docs": "documents_only", "refused": "refused", "run": "run", "run+ok": "run"}[kind]
    assert res.values[want] == "true", res.lines
    assert (res.values["marker_ok"] == "true") is (kind == "run+ok"), res.lines
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", res.values["started"])
    if kind != "run+ok" and data_empty:
        for name in (
            "marker_run",
            "marker_evidence_date",
            "digest_ha",
            "digest_ha_minimum",
            "packages_ha",
            "packages_ha_minimum",
        ):
            assert res.values[name] == "", f"{name} must be empty without a marker: {res.lines}"


@needs_git
def test_cli_select_a_marker_is_accepted_and_its_data_handed_on(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
) -> None:
    """Positive: a pull request into qas with code and a good marker → run, marker_ok, and the
    marker's run, evidence date, digests and lists for the parts."""
    repo, base_sha, tree = repo_factory("code")
    env.chdir(repo)
    (tmp_path / "w").mkdir()
    files = write_world(tmp_path / "w", tree)
    res = cli(ci, capsys, select_argv(files, tree=tree, base_sha=base_sha))
    check_select_output(res, "run+ok")
    assert res.values["marker_run"] == str(RUN_ID)
    assert res.values["marker_evidence_date"] == files["evidence"]
    assert res.values["digest_ha"] == D1
    assert res.values["digest_ha_minimum"] == D2
    assert res.values["packages_ha"] == " ".join(sorted(LISTS["ha"]))
    assert res.values["packages_ha_minimum"] == " ".join(sorted(LISTS["ha-minimum"]))
    stamp = dt.datetime.strptime(res.values["started"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    assert abs(real_now() - stamp) < dt.timedelta(minutes=2)


CHANGE_KINDS = [
    ("code", "run"),
    ("docs", "docs"),
    ("plan", "run"),
    ("readme", "run"),
    ("picture-and-readme", "run"),
    ("guide", "run"),
    ("changelog", "run"),
    ("code-to-docs", "run"),
    ("delete-code", "run"),
    ("docs-and-code", "run"),
    ("add-picture-and-code", "run"),
    # An added or a modified picture alone is documents only; a deleted or a renamed one is
    # doubt (the old name is a deletion), so the tests run (DC5.4, DC-D10 (a)).
    ("add-picture", "docs"),
    ("add-nested-picture", "docs"),
    ("delete-picture", "run"),
    ("delete-all-pictures", "run"),
    ("rename-picture", "run"),
    ("rename-picture-to-code", "run"),
    ("rename-plan-to-picture", "run"),
    ("delete-and-add-picture", "run"),
    ("delete-and-modify-picture", "run"),
    # Only a file ADDED or MODIFIED can be documents only: a type change (a picture replaced by a
    # link to no file, which the documents' test then finds broken) or a picture replaced by a
    # folder (its old name is gone) is doubt; a mode change alone is a modification.
    ("picture-to-symlink", "run"),
    ("picture-to-symlink-and-add-picture", "run"),
    ("picture-to-folder", "run"),
    ("picture-mode-change", "docs"),
    # By file type: a Markdown file or a file with no picture suffix in the pictures' folder.
    ("add-markdown-in-pictures-folder", "run"),
    ("add-picture-without-suffix", "run"),
    ("add-picture-and-markdown-in-pictures-folder", "run"),
]


@needs_git
@pytest.mark.parametrize(("change", "kind"), CHANGE_KINDS)
def test_cli_select_pull_request_files_from_git(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
    change: str,
    kind: str,
) -> None:
    """The files of a pull request come from git between its base and HEAD: documents no test
    reads (pictures, added or modified) → documents only; code, the changelog, the user guide, a
    plan or a README (the documents' test reads them), a picture with a README, a rename from code
    to a picture (both names count), a deleted code file, a deleted or renamed picture (a deletion
    is doubt), a Markdown file or a suffix-less file in the pictures' folder → run."""
    repo, base_sha, tree = repo_factory(change)
    env.chdir(repo)
    res = cli(ci, capsys, select_argv(None, tree=tree, base_sha=base_sha, tmp_path=tmp_path))
    check_select_output(res, kind)


@needs_git
@pytest.mark.parametrize(
    ("change", "kind"),
    [
        ("code", "run"),
        ("docs", "docs"),
        ("plan", "run"),
        ("readme", "run"),
        ("picture-and-readme", "run"),
        ("code-to-docs", "run"),
        ("docs-and-code", "run"),
        ("add-picture", "docs"),
        ("add-nested-picture", "docs"),
        ("delete-picture", "run"),
        ("delete-all-pictures", "run"),
        ("rename-picture", "run"),
        ("rename-picture-to-code", "run"),
        ("rename-plan-to-picture", "run"),
        ("delete-and-add-picture", "run"),
        ("delete-and-modify-picture", "run"),
        ("picture-to-symlink", "run"),
        ("picture-to-symlink-and-add-picture", "run"),
        ("picture-to-folder", "run"),
        ("picture-mode-change", "docs"),
        ("add-markdown-in-pictures-folder", "run"),
        ("add-picture-without-suffix", "run"),
        ("add-picture-and-markdown-in-pictures-folder", "run"),
    ],
)
def test_cli_select_push_to_qas_files_since_before(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
    change: str,
    kind: str,
) -> None:
    """A push to qas without a marker: only pictures added or modified since `before` →
    documents only, else run (a deletion, a rename, a Markdown file, code)."""
    repo, base_sha, tree = repo_factory(change)
    env.chdir(repo)
    argv = select_argv(
        None,
        event="push",
        base="qas",
        head="",
        head_repo="",
        tree=tree,
        before=base_sha,
        tmp_path=tmp_path,
    )
    check_select_output(cli(ci, capsys, argv), kind)


def stub_git(monkeypatch: pytest.MonkeyPatch, answers: list[Any]) -> list[list[str]]:
    """Stands in for `subprocess.run`: each call, in order, gets the next answer — bytes (its
    standard output) or an exception to raise. Returns the list of command lines it saw."""
    seen: list[list[str]] = []
    queue = list(answers)

    def fake(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        seen.append(list(command))
        answer = queue.pop(0) if queue else b""
        if isinstance(answer, BaseException):
            raise answer
        return subprocess.CompletedProcess(command, 0, stdout=answer, stderr=b"")

    monkeypatch.setattr(subprocess, "run", fake)
    return seen


GIT_CALL_NAMES = ["the commit check", "the changed names", "the other-status names"]
BASE_40 = "1" * 40


def test_changed_files_with_git_working_gives_the_names(
    ci: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Positive: the commit check, the changed names and an empty list of paths with another status
    than added or modified → the names."""
    stub_git(monkeypatch, [b"", b"docs/images/a.png\0docs/images/b.svg\0", b""])
    got = ci._changed_files(make_event(ci, "pull_request"), BASE_40, None)
    assert got is not None
    assert sorted(got) == ["docs/images/a.png", "docs/images/b.svg"]


@pytest.mark.parametrize("deleted", [b"docs/images/a.png\0", b"custom_components/x.py\0"])
@pytest.mark.parametrize("event", ["pull_request", "push"])
def test_changed_files_a_path_not_added_or_modified_is_doubt(
    ci: Any, monkeypatch: pytest.MonkeyPatch, deleted: bytes, event: str
) -> None:
    """Negative: the third answer lists the paths whose status is not added or modified (deleted,
    type-changed, unmerged, unknown). Any non-empty list, a picture in it or not → None, so the
    tests run."""
    stub_git(monkeypatch, [b"", b"docs/images/b.png\0", deleted])
    base, before = (BASE_40, None) if event == "pull_request" else (None, BASE_40)
    assert ci._changed_files(make_event(ci, event), base, before) is None


@pytest.mark.parametrize("call", [0, 1, 2], ids=GIT_CALL_NAMES)
@pytest.mark.parametrize(
    "failure",
    [
        subprocess.CalledProcessError(1, ["git"]),
        subprocess.TimeoutExpired(["git"], 60),
        OSError("git is gone"),
        b"\xff\xfe\0",
    ],
    ids=["error", "timeout", "oserror", "undecodable"],
)
def test_changed_files_a_failure_of_any_git_call_is_doubt(
    ci: Any, monkeypatch: pytest.MonkeyPatch, call: int, failure: Any
) -> None:
    """Negative: a git error, a timeout, a missing git or an undecodable answer on any one of the
    three calls — the third (the other-status paths) too — ends as None, the tests run, no crash.
    (An undecodable answer is only meaningful where the answer is a list of names: the last two.)"""
    if call == 0 and isinstance(failure, bytes):
        pytest.skip("the commit check's output is not read")
    answers: list[Any] = [b"", b"docs/images/a.png\0", b""]
    answers[call] = failure
    stub_git(monkeypatch, answers)
    assert ci._changed_files(make_event(ci, "pull_request"), BASE_40, None) is None


@pytest.mark.parametrize("failure", ["error", "timeout"])
def test_a_git_failure_on_the_third_call_alone_runs_the_tests_at_the_selection(
    ci: Any, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    """Negative, through to the selection: pictures changed, and the third call failing →
    `select` gets no files, so it runs the tests, not documents only."""
    error: BaseException = (
        subprocess.CalledProcessError(1, ["git"])
        if failure == "error"
        else subprocess.TimeoutExpired(["git"], 60)
    )
    stub_git(monkeypatch, [b"", b"docs/images/a.png\0", error])
    files = ci._changed_files(make_event(ci, "pull_request"), BASE_40, None)
    sel = ci.select(make_event(ci, "pull_request", "qas", "claude/t", REPO_ID), files, False, None)
    assert sel.run is True
    assert sel.documents_only is False


@needs_git
@pytest.mark.parametrize(
    "before", ["", "0" * 40, "0" * 64, "1" * 40, "not-a-commit", "--version", "-x"]
)
def test_cli_select_a_before_git_cannot_use_runs_everything(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
    before: str,
) -> None:
    """Negative: a push to qas whose `before` is missing, all zeros, unknown to git or not even a
    commit → the files are unknown, so run (never documents only), exit 0."""
    repo, _, tree = repo_factory("docs")
    env.chdir(repo)
    argv = select_argv(
        None,
        event="push",
        base="qas",
        head="",
        head_repo="",
        tree=tree,
        before=before,
        tmp_path=tmp_path,
    )
    check_select_output(cli(ci, capsys, argv), "run")


@needs_git
@pytest.mark.parametrize("base_sha", ["", "1" * 40, "0" * 40, "nope", "-x"])
def test_cli_select_a_base_git_cannot_use_runs_everything(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
    base_sha: str,
) -> None:
    """Negative: a pull request whose base commit is missing or unknown to git, with only
    documents changed → run (the files cannot be known), exit 0."""
    repo, _, tree = repo_factory("docs")
    env.chdir(repo)
    check_select_output(
        cli(ci, capsys, select_argv(None, tree=tree, base_sha=base_sha, tmp_path=tmp_path)), "run"
    )


@pytest.mark.parametrize("value", ["-x", "--version"])
def test_cli_a_dash_led_value_as_a_separate_argument_is_a_wrong_command_line(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    value: str,
) -> None:
    """Negative: the workflow passes `--name=value`; a value that begins with a dash passed as a
    separate argument is read as an option, so the command line is wrong (exit 2) and nothing
    on standard output confirms anything."""
    marker_env(env)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    freeze = freeze_file(tmp_path, listing(LISTS["ha"]))
    select = select_argv(None, event="push", base="qas", before=value, tmp_path=tmp_path)
    compare = [*compare_argv(freeze, out_dir)[:-4], "--freeze", value, "--out-dir", str(out_dir)]
    for argv in (select, compare):
        res = cli(ci, capsys, argv, raw=True)
        assert res.code == 2
        for confirming in ("documents_only=true", "marker_ok=true", "same=true"):
            assert confirming not in res.lines
    assert written(out_dir) == []


@needs_git
def test_cli_select_outside_a_git_repository_runs_everything(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: a git error (not a repository) → files unknown → run, exit 0."""
    plain = tmp_path / "plain"
    plain.mkdir()
    env.chdir(plain)
    env.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    res = cli(ci, capsys, select_argv(None, base_sha="1" * 40, tmp_path=tmp_path))
    check_select_output(res, "run")


@needs_git
@pytest.mark.parametrize("switch", ["true", "TRUE", "1", "yes"])
def test_cli_select_the_switch_runs_everything_without_a_marker(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
    switch: str,
) -> None:
    """The owner's switch on → run, marker_ok false and no marker data, though a good marker and
    a documents-only change are there."""
    repo, base_sha, tree = repo_factory("docs")
    env.chdir(repo)
    (tmp_path / "w").mkdir()
    files = write_world(tmp_path / "w", tree)
    res = cli(ci, capsys, select_argv(files, tree=tree, base_sha=base_sha, switch=switch))
    check_select_output(res, "run", data_empty=False)


@needs_git
@pytest.mark.parametrize("switch", ["", "false", "FALSE", " false "])
def test_cli_select_the_switch_off_is_the_normal_selection(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
    switch: str,
) -> None:
    """The switch unset, empty or false → the normal selection (documents only here)."""
    repo, base_sha, tree = repo_factory("docs")
    env.chdir(repo)
    res = cli(
        ci,
        capsys,
        select_argv(None, tree=tree, base_sha=base_sha, switch=switch, tmp_path=tmp_path),
    )
    check_select_output(res, "docs")


@needs_git
def test_cli_select_pull_request_into_main(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
) -> None:
    """Into main: from this repository's qas → run, documents included; from a work branch or a
    fork's qas → refused, exit 0 (the gate then fails the required check)."""
    repo, base_sha, tree = repo_factory("docs")
    env.chdir(repo)
    common = {"base": "main", "tree": tree, "base_sha": base_sha, "tmp_path": tmp_path}
    check_select_output(cli(ci, capsys, select_argv(None, head="qas", **common)), "run")
    check_select_output(
        cli(ci, capsys, select_argv(None, head="claude/topic", **common)), "refused"
    )
    check_select_output(
        cli(ci, capsys, select_argv(None, head="qas", head_repo=str(FORK_ID), **common)), "refused"
    )
    check_select_output(
        cli(ci, capsys, select_argv(None, head="qas", head_repo="", **common)), "refused"
    )


@needs_git
def test_cli_select_a_marker_for_a_push_to_main(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
) -> None:
    """A push to main with a good marker → run, marker_ok; with an unknown `before` too (the
    marker does not need the file list)."""
    repo, _, tree = repo_factory("code")
    env.chdir(repo)
    (tmp_path / "w").mkdir()
    files = write_world(tmp_path / "w", tree)
    argv = select_argv(
        files, event="push", base="main", head="", head_repo="", tree=tree, before="0" * 40
    )
    check_select_output(cli(ci, capsys, argv), "run+ok")


@needs_git
@pytest.mark.parametrize("event", ["workflow_dispatch", "schedule", "issue_comment", ""])
def test_cli_select_by_hand_schedule_and_unknown_events_run_without_a_marker(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
    event: str,
) -> None:
    """By hand, on the schedule or for an unknown event → run, marker_ok false, though a good
    marker exists."""
    repo, base_sha, tree = repo_factory("docs")
    env.chdir(repo)
    (tmp_path / "w").mkdir()
    files = write_world(tmp_path / "w", tree)
    argv = select_argv(
        files, event=event, base="main", head="", head_repo="", tree=tree, base_sha=base_sha
    )
    check_select_output(cli(ci, capsys, argv), "run", data_empty=False)


def swap_marker_digests(marker: dict[str, Any]) -> dict[str, Any]:
    swap_digests(marker)
    return marker


def marker_edit(edit: Callable[[dict[str, Any]], Any]) -> Callable[[str], Any]:
    def make(tree: str) -> Any:
        marker = good_marker(
            tree=tree,
            created=real_now() - dt.timedelta(minutes=5),
            evidence=real_now() - dt.timedelta(minutes=10),
        )
        edit(marker)
        return marker

    return make


BAD_WORLDS = [
    pytest.param({"marker": "<html>rate limit</html>"}, id="marker-not-json"),
    pytest.param({"marker": ""}, id="marker-empty"),
    pytest.param({"marker": "[]"}, id="marker-a-list"),
    pytest.param({"marker": "null"}, id="marker-null"),
    pytest.param({"marker": marker_edit(swap_digests)}, id="digests-swapped"),
    pytest.param({"marker": marker_edit(mark_set("evidence_date"))}, id="no-evidence-date"),
    pytest.param(
        {"marker": marker_edit(mark_set("evidence_date", ts(real_now() - dt.timedelta(days=8))))},
        id="evidence-8-days-old",
    ),
    pytest.param(
        {"marker": marker_edit(group_set("ha", "digest", "0" * 64))}, id="digest-not-fingerprint"
    ),
    pytest.param(
        {"marker": marker_edit(group_set("ha-minimum", "packages", ["-e ."]))}, id="bad-list-line"
    ),
    pytest.param(
        {"marker": marker_edit(mark_set("tree", OTHER_TREE))}, id="marker-of-another-tree"
    ),
    pytest.param({"entry_over": lambda e: e.__setitem__("expired", True)}, id="expired"),
    pytest.param(
        {"entry_over": lambda e: e["workflow_run"].__setitem__("head_repository_id", FORK_ID)},
        id="fork",
    ),
    pytest.param(
        {"run_over": lambda r: r.__setitem__("path", ".github/workflows/x.yml")},
        id="other-workflow",
    ),
    pytest.param({"run_over": lambda r: r.__setitem__("run_attempt", 2)}, id="a-later-attempt"),
]


@needs_git
@pytest.mark.parametrize("world", BAD_WORLDS)
def test_cli_select_a_marker_that_does_not_hold_means_the_full_set(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
    world: dict[str, Any],
) -> None:
    """Negative: the download unreadable, empty or of the wrong kind, a marker that fails any
    check, or a lookup entry or run that fails → run with marker_ok false and no marker data,
    exit 0 — never a confirmation."""
    repo, base_sha, tree = repo_factory("code")
    env.chdir(repo)
    (tmp_path / "w").mkdir()
    over = dict(world)
    if callable(over.get("marker")):
        over["marker"] = over["marker"](tree)
    files = write_world(tmp_path / "w", tree, **over)
    res = cli(ci, capsys, select_argv(files, tree=tree, base_sha=base_sha))
    check_select_output(res, "run")


@needs_git
@pytest.mark.parametrize("missing", ["artifacts", "runs", "marker", "all"])
def test_cli_select_a_missing_file_means_the_full_set(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
    missing: str,
) -> None:
    """Negative: the lookup's file, the runs' folder or the downloaded marker missing (an API
    error, a rate limit, a missing token, a failed download) → run, marker_ok false, exit 0."""
    repo, base_sha, tree = repo_factory("code")
    env.chdir(repo)
    (tmp_path / "w").mkdir()
    files = write_world(tmp_path / "w", tree)
    for key in ("artifacts", "runs", "marker") if missing == "all" else (missing,):
        target = Path(files[key])
        shutil.rmtree(target) if target.is_dir() else target.unlink()
    res = cli(ci, capsys, select_argv(files, tree=tree, base_sha=base_sha))
    check_select_output(res, "run")


@needs_git
def test_cli_select_a_broken_marker_does_not_change_a_documents_only_answer(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
) -> None:
    """A pull request of documents no test reads is documents only whatever the marker lookup
    gave (it needs no marker): the files rule, not the marker."""
    repo, base_sha, tree = repo_factory("docs")
    env.chdir(repo)
    (tmp_path / "w").mkdir()
    files = write_world(tmp_path / "w", tree, marker="<html>rate limit</html>")
    check_select_output(cli(ci, capsys, select_argv(files, tree=tree, base_sha=base_sha)), "docs")


@pytest.mark.parametrize("bad", ["abc", "-1", "1.5"])
def test_cli_select_a_repository_id_that_is_not_a_number(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path, bad: str
) -> None:
    """Negative: a repository id that is not a number is refused by the command line (exit 2) or
    leaves the full set — never documents only, never a marker."""
    plain = tmp_path / "plain"
    plain.mkdir()
    env.chdir(plain)
    env.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    res = cli(ci, capsys, select_argv(None, repo_id=bad, base_sha="1" * 40, tmp_path=tmp_path))
    if res.code == 2:
        return
    assert res.code == 0
    assert res.values.get("documents_only") == "false"
    assert res.values.get("marker_ok") == "false"


# -- compare-upstream --


def upstream_argv(
    tmp_path: Path,
    *,
    event: str = "workflow_dispatch",
    base: str = "",
    marker_ok: str = "false",
    mode: str = "if-newer",
    pypi_doc: Any = MISSING,
    newest: Any = MISSING,
    **paths: Path,
) -> list[str]:
    found = {
        "pyproject": ROOT / "pyproject.toml",
        "action": ROOT / ".github/actions/test-env/action.yml",
        "lock": ROOT / "frontend/package-lock.json",
        "dashboard-script": ROOT / "scripts/bootstrap_dashboard.sh",
    }
    found.update({k.replace("_", "-"): v for k, v in paths.items()})
    real = pins_of_the_repository()
    if pypi_doc is MISSING:
        pypi_doc = {"releases": {real["vtherm-api"]: FILE_OK}}
    if newest is MISSING:
        newest = {
            k: real[k]
            for k in ("versatile_thermostat", "vtherm_smartpi", "dashboard-sdk", "dashboard")
        }
    pypi_file = tmp_path / "pypi.json"
    newest_file = tmp_path / "newest.json"
    pypi_file.write_text(
        pypi_doc if isinstance(pypi_doc, str) else json.dumps(pypi_doc), encoding="utf-8"
    )
    newest_file.write_text(
        newest if isinstance(newest, str) else json.dumps(newest), encoding="utf-8"
    )
    return [
        "compare-upstream",
        "--pyproject",
        str(found["pyproject"]),
        "--action",
        str(found["action"]),
        "--lock",
        str(found["lock"]),
        "--dashboard-script",
        str(found["dashboard-script"]),
        "--pypi",
        str(pypi_file),
        "--newest",
        str(newest_file),
        "--event",
        event,
        "--base",
        base,
        "--marker-ok",
        marker_ok,
        "--mode",
        mode,
    ]


def pins_of_the_repository() -> dict[str, str]:
    """The real pins by an independent read (no call into the script)."""
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    api = next(
        r.partition("==")[2]
        for r in pyproject["dependency-groups"]["test"]
        if isinstance(r, str) and r.startswith("vtherm-api==")
    )
    action = (ROOT / ".github/actions/test-env/action.yml").read_text(encoding="utf-8")
    commits = dict(
        re.findall(r"fetch \S+/(versatile_thermostat|vtherm_smartpi) ([0-9a-f]{40})", action)
    )
    lock = json.loads((ROOT / "frontend/package-lock.json").read_text(encoding="utf-8"))
    script = (ROOT / "scripts/bootstrap_dashboard.sh").read_text(encoding="utf-8")
    match = re.search(r'^VERSION="([^"]+)"', script, re.M)
    assert match is not None
    return {
        "vtherm-api": api,
        "versatile_thermostat": commits["versatile_thermostat"],
        "vtherm_smartpi": commits["vtherm_smartpi"],
        "dashboard-sdk": lock["packages"]["node_modules/@vtherm/dashboard-sdk"]["version"],
        "dashboard": match.group(1),
    }


def upstream_values(res: Out) -> dict[str, str]:
    assert res.code == 0
    assert set(res.values) == {"vtherm_api", "vt_smartpi", "dashboard_sdk"}
    assert all(v in ("true", "false") for v in res.values.values())
    return res.values


def test_cli_compare_upstream_nothing_newer(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: by hand with `if-newer`, upstream equal to the pins → no warning runs; with
    `always`, or on the schedule, every one."""
    got = upstream_values(cli(ci, capsys, upstream_argv(tmp_path)))
    assert set(got.values()) == {"false"}
    always = upstream_values(cli(ci, capsys, upstream_argv(tmp_path, mode="always")))
    assert set(always.values()) == {"true"}
    sched = upstream_values(cli(ci, capsys, upstream_argv(tmp_path, event="schedule", base="main")))
    assert set(sched.values()) == {"true"}


def test_cli_compare_upstream_each_newer_release_runs_its_warning(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Positive: a newer PyPI release → vtherm_api; another VT or SmartPI commit → vt_smartpi; a
    newer SDK or zip → dashboard_sdk. `v` in front of a tag is dropped."""
    real = pins_of_the_repository()
    newer_api = {"releases": {real["vtherm-api"]: FILE_OK, "999.0": FILE_OK}}
    got = upstream_values(cli(ci, capsys, upstream_argv(tmp_path, pypi_doc=newer_api)))
    assert got == {"vtherm_api": "true", "vt_smartpi": "false", "dashboard_sdk": "false"}
    base = {
        k: real[k] for k in ("versatile_thermostat", "vtherm_smartpi", "dashboard-sdk", "dashboard")
    }
    for key, field in (
        ("versatile_thermostat", "vt_smartpi"),
        ("vtherm_smartpi", "vt_smartpi"),
        ("dashboard-sdk", "dashboard_sdk"),
        ("dashboard", "dashboard_sdk"),
    ):
        newest = {**base, key: "9" * 40 if "_" in key else "999.0.0"}
        got = upstream_values(cli(ci, capsys, upstream_argv(tmp_path, newest=newest)))
        assert got[field] == "true", key
        assert list(got.values()).count("true") == 1, key
    tagged = {**base, "dashboard": "v" + real["dashboard"]}
    assert set(
        upstream_values(cli(ci, capsys, upstream_argv(tmp_path, newest=tagged))).values()
    ) == {"false"}


def test_cli_compare_upstream_pull_request_into_main(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A pull request into main runs those that differ; into qas without a marker none."""
    real = pins_of_the_repository()
    newer = {"releases": {real["vtherm-api"]: FILE_OK, "999.0": FILE_OK}}
    got = upstream_values(
        cli(ci, capsys, upstream_argv(tmp_path, event="pull_request", base="main", pypi_doc=newer))
    )
    assert got["vtherm_api"] == "true"
    got = upstream_values(
        cli(ci, capsys, upstream_argv(tmp_path, event="pull_request", base="qas", pypi_doc=newer))
    )
    assert set(got.values()) == {"false"}
    got = upstream_values(
        cli(
            ci,
            capsys,
            upstream_argv(
                tmp_path, event="pull_request", base="qas", marker_ok="true", pypi_doc=newer
            ),
        )
    )
    assert got["vtherm_api"] == "true"


@pytest.mark.parametrize(
    ("what", "expect"),
    [
        ("pypi-missing", {"vtherm_api": "true"}),
        ("pypi-not-json", {"vtherm_api": "true"}),
        ("pypi-only-prereleases", {"vtherm_api": "true"}),
        ("pypi-only-yanked", {"vtherm_api": "true"}),
        ("newest-missing", {"vt_smartpi": "true", "dashboard_sdk": "true"}),
        ("newest-not-json", {"vt_smartpi": "true", "dashboard_sdk": "true"}),
        ("newest-a-list", {"vt_smartpi": "true", "dashboard_sdk": "true"}),
        ("newest-empty-values", {"vt_smartpi": "true", "dashboard_sdk": "true"}),
        ("newest-no-dashboard", {"dashboard_sdk": "true"}),
        ("newest-no-vt", {"vt_smartpi": "true"}),
        ("pyproject-missing", {"vtherm_api": "true"}),
        ("action-missing", {"vt_smartpi": "true"}),
        ("lock-missing", {"dashboard_sdk": "true"}),
        ("script-missing", {"dashboard_sdk": "true"}),
    ],
)
def test_cli_compare_upstream_a_comparison_that_failed_runs_its_warning(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    what: str,
    expect: dict[str, str],
) -> None:
    """Negative: an unreadable or malformed file, a pin not found, the newest empty or not a
    version, or PyPI with only pre-releases or yanked releases above the pin → that comparison
    failed, so its warning runs (the others are as the pins say); exit 0."""
    real = pins_of_the_repository()
    kwargs: dict[str, Any] = {}
    nothing = tmp_path / "does-not-exist"
    base = {
        k: real[k] for k in ("versatile_thermostat", "vtherm_smartpi", "dashboard-sdk", "dashboard")
    }
    if what == "pypi-not-json":
        kwargs["pypi_doc"] = "<html>"
    elif what == "pypi-only-prereleases":
        kwargs["pypi_doc"] = {"releases": {"999.0rc1": FILE_OK, "999.0a1": FILE_OK}}
    elif what == "pypi-only-yanked":
        kwargs["pypi_doc"] = {"releases": {"999.0": FILE_YANKED}}
    elif what == "newest-not-json":
        kwargs["newest"] = "{"
    elif what == "newest-a-list":
        kwargs["newest"] = []
    elif what == "newest-empty-values":
        kwargs["newest"] = dict.fromkeys(base, "")
    elif what == "newest-no-dashboard":
        kwargs["newest"] = {k: v for k, v in base.items() if k != "dashboard"}
    elif what == "newest-no-vt":
        kwargs["newest"] = {k: v for k, v in base.items() if k != "versatile_thermostat"}
    elif what == "pyproject-missing":
        kwargs["pyproject"] = nothing
    elif what == "action-missing":
        kwargs["action"] = nothing
    elif what == "lock-missing":
        kwargs["lock"] = nothing
    elif what == "script-missing":
        kwargs["dashboard_script"] = nothing
    argv = upstream_argv(tmp_path, **kwargs)
    if what == "pypi-missing":
        (tmp_path / "pypi.json").unlink()
    if what == "newest-missing":
        (tmp_path / "newest.json").unlink()
    got = upstream_values(cli(ci, capsys, argv))
    for name, value in got.items():
        assert value == expect.get(name, "false"), (what, got)


@pytest.mark.parametrize("mode", ["", "x", "IF-NEWER", "Always"])
def test_cli_compare_upstream_an_unknown_mode_is_always(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path, mode: str
) -> None:
    """Negative: an unknown value of the manual run's `early_warnings` input → every warning."""
    got = upstream_values(cli(ci, capsys, upstream_argv(tmp_path, mode=mode)))
    assert set(got.values()) == {"true"}


# -- write-marker file naming and the script as a process --


def test_the_script_runs_as_a_program(tmp_path: Path) -> None:
    """`python scripts/ci_select.py gate …` prints the outcome and exits per the table; a wrong
    command line exits 2; neither needs a token or a network."""
    assert SCRIPT.is_file()
    clean = {k: v for k, v in os.environ.items() if k not in ENV_NAMES}
    argv = [sys.executable, str(SCRIPT), *gate_argv("success", "run")]
    done = subprocess.run(
        argv, capture_output=True, text=True, env=clean, timeout=60, check=False, cwd=tmp_path
    )
    assert done.returncode == 0
    assert done.stdout.splitlines() == ["outcome=run"]
    refused = subprocess.run(
        [*argv[:2], *gate_argv("success", "refused")],
        capture_output=True,
        text=True,
        env=clean,
        timeout=60,
        check=False,
        cwd=tmp_path,
    )
    assert refused.returncode == 1
    assert refused.stdout.splitlines() == ["outcome=refused"]
    wrong = subprocess.run(
        [sys.executable, str(SCRIPT), "bogus"],
        capture_output=True,
        text=True,
        env=clean,
        timeout=60,
        check=False,
        cwd=tmp_path,
    )
    assert wrong.returncode == 2
    assert wrong.stdout == ""


# --- static checks of the script -----------------------------------------------------------


def script_tree() -> ast.Module:
    assert SCRIPT.is_file(), "scripts/ci_select.py is missing"
    return ast.parse(SCRIPT.read_text(encoding="utf-8"), feature_version=(3, 12))


def test_script_parses_as_python_312() -> None:
    """The selection job runs the script on the runner's Python (3.12): the grammar is 3.12's
    (as far as `ast` checks it), and nothing of 3.14's syntax (template strings) is used."""
    tree = script_tree()
    assert not [n for n in ast.walk(tree) if type(n).__name__ in ("TemplateStr", "Interpolation")]
    future = [n for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == "__future__"]
    assert future
    assert any(a.name == "annotations" for n in future for a in n.names)


FORBIDDEN_MODULES = {
    "urllib",
    "http",
    "socket",
    "ssl",
    "ftplib",
    "smtplib",
    "telnetlib",
    "xmlrpc",
    "requests",
    "httpx",
    "aiohttp",
    "urllib3",
}


def test_script_imports_only_the_standard_library_and_no_network_module() -> None:
    """No network code in the script: standard library only, no urllib, http, socket or ssl."""
    tree = script_tree()
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports"
            imported.add((node.module or "").split(".")[0])
    assert imported
    assert not imported & FORBIDDEN_MODULES, imported & FORBIDDEN_MODULES
    assert imported <= set(sys.stdlib_module_names) | {"__future__"}, imported - set(
        sys.stdlib_module_names
    )
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "__import__"
        ):
            raise AssertionError("dynamic import")


def doc_free_strings(tree: ast.Module) -> Iterator[str]:
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Module | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
        ):
            yield node.value


def test_script_calls_no_uv_gh_or_curl_and_no_pip_compile() -> None:
    """The script fetches nothing and resolves nothing: no `uv`, `gh` or `curl` command, no
    `uv pip compile` (the steps do that work)."""
    tree = script_tree()
    for text in doc_free_strings(tree):
        assert text not in {"uv", "gh", "curl"}, text
        assert not text.startswith(("uv ", "gh ", "curl ")), text
        assert "pip compile" not in text, text
    for node in ast.walk(tree):
        if (
            not isinstance(node, ast.Call)
            or not node.args
            or not isinstance(node.args[0], ast.List)
        ):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        first = node.args[0].elts[0] if node.args[0].elts else None
        if name in {"run", "Popen", "check_output", "check_call", "call"} and isinstance(
            first, ast.Constant
        ):
            assert first.value == "git", f"only git is called, not {first.value!r}"


def test_script_reads_no_token() -> None:
    """The token stays in the steps that call `gh api` or download: never in the script."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert "GH_TOKEN" not in source
    assert "GITHUB_TOKEN" not in source
    assert "github-token" not in source


ALLOWED_ENV = {
    "MARKER_OK",
    "MARKER_RUN",
    "MARKER_DIGEST_HA",
    "MARKER_DIGEST_HA_MINIMUM",
    "MARKER_PACKAGES_HA",
    "MARKER_PACKAGES_HA_MINIMUM",
    "MARKER_EVIDENCE_DATE",
    "ImageOS",
    "ImageVersion",
    "GITHUB_STEP_SUMMARY",
}


def env_problems(tree: ast.Module) -> list[str]:
    """Every read of the environment in `tree` that is not one of the ten named variables.

    A key is either a constant string among the ten, or a value looked up (`TABLE[x]`) in a
    module-level table (a dict, tuple or list display) whose entries are all constant strings
    among the ten. Any other computed key — an f-string, a concatenation, a bare variable, a call
    — is a problem, as is the environment used as a whole (`dict(os.environ)`, a loop over it).
    """
    parents = {id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    tables: set[str] = set()
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign | ast.AnnAssign) and stmt.value is not None:
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            display = stmt.value
            if isinstance(display, ast.Dict):
                entries = display.values
            elif isinstance(display, ast.Tuple | ast.List):
                entries = display.elts
            else:
                continue
            if entries and all(
                isinstance(e, ast.Constant) and e.value in ALLOWED_ENV for e in entries
            ):
                tables.update(t.id for t in targets if isinstance(t, ast.Name))
    problems: list[str] = []

    def key_ok(key: ast.expr) -> bool:
        if isinstance(key, ast.Constant):
            return key.value in ALLOWED_ENV
        return (
            isinstance(key, ast.Subscript)
            and isinstance(key.value, ast.Name)
            and key.value.id in tables
        )

    def check(key: ast.expr | None, where: ast.AST) -> None:
        if key is None or not key_ok(key):
            problems.append(ast.unparse(where))

    for node in ast.walk(tree):
        is_environ = (isinstance(node, ast.Attribute) and node.attr == "environ") or (
            isinstance(node, ast.Name) and node.id == "environ"
        )
        if is_environ:
            parent = parents[id(node)]
            if isinstance(parent, ast.Subscript) and parent.value is node:
                check(parent.slice, parent)
            elif isinstance(parent, ast.Compare) and node in parent.comparators:
                check(parent.left, parent)
            elif isinstance(parent, ast.Attribute) and parent.attr in {"get", "__getitem__"}:
                call = parents[id(parent)]
                if isinstance(call, ast.Call) and call.args:
                    check(call.args[0], call)
                else:
                    problems.append(ast.unparse(parent))
            else:
                problems.append(f"environ used as a whole: {ast.unparse(parent)}")
        if isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name == "getenv":
                check(node.args[0] if node.args else None, node)
    for text in doc_free_strings(tree):
        if (
            re.fullmatch(r"(MARKER|GITHUB|GH|RUNNER|INPUT)_[A-Z_]+", text)
            and text not in ALLOWED_ENV
        ):
            problems.append(f"a name that is not among the ten: {text}")
    return problems


def test_script_reads_no_environment_variable_but_those_named() -> None:
    """The interface names ten variables; any other (a token, a path) is not read, and a key
    that is not a constant string is a value looked up in the script's one table of names."""
    assert env_problems(script_tree()) == []


@pytest.mark.parametrize(
    "source",
    [
        'import os\nx = os.environ.get("HOME")\n',
        'import os\nx = os.environ["GH_TOKEN"]\n',
        'import os\nx = os.getenv("PATH")\n',
        'import os\nx = os.environ.get(f"X_{y}")\n',
        'import os\nx = os.environ["A" + b]\n',
        'import os\nx = os.environ.get("MARKER_" + name)\n',
        "import os\nx = os.environ.get(name)\n",
        'import os\nx = os.getenv(f"MARKER_{name}")\n',
        'import os\nx = "A" in os.environ\n',
        "import os\nx = dict(os.environ)\n",
        "import os\nfor k in os.environ:\n    pass\n",
        'import os\nT = {"ha": "MARKER_OK", "z": "HOME"}\nx = os.environ.get(T[g])\n',
        'import os\nT = {"ha": "MARKER_OK"}\nx = os.environ.get(U[g])\n',
        'from os import environ\nx = environ.get(f"{a}")\n',
    ],
)
def test_the_environment_check_refuses_other_reads(source: str) -> None:
    """The check itself: another variable, a token, a computed key (f-string, concatenation, a
    bare variable), a table with a foreign name, or the whole environment is refused."""
    assert env_problems(ast.parse(source))


@pytest.mark.parametrize(
    "source",
    [
        'import os\nx = os.environ.get("MARKER_OK", "")\n',
        'import os\nx = os.environ["ImageOS"]\n',
        'import os\nx = os.getenv("GITHUB_STEP_SUMMARY")\n',
        'import os\nx = "MARKER_RUN" in os.environ\n',
        'import os\nT = {"ha": "MARKER_DIGEST_HA", "m": "MARKER_DIGEST_HA_MINIMUM"}\n'
        "x = os.environ.get(T[g], '')\n",
        'import os\nT = ("MARKER_OK", "MARKER_RUN")\nx = os.environ.get(T[0])\n',
    ],
)
def test_the_environment_check_accepts_the_named_reads(source: str) -> None:
    """The check itself: a named variable, and a value from the table of named ones, pass."""
    assert env_problems(ast.parse(source)) == []


# --- gaps found in review: the marker's writing, foreign files, path segments, ----------------
# --- abbreviated options, over-long numbers ------------------------------------------------


@pytest.mark.parametrize("raw", [None, "", "True", "TRUE", "yes", "1", "on", "maybe"])
def test_cli_write_marker_anything_but_exactly_false_writes_none(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    raw: str | None,
) -> None:
    """Negative: with every job tested and every result success, a MARKER_OK that is unset,
    empty or anything but exactly `false` — and no MARKER_EVIDENCE_DATE — writes no marker. Only
    `false` says the page's jobs tested; anything else means they may have confirmed, and a
    marker written then would carry the run's date as its evidence, so the 7 days would renew
    themselves."""
    if raw is not None:
        env.setenv("MARKER_OK", raw)
    out = tmp_path / "marker.json"
    argv = write_marker_argv(put_dir(tmp_path / "d", both_groups_tested()), out)
    assert_not_written(cli(ci, capsys, argv), out)


def test_cli_write_marker_an_evidence_date_after_the_run_writes_none(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: a marker accepted whose evidence date is after the run's own date → no marker."""
    marker_env(env, MARKER_EVIDENCE_DATE=ts(NOW + dt.timedelta(hours=1)))
    out = tmp_path / "marker.json"
    argv = write_marker_argv(put_dir(tmp_path / "d", both_groups_tested()), out)
    assert_not_written(cli(ci, capsys, argv), out)


def test_build_marker_an_evidence_date_after_the_run_writes_none(ci: Any) -> None:
    """Negative: `marker_ok` with an accepted evidence date an hour after the run → no marker."""
    marker, message = build(ci, marker_ok=True, accepted_evidence=NOW + dt.timedelta(hours=1))
    assert marker is None
    assert message


FOREIGN_FILES = {
    f"coverage.ha-{BEYOND}": "binary coverage data",
    "installed.other-1.txt": installed_text("other", "1", LISTS["ha"]),
    "sub/installed.ha-core.txt": installed_text("ha", "core", LISTS["ha"]),
    "confirmed.ha-minimum-9": confirmed_text("ha-minimum", "9"),
    record_name("ha", BEYOND): record_text("1"),
    record_name("ha-minimum", "core"): record_text("1"),
    "sub/" + record_name("ha", "1"): record_text("1"),
    record_name("other", "1"): record_text("1"),
}


@pytest.mark.parametrize("name", sorted(FOREIGN_FILES))
def test_build_marker_a_foreign_file_beside_the_good_ones_writes_none(ci: Any, name: str) -> None:
    """Negative: a file that is not one of the two groups' parts (another part, a part beyond
    the count, another group, a subfolder, the core's record, a confirmed file of a part that
    does not exist) → no marker."""
    files = both_groups_tested()
    # Per version: every part's coverage and list, and a record for each part beside the core.
    assert len(files) == 2 * (2 * len(PART_NAMES) + len(DEALT))
    assert name not in files
    files[name] = FOREIGN_FILES[name]
    marker, message = build(ci, files=files)
    assert marker is None
    assert message


@pytest.mark.parametrize(
    ("group", "part"),
    [("ha-minimum", "2"), ("ha", "3")],
    ids=["content-says-the-other-group", "content-says-another-part"],
)
def test_build_marker_an_installed_file_naming_another_group_or_part_writes_none(
    ci: Any, group: str, part: str
) -> None:
    """Negative: `installed.ha-2.txt` whose own header says another group or another part — a
    file in the wrong place, whatever its digest — → no marker."""
    files = both_groups_tested()
    files["installed.ha-2.txt"] = installed_text(group, part, LISTS["ha"])
    marker, message = build(ci, files=files)
    assert marker is None
    assert message


PATH_SEGMENTS = [
    # The first group (under `docs/en/`) is refused by the list itself since DC5, whatever the
    # segment check does: list-level negatives, kept as extra cover. The `docs/images/` samples
    # below them are the ones that reach the segment check.
    "docs/en/development/../../custom_components/x.py",
    "docs/en/development/../../../custom_components/x.py",
    "docs/en//development/x.md",
    "docs//en/development/x.md",
    "docs/en/development/./x.md",
    "docs/./en/development/x.md",
    "docs/en/development/..",
    "docs/en/development/../x.md",
    "docs/en/development//x.md",
    "docs/images/../../custom_components/x.py",
    "docs/images/./a.png",
    "docs/images/../x.md",
    "docs/images/../README.md",
    "docs/images//a.png",
    "docs/images/sub/../a.png",
    "docs/en/../README.md",
    "docs/en/technical/.",
]


@pytest.mark.parametrize("path", PATH_SEGMENTS)
def test_documents_only_a_path_with_odd_segments_is_not_documents_only(ci: Any, path: str) -> None:
    """Negative: `..`, `.` or an empty segment can lead out of the folder a pattern names, so a
    path that has one is not documents only — alone or beside a good document."""
    assert ci.documents_only([path]) is False
    assert ci.documents_only(["docs/images/a.png", path]) is False
    assert ci.documents_only([path, "docs/images/b.png"]) is False


@pytest.mark.parametrize("group", ["ha", "ha-minimum"])
@pytest.mark.parametrize("part", PART_NAMES)
def test_gather_a_confirmed_part_with_an_installed_file_fails(
    ci: Any, group: str, part: str
) -> None:
    """Negative: a part with its confirmed file and also an installed file (a tested part's
    file), and no coverage, is neither tested nor confirmed → failed, never confirmed."""
    files = confirmed_files(group)
    files[f"installed.{group}-{part}.txt"] = installed_text(group, part, LISTS[group])
    case, message = gather(ci, files, group=group, digest=DIGESTS[group])
    assert case == "failed"
    assert message


def abbreviated(argv: list[str], full: str, short: str) -> list[str]:
    """`argv` (in `--name=value` form) with the option `full` spelt as its prefix `short`."""
    assert any(a.startswith(f"{full}=") for a in argv), full
    return [short + a[len(full) :] if a.startswith(f"{full}=") else a for a in argv]


NO_CONFIRMATION = (
    "outcome=run",
    "outcome=documents_only",
    "documents_only=true",
    "marker_ok=true",
    "same=true",
)


@pytest.mark.parametrize(
    ("full", "short"),
    [
        ("--selection-result", "--sel"),
        ("--selection-result", "--selection"),
        ("--documents-only", "--doc"),
        ("--refused", "--ref"),
        ("--run", "--ru"),
    ],
)
def test_cli_gate_takes_full_option_names_only(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    full: str,
    short: str,
) -> None:
    """Negative: an abbreviated option of `gate` is a wrong command line (exit 2) and prints no
    outcome — argparse would take a unique prefix, which a typo could turn into another option."""
    argv = abbreviated(equals_form(gate_argv("success", "run")), full, short)
    res = cli(ci, capsys, argv, raw=True)
    assert res.code == 2
    assert not [line for line in res.lines if line in NO_CONFIRMATION]
    assert res.lines == []


@pytest.mark.parametrize(
    ("full", "short"),
    [
        ("--event", "--ev"),
        ("--head-branch", "--head-b"),
        ("--repository-id", "--repository"),
        ("--tree", "--tre"),
        ("--before", "--bef"),
        ("--switch", "--sw"),
        ("--artifacts", "--art"),
        ("--runs", "--ru"),
        ("--marker", "--mar"),
    ],
)
def test_cli_select_takes_full_option_names_only(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    full: str,
    short: str,
) -> None:
    """Negative: an abbreviated option of `select` (`--bef=…` for `--before=…`) → exit 2 and no
    `documents_only=true`, `marker_ok=true` or outcome on standard output."""
    argv = equals_form(
        select_argv(None, event="push", base="qas", before="0" * 40, tmp_path=tmp_path)
    )
    res = cli(ci, capsys, abbreviated(argv, full, short), raw=True)
    assert res.code == 2
    assert not [line for line in res.lines if line in NO_CONFIRMATION]
    assert res.lines == []


@pytest.mark.parametrize(
    ("full", "short"),
    [("--group", "--gr"), ("--part", "--pa"), ("--freeze", "--fre"), ("--out-dir", "--out")],
)
def test_cli_compare_takes_full_option_names_only(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    full: str,
    short: str,
) -> None:
    """Negative: an abbreviated option of `compare` → exit 2, no `same=true`, nothing written —
    though the packages and the marker would have made it `same=true` in full."""
    marker_env(env)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    freeze = freeze_file(tmp_path, listing(LISTS["ha"]))
    argv = abbreviated(equals_form(compare_argv(freeze, out_dir)), full, short)
    res = cli(ci, capsys, argv, raw=True)
    assert res.code == 2
    assert not [line for line in res.lines if line in NO_CONFIRMATION]
    assert res.lines == []
    assert written(out_dir) == []


# -- over-long numbers: never a crash, always the cautious value --

BIG = "9" * 5000  # beyond the 4300 digits Python converts to an int by default
BIG_INT = 10**5000


def plain_cwd(env: pytest.MonkeyPatch, tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    env.chdir(plain)
    env.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))


@needs_git
@pytest.mark.parametrize("option", ["repo_id", "head_repo"])
def test_cli_select_an_over_long_repository_id_runs_everything(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    repo_factory: Any,
    option: str,
) -> None:
    """Negative: a 5000-digit `--repository-id` or `--head-repository-id` does not crash the
    script: exit 0, `run=true`, `marker_ok=false`, never documents only (code changed)."""
    repo, base_sha, tree = repo_factory("code")
    env.chdir(repo)
    res = cli(
        ci,
        capsys,
        select_argv(None, tree=tree, base_sha=base_sha, tmp_path=tmp_path, **{option: BIG}),
    )
    check_select_output(res, "run")


@pytest.mark.parametrize("what", ["marker-run", "artifact-id", "run-id", "run-file-name"])
def test_cli_pick_and_select_an_over_long_number_in_the_lookup_never_crash(
    ci: Any,
    capsys: pytest.CaptureFixture[str],
    env: pytest.MonkeyPatch,
    tmp_path: Path,
    what: str,
) -> None:
    """Negative: a 5000-digit number as the marker's run, an artifact's id, a run document's id
    or a run file's name → no crash: `pick` prints `marker_run=` and `select` runs everything
    with `marker_ok=false`, both exit 0."""
    tree = TREE
    files = write_world(tmp_path, tree)
    artifacts = Path(files["artifacts"])
    runs = Path(files["runs"])
    placeholder = '"@@BIG@@"'
    if what == "marker-run":
        marker = Path(files["marker"])
        marker.write_text(
            marker.read_text(encoding="utf-8").replace(f'"run_id": {RUN_ID}', f'"run_id": {BIG}'),
            encoding="utf-8",
        )
    elif what == "artifact-id":
        document = json.loads(artifacts.read_text(encoding="utf-8"))
        document["artifacts"][0]["id"] = "@@BIG@@"
        artifacts.write_text(json.dumps(document).replace(placeholder, BIG), encoding="utf-8")
    else:
        document = json.loads(artifacts.read_text(encoding="utf-8"))
        # A file's name takes at most 255 bytes: 200 digits there (far beyond any run id), and
        # 5000 where the number is inside a file's content.
        digits = "9" * 200 if what == "run-file-name" else BIG
        document["artifacts"][0]["workflow_run"]["id"] = "@@BIG@@"
        artifacts.write_text(json.dumps(document).replace(placeholder, digits), encoding="utf-8")
        run = json.loads((runs / f"run-{RUN_ID}.json").read_text(encoding="utf-8"))
        (runs / f"run-{RUN_ID}.json").unlink()
        run["id"] = "@@BIG@@"
        name = f"run-{RUN_ID}.json" if what == "run-id" else f"run-{digits}.json"
        (runs / name).write_text(json.dumps(run).replace(placeholder, digits), encoding="utf-8")
    picked = cli(ci, capsys, pick_argv(files, tree=tree))
    assert picked.code == 0
    assert len(picked.lines) == 1
    assert picked.lines[0].startswith("marker_run=")
    plain_cwd(env, tmp_path)
    res = cli(ci, capsys, select_argv(files, tree=tree, base_sha="1" * 40))
    check_select_output(res, "run")


def test_cli_compare_an_over_long_marker_run_is_not_the_same(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: a 5000-digit MARKER_RUN → `same=false`, exit 0, no confirmed file, no crash."""
    marker_env(env, run=BIG)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    res = cli(ci, capsys, compare_argv(freeze_file(tmp_path, listing(LISTS["ha"])), out_dir))
    assert res.code == 0
    assert res.lines == ["same=false"]
    assert not [n for n in written(out_dir) if n.startswith("confirmed.")]


def test_cli_gather_an_over_long_marker_run_is_not_confirmed(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: a 5000-digit MARKER_RUN with every part's confirmed file → failed (exit 1), never
    confirmed, no crash."""
    marker_env(env, run=BIG)
    res = cli(ci, capsys, gather_argv(put_dir(tmp_path / "d", confirmed_files("ha"))))
    assert res.values.get("case") == "failed"
    assert res.code == 1


def test_confirmed_ok_and_gather_over_long_numbers_are_cautious(ci: Any) -> None:
    """Negative: files that name a 5000-digit run, or an accepted run that is one, are not
    confirmed — and nothing raises."""
    huge_text = confirmed_text("ha", "core").replace(
        f'"marker_run": {RUN_ID}', f'"marker_run": {BIG}'
    )
    files = confirmed_files("ha")
    files["confirmed.ha-core"] = huge_text
    assert confirmed_ok(ci, files) is False
    assert gather(ci, files)[0] == "failed"
    assert confirmed_ok(ci, confirmed_files("ha"), run=BIG_INT) is False
    assert gather(ci, confirmed_files("ha"), run=BIG_INT)[0] == "failed"


def test_pure_functions_over_long_numbers_do_not_raise(ci: Any) -> None:
    """Negative: ints of 5000 digits in the repository ids, an artifact's and a run's id, a
    marker's run and PyPI's versions → cautious values, no exception."""
    event = make_event(ci, "pull_request", "qas", "claude/t", head_repo=BIG_INT, repo=BIG_INT)
    assert ci.select(event, CODE, False, None).run is True
    entry = good_entry(art_id=BIG_INT)
    entry["workflow_run"].update(id=BIG_INT, repository_id=REPO_ID, head_repository_id=REPO_ID)
    got = pick(ci, [entry], {BIG_INT: good_run(run_id=BIG_INT)})
    assert got is None or got.run_id == BIG_INT
    assert accept(ci, good_marker(run_id=BIG_INT)) is None
    assert accept(ci, good_marker(run_attempt=BIG_INT)) is None
    version = "1." + "9" * 5000
    document = {"releases": {"1.0": FILE_OK, version: FILE_OK}}
    assert ci.newest_pypi(document) in (None, "1.0", version)
    assert ci.differs({"a": version}, {"a": "1.0"}) == {"a": True}


def test_cli_compare_upstream_an_over_long_pypi_version_still_prints_its_outputs(
    ci: Any, capsys: pytest.CaptureFixture[str], env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Negative: a 5000-digit version in PyPI's document → the three outputs, exit 0 (the
    comparison either finds the number or fails, so its warning runs; it never crashes)."""
    document = {"releases": {"1.0": FILE_OK, "1." + "9" * 5000: FILE_OK}}
    res = cli(ci, capsys, upstream_argv(tmp_path, pypi_doc=document))
    upstream_values(res)


# --- the drift guard -----------------------------------------------------------------------
#
# The "no test reads" list is a promise: no test, page test or script reads a document it covers.
# This guard finds such a read heuristically (a wrong list only delays a finding; nothing safe
# rests on it): a whole string, a `/`-joined, `+`-joined or `join`-ed path that the list covers,
# not a mention inside a docstring, comment or sentence. A bare root name (README.md) counts only
# where it is joined to the repository's ROOT, as a file written into a temporary repository does
# not read the real one. This file is left out: its own strings are the examples.

GUARDED_FOLDERS = ["tests", "frontend/src", "frontend/e2e", "scripts", "sim", "devenv/j4"]
SELF = "tests/test_ci_select.py"
SELECTOR = "scripts/ci_select.py"  # holds the "no test reads" list itself, as data
ROOTISH = ("ROOT", "REPO_ROOT", "PROJECT", "__file__")
# A folder is covered where the list covers a file in it. The list may name files by their type,
# so a folder is probed with a plain name and with the usual endings of documents and pictures.
FOLDER_PROBES = ("", ".md", ".png", ".svg", ".jpg", ".jpeg", ".gif", ".webp")


def _may_be_a_folder(text: str) -> bool:
    """Only a text whose last path segment has no suffix (no dot after its first character) can
    name a folder; a text with a suffix names a file and is matched whole only."""
    return "." not in text.rstrip("/").rsplit("/", 1)[-1][1:]


def _fold(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add | ast.Div):
        left, right = _fold(node.left), _fold(node.right)
        if left is None or right is None:
            return None
        return left + right if isinstance(node.op, ast.Add) else f"{left}/{right}"
    if isinstance(node, ast.Call) and not node.keywords and node.args:
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if name in {"Path", "PurePath", "PurePosixPath", "join", "joinpath"}:
            parts = [_fold(a) for a in node.args]
            if all(p is not None for p in parts):
                return "/".join(p for p in parts if p is not None)
    return None


def _python_candidates(source: str) -> list[tuple[str, bool]]:
    """(path-like string, joined to the repository's root) for every string in the file."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    found: list[tuple[str, bool]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.append((node.value, False))
        elif isinstance(node, ast.BinOp | ast.Call):
            text = _fold(node)
            if text is not None:
                found.append((text, False))
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
                operands: list[ast.expr] = []
                cursor: ast.expr = node
                while isinstance(cursor, ast.BinOp) and isinstance(cursor.op, ast.Div):
                    operands.append(cursor.right)
                    cursor = cursor.left
                operands.append(cursor)
                operands.reverse()
                for start, operand in enumerate(operands):
                    rest = [_fold(o) for o in operands[start + 1 :]]
                    if _fold(operand) is None and rest and all(r is not None for r in rest):
                        anchored = any(t in ast.unparse(operand) for t in ROOTISH)
                        found.append(("/".join(r for r in rest if r is not None), anchored))
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "joinpath"
            ):
                parts = [_fold(a) for a in node.args]
                if node.args and all(p is not None for p in parts):
                    anchored = any(t in ast.unparse(node.func.value) for t in ROOTISH)
                    found.append(("/".join(p for p in parts if p is not None), anchored))
    return found


_LITERAL = re.compile(r"""(["'`])((?:\\.|(?!\1)[^\\\n])*)\1""")
_CONCAT = re.compile(r"""(["'])([^"'\n]*)\1\s*\+\s*(["'])([^"'\n]*)\3""")
_JOIN = re.compile(r"(?:join|resolve)\(([^()]*)\)")


def _typescript_candidates(source: str) -> list[tuple[str, bool]]:
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    source = re.sub(r"(^|\s)//.*$", r"\1", source, flags=re.M)
    previous = None
    while previous != source:
        previous = source
        source = _CONCAT.sub(lambda m: '"' + m.group(2) + m.group(4) + '"', source)
    found: list[tuple[str, bool]] = []
    for line in source.splitlines():
        anchored = bool(re.search(r"readFile|readFileSync|resolve\(|join\(", line))
        found.extend((m.group(2), anchored) for m in _LITERAL.finditer(line))
        for call in _JOIN.finditer(line):
            parts = [m.group(2) for m in _LITERAL.finditer(call.group(1))]
            if parts:
                found.append(("/".join(parts), anchored))
    return found


def drift_findings(
    base: Path, patterns: list[re.Pattern[str]], *, skip: tuple[str, ...] = (SELF, SELECTOR)
) -> list[str]:
    """Every file under the guarded folders of `base` that holds a path the list covers."""
    findings: list[str] = []
    for folder in GUARDED_FOLDERS:
        for path in sorted((base / folder).rglob("*")) if (base / folder).is_dir() else []:
            relative = path.relative_to(base).as_posix()
            if (
                not path.is_file()
                or relative in skip
                or "node_modules" in path.parts
                or "__pycache__" in path.parts
                or path.suffix not in {".py", ".ts", ".tsx", ".js", ".mjs"}
            ):
                continue
            source = path.read_text(encoding="utf-8", errors="replace")
            candidates = (
                _python_candidates(source)
                if path.suffix == ".py"
                else _typescript_candidates(source)
            )
            for text, anchored in candidates:
                if not text or any(c.isspace() for c in text):
                    continue
                for pattern in patterns:
                    if "/" not in text and not anchored:
                        continue
                    if pattern.fullmatch(text) or any(
                        pattern.fullmatch(text.rstrip("/") + "/x" + ending)
                        for ending in FOLDER_PROBES
                        if _may_be_a_folder(text)
                    ):
                        findings.append(f"{relative}: {text}")
                        break
    return findings


def patterns_of(ci: Any) -> list[re.Pattern[str]]:
    return [re.compile(getattr(p, "pattern", p)) for p in ci.NO_TEST_READS]


def test_drift_guard_finds_nothing_in_the_real_repository(ci: Any) -> None:
    """No test, page test, script or simulator code reads a document the "no test reads" list
    covers — else such a change would run no test and break unseen. `scripts/ci_select.py` is
    left out by name, as this file is: the list lives there, so it holds those patterns as data
    (strings like `docs/images/.+`), and it reads no document."""
    assert drift_findings(ROOT, patterns_of(ci)) == []


def tree_with(tmp_path: Path, files: Mapping[str, str]) -> Path:
    for name, text in files.items():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return tmp_path


READS = {
    "a-whole-path": 'data = Path("docs/images/a.png").read_bytes()\n',
    "a-path-in-parts": (
        "ROOT = Path(__file__).parent\n"
        'data = (ROOT / "docs" / "images" / "boiler" / "a.png").read_bytes()\n'
    ),
    "a-path-in-halves": 'data = open("docs/" + "images/" + "boiler/a.png", "rb").read()\n',
    "os-path-join": 'data = open(os.path.join("docs", "images", "boiler", "a.png"), "rb").read()\n',
    "joinpath": 'data = ROOT.joinpath("docs", "images", "a.png").read_bytes()\n',
    "an-iterated-folder": 'files = list((ROOT / "docs" / "images").glob("*.png"))\n',
    "a-folder-with-a-slash": 'names = os.listdir("docs/images/")\n',
    "a-bare-folder": 'names = os.listdir("docs/images")\n',
    "a-nested-folder": 'names = os.listdir("docs/images/boiler")\n',
    "a-nested-folder-with-a-slash": 'names = os.listdir("docs/images/boiler/")\n',
}

# Reads of a file the tests DO read, or the tests' own folders: not findings, though they sit in or
# beside the pictures' folder. A text with a suffix names a file and is matched whole only.
READS_OF_DOCUMENTS_THE_TESTS_READ = {
    "markdown-in-the-pictures-folder": 'text = Path("docs/images/README.md").read_text()\n',
    "nested-markdown": 'text = Path("docs/images/sub/x.md").read_text()\n',
    "markdown-joined": 'text = ROOT.joinpath("docs", "images", "README.md").read_text()\n',
    # Not here, on purpose: a path built in parts (`ROOT / "docs" / "images" / "notes.md"`) is still
    # flagged, because its inner part (`ROOT / "docs" / "images"`) looks like a folder read; the
    # guard errs to the cautious side there, so that a folder walked with a variable name is found.
    "a-plain-document": 'text = Path("docs/en/development/plan.md").read_text()\n',
    "a-suffixed-unlisted-type": 'data = Path("docs/images/a.bmp").read_bytes()\n',
    "an-upper-case-ending": 'data = Path("docs/images/a.PNG").read_bytes()\n',
}


@pytest.mark.parametrize("name", sorted(READS_OF_DOCUMENTS_THE_TESTS_READ))
def test_drift_guard_does_not_flag_a_read_of_a_document_the_tests_read(
    ci: Any, tmp_path: Path, name: str
) -> None:
    """Negative: a file name with a suffix is matched whole, never probed as a folder, so a read of
    a Markdown file inside the pictures' folder (which the documents' test reads, and the list
    does not cover) is no finding."""
    base = tree_with(tmp_path, {"tests/test_made_up.py": READS_OF_DOCUMENTS_THE_TESTS_READ[name]})
    assert drift_findings(base, patterns_of(ci)) == [], name


@pytest.mark.parametrize("name", sorted(READS))
@pytest.mark.parametrize("folder", ["tests", "scripts", "sim", "devenv/j4"])
def test_drift_guard_finds_a_python_read_of_a_document_no_test_reads(
    ci: Any, tmp_path: Path, name: str, folder: str
) -> None:
    """Negative: a Python file reading a picture — whole, in parts or in halves — is found."""
    base = tree_with(tmp_path, {f"{folder}/test_made_up.py": READS[name]})
    assert drift_findings(base, patterns_of(ci)), name


TS_READS = {
    "a-whole-path": 'const data = readFileSync("docs/images/a.png");\n',
    "single-quotes": "const t = fs.readFileSync('docs/images/boiler/b.png');\n",
    "built-from-parts": 'const p = path.join("docs", "images", "boiler", "a.png");\n',
    "in-halves": 'const p = "docs/" + "images/" + "a.png";\n',
}


@pytest.mark.parametrize("name", sorted(TS_READS))
@pytest.mark.parametrize("folder", ["frontend/src", "frontend/e2e"])
def test_drift_guard_finds_a_page_test_read_of_such_a_document(
    ci: Any, tmp_path: Path, name: str, folder: str
) -> None:
    """Negative: a page test or e2e file reading a picture is found."""
    base = tree_with(tmp_path, {f"{folder}/made-up.test.ts": TS_READS[name]})
    assert drift_findings(base, patterns_of(ci)), name


# What the old list covered and the documents' test now reads on purpose: the guard follows the
# list, so these are no findings any more (a guard with a list of its own would still flag them).
DOCUMENT_READS = {
    "a-plan": 'text = Path("docs/en/development/plans/plan-x.md").read_text()\n',
    "a-folder-in-parts": 'files = list((ROOT / "docs" / "en" / "development").glob("*.md"))\n',
    "a-report-in-halves": 'text = open("docs/" + "en/" + "testing/r.md").read()\n',
    "the-technical-document": (
        'text = open(os.path.join("docs", "pl", "technical", "t.md")).read()\n'
    ),
    "a-root-document": 'text = (ROOT / "CLAUDE.md").read_text()\n',
    "a-readme": 'text = (ROOT / "README.pl.md").read_text()\n',
    "the-devenv-readme": 'text = open("devenv/README.md").read()\n',
    "a-language-readme": 'text = (ROOT / "docs" / "en" / "README.md").read_text()\n',
}


@pytest.mark.parametrize("name", sorted(DOCUMENT_READS))
def test_drift_guard_leaves_a_read_of_a_markdown_document_alone(
    ci: Any, tmp_path: Path, name: str
) -> None:
    """A read of a Markdown document is no finding with the one-pattern list: the documents' test
    reads them all, and a change to any of them runs the tests."""
    base = tree_with(tmp_path, {"tests/test_made_up.py": DOCUMENT_READS[name]})
    assert drift_findings(base, patterns_of(ci)) == []
    page = tree_with(
        tmp_path / "page",
        {"frontend/src/made-up.test.ts": 'const t = readFileSync("docs/en/development/x.md");\n'},
    )
    assert drift_findings(page, patterns_of(ci)) == []


# A documents' test that only checks a linked picture EXISTS builds its paths from the links it
# finds at run time: no string constant names `docs/images`, so there is nothing for the guard to
# match, and it is not weakened for it.
LINK_CHECK = (
    "def check(root, source, link):\n"
    "    target = (source.parent / link).resolve()\n"
    '    assert target.is_file(), f"{source}: {link}"\n'
    "\n"
    "\n"
    'for document in ROOT.rglob("*.md"):\n'
    "    text = document.read_text(encoding='utf-8')\n"
    '    for match in re.finditer(r"!\\[[^]]*\\]\\(([^)]+)\\)", text):\n'
    "        check(ROOT, document, match.group(1))\n"
)


def test_drift_guard_leaves_a_picture_existence_check_built_from_links_alone(
    ci: Any, tmp_path: Path
) -> None:
    """The documents' test checks that a linked picture exists with a path built from the link,
    not a constant: no finding. A constant that names the pictures' folder, even only to test
    existence, still is one (the guard cannot tell a read from an `exists`)."""
    base = tree_with(tmp_path, {"tests/test_docs_made_up.py": LINK_CHECK})
    assert drift_findings(base, patterns_of(ci)) == []
    named = tree_with(
        tmp_path / "named",
        {"tests/test_docs_made_up.py": LINK_CHECK + 'PICTURES = "docs/images"\n'},
    )
    assert drift_findings(named, patterns_of(ci))


CLEAN = {
    "tests/test_a.py": (
        '"""See docs/en/development/plans/plan-x.md and README.md (a mention)."""\n'
        "# docs/en/testing/reports/x.md in a comment\n"
        'reason = "needs vendor/ (docs/en/development/plans/plan-0.1.md, A5)"\n'
        'guide = ROOT / "docs" / "en" / "specification" / "device-connections.md"\n'
        'log = ROOT / "CHANGELOG.md"\n'
        'license = (ROOT / "LICENSE").read_text()\n'
        '(repo / "README.md").write_text("a readme in a temporary repository")\n'
        'template = ROOT / "docs" / "pl" / "specification" / "device-template.yaml"\n'
    ),
    "frontend/src/page.test.ts": (
        "// docs/en/development/plans/plan-x.md is only named in a comment\n"
        'const t = readFileSync("docs/en/specification/x.md");\n'
    ),
    "frontend/e2e/page.ts": "/* docs/images/x.png in a block comment */\nconst a = 1;\n",
    "scripts/tool.py": 'print("see README.md for details")\n',
}


def test_drift_guard_leaves_mentions_and_documents_tests_read_alone(
    ci: Any, tmp_path: Path
) -> None:
    """A mention in a docstring, comment or sentence, a document tests do read (the user guide,
    the specification, the changelog, the licence) and a README written into a temporary
    repository are not findings."""
    base = tree_with(tmp_path, CLEAN)
    assert drift_findings(base, patterns_of(ci)) == []


def test_drift_guard_skips_its_own_file(ci: Any, tmp_path: Path) -> None:
    """This test file names such paths as examples, and the script holds the list as data: they
    are the only two files the guard leaves out."""
    for left_out in (SELF, SELECTOR):
        base = tree_with(tmp_path / left_out.replace("/", "-"), {left_out: READS["a-whole-path"]})
        assert drift_findings(base, patterns_of(ci)) == []
        assert drift_findings(base, patterns_of(ci), skip=())
