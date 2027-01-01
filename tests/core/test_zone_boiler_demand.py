"""What Zone Boiler Demand's heat call says now (``core/zone_boiler_demand.py``): the three cases
in their order — unseen, aside, decides — and every figure's rule. Display only: a pure reading of
another plugin's entity, with no effect on control; it never raises, whatever the entity holds."""

from __future__ import annotations

import dataclasses
import math
import re
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.zone_boiler_demand import DemandNow, demand_now

CONTROLS = ("active", "waiting", "unsupported", "taken", "not_configured")
NOT_ACTIVE = CONTROLS[1:]
NAN = float("nan")
INF = float("inf")


def full(**changes: Any) -> dict[str, Any]:
    """Zone Boiler Demand's attributes while it decides: the zones by power ask for 900 W, the
    start 800 W, the end 750 W."""
    attributes: dict[str, Any] = {
        "control": "active",
        "answer": "heat",
        "reason": "together",
        "asked_w": 900,
        "vt_power_threshold": 800,
        "end_w": 750,
        "temperature_unit": "°C",
        "zones_calling": [
            {"zone": "Zone A", "way": "percent", "asked_w": 500},
            {"zone": "Zone B", "way": "temperature", "shortfall": 1.5},
        ],
    }
    attributes.update(changes)
    return attributes


def without(*names: str, **changes: Any) -> dict[str, Any]:
    attributes = full(**changes)
    for name in names:
        del attributes[name]
    return attributes


def unseen(found: DemandNow) -> None:
    """Nothing told: no answer, no figure, no zone, no word of its own."""
    assert found.decides is None
    assert found.heat is None
    assert (found.asked_w, found.start_w, found.end_w, found.zones) == (None, None, None, None)
    assert found.reason is None


def aside(found: DemandNow) -> None:
    assert found.decides is False
    assert found.heat is None
    assert (found.asked_w, found.start_w, found.end_w, found.zones) == (None, None, None, None)


# --- The three cases -----------------------------------------------------------------------


def test_it_decides_with_every_figure() -> None:
    found = demand_now("on", full())
    assert found == DemandNow(
        decides=True,
        heat=True,
        control="active",
        reason="together",
        asked_w=900.0,
        start_w=800.0,
        end_w=750.0,
        zones=2,
    )


def test_it_decides_no_heat_and_the_end_is_not_told() -> None:
    """``end_w`` counts only while the state is ``on``: the call that ended is not below anything
    now."""
    found = demand_now("off", full(answer="idle", reason="below_limit", asked_w=300))
    assert (found.decides, found.heat, found.reason) == (True, False, "below_limit")
    assert (found.asked_w, found.start_w, found.end_w, found.zones) == (300.0, 800.0, None, 2)


@pytest.mark.parametrize("control", NOT_ACTIVE)
@pytest.mark.parametrize("state", ["on", "off", "unknown"])
def test_aside_where_control_is_known_and_not_active(control: str, state: str) -> None:
    """ZBD does not decide now, whatever its state: no figure, no zone; its reason and control are
    kept, for the words of why."""
    found = demand_now(state, full(control=control, reason="not_open"))
    aside(found)
    assert (found.control, found.reason) == (control, "not_open")


def test_aside_while_active_and_unknown() -> None:
    """VT's thresholds decide where ZBD gives no answer."""
    found = demand_now("unknown", full(answer="defer", reason="evaluation_failed"))
    aside(found)
    assert (found.control, found.reason) == ("active", "evaluation_failed")


@pytest.mark.parametrize("answer", ["heat", "idle", "defer", None, "garbage", 3])
def test_aside_does_not_check_the_answer_against_the_state(answer: Any) -> None:
    """A contradiction counts only while ZBD says it decides."""
    aside(demand_now("unknown", full(answer=answer)))


@pytest.mark.parametrize(
    ("state", "control", "answer"), [("on", "waiting", "idle"), ("off", "taken", "heat")]
)
def test_aside_stays_aside_where_the_answer_contradicts_the_state(
    state: str, control: str, answer: str
) -> None:
    aside(demand_now(state, full(control=control, answer=answer)))


