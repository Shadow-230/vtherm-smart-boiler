"""The plugin's journal, for the Boiler page's Journal tab
(``docs/en/development/plans/plan-0.2-i10.md``, I10.6): what the plugin decided and why.

Each look at control and the alarms is compared with the one before: the heat call on and off,
the water setpoint from its first value while control holds the boiler and then each change of at
least ``WATER_STEP_K`` from the value last journaled (so a ramp's small steps add up), a circuit's
need holding the water, control handed back and taken again, an alarm raised, changed and ended;
each with the reasons control gave. The first look after a start journals control taking the
boiler again — a restart's or a reload's takeover, the heat call, the water and a circuit's need,
as it takes them (J4 I10.10, F18). An alarm that cannot be judged now stays as it was. Kept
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
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any, TypeGuard

from .hot_water_request import Last, duration_to_charge
from .why import Why, why_from_stored, why_to_stored

JOURNAL_DAYS = 14
JOURNAL_MAX = 2000
WHY_MAX = 100  # entries keeping their evidence: some 4 KB each at most (``core.why``'s bounds)
WATER_STEP_K = 1.0
CIRCUIT_NEED = "limit_circuit_need"  # ``core.controller.Reason.LIMIT_CIRCUIT_NEED``
DAY = 86400.0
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
    HANDED_BACK = "handed_back"  # control no longer holds the boiler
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


@dataclass(frozen=True, slots=True)
class Entry:
    at: float
    kind: Kind
    reasons: tuple[str, ...] = ()  # control's reasons, the call's, or what the settings changed
    value: float | None = None  # the water now, °C
    previous: float | None = None  # the water last journaled, °C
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


@dataclass(frozen=True, slots=True)
class JournalState:
    last: Observed | None = None  # the last look, its unknown alarms filled from the one before
    water: float | None = None  # the water last journaled, while control holds the boiler
    # I20.5: when each alarm on came on, where known (its start, or the last run's).
    since: Mapping[str, float | None] = field(default_factory=dict)
    # I20.5: the alarms on at the last run's stop (``on_at_stop``) not judged yet in this one.
    was_on: Mapping[str, float | None] = field(default_factory=dict)
    stopped: bool = False  # I20.5: the stop journaled; nothing more follows


def follow(state: JournalState, now: Observed, at: float) -> tuple[JournalState, tuple[Entry, ...]]:
    """The entries ``now`` makes against the last look, and the state for the next."""
    previous = state.last
    alarms = _alarms(now.alarms, None if previous is None else previous.alarms)
    findings = _findings(now, alarms, previous)
    seen = Observed(
        now.controlling, now.called, now.call_reason, now.water, now.reasons, alarms, findings
    )
    if previous is None:
        entries, water = _start(now, at)
    else:
        entries, water = _control(state, previous, now, at)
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
    return JournalState(seen, water, since, was_on), tuple(entries)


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
    entries.append(Entry(at, Kind.STOPPED, cause=cause))
    last = None if last is None else replace(last, alarms={}, findings={})
    return JournalState(last, state.water, {}, {}, stopped=True), tuple(entries)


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


def settings_saved(at: float, source: str, changed: Iterable[str]) -> Entry:
    """The settings saved from ``source`` ("page" or "settings"), naming what changed."""
    return Entry(at, Kind.SETTINGS, tuple(changed), subject=source)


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
        stored["value"] = round(entry.value, 2)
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
    return stored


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
    except ValueError:
        return None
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
    )


def _number(value: object) -> TypeGuard[int | float]:
    return isinstance(value, int | float) and not isinstance(value, bool)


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
