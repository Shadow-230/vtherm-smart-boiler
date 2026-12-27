"""W32, R6.2 and Q2: a boiler that gives warmer water than it is asked for. One probe, 2 °C warmer,
tells its own lowest water — control goes on — from another controller — control is given back.

Small simulated boilers are driven step by step; what they are sent and whether control is given
back is asserted. A write above the request is the probe's water: nothing else may go above it."""

from __future__ import annotations

import hashlib
import math
import random
from collections.abc import Callable
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import Any, NamedTuple

import pytest

from custom_components.vtherm_smart_boiler.core import probe as probe_rule
from custom_components.vtherm_smart_boiler.core.controller import ControlConfig
from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve
from custom_components.vtherm_smart_boiler.core.guards import (
    DAY,
    HOUR,
    REACTIONS,
    ChangeClass,
    GuardConfig,
    GuardContext,
    GuardEvent,
    GuardState,
    Reaction,
    WriteKind,
    WriteType,
    after_hand_back,
    confirmation_missing,
    for_new_session,
    plan_write,
    value_not_shown,
)
from custom_components.vtherm_smart_boiler.core.loop import LoopConfig, LoopState, loop_step

from .test_loop import inputs

LATE = 1_700_000_000.0  # Home Assistant's clock
WARM = 45.0  # asked for first, above any lowest water here: read back
REQUEST = 33.0  # then asked for, below it
LOW = 38.0  # the boiler's own lowest water
HIGHEST = 60.0
MINUTE = 60.0

PROBED = GuardConfig(write_type=WriteType.EXPIRING, probe=True)
PROBED_HELD = GuardConfig(write_type=WriteType.HELD, probe=True)


# --- the simulated boilers and controllers -------------------------------------------------------


@dataclass
class Boiler:
    """Shows the last value it was given, whoever gave it, but never less than its own lowest
    water; at rest (nothing given, or the last value lapsed) what it rests at. Asked for "off" it
    shows that, unless it keeps its own water then too."""

    lowest: float | Callable[[float], float] = LOW
    rest: float = 20.0
    lapse_s: float | None = None
    whole: bool = False
    keeps_when_off: bool = False
    given: float | None = None
    given_at: float = 0.0

    def give(self, value: float, t: float) -> None:
        self.given, self.given_at = value, t

    def shows(self, t: float) -> float:
        lapsed = self.lapse_s is not None and t - self.given_at > self.lapse_s
        if self.given is None or lapsed:
            return self.rest
        if self.given <= 10.0 and not self.keeps_when_off:
            return self.given
        value = max(self.given, self.lowest(t) if callable(self.lowest) else self.lowest)
        return float(round(value)) if self.whole else value


class Write(NamedTuple):
    t: float
    value: float
    kind: WriteKind
    desired: float


class Probe(NamedTuple):
    start: float
    end: float  # when the request went out again (or the last write, where none did)
    values: set[float]


Given = float | Callable[["House"], Any]


class House:
    """The guard and a boiler, a step every 10 s. ``t`` is the house's time; the plugin's clock
    is Home Assistant's and may be set back (``clock``)."""

    def __init__(self, boiler: Boiler | None = None, config: GuardConfig = PROBED) -> None:
        self.boiler = Boiler() if boiler is None else boiler
        self.config = config
        self.state = GuardState()
        self.t = 0.0
        self.clock = LATE
        self.writes: list[Write] = []
        self.events: list[tuple[float, GuardEvent]] = []
        self.given_back: float | None = None
        self.probes: list[Probe] = []
        self.raised = False  # the last write was the probe's water
        self.moves = False  # the request moves during the probe: the command is one made before
        self.asked: set[float | None] = set()  # every request made

    def run(
        self,
        seconds: float,
        desired: Given = REQUEST,
        *,
        controller: Callable[[House], float | None] | None = None,
        reads: Callable[[House, float], float | None] | None = None,
        **context: Any,
    ) -> House:
        """``controller``: what a second controller writes just after each step, if anything.
        ``reads``: what is read instead of what the boiler shows. The context's values may
        depend on the house; heating is asked for and the highest water is 60 unless given."""
        until = self.t + seconds
        while self.t < until:
            shown: float | None = self.boiler.shows(self.t)
            if reads is not None:
                shown = reads(self, self.boiler.shows(self.t))
            asked = desired(self) if callable(desired) else desired
            self.asked.add(asked)
            known: dict[str, Any] = {"heating": True, "highest": HIGHEST, **context}
            known = {name: v(self) if callable(v) else v for name, v in known.items()}
            now = self.clock + self.t
            result = plan_write(self.state, asked, shown, now, self.config, GuardContext(**known))
            self.state = result.state
            self.events += [(self.t, event) for event in result.events]
            if result.state.blocked is not None and self.given_back is None:
                self.given_back = self.t
            if result.action is not None:
                assert self.given_back is None, "written after control was given back"
                value = result.action.value
                assert math.isfinite(value)
                highest = known["highest"]
                if highest is not None and not math.isnan(highest):
                    assert value <= max(highest, asked), "above the highest water"
                self.writes.append(Write(self.t, value, result.action.kind, asked))
                self._follow(self.writes[-1])
                if self.raised:
                    # The probe's water is never stored as the command.
                    assert result.state.written in (self.asked if self.moves else {asked})
                self.boiler.give(value, self.t)
            if controller is not None:
                written = controller(self)
                if written is not None:
                    self.boiler.give(written, self.t)
            self.t += 10.0
        return self

    def _follow(self, write: Write) -> None:
        """A probe: the writes above the request, one after another, until the request again."""
        above = write.value > write.desired + 0.5
        if above and not self.raised:
            self.probes.append(Probe(write.t, write.t, set()))
        if above or self.raised:
            self.probes[-1] = self.probes[-1]._replace(end=write.t)
        if above:
            self.probes[-1].values.add(write.value)
        self.raised = above

    def since_probe(self) -> float:
        """Seconds since the latest probe began; -1 before the first."""
        return self.t - self.probes[-1].start if self.probes else -1.0

    def run_into_the_probe(self, seconds: float) -> House:
        """Until the first probe is ``seconds`` old."""
        while self.since_probe() < seconds:
            assert self.t < HOUR, "no probe"
            self.run(10.0)
        return self

    def kinds(self, kind: WriteKind) -> list[float]:
        return [w.t for w in self.writes if w.kind is kind]

    def seen(self, event: GuardEvent) -> list[float]:
        return [t for t, e in self.events if e is event]

    def longest_silence(self) -> float:
        times = [w.t for w in self.writes]
        return max(b - a for a, b in pairwise(times))