@pytest.mark.parametrize("state", [None, "", "unavailable", "heat", "yes", "None", "ON", 1, True])
def test_unseen_where_the_state_is_not_on_off_or_unknown(state: Any) -> None:
    unseen(demand_now(state, full()))
    # Unseen comes first: a control that is not active does not make it "aside".
    unseen(demand_now(state, full(control="waiting")))


@pytest.mark.parametrize(
    "control", [None, "", "ACTIVE", "on", "heat", 1, True, ["active"], {"active": 1}, 1.5]
)
def test_unseen_where_control_is_none_of_the_five_codes(control: Any) -> None:
    for state in ("on", "off", "unknown"):
        unseen(demand_now(state, full(control=control)))


def test_unseen_where_control_is_missing() -> None:
    for state in ("on", "off", "unknown"):
        unseen(demand_now(state, without("control")))


@pytest.mark.parametrize(
    ("state", "answer"),
    [("on", "idle"), ("on", "defer"), ("off", "heat"), ("off", "defer")],
)
def test_unseen_where_the_answer_contradicts_the_state_while_active(
    state: str, answer: str
) -> None:
    unseen(demand_now(state, full(answer=answer)))


@pytest.mark.parametrize(
    ("state", "answer"),
    [
        ("on", "heat"),
        ("off", "idle"),
        ("on", None),  # an answer that is not there contradicts nothing
        ("off", None),
        ("on", "unknown"),  # nor does another value
        ("off", "garbage"),
        ("on", 5),
        ("off", ["heat"]),
        ("on", ""),
    ],
)
def test_the_answer_contradicting_nothing_leaves_it_deciding(state: str, answer: Any) -> None:
    found = demand_now(state, full(answer=answer))
    assert found.decides is True
    assert found.heat is (state == "on")


def test_the_answer_missing_altogether_contradicts_nothing() -> None:
    found = demand_now("on", without("answer"))
    assert (found.decides, found.heat) == (True, True)


@pytest.mark.parametrize("attributes", [None, {}, [], "active", 5, [("control", "active")]])
@pytest.mark.parametrize("state", ["on", "off", "unknown"])
def test_unseen_without_usable_attributes(state: str, attributes: Any) -> None:
    unseen(demand_now(state, attributes))


def test_the_same_reading_twice_gives_the_same_answer() -> None:
    attributes = full()
    assert demand_now("on", attributes) == demand_now("on", attributes)
    assert attributes == full()  # the entity's attributes are never changed


def test_a_reading_is_a_frozen_record_with_slots() -> None:
    found = demand_now("on", full())
    with pytest.raises(dataclasses.FrozenInstanceError):
        found.heat = False  # type: ignore[misc]
    assert not hasattr(found, "__dict__")
    assert hash(found) == hash(demand_now("on", full()))


# --- Figures: what counts ------------------------------------------------------------------


FIELD = {"asked_w": "asked_w", "vt_power_threshold": "start_w", "end_w": "end_w"}


@pytest.mark.parametrize("name", list(FIELD))
@pytest.mark.parametrize(
    "value",
    [
        None,
        "900",  # a number as a string
        "",
        True,  # a boolean is no number
        False,
        -1,  # below 0
        -0.5,
        NAN,
        INF,
        -INF,
        [900],
        {"w": 900},
        (900,),
        10**400,  # no float holds it
    ],
)
def test_a_figure_that_is_no_finite_number_not_below_zero_is_not_known(
    name: str, value: Any
) -> None:
    found = demand_now("on", full(**{name: value}))
    assert found.decides is True  # the answer stands; the figure alone is not known
    assert getattr(found, FIELD[name]) is None
    if name == "vt_power_threshold":
        # The start not known: the end counts, not held against anything.
        assert found.end_w == 750.0


