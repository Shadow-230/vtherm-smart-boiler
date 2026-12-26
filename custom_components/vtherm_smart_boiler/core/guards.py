"""Write guards: what may actually be written, whatever the controller asks for, and what a change
the read-back shows means (decision 6, with the user's answers E, H and O of 2026-09-27).

One guard per write target — the flow setpoint, and heating on/off as 1 and 0. The guards are
fixed; their values are options:

- nothing goes to the boiler's persistent memory: a target declared persistent, or of unknown
  write type, is never written (the configuration keeps control off for it anyway);
- how often it is written follows the write type: an expiring override is repeated every
  keep-alive period; a value the device holds is sent on a change, again every five minutes with
  no echo required, and at once when the target comes back from unavailable or unknown;
- a write-rate guard against a runaway loop: a write repeated within one control step waits for
  the next one — failed attempts count too, and nothing waits longer;
- every write is read back where something echoes it; a target without an echo is never judged,
  only shown unverified. A read-back unknown, unavailable or missing is never judged either: it is
  a trace of an outage, and after five minutes while the plugin writes it is reported
  ("confirmation missing"), never a hand-back by itself.

Every change the read-back shows falls into one of four classes (``classify``), and each class has
one reaction (``REACTIONS``). The heating switch — two values — follows the same classes as the
setpoint (S-40, answer E):

- **lost command** — back at the value from before the plugin (the baseline: the first known
  read-back of the session that is not a value the plugin sent, nor its last command; with an
  OpenTherm thermostat, also the thermostat's own request where that field is mapped) with a trace
  of an outage within the five minutes before; a held target's first value after it came back;
  a single such fall-back without a trace, or one a send explains (it comes before the plugin's
  latest send was read back, or within 120 s of a change to a new value — not of the one rewrite,
  even of a new value: after it, another fall-back steps aside). Sent again at once and counted:
  frequent losses raise a warning, never a hold;
- **ignored from the start** — never read back as the plugin's for longer than 120 s after each of
  the session's first three sends (an attempt with a trace of an outage in it does not count): the
  target is not written again this session, keep-alives included; the other target goes on; tried
  again at the next session. Where it is the heating switch and "off" is among the values it did
  not take, the loop blocks control and hands back (answer O), and so where "on" is (decision 4
  of 0.2.3). In the session the user starts after a step aside found on the setpoint's own
  read-back (``after_outside``), a setpoint so ignored is another controller, still holding it —
  unless the read-back is below every value sent and is not the one that controller showed: that
  may be the boiler's own limit;
- **clipped** — one lower value whatever the plugin sends, across at least two sent values 1 K
  apart: the boiler's own limit, shown, never learned as a limit;
- **another controller** — a second fall-back without a trace within an hour that no send
  explains, or any other value held for two steps after a confirmation, or 120 s after the first
  send not confirmed: written again once, then — a second such change within a day of it, or the
  rewrite not read back within 120 s — the guard blocks and reports; the plugin steps aside with
  the whole safe hand-back and never fights it. "Any other value" includes the plugin's previous
  one once it is no longer exempt (below): for heating on/off, the only other state once the
  plugin has switched both ways (Z4-01).

The plugin's previous value is exempt — a late echo, or the device holding it — until the value
that replaced it has been read back (Z4R-01): by a report at least as new as the send that wrote
it, and one that cannot still be the echo of an earlier send of the same value — the value
between read back since, or that earlier send ``PREVIOUS_EXEMPT_S`` gone (Z4R3-01: a stale echo
never counts as the read-back of a newer send; a report's age is the read-back's last change, as
Home Assistant shows it). For heating on/off also only for ``PREVIOUS_EXEMPT_S`` after that send
(Z4R2-03; 5 minutes, decided by the user 2026-10-03, K4.3), the value from before the plugin
included — so a read-back polled up to every 5 minutes, or that late, is not judged: a state no
step ever shows — the device stuck, an automation putting it back within a step — is then judged
like any other (back at the value from before the plugin: the fall-back rows; otherwise another
controller); an echo slower than 5 minutes is judged too, a known limit. Those 5 minutes start
again at every send, so while VT pulses heating every 5 minutes or less a stuck state would stay
the exempt previous one for good: heating on/off has a stuck test of its own (KD-01) — its
read-back has not changed while the plugin sent the other state at least twice, each time for
longer than this read-back takes to show a change, the first 5 minutes ago or more — and is then
judged by these classes whatever the exemption. A setpoint has no such bound — a boiler's own
limit is judged "clipped" once the plugin has sent values 1 K apart, and a slow read-back is
waited for — but its value not shown for ``CONFIRMATION_MISSING_S`` while the read-back is known
and shows another one is reported (``value_not_shown``: "confirmation missing" and its repair
issue), never judged by itself.

Not judged: a difference seen for one step; the exempt previous value (above), shown "not
confirmed" once the timeout has passed; a hot-water draw and the 120 s after it (a fall-back that
began in them, still shown, is judged at the first step after); the plugin's own expiring override
lapsing after more than 60 s of its silence (sent again); a write of the plugin's own that failed
(sent again). Keep-alive repeats and refreshes are not rewrites. A value shown as confirmed is one
the read-back still shows: another value seen, even for one step, shows "not confirmed".

A setpoint read back as 0 for a moment (R6.4 of W32) is a gateway or a device that restarts, not
another controller: a 0 that appears after the plugin's own value is not judged until it has lasted
``ZERO_WAIT_S`` (``ChangeClass.ZERO``). An unknown read-back between two zeros leaves them one 0:
its time runs on through a short one, and starts afresh after ``ZERO_GAP_S`` of it (an outage) or a
hot-water draw. Until then it takes neither the day's rewrite nor a
fall-back, ends no pending rewrite and is never the value from before the plugin; the setpoint is
sent again once, at its second step — at its first where 0 is the value from before the plugin.
After that it is judged by the classes above, as what it was when it began; so is the fourth
separate 0 within an hour, from its start, the ones before it counting as fall-backs: an automation
that writes 0 again and again is found. As before are a 0 during hot water, one that stood before
the plugin's value went out, one that is the plugin's own "off", and heating on/off, where 0 is
"off".

A setpoint read back steadily warmer than asked may be the boiler's own lowest water. Where the
connection allows it (``GuardConfig.probe``) one probe (``core.probe``; Q2 of W32) takes the place
of three reactions, while the plugin asks for heating: of blocking, once the one rewrite is spent;
of "ignored from the start"; of the second lost command in a row. The warmer value must show two
steps running first: a reaction due while only that second step is missing — just after hot water,
an unknown read-back or another value — waits for it, nothing written or counted, but no more than
``WARM_WAITS`` steps: a value that never holds is judged by the classes above. The probe's value
goes out as ``WriteKind.PROBE``, its repeats too; ``written`` stays the plugin's request. A boiler
that follows it and goes back is at its lowest water: that value is accepted
(``ChangeClass.LOWEST_WATER``), the request goes on being repeated, and the value may rise by 2 °C
in all within an hour — more gets a new probe, three a day; it falls once a lower value, or the
request itself, has shown two steps running. One that does not follow it is another
controller: the guard blocks. What is never accepted — above the highest water, heating not asked
for, the probe's own value — is judged by the classes above.

The guard's memory — the baseline, the block, its counters, the class "ignored from the start",
the clip — lasts the session, across hand-backs inside it (``after_hand_back``); the one rewrite is
remembered for its day, across sessions too (``for_new_session``), and so are the day's probes; a
probe's value is remembered across both until the read-back shows another, as the plugin's own;
the lowest water accepted lasts the session, and so does the setpoint another controller showed
before it (``after_outside``). Heating on/off follows what the
controller asks at once: nothing counted or timed holds it against VT
(``docs/en/specification/scope.md`` principle 12) beyond the one-step write-rate guard.

A hand-back write is not planned here: nothing holds it back.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields, replace
from enum import StrEnum
from types import MappingProxyType
from typing import Any

from .probe import (
    Probe,
    ProbePhase,
    ProbeVerdict,
    day_of,
    follow_raised,
    follow_return,
    may_move_to,
    move_to,
    probe_value,
    spent,
)

DAY = 86400.0
HOUR = 3600.0
REWRITE_WINDOW_S = DAY  # after the one rewrite, another change this soon is not rewritten
# Writes to one target at least this far apart: one per control step (10 s), whatever the
# timer's jitter or a step run early (switching control on).
MIN_WRITE_INTERVAL_S = 5.0
CONFIRM_TIMEOUT_S = 120.0  # a send read back within this; kept as today (reason to confirm)
# Decided by the user 2026-10-03 (K4.3; provisional before, Z4R2-03's window at the confirmation
# timeout): a two-valued target's previous state — heating on/off, and the external-control
# switch not seen on yet — is exempt this long after the send that replaced it. A read-back that
# reports within it is never judged; a device stuck in that state, or an automation putting it
# back, is judged after it. It is also as long as a stale echo is taken to stay in flight.
PREVIOUS_EXEMPT_S = 300.0
# KD-01 (provisional, K4): heating on/off stuck under VT's short pulses. Its read-back judged stuck
# once it has not changed while the plugin sent the other state ``STUCK_SENDS`` times, the first
# ``PREVIOUS_EXEMPT_S`` ago or more, each send counted only once it has gone unshown ``ECHO_FACTOR``
# times the longest of the last ``ECHO_WINDOW`` echo delays plus ``ECHO_MARGIN_S``: a read-back
# polled every few minutes learns a long delay, so its short pulses never count. Its echo delay is
# known only from ``ECHOES_KNOWN`` echoes on — one poll that happened to come just after a send says
# little — and until then it is never judged so.
STUCK_SENDS = 2
ECHO_FACTOR = 3.0
ECHO_MARGIN_S = 30.0
ECHOES_KNOWN = 3
# KDF-01: only the last echoes count, so one late report (a stalled read-back) does not make the
# stuck test blind for the rest of the session; it drops out after this many prompt ones.
ECHO_WINDOW = 10
TOLERANCE_K = 0.5  # a read-back this close shows a value; kept as today
# F14 (J4 of 2026-10-14): a value within the tolerance of the one written is not worth a write —
# a deadband on the curve's small changes, which keeps the burner's starts down (the simulation:
# x1.20 at +8 °C with it, x1.36 without) —, unless it is a bound to meet exactly (``exact``):
# then it goes once it differs by more than this (float noise aside).
EXACT_K = 0.05
# Decision 6 with the user's answer E (2026-09-27), decided:
FALL_BACK_WINDOW_S = HOUR  # a second fall-back without a trace this soon: another controller
EXPLAINED_S = 120.0  # a fall-back this soon after a new value is explained by it
# Provisional, K4 — each the most cautious value found:
TRACE_WINDOW_S = 300.0  # an outage this recent is a trace
STEADY_STEPS = 2  # another value judged once held this many steps
CLIP_SPREAD_K = 1.0  # a clip needs sent values at least this far apart
START_ATTEMPTS = 3  # failed attempts of the start phase before "ignored from the start"
DRAW_QUIET_S = 120.0  # nothing judged during a hot-water draw and this long after it
CONFIRMATION_MISSING_S = 300.0  # a read-back unknown this long while writing is reported
HELD_REFRESH_S = 300.0  # a held value is sent again this often, with no echo required
JOINT_FALL_BACK_S = 20.0  # both targets falling back this close together: one loss
LOSSES_FOR_WARNING = 3  # lost commands within ``LOSS_WINDOW_S`` that raise "commands lost"
LOSS_WINDOW_S = DAY  # ... and the warning clears after this long without a loss
# A setpoint read back as 0 (R6.4 of W32, the owner, 2026-12-24): not judged until it has lasted as
# long as a write has to show; the fourth separate 0 within an hour is judged from its start (the
# number is ours, no source).
ZERO_K = 0.05  # a read-back this close to 0 is a 0
ZERO_WAIT_S = CONFIRM_TIMEOUT_S
ZERO_COUNT = 4
ZERO_WINDOW_S = HOUR
# A read-back unknown this long in one go within a 0 is an outage of the gateway, which shows 0
# again as it comes back: that 0 has its two minutes afresh, or a slow restart would cost the
# day's one rewrite. A shorter gap does not stop them, or a 0 with short gaps would never be
# judged. The number is ours, no source.
ZERO_GAP_S = 60.0
# The steps a reaction waits for the second one showing a warmer value, before a probe takes its
# place (Q2 of W32). Two: an override repeated every 30 s stays within its minute meanwhile.
WARM_WAITS = 2


class WriteType(StrEnum):
    EXPIRING = "expiring"  # an override that lapses unless repeated
    PERSISTENT = "persistent"  # stored in the boiler's memory: every write wears it; never written
    HELD = "held"  # kept by the device: sent on a change, refreshed, no wear
    UNKNOWN = "unknown"  # may be persistent: never written


class WriteKind(StrEnum):
    CHANGE = "change"
    KEEPALIVE = "keepalive"  # a repeat or a held refresh: not a change, never judged
    REWRITE = "rewrite"
    RESEND = "resend"  # the same value again: after a failed write, a lost command or a lapse
    # A probe's value, each repeat of it too (Q2 of W32): never the plugin's request, so never
    # stored as the last command.
    PROBE = "probe"


class GuardEvent(StrEnum):
    IGNORED = "ignored"  # ignored from the start
    OUTSIDE_CHANGE = "outside_change"  # another controller: the guard blocks
    # A probe's verdict (Q2 of W32): the boiler's own lowest water; or it did not follow, and
    # ``OUTSIDE_CHANGE`` comes with it.
    LOWEST_WATER_FOUND = "lowest_water_found"
    PROBE_NOT_FOLLOWED = "probe_not_followed"


class Confirmation(StrEnum):
    """Where the value last written stands with the device."""

    CONFIRMED = "confirmed"
    WAITING = "waiting"  # sent, not confirmed yet
    NOT_CONFIRMED = "not_confirmed"  # not confirmed within the timeout, or ignored from the start
    CHANGED_FROM_OUTSIDE = "changed_from_outside"  # another controller: writes stopped
    UNVERIFIED = "unverified"  # nothing echoes the value
    CLIPPED = "clipped"  # held lower by the boiler: its own limit


class ChangeClass(StrEnum):
    """What a step's read-back means (``classify``)."""

    NOT_JUDGED = "not_judged"
    CONFIRMED = "confirmed"
    OWN_LAPSE = "own_lapse"  # the plugin's own expiring override lapsed in its silence
    LOST_COMMAND = "lost_command"
    FAILED_ATTEMPT = "failed_attempt"  # the start phase: sent again, the next attempt
    IGNORED_FROM_START = "ignored_from_start"
    CLIPPED = "clipped"
    ANOTHER_CONTROLLER = "another_controller"
    # Never read back since a send, for longer than the timeout, after the start phase: a relay's
    # "not confirmed" (X8, ``core.relay``), sent again at its next check.
    NOT_CONFIRMED = "not_confirmed"
    # A relay's command not shown over three of its checks running, after the start phase: it
    # has stopped taking commands (decision 6 of 0.2.3, ``core.relay``).
    NOT_TAKEN = "not_taken"
    # A setpoint read back as 0, not judged yet (R6.4 of W32): sent again once, nothing more.
    ZERO = "zero"
    PROBING = "probing"  # a probe, or its return, runs (Q2 of W32)
    LOWEST_WATER = "lowest_water"  # warmer than asked: the boiler's own lowest water, accepted


