"""The plugin's journal, for the Boiler page's Journal tab
(``docs/en/development/plans/plan-i10-boiler-page.md``, I10.6): what the plugin decided and why.

Each look at control and the alarms is compared with the one before: the heat call on and off,
the water setpoint from its first value while control holds the boiler and then each change of at
least ``WATER_STEP_K`` from the value last journaled (so a ramp's small steps add up), a circuit's
need holding the water, heating held on through VT's activation delay (I23), control handed back
and taken again, an alarm raised, changed and ended; each with the reasons control gave. The first
look after a start journals control taking the boiler again — a restart's or a reload's takeover,
the heat call, the hold through VT's delay, the water and a circuit's need, as it takes them (J4
I10.10, F18). An alarm that cannot be judged now stays as it was. Kept
``JOURNAL_DAYS`` days and ``JOURNAL_MAX`` entries at most, the oldest dropped first (provisional,
K4). The journal only watches: it changes nothing.

I16.2 (the owner's decision 4 of 2026-12-01): an event raised keeps what it found as its reason —
the long burn's class — and its evidence (``core.why``), taken when it came on. The evidence is
kept on the newest ``WHY_MAX`` entries only, the older keeping their lines (provisional, K4).

I20.5 (the owner: "descriptions must be complete"; activation and return to normal are distinct
records and the time in alarm is counted — ISA-18.2, through Siemens' 2021 white paper, p.14):

- an alarm's start, its change and its end are entries of their own. A change of its level or of
  what it found while it stays on is ``ALARM_CHANGED``, old and new, never a new start;
- each end (``ALARM_OFF``) says how long the alarm lasted, why it ended (``Ended``) and what it
  last found;
- the plugin's stop ends each alarm still on, then journals the stop with its cause (``Cause``);
- after a start, each alarm on is journaled: "still on after the restart" (``STILL_ON``) where
  the last run's stop saw it on (``on_at_stop``), with when it came on; else a start of its own.
  An alarm off at the first look stays the silent baseline;
- ``STARTED`` says why the plugin started (``start_cause``).

Entries kept before I20.5 stay as they are: their new fields are absent, nothing is migrated.

I22.19 (the owner, 2026-12-08: a save must be told apart, and serve a rollback): a settings save
lists each field it changed, before → after with its unit (``Change``, ``option_changes``) —
entities as their IDs, the MQTT top topic and node only as changed, never their values. Entries
kept before it have no changes: they read as they were.

I26.2: the hold of VT's "off" moving — at most once a day — is an entry of its own
(``VT_OFF_HOLD``): the hold now and before, in seconds, and the rule it follows.

I28.5: a circuit behind a mixing valve the plugin runs — its target while control drives it, from
its first value and then each change of at least ``MIXING_STEP_K`` from the value last journaled
(``MIXING_TARGET``, the circuit as its subject); its valve closed for safety, with the cause
(``MIXING_CLOSED``: the mixed water too hot, or its sensor lost). The alarms the close raises are
journaled as every alarm is.

W33: the outdoor cut-off (``core.outdoor_cutoff``) — one entry where it begins to hold central
heating off (``CUTOFF_START``; the first look after a start too) and one where it ends
(``CUTOFF_END``, with the status it ended into), each with the outdoor value, its source and the
threshold; nothing inside the band. A look that does not tell it leaves it as it was. Entries kept
before W33 have no threshold: they read as they were.

W34: a reset of a measured building value (``BUILDING_RESET``) and its undo
(``BUILDING_RESTORED``) are entries of their own: the value (``subject``), what it was
(``value``, none where it had none) and who pressed — ``user``, the Home Assistant user's ID,
never a name (none: an automation). Entries kept before W34 have no user: they read as they were.

W61: the limit of open valves keeping wanted heat back — ``VALVES_HELD`` once the hold has stood
for ``VALVES_TOLD_S`` (the lock alarm's own wait), dated when it began, with its cause
(``ValvesCause``), the sum of the openings (``value``, percent) and the sum a start needs
(``threshold``, percent); ``VALVES_HELD_END`` at once when it ends, with how long it held
(``duration``, from the first start) and the cause last told and the figures as last seen — only
where its start was told. A hold that changes its cause stays one hold: once the new cause has
stood for ``VALVES_TOLD_S`` one more ``VALVES_HELD`` is told, dated when the cause changed, with
the new cause and figures and no end; a cause that comes back before that tells nothing. At most
``VALVES_PAIRS_PER_DAY`` of these entries a day are told: a house that swings must not push
everything else out of the journal (provisional, K4); at the limit a change of cause is not told
and the end still is. A relay still opening is no hold. Entries kept before W61 read as they
were, and so do those kept before this rule, where a change of cause was an end and a start.
The least pause after heating (W4) is never told — there may be dozens a day —, and a hold of the
limit that goes on after one is told from there.
W66 (S6): while the cause is that a room too small to heat alone waits for others, a hold, or a
change to that cause, is told only after ``SMALL_ROOMS_TOLD_S``, with no figures: such a room's
relay calls and stops with each of VT's cycles.

W9 (R41): each room with a valve held open until the boiler's pump stops — ``VALVE_HOLD`` as its
first valve is held and ``VALVE_HOLD_END`` as its last one is let go, with that one's cause
(``core.valve_hold.Cause``); the room as the subject. At most ``VALVES_PAIRS_PER_DAY`` such pairs a
day are told, counted apart from the limit's: past that neither the start nor its end.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any, TypeGuard

from .hot_water_request import Last, duration_to_charge
from .outdoor_cutoff import CutoffState
from .valve_watch import LOCK_TOLD_S
from .why import Why, why_from_stored, why_to_stored

JOURNAL_DAYS = 14
JOURNAL_MAX = 2000
WHY_MAX = 100  # entries keeping their evidence: some 4 KB each at most (``core.why``'s bounds)
WATER_STEP_K = 1.0
MIXING_STEP_K = 1.0  # I28.5: a mixed circuit's target, journaled on a change this large
CIRCUIT_NEED = "limit_circuit_need"  # ``core.controller.Reason.LIMIT_CIRCUIT_NEED``
DELAY_HELD = "activation_delay_held"  # ``core.controller.Reason.ACTIVATION_DELAY_HELD`` (I23)
DAY = 86400.0
# W61: the limit of open valves is told once it has held this long, as the lock's alarm is, and
# at most this many holds a day (provisional, K4).
VALVES_TOLD_S = LOCK_TOLD_S
# W66 (S6): ... this long where a room too small to heat alone waits for others (provisional, K4).
SMALL_ROOMS_TOLD_S = 1800.0
VALVES_PAIRS_PER_DAY = 24
# I20.5: an alarm's start after the plugin's start, on when the last run stopped (``Entry.cause``).
STILL_ON = "still_on"


class Kind(StrEnum):
    STARTED = "started"  # the plugin started, and why (``Cause``)
    STOPPED = "stopped"  # the plugin stopped, and why (``Cause``)
    CALL_ON = "call_on"  # the boiler called for heat
    CALL_OFF = "call_off"  # the call ended, and why
    WATER = "water"  # the water setpoint written
    CIRCUIT_NEED = "circuit_need"  # a circuit's need holds the water up
    CIRCUIT_NEED_END = "circuit_need_end"
    # I23: heating held on through VT's activation delay — the plugin heated when VT began to
    # wait; its end is VT's "on" (nothing to journal) or the call going off (``CALL_OFF``).
    DELAY_HOLD = "delay_hold"
    HANDED_BACK = "handed_back"  # control no longer holds the boiler
    # The stop's own hand-back went out, or was tried, and the boiler's device did not show it
    # before the stop: control let go, the hand-back stays owed and the next start sends it
    # again (its repair issue tells meanwhile). Never said to be made.
    HAND_BACK_UNCONFIRMED = "hand_back_unconfirmed"
    # I23.5: the stop of a settings save's reload kept the boiler instead of handing it back —
    # its setpoint lapses by itself within a minute where the next run does not take it up.
    KEPT_AT_SAVE = "kept_at_save"
    TOOK_OVER = "took_over"  # control holds the boiler again
    ALARM_ON = "alarm_on"  # an alarm raised, or still on after a start (``STILL_ON``)
    ALARM_CHANGED = "alarm_changed"  # I20.5: its level or finding changed while it stays on
    ALARM_OFF = "alarm_off"  # an alarm ended: how long it lasted and why (``Ended``)
    SETTINGS = "settings"  # the settings saved, from the page or the settings
    # -- I22.2 (agent A): the hot-water request -------------------------------------------------
    HOT_WATER_REQUEST = "hot_water_request"  # "heat hot water now" pressed: the request is on
    # The request off: ``cause`` its outcome (``core.hot_water_request.Outcome``), ``since`` the
    # press, ``duration`` the seconds to the charge's start (none without a charge).
    HOT_WATER_REQUEST_END = "hot_water_request_end"
    # -- end of I22.2's kinds -------------------------------------------------------------------
    # I22.19: the boiler's interface restarted, as control's restart indicator showed it
    # (``at``), and the seconds until control's commands went out again (``duration``; none
    # where control did not hold the boiler, or let it go first) — ``core.interface_restart``.
    INTERFACE_RESTART = "interface_restart"
    # I26.2: the hold of VT's "off" moved — ``value`` the hold now and ``previous`` the one
    # before, in seconds; its rule as the one reason (``core.off_hold.HoldSource``).
    VT_OFF_HOLD = "vt_off_hold"
    # I28.5: a mixed circuit's target while control drives it — ``subject`` the circuit,
    # ``value`` the target now and ``previous`` the one last journaled, °C; and its valve closed
    # for safety — ``subject`` the circuit, ``cause`` "too_hot" or "sensor_lost"
    # (``core.mixing.SafetyCause``).
    MIXING_TARGET = "mixing_target"
    MIXING_CLOSED = "mixing_closed"
    # W33: the outdoor cut-off began to hold central heating off, and stopped — ``value`` the
    # outdoor value it acted on (°C), its source as the one reason
    # (``core.curve.OutdoorSource``), ``threshold`` the threshold (°C); an end's ``cause`` the
    # status it ended into (``core.outdoor_cutoff.CutoffStatus``: below, or no live reading).
    # Nothing inside the band.
    CUTOFF_START = "cutoff_start"
    CUTOFF_END = "cutoff_end"
    # W32 (Q2): what a probe of the setpoint found, °C (``core.probe``). The boiler's own lowest
    # water — ``value`` it, ``previous`` what the plugin asks for; or a boiler that did not
    # follow, after which control steps aside — ``value`` what it showed, ``previous`` the
    # warmer value asked for.
    LOWEST_WATER_FOUND = "lowest_water_found"
    PROBE_NOT_FOLLOWED = "probe_not_followed"
    # W34: a measured building value was reset — ``subject`` the parameter
    # (``core.parameters.ParameterKey``), ``value`` what it was, none where it had none — and the
    # reset undone — ``subject`` the parameter. ``user``: who pressed (``Entry.user``).
    BUILDING_RESET = "building_reset"
    BUILDING_RESTORED = "building_restored"
    # W61: the limit of open valves keeps wanted heat back, and stops — ``cause`` why
    # (``ValvesCause``), ``value`` the sum of the openings and ``threshold`` the sum a start
    # needs, percent; an end's ``duration`` the seconds it held, from the first start, and its
    # ``cause`` the one last told. A start is dated when it began; a change of cause in a hold is
    # one more ``VALVES_HELD`` with the new cause, dated when the cause changed, and no end.
    VALVES_HELD = "valves_held"
    VALVES_HELD_END = "valves_held_end"
    # W9 (R41): a room's valve held open for the boiler's pump, and no longer — ``subject`` the
    # room; an end's ``cause`` why (``core.valve_hold.Cause``).
    VALVE_HOLD = "valve_hold"
    VALVE_HOLD_END = "valve_hold_end"


class ValvesCause(StrEnum):
    """W61: why the limit of open valves holds: too few valves open, a room too small to heat alone
    waits for others (W66), or a valve that matters cannot be read
    (``core.controller.HeldReason``'s three reasons of the limit)."""

    TOO_CLOSED = "too_closed"
    SMALL_ROOMS = "small_rooms"
    NOT_KNOWN = "not_known"

    @property
    def told_after_s(self) -> float:
        """How long a hold, or a change to this cause, stands before it is told."""
        return SMALL_ROOMS_TOLD_S if self is ValvesCause.SMALL_ROOMS else VALVES_TOLD_S


class Cause(StrEnum):
    """Why the plugin started or stopped (I20.5). Each is known as ``start_cause`` and the stop's
    caller say: Home Assistant starting (its state not yet running at the start) or stopping
    (its stop event, or its state at the unload); a settings save (the reload the plugin's own
    options listener asks for, noted just before); the entry disabled (its ``disabled_by`` at the
    unload); any other unload while Home Assistant runs is a reload. An update is a start whose
    version differs from the one the journal kept at the last run. What the plugin cannot tell —
    the first start of a journal, a start after a stop not journaled, a stop from before I20.5 —
    is unknown."""

    HOME_ASSISTANT = "home_assistant"
    RELOAD = "reload"
    SETTINGS = "settings"
    DISABLED = "disabled"
    UPDATE = "update"  # starts only
    UNKNOWN = "unknown"  # starts only


class Ended(StrEnum):
    """Why an alarm's entry ended it (I20.5): it cleared (a look saw it off), the plugin stopped
    (an unload, a reload, Home Assistant stopping), or the settings changed (the plugin stopped
    for a settings save). Within a run the settings do not change the alarms: a save that changes
    what they judge reloads the plugin, which ends them."""

    CLEARED = "cleared"
    STOPPED = "stopped"
    SETTINGS = "settings"


type Scalar = str | int | float | bool | None
type Value = Scalar | tuple[Scalar, ...]

# I22.19: the changes one save keeps, and the length of a text value kept (provisional, K4) — a
# save changes a few fields; a damaged or hand-edited entry must not fill the journal's store.
CHANGES_MAX = 200
TEXT_MAX = 200


@dataclass(frozen=True, slots=True)
class Change:
    """I22.19: one field a settings save changed — ``<section>.<key>``, a nested key dotted on
    (``control.curve.shift``), a circuit's by its place (``circuits.2.max_flow``) —, its value
    before and after (``None`` where it was not stored), and its unit. ``redacted``: a field
    told only as changed (the MQTT top topic and node), both values ``None``."""

    field: str
    before: Value
    after: Value
    unit: str | None = None
    redacted: bool = False


@dataclass(frozen=True, slots=True)
class Entry:
    at: float
    kind: Kind
    reasons: tuple[str, ...] = ()  # control's reasons, the call's, or what the settings changed
    value: float | None = None  # the water now, °C; the hold of VT's "off" now, s (I26.2)
    previous: float | None = None  # the water last journaled, °C; the hold before, s (I26.2)
    subject: str | None = None  # the alarm's entity key, or where the settings were saved from
    level: str | None = None  # an alarm's level ("warning", "alarm")
    why: Why | None = None  # I16.2: an event's evidence, taken when it came on
    # I20.5: a start's or a stop's ``Cause``; an alarm's end, its ``Ended``; ``STILL_ON`` for an
    # alarm on after a start that was on at the last stop.
    cause: str | None = None
    duration: float | None = None  # I20.5: an alarm's end, seconds since it came on
    since: float | None = None  # I20.5: an alarm still on after a start: when it came on
    was_level: str | None = None  # I20.5: an alarm changed: its level before
    was_reason: str | None = None  # I20.5: an alarm changed: what it found before
    changes: tuple[Change, ...] = ()  # I22.19: a settings save's fields, before → after
    threshold: float | None = None  # W33: the outdoor cut-off's threshold, °C
    # W34: the Home Assistant user who pressed a reset or its undo, by ID; none: an automation,
    # and an entry of another kind. Never a name here, never in the assistants' answers or the
    # diagnostics download.
    user: str | None = None


@dataclass(frozen=True, slots=True)
class ValvesHeld:
    """W61: the limit of open valves keeps back heat that is wanted — its ``cause``, the sum of
    the openings now and the sum a start needs, percent (``None``: not known)."""

    cause: ValvesCause
    sum_pct: float | None = None
    limit_pct: float | None = None


@dataclass(frozen=True, slots=True)
class Observed:
    """One look at control and the alarms."""

    controlling: bool  # control holds the boiler (its mode is neither off nor handed back)
    called: bool | None  # the boiler called for heat; ``None`` while not told
    call_reason: str | None  # why not called
    water: float | None  # the water setpoint written, °C
    reasons: tuple[str, ...]  # control's reasons now
    # Each alarm by its entity key, with its level while active; ``None``: it cannot be judged
    # now. An alarm not listed is clear.
    alarms: Mapping[str, str | None] = field(default_factory=dict)
    # I16.2: what an active event found (the long burn's class), and the evidence taken when it
    # came on or its finding changed — by the alarm's key.
    findings: Mapping[str, str] = field(default_factory=dict)
    whys: Mapping[str, Why] = field(default_factory=dict)
    # I28.5: each mixed circuit's target while control drives it (°C), and the circuits whose
    # valve is closed for safety, with the cause.
    mixing_targets: Mapping[str, float] = field(default_factory=dict)
    mixing_closed: Mapping[str, str] = field(default_factory=dict)
    # W33: the outdoor cut-off as control followed it (``ControlDecision.cutoff``); ``None``: not
    # told at this look — it stays as it was.
    cutoff: CutoffState | None = None
    # W61: the limit of open valves keeping wanted heat back (``None``: none) where it is known at
    # this look (``valves_known``). Not known — before control's first step, while it waits for
    # data — the journal keeps what it had. Control not holding the boiler is known: no hold.
    valves: ValvesHeld | None = None
    valves_known: bool = True


@dataclass(frozen=True, slots=True)
class ValvesTold:
    """W61: a hold told — its first start's moment, the cause last told, and the figures last
    seen."""

    at: float
    cause: ValvesCause
    sum_pct: float | None = None
    limit_pct: float | None = None


@dataclass(frozen=True, slots=True)
class ValvesWatch:
    """W61: the hold as followed — since when it has stood unbroken, the start told (if any), and
    whether a start or a change of cause was left untold for the day's limit, which it stays until
    the hold ends; ``changed``: since when a cause other than the one told has stood, and which.
    W66: ``small``: a hold not told yet, its cause at the last look rooms too small to heat alone:
    ``since`` then begins anew with another cause."""

    since: float | None = None
    told: ValvesTold | None = None
    muted: bool = False
    changed: tuple[float, ValvesCause] | None = None
    small: bool = False


@dataclass(frozen=True, slots=True)
class JournalState:
    last: Observed | None = None  # the last look, its unknown alarms filled from the one before
    water: float | None = None  # the water last journaled, while control holds the boiler
    # I20.5: when each alarm on came on, where known (its start, or the last run's).
    since: Mapping[str, float | None] = field(default_factory=dict)
    # I20.5: the alarms on at the last run's stop (``on_at_stop``) not judged yet in this one.
    was_on: Mapping[str, float | None] = field(default_factory=dict)
    stopped: bool = False  # I20.5: the stop journaled; nothing more follows
    # I28.5: each mixed circuit's target last journaled, while control drives it.
    mixing: Mapping[str, float] = field(default_factory=dict)
    # W61: the limit of open valves' hold, and when the holds told in the last day began.
    valves: ValvesWatch = field(default_factory=ValvesWatch)
    valve_starts: tuple[float, ...] = ()


def follow(state: JournalState, now: Observed, at: float) -> tuple[JournalState, tuple[Entry, ...]]:
    """The entries ``now`` makes against the last look, and the state for the next."""
    previous = state.last
    alarms = _alarms(now.alarms, None if previous is None else previous.alarms)
    findings = _findings(now, alarms, previous)
    was_cutoff = None if previous is None else previous.cutoff
    seen = Observed(
        now.controlling,
        now.called,
        now.call_reason,
        now.water,
        now.reasons,
        alarms,
        findings,
        mixing_targets=now.mixing_targets,
        mixing_closed=now.mixing_closed,
        cutoff=was_cutoff if now.cutoff is None else now.cutoff,
        valves=now.valves,
        valves_known=now.valves_known,
    )
    if previous is None:
        entries, water = _start(now, at)
    else:
        entries, water = _control(state, previous, now, at)
    entries.extend(_cutoff(was_cutoff, now.cutoff, at))
    watch, starts, valves = _valves(state, now, at)
    entries.extend(valves)
    mixing = _mixing(state, previous, now, at, entries)
    since = dict(state.since)
    before = {} if previous is None else previous.alarms
    before_found = {} if previous is None else previous.findings
    for key in sorted(alarms):
        level, finding = alarms[key], findings.get(key)
        reasons = () if finding is None else (finding,)
        why = now.whys.get(key)
        if key not in before:
            if key in state.was_on:  # on when the last run stopped
                since[key] = state.was_on[key]
                entries.append(
                    Entry(
                        at,
                        Kind.ALARM_ON,
                        reasons,
                        subject=key,
                        level=level,
                        why=why,
                        cause=STILL_ON,
                        since=since[key],
                    )
                )
            else:
                since[key] = at
                entries.append(Entry(at, Kind.ALARM_ON, reasons, subject=key, level=level, why=why))
        elif level != before[key] or finding != before_found.get(key):
            entries.append(
                Entry(
                    at,
                    Kind.ALARM_CHANGED,
                    reasons,
                    subject=key,
                    level=level,
                    why=why,
                    was_level=before[key],
                    was_reason=before_found.get(key),
                )
            )
    for key in sorted(before):
        if key not in alarms:
            entries.append(_end(key, at, Ended.CLEARED, since.pop(key, None), before_found))
    # Judged now, on or off: no longer waiting to be told whether it is still on.
    was_on = {k: v for k, v in state.was_on.items() if k in now.alarms and now.alarms[k] is None}
    state = JournalState(
        seen, water, since, was_on, mixing=mixing, valves=watch, valve_starts=starts
    )
    return state, tuple(entries)


def _cutoff(before: CutoffState | None, now: CutoffState | None, at: float) -> list[Entry]:
    """W33: the outdoor cut-off beginning to hold — the first look after a start included — or
    ending, against the last look told (``before``; ``None``: none, as not holding). Nothing at a
    look that does not tell it (``now`` ``None``), nor while it holds or stays off — so nothing
    inside the band."""
    if now is None:
        return []
    held = before is not None and before.holding
    if now.holding == held:
        return []
    threshold = now.threshold
    if threshold is None and before is not None:
        threshold = before.threshold
    return [
        Entry(
            at,
            Kind.CUTOFF_START if now.holding else Kind.CUTOFF_END,
            () if now.source is None else (str(now.source),),
            value=now.value,
            cause=None if now.holding else str(now.status),
            threshold=threshold,
        )
    ]


def _valves(
    state: JournalState, now: Observed, at: float
) -> tuple[ValvesWatch, tuple[float, ...], list[Entry]]:
    """W61: the limit of open valves keeping wanted heat back. A hold is told once it has stood
    for ``VALVES_TOLD_S``, dated when it was first seen; its end at once, with how long it held
    (from the first start) and the cause last told, where its start was told. A told hold whose
    cause changes stays one hold: once the new cause has stood for ``VALVES_TOLD_S`` one more
    ``VALVES_HELD`` is told, dated when the cause changed, with no end; a cause that comes back
    before that tells nothing. Where rooms too small to heat alone are the cause now, both waits
    are ``SMALL_ROOMS_TOLD_S`` (W66); a hold not told yet that changes from that cause to another
    counts from the change, as the other cause did not hold before. That cause has no figures, so
    the ones last seen stay as they are while exactly one of the two, the cause told and the cause
    now, is it: an end never tells one cause with the other's figures. Past
    ``VALVES_PAIRS_PER_DAY`` starts in a day a hold is left untold, and a change of cause likewise
    — the end is told all the same. A look that does not tell it (``valves_known`` false) leaves all
    as it was. Returns the watch, the moments the last day's starts began, and the entries."""
    watch = state.valves
    starts = tuple(t for t in state.valve_starts if at - DAY < t <= at)
    if not now.valves_known:
        return watch, starts, []
    held = now.valves
    if held is None:
        end = [] if watch.told is None else [_valves_end(watch.told, at)]
        return ValvesWatch(), starts, end
    # A moment later than now — the wall clock set back — counts from now.
    since = at if watch.since is None else min(watch.since, at)
    told, muted, changed, entries = watch.told, watch.muted, watch.changed, []
    began = None  # when the hold, or its new cause, began, once it is due to be told
    small = held.cause is ValvesCause.SMALL_ROOMS
    if told is None:
        changed = None
        if watch.small and not small:
            since = at
        if not muted and at - since >= held.cause.told_after_s:
            began = since
    else:
        if small is (told.cause is ValvesCause.SMALL_ROOMS):
            told = replace(told, sum_pct=held.sum_pct, limit_pct=held.limit_pct)
        if held.cause is told.cause:
            changed = None  # the cause came back before the change was told: nothing
        elif not muted:
            if changed is None or changed[1] is not held.cause:
                changed = (at, held.cause)
            if at - min(changed[0], at) >= held.cause.told_after_s:
                began = min(changed[0], at)
                changed = None
    if began is not None:
        if len(starts) < VALVES_PAIRS_PER_DAY:
            told = ValvesTold(
                began if told is None else told.at, held.cause, held.sum_pct, held.limit_pct
            )
            starts += (began,)
            entries.append(
                Entry(
                    began,
                    Kind.VALVES_HELD,
                    value=held.sum_pct,
                    threshold=held.limit_pct,
                    cause=held.cause,
                )
            )
        else:
            muted = True
    return ValvesWatch(since, told, muted, changed, small and told is None), starts, entries


def _valves_end(told: ValvesTold, at: float) -> Entry:
    """W61: the hold ended at ``at``: its cause and the figures last seen, and how long it held."""
    return Entry(
        at,
        Kind.VALVES_HELD_END,
        value=told.sum_pct,
        threshold=told.limit_pct,
        cause=told.cause,
        duration=max(0.0, at - told.at),
    )


def valve_starts(
    entries: Iterable[Entry], now: float, kind: Kind = Kind.VALVES_HELD
) -> tuple[float, ...]:
    """W61: when the holds the journal told in the last day began, so that the day's limit holds
    across a restart. W9: with its ``kind``, those of the valves held open."""
    return tuple(
        entry.at for entry in entries if entry.kind is kind and now - DAY < entry.at <= now
    )


def _mixing(
    state: JournalState, previous: Observed | None, now: Observed, at: float, entries: list[Entry]
) -> dict[str, float]:
    """I28.5: each mixed circuit's target while control drives it — its first value, then each
    change of ``MIXING_STEP_K`` or more from the one last journaled — and each valve newly closed
    for safety, added to ``entries``; the targets last journaled."""
    kept = dict(state.mixing) if previous is not None and now.controlling else {}
    for circuit in sorted(now.mixing_targets if now.controlling else {}):
        target, last = now.mixing_targets[circuit], kept.get(circuit)
        if last is None or abs(target - last) >= MIXING_STEP_K:
            entries.append(
                Entry(at, Kind.MIXING_TARGET, subject=circuit, value=target, previous=last)
            )
            kept[circuit] = target
    before = {} if previous is None else previous.mixing_closed
    for circuit in sorted(now.mixing_closed):
        cause = now.mixing_closed[circuit]
        if before.get(circuit) != cause:
            entries.append(Entry(at, Kind.MIXING_CLOSED, subject=circuit, cause=cause))
    return {circuit: value for circuit, value in kept.items() if circuit in now.mixing_targets}


def _control(
    state: JournalState, previous: Observed, now: Observed, at: float
) -> tuple[list[Entry], float | None]:
    """Control's entries against the last look, and the water last journaled."""
    entries: list[Entry] = []
    if previous.controlling and not now.controlling:
        entries.append(Entry(at, Kind.HANDED_BACK, now.reasons))
    elif now.controlling and not previous.controlling:
        entries.append(Entry(at, Kind.TOOK_OVER, now.reasons))
    if now.called is True and previous.called is not True:
        entries.append(Entry(at, Kind.CALL_ON, now.reasons))
    elif previous.called is True and now.called is not True:
        reason = () if now.call_reason is None else (now.call_reason,)
        entries.append(Entry(at, Kind.CALL_OFF, reason))
    if DELAY_HELD in now.reasons and DELAY_HELD not in previous.reasons:
        entries.append(Entry(at, Kind.DELAY_HOLD, now.reasons))
    water = state.water if now.controlling else None
    if (
        now.controlling
        and now.water is not None
        and (water is None or abs(now.water - water) >= WATER_STEP_K)
    ):
        entries.append(Entry(at, Kind.WATER, now.reasons, value=now.water, previous=water))
        water = now.water
    need, needed = CIRCUIT_NEED in now.reasons, CIRCUIT_NEED in previous.reasons
    if need and not needed:
        entries.append(Entry(at, Kind.CIRCUIT_NEED, now.reasons, value=now.water))
    elif needed and not need:
        entries.append(Entry(at, Kind.CIRCUIT_NEED_END, now.reasons, value=now.water))
    return entries, water


def _start(now: Observed, at: float) -> tuple[list[Entry], float | None]:
    """The first look after a start: control holding the boiler took it again."""
    if not now.controlling:
        return [], None
    entries = [Entry(at, Kind.TOOK_OVER, now.reasons)]
    if now.called is True:
        entries.append(Entry(at, Kind.CALL_ON, now.reasons))
    if DELAY_HELD in now.reasons:
        entries.append(Entry(at, Kind.DELAY_HOLD, now.reasons))
    if now.water is not None:
        entries.append(Entry(at, Kind.WATER, now.reasons, value=now.water))
    if CIRCUIT_NEED in now.reasons:
        entries.append(Entry(at, Kind.CIRCUIT_NEED, now.reasons, value=now.water))
    return entries, now.water


def _end(
    key: str, at: float, ended: Ended, since: float | None, findings: Mapping[str, str]
) -> Entry:
    """An alarm's end: why, how long since it came on (where known), what it last found."""
    finding = findings.get(key)
    return Entry(
        at,
        Kind.ALARM_OFF,
        () if finding is None else (finding,),
        subject=key,
        cause=ended,
        duration=None if since is None else max(0.0, at - since),
    )


def stopped(state: JournalState, at: float, cause: Cause) -> tuple[JournalState, tuple[Entry, ...]]:
    """I20.5: the plugin stops — each alarm still on ended, "the settings changed" where a
    settings save stopped it, else "the plugin stopped"; then the stop with its cause. Once."""
    if state.stopped:
        return state, ()
    last = state.last
    ended = Ended.SETTINGS if cause is Cause.SETTINGS else Ended.STOPPED
    entries = (
        []
        if last is None
        else [
            _end(key, at, ended, state.since.get(key), last.findings) for key in sorted(last.alarms)
        ]
    )
    if state.valves.told is not None:  # W61: a hold told ends with the run, as the alarms do
        entries.append(_valves_end(state.valves.told, at))
    entries.append(Entry(at, Kind.STOPPED, cause=cause))
    last = None if last is None else replace(last, alarms={}, findings={})
    return JournalState(last, state.water, {}, {}, stopped=True, mixing=state.mixing), tuple(
        entries
    )


def on_at_stop(entries: Iterable[Entry]) -> dict[str, float | None]:
    """I20.5: the alarms on when the journal's last run ended, with when each came on where the
    journal keeps it: those its stop ended, and those a run left on without a stop journaled
    (Home Assistant cut off). A journal from before I20.5 ended its alarms at the stop unsaid:
    those on at its stop count the same. A start older than the journal's days is not known."""
    on: dict[str, float | None] = {}
    ended: dict[str, float | None] = {}
    for entry in entries:
        key = entry.subject
        if entry.kind is Kind.STARTED:
            on, ended = {}, {}
        elif entry.kind is Kind.STOPPED:
            ended.update(on)
            on = {}
        elif key is None:
            continue
        elif entry.kind is Kind.ALARM_ON:
            if key not in on:
                on[key] = entry.since if entry.cause == STILL_ON else entry.at
        elif entry.kind is Kind.ALARM_CHANGED:
            on.setdefault(key, None)
        elif entry.kind is Kind.ALARM_OFF:
            began = on.pop(key, None)
            if entry.cause in (Ended.STOPPED, Ended.SETTINGS):
                if began is None and entry.duration is not None:
                    began = entry.at - entry.duration
                ended[key] = began
    return {**ended, **on}


def start_cause(
    entries: Sequence[Entry],
    *,
    home_assistant_starting: bool,
    kept_version: str | None,
    version: str | None,
) -> Cause:
    """I20.5: why the plugin starts — an update where the version differs from the one the
    journal kept at its last run (both known); else Home Assistant starting; else the stop just
    before it, where it was a reload, a settings save or the entry disabled (the entry enabled
    again); else unknown."""
    if kept_version is not None and version is not None and kept_version != version:
        return Cause.UPDATE
    if home_assistant_starting:
        return Cause.HOME_ASSISTANT
    last = entries[-1] if entries else None
    if (
        last is not None
        and last.kind is Kind.STOPPED
        and last.cause in (Cause.RELOAD, Cause.SETTINGS, Cause.DISABLED)
    ):
        return Cause(last.cause)
    return Cause.UNKNOWN


def _alarms(
    now: Mapping[str, str | None], before: Mapping[str, str | None] | None
) -> dict[str, str | None]:
    """The active alarms with their levels; one that cannot be judged now as it was."""
    active: dict[str, str | None] = {k: v for k, v in now.items() if v is not None}
    for key, level in now.items():
        if level is None and before is not None and key in before:
            active[key] = before[key]
    return active


def _findings(
    now: Observed, alarms: Mapping[str, str | None], before: Observed | None
) -> dict[str, str]:
    """What each active alarm found; one that cannot be judged now keeps what it found."""
    found: dict[str, str] = {}
    for key in alarms:
        finding = now.findings.get(key)
        if finding is None and now.alarms.get(key) is None and before is not None:
            finding = before.findings.get(key)
        if finding is not None:
            found[key] = finding
    return found


def settings_saved(
    at: float, source: str, changed: Iterable[str], changes: Iterable[Change] = ()
) -> Entry:
    """The settings saved from ``source`` ("page" or "settings"), naming the sections that
    changed and, I22.19, each field before → after (``option_changes``)."""
    return Entry(
        at, Kind.SETTINGS, tuple(changed), subject=source, changes=tuple(changes)[:CHANGES_MAX]
    )


def option_changes(
    before: object,
    after: object,
    *,
    units: Mapping[str, str],
    redacted: Collection[str] = frozenset(),
) -> tuple[Change, ...]:
    """I22.19: each field that differs between two sets of options, in the order the new ones
    keep them, then those only the old ones had — ``CHANGES_MAX`` at most. A field absent on one
    side is ``None`` there (one a migration added or removed). A nested mapping is followed key
    by key; a list of mappings (the circuits) item by item, an item matched by its ``id`` and
    named by its place in the new list (one gone, after the new list's); any other list is one
    value. A value of the wrong type is told as it is, made storable: a text or a number kept, a
    number that is not finite as its text, anything else as its text, a text cut to
    ``TEXT_MAX``. ``units``: each field's unit by its key without a place
    (``circuits.max_flow``). ``redacted``: the keys told only as changed, never their values.
    Options that are no mapping hold no field."""
    old, new = _flat(_aligned(before, after)), _flat(after)
    changes: list[Change] = []
    for name in dict.fromkeys([*new, *old]):
        was, now = old.get(name), new.get(name)
        if _same(was, now):
            continue
        path = name.split(".")
        hidden = path[-1] in redacted
        unit = units.get(".".join(part for part in path if not part.isdigit()))
        changes.append(
            Change(name, None if hidden else was, None if hidden else now, unit, redacted=hidden)
        )
        if len(changes) == CHANGES_MAX:
            break
    return tuple(changes)


def _records(value: object) -> TypeGuard[Sequence[Mapping[Any, Any]]]:
    """A list of mappings, as the circuits are stored."""
    return (
        isinstance(value, list | tuple)
        and bool(value)
        and all(isinstance(item, Mapping) for item in value)
    )


def _ids(items: Sequence[Mapping[Any, Any]]) -> list[str] | None:
    """Each item's ``id``; ``None`` where one has none, or two share one: matched by place."""
    ids = [item.get("id") for item in items]
    if not all(isinstance(i, str) and i for i in ids) or len(set(ids)) < len(ids):
        return None
    return [str(i) for i in ids]


def _aligned(before: object, after: object) -> object:
    """``before`` with each list of mappings in ``after``'s order by ``id``: an item the new list
    does not have is put after its items, and the place of one the old list did not have holds
    nothing — so each field is named by its place in the new list."""
    if isinstance(before, Mapping) and isinstance(after, Mapping):
        return {key: _aligned(value, after.get(key)) for key, value in before.items()}
    if not (_records(before) and _records(after)):
        return before
    old, new = _ids(before), _ids(after)
    if old is None or new is None:
        return [_aligned(item, other) for item, other in zip(before, after, strict=False)] + list(
            before[len(after) :]
        )
    by_id = dict(zip(old, before, strict=True))
    placed = [_aligned(by_id.get(key, {}), item) for key, item in zip(new, after, strict=True)]
    return placed + [item for key, item in zip(old, before, strict=True) if key not in new]


def option_fields(options: object) -> dict[str, Value]:
    """I22.20: every field ``options`` stores, by its dotted name as ``option_changes`` names
    it, its value made storable; none where the options are no mapping."""
    return _flat(options)


def _flat(options: object) -> dict[str, Value]:
    """Every field of ``options`` by its dotted name (``option_changes``)."""
    flat: dict[str, Value] = {}
    if isinstance(options, Mapping):
        _walk(options, "", flat)
    return flat


def _walk(value: object, name: str, flat: dict[str, Value]) -> None:
    if isinstance(value, Mapping):
        if not value and name:
            flat[name] = None  # an empty section, or a circuit's place that holds nothing
        for key, item in value.items():
            _walk(item, f"{name}.{key}" if name else str(key), flat)
    elif _records(value):
        for place, item in enumerate(value, start=1):
            _walk(item, f"{name}.{place}", flat)
    else:
        flat[name] = _storable(value)


def _storable(value: object) -> Value:
    """A value as the journal keeps it: a flag, a finite number, a text cut to ``TEXT_MAX`` or
    nothing; a list of them; anything else as its text."""
    if isinstance(value, list | tuple):
        return tuple(_scalar(item) for item in value)
    return _scalar(value)


def _scalar(value: object) -> Scalar:
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, int | float):
        return value if math.isfinite(value) else str(value)
    text = value if isinstance(value, str) else repr(value)
    return text[:TEXT_MAX]


