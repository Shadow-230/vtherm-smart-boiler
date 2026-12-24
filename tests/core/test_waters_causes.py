"""W32, step 1b (R8, point 3): the causes of frequent starts and of the burner's breaks speak of
"the curve" only for the hours of the main curve's water.

A house with one water: every cause, count and text as before. A house with more: "the water is
warmer than the rooms take" is said of the main curve only where most of the restarts or breaks
followed burns on the main curve's water (and, for the breaks, its own rooms lead the same way);
of the device's own water as it was; elsewhere it says it is not known to be the main curve's.
What is not known whose is nobody's.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.analysis import analyse
from custom_components.vtherm_smart_boiler.core.breaks import BreakBands, Lead, look_at_breaks
from custom_components.vtherm_smart_boiler.core.diagnosis import (
    DiagnosisOptions,
    ReasonCode,
    assess,
)
from custom_components.vtherm_smart_boiler.core.history import History, ZoneSeries
from custom_components.vtherm_smart_boiler.core.monitor import MonitorOptions
from custom_components.vtherm_smart_boiler.core.parameters import (
    Estimate,
    ParameterKey,
    Source,
)
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.starts import (
    BoilerLoad,
    Cause,
    Start,
    StartSplit,
    Trigger,
    VtSetup,
    look_at_starts,
    starts_why,
    whose_water,
)
from custom_components.vtherm_smart_boiler.core.stops import REST_MIN_S
from custom_components.vtherm_smart_boiler.core.water_source import (
    DEVICE_WATER,
    MAIN_GROUP,
    ONE_WATER,
    HouseWaters,
)

from .test_analysis import POWER, cycling
from .test_breaks import (
    AT_SETPOINT,
    CALM,
    CROSSOVER,
    DAY,
    END,
    FAST,
    OFTEN,
    START,
    Share,
    autumn_week,
    bands_of,
    burns_of,
    load_reason,
    room,
)

MIN = 60.0
FLOOR = "floor"
MAIN = (MAIN_GROUP,)
TWO = HouseWaters((MAIN_GROUP, FLOOR), (frozenset(), frozenset({"bath"})), MAIN_GROUP)
T0 = 1_000_000.0
NOW = T0 + 4 * 3600.0


# --- the starts ----------------------------------------------------------------------------------


def restart(at: float, pause_s: float = 3 * MIN) -> Start:
    return Start(at, Trigger.RESTART, pause_s=pause_s)


def restarts(count: int) -> list[Start]:
    return [restart(T0 + 10 * MIN * (k + 1)) for k in range(count)]


def stop_of(start: Start) -> float:
    return start.at - (start.pause_s or 0.0)


def water_at(starts: list[Start], whose: list[tuple[str, ...] | None]) -> Series:
    """The water as each burn stopped: ``whose[k]`` for the k-th start's stop."""
    kept: Series = Series()
    for start, group in sorted(zip(starts, whose, strict=True), key=lambda pair: pair[0].at):
        kept.append(stop_of(start) - 30.0, group)
    return kept


def test_a_house_with_one_water_keeps_the_water_as_the_cause() -> None:
    """Value for value: no water kept, the water kept as the main curve's, or the hours of a device
    — the cause of restarts that the load calls the water is the water."""
    starts = restarts(8)
    for kept in (Series(), water_at(starts, [MAIN] * 8), water_at(starts, [(DEVICE_WATER,)] * 8)):
        assert whose_water(Cause.WATER, starts, kept, ONE_WATER) is Cause.WATER


def test_a_house_with_one_water_leaves_the_hours_of_a_circuit_since_removed_out() -> None:
    """Negative: where most restarts followed burns on a circuit the settings no longer have, the
    water is not known to be the main curve's."""
    starts = restarts(8)
    kept = water_at(starts, [("removed",)] * 6 + [MAIN] * 2)
    assert whose_water(Cause.WATER, starts, kept, ONE_WATER) is Cause.WATER_OTHER


@pytest.mark.parametrize(
    "cause",
    [
        Cause.VT_SETUP,
        Cause.VT_CALLS,
        Cause.BOILER_MINIMUM,
        Cause.RESTARTS,
        Cause.HOT_WATER,
        Cause.MIXED,
        Cause.INTERFACE_RESTARTS,
        Cause.UNKNOWN,
        None,
    ],
)
def test_no_other_cause_is_changed_by_whose_water_it_was(cause: Cause | None) -> None:
    starts = restarts(8)
    assert whose_water(cause, starts, water_at(starts, [(FLOOR,)] * 8), TWO) is cause


