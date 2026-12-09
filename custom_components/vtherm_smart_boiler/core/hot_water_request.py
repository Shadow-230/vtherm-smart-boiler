""" "Heat hot water now" as a request (I22.1, the owner's decisions of 2026-12-08).

A press asks; the user's own automation acts on the request — raising a setpoint through the
user's entity, an interface's own one-time charge, whatever the user's boiler needs —; the
plugin watches what the boiler does and says so. Nothing here writes to the boiler.

- **States.** Off; on, with the moment it was asked; and the outcome of the last request — the
  charge started (when), no charge within the limit, not known, or cut short by a stop.
- **A press is refused**, with its reason, where the boiler type heats no hot water, a request
  is already on, or the boiler already charges: "hot water active" on, within its 2-hour rule
  (``core.stuck_draw``: a run read on for longer is stuck, so not known).
- **The request goes off** when "hot water active" turns on (the charge started), or after
  ``LIMIT_S`` (the owner, 2026-12-08): then "no charge" where the signal reads off, else
  unknown — without a hot-water signal, or with one unavailable, stale or stuck. The plugin
  clears it itself: an automation never has to turn it off, and it never stays on.
- **A restart** never turns it on again: a request the last run left on comes back off, cut
  short by a stop.
- **Every end is told once** (I25.1, J4's L51): the change from on to off — the charge, the
  limit, a stop, or a start that finds one left on — and nothing else, so an automation needs one
  trigger, whatever ended the request (``ended``).

Times are Unix seconds. The limit is counted by the runner on Home Assistant's monotonic clock,
so a clock set back during a request neither shortens nor stretches it; here, no end, charge or
time to the charge falls before the press. Pure: no Home Assistant imports.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .stuck_draw import too_long

LIMIT_S = 300.0  # the owner, 2026-12-08: 5 minutes for the charge to start


class Refusal(StrEnum):
    """Why a press is refused now, told in plain words by the page and the action."""

    NO_HOT_WATER = "no_hot_water"  # the boiler type heats no hot water
    ALREADY_ON = "already_on"
    CHARGING = "charging"  # "hot water active" on, within its 2-hour rule


class Outcome(StrEnum):
    """How the last request ended."""

    CHARGE_STARTED = "charge_started"
    NO_CHARGE = "no_charge"  # the limit passed with "hot water active" read off
    UNKNOWN = "unknown"  # the limit passed with no hot-water signal to tell
    CUT_BY_STOP = "cut_by_stop"  # the plugin stopped, or Home Assistant, while it was on


@dataclass(frozen=True, slots=True)
class Last:
    """The last request: when it was asked and ended, how, and when the charge started (only
    for ``CHARGE_STARTED``)."""

    asked_at: float
    ended_at: float
    outcome: Outcome
    charge_at: float | None = None

    def view(self) -> dict[str, Any]:
        return {
            "asked_at": self.asked_at,
            "ended_at": self.ended_at,
            "outcome": self.outcome.value,
            "charge_at": self.charge_at,
        }


@dataclass(frozen=True, slots=True)
class RequestState:
    """The request now: on while ``asked_at`` is set; ``last``: how the one before ended."""

    asked_at: float | None = None
    last: Last | None = None

    @property
    def on(self) -> bool:
        return self.asked_at is not None


def until(state: RequestState) -> float | None:
    """When the request on now goes off at the latest; ``None`` while off."""
    return None if state.asked_at is None else state.asked_at + LIMIT_S


def refusal(*, heats_hot_water: bool, on: bool, charging: bool | None) -> Refusal | None:
    """Why a press is refused now, the first reason found; ``None``: it is taken. ``charging``:
    "hot water active" within its 2-hour rule (``signal_now``), ``None`` where not known — no
    reason to refuse."""
    if not heats_hot_water:
        return Refusal.NO_HOT_WATER
    if on:
        return Refusal.ALREADY_ON
    if charging is True:
        return Refusal.CHARGING
    return None


def press(
    state: RequestState, *, now: float, heats_hot_water: bool, charging: bool | None
) -> tuple[RequestState, Refusal | None]:
    """A press at ``now``: the request on from ``now``, the last outcome kept; or, refused, the
    state as it was with the reason."""
    refused = refusal(heats_hot_water=heats_hot_water, on=state.on, charging=charging)
    if refused is not None:
        return state, refused
    return RequestState(asked_at=now, last=state.last), None


def _end(
    state: RequestState, now: float, outcome: Outcome, *, latest: float | None = None
) -> RequestState:
    """The request on ended at ``now`` with ``outcome`` — never before the press, and never
    after ``latest`` where given."""
    asked_at = state.asked_at
    if asked_at is None:
        return state
    ended_at = max(now, asked_at)
    if latest is not None:
        ended_at = min(ended_at, latest)
    charge_at = ended_at if outcome is Outcome.CHARGE_STARTED else None
    return RequestState(last=Last(asked_at, ended_at, outcome, charge_at))


def charge_seen(state: RequestState, now: float) -> RequestState:
    """ "Hot water active" turned on at ``now``: the charge started; the request goes off."""
    return _end(state, now, Outcome.CHARGE_STARTED)


def at_limit(
    state: RequestState, now: float, *, charging: bool | None, mapped: bool
) -> RequestState:
    """``LIMIT_S`` passed: the request goes off — the charge started where "hot water active"
    reads on at this last look, no charge where it reads off, else unknown (``mapped``: a
    hot-water signal is picked at all)."""
    if charging is True:
        outcome = Outcome.CHARGE_STARTED
    elif charging is False and mapped:
        outcome = Outcome.NO_CHARGE
    else:
        outcome = Outcome.UNKNOWN
    return _end(state, now, outcome)


def cut_by_stop(state: RequestState, now: float) -> RequestState:
    """The plugin stops while the request is on: it goes off, cut short."""
    return _end(state, now, Outcome.CUT_BY_STOP)


def restored(state: RequestState, now: float) -> RequestState:
    """What a start makes of the stored state: a request the last run left on — Home Assistant
    cut off — comes back off, cut short by a stop that came by the limit at the latest."""
    if state.asked_at is None:
        return state
    return _end(state, now, Outcome.CUT_BY_STOP, latest=state.asked_at + LIMIT_S)


def ended(before: RequestState, after: RequestState) -> Last | None:
    """The end a change of state makes, told once: how the request on ``before`` ended where it
    is off ``after`` — the charge, the limit, a stop, or a start's ``restored``; ``None`` for any
    other change: a press, a refusal, an end of a request already off."""
    if before.on and not after.on:
        return after.last
    return None


def duration_to_charge(last: Last | None) -> float | None:
    """The seconds from the press to the charge's start, never below 0; ``None`` without a
    charge."""
    if last is None or last.charge_at is None:
        return None
    return max(0.0, last.charge_at - last.asked_at)


def signal_now(reading: bool | None, run_start: float | None, now: float) -> bool | None:
    """ "Hot water active" now within its 2-hour rule: a reading on since ``run_start`` for
    longer than ``core.stuck_draw.STUCK_DRAW_S`` is stuck — not known; ``None`` where the
    reading is not known (not mapped, unavailable or stale)."""
    if reading is True and too_long(run_start, now):
        return None
    return reading


# -- the store ---------------------------------------------------------------------------------


def state_to_stored(state: RequestState) -> dict[str, Any]:
    last = state.last
    return {"asked_at": state.asked_at, "last": None if last is None else last.view()}


def _time(value: object) -> float | None:
    """A finite number; ``None`` for anything else — text, a flag, NaN, infinity."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _last(raw: object) -> Last | None:
    if not isinstance(raw, Mapping):
        return None
    asked_at, ended_at = _time(raw.get("asked_at")), _time(raw.get("ended_at"))
    outcome = raw.get("outcome")
    if asked_at is None or ended_at is None or not isinstance(outcome, str):
        return None
    if outcome not in Outcome._value2member_map_:
        return None
    kind = Outcome(outcome)
    stored_charge = raw.get("charge_at")
    charge_at = _time(stored_charge)
    if stored_charge is not None and charge_at is None:
        return None  # a charge time of the wrong type: the record cannot be read
    if kind is Outcome.CHARGE_STARTED and charge_at is None:
        return None  # a started charge without its moment
    # Mixed up: a charge time beside another outcome is dropped.
    return Last(asked_at, ended_at, kind, charge_at if kind is Outcome.CHARGE_STARTED else None)


def state_from_stored(raw: object) -> RequestState:
    """The stored state; what cannot be read is nothing: never a request on from a damaged
    store, never an outcome no version names."""
    if not isinstance(raw, Mapping):
        return RequestState()
    return RequestState(asked_at=_time(raw.get("asked_at")), last=_last(raw.get("last")))
