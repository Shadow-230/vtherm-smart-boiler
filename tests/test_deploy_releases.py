"""The test deployment's two checks of VT and SmartPI (W39, steps 6 and 7 of the design).

Part B of the tests of ``scripts/deploy_test.sh``; part A is ``tests/test_deploy.py``, whose
helpers and stand-ins this module uses (GitHub stood in by ``file://`` repositories, a stand-in
``git``, ``curl`` and ``ssh``; every run is of a copy of the script, never of the real one).

- Step 6, the bench holds the tests' release: ``vendor/custom_components/<name>`` is a link to
  exactly the folder the pin of ``.github/actions/test-env/action.yml`` names (P6, P8, N9).
- Step 7, the newest release is the owner's decision: one read of GitHub's ``releases/latest`` per
  component and the tag's commit by ``ls-remote``; a newer release (or a pin ahead of the newest)
  stops the deploy unless the owner's word ``--owner-declined <name>=<tag>`` names exactly that
  tag (P6, P7, N10, N11, N12).

Each refusal is asserted by ``_refused``: exit 6, exactly one line on standard error, the stand-in
``ssh`` never called, the instance's files and ``deployed.txt`` as they were, nothing left in
``.tmp/``.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from tests.test_deploy import (
    ACTION_PATH,
    COMPONENT_NAMES,
    FIXED_HASH,
    OLD_COMPOSE,
    ROOT,
    SMARTPI,
    VT,
    Deploy,
    Pin,
    _api,
    _deploy,
    _deploy_root,
    _dry,
    _git,
    _go,
    _kept,
    _record,
    _refused,
    _snapshot,
    _tmp_entries,
    action_text,
    no_run_reached_a_real_address,  # noqa: F401  (the module's autouse fixture, by name)
    release_json,
    with_modes,
)

MODES = ["dry", "deploy"]
HOURLY = "probably GitHub's hourly limit for reads without a login: wait"
OTHER_HASH = "fedcba9876543210fedcba9876543210fedcba98"


# --- Helpers -------------------------------------------------------------------------------------


def _run(d: Deploy, mode: str, *arguments: str, **kwargs: Any) -> subprocess.CompletedProcess[str]:
    return (_dry if mode == "dry" else _deploy)(d, *arguments, **kwargs)


def _declined(name: str, tag: str) -> list[str]:
    return ["--owner-declined", f"{name}={tag}"]


def _ls_remote_calls(d: Deploy) -> list[Any]:
    return [call for call in d.git_calls() if call.subcommand == "ls-remote"]


def _line(stdout: str, name: str) -> str:
    """The one printed line of a component."""
    found = [line for line in stdout.splitlines() if line.startswith(f"{name}: ")]
    assert len(found) == 1, stdout
    return found[0]


def _newer(d: Deploy, name: str, tag: str, *, annotated: bool = False) -> str:
    """A newer release upstream: a new commit, tagged ``tag`` (a light or an annotated tag), and
    GitHub's ``releases/latest`` naming it. Returns the new commit."""
    commit = d.upstream.commit(name, f"the release {tag}")
    d.upstream.tag(name, tag, commit=commit, annotated=annotated)
    d.answer(name, tag=tag)
    return commit


def _retag(d: Deploy, name: str, tag: str, *, annotated: bool) -> None:
    """The pin's own release under another form of tag (a light or an annotated one, with or
    without a leading ``v``), still at the pin's commit; the newest release names it."""
    d.upstream.delete_tag(name, d.pins[name].tag)
    d.upstream.tag(name, tag, annotated=annotated)
    d.answer(name, tag=tag)


def _assert_goes_on(
    d: Deploy,
    result: subprocess.CompletedProcess[str],
    mode: str,
    *,
    vt_newest: str,
    smartpi_newest: str,
) -> dict[str, str]:
    """The run went on: the record names the pins' versions as the release sent and the tags as
    GitHub names them as the newest seen — in the printed line and in ``deployed.txt`` alike."""
    assert result.returncode == 0, (result.stdout, result.stderr)
    record = _record(result.stdout)
    assert record["VT"] == d.pins[VT].version
    assert record["SMARTPI"] == d.pins[SMARTPI].version
    assert record["VT_NEWEST"] == vt_newest
    assert record["SMARTPI_NEWEST"] == smartpi_newest
    if mode == "deploy":
        kept = _kept(d.instance)
        assert {key: kept[key] for key in record} == record
    return record