class Reaction(StrEnum):
    NONE = "none"  # nothing beyond the usual writes
    RESEND = "resend"  # sent again at once
    STOP = "stop"  # not written again this session
    REWRITE_ONCE = "rewrite_once"  # written again once a day; then the guard blocks


REACTIONS: Mapping[ChangeClass, Reaction] = MappingProxyType(
    {
        ChangeClass.NOT_JUDGED: Reaction.NONE,
        ChangeClass.CONFIRMED: Reaction.NONE,
        ChangeClass.CLIPPED: Reaction.NONE,
        ChangeClass.OWN_LAPSE: Reaction.RESEND,
        ChangeClass.LOST_COMMAND: Reaction.RESEND,
        ChangeClass.FAILED_ATTEMPT: Reaction.RESEND,
        ChangeClass.IGNORED_FROM_START: Reaction.STOP,
        ChangeClass.ANOTHER_CONTROLLER: Reaction.REWRITE_ONCE,
        ChangeClass.NOT_CONFIRMED: Reaction.NONE,  # a relay's next check sends it again
        # A relay's "on" sent again at its next check; its "off" stops it (``core.relay``).
        ChangeClass.NOT_TAKEN: Reaction.NONE,
        ChangeClass.ZERO: Reaction.NONE,  # but for the one resend of each 0 (``_answer_zero``)
        ChangeClass.PROBING: Reaction.NONE,  # the probe's own writes (``_probe_step``)
        ChangeClass.LOWEST_WATER: Reaction.NONE,
    }
)


class ReadKind(StrEnum):
    """What a known read-back shows, against the plugin's values and the fall-back set."""

    OURS = "ours"  # the value written, or one sent within the confirmation timeout
    FALL_BACK = "fall_back"  # the baseline, or the thermostat's own value
    # The value written before the current one, while the current one has not been read back
    # since it replaced it — for heating on/off only within ``PREVIOUS_EXEMPT_S`` of that send,
    # the value from before the plugin included: a late echo or the device holding it, not
    # judged. Then it is another value like any other (Z4-01, Z4R-01, Z4R2-03, K4.3) — and at
    # once where heating on/off's read-back is stuck (KD-01).
    PREVIOUS = "previous"
    ZERO = "zero"  # a setpoint's 0 that has not lasted ``ZERO_WAIT_S`` (R6.4 of W32)
    LOWEST_WATER = "lowest_water"  # the boiler's own lowest water, accepted (Q2 of W32)
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class GuardConfig:
    write_type: WriteType = WriteType.UNKNOWN
    keepalive_s: float = 30.0
    confirm_timeout_s: float = CONFIRM_TIMEOUT_S
    tolerance: float = TOLERANCE_K  # on/off as 1 and 0: any tolerance below 1
    min_interval_s: float = MIN_WRITE_INTERVAL_S
    read_back: bool = True  # False: nothing echoes the value; it is never judged
    two_valued: bool = False  # heating on/off: no clip, no thermostat's own value
    refresh_s: float | None = HELD_REFRESH_S  # a held value sent again this often (None: never)
    # The read-back is the boiler's own report, not an echo of the plugin's request: a steadily
    # warmer one may be probed (Q2 of W32). Off: judged as any other value.
    probe: bool = False

    def __post_init__(self) -> None:
        if self.keepalive_s <= 0 or self.confirm_timeout_s <= 0:
            raise ValueError("keep-alive and confirmation timeout must be positive")
        if not 0 < self.min_interval_s < self.keepalive_s:
            raise ValueError("the write interval must be positive and below the keep-alive")
        if self.tolerance < 0:
            raise ValueError("the tolerance must not be negative")
        if self.refresh_s is not None and self.refresh_s <= self.min_interval_s:
            raise ValueError("the held refresh must be longer than the write interval")

    @property
    def writable(self) -> bool:
        """Only values that expire or that the device holds; nothing the boiler stores."""
        return self.write_type in (WriteType.EXPIRING, WriteType.HELD)


@dataclass(frozen=True, slots=True)
class GuardContext:
    """What a guard knows beside its read-back at a step (``None``: not known)."""

    # When the target, its read-back or another entity of the same device or gateway was last
    # unavailable, unknown or missing, or the device was last seen restarting.
    outage_at: float | None = None
    thermostat: float | None = None  # the OpenTherm thermostat's own request (the setpoint only)
    dhw: bool | None = None  # hot water now; unknown: the draw rule does not apply
    returned: bool = False  # the target came back from unavailable or unknown since the last step
    last_command: float | None = None  # the last command stored (V3): never a baseline
    # When the read-back last changed, as Home Assistant shows it: a report older than a send is
    # never its read-back (Z4R3-01). ``None``: not known — any report counts, as before.
    reported_at: float | None = None
    # The value asked for is a bound to meet exactly — a circuit's need, the lowest or highest
    # water, the boiler's maximum — the ramp having reached it (F14): written once it differs
    # from the one written by more than ``EXACT_K``, within the tolerance too.
    exact: bool = False
    # For the probe (Q2 of W32). Whether the plugin asks for heating now; the highest water
    # allowed, the floor's and the setpoint entity's own included; that entity's grid — its step in
    # K (0: none) and the °C it counts from. Not known, or heating not asked for: no probe, and no
    # lowest water accepted.
    heating: bool | None = None
    highest: float | None = None
    step_k: float = 0.0
    step_base: float = 0.0


NO_CONTEXT = GuardContext()


@dataclass(frozen=True, slots=True)
class ZeroSpell:
    """A setpoint's read-back at 0, from the first 0 to the next real value (R6.4 of W32)."""

    # It stood before the plugin's value went out, or it is the plugin's own earlier 0: nothing
    # fell to 0, and it is judged as any other value.
    standing: bool = False
    at_once: bool = False  # the fourth within the hour, or a later one: judged from its start
    steps: int = 0  # steps of it, unknown ones left out; afresh as its time is (``_pause_zero``)
    answered: bool = False  # the setpoint was sent again for it
    # What it is judged by once it has lasted, as it stood when it began: a send, a trace of an
    # outage or the plugin's own silence explains it; the plugin's value was read back.
    explained: bool = False
    confirmed: bool = False


