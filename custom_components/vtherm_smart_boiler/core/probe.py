"""The probe: does a boiler that shows warmer water than asked hold its own lowest water, or does
another controller write to it (W32, Q2 and "After the approval"; the owner, 2026-12-24)?

No published way was found to tell the two apart, so this one is the plugin's own. Two degrees more
than what the boiler shows is asked for once, for two minutes: a boiler at its own lowest water
follows, another controller does not. Then the plugin asks for its own request again: a boiler
that goes back to the earlier value and keeps it for two minutes has that value as its lowest
water; one that shows the request, two steps running, has none.

Each of the two phases lasts five minutes at most from its first send, whatever fails meanwhile. A
write of the warmer value that does not go through ends the probe at the next step, without a
verdict: the plugin's own request is never kept waiting behind it.

This module is the probe's own state machine and its sums, without a clock and without writes. The
setpoint's guard (``core.guards``) decides when a probe is made, sends its value, and acts on what
comes out of it. What is looked at is the setpoint the boiler reports, never the water's measured
temperature. A reading of 0 and a missing one say nothing: the next real one decides.
"""

from __future__ import annotations

import math
from collections.abc import Collection
from dataclasses import dataclass, replace
from enum import StrEnum

from .limits import on_grid

DAY = 86400.0
HOUR = 3600.0
# More than the read-back's tolerance (0.5 °C), with room for a boiler that rounds its setpoint.
PROBE_K = 2.0
# What the entity's grid must leave of it: above twice that tolerance, or a reading of the earlier
# value would pass for the one sent. A step of 1 °C, the coarsest allowed, always leaves more.
PROBE_LEAST_K = 1.0
PROBE_WAIT_S = 120.0  # looked at from here on: the time a write has to show
PROBE_LONGEST_S = 300.0  # no real reading until then: no verdict; the return's end likewise
PROBE_STEPS = 2  # steps running that must show the value sent, or the request on the return
PROBE_RETURN_S = 120.0  # the earlier value held this long, our request not showing: accepted
# An accepted lowest water may rise by this much in all within this time (the owner, 2026-12-24):
# otherwise another controller could raise the water step by step up to the limit unseen.
ACCEPT_K = 2.0
ACCEPT_WINDOW_S = HOUR
PROBES_MOST = 3  # ... within this time; the number is ours, no source
PROBES_WINDOW_S = DAY
_ZERO_K = 0.05  # a reading this close to 0 is a 0
_FLOAT_K = 1e-6  # float noise at a bound


class ProbePhase(StrEnum):
    RAISED = "raised"  # the warmer value is being asked for
    RETURNING = "returning"  # the plugin's own request is, again


class ProbeVerdict(StrEnum):
    FOLLOWED = "followed"  # the boiler took the warmer value: the return comes next
    NOT_FOLLOWED = "not_followed"  # it did not: another controller, or a boiler that takes none
    ACCEPTED = "accepted"  # back at the earlier value: the boiler's own lowest water
    REQUEST_SHOWN = "request_shown"  # it shows the request: it has no such lowest water
    NO_VERDICT = "no_verdict"  # nothing to judge by in time


@dataclass(frozen=True, slots=True)
class Probe:
    phase: ProbePhase
    value: float  # what was sent
    shown: float  # what the boiler showed before
    request: float  # what the plugin asked for when the probe began
    started_at: float
    # Not counted among the day's: the move it looks into was first seen after the plugin had
    # asked for warmer water than it, so the boiler's lowest water may have moved unseen.
    counted: bool = True
    steps: int = 0  # steps running that show the value sent; on the return, the request
    taken: bool = False  # the value sent has shown
    returned_at: float | None = None  # when the request went out again
    held_since: float | None = None  # the earlier value shown again, since

    def clamped(self, now: float) -> Probe:
        """Its moments no later than now (the wall clock set back, C9)."""
        returned, held = self.returned_at, self.held_since
        return replace(
            self,
            started_at=min(self.started_at, now),
            returned_at=None if returned is None else min(returned, now),
            held_since=None if held is None else min(held, now),
        )

    def returning(self, now: float) -> Probe:
        """The plugin's own request goes out again."""
        phase = ProbePhase.RETURNING
        return replace(self, phase=phase, steps=0, returned_at=now, held_since=None)

    def late(self, now: float) -> bool:
        """Its phase has lasted ``PROBE_LONGEST_S`` since the first send, whatever failed since."""
        since = self.started_at if self.returned_at is None else self.returned_at
        return now - since >= PROBE_LONGEST_S


def _near(a: float, b: float, tolerance: float) -> bool:
    return abs(a - b) <= tolerance