def _own_vt_world(tmp_path: Path, **kwargs: Any) -> Deploy:
    """A root as ``--own-vt`` needs it: no ``vendor/``, VT and SmartPI in the instance."""
    d = _deploy_root(tmp_path, vendor=False, **kwargs)
    for name in COMPONENT_NAMES:
        own = d.instance / "config/custom_components" / name
        own.mkdir(parents=True)
        (own / "manifest.json").write_text("{}", encoding="utf-8")
    (d.instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    return d


def _set_link(d: Deploy, name: str, target: str) -> None:
    """Make ``vendor/custom_components/<name>`` a link with this target, the target a folder."""
    link = d.root / "vendor/custom_components" / name
    link.unlink(missing_ok=True)
    if link.is_dir():
        link.rmdir()
    link.symlink_to(target)
    (link.parent / target).mkdir(parents=True, exist_ok=True)
    assert link.resolve().is_dir()


def _action_for(d: Deploy, name: str, main: Pin | None, extra: str = "") -> str:
    """The tests' ``action.yml`` with ``main`` as ``name``'s one line (none: no line) and the
    other component's well-formed; ``extra`` lines at the end."""
    vt, smartpi = d.pins[VT], d.pins[SMARTPI]
    if name == VT:
        return action_text(main, smartpi, extra=extra)
    return action_text(vt, main, extra=extra)


# --- P6: the links equal the pins and the newest equals them -------------------------------------


@pytest.mark.parametrize("mode", MODES)
def test_links_equal_the_pins_and_the_newest_equals_them(tmp_path: Path, mode: str) -> None:
    """P6: VT's tag is annotated (``v``-prefixed), SmartPI's light: goes on; ``VT``, ``SMARTPI``
    the pins' versions, ``*_NEWEST`` the tags as GitHub names them, the line saying "the newest"."""
    d = _deploy_root(tmp_path)
    vt, smartpi = d.pins[VT], d.pins[SMARTPI]
    assert vt.annotated
    assert not smartpi.annotated
    assert vt.tag.startswith("v")
    assert not smartpi.tag.startswith("v")
    peeled = d.upstream.tag_commit(VT, vt.tag)
    assert peeled == vt.commit
    result = _run(d, mode)
    record = _assert_goes_on(d, result, mode, vt_newest=vt.tag, smartpi_newest=smartpi.tag)
    assert (record["VT"], record["SMARTPI"]) == ("12.1.1", "1.1.3")
    assert record["VT_NEWEST"] == "v12.1.1"  # a leading v is kept
    for pin in (vt, smartpi):
        line = _line(result.stdout, pin.name)
        pinned = f"{pin.name}: {pin.version}, the tests' pin (commit {pin.commit})"
        assert line == f"{pinned}, is the newest release."
    assert result.stderr == ""
    assert _tmp_entries(d) == []


FORMS = {
    "light_with_v": ("v", False),
    "light_without_v": ("", False),
    "annotated_with_v": ("v", True),
    "annotated_without_v": ("", True),
}


@pytest.mark.parametrize(("form", "mode"), with_modes(FORMS))
def test_a_light_or_annotated_tag_with_or_without_a_v_is_the_pins_own(
    tmp_path: Path, form: str, mode: str
) -> None:
    """P6: whichever the form of the release's tag, its commit (an annotated tag's own commit,
    never the tag object's) is the pin's: goes on, and the tag is kept as GitHub names it."""
    d = _deploy_root(tmp_path)
    prefix, annotated = FORMS[form]
    tags = {}
    for name in COMPONENT_NAMES:
        tags[name] = f"{prefix}{d.pins[name].version}"
        _retag(d, name, tags[name], annotated=annotated)
    result = _run(d, mode)
    _assert_goes_on(d, result, mode, vt_newest=tags[VT], smartpi_newest=tags[SMARTPI])
    assert _line(result.stdout, VT).endswith("is the newest release.")
    assert _line(result.stdout, SMARTPI).endswith("is the newest release.")


@pytest.mark.parametrize("mode", MODES)
def test_the_two_components_may_use_different_forms_of_tag(tmp_path: Path, mode: str) -> None:
    d = _deploy_root(tmp_path)
    _retag(d, VT, d.pins[VT].version, annotated=False)  # VT: light, no v
    _retag(d, SMARTPI, f"v{d.pins[SMARTPI].version}", annotated=True)  # SmartPI: annotated, v
    result = _run(d, mode)
    _assert_goes_on(
        d,
        result,
        mode,
        vt_newest=d.pins[VT].version,
        smartpi_newest=f"v{d.pins[SMARTPI].version}",
    )


@pytest.mark.parametrize("mode", MODES)
def test_each_answer_is_read_once_per_component_and_vts_comes_first(
    tmp_path: Path, mode: str
) -> None:
    """P6: two ``curl`` calls (VT's address first), one tag's commit asked of each upstream, one
    clone; and even a dry run asks GitHub (the stand-ins) while it connects to no host."""
    d = _deploy_root(tmp_path)
    assert _run(d, mode).returncode == 0
    assert [call.subcommand for call in d.git_calls()].count("clone") == 1
    if mode == "dry":
        assert d.ssh_calls() == []
    assert [call.last for call in d.curl_calls()] == [
        _api(VT, d.pins[VT].owner),
        _api(SMARTPI, d.pins[SMARTPI].owner),
    ]
    asked = _ls_remote_calls(d)
    assert len(asked) == 2
    for call, name in zip(asked, COMPONENT_NAMES, strict=True):
        pin = d.pins[name]
        assert f"{d.upstream.address}/{pin.owner}/{pin.name}" in call.args
        assert f"refs/tags/{pin.tag}" in call.args
        assert f"refs/tags/{pin.tag}^{{}}" in call.args
        assert call.args[2 * len(call.settings)].startswith("--git-dir=")


@pytest.mark.parametrize(("which", "mode"), with_modes([VT, SMARTPI]))
def test_a_ref_elsewhere_that_ends_in_the_tags_ref_is_not_the_tag(
    tmp_path: Path, which: str, mode: str
) -> None:
    """P6: ``git ls-remote`` matches its pattern against the end of a ref, so refs that merely end
    in ``refs/tags/<tag>`` come back too — pointing at another commit here; they do not count."""
    d = _deploy_root(tmp_path)
    pin = d.pins[which]
    other = d.upstream.commit(which, "a commit the decoys point at")
    git_dir = f"--git-dir={d.upstream.git_dir(which)}"
    _git(git_dir, "update-ref", f"refs/heads/decoy/refs/tags/{pin.tag}", other)
    _git(git_dir, "update-ref", f"refs/remotes/origin/refs/tags/{pin.tag}", other)
    _git(git_dir, "update-ref", f"refs/tags/decoy/refs/tags/{pin.tag}", other)
    listed = _git("ls-remote", str(d.upstream.git_dir(which)), f"refs/tags/{pin.tag}")
    assert len(listed.splitlines()) >= 4  # the decoys do match git's own pattern
    result = _run(d, mode)
    newest = {name: d.pins[name].tag for name in COMPONENT_NAMES}
    _assert_goes_on(d, result, mode, vt_newest=newest[VT], smartpi_newest=newest[SMARTPI])


@pytest.mark.parametrize("mode", MODES)
def test_lines_of_ls_remote_that_do_not_count_are_ignored(tmp_path: Path, mode: str) -> None:
    """The counted lines are exactly ``refs/tags/<tag>`` and ``refs/tags/<tag>^{}`` with a full
    lower-case hash: others (another ref, another tag, a longer name, a short hash) count for
    nothing, and the peeled commit goes before the tag object's."""
    d = _deploy_root(tmp_path)
    pin = d.pins[VT]
    tag = pin.tag
    d.ls_remote(
        VT,
        f"{OTHER_HASH}\trefs/heads/x/refs/tags/{tag}\n"
        f"{OTHER_HASH}\trefs/tags/{tag}.1\n"
        f"{OTHER_HASH}\trefs/tags/x{tag}\n"
        f"abc123\trefs/tags/{tag}\n"
        f"{FIXED_HASH}\trefs/tags/{tag}\n"  # the tag object (annotated): not the commit
        f"{pin.commit}\trefs/tags/{tag}^{{}}\n"
        f"{OTHER_HASH}\trefs/heads/x/refs/tags/{tag}^{{}}\n",
    )
    result = _run(d, mode)
    _assert_goes_on(d, result, mode, vt_newest=tag, smartpi_newest=d.pins[SMARTPI].tag)


@pytest.mark.parametrize(
    ("order", "mode"), with_modes(["peeled_first", "peeled_last", "peeled_only", "twice"])
)
def test_the_peeled_commit_counts_whatever_the_order_of_the_lines(
    tmp_path: Path, order: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    pin = d.pins[VT]
    plain = f"{FIXED_HASH}\trefs/tags/{pin.tag}\n"
    peeled = f"{pin.commit}\trefs/tags/{pin.tag}^{{}}\n"
    same = f"{pin.commit}\trefs/tags/{pin.tag}\n"
    lines = {
        "peeled_first": peeled + plain,
        "peeled_last": plain + peeled,
        "peeled_only": peeled,
        "twice": same + same,  # the same commit twice is still one commit
    }[order]
    d.ls_remote(VT, lines)
    result = _run(d, mode)
    _assert_goes_on(d, result, mode, vt_newest=pin.tag, smartpi_newest=d.pins[SMARTPI].tag)


def test_own_vt_compares_nothing_and_reads_nothing(tmp_path: Path) -> None:
    """P6: with ``--own-vt``, in the dry run and the deploy: ``curl`` never called, no tag asked
    (the clone is), the four fields ``own``, the one line, the same record in both and in
    ``deployed.txt``. Neither the answers nor the pins nor the links are looked at."""
    d = _own_vt_world(tmp_path, action=action_text(None, None))  # not even a pin in the commit
    for name in COMPONENT_NAMES:
        d.forget_answer(name)  # a call to curl would leave the mark
    dry = _dry(d, "--own-vt")
    real = _go(d, "--own-vt")
    for result in (dry, real):
        assert result.returncode == 0, (result.stdout, result.stderr)
        assert "VT and SmartPI: the instance's own (--own-vt)." in result.stdout.splitlines()
        assert f"{VT}:" not in result.stdout
        assert f"{SMARTPI}:" not in result.stdout
    assert d.curl_calls() == []
    assert _ls_remote_calls(d) == []
    assert any(call.subcommand == "clone" for call in d.git_calls())
    expected = {
        "SOURCE": "github",
        "BRANCH": "qas",
        "COMMIT": d.project.head(),
        "TREE": d.project.tree(),
        "VT": "own",
        "SMARTPI": "own",
        "VT_NEWEST": "own",
        "SMARTPI_NEWEST": "own",
    }
    assert _record(dry.stdout) == _record(real.stdout) == expected
    kept = _kept(d.instance)
    assert {key: kept[key] for key in expected} == expected


@pytest.mark.parametrize("mode", MODES)
def test_an_owner_branch_with_own_vt_reads_nothing_of_vt_or_smartpi(
    tmp_path: Path, mode: str
) -> None:
    """L75: the branch's commit is sent, VT and SmartPI stay the instance's own: the four fields
    ``own``, ``curl`` never called, the record naming the branch."""
    d = _own_vt_world(tmp_path)
    branch = "claude/topic"
    d.project.branch(branch)
    on_branch = d.project.commit(files={"custom_components/x.txt": "x\n"}, branch=branch)
    for name in COMPONENT_NAMES:
        d.forget_answer(name)  # a call of curl would leave the mark
    result = (_dry if mode == "dry" else _go)(d, "--owner-branch", branch, "--own-vt")
    assert result.returncode == 0, result.stderr
    assert d.curl_calls() == []
    record = _record(result.stdout)
    assert (record["BRANCH"], record["COMMIT"]) == (branch, on_branch)
    assert (record["VT"], record["SMARTPI"]) == ("own", "own")
    assert (record["VT_NEWEST"], record["SMARTPI_NEWEST"]) == ("own", "own")
    if mode == "deploy":
        kept = _kept(d.instance)
        assert (kept["BRANCH"], kept["VT"], kept["SMARTPI"]) == (branch, "own", "own")


@pytest.mark.parametrize("mode", MODES)
def test_own_vt_does_not_mind_a_newer_release_or_a_wrong_answer(tmp_path: Path, mode: str) -> None:
    d = _own_vt_world(tmp_path)
    _newer(d, VT, "v13.0.0")
    d.answer(SMARTPI, body="not json", status="500")
    result = (_dry if mode == "dry" else _go)(d, "--own-vt")
    assert result.returncode == 0, result.stderr
    assert d.curl_calls() == []
    assert _record(result.stdout)["VT_NEWEST"] == "own"


# --- P7: a newer release, the owner's word names it ----------------------------------------------

NEWER_TAGS = {
    "light_with_v": ("v13.0.0", False),
    "annotated_with_v": ("v13.0.0", True),
    "light_without_v": ("13.0.0", False),
    "annotated_without_v": ("13.0.0", True),
    "a_pre_release_looking_tag": ("v13.0.0-rc.1", False),
}


@pytest.mark.parametrize(("form", "mode"), with_modes(NEWER_TAGS))
@pytest.mark.parametrize("which", [VT, SMARTPI, "both"])
def test_a_newer_release_the_owner_names_goes_on_and_the_record_says_what_was_sent(
    tmp_path: Path, which: str, form: str, mode: str
) -> None:
    """P7: a newer VT, a newer SmartPI or both, with ``--owner-declined`` naming each newest tag:
    goes on; the record shows the release deployed (the pin's) and the newest seen (the tag)."""
    d = _deploy_root(tmp_path)
    tag, annotated = NEWER_TAGS[form]
    newest = {name: d.pins[name].tag for name in COMPONENT_NAMES}
    arguments: list[str] = []
    for name in COMPONENT_NAMES if which == "both" else (which,):
        _newer(d, name, tag if name == VT else tag.replace("13", "2"), annotated=annotated)
        newest[name] = tag if name == VT else tag.replace("13", "2")
        arguments += _declined(name, newest[name])
    result = _run(d, mode, *arguments)
    _assert_goes_on(d, result, mode, vt_newest=newest[VT], smartpi_newest=newest[SMARTPI])
    for name in COMPONENT_NAMES:
        pin = d.pins[name]
        line = _line(result.stdout, name)
        if newest[name] == pin.tag:
            assert line.endswith("is the newest release.")
        else:
            assert line == (
                f"{name}: {pin.version}, the tests' pin (commit {pin.commit}); the newest release "
                f"is {newest[name]}, left out on the owner's word (--owner-declined)."
            )
    assert _tmp_entries(d) == []


@pytest.mark.parametrize("mode", MODES)
def test_the_owners_word_on_a_newer_release_goes_with_an_owner_branch_as_without(
    tmp_path: Path, mode: str
) -> None:
    """L75: a branch the owner names and a newer VT release: refused, naming the release, without
    ``--owner-declined``; with it, goes on, the record naming the branch and its commit. The word
    for the branch is not the word for a release."""
    d = _deploy_root(tmp_path)
    branch = "claude/topic"
    d.project.branch(branch)
    on_branch = d.project.commit(files={"custom_components/x.txt": "x\n"}, branch=branch)
    _newer(d, VT, "v13.0.0")
    _refused(
        d,
        "--owner-branch",
        branch,
        mode=mode,
        contains=(VT, "a newer release", "v13.0.0", f"--owner-declined {VT}=v13.0.0"),
    )
    result = _run(d, mode, "--owner-branch", branch, *_declined(VT, "v13.0.0"))
    assert result.returncode == 0, result.stderr
    record = _record(result.stdout)
    assert (record["BRANCH"], record["COMMIT"]) == (branch, on_branch)
    assert record["VT_NEWEST"] == "v13.0.0"
    assert record["VT"] == d.pins[VT].version
    if mode == "deploy":
        assert _kept(d.instance)["BRANCH"] == branch


@pytest.mark.parametrize("mode", MODES)
def test_the_newer_tags_commit_is_not_the_pins_and_the_pins_files_are_what_goes(
    tmp_path: Path, mode: str
) -> None:
    """P7: what is deployed is ``vendor/``'s release (the pin's), whatever the newest is."""
    d = _deploy_root(tmp_path)
    _newer(d, VT, "v13.0.0")
    result = _run(d, mode, *_declined(VT, "v13.0.0"))
    assert result.returncode == 0, result.stderr
    if mode == "deploy":
        manifest = d.instance / "custom_components" / VT / "manifest.json"
        assert manifest.read_text(encoding="utf-8") == '{"version": "vendored"}'


@pytest.mark.parametrize("mode", MODES)
def test_a_word_for_each_component_may_come_in_either_order_and_place(
    tmp_path: Path, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    _newer(d, VT, "v13.0.0")
    _newer(d, SMARTPI, "v2.0.0")
    arguments = [
        *_declined(SMARTPI, "v2.0.0"),
        "--config",
        "configuration",
        *_declined(VT, "v13.0.0"),
    ]
    result = _run(d, mode, *arguments)
    _assert_goes_on(d, result, mode, vt_newest="v13.0.0", smartpi_newest="v2.0.0")


@pytest.mark.parametrize("mode", MODES)
def test_exactly_one_release_is_let_through_vt_declined_smartpi_not(
    tmp_path: Path, mode: str
) -> None:
    """P7: a newer VT declined and a newer SmartPI not declined: stops on SmartPI."""
    d = _deploy_root(tmp_path)
    _newer(d, VT, "v13.0.0")
    _newer(d, SMARTPI, "v2.0.0")
    _refused(
        d,
        *_declined(VT, "v13.0.0"),
        mode=mode,
        contains=(SMARTPI, "a newer release", "v2.0.0", "the owner decides"),
    )
    assert [call.last for call in d.curl_calls()] == [
        _api(VT, d.pins[VT].owner),
        _api(SMARTPI, d.pins[SMARTPI].owner),
    ]


@pytest.mark.parametrize("mode", MODES)
def test_a_word_for_smartpi_does_not_let_a_newer_vt_through(tmp_path: Path, mode: str) -> None:
    d = _deploy_root(tmp_path)
    _newer(d, VT, "v13.0.0")
    _newer(d, SMARTPI, "v2.0.0")
    result = _refused(
        d,
        *_declined(SMARTPI, "v2.0.0"),
        mode=mode,
        contains=(VT, "a newer release", "v13.0.0", f"--owner-declined {VT}=v13.0.0"),
    )
    assert SMARTPI not in result.stderr  # the line names VT's cause only
    assert len(d.curl_calls()) == 1  # VT stopped it: SmartPI's was not read


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("which", [VT, SMARTPI])
def test_a_still_newer_release_stops_again_a_word_for_an_earlier_one(
    tmp_path: Path, which: str, mode: str
) -> None:
    """P7: the word named ``v13.0.0``, the newest then; now ``v13.1.0`` is out: stops again, the
    word is not for the newest."""
    d = _deploy_root(tmp_path)
    _newer(d, which, "v13.0.0")
    _newer(d, which, "v13.1.0")  # the answer now names this one
    _refused(
        d,
        *_declined(which, "v13.0.0"),
        mode=mode,
        contains=("--owner-declined", which, "is not the newest release", "v13.1.0"),
    )
    result = _run(d, mode, *_declined(which, "v13.1.0"))
    assert result.returncode == 0, result.stderr  # a word for the newest lets it go on


@pytest.mark.parametrize("mode", MODES)
def test_a_pin_ahead_of_the_newest_release_goes_on_only_on_the_owners_word(
    tmp_path: Path, mode: str
) -> None:
    """The word lets through also the "older" case: the newest release withdrawn."""
    d = _deploy_root(tmp_path)
    older = d.upstream.commit(VT, "an older state")
    d.upstream.tag(VT, "v12.0.0", commit=older)
    d.answer(VT, tag="v12.0.0")
    result = _run(d, mode, *_declined(VT, "v12.0.0"))
    _assert_goes_on(d, result, mode, vt_newest="v12.0.0", smartpi_newest=d.pins[SMARTPI].tag)


@pytest.mark.parametrize("mode", MODES)
def test_the_same_version_at_another_commit_goes_on_only_on_the_owners_word(
    tmp_path: Path, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    pin = d.pins[VT]
    other = d.upstream.commit(VT, "the tag moved here")
    d.upstream.tag(VT, pin.tag, commit=other, force=True)
    result = _run(d, mode, *_declined(VT, pin.tag))
    _assert_goes_on(d, result, mode, vt_newest=pin.tag, smartpi_newest=d.pins[SMARTPI].tag)


# --- P8: the drift guard on the real action.yml --------------------------------------------------

REAL_ACTION = ROOT / ".github/actions/test-env/action.yml"


def _ci_select() -> Any:
    name = "vtherm_smart_boiler_ci_select_script"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts/ci_select.py")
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


def _real_pins(text: str) -> dict[str, tuple[str, str]]:
    """Per component: the owner of the ``fetch`` line and the folder of the ``ln -s`` line."""
    joined = text.replace("\\\n", " ")
    owners = {
        name: owner
        for owner, name in re.findall(r"^\s*fetch\s+([^/\s]+)/(\S+)\s+[0-9a-f]{40}\s", joined, re.M)
    }
    folders = {
        name: folder
        for folder, name in re.findall(
            r"^\s*ln -s \.\./([^/\s]+)/custom_components/(\S+)\s+\S+\s*$", joined, re.M
        )
    }
    return {name: (owners[name], folders[name]) for name in COMPONENT_NAMES}


@pytest.mark.parametrize("mode", MODES)
def test_the_deploys_pins_are_the_ci_selectors_commits_and_the_actions_folders(
    tmp_path: Path, mode: str
) -> None:
    """P8: on the real ``action.yml`` of this checkout, what the deploy reads as the pins — the
    version and the commit its printed line names — is what ``scripts/ci_select.py`` reads as the
    commits (``_action_pins``) and what the file's own ``ln -s`` lines name as the folders. The
    links of the bench are made from those lines, so the deploy's check of them passes only where
    its folder is exactly that."""
    text = REAL_ACTION.read_text(encoding="utf-8")
    commits = _ci_select()._action_pins(text)
    real = _real_pins(text)
    d = _deploy_root(tmp_path, action=text)
    assert d.project.read(ACTION_PATH).decode() == text
    expected_versions: dict[str, str] = {}
    for name in COMPONENT_NAMES:
        owner, folder = real[name]
        commit = commits[name]
        assert commit
        assert re.fullmatch(r"[0-9a-f]{40}", commit)
        assert folder.startswith(f"{name}-")
        version = folder.removeprefix(f"{name}-")
        expected_versions[name] = version
        _set_link(d, name, f"../{folder}/custom_components/{name}")
        tag = f"v{version}"
        d.answer(name, tag=tag, owner=owner, repo=name)
        # The stand-in upstream cannot hold the real commit: the stand-in git answers for it.
        d.ls_remote(name, f"{commit}\trefs/tags/{tag}\n")
    result = _run(d, mode)
    assert result.returncode == 0, (result.stdout, result.stderr)
    for name in COMPONENT_NAMES:
        line = _line(result.stdout, name)
        assert line.startswith(
            f"{name}: {expected_versions[name]}, the tests' pin (commit {commits[name]})"
        )
        assert line.endswith("is the newest release.")
    record = _record(result.stdout)
    assert record["VT"] == expected_versions[VT]
    assert record["SMARTPI"] == expected_versions[SMARTPI]
    assert record["VT_NEWEST"] == f"v{expected_versions[VT]}"
    assert record["SMARTPI_NEWEST"] == f"v{expected_versions[SMARTPI]}"
    for call in d.curl_calls():  # the owners of the real fetch lines are the ones asked
        assert call.last in {_api(n, real[n][0]) for n in COMPONENT_NAMES}


def test_the_real_action_has_one_pin_line_and_one_link_line_per_component() -> None:
    """What P8 relies on: the real file's shape (a drift in it fails here, not in P8's middle)."""
    text = REAL_ACTION.read_text(encoding="utf-8")
    joined = text.replace("\\\n", " ")
    for name in COMPONENT_NAMES:
        assert len(re.findall(rf"^\s*fetch\s+\S+/{name}\s", joined, re.M)) == 1, name
        assert len(re.findall(rf"^\s*ln -s \.\./\S+/custom_components/{name}\s", joined, re.M)) == 1
    assert _ci_select()._action_pins(text).keys() == set(COMPONENT_NAMES)
    assert all(_ci_select()._action_pins(text).values())


# --- N9: the pins and the links ------------------------------------------------------------------

PinBuilder = Callable[[Pin], tuple[Pin | None, str]]


def _custom(line: str) -> PinBuilder:
    """No well-formed line for the component, and this one at the end of the script."""
    return lambda pin: (None, line)


def _with_commit(commit: str) -> PinBuilder:
    return lambda pin: (replace(pin, commit=commit), "")


def _with_folder(folder: Callable[[Pin], str]) -> PinBuilder:
    """The line's folder word replaced: whatever ``folder`` makes of the pin."""
    return lambda pin: (
        None,
        f"fetch {pin.owner}/{pin.name} {pin.commit} {folder(pin)}",
    )


def _with_owner(owner: str) -> PinBuilder:
    return lambda pin: (replace(pin, owner=owner), "")


NOT_IN_THE_FORM = ("not in the form",)
MORE_THAN_ONE = ("more than one pin",)
PIN_CASES: dict[str, tuple[PinBuilder, tuple[str, ...]]] = {
    # missing, doubled
    "missing": (lambda pin: (None, ""), ("no pin",)),
    "doubled_the_same_line": (lambda pin: (pin, pin.line()), MORE_THAN_ONE),
    "doubled_the_same_line_split": (lambda pin: (pin, pin.line(split=True)), MORE_THAN_ONE),
    "doubled_at_another_commit": (
        lambda pin: (pin, replace(pin, commit=OTHER_HASH).line()),
        MORE_THAN_ONE,
    ),
    "doubled_at_another_version": (
        lambda pin: (pin, replace(pin, version="9.9.9").line()),
        MORE_THAN_ONE,
    ),
    "doubled_by_the_folder_only": (
        lambda pin: (pin, f"fetch somebody/something {pin.commit} {pin.name}-9.9.9"),
        MORE_THAN_ONE,
    ),
    "doubled_by_the_repository_only": (
        lambda pin: (pin, f"fetch somebody/{pin.name} {pin.commit} something-9.9.9"),
        MORE_THAN_ONE,
    ),
    "doubled_with_a_bare_name": (
        lambda pin: (pin, f"fetch {pin.name} {pin.commit} {pin.folder}"),
        MORE_THAN_ONE,
    ),
    # a commit that is not a full lower-case hash
    "short_commit": (_with_commit("0123456"), NOT_IN_THE_FORM),
    "commit_of_39_digits": (_with_commit(FIXED_HASH[:39]), NOT_IN_THE_FORM),
    "commit_of_41_digits": (_with_commit(FIXED_HASH + "0"), NOT_IN_THE_FORM),
    "commit_of_64_digits": (_with_commit(FIXED_HASH + FIXED_HASH[:24]), NOT_IN_THE_FORM),
    "commit_in_capitals": (_with_commit(FIXED_HASH.upper()), NOT_IN_THE_FORM),
    "commit_not_hex": (_with_commit("g" * 40), NOT_IN_THE_FORM),
    "commit_a_branch_name": (_with_commit("main"), NOT_IN_THE_FORM),
    "commit_a_tag_name": (_with_commit("v12.1.1"), NOT_IN_THE_FORM),
    # a folder that is not <name>-<version>
    "folder_without_a_version": (_with_folder(lambda p: f"{p.name}-"), NOT_IN_THE_FORM),
    "folder_the_bare_name": (_with_folder(lambda p: p.name), NOT_IN_THE_FORM),
    "folder_version_with_a_letter_first": (
        _with_folder(lambda p: f"{p.name}-v1.2"),
        NOT_IN_THE_FORM,
    ),
    "folder_version_a_dash_first": (_with_folder(lambda p: f"{p.name}--1"), NOT_IN_THE_FORM),
    "folder_version_with_a_slash": (_with_folder(lambda p: f"{p.name}-1/2"), NOT_IN_THE_FORM),
    "folder_version_with_a_backslash": (_with_folder(lambda p: f"{p.name}-1\\2"), NOT_IN_THE_FORM),
    "folder_version_with_a_colon": (_with_folder(lambda p: f"{p.name}-1:2"), NOT_IN_THE_FORM),
    "folder_version_with_an_at": (_with_folder(lambda p: f"{p.name}-1@2"), NOT_IN_THE_FORM),
    "folder_version_with_a_percent": (_with_folder(lambda p: f"{p.name}-1%2"), NOT_IN_THE_FORM),
    "folder_with_another_prefix": (_with_folder(lambda p: f"x{p.name}-1.2"), NOT_IN_THE_FORM),
    # a version that carries a quote or a $
    "version_with_a_single_quote": (_with_folder(lambda p: f"{p.name}-1.2'3"), NOT_IN_THE_FORM),
    "version_with_a_double_quote": (_with_folder(lambda p: f'{p.name}-1.2"3'), NOT_IN_THE_FORM),
    "version_with_a_dollar": (_with_folder(lambda p: f"{p.name}-1.2$3"), NOT_IN_THE_FORM),
    "version_with_a_dollar_brace": (
        _with_folder(lambda p: f"{p.name}-1.2${{HOME}}"),
        NOT_IN_THE_FORM,
    ),
    "version_with_a_command_substitution": (
        _with_folder(lambda p: f"{p.name}-1.2$(touch{{inj}})"),
        NOT_IN_THE_FORM,
    ),
    "version_with_a_semicolon": (
        _with_folder(lambda p: f"{p.name}-1.2;touch{{inj}}"),
        NOT_IN_THE_FORM,
    ),
    "version_with_a_backtick": (
        _with_folder(lambda p: f"{p.name}-1.2`touch{{inj}}`"),
        NOT_IN_THE_FORM,
    ),
    "version_with_an_ampersand": (
        _with_folder(lambda p: f"{p.name}-1.2&&touch{{inj}}"),
        NOT_IN_THE_FORM,
    ),
    "version_with_a_glob": (_with_folder(lambda p: f"{p.name}-1.*"), NOT_IN_THE_FORM),
    # the rest of the line
    "a_word_after_the_folder": (
        lambda pin: (None, f"fetch {pin.owner}/{pin.name} {pin.commit} {pin.folder} extra"),
        NOT_IN_THE_FORM,
    ),
    "no_folder_at_all": (
        lambda pin: (None, f"fetch {pin.owner}/{pin.name} {pin.commit}"),
        NOT_IN_THE_FORM,
    ),
    "no_commit_either": (
        lambda pin: (None, f"fetch {pin.owner}/{pin.name}"),
        NOT_IN_THE_FORM,
    ),
    # a repository that is not the component's
    "repository_with_a_suffix": (
        lambda pin: (None, f"fetch {pin.owner}/{pin.name}-fork {pin.commit} {pin.folder}"),
        NOT_IN_THE_FORM,
    ),
    "repository_with_a_prefix": (
        lambda pin: (None, f"fetch {pin.owner}/old-{pin.name} {pin.commit} {pin.folder}"),
        NOT_IN_THE_FORM,
    ),
    "repository_another_name": (
        lambda pin: (None, f"fetch {pin.owner}/something {pin.commit} {pin.folder}"),
        NOT_IN_THE_FORM,
    ),
    "repository_with_a_dot_git": (
        lambda pin: (None, f"fetch {pin.owner}/{pin.name}.git {pin.commit} {pin.folder}"),
        NOT_IN_THE_FORM,
    ),
    "repository_without_an_owner": (
        lambda pin: (None, f"fetch {pin.name} {pin.commit} {pin.folder}"),
        NOT_IN_THE_FORM,
    ),
    # an owner that goes into two addresses
    "owner_a_dot": (_with_owner("."), NOT_IN_THE_FORM),
    "owner_two_dots": (_with_owner(".."), NOT_IN_THE_FORM),
    "owner_with_a_slash": (_with_owner("a/b"), NOT_IN_THE_FORM),
    "owner_a_path_up": (_with_owner("../x"), NOT_IN_THE_FORM),
    "owner_empty": (
        lambda pin: (None, f"fetch /{pin.name} {pin.commit} {pin.folder}"),
        NOT_IN_THE_FORM,
    ),
    "owner_with_a_colon": (_with_owner("host:8080"), NOT_IN_THE_FORM),
    "owner_with_an_at": (_with_owner("user@host"), NOT_IN_THE_FORM),
    "owner_with_a_dollar": (_with_owner("own$er"), NOT_IN_THE_FORM),
    "owner_with_a_quote": (_with_owner("own'er"), NOT_IN_THE_FORM),
    "owner_with_a_question_mark": (_with_owner("own?er"), NOT_IN_THE_FORM),
    "owner_with_a_hash": (_with_owner("own#er"), NOT_IN_THE_FORM),
    "owner_with_a_percent": (_with_owner("own%2fer"), NOT_IN_THE_FORM),
}


def _other(d: Deploy, name: str) -> Pin:
    return d.pins[SMARTPI if name == VT else VT]


@pytest.mark.parametrize(("case", "mode"), with_modes(PIN_CASES))
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_pin_that_is_missing_doubled_or_malformed_is_refused(
    tmp_path: Path, name: str, case: str, mode: str
) -> None:
    """N9: the component's pin line missing, doubled (even the same line), with a short commit, a
    folder without a version, a repository not the component's, an owner ``.``, ``..`` or with a
    ``/``, a version carrying a quote or ``$``: refused naming the component and the cause, before
    anything is read of GitHub's releases and with no word of the line run."""
    d = _deploy_root(tmp_path)
    build, words = PIN_CASES[case]
    injected = tmp_path / "INJECTED"
    main, extra = build(d.pins[name])
    extra = extra.replace("{inj}", f" {injected}")
    d.set_action(_action_for(d, name, main, extra))
    _refused(d, mode=mode, contains=(name, *words))
    assert d.curl_calls() == []  # no answer of GitHub's was asked
    assert _ls_remote_calls(d) == []
    assert not list(tmp_path.rglob("INJECTED"))


# What the link may be, spelled another way, is not the pin's folder as CI makes it.
LINK_TARGETS: dict[str, Callable[[Deploy, Pin], str]] = {
    "another_release": lambda d, p: f"../{p.name}-9.9.9/custom_components/{p.name}",
    "the_same_name_and_one_digit_more": lambda d, p: f"../{p.folder}0/custom_components/{p.name}",
    "the_other_components_folder": lambda d, p: (
        f"../{_other(d, p.name).folder}/custom_components/{_other(d, p.name).name}"
    ),
    "absolute": lambda d, p: str(d.root / "vendor" / p.folder / "custom_components" / p.name),
    "a_trailing_slash": lambda d, p: f"../{p.folder}/custom_components/{p.name}/",
    "a_double_slash": lambda d, p: f"../{p.folder}//custom_components/{p.name}",
    "a_dot_segment": lambda d, p: f"../{p.folder}/./custom_components/{p.name}",
    "a_dot_dot_segment": lambda d, p: f"../{p.folder}/../{p.folder}/custom_components/{p.name}",
    "starting_with_a_dot": lambda d, p: f"./../{p.folder}/custom_components/{p.name}",
    "from_vendors_own_folder": lambda d, p: f"../../vendor/{p.folder}/custom_components/{p.name}",
    "to_the_folder_only": lambda d, p: f"../{p.folder}",
    "to_the_folder_and_custom_components": lambda d, p: f"../{p.folder}/custom_components",
}


def _spoil_link(d: Deploy, name: str, case: str) -> None:
    pin = d.pins[name]
    if case == "a_real_folder_not_a_link":
        link = d.root / "vendor/custom_components" / name
        link.unlink()
        link.mkdir()
        (link / "manifest.json").write_text("{}", encoding="utf-8")
        return
    _set_link(d, name, LINK_TARGETS[case](d, pin))


@pytest.mark.parametrize(("case", "mode"), with_modes([*LINK_TARGETS, "a_real_folder_not_a_link"]))
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_link_that_is_not_the_pins_folder_as_ci_makes_it_is_refused(
    tmp_path: Path, name: str, case: str, mode: str
) -> None:
    """N9: a link to another release's folder, an absolute or otherwise spelled link, the other
    component's folder, a real folder instead of a link: refused, naming the link; GitHub is not
    asked about releases."""
    d = _deploy_root(tmp_path)
    _spoil_link(d, name, case)
    _refused(
        d, mode=mode, contains=(f"vendor/custom_components/{name}", "is not the tests' release")
    )
    assert d.curl_calls() == []
    assert _ls_remote_calls(d) == []


@pytest.mark.parametrize("mode", MODES)
def test_the_two_pins_swapped_are_refused(tmp_path: Path, mode: str) -> None:
    """N9: VT's line naming SmartPI's folder (and the other way round)."""
    d = _deploy_root(tmp_path)
    vt, smartpi = d.pins[VT], d.pins[SMARTPI]
    swapped = (
        f"fetch {vt.owner}/{vt.name} {vt.commit} {smartpi.folder}\n"
        f"fetch {smartpi.owner}/{smartpi.name} {smartpi.commit} {vt.folder}\n"
    )
    d.set_action(action_text(None, None, extra=swapped))
    result = _refused(d, mode=mode, contains=(VT,))
    assert "not in the form" in result.stderr or "more than one pin" in result.stderr
    assert d.curl_calls() == []


@pytest.mark.parametrize("mode", MODES)
def test_vts_line_naming_smartpis_folder_is_refused(tmp_path: Path, mode: str) -> None:
    d = _deploy_root(tmp_path)
    vt, smartpi = d.pins[VT], d.pins[SMARTPI]
    d.set_action(
        action_text(None, smartpi, extra=f"fetch {vt.owner}/{vt.name} {vt.commit} {smartpi.folder}")
    )
    _refused(d, mode=mode, contains=(VT, "not in the form"))
    assert d.curl_calls() == []


@pytest.mark.parametrize("mode", MODES)
def test_lines_that_are_no_pin_are_ignored(tmp_path: Path, mode: str) -> None:
    """The other side of N9: a comment, the ``fetch()`` function, a ``fetch`` of another project
    and a line that only mentions a pin in the middle are no candidates."""
    d = _deploy_root(tmp_path)
    vt = d.pins[VT]
    extra = "\n".join(
        [
            f"# fetch {vt.owner}/{vt.name} {OTHER_HASH} {vt.name}-9.9.9",
            f"echo fetch {vt.owner}/{vt.name} {OTHER_HASH} {vt.name}-9.9.9",
            f"fetched {vt.owner}/{vt.name} {OTHER_HASH} {vt.name}-9.9.9",
            f"fetch somebody/another-project {OTHER_HASH} another-project-1.0",
            "fetch() { :; }",
        ]
    )
    d.set_action(action_text(vt, d.pins[SMARTPI], extra=extra))
    result = _run(d, mode)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("mode", MODES)
def test_a_pin_line_split_by_a_backslash_or_not_is_the_same_pin(tmp_path: Path, mode: str) -> None:
    for split in (True, False):
        (tmp_path / str(split)).mkdir()
        d = _deploy_root(tmp_path / str(split))
        d.set_action(action_text(d.pins[VT], d.pins[SMARTPI], split_vt=split))
        assert _run(d, mode).returncode == 0


@pytest.mark.parametrize("mode", MODES)
def test_where_both_components_are_wrong_the_line_names_vts_cause_only(
    tmp_path: Path, mode: str
) -> None:
    """VT is checked first (its pin, its link); where both would stop, the line names VT's."""
    d = _deploy_root(tmp_path)
    _spoil_link(d, VT, "another_release")
    d.set_action(action_text(d.pins[VT], None))  # SmartPI: no pin either
    result = _refused(
        d, mode=mode, contains=(f"vendor/custom_components/{VT}", "is not the tests' release")
    )
    assert SMARTPI not in result.stderr
    assert d.curl_calls() == []


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("wrong", ["pin", "link"])
def test_a_wrong_smartpi_pin_or_link_stops_before_any_read_though_vts_newest_would_stop(
    tmp_path: Path, wrong: str, mode: str
) -> None:
    """Step 6 is done for both components before step 7 for either: a newer VT (undeclared) and a
    wrong SmartPI pin or link: the line names SmartPI's cause, and ``curl`` is never called."""
    d = _deploy_root(tmp_path)
    _newer(d, VT, "v13.0.0")
    if wrong == "pin":
        d.set_action(action_text(d.pins[VT], None))
        words: tuple[str, ...] = (SMARTPI, "no pin")
    else:
        _spoil_link(d, SMARTPI, "another_release")
        words = (f"vendor/custom_components/{SMARTPI}", "is not the tests' release")
    result = _refused(d, mode=mode, contains=words)
    assert "a newer release" not in result.stderr
    assert d.curl_calls() == []
    assert _ls_remote_calls(d) == []


# --- N10: the newest differs from the pin without the owner's word -------------------------------


@pytest.mark.parametrize(("form", "mode"), with_modes(NEWER_TAGS))
@pytest.mark.parametrize("which", [VT, SMARTPI])
def test_a_newer_release_without_the_owners_word_stops_the_deploy(
    tmp_path: Path, which: str, form: str, mode: str
) -> None:
    """N10: newer — stops, naming the pin's version, the newest tag and the two ways on."""
    d = _deploy_root(tmp_path)
    tag, annotated = NEWER_TAGS[form]
    _newer(d, which, tag, annotated=annotated)
    pin = d.pins[which]
    result = _refused(
        d,
        mode=mode,
        contains=(
            which,
            "a newer release",
            pin.version,
            tag,
            "the owner decides",
            "update the pins first",
            f"--owner-declined {which}={tag}",
        ),
    )
    assert "ahead of the newest release" not in result.stderr
    # The other component was fine and is not named.
    assert _other(d, which).name not in result.stderr


@pytest.mark.parametrize(
    ("tag", "mode"), with_modes(["v12.10.0", "12.10.0", "v13", "v12.1.2", "v100.0.0"])
)
def test_versions_are_compared_as_versions_not_as_text(tmp_path: Path, tag: str, mode: str) -> None:
    """12.10.0 is newer than 12.1.1 though it sorts before it as text."""
    d = _deploy_root(tmp_path)
    _newer(d, VT, tag)
    _refused(d, mode=mode, contains=(VT, "a newer release", tag))


@pytest.mark.parametrize(("tag", "mode"), with_modes(["v12.1.1", "12.1.1"]))
def test_the_same_version_at_another_commit_is_a_newer_release(
    tmp_path: Path, tag: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    pin = d.pins[VT]
    other = d.upstream.commit(VT, "the tag moved here")
    d.upstream.delete_tag(VT, pin.tag)
    d.upstream.tag(VT, tag, commit=other)
    d.answer(VT, tag=tag)
    _refused(
        d,
        mode=mode,
        contains=(
            VT,
            "a newer release",
            "under the same name",
            tag,
            other,
            pin.commit,
            f"--owner-declined {VT}={tag}",
        ),
    )


OLDER_TAGS = {  # older than the pins (VT 12.1.1, SmartPI 1.1.3), as versions
    VT: ["v12.0.0", "12.0.0", "v12.1.0", "v2.0.0", "v1.9.9", "v12.0.99"],
    SMARTPI: ["1.1.2", "v1.1.2", "1.0.0", "v0.9.9", "v1.0.10"],
}


@pytest.mark.parametrize(
    ("pair", "mode"),
    with_modes([f"{name}={tag}" for name, tags in OLDER_TAGS.items() for tag in tags]),
)
def test_a_pin_ahead_of_the_newest_release_stops_the_deploy(
    tmp_path: Path, pair: str, mode: str
) -> None:
    """N10: older — stops, saying the pin is ahead of the newest release (a release withdrawn?)."""
    which, _, version_tag = pair.partition("=")
    d = _deploy_root(tmp_path)
    pin = d.pins[which]
    older = d.upstream.commit(which, "an older state")
    d.upstream.tag(which, version_tag, commit=older)
    d.answer(which, tag=version_tag)
    result = _refused(
        d,
        mode=mode,
        contains=(
            which,
            "ahead of the newest release",
            pin.version,
            version_tag,
            "the owner decides",
        ),
    )
    assert "a newer release" not in result.stderr


@pytest.mark.parametrize("mode", MODES)
def test_a_newer_vt_stops_before_smartpis_answer_is_read(tmp_path: Path, mode: str) -> None:
    """Where VT stops, SmartPI's answer is not read: it is not even there to read."""
    d = _deploy_root(tmp_path)
    _newer(d, VT, "v13.0.0")
    d.forget_answer(SMARTPI)  # a read would leave the mark and fail the run
    _refused(d, mode=mode, contains=(VT, "v13.0.0"))
    assert [call.last for call in d.curl_calls()] == [_api(VT, d.pins[VT].owner)]
    assert len(_ls_remote_calls(d)) == 1  # VT's tag only


@pytest.mark.parametrize("mode", MODES)
def test_both_newer_without_a_word_the_line_names_vts_cause_only(tmp_path: Path, mode: str) -> None:
    d = _deploy_root(tmp_path)
    _newer(d, VT, "v13.0.0")
    _newer(d, SMARTPI, "v2.0.0")
    result = _refused(d, mode=mode, contains=(VT, "v13.0.0"))
    assert SMARTPI not in result.stderr
    assert "v2.0.0" not in result.stderr


# --- N11: an answer that will not do, a read that fails ------------------------------------------


def _release(**changes: object) -> str:
    base: dict[str, object] = {"tag_name": "v13.0.0", "draft": False, "prerelease": False}
    base.update(changes)
    return json.dumps({k: v for k, v in base.items() if v is not ...})


BAD_ANSWERS: dict[str, str] = {
    "empty": "",
    "blank": "  \n\n",
    "not_json": "<html><body>Rate limited</body></html>",
    "truncated": '{"tag_name": "v13.0.0", "draft": false',
    "an_array": "[" + _release() + "]",
    "an_empty_array": "[]",
    "two_objects": _release() + _release(),
    "an_object_and_text": _release() + " trailing",
    "a_string": '"v13.0.0"',
    "a_number": "13",
    "null": "null",
    "true": "true",
    "no_tag_name": _release(tag_name=...),
    "tag_name_null": _release(tag_name=None),
    "tag_name_a_number": _release(tag_name=13),
    "tag_name_a_list": _release(tag_name=["v13.0.0"]),
    "tag_name_an_object": _release(tag_name={"v": "13.0.0"}),
    "tag_name_empty": _release(tag_name=""),
    "tag_is_a_word": _release(tag_name="latest"),
    "tag_is_a_v": _release(tag_name="v"),
    "tag_is_vx_y": _release(tag_name="vx.y"),
    "tag_with_a_space": _release(tag_name="v1.2 3"),
    "tag_with_a_leading_space": _release(tag_name=" v1.2"),
    "tag_with_a_line_break": _release(tag_name="v1.2\n"),
    "tag_with_two_v": _release(tag_name="vv1.2"),
    "tag_with_a_capital_v": _release(tag_name="V1.2"),
    "tag_with_a_dash_first": _release(tag_name="-1.2"),
    "tag_with_a_slash": _release(tag_name="v1.2/../x"),
    "tag_with_a_single_quote": _release(tag_name="v1.2'3"),
    "tag_with_a_double_quote": _release(tag_name='v1.2"3'),
    "tag_with_a_dollar": _release(tag_name="v1.2$x"),
    "tag_with_a_command_substitution": _release(tag_name="v1.2$(touch {inj})"),
    "tag_with_a_semicolon": _release(tag_name="v1.2;touch {inj}"),
    "tag_with_a_backtick": _release(tag_name="v1.2`touch {inj}`"),
    "tag_with_a_glob": _release(tag_name="v1.*"),
    "tag_with_a_non_ascii_digit": _release(tag_name=f"v{chr(0x661)}.{chr(0x662)}"),
    "draft_true": _release(draft=True),
    "prerelease_true": _release(prerelease=True),
    "both_true": _release(draft=True, prerelease=True),
    "draft_a_string": _release(draft="false"),
    "draft_a_number": _release(draft=0),
    "draft_null": _release(draft=None),
    "draft_missing": _release(draft=...),
    "prerelease_a_string": _release(prerelease="false"),
    "prerelease_a_number": _release(prerelease=0),
    "prerelease_null": _release(prerelease=None),
    "prerelease_missing": _release(prerelease=...),
    "an_error_message_with_200": json.dumps({"message": "Not Found", "status": "404"}),
}


@pytest.mark.parametrize(("case", "mode"), with_modes(BAD_ANSWERS))
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_an_answer_that_will_not_do_is_refused(
    tmp_path: Path, name: str, case: str, mode: str
) -> None:
    """N11: status 200 with an answer that is not one release: refused naming the component, that
    it could not be read and the status; a tag is never run, whatever it holds."""
    d = _deploy_root(tmp_path)
    injected = tmp_path / "INJECTED"
    d.answer(name, body=BAD_ANSWERS[case].replace("{inj}", str(injected)), status="200")
    _refused(d, mode=mode, contains=(name, "could not be read", "HTTP 200"))
    assert not list(tmp_path.rglob("INJECTED"))
    if name == VT:
        assert _ls_remote_calls(d) == []  # no tag's commit is asked for a bad answer


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_bad_answer_never_lets_an_owner_word_through(
    tmp_path: Path, name: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    d.answer(name, body=_release(draft=True), status="200")
    _refused(d, *_declined(name, "v13.0.0"), mode=mode, contains=(name, "could not be read"))


@pytest.mark.parametrize("mode", MODES)
def test_a_pre_release_is_not_the_newest_release_and_stops_the_read(
    tmp_path: Path, mode: str
) -> None:
    """VT's answer is a pre-release: it will not do; SmartPI's is not read."""
    d = _deploy_root(tmp_path)
    d.answer(VT, body=_release(tag_name=d.pins[VT].tag, prerelease=True), status="200")
    _refused(d, mode=mode, contains=(VT, "could not be read"))
    assert len(d.curl_calls()) == 1


# a status other than 200, with a good answer's body: the status decides
OTHER_STATUSES = [
    "100", "201", "202", "204", "301", "302", "304", "307", "308", "400", "401", "404", "405",
    "410", "422", "451", "500", "502", "503", "504", "000",
]  # fmt: skip


@pytest.mark.parametrize(("status", "mode"), with_modes(OTHER_STATUSES))
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_status_other_than_200_is_refused_naming_the_status(
    tmp_path: Path, name: str, status: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    d.answer(name, tag="v13.0.0", status=status)
    result = _refused(d, mode=mode, contains=(name, "could not be read", f"HTTP {status}"))
    assert HOURLY not in result.stderr


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_redirect_with_its_body_is_not_followed_or_read(
    tmp_path: Path, name: str, mode: str
) -> None:
    """N11: status 301 with a body that has no ``tag_name`` (GitHub's "moved" answer)."""
    d = _deploy_root(tmp_path)
    body = json.dumps({"message": "Moved Permanently", "url": "https://api.github.com/x"})
    d.answer(name, body=body, status="301")
    _refused(d, mode=mode, contains=(name, "could not be read", "HTTP 301"))
    # A redirect is neither followed nor asked again: no call with an option that follows it, and
    # no address read twice.
    addresses = [call.last for call in d.curl_calls()]
    assert len(addresses) == len(set(addresses))
    for call in d.curl_calls():
        assert not {"-L", "--location", "--max-redirs"} & set(call.args)


@pytest.mark.parametrize(("body", "mode"), with_modes(["limit", "empty", "good"]))
@pytest.mark.parametrize("status", ["403", "429"])
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_the_hourly_limit_is_named_for_403_and_429(
    tmp_path: Path, name: str, status: str, body: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    text = {
        "limit": json.dumps({"message": "API rate limit exceeded", "documentation_url": "x"}),
        "empty": "",
        "good": release_json("v13.0.0"),
    }[body]
    d.answer(name, body=text, status=status)
    _refused(d, mode=mode, contains=(name, "could not be read", f"HTTP {status}", HOURLY))


@pytest.mark.parametrize(("status", "mode"), with_modes(["", "abc", "20", "2000", "200 OK", "2oo"]))
def test_a_status_that_is_no_three_digit_code_is_refused(
    tmp_path: Path, status: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    d.answer(VT, tag="v13.0.0", status=status)
    result = _refused(d, mode=mode, contains=(VT, "could not be read"))
    assert HOURLY not in result.stderr


CURL_EXITS = [6, 7, 28, 35, 52, 56, 60]


@pytest.mark.parametrize(("code", "mode"), with_modes(CURL_EXITS))
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_curl_that_fails_is_refused_with_its_exit_code(
    tmp_path: Path, name: str, code: int, mode: str
) -> None:
    """N11: ``curl`` exiting non-zero (28 is a timeout): the exit code is named."""
    d = _deploy_root(tmp_path)
    d.answer(name, body="", code=code)
    result = _refused(d, mode=mode, contains=(name, "could not be read", f"curl exit {code}"))
    assert HOURLY not in result.stderr


@pytest.mark.parametrize("mode", MODES)
def test_a_curl_that_fails_after_a_status_and_a_good_body_is_still_a_failure(
    tmp_path: Path, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    d.answer(VT, tag="v13.0.0", status="200", code=28)
    _refused(d, mode=mode, contains=(VT, "could not be read", "curl exit 28"))


@pytest.mark.parametrize("mode", MODES)
def test_a_failed_vt_read_stops_before_smartpis(tmp_path: Path, mode: str) -> None:
    d = _deploy_root(tmp_path)
    d.answer(VT, body="", code=28)
    d.forget_answer(SMARTPI)
    _refused(d, mode=mode, contains=(VT, "curl exit 28"))
    assert len(d.curl_calls()) == 1


@pytest.mark.parametrize("mode", MODES)
def test_a_failed_smartpi_read_is_refused_after_vts_went_through(tmp_path: Path, mode: str) -> None:
    d = _deploy_root(tmp_path)
    d.answer(SMARTPI, body="", code=28)
    result = _refused(d, mode=mode, contains=(SMARTPI, "curl exit 28"))
    assert VT not in result.stderr
    assert len(d.curl_calls()) == 2


def test_an_answer_for_another_repository_is_not_the_one_asked_for(tmp_path: Path) -> None:
    """The stand-in answers per address: nothing is given for VT's own address, so a read of it
    leaves the mark and fails (a dry run is enough: the read is the same in the deploy)."""
    d = _deploy_root(tmp_path)
    d.forget_answer(VT)
    d.answer(VT, tag=d.pins[VT].tag, owner="another-owner", repo="another-repo")
    result = _dry(d, expect_mark=True)  # the stand-in curl had no answer for VT's address
    assert result.returncode == 6, (result.stdout, result.stderr)
    assert VT in result.stderr
    assert "could not be read" in result.stderr


# Tag and commit trouble: the tag the answer names has no single commit upstream.


def _delete_tag_only_decoys_remain(d: Deploy, name: str, tag: str) -> None:
    d.upstream.delete_tag(name, tag)
    other = d.upstream.commit(name, "where the decoys point")
    git_dir = f"--git-dir={d.upstream.git_dir(name)}"
    _git(git_dir, "update-ref", f"refs/heads/decoy/refs/tags/{tag}", other)
    _git(git_dir, "update-ref", f"refs/remotes/origin/refs/tags/{tag}", other)


def _tag_missing(d: Deploy, name: str, tag: str) -> None:
    d.upstream.delete_tag(name, tag)


def _tag_never_existed(d: Deploy, name: str, tag: str) -> None:
    del tag
    d.answer(name, tag="v99.0.0")


def _only_a_tag_with_a_longer_name(d: Deploy, name: str, tag: str) -> None:
    d.upstream.delete_tag(name, tag)
    d.upstream.tag(name, f"{tag}.1")
    d.upstream.tag(name, f"x{tag}")


def _lines(*lines: str) -> Callable[[Deploy, str, str], None]:
    """What ``ls-remote`` prints: lines of ``<hash> <ref>`` with ``{tag}`` and ``{c}`` (the pin's
    commit) filled in."""

    def make(d: Deploy, name: str, tag: str) -> None:
        pin = d.pins[name]
        text = "".join(
            line.replace("{tag}", tag).replace("{c}", pin.commit).replace("{o}", OTHER_HASH) + "\n"
            for line in lines
        )
        d.ls_remote(name, text)

    return make


NO_SINGLE_COMMIT: dict[str, Callable[[Deploy, str, str], None]] = {
    "the_tag_is_not_there": _tag_missing,
    "the_tag_never_existed": _tag_never_existed,
    "only_refs_that_end_in_the_tags_ref": _delete_tag_only_decoys_remain,
    "only_tags_with_longer_names": _only_a_tag_with_a_longer_name,
    "no_line_at_all": _lines(),
    "two_different_commits": _lines("{c}\trefs/tags/{tag}", "{o}\trefs/tags/{tag}"),
    "two_different_peeled_commits": _lines("{c}\trefs/tags/{tag}^{}", "{o}\trefs/tags/{tag}^{}"),
    "a_short_hash": _lines("0123456\trefs/tags/{tag}"),
    "a_hash_of_39_digits": _lines("{c}\trefs/tags/{tag}".replace("{c}", FIXED_HASH[:39])),
    "a_hash_of_41_digits": _lines("{c}0\trefs/tags/{tag}"),
    "a_hash_of_64_digits": _lines(FIXED_HASH + FIXED_HASH[:24] + "\trefs/tags/{tag}"),
    "a_hash_in_capitals": _lines("{c}\trefs/tags/{tag}".replace("{c}", FIXED_HASH.upper())),
    "a_hash_that_is_no_hex": _lines("g" * 40 + "\trefs/tags/{tag}"),
    "a_word_for_the_hash": _lines("nothing\trefs/tags/{tag}"),
    "no_hash_at_all": _lines("\trefs/tags/{tag}"),
    "a_ref_with_no_hash_field": _lines("refs/tags/{tag}"),
    "the_ref_of_another_tag_only": _lines("{c}\trefs/tags/other-{tag}"),
    "the_hash_of_a_decoy_ref_only": _lines("{c}\trefs/heads/x/refs/tags/{tag}"),
    "the_hash_of_a_decoy_peeled_ref_only": _lines("{c}\trefs/heads/x/refs/tags/{tag}^{}"),
}


@pytest.mark.parametrize(("case", "mode"), with_modes(NO_SINGLE_COMMIT))
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_tag_without_a_single_commit_upstream_is_refused(
    tmp_path: Path, name: str, case: str, mode: str
) -> None:
    """N11: the tag missing upstream, only a ref that merely ends in ``refs/tags/<tag>``, two
    different commits, no hash: refused naming the component, the tag and ``no single commit``."""
    d = _deploy_root(tmp_path)
    pin = d.pins[name]
    NO_SINGLE_COMMIT[case](d, name, pin.tag)
    tag = "v99.0.0" if case == "the_tag_never_existed" else pin.tag
    _refused(d, mode=mode, contains=(name, tag, "no single commit"))


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_tag_without_a_single_commit_is_no_matter_for_an_owner_word(
    tmp_path: Path, name: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    pin = d.pins[name]
    d.upstream.delete_tag(name, pin.tag)
    _refused(d, *_declined(name, pin.tag), mode=mode, contains=(name, "no single commit"))


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("code", [1, 128])
def test_an_ls_remote_that_fails_is_refused(tmp_path: Path, code: int, mode: str) -> None:
    d = _deploy_root(tmp_path)
    d.ls_remote(VT, "", code)
    _refused(d, mode=mode, contains=(VT, d.pins[VT].tag, "no single commit"))


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_an_ls_remote_that_prints_a_good_line_and_still_fails_is_not_used(
    tmp_path: Path, name: str, mode: str
) -> None:
    """The one valid line is the pin's own commit, so the run would go on if it were used."""
    d = _deploy_root(tmp_path)
    pin = d.pins[name]
    d.ls_remote(name, f"{pin.commit}\trefs/tags/{pin.tag}\n", 128)
    _refused(d, mode=mode, contains=(name, pin.tag, "no single commit"))


# --- N12: --owner-declined used wrongly ----------------------------------------------------------


def _usage_error(d: Deploy, *arguments: str, mode: str = "dry") -> subprocess.CompletedProcess[str]:
    """A wrong argument: exit 2, the usage on standard error, before any ``git`` or ``curl`` call;
    nothing sent, nothing changed, nothing left in ``.tmp/``."""
    before = _snapshot(d.instance)
    tmp_before = _tmp_entries(d)
    result = (_dry if mode == "dry" else _deploy)(d, *arguments)
    assert result.returncode == 2, (result.returncode, result.stdout, result.stderr)
    assert "usage" in result.stderr.lower()
    assert "--owner-declined" in result.stderr
    assert d.network_calls() == 0
    assert d.git_calls() == []
    assert d.curl_calls() == []
    assert d.ssh_calls() == []
    assert not d.log.exists()
    assert "Record:" not in result.stdout
    assert "Deployed to" not in result.stdout
    assert _snapshot(d.instance) == before
    assert _tmp_entries(d) == tmp_before
    return result


BAD_FORMS = {
    "no_equal_sign": "versatile_thermostat",
    "no_component": "=v13.0.0",
    "no_tag": "versatile_thermostat=",
    "only_an_equal_sign": "=",
    "empty": "",
    "a_tag_that_is_a_word": "versatile_thermostat=latest",
    "a_bare_v": "versatile_thermostat=v",
    "two_equal_signs": "versatile_thermostat=v13.0.0=x",
    "a_double_equal_sign": "versatile_thermostat==v13.0.0",
    "a_space_in_the_tag": "versatile_thermostat=v13.0.0 x",
    "a_line_break_in_the_tag": "versatile_thermostat=v13.0.0\nx",
    "a_quote_in_the_tag": "versatile_thermostat=v13.0.0'x",
    "a_double_quote_in_the_tag": 'versatile_thermostat=v13.0.0"x',
    "a_dollar_in_the_tag": "versatile_thermostat=v13.0.0$x",
    "a_command_in_the_tag": "versatile_thermostat=v13.0.0$(touch x)",
    "a_semicolon_in_the_tag": "versatile_thermostat=v13.0.0;touch x",
    "a_glob_in_the_tag": "versatile_thermostat=v13.*",
    "a_slash_in_the_tag": "versatile_thermostat=v13/../x",
    "a_capital_v": "versatile_thermostat=V13.0.0",
    "two_v": "versatile_thermostat=vv13.0.0",
    "a_dash_first": "versatile_thermostat=-13.0.0",
    "a_leading_space": " versatile_thermostat=v13.0.0",
    "a_trailing_space": "versatile_thermostat=v13.0.0 ",
    "the_name_in_capitals": "Versatile_Thermostat=v13.0.0",
    "the_name_with_a_dash": "versatile-thermostat=v13.0.0",
    "the_name_cut_short": "versatile=v13.0.0",
    "the_name_longer": "versatile_thermostat2=v13.0.0",
    "the_plugin_itself": "vtherm_smart_boiler=v13.0.0",
    "an_unknown_component": "something_else=v13.0.0",
    "the_two_in_one": "versatile_thermostat=v13.0.0,vtherm_smartpi=v2.0.0",
    "the_repository_not_the_name": "jmcollin78/versatile_thermostat=v13.0.0",
}


@pytest.mark.parametrize(("case", "mode"), with_modes(BAD_FORMS))
def test_an_owner_word_of_a_wrong_form_is_a_usage_error_before_any_network(
    tmp_path: Path, case: str, mode: str
) -> None:
    """N12: an unknown component, a malformed value, an empty one: exit 2."""
    d = _deploy_root(tmp_path)
    _usage_error(d, "--owner-declined", BAD_FORMS[case], mode=mode)


@pytest.mark.parametrize("mode", MODES)
def test_an_owner_word_with_no_value_is_a_usage_error(tmp_path: Path, mode: str) -> None:
    d = _deploy_root(tmp_path)
    _usage_error(d, "--owner-declined", mode=mode)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
@pytest.mark.parametrize("second", ["v13.1.0", "v13.0.0"])
def test_an_owner_word_twice_for_one_component_is_a_usage_error(
    tmp_path: Path, name: str, second: str, mode: str
) -> None:
    """N12: twice for one — also with the same tag."""
    d = _deploy_root(tmp_path)
    _usage_error(d, *_declined(name, "v13.0.0"), *_declined(name, second), mode=mode)


@pytest.mark.parametrize("mode", MODES)
def test_twice_for_one_component_with_the_other_between_is_still_twice(
    tmp_path: Path, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    _usage_error(
        d,
        *_declined(VT, "v13.0.0"),
        *_declined(SMARTPI, "v2.0.0"),
        *_declined(VT, "v13.0.0"),
        mode=mode,
    )


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
@pytest.mark.parametrize("order", ["word_first", "own_vt_first"])
def test_an_owner_word_with_own_vt_is_a_usage_error_in_either_order(
    tmp_path: Path, name: str, order: str, mode: str
) -> None:
    """N12: with ``--own-vt`` there is no release to decide on."""
    d = _own_vt_world(tmp_path)
    word = _declined(name, "v13.0.0")
    arguments = [*word, "--own-vt"] if order == "word_first" else ["--own-vt", *word]
    _usage_error(d, *arguments, mode=mode)


@pytest.mark.parametrize("mode", MODES)
def test_a_wrong_owner_word_is_a_usage_error_though_everything_else_is_wrong_too(
    tmp_path: Path, mode: str
) -> None:
    """The form is checked before anything is read: not even a missing ``action.yml`` or a
    wrong pin is looked at."""
    d = _deploy_root(tmp_path)
    d.set_action(action_text(None, None))
    _usage_error(d, "--owner-declined", "nonsense", mode=mode)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_word_for_another_tag_than_the_newest_is_refused(
    tmp_path: Path, name: str, mode: str
) -> None:
    """N12: naming another tag than the newest (here a still newer release is out)."""
    d = _deploy_root(tmp_path)
    _newer(d, name, "v13.0.0")
    _refused(
        d,
        *_declined(name, "v12.9.0"),
        mode=mode,
        contains=("--owner-declined", name, "is not the newest release", "v13.0.0"),
    )


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_word_naming_the_benchs_own_release_while_a_newer_is_out_is_refused(
    tmp_path: Path, name: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    _newer(d, name, "v13.0.0")
    pin = d.pins[name]
    _refused(
        d,
        *_declined(name, pin.tag),
        mode=mode,
        contains=("--owner-declined", name, "is not the newest release", "v13.0.0"),
    )


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
@pytest.mark.parametrize("tag_form", ["without_v", "with_v"])
def test_a_tag_is_compared_exactly_a_leading_v_makes_another_tag(
    tmp_path: Path, name: str, tag_form: str, mode: str
) -> None:
    d = _deploy_root(tmp_path)
    newest = "v13.0.0" if tag_form == "without_v" else "13.0.0"
    word = "13.0.0" if tag_form == "without_v" else "v13.0.0"
    _newer(d, name, newest)
    _refused(
        d,
        *_declined(name, word),
        mode=mode,
        contains=("--owner-declined", name, "is not the newest release", newest),
    )


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_word_given_where_nothing_newer_is_out_is_refused(
    tmp_path: Path, name: str, mode: str
) -> None:
    """N12: the newest release's commit is the pin's: nothing to decline."""
    d = _deploy_root(tmp_path)
    pin = d.pins[name]
    _refused(
        d,
        *_declined(name, pin.tag),
        mode=mode,
        contains=("--owner-declined", name, "nothing to decline"),
    )


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("name", COMPONENT_NAMES)
def test_a_word_for_another_tag_where_nothing_newer_is_out_is_refused(
    tmp_path: Path, name: str, mode: str
) -> None:
    """Both causes of the interface's table hold here (another tag than the newest, and the newest
    is the pin's): the script says "nothing to decline" and names the newest release's tag."""
    d = _deploy_root(tmp_path)
    result = _refused(
        d,
        *_declined(name, "v99.0.0"),
        mode=mode,
        contains=("--owner-declined", name, "nothing to decline", d.pins[name].tag),
    )
    assert "is not the newest release" not in result.stderr


@pytest.mark.parametrize("mode", MODES)
def test_a_word_for_a_component_with_nothing_newer_is_refused_though_the_other_is_declined(
    tmp_path: Path, mode: str
) -> None:
    """Each word counts for its own component only: VT's newer release is named and let through,
    but the word for SmartPI, whose newest is the pin's, is refused."""
    d = _deploy_root(tmp_path)
    _newer(d, VT, "v13.0.0")
    _refused(
        d,
        *_declined(VT, "v13.0.0"),
        *_declined(SMARTPI, d.pins[SMARTPI].tag),
        mode=mode,
        contains=("--owner-declined", SMARTPI, "nothing to decline"),
    )


@pytest.mark.parametrize("mode", MODES)
def test_a_word_names_a_component_whose_answer_could_not_be_read(tmp_path: Path, mode: str) -> None:
    d = _deploy_root(tmp_path)
    d.answer(SMARTPI, body="", code=28)
    _refused(
        d,
        *_declined(SMARTPI, "v2.0.0"),
        mode=mode,
        contains=(SMARTPI, "could not be read", "curl exit 28"),
    )
