"""I8.8 (decisions F3, F6): circuits run by other automation — a mixer or a pump the plugin
never drives — ask for heat through an entity of their own and their VT zones; while one asks,
the boiler's water stays at or above its need — no margin of the plugin's own (the user's
decision of 2026-10-14)."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.circuit_requests import (
    OtherAutomation,
    circuits_asking,
)

MIXER = OtherAutomation("floor", zones=frozenset({"climate.bath"}), requests=True, needed=35.0)


def test_a_circuit_asks_through_its_entity_and_its_need_holds_the_water() -> None:
    """Its entity on: it asks, and the water holds its need exactly — nothing added (the user's
    decision of 2026-10-14: a mixer standing open at its target is no problem)."""
    found = circuits_asking((MIXER,), {"floor": True}, {}, frozenset())
    assert found.asking == ("floor",)
    assert found.unknown == ()
    assert found.floor == 35.0


def test_a_circuit_asks_through_its_zones_too() -> None:
    """Its entity off, one of its VT zones asking: it asks, as a zone does."""
    found = circuits_asking((MIXER,), {"floor": False}, {}, frozenset({"climate.bath"}))
    assert found.asking == ("floor",)
    assert found.floor == 35.0


def test_the_only_circuit_asks_through_every_room() -> None:
    """I12.11: the only circuit takes every room VT hands over — any of them wanting heat makes
    it ask; none, it asks through its entity alone."""
    only = OtherAutomation("main", requests=True, needed=35.0, every_room=True)
    assert circuits_asking((only,), {"main": False}, {}, frozenset({"climate.any"})).asking == (
        "main",
    )
    assert circuits_asking((only,), {"main": False}, {}, frozenset()).asking == ()


@pytest.mark.parametrize("reading", [None, False])
def test_an_unknown_or_quiet_request_does_not_ask(reading: bool | None) -> None:
    """The user's answer of 2026-10-12: an entity that cannot be read does not ask — named, so
    the control state can say why; one that reads off asks nothing either. No need applies."""
    found = circuits_asking((MIXER,), {"floor": reading}, {}, frozenset({"climate.other"}))
    assert found.asking == ()
    assert found.floor is None
    assert found.unknown == (("floor",) if reading is None else ())


def test_the_needs_entity_comes_first_its_value_without_it() -> None:
    """The need an entity reports comes first; unknown, the value entered; neither, no floor —
    the curve gives the water (Claude's call)."""
    assert circuits_asking((MIXER,), {"floor": True}, {"floor": 50.0}, frozenset()).floor == 50.0
    assert circuits_asking((MIXER,), {"floor": True}, {"floor": None}, frozenset()).floor == 35.0
    bare = OtherAutomation("floor", requests=True)
    found = circuits_asking((bare,), {"floor": True}, {}, frozenset())
    assert found.asking == ("floor",)
    assert found.floor is None


def test_the_highest_need_of_those_asking_wins() -> None:
    """Several asking: the highest need; one not asking adds none."""
    hot = OtherAutomation("pool", requests=True, needed=55.0)
    cool = OtherAutomation("floor", requests=True, needed=35.0)
    quiet = OtherAutomation("garage", requests=True, needed=70.0)
    requests = {"pool": True, "floor": True, "garage": False}
    found = circuits_asking((cool, hot, quiet), requests, {}, frozenset())
    assert found.asking == ("floor", "pool")
    assert found.floor == 55.0


def test_a_circuit_without_its_own_entity_asks_through_its_zones_alone() -> None:
    """No request entity: never unknown, asking only through its zones."""
    zones_only = OtherAutomation("floor", zones=frozenset({"climate.bath"}), needed=30.0)
    assert circuits_asking((zones_only,), {}, {}, frozenset()).asking == ()
    found = circuits_asking((zones_only,), {}, {}, frozenset({"climate.bath"}))
    assert (found.asking, found.unknown, found.floor) == (("floor",), (), 30.0)


def test_a_zone_asks_in_its_circuit_while_it_wants_heat() -> None:
    """I8.8b, I12.7: a zone the circuit feeds — whole, or by some of its devices — asks in it
    while it wants heat: ``vtherm_api`` does not tell which of its devices VT has on, so the
    warmer side stands."""
    split = OtherAutomation("floor", zones=frozenset({"climate.living"}), needed=35.0)
    assert circuits_asking((split,), {}, {}, frozenset({"climate.living"})).asking == ("floor",)
    assert circuits_asking((split,), {}, {}, frozenset()).asking == ()  # not wanting heat


# --- Mutation testing (2026-10-12): every zone and every circuit is looked at -----------------


@pytest.mark.parametrize("wanting", ["climate.a", "climate.b", "climate.c"])
def test_any_one_of_a_circuits_zones_wanting_heat_makes_it_ask(wanting: str) -> None:
    """Each of a circuit's zones is looked at: a zone of it not wanting heat does not end the
    search, so whichever one zone wants heat, the circuit asks."""
    circuit = OtherAutomation("floor", zones=frozenset({"climate.a", "climate.b", "climate.c"}))
    assert circuit.asks_through(frozenset({wanting}))
    assert circuits_asking((circuit,), {}, {}, frozenset({wanting})).asking == ("floor",)


def test_a_quiet_circuit_listed_first_does_not_hide_those_after_it() -> None:
    """Negative: a circuit that does not ask is skipped, not the end of the list — one asking
    after it still asks and holds its water."""
    quiet = OtherAutomation("garage", requests=True, needed=70.0)
    asking = OtherAutomation("floor", requests=True, needed=35.0)
    found = circuits_asking((quiet, asking), {"garage": False, "floor": True}, {}, frozenset())
    assert found.asking == ("floor",)
    assert found.floor == 35.0


def test_a_lower_need_listed_after_a_higher_one_does_not_lower_the_floor() -> None:
    """Negative: the floor is the highest need of those asking whatever their order — a cooler
    circuit after a hotter one keeps the hotter one's water."""
    hot = OtherAutomation("pool", requests=True, needed=55.0)
    cool = OtherAutomation("floor", requests=True, needed=35.0)
    found = circuits_asking((hot, cool), {"pool": True, "floor": True}, {}, frozenset())
    assert found.asking == ("pool", "floor")
    assert found.floor == 55.0


# --- W32, steps 7 to 9: a circuit that answered is a group of core.water ------------------------


def test_a_circuit_that_answered_asks_but_sets_no_floor_of_its_own_here() -> None:
    """Its water is a group's now: the need entered, and the one its entity reads, set no floor in
    this module — the controller takes them to the group (``core.water.choose``)."""
    grouped = OtherAutomation("floor", requests=True, needed=50.0, grouped=True)
    found = circuits_asking((grouped,), {"floor": True}, {"floor": 47.5}, frozenset())
    assert found.asking == ("floor",)
    assert found.floor is None


def test_a_circuit_that_answered_still_asks_through_its_rooms_and_cannot_say_where_unreadable() -> (
    None
):
    grouped = OtherAutomation(
        "floor", frozenset({"climate.bath"}), requests=True, needed=50.0, grouped=True
    )
    assert circuits_asking(
        (grouped,), {"floor": False}, {}, frozenset({"climate.bath"})
    ).asking == ("floor",)
    found = circuits_asking((grouped,), {"floor": None}, {}, frozenset())
    assert (found.asking, found.unknown, found.floor) == ((), ("floor",), None)


def test_a_circuit_that_answered_beside_one_that_did_not_leaves_the_other_s_need_standing() -> None:
    grouped = OtherAutomation("floor", requests=True, needed=60.0, grouped=True)
    old = OtherAutomation("fan", requests=True, needed=45.0)
    found = circuits_asking((grouped, old), {"floor": True, "fan": True}, {}, frozenset())
    assert found.asking == ("floor", "fan")
    assert found.floor == 45.0


def test_a_circuit_not_answered_is_as_before() -> None:
    plain = OtherAutomation("floor", requests=True, needed=50.0)
    assert plain.grouped is False
    assert circuits_asking((plain,), {"floor": True}, {"floor": 47.5}, frozenset()).floor == 47.5
