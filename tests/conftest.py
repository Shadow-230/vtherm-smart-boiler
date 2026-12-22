"""Shared test setup.

``custom_components`` is imported here, before any Home Assistant fixture runs, as a namespace
package spanning this repository and ``vendor/custom_components`` (VT). Home
Assistant's loader imports ``custom_components`` from its test configuration directory only when
the module is not loaded yet, and that directory holds a regular package that would hide ours.
"""

from __future__ import annotations

import contextlib
import functools
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

import custom_components
from tests.parts import parse_part, part_record, record_path, split_part, write_record

assert getattr(custom_components, "__file__", None) is None, (
    "custom_components must stay a namespace package (no __init__.py) so vendor/ can join it"
)


_CORE_TESTS = Path(__file__).resolve().parent / "core"
# The pytest-xdist worker that writes a part's record (W52): pytest-xdist 3.8.0 names its workers
# gw0, gw1, … (execnet's gateway ids) and hands each its id as ``config.workerinput["workerid"]``
# (also exported as PYTEST_XDIST_WORKER, which a process the tests start would inherit). The
# controller collects nothing; without pytest-xdist the only process collects and writes.
_RECORD_WRITER = "gw0"


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--part",
        metavar="K/N",
        help="run only part K of N: every N-th test from the K-th (CI's parts, tests/parts.py)",
    )
    parser.addoption(
        "--part-record",
        metavar="FILE",
        help="with --part: write the part's K/N, the tests collected and the tests kept to FILE "
        "(JSON, written whole or not at all; the folder must exist)",
    )


def _writes_the_record(config: pytest.Config) -> bool:
    """One process writes the record: worker gw0 under pytest-xdist, else the only process."""
    worker = getattr(config, "workerinput", None)
    if worker is None:
        return True
    return bool(worker.get("workerid") == _RECORD_WRITER)


def pytest_configure(config: pytest.Config) -> None:
    """A wrong ``--part`` or a record that cannot be written stops the run before any test; the
    controller (or the only process) removes an earlier run's record, so that a run that ends
    before writing its own never leaves one behind for the gathering."""
    spec = config.getoption("--part")
    if spec is None:
        return
    parse_part(spec)
    raw = config.getoption("--part-record")
    if raw is None:
        return
    path = record_path(raw)
    if getattr(config, "workerinput", None) is None:
        with contextlib.suppress(FileNotFoundError):
            path.unlink()


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """``--part K/N``: this run keeps its part of the collection; the others are deselected.
    With ``--part-record`` one process writes what the part collected and kept."""
    spec = config.getoption("--part")
    if spec is None:
        return
    index, count = parse_part(spec)
    # ``collected`` and ``kept`` are counted here, in the project's own hook, before pytest's
    # own ``-k``, ``-m`` and ``--deselect`` run: a command that passed one of them beside
    # ``--part`` would write a record claiming its whole share while running fewer tests. CI
    # passes none (tests/test_release.py checks the workflow's commands).
    collected = len(items)
    kept, left = split_part(items, index, count)
    raw = config.getoption("--part-record")
    if raw is not None and _writes_the_record(config):
        write_record(record_path(raw), part_record(index, count, collected, len(kept)))
    if left:
        config.hook.pytest_deselected(items=left)
    items[:] = kept


@functools.cache
def _shipped_abilities() -> Any:
    """What each connection can do, as the shipped device files give it — read once, outside
    the event loop."""
    from custom_components.vtherm_smart_boiler.device_template_loader import load_templates

    return load_templates().abilities()


@contextlib.contextmanager
def correction_offered() -> Iterator[None]:
    """I22 (the owner's decision of 2026-12-08): the comfort correction cannot be switched on in
    this version, yet its code stays for a later re-enable. Its own tests switch it on here, the
    one place (``control_config.COMFORT_CORRECTION_OFFERED``), and keep its logic tested."""
    from custom_components.vtherm_smart_boiler import control_config

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(control_config, "COMFORT_CORRECTION_OFFERED", True)
        yield


@pytest.fixture
def comfort_correction_offered() -> Iterator[None]:
    """The comfort correction offered for one test (``correction_offered``)."""
    with correction_offered():
        yield


@pytest.fixture(autouse=True)
def _device_files_read(request: pytest.FixtureRequest) -> None:
    """T4 of the device templates: what each connection can do comes from the device files,
    which a run reads at its start (``device_template_loader.async_read_device_files``); until
    then every connection monitors only. Each test starts as a run that has read the shipped
    files; a test that sets up an entry, or opens a form, reads them again as a run does. The
    core tests import nothing of the plugin's Home Assistant side."""
    if request.path.is_relative_to(_CORE_TESTS):
        return
    from custom_components.vtherm_smart_boiler.control_config import use_device_files

    use_device_files(_shipped_abilities())
