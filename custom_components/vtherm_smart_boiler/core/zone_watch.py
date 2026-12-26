"""Decision 3: the recognition period, each zone's grace, and every zone unknown.

The zones report one by one after a start, and VT shows a placeholder while it starts a
thermostat — "off", before its first refresh neither ``is_ready`` nor the rest of its state
(observed with VT 10.4.0, 2026-09-28), kept for good while none of its devices reports (check C,
2026-10-06) — so nothing VT shows then is taken for an answer, nor after the recognition period:

- **The recognition period** runs from the control unit's start (Home Assistant starting, the
  entry reloading), and again whenever every zone stops answering at once — all of them
  answered at the step before (VT reloading). No new decision is taken until every zone has
  reported since it began — VT shows it started, and its mode and data are known — or for at
  most ``RECOGNITION_S``, and never before Home Assistant runs. The zones are the rooms VT
  hands over (I12.11): with none known yet — VT has not handed its thermostats over — only the
  time ends it, never an empty list. Whether the period running is the one after the start, or
  one VT's reload began, is kept: the controller holds VT's "off" at the end of the start's
  (I23).
- **The grace:** a zone that stops answering after it answered — unknown, or showing again that
  VT has not started it (a thermostat's reload) — keeps its last answer for ``GRACE_S`` from when
  it went away, also when the recognition period ends meanwhile (SB-28); then it drops out and
  the known zones decide. A zone that never answered has no last answer: one still not answering
  when the recognition period ends drops out at once. Nothing of it is stored: the recognition
  period covers restarts.
- **Every zone unknown:** since when no configured zone is known, for the repair issue that
  follows after ``NO_ZONE_ISSUE_S`` (every mode, the monitor only included).
- **Silent rooms** (W32, Q1): since when each room of which VT gives nothing has been so, while
  another room is known — the repair that names them after ``NO_ZONE_ISSUE_S``, for information
  only. Not counted during the recognition period, nor while Home Assistant starts, so a reload
  of VT raises none; a room VT does not count, or removed, is no room here, and one marked outside
  the boiler on purpose is never listed, whether VT counts it or not.
- **VT's decision unknown** (PB-03, I12): since when the zones are known but VT's central
  boiler's helper is neither on nor off — the same end state, and a repair issue after
  ``NO_ZONE_ISSUE_S``. The controller follows it after the demand.

A fact about the zones, not the session: it is followed at every step, whatever holds control,
and switching control off and on does not start it again. A house without a control unit has one
too, followed by the monitor at each refresh for the two repairs alone.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

from .readings import ZoneState

RECOGNITION_S = 600.0  # decided: at most ten minutes (decision 3)
GRACE_S = 600.0  # decided: ten minutes (decision 3)
NO_ZONE_ISSUE_S = 600.0  # every zone unknown this long: the repair issue (decision 3)


@dataclass(frozen=True, slots=True)
class ZoneWatch:
    begun: bool = False  # the first step has been seen: the recognition period began then
    recognition_since: float | None = None  # the running recognition period began; None: none
    reported: frozenset[str] = frozenset()  # zones that reported since it began
    last: Mapping[str, ZoneState] = field(default_factory=dict)  # each zone's last answer
    lost_at: Mapping[str, float] = field(default_factory=dict)  # a zone in its grace: since
    all_answering: bool = False  # at the last step, every configured zone answered
    unknown_since: float | None = None  # every configured zone unknown since then
    unjudged_since: float | None = None  # zones known, VT's decision unknown since then
    # I23: the recognition period running now is the one after the control unit's start — not
    # one VT's reload began.
    at_start: bool = False
    # W32, Q1: each room that is not known, since when — only outside the recognition period.
    silent_since: Mapping[str, float] = field(default_factory=dict)


def in_recognition(watch: ZoneWatch) -> bool:
    """The recognition period runs, or the unit has just started and seen no step yet."""
    return not watch.begun or watch.recognition_since is not None


def graced(watch: ZoneWatch) -> dict[str, ZoneState]:
    """The last answer of each zone in its grace period: it stands for the zone in demand."""
    return {zone_id: watch.last[zone_id] for zone_id in watch.lost_at if zone_id in watch.last}


def no_zone_issue_due(watch: ZoneWatch, now: float) -> bool:
    """Every configured zone has been unknown for ``NO_ZONE_ISSUE_S``: the repair issue."""
    return issue_due(watch.unknown_since, now)


def silent_rooms(watch: ZoneWatch, now: float) -> tuple[str, ...]:
    """The rooms that have given nothing for ``NO_ZONE_ISSUE_S`` while another room is known,
    sorted (W32, Q1). With every room unknown the repair of "no zone known" tells alone."""
    if watch.unknown_since is not None:
        return ()
    return tuple(
        sorted(
            zone_id
            for zone_id, since in watch.silent_since.items()
            if now - since >= NO_ZONE_ISSUE_S
        )
    )


def vt_unknown_issue_due(watch: ZoneWatch, now: float) -> bool:
    """VT's decision unknown, the zones known, for ``NO_ZONE_ISSUE_S`` (PB-03, I12)."""
    return issue_due(watch.unjudged_since, now)


