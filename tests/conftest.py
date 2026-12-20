"""Shared test setup.

``custom_components`` is imported here, before any Home Assistant fixture runs, as a namespace
package spanning this repository and ``vendor/custom_components`` (VT). Home
Assistant's loader imports ``custom_components`` from its test configuration directory only when
the module is not loaded yet, and that directory holds a regular package that would hide ours.
"""

from __future__ import annotations

import contextlib
import functools
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

import custom_components
from tests.parts import parse_part, split_part

assert getattr(custom_components, "__file__", None) is None, (
    "custom_components must stay a namespace package (no __init__.py) so vendor/ can join it"
)


_CORE_TESTS = Path(__file__).resolve().parent / "core"


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--part",
        metavar="K/N",
        help="run only part K of N: every N-th test from the K-th (CI's parts, tests/parts.py)",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """``--part K/N``: this run keeps its part of the collection; the others are deselected."""
    spec = config.getoption("--part")
    if spec is None:
        return
    kept, left = split_part(items, *parse_part(spec))
    if left:
        config.hook.pytest_deselected(items=left)
    items[:] = kept


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_auto_num_workers(config: pytest.Config) -> int | None:
    """A trial (``plan-ci-stages.md``, W37.1): on GitHub's runner ``-n auto`` starts as many
    workers as the runner has CPUs. xdist counts physical cores, which is 2 there though the
    runner has 4 CPUs. GitHub sets ``GITHUB_ACTIONS`` to exactly ``true``; everywhere else, and
    where the count is unknown, nothing is answered and xdist's own count stands, so a local run
    is unchanged. Optional: pytest refuses an unknown hook where xdist is not loaded."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return None
    count = os.process_cpu_count()
    return count if count else None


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