def test_with_several_waters_restarts_on_the_main_curve_s_water_blame_the_main_curve() -> None:
    starts = restarts(8)
    assert whose_water(Cause.WATER, starts, water_at(starts, [MAIN] * 8), TWO) is (
        Cause.WATER_MAIN_CURVE
    )
    both = (MAIN_GROUP, FLOOR)
    assert whose_water(Cause.WATER, starts, water_at(starts, [both] * 8), TWO) is (
        Cause.WATER_MAIN_CURVE
    )


def test_with_several_waters_restarts_on_another_circuit_s_water_do_not() -> None:
    starts = restarts(8)
    assert whose_water(Cause.WATER, starts, water_at(starts, [(FLOOR,)] * 8), TWO) is (
        Cause.WATER_OTHER
    )


def test_with_several_waters_the_device_s_own_water_keeps_the_water_cause() -> None:
    """Control did not hold the boiler: the boiler's own curve gave the water, the text speaks of
    "the water", not of the main curve."""
    starts = restarts(8)
    assert whose_water(Cause.WATER, starts, water_at(starts, [(DEVICE_WATER,)] * 8), TWO) is (
        Cause.WATER
    )


@pytest.mark.parametrize(
    ("on_main", "cause"),
    [
        (5, Cause.WATER_MAIN_CURVE),  # 5 of 8
        (4, Cause.WATER_OTHER),  # half is no majority
        (3, Cause.WATER_OTHER),
        (0, Cause.WATER_OTHER),
    ],
)
def test_only_more_than_half_the_restarts_name_the_main_curve(on_main: int, cause: Cause) -> None:
    starts = restarts(8)
    kept = water_at(starts, [MAIN] * on_main + [(FLOOR,)] * (8 - on_main))
    assert whose_water(Cause.WATER, starts, kept, TWO) is cause


def test_starts_that_are_not_restarts_count_against_the_main_curve() -> None:
    """Of ten starts, five are VT's calls; the five restarts all on the main curve are not more
    than half of the starts."""
    restart_starts = restarts(5)
    calls = [Start(T0 + 100 * MIN + k * 10 * MIN, Trigger.CALL) for k in range(5)]
    starts = [*restart_starts, *calls]
    kept = water_at(restart_starts, [MAIN] * 5)
    assert whose_water(Cause.WATER, starts, kept, TWO) is Cause.WATER_OTHER


@pytest.mark.parametrize(
    "kept",
    [Series(), Series([(T0, None)]), Series([(NOW, MAIN)]), Series([(T0, ())])],
    ids=["nothing_kept", "unknown", "known_only_later", "nobody"],
)
def test_with_several_waters_what_is_not_known_is_not_the_main_curve_s(kept: Series) -> None:
    """Negative: an older history without the water, an unknown moment, a record that begins
    after the starts and "nobody called" never blame the main curve."""
    assert whose_water(Cause.WATER, restarts(8), kept, TWO) is Cause.WATER_OTHER


def test_a_water_that_changes_within_the_second_before_the_stop_is_left_out() -> None:
    """The water as the burn stopped: a record that says another water the second before it
    (the water changed as it stopped) is not the main curve's."""
    starts = restarts(8)
    kept = Series()
    for start in starts:
        kept.append(stop_of(start) - 30.0, MAIN)
        kept.append(stop_of(start) - 0.5, (FLOOR,))
    assert whose_water(Cause.WATER, starts, kept, TWO) is Cause.WATER_OTHER


def test_a_restart_with_no_pause_known_is_judged_at_its_own_moment() -> None:
    starts = [Start(T0 + 10 * MIN * (k + 1), Trigger.RESTART) for k in range(6)]
    kept = Series([(T0, MAIN)])
    assert whose_water(Cause.WATER, starts, kept, TWO) is Cause.WATER_MAIN_CURVE


