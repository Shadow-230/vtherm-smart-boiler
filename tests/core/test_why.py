"""Why the boiler did it (I16.2, the owner's decision 4 of 2026-12-01): the evidence of an event,
a small record any event kind can use — facts with their units, a row per room and, for frequent
starts (I16.4), a row per start — bounded, kept and read back with the journal's entry, its names
left out for the diagnostics."""

from __future__ import annotations

import pytest

from custom_components.vtherm_smart_boiler.core.why import (
    FACTS_MAX,
    MAIN_CURVE,
    ROW_FACTS_MAX,
    ROWS_MAX,
    STARTS_MAX,
    TEXT_MAX,
    WATER_OF,
    Fact,
    Row,
    Unit,
    Why,
    bounded,
    why_from_stored,
    why_to_stored,
    without_names,
)


def test_the_bounds() -> None:
    """Provisional (K4): a record stays small whatever the house — 20 facts, 24 rooms and 24
    starts of 8 facts each, texts of 64 characters."""
    assert (FACTS_MAX, ROWS_MAX, STARTS_MAX, ROW_FACTS_MAX, TEXT_MAX) == (20, 24, 24, 8, 64)


def test_a_record_past_its_bounds_is_cut_and_says_how_many_rooms() -> None:
    facts = [Fact(f"f{k}", float(k), Unit.TEMPERATURE) for k in range(25)]
    rows = [
        Row(f"climate.r{k}", "x" * 100, tuple(Fact(f"c{j}", 1.0, Unit.PERCENT) for j in range(9)))
        for k in range(30)
    ]
    why = bounded(Why(tuple(facts), tuple(rows)))
    assert len(why.facts) == FACTS_MAX
    assert len(why.rows) == ROWS_MAX
    assert why.cut == 6
    assert all(len(row.facts) == ROW_FACTS_MAX for row in why.rows)
    assert all(len(row.label) == TEXT_MAX for row in why.rows)
    assert bounded(Why(cut=2)).cut == 2


def test_kept_and_read_back() -> None:
    """Each fact as [key, value, unit]: numbers rounded as they are shown, codes and the rooms a
    fact names kept as they are."""
    why = Why(
        facts=(
            Fact("finding", "water_too_cool", Unit.CODE),
            Fact("run_start", 1_000.04, Unit.MOMENT),
            Fact("run_length", 11_000.4, Unit.DURATION),
            Fact("flow", 44.876, Unit.TEMPERATURE),
            Fact("gap_min", -0.234, Unit.DIFFERENCE),
            Fact("modulation", 61.27, Unit.PERCENT),
            Fact("outdoor", None, Unit.TEMPERATURE),
            Fact("paused_by", ("climate.kitchen",), Unit.ROWS),
        ),
        rows=(
            Row(
                "climate.living",
                "Living",
                (Fact("deficit", 0.6, Unit.DIFFERENCE), Fact("status", "fine", Unit.CODE)),
            ),
        ),
        cut=1,
    )
    stored = why_to_stored(why)
    assert stored["facts"][1] == ["run_start", 1000.0, "moment"]
    assert stored["facts"][2] == ["run_length", 11000.0, "duration"]
    assert stored["facts"][3] == ["flow", 44.88, "temperature"]
    assert stored["facts"][4] == ["gap_min", -0.23, "difference"]
    assert stored["facts"][5] == ["modulation", 61.3, "percent"]
    assert stored["facts"][7] == ["paused_by", ["climate.kitchen"], "rows"]
    assert stored["rows"][0] == {
        "key": "climate.living",
        "label": "Living",
        "facts": [["deficit", 0.6, "difference"], ["status", "fine", "code"]],
    }
    assert stored["cut"] == 1
    back = why_from_stored(stored)
    assert back is not None
    assert back.facts[3] == Fact("flow", 44.88, Unit.TEMPERATURE)
    assert back.facts[7] == Fact("paused_by", ("climate.kitchen",), Unit.ROWS)
    assert back.rows == why.rows
    assert why_to_stored(back) == stored
    assert "cut" not in why_to_stored(Why())


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "x",
        {"facts": "x"},
        {"facts": [["flow", 40.0, "furlongs"]]},
        {"facts": [["flow", "hot", "temperature"]]},
        {"facts": [["flow", 40.0]]},
        {"rows": [{"key": 1, "facts": []}]},
        {"rows": [{"key": "a", "label": "A", "facts": [["status", 1.0, "code"]]}]},
        {"facts": [["paused_by", ["a", 2], "rows"]]},
        {"cut": "many"},
    ],
)
def test_a_record_that_cannot_be_read_is_left_out(raw: object) -> None:
    assert why_from_stored(raw) is None


def test_a_record_read_back_is_bounded() -> None:
    raw = {"facts": [[f"f{k}", 1.0, "percent"] for k in range(40)]}
    read = why_from_stored(raw)
    assert read is not None
    assert len(read.facts) == FACTS_MAX