@pytest.mark.parametrize("name", list(FIELD))
def test_a_figure_that_is_missing_is_not_known(name: str) -> None:
    found = demand_now("on", without(name))
    assert found.decides is True
    assert getattr(found, FIELD[name]) is None


@pytest.mark.parametrize(("value", "told"), [(0, 0.0), (12, 12.0), (12.5, 12.5), (3e3, 3000.0)])
def test_the_asked_power_counts_from_zero_up(value: Any, told: float) -> None:
    found = demand_now("off", full(answer="idle", asked_w=value))
    assert found.asked_w == told
    assert isinstance(found.asked_w, float)


def test_a_start_of_zero_is_not_known() -> None:
    """A threshold of 0 W starts nothing to measure against."""
    found = demand_now("on", full(vt_power_threshold=0))
    assert found.start_w is None
    assert found.end_w == 750.0  # no start to hold it against


@pytest.mark.parametrize(
    ("end", "told"),
    [(750, 750.0), (800, 800.0), (0, 0.0), (799.9, 799.9), (801, None), (5000, None)],
)
def test_the_end_counts_only_if_not_above_the_start(end: Any, told: float | None) -> None:
    assert demand_now("on", full(end_w=end)).end_w == told


def test_the_end_counts_only_while_it_calls() -> None:
    assert demand_now("on", full()).end_w == 750.0
    assert demand_now("off", full(answer="idle")).end_w is None


# --- The reason ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "reason", ["below_limit", "together", "not_open", "evaluation_failed", "a"]
)
def test_a_reason_of_lowercase_letters_and_underscores_is_kept(reason: str) -> None:
    assert demand_now("on", full(reason=reason)).reason == reason
    assert demand_now("on", full(control="taken", reason=reason)).reason == reason


@pytest.mark.parametrize(
    "reason",
    [
        None,
        "",
        " ",
        "Below_Limit",
        "below limit",
        "below-limit",
        "below_limit ",
        "below_limit\n",
        "below.limit",
        "below_limit2",
        "zażółć",
        "component.x.entity.y",
        "<b>x</b>",
        5,
        True,
        ["together"],
        {"together": 1},
    ],
)
def test_any_other_reason_is_not_known(reason: Any) -> None:
    deciding = demand_now("on", full(reason=reason))
    assert (deciding.decides, deciding.reason) == (True, None)
    assert demand_now("on", full(control="waiting", reason=reason)).reason is None


def test_the_reason_missing_is_not_known() -> None:
    assert demand_now("on", without("reason")).reason is None


def test_an_unseen_reading_tells_no_reason() -> None:
    unseen(demand_now("unavailable", full(reason="together")))
    unseen(demand_now("on", full(control="nonsense", reason="together")))


# --- The zones -----------------------------------------------------------------------------


def zone(name: Any = "Zone A", **more: Any) -> dict[str, Any]:
    return {"zone": name, "way": "percent", "asked_w": 100, **more}


@pytest.mark.parametrize(
    ("zones", "counted"),
    [
        ([], 0),
        ([zone()], 1),
        ([zone("A"), zone("B"), zone("C")], 3),
        # Only a mapping with a non-empty string ``zone`` counts.
        ([zone(""), zone("B")], 1),
        ([zone(None), zone(5), zone(True), zone(["A"]), zone({"n": "A"})], 0),
        ([{"way": "percent"}, zone()], 1),
        ([None, 3, "Zone A", ["Zone A"], zone()], 1),
        ([zone(), {}], 1),
        # Its figures are not looked at: a zone with no way or a wrong one still counts.
        ([{"zone": "Zone A"}, {"zone": "Zone B", "way": 5, "shortfall": "hot"}], 2),
        ([[[zone()]], zone()], 1),  # nested lists are no zones
    ],
)
def test_the_zones_counted_are_the_valid_entries(zones: list[Any], counted: int) -> None:
    assert demand_now("on", full(zones_calling=zones)).zones == counted


