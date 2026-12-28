"""W62: the way a zone leaves the boiler's water, read as the valve or the relay stands — the
pure rules (``core.water_path``) and the zone's two fields they fill.

Written from the plan (``plan-0.3.md``, W62), not from the code: ``valve_reading`` takes a
valve entity's state over its ``max``; ``widest_valve`` the widest of several, a lost one
counting only where a known one is open; ``relay_path`` open while VT says a device is active,
closed only where VT started the thermostat, says none is active and every relay reads its own
"off"."""

from __future__ import annotations

import math

import pytest

from custom_components.vtherm_smart_boiler.core.readings import ZONE_OPEN, ZoneState
from custom_components.vtherm_smart_boiler.core.water_path import (
    relay_path,
    valve_reading,
    widest_valve,
)

# --- the zone's two fields ---------------------------------------------------------------------


def test_a_zone_tells_no_water_path_by_default() -> None:
    """Nothing told: the way is not known and the zone cannot tell by its kind — the default of
    every zone the link does not fill, so no other test's zones change."""
    zone = ZoneState("z")
    assert zone.water_path is None
    assert zone.water_path_told is False


def test_the_water_path_is_a_field_of_its_own_beside_the_share() -> None:
    """``valve_open`` stays VT's share; the way for the water is another field."""
    zone = ZoneState("z", valve_open=0.02, water_path=0.17, water_path_told=True)
    assert (zone.valve_open, zone.water_path, zone.water_path_told) == (0.02, 0.17, True)


# --- valve_reading -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("state", "maximum", "expected"),
    [
        ("0", 100, 0.0),
        ("0.0", 100, 0.0),
        ("17", 100, 0.17),
        ("100", 100, 1.0),
        ("50", 100.0, 0.5),
        ("50", "100", 0.5),  # the attribute as text
        ("50", 200, 0.25),  # a valve's own scale
        ("200", 200, 1.0),
        ("5", 10, 0.5),
        ("0.5", 1, 0.5),  # a scale of 0 to 1
        ("100", 255, 100 / 255),
        ("33", None, 0.33),  # no maximum: 100
        ("100", None, 1.0),
    ],
)
def test_a_valves_state_is_read_over_its_maximum(
    state: object, maximum: object, expected: float
) -> None:
    assert valve_reading(state, maximum) == pytest.approx(expected)


@pytest.mark.parametrize(
    "maximum",
    ["", "abc", "nan", "inf", "-inf", "unavailable", 0, 0.0, "0", -5, "-5", -0.1, True, False,
     float("nan"), float("inf"), float("-inf"), [], {}, (100,), object(),
     10**400, -(10**400)],  # an integer too large for a float: no finite number, no exception
)  # fmt: skip
def test_a_maximum_that_is_no_usable_number_is_a_hundred(maximum: object) -> None:
    """Missing, no finite number, a bool, or not above 0: the scale is the common 0 to 100 —
    a 40 % valve reads 0.4 whatever junk the attribute holds."""
    assert valve_reading("40", maximum) == pytest.approx(0.4)
    assert valve_reading("100", maximum) == pytest.approx(1.0)
    assert valve_reading("101", maximum) is None  # above the scale taken instead


@pytest.mark.parametrize(
    "state",
    [
        "unavailable",
        "unknown",
        "",
        " ",
        "abc",
        "open",
        "on",
        "off",
        "12 %",
        "nan",
        "NaN",
        "inf",
        "-inf",
        "Infinity",
        "-0.1",  # below 0
        "-1",
        "-50",
        "100.5",  # above the maximum
        "101",
        "1000",
        None,
    ],
)
def test_a_valve_state_that_is_no_opening_is_not_known(state: object) -> None:
    """Wrong (text, NaN, infinity), missing (unavailable, unknown, no state) or out of range
    (below 0, above the maximum): not known — never a closed valve, never an open one."""
    assert valve_reading(state, 100) is None
    assert valve_reading(state, None) is None


def test_a_state_above_a_smaller_maximum_is_not_known() -> None:
    assert valve_reading("11", 10) is None
    assert valve_reading("10", 10) == 1.0
    assert valve_reading("2", 1) is None


def test_a_state_that_is_no_text_is_not_known() -> None:
    """Whatever the state's type, a value that is not a reading is not an opening — a state is
    text: a bool or a number as such is not one."""
    for state in (float("nan"), float("inf"), object(), [], {}, True, False, 50, 50.0, 0):
        assert valve_reading(state, 100) is None, state


def test_a_valve_whose_own_minimum_is_above_zero_never_reads_closed_at_its_minimum() -> None:
    """A valve with ``min`` 10 and ``max`` 100 standing at 10 reads 0.1 — the ``min`` attribute
    is not subtracted, so it is never read as closed (nor as open past what it is)."""
    assert valve_reading("10", 100) == pytest.approx(0.1)


def test_a_maximum_given_as_text_counts_as_the_number_and_a_bool_gives_a_hundred() -> None:
    assert valve_reading("25", "50") == pytest.approx(0.5)
    assert valve_reading("60", "50") is None  # above the max read from the text
    assert valve_reading("25", True) == pytest.approx(0.25)
    assert valve_reading("25", False) == pytest.approx(0.25)


