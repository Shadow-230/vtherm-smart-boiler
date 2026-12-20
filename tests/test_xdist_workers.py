"""The trial of ``-n auto`` on GitHub's runner (``plan-ci-stages.md``, W37.1): the hook
``pytest_xdist_auto_num_workers`` in ``tests/conftest.py`` answers the runner's CPU count only
where ``GITHUB_ACTIONS`` is exactly ``true`` and that count is known; everywhere else it answers
nothing, and xdist's own count stands. These tests set or clear the variable themselves, so they
pass on GitHub as well as on a desk."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import pytest_xdist_auto_num_workers

_ROOT = Path(__file__).resolve().parent.parent

# A count no machine has: where xdist's own answer comes from the environment, it is told apart
# from any real CPU count.
_OWN_COUNT = "997"


def _hook() -> int | None:
    """The hook as xdist calls it; it reads the environment only, never the configuration."""
    return pytest_xdist_auto_num_workers(None)  # type: ignore[arg-type]


def test_github_actions_true_gives_the_cpu_count(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(os, "process_cpu_count", lambda: 4)
    assert _hook() == 4


def test_the_count_follows_the_machine_not_a_fixed_number(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    for cpus in (1, 2, 3, 8, 64):
        monkeypatch.setattr(os, "process_cpu_count", lambda cpus=cpus: cpus)
        assert _hook() == cpus


def test_the_variable_unset_leaves_xdists_own_count(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(os, "process_cpu_count", lambda: 4)
    assert _hook() is None


@pytest.mark.parametrize(
    "value", ["", "false", "True", "TRUE", "1", "yes", " true", "true ", "tru", "0"]
)
def test_any_other_value_leaves_xdists_own_count(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    """Only what GitHub sets, exactly ``true``, counts."""
    monkeypatch.setenv("GITHUB_ACTIONS", value)
    monkeypatch.setattr(os, "process_cpu_count", lambda: 4)
    assert _hook() is None


@pytest.mark.parametrize("unknown", [None, 0])
def test_an_unknown_cpu_count_leaves_xdists_own_count(
    monkeypatch: pytest.MonkeyPatch, unknown: int | None
) -> None:
    """Never 0 workers and never an error where the runner's count cannot be had."""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(os, "process_cpu_count", lambda: unknown)
    assert _hook() is None


def test_the_hook_is_declared_optional() -> None:
    """pytest refuses an unknown ``pytest_`` hook unless it is optional; xdist is not always
    loaded (``-p no:xdist``, or not installed)."""
    options = getattr(pytest_xdist_auto_num_workers, "pytest_impl", None)
    assert options is not None, "not a pytest hook implementation"
    assert options["optionalhook"] is True


def _child(
    tmp_path: Path, args: list[str], env: dict[str, str | None]
) -> subprocess.CompletedProcess[str]:
    """A pytest process of its own in ``tmp_path``, on a ``pytest.ini`` of its own: the project's
    ``addopts`` (``--dist worksteal`` among them) and its configuration do not apply, and
    nothing is read from the repository's. Its ``conftest.py`` loads this project's hook."""
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    (tmp_path / "conftest.py").write_text(
        "import pytest\n"
        "from tests.conftest import pytest_xdist_auto_num_workers  # noqa: F401\n"
        "\n"
        "\n"
        "def pytest_cmdline_main(config):\n"
        "    if config.getoption('--probe-workers', default=False):\n"
        "        print('WORKERS', config.option.numprocesses)\n"
        "        return 0\n"
        "\n"
        "\n"
        "def pytest_addoption(parser):\n"
        "    parser.addoption('--probe-workers', action='store_true')\n"
    )
    (tmp_path / "test_tiny.py").write_text(
        "def test_tiny(pytestconfig):\n"
        "    names = [p for p in pytestconfig.pluginmanager.get_plugins()\n"
        "             if hasattr(p, 'pytest_xdist_auto_num_workers')]\n"
        "    assert names, 'the hook is not loaded'\n"
    )
    environment = {
        key: value
        for key, value in os.environ.items()
        if key not in {"PYTEST_ADDOPTS", "PYTEST_XDIST_AUTO_NUM_WORKERS", "GITHUB_ACTIONS"}
    }
    environment["PYTHONPATH"] = os.pathsep.join(
        [str(_ROOT), str(_ROOT / "vendor"), str(_ROOT / "sim")]
    )
    for key, value in env.items():
        if value is None:
            environment.pop(key, None)
        else:
            environment[key] = value
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:homeassistant", *args],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def test_pytest_without_xdist_starts_with_the_hook_loaded(tmp_path: Path) -> None:
    """Without xdist there is no such hook to implement; a hook not declared optional would stop
    the run at start with "unknown hook". Here a pytest process with xdist switched off loads
    this conftest's hook and runs a test that sees it loaded."""
    result = _child(tmp_path, ["-p", "no:xdist", "-q"], {"GITHUB_ACTIONS": "true"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout
    assert "unknown hook" not in result.stdout + result.stderr


def test_with_xdist_on_github_auto_means_the_runners_cpu_count(tmp_path: Path) -> None:
    """With xdist loaded and ``GITHUB_ACTIONS=true``, ``-n auto`` becomes ``os.process_cpu_count()``
    — before xdist's own answer, which here is pinned to a count no machine has. The child stops
    at ``pytest_cmdline_main`` after xdist resolved "auto", so no worker is started."""
    result = _child(
        tmp_path,
        ["-n", "auto", "--probe-workers", "-q"],
        {"GITHUB_ACTIONS": "true", "PYTEST_XDIST_AUTO_NUM_WORKERS": _OWN_COUNT},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    expected = os.process_cpu_count() or int(_OWN_COUNT)
    assert f"WORKERS {expected}\n" in result.stdout, result.stdout + result.stderr


@pytest.mark.parametrize("github", [None, "", "false", "1"])
def test_with_xdist_elsewhere_auto_stays_xdists_own(tmp_path: Path, github: str | None) -> None:
    """Off GitHub (the variable unset, or not ``true``) the hook answers nothing: ``-n auto``
    gives xdist's own count, here the pinned one."""
    result = _child(
        tmp_path,
        ["-n", "auto", "--probe-workers", "-q"],
        {"GITHUB_ACTIONS": github, "PYTEST_XDIST_AUTO_NUM_WORKERS": _OWN_COUNT},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"WORKERS {_OWN_COUNT}\n" in result.stdout, result.stdout + result.stderr