def _same(a: Value, b: Value) -> bool:
    """Two values are the same where equal and alike: 25 and 25.0 are, True and 1 are not."""
    if isinstance(a, tuple) and isinstance(b, tuple):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, tuple) or isinstance(b, tuple):
        return False
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    return a == b


# -- I22.2 (agent A): the hot-water request's entries -------------------------------------------


def hot_water_requested(at: float) -> Entry:
    """ "Heat hot water now" pressed at ``at``: the request is on."""
    return Entry(at, Kind.HOT_WATER_REQUEST)


def hot_water_request_ended(last: Last, at: float | None = None) -> Entry:
    """The request off, at its end: the outcome as ``cause``, the press as ``since``, and the
    seconds to the charge's start as ``duration`` — none without a charge. ``at``: when it is
    journaled, where not at its end — a request the last run left on, found at a start, is
    journaled then, after the start's own entry."""
    return Entry(
        last.ended_at if at is None else at,
        Kind.HOT_WATER_REQUEST_END,
        cause=last.outcome.value,
        since=last.asked_at,
        duration=duration_to_charge(last),
    )


# -- end of I22.2's entries ---------------------------------------------------------------------
def interface_restarted(at: float, duration: float | None) -> Entry:
    """I22.19: the boiler's interface restarted at ``at``; ``duration`` the seconds until
    control's commands went out again — none where they did not while it held the boiler, and
    none for one that is not a finite number; never below 0 (the wall clock set back)."""
    wait = None if duration is None or not math.isfinite(duration) else max(0.0, duration)
    return Entry(at, Kind.INTERFACE_RESTART, duration=wait)


