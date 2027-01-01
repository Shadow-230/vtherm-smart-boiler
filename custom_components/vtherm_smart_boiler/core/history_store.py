"""The plugin's own copy of the rolling history's recorded series: a pure cache.

Home Assistant's recorder keeps every state the history is rebuilt from, so a start used to read
eight days of it, entity by entity — at every restart and at every reload of the entry, an
options save that reloads it included. The copy keeps what the history held when it was
written; a start reads it, then the recorder only from where it ends (the gap). Whatever is in
doubt is not used, and the recorder is read as before (``history_from_stored`` says why):
another format or plugin version, other entities, units or reading rules, a copy older than the
window or newer than now, anything that does not parse. Two more checks need Home Assistant and
are made by the caller with
``recorder_covers`` (the recorder's purge has passed the gap's start) and ``gap_start`` (a
downtime across the copy's end).

What is written (``history_to_stored``), version ``FORMAT``::

    {"format": 2, "cut": <seconds>, "fingerprint": {...},
     "series": {name: "<milliseconds>:<value>,..."}, "codes": {name: [text, ...]}}

``cut``: every sample is before it — the recorder is read from it on (the caller puts it half a
second off the whole second it is made in). ``fingerprint``: the
caller's description of what each series is read from and how (``source``, ``unit``, ``kind``,
``band``, ``read``) and of the rules (the plugin's version, the unit taken for a unitless
temperature); a copy is used only under the same one. Each series as one line, as the rooms'
store writes its own, but in milliseconds: the first moment in whole milliseconds since the
epoch, each later one as the milliseconds since the one before — a time floored to the
millisecond, never rounded up, so no sample reaches ``cut`` and a burn of a tenth of a second is
kept (two samples in one millisecond merge, the later kept); read back as seconds. A copy of
format 1 (whole seconds) is not used: its numbers would read as milliseconds. A flag as ``1``
or ``0``, a number exactly as kept, a text as its index in ``codes``, nothing where unknown.

The series by name (``named_series``): ``signal.<signal>``, ``weather``, ``vt_called``,
``circuit.<request entity>``, ``setpoint_read_back``, ``control_state``, ``outdoor_cutoff``
(W33-D14: a flag series like ``vt_called``, true while the outdoor cut-off held; named only where
the history keeps one, and a copy without it reads as no cut-off) and ``held`` (W61: what the
plugin held back, a text series of ``core.history.HoldKind``; named only where one is kept too, and
a copy without it reads as before W61) — what the recorder feeds; never
the rooms, which are kept in a store of their own (I12.7b). No Home Assistant
imports.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .history import History
from .series import Series
from .signals import Signal

FORMAT = 2
SIGNAL = "signal."
CIRCUIT = "circuit."
WEATHER = "weather"
VT_CALLED = "vt_called"
READ_BACK = "setpoint_read_back"
CONTROL_STATE = "control_state"
OUTDOOR_CUTOFF = "outdoor_cutoff"
HELD = "held"


class Kind(StrEnum):
    """What a stored series holds."""

    FLAG = "flag"
    NUMBER = "number"
    TEXT = "text"


@dataclass(frozen=True, slots=True)
class StoreRead:
    """A copy as read: its series and cut where it can be used, else why not (``reason``)."""

    series: dict[str, Series[Any]] | None = None
    cut: float | None = None
    reason: str | None = None


def named_series(history: History) -> dict[str, Series[Any]]:
    """The series of ``history`` the recorder feeds, by name — the history's own objects."""
    found: dict[str, Series[Any]] = {
        f"{SIGNAL}{signal.value}": series for signal, series in history.signals.items()
    }
    found[WEATHER] = history.weather
    found[VT_CALLED] = history.vt_called
    for entity, series in history.circuits_asking.items():
        found[f"{CIRCUIT}{entity}"] = series
    found[READ_BACK] = history.setpoint_read_back
    found[CONTROL_STATE] = history.control_state
    if len(history.outdoor_cutoff):  # named only where one is kept, as a copy without it reads
        found[OUTDOOR_CUTOFF] = history.outdoor_cutoff
    if len(history.held):  # likewise
        found[HELD] = history.held
    return found