@dataclass(frozen=True, slots=True)
class GuardState:
    # --- per send: reset at every hand-back (``after_hand_back``) ---
    written: float | None = None
    written_at: float | None = None  # the last write attempt, failed ones included
    sent_at: float | None = None  # when the current value was last sent (keep-alives aside)
    confirmed_at: float | None = None  # read back as the plugin's since that send
    previous: float | None = None  # the value written before the current one
    # The current value read back itself since it replaced ``previous`` — by its own echo, not a
    # stale one (``_own_echo``) — and whether ``previous`` had been, when it was replaced.
    taken: bool = False
    previous_taken: bool = False
    replaced_at: float | None = None  # when it replaced it (heating on/off: the exemption's end)
    # The values replaced within ``PREVIOUS_EXEMPT_S`` — (when, value): an echo of theirs may
    # still be on its way (Z4R3-01).
    left: tuple[tuple[float, float], ...] = ()
    # KD-01, heating on/off: the read-back the steps show, and since when; the first send of
    # another value since then (its echo delay is measured when the read-back shows it); the
    # sends of another value that went unshown too long since then (``_follow_shown``).
    shown: float | None = None
    shown_since: float | None = None
    away_since: float | None = None
    missed: tuple[float, ...] = ()
    retry: bool = False  # the last write failed, or waited: send it again
    keepalive_due: bool = False  # a held target's keep-alive waited: sent at the next step
    recent: tuple[tuple[float, float], ...] = ()  # (time, value) of sends within the timeout
    change_at: float | None = None  # the latest send of a new value
    unconfirmed_since: float | None = None  # the first send not read back since
    sent_low: float | None = None  # the lowest and highest value sent since then (the clip)
    sent_high: float | None = None
    late: bool = False  # not read back within the timeout of that first send
    foreign: float | None = None  # another value the read-back holds ...
    foreign_steps: int = 0  # ... for this many steps in a row
    fallen_at: float | None = None  # a fall-back judged: the value is being sent again
    rewrite_pending: bool = False  # the one rewrite not read back yet
    attempt_at: float | None = None  # the start phase's running attempt
    attempt_values: tuple[float, ...] = ()
    attempt_trace: bool = False  # a trace of an outage within it: it does not count
    held_since: float | None = None  # the read-back shows the plugin's value since
    last_kind: ReadKind | None = None  # what the last known read-back showed
    # The read-back came into the fall-back set during a hot-water draw or the quiet time after
    # it, which judge nothing, or at a step whose reaction waits for a probe (``_wait_for_warm``),
    # and has stayed there: judged at the first step after them.
    fell_quiet: bool = False
    unknown_since: float | None = None  # the read-back unknown since
    # A setpoint's read-back known and showing another value than the plugin's — not during a
    # draw, not in the fall-back set before the start phase is over — since (Z4R2-03).
    unshown_since: float | None = None
    # R6.4 of W32: the read-back's 0 now, if any, and since when it has lasted — through a short
    # unknown read-back, afresh after a long one or a hot-water draw; none for the plugin's own 0.
    zero: ZeroSpell | None = None
    zero_since: float | None = None
    # Q2 of W32. The probe running, or the one that found another controller; the value of one
    # ended early, and when — the boiler may still show it — until the read-back shows another.
    probe: Probe | None = None
    probed: tuple[float, float] | None = None
    # A value warmer than asked the read-back holds, for how many steps, and whether the plugin
    # had asked for warmer water than it since the lowest water was last seen.
    warm: float | None = None
    warm_steps: int = 0
    warm_after_more: bool = False
    warm_waits: int = 0  # steps a reaction has waited for its second one (``_wait_for_warm``)
    request_steps: int = 0  # steps running that show the request itself while heating is asked for
    lowest_at: float | None = None  # the accepted lowest water last seen
    # --- the session's memory: kept across hand-backs, reset at the session's end ---
    baseline: float | None = None  # the value from before the plugin
    sent_values: tuple[float, ...] = ()  # values sent, while the baseline is not known
    ever_confirmed: bool = False  # a value of the plugin's was read back in this session
    blocked: GuardEvent | None = None  # another controller: no more writes this session
    rewritten_at: float | None = None  # the one rewrite: kept for its day, across sessions too
    fallbacks: tuple[float, ...] = ()  # fall-backs without a trace, within the last hour
    zeros: tuple[float, ...] = ()  # when each separate 0 began, within ``ZERO_WINDOW_S``
    start_done: bool = False  # the read-back held a sent value for the timeout
    failed_attempts: int = 0  # counted failed attempts of the start phase
    failed_values: tuple[float, ...] = ()  # the values those attempts sent
    ignored: bool = False  # ignored from the start: not written again this session
    ignored_values: tuple[float, ...] = ()  # the values it did not take
    clip: float | None = None  # held lower by the boiler: its own limit, shown only
    unknown_at: float | None = None  # the read-back last unknown: a trace of an outage
    draw_at: float | None = None  # hot water last seen
    # Heating on/off: the longest of the last ``ECHO_WINDOW`` echo delays, those delays, and how
    # many echoes this session (KD-01, KDF-01).
    echo_s: float | None = None
    echoes: int = 0
    echo_delays: tuple[float, ...] = ()
    # Q2 of W32: the boiler's own lowest water as last accepted, and the values accepted with
    # when each came (``core.probe``); the highest value asked for since it was last seen; a value
    # a probe showed to be no lowest water: judged as any other value from then on.
    lowest_water: float | None = None
    lowest_seen: tuple[tuple[float, float], ...] = ()
    asked_most: float | None = None
    not_lowest: float | None = None
    # The probes of the day that ended with a verdict, and those without one: when each began.
    # Kept for their day, across sessions too.
    probes: tuple[float, ...] = ()
    probes_ended: tuple[float, ...] = ()
    # W32: the setpoint another controller showed when control stepped aside, where the user ended
    # that session and this is the next one: a setpoint ignored from the start is its doing then.
    after_outside: float | None = None

    @property
    def probe_held(self) -> float | None:
        """A probe's value the boiler may still hold: a hand-back must see it left too, and after
        a restart it is no value of the boiler's own (Q2 of W32)."""
        if self.probe is not None:
            return self.probe.value
        return None if self.probed is None else self.probed[1]

    @property
    def off_ignored(self) -> bool:
        """Heating on/off ignored from the start with "off" among what it did not take: the
        plugin can no longer switch heating off (answer O)."""
        return self.ignored and any(value == 0.0 for value in self.ignored_values)

    @property
    def on_ignored(self) -> bool:
        """Heating on/off ignored from the start with "on" among what it did not take: the
        plugin cannot make the boiler heat (decision 4 of 0.2.3, SB-03)."""
        return self.ignored and any(value == 1.0 for value in self.ignored_values)


@dataclass(frozen=True, slots=True)
class WriteAction:
    value: float
    kind: WriteKind


@dataclass(frozen=True, slots=True)
class GuardResult:
    state: GuardState
    action: WriteAction | None = None
    events: tuple[GuardEvent, ...] = ()
    lost: bool = False  # a lost command this step (the loss count)
    judged: ChangeClass = ChangeClass.NOT_JUDGED


@dataclass(frozen=True, slots=True)
class Observation:
    """A step's read-back as a guard sees it: what it shows and what surrounds it."""

    kind: ReadKind | None  # None: unknown, unavailable or missing
    trace: bool  # a trace of an outage within the trace window
    quiet: bool  # a hot-water draw now or within ``DRAW_QUIET_S``
    returned: bool  # the target, or its read-back, came back from unavailable or unknown
    fell: bool  # the read-back came into the fall-back set at this step
    # R6.4 of W32. A 0 shown now that appeared after the plugin's value (``ZeroSpell``), whether
    # waited out or judged; one that has not lasted ``ZERO_WAIT_S``, which is never the boiler's
    # own limit; and whether a waited 0 lies in the fall-back set.
    zero: ZeroSpell | None = None
    short_zero: bool = False
    zero_falls_back: bool = False


def _near(a: float | None, b: float | None, tolerance: float) -> bool:
    return a is not None and b is not None and abs(a - b) <= tolerance


def trace_seen(outage_at: float | None, now: float, window: float = TRACE_WINDOW_S) -> bool:
    """A trace of an outage within ``window`` before ``now``; one seen later than now (the wall
    clock set back) counts."""
    return outage_at is not None and now - outage_at <= window


def write_failed(state: GuardState) -> GuardState:
    """The planned write did not go through: it is sent again at the next step. The attempt
    still counts for the write-rate guard."""
    return replace(state, retry=True)


def confirmation(state: GuardState, config: GuardConfig) -> Confirmation | None:
    """Where the value last written stands; ``None`` before the first write."""
    if state.blocked is not None:
        return Confirmation.CHANGED_FROM_OUTSIDE
    if state.written is None:
        return None
    if not config.read_back:
        return Confirmation.UNVERIFIED
    if state.ignored:
        return Confirmation.NOT_CONFIRMED
    if state.clip is not None:
        return Confirmation.CLIPPED
    if state.probe is not None or state.last_kind is ReadKind.ZERO:
        # A probe runs (Q2 of W32), or a 0 is not judged yet: sent again (R6.4).
        return Confirmation.WAITING
    if state.last_kind is ReadKind.LOWEST_WATER:
        return Confirmation.NOT_CONFIRMED  # accepted, but not the value asked for
    if state.confirmed_at is not None:
        # Confirmed only while the read-back still shows it: another value seen last — not yet
        # judged, held one step, or not judged during a draw; an unknown read-back since changes
        # nothing — is not the plugin's (Z4-01).
        another = state.last_kind is not ReadKind.OURS
        return Confirmation.NOT_CONFIRMED if another else Confirmation.CONFIRMED
    return Confirmation.NOT_CONFIRMED if state.late else Confirmation.WAITING


def confirmation_missing(state: GuardState, now: float) -> bool:
    """The read-back unknown, unavailable or missing for ``CONFIRMATION_MISSING_S`` while the
    plugin writes (M11), or a setpoint's value not shown for as long (``value_not_shown``):
    information only."""
    unknown = (
        state.written is not None
        and not state.ignored
        and state.unknown_since is not None
        and now - state.unknown_since >= CONFIRMATION_MISSING_S
    )
    return unknown or value_not_shown(state, now)


def value_not_shown(state: GuardState, now: float) -> bool:
    """A setpoint the boiler does not show (Z4R2-03): its read-back known and showing another
    value than the plugin's for ``CONFIRMATION_MISSING_S`` — the plugin's previous one held by the
    device, say — while the plugin writes; not a clip (its own information), not "ignored from
    the start" (its own alarm), not blocked. Reported, never judged by itself."""
    since = state.unshown_since
    return (
        since is not None
        and now - since >= CONFIRMATION_MISSING_S
        and state.written is not None
        and state.clip is None
        and not state.ignored
        and state.blocked is None
    )


def after_hand_back(state: GuardState) -> GuardState:
    """A hand-back inside the session: the per-send fields go; the session's memory — the
    baseline, the block, the counters, the class "ignored from the start", the clip — and the
    one rewrite stay (P-06); so do the lowest water accepted, the day's probes and the setpoint
    another controller showed before the session (``after_outside``). A probe running
    ends here without a verdict; its value stays known (``probe_held``) until the read-back shows
    another: the hand-back's release must leave it too, and it is never the value from before."""
    memory = {
        name: getattr(state, name)
        for name in (
            "baseline",
            "sent_values",
            "ever_confirmed",
            "blocked",
            "rewritten_at",
            "fallbacks",
            "zeros",
            "start_done",
            "failed_attempts",
            "failed_values",
            "ignored",
            "ignored_values",
            "clip",
            "unknown_at",
            "draw_at",
            "echo_s",
            "echoes",
            "echo_delays",
            "lowest_water",
            "lowest_seen",
            "asked_most",
            "not_lowest",
            "probes",
            "after_outside",
        )
    }
    return GuardState(**memory, probed=_probed_last(state), probes_ended=_ended_with(state))