@pytest.mark.parametrize("zones", [None, "Zone A", 3, {"zone": "Zone A"}, {"a": zone()}, True, 1.5])
def test_the_zones_are_not_known_where_no_list_is_given(zones: Any) -> None:
    found = demand_now("on", full(zones_calling=zones))
    assert found.zones is None
    assert found.decides is True


def test_the_zones_are_not_known_where_missing() -> None:
    assert demand_now("on", without("zones_calling")).zones is None


def test_no_zone_is_told_in_aside_or_unseen() -> None:
    assert demand_now("unknown", full()).zones is None
    assert demand_now("on", full(control="taken")).zones is None
    assert demand_now("unavailable", full()).zones is None


def test_a_zone_s_name_is_never_part_of_the_reading() -> None:
    """Only the number of zones is kept: no name can reach the assistants or the diagnostics."""
    found = demand_now("on", full(zones_calling=[zone("Zone Secret")]))
    assert "Zone Secret" not in repr(found)
    assert "Zone Secret" not in repr(dataclasses.asdict(found))


# --- Never raises --------------------------------------------------------------------------

JUNK: list[Any] = [
    None,
    "",
    "on",
    "unknown",
    "active",
    "below_limit",
    0,
    -1,
    1.5,
    NAN,
    INF,
    -INF,
    10**400,
    True,
    False,
    [],
    [None],
    [[]],
    ["active"],
    [zone()],
    {},
    {"zone": "A"},
    {"a": {"b": [1, 2, {"c": None}]}},
    (1, 2),
    object(),
    b"active",
    float,
]
KEYS = (
    "control",
    "answer",
    "reason",
    "asked_w",
    "vt_power_threshold",
    "end_w",
    "temperature_unit",
    "zones_calling",
)


def check_invariants(found: DemandNow) -> None:
    """Whatever came in, what is told is well formed and shows nothing where ZBD does not
    decide."""
    assert isinstance(found, DemandNow)
    for figure in (found.asked_w, found.start_w, found.end_w):
        assert figure is None or (
            isinstance(figure, float) and math.isfinite(figure) and figure >= 0.0
        )
    assert found.start_w != 0.0
    assert found.zones is None or (isinstance(found.zones, int) and found.zones >= 0)
    assert found.reason is None or re.fullmatch(r"[a-z_]+", found.reason)
    if found.decides is not True:
        assert (found.asked_w, found.start_w, found.end_w, found.zones) == (None,) * 4
        assert found.heat is None
    else:
        assert found.control == "active"
        assert found.heat is not None
    if found.decides is None:
        assert found.reason is None
    if found.end_w is not None and found.start_w is not None:
        assert found.end_w <= found.start_w


@pytest.mark.parametrize("state", [None, "on", "off", "unknown", "unavailable", "", 5])
def test_no_single_wrong_attribute_ever_raises_and_what_is_told_is_well_formed(
    state: Any,
) -> None:
    for key in KEYS:
        for junk in JUNK:
            check_invariants(demand_now(state, full(**{key: junk})))
            attributes = full()
            del attributes[key]
            check_invariants(demand_now(state, attributes))


@pytest.mark.parametrize("state", ["on", "off", "unknown"])
def test_every_attribute_wrong_at_once_never_raises(state: str) -> None:
    for junk in JUNK:
        check_invariants(demand_now(state, dict.fromkeys(KEYS, junk)))
        check_invariants(demand_now(state, {"control": "active", **dict.fromkeys(KEYS[1:], junk)}))


def test_contradictions_of_its_own_figures_never_raise() -> None:
    """The end above the start while off, the start 0 and the end below it, everything 0."""
    for attributes in (
        full(end_w=900, vt_power_threshold=800, answer="idle"),
        full(end_w=900, vt_power_threshold=0),
        full(asked_w=0, vt_power_threshold=0, end_w=0),
        full(asked_w=10**6, vt_power_threshold=1, end_w=0.5),
    ):
        for state in ("on", "off"):
            check_invariants(demand_now(state, attributes))