def warm_house(boiler: Boiler | None = None, config: GuardConfig = PROBED) -> House:
    """45 asked for and read back for five minutes; 20 was shown before the plugin."""
    house = House(boiler, config).run(300.0, WARM)
    assert not house.events
    return house


def accepted_house(boiler: Boiler | None = None, config: GuardConfig = PROBED) -> House:
    """Its lowest water found by one probe, control going on."""
    house = warm_house(boiler, config).run(900.0)
    assert house.state.lowest_water is not None
    assert len(house.probes) == 1
    assert house.given_back is None
    return house


def resting_house(boiler: Boiler | None = None) -> House:
    """The same, but the boiler rested at its lowest water and the plugin never asked for warmer
    water than it: the probe counts among the day's three."""
    house = House(replace(Boiler() if boiler is None else boiler, rest=LOW)).run(1200.0)
    assert house.state.lowest_water == LOW
    assert len(house.probes) == 1
    assert house.given_back is None
    return house


def test_the_probes_rule_in_numbers() -> None:
    """The plan's numbers, and no reaction of the new classes beside the usual writes."""
    assert (probe_rule.PROBE_K, probe_rule.PROBE_WAIT_S) == (2.0, 120.0)
    assert (probe_rule.PROBE_LONGEST_S, probe_rule.PROBE_STEPS) == (300.0, 2)
    assert (probe_rule.PROBE_RETURN_S, probe_rule.ACCEPT_K) == (120.0, 2.0)
    assert (probe_rule.ACCEPT_WINDOW_S, probe_rule.PROBES_MOST) == (HOUR, 3)
    assert probe_rule.PROBES_WINDOW_S == DAY
    assert REACTIONS[ChangeClass.LOWEST_WATER] is Reaction.NONE
    assert GuardConfig().probe is False
    assert GuardContext().heating is None
    assert GuardContext().highest is None


# --- followed: the boiler's lowest water ----------------------------------------------------------


@pytest.mark.parametrize(
    ("boiler", "config", "step_k"),
    [
        (Boiler(), PROBED_HELD, 0.0),
        (Boiler(), PROBED, 0.0),
        (Boiler(lapse_s=60.0), PROBED, 0.0),
        (Boiler(lowest=37.6, whole=True), PROBED, 1.0),
    ],
    ids=["held", "expiring", "lapses_in_a_minute", "whole_degrees"],
)
def test_a_boiler_at_its_lowest_water_is_told_by_one_probe_and_control_goes_on(
    boiler: Boiler, config: GuardConfig, step_k: float
) -> None:
    """Asked for 33, the boiler stays at 38. In place of giving control back once the one rewrite
    has not changed that: 40 for two minutes, at once and without a ramp; the boiler follows and
    comes back to 38 with the request. Control goes on asking for 33, the user is told once, no
    "confirmation missing"."""
    house = warm_house(replace(boiler), config).run(6 * HOUR, step_k=step_k)
    [probe] = house.probes
    assert probe.values == {40.0}
    [rewritten] = house.kinds(WriteKind.REWRITE)
    assert rewritten + 120.0 <= probe.start <= rewritten + 140.0
    assert probe.start + 120.0 <= probe.end <= probe.start + 140.0
    [found] = house.seen(GuardEvent.LOWEST_WATER_FOUND)
    assert probe.end + 120.0 <= found <= probe.end + 150.0
    assert house.state.lowest_water == LOW
    assert (house.given_back, len(house.events)) == (None, 1)
    after = [w for w in house.writes if w.t >= probe.end]
    assert {w.value for w in after} == {REQUEST}
    assert after[-1].t >= house.t - 300.0  # it goes on being repeated
    if config is PROBED:
        assert house.longest_silence() <= 30.0  # the probe repeated like any setpoint
    now = house.clock + house.t
    assert not value_not_shown(house.state, now)
    assert not confirmation_missing(house.state, now)


def test_the_probe_comes_at_once_where_the_days_rewrite_is_spent() -> None:
    """Another controller's 50, written over once hours before; then the lowest water: the probe
    in place of giving control back, with no second rewrite."""
    house = warm_house()
    house.run(20.0, WARM, controller=lambda h: 50.0 if h.t == 300.0 else None)
    house.run(3 * HOUR, WARM)
    assert len(house.kinds(WriteKind.REWRITE)) == 1
    house.run(HOUR)
    assert len(house.kinds(WriteKind.REWRITE)) == 1
    assert len(house.probes) == 1
    assert len(house.seen(GuardEvent.LOWEST_WATER_FOUND)) == 1
    assert house.given_back is None