def for_new_session(
    state: GuardState, now: float, *, after_outside: float | None = None
) -> GuardState:
    """A new session (control switched off and on, or restored by the user): everything starts
    afresh but the one rewrite and the probes, remembered for their day (provisional, K4) — and a
    probe's value the boiler may still hold, for a day at most: it would become the new session's
    value from before the plugin. ``after_outside``: the setpoint another controller showed when
    the session ending now stepped aside, for the new session alone (W32)."""
    rewritten = state.rewritten_at
    keep = rewritten is not None and now - rewritten < REWRITE_WINDOW_S
    probed = _probed_last(state)
    return GuardState(
        rewritten_at=rewritten if keep else None,
        probed=probed if probed is not None and now - probed[0] < DAY else None,
        probes=day_of(state.probes, now),
        probes_ended=day_of(_ended_with(state), now),
        after_outside=after_outside,
    )


def _probed_last(state: GuardState) -> tuple[float, float] | None:
    """A probe's value the boiler may still hold, and when it was last asked for."""
    if state.probe is None:
        return state.probed
    at = state.probe.started_at if state.written_at is None else state.written_at
    return at, state.probe.value


def follow_probed(state: GuardState, read_back: float | None, config: GuardConfig) -> GuardState:
    """An ended probe's value is gone once the read-back shows another one — a 0 says nothing.
    Followed at every step, also while control writes nothing (``core.loop``)."""
    probed = state.probed
    if probed is None or read_back is None or abs(read_back) <= ZERO_K:
        return state
    if _near(read_back, probed[1], config.tolerance):
        return state
    return replace(state, probed=None)


def _ended_with(state: GuardState) -> tuple[float, ...]:
    """The probes ended without a verdict, the one running now counted among them; one that found
    another controller had its verdict."""
    if state.probe is None or state.blocked is not None:
        return state.probes_ended
    return (*state.probes_ended, state.probe.started_at)


def add_loss(
    losses: Sequence[tuple[float, str]], now: float, target: str
) -> tuple[tuple[float, str], ...]:
    """One more lost command of ``target``; one of the other target within
    ``JOINT_FALL_BACK_S`` is the same loss (a gateway reset loses both overrides). Losses older
    than ``LOSS_WINDOW_S`` go."""
    kept = tuple((t, who) for t, who in losses if now - t < LOSS_WINDOW_S)
    if any(who != target and abs(now - t) <= JOINT_FALL_BACK_S for t, who in kept):
        return kept
    return (*kept, (now, target))


def losses_warning(losses: Sequence[tuple[float, str]], now: float, active: bool) -> bool:
    """The information alarm "commands lost": on at ``LOSSES_FOR_WARNING`` losses within
    ``LOSS_WINDOW_S``, off after ``LOSS_WINDOW_S`` without a loss. Never a hold."""
    times = [t for t, _who in losses]
    if sum(1 for t in times if now - t < LOSS_WINDOW_S) >= LOSSES_FOR_WARNING:
        return True
    return active and bool(times) and now - max(times) < LOSS_WINDOW_S


# --- a step --------------------------------------------------------------------------------


def plan_write(
    state: GuardState,
    desired: float | None,
    read_back: float | None,
    now: float,
    config: GuardConfig,
    context: GuardContext = NO_CONTEXT,
) -> GuardResult:
    """What to write to one target now, given what the device reads back (``None``: unknown,
    unavailable or missing) and what surrounds it (``context``)."""
    if not config.writable:
        return GuardResult(state)
    state = _clock(state, now, config)
    if not config.read_back:
        read_back = None  # nothing to judge: never ignored, never another controller
    if state.probe is not None and state.blocked is None:
        state, probing = _probe_step(state, state.probe, desired, read_back, now, config, context)
        if probing is not None:
            return probing
    state, seen = _observe(state, read_back, context, now, config)
    if config.probe:
        state = _follow_warm(state, read_back, seen, context, now, config)
    if state.blocked is not None or state.ignored or desired is None:
        return GuardResult(state)
    if state.retry and state.written is not None:
        # Our own write failed, or waited: what the device shows says nothing about others.
        return _send(
            _zero_answered(state, seen), desired, WriteKind.RESEND, now, config, seen.trace
        )
    if config.probe and state.lowest_water is not None:
        lowest = _lowest_step(state, desired, read_back, seen, now, config, context)
        if lowest is not None:
            return lowest
    judged = classify(state, read_back, seen, now, config)
    if judged is ChangeClass.NOT_JUDGED and _replaced_unread(state, desired, seen, now, config):
        judged = _start_phase(state, read_back, seen, now, config)  # it failed before the change
    if config.probe and _probe_replaces(state, judged, seen, now):
        value = _probe_now(state, desired, read_back, seen, now, config, context)
        if value is not None and read_back is not None:
            if state.warm_steps >= STEADY_STEPS:
                return _start_probe(state, value, read_back, desired, seen, now, config)
            waiting = _wait_for_warm(state, seen)
            if waiting is not None:
                return GuardResult(waiting)
            state = replace(state, warm_waits=0)  # it never holds: judged as any other value
    if judged is ChangeClass.ZERO and _zero_due(state, seen, config):
        return _answer_zero(state, desired, seen, now, config)
    if judged is ChangeClass.OWN_LAPSE:
        state = _zero_answered(state, seen)  # the resend below answers it
    state, events, lost = _account(state, judged, read_back, seen, now)
    reaction = REACTIONS[judged]
    if reaction is Reaction.STOP:
        return GuardResult(state, None, events, lost, judged)
    if reaction is Reaction.REWRITE_ONCE:
        if state.rewritten_at is not None and now - state.rewritten_at < REWRITE_WINDOW_S:
            # A second change within a day of the one rewrite, or the rewrite not read back:
            # another controller keeps writing. Stop and report rather than fight it.
            events = (*events, GuardEvent.OUTSIDE_CHANGE)
            blocked = replace(state, blocked=GuardEvent.OUTSIDE_CHANGE)
            return GuardResult(blocked, None, events, lost, judged)
        state = replace(state, rewritten_at=now, rewrite_pending=True)
        result = _send(state, desired, WriteKind.REWRITE, now, config, seen.trace)
        return replace(result, events=events, judged=judged)
    if reaction is Reaction.RESEND:
        result = _send(state, desired, WriteKind.RESEND, now, config, seen.trace)
        return replace(result, events=events, lost=lost, judged=judged)
    return _plan(state, desired, seen, now, config, events, judged, exact=context.exact)


def classify(
    state: GuardState,
    read_back: float | None,
    seen: Observation,
    now: float,
    config: GuardConfig,
) -> ChangeClass:
    """The class of a step's read-back — the one table of decision 6, in its order
    (``docs/en/specification/scope.md`` §7): unknown; confirmed; a draw; the plugin's own lapse; a
    setpoint's 0 that has not lasted (R6.4 of W32); a held target back; the rewrite not read back;
    the fall-back set (the start phase's attempts, then lost command or another controller); the
    previous value while it is exempt (its successor not read back by its own echo; heating on/off
    within ``PREVIOUS_EXEMPT_S`` of that send, before the fall-back set, and not stuck); clipped;
    another value held two steps — the previous one too, once no longer exempt — after a
    confirmation, the timeout of the first send not read back, or a stuck heating read-back
    (KD-01)."""
    if state.written is None or not config.read_back or read_back is None or seen.kind is None:
        return ChangeClass.NOT_JUDGED
    if seen.kind is ReadKind.OURS:
        return ChangeClass.CONFIRMED
    if seen.quiet:
        return ChangeClass.NOT_JUDGED
    if config.write_type is WriteType.EXPIRING and _lapsed(state, now, config):
        return ChangeClass.OWN_LAPSE
    if seen.kind is ReadKind.ZERO:
        return ChangeClass.ZERO
    if config.write_type is WriteType.HELD and seen.returned:
        return ChangeClass.LOST_COMMAND  # its first value after it came back is not judged
    if state.rewrite_pending and state.rewritten_at is not None:
        if now - state.rewritten_at >= config.confirm_timeout_s:
            return ChangeClass.ANOTHER_CONTROLLER  # the one rewrite did not hold
        if seen.kind is not ReadKind.FALL_BACK:
            return ChangeClass.NOT_JUDGED  # the rewrite may still take
    if seen.kind is ReadKind.FALL_BACK:
        if not state.start_done:
            return _start_phase(state, read_back, seen, now, config)
        return _fall_back(state, seen, now, config)
    if seen.kind is ReadKind.PREVIOUS:
        return ChangeClass.NOT_JUDGED
    # A 0 waited out is judged as when it began: sent values since then neither make it the
    # boiler's own limit nor put it off (R6.4 of W32).
    fell_to_zero = seen.zero is not None and seen.zero.confirmed
    limit = not config.two_valued and not seen.short_zero and not fell_to_zero
    if limit and _clipped(state, read_back, config):
        return ChangeClass.CLIPPED
    if state.foreign_steps >= STEADY_STEPS and (
        state.confirmed_at is not None
        or fell_to_zero
        or _overdue(state, now, config)
        or _stuck(state, read_back, now, config)
    ):
        return ChangeClass.ANOTHER_CONTROLLER
    return ChangeClass.NOT_JUDGED


def _start_phase(
    state: GuardState,
    read_back: float | None,
    seen: Observation,
    now: float,
    config: GuardConfig,
) -> ChangeClass:
    """The start phase: an attempt fails once the read-back fell back, or has not shown the
    plugin's value its timeout after the send — shown another value then, at a change that
    replaces it (``_replaced_unread``); the third counted failure is "ignored from the start".
    An attempt with a trace of an outage in it does not count. Another controller only in the
    session after a step aside from one (``_outside_holds``)."""
    at = state.attempt_at
    overdue = at is not None and now - at >= config.confirm_timeout_s
    if not (seen.fell or overdue):
        return ChangeClass.NOT_JUDGED  # the send may still take
    counted = not (state.attempt_trace or seen.trace)
    if counted and state.failed_attempts + 1 >= START_ATTEMPTS:
        if _outside_holds(state, read_back, config):
            return ChangeClass.ANOTHER_CONTROLLER
        return ChangeClass.IGNORED_FROM_START
    return ChangeClass.FAILED_ATTEMPT


def _outside_holds(state: GuardState, read_back: float | None, config: GuardConfig) -> bool:
    """A setpoint never taken in the session after a step aside (W32): the other controller holds
    it still, at the value it showed then or at another. Not where the read-back is below every
    value the attempts sent and is not the one it showed: that may be the boiler's own limit, and
    a hand-back for it would cost a stand-alone house its heating."""
    if state.after_outside is None or read_back is None or config.two_valued:
        return False
    if _near(read_back, state.after_outside, config.tolerance):
        return True
    sent = _union(state.failed_values, state.attempt_values)
    return any(read_back >= value - config.tolerance for value in sent)


def _replaced_unread(
    state: GuardState, desired: float, seen: Observation, now: float, config: GuardConfig
) -> bool:
    """A change about to replace the start phase's attempt once its timeout has passed, the
    read-back showing another value — for a step, too briefly for another controller: that
    attempt was not read back, and fails before the next one starts."""
    at = state.attempt_at
    return (
        not state.start_done
        and seen.kind is ReadKind.OTHER
        and not seen.quiet
        and state.confirmed_at is None
        and at is not None
        and now - at >= config.confirm_timeout_s
        and not _near(desired, state.written, config.tolerance)
    )


