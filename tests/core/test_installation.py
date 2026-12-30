"""Installation model: lookups and configuration issues."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    BoilerType,
    Circuit,
    CircuitControl,
    DhwType,
    EmitterType,
    HeatSource,
    Installation,
    Issue,
    IssueCode,
    Severity,
    Zone,
)
from custom_components.vtherm_smart_boiler.core.water import WaterChoice

BOILER = Boiler(BoilerClass.READ_ONLY)


def test_the_boiler_counts_no_pauses_unless_told_to() -> None:
    """W64.3: ``count_pauses`` is False where it is missing, and a plain yes or no where given."""
    assert Boiler(BoilerClass.READ_ONLY).count_pauses is False
    assert Boiler(BoilerClass.READ_ONLY, count_pauses=True).count_pauses is True  # type: ignore[call-arg]
    assert Boiler(BoilerClass.READ_ONLY, count_pauses=False).count_pauses is False  # type: ignore[call-arg]


# A straight circuit that feeds no underfloor loops without a mixer (I14.1).
MAIN = Circuit("main", unmixed_underfloor=False)


def test_lookups() -> None:
    installation = Installation(
        BOILER,
        circuits=(MAIN, Circuit("floor", CircuitControl.SEPARATE)),
        zones=(
            Zone("a", "main"),
            Zone("b", "floor", EmitterType.UNDERFLOOR),
            Zone("c", "floor", EmitterType.UNDERFLOOR),
        ),
    )
    assert installation.circuit("floor") == Circuit("floor", CircuitControl.SEPARATE)
    assert installation.circuit("nope") is None
    assert installation.zone("a") == Zone("a", "main")
    assert [z.zone_id for z in installation.zones_in("floor")] == ["b", "c"]
    assert installation.emitters_in("floor") == {EmitterType.UNDERFLOOR}
    assert installation.issues() == []
    assert installation.is_valid


def test_errors_make_it_invalid() -> None:
    installation = Installation(
        BOILER,
        circuits=(
            Circuit("main"),
            Circuit("main"),
            Circuit("tmv", CircuitControl.PASSIVE_FIXED),
        ),
        zones=(Zone("a", "main"), Zone("a", "main"), Zone("b", "ghost"), Zone("c", "tmv")),
    )
    issues = installation.issues()
    assert Issue(IssueCode.DUPLICATE_CIRCUIT, Severity.ERROR, "main") in issues
    assert Issue(IssueCode.DUPLICATE_ZONE, Severity.ERROR, "a") in issues
    assert Issue(IssueCode.UNKNOWN_CIRCUIT, Severity.ERROR, "b") in issues
    assert Issue(IssueCode.FIXED_TEMPERATURE_MISSING, Severity.ERROR, "tmv") in issues
    assert not installation.is_valid


def test_no_circuit_is_an_error() -> None:
    installation = Installation(BOILER, circuits=())
    assert installation.issues() == [Issue(IssueCode.NO_CIRCUIT, Severity.ERROR)]


def test_warnings_keep_it_valid() -> None:
    installation = Installation(
        BOILER,
        circuits=(Circuit("shared"), Circuit("spare", unmixed_underfloor=False)),
        zones=(Zone("a", "shared", EmitterType.UNDERFLOOR), Zone("b", "shared")),
    )
    assert set(installation.issues()) == {
        Issue(IssueCode.UNDERFLOOR_WITHOUT_MAX_FLOW, Severity.WARNING, "shared"),
        Issue(IssueCode.EMPTY_CIRCUIT, Severity.WARNING, "spare"),
    }
    assert installation.is_valid


def test_underfloor_cap_given_or_circuit_mixed_is_fine() -> None:
    installation = Installation(
        BOILER,
        circuits=(
            Circuit("shared", max_flow=45.0),
            Circuit("mixed", CircuitControl.THROUGH_BOILER),
        ),
        zones=(
            Zone("a", "shared", EmitterType.UNDERFLOOR),
            Zone("b", "mixed", EmitterType.UNDERFLOOR),
        ),
    )
    assert installation.issues() == []


def test_an_unmixed_circuit_must_say_whether_it_feeds_underfloor() -> None:
    """I14.1: a circuit fed straight from the boiler says whether it feeds underfloor loops
    without their own mixer — VT may not have handed its rooms over, so none is marked yet.
    Unanswered or "I don't know": a warning (control blocks on it); "yes" needs the maximum, as a
    marked underfloor room does; a marked room wins over "no"; other circuit types are not
    asked."""
    rooms = (Zone("r", "unanswered"), Zone("s", "yes"), Zone("t", "no"), Zone("u", "capped"))
    installation = Installation(
        BOILER,
        circuits=(
            Circuit("unanswered"),
            Circuit("yes", unmixed_underfloor=True),
            Circuit("no", unmixed_underfloor=False),
            Circuit("capped", max_flow=45.0, unmixed_underfloor=True),
            Circuit("valve", CircuitControl.PASSIVE_FIXED, fixed_temperature=40.0),
            Circuit("marked", unmixed_underfloor=False),
        ),
        zones=(*rooms, Zone("v", "valve"), Zone("w", "marked", EmitterType.UNDERFLOOR)),
    )
    assert set(installation.issues()) == {
        Issue(IssueCode.UNDERFLOOR_NOT_ANSWERED, Severity.WARNING, "unanswered"),
        Issue(IssueCode.UNDERFLOOR_WITHOUT_MAX_FLOW, Severity.WARNING, "yes"),
        Issue(IssueCode.UNDERFLOOR_WITHOUT_MAX_FLOW, Severity.WARNING, "marked"),
    }
    by_id = {c.circuit_id: c for c in installation.circuits}
    assert [installation.unmixed_underfloor(by_id[c]) for c in ("unanswered", "no", "valve")] == [
        None,
        False,
        False,
    ]


# --- W32, steps 7 to 9: other automation without a mixer, the floor rooms of a shared circuit -----


def test_other_automation_without_a_mixer_is_asked_about_its_floor_whatever_its_rooms() -> None:
    """Without a mixer, with its water answered, it gets the boiler's water as it is (R4.4): a
    marked floor room, or the user's yes, makes it a floor, which needs its highest water; the
    user's no is a no; nothing of the two is an unanswered question — the floor may have no room
    in VT (the owner, 2026-12-24)."""
    rooms = (Zone("a", "plain"), Zone("b", "floor", EmitterType.UNDERFLOOR), Zone("c", "mixed"))
    main = WaterChoice.MAIN
    installation = Installation(
        BOILER,
        circuits=(
            Circuit("plain", CircuitControl.SEPARATE, has_mixer=False, water_choice=main),
            Circuit("floor", CircuitControl.SEPARATE, has_mixer=False, water_choice=main),
            Circuit("mixed", CircuitControl.SEPARATE, has_mixer=True, water_choice=main),
            Circuit(
                "yes",
                CircuitControl.SEPARATE,
                has_mixer=False,
                water_choice=main,
                unmixed_underfloor=True,
            ),
            Circuit(
                "no",
                CircuitControl.SEPARATE,
                has_mixer=False,
                water_choice=main,
                unmixed_underfloor=False,
            ),
        ),
        zones=rooms,
    )
    plain, floor, mixed, yes, no = installation.circuits
    assert installation.unmixed_underfloor(plain) is None  # asked, not answered
    assert installation.unmixed_underfloor(floor) is True  # a room marked: the cautious reading
    assert installation.unmixed_underfloor(mixed) is False  # behind a mixer: its own water
    assert installation.unmixed_underfloor(yes) is True
    assert installation.unmixed_underfloor(no) is False
    # An answer left from a mixer no longer there changes nothing: not unmixed, not asked.
    stale = Circuit("stale", CircuitControl.SEPARATE, has_mixer=True, unmixed_underfloor=True)
    assert Installation(BOILER, (stale,)).unmixed_underfloor(stale) is False


def test_other_automation_with_only_the_mixer_answered_is_wholly_as_before() -> None:
    """The mixer said "no" without its water: not unmixed, asked nothing, no cap — as before the
    questions; the mixer not answered at all likewise."""
    for circuit in (
        Circuit("half", CircuitControl.SEPARATE, has_mixer=False),
        Circuit("half", CircuitControl.SEPARATE, has_mixer=False, unmixed_underfloor=True),
        Circuit("asked", CircuitControl.SEPARATE),
    ):
        assert circuit.unmixed is False
        assert Installation(BOILER, (circuit,)).unmixed_underfloor(circuit) is False
    whole = Circuit("w", CircuitControl.SEPARATE, has_mixer=False, water_choice=WaterChoice.FIXED)
    assert whole.unmixed is True


def test_the_floor_rooms_of_a_shared_circuit_are_those_marked_where_others_share_it() -> None:
    mixed_rooms = (Zone("living", "a"), Zone("bath", "a", EmitterType.UNDERFLOOR), Zone("c", "b"))
    installation = Installation(
        BOILER, circuits=(Circuit("a", unmixed_underfloor=True), Circuit("b")), zones=mixed_rooms
    )
    a, b = installation.circuits
    assert installation.floor_rooms(a) == frozenset({"bath"})
    assert installation.floor_rooms(b) == frozenset()  # no floor room on it


def test_a_circuit_of_floor_rooms_alone_has_no_shared_floor_rooms() -> None:
    """Every room of it is a floor: the circuit's own water is theirs."""
    rooms = (Zone("x", "a", EmitterType.UNDERFLOOR), Zone("y", "a", EmitterType.UNDERFLOOR))
    installation = Installation(
        BOILER,
        circuits=(Circuit("a", unmixed_underfloor=True), Circuit("b")),
        zones=(*rooms, Zone("r", "b")),
    )
    assert installation.floor_rooms(installation.circuits[0]) == frozenset()