def test_a_boiler_resting_at_its_lowest_water_before_the_plugin_is_not_ignored() -> None:
    """The boiler rested at 38 before the plugin, which asks for 33 from the start: the probe in
    place of "ignored from the start", after which the setpoint was not written again."""
    house = House(Boiler(rest=LOW)).run(6 * HOUR)
    [probe] = house.probes
    assert probe.values == {40.0}
    assert house.seen(GuardEvent.IGNORED) == []
    assert not house.state.ignored
    assert len(house.seen(GuardEvent.LOWEST_WATER_FOUND)) == 1
    assert house.given_back is None
    assert house.writes[-1].t >= house.t - 30.0


def test_a_boiler_back_at_the_value_from_before_the_plugin_gets_the_probe_the_second_time() -> None:
    """It rested at 38, took 45, and falls back to 38 once 33 is asked for: the first is a lost
    command, sent again; at the second in a row the probe, not the command repeated without
    end."""
    house = warm_house(Boiler(rest=LOW)).run(6 * HOUR)
    [probe] = house.probes
    assert probe.values == {40.0}
    resent = house.kinds(WriteKind.RESEND)
    assert len([t for t in resent if t < probe.start]) == 1
    assert probe.start <= 300.0 + 5 * MINUTE
    assert len(house.seen(GuardEvent.LOWEST_WATER_FOUND)) == 1
    assert house.given_back is None


def test_a_boiler_that_follows_closely_enough() -> None:
    """Within 0.5 °C of the probe's value it follows; 0.6 °C off, two minutes long, it does not."""
    house = warm_house()
    house.run(1800.0, reads=lambda h, shown: 39.5 if shown == 40.0 else shown)
    assert (house.state.lowest_water, house.given_back) == (LOW, None)
    house = warm_house()
    house.run(1800.0, reads=lambda h, shown: 39.4 if shown == 40.0 else shown)
    assert len(house.seen(GuardEvent.PROBE_NOT_FOLLOWED)) == 1
    assert house.given_back is not None


def test_an_accepted_lowest_water_gives_the_days_rewrite_back() -> None:
    """After the lowest water was found, a value written from outside once is written over once,
    not answered by giving control back."""
    boiler = Boiler(lowest=lambda t: LOW if t < 2 * HOUR else 20.0)
    house = accepted_house(boiler).run(3 * HOUR)  # milder now: 33 is read back
    before = len(house.kinds(WriteKind.REWRITE))
    at = house.t
    house.run(HOUR, controller=lambda h: 25.0 if h.t in (at, at + 10.0) else None)
    assert len(house.kinds(WriteKind.REWRITE)) == before + 1
    assert house.given_back is None


# --- not followed: another controller ------------------------------------------------


@pytest.mark.parametrize("case", ["after_a_rewrite", "at_rest_before", "fallen_back"])
def test_a_controller_that_holds_its_value_gets_control_after_one_probe(case: str) -> None:
    """Each of the three places: 50 held by another controller below the highest water. The probe
    is not followed: control is given back at its two minutes, nothing is written after."""
    if case == "after_a_rewrite":
        house = warm_house()
    elif case == "fallen_back":
        house = warm_house(Boiler(rest=50.0))
    else:
        house = House(Boiler(rest=50.0, given=50.0))
    house.run(HOUR, WARM, controller=lambda h: 50.0)
    [probe] = house.probes
    assert probe.values == {52.0}
    [failed] = house.seen(GuardEvent.PROBE_NOT_FOLLOWED)
    assert probe.start + 120.0 <= failed <= probe.start + 140.0
    assert house.given_back is not None
    assert failed <= house.given_back <= failed + 10.0
    assert house.seen(GuardEvent.LOWEST_WATER_FOUND) == []
    assert house.state.lowest_water is None


def _taking_turns(house: House) -> float | None:
    return 50.0 if house.t % 60 == 0 else None


def _ramping(house: House) -> float | None:
    return 47.0 + (house.t - 300.0) / 60.0


def _silent_through_the_probe(house: House) -> float | None:
    """Silent while the first probe's water is asked for, then at its value again at once; a
    quarter of an hour after that probe began, at a warmer one."""
    if not house.probes:
        return 50.0
    if house.raised and len(house.probes) == 1:
        return None
    return 50.0 if house.t - house.probes[0].start < 900.0 else 53.0


@pytest.mark.parametrize(
    ("controller", "within"),
    [
        (lambda h: 50.0, 10 * MINUTE),
        (_taking_turns, 10 * MINUTE),
        (_ramping, 30 * MINUTE),
        (_silent_through_the_probe, 35 * MINUTE),
    ],
    ids=["steady", "taking_turns", "one_kelvin_a_minute", "silent_through_the_probe"],
)
def test_no_second_controller_is_taken_for_the_boiler(
    controller: Callable[[House], float | None], within: float
) -> None:
    """Whatever its habit, control is given back, after few probes and none above the highest
    water (checked at every write). The one that is silent through the whole probe may be taken
    for a lowest water, until its value moves by more than 2 °C; the one whose value rises all
    the time may reach the probe's own by itself, but never holds the earlier one after it."""
    house = warm_house().run(2 * HOUR, WARM, controller=controller)
    assert house.given_back is not None
    assert house.given_back - 300.0 <= within
    assert len(house.probes) <= 3
    if controller is not _silent_through_the_probe:
        assert house.state.lowest_water is None
        assert house.seen(GuardEvent.LOWEST_WATER_FOUND) == []


def test_taking_turns_fails_the_probe_at_once() -> None:
    """The earlier value shown again after the probe's own had shown: not a boiler at its lowest
    water, and no need to wait for the two minutes."""

    def once_shown(house: House) -> float | None:
        return 50.0 if not house.raised or house.since_probe() >= 30.0 else None

    house = warm_house().run(HOUR, WARM, controller=once_shown)
    [probe] = house.probes
    assert probe.values == {52.0}
    assert house.given_back is not None
    assert house.given_back <= probe.start + 60.0