def _fall_back(
    state: GuardState, seen: Observation, now: float, config: GuardConfig
) -> ChangeClass:
    """After the start phase: a fall-back — it came into the fall-back set now, or the value
    sent has not been read back its timeout after the send — is a lost command with a trace of
    an outage; without one, the first within an hour or one a send explains is a lost command
    too, a second that no send explains is another controller (answer E). A 0 (R6.4 of W32) is
    judged by what explained it when it began; the fourth separate one within an hour is no first
    fall-back — the short ones before it, not judged, were fall-backs too."""
    last = _latest(state.sent_at, state.fallen_at)
    waited = (
        state.confirmed_at is None and last is not None and now - last >= config.confirm_timeout_s
    )
    if not (seen.fell or waited):
        return ChangeClass.NOT_JUDGED
    zero = seen.zero
    explained = zero.explained if zero is not None and seen.fell else _explained(state, now)
    recent = _recent_fall_back(state, now) or (zero is not None and zero.at_once)
    if seen.trace or explained or not recent:
        return ChangeClass.LOST_COMMAND
    return ChangeClass.ANOTHER_CONTROLLER


def _explained(state: GuardState, now: float) -> bool:
    """A send explains a fall-back that comes before the plugin's latest send was read back, or
    within ``EXPLAINED_S`` of a change to a new value — not a keep-alive, a resend, or the one
    rewrite even where it carries a new value: the rewrite is the last chance, and a fall-back
    after it is no lost command but the next change (decided by the user, 2026-10-13)."""
    if state.confirmed_at is None:
        return True
    return state.change_at is not None and now - state.change_at <= EXPLAINED_S


def _recent_fall_back(state: GuardState, now: float) -> bool:
    return any(now - t <= FALL_BACK_WINDOW_S for t in state.fallbacks)


def _overdue(state: GuardState, now: float, config: GuardConfig) -> bool:
    """Not read back within the timeout of the first send not confirmed — later changes neither
    delay nor clear it (M9)."""
    since = state.unconfirmed_since
    return since is not None and now - since >= config.confirm_timeout_s


def _clipped(state: GuardState, read_back: float, config: GuardConfig) -> bool:
    """One value, held two steps, lower than every value sent since the first send not read
    back, across sent values at least ``CLIP_SPREAD_K`` apart: the boiler's own limit. The spread
    may fall short by ``EXACT_K``: a ramp of 1 K a minute gives 0.999 K where a step comes a moment
    early (W55)."""
    low, high = state.sent_low, state.sent_high
    return (
        state.confirmed_at is None
        and low is not None
        and high is not None
        and high - low >= CLIP_SPREAD_K - EXACT_K
        and read_back < low - config.tolerance
        and state.foreign_steps >= STEADY_STEPS
    )


def _lapsed(state: GuardState, now: float, config: GuardConfig) -> bool:
    """An expiring override the plugin stopped repeating long enough for it to lapse."""
    return state.written_at is not None and now - state.written_at > 2 * config.keepalive_s


# --- a boiler warmer than asked: the probe and its own lowest water (Q2 of W32) -----------------


def _follow_warm(
    state: GuardState,
    read_back: float | None,
    seen: Observation,
    context: GuardContext,
    now: float,
    config: GuardConfig,
) -> GuardState:
    """One other value the read-back holds, and for how many steps; what was asked for since the
    lowest water was last seen, or this session where none was; and a request shown below that
    lowest water two steps running, which then stands that low — a rise from it is a move like any
    other."""
    lowest = state.lowest_water
    if state.written is not None:
        most = state.asked_most
        most = state.written if most is None else max(most, state.written)
        state = replace(state, asked_most=most)
    if seen.kind is ReadKind.ZERO:
        return state  # skipped
    if read_back is None or seen.quiet or seen.kind is ReadKind.OURS:
        state = replace(state, warm=None, warm_steps=0, warm_after_more=False)
        if seen.kind is ReadKind.OURS:
            state = replace(state, warm_waits=0)
        shows_request = (
            read_back is not None
            and not seen.quiet
            and context.heating is True
            and read_back > ZERO_K
            and _near(read_back, state.written, config.tolerance)
        )
        state = replace(state, request_steps=state.request_steps + 1 if shows_request else 0)
        if (
            lowest is not None
            and read_back is not None
            and read_back < lowest
            and state.request_steps >= STEADY_STEPS
        ):
            state = replace(
                state,
                lowest_water=read_back,
                lowest_seen=move_to(state.lowest_seen, read_back, now),
                asked_most=None,
            )
        return state
    state = replace(state, request_steps=0)
    if _near(read_back, state.warm, config.tolerance):
        return replace(state, warm_steps=state.warm_steps + 1)
    after_more = state.asked_most is not None and state.asked_most > read_back
    return replace(state, warm=read_back, warm_steps=1, warm_after_more=after_more)


def _warmer(
    state: GuardState,
    desired: float,
    read_back: float | None,
    seen: Observation,
    config: GuardConfig,
    context: GuardContext,
) -> bool:
    """A read-back warmer than the request that may be the boiler's own lowest water: a setpoint's,
    while the plugin asks for heating, outside hot water, not above the highest water allowed, and
    not an ended probe's value."""
    highest = context.highest
    if read_back is None or highest is None or not math.isfinite(highest):
        return False
    if config.two_valued or seen.quiet or context.heating is not True:
        return False
    request = desired if state.written is None else max(desired, state.written)
    ended = state.probed is not None and _near(read_back, state.probed[1], config.tolerance)
    return request + config.tolerance < read_back <= highest and not ended


def _probe_now(
    state: GuardState,
    desired: float,
    read_back: float | None,
    seen: Observation,
    now: float,
    config: GuardConfig,
    context: GuardContext,
) -> float | None:
    """The value a probe would send now; ``None``: none is made, and the read-back is judged as
    any other value — the day's probes used up, with a verdict or without; the value already shown
    to be no lowest water; no room below the highest water; or not ``_warmer``."""
    if seen.kind not in (ReadKind.FALL_BACK, ReadKind.OTHER) or read_back is None:
        return None
    if spent(state.probes, now) or spent(state.probes_ended, now):
        return None
    if _near(read_back, state.not_lowest, config.tolerance):
        return None
    if not _warmer(state, desired, read_back, seen, config, context):
        return None
    return probe_value(read_back, context.step_k, context.highest, context.step_base)


def _probe_replaces(state: GuardState, judged: ChangeClass, seen: Observation, now: float) -> bool:
    """The three reactions a probe takes the place of (Q2, point 2): blocking, the one rewrite not
    held or already spent; "ignored from the start"; the second lost command in a row — with no
    outage to explain it."""
    if judged is ChangeClass.ANOTHER_CONTROLLER:
        return state.rewritten_at is not None and now - state.rewritten_at < REWRITE_WINDOW_S
    if judged is ChangeClass.LOST_COMMAND:
        again = seen.kind is ReadKind.FALL_BACK and state.fallen_at is not None
        return again and not seen.trace and not seen.returned
    return judged is ChangeClass.IGNORED_FROM_START


def _wait_for_warm(state: GuardState, seen: Observation) -> GuardState | None:
    """A probe is due but for the second step that shows its value: the state that waits for it —
    a fall-back seen now still to be judged at the next step. ``None``: waited long enough."""
    if state.warm_waits >= WARM_WAITS:
        return None
    return replace(state, warm_waits=state.warm_waits + 1, fell_quiet=seen.fell)


def _start_probe(
    state: GuardState,
    value: float,
    read_back: float,
    desired: float,
    seen: Observation,
    now: float,
    config: GuardConfig,
) -> GuardResult:
    """The probe's value goes out at once, without the ramp; ``written`` stays the request. Within
    the write-rate guard's interval it waits for the next step, which judges the same again."""
    if state.written_at is not None and now - state.written_at < config.min_interval_s:
        return GuardResult(replace(state, fell_quiet=seen.fell))
    counted = not state.warm_after_more
    sent_values = state.sent_values
    if state.baseline is None:
        sent_values = (*sent_values, value)  # never the value from before the plugin
    state = replace(
        state,
        probe=Probe(ProbePhase.RAISED, value, read_back, desired, now, counted),
        probed=None,
        written_at=now,
        retry=False,
        keepalive_due=False,
        unshown_since=None,
        warm_waits=0,
        sent_values=sent_values,
    )
    return GuardResult(state, WriteAction(value, WriteKind.PROBE), judged=ChangeClass.PROBING)


def _lowest_step(
    state: GuardState,
    desired: float,
    read_back: float | None,
    seen: Observation,
    now: float,
    config: GuardConfig,
    context: GuardContext,
) -> GuardResult | None:
    """A step once a lowest water was accepted: a warmer read-back within its bounds is accepted,
    the request going on — a lower one takes its place once held two steps: a single low reading
    would make the next right one a rise; one that moved further gets a new probe, held two steps.
    ``None``: judged as any other value."""
    if read_back is None or not _warmer(state, desired, read_back, seen, config, context):
        return None
    exact = context.exact
    others = (ReadKind.FALL_BACK, ReadKind.OTHER, ReadKind.PREVIOUS)
    if seen.kind in others and may_move_to(state.lowest_seen, read_back, now):
        accepted = state.lowest_water
        fell = accepted is not None and read_back < accepted - config.tolerance
        if fell and state.warm_steps < STEADY_STEPS:
            state = replace(
                state,
                last_kind=ReadKind.LOWEST_WATER,
                foreign=None,
                foreign_steps=0,
                unshown_since=None,
            )
        else:
            state = _accept(state, read_back, now)
        lowest = ChangeClass.LOWEST_WATER
        return _plan(state, desired, seen, now, config, (), lowest, exact=exact)
    # A value the boiler showed before a request of the plugin's, not taken yet, is no move.
    at, changed = state.lowest_at, state.change_at
    settled = (
        state.confirmed_at is not None
        or _overdue(state, now, config)
        or (at is not None and (changed is None or changed <= at))
    )
    value = _probe_now(state, desired, read_back, seen, now, config, context)
    if value is None or not settled:
        return None
    if state.warm_steps >= STEADY_STEPS:
        return _start_probe(state, value, read_back, desired, seen, now, config)
    waiting = _wait_for_warm(state, seen)
    if waiting is None:
        return None
    return _plan(waiting, desired, seen, now, config, (), ChangeClass.NOT_JUDGED, exact=exact)


def _accept(state: GuardState, read_back: float, now: float) -> GuardState:
    """The read-back is the boiler's own lowest water, as last accepted. Nothing else is judged
    from it: a later value starts from here."""
    return replace(
        _judged_afresh(state),
        lowest_water=read_back,
        lowest_seen=move_to(state.lowest_seen, read_back, now),
        lowest_at=now,
        asked_most=None,
        probed=None,
        fallen_at=None,
        unconfirmed_since=now,
        last_kind=ReadKind.LOWEST_WATER,
    )


def _judged_afresh(state: GuardState) -> GuardState:
    """What the read-back showed so far is no longer judged: the request has its time to show."""
    return replace(
        state,
        confirmed_at=None,
        unconfirmed_since=None,
        sent_low=None,
        sent_high=None,
        late=False,
        clip=None,
        foreign=None,
        foreign_steps=0,
        rewrite_pending=False,
        held_since=None,
        last_kind=None,
        fell_quiet=False,
        unshown_since=None,
        warm=None,
        warm_steps=0,
        warm_after_more=False,
        warm_waits=0,
    )


