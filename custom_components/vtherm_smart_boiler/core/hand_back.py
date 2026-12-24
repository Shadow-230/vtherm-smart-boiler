"""The hand-back's evidence: what shows a release, when a steady third value means another
controller holds a target, and when a two-valued target's change is a lost command.

The safe hand-back (``docs/en/specification/scope.md`` §5; the user's decision of 2026-09-26/27)
writes the lowest water temperature first, then heating on where the boiler returns to a thermostat
or its own control, then the release — one part after another at once, waiting for no read-back.
Only the confirmation waits for the read-back, and what counts as a release depends on the target:

- a held value target (the device keeps the last value it was given: ESPHome, DIYLess and the
  like): only the hand-back value, read back within half a kelvin;
- an expiring value target, or a gateway: the hand-back value (``CS=0`` read back as 0), or a
  value more than half a kelvin from both the plugin's last value and the lowest just written —
  the device's own value, back once the override lapsed; on a gateway with an OpenTherm
  thermostat also its own request, where its entity is mapped (PB-10: the OTGW firmware over
  MQTT passes it on after ``CS=0`` and never shows 0);
- a held value target whose hand-back value hands the device to its own control (F27, J4 of
  2026-11-30): as an expiring one — the device's own value is the expected result, not another
  controller's — but its own value counts only once the hand-back write got through in this
  debt and with no trace of an outage or a restart since (F7: a device that lost the command
  comes back with its own start value, and is written again);
- the timeout method, judged only once the device's own timeout has run since the last write
  (before it, by the user's declaration, the device holds the lowest): the read-back back at the
  session's baseline (the value from before the plugin), or away from both the plugin's last
  value and the lowest — a device whose own value moves (decision 5 of 0.2.3, SB-04);
- a two-valued target (the heating switch, the external-control switch): its hand-back state.

Where the plugin's last value is unknown, a value away from the lowest counts only once it was
reported after the command. A read-back without a value never shows a release.

Another controller (decision "Safe hand-back", W3, W6): a held value target whose read-back shows
the same third value — neither the plugin's, nor the lowest, nor the hand-back value — at two
retry checks a minute apart (three over two minutes with hot water unknown; no judgement during a
draw or for two minutes after it) is held by another controller: the hand-back counts as done
there and is not retried — judged only once the plugin's hand-back write to it got through in
this debt, and never while a trace of an outage of the target or its device, or a restart, seen
since that write says the device lost the command (F7: a held master that restarts during the
hand-back comes back with its own start value), which stays owed and is written again. A
two-valued target counts as held by another once its hand-back state was read back and then
changed with no trace of an outage; with a trace, the command was lost and is written again.
A held target handed to its own control is never judged so: its own value is the expected result
(F27), and such a steady value, never reported again after the command, is its release. All
values provisional (K4).
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

RELEASE_TOLERANCE_K = 0.5  # a read-back within this of a value shows it
HELD_UNCONFIRMED_S = 10.0  # a held target not released this long after its release: an alarm
# The timeout method (decision 5 of 0.2.3): the device's own timeout as the form takes it, 1 to
# 60 min, and where none is stored (an entry from before the field) the shortest — the alarm
# then rather too early than too late; provisional, K4.
DEVICE_TIMEOUT_BOUNDS_S = (60.0, 3600.0)
DEVICE_TIMEOUT_DEFAULT_S = 60.0
TIMEOUT_RELEASE_S = 180.0  # not released this long after the device's timeout: an alarm
FOREIGN_CHECKS = 2  # retry checks, a minute apart, showing the same third value
FOREIGN_CHECKS_DHW_UNKNOWN = 3  # the same with hot water unknown: over two minutes
DHW_QUIET_S = 120.0  # no judgement during a hot-water draw or this long after it (W6)
OUTAGE_WINDOW_S = 300.0  # an outage this recent makes a two-valued change a lost command (X1's)
UNAVAILABLE_STATES = frozenset({"unavailable", "unknown"})


class CheckKind(StrEnum):
    """How a target shows that the hand-back reached it."""

    VALUE = "value"  # a held value target: the hand-back value
    # An expiring value target, a gateway, or a held one handed to its own control (F27).
    LEAVES_VALUE = "leaves_value"
    BACK_TO_BASELINE = "back_to_baseline"  # the timeout method
    SWITCH = "switch"  # a two-valued target: its hand-back state


class CheckSource(StrEnum):
    """Where the evidence comes from."""

    SEPARATE = "separate"  # a read-back apart from the written entity: it confirms
    SELF = "self"  # the written entity itself: the same check, shown unverified
    ASSUMED = "assumed"  # an entity with ``assumed_state``: no check, done once written


class HandBackConfirmation(StrEnum):
    """Where the last hand-back stands, as shown."""

    CONFIRMED = "confirmed"
    CONFIRMED_BY_GATEWAY = "confirmed_by_gateway"
    UNVERIFIED = "unverified"
    WAITING = "waiting"
    NOT_CONFIRMED = "not_confirmed"
    TAKEN_BY_OTHER = "taken_by_other"


class SwitchVerdict(StrEnum):
    RELEASED = "released"  # it shows its hand-back state
    WAITING = "waiting"  # not shown yet: owed, and retried
    LOST = "lost"  # it left that state with a trace of an outage: written again
    TAKEN = "taken"  # it left that state with no trace: another controller holds it


@dataclass(frozen=True, slots=True)
class ReleaseRule:
    """What a value target's release is judged against (``None``: not known)."""

    kind: CheckKind
    expected: float | None = None  # the hand-back value; 0 on a gateway (``CS=0``)
    release_from: float | None = None  # the plugin's last value
    lowest: float | None = None  # the lowest water temperature the hand-back wrote first
    baseline: float | None = None  # the value from before the session (the timeout method)
    # The device's own request as another entity shows it: a gateway's OpenTherm thermostat.
    own: float | None = None
    # A probe's value the boiler may still hold (Q2 of W32): ours, and never another's.
    probe: float | None = None