def test_a_controller_silent_for_a_while_is_no_lowest_water() -> None:
    """50 held, and let go as the probe comes: the probe is followed, but then the request is
    read back, which a lowest water would not let happen. Nothing is accepted and control goes
    on; once the 50 is back for good, it gets no second probe: control is given back."""

    def silent(house: House) -> float | None:
        return None if house.probes and house.since_probe() < 1200.0 else 50.0

    house = warm_house().run(3 * HOUR, WARM, controller=silent)
    [probe] = house.probes
    assert house.seen(GuardEvent.LOWEST_WATER_FOUND) == []
    assert house.state.lowest_water is None
    assert house.given_back is not None
    assert probe.start + 1200.0 < house.given_back <= probe.start + 1200.0 + 5 * MINUTE


# --- no probe ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("config", "context"),
    [
        (replace(PROBED, probe=False), {}),
        (PROBED, {"highest": None}),
        (PROBED, {"highest": math.nan}),
        (PROBED, {"highest": 39.9}),
        (PROBED, {"highest": 37.0}),
        (PROBED, {"heating": None}),
        (PROBED, {"heating": False}),
    ],
    ids=[
        "the_connection_does_not_allow_it",
        "highest_not_known",
        "highest_no_number",
        "just_above_the_highest",
        "already_above_the_highest",
        "heating_not_known",
        "heating_not_asked_for",
    ],
)
@pytest.mark.parametrize("rest", [20.0, LOW], ids=["rested_elsewhere", "rested_at_it"])
def test_without_a_probe_a_warmer_value_is_judged_as_before(
    config: GuardConfig, context: dict[str, Any], rest: float
) -> None:
    """Negative: over ESPHome and the OpenTherm gateway, with the highest water not known, wrong
    or passed, and while no heating is asked for: write for write and event for event what the
    guard did before."""
    before = House(Boiler(rest=rest), GuardConfig(write_type=WriteType.EXPIRING))
    before.run(300.0, WARM).run(HOUR, **context)
    house = House(Boiler(rest=rest), config).run(300.0, WARM).run(HOUR, **context)
    assert house.probes == []
    assert (house.writes, house.events) == (before.writes, before.events)
    assert house.given_back == before.given_back
    assert house.state.lowest_water is None
    if rest != LOW:
        assert house.given_back is not None


def test_a_probe_exactly_at_the_highest_water_is_made() -> None:
    house = warm_house().run(1800.0, highest=40.0)
    assert [p.values for p in house.probes] == [{40.0}]
    assert (house.state.lowest_water, house.given_back) == (LOW, None)


def test_the_probe_is_put_on_the_entitys_step() -> None:
    """An entity that takes whole degrees, a boiler whose lowest water is 37.7: a whole degree is
    sent, never 39.7, and never a value above the highest."""
    house = warm_house(Boiler(lowest=37.7)).run(1800.0, step_k=1.0, highest=40.0)
    [probe] = house.probes
    assert probe.values in ({39.0}, {40.0})
    assert house.state.lowest_water == 37.7
    assert house.given_back is None


def test_a_cooler_value_gets_no_probe() -> None:
    """Negative: another controller's cooler value is written over once, then control is given
    back, as before."""
    house = warm_house().run(HOUR, WARM, controller=lambda h: 41.0)
    assert house.probes == []
    assert len(house.kinds(WriteKind.REWRITE)) == 1
    assert house.seen(GuardEvent.OUTSIDE_CHANGE) == [house.given_back]


# --- the read-back during the probe ------------------------------------------------


@pytest.mark.parametrize("missing", [0.0, None], ids=["zero", "unknown"])
@pytest.mark.parametrize(
    ("since", "until", "ends"),
    [(20.0, 80.0, (120.0, 140.0)), (100.0, 200.0, (200.0, 230.0))],
    ids=["in_the_middle", "at_its_end"],
)
def test_a_read_back_missing_for_a_while_is_skipped(
    missing: float | None, since: float, until: float, ends: tuple[float, float]
) -> None:
    """A 0 or nothing read: the next real value decides, up to five minutes from the start."""

    def reads(house: House, shown: float) -> float | None:
        return missing if since <= house.since_probe() < until and house.raised else shown

    house = warm_house().run(HOUR, reads=reads)
    [probe] = house.probes
    assert probe.start + ends[0] <= probe.end <= probe.start + ends[1]
    assert house.seen(GuardEvent.PROBE_NOT_FOLLOWED) == []
    assert (house.state.lowest_water, house.given_back) == (LOW, None)


def test_nothing_read_to_the_end_gives_no_verdict_and_nothing_back() -> None:
    """Unknown to the end of the five minutes and an hour beyond: the request goes out again and
    is repeated; a lost read-back never gives control back. Once it is back, a new probe."""

    def reads(house: House, shown: float) -> float | None:
        return None if 60.0 <= house.since_probe() < HOUR and len(house.probes) == 1 else shown

    house = warm_house().run(50 * MINUTE, reads=reads)
    [probe] = house.probes
    assert probe.start + 290.0 <= probe.end <= probe.start + 330.0
    assert house.events == []
    assert house.given_back is None
    assert house.longest_silence() <= 30.0
    house.run(2 * HOUR, reads=reads)
    assert len(house.probes) == 2
    assert (house.state.lowest_water, house.given_back) == (LOW, None)