def _probe_step(
    state: GuardState,
    probe: Probe,
    desired: float | None,
    read_back: float | None,
    now: float,
    config: GuardConfig,
    context: GuardContext,
) -> tuple[GuardState, GuardResult | None]:
    """A step while a probe, or its return, runs: nothing else is judged. It ends early, without
    a verdict and with the request sent again, once heating is called off, hot water begins, the
    request reaches what the boiler showed or shows itself, the highest water comes down on it, a
    write of its value fails, or the plugin fell silent long enough for its value to lapse.
    ``None`` for the result: it is over, and this step's read-back is judged as usual."""
    state, quiet = _follow_draw(state, context, now)
    returned = context.returned or (read_back is not None and state.unknown_since is not None)
    if read_back is None:
        since = now if state.unknown_since is None else state.unknown_since
        state = replace(state, unknown_since=since, unknown_at=now)
    else:
        state = replace(state, unknown_since=None)
    if desired is None:
        if context.heating is not False or state.written is None:
            return state, GuardResult(state, judged=ChangeClass.PROBING)  # nothing to write
        desired = state.written
    if (
        context.heating is not True
        or quiet
        or desired >= probe.shown - config.tolerance
        or context.highest is None
        or not probe.value <= context.highest + EXACT_K
        or (config.write_type is WriteType.EXPIRING and _lapsed(state, now, config))
    ):
        return _end_probe(state, probe, desired, now, config)
    if probe.phase is ProbePhase.RETURNING:
        return _probe_return(state, probe, desired, read_back, returned, now, config, context)
    if state.retry:
        # A write of it did not go through. The request takes its place at once: an override
        # lapses within about a minute of the last value that did.
        return _end_probe(state, probe, desired, now, config)
    shows_request = _near(read_back, desired, config.tolerance) or _near(
        read_back, state.written, config.tolerance
    )
    if shows_request and not _near(read_back, probe.shown, config.tolerance):
        # The request itself shows: the warmer value is gone, and there is nothing to find out.
        return _end_probe(state, probe, desired, now, config)
    probe, verdict = follow_raised(probe, read_back, now, config.tolerance)
    if verdict is ProbeVerdict.NO_VERDICT:
        return _end_probe(state, probe, desired, now, config)
    if verdict is ProbeVerdict.NOT_FOLLOWED:
        # Another controller, as today: the probe stays readable for the hand-back.
        blocked = replace(
            state,
            probe=probe,
            probes=(*day_of(state.probes, now), probe.started_at),
            blocked=GuardEvent.OUTSIDE_CHANGE,
        )
        events = (GuardEvent.PROBE_NOT_FOLLOWED, GuardEvent.OUTSIDE_CHANGE)
        judged = ChangeClass.ANOTHER_CONTROLLER
        return blocked, GuardResult(blocked, None, events, judged=judged)
    if verdict is ProbeVerdict.FOLLOWED:
        state = replace(_judged_afresh(state), probe=probe.returning(now))
        result = _send(state, desired, WriteKind.RESEND, now, config, False)
        return result.state, replace(result, judged=ChangeClass.PROBING)
    if config.write_type is WriteType.EXPIRING:
        every: float | None = config.keepalive_s
    else:
        every = config.refresh_s
    at = state.written_at
    due = at is None or (every is not None and now - at >= every)
    held_back = config.write_type is WriteType.HELD and (returned or state.keepalive_due)
    return _repeat_probe(state, probe, now, config, due=due or held_back)


def _repeat_probe(
    state: GuardState, probe: Probe, now: float, config: GuardConfig, *, due: bool
) -> tuple[GuardState, GuardResult]:
    """The probe's value again, like any setpoint; within the write-rate guard's interval at the
    next step."""
    state = replace(state, probe=probe)
    judged = ChangeClass.PROBING
    if not due:
        return state, GuardResult(state, judged=judged)
    if state.written_at is not None and now - state.written_at < config.min_interval_s:
        state = replace(state, keepalive_due=True)
        return state, GuardResult(state, judged=judged)
    state = replace(state, written_at=now, retry=False, keepalive_due=False)
    return state, GuardResult(state, WriteAction(probe.value, WriteKind.PROBE), judged=judged)


def _probe_return(
    state: GuardState,
    probe: Probe,
    desired: float,
    read_back: float | None,
    returned: bool,
    now: float,
    config: GuardConfig,
    context: GuardContext,
) -> tuple[GuardState, GuardResult | None]:
    """The probe followed; the plugin's own request goes out again. The earlier value held for
    ``PROBE_RETURN_S``: the boiler's own lowest water. The request shown: it has none, and the
    earlier value is judged as any other from now on, with no other probe."""
    if state.retry:
        # The request did not go through: the boiler has nothing to show yet. The return's five
        # minutes run on.
        if probe.late(now):
            return _end_probe(state, probe, desired, now, config)
        state = replace(state, probe=replace(probe, held_since=None))
        result = _send(state, desired, WriteKind.RESEND, now, config, False)
        return result.state, replace(result, judged=ChangeClass.PROBING)
    requests = {sent for t, sent in state.recent if now - t <= config.confirm_timeout_s}
    if state.written is not None:
        requests.add(state.written)
    probe, verdict = follow_return(probe, read_back, requests, now, config.tolerance)
    if verdict is ProbeVerdict.NO_VERDICT:
        return _end_probe(state, probe, desired, now, config)
    probes = day_of(state.probes, now)
    # A value given up again is no lowest water that moved unseen: always counted, so that a
    # controller writing ever other values gets no probe without end.
    if probe.counted or verdict is ProbeVerdict.REQUEST_SHOWN:
        probes = (*probes, probe.started_at)
    if verdict is ProbeVerdict.REQUEST_SHOWN:
        state = replace(state, probe=None, probes=probes, not_lowest=probe.shown)
        return state, None
    seen = Observation(None, False, False, returned, False)
    exact = context.exact
    if verdict is ProbeVerdict.ACCEPTED and read_back is not None:
        state = replace(
            _accept(replace(state, lowest_seen=()), read_back, now),
            probe=None,
            probes=probes,
            not_lowest=None,
            rewritten_at=None,  # the day's one rewrite is given back
            # It takes what the plugin sends: the start phase is over.
            start_done=True,
            failed_attempts=0,
            failed_values=(),
        )
        events = (GuardEvent.LOWEST_WATER_FOUND,)
        found = ChangeClass.LOWEST_WATER
        result = _plan(state, desired, seen, now, config, events, found, exact=exact)
        return result.state, result
    state = replace(state, probe=probe)
    result = _plan(state, desired, seen, now, config, (), ChangeClass.PROBING, exact=exact)
    return result.state, result


def _end_probe(
    state: GuardState, probe: Probe, desired: float, now: float, config: GuardConfig
) -> tuple[GuardState, GuardResult]:
    """The probe, or its return, ends without a verdict: the request goes out in this very step,
    and has its time to show; the probe's value, shown for a while yet, is the plugin's own."""
    state = replace(
        _judged_afresh(state),
        probe=None,
        probed=(now, probe.value),
        probes_ended=(*day_of(state.probes_ended, now), probe.started_at),
    )
    result = _send(state, desired, WriteKind.RESEND, now, config, False)
    return result.state, result


# --- what a step sees ------------------------------------------------------------------------


def _follow_draw(state: GuardState, context: GuardContext, now: float) -> tuple[GuardState, bool]:
    """Hot water last seen, and whether nothing is judged for it: during a draw and
    ``DRAW_QUIET_S`` after it."""
    if context.dhw:
        state = replace(state, draw_at=now)
    quiet = context.dhw is True or (
        state.draw_at is not None and now - state.draw_at <= DRAW_QUIET_S
    )
    return state, quiet


def _observe(
    state: GuardState,
    read_back: float | None,
    context: GuardContext,
    now: float,
    config: GuardConfig,
) -> tuple[GuardState, Observation]:
    """Follow the read-back: hot water, an unknown read-back, the baseline, a confirmation, the
    start phase's hold, another value held, a trace within the running attempt."""
    tolerance = config.tolerance
    state, quiet = _follow_draw(state, context, now)
    if read_back is None:
        # Unknown: what the read-back shows is followed afresh once it is back (KD-01).
        state = replace(state, shown=None, shown_since=None, away_since=None, missed=())
        in_zero = state.zero is not None and not quiet  # the 0 goes on through it (R6.4 of W32)
        if quiet:
            state = _pause_zero(state)
        if config.read_back:
            state = replace(
                state,
                unknown_since=now if state.unknown_since is None else state.unknown_since,
                unknown_at=now,
                foreign=None,
                foreign_steps=0,
                # Unknown: M11's rule speaks instead — but within a 0.
                unshown_since=state.unshown_since if in_zero else None,
            )
        trace = trace_seen(_latest(context.outage_at, state.unknown_at), now)
        state = _note_attempt_trace(state, trace)
        return state, Observation(None, trace, quiet, context.returned, False)
    returned = context.returned or state.unknown_since is not None
    if state.unknown_since is not None and now - state.unknown_since >= ZERO_GAP_S:
        state = _pause_zero(state)  # an outage: a 0 after it has its two minutes afresh
    state = replace(state, unknown_since=None)
    trace = trace_seen(_latest(context.outage_at, state.unknown_at), now)
    state = _follow_shown(state, read_back, context, now, config, quiet)
    # The value written, or one sent within the timeout — not from a stuck heating read-back,
    # whose state was also sent a moment ago (KD-01).
    ours = state.written is not None and (
        _near(read_back, state.written, tolerance)
        or (
            not _stuck(state, read_back, now, config)
            and _sent_recently(state, read_back, now, config)
        )
    )
    state = _follow_zero(state, read_back, ours, trace, returned, quiet, now, config)
    short_zero = state.zero is not None and not _zero_lasted(state, now)
    has_sent = state.written is not None or bool(state.sent_values) or state.ever_confirmed
    state = follow_probed(state, read_back, config)
    if not ours and not (short_zero and has_sent) and state.probed is None:
        # A 0 seen after the plugin has sent becomes the baseline only once it has lasted; a
        # probe's value never does.
        state = _learn_baseline(state, read_back, context, quiet, config)
    kind = _kind(state, read_back, ours, context, trace, now, config)
    zero = None if state.zero is None or state.zero.standing else state.zero
    zero_falls_back = zero is not None and kind is ReadKind.FALL_BACK
    unshown = (
        not config.two_valued
        and not quiet
        and kind is not ReadKind.OURS
        and not (kind is ReadKind.FALL_BACK and not state.start_done)
    )
    state = replace(
        state,
        unshown_since=(now if state.unshown_since is None else state.unshown_since)
        if unshown
        else None,
    )
    if zero is not None and short_zero and not zero.at_once and not quiet:
        kind = ReadKind.ZERO  # not judged yet (R6.4 of W32)
    last = state.last_kind
    fell = kind is ReadKind.FALL_BACK and (
        state.fell_quiet or (last is not None and last is not ReadKind.FALL_BACK)
    )
    if kind is ReadKind.OURS:
        held_since = now if state.held_since is None else state.held_since
        state = replace(
            state,
            confirmed_at=now if state.confirmed_at is None else state.confirmed_at,
            ever_confirmed=True,
            unconfirmed_since=None,
            sent_low=None,
            sent_high=None,
            late=False,
            clip=None,
            fallen_at=None,
            rewrite_pending=False,
            held_since=held_since,
            foreign=None,
            foreign_steps=0,
            # The value written itself, not an older one still within the timeout (``recent``),
            # and by its own echo, not a stale one (Z4R3-01).
            taken=state.taken or _own_echo(state, read_back, context, now, config),
        )
        if now - held_since >= config.confirm_timeout_s:
            # The value held: the start phase is over, and a target ignored from the start takes
            # it after all.
            state = replace(state, start_done=True, ignored=False, ignored_values=())
    else:
        state = replace(state, held_since=None)
        if kind is ReadKind.ZERO:
            pass  # skipped: another value seen before it goes on being counted after it
        elif kind is ReadKind.OTHER and not quiet:
            if zero is not None:
                state = replace(state, foreign=read_back, foreign_steps=zero.steps)
            elif _near(read_back, state.foreign, tolerance):
                state = replace(state, foreign_steps=state.foreign_steps + 1)
            else:
                state = replace(state, foreign=read_back, foreign_steps=1)
        else:
            state = replace(state, foreign=None, foreign_steps=0)
    since = state.unconfirmed_since
    late = (
        state.confirmed_at is None
        and since is not None
        and now - since >= (config.confirm_timeout_s)
    )
    state = replace(state, last_kind=kind, late=late, fell_quiet=fell and quiet)
    state = _note_attempt_trace(state, trace)
    return state, Observation(kind, trace, quiet, returned, fell, zero, short_zero, zero_falls_back)


