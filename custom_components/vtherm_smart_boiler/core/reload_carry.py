"""A settings save without a hand-back where the write path lapses by itself (I23.5, the owner's
decisions of 2026-12-08 and 2026-12-15; ``docs/en/development/plans/plan-i23-5-settings-save.md``).

**What it is.** Every settings save reloads the plugin, and the reload's stop used to hand the
boiler back — on a stand-alone gateway a stop of heating, and a burner start once control takes
the boiler again. Where the boiler's device lets go of the plugin's setpoint by itself within a
known lapse (an expiring setpoint: the OTGW's ``CS``, EMS-ESP's ``selflowtemp``, a picked entity
declared so), a reload asked by a settings save may carry control instead: the unloading run
sends its last setpoint once more (the final keep-alive) and keeps the boiler; the next run
takes it up within the lapse. If the next run never comes, the device lets go by itself within
the lapse — as when Home Assistant stops.

**The window.** The lapse ``L`` less one control step (``carry_window_s``): within it the device
still holds the plugin's value, counted from the last setpoint write before the save that went
through and that the read-back shows — never from the final keep-alive, which no read-back can
tell from the write before it (D3). ``L`` above ``CARRY_LAPSE_MAX_S``, unknown, or a window of
none: no carry. The carry's time runs on the monotonic clock: a wall clock set back or forward
between the two runs changes nothing.

**When.** ``carry_refusal`` gives, from plain facts, the first reason a stop must hand back as
before, in the order of ``Refusal``; ``None`` only where every fact holds. ``carry_taken`` is the
new run's acceptance; ``carry_fresh`` its freshness, checked again before a pending restore's
first write and at each attempt of the hand-back the carry skipped.

Every bound here is provisional (K4). No Home Assistant imports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

# The longest lapse carried: the OTGW firmware's "at least every minute" (its firmware page) and
# EMS-ESP's minute (its documents, issue 376), as their device files declare them. A device
# that holds the plugin's value longer is handed back as before.
CARRY_LAPSE_MAX_S = 60.0


class Refusal(StrEnum):
    """Why a stop hands back instead of carrying control through a settings save, in the order
    ``carry_refusal`` judges them (R1.1 to R1.8 of the plan)."""

    # R1.1: it controls.
    NOT_CONTROLLING = "not_controlling"
    CONTROL_OFF = "control_off"
    NEXT_WISH_OFF = "next_wish_off"
    HAND_BACK_ONLY = "hand_back_only"
    EARLIER_ROUTE = "earlier_route"
    # R1.2: its last command heats (D4).
    NOT_HEATING = "not_heating"
    # R1.3: nothing owed or wrong, and the last setpoint write went through and still holds.
    OWED = "owed"
    LATCHED = "latched"
    FAILED = "failed"
    RESTORE_PENDING = "restore_pending"
    FAULT_STOP = "fault_stop"
    # The boiler may hold a probe's warmer value, not the request the carry would repeat (W32, Q2).
    PROBE_HELD = "probe_held"
    LAST_WRITE_FAILED = "last_write_failed"
    NO_WINDOW = "no_window"
    LAST_WRITE_AGE = "last_write_age"  # negative or not finite: a clock moved
    LAST_WRITE_OLD = "last_write_old"  # at or past the window
    READ_BACK_UNAVAILABLE = "read_back_unavailable"
    READ_BACK_DIFFERS = "read_back_differs"
    # R1.4: the control store writes.
    STORE_FAILING = "store_failing"
    # R1.5: nothing the boiler holds that does not lapse (W18: a modulation cap no longer counts
    # — the plugin neither holds nor releases one).
    MIXING_HOLDING = "mixing_holding"
    # R1.6: the route lapses by itself.
    NOT_LAPSING = "not_lapsing"
    # R1.7: the saved options keep control allowed with the same route.
    SAVED_UNREADABLE = "saved_unreadable"
    SAVED_BLOCKED = "saved_blocked"
    ROUTE_CHANGED = "route_changed"
    # R1.8: the stop is that reload's, and only that reload's.
    NO_REQUEST = "no_request"
    ANOTHER_TASK = "another_task"
    DISABLED = "disabled"
    NOT_RUNNING = "not_running"
    SHUTDOWN_BEGUN = "shutdown_begun"
    STEP_CANCELLED = "step_cancelled"


@dataclass(frozen=True, slots=True)
class CarryFacts:
    """What a stop knows when it judges a carry; every field given, none assumed.

    ``heats``: the last command's heating (``None``: none known). ``probe_held``: a probe runs, or
    the read-back may still show its value (``GuardState.probe_held``). ``last_write_failed``: a
    write failed after the last setpoint write that went through, or none went through in this
    session. ``last_write_age_s``: that write's age at the stop, the older of its monotonic and
    wall-clock ages (``None``: not known). ``window_s``: ``carry_window_s`` of the route
    (``None``: none). ``read_back``: the route's setpoint read-back as reported (``None``:
    unavailable, unknown, or one that shows only what it was given); ``last_written``: the
    value that write gave. ``lapses``: ``control_config.lapses_by_itself``.
    ``saved_readable``, ``saved_blocked``, ``route_same``: the saved options as the listener
    judged them. ``requested``, ``same_task``: the reload is the settings save's own, in its
    own task."""

    controlling: bool
    enabled: bool
    next_wish_off: bool
    hand_back_only: bool
    earlier_route: bool
    heats: bool | None
    owed: bool
    latched: bool
    failed: bool
    restore_pending: bool
    fault_stop: bool
    probe_held: bool
    last_write_failed: bool
    window_s: float | None
    last_write_age_s: float | None
    read_back: float | None
    last_written: float | None
    tolerance_k: float
    store_failing: bool
    mixing_holding: bool
    lapses: bool
    saved_readable: bool
    saved_blocked: bool
    route_same: bool
    requested: bool
    same_task: bool
    disabled: bool
    running: bool
    shutdown_begun: bool
    step_cancelled: bool


def carry_window_s(lapse_s: float | None, step_s: float) -> float | None:
    """The carry's window: the route's lapse less one control step. ``None`` where the lapse is
    unknown, not finite, not positive or above ``CARRY_LAPSE_MAX_S``, the step not a finite
    number of at least 0, or the window not positive."""
    lapse, step = _number(lapse_s), _number(step_s)
    if lapse is None or step is None or lapse <= 0 or lapse > CARRY_LAPSE_MAX_S or step < 0:
        return None
    window = lapse - step
    return window if window > 0 else None


def _number(value: object) -> float | None:
    """A finite number, never a flag; ``None`` for anything else."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) else None