def unjudged_since(previous: float | None, unjudged: bool, now: float) -> float | None:
    """Since when VT's decision is unknown while zones are known (``None``: it is known, or no
    zone is known)."""
    if not unjudged:
        return None
    return now if previous is None else _not_after(previous, now)


def issue_due(unknown_since: float | None, now: float) -> bool:
    """Every configured zone unknown since ``unknown_since``, for ``NO_ZONE_ISSUE_S``."""
    return unknown_since is not None and now - unknown_since >= NO_ZONE_ISSUE_S


def every_zone_unknown_since(
    previous: float | None,
    zones: Sequence[ZoneState],
    now: float,
    max_age: float | None,
) -> float | None:
    """Since when no configured zone is known (``None``: one is, or none is configured), a
    recognition period included."""
    if not zones or any(zone.is_known(now, max_age) for zone in zones):
        return None
    return now if previous is None else _not_after(previous, now)


def _not_after(since: float, now: float) -> float:
    """A wait begun later than now means the wall clock was set back: it begins now (C9)."""
    return min(since, now)


def follow_zones(
    watch: ZoneWatch,
    zones: Sequence[ZoneState],
    now: float,
    max_age: float | None,
    *,
    starting: bool = False,
    outside: Collection[str] = (),
) -> ZoneWatch:
    """The watch after a step that saw ``zones`` — every configured zone — at ``now``.
    ``starting``: Home Assistant is starting, so the recognition period cannot end yet and
    its clock has not started (PB-53). ``outside``: the rooms marked outside the boiler on
    purpose, which VT may count all the same: never silent rooms, else like any other."""
    ids = [zone.zone_id for zone in zones]
    answering = {zone.zone_id: zone for zone in zones if zone.has_reported(now, max_age)}
    since = watch.recognition_since
    reported = watch.reported
    at_start = watch.at_start
    if not watch.begun:
        since, reported, at_start = now, frozenset(), True
    elif since is None and ids and not answering and watch.all_answering:
        # Every zone stopped answering at once: VT reloads.
        since, reported, at_start = now, frozenset(), False
    if since is not None:
        # PB-53: while Home Assistant starts the clock waits — the period runs from the first
        # step with Home Assistant running, however long the start took.
        since = now if starting else _not_after(since, now)
        reported = reported | answering.keys()
        # No room known yet is VT not having handed its thermostats over (I12.11): only time.
        done = (bool(ids) and all(zone_id in reported for zone_id in ids)) or (
            now - since >= RECOGNITION_S
        )
        if done and not starting:
            since, reported = None, frozenset()
    last = {zone_id: state for zone_id, state in watch.last.items() if zone_id in ids}
    lost_at: dict[str, float] = {}
    for zone_id in ids:
        if zone_id in answering:
            last[zone_id] = answering[zone_id]
            continue
        if zone_id not in last:
            continue  # never answered: no last answer, no grace
        lost = _not_after(watch.lost_at.get(zone_id, now), now)
        if now - lost >= GRACE_S:
            del last[zone_id]  # dropped out: the known zones decide
        else:
            lost_at[zone_id] = lost
    # No zone known while Home Assistant starts is VT not started yet: no issue then (PB-53).
    unknown_since = (
        None if starting else every_zone_unknown_since(watch.unknown_since, zones, now, max_age)
    )
    # Silent rooms: counted only once the recognition period is over and Home Assistant runs, so
    # a start or VT's reload waits its own course (Q1). A clock set back starts the wait anew.
    silent_since = (
        {}
        if starting or since is not None
        else {
            zone.zone_id: _not_after(watch.silent_since.get(zone.zone_id, now), now)
            for zone in zones
            if zone.zone_id not in answering and zone.zone_id not in outside
        }
    )
    return ZoneWatch(
        begun=True,
        recognition_since=since,
        reported=reported,
        last=last,
        lost_at=lost_at,
        all_answering=bool(ids) and len(answering) == len(ids),
        unknown_since=unknown_since,
        unjudged_since=watch.unjudged_since,  # the controller follows it after the demand
        at_start=at_start and since is not None,
        silent_since=silent_since,
    )


def start_period_ends(before: ZoneWatch, after: ZoneWatch) -> bool:
    """I23: the recognition period after the control unit's start ends at this step — it ran at
    the step before (``before``), and no longer runs (``after``)."""
    return before.at_start and before.recognition_since is not None and not in_recognition(after)
