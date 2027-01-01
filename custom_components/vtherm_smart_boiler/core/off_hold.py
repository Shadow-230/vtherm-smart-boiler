"""I26: the hold of VT's "off" — how long it lasts, from the installation's own data (the owner's
decisions of 2026-12-09, ``docs/en/development/plans/plan-i26-off-hold.md``).

VT's central boiler drops at a TPI cycle's boundary, as one room's valve closes just before
another's opens; control holds its "off" a while (I12.23, I17.1) — only while heat flows, so the
hold never lights the burner where the flame is known (I26.1, ``core.controller.follow_vt``).
How long it lasts is worked out here (I26.2), each value provisional (K4):

- **Samples.** From the history the monitor keeps (``core.history.History``), over the last
  ``WINDOW_S``: each "off" of VT's helper (on → off) at which heat flowed — the flame burning
  without hot water (S-24). Its **return** is the helper's next "on" less VT's activation delay as
  configured (0 where VT has none), never below 0: when the rooms called again. A return within
  ``RETURN_WITHIN_S`` counts as one; a later one, or none, is a true stop. An "off" where the
  helper's state, the flame or hot water was not known — at the "off", or before the history
  tells whether the rooms called again — is no sample, nor one too recent to tell.
- **Beside the plugin's own holds** (W61, the cut-off's too). An "off" the plugin made — it kept
  wanted heat back at it, or within ``HOLD_BEFORE_S`` before — is no sample. At any other, the
  rooms called again also where the plugin began to keep wanted heat back after it, a relay's
  opening waited for included, the helper staying off by the plugin's word: the earlier of the two
  is the return, VT's delay not in it. Only after a quiet, though — control's recorded state idle
  and no wanted heat kept back for ``core.history.QUIET_LEAST_S`` —: a hold that begins as the
  burn ends, after this very hold of VT's "off" say, goes on with a call that never ended, and is
  no return. In the least pause after heating (W4) no such quiet is asked for after a step of it
  with nobody wanting heat, which proves that the call had ended; but a circuit run by other
  automation asking there alone is no return, as it is no call of VT's. A hold of nothing wanted is
  no return either. Where control's state is not known the helper alone tells.
- **The length** (``target``): ``DEFAULT_HOLD_S`` with fewer than ``MIN_SAMPLES`` samples, and
  wherever VT's delay is not known (the returns cannot then be told from VT's own wait);
  returns in at least ``RETURNS_SHARE`` of the samples (1 in 3): the ``PERCENTILE`` of the
  returns, rounded up to ``ROUND_S``, within ``MIN_HOLD_S`` to ``MAX_HOLD_S``; returns in fewer
  (the owner's decision of 2026-12-09): no hold (``NO_HOLD_S``) where VT has an activation delay
  — VT cannot come back sooner than its delay, so a short hold only burns gas —, and
  ``MIN_HOLD_S`` where it has none — VT may drop for a few seconds and come back.
- **How it moves** (``follow``): worked out at the start and once a day; the hold in force moves
  at most ``DAY_STEP_S`` a day toward the length worked out — from the default at first —, so one
  odd day cannot swing it.

The hold through VT's activation delay (I23) keeps its own bound: VT's delay and 30 s
(``core.controller.VT_DELAY_MARGIN_S``). Nothing here acts: control reads the hold in force.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any

from .history import History
from .series import Sample
from .signals import Signal

DAY = 86400.0
# The hold until the installation's data tell more (I12.23, I17.1: the owner's "agreed to 2 min"
# of 2026-12-03, from J4 on the simulator, where VT had no activation delay and came back within
# seconds to a minute at its cycles' boundaries), and wherever VT's delay is not known.
DEFAULT_HOLD_S = 120.0
# The shortest hold: VT's drops of 0.1–27 s at a cycle's boundary (J4 on qas 01ef0a6, F24: the
# 30 s of I12.23) are still bridged — the hold where it seldom pays and VT has no activation
# delay, and the least a learned hold is.
MIN_HOLD_S = 30.0
# No hold: VT's "off" followed at once — where the hold seldom pays and VT has an activation
# delay, it cannot come back sooner than that delay (the owner's decision of 2026-12-09: with VT's
# delay of 120 s only a small share of the offs saw the rooms call again within minutes, and a
# hold costs gas at every "off" where stopping at once costs burner starts).
NO_HOLD_S = 0.0
# The longest: a return later than this is a true stop (``RETURN_WITHIN_S``); a boiler's
# anti-cycling wait is 3 min with most makers (``core.alarms``), so a longer hold saves no start.
MAX_HOLD_S = 180.0
RETURN_WITHIN_S = MAX_HOLD_S
HOLD_BEFORE_S = 10.0  # W61: a hold of the plugin's own this soon before the "off" caused it
# Fewer samples than this tell too little: three a day over a week.
MIN_SAMPLES = 20
# Returns in at least this share of the samples — 1 in 3 — and the hold pays; in fewer it seldom
# bridges a gap, and its cost — heating on after the rooms stopped calling — comes at nearly every
# stop (the owner's decision of 2026-12-09, replacing the plan's 10 %).
RETURNS_SHARE = 1 / 3
# The share of the returns the hold bridges: four in five — the slow fifth are as good as stops.
PERCENTILE = 0.8
ROUND_S = 10.0  # the hold in whole tens of seconds, rounded up
DAY_STEP_S = 30.0  # the most the hold moves in a day
WINDOW_S = 7 * DAY  # the samples' days: a week, every weekday once
# VT's activation delay at most, as VT's form takes it (0–600 s in steps of 10; VT 10.4.0 to
# 13.0.0 ``config_schema.py``): a larger value read is mixed-up input.
VT_DELAY_MAX_S = 600.0


class HoldSource(StrEnum):
    """Where the hold's length comes from — the rule it last moved by (the default's at
    first)."""

    DEFAULT = "default"  # too few samples, or VT's delay not known
    LEARNED = "learned"  # the returns' percentile
    MINIMUM = "minimum"  # returns seldom, VT without an activation delay: 30 s
    NONE = "none"  # returns seldom, VT with an activation delay: no hold


@dataclass(frozen=True, slots=True)
class Evidence:
    """What the history told at a working-out: the samples (VT's offs at which heat flowed,
    told), the returns among them, the returns' ``PERCENTILE`` in seconds, and VT's delay they
    were told with (``None``: not known — nothing is told then)."""

    samples: int = 0
    returns: int = 0
    percentile_s: float | None = None
    delay_s: float | None = None

    @property
    def share(self) -> float | None:
        """The returns' share of the samples; ``None`` without a sample."""
        return self.returns / self.samples if self.samples else None