def _near(value: float, other: float | None, tolerance: float) -> bool:
    return other is not None and abs(value - other) <= tolerance


def _away_from_ours(
    rule: ReleaseRule, read_back: float, reported_after: bool, tolerance: float
) -> bool:
    """Reported after the command, and more than ``tolerance`` from the lowest, from the plugin's
    last value and from a probe's (where known): a polled read-back one ramp step behind, not
    reported since the command, is no release (PB-30)."""
    if not reported_after or _near(read_back, rule.lowest, tolerance):
        return False
    return not any(_near(read_back, ours, tolerance) for ours in (rule.release_from, rule.probe))


def value_check_kind(*, held: bool, own_control: bool) -> CheckKind:
    """How a value hand-back's release shows: a held target keeps the hand-back value it was
    given; an expiring one lapses to the device's own value. F27 (J4, 2026-11-30): a held target
    whose hand-back value hands the device to its own control shows that control's value too —
    judged as an expiring one, so it is never taken for another controller's."""
    return CheckKind.VALUE if held and not own_control else CheckKind.LEAVES_VALUE


def released(
    rule: ReleaseRule,
    read_back: float | None,
    reported_after: bool,
    tolerance: float = RELEASE_TOLERANCE_K,
    own_value_counts: bool = True,
) -> bool:
    """Whether a value target's read-back shows its release. ``reported_after``: the read-back
    reported something after the hand-back's command. ``own_value_counts``: whether a value away
    from ours may be the device's own — not while a held device may have lost the command (F7),
    where only the hand-back value shows the release."""
    if read_back is None:
        return False
    if rule.kind is CheckKind.VALUE:
        return _near(read_back, rule.expected, tolerance)
    if rule.kind is CheckKind.BACK_TO_BASELINE:
        return _near(read_back, rule.baseline, tolerance) or _away_from_ours(
            rule, read_back, reported_after, tolerance
        )
    if rule.kind is CheckKind.LEAVES_VALUE:
        return (
            _near(read_back, rule.expected, tolerance)
            or _near(read_back, rule.own, tolerance)
            or (own_value_counts and _away_from_ours(rule, read_back, reported_after, tolerance))
        )
    return False


def timeout_lapsed(since_write_s: float, timeout_s: float) -> bool:
    """Whether the device's own timeout has run since the hand-back's last write: before it, by
    the user's declaration, the device still holds the lowest just written, so no read-back
    shows a release yet (decision 5 of 0.2.3)."""
    return since_write_s >= timeout_s


def timeout_late(since_write_s: float, timeout_s: float) -> bool:
    """Whether a timeout hand-back not released by now shows as failed: three minutes after the
    device's own timeout."""
    return since_write_s >= timeout_s + TIMEOUT_RELEASE_S


def third_value(
    rule: ReleaseRule, read_back: float | None, tolerance: float = RELEASE_TOLERANCE_K
) -> bool:
    """A read-back that holds neither the plugin's last value, nor a probe's, nor the lowest, nor
    the hand-back value: someone else's, or the boiler's during a hot-water draw."""
    if read_back is None:
        return False
    return not any(
        _near(read_back, value, tolerance)
        for value in (rule.release_from, rule.probe, rule.lowest, rule.expected)
    )


@dataclass(frozen=True, slots=True)
class ForeignWatch:
    """A third value a held target's read-back holds at consecutive retry checks."""

    value: float
    checks: int = 1
    dhw_unknown: bool = False  # hot water was unknown at one of them: three checks needed