def test_the_look_at_the_last_hour_names_the_main_curve_in_its_cause() -> None:
    """Through ``look_at_starts``: the burner's restarts, the load saying the water (the
    boiler's lowest output not above the house's need), most on the main curve's water."""
    starts = [restart(NOW - (k + 1) * 6 * MIN) for k in range(8)]
    kept = water_at(starts, [MAIN] * 8)
    look = look_at_starts(starts, NOW, 3600.0, False, 600.0, kept, TWO)
    assert look.cause is Cause.WATER_MAIN_CURVE
    elsewhere = water_at(starts, [(FLOOR,)] * 8)
    assert look_at_starts(starts, NOW, 3600.0, False, 600.0, elsewhere, TWO).cause is (
        Cause.WATER_OTHER
    )
    # The boiler's lowest output above the load: the water is not blamed whoever's it was.
    assert look_at_starts(starts, NOW, 3600.0, True, 600.0, elsewhere, TWO).cause is (
        Cause.BOILER_MINIMUM
    )
    # No water given: as before the change.
    assert look_at_starts(starts, NOW, 3600.0, False).cause is Cause.WATER


def test_the_look_without_waters_is_as_before() -> None:
    starts = [restart(NOW - (k + 1) * 6 * MIN) for k in range(8)]
    plain = look_at_starts(starts, NOW, 3600.0, False)
    assert plain.cause is Cause.WATER
    assert plain.split == StartSplit(restart=8)


def test_the_why_names_the_cause_the_look_found() -> None:
    """The evidence kept when the warning comes on says the cause as the look named it — never the
    split's own."""
    starts = [restart(NOW - (k + 1) * 6 * MIN) for k in range(8)]
    load = BoilerLoad(4.8, 9.5, 2.0)  # the outdoor under the crossover: the water
    plain = starts_why(starts, 3600.0, setup=_setup(), load=load, names={})
    assert plain is not None
    assert {f.key: f.value for f in plain.facts}["finding"] == Cause.WATER.value
    shown = starts_why(
        starts, 3600.0, setup=_setup(), load=load, names={}, cause=Cause.WATER_MAIN_CURVE
    )
    assert shown is not None
    assert {f.key: f.value for f in shown.facts}["finding"] == "water_main_curve"
    other = starts_why(starts, 3600.0, setup=_setup(), load=load, names={}, cause=Cause.WATER_OTHER)
    assert other is not None
    assert {f.key: f.value for f in other.facts}["finding"] == "water_other"


def _setup() -> VtSetup:
    return VtSetup()


# --- the diagnosis's reasons ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("lead", "plain"),
    [
        (Lead.WARM_WATER_MAIN_CURVE, Lead.WARM_WATER),
        (Lead.COLD_WATER_MAIN_CURVE, Lead.COLD_WATER),
    ],
)
def test_the_reason_of_the_main_curve_s_breaks_is_judged_as_the_water_s(
    lead: Lead, plain: Lead
) -> None:
    """The same kind and the same diagnosis as for the water of a house with one water — only the
    code says it is the main curve's."""
    flame, call, _ = autumn_week()
    base = bands_of((flame, call, Series([(START, 0.0)])))
    for calm_or_fast in (CALM, FAST):
        own = assess(
            10 * DAY, calm_or_fast, Share(0.9, DAY), OFTEN, crossover=CROSSOVER,
            breaks=replace(base, lead=lead),
        )  # fmt: skip
        older = assess(
            10 * DAY, calm_or_fast, Share(0.9, DAY), OFTEN, crossover=CROSSOVER,
            breaks=replace(base, lead=plain),
        )  # fmt: skip
        expected = {
            Lead.WARM_WATER_MAIN_CURVE: ReasonCode.LOAD_BELOW_MIN_WARM_WATER_MAIN_CURVE,
            Lead.COLD_WATER_MAIN_CURVE: ReasonCode.LOAD_BELOW_MIN_COLD_WATER_MAIN_CURVE,
        }[lead]
        assert load_reason(own).code is expected
        assert load_reason(own).kind is load_reason(older).kind
        assert own.diagnosis is older.diagnosis
        assert ReasonCode.LOAD_BELOW_MIN_CAUSE_UNKNOWN not in {r.code for r in own.reasons}


def test_a_house_where_no_water_leads_names_no_cause() -> None:
    """Negative: several waters, the breaks of none of them leading: the breaks' cause is not
    known (not the rooms', not mild days)."""
    flame, call, _ = autumn_week()
    base = bands_of((flame, call, Series([(START, 0.0)])))
    result = assess(
        10 * DAY, CALM, Share(0.9, DAY), OFTEN, crossover=CROSSOVER, breaks=replace(base, lead=None)
    )
    assert load_reason(result).code is ReasonCode.LOAD_BELOW_MIN_CAUSE_UNKNOWN