def history_from_named(named: Mapping[str, Series[Any]], signals: Iterable[Signal]) -> History:
    """A history of the named series; each of ``signals`` (the mapped ones) has its series,
    empty where none is named."""
    history = History(signals={signal: Series() for signal in signals})
    for name, series in named.items():
        if name.startswith(SIGNAL):
            try:
                signal = Signal(name.removeprefix(SIGNAL))
            except ValueError:
                continue
            if signal in history.signals:
                history.signals[signal] = series
        elif name.startswith(CIRCUIT):
            history.circuits_asking[name.removeprefix(CIRCUIT)] = series
        elif name == WEATHER:
            history.weather = series
        elif name == VT_CALLED:
            history.vt_called = series
        elif name == READ_BACK:
            history.setpoint_read_back = series
        elif name == CONTROL_STATE:
            history.control_state = series
        elif name == OUTDOOR_CUTOFF:
            history.outdoor_cutoff = series
        elif name == HELD:
            history.held = series
    return history


def history_to_stored(
    named: Mapping[str, Series[Any]],
    fingerprint: Mapping[str, Any],
    cut: float,
    max_samples: int,
) -> dict[str, Any] | None:
    """What the store holds for the series the ``fingerprint`` names — each of ``named`` as the
    caller cut it, every sample before ``cut`` (one named there without a series is written
    empty). ``None`` — nothing to write — where a sample is at or after ``cut``, a value does
    not fit its series' kind, or more than ``max_samples`` samples there are in all."""
    described = fingerprint.get("series")
    if not isinstance(described, Mapping):
        return None
    texts: dict[str, str] = {}
    codes: dict[str, list[str]] = {}
    total = 0
    for name, source in described.items():
        series = named.get(name, Series())
        total += len(series)
        if total > max_samples:
            return None
        kind = Kind(source["kind"])
        table: list[str] = []
        text = _series_text(series, kind, cut, table)
        if text is None:
            return None
        texts[name] = text
        if kind is Kind.TEXT:
            codes[name] = table
    return {
        "format": FORMAT,
        "cut": cut,
        "fingerprint": dict(fingerprint),
        "series": texts,
        "codes": codes,
    }


def history_from_stored(
    raw: object, fingerprint: Mapping[str, Any], now: float, window_start: float
) -> StoreRead:
    """The series a copy holds, where it can be used: written in this ``FORMAT`` under the same
    ``fingerprint``, its cut within ``[window_start, now]``, and every series the fingerprint
    names readable, each sample before the cut. Anything else gives the reason instead."""
    if not isinstance(raw, Mapping):
        return StoreRead(reason="the copy is not a mapping")
    if raw.get("format") != FORMAT:
        return StoreRead(reason=f"another format ({raw.get('format')!r})")
    changed = _fingerprint_change(raw.get("fingerprint"), fingerprint)
    if changed is not None:
        return StoreRead(reason=changed)
    cut = raw.get("cut")
    if isinstance(cut, bool) or not isinstance(cut, int | float) or not math.isfinite(cut):
        return StoreRead(reason="its cut cannot be read")
    if cut > now:
        return StoreRead(reason="its cut is after now (the clock went back)")
    if cut < window_start:
        return StoreRead(reason="its cut is before the window: written too long ago")
    texts, codes = raw.get("series"), raw.get("codes")
    if not isinstance(texts, Mapping):
        return StoreRead(reason="its series cannot be read")
    tables = codes if isinstance(codes, Mapping) else {}
    found: dict[str, Series[Any]] = {}
    for name, source in fingerprint["series"].items():
        kind = Kind(source["kind"])
        table = tables.get(name) if kind is Kind.TEXT else []
        series = _series_from_text(texts.get(name), kind, table, float(cut))
        if series is None:
            return StoreRead(reason=f"the series {name} cannot be read")
        found[name] = series
    return StoreRead(found, float(cut))


def seeded_history(
    read: StoreRead, signals: Iterable[Signal], start: float, window_start: float
) -> History:
    """The history the gap is read into: the copy's samples before ``start`` (the gap's start),
    from the value holding at ``window_start`` on. The gap's rows are appended to it as a full
    read appends them, each series' band carrying on from its last sample."""
    named = {name: series.tail(-math.inf, start) for name, series in (read.series or {}).items()}
    history = history_from_named(named, signals)
    history.drop_before(window_start)
    return history


def gap_start(cut: float, down: Sequence[tuple[float, float]]) -> float:
    """Where the recorder is read from: the copy's cut — or, where a downtime of the plugin
    holds the cut (P-95: a crash after its last sign of life, the copy written meanwhile), where
    that downtime began: what the copy kept within it is not known to hold, and a full read marks
    it unknown from there."""
    start = cut
    for since, until in sorted(down, reverse=True):
        if since < start < until:
            start = since
    return start