def watch_foreign(
    watch: ForeignWatch | None,
    read_back: float | None,
    third: bool,
    dhw: bool | None,
    dhw_recent: bool,
    tolerance: float = RELEASE_TOLERANCE_K,
) -> tuple[ForeignWatch | None, bool]:
    """One retry check of a held value target: the watch after it, and whether another
    controller holds the target. ``third``: the read-back holds a third value; ``dhw``: hot water
    now (``None``: unknown); ``dhw_recent``: a draw within ``DHW_QUIET_S``, which gives no
    judgement (W6)."""
    if not third or read_back is None or dhw is True or dhw_recent:
        return None, False
    if watch is None or not _near(read_back, watch.value, tolerance):
        watch = ForeignWatch(read_back, 1, dhw is None)
    else:
        watch = ForeignWatch(watch.value, watch.checks + 1, watch.dhw_unknown or dhw is None)
    needed = FOREIGN_CHECKS_DHW_UNKNOWN if watch.dhw_unknown else FOREIGN_CHECKS
    return watch, watch.checks >= needed


def third_value_judged(
    delivered_at: float | None,
    outage_at: float | None,
    now: float,
    window: float = OUTAGE_WINDOW_S,
) -> bool:
    """Whether a held value target's read-back may be judged for another controller's third
    value (F7): only once the plugin's hand-back write to it got through in this debt
    (``delivered_at``: when that write ended, ``None`` before), and not while a trace of an
    outage of the target or its device, or a restart, seen after it and within ``window``
    (``outage_at``: the last such trace) says the device lost the command. One seen later than
    now — the wall clock set back — counts."""
    if delivered_at is None:
        return False
    return outage_at is None or outage_at <= delivered_at or now - outage_at > window


def judge_switch(
    state: str | None,
    expected: str,
    seen: bool,
    trace: bool,
    known: Collection[str] | None = ("on", "off"),
) -> SwitchVerdict:
    """A two-valued target: released in its hand-back state. Once it was read back in that
    state, another known state means another controller — or, with a trace of an outage, a lost
    command. Before that, or without a known state, it stays owed. ``known``: the states it
    shows once known; ``None``: any it reports but unavailable or unknown (a relay's boiler
    thermostat entity, whose modes are its states — X8)."""
    if state == expected:
        return SwitchVerdict.RELEASED
    if known is None:
        shown = state is not None and state not in UNAVAILABLE_STATES
    else:
        shown = state in known
    if not seen or not shown:
        return SwitchVerdict.WAITING
    return SwitchVerdict.LOST if trace else SwitchVerdict.TAKEN


class RestartKind(StrEnum):
    """What an optional restart indicator shows (Q3.7)."""

    UPTIME = "uptime"  # a duration since the start: a restart makes it fall
    COUNTER = "counter"  # a restart count: a restart makes it go up (a reset, down)
    BOOT_TIME = "boot_time"  # the moment of the last start: a restart moves it


def restart_seen(before: float | None, after: float | None, kind: RestartKind) -> bool:
    """Whether a restart indicator's change from ``before`` to ``after`` shows a restart — a
    trace of an outage, where the device's entities may never have gone unavailable (the OTGW
    firmware over MQTT, EMS-ESP; Q3.7). A value not known shows nothing: its being unavailable or
    unknown is a trace of its own."""
    if before is None or after is None:
        return False
    if kind is RestartKind.UPTIME:
        return after < before
    return after != before


def outage_seen(
    outages: Mapping[str, float],
    entities: Iterable[str],
    now: float,
    window: float = OUTAGE_WINDOW_S,
) -> bool:
    """Whether one of ``entities`` was unavailable, unknown or missing within ``window`` before
    ``now`` (``outages``: when each was last seen so). One seen later than now — the wall clock
    set back — counts."""
    return any(now - outages[entity] <= window for entity in entities if entity in outages)


@dataclass(frozen=True, slots=True)
class TargetView:
    released: bool
    taken: bool
    source: CheckSource


def shown(
    targets: Sequence[TargetView], gateway: bool, failing: bool
) -> HandBackConfirmation | None:
    """Where the hand-back stands for the user, by its weakest target: still owed (sent again
    every minute once ``failing``), then taken by another controller, then unverified (only the
    written entity, or an optimistic one, shows it), else confirmed — by the gateway on a
    gateway path. ``None`` without a hand-back."""
    if not targets:
        return None
    if any(not t.released and not t.taken for t in targets):
        return HandBackConfirmation.NOT_CONFIRMED if failing else HandBackConfirmation.WAITING
    if any(t.taken for t in targets):
        return HandBackConfirmation.TAKEN_BY_OTHER
    if any(t.source is not CheckSource.SEPARATE for t in targets):
        return HandBackConfirmation.UNVERIFIED
    if gateway:
        return HandBackConfirmation.CONFIRMED_BY_GATEWAY
    return HandBackConfirmation.CONFIRMED