def off_hold_moved(at: float, hold_s: float, previous_s: float, source: str) -> Entry:
    """I26.2: the hold of VT's "off" moved at ``at`` to ``hold_s`` from ``previous_s``, in
    seconds, following ``source`` (``core.off_hold.HoldSource``: default, learned, minimum)."""
    return Entry(at, Kind.VT_OFF_HOLD, (source,), value=hold_s, previous=previous_s)


@dataclass(frozen=True, slots=True)
class RoomHold:
    """W9: a room with valves held open now: how many, and whether the start was told."""

    valves: int
    told: bool


def valve_hold(
    before: RoomHold | None,
    at: float,
    room_id: str,
    *,
    begun: bool,
    cause: str | None,
    starts: Sequence[float],
) -> tuple[RoomHold | None, Entry | None]:
    """W9: a valve of ``room_id`` held open from ``at``, or no longer, with the ``cause``; by the
    room's hold ``before`` and when the holds told in the last day began (``starts``). Returns the
    room's hold after it, and the entry: a room's hold is told as its first valve is held and ended
    as its last one is let go, past ``VALVES_PAIRS_PER_DAY`` starts in a day neither."""
    valves = 0 if before is None else before.valves
    if begun:
        if before is not None:
            return replace(before, valves=valves + 1), None
        told = len(starts) < VALVES_PAIRS_PER_DAY
        return RoomHold(1, told), Entry(at, Kind.VALVE_HOLD, subject=room_id) if told else None
    if before is None:
        return None, None  # its start is not known
    if valves > 1:
        return replace(before, valves=valves - 1), None
    end = Entry(at, Kind.VALVE_HOLD_END, subject=room_id, cause=cause)
    return None, end if before.told else None


