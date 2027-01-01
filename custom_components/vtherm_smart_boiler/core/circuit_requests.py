"""Circuits run by other automation (I8, decisions F3 and F6): a mixer or a pump the plugin
never drives. Such a circuit asks for heat through an entity of its own — the boiler heats for
it as for a VT zone asking — and through its VT zones; while it asks, the boiler's water stays
at or above its need. Nothing is added to the need: a mixer standing open with the water at its
target is no problem (the user's decision of 2026-10-14), and a circuit needing headroom says so
in its need. W32: once the user answered whether the circuit has a mixer and what its water is, it
is a group of ``core.water``, which chooses the water by its need; here it only asks for heat, as
before. W61 (R8): one that asks by its entity and has its own way for the water, as a tank has,
passes the guard of open valves. Pure logic: the entities' readings come in as values."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class OtherAutomation:
    """A circuit run by other automation. ``requests``: an entity says whether it asks for
    heat; ``needed``: the water it needs, entered — an entity's reading of it comes first.
    ``every_room``: the only circuit, which every room is on (I12.11) — ``zones`` then unused.
    ``grouped`` (W32): a group of ``core.water`` has its water, the reading of its need among it —
    its need sets no floor here, and the one entered no longer counts. ``own_way`` (W61, R8): the
    user ticked "Has its own way for the water"; ``way_told``: an entity says whether that way is
    open."""

    circuit_id: str
    zones: frozenset[str] = frozenset()
    requests: bool = False
    needed: float | None = None
    every_room: bool = False
    grouped: bool = False
    own_way: bool = False
    way_told: bool = False

    def asks_through(self, zones_wanting: Collection[str]) -> bool:
        """One of its zones wants heat. A zone it feeds by some devices only (I8.8b) asks
        through it too: ``vtherm_api`` does not tell which devices VT has on (I12.7) — the warmer
        side."""
        if self.every_room:
            return bool(zones_wanting)
        return any(zone in zones_wanting for zone in self.zones)


@dataclass(frozen=True, slots=True)
class CircuitsAsking:
    """Which circuits ask now, which cannot say (their entity unreadable: they do not ask, the
    user's answer of 2026-10-12), and the water they hold: the highest need among those asking
    with a need known and no group of their own (W32); ``None`` without one."""

    asking: tuple[str, ...] = ()
    unknown: tuple[str, ...] = ()
    floor: float | None = None


def circuits_asking(
    circuits: Sequence[OtherAutomation],
    requests: Mapping[str, bool | None],
    needs: Mapping[str, float | None],
    zones_wanting: Collection[str],
) -> CircuitsAsking:
    """The circuits run by other automation that ask now — their entity on, or one of their
    zones wanting heat — and the floor their needs set. ``requests``: each entity's reading
    (``None``: unreadable); ``needs``: each need entity's reading (``None``: unreadable, the
    value entered then)."""
    asking: list[str] = []
    unknown: list[str] = []
    floor: float | None = None
    for circuit in circuits:
        request = requests.get(circuit.circuit_id) if circuit.requests else False
        if request is None:
            unknown.append(circuit.circuit_id)
        if request is not True and not circuit.asks_through(zones_wanting):
            continue
        asking.append(circuit.circuit_id)
        if circuit.grouped:
            continue
        reported = needs.get(circuit.circuit_id)
        need = reported if reported is not None else circuit.needed
        if need is not None:
            floor = need if floor is None else max(floor, need)
    return CircuitsAsking(tuple(asking), tuple(unknown), floor)


@dataclass(frozen=True, slots=True)
class CircuitsPassing:
    """W61, R8: which circuits pass the guard of open valves now (``passing``: they ask by their
    entity and have their own way for the water), and which would but for their way's entity, which
    cannot be read (``unread``)."""

    passing: tuple[str, ...] = ()
    unread: tuple[str, ...] = ()


def circuits_passing(
    circuits: Sequence[OtherAutomation],
    requests: Mapping[str, bool | None],
    ways: Mapping[str, bool | None],
) -> CircuitsPassing:
    """R8: of the ticked circuits whose entity asks now, those whose way is open — always where no
    entity tells it. ``ways``: each such entity's reading: only ``True`` is open; ``None`` cannot be
    read. A circuit that asks through its rooms alone never passes, ticked or not."""
    passing: list[str] = []
    unread: list[str] = []
    for circuit in circuits:
        cid = circuit.circuit_id
        if not (circuit.requests and circuit.own_way and requests.get(cid) is True):
            continue
        way = ways.get(cid) if circuit.way_told else True
        if way is True:
            passing.append(cid)
        elif way is None:
            unread.append(cid)
    return CircuitsPassing(tuple(passing), tuple(unread))


def circuits_awaited(
    circuits: Sequence[OtherAutomation],
    requests: Mapping[str, bool | None],
    ways: Mapping[str, bool | None],
) -> bool:
    """R8, after a restart, while none passes: whether a ticked circuit may still turn out to pass,
    its request not read yet, or its way while it asks. One whose way reads shut could not pass,
    whatever its request; once one asks so, none is awaited."""
    awaited = False
    for circuit in circuits:
        cid = circuit.circuit_id
        request = requests.get(cid) if circuit.requests and circuit.own_way else False
        way = ways.get(cid) if circuit.way_told else True
        if request is True and way is False:
            return False
        unread = request is None or (request is True and way is None)
        awaited = awaited or (unread and way is not False)
    return awaited
