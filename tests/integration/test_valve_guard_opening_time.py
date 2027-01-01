"""W61, the opening time of a relay's actuator, in "Control mode": the longer of VT's activation
delay (at most 5 minutes of it) and the field
(``research/2026-12-31-plan-w61/fixes-8-opening-time.md``, the owner's choice 1b). Which note tells
the time that counts, the short-time note by that time, the short-cycle note by that time, and a
VT delay that is wrong, missing or changing.

Written from the decision, not from the code. Texts are English (Home Assistant's default here);
the words are ``translations/en.json``'s, which ``tests/test_valve_guard_opening_texts.py`` pins.
"""

# The control tests' ``rig`` fixture is imported by name.
# ruff: noqa: F811

from __future__ import annotations

import math
from typing import Any

import pytest

from .guard_support import (
    OPENING,
    SWITCH,
    WAIT,
    abort_open,
    asks_decider,
    fields_of,
    open_mode,
    running,
    try_mode,
)
from .harness import vt_central_settings
from .test_control import Rig, rig  # noqa: F401
from .test_valve_guard_settings import notes, relay

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

OWN_NOTE = "as set here: VT's activation delay for the boiler is not longer, or not known"
VT_NOTE = "VT's activation delay for the boiler is longer than the time set here"
SHORT_NOTE = "Under 2 minutes this protects little with relays"
CYCLE_NOTE = "VT cycle is not longer than"  # the short-cycle note's words (en.json)


def _id(value: object) -> str:
    return f"{type(value).__name__}-{str(value)[:12]}"


async def house(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, *, field: Any, delay: Any, cycle_min: int = 20
) -> None:
    """A relay room whose VT cycle is long (no short-cycle note), the guard on with ``field`` as
    its opening time and VT's activation delay ``delay`` (``None``: VT tells none)."""
    asks_decider(monkeypatch, True)
    relay(rig, cycle_min=cycle_min)
    await running(rig, **{SWITCH: True, OPENING: field, WAIT: 10})
    tell(rig, delay)


def tell(rig: Rig, delay: Any) -> None:
    rig.zones.stand_in.entry_infos = vt_central_settings(central_boiler_activation_delay_sec=delay)


def minutes(value: float) -> str:
    return f"{value:g}"


# --- which note tells the time that counts (the decision's table) -------------------------------

# (VT's delay in seconds, the field in minutes, the time that counts in minutes, VT's the longer)
TABLE = [
    (None, 3, 3, False),
    (0, 3, 3, False),
    (60, 3, 3, False),
    (180, 3, 3, False),  # equal: the field's, VT's is not longer
    (240, 3, 4, True),
    (300, 3, 5, True),
    (600, 3, 5, True),  # capped at 5 minutes
    (600, 8, 8, False),  # the field above 5 minutes counts whole
    (120, 0, 2, True),
    (120, 1, 2, True),
    (10_000, 10, 10, False),
    (-60, 3, 3, False),  # a negative delay is no delay
]


@pytest.mark.parametrize(("delay", "field", "counts", "vt_longer"), TABLE)
async def test_the_note_tells_the_time_that_counts_and_whose_it_is(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    delay: Any,
    field: int,
    counts: float,
    vt_longer: bool,
) -> None:
    await house(rig, monkeypatch, field=field, delay=delay)
    text = await notes(rig)
    assert f"once on for {minutes(counts)} min" in text
    if vt_longer:
        assert VT_NOTE in text
        assert "At most 5 min of it count" in text
        assert OWN_NOTE not in text
    else:
        assert OWN_NOTE in text
        assert VT_NOTE not in text
        assert "At most 5 min" not in text