def test_a_reading_is_always_between_nothing_and_everything() -> None:
    for state in ("0", "0.001", "49.9", "99.99", "100"):
        value = valve_reading(state, 100)
        assert value is not None
        assert 0.0 <= value <= 1.0
        assert math.isfinite(value)


# --- widest_valve ------------------------------------------------------------------------------


def test_the_widest_valve_counts() -> None:
    assert widest_valve([0.0, 0.3, 0.1]) == 0.3
    assert widest_valve([0.02]) == 0.02
    assert widest_valve([0.0, 0.0]) == 0.0
    assert widest_valve([0.4, 0.4]) == 0.4
    assert widest_valve([0.0, 0.02, ZONE_OPEN]) == ZONE_OPEN  # all known: the widest, closed too


def test_with_no_valve_at_all_nothing_is_known() -> None:
    """Negative: no list, an empty one, or none read — not known, never closed."""
    assert widest_valve([]) is None
    assert widest_valve([None]) is None
    assert widest_valve([None, None, None]) is None


def test_a_valve_not_known_beside_closed_ones_leaves_the_zone_not_known() -> None:
    """One of several lost and the others closed: the lost one may be the open one — not
    known, not closed."""
    assert widest_valve([0.0, None]) is None
    assert widest_valve([None, 0.0, 0.02]) is None
    assert widest_valve([ZONE_OPEN, None]) is None  # exactly at the limit is not above it


def test_a_valve_not_known_beside_an_open_one_leaves_the_open_one() -> None:
    """One of several lost, another above ``ZONE_OPEN``: the way is open whatever the lost one
    is — the widest known counts."""
    assert widest_valve([None, 0.3]) == 0.3
    assert widest_valve([0.0, None, 0.06, 0.2]) == 0.2
    assert widest_valve([0.06, None]) == 0.06
    assert widest_valve([None, 1.0]) == 1.0


# --- relay_path --------------------------------------------------------------------------------


def test_a_relay_is_open_while_vt_says_a_device_is_active() -> None:
    assert relay_path(True, True, ["on"], False) == 1.0
    assert relay_path(True, True, ["off"], False) == 1.0  # VT knows an inverted relay and more
    assert relay_path(True, True, ["on", "off"], False) == 1.0
    assert relay_path(True, True, ["on"], True) == 1.0


def test_an_active_device_is_open_whatever_else_is_known() -> None:
    """VT's own word that a device is active settles it: not started, unreadable states, no
    relay listed — still open."""
    assert relay_path(True, False, ["on"], False) == 1.0
    assert relay_path(True, True, [None], False) == 1.0
    assert relay_path(True, True, ["unavailable", "unknown"], False) == 1.0
    assert relay_path(True, True, [], False) == 1.0


def test_a_relay_is_closed_only_where_every_state_confirms_it() -> None:
    assert relay_path(False, True, ["off"], False) == 0.0
    assert relay_path(False, True, ["off", "off", "off"], False) == 0.0


@pytest.mark.parametrize(
    "states",
    [
        ["on"],  # VT says none is active, the relay is on: VT cannot read it — not known
        ["off", "on"],
        ["on", "off"],
        ["unavailable"],
        ["unknown"],
        ["off", "unavailable"],
        ["off", None],
        [None],
        ["off", "missing"],
        ["off", ""],
        ["off", "open"],
        ["off", "heat"],
        [],  # no relay listed: nothing to check
    ],
)
def test_a_relay_not_confirmed_off_is_not_known(states: list[str | None]) -> None:
    """Negative: VT says "none active" also of a relay it cannot read, so its word alone is not
    enough; one relay on, lost, unreadable, or none at all leaves the way not known."""
    assert relay_path(False, True, states, False) is None


def test_an_inverted_relay_is_off_where_it_reads_on() -> None:
    """``inverse_switch_command``: the relay's "on" is VT's "off"."""
    assert relay_path(False, True, ["on"], True) == 0.0
    assert relay_path(False, True, ["on", "on"], True) == 0.0


@pytest.mark.parametrize(
    "states", [["off"], ["on", "off"], ["unavailable"], [None], [], ["on", "unknown"]]
)
def test_an_inverted_relay_that_reads_off_or_is_lost_is_not_known(
    states: list[str | None],
) -> None:
    """Negative: inverted, "off" is the relay driven — not a closed way; lost or mixed is not
    known."""
    assert relay_path(False, True, states, True) is None


def test_a_thermostat_vt_has_not_started_tells_no_closed_relay() -> None:
    """Negative: before VT starts the thermostat its "none active" is no word at all."""
    assert relay_path(False, False, ["off"], False) is None
    assert relay_path(False, False, ["on"], True) is None


@pytest.mark.parametrize("started", [True, False])
@pytest.mark.parametrize("inverted", [True, False])
def test_vt_not_saying_whether_a_device_is_active_leaves_the_relay_not_known(
    started: bool, inverted: bool
) -> None:
    """Negative: ``is_device_active`` missing (``None``) — the states alone say nothing."""
    assert relay_path(None, started, ["on" if inverted else "off"], inverted) is None
    assert relay_path(None, started, [], inverted) is None
