"""Shared test setup.

``custom_components`` is imported here, before any Home Assistant fixture runs, as a namespace
package spanning this repository and ``vendor/custom_components`` (VT). Home
Assistant's loader imports ``custom_components`` from its test configuration directory only when
the module is not loaded yet, and that directory holds a regular package that would hide ours.
"""

from __future__ import annotations

import contextlib
import functools
import importlib
import importlib.abc
import importlib.machinery
import importlib.util
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

import custom_components
from tests.parts import parse_part, split_part

# The test harness: pytest-homeassistant from Home Assistant 2026.11 (pyproject's group ``ha``),
# its predecessor pytest-homeassistant-custom-component on the declared minimum (``ha-minimum``).
# The tests import the new name; where only the old package is installed, that name points to
# it, module by module.
_NEW, _OLD = "pytest_homeassistant", "pytest_homeassistant_custom_component"


class _OldHarness(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """``pytest_homeassistant[.x]`` served by ``pytest_homeassistant_custom_component[.x]``."""

    def find_spec(
        self, fullname: str, path: object = None, target: object = None
    ) -> importlib.machinery.ModuleSpec | None:
        if fullname != _NEW and not fullname.startswith(_NEW + "."):
            return None
        return importlib.machinery.ModuleSpec(fullname, self)

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> ModuleType:
        return importlib.import_module(_OLD + spec.name[len(_NEW) :])

    def exec_module(self, module: ModuleType) -> None:
        """Already run as the old package's module."""


if importlib.util.find_spec(_NEW) is None and importlib.util.find_spec(_OLD) is not None:
    sys.meta_path.insert(0, _OldHarness())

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
