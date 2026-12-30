"""W64 (the owner's decisions of 2026-12-30): the boiler's own pause, its pump standing.

After a burn many boilers wait before they light again, while VT still calls for heat. On some the
pump stands for most of that wait: no warm water reaches the radiators, and "Gives no heat" says so
where the user switched it on. Told only: nothing in control reads it, and nothing is written.

The pause holds (R1) while control heats, hot water is known off, and the flame and the pump are
known off, the pump's signal believed; it has waited (R2) once it held for ``PAUSE_WAIT_S`` — a
start has a moment of its own with both off: fan, pump, ignition. Whether a room calls is asked
where the signal is made (``core.boiler_call.no_heat``). Not known is not "off": it ends the pause.

The pump's signal must earn belief (R5), as any binary sensor may be picked for it: right after a
burn for heating it reads on for ``OVERRUN_PROOF_S`` without a break with the flame known off — the
pump's overrun. A signal that follows the flame, or a threshold between "the pump alone" and
"burning", goes off with the flame and never earns it. A burn for heating is one control heated
in — VT's stop may have ended it — with hot water known off through it and since. Belief is lost
when the signal reads off for ``BELIEF_LOST_S`` in such a burn, until earned again. A boiler with
no overrun never earns it, and a circuit's pump that runs on after a burn does: the texts say to
pick the boiler's own.

During a hot-water draw nothing is judged for belief, either way, nor after it until
``DRAW_QUIET_S`` have passed and the signal has once read off, hot water known off: a tank's own
pump may run on for minutes, through a whole short burn for heating, and would pass for the
boiler's overrun. Not known is not "off" here either. Belief already earned stays. A burn that
began in this quiet and goes on after it is judged from then on.

The state is kept in memory only.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, StrEnum, auto

from .guards import DRAW_QUIET_S

# Provisional: no source names a number. The first covers a start; one that tells late only makes
# a zone algorithm add less, the safe side (W64-D1).
PAUSE_WAIT_S = 60.0  # the burner and the pump off together this long, where the signal was off
OVERRUN_PROOF_S = 30.0  # the pump seen on this long after the burner went out: believed
BELIEF_LOST_S = 60.0  # the pump read off this long while the burner heats: not believed


class BoilerPauses(StrEnum):
    """R8: whether the boiler's own pauses are told yet, for the user to see that it works."""

    WAITING_FOR_PUMP = "waiting_for_pump"  # the pump was not seen running on after a burn yet
    COUNTED = "counted"


@dataclass(frozen=True, slots=True)
class PauseSeen:
    """One step's inputs. ``heating``: control heats — it decides heating or its fallback, and
    writes. ``None``: not mapped, or not known now — the flame, the pump and hot water (``False``
    also for a boiler that heats none)."""

    heating: bool
    flame: bool | None = None
    pump: bool | None = None
    dhw: bool | None = None


class _Burn(Enum):
    """The burn going on, or the one whose overrun is being watched."""

    NONE = auto()
    HEATING = auto()  # control heated in it, hot water known off since it was first seen
    OTHER = auto()  # hot water ran or was not known in it: it judges nothing, until it is over


@dataclass(frozen=True, slots=True)
class PauseState:
    believed: bool = False  # the pump's signal earned belief (R5)
    holds: bool = False  # the pause holds now, but for the rooms' call (R1)
    waited: bool = False  # and has held for ``PAUSE_WAIT_S`` (R2)
    since: float | None = None  # when the pause began to hold
    burn: _Burn = _Burn.NONE
    overrun_since: float | None = None  # the pump on since the burn for heating went out
    pump_off_since: float | None = None  # the pump read off since, in a burn for heating
    draw_at: float | None = None  # hot water last seen
    off_since_draw: bool = False  # the pump read off since then, hot water known off


def _count_from(since: float | None, now: float) -> float:
    """A count's start: now where it begins, and anew after a clock set back."""
    return now if since is None or since > now else since


def _follow_burn(burn: _Burn, seen: PauseSeen, quiet: bool) -> _Burn:
    """The burn after this step. Out, one for heating stays only while its overrun may still be
    seen: any break ends that chance. Where the flame is not known the burn's end would not be
    seen, so it counts for nothing unless the flame is seen on again."""
    if seen.flame is False:
        overrun = seen.pump is True and seen.dhw is False and not quiet
        return _Burn.HEATING if burn is _Burn.HEATING and overrun else _Burn.NONE
    if seen.dhw is not False and (seen.flame is True or burn is not _Burn.NONE):
        return _Burn.OTHER
    if burn is _Burn.OTHER:
        return _Burn.OTHER
    if seen.flame is None:
        return _Burn.NONE
    return _Burn.HEATING if seen.heating else burn


def follow_boiler_pause(state: PauseState, seen: PauseSeen, now: float) -> PauseState:
    """One step of the module's rule."""
    draw_at = state.draw_at
    if seen.dhw is True or (draw_at is not None and draw_at > now):
        draw_at = now  # a draw now; one later than now counts as now (C9)
    off_since_draw = seen.dhw is not True and (
        state.off_since_draw or (seen.dhw is False and seen.pump is False)
    )
    quiet = draw_at is not None and (now - draw_at <= DRAW_QUIET_S or not off_since_draw)
    burn = _follow_burn(state.burn, seen, quiet)
    believed = state.believed
    overrun_since: float | None = None
    pump_off_since: float | None = None
    if burn is _Burn.HEATING and seen.flame is False:  # its overrun: the pump on
        overrun_since = _count_from(state.overrun_since, now)
        believed = believed or now - overrun_since >= OVERRUN_PROOF_S
    elif burn is _Burn.HEATING and seen.pump is False and not quiet:
        pump_off_since = _count_from(state.pump_off_since, now)
        believed = believed and now - pump_off_since < BELIEF_LOST_S
    # The quiet after a draw is for the belief alone: the pause needs hot water off only now.
    off = seen.flame is False and seen.pump is False and seen.dhw is False
    holds = believed and seen.heating and off
    since = _count_from(state.since, now) if holds else None
    return PauseState(
        believed=believed,
        holds=holds,
        waited=since is not None and now - since >= PAUSE_WAIT_S,
        since=since,
        burn=burn,
        overrun_since=overrun_since,
        pump_off_since=pump_off_since,
        draw_at=draw_at,
        off_since_draw=off_since_draw,
    )


def pauses_shown(state: PauseState) -> BoilerPauses:
    """R8: the attribute's value while the switch is on."""
    return BoilerPauses.COUNTED if state.believed else BoilerPauses.WAITING_FOR_PUMP