def test_a_zero_longer_than_five_minutes_ends_the_probe_and_is_then_judged() -> None:
    """The 0 never ends control while the probe lasts, and never as "not followed"; the probe's
    water is not asked for beyond the five minutes; after them the lasting 0 is judged."""

    def reads(house: House, shown: float) -> float:
        return 0.0 if house.since_probe() >= 60.0 else shown

    house = warm_house().run(HOUR, reads=reads)
    [probe] = house.probes
    assert probe.end <= probe.start + 330.0
    assert house.seen(GuardEvent.PROBE_NOT_FOLLOWED) == []
    assert house.seen(GuardEvent.LOWEST_WATER_FOUND) == []
    assert house.given_back is not None
    assert probe.start + 300.0 <= house.given_back <= probe.start + 600.0


def test_a_read_back_that_is_no_number_is_never_accepted() -> None:
    """Negative (NaN): neither written — checked at every write — nor taken for a lowest water."""

    def reads(house: House, shown: float) -> float:
        return math.nan if house.probes and house.since_probe() < 400.0 else shown

    house = warm_house().run(HOUR, reads=reads)
    assert house.state.lowest_water in (None, LOW)


# --- the probe ends early ------------------------------------------------------------


def test_heating_called_off_in_the_middle_goes_out_in_that_step() -> None:
    """ "Off" as a setpoint of 0: sent in the very step, nothing of the probe after it; once heat
    is asked for again a new probe may be made."""

    def off(house: House) -> bool:
        return len(house.probes) == 1 and 50.0 <= house.since_probe() < 1250.0

    house = warm_house()
    house.run(HOUR, lambda h: 0.0 if off(h) else REQUEST, heating=lambda h: not off(h))
    first, second = house.probes
    assert first.end == first.start + 50.0
    assert [w.value for w in house.writes if w.t == first.end] == [0.0]
    assert second.start >= first.start + 1250.0
    assert (house.state.lowest_water, house.given_back) == (LOW, None)


def test_heating_called_off_by_its_own_switch_brings_the_request_back_in_that_step() -> None:
    """Where heating has a switch of its own the setpoint stays asked for: the plugin's own value
    is written in the step heating goes off, and no probe while it is off."""
    house = warm_house()
    house.run(500.0, heating=lambda h: h.since_probe() < 50.0)
    [probe] = house.probes
    assert probe.end == probe.start + 50.0
    assert [w.value for w in house.writes if w.t == probe.end] == [REQUEST]
    assert house.seen(GuardEvent.PROBE_NOT_FOLLOWED) == []


def test_hot_water_in_the_middle_ends_the_probe_and_a_later_one_decides() -> None:
    """Hot water ten minutes long: the plugin's own value again in that step, no probe during it
    or the two minutes after, control kept; then a new probe finds the lowest water."""

    def draw(house: House) -> bool:
        return len(house.probes) == 1 and 50.0 <= house.since_probe() < 650.0

    house = warm_house().run(2 * HOUR, dhw=draw)
    first, second = house.probes
    assert first.end == first.start + 50.0
    assert second.start >= first.start + 640.0 + 120.0
    assert (house.state.lowest_water, house.given_back) == (LOW, None)


@pytest.mark.parametrize(
    ("joined", "ends"),
    [(36.0, False), (37.4, False), (37.5, True), (LOW, True), (LOW + 2.0, True), (WARM, True)],
    ids=["well_below", "just_below", "within_the_tolerance", "at", "just_above", "above"],
)
def test_w55_a_group_joining_during_a_probe_ends_it_only_where_the_request_reaches_the_boiler(
    joined: float, ends: bool
) -> None:
    """A group joins in the middle of the probe and the request jumps (W55): below what the boiler
    showed — its lowest water, 38 — the probe goes on to its verdict; at or above it, within the
    0.5 K tolerance too, it ends without a verdict and the request goes out at once. Never a
    warning, never a hand-back."""
    house = warm_house()
    house.moves = True
    house.run(HOUR, lambda h: joined if h.since_probe() >= 50.0 else REQUEST)
    first = house.probes[0]
    assert house.given_back is None
    if ends:
        assert house.events == []
        assert first.end == first.start + 50.0
        assert house.state.lowest_water is None  # no verdict
    else:
        assert first.end > first.start + 50.0  # it went on
        assert house.state.lowest_water == LOW  # to its verdict
        assert [event for _t, event in house.events] == [GuardEvent.LOWEST_WATER_FOUND]


def test_a_request_that_reaches_the_read_back_ends_the_probe() -> None:
    """The house asks for 45 in the middle of the probe: written at once, no verdict."""
    house = warm_house()
    house.run(HOUR, lambda h: WARM if h.since_probe() >= 50.0 else REQUEST)
    [probe] = house.probes
    assert probe.end == probe.start + 50.0
    assert [w.value for w in house.writes if w.t == probe.end] == [WARM]
    assert house.events == []
    assert (house.state.lowest_water, house.given_back) == (None, None)


def test_probes_ended_early_are_counted_apart_three_a_day() -> None:
    """Hot water drawn into every probe: they end control by themselves never, but after three
    the value is judged as before, with no fourth probe that day."""
    house = warm_house()
    house.run(12 * HOUR, dhw=lambda h: 40.0 <= h.since_probe() < 340.0)
    assert len(house.probes) == 3
    assert house.seen(GuardEvent.PROBE_NOT_FOLLOWED) == []
    assert house.given_back is not None
    assert house.given_back > house.probes[-1].end + 300.0


def test_a_clock_set_back_in_the_middle_does_not_leave_the_probes_water() -> None:
    """The clock set back an hour: the probe's water is still asked for no longer than the five
    minutes from then on, and the lowest water is found."""
    house = warm_house().run_into_the_probe(50.0)
    house.clock -= HOUR
    house.run(HOUR)
    assert house.probes[0].end <= house.probes[0].start + 50.0 + 330.0
    assert (house.state.lowest_water, house.given_back) == (LOW, None)
    house.clock -= HOUR
    house.run(HOUR)
    assert (house.state.lowest_water, house.given_back) == (LOW, None)