@dataclass(frozen=True, slots=True)
class OffHold:
    """The hold in force (``hold_s``), the rule it follows (``source``), the length it moves
    toward (``target_s``), when it last moved (``moved_at``; ``None``: never) and the evidence
    of the last working-out."""

    hold_s: float = DEFAULT_HOLD_S
    source: HoldSource = HoldSource.DEFAULT
    target_s: float = DEFAULT_HOLD_S
    moved_at: float | None = None
    evidence: Evidence = field(default_factory=Evidence)

    def to_stored(self) -> dict[str, Any]:
        """What survives a restart: the hold, its rule, its target and when it last moved; the
        evidence is worked out again at the start."""
        return {
            "hold_s": self.hold_s,
            "source": self.source.value,
            "target_s": self.target_s,
            "moved_at": self.moved_at,
        }

    @classmethod
    def from_stored(cls, raw: object) -> OffHold:
        """The hold ``to_stored`` wrote; anything that cannot be read — a hold or target outside
        ``NO_HOLD_S`` to ``MAX_HOLD_S``, not a finite number, an unknown rule, a moment that is
        no finite number — starts again from the default."""
        if not isinstance(raw, Mapping):
            return cls()
        hold, target = _length(raw.get("hold_s")), _length(raw.get("target_s"))
        source = raw.get("source")
        moved = raw.get("moved_at")
        if hold is None or target is None or not isinstance(source, str):
            return cls()
        if source not in HoldSource._value2member_map_:
            return cls()
        if moved is not None and not _finite(moved):
            return cls()
        return cls(hold, HoldSource(source), target, None if moved is None else float(moved))


def hold_in_force(value: object) -> float:
    """The hold control applies (``core.controller.follow_vt``): ``value`` within ``NO_HOLD_S``
    to ``MAX_HOLD_S`` — a hold moving 30 s a day toward none passes below ``MIN_HOLD_S`` —; the
    default where it is no finite number (mixed-up input). Never a hold without end."""
    if not _finite(value):
        return DEFAULT_HOLD_S
    return min(MAX_HOLD_S, max(NO_HOLD_S, float(value)))  # type: ignore[arg-type]


def known_delay(delay_s: object) -> float | None:
    """VT's activation delay as configured, where it can tell the returns: a finite number from
    0 to ``VT_DELAY_MAX_S``; ``None`` otherwise — not known, or mixed-up input."""
    if not _finite(delay_s):
        return None
    delay = float(delay_s)  # type: ignore[arg-type]
    return delay if 0.0 <= delay <= VT_DELAY_MAX_S else None


def evidence(history: History, delay_s: object, now: float, *, has_dhw: bool = True) -> Evidence:
    """The samples of the last ``WINDOW_S`` up to ``now`` and their returns (module docstring).
    ``has_dhw``: the boiler heats hot water — without, hot water is known never to run. With VT's
    delay not known nothing is told. Samples later than ``now`` (the wall clock set back) are
    left out."""
    delay = known_delay(delay_s)
    if delay is None:
        return Evidence()
    called = list(history.vt_called)
    start = now - WINDOW_S
    returns: list[float] = []
    samples = 0
    for index in range(1, len(called)):
        off = called[index]
        if off.value is not False or called[index - 1].value is not True:
            continue
        if not start <= off.t < now or not _heat_flowed(history, off.t, has_dhw):
            continue
        if history.kept_back_within(off.t - HOLD_BEFORE_S, math.nextafter(off.t, math.inf)):
            continue  # the plugin's own word, not VT's
        back = _return(called, index, delay, now)
        held = _held_again(history, called, index, now)
        if held is not None:
            back = held if back is None else min(back, held)
        if back is None:
            continue  # not told: unknown, or too recent
        samples += 1
        if back <= RETURN_WITHIN_S:
            returns.append(back)
    return Evidence(samples, len(returns), _percentile(returns), delay)


