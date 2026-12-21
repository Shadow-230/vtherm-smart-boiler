"""I19.3: hot water that never ends is no draw for control (the owner's decision of 2026-12-06).

While hot water runs, control judges nothing a draw can explain: the guards leave the read-back
alone (``core.guards``), the hand-back's watch leaves a third value alone (``core.hand_back``),
"no sign the boiler heats" waits (``core.heat_sign``), and the comfort correction neither moves
nor counts heat flow (``core.controller``). A draw read where there is none keeps all of that
blind for as long as it lasts: another controller is never caught, the correction never moves.

Hot water is read from the boiler's "hot water active"; without it, from the flame burning while
the boiler's "heating active" is off. Either can read as an endless draw:

- "hot water active" stuck on: "hot water enabled" picked for it — the master's permission, on
  all the time —, or a stuck sensor;
- "heating active" stuck off while the burner heats the rooms: an entity the boiler never sets,
  or a stuck sensor — every burn then reads as hot water.

**A real draw is shorter than** ``STUCK_DRAW_S``: a full charge of a 200 l tank from 10 to 55 °C
is 200 * 45 * 1.163 Wh, about 10.5 kWh — about 30 min at 20 kW; 2 h is four times that (the
owner's confirmed threshold, ``plan-i19-wrong-input.md``). The same holds for a burn read as hot
water from the flame. A run read on without a break for longer is no draw for control until it ends:
the hot-water signal is then unknown — the flame and "heating active" tell, as when it is not
mapped —, and such a burn is unknown. A real draw or charge under 2 h is untouched.

**A run** starts at the first moment it is read on after it was last read off. A stretch unknown
or unavailable is no break — a signal that drops out now and then is still caught —; a reading
off ends it. Its start comes from the plugin's history of the signals (the recorder's states and
every change since), so a restart does not start it again where the recorder kept them.

**The warning** names the signal once a run is too long, and stays until the signal does the
other thing once: "hot water active" reads off, "heating active" reads on.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from .series import Series

HOUR = 3600.0
# A full charge of a 200 l tank from 10 to 55 °C: 200 * 45 * 1.163 Wh ≈ 10.5 kWh, about 30 min
# at 20 kW. Four times that (the owner's decision of 2026-12-06).
STUCK_DRAW_S = 2 * HOUR


@dataclass(frozen=True, slots=True)
class DrawHistory:
    """The signals' history a run's start is read from: "hot water active", the flame and
    "heating active" (an empty series where one is not mapped: always unknown)."""

    signal: Series[Any]
    flame: Series[Any]
    heating: Series[Any]


@dataclass(frozen=True, slots=True)
class DrawSeen:
    """Hot water now. ``dhw``: running (``None``: unknown); ``signal_stuck``: "hot water active"
    read on for longer than ``STUCK_DRAW_S``; ``heating_stuck``: the flame on while "heating
    active" read off for that long, with no hot-water signal to tell."""

    dhw: bool | None
    signal_stuck: bool = False
    heating_stuck: bool = False


def run_start(
    inputs: Sequence[Series[Any]],
    holds: Callable[[Sequence[Any]], bool | None],
    now: float,
) -> float | None:
    """When the run lasting to ``now`` began: the first moment ``holds`` was true after it was
    last false, by the inputs' values at each of their changes up to ``now``. ``holds`` gives
    ``None`` where it cannot tell — no break. ``None``: no run at ``now`` (false at the last
    moment it could tell, or never true)."""
    times = sorted({sample.t for series in inputs for sample in series if sample.t <= now})
    start: float | None = None
    for t in reversed(times):
        found = holds([series.value_at(t) for series in inputs])
        if found is False:
            break
        if found is True:
            start = t
    return start


def signal_on(values: Sequence[Any]) -> bool | None:
    """The hot-water signal read on; unknown where it is not a flag."""
    (value,) = values
    return value if isinstance(value, bool) else None


def burn_without_heating(values: Sequence[Any]) -> bool | None:
    """The flame on while "heating active" is off; the flame off or heating on ends it, and
    either unknown cannot tell."""
    flame, heating = values
    if flame is False or heating is True:
        return False
    if flame is True and heating is False:
        return True
    return None


def too_long(start: float | None, now: float) -> bool:
    """A run read on for longer than ``STUCK_DRAW_S``."""
    return start is not None and now - start > STUCK_DRAW_S


def judge_draw(
    signal: bool | None,
    flame: bool | None,
    heating: bool | None,
    now: float,
    history: DrawHistory | None = None,
) -> DrawSeen:
    """Hot water now: "hot water active" where it is known; else the flame on while "heating
    active" is off; otherwise unknown. With ``history`` — control's view —, a run read on for
    longer than ``STUCK_DRAW_S`` is no draw: the signal is then unknown, and such a burn too.
    The values are the readings now, each within its own age limit."""
    signal_stuck = (
        signal is True
        and history is not None
        and too_long(run_start((history.signal,), signal_on, now), now)
    )
    if signal is not None and not signal_stuck:
        return DrawSeen(signal)
    if flame is True and heating is False:
        if history is not None and too_long(
            run_start((history.flame, history.heating), burn_without_heating, now), now
        ):
            return DrawSeen(None, signal_stuck, heating_stuck=True)
        return DrawSeen(True, signal_stuck)
    return DrawSeen(None, signal_stuck)


def still_warned(shown: bool, stuck: bool, reading: bool | None, clears_on: bool) -> bool:
    """A stuck signal's warning: raised once its run is too long, kept until the signal reads
    ``clears_on`` once — "hot water active" off, "heating active" on. Unknown keeps it."""
    return stuck or (shown and reading is not clears_on)