# --- a setpoint read back as 0 (R6.4 of W32) ----------------------------------------------------


def _zero_lasted(state: GuardState, now: float) -> bool:
    return state.zero_since is not None and now - state.zero_since >= ZERO_WAIT_S


def _pause_zero(state: GuardState) -> GuardState:
    """A hot-water draw, or a read-back unknown for ``ZERO_GAP_S``, within a 0: its time starts
    afresh after it, and it stays the same one — not counted again. A shorter unknown read-back
    changes nothing of it."""
    if state.zero is None:
        return state
    return replace(state, zero=replace(state.zero, steps=0), zero_since=None)


def _follow_zero(
    state: GuardState,
    read_back: float,
    ours: bool,
    trace: bool,
    returned: bool,
    quiet: bool,
    now: float,
    config: GuardConfig,
) -> GuardState:
    """The setpoint's 0 the read-back shows, from its first step to the next real value. One that
    stood before the plugin's value went out, or that is the plugin's own (its "off", its
    previous value), is judged as before; any other is counted among the hour's — but one after
    the plugin's own silence, which lets its override lapse — with what explains it now."""
    if config.two_valued:
        return state
    if abs(read_back) > ZERO_K:
        return state if state.zero is None else replace(state, zero=None, zero_since=None)
    if ours or _previous(state, read_back, now, config):
        return replace(state, zero=ZeroSpell(standing=True), zero_since=None)
    since = now if state.zero_since is None else state.zero_since
    zero = state.zero
    if state.written is None or (zero is not None and zero.standing):
        return replace(state, zero=ZeroSpell(standing=True), zero_since=since)
    if quiet:
        return _pause_zero(state)
    if zero is not None:
        return replace(state, zero=replace(zero, steps=zero.steps + 1), zero_since=since)
    lapsed = config.write_type is WriteType.EXPIRING and _lapsed(state, now, config)
    earlier = tuple(t for t in state.zeros if now - t <= ZERO_WINDOW_S)
    back = config.write_type is WriteType.HELD and returned
    at_once = not lapsed and len(earlier) + 1 >= ZERO_COUNT
    # The resend of an earlier 0, not read back yet, does not explain the fourth: only a new value
    # does. Otherwise 0 and another foreign value taking turns would never be judged.
    changed = state.change_at is not None and now - state.change_at <= EXPLAINED_S
    sent = changed if at_once else _explained(state, now)
    zero = ZeroSpell(
        at_once=at_once,
        steps=1,
        explained=lapsed or trace or back or sent,
        confirmed=state.confirmed_at is not None,
    )
    zeros = earlier if lapsed else (*earlier, now)
    return replace(state, zero=zero, zero_since=now, zeros=zeros)


def _zero_answered(state: GuardState, seen: Observation) -> GuardState:
    """The setpoint sent again for the 0 shown now, if any."""
    if seen.zero is None or state.zero is None:
        return state
    return replace(state, zero=replace(state.zero, answered=True))


def _zero_due(state: GuardState, seen: Observation, config: GuardConfig) -> bool:
    """Whether a waited 0 is to be answered now: once, at its second step — at its first where 0
    is the value from before the plugin, or a held target has just come back."""
    zero = state.zero
    if zero is None or zero.answered:
        return False
    back = config.write_type is WriteType.HELD and seen.returned
    return zero.steps >= STEADY_STEPS or seen.zero_falls_back or back


def _answer_zero(
    state: GuardState,
    desired: float,
    seen: Observation,
    now: float,
    config: GuardConfig,
) -> GuardResult:
    """The setpoint sent again for a 0 not judged yet: a gateway that restarted shows 0 too. The 0
    itself is judged later as it stood when it began (``ZeroSpell``), not by this send. A lost
    command, counted, where 0 is the value from before the plugin or a held target came back, as
    before. The write-rate guard puts it off to the next step."""
    judged = ChangeClass.ZERO
    if state.written_at is not None and now - state.written_at < config.min_interval_s:
        return GuardResult(state, judged=judged)
    lost = seen.zero_falls_back or (config.write_type is WriteType.HELD and seen.returned)
    state = _zero_answered(state, seen)
    result = _send(state, desired, WriteKind.RESEND, now, config, seen.trace)
    return replace(result, lost=lost, judged=judged)


def _note_attempt_trace(state: GuardState, trace: bool) -> GuardState:
    if trace and state.attempt_at is not None and not state.attempt_trace:
        return replace(state, attempt_trace=True)
    return state


def _own_echo(
    state: GuardState,
    read_back: float,
    context: GuardContext,
    now: float,
    config: GuardConfig,
) -> bool:
    """The read-back shows the value written by the echo of the send that wrote it (Z4R3-01): a
    report at least as new as that send, and one that cannot still be the echo of an earlier send
    of the same value — the value written in between was read back since (in order, this report
    came after it), or that earlier send is ``PREVIOUS_EXEMPT_S`` gone. Where Home Assistant shows
    no report time, any report counts."""
    tolerance = config.tolerance
    if not _near(read_back, state.written, tolerance):
        return False
    at, sent = context.reported_at, state.replaced_at
    if at is None or sent is None:
        return True
    if at < sent:
        return False  # a report from before the send
    if state.previous_taken:
        return True
    return not any(
        now - t <= PREVIOUS_EXEMPT_S and _near(value, state.written, tolerance)
        for t, value in state.left
    )


def _follow_shown(
    state: GuardState,
    read_back: float,
    context: GuardContext,
    now: float,
    config: GuardConfig,
    quiet: bool,
) -> GuardState:
    """KD-01, heating on/off: what the read-back shows at the steps. A change starts the count of
    missed sends afresh, and where it shows the value written, measures the echo delay — from the
    first send of that value since the read-back showed another, to the change as Home Assistant
    shows it (else this step); the longest of the last ``ECHO_WINDOW`` delays counts. While it
    stays, the current send of another value counts as missed once it has gone unshown
    ``ECHO_FACTOR`` times that delay plus
    ``ECHO_MARGIN_S`` — not before ``ECHOES_KNOWN`` echoes were seen, and not during a hot-water
    draw, which starts the count afresh."""
    if not config.two_valued:
        return state
    tolerance = config.tolerance
    if state.shown is None or not _near(read_back, state.shown, tolerance):
        echo, echoes, since = state.echo_s, state.echoes, state.away_since
        delays = state.echo_delays
        if since is not None and _near(read_back, state.written, tolerance):
            at = context.reported_at
            delay = (at if at is not None and since <= at <= now else now) - since
            delays = (*delays, delay)[-ECHO_WINDOW:]
            echo = max(delays)
            echoes += 1
        return replace(
            state,
            shown=read_back,
            shown_since=now,
            away_since=None,
            missed=(),
            echo_s=echo,
            echoes=echoes,
            echo_delays=delays,
        )
    if quiet:
        return replace(state, missed=()) if state.missed else state
    sent, echo, written = state.replaced_at, state.echo_s, state.written
    if (
        echo is None
        or state.echoes < ECHOES_KNOWN
        or len(state.missed) >= STUCK_SENDS  # enough to judge: no more to count
        or sent is None
        or written is None
        or _near(written, read_back, tolerance)
        or state.shown_since is None
        or sent < state.shown_since
        or now - sent < ECHO_FACTOR * echo + ECHO_MARGIN_S
        or sent in state.missed
    ):
        return state
    return replace(state, missed=(*state.missed, sent))


def _stuck(state: GuardState, value: float, now: float, config: GuardConfig) -> bool:
    """KD-01: heating on/off's read-back has shown ``value`` since before ``STUCK_SENDS`` missed
    sends of the other state, the first ``PREVIOUS_EXEMPT_S`` ago or more — stuck, or put back
    where no step sees it: judged by decision 6's classes whatever the previous state's
    exemption."""
    missed = state.missed
    return (
        config.two_valued
        and len(missed) >= STUCK_SENDS
        and now - missed[0] >= PREVIOUS_EXEMPT_S
        and _near(value, state.shown, config.tolerance)
    )


def _latest(*moments: float | None) -> float | None:
    known = [t for t in moments if t is not None]
    return max(known) if known else None


def _sent_recently(state: GuardState, value: float, now: float, config: GuardConfig) -> bool:
    """Within the tolerance of a value sent within the timeout."""
    return any(
        now - t <= config.confirm_timeout_s and _near(value, sent, config.tolerance)
        for t, sent in state.recent
    )


def _learn_baseline(
    state: GuardState,
    value: float,
    context: GuardContext,
    quiet: bool,
    config: GuardConfig,
) -> GuardState:
    """The baseline (P-07): the first known read-back of the session that is not within the
    tolerance of a value the plugin sent in this session, nor of its last command stored — seen
    before the session's first send, or after the plugin's value was read back once. Heating
    on/off alike (Z4-03): with its echo unknown at the first send, the first other state seen
    later is the one from before the plugin, as long as the plugin has sent only one state;
    once it has sent both, none is learned, and the other state is judged as such (row 13). Not
    during a hot-water draw."""
    if state.baseline is not None or quiet:
        return state
    if _near(value, context.last_command, config.tolerance):
        return state
    if any(_near(value, sent, config.tolerance) for sent in state.sent_values):
        return state
    before_any_send = not state.sent_values and state.written is None
    if before_any_send or state.ever_confirmed:
        return replace(state, baseline=value, sent_values=())
    return state