def test_the_new_reasons_are_known_to_the_diagnosis() -> None:
    assert ReasonCode.LOAD_BELOW_MIN_WARM_WATER_MAIN_CURVE.value == (
        "load_below_min_warm_water_main_curve"
    )
    assert ReasonCode.LOAD_BELOW_MIN_COLD_WATER_MAIN_CURVE.value == (
        "load_below_min_cold_water_main_curve"
    )
    assert Lead.WARM_WATER_MAIN_CURVE.value == "warm_water_main_curve"
    assert Lead.COLD_WATER_MAIN_CURVE.value == "cold_water_main_curve"


# --- the burner's breaks -------------------------------------------------------------------------


def week(outdoor: float = 0.0, rooms: tuple[ZoneSeries, ...] = AT_SETPOINT) -> tuple[History, list]:
    """The autumn week at ``outdoor`` °C: the boiler cycling under a standing call."""
    flame, call, _ = autumn_week()
    history = History(
        signals={Signal.FLAME: flame, Signal.OUTDOOR: Series([(START, outdoor)])},
        zones={zone.zone_id: zone for zone in rooms},
        vt_called=call,
    )
    return history, burns_of(flame)


def look(history: History, burns: list, waters: HouseWaters) -> BreakBands:
    found = look_at_breaks(history, burns, START, END, REST_MIN_S, CROSSOVER, waters=waters)
    assert found is not None
    return found


def labelled(history: History, *spells: tuple[float, tuple[str, ...] | None]) -> History:
    """The water of the week: ``(share of the week it starts at, whose)``."""
    for share, whose in spells:
        history.water.append(START + share * 7 * DAY, whose)
    return history


def test_a_house_with_one_water_names_the_water_as_before() -> None:
    history, burns = week()
    assert look(history, burns, ONE_WATER).lead is Lead.WARM_WATER
    labelled(history, (0.0, MAIN))
    assert look(history, burns, ONE_WATER).lead is Lead.WARM_WATER


def test_a_house_with_one_water_leaves_out_the_breaks_of_a_circuit_since_removed() -> None:
    """Negative: the history says most of the breaks followed burns on a circuit the settings no
    longer have: nothing leads."""
    history, burns = week()
    labelled(history, (0.0, ("removed",)), (0.9, MAIN))
    assert look(history, burns, ONE_WATER).lead is None


def test_the_boilers_own_counts_do_not_change_with_whose_water_it_was() -> None:
    """The counts shown are the boiler's, whoever's the water."""
    history, burns = week()
    plain = look(history, burns, TWO)
    labelled(history, (0.0, (FLOOR,)))
    other = look(history, burns, TWO)
    assert plain.lead is None
    assert (other.cycling_below, other.cycling_above, other.cycling_rooms_short) == (
        plain.cycling_below,
        plain.cycling_above,
        plain.cycling_rooms_short,
    )
    assert other.to_dict()["bands"] == plain.to_dict()["bands"]


def test_with_several_waters_breaks_on_the_main_curve_s_water_lead_as_the_main_curve_s() -> None:
    history, burns = week()
    labelled(history, (0.0, MAIN))
    assert look(history, burns, TWO).lead is Lead.WARM_WATER_MAIN_CURVE


def test_with_several_waters_the_cold_water_is_the_main_curve_s_too() -> None:
    """A room of the main curve short while the boiler goes out under a call."""
    short_main = (room("a", 21.0), room("b", 19.5))
    history, burns = week(rooms=short_main)
    labelled(history, (0.0, MAIN))
    assert look(history, burns, TWO).lead is Lead.COLD_WATER_MAIN_CURVE


def test_with_several_waters_breaks_on_another_circuit_s_water_lead_nowhere() -> None:
    history, burns = week()
    labelled(history, (0.0, (FLOOR,)))
    assert look(history, burns, TWO).lead is None


def test_with_several_waters_the_device_s_own_water_leads_as_the_water() -> None:
    """Control did not hold the boiler: the water was the boiler's own, and the water leads
    as it did, without naming the main curve."""
    history, burns = week()
    labelled(history, (0.0, (DEVICE_WATER,)))
    assert look(history, burns, TWO).lead is Lead.WARM_WATER


