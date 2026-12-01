"""Why the boiler did it (I16.2, the owner's decision 4 of 2026-12-01): the evidence of an event,
kept with the journal's entry for it (``core.journal``) — taken at the event only, never at every
look.

A small record any event kind can use: its facts — each a key, a value and its unit — and its
rows, one per room: the room's zone, its name and its own facts. The long burn and "rooms keep
calling" fill it (``core.long_run``, ``core.stops``); frequent starts next (I16.4). Temperatures
in °C, differences in kelvin, durations in seconds, moments in seconds since the epoch, shares in
percent; a code is worded by the page; a fact may name rows by their keys. The page shows each in
Home Assistant's unit.

Bounded, whatever the house: ``FACTS_MAX`` facts, ``ROWS_MAX`` rows of ``ROW_FACTS_MAX`` facts,
texts cut at ``TEXT_MAX``; the rows past the cap are counted (``cut``). The journal keeps it on
its newest ``core.journal.WHY_MAX`` entries. Every value provisional (K4). No Home Assistant
imports.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

FACTS_MAX = 16
ROWS_MAX = 24  # a house rarely has more rooms on VT; past it, the rest are counted
ROW_FACTS_MAX = 8
TEXT_MAX = 64


class Unit(StrEnum):
    TEMPERATURE = "temperature"  # °C
    DIFFERENCE = "difference"  # kelvin
    DURATION = "duration"  # seconds
    PERCENT = "percent"  # 0–100
    MOMENT = "moment"  # seconds since the epoch
    CODE = "code"  # a code the page words
    ROWS = "rows"  # the rows it names, by their keys


type Value = float | str | tuple[str, ...] | None

# How a number is kept, by its unit: as precisely as it is shown.
_DIGITS = {
    Unit.TEMPERATURE: 2,
    Unit.DIFFERENCE: 2,
    Unit.DURATION: 0,
    Unit.PERCENT: 1,
    Unit.MOMENT: 0,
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


def bounded(why: Why) -> Why:
    """The record within its bounds."""
    rows = tuple(
        Row(_text(row.key), _text(row.label), tuple(_fact(f) for f in row.facts[:ROW_FACTS_MAX]))
        for row in why.rows[:ROWS_MAX]
    )
    return Why(
        tuple(_fact(fact) for fact in why.facts[:FACTS_MAX]),
        rows,
        why.cut + max(0, len(why.rows) - ROWS_MAX),
    )


def without_names(why: Why) -> Why:
    """The record without the rooms' names, for the diagnostics: they name rooms by their zones
    only, as everywhere in them."""
    return replace(why, rows=tuple(replace(row, label="") for row in why.rows))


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
    stored["rows"] = [
        {"key": row.key, **({"label": row.label} if row.label else {}), "facts": _facts(row.facts)}
        for row in why.rows
    ]
    if why.cut:
        stored["cut"] = why.cut
    return stored


def _facts(facts: Sequence[Fact]) -> list[list[Any]]:
    return [_kept(fact) for fact in facts]


def why_from_stored(raw: object) -> Why | None:
    """A record as kept; ``None`` for one that cannot be read, which is left out."""
    if not isinstance(raw, Mapping):
        return None
    facts = _read_facts(raw.get("facts", []))
    rows_raw, cut = raw.get("rows", []), raw.get("cut", 0)
    if facts is None or not isinstance(rows_raw, list) or not _count(cut):
        return None
    rows: list[Row] = []
    for item in rows_raw:
        if not isinstance(item, Mapping):
            return None
        key, label = item.get("key"), item.get("label", "")
        row_facts = _read_facts(item.get("facts", []))
        if not isinstance(key, str) or not isinstance(label, str) or row_facts is None:
            return None
        rows.append(Row(key, label, row_facts))
    return bounded(Why(facts, tuple(rows), int(cut)))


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