def test_the_only_circuit_takes_every_room_so_its_marked_rooms_share_it() -> None:
    """With one circuit the other rooms are known only at run time: those marked are taken to
    share the circuit with them."""
    only = Circuit("main", unmixed_underfloor=True)
    installation = Installation(BOILER, (only,), (Zone("bath", "main", EmitterType.UNDERFLOOR),))
    assert installation.floor_rooms(only) == frozenset({"bath"})
    assert Installation(BOILER, (only,)).floor_rooms(only) == frozenset()


@pytest.mark.parametrize(
    "control",
    [
        CircuitControl.PASSIVE_FIXED,
        CircuitControl.SEPARATE,
        CircuitControl.MIXING_VALVE,
        CircuitControl.THROUGH_BOILER,
    ],
)
def test_only_a_circuit_fed_straight_has_floor_rooms_of_its_own_water(
    control: CircuitControl,
) -> None:
    circuit = Circuit("a", control, fixed_temperature=35.0)
    rooms = (Zone("living", "a"), Zone("bath", "a", EmitterType.UNDERFLOOR))
    assert Installation(BOILER, (circuit, Circuit("b")), rooms).floor_rooms(circuit) == frozenset()


def test_a_circuit_carries_its_alarm_temperature_and_time() -> None:
    """Decision 10: a circuit with a maximum carries the too-hot alarm's temperature and time;
    none by default."""
    circuit = Circuit("main", max_flow=40.0, max_flow_alarm=45.0, max_flow_alarm_s=600.0)
    assert (circuit.max_flow_alarm, circuit.max_flow_alarm_s) == (45.0, 600.0)
    assert Circuit("main").max_flow_alarm is None
    assert Circuit("main").max_flow_alarm_s is None