def _kind(
    state: GuardState,
    value: float,
    ours: bool,
    context: GuardContext,
    trace: bool,
    now: float,
    config: GuardConfig,
) -> ReadKind:
    if ours:
        return ReadKind.OURS
    tolerance = config.tolerance
    probed = state.probed
    if (
        probed is not None
        and now - probed[0] <= config.confirm_timeout_s
        and _near(value, probed[1], tolerance)
    ):
        return ReadKind.PREVIOUS  # a probe's value, ended a moment ago (Q2 of W32)
    if not trace and _previous(state, value, now, config):
        # The previous value, its successor not read back — heating on/off's within
        # ``PREVIOUS_EXEMPT_S`` — the value from before the plugin too: an echo not in yet, or a
        # poll not made yet, is no fall-back (K4.3); a setpoint's equal to the baseline too
        # (PB-29).
        return ReadKind.PREVIOUS
    if _near(value, state.baseline, tolerance):
        return ReadKind.FALL_BACK
    if not config.two_valued and _near(value, context.thermostat, tolerance):
        return ReadKind.FALL_BACK  # the OpenTherm thermostat's own request
    if config.two_valued and trace and state.written is not None:
        # Two values: with a trace of an outage, the other state is the device's own — a lost
        # command, not another controller (more cautious than the table's row 13).
        return ReadKind.FALL_BACK
    if _previous(state, value, now, config):
        # The value the current one replaced, the current one not read back yet: a late echo, or
        # the device holding it — a setpoint for as long as that lasts (a boiler limit, a slow
        # read-back: Z4R-01), heating on/off for ``PREVIOUS_EXEMPT_S`` only (Z4R2-03, K4.3).
        # Once it is no longer exempt, a return to it is judged: a two-valued target's other
        # state too, once the plugin has switched both ways (Z4-01).
        return ReadKind.PREVIOUS
    return ReadKind.OTHER


def _previous(state: GuardState, value: float, now: float, config: GuardConfig) -> bool:
    """``value`` is the plugin's previous one, still exempt — not from a stuck heating read-back
    (KD-01)."""
    return (
        _near(value, state.previous, config.tolerance)
        and not state.taken
        and _exempt(state, now, config)
        and not _stuck(state, value, now, config)
    )


def _exempt(state: GuardState, now: float, config: GuardConfig) -> bool:
    """A setpoint's previous value stays exempt until its successor is read back; heating
    on/off's, also only within ``PREVIOUS_EXEMPT_S`` of the send that replaced it (K4.3)."""
    if not config.two_valued:
        return True
    replaced = state.replaced_at
    return replaced is not None and now - replaced <= PREVIOUS_EXEMPT_S


# --- what a class does -----------------------------------------------------------------------


def _account(
    state: GuardState,
    judged: ChangeClass,
    read_back: float | None,
    seen: Observation,
    now: float,
) -> tuple[GuardState, tuple[GuardEvent, ...], bool]:
    """The class's bookkeeping: counters, the fall-backs without a trace, the class "ignored
    from the start", the clip. Returns the events and whether a command was lost."""
    traced = seen.trace or seen.returned
    if (
        seen.kind is ReadKind.FALL_BACK
        and judged
        in (
            ChangeClass.LOST_COMMAND,
            ChangeClass.ANOTHER_CONTROLLER,
        )
        and not traced
        and not state.rewrite_pending
    ):
        kept = tuple(t for t in state.fallbacks if now - t <= FALL_BACK_WINDOW_S)
        state = replace(state, fallbacks=(*kept, now))
    if judged is ChangeClass.LOST_COMMAND:
        return replace(state, fallen_at=now, confirmed_at=None), (), True
    if judged is ChangeClass.FAILED_ATTEMPT:
        counted = not (state.attempt_trace or seen.trace)
        state = replace(
            state,
            failed_attempts=state.failed_attempts + (1 if counted else 0),
            failed_values=_union(state.failed_values, state.attempt_values)
            if counted
            else state.failed_values,
            attempt_at=None,
            confirmed_at=None,
        )
        return state, (), False
    if judged is ChangeClass.IGNORED_FROM_START:
        values = _union(state.failed_values, state.attempt_values)
        state = replace(
            state,
            ignored=True,
            ignored_values=values,
            failed_values=values,
            failed_attempts=state.failed_attempts + 1,
            attempt_at=None,
        )
        return state, (GuardEvent.IGNORED,), False
    if judged is ChangeClass.CLIPPED:
        return replace(state, clip=read_back), (), False
    return state, (), False


def _union(values: tuple[float, ...], more: tuple[float, ...]) -> tuple[float, ...]:
    return (*values, *(v for v in more if v not in values))


def _plan(
    state: GuardState,
    desired: float,
    seen: Observation,
    now: float,
    config: GuardConfig,
    events: tuple[GuardEvent, ...],
    judged: ChangeClass,
    *,
    exact: bool = False,
) -> GuardResult:
    """Nothing to react to: a new value — beyond the tolerance of the one written, or a bound
    that must be met exactly (``exact``, F14) —, a keep-alive or a held refresh — or nothing."""
    written = state.written
    if (
        written is None
        or not _near(desired, written, config.tolerance)
        or (exact and abs(desired - written) > EXACT_K)
    ):
        result = _send(state, desired, WriteKind.CHANGE, now, config, seen.trace)
        return replace(result, events=events, judged=judged)
    written_at = state.written_at if state.written_at is not None else now
    if config.write_type is WriteType.EXPIRING:
        due = now - written_at >= config.keepalive_s
    else:  # held: refreshed with no echo required, and at once when the target is back
        refresh = config.refresh_s
        due = (
            seen.returned
            or state.keepalive_due
            or (refresh is not None and now - written_at >= refresh)
        )
    if due:
        result = _send(state, written, WriteKind.KEEPALIVE, now, config, seen.trace)
        return replace(result, events=events, judged=judged)
    return GuardResult(state, None, events, judged=judged)


def _send(
    state: GuardState,
    desired: float,
    kind: WriteKind,
    now: float,
    config: GuardConfig,
    trace: bool,
) -> GuardResult:
    """A write and its bookkeeping. A resend or a rewrite is of the value asked for now — the
    one written, unless the controller moved on. One that must wait for the write-rate guard is
    sent at the next step."""
    written = state.written
    value = written if kind is WriteKind.KEEPALIVE and written is not None else desired
    if state.written_at is not None and now - state.written_at < config.min_interval_s:
        if kind is WriteKind.KEEPALIVE:
            # A held target back: due at this step only, so kept due for the next one.
            return GuardResult(replace(state, keepalive_due=True))
        waiting = kind in (WriteKind.RESEND, WriteKind.REWRITE)
        return GuardResult(replace(state, retry=True) if waiting else state)
    if kind is WriteKind.KEEPALIVE:
        sent = replace(state, written_at=now, retry=False, keepalive_due=False)
        return GuardResult(sent, WriteAction(value, kind))
    new_value = written is None or not _near(value, written, config.tolerance)
    if kind is WriteKind.RESEND and new_value:
        kind = WriteKind.CHANGE  # the controller moved on: the new value goes
    # A new window for the first send not read back: after a confirmation, and for the one
    # rewrite, which has its own timeout; otherwise later sends neither delay nor clear it (M9).
    fresh = (
        state.confirmed_at is not None
        or state.unconfirmed_since is None
        or kind is WriteKind.REWRITE
    )
    low = value if fresh or state.sent_low is None else min(state.sent_low, value)
    high = value if fresh or state.sent_high is None else max(state.sent_high, value)
    recent = tuple((t, sent) for t, sent in state.recent if now - t <= config.confirm_timeout_s)
    left = tuple((t, gone) for t, gone in state.left if now - t <= PREVIOUS_EXEMPT_S)
    if new_value and written is not None:
        left = (*left, (now, written))
    away = state.away_since
    shown = state.shown
    if new_value and config.two_valued and away is None and shown is not None:
        # The first send of another value than the read-back shows: its echo delay counts from
        # it (KD-01).
        away = None if _near(value, shown, config.tolerance) else now
    sent_values = state.sent_values
    if state.baseline is None and all(not _near(value, v, config.tolerance) for v in sent_values):
        sent_values = (*sent_values, value)
    state = replace(
        state,
        written=value,
        written_at=now,
        sent_at=now,
        confirmed_at=None,
        previous=written if new_value else state.previous,
        taken=False if new_value else state.taken,
        previous_taken=state.taken if new_value else state.previous_taken,
        replaced_at=now if new_value else state.replaced_at,
        left=left,
        away_since=away,
        retry=False,
        keepalive_due=False,
        recent=(*recent, (now, value)),
        change_at=now if kind is WriteKind.CHANGE and new_value else state.change_at,
        unconfirmed_since=now if fresh else state.unconfirmed_since,
        sent_low=low,
        sent_high=high,
        sent_values=sent_values,
    )
    state = _attempt(state, kind, value, now, config, trace)
    return GuardResult(state, WriteAction(value, kind))


def _attempt(
    state: GuardState,
    kind: WriteKind,
    value: float,
    now: float,
    config: GuardConfig,
    trace: bool,
) -> GuardState:
    """The start phase's attempts: every send (a change or a resend) starts one; a change within
    a running attempt's timeout belongs to it."""
    if state.start_done:
        return state
    running = state.attempt_at is not None and now - state.attempt_at < config.confirm_timeout_s
    if running and kind is WriteKind.CHANGE:
        return replace(state, attempt_values=_union(state.attempt_values, (value,)))
    return replace(state, attempt_at=now, attempt_values=(value,), attempt_trace=trace)


def _clock(state: GuardState, now: float, config: GuardConfig) -> GuardState:
    """The wall clock went back (C9): the keep-alive is due now, not once the clock catches up
    (the gateway gives the boiler back after a minute without it), and every other moment later
    than now counts as now."""
    if state.written_at is not None and now < state.written_at:
        state = replace(state, written_at=now - config.keepalive_s)
    moved: dict[str, Any] = {}
    for item in fields(state):
        value = getattr(state, item.name)
        if item.name in (
            "written",
            "previous",
            "sent_low",
            "sent_high",
            "baseline",
            "clip",
            "shown",
            "echo_s",
            "warm",
            "lowest_water",
            "asked_most",
            "not_lowest",
            "after_outside",
        ):
            continue  # values and lengths, not moments
        if item.name == "foreign":
            continue
        if isinstance(value, float) and value > now:
            moved[item.name] = now
    if any(t > now for t in state.fallbacks):
        moved["fallbacks"] = tuple(min(t, now) for t in state.fallbacks)
    if any(t > now for t in state.zeros):
        moved["zeros"] = tuple(min(t, now) for t in state.zeros)
    if any(t > now for t in state.probes):
        moved["probes"] = tuple(min(t, now) for t in state.probes)
    if any(t > now for t in state.probes_ended):
        moved["probes_ended"] = tuple(min(t, now) for t in state.probes_ended)
    if any(t > now for t, _v in state.lowest_seen):
        moved["lowest_seen"] = tuple((min(t, now), v) for t, v in state.lowest_seen)
    if state.probed is not None and state.probed[0] > now:
        moved["probed"] = (now, state.probed[1])
    if state.probe is not None:
        moved["probe"] = state.probe.clamped(now)
    if any(t > now for t, _v in state.recent):
        moved["recent"] = tuple((min(t, now), v) for t, v in state.recent)
    if any(t > now for t, _v in state.left):
        moved["left"] = tuple((min(t, now), v) for t, v in state.left)
    if any(t > now for t in state.missed):
        moved["missed"] = tuple(min(t, now) for t in state.missed)
    return replace(state, **moved) if moved else state
