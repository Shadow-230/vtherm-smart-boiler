"""What the removed built-in "heat now" still owes (I22.4, the owner's decisions of 2026-12-08).

The built-in run (I14.21) raised the hot-water setpoint through the user's own entity and put it
back, keeping the value to put back in its store before each raise. It is gone: the first start
of the new version finishes what that store still owes before the store goes, so a raised
setpoint is never left behind.

- Where the user's entity still shows the raised value — or shows the original while the
  boiler's confirmed setpoint still holds the raise —, the stored value is written back once,
  and checked against the boiler's confirmed setpoint (``back``).
- Where it shows the original, nothing is owed; where it shows another value, the user set it
  since: it is left as set.
- Where the entity is away, nothing can be judged or written: it is looked at again when it
  comes back.
- With no write left — this version's one write made, or the old run's ``RETURN_TRIES`` spent —
  nothing more is written, and a repair names the value to set by hand; it goes once the value
  is seen back.

Pure: no Home Assistant imports. Temperatures in °C; the record keeps the values in the entity's
own unit too.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

# The old run's own values (I14.21), kept for what it owes.
TOLERANCE_K = 0.5  # a value matched within 0.5 K, as the Boiler page's own check
CONFIRM_WAIT_S = 120.0  # the boiler's confirmation awaited 2 minutes
RETURN_TRIES = 3  # the old run's tries in all: once spent, nothing more is written
ISSUE_AFTER_S = 300.0  # the entity away this long: the repair names the value


@dataclass(frozen=True, slots=True)
class Owed:
    """A setpoint the old run left to put back: the user's entity, the value it had and the
    raise — in the entity's unit then (``unit``) and in °C —, the old run's tries, and
    ``written``: this version's one write is made."""

    entity_id: str
    original: float
    raised: float
    original_c: float
    raised_c: float
    unit: str | None
    tries: int = 0
    written: bool = False


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def read_owed(data: object) -> tuple[Owed | None, bool]:
    """The return the old store owes, and whether the store could be read: ``(None, True)``
    where it owes none, ``(None, False)`` where it — or its record — cannot be read."""
    if not isinstance(data, Mapping):
        return None, False
    pending = data.get("pending")
    if pending is None:
        return None, True
    if not isinstance(pending, Mapping):
        return None, False
    entity = pending.get("entity_id")
    numbers = [_number(pending.get(k)) for k in ("original", "raised", "original_c", "raised_c")]
    if not isinstance(entity, str) or not entity:
        return None, False
    original, raised, original_c, raised_c = numbers
    if original is None or raised is None or original_c is None or raised_c is None:
        return None, False
    unit = pending.get("unit")
    tries = _number(pending.get("tries"))
    written = pending.get("written")
    return (
        Owed(
            entity,
            original,
            raised,
            original_c,
            raised_c,
            unit if isinstance(unit, str) else None,
            max(0, int(tries)) if tries is not None else 0,
            # A flag that cannot be read counts as a write made: nothing more is written.
            written is not None and written is not False,
        ),
        True,
    )


def owed_to_stored(owed: Owed) -> dict[str, Any]:
    """The record as the old store keeps it, with this version's ``written``."""
    return {
        "entity_id": owed.entity_id,
        "original": owed.original,
        "raised": owed.raised,
        "original_c": owed.original_c,
        "raised_c": owed.raised_c,
        "unit": owed.unit,
        "tries": owed.tries,
        "written": owed.written,
    }


class Step(StrEnum):
    """What a start does with what it finds."""

    WRITE = "write"  # still raised: the stored value written back, once
    DONE = "done"  # back: nothing is owed any more
    LEFT = "left"  # the user set another value since: left as set
    WAIT = "wait"  # the entity away: looked at again when it comes back
    NAME = "name"  # still raised with no write left: the repair names the value


def _near(value: float | None, target: float) -> bool:
    return value is not None and abs(value - target) <= TOLERANCE_K


def step(control: float | None, confirmed: float | None, owed: Owed) -> Step:
    """What is done with the user's entity (``control``) and the boiler's confirmed setpoint
    as they show now, both in °C."""
    if control is None:
        return Step.WAIT
    if _near(control, owed.original_c):
        if not _near(confirmed, owed.raised_c):
            return Step.DONE
    elif not _near(control, owed.raised_c):
        return Step.LEFT
    if owed.written or owed.tries >= RETURN_TRIES:
        return Step.NAME
    return Step.WRITE


def back(
    control: float | None, confirmed: float | None, original: float, *, confirmed_mapped: bool
) -> bool:
    """Whether the original is back after the write: the boiler confirms it — or, with no
    confirmed setpoint picked, the user's entity shows it."""
    return _near(confirmed if confirmed_mapped else control, original)
