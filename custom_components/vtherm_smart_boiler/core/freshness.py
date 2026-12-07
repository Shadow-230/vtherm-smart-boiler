"""Automatic freshness limits (I6, decision 9): a limit only for a source seen to repeat itself.

A freshness limit judges a value stale when its source has not reported it for that long. Many
sources report a value only when it changes (MQTT, ESPHome without ``force_update``): a flame that
stays off all night, or a flow temperature that does not move, would read stale though nothing is
wrong — and a stale flame or flow stops control and hands the boiler back, where nothing may ever
change again. So no limit is assumed: a source earns one only once it has been seen reporting an
unchanged value again — a heartbeat — at least ``HEARTBEATS_NEEDED`` times. A heartbeat is a report
with nothing changed since the last report seen — by the source's own change time, never by the
value alone: looked at every so often, a value that changed and changed back in between would look
repeated. Its limit is then ``RHYTHM_FACTOR`` times the median gap between those heartbeats, and at
least ``PAUSE_FACTOR`` times their second-largest gap — a source that often pauses longer is not
judged stale between its pauses, while one long gap alone (back after an outage) does not stretch
it (I13.2; Chen, Toueg, Aguilera 2002: estimate the arrivals from several recent messages) — never
below the floor nor above the cap the caller gives. A changed value is a report, never proof of a
rhythm: a flow that moves every few seconds while the burner runs may still stand still for hours
in summer.

Its bounds depend on what reads the signal's age (the owner's decision of 2026-12-06): a signal
something acts or warns on by its age — control, the boiler's protection, heat now, an alarm —
keeps the boiler's, 10 to 30 min, so a frozen flame is caught soon; a diagnostic one
(``SignalSpec.diagnostic``: only shown) may earn up to 12 h, the weather's cap, so a count an
automation polls hourly is not stale between its polls.

What is seen is kept for the run only: after a restart a source earns its limit again.

A report can also be a message the device sends on its own MQTT topic (``transport.mqtt_reports``),
heard where Home Assistant writes an MQTT entity only on a change. Such a message counts only where
it holds the signal's value (I19.4, ``signals_reported``): an empty or unreadable message proves
nothing, and on a JSON topic that carries many values at once, a message reports a signal only
where it holds that signal's field. So a device that keeps sending messages without a value lets
that value's age run, and a frozen value goes stale.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from statistics import median
from typing import Any

from .signals import SIGNAL_SPECS, Signal

HEARTBEATS_NEEDED = 4  # I13.2: two may come from a burst (provisional, K4)
RHYTHM_FACTOR = 5.0
PAUSE_FACTOR = 2.0  # I13.2 (provisional, K4)
KEPT_GAPS = 8  # the newest heartbeat gaps the median is taken over
# The bounds of a boiler signal's limit (I6, decision 9; provisional, K4): a hiccup is not a
# frozen source, so never under 10 min; at most 30 min where something acts or warns on the
# signal's age; at most 12 h for a diagnostic one, as the weather's (the owner's decision of
# 2026-12-06).
FRESHNESS_FLOOR_S = 10 * 60.0
FRESHNESS_CAP_S = 30 * 60.0
DIAGNOSTIC_CAP_S = 12 * 3600.0


@dataclass(frozen=True, slots=True)
class Rhythm:
    """What has been seen of one source: its last report, the value it carried, and the gaps
    between its heartbeats, newest last."""

    reported_at: float | None = None
    value: object = None
    gaps: tuple[float, ...] = ()

    @property
    def heartbeats(self) -> int:
        return len(self.gaps)


def observe(
    rhythm: Rhythm, reported_at: float | None, value: object, changed_at: float | None
) -> Rhythm:
    """One look at a source. A report later than the last one seen, carrying the same known
    value and nothing changed since that one (``changed_at`` not after it), is a heartbeat: its
    gap is kept. Any other report — a changed value, an unknown one, one without its change
    time — is remembered and proves nothing. No report, or none newer, changes nothing."""
    if reported_at is None:
        return rhythm
    if rhythm.reported_at is None:
        return Rhythm(reported_at, value, rhythm.gaps)
    if reported_at <= rhythm.reported_at:
        return rhythm
    unchanged = changed_at is not None and changed_at <= rhythm.reported_at
    if unchanged and value is not None and value == rhythm.value:
        gaps = (*rhythm.gaps, reported_at - rhythm.reported_at)[-KEPT_GAPS:]
        return Rhythm(reported_at, value, gaps)
    return Rhythm(reported_at, value, rhythm.gaps)


def automatic_limit(rhythm: Rhythm, floor_s: float, cap_s: float) -> float | None:
    """The limit a source has earned: ``None`` before ``HEARTBEATS_NEEDED`` heartbeats; then
    ``RHYTHM_FACTOR`` times their median gap, at least ``PAUSE_FACTOR`` times their second-largest
    gap, within ``floor_s`` and ``cap_s``."""
    if rhythm.heartbeats < HEARTBEATS_NEEDED:
        return None
    second_largest = sorted(rhythm.gaps)[-2]
    limit = max(RHYTHM_FACTOR * median(rhythm.gaps), PAUSE_FACTOR * second_largest)
    return min(cap_s, max(floor_s, limit))


def signal_limit(signal: Signal, rhythm: Rhythm) -> float | None:
    """A boiler signal's limit (``automatic_limit``): from ``FRESHNESS_FLOOR_S`` to
    ``FRESHNESS_CAP_S``, or to ``DIAGNOSTIC_CAP_S`` for a diagnostic signal."""
    cap = DIAGNOSTIC_CAP_S if SIGNAL_SPECS[signal].diagnostic else FRESHNESS_CAP_S
    return automatic_limit(rhythm, FRESHNESS_FLOOR_S, cap)


class _Unreadable(ValueError):
    """A JSON message that holds a key twice: it contradicts itself."""


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    found = dict(pairs)
    if len(found) != len(pairs):
        raise _Unreadable
    return found


def _holds_value(value: object) -> bool:
    """A reading's value: a boolean, a finite number or a text with more than whitespace —
    never null, a list, an object, NaN or infinity."""
    if isinstance(value, bool | int):
        return True  # a whole number is finite, however long
    if isinstance(value, float):
        return math.isfinite(value)
    return isinstance(value, str) and bool(value.strip())


def signals_reported(
    payload: str | bytes | bytearray,
    signals: Iterable[str],
    fields: Mapping[str, str] | None = None,
) -> frozenset[str]:
    """The ``signals`` one message on the device's own topic reports (I19.4). Without
    ``fields``, a topic with one value (the OTGW firmware's): each of them, where the payload
    holds more than whitespace. With ``fields`` — each signal's field — a JSON topic that
    carries many values (EMS-ESP's boiler data): a signal only where the payload is a JSON object
    that holds the signal's field, at its top, with a value (``_holds_value``); a signal without
    a field never. Nothing for a payload that is not UTF-8, is empty or whitespace only, does not
    parse, is not an object, or holds a key twice."""
    wanted = frozenset(signals)
    if isinstance(payload, bytes | bytearray):
        try:
            payload = bytes(payload).decode("utf-8")
        except UnicodeDecodeError:
            return frozenset()
    if not payload.strip():
        return frozenset()
    if fields is None:
        return wanted
    try:
        message = json.loads(payload, object_pairs_hook=_object)
    except ValueError, RecursionError:  # not JSON, truncated, nested past reading, a key twice
        return frozenset()
    if not isinstance(message, dict):
        return frozenset()
    return frozenset(
        signal
        for signal in wanted
        if signal in fields and fields[signal] in message and _holds_value(message[fields[signal]])
    )