def lowest_water_found(at: float, lowest: float | None, asked: float | None) -> Entry:
    """W32 (Q2): the boiler holds a lowest water of its own, ``lowest``, while the plugin asks for
    ``asked`` (°C; ``None``: not known)."""
    return Entry(at, Kind.LOWEST_WATER_FOUND, value=lowest, previous=asked)


def probe_not_followed(at: float, shown: float | None, asked: float | None) -> Entry:
    """W32 (Q2): the boiler showed ``shown`` and did not follow the warmer value ``asked`` for once
    (°C; ``None``: not known)."""
    return Entry(at, Kind.PROBE_NOT_FOLLOWED, value=shown, previous=asked)


def building_reset(at: float, parameter: str, value: float | None, user: str | None) -> Entry:
    """W34: a measured building value, ``parameter``, was reset at ``at``; ``value`` what it was
    (none where it had none; a number that is not finite is told as none), ``user`` who pressed
    (none: an automation)."""
    kept = None if value is None or not math.isfinite(value) else float(value)
    return Entry(at, Kind.BUILDING_RESET, value=kept, subject=parameter, user=_user(user))


def building_restored(at: float, parameter: str, user: str | None) -> Entry:
    """W34: the reset of ``parameter`` was undone at ``at`` by ``user`` (none: an automation)."""
    return Entry(at, Kind.BUILDING_RESTORED, subject=parameter, user=_user(user))