@pytest.mark.parametrize(
    ("share_on_main", "lead"),
    [
        (0.8, Lead.WARM_WATER_MAIN_CURVE),
        (0.6, Lead.WARM_WATER_MAIN_CURVE),
        (0.45, None),  # under half
        (0.2, None),
    ],
)
def test_the_main_curve_is_named_only_where_most_of_the_breaks_followed_its_water(
    share_on_main: float, lead: Lead | None
) -> None:
    history, burns = week()
    labelled(history, (0.0, MAIN), (share_on_main, (FLOOR,)))
    assert look(history, burns, TWO).lead is lead


@pytest.mark.parametrize(
    "kept",
    [
        [],
        [(0.0, None)],
        [(0.0, ())],
        [(0.9, MAIN)],  # the record begins late: only a tenth is known
    ],
    ids=["nothing_kept", "unknown", "nobody", "known_late"],
)
def test_with_several_waters_what_is_not_known_leads_nowhere(
    kept: list[tuple[float, tuple[str, ...] | None]],
) -> None:
    """Negative: an older history without the water, unknown or nobody's hours."""
    history, burns = week()
    labelled(history, *kept)
    assert look(history, burns, TWO).lead is None


def test_with_several_waters_the_main_curve_s_own_rooms_must_lead_the_same_way() -> None:
    """The breaks are all on the main curve's water; the rooms short are the floor's (the bath),
    the main curve's own at their setpoint — the shortage is not the main curve's: nothing says
    "the water too cold" of it. One water: as before."""
    rooms = (room("living", 21.0), room("bath", 19.0))
    history, burns = week(rooms=rooms)
    labelled(history, (0.0, MAIN))
    assert look(history, burns, ONE_WATER).lead is Lead.COLD_WATER
    assert look(history, burns, TWO).lead is None


def test_with_several_waters_a_room_of_the_main_curve_short_gives_its_cold_water() -> None:
    rooms = (room("living", 19.0), room("bath", 21.0))
    history, burns = week(rooms=rooms)
    labelled(history, (0.0, MAIN))
    assert look(history, burns, TWO).lead is Lead.COLD_WATER_MAIN_CURVE


def test_other_leads_are_left_as_they_are() -> None:
    """The rooms' own control and mild days are no claim about whose water: unchanged."""
    history, burns = week(outdoor=10.0)  # above the crossover: mild days
    assert look(history, burns, TWO).lead is Lead.MILD_DAYS
    labelled(history, (0.0, (FLOOR,)))
    assert look(history, burns, TWO).lead is Lead.MILD_DAYS


def test_without_a_flame_signal_nothing_is_looked_at_whatever_the_waters() -> None:
    assert look_at_breaks(History(), [], START, END, REST_MIN_S, CROSSOVER, waters=TWO) is None


# --- through the analysis ------------------------------------------------------------------------


def test_the_analysis_does_not_blame_the_curve_for_starts_where_several_waters_gave() -> None:
    """The starts kept by day do not say whose water it was: with more than one water the
    diagnosis never blames the curve for them — the water is "not known to be the main curve's"."""
    history = cycling(4)
    history.vt_called = Series([(0, True)])
    history.weather = Series([(0, -8.0)])  # the house needs more than the boiler's lowest output
    parameters = POWER.with_estimate(
        ParameterKey.LOSS_COEFFICIENT, Estimate(0.2, Source.ENTERED)
    ).with_estimate(ParameterKey.HEATING_THRESHOLD, Estimate(15.0, Source.ENTERED))
    options = MonitorOptions(diagnosis=DiagnosisOptions(min_days=1.0))
    days = [(d * DAY, (d + 1) * DAY) for d in range(3)]
    plain = analyse(history, parameters, options, 4 * DAY, days)
    several = analyse(history, parameters, options, 4 * DAY, days, waters=TWO)
    causes = {r.code: r.cause for r in plain.diagnosis.reasons if r.cause is not None}
    assert Cause.WATER in causes.values()  # the premise: one water blames the water
    for after in several.diagnosis.reasons:
        assert after.cause is not Cause.WATER
    shown = {r.code: r.cause for r in several.diagnosis.reasons if r.cause is not None}
    assert shown == {
        code: Cause.WATER_OTHER if cause is Cause.WATER else cause for code, cause in causes.items()
    }
    # Whatever else the diagnosis says is the same.
    assert [r.code for r in several.diagnosis.reasons] == [r.code for r in plain.diagnosis.reasons]
