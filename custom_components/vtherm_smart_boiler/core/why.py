"""Why the boiler did it (I16.2, the owner's decision 4 of 2026-12-01): the evidence of an event,
kept with the journal's entry for it (``core.journal``) — taken at the event only, never at every
look.

A small record any event kind can use: its facts — each a key, a value and its unit — and its
rows, one per room: the room's zone, its name and its own facts. The long burn and "rooms keep
calling" fill it (``core.long_run``, ``core.stops``); frequent starts too (I16.4,
``core.starts``), with a table of its own: one row per start, its moment as its key. Temperatures
in °C, differences in kelvin, durations in seconds, moments in seconds since the epoch, shares in
percent, powers in watts, counts whole; a code is worded by the page; a fact may name rows by
their keys. The page shows each in Home Assistant's unit.

Bounded, whatever the house: ``FACTS_MAX`` facts, ``ROWS_MAX`` rows and ``STARTS_MAX`` starts of
``ROW_FACTS_MAX`` facts, texts cut at ``TEXT_MAX``; the rows past the cap are counted (``cut``),
and the oldest starts past it (``starts_cut``). The journal keeps it on its newest
``core.journal.WHY_MAX`` entries. Every value provisional (K4). No Home Assistant imports.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

FACTS_MAX = 20  # I16.4: frequent starts tell their split, its cause and what is known of it
ROWS_MAX = 24  # a house rarely has more rooms on VT; past it, the rest are counted
STARTS_MAX = 24  # two an hour above the alarm's own limit; past it, the oldest are counted
ROW_FACTS_MAX = 8
TEXT_MAX = 64
# W32: the fact that says whose water it was: ``MAIN_CURVE``, or the circuit's name.
WATER_OF = "water_of"
MAIN_CURVE = "main_curve"


class Unit(StrEnum):
    TEMPERATURE = "temperature"  # °C
    DIFFERENCE = "difference"  # kelvin
    DURATION = "duration"  # seconds
    PERCENT = "percent"  # 0–100
    MOMENT = "moment"  # seconds since the epoch
    CODE = "code"  # a code the page words
    ROWS = "rows"  # the rows it names, by their keys
    COUNT = "count"  # a whole number
    POWER = "power"  # W


type Value = float | str | tuple[str, ...] | None

# How a number is kept, by its unit: as precisely as it is shown.
_DIGITS = {
    Unit.TEMPERATURE: 2,
    Unit.DIFFERENCE: 2,
    Unit.DURATION: 0,
    Unit.PERCENT: 1,
    Unit.MOMENT: 0,
    Unit.COUNT: 0,
    Unit.POWER: 0,
}


@dataclass(frozen=True, slots=True)
class Fact:
    key: str
    value: Value
    unit: Unit


@dataclass(frozen=True, slots=True)
class Row:
    """One room: its zone (``key``), its name as the user knows it, its facts."""

    key: str
    label: str
    facts: tuple[Fact, ...] = ()


@dataclass(frozen=True, slots=True)
class Why:
    facts: tuple[Fact, ...] = ()
    rows: tuple[Row, ...] = ()
    cut: int = 0  # the rows left out past ``ROWS_MAX``
    # I16.4: one row per start, in time order, its moment as its key; the oldest left out past
    # ``STARTS_MAX``, counted.
    starts: tuple[Row, ...] = ()
    starts_cut: int = 0


def bounded(why: Why) -> Why:
    """The record within its bounds."""
    starts = why.starts[-STARTS_MAX:] if why.starts else ()
    return Why(
        tuple(_fact(fact) for fact in why.facts[:FACTS_MAX]),
        tuple(_row(row) for row in why.rows[:ROWS_MAX]),
        why.cut + max(0, len(why.rows) - ROWS_MAX),
        tuple(_row(row) for row in starts),
        why.starts_cut + max(0, len(why.starts) - STARTS_MAX),
    )


def _row(row: Row) -> Row:
    return Row(_text(row.key), _text(row.label), tuple(_fact(f) for f in row.facts[:ROW_FACTS_MAX]))


def without_names(why: Why) -> Why:
    """The record without the rooms' names, nor a circuit's (W32), for the diagnostics: they name
    rooms by their zones only, as everywhere in them."""
    facts = tuple(
        replace(fact, value=None) if fact.key == WATER_OF and fact.value != MAIN_CURVE else fact
        for fact in why.facts
    )
    return replace(why, facts=facts, rows=tuple(replace(row, label="") for row in why.rows))


def _text(value: str) -> str:
    return value[:TEXT_MAX]


def _fact(fact: Fact) -> Fact:
    value = fact.value
    if isinstance(value, str):
        value = _text(value)
    elif isinstance(value, tuple):
        value = tuple(_text(key) for key in value[:ROWS_MAX])
    return Fact(_text(fact.key), value, fact.unit)


def _kept(fact: Fact) -> list[Any]:
    value: Any = fact.value
    if isinstance(value, float | int):
        value = round(float(value), _DIGITS.get(fact.unit, 2))
    elif isinstance(value, tuple):
        value = list(value)
    return [fact.key, value, fact.unit.value]


def why_to_stored(why: Why) -> dict[str, Any]:
    stored: dict[str, Any] = {"facts": [_kept(fact) for fact in why.facts]}
    stored["rows"] = [_kept_row(row) for row in why.rows]
    if why.cut:
        stored["cut"] = why.cut
    if why.starts:
        stored["starts"] = [_kept_row(row) for row in why.starts]
    if why.starts_cut:
        stored["starts_cut"] = why.starts_cut
    return stored


def _kept_row(row: Row) -> dict[str, Any]:
    return {
        "key": row.key,
        **({"label": row.label} if row.label else {}),
        "facts": _facts(row.facts),
    }


def _facts(facts: Sequence[Fact]) -> list[list[Any]]:
    return [_kept(fact) for fact in facts]


def why_from_stored(raw: object) -> Why | None:
    """A record as kept; ``None`` for one that cannot be read, which is left out."""
    if not isinstance(raw, Mapping):
        return None
    facts = _read_facts(raw.get("facts", []))
    rows = _read_rows(raw.get("rows", []))
    starts = _read_rows(raw.get("starts", []))
    cut, starts_cut = raw.get("cut", 0), raw.get("starts_cut", 0)
    if facts is None or rows is None or starts is None or not _count(cut):
        return None
    if not _count(starts_cut):
        return None
    return bounded(Why(facts, rows, int(cut), starts, int(starts_cut)))


def _read_rows(raw: object) -> tuple[Row, ...] | None:
    if not isinstance(raw, list):
        return None
    rows: list[Row] = []
    for item in raw:
        if not isinstance(item, Mapping):
            return None
        key, label = item.get("key"), item.get("label", "")
        row_facts = _read_facts(item.get("facts", []))
        if not isinstance(key, str) or not isinstance(label, str) or row_facts is None:
            return None
        rows.append(Row(key, label, row_facts))
    return tuple(rows)


def _count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _read_facts(raw: object) -> tuple[Fact, ...] | None:
    if not isinstance(raw, list):
        return None
    facts: list[Fact] = []
    for item in raw:
        fact = _read_fact(item)
        if fact is None:
            return None
        facts.append(fact)
    return tuple(facts)


def _read_fact(raw: object) -> Fact | None:
    if not isinstance(raw, list) or len(raw) != 3:
        return None
    key, value, unit = raw
    if not isinstance(key, str) or unit not in Unit._value2member_map_:
        return None
    kind = Unit(unit)
    if value is None:
        return Fact(key, None, kind)
    if kind is Unit.CODE:
        return Fact(key, value, kind) if isinstance(value, str) else None
    if kind is Unit.ROWS:
        if isinstance(value, list) and all(isinstance(v, str) for v in value):
            return Fact(key, tuple(value), kind)
        return None
    if isinstance(value, int | float) and not isinstance(value, bool):
        return Fact(key, float(value), kind)
    return None