def _user(raw: object) -> str | None:
    """A user ID as kept: a non-empty text of at most ``TEXT_MAX`` characters; anything else —
    a wrong type, an empty or an overlong text — is none, and the entry stays."""
    if isinstance(raw, str) and 0 < len(raw) <= TEXT_MAX:
        return raw
    return None


def prune(entries: Iterable[Entry], now: float) -> list[Entry]:
    """The entries of the last ``JOURNAL_DAYS`` days, ``JOURNAL_MAX`` at most, oldest first; the
    evidence on the newest ``WHY_MAX`` of them that carry one."""
    kept = [entry for entry in entries if entry.at >= now - JOURNAL_DAYS * DAY][-JOURNAL_MAX:]
    carrying = [k for k, entry in enumerate(kept) if entry.why is not None]
    for k in carrying[: max(0, len(carrying) - WHY_MAX)]:
        kept[k] = replace(kept[k], why=None)
    return kept


def entry_to_stored(entry: Entry) -> dict[str, Any]:
    stored: dict[str, Any] = {"at": round(entry.at, 1), "kind": entry.kind.value}
    if entry.reasons:
        stored["reasons"] = list(entry.reasons)
    if entry.value is not None:
        # W34: a reset's value may be a heat loss in kW/K, which three decimals tell (0.187).
        stored["value"] = round(entry.value, 3 if entry.kind is Kind.BUILDING_RESET else 2)
    if entry.previous is not None:
        stored["previous"] = round(entry.previous, 2)
    if entry.subject is not None:
        stored["subject"] = entry.subject
    if entry.level is not None:
        stored["level"] = entry.level
    if entry.why is not None:
        stored["why"] = why_to_stored(entry.why)
    if entry.cause is not None:
        stored["cause"] = str(entry.cause)
    if entry.duration is not None:
        stored["duration"] = round(entry.duration)
    if entry.since is not None:
        stored["since"] = round(entry.since, 1)
    if entry.was_level is not None:
        stored["was_level"] = entry.was_level
    if entry.was_reason is not None:
        stored["was_reason"] = entry.was_reason
    if entry.changes:
        stored["changes"] = [change_to_stored(change) for change in entry.changes]
    if entry.threshold is not None:
        stored["threshold"] = round(entry.threshold, 2)
    if entry.user is not None:
        stored["user"] = entry.user
    return stored