def test_the_diagnostics_leave_the_rooms_names_out() -> None:
    """The diagnostics name rooms by their zones only, as everywhere in them (their IDs are
    replaced there): the room's name the user gave is left out."""
    why = Why(rows=(Row("climate.living", "Nursery", (Fact("deficit", 0.6, Unit.DIFFERENCE),)),))
    stored = why_to_stored(without_names(why))
    assert stored["rows"] == [{"key": "climate.living", "facts": [["deficit", 0.6, "difference"]]}]


def test_the_starts_past_their_bound_keep_the_newest_and_say_how_many() -> None:
    """I16.4: a start per row, in time order; past ``STARTS_MAX`` the oldest are left out and
    counted — the newest tell most of a window that is still going on."""
    starts = tuple(
        Row(str(1000 + k), "", (Fact("at", 1000.0 + k, Unit.MOMENT),)) for k in range(30)
    )
    why = bounded(Why(starts=starts))
    assert len(why.starts) == STARTS_MAX
    assert why.starts[0].key == "1006"
    assert why.starts[-1].key == "1029"
    assert why.starts_cut == 6
    assert why.cut == 0


def test_counts_powers_and_starts_kept_and_read_back() -> None:
    """I16.4: a count and a power (W) kept whole; the starts as their own table, the count of
    those left out with them; a record without starts stores none."""
    why = Why(
        facts=(Fact("starts", 14.0, Unit.COUNT), Fact("vt_power", 799.6, Unit.POWER)),
        starts=(
            Row(
                "1000",
                "",
                (Fact("at", 1000.0, Unit.MOMENT), Fact("trigger", "call", Unit.CODE)),
            ),
        ),
        starts_cut=3,
    )
    stored = why_to_stored(why)
    assert stored["facts"] == [["starts", 14.0, "count"], ["vt_power", 800.0, "power"]]
    assert stored["starts"] == [
        {"key": "1000", "facts": [["at", 1000.0, "moment"], ["trigger", "call", "code"]]}
    ]
    assert stored["starts_cut"] == 3
    back = why_from_stored(stored)
    assert back is not None
    assert back.starts == why.starts
    assert back.starts_cut == 3
    assert why_to_stored(back) == stored
    plain = why_to_stored(Why())
    assert "starts" not in plain
    assert "starts_cut" not in plain


@pytest.mark.parametrize(
    "raw",
    [
        {"starts": "x"},
        {"starts": [{"key": 1, "facts": []}]},
        {"starts": [{"key": "1", "facts": [["at", "noon", "moment"]]}]},
        {"starts_cut": -1},
    ],
)
def test_starts_that_cannot_be_read_leave_the_record_out(raw: object) -> None:
    assert why_from_stored(raw) is None


# --- W32, step 1b: whose water the evidence is of -------------------------------------------------


def test_the_diagnostics_leave_a_circuit_s_name_out_but_keep_the_main_curve() -> None:
    """A circuit's name is the user's (private): the diagnostics keep the fact that says whose
    water it was, with no value; "the main curve" is no name and stays."""
    named = Why(
        facts=(Fact("finding", "water_too_cool", Unit.CODE), Fact(WATER_OF, "Floor", Unit.CODE))
    )
    stored = why_to_stored(without_names(named))
    assert ["finding", "water_too_cool", "code"] in stored["facts"]
    assert "Floor" not in repr(stored)
    assert [fact[0] for fact in stored["facts"]].count(WATER_OF) == 1
    main = Why(facts=(Fact(WATER_OF, MAIN_CURVE, Unit.CODE),))
    assert without_names(main) == main
    assert without_names(Why()) == Why()


@pytest.mark.parametrize("name", ["Main_curve", "main curve", " main_curve", "main_curve "])
def test_only_the_exact_code_of_the_main_curve_is_kept(name: str) -> None:
    """Negative: a circuit named almost like the main curve is still a name: left out."""
    stored = why_to_stored(without_names(Why(facts=(Fact(WATER_OF, name, Unit.CODE),))))
    assert name not in repr(stored)


def test_the_circuit_s_name_is_left_out_beside_the_rooms_names() -> None:
    why = Why(
        facts=(Fact(WATER_OF, "Floor", Unit.CODE),),
        rows=(Row("climate.living", "Nursery", (Fact("deficit", 0.6, Unit.DIFFERENCE),)),),
    )
    shown = without_names(why)
    assert [row.label for row in shown.rows] == [""]
    kept = repr(why_to_stored(shown))
    assert "Floor" not in kept
    assert "Nursery" not in kept


def test_the_water_of_a_record_is_kept_and_read_back() -> None:
    why = Why(facts=(Fact(WATER_OF, "Floor", Unit.CODE),))
    assert why_from_stored(why_to_stored(why)) == why
