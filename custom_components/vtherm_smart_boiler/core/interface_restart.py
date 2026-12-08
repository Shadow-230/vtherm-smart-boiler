"""A restart of the boiler's interface (I22.19, the owner's decision of 2026-12-08, after the
gateway's restart that day): the journal says it, and the breaks and the starts count the stop it
made and the start after it as that restart, apart from Home Assistant's own restarts.

**What a restart is.** Control's optional restart indicator shows one, by control's own rule
(``core.hand_back.restart_seen``, Q3.7): an uptime that falls, a restart counter that changes —
up, or down at its reset; a jump by more than one is one change — or a boot time that moves. A
change that shows one within ``QUIET_S`` of the last such change is the same restart: a counter
that goes back right after its rise (an old value sent again) is one restart, and an indicator
that changes all the time — a sensor picked by mistake — is one restart while it keeps changing,
not an entry every few seconds. The indicator unavailable, unknown, not a number or missing
shows no restart here: its own outage is a trace for control (``core.hand_back``). Back with
the value it had, nothing; back with another, the restart made meanwhile.

**The journal.** When the indicator showed it, and the seconds until control sent its commands
again: the first write that went through after it while control held the boiler. ``None`` where
control did not hold the boiler then, or let it go before writing again. Control sends nothing
because of the indicator: its next write comes as it would have. Not chosen (the owner,
2026-12-08): the commands at once on the indicator's rise — a gateway restarts seldom, and the
26–28 s its restart took are accepted.

**The stop it made.** A burn whose flame went out from ``BEFORE_S`` before a restart shown to
``AFTER_S`` after it was ended by that restart: the device going down, starting and coming back
on its link before the indicator is read; or the boiler noticing its lost commands, and the
device reporting the flame off after its own start. The breaks count such a break as the
restart's (``core.breaks``), after Home Assistant's own restarts, which come first; the starts
count the start that ends it as the restart's, unless VT's call came after the flame went out
(``core.starts``).

**Kept** as long as the rolling history, ``KEPT_MAX`` at most, the newest — like the plugin's
downtimes, in the last-run record with a copy in the entry's store (the coordinator).

Every window and bound here is the plugin's choice (provisional, K4). No Home Assistant
imports.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, replace

MIN = 60.0
QUIET_S = 10 * MIN  # a change within this of the last one is the same restart
BEFORE_S = 5 * MIN  # the flame out this long before the restart shown: the device's own restart
AFTER_S = MIN  # ... or this long after: the boiler noticing, the flame reported late
KEPT_MAX = 200  # the moments kept for the analyses, the newest
WAITING_MAX = 10  # the restarts waiting for control's commands, the newest


@dataclass(frozen=True, slots=True)
class RestartWatch:
    """What control follows of the restarts: when the indicator last showed one (the quiet
    counts from it), and the restarts waiting for its commands to go out again."""

    last: float | None = None
    waiting: tuple[float, ...] = ()


@dataclass(frozen=True, slots=True)
class Restarted:
    """A restart to journal: when the indicator showed it, and the seconds until control's
    commands went out again — ``None`` where they did not while control held the boiler."""

    at: float
    duration: float | None


def shown(watch: RestartWatch, at: float) -> tuple[RestartWatch, bool]:
    """The indicator showed a restart at ``at``: the watch, its quiet counted from ``at``, and
    whether it is a new restart — none shown within ``QUIET_S`` before it. A moment before the
    last one (the wall clock set back) cannot be told: it is a new restart."""
    last = watch.last
    new = last is None or at < last or at - last >= QUIET_S
    return replace(watch, last=at), new


def waiting_for_commands(
    watch: RestartWatch, at: float
) -> tuple[RestartWatch, tuple[Restarted, ...]]:
    """A new restart at ``at`` while control holds the boiler: it waits for control's next
    write. At most ``WAITING_MAX`` wait; the oldest beyond is given back to journal now, without
    a duration (writes failing for hours while the interface keeps restarting)."""
    waiting = (*watch.waiting, at)
    over = waiting[:-WAITING_MAX]
    return replace(watch, waiting=waiting[-WAITING_MAX:]), tuple(
        Restarted(moment, None) for moment in over
    )


def commands_sent(watch: RestartWatch, at: float) -> tuple[RestartWatch, tuple[Restarted, ...]]:
    """Control's write went through at ``at``: each restart waiting, with the seconds since it
    was shown — never below 0 (the wall clock set back)."""
    if not watch.waiting:
        return watch, ()
    done = tuple(Restarted(moment, max(0.0, at - moment)) for moment in watch.waiting)
    return replace(watch, waiting=()), done


def let_go(watch: RestartWatch) -> tuple[RestartWatch, tuple[Restarted, ...]]:
    """Control no longer holds the boiler — handed back, switched off, stopped — before writing
    again: each restart waiting, without a duration."""
    if not watch.waiting:
        return watch, ()
    return replace(watch, waiting=()), tuple(Restarted(moment, None) for moment in watch.waiting)


def made_the_stop(restarts: Iterable[float], off: float) -> bool:
    """Whether a restart shown made the flame go out at ``off``: from ``BEFORE_S`` before it to
    ``AFTER_S`` after it."""
    return any(moment - BEFORE_S <= off <= moment + AFTER_S for moment in restarts)


def kept(moments: Iterable[float], floor: float, now: float) -> list[float]:
    """The moments within ``[floor, now]`` — finite, each once, oldest first — ``KEPT_MAX`` at
    most, the newest."""
    found = sorted(
        {float(m) for m in moments if math.isfinite(m) and floor <= m <= now},
    )
    return found[-KEPT_MAX:]


def moments_from_stored(raw: object, floor: float, now: float) -> list[float] | None:
    """The moments as stored: a list of numbers, each read as ``kept`` keeps it — one that is
    not a number (a flag, a text, a list) is left out. ``None`` where it is not a list (missing,
    damaged, of another shape): the other copy is read."""
    if not isinstance(raw, list):
        return None
    numbers = [
        float(item) for item in raw if isinstance(item, int | float) and not isinstance(item, bool)
    ]
    return kept(numbers, floor, now)
