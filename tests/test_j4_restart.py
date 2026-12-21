"""J4's restart scenarios (``devenv/j4/restart.py``): B3's verdict by named checks (L55) and its
hand-back at the stop told from the journal, not from Home Assistant's log (L56) — both found on
code ak. The runner's ``lib.py`` reads the test instances' access data when imported, so a
stand-in takes its place here: nothing connects anywhere."""

from __future__ import annotations

import importlib
import sys
import types
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

J4 = Path(__file__).resolve().parents[1] / "devenv" / "j4"


@pytest.fixture
def restart(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """The runner's ``restart`` module, loaded with a stand-in ``lib``."""
    lib = types.ModuleType("lib")
    lib.__dict__.update(
        CONTAINER="ha-test",
        DEPLOYED_COMMIT="0123456789abcdef0123456789abcdef01234567",
        DIR="",
        HA=object,
        ROLE_ENTITY="input_text.j4_role",
        ROOT=J4.parents[1],
        SIGNALS=(),
        ssh=None,
    )
    monkeypatch.syspath_prepend(str(J4))
    before = set(sys.modules)
    monkeypatch.setitem(sys.modules, "lib", lib)
    yield importlib.import_module("restart")
    for name in set(sys.modules) - before:
        del sys.modules[name]


def test_a_failing_check_is_named(restart: Any) -> None:
    """L55: a FAIL names each check that failed, in the order given; all passing names none."""
    assert restart.named_verdict({"a": True, "b": True}) == (True, [])
    assert restart.named_verdict({"a": False, "b": True, "c": False}) == (False, ["a", "c"])
    assert restart.named_verdict({}) == (True, [])


@pytest.mark.parametrize(
    ("captured", "kinds", "expected"),
    [
        # The setpoint 0 seen before the connection closed: handed back, whatever the journal.
        ([("setpoint", 0)], [], True),
        ([("setpoint", 0)], ["stopped", "started"], True),
        # Not seen: the journal's confirmed hand-back before the stop.
        ([], ["handed_back", "stopped", "started", "took_over"], True),
        ([("setpoint", 45)], ["handed_back"], True),
        # Negative: nothing seen and nothing journaled; journaled only after the stop; an
        # unconfirmed hand-back (#486); a setpoint other than 0.
        ([], [], False),
        ([], ["stopped", "handed_back", "started"], False),
        ([], ["hand_back_unconfirmed", "stopped", "started"], False),
        ([("setpoint", 45)], ["stopped"], False),
    ],
)
def test_the_hand_back_at_the_stop_is_told_from_what_was_sent_or_journaled(
    restart: Any, captured: list[tuple[str, Any]], kinds: list[str], expected: bool
) -> None:
    """L56: Home Assistant logs warnings and above by default, so a confirmed hand-back left no
    "hand" line to find; the journal's ``handed_back`` before ``stopped`` tells it instead."""
    assert restart.handed_back_at_the_stop(captured, kinds) is expected


def test_b3_no_longer_passes_on_a_log_line(restart: Any) -> None:
    """L56, negative: B3's verdict reads no log line — the log is kept for the notes only."""
    source = Path(restart.__file__).read_text(encoding="utf-8")
    body = source.split("async def B3(notes):", 1)[1].split("\nasync def ", 1)[0]
    assert '"hand" in log' not in body
    assert "return passed" in body