async def test_the_old_rule_is_gone_a_short_vt_delay_no_longer_shortens_the_time(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """VT's delay of 1 minute beside the field at 3: before, VT's counted (1 minute, a short-time
    note); now the field's 3 minutes count, and nothing is said to be short."""
    await house(rig, monkeypatch, field=3, delay=60)
    text = await notes(rig)
    assert "once on for 3 min" in text
    assert "once on for 1 min" not in text
    assert SHORT_NOTE not in text


# --- the short-time note follows the time that counts, from either side --------------------------

# (VT's delay, the field, whether the time that counts is under 2 minutes)
SHORT = [
    (None, 1, True),  # the field's, 1 minute
    (0, 0, True),  # both zero: no time at all
    (60, 1, True),  # equal: the field's 1 minute
    (90, 1, True),  # VT's, 1.5 minutes
    (60, 0, True),  # VT's alone, the field at 0
    (119, 1, True),
    (120, 1, False),  # the bound: 2 minutes is not under 2
    (121, 1, False),
    (0, 2, False),
    (None, 3, False),
    (600, 0, False),
    (60, 3, False),  # the field's 3 counts: not short, whatever VT says
    (30, 1, True),
]


@pytest.mark.parametrize(("delay", "field", "short"), SHORT)
async def test_the_short_time_note_follows_the_time_that_counts(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, delay: Any, field: int, short: bool
) -> None:
    await house(rig, monkeypatch, field=field, delay=delay)
    assert (SHORT_NOTE in await notes(rig)) is short


async def test_the_short_time_note_shows_once_even_where_both_sides_are_short(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig, monkeypatch, field=1, delay=90)
    assert (await notes(rig)).count(SHORT_NOTE) == 1


# --- the short-cycle note follows the time that counts -----------------------------------------

# (VT's delay, the field, whether a room with a 4-minute VT cycle is named)
CYCLE = [
    (None, 3, False),  # T 3: 4 > 3
    (60, 3, False),  # T 3 (the old rule counted 1)
    (180, 3, False),
    (239, 3, False),
    (240, 3, True),  # T 4: the cycle is not longer than it
    (600, 3, True),  # T 5
    (None, 4, True),  # the field alone: equal
    (None, 5, True),
    (60, 0, True),  # T 1
    (0, 3, False),
    (239, 0, False),  # VT's alone, 239 s: the 4-minute cycle is longer
    (300, 0, True),
    (240, 0, True),  # VT's alone, equal
    (0, 0, False),  # no opening time: no cycle is shorter than it
]


@pytest.mark.parametrize(("delay", "field", "named"), CYCLE)
async def test_the_cycle_is_judged_against_the_time_that_counts(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, delay: Any, field: int, named: bool
) -> None:
    await house(rig, monkeypatch, field=field, delay=delay, cycle_min=20)
    quiet = await notes(rig)
    rig.zones.configure("living", cycle_min=4)
    text = await notes(rig)
    assert (text != quiet) is named, (delay, field)


async def test_a_cycle_named_tells_the_time_it_is_judged_by(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """VT's delay of 4 minutes beside a field of 3: the cycle of 4 is named, and the note's
    minutes are the 4 that count, not the field's 3."""
    await house(rig, monkeypatch, field=3, delay=240, cycle_min=4)
    text = await notes(rig)
    assert "once on for 4 min" in text
    assert CYCLE_NOTE in text
    assert "4 min" in text


# --- the time follows VT's delay as it changes -------------------------------------------------


async def test_the_note_follows_a_change_of_vts_delay_both_ways(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig, monkeypatch, field=3, delay=None)
    own = await notes(rig)
    assert "once on for 3 min" in own
    assert OWN_NOTE in own
    tell(rig, 300)
    vt = await notes(rig)
    assert "once on for 5 min" in vt
    assert VT_NOTE in vt
    tell(rig, 100)
    back = await notes(rig)
    assert back == own
    tell(rig, None)  # no longer told
    assert await notes(rig) == own


async def test_vts_delay_beyond_the_cap_reads_as_the_cap_not_more(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig, monkeypatch, field=3, delay=300)
    at_cap = await notes(rig)
    for beyond in (301, 3600, 86_400, 10**12):
        tell(rig, beyond)
        assert await notes(rig) == at_cap, beyond


# --- wrong input: VT's delay that cannot be read -----------------------------------------------

WRONG_DELAY = [
    "180",
    "",
    "abc",
    True,
    False,
    [],
    {},
    math.nan,
    math.inf,
    -math.inf,
    -1,
    -86_400,
    10**400,
    -(10**400),
]


@pytest.mark.parametrize("delay", WRONG_DELAY, ids=_id)
async def test_a_vt_delay_that_cannot_be_read_leaves_the_field_alone_counting(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, delay: Any
) -> None:
    """Wrong type or range from VT: the form still opens, no crash, and the field's time counts
    with the "not longer, or not known" note."""
    await house(rig, monkeypatch, field=3, delay=delay)
    form = await open_mode(rig)
    assert form["step_id"] == "mode"
    assert not form.get("errors")
    assert SWITCH in fields_of(form)
    abort_open(rig)
    text = await notes(rig)
    assert "{" not in text
    assert "}" not in text
    if delay == 10**400:
        # A whole number too large for a float: whichever way it is read, it is no crash; read as
        # a long delay, the cap of 5 minutes counts.
        assert "once on for 5 min" in text or "once on for 3 min" in text
    else:
        assert "once on for 3 min" in text
        assert OWN_NOTE in text


@pytest.mark.parametrize("field", ["", "abc", [], {}, math.nan, math.inf, -1, 11, 10**400], ids=_id)
async def test_a_stored_field_that_cannot_be_used_counts_as_its_default_with_vt_where_longer(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, field: Any
) -> None:
    """A stored field out of range or of the wrong kind: its default, 3 minutes, takes its place,
    and VT's delay counts where it is longer than that."""
    await house(rig, monkeypatch, field=field, delay=None)
    own = await notes(rig)
    assert "{" not in own
    tell(rig, 300)
    assert "once on for 5 min" in await notes(rig)


async def test_the_field_is_still_refused_outside_its_bounds_whatever_vt_says(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The field's bounds (0 to 10 minutes) are unchanged: VT's delay never widens them."""
    await house(rig, monkeypatch, field=3, delay=600)
    for bad in (-1, 10.5, 11, 999):
        tried = await try_mode(rig, **{SWITCH: True, OPENING: bad, WAIT: 10})
        assert not tried.saved, bad
    for good in (0, 10):
        tried = await try_mode(rig, **{SWITCH: True, OPENING: good, WAIT: 10})
        assert tried.saved, good
