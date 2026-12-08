"""CI's equal parts (``tests/parts.py``): every test in exactly one part, each file spread over
all of them, and a part named wrong refused instead of running nothing."""

from __future__ import annotations

import pytest

from tests.parts import parse_part, split_part


@pytest.mark.parametrize("count", [1, 2, 3, 4, 7])
@pytest.mark.parametrize("size", [0, 1, 3, 4, 5, 17, 100])
def test_the_parts_hold_every_test_once(count: int, size: int) -> None:
    items = [f"test_{i}" for i in range(size)]
    kept = [split_part(items, index, count)[0] for index in range(1, count + 1)]
    flat = [item for part in kept for item in part]
    assert sorted(flat) == sorted(items)
    assert len(flat) == len(set(flat))
    for index in range(1, count + 1):
        part, left = split_part(items, index, count)
        assert sorted(part + left) == sorted(items)
        assert not set(part) & set(left)


def test_a_file_spreads_over_every_part_in_its_order() -> None:
    """Consecutive tests (one file's) go to the parts in turn, so a heavy file weighs on each
    part alike, and each part keeps the collection's order."""
    items = [f"a{i}" for i in range(4)] + [f"b{i}" for i in range(8)]
    parts = [split_part(items, index, 4)[0] for index in range(1, 5)]
    assert parts == [
        ["a0", "b0", "b4"],
        ["a1", "b1", "b5"],
        ["a2", "b2", "b6"],
        ["a3", "b3", "b7"],
    ]
    assert max(map(len, parts)) - min(map(len, parts)) <= 1


@pytest.mark.parametrize(("spec", "expected"), [("1/4", (1, 4)), ("4/4", (4, 4)), ("1/1", (1, 1))])
def test_a_part_is_k_of_n(spec: str, expected: tuple[int, int]) -> None:
    assert parse_part(spec) == expected


@pytest.mark.parametrize("spec", ["0/4", "5/4", "1/0", "-1/4", "1", "1/4/2", "a/4", "", " 1/4"])
def test_a_wrong_part_is_refused(spec: str) -> None:
    with pytest.raises(pytest.UsageError):
        parse_part(spec)