def carry_fresh(t0: float | None, now: float, window_s: float | None) -> bool:
    """The carry still holds: ``now - t0`` (the monotonic clock) at least 0 and below the
    window. Not for a time or window not finite, or a window of none or not positive."""
    start, at, window = _number(t0), _number(now), _number(window_s)
    if start is None or at is None or window is None or window <= 0:
        return False
    return 0 <= at - start < window


def _known_route(route: object) -> bool:
    """A route given: not ``None``, and not an empty one."""
    if route is None:
        return False
    if isinstance(route, tuple | list):
        return len(route) > 0
    return True


def carry_taken(
    t0: float | None,
    now: float,
    window_s: float | None,
    route_then: object,
    route_now: object,
    lapses_now: bool,
    held: bool,
    heats: bool | None,
) -> bool:
    """R3.2: the new run takes the session up — the carry fresh, its route the options' route
    now, those options lapsing by themselves, and the stored state holding the boiler with a
    heating last command. A route not known on either side — none, or an empty one — is never
    the same route: nothing equal to nothing proves the device holds what it was told."""
    return (
        carry_fresh(t0, now, window_s)
        and _known_route(route_then)
        and _known_route(route_now)
        and route_then == route_now
        and lapses_now is True
        and held is True
        and heats is True
    )


def carry_refusal(facts: CarryFacts) -> Refusal | None:
    """The first reason, in ``Refusal``'s order, the stop hands back as before; ``None`` only
    where every fact allows the carry."""
    f = facts
    given = _number(f.window_s)
    window = given if given is not None and given > 0 else None
    age = _number(f.last_write_age_s)
    checks: tuple[tuple[bool, Refusal], ...] = (
        (not f.controlling, Refusal.NOT_CONTROLLING),
        (not f.enabled, Refusal.CONTROL_OFF),
        (f.next_wish_off, Refusal.NEXT_WISH_OFF),
        (f.hand_back_only, Refusal.HAND_BACK_ONLY),
        (f.earlier_route, Refusal.EARLIER_ROUTE),
        (f.heats is not True, Refusal.NOT_HEATING),
        (f.owed, Refusal.OWED),
        (f.latched, Refusal.LATCHED),
        (f.failed, Refusal.FAILED),
        (f.restore_pending, Refusal.RESTORE_PENDING),
        (f.fault_stop, Refusal.FAULT_STOP),
        (f.probe_held, Refusal.PROBE_HELD),
        (f.last_write_failed, Refusal.LAST_WRITE_FAILED),
        (window is None, Refusal.NO_WINDOW),
        (age is None or age < 0, Refusal.LAST_WRITE_AGE),
        (window is None or age is None or age >= window, Refusal.LAST_WRITE_OLD),
        (
            _number(f.read_back) is None or _number(f.last_written) is None,
            Refusal.READ_BACK_UNAVAILABLE,
        ),
        (not _shows(f.read_back, f.last_written, f.tolerance_k), Refusal.READ_BACK_DIFFERS),
        (f.store_failing, Refusal.STORE_FAILING),
        (f.mixing_holding, Refusal.MIXING_HOLDING),
        (not f.lapses, Refusal.NOT_LAPSING),
        (not f.saved_readable, Refusal.SAVED_UNREADABLE),
        (f.saved_blocked, Refusal.SAVED_BLOCKED),
        (not f.route_same, Refusal.ROUTE_CHANGED),
        (not f.requested, Refusal.NO_REQUEST),
        (not f.same_task, Refusal.ANOTHER_TASK),
        (f.disabled, Refusal.DISABLED),
        (not f.running, Refusal.NOT_RUNNING),
        (f.shutdown_begun, Refusal.SHUTDOWN_BEGUN),
        (f.step_cancelled, Refusal.STEP_CANCELLED),
    )
    return next((reason for refused, reason in checks if refused), None)


def _shows(read_back: float | None, written: float | None, tolerance_k: float) -> bool:
    """The read-back shows the value written, within the tolerance (both finite)."""
    shown, given, tolerance = _number(read_back), _number(written), _number(tolerance_k)
    if shown is None or given is None or tolerance is None:
        return False
    return abs(shown - given) <= tolerance


@dataclass(frozen=True, slots=True)
class ReloadCarry:
    """What the unloading run hands the next one, in memory only (never stored): ``t0`` the last
    setpoint write before the stop that went through, on the monotonic clock; ``window_s`` the
    route's window; ``route`` the saved options' ``control_config.carry_route``."""

    t0: float
    window_s: float
    route: tuple[object, ...]

    def fresh(self, now: float) -> bool:
        """``carry_fresh`` at ``now`` (the monotonic clock)."""
        return carry_fresh(self.t0, now, self.window_s)