def probe_value(
    shown: float, step_k: float, highest: float | None, base: float = 0.0
) -> float | None:
    """What a probe sends: ``PROBE_K`` above what the boiler shows, on the entity's grid —
    ``base`` plus steps, as every setpoint written (``limits.on_grid``). ``None``: no probe — it
    would pass the highest water allowed, or the entity's own maximum in it; that is not known;
    or no grid value far enough above what is shown fits below it."""
    if highest is None or not math.isfinite(highest) or not math.isfinite(shown):
        return None
    top = highest + _FLOAT_K
    wanted = shown + PROBE_K
    if wanted > top:
        return None
    gridded = math.isfinite(step_k) and step_k > 0 and math.isfinite(base)
    value = on_grid(wanted, step_k if gridded else 0.0, base, None, top)
    return value if value is not None and value - shown > PROBE_LEAST_K else None


def follow_raised(
    probe: Probe, read_back: float | None, now: float, tolerance: float
) -> tuple[Probe, ProbeVerdict | None]:
    """A step while the warmer value is asked for. The value sent must show two steps running,
    looked at from two minutes on; the earlier value back after ours has shown fails at once — two
    controllers taking turns do not pass."""
    waited = now - probe.started_at
    late = ProbeVerdict.NO_VERDICT if probe.late(now) else None
    if read_back is None or abs(read_back) <= _ZERO_K:
        return probe, late
    if _near(read_back, probe.value, tolerance):
        probe = replace(probe, steps=probe.steps + 1, taken=True)
        if waited >= PROBE_WAIT_S and probe.steps >= PROBE_STEPS:
            return probe, ProbeVerdict.FOLLOWED
        return probe, late
    if probe.taken and _near(read_back, probe.shown, tolerance):
        return probe, ProbeVerdict.NOT_FOLLOWED
    probe = replace(probe, steps=0)
    return probe, ProbeVerdict.NOT_FOLLOWED if waited >= PROBE_WAIT_S else None


def follow_return(
    probe: Probe,
    read_back: float | None,
    requests: Collection[float],
    now: float,
    tolerance: float,
) -> tuple[Probe, ProbeVerdict | None]:
    """A step while the plugin's own request is asked for again (``requests``: the values sent
    since then). The request must show two steps running; one reading of it only starts the
    earlier value's two minutes afresh. A reading within the tolerance of both is taken for the
    request — the cautious reading."""
    late = ProbeVerdict.NO_VERDICT if probe.late(now) else None
    if read_back is None or abs(read_back) <= _ZERO_K:
        return probe, late
    if any(_near(read_back, request, tolerance) for request in requests):
        probe = replace(probe, steps=probe.steps + 1, held_since=None)
        return probe, ProbeVerdict.REQUEST_SHOWN if probe.steps >= PROBE_STEPS else late
    if not _near(read_back, probe.shown, tolerance):
        return replace(probe, steps=0, held_since=None), late
    held = now if probe.held_since is None else probe.held_since
    probe = replace(probe, steps=0, held_since=held)
    return probe, ProbeVerdict.ACCEPTED if now - held >= PROBE_RETURN_S else late


def _in_force(
    accepted: tuple[tuple[float, float], ...], now: float
) -> tuple[tuple[float, float], ...]:
    """The accepted values — (since when, value), in order — that stood at some time within
    ``ACCEPT_WINDOW_S``: the last one always."""
    return tuple(
        entry
        for index, entry in enumerate(accepted)
        if index + 1 == len(accepted) or now - accepted[index + 1][0] < ACCEPT_WINDOW_S
    )


def may_move_to(accepted: tuple[tuple[float, float], ...], value: float, now: float) -> bool:
    """Whether an accepted lowest water may be ``value`` now without a new probe: no more than
    ``ACCEPT_K`` above the lowest value accepted within the hour. Going down it always may."""
    values = [value_then for _since, value_then in _in_force(accepted, now)]
    return bool(values) and value - min(values) <= ACCEPT_K + _FLOAT_K


def move_to(
    accepted: tuple[tuple[float, float], ...], value: float, now: float
) -> tuple[tuple[float, float], ...]:
    """The accepted values with ``value`` the one in force from now on."""
    kept = _in_force(accepted, now)
    if kept and kept[-1][1] == value:
        return kept
    return (*kept, (now, value))


def day_of(probes: tuple[float, ...], now: float) -> tuple[float, ...]:
    """The probes of the last day."""
    return tuple(t for t in probes if now - t < PROBES_WINDOW_S)


def spent(probes: tuple[float, ...], now: float) -> bool:
    """Whether the day's probes are used up."""
    return len(day_of(probes, now)) >= PROBES_MOST