def recorder_covers(oldest: float | None, start: float) -> bool:
    """Whether the recorder still holds states from before ``start`` — its oldest state, as
    Home Assistant's own history uses it: only then does it give each entity's state at
    ``start``. A purge past it, or no oldest state known, and the copy would carry a value over
    time the recorder no longer knows."""
    return oldest is not None and oldest < start


def known_again_from(t: float, down: Sequence[tuple[float, float]]) -> float:
    """PB-65: a state written within a downtime — Home Assistant writes every state at its
    start, before the plugin's setup — known from the downtime's end, as the recorder's
    read-back has it (``with_downtime``); any other moment as it is."""
    for since, until in down:
        if since <= t < until:
            return until
    return t


def _fingerprint_change(stored: object, expected: Mapping[str, Any]) -> str | None:
    """What differs between a copy's fingerprint and the expected one, in words; ``None``: the
    same."""
    if stored == expected:
        return None
    if not isinstance(stored, Mapping):
        return "its fingerprint cannot be read"
    for key, value in expected.items():
        if key != "series" and stored.get(key) != value:
            return f"its {key} changed ({stored.get(key)!r} → {value!r})"
    kept, wanted = stored.get("series"), expected["series"]
    if not isinstance(kept, Mapping) or set(kept) != set(wanted):
        return "its series are not the same"
    for name, source in wanted.items():
        before = kept[name]
        if not isinstance(before, Mapping):
            return f"the source of {name} cannot be read"
        for field in sorted(set(source) | set(before)):
            if before.get(field) != source.get(field):
                return f"the {field} of {name} changed"
    return "its fingerprint changed"


def _series_text(series: Series[Any], kind: Kind, cut: float, codes: list[str]) -> str | None:
    """One series as one line, times in whole milliseconds (the steps taken between the floored
    values, so nothing drifts); ``None`` where a sample is at or after ``cut`` or a value does
    not fit ``kind``. ``codes``: a text series' values, filled in order of first use."""
    parts: list[str] = []
    previous: int | None = None
    for sample in series:
        if not sample.t < cut:
            return None
        value = _value_text(sample.value, kind, codes)
        if value is None:
            return None
        t = math.floor(sample.t * 1000)
        if t / 1000 > sample.t:  # the product rounded up across a whole millisecond
            t -= 1
        parts.append(f"{t if previous is None else t - previous}:{value}")
        previous = t
    return ",".join(parts)


def _value_text(value: object, kind: Kind, codes: list[str]) -> str | None:
    if value is None:
        return ""
    if kind is Kind.FLAG:
        return ("1" if value else "0") if isinstance(value, bool) else None
    if kind is Kind.NUMBER:
        number = isinstance(value, int | float) and not isinstance(value, bool)
        return repr(float(value)) if number and math.isfinite(value) else None  # type: ignore[arg-type]
    if not isinstance(value, str):
        return None
    if value not in codes:
        codes.append(str(value))  # a plain text, also for an enum's member
    return str(codes.index(value))


def _series_from_text(text: object, kind: Kind, codes: object, cut: float) -> Series[Any] | None:
    """The samples ``_series_text`` wrote; ``None`` where anything cannot be read: a step back
    in time, a value of another kind, a code not in ``codes``, a sample at or after ``cut``."""
    if not isinstance(text, str) or not isinstance(codes, list):
        return None
    if not all(isinstance(code, str) for code in codes):
        return None
    series: Series[Any] = Series()
    if not text:
        return series
    t = 0  # whole milliseconds, summed as integers
    for index, part in enumerate(text.split(",")):
        step, colon, raw = part.partition(":")
        try:
            millis = int(step)
        except ValueError:
            return None
        value = _value_from_text(raw, kind, codes)
        if not colon or (millis < 0 and index > 0) or value is _DAMAGED:
            return None
        t = millis if index == 0 else t + millis
        try:
            at = t / 1000
        except OverflowError:  # a damaged step of hundreds of digits
            return None
        if not at < cut:
            return None
        series.append(at, value)
    return series


_DAMAGED = object()


def _value_from_text(raw: str, kind: Kind, codes: list[str]) -> object:
    if not raw:
        return None
    if kind is Kind.FLAG:
        return {"1": True, "0": False}.get(raw, _DAMAGED)
    if kind is Kind.NUMBER:
        try:
            number = float(raw)
        except ValueError:
            return _DAMAGED
        return number if math.isfinite(number) else _DAMAGED
    try:
        code = int(raw)
    except ValueError:
        return _DAMAGED
    return codes[code] if 0 <= code < len(codes) else _DAMAGED