def change_to_stored(change: Change) -> dict[str, Any]:
    """I22.19: a change as the store, the page and the diagnostics have it — every key present."""

    def stored(value: Value) -> Any:
        return list(value) if isinstance(value, tuple) else value

    return {
        "field": change.field,
        "before": stored(change.before),
        "after": stored(change.after),
        "unit": change.unit,
        "redacted": change.redacted,
    }


def change_from_stored(raw: object) -> Change | None:
    """A change as stored; ``None`` for one that cannot be read, which is left out."""
    if not isinstance(raw, Mapping):
        return None
    name, unit, redacted = raw.get("field"), raw.get("unit"), raw.get("redacted", False)
    if not isinstance(name, str) or not isinstance(redacted, bool):
        return None
    if unit is not None and not isinstance(unit, str):
        return None
    try:
        before, after = _value_read(raw.get("before")), _value_read(raw.get("after"))
    except ValueError:
        return None
    return Change(name, before, after, unit, redacted)


def _value_read(raw: object) -> Value:
    if isinstance(raw, list):
        return tuple(_scalar_read(item) for item in raw)
    return _scalar_read(raw)


def _scalar_read(raw: object) -> Scalar:
    if isinstance(raw, float) and not math.isfinite(raw):
        raise ValueError(raw)
    if raw is None or isinstance(raw, str | bool | int | float):
        return raw
    raise ValueError(raw)