def test_one_circuit_takes_every_room_vt_hands_over() -> None:
    """I12.11: with one circuit every room is its — those its emitter lists name with their
    emitter, the rest radiators; a listed room VT does not hand over now is on it no more; one
    circuit alone is never empty."""
    installation = Installation(
        BOILER,
        circuits=(Circuit("main", max_flow=45.0),),
        zones=(Zone("b", "main", EmitterType.UNDERFLOOR), Zone("gone", "main")),
    )
    assert installation.every_room
    assert installation.issues() == []
    alone = Installation(BOILER, circuits=(Circuit("main", unmixed_underfloor=False),))
    assert alone.issues() == []
    resolved = installation.with_rooms(["a", "b", "a"])
    assert resolved.zones == (
        Zone("a", "main"),
        Zone("b", "main", EmitterType.UNDERFLOOR),
    )
    assert resolved.circuits == installation.circuits
    assert installation.with_rooms([]).zones == ()


def test_several_circuits_keep_their_mapping() -> None:
    """I12.11: with several circuits each keeps the rooms it lists that are rooms now; a room
    no circuit lists is on none; a room listed and not handed over is left out."""
    installation = Installation(
        BOILER,
        circuits=(Circuit("main"), Circuit("floor", CircuitControl.SEPARATE)),
        zones=(
            Zone("a", "main"),
            Zone("b", "floor", EmitterType.UNDERFLOOR, frozenset({"switch.b_floor"})),
            Zone("b", "main", devices=frozenset({"switch.b_radiator"})),
            Zone("late", "floor"),
        ),
    )
    assert not installation.every_room
    resolved = installation.with_rooms(["a", "b", "unmapped"])
    assert resolved.zones == installation.zones[:3]
    assert [z.zone_id for z in resolved.zones_in("floor")] == ["b"]
    assert resolved.zone("unmapped") is None


def test_each_boiler_type_names_its_hot_water() -> None:
    """I6 (decision 8): the boiler type by its standard name keeps the hot-water kind the analysis
    reads — a combi with a built-in tank behaves as a tank (it reheats now and then), so an
    entry stored with it reads the same in a version that has only none, storage and combi."""
    assert {kind: kind.dhw for kind in BoilerType} == {
        BoilerType.SINGLE: DhwType.NONE,
        BoilerType.SINGLE_TANK: DhwType.STORAGE,
        BoilerType.COMBI: DhwType.COMBI,
        BoilerType.COMBI_TANK: DhwType.STORAGE,
    }
    assert [kind for kind in BoilerType if kind.heats_hot_water] == [
        BoilerType.SINGLE_TANK,
        BoilerType.COMBI,
        BoilerType.COMBI_TANK,
    ]


