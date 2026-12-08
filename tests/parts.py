"""CI's equal parts of the tests (``--part K/N``, ``tests/conftest.py``).

CI runs the Home Assistant tests in N jobs side by side. Each takes every N-th test of the
collection, from the K-th: one file's tests sit together in the collection, so each file — a
heavy one too — spreads over every part, and a new test lands in a part without a list to keep.
Every pytest-xdist worker collects the same tests in the same order and so keeps the same ones.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

import pytest

_PART = re.compile(r"([1-9][0-9]*)/([1-9][0-9]*)")


def parse_part(spec: str) -> tuple[int, int]:
    """``"K/N"`` as (K, N), 1 ≤ K ≤ N; anything else stops the run before a test runs."""
    found = _PART.fullmatch(spec)
    if found is None or int(found[1]) > int(found[2]):
        raise pytest.UsageError(f"--part takes K/N with 1 <= K <= N, not {spec!r}")
    return int(found[1]), int(found[2])


def split_part[T](items: Sequence[T], index: int, count: int) -> tuple[list[T], list[T]]:
    """Part ``index`` of ``count`` (from 1): the tests it runs and the ones it leaves to the
    other parts, both in the collection's order."""
    kept: list[T] = []
    left: list[T] = []
    for position, item in enumerate(items):
        (kept if position % count == index - 1 else left).append(item)
    return kept, left