# --- a hand-back, a new session ------------------------------------------------------


@pytest.mark.parametrize("how", ["hand_back", "settings_saved", "restart"])
def test_an_end_in_the_middle_leaves_nothing_of_the_probe(how: str) -> None:
    """The probe's value can be read until the hand-back, so it knows what to wait for; after it
    nothing of the probe is left, and control resuming asks for its own value first — also while
    the boiler still shows the probe's, which is not taken for its lowest water."""
    house = warm_house().run_into_the_probe(50.0)
    running = house.state.probe
    assert running is not None
    assert (running.phase, running.value, running.shown) == ("raised", 40.0, LOW)
    assert house.state.written == REQUEST
    if how == "restart":
        house.state = GuardState()
    else:
        house.state = after_hand_back(house.state)
        if how == "settings_saved":
            house.state = for_new_session(house.state, house.clock + house.t)
    assert (house.state.probe, house.state.written) == (None, None)
    at = house.t
    house.run(HOUR)
    assert next(w.value for w in house.writes if w.t >= at) == REQUEST
    assert (house.state.lowest_water, house.given_back) == (LOW, None)


def test_the_lowest_water_found_is_kept_through_a_hand_back() -> None:
    """Within the session it needs no second probe; a new session may probe again."""
    house = accepted_house()
    house.state = after_hand_back(house.state)
    house.run(2 * HOUR)
    assert len(house.probes) == 1
    assert (house.state.lowest_water, house.given_back) == (LOW, None)
    house.state = for_new_session(house.state, house.clock + house.t)
    assert (house.state.probe, house.state.lowest_water) == (None, None)
    house.run(2 * HOUR)
    assert len(house.probes) == 2
    assert (house.state.lowest_water, house.given_back) == (LOW, None)


def test_the_days_three_probes_count_across_sessions() -> None:
    """Control switched off and on does not give three more; a day later there are."""
    house = resting_house()
    for _ in range(2):
        house.state = for_new_session(house.state, house.clock + house.t)
        house.run(HOUR)
    assert len(house.probes) == 3
    house.state = for_new_session(house.state, house.clock + house.t)
    house.run(HOUR)
    assert len(house.probes) == 3
    house.t += DAY
    house.given_back = None
    house.state = for_new_session(house.state, house.clock + house.t)
    house.run(HOUR)
    assert len(house.probes) == 4
    assert house.state.lowest_water == LOW


# --- a lowest water that moves -------------------------------------------------------


def _moving(*moves: tuple[float, float]) -> Boiler:
    """38, then each value from its time on: the boiler's own curve."""

    def lowest(t: float) -> float:
        return next((value for at, value in reversed(moves) if t >= at), LOW)

    return Boiler(lowest=lowest)


@pytest.mark.parametrize(("to", "probes"), [(39.9, 1), (40.1, 2)], ids=["just_under", "just_over"])
def test_a_lowest_water_may_move_by_two_degrees(to: float, probes: int) -> None:
    """Up to 2 °C it is accepted as it is; more gets a new probe, not a hand-back."""
    house = accepted_house(_moving((2 * HOUR, to))).run(3 * HOUR)
    assert len(house.probes) == probes
    assert (house.state.lowest_water, house.given_back) == (to, None)


@pytest.mark.parametrize(
    ("second", "probes"), [(600.0, 2), (HOUR + 600.0, 1)], ids=["within_an_hour", "after_it"]
)
def test_the_two_degrees_are_the_whole_of_an_hour(second: float, probes: int) -> None:
    """Two moves of 1.9 °C within the hour are one of 3.8 °C: a new probe."""
    at = 2 * HOUR
    house = accepted_house(_moving((at, 39.9), (at + second, 41.8))).run(5 * HOUR)
    assert len(house.probes) == probes
    assert (house.state.lowest_water, house.given_back) == (41.8, None)


def test_a_curve_that_moves_slowly_over_a_day_needs_one_probe() -> None:
    """Half a degree an hour up for twelve hours and down again: the boiler's own curve through a
    night, followed with no second probe."""

    def curve(t: float) -> float:
        hours = max(t - HOUR, 0.0) / HOUR
        return LOW + 0.5 * min(hours, max(24.0 - hours, 0.0))

    house = accepted_house(Boiler(lowest=curve)).run(DAY)
    assert len(house.probes) == 1
    assert house.given_back is None
    assert {w.value for w in house.writes if w.t > house.probes[0].end} == {REQUEST}


def test_a_cooler_lowest_water_is_accepted_and_the_request_read_back_again() -> None:
    """The curve falls as it gets warmer outside: 38, 34, then below the request, which is read
    back. Nothing is probed or given back."""
    house = accepted_house(_moving((2 * HOUR, 34.0), (3 * HOUR, 30.0))).run(2 * HOUR)
    assert house.state.lowest_water == 34.0
    house.run(2 * HOUR)
    assert house.boiler.shows(house.t) == REQUEST
    assert len(house.probes) == 1
    assert house.given_back is None


@pytest.mark.parametrize(("apart", "kept"), [(HOUR, False), (9 * HOUR, True)])
def test_a_fourth_larger_move_within_a_day_is_judged_as_before(apart: float, kept: bool) -> None:
    """38, then 4 °C more three times: three probes in 24 hours find the first three; the fourth
    value is judged as before and control given back. Nine hours apart the first probe is over a
    day old by then: a fourth probe."""
    moves = tuple((HOUR + apart * i, LOW + 4.0 * i) for i in (1, 2, 3))
    house = resting_house(_moving(*moves)).run(moves[-1][0] + HOUR)
    if kept:
        assert len(house.probes) == 4
        assert (house.state.lowest_water, house.given_back) == (50.0, None)
    else:
        assert len(house.probes) == 3
        assert house.given_back is not None
        assert moves[-1][0] < house.given_back <= moves[-1][0] + 10 * MINUTE