def test_a_stored_hot_water_kind_suggests_a_boiler_type() -> None:
    """I6 (decision 12): an entry made before the boiler type has its hot-water kind only; the
    form suggests the type it most likely is — a tank on a single-function boiler, the commoner
    one — and nothing for a value it cannot read."""
    assert BoilerType.suggested_for("none") is BoilerType.SINGLE
    assert BoilerType.suggested_for("storage") is BoilerType.SINGLE_TANK
    assert BoilerType.suggested_for("combi") is BoilerType.COMBI
    for raw in (None, "", "boiling", 3):
        assert BoilerType.suggested_for(raw) is None


def test_heat_sources_burn_fuel_except_electric() -> None:
    """I6 (decision 7): only a burner has a flame, flue gas and maybe condensing; an electric
    boiler has none of them. "Other" keeps every field, as an entry without an answer does."""
    assert [source for source in HeatSource if source.burns_fuel] == [
        HeatSource.GAS,
        HeatSource.LPG,
        HeatSource.OIL,
        HeatSource.OTHER,
    ]


def test_a_zone_split_by_its_devices_is_in_each_of_its_circuits() -> None:
    """I8.8b (decision F2): a zone may feed two circuits through its single devices — a radiator
    on the straight circuit, a floor loop behind a mixer — each listing with its own emitter;
    the zone itself is one, its devices are each circuit's."""
    installation = Installation(
        BOILER,
        circuits=(MAIN, Circuit("floor", CircuitControl.SEPARATE)),
        zones=(
            Zone("living", "main", devices=frozenset({"switch.radiator"})),
            Zone("living", "floor", EmitterType.UNDERFLOOR, devices=frozenset({"switch.loop"})),
            Zone("bath", "main"),
        ),
    )
    assert installation.issues() == []
    assert installation.zone_ids == ("living", "bath")
    assert [z.devices for z in installation.zones_in("floor")] == [frozenset({"switch.loop"})]
    assert installation.emitters_in("main") == {EmitterType.RADIATOR}
    assert installation.emitters_in("floor") == {EmitterType.UNDERFLOOR}


def test_a_zone_listed_whole_twice_or_a_device_in_two_circuits_is_an_error() -> None:
    """A whole zone is one circuit's: listed again, whole or by devices, it is a duplicate; a
    device is one circuit's too."""
    whole = Installation(
        BOILER,
        circuits=(MAIN, Circuit("floor", CircuitControl.SEPARATE)),
        zones=(Zone("a", "main"), Zone("a", "floor", devices=frozenset({"switch.loop"}))),
    )
    assert whole.issues() == [Issue(IssueCode.DUPLICATE_ZONE, Severity.ERROR, "a")]
    shared = Installation(
        BOILER,
        circuits=(MAIN, Circuit("floor", CircuitControl.SEPARATE)),
        zones=(
            Zone("a", "main", devices=frozenset({"switch.one", "switch.two"})),
            Zone("a", "floor", devices=frozenset({"switch.two"})),
        ),
    )
    assert shared.issues() == [Issue(IssueCode.DUPLICATE_DEVICE, Severity.ERROR, "switch.two")]
    twice = Installation(
        BOILER,
        circuits=(Circuit("main", unmixed_underfloor=False),),
        zones=(
            Zone("a", "main", devices=frozenset({"switch.one"})),
            Zone("a", "main", devices=frozenset({"switch.two"})),
        ),
    )
    assert twice.issues() == [Issue(IssueCode.DUPLICATE_ZONE, Severity.ERROR, "a")]


# --- Mutation testing (2026-10-12): unknown lookups and unreadable stored values ---


def test_an_unknown_zone_is_none() -> None:
    """Negative: looking up a zone the installation does not list gives nothing, not an error."""
    installation = Installation(BOILER, circuits=(Circuit("main"),), zones=(Zone("a", "main"),))
    assert installation.zone("nope") is None
    assert Installation(BOILER, circuits=(Circuit("main"),)).zone("a") is None


def test_a_stored_hot_water_kind_of_another_shape_suggests_nothing() -> None:
    """Negative: a stored hot-water kind that is not text at all — a list or a mapping in a
    damaged entry — is a value the form cannot read: no suggestion, not an error."""
    for raw in (["combi"], {"dhw": "combi"}):
        assert BoilerType.suggested_for(raw) is None
