"""W68 (``docs/en/development/plans/plan-w68-failed-reads.md``): which of the plugin's reads failed
in this Home Assistant run, for the diagnostics file and for the assistants' tools to say that an
answer is incomplete.

A row says where, never whose: a place (a fixed code), the error's class, the plugin's own file and
line, how often, and the first and the last time. No text of the error is kept, as it may hold a
name or an entity's ID. Information only: control reads nothing of it.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

# The rows kept: the first ones, as the later ones often follow from them.
ROWS_MAX = 50


@dataclass(slots=True)
class FailedRead:
    """One error at one place: its class, where in the plugin, how often and when."""

    place: str
    error: str
    where: str | None
    count: int
    first: float
    last: float


class FailedReads:
    """The failed reads of one run, and the places whose last read failed."""

    def __init__(self) -> None:
        self._rows: dict[tuple[str, str, str | None], FailedRead] = {}
        self._counts: Counter[str] = Counter()
        self._failing: set[str] = set()
        self._logged: set[str] = set()  # of those, the ones the log has told

    def failed(
        self, place: str, error: str, where: str | None, now: float, *, to_log: bool = True
    ) -> bool:
        """Note a failed read; whether the log has told of none at the place since a read there
        worked. ``to_log`` false: the caller has a rule of its own for the log, so this one does not
        keep another error of the place out of it."""
        fresh = place not in self._logged
        if to_log:
            self._logged.add(place)
        self._failing.add(place)
        self._counts[place] += 1
        key = (place, error, where)
        row = self._rows.get(key)
        if row is not None:
            row.count += 1
            row.last = now
        elif len(self._rows) < ROWS_MAX:
            self._rows[key] = FailedRead(place, error, where, 1, now, now)
        return fresh

    def worked(self, place: str) -> None:
        """A read of the place worked: the next failure is told in the log again."""
        self._failing.discard(place)
        self._logged.discard(place)

    def failing(self, place: str) -> bool:
        """Whether the place's last read failed."""
        return place in self._failing

    def counts(self) -> Mapping[str, int]:
        """How often each place failed so far."""
        return dict(self._counts)

    def told(self) -> list[dict[str, Any]]:
        """The rows, by place and then as they came; times in seconds since the epoch."""
        return [
            {
                "place": row.place,
                "error": row.error,
                "where": row.where,
                "count": row.count,
                "first": row.first,
                "last": row.last,
            }
            for row in sorted(self._rows.values(), key=lambda row: row.place)
        ]