def test_after_three_probes_a_small_move_is_still_accepted() -> None:
    """Only a larger move is judged as before, not every warmer read-back."""
    moves = ((2 * HOUR, 42.0), (3 * HOUR, 46.0), (5 * HOUR, 47.5))
    house = resting_house(_moving(*moves)).run(8 * HOUR)
    assert len(house.probes) == 3
    assert (house.state.lowest_water, house.given_back) == (47.5, None)


def test_a_move_behind_a_warmer_request_is_not_counted() -> None:
    """The house asks for 55 every second hour while the boiler's curve rises by 3 °C; asked for
    less again, the boiler shows the new value. That is no controller fighting: five in a day do
    not end control."""
    moves = tuple((HOUR * (2 * i + 1) - 1800.0, LOW + 3.0 * i) for i in range(1, 6))

    def asked(house: House) -> float:
        return 55.0 if house.t >= HOUR and (house.t // HOUR) % 2 == 0 else REQUEST

    house = accepted_house(_moving(*moves)).run(14 * HOUR, asked)
    assert house.given_back is None
    assert house.seen(GuardEvent.PROBE_NOT_FOLLOWED) == []
    assert house.state.lowest_water == LOW + 15.0


def test_a_first_find_after_a_warmer_request_is_not_counted() -> None:
    """Four sessions in a day, each asking for 45 first and then for 33: the lowest water is
    first seen after a warmer request each time, so none of the finds uses up the day's three."""
    house = accepted_house()
    for session in (2, 3, 4):
        house.state = for_new_session(house.state, house.clock + house.t)
        house.run(300.0, WARM).run(900.0)
        found = (len(house.probes), house.state.lowest_water, house.given_back)
        assert found == (session, LOW, None)


# --- never accepted ------------------------------------------------------------------


def test_a_lowest_water_above_the_highest_water_is_never_accepted() -> None:
    """Found at 38 while 60 is allowed; then only 35, as a floor heats: judged as before, control
    given back. And one that creeps above the highest: the same, with nothing sent above it."""
    house = accepted_house().run(HOUR, highest=35.0)
    assert len(house.probes) == 1
    assert house.given_back is not None

    moves = ((2 * HOUR, 39.5), (4 * HOUR, 40.4))
    house = warm_house(_moving(*moves)).run(4 * HOUR - 300.0, highest=40.0)
    assert (house.state.lowest_water, house.given_back) == (39.5, None)
    house.run(HOUR, highest=40.0)
    assert len(house.probes) == 1
    assert house.given_back is not None


def test_a_warmer_value_during_off_is_never_accepted() -> None:
    """Its lowest water found, heating is called off and the boiler keeps its own water: judged as
    before — "off" written over it once, then control given back, with no probe."""
    house = accepted_house(Boiler(keeps_when_off=True)).run(HOUR, 10.0, heating=False)
    assert next(w.value for w in house.writes if w.t >= 1200.0) == 10.0
    assert len(house.probes) == 1
    assert house.given_back is not None


def test_off_after_a_lowest_water_was_found_stays_as_it_is() -> None:
    """ "Off" goes out in its step and is taken; heat asked for again, 38 is accepted at once."""
    house = accepted_house()
    at = house.t
    house.run(HOUR, 0.0, heating=False)
    assert next(w for w in house.writes if w.t >= at)[:2] == (at, 0.0)
    house.run(2 * HOUR)
    assert len(house.probes) == 1
    assert (house.state.lowest_water, house.given_back) == (LOW, None)
    assert {w.value for w in house.writes if w.t >= at + HOUR} == {REQUEST}


# --- the whole control step ----------------------------------------------------------


@pytest.mark.parametrize("follows", [True, False], ids=["lowest_water", "another_controller"])
def test_the_control_step_goes_on_or_gives_back(follows: bool) -> None:
    """At control's level: the boiler at its own lowest water, some degrees above the curve, and
    heating stays on; another controller at the same value, and every write stops, heating on/off
    included, with the reason."""
    config = LoopConfig(
        control=ControlConfig(curve=HeatingCurve(), ramp_k_per_min=None), setpoint_guard=PROBED
    )
    context = GuardContext(heating=True, highest=HIGHEST)
    state, out = loop_step(LoopState(), inputs(0.0), 20.0, config, setpoint_context=context)
    assert out.setpoint is not None
    request = out.setpoint.value
    warm = request + 5.0
    shown = warm if follows else request
    events = []
    raised = []
    blocked_at = None
    for t in range(10, 3600, 10):
        read = shown if t >= 300 else request
        state, out = loop_step(state, inputs(float(t)), read, config, setpoint_context=context)
        events += out.events
        if blocked_at is not None:
            assert out.setpoint is None
            assert out.heating is None
        elif out.blocked:
            blocked_at = t
        if out.setpoint is not None:
            if out.setpoint.value > request + 0.5:
                raised.append(out.setpoint.value)
            shown = max(out.setpoint.value, warm) if follows else warm
        elif not follows and t >= 290:
            shown = warm
        assert not out.hand_back or blocked_at is not None
    assert raised
    assert all(value == pytest.approx(warm + 2.0) for value in raised)
    if follows:
        assert events == [GuardEvent.LOWEST_WATER_FOUND]
        assert blocked_at is None
        assert out.heating_on is True
        assert out.not_shown == ()
    else:
        assert GuardEvent.PROBE_NOT_FOLLOWED in events
        assert blocked_at is not None


# --- nothing else changes -------------------------------------------------------------

# Recorded from the guard as it was before W32's step 6: with no probe and no 0 read back, every
# write, event and class stays value for value.
SCRIPTED_RUN: list[tuple[float, float, str]] = [
    (0.0, 45.0, "change"),
    (400.0, 45.0, "resend"),
    (910.0, 45.0, "rewrite"),
    (1800.0, 48.0, "change"),
    (3600.0, 40.0, "change"),
    (5010.0, 0.0, "outside_change"),
]
RANDOM_RUNS = "58b0084140d930a6b7750d8782caae19fa1bd05c26aa322b13b8ae83bc295adc"


def _scripted(t: float) -> tuple[float, float | None, bool]:
    """Two hours of a day: (asked for, what is read instead of the plugin's value, hot water)."""
    asked = 45.0 if t < 1800 else 48.0 if t < 3600 else 40.0
    other: float | None = None
    if 400 <= t < 420:
        other = 25.0  # a lost command: back at the value from before the plugin
    if 900 <= t < 930:
        other = 55.0  # another controller, once
    if 1800 <= t < 1860:
        other = 45.0  # a late echo
    if 2400 <= t < 2600:
        other = 60.0  # during hot water
    if 4000 <= t < 4010:
        other = 52.0  # one step
    if t >= 5000:
        other = 52.0  # another controller, for good
    return asked, other, 2380 <= t < 2560


def _today(config: GuardConfig, **context: Any) -> list[tuple[float, float, str]]:
    state = GuardState()
    shown = 25.0
    made: list[tuple[float, float, str]] = []
    for i in range(720):
        t = 10.0 * i
        asked, other, dhw = _scripted(t)
        read = shown if other is None else other
        seen = GuardContext(dhw=dhw, **context)
        result = plan_write(state, asked, read, LATE + t, config, seen)
        state = result.state
        if result.action is not None:
            shown = result.action.value
            if result.action.kind is not WriteKind.KEEPALIVE:
                made.append((t, result.action.value, result.action.kind.value))
        made += [(t, 0.0, event.value) for event in result.events]
    return made


@pytest.mark.parametrize("known", [False, True], ids=["as_called_before", "new_inputs_given"])
@pytest.mark.parametrize("write_type", [WriteType.HELD, WriteType.EXPIRING])
def test_without_the_probe_a_day_is_written_as_before(write_type: WriteType, known: bool) -> None:
    """The scripted day; also with the new inputs known, as the connection does not allow it."""
    context: dict[str, Any] = {"heating": True, "highest": HIGHEST} if known else {}
    assert _today(GuardConfig(write_type=write_type), **context) == SCRIPTED_RUN


def _random_runs(**context: Any) -> tuple[str, set[ChangeClass]]:
    """Thirty seeded runs of 20 minutes to 3 hours: requests that move and stop, warmer and
    cooler values from outside, fall-backs, gaps, hot water, outages — never a 0. Everything
    written and judged, as one digest, and the classes met."""
    digest = hashlib.sha256()
    met: set[ChangeClass] = set()
    for seed in range(30):
        rng = random.Random(seed)
        held = seed % 2 == 0
        config = GuardConfig(write_type=WriteType.HELD if held else WriteType.EXPIRING)
        state = GuardState()
        rest = 20.0 + 30.0 * rng.random()
        shown: float = rest
        asked = 45.0
        other: float | None = None
        left = 0
        away = False
        dhw_until = outage = silent_until = None
        for i in range(120 + int(960 * rng.random())):
            now = LATE + 10.0 * i
            if rng.random() < 0.02:
                asked = round(30.0 + 25.0 * rng.random(), 1)
            if left == 0 and rng.random() < 0.015:
                left = 1 + int(20 * rng.random())
                other = rest if rng.random() < 0.4 else round(25.0 + 40.0 * rng.random(), 1)
                away = rng.random() < 0.2
            if rng.random() < 0.004:
                dhw_until = now + 300.0 * rng.random()
            if rng.random() < 0.004:
                outage = now
            if rng.random() < 0.004:
                silent_until = now + 200.0
            read = shown if left == 0 else None if away else other
            left = max(left - 1, 0)
            dhw = dhw_until is not None and now < dhw_until
            silent = silent_until is not None and now < silent_until
            seen = GuardContext(dhw=dhw, outage_at=outage, **context)
            result = plan_write(state, None if silent else asked, read, now, config, seen)
            state = result.state
            met.add(result.judged)
            action = result.action
            if action is not None and seed % 6 != 5:  # every sixth boiler takes nothing
                shown = action.value
            made = None if action is None else (action.value, action.kind.value)
            told = [event.value for event in result.events]
            digest.update(repr((seed, i, made, told, result.judged.value, result.lost)).encode())
    return digest.hexdigest(), met


@pytest.mark.parametrize("known", [False, True], ids=["as_called_before", "new_inputs_given"])
def test_without_the_probe_any_run_without_zeros_is_as_before(known: bool) -> None:
    """The runs meet every class a setpoint had before, and none of the new ones."""
    context: dict[str, Any] = {"heating": True, "highest": HIGHEST} if known else {}
    digest, met = _random_runs(**context)
    assert met == {
        ChangeClass.NOT_JUDGED,
        ChangeClass.CONFIRMED,
        ChangeClass.OWN_LAPSE,
        ChangeClass.LOST_COMMAND,
        ChangeClass.FAILED_ATTEMPT,
        ChangeClass.IGNORED_FROM_START,
        ChangeClass.CLIPPED,
        ChangeClass.ANOTHER_CONTROLLER,
    }
    assert digest == RANDOM_RUNS