def entry_from_stored(raw: object) -> Entry | None:
    """An entry as stored; ``None`` for one that cannot be read, which is left out. I20.5's
    fields are optional: an entry kept before them reads as it was."""
    if not isinstance(raw, Mapping):
        return None
    at, kind, reasons = raw.get("at"), raw.get("kind"), raw.get("reasons", [])
    if not _number(at) or not isinstance(kind, str) or kind not in Kind._value2member_map_:
        return None
    if not isinstance(reasons, list) or not all(isinstance(r, str) for r in reasons):
        return None
    try:
        value, previous = _optional_float(raw.get("value")), _optional_float(raw.get("previous"))
        subject, level = _optional_text(raw.get("subject")), _optional_text(raw.get("level"))
        cause, duration = _optional_text(raw.get("cause")), _optional_float(raw.get("duration"))
        since, was_level = _optional_float(raw.get("since")), _optional_text(raw.get("was_level"))
        was_reason = _optional_text(raw.get("was_reason"))
        threshold = _optional_float(raw.get("threshold"))
    except ValueError:
        return None
    # I22.19: a change that cannot be read is left out; the entry stays.
    listed = raw.get("changes")
    read = (change_from_stored(item) for item in listed) if isinstance(listed, list) else ()
    changes = tuple(change for change in read if change is not None)[:CHANGES_MAX]
    return Entry(
        float(at),
        Kind(kind),
        tuple(reasons),
        value=value,
        previous=previous,
        subject=subject,
        level=level,
        # Evidence that cannot be read is left out; the entry stays.
        why=None if raw.get("why") is None else why_from_stored(raw.get("why")),
        cause=cause,
        duration=duration,
        since=since,
        was_level=was_level,
        was_reason=was_reason,
        changes=changes,
        threshold=threshold,
        # W34: a user that cannot be read is none; the entry stays.
        user=_user(raw.get("user")),
    )


def _number(value: object) -> TypeGuard[int | float]:
    """A stored number: not a bool, and finite (NaN, infinity and an int too big for a float
    are wrong values, never kept)."""
    if not isinstance(value, int | float) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _optional_float(value: object) -> float | None:
    if value is None:
        return None
    if not _number(value):
        raise ValueError(value)
    return float(value)


def _optional_text(value: object) -> str | None:
    if value is not None and not isinstance(value, str):
        raise ValueError(value)
    return value