def target(found: Evidence) -> tuple[float, HoldSource]:
    """The length the evidence gives, and its rule (module docstring)."""
    if found.delay_s is None or found.samples < MIN_SAMPLES:
        return DEFAULT_HOLD_S, HoldSource.DEFAULT
    # At least 1 in 3: a share of exactly a third is enough (a float's noise left out).
    seldom = found.returns < RETURNS_SHARE * found.samples - 1e-9
    if seldom or found.percentile_s is None:
        if found.delay_s > 0:
            return NO_HOLD_S, HoldSource.NONE
        return MIN_HOLD_S, HoldSource.MINIMUM
    rounded = math.ceil(round(found.percentile_s, 1) / ROUND_S) * ROUND_S
    return min(MAX_HOLD_S, max(MIN_HOLD_S, rounded)), HoldSource.LEARNED


def due(hold: OffHold, now: float) -> bool:
    """The hold may move: never moved, a day since it last did, or that moment later than now —
    the wall clock set back (C9)."""
    at = hold.moved_at
    return at is None or at > now or now - at >= DAY


def follow(hold: OffHold, found: Evidence, now: float) -> OffHold:
    """The hold after a working-out at ``now``: the length the evidence gives, toward which the
    hold in force moves at most ``DAY_STEP_S`` where it is due (``due``), following that
    length's rule; else it stays with its rule, the evidence and the length it will move toward
    told anew."""
    length, source = target(found)
    if not due(hold, now):
        return replace(hold, target_s=length, evidence=found)
    step = max(-DAY_STEP_S, min(DAY_STEP_S, length - hold.hold_s))
    return OffHold(hold_in_force(hold.hold_s + step), source, length, now, found)


def _return(called: Sequence[Sample[Any]], index: int, delay: float, now: float) -> float | None:
    """The return of the "off" at ``called[index]``: the next "on" less ``delay``, not below 0;
    past ``RETURN_WITHIN_S`` for a true stop — the helper known off beyond it. ``None`` where the
    history cannot tell: the helper unknown, or the "off" too recent, before the rooms could have
    called again."""
    off = called[index].t
    for later in called[index + 1 :]:
        if later.t >= now:
            break  # later than now: the wall clock set back
        if later.value is False:
            continue  # the same "off" (duplicated points)
        if later.value is True:
            return max(0.0, later.t - off - delay)
        # Unknown from ``later.t``: told only where the helper was known off beyond the window.
        return _stop(later.t - off, delay)
    return _stop(now - off, delay)


def _held_again(
    history: History, called: Sequence[Sample[Any]], index: int, now: float
) -> float | None:
    """W61: how long after the "off" at ``called[index]`` the plugin kept wanted heat back again,
    the call having ended (``History.wanted_held_again``), the helper known off until then;
    ``None`` where it did not within ``RETURN_WITHIN_S``."""
    off = called[index].t
    changed = next((s.t for s in called[index + 1 :] if s.value is not False), now)
    last = math.nextafter(off + RETURN_WITHIN_S, math.inf)
    wanted = history.wanted_held_again(off, min(changed, now, last))
    return None if wanted is None else wanted - off


def _stop(known_off_s: float, delay: float) -> float | None:
    """A true stop where the helper was known off longer than VT's delay and the window; else
    not told."""
    return math.inf if known_off_s > delay + RETURN_WITHIN_S else None


def _heat_flowed(history: History, t: float, has_dhw: bool) -> bool:
    """Heat flowed at ``t`` (S-24): the flame known burning and hot water known not to run."""
    if _flag(history.signal(Signal.FLAME).value_at(t)) is not True:
        return False
    return _hot_water(history, t, has_dhw) is False


def _hot_water(history: History, t: float, has_dhw: bool) -> bool | None:
    """Hot water at ``t``, the flame burning: never for a boiler without; its own signal where
    known; else heating's — "heating active" off is hot water (as ``core.cycles`` tells a burn);
    otherwise not known."""
    if not has_dhw:
        return False
    running = _flag(history.signal(Signal.DHW_ACTIVE).value_at(t))
    if running is not None:
        return running
    heating = _flag(history.signal(Signal.CH_ACTIVE).value_at(t))
    return None if heating is None else not heating


def _percentile(values: Sequence[float]) -> float | None:
    """The ``PERCENTILE`` of ``values`` by the nearest rank: a value that was seen, never one
    between two; ``None`` without values."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(PERCENTILE * len(ordered)) - 1)]


def _flag(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _finite(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def _length(value: object) -> float | None:
    """A stored length: a finite number from ``NO_HOLD_S`` to ``MAX_HOLD_S``."""
    if not _finite(value):
        return None
    length = float(value)  # type: ignore[arg-type]
    return length if NO_HOLD_S <= length <= MAX_HOLD_S else None
