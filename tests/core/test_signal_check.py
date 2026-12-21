"""Signal check: health per signal, features from mapped signals, outdoor sensor plausibility."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.readings import BoilerSnapshot, Reading
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signal_check import (
    ADD_WATER_THRESHOLD,
    CONTROL,
    ENTITY_FOR_TWO_SIGNALS,
    FUEL_BURNER,
    NOT_REJECTED,
    PRESSURE_HIGH_THRESHOLD,
    STUCK_CLEARS_K,
    ControlKind,
    Feature,
    FeatureState,
    FeatureStatus,
    OutdoorCheck,
    OutdoorRejection,
    OutdoorStatus,
    SignalHealth,
    SignalStatus,
    check_outdoor,
    check_signals,
    curve_sensor,
    features,
    follow_rejection,
    link_connected,
    link_problems,
    rejection_from_stored,
    rejection_to_stored,
)
from custom_components.vtherm_smart_boiler.core.signals import Signal

HOUR = 3600.0
NOW = 100 * HOUR


def test_signal_health() -> None:
    """One freshness rule for the monitor and control: a steady reading is not a stale one —
    many sources report only on change — so without a limit the user set, age never counts."""
    snapshot = BoilerSnapshot(
        NOW,
        {
            Signal.FLAME: Reading(False, NOW - 20 * HOUR),
            Signal.FLOW: Reading(40.0, NOW - 2 * HOUR),  # steady for two hours
            Signal.RETURN: Reading(None, NOW),
            Signal.PRESSURE: Reading(1.5, NOW - HOUR),
        },
    )
    health = check_signals(snapshot)
    assert health[Signal.FLAME] == SignalHealth(SignalStatus.OK, True, 20 * HOUR)
    assert health[Signal.FLOW] == SignalHealth(SignalStatus.OK, True, 2 * HOUR)
    assert health[Signal.RETURN].status is SignalStatus.UNAVAILABLE
    assert health[Signal.PRESSURE].status is SignalStatus.OK
    assert health[Signal.GAS_METER] == SignalHealth(SignalStatus.NOT_MAPPED, False)
    assert set(health) == set(Signal)
    assert link_problems(health) == []
    limited = check_signals(snapshot, {Signal.FLOW: HOUR})
    assert limited[Signal.FLOW] == SignalHealth(SignalStatus.STALE, True, 2 * HOUR)
    assert link_problems(limited) == [Signal.FLOW]


def test_the_connection_follows_the_mapped_link_signals_and_the_relay() -> None:
    """X8 (R4): on while every mapped link signal is OK and, on the relay path, the relay is
    within reach; unknown with no link signal mapped and no relay."""
    fresh = BoilerSnapshot(
        NOW, {Signal.FLAME: Reading(False, NOW), Signal.FLOW: Reading(40.0, NOW)}
    )
    flame_only = BoilerSnapshot(NOW, {Signal.FLAME: Reading(False, NOW)})
    lost = BoilerSnapshot(NOW, {Signal.FLAME: Reading(None, NOW)})
    nothing = BoilerSnapshot(NOW, {})
    assert link_connected(check_signals(fresh)) is True
    assert link_connected(check_signals(flame_only)) is True  # the flow not mapped: no problem
    assert link_problems(check_signals(flame_only)) == []
    assert link_connected(check_signals(lost)) is False
    assert link_problems(check_signals(lost)) == [Signal.FLAME]
    assert link_connected(check_signals(nothing)) is None
    assert link_connected(check_signals(nothing), relay_reachable=True) is True
    assert link_connected(check_signals(nothing), relay_reachable=False) is False
    assert link_connected(check_signals(fresh), relay_reachable=False) is False
    assert link_connected(check_signals(lost), relay_reachable=True) is False


def test_freshness_limits_can_be_overridden() -> None:
    snapshot = BoilerSnapshot(NOW, {Signal.FLOW: Reading(40.0, NOW - 2 * HOUR)})
    health = check_signals(snapshot, {Signal.FLOW: 3 * HOUR})
    assert health[Signal.FLOW].status is SignalStatus.OK
    no_limit = check_signals(snapshot, {Signal.FLOW: None})
    assert no_limit[Signal.FLOW].status is SignalStatus.OK


def test_minimal_mapping_enables_the_basics() -> None:
    result = features(
        frozenset({Signal.FLAME, Signal.FLOW}), has_weather=False, has_gas_rates=False
    )
    assert result[Feature.CYCLES].status is FeatureStatus.AVAILABLE
    # Judged against the room without a return (I8, decision C1).
    assert result[Feature.HEAT_AVAILABLE].status is FeatureStatus.DEGRADED
    assert result[Feature.HEAT_AVAILABLE].missing == ("return",)
    assert result[Feature.CONDENSING].missing == (Signal.RETURN,)
    assert result[Feature.DHW_DETECTION].status is FeatureStatus.DEGRADED
    assert result[Feature.GAS].status is FeatureStatus.INACTIVE
    assert result[Feature.DEGREE_DAYS].status is FeatureStatus.INACTIVE
    assert result[Feature.OUTDOOR_CHECK].status is FeatureStatus.INACTIVE


# Everything an installation can give, on a water-temperature path: a gateway with an OpenTherm
# thermostat, every signal but the relay's power, a circuit with its maximum.
EVERYTHING = frozenset(Signal)
FULL: dict[str, Any] = {
    "add_water": True,
    "pressure_high": True,
    "zone_valves": True,
    "zone_data": True,
    "has_dhw": True,
    "condensing": True,
    "control": ControlKind.WATER,
    "circuit_maximum": True,
    "wall_thermostat": True,
    "comfort_correction": True,  # off by default since K4.1: switched on here
}


def test_full_mapping() -> None:
    result = features(EVERYTHING, has_weather=True, has_gas_rates=True, **FULL)
    assert set(result) == set(Feature)
    inactive = {f for f, state in result.items() if state.status is not FeatureStatus.AVAILABLE}
    # Decision 2 of 0.2.3 (SB-01): a water path's proof of heat is its flame or its flow.
    assert inactive == set()
    relay = features(
        EVERYTHING,
        has_weather=True,
        has_gas_rates=True,
        **(FULL | {"control": ControlKind.RELAY, "wall_thermostat": False}),
    )
    inactive = {f for f, state in relay.items() if state.status is not FeatureStatus.AVAILABLE}
    # A relay sets no water temperature, and a gateway's wall thermostat is no relay's.
    assert inactive == {Feature.COMFORT_CORRECTION, Feature.WALL_THERMOSTAT_FALLBACK}


# The missing-data rule (Y4): for each feature of the table, each required input taken away —
# (feature, what changes, the status then, the codes it names). A signal is taken off the
# mapping; every other input is a keyword of ``features``.
CASES: list[tuple[Feature, dict[str, Any], FeatureStatus, tuple[str, ...]]] = [
    (Feature.CYCLES, {"without": {Signal.FLAME}}, FeatureStatus.INACTIVE, ("flame",)),
    (Feature.CONDENSING, {"without": {Signal.FLAME}}, FeatureStatus.INACTIVE, ("flame",)),
    (Feature.CONDENSING, {"without": {Signal.RETURN}}, FeatureStatus.INACTIVE, ("return",)),
    (
        Feature.DHW_DETECTION,
        {"without": {Signal.DHW_ACTIVE}},
        FeatureStatus.DEGRADED,
        ("dhw_active",),
    ),
    (
        Feature.DHW_DETECTION,
        {"without": {Signal.DHW_ACTIVE, Signal.CH_ACTIVE, Signal.FLOW}},
        FeatureStatus.INACTIVE,
        ("dhw_active",),
    ),
    (Feature.GAS, {"without": {Signal.GAS_METER}}, FeatureStatus.DEGRADED, ("gas_meter",)),
    (
        Feature.GAS,
        {"without": {Signal.GAS_METER}, "has_gas_rates": False},
        FeatureStatus.INACTIVE,
        ("gas_meter",),
    ),
    (Feature.DEGREE_DAYS, {"without": {Signal.OUTDOOR}}, FeatureStatus.DEGRADED, ("outdoor",)),
    (
        Feature.DEGREE_DAYS,
        {"without": {Signal.OUTDOOR}, "has_weather": False},
        FeatureStatus.INACTIVE,
        ("outdoor", "weather_entity"),
    ),
    (Feature.HEAT_AVAILABLE, {"without": {Signal.FLOW}}, FeatureStatus.INACTIVE, ("flow",)),
    (
        Feature.HEAT_AVAILABLE,
        {"without": {Signal.FLOW}, "circuit_flow": True},
        FeatureStatus.DEGRADED,
        ("flow",),
    ),
    # I8 (decision C1): judged on the water alone without a flame, against the room without a
    # return.
    (Feature.HEAT_AVAILABLE, {"without": {Signal.FLAME}}, FeatureStatus.DEGRADED, ("flame",)),
    (Feature.HEAT_AVAILABLE, {"without": {Signal.RETURN}}, FeatureStatus.DEGRADED, ("return",)),
    (
        Feature.FLUE_GAS_WARNING,
        {"without": {Signal.FLUE_GAS}},
        FeatureStatus.INACTIVE,
        ("flue_gas",),
    ),
    (
        Feature.FLUE_GAS_WARNING,
        {"condensing": False},
        FeatureStatus.INACTIVE,
        ("condensing_boiler",),
    ),
    # The absolute alarm needs no return; only the trend over the return does.
    (Feature.FLUE_GAS_WARNING, {"without": {Signal.RETURN}}, FeatureStatus.DEGRADED, ("return",)),
    (
        Feature.PRESSURE_WARNING,
        {"without": {Signal.PRESSURE}},
        FeatureStatus.INACTIVE,
        ("pressure",),
    ),
    (
        Feature.PRESSURE_WARNING,
        {"pressure_high": False},
        FeatureStatus.INACTIVE,
        ("pressure_high_threshold",),
    ),
    (Feature.ADD_WATER, {"without": {Signal.PRESSURE}}, FeatureStatus.INACTIVE, ("pressure",)),
    (
        Feature.ADD_WATER,
        {"add_water": False},
        FeatureStatus.INACTIVE,
        ("add_water_threshold",),
    ),
    *(
        (Feature.PRESSURE_TREND, {"without": {signal}}, FeatureStatus.INACTIVE, (signal.value,))
        for signal in (Signal.PRESSURE, Signal.FLAME, Signal.FLOW)
    ),
    *(
        (Feature.HYSTERESIS_DRIFT, {"without": {signal}}, FeatureStatus.INACTIVE, (signal.value,))
        for signal in (Signal.FLOW, Signal.FLAME)
    ),
    (Feature.HYSTERESIS_DRIFT, {"zone_data": False}, FeatureStatus.INACTIVE, ("zone_data",)),
    (
        Feature.UNSTABLE_IGNITION,
        {"without": {Signal.FLAME}},
        FeatureStatus.INACTIVE,
        ("flame",),
    ),
    (
        Feature.UNSTABLE_IGNITION,
        {"without": {Signal.FLOW}},
        FeatureStatus.DEGRADED,
        ("flow",),
    ),
    (
        Feature.UNSTABLE_IGNITION,
        {"without": {Signal.CH_SETPOINT}},
        FeatureStatus.DEGRADED,
        ("ch_setpoint",),
    ),
    (
        Feature.LOW_FLOW,
        {"without": {Signal.PUMP_RUNNING, Signal.CH_ACTIVE}},
        FeatureStatus.INACTIVE,
        ("pump_running", "ch_active"),
    ),
    (Feature.LOW_FLOW, {"zone_valves": False}, FeatureStatus.INACTIVE, ("valve_openings",)),
    (Feature.LOW_FLOW, {"zone_data": False}, FeatureStatus.INACTIVE, ("valve_openings",)),
    (Feature.LOW_FLOW, {"bypass": True}, FeatureStatus.INACTIVE, ("no_bypass",)),
    (
        Feature.LOW_FLOW,
        {"without": {Signal.DHW_ACTIVE}},
        FeatureStatus.INACTIVE,
        ("dhw_active",),
    ),
    (
        Feature.OUTDOOR_CHECK,
        {"without": {Signal.OUTDOOR}},
        FeatureStatus.INACTIVE,
        ("outdoor",),
    ),
    (Feature.OUTDOOR_CHECK, {"has_weather": False}, FeatureStatus.INACTIVE, ("weather_entity",)),
    (
        Feature.BOILER_FAULT_STOP,
        {"without": {Signal.LOW_PRESSURE_FAULT, Signal.BOILER_LOCKOUT}},
        FeatureStatus.INACTIVE,
        ("low_pressure_fault", "boiler_lockout"),
    ),
    (Feature.BOILER_FAULT_STOP, {"control": None}, FeatureStatus.INACTIVE, ("control",)),
    (Feature.VERDICT, {"without": {Signal.FLAME}}, FeatureStatus.INACTIVE, ("flame",)),
    (Feature.COMFORT_CORRECTION, {"control": None}, FeatureStatus.INACTIVE, ("control",)),
    (
        Feature.COMFORT_CORRECTION,
        {"control": ControlKind.RELAY},
        FeatureStatus.INACTIVE,
        ("water_control",),
    ),
    (Feature.COMFORT_CORRECTION, {"zone_data": False}, FeatureStatus.INACTIVE, ("zone_data",)),
    (
        Feature.COMFORT_CORRECTION,
        {"comfort_correction": False},
        FeatureStatus.INACTIVE,
        ("turned_off",),
    ),
    # The owner's decision of 2026-12-08 (I22): not offered in this version — said alone, never
    # as an option turned off, whatever else it would lack.
    (
        Feature.COMFORT_CORRECTION,
        {"comfort_offered": False},
        FeatureStatus.INACTIVE,
        ("not_offered",),
    ),
    (
        Feature.COMFORT_CORRECTION,
        {"comfort_offered": False, "comfort_correction": False, "control": None},
        FeatureStatus.INACTIVE,
        ("not_offered",),
    ),
    (Feature.ACTIVATION_DELAY, {"control": None}, FeatureStatus.INACTIVE, ("control",)),
    (
        Feature.CIRCUIT_OVERSHOOT_ALARM,
        {"without": {Signal.FLOW}},
        FeatureStatus.INACTIVE,
        ("flow",),
    ),
    (
        Feature.CIRCUIT_OVERSHOOT_ALARM,
        {"circuit_maximum": False},
        FeatureStatus.INACTIVE,
        ("circuit_maximum",),
    ),
    (
        # SB-32: a passive circuit with a maximum, without its own flow reading: the boiler's
        # flow does not show its water, so the alarm cannot judge it.
        Feature.CIRCUIT_OVERSHOOT_ALARM,
        {"circuit_maximum_unmixed": False},
        FeatureStatus.INACTIVE,
        ("flow",),
    ),
    (
        Feature.CIRCUIT_OVERSHOOT_ALARM,
        {"circuit_maximum_unmixed": False, "circuit_maximum_flow": True},
        FeatureStatus.AVAILABLE,
        (),
    ),
    (
        Feature.CIRCUIT_OVERSHOOT_ALARM,
        {"circuit_maximum_unmixed": False, "circuit_flow": True},
        FeatureStatus.INACTIVE,
        ("flow",),
    ),
    *(
        (
            Feature.LOWEST_WATER_SUGGESTION,
            {"without": {signal}},
            FeatureStatus.INACTIVE,
            (signal.value,),
        )
        for signal in (Signal.FLAME, Signal.FLOW, Signal.CH_SETPOINT)
    ),
    (
        Feature.WALL_THERMOSTAT_FALLBACK,
        {"wall_thermostat": False},
        FeatureStatus.INACTIVE,
        ("wall_thermostat",),
    ),
    (
        Feature.WALL_THERMOSTAT_FALLBACK,
        {"without": {Signal.ROOM_SETPOINT}},
        FeatureStatus.INACTIVE,
        ("room_setpoint",),
    ),
    (Feature.RELAY_PROOF, {"control": None}, FeatureStatus.INACTIVE, ("control",)),
    (
        Feature.RELAY_PROOF,
        {"control": ControlKind.WATER, "without": {Signal.FLAME, Signal.FLOW}},
        FeatureStatus.INACTIVE,
        ("flame", "flow"),
    ),
    (
        Feature.RELAY_PROOF,
        {
            "control": ControlKind.RELAY,
            "without": {Signal.FLAME, Signal.FLOW, Signal.GAS_METER, Signal.BOILER_POWER},
        },
        FeatureStatus.INACTIVE,
        ("flame", "flow", "gas_meter", "boiler_power"),
    ),
    (Feature.FORECASTS, {"has_weather": False}, FeatureStatus.INACTIVE, ("weather_entity",)),
]


@pytest.mark.parametrize(
    ("feature", "change", "status", "missing"),
    CASES,
    ids=[f"{case[0].value}-{index}" for index, case in enumerate(CASES)],
)
def test_every_feature_names_what_it_lacks(
    feature: Feature, change: dict[str, Any], status: FeatureStatus, missing: tuple[str, ...]
) -> None:
    """The missing-data rule: a feature whose input is missing is inactive — or degraded where
    it works from a weaker one — and names it, a code with a translated text."""
    change = dict(change)
    mapped = EVERYTHING - change.pop("without", set())
    arguments = {"has_weather": True, "has_gas_rates": True, **FULL}
    if feature is Feature.RELAY_PROOF:
        arguments |= {"control": ControlKind.RELAY, "power_threshold": True}
    arguments |= change
    weather = arguments.pop("has_weather")
    rates = arguments.pop("has_gas_rates")
    result = features(mapped, weather, rates, **arguments)[feature]
    assert (result.status, result.missing) == (status, missing)
    assert all(isinstance(code, str) for code in result.missing)
    full = features(EVERYTHING, True, True, **(FULL | _path(feature)))[feature]
    assert full.status is FeatureStatus.AVAILABLE, feature  # the input is what it lacked


def _path(feature: Feature) -> dict[str, Any]:
    if feature is Feature.RELAY_PROOF:
        return {"control": ControlKind.RELAY, "power_threshold": True}
    return {}


def test_a_signal_whose_entity_feeds_an_earlier_one_is_named_so() -> None:
    """X5: one entity mapped to two signals is kept for the first; the later signal is dropped,
    and each feature that needs it names it with ``entity_for_two_signals`` and the signal that
    kept the entity."""
    result = features(
        EVERYTHING - {Signal.RETURN},
        True,
        True,
        **FULL,
        shared={Signal.RETURN: Signal.FLOW},
    )
    condensing = result[Feature.CONDENSING]
    assert (condensing.status, condensing.missing) == (
        FeatureStatus.INACTIVE,
        (ENTITY_FOR_TWO_SIGNALS,),
    )
    assert condensing.shared == ((Signal.RETURN, Signal.FLOW),)
    flue = result[Feature.FLUE_GAS_WARNING]
    assert (flue.status, flue.missing, flue.shared) == (
        FeatureStatus.DEGRADED,
        (ENTITY_FOR_TWO_SIGNALS,),
        ((Signal.RETURN, Signal.FLOW),),
    )
    # Negative: a feature that does not need the dropped signal names nothing.
    assert result[Feature.CYCLES] == FeatureState(FeatureStatus.AVAILABLE)


def test_nothing_known_names_every_input() -> None:
    """Negative: with no input at all, every feature is inactive or degraded and names what it
    lacks — none is inactive without a code."""
    result = features(frozenset(), False, False, zone_data=False)
    for feature, state in result.items():
        assert state.status is FeatureStatus.INACTIVE, feature
        assert state.missing, feature


def test_the_y1_features_name_what_they_lack() -> None:
    """Y1 (P-99 and the missing-data rule): each feature says why it is inactive — a signal to
    map, or another input, each a code."""
    nothing = features(frozenset(), False, False)
    low_flow = nothing[Feature.LOW_FLOW]
    assert (low_flow.status, low_flow.missing) == (
        FeatureStatus.INACTIVE,
        (Signal.PUMP_RUNNING, Signal.CH_ACTIVE),
    )
    fault = nothing[Feature.BOILER_FAULT_STOP]
    assert (fault.status, fault.missing) == (
        FeatureStatus.INACTIVE,
        (CONTROL, Signal.LOW_PRESSURE_FAULT, Signal.BOILER_LOCKOUT),
    )
    assert nothing[Feature.ADD_WATER].missing == (Signal.PRESSURE, ADD_WATER_THRESHOLD)
    pressure = nothing[Feature.PRESSURE_WARNING].missing
    assert pressure == (Signal.PRESSURE, PRESSURE_HIGH_THRESHOLD)  # decision 13: as add water
    assert nothing[Feature.PRESSURE_TREND].missing == (Signal.PRESSURE, Signal.FLAME, Signal.FLOW)
    assert nothing[Feature.HYSTERESIS_DRIFT].missing == (Signal.FLAME, Signal.FLOW)
    pump = frozenset({Signal.PUMP_RUNNING})
    assert features(pump, False, False)[Feature.LOW_FLOW].status is FeatureStatus.AVAILABLE
    # P-27: a boiler with hot water needs the hot-water signal, or hot water stays unknown.
    combi = features(pump, False, False, has_dhw=True)[Feature.LOW_FLOW]
    assert (combi.status, combi.missing) == (FeatureStatus.INACTIVE, (Signal.DHW_ACTIVE,))
    told = features(pump | {Signal.DHW_ACTIVE}, False, False, has_dhw=True)[Feature.LOW_FLOW]
    assert told.status is FeatureStatus.AVAILABLE
    # Zones whose valves are not known yet do not make the warning inactive.
    assert features(pump, False, False, zone_valves=None)[Feature.LOW_FLOW].status is (
        FeatureStatus.AVAILABLE
    )


def test_a_gateway_fault_flag_needs_the_fault_indication() -> None:
    """Q3.9: a fault flag the OpenTherm Gateway reports counts only with the boiler's fault
    indication mapped — without it that flag stops nothing, and the feature names it; one from
    elsewhere counts alone."""
    flags = frozenset({Signal.LOW_PRESSURE_FAULT})
    water = {"control": ControlKind.WATER}
    gated = features(flags, False, False, gateway=flags, **water)[Feature.BOILER_FAULT_STOP]
    assert (gated.status, gated.missing) == (FeatureStatus.INACTIVE, (Signal.FAULT_INDICATION,))
    both = features(flags | {Signal.FAULT_INDICATION}, False, False, gateway=flags, **water)
    assert both[Feature.BOILER_FAULT_STOP].status is FeatureStatus.AVAILABLE
    mixed = features(flags | {Signal.BOILER_LOCKOUT}, False, False, gateway=flags, **water)[
        Feature.BOILER_FAULT_STOP
    ]
    assert (mixed.status, mixed.missing) == (FeatureStatus.DEGRADED, (Signal.FAULT_INDICATION,))
    alone = features(flags, False, False, **water)[Feature.BOILER_FAULT_STOP]
    assert alone.status is FeatureStatus.AVAILABLE
    relay = features(flags, False, False, control=ControlKind.RELAY)[Feature.BOILER_FAULT_STOP]
    assert relay.status is FeatureStatus.AVAILABLE  # the relay stops for it too (Y1)


def test_the_relay_proof_counts_the_power_only_with_its_threshold() -> None:
    """X8 (R12): the boiler's electric power proves heat only against the threshold the user
    gave; without it, and with no other proof input, the proof is inactive."""
    power = frozenset({Signal.BOILER_POWER})
    relay = {"control": ControlKind.RELAY}
    without = features(power, False, False, **relay)[Feature.RELAY_PROOF]
    assert without.status is FeatureStatus.INACTIVE
    with_threshold = features(power, False, False, power_threshold=True, **relay)
    assert with_threshold[Feature.RELAY_PROOF].status is FeatureStatus.AVAILABLE


def test_a_water_path_proves_heat_by_its_flame_or_its_flow() -> None:
    """Decision 2 of 0.2.3 (SB-01): "no sign the boiler heats" on the water-temperature paths
    judges the flame, else the flow — either one makes it available; the gas meter and the
    power, which only the relay's proof reads, do not."""
    water = {"control": ControlKind.WATER}
    for signals in ({Signal.FLAME}, {Signal.FLOW}):
        state = features(frozenset(signals), False, False, **water)[Feature.RELAY_PROOF]
        assert state.status is FeatureStatus.AVAILABLE, signals
    others = frozenset({Signal.GAS_METER, Signal.BOILER_POWER})
    state = features(others, False, False, power_threshold=True, **water)[Feature.RELAY_PROOF]
    assert (state.status, state.missing) == (FeatureStatus.INACTIVE, ("flame", "flow"))


def test_the_suggestion_takes_the_read_back_for_the_ch_setpoint() -> None:
    """X6: without the CH setpoint signal, control's read-back is the suggestion's setpoint."""
    mapped = frozenset({Signal.FLAME, Signal.FLOW})
    alone = features(mapped, False, False)[Feature.LOWEST_WATER_SUGGESTION]
    assert (alone.status, alone.missing) == (FeatureStatus.INACTIVE, (Signal.CH_SETPOINT,))
    read_back = features(mapped, False, False, read_back=True)[Feature.LOWEST_WATER_SUGGESTION]
    assert read_back.status is FeatureStatus.AVAILABLE


@pytest.mark.parametrize(
    ("mapped", "rates", "status"),
    [
        ({Signal.MODULATION}, True, FeatureStatus.DEGRADED),
        ({Signal.MODULATION}, False, FeatureStatus.INACTIVE),
        ({Signal.GAS_METER}, False, FeatureStatus.AVAILABLE),
    ],
)
def test_gas_feature(mapped: set[Signal], rates: bool, status: FeatureStatus) -> None:
    result = features(frozenset({Signal.FLAME, Signal.FLOW, *mapped}), False, rates)
    assert result[Feature.GAS].status is status


def test_an_electric_boiler_has_no_ignition_to_judge() -> None:
    """I6.3 (decision 7): an electric boiler's "flame" is its heating elements switching — short
    runs are no unstable ignition. The feature is inactive and names why; a boiler that burns
    fuel, or one never said otherwise, keeps it."""
    mapped = frozenset({Signal.FLAME, Signal.FLOW})
    electric = features(mapped, False, False, burner=False)[Feature.UNSTABLE_IGNITION]
    assert electric.status is FeatureStatus.INACTIVE
    assert electric.missing == (FUEL_BURNER,)
    burner = features(mapped, False, False)[Feature.UNSTABLE_IGNITION]
    assert burner.status is not FeatureStatus.INACTIVE
    # Everything else the flame drives still runs on the elements' switching.
    for feature in (Feature.CYCLES, Feature.VERDICT):
        assert features(mapped, False, False, burner=False)[feature].status is (
            FeatureStatus.AVAILABLE
        )


def test_gas_use_switched_off_is_inactive_whatever_is_mapped() -> None:
    """I14.7: gas use estimates switched off — no gas figure, whatever is mapped; it says why."""
    mapped = frozenset({Signal.FLAME, Signal.GAS_METER, Signal.MODULATION})
    gas = features(mapped, has_weather=True, has_gas_rates=True, gas_use=False)[Feature.GAS]
    assert gas.status is FeatureStatus.INACTIVE
    assert gas.missing == ("turned_off",)
    on = features(mapped, has_weather=True, has_gas_rates=True)[Feature.GAS]
    assert on.status is FeatureStatus.AVAILABLE


def test_degree_days_from_weather_only_is_degraded() -> None:
    result = features(frozenset({Signal.FLAME, Signal.FLOW}), has_weather=True, has_gas_rates=False)
    assert result[Feature.DEGREE_DAYS].status is FeatureStatus.DEGRADED


def hourly(values: list[float | None]) -> Series[float]:
    return Series([(i * HOUR, v) for i, v in enumerate(values)])


def test_outdoor_agrees() -> None:
    sensor = hourly([5.0, 6.0, 7.0, 6.5, 6.0])
    weather = hourly([4.0, 5.5, 6.0, 6.0, 5.0])
    result = check_outdoor(sensor, weather, 0, 5 * HOUR)
    assert result.status is OutdoorStatus.OK
    assert result.mean_difference == pytest.approx(0.8)
    assert result.overlap_s == 5 * HOUR


def test_outdoor_deviates() -> None:
    sensor = hourly([15.0, 16.0, 17.0])
    weather = hourly([5.0, 6.0, 7.0])
    result = check_outdoor(sensor, weather, 0, 3 * HOUR)
    assert result.status is OutdoorStatus.DEVIATES
    assert result.mean_difference == pytest.approx(10.0)


def test_an_outdoor_sensor_showing_the_weathers_own_value_is_named() -> None:
    """I14.6 (N20): a template that falls back to the forecast shows the weather entity's value
    itself — for 6 hours while the weather moved 1 K or more it is named, and the curve may
    still take it (it is the weather). Shorter, or the weather flat, or a real sensor close but
    not equal: no such finding."""
    weather = hourly([float(v) for v in range(8)])
    follows = check_outdoor(weather, weather, 0, 8 * HOUR)
    assert follows.status is OutdoorStatus.FOLLOWS_WEATHER
    assert curve_sensor(follows, NOT_REJECTED, 4.0, 4.0) == 4.0  # W40: the kept state is given
    assert check_outdoor(weather, weather, 0, 5 * HOUR).status is OutdoorStatus.OK  # too short
    flat = hourly([5.0] * 8)
    assert check_outdoor(flat, flat, 0, 8 * HOUR).status is not OutdoorStatus.FOLLOWS_WEATHER
    near = hourly([v + 0.3 for v in range(8)])
    assert check_outdoor(near, weather, 0, 8 * HOUR).status is OutdoorStatus.OK


def test_outdoor_stuck() -> None:
    sensor = Series([(0, 3.0)])
    weather = hourly([float(v) for v in range(13)])
    assert check_outdoor(sensor, weather, 0, 13 * HOUR).status is OutdoorStatus.STUCK


def test_outdoor_stuck_is_detected_within_twelve_hours() -> None:
    """T-16 (P-26): in the day's window the sensor follows the weather for 8 h, then keeps one
    value for 16 h while the weather falls 4 K — stuck, judged on the tail since its last change
    (12 h at least), not on the whole day."""
    weather = Series([(i * HOUR, 5.0 - max(0, i - 8) * 0.25) for i in range(25)])
    sensor = Series([(i * HOUR, 5.0 + 0.1 * i) for i in range(9)])  # changes until 8 h
    result = check_outdoor(sensor, weather, 0, 24 * HOUR)
    assert result.status is OutdoorStatus.STUCK


def test_a_sensor_that_last_changed_eleven_hours_ago_is_not_stuck() -> None:
    """Negative: the tail since the last change is 11 h — not stuck yet, even though the weather
    moved 3 K over it; nor is a tail of 12 h over which the weather moved less than 3 K."""
    weather = Series([(i * HOUR, 5.0 - max(0, i - 13) * 0.3) for i in range(25)])
    sensor = Series([(i * HOUR, 5.0 + 0.01 * i) for i in range(14)])  # last change at 13 h
    assert check_outdoor(sensor, weather, 0, 24 * HOUR).status is not OutdoorStatus.STUCK
    calm = Series([(i * HOUR, 5.0 - max(0, i - 12) * 0.2) for i in range(25)])  # 2.4 K
    still = Series([(i * HOUR, 5.0 + 0.01 * i) for i in range(13)])  # last change at 12 h
    assert check_outdoor(still, calm, 0, 24 * HOUR).status is not OutdoorStatus.STUCK


def test_an_unknown_stretch_does_not_end_the_stuck_tail() -> None:
    """A frozen sensor that drops out for a while and comes back with the same value is still
    the same value: the stretch without a value neither ends the tail nor counts toward its
    12 h."""
    weather = Series([(i * HOUR, 5.0 - i * 0.25) for i in range(25)])
    sensor = Series([(0, 3.0), (6 * HOUR, None), (8 * HOUR, 3.0)])
    assert check_outdoor(sensor, weather, 0, 24 * HOUR).status is OutdoorStatus.STUCK
    gap = Series([(0, 3.0), (4 * HOUR, None), (14 * HOUR, 3.0)])  # 14 h known in all
    assert check_outdoor(gap, weather, 0, 24 * HOUR).status is OutdoorStatus.STUCK
    short = Series([(0, 3.0), (2 * HOUR, None), (15 * HOUR, 3.0)])  # 11 h known
    assert check_outdoor(short, weather, 0, 24 * HOUR).status is not OutdoorStatus.STUCK


@pytest.mark.parametrize(
    ("sensor_step", "weather_step", "later_s"),
    [((0.0, 3.0), (0.5, 3.5), 0.012), ((10.0, 3.0), (10.5, 3.5), 0.003)],
    ids=["three_kelvin", "seven_kelvin"],
)
def test_a_sensor_and_weather_changing_at_one_moment_are_not_stuck(
    sensor_step: tuple[float, float], weather_step: tuple[float, float], later_s: float
) -> None:
    """F32 (J4, 2026-12-07): the sensor and the weather step together — the weather a few
    milliseconds after the sensor —, then both hold 15.6 h. The weather's old value, held those
    milliseconds at the tail's start, is no move of the weather: not stuck."""
    step = 10 * HOUR
    sensor = Series([(0, sensor_step[0]), (step, sensor_step[1])])
    weather = Series([(0, weather_step[0]), (step + later_s, weather_step[1])])
    result = check_outdoor(sensor, weather, 0, step + 15.6 * HOUR)
    assert result.status is OutdoorStatus.OK


def test_the_weather_moving_over_the_tail_is_still_stuck() -> None:
    """F32, negative: only a weather value held a moment at the tail's start is left out. The
    weather's first value held for hours, then 3 K away: stuck — that first value counts. A
    moment's value at the tail's start, then a real 3 K move later in the tail: stuck too. A
    tail cut by the window's start is no change of the sensor: the weather stepping 3 K half a
    minute into the window still counts."""
    sensor = Series([(0, 2.0)])
    held = Series([(0, 0.0), (5 * HOUR, 3.0)])
    assert check_outdoor(sensor, held, 0, 13 * HOUR).status is OutdoorStatus.STUCK
    stepped = Series([(0, 5.0), (2 * HOUR, 3.0)])
    weather = Series([(0, 5.5), (2 * HOUR + 0.01, 3.5), (8 * HOUR, 0.5)])
    assert check_outdoor(stepped, weather, 0, 16 * HOUR).status is OutdoorStatus.STUCK
    edge = Series([(0, 0.0), (HOUR + 30, 3.0)])
    assert check_outdoor(sensor, edge, HOUR, 14 * HOUR).status is OutdoorStatus.STUCK


def test_a_weather_value_held_a_minute_at_the_tails_start_counts() -> None:
    """F32 at its limit: a weather value held a full minute at the tail's start is the weather's,
    and counts toward its move; just under a minute, it does not."""
    sensor = Series([(0, 0.0), (HOUR, 3.0)])
    for held_s, status in ((60.0, OutdoorStatus.STUCK), (59.9, OutdoorStatus.OK)):
        weather = Series([(0, 0.5), (HOUR + held_s, 3.5)])
        assert check_outdoor(sensor, weather, 0, 14 * HOUR).status is status, held_s


def test_outdoor_unknown_without_overlap() -> None:
    sensor = hourly([5.0, None, None])
    weather = hourly([None, 5.0, 5.0])
    assert check_outdoor(sensor, weather, 0, 3 * HOUR).status is OutdoorStatus.UNKNOWN


@pytest.mark.parametrize(
    ("status", "difference", "sensor", "weather", "used"),
    [
        (OutdoorStatus.OK, 0.0, -5.0, 0.0, -5.0),
        (None, None, -5.0, None, -5.0),  # not judged yet
        (OutdoorStatus.STUCK, 0.0, -5.0, 0.0, None),  # never a frozen value
        (OutdoorStatus.STUCK, 0.0, 5.0, 0.0, None),
        # Deviating: the colder of the two — more heat, which the valves throttle; the warmer
        # could leave the house cold (a sensor in a cold-air pool, a weather entity elsewhere).
        (OutdoorStatus.DEVIATES, -7.0, -9.0, -2.0, -9.0),
        (OutdoorStatus.DEVIATES, 7.0, 4.0, -2.0, None),  # the weather entity's colder value then
        (OutdoorStatus.DEVIATES, 7.0, -9.0, -2.0, -9.0),  # colder now, whatever it was
        # Without a weather reading, what the check saw over the day tells which is colder: the
        # sensor that has been the colder one is used, the warmer one gives way to the held
        # value and the fallback — which ask for more heat, not less (R6, A3).
        (OutdoorStatus.DEVIATES, -7.0, -9.0, None, -9.0),
        (OutdoorStatus.DEVIATES, 7.0, 4.0, None, None),
        (OutdoorStatus.OK, 0.0, None, 0.0, None),
    ],
)
def test_what_the_curve_takes_from_the_outdoor_sensor(
    status: OutdoorStatus | None,
    difference: float | None,
    sensor: float | None,
    weather: float | None,
    used: float | None,
) -> None:
    """A3: a deviating sensor is used only while it reads colder than the weather entity. W40:
    the kept state is given beside the check — here the one the check itself sets, as control
    follows it (a stuck check carrying the sensor's own value, as the analysis gives it)."""
    check = None
    if status is not None:
        stuck = {"stuck_value": sensor, "stuck_since": 0.0} if status is OutdoorStatus.STUCK else {}
        check = OutdoorCheck(status, difference, 86400.0, **stuck)
    kept = follow_rejection(NOT_REJECTED, check, sensor, weather_fresh=weather is not None, now=NOW)
    assert curve_sensor(check, kept, sensor, weather) == used


# --- Mutation testing (2026-10-12): the long-run feature, shared signals, outdoor check limits ---

LONG_RUN_CASES = [
    (
        "control stands in for the CH setpoint",
        {"without": {Signal.CH_SETPOINT}, "control": ControlKind.WATER},
        FeatureStatus.AVAILABLE,
        (),
    ),
    (
        "the read-back stands in for the CH setpoint",
        {"without": {Signal.CH_SETPOINT}, "control": None, "read_back": True},
        FeatureStatus.AVAILABLE,
        (),
    ),
    (
        "neither: the CH setpoint named",
        {"without": {Signal.CH_SETPOINT}, "control": None},
        FeatureStatus.DEGRADED,
        ("ch_setpoint",),
    ),
    (
        "no flow, no modulation: degraded, both named",
        {"without": {Signal.FLOW, Signal.MODULATION}},
        FeatureStatus.DEGRADED,
        ("flow", "modulation"),
    ),
    ("no flame: inactive", {"without": {Signal.FLAME}}, FeatureStatus.INACTIVE, ("flame",)),
    ("no zone known: inactive", {"zone_data": False}, FeatureStatus.INACTIVE, ("zone_data",)),
]


@pytest.mark.parametrize(
    ("change", "status", "missing"),
    [case[1:] for case in LONG_RUN_CASES],
    ids=[case[0] for case in LONG_RUN_CASES],
)
def test_the_long_run_feature_names_what_it_lacks(
    change: dict[str, Any], status: FeatureStatus, missing: tuple[str, ...]
) -> None:
    """Negative (G11 E): a long burn without warming needs the flame and the rooms; without the
    flow, the modulation or a setpoint — the boiler's, or control's written one or read-back —
    it is degraded and names each."""
    change = dict(change)
    mapped = EVERYTHING - change.pop("without", set())
    result = features(mapped, True, True, **(FULL | change))[Feature.LONG_RUN]
    assert (result.status, result.missing) == (status, missing)


def test_a_shared_signal_is_named_beside_a_plainly_missing_one() -> None:
    """Negative (X5): a feature missing a dropped signal and another one names both — the other
    under its own code, the dropped one as ``entity_for_two_signals``."""
    result = features(
        EVERYTHING - {Signal.FLAME, Signal.RETURN},
        True,
        True,
        **FULL,
        shared={Signal.RETURN: Signal.FLOW},
    )
    assert result[Feature.CONDENSING] == FeatureState(
        FeatureStatus.INACTIVE,
        ("flame", ENTITY_FOR_TWO_SIGNALS),
        ((Signal.RETURN, Signal.FLOW),),
    )


OUTDOOR_LIMITS = [
    (
        "exactly two hours of overlap are enough",
        hourly([5.0, 5.0]),
        hourly([4.0, 4.0]),
        2,
        OutdoorCheck(OutdoorStatus.OK, 1.0, 2 * HOUR),
    ),
    (
        "an unknown sensor stretch does not end the overlap",
        hourly([None, 5.0, 5.0, 5.0]),
        hourly([4.0, 4.0, 4.0, 4.0]),
        4,
        OutdoorCheck(OutdoorStatus.OK, 1.0, 3 * HOUR),
    ),
    (
        "an unknown weather stretch does not end the overlap",
        Series([(0, 5.0)]),
        hourly([None, 4.0, 4.0, 4.0]),
        4,
        OutdoorCheck(OutdoorStatus.OK, 1.0, 3 * HOUR),
    ),
    (
        "too little overlap keeps the overlap seen",
        hourly([5.0]),
        hourly([4.0]),
        1,
        OutdoorCheck(OutdoorStatus.UNKNOWN, None, HOUR),
    ),
    (
        "exactly the deviation limit does not deviate",
        hourly([11.0, 11.0, 11.0]),
        hourly([5.0, 5.0, 5.0]),
        3,
        OutdoorCheck(OutdoorStatus.OK, 6.0, 3 * HOUR),
    ),
    (
        "deviating keeps its difference and overlap",
        hourly([15.0, 16.0, 17.0]),
        hourly([5.0, 6.0, 7.0]),
        3,
        OutdoorCheck(OutdoorStatus.DEVIATES, 10.0, 3 * HOUR),
    ),
    (
        "stuck keeps its difference and overlap",
        Series([(0, 3.0)]),
        hourly([float(v) for v in range(13)]),
        13,
        OutdoorCheck(OutdoorStatus.STUCK, -3.0, 13 * HOUR, stuck_value=3.0, stuck_since=0.0),
    ),
    (
        "stuck after exactly twelve hours",
        Series([(0, 2.0)]),
        hourly([0.0] * 6 + [4.0] * 6),
        12,
        OutdoorCheck(OutdoorStatus.STUCK, 0.0, 12 * HOUR, stuck_value=2.0, stuck_since=0.0),
    ),
    (
        "stuck while the weather moved exactly 3 K",
        Series([(0, 1.5)]),
        hourly([0.0] * 8 + [3.0] * 8),
        16,
        OutdoorCheck(OutdoorStatus.STUCK, 0.0, 16 * HOUR, stuck_value=1.5, stuck_since=0.0),
    ),
]


@pytest.mark.parametrize(
    ("sensor", "weather", "hours", "expected"),
    [case[1:] for case in OUTDOOR_LIMITS],
    ids=[case[0] for case in OUTDOOR_LIMITS],
)
def test_the_outdoor_check_at_its_limits(
    sensor: Series[float], weather: Series[float], hours: int, expected: OutdoorCheck
) -> None:
    """Negative: two hours of overlap are enough, a stretch without a value ends nothing;
    exactly 6 K off is not deviating; a tail of exactly 12 h with the weather moving exactly
    3 K is stuck (P-26) — and every result keeps its mean difference and overlap."""
    assert check_outdoor(sensor, weather, 0, hours * HOUR) == expected


def test_a_deviating_sensor_reading_the_same_as_the_weather_is_used() -> None:
    """A3: a deviating sensor gives way only where it reads warmer than the weather entity; the
    same reading is not the warmer one."""
    check = OutdoorCheck(OutdoorStatus.DEVIATES, 7.0, 86400.0)
    kept = follow_rejection(NOT_REJECTED, check, -2.0, weather_fresh=True, now=NOW)  # W40
    assert curve_sensor(check, kept, -2.0, -2.0) == -2.0


# --- W40: the tail's value and start, the kept rejection -----------------------------------------
# (``docs/en/development/plans/plan-w40-outdoor-day-mean.md``, W40-D2 (a), with (a1)): a sensor the
# plugin has found stuck or reading too warm stays out until there is evidence it is good.

DAY = 24 * HOUR


def stuck_check(value: float, since: float = 0.0) -> OutdoorCheck:
    return OutdoorCheck(OutdoorStatus.STUCK, 1.0, DAY, stuck_value=value, stuck_since=since)


def verdict(status: OutdoorStatus, difference: float | None = 0.0) -> OutdoorCheck:
    return OutdoorCheck(status, difference, DAY)


def follow(
    rejection: OutdoorRejection,
    check: OutdoorCheck | None,
    sensor: float | None,
    *,
    fresh: bool = True,
    now: float = NOW,
) -> OutdoorRejection:
    return follow_rejection(rejection, check, sensor, weather_fresh=fresh, now=now)


def test_a_stuck_check_gives_the_tails_value_and_start() -> None:
    """W40.2: the tail's value, and the time its tail began — the sensor's last change; the
    start of an unknown stretch inside the tail is not the tail's start."""
    sensor = Series([(0, 5.0), (8 * HOUR, 3.0)])  # changes until 8 h, then holds
    weather = Series([(i * HOUR, 5.0 - max(0, i - 8) * 0.25) for i in range(25)])
    result = check_outdoor(sensor, weather, 0, 24 * HOUR)
    assert result.status is OutdoorStatus.STUCK
    assert result.stuck_value == 3.0
    assert result.stuck_since == 8 * HOUR
    gap = Series([(0, 3.0), (6 * HOUR, None), (8 * HOUR, 3.0)])
    held = check_outdoor(gap, weather, 0, 24 * HOUR)
    assert (held.status, held.stuck_value, held.stuck_since) == (OutdoorStatus.STUCK, 3.0, 0.0)


def test_a_tail_cut_by_the_windows_start_begins_at_the_windows_start() -> None:
    """The sensor held its value before the window opened: the tail is known from the window's
    start only."""
    sensor = Series([(0, 3.0)])
    weather = hourly([float(v) for v in range(20)])
    result = check_outdoor(sensor, weather, 2 * HOUR, 16 * HOUR)
    assert result.status is OutdoorStatus.STUCK
    assert (result.stuck_value, result.stuck_since) == (3.0, 2 * HOUR)


@pytest.mark.parametrize(
    ("sensor", "weather", "hours"),
    [
        (hourly([5.0, 6.0, 7.0, 6.5, 6.0]), hourly([4.0, 5.5, 6.0, 6.0, 5.0]), 5),  # ok
        (hourly([15.0, 16.0, 17.0]), hourly([5.0, 6.0, 7.0]), 3),  # deviates
        (hourly([5.0]), hourly([4.0]), 1),  # unknown: too little overlap
        (hourly([float(v) for v in range(8)]), hourly([float(v) for v in range(8)]), 8),  # follows
    ],
    ids=["ok", "deviates", "unknown", "follows_weather"],
)
def test_only_a_stuck_check_carries_a_tail(sensor: Series, weather: Series, hours: int) -> None:
    result = check_outdoor(sensor, weather, 0, hours * HOUR)
    assert result.status is not OutdoorStatus.STUCK
    assert result.stuck_value is None
    assert result.stuck_since is None


def test_the_stuck_band_is_the_histories_one_constant() -> None:
    """The rejection ends where the history keeps a change: 0.1 K, the temperature band — read
    from it, not copied."""
    from custom_components.vtherm_smart_boiler.core.signals import (
        HISTORY_BAND,
        SIGNAL_SPECS,
        history_band,
    )

    assert STUCK_CLEARS_K == HISTORY_BAND[SIGNAL_SPECS[Signal.OUTDOOR].kind] == 0.1
    assert history_band(Signal.OUTDOOR) == STUCK_CLEARS_K


def test_a_new_rejection_is_not_kept_and_the_two_kinds_read_apart() -> None:
    assert not NOT_REJECTED.kept
    assert not NOT_REJECTED.stuck
    assert not NOT_REJECTED.warm
    stuck = OutdoorRejection(stuck_value=3.0, stuck_since=1.0)
    warm = OutdoorRejection(warm_since=2.0)
    both = OutdoorRejection(stuck_value=3.0, stuck_since=1.0, warm_since=2.0)
    assert (stuck.stuck, stuck.warm, stuck.kept) == (True, False, True)
    assert (warm.stuck, warm.warm, warm.kept) == (False, True, True)
    assert (both.stuck, both.warm, both.kept) == (True, True, True)


# The stuck kind -------------------------------------------------------------------------------


def test_a_stuck_verdict_sets_the_stuck_kind_with_its_value_and_start() -> None:
    kept = follow(NOT_REJECTED, stuck_check(25.0, since=10.0), 25.0, now=NOW)
    assert kept.stuck
    assert not kept.warm
    assert (kept.stuck_value, kept.stuck_since) == (25.0, 10.0)
    assert kept.warm_since is None
    for fresh in (True, False):  # whether the weather reads or not
        again = follow(NOT_REJECTED, stuck_check(25.0, since=10.0), 25.0, fresh=fresh)
        assert again.stuck


def test_a_stuck_sensor_without_a_reading_of_its_own_is_kept_out() -> None:
    """Fact 3: the finding is made while the sensor has no reading — nothing contradicts it."""
    kept = follow(NOT_REJECTED, stuck_check(25.0), None)
    assert kept.stuck
    assert (kept.stuck_value, kept.stuck_since) == (25.0, 0.0)


@pytest.mark.parametrize(
    "later",
    [
        None,  # no analysis (a restart, a failing one)
        verdict(OutdoorStatus.UNKNOWN, None),  # the weather lost: under 2 h of overlap
        verdict(OutdoorStatus.OK, 0.3),  # the weather frozen or steady: no 3 K move left
        verdict(OutdoorStatus.FOLLOWS_WEATHER),
        verdict(OutdoorStatus.DEVIATES, -7.0),
        stuck_check(25.0),
    ],
    ids=["no_check", "unknown", "ok", "follows_weather", "deviates_cold", "stuck_again"],
)
@pytest.mark.parametrize("fresh", [True, False], ids=["weather_fresh", "weather_lost"])
def test_the_stuck_kind_survives_every_later_verdict_while_the_value_holds(
    later: OutdoorCheck | None, fresh: bool
) -> None:
    """The lapse (fact 10): whatever the check says later, the sensor reading its stuck value is
    still the stuck sensor — also at a reading 0.09 K from it."""
    kept = follow(NOT_REJECTED, stuck_check(25.0, since=7.0), 25.0)
    for reading in (25.0, 25.09, 24.91, None, 25.0):
        kept = follow(kept, later, reading, fresh=fresh)
        assert kept.stuck, (later, reading)
        assert (kept.stuck_value, kept.stuck_since) == (25.0, 7.0)


@pytest.mark.parametrize(("reading", "ends"), [(25.09, False), (25.1, True), (24.9, True)])
def test_the_stuck_kind_ends_at_a_reading_a_tenth_of_a_kelvin_away(
    reading: float, ends: bool
) -> None:
    """0.09 K from the stuck value keeps it; 0.1 K, either way, ends it at that very step —
    exactly what the history keeps as a change, so the check and the rejection agree."""
    kept = follow(NOT_REJECTED, stuck_check(25.0), 25.0)
    after = follow(kept, verdict(OutdoorStatus.OK), reading)
    assert after.stuck is not ends
    assert after.kept is not ends


def test_the_stuck_kind_ends_at_a_real_change_even_without_any_new_check() -> None:
    kept = follow(NOT_REJECTED, stuck_check(25.0), 25.0)
    assert not follow(kept, None, 3.0).kept
    assert not follow(kept, verdict(OutdoorStatus.UNKNOWN, None), 3.0, fresh=False).kept


def test_a_wobble_under_the_band_never_ends_the_stuck_kind() -> None:
    """A sensor reporting 25.0, 25.05, 24.96 … for hours, the check finding it stuck at each run
    or lapsing into unknown or ok in between: kept throughout, its value and start unchanged."""
    kept = follow(NOT_REJECTED, stuck_check(25.0, since=3.0), 25.0)
    readings = [25.0, 25.05, 24.96, 25.04, 24.95, 25.0, 25.05, 24.951]
    verdicts = [
        stuck_check(25.0, since=3.0),
        None,
        verdict(OutdoorStatus.OK),
        verdict(OutdoorStatus.UNKNOWN, None),
    ]
    for step in range(400):
        kept = follow(
            kept, verdicts[step % 4], readings[step % len(readings)], fresh=bool(step % 3)
        )
        assert kept.stuck, step
        assert (kept.stuck_value, kept.stuck_since) == (25.0, 3.0)


def test_a_stuck_verdict_older_than_the_sensors_move_does_not_set_it() -> None:
    """The analysis saw the sensor stuck at 25.0, but it has moved since: a reading 0.1 K or more
    from the tail's value is not that tail. 0.09 K away still is."""
    assert not follow(NOT_REJECTED, stuck_check(25.0), 25.2).kept
    assert not follow(NOT_REJECTED, stuck_check(25.0), 24.9).kept
    assert not follow(NOT_REJECTED, stuck_check(25.0), 3.0).kept
    assert follow(NOT_REJECTED, stuck_check(25.0), 25.09).stuck


def test_the_stuck_value_again_after_a_gap_without_a_reading_is_kept() -> None:
    kept = follow(NOT_REJECTED, stuck_check(25.0), 25.0)
    for _ in range(50):  # the sensor unavailable for a long time
        kept = follow(kept, None, None, fresh=False)
        assert kept.stuck
    assert follow(kept, verdict(OutdoorStatus.OK), 25.0).stuck


# The warm kind --------------------------------------------------------------------------------


def test_a_warm_deviation_sets_the_warm_kind_a_cold_one_does_not() -> None:
    warm = follow(NOT_REJECTED, verdict(OutdoorStatus.DEVIATES, 7.0), 12.0, now=NOW)
    assert warm.warm
    assert not warm.stuck
    assert warm.warm_since == NOW
    assert (warm.stuck_value, warm.stuck_since) == (None, None)
    assert not follow(NOT_REJECTED, verdict(OutdoorStatus.DEVIATES, -7.0), -9.0).kept
    assert not follow(NOT_REJECTED, verdict(OutdoorStatus.DEVIATES, -7.0), -9.0, fresh=False).kept
    # Also with the weather fresh: it is set, and decides later, where the weather is lost.
    assert follow(NOT_REJECTED, verdict(OutdoorStatus.DEVIATES, 7.0), 12.0, fresh=True).warm


def test_six_kelvin_exactly_is_not_deviating_so_it_sets_nothing() -> None:
    """P-26's limit, strictly above: 6.0 K off is OK, 6.1 K off sets the warm kind."""
    weather = hourly([5.0, 5.0, 5.0])
    for sensor_value, warm in ((11.0, False), (11.1, True)):
        check = check_outdoor(hourly([sensor_value] * 3), weather, 0, 3 * HOUR)
        assert follow(NOT_REJECTED, check, sensor_value).warm is warm, sensor_value


@pytest.mark.parametrize(
    "later",
    [
        None,
        verdict(OutdoorStatus.UNKNOWN, None),
        verdict(OutdoorStatus.OK, 0.0),
        verdict(OutdoorStatus.FOLLOWS_WEATHER),
        verdict(OutdoorStatus.DEVIATES, -7.0),
    ],
    ids=["no_check", "unknown", "ok", "follows_weather", "deviates_cold"],
)
def test_the_warm_kind_is_kept_where_the_weather_is_not_fresh(later: OutdoorCheck | None) -> None:
    """The lapse: the check turns OK or unknown with the weather lost or frozen past its limit —
    nothing has shown the sensor good."""
    kept = follow(NOT_REJECTED, verdict(OutdoorStatus.DEVIATES, 7.0), 12.0, now=100.0)
    for step in range(30):
        kept = follow(kept, later, 12.0, fresh=False, now=100.0 + step)
        assert kept.warm
        assert kept.warm_since == 100.0


@pytest.mark.parametrize(
    "later",
    [
        verdict(OutdoorStatus.OK, 0.0),
        verdict(OutdoorStatus.FOLLOWS_WEATHER),
        verdict(OutdoorStatus.DEVIATES, -7.0),
    ],
    ids=["ok", "follows_weather", "deviates_cold"],
)
def test_the_warm_kind_ends_on_a_check_judged_with_the_weather_fresh(
    later: OutdoorCheck,
) -> None:
    kept = follow(NOT_REJECTED, verdict(OutdoorStatus.DEVIATES, 7.0), 12.0)
    assert follow(kept, later, 12.0, fresh=True).kept is False


@pytest.mark.parametrize("later", [None, verdict(OutdoorStatus.UNKNOWN, None)], ids=["none", "unk"])
def test_no_verdict_and_unknown_never_end_the_warm_kind_even_with_the_weather_fresh(
    later: OutdoorCheck | None,
) -> None:
    kept = follow(NOT_REJECTED, verdict(OutdoorStatus.DEVIATES, 7.0), 12.0)
    assert follow(kept, later, 12.0, fresh=True).warm


def test_a_deviating_warm_verdict_keeps_the_warm_kind_with_the_weather_fresh() -> None:
    kept = follow(NOT_REJECTED, verdict(OutdoorStatus.DEVIATES, 7.0), 12.0, now=5.0)
    again = follow(kept, verdict(OutdoorStatus.DEVIATES, 8.0), 12.0, fresh=True, now=9.0)
    assert again.warm
    assert again.warm_since == 5.0  # since the first finding


def test_the_two_kinds_are_independent() -> None:
    """Both may be kept; the sensor's move ends the stuck kind and leaves the warm one."""
    both = follow(NOT_REJECTED, stuck_check(25.0), 25.0, now=1.0)
    both = follow(both, verdict(OutdoorStatus.DEVIATES, 7.0), 25.0, now=2.0)
    assert both.stuck
    assert both.warm
    moved = follow(both, verdict(OutdoorStatus.UNKNOWN, None), 24.0, fresh=False, now=3.0)
    assert not moved.stuck
    assert moved.warm
    assert (moved.stuck_value, moved.stuck_since) == (None, None)
    cleared = follow(both, verdict(OutdoorStatus.OK, 0.0), 25.0, fresh=True, now=3.0)
    assert cleared.stuck
    assert not cleared.warm


def test_no_check_and_no_state_is_not_kept_as_today() -> None:
    assert follow(NOT_REJECTED, None, 12.0) == NOT_REJECTED
    assert follow(NOT_REJECTED, None, None, fresh=False) == NOT_REJECTED
    assert follow(NOT_REJECTED, verdict(OutdoorStatus.UNKNOWN, None), 12.0) == NOT_REJECTED
    assert follow(NOT_REJECTED, verdict(OutdoorStatus.OK), 12.0) == NOT_REJECTED
    assert follow(NOT_REJECTED, verdict(OutdoorStatus.FOLLOWS_WEATHER), 12.0) == NOT_REJECTED


# What the curve takes -------------------------------------------------------------------------


@pytest.mark.parametrize("weather", [None, -5.0, 30.0])
@pytest.mark.parametrize("sensor", [25.0, 10.0, -20.0, None])
@pytest.mark.parametrize(
    "check",
    [None, verdict(OutdoorStatus.OK), verdict(OutdoorStatus.UNKNOWN, None), stuck_check(25.0)],
    ids=["no_check", "ok", "unknown", "stuck"],
)
def test_a_kept_stuck_sensor_is_never_the_curves(
    check: OutdoorCheck | None, sensor: float | None, weather: float | None
) -> None:
    """Whatever the check says now and whether the weather reads, with the stuck kind kept the
    sensor goes nowhere near the curve."""
    stuck = OutdoorRejection(stuck_value=25.0, stuck_since=0.0)
    assert curve_sensor(check, stuck, sensor, weather) is None
    both = OutdoorRejection(stuck_value=25.0, stuck_since=0.0, warm_since=1.0)
    assert curve_sensor(check, both, sensor, weather) is None


@pytest.mark.parametrize(
    ("sensor", "weather", "used"),
    [
        (-9.0, -2.0, -9.0),  # colder than the weather now: used, as today (decision 12)
        (-2.0, -2.0, -2.0),  # the same: not the warmer one
        (4.0, -2.0, None),  # warmer now: the weather
        # No weather reading: the pure function still never gives the warm kind the curve. W40's
        # critique puts the colder-of-the-stand-in-and-the-sensor rule beside it, in control,
        # where the stand-in is (tests/integration/test_outdoor_rejection_rules.py).
        (-9.0, None, None),
        (None, -2.0, None),
    ],
)
@pytest.mark.parametrize("check", [None, verdict(OutdoorStatus.OK)], ids=["no_check", "ok"])
def test_the_warm_kind_kept_uses_the_sensor_only_where_it_is_not_above_the_weather(
    check: OutdoorCheck | None, sensor: float | None, weather: float | None, used: float | None
) -> None:
    warm = OutdoorRejection(warm_since=0.0)
    assert curve_sensor(check, warm, sensor, weather) == used


def test_with_nothing_kept_and_no_deviation_the_sensor_is_the_curves() -> None:
    for check in (None, verdict(OutdoorStatus.OK), verdict(OutdoorStatus.UNKNOWN, None)):
        assert curve_sensor(check, NOT_REJECTED, 7.0, -3.0) == 7.0
        assert curve_sensor(check, NOT_REJECTED, 7.0, None) == 7.0
        assert curve_sensor(check, NOT_REJECTED, None, -3.0) is None


# Stored ----------------------------------------------------------------------------------------

STORED_CASES = [
    NOT_REJECTED,
    OutdoorRejection(stuck_value=25.0, stuck_since=500.0),
    OutdoorRejection(warm_since=600.0),
    OutdoorRejection(stuck_value=-3.5, stuck_since=500.0, warm_since=600.0),
]


@pytest.mark.parametrize("rejection", STORED_CASES, ids=["none", "stuck", "warm", "both"])
def test_a_rejection_survives_its_stored_form(rejection: OutdoorRejection) -> None:
    stored = rejection_to_stored(rejection)
    assert rejection_from_stored(stored, 1000.0) == rejection


def test_only_what_is_set_is_stored() -> None:
    assert rejection_to_stored(NOT_REJECTED) == {}
    assert rejection_to_stored(OutdoorRejection(stuck_value=25.0, stuck_since=5.0)) == {
        "stuck_value": 25.0,
        "stuck_since": 5.0,
    }
    assert rejection_to_stored(OutdoorRejection(warm_since=6.0)) == {"warm_since": 6.0}
    assert set(rejection_to_stored(STORED_CASES[3])) == {"stuck_value", "stuck_since", "warm_since"}


def test_a_time_later_than_now_counts_from_now() -> None:
    """PB-28, the wall clock set back: both times clamp to now, the kinds are kept."""
    later = OutdoorRejection(stuck_value=25.0, stuck_since=5000.0, warm_since=7000.0)
    read = rejection_from_stored(rejection_to_stored(later), 1000.0)
    assert read == OutdoorRejection(stuck_value=25.0, stuck_since=1000.0, warm_since=1000.0)
    assert read.stuck
    assert read.warm
    just = rejection_from_stored({"stuck_value": 25.0, "stuck_since": 1000.0}, 1000.0)
    assert just.stuck_since == 1000.0


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "stuck",
        "",
        5,
        True,
        [1.0, 2.0],
        [("stuck_value", 25.0), ("stuck_since", 1.0)],  # pairs, not a mapping
        {"stuck_value": "25", "stuck_since": 1.0},
        {"stuck_value": True, "stuck_since": 1.0},  # a truth value is no number
        {"stuck_value": [25.0], "stuck_since": 1.0},
        {"stuck_value": None, "stuck_since": 1.0},
        {"stuck_value": float("nan"), "stuck_since": 1.0},
        {"stuck_value": float("inf"), "stuck_since": 1.0},
        {"stuck_value": float("-inf"), "stuck_since": 1.0},
        # W40, the critique: a value without its time is kept, counted from now (below); the
        # time without its value is no evidence of anything.
        {"stuck_since": 1.0},
        {"stuck_since": 1.0, "warm_since": 2.0},
        {"kind": "stuck"},  # an unknown key alone
        {"warm": True},
    ],
    ids=str,
)
def test_an_unreadable_stored_rejection_raises(raw: object) -> None:
    """The caller logs and goes on with ``NOT_REJECTED``: the first analysis judges again."""
    with pytest.raises(ValueError, match=r"."):
        rejection_from_stored(raw, 1000.0)


@pytest.mark.parametrize(
    "time",
    ["missing", "yesterday", "", float("nan"), float("inf"), float("-inf"), None, [1.0]],
    ids=str,
)
def test_a_stuck_value_whose_time_cannot_be_read_is_kept_from_now(time: object) -> None:
    """W40, the third rule added after the code's critique: a broken time is no evidence that the
    sensor is good — the stuck value is kept, counted from now, never dropped. The warm kind's
    own time is read as it was."""
    raw: dict[str, object] = {"stuck_value": 25.0}
    if time != "missing":
        raw["stuck_since"] = time
    read = rejection_from_stored(raw, 1000.0)
    assert read == OutdoorRejection(stuck_value=25.0, stuck_since=1000.0)
    assert read.stuck
    both = rejection_from_stored({**raw, "warm_since": 600.0}, 1000.0)
    assert both == OutdoorRejection(stuck_value=25.0, stuck_since=1000.0, warm_since=600.0)


@pytest.mark.parametrize("time", ["now", True, None, float("nan"), float("inf"), [1.0]], ids=str)
def test_a_warm_time_that_cannot_be_read_keeps_the_warm_kind_from_now(time: object) -> None:
    """W40, after the code's critique: the warm kind is stored only while it is kept, so a
    ``warm_since`` that is there but cannot be read keeps it, counted from now — the next check
    with the weather ends it where the sensor is good."""
    read = rejection_from_stored({"warm_since": time}, 1000.0)
    assert read == OutdoorRejection(warm_since=1000.0)
    assert read.warm
    assert not read.stuck


@pytest.mark.parametrize("value", ["25", None, float("nan"), float("inf"), float("-inf"), [25.0]])
@pytest.mark.parametrize("time", [1.0, "missing", float("nan")], ids=str)
def test_a_stuck_value_that_cannot_be_read_is_dropped_whatever_its_time(
    value: object, time: object
) -> None:
    """The stuck value itself is the evidence: where it is a string, NaN, infinite or none, the
    caller drops the record and the first analysis judges again — also where its time is bad."""
    raw: dict[str, object] = {"stuck_value": value}
    if time != "missing":
        raw["stuck_since"] = time
    with pytest.raises(ValueError, match=r"."):
        rejection_from_stored(raw, 1000.0)


def test_the_stored_form_of_a_kept_rejection_is_plain_numbers() -> None:
    for value in rejection_to_stored(STORED_CASES[3]).values():
        assert isinstance(value, float)
        assert not isinstance(value, bool)


# The property ----------------------------------------------------------------------------------


def _old_colder_wins(
    check: OutdoorCheck | None, sensor: float | None, weather: float | None
) -> float | None:
    """The curve's rule before W40 for a check that is not stuck: ok and the rest use the sensor;
    a deviating one only where it is not above the weather entity."""
    if sensor is None or check is None:
        return sensor
    if check.status is OutdoorStatus.DEVIATES:
        if weather is not None:
            return sensor if sensor <= weather else None
        colder = check.mean_difference is not None and check.mean_difference < 0.0
        return sensor if colder else None
    return sensor


def _random_check(rng: Any, stuck_at: float) -> OutdoorCheck | None:
    pick = rng.choice(
        ["none", "unknown", "ok", "follows", "warm", "cold", "stuck", "stuck_old", "stuck_other"]
    )
    if pick == "none":
        return None
    if pick == "unknown":
        return verdict(OutdoorStatus.UNKNOWN, None)
    if pick == "ok":
        return verdict(OutdoorStatus.OK, rng.uniform(-5, 5))
    if pick == "follows":
        return verdict(OutdoorStatus.FOLLOWS_WEATHER)
    if pick == "warm":
        return verdict(OutdoorStatus.DEVIATES, rng.uniform(6.1, 15))
    if pick == "cold":
        return verdict(OutdoorStatus.DEVIATES, -rng.uniform(6.1, 15))
    value = stuck_at if pick == "stuck" else stuck_at + rng.choice([-3.0, -0.1, 0.1, 3.0])
    return stuck_check(value, since=rng.uniform(0, 1000))


def test_property_a_kept_sensor_never_reaches_the_curve_and_the_old_rule_is_kept() -> None:
    """The item's aim, over generated sequences (fixed seeds): while the stuck kind is kept the
    curve never takes the sensor, whatever the weather and the check do; with the weather fresh
    and no stuck kind the sensor is taken by today's colder-wins rule — or, where the warm kind
    is kept, only while it is not above the weather. A sensor that is not kept and not
    deviating is taken as it is."""
    import random

    for seed in range(40):
        rng = random.Random(seed)
        stuck_at = rng.uniform(-10, 30)
        kept = NOT_REJECTED
        moved = False  # the sensor has left its stuck value for good
        for step in range(300):
            check = _random_check(rng, stuck_at)
            if not moved and rng.random() < 0.01:
                moved = True
            if moved:
                sensor: float | None = stuck_at + rng.choice([-4.0, 4.0, 0.2, -0.3])
            else:
                sensor = rng.choice([stuck_at, stuck_at, stuck_at + 0.04, stuck_at - 0.05, None])
            fresh = rng.random() < 0.5
            weather = rng.uniform(-15, 25) if fresh else None  # control reads it only while fresh
            kept = follow(kept, check, sensor, fresh=fresh, now=1000.0 + step)
            used = curve_sensor(check, kept, sensor, weather)
            tag = (seed, step, check, sensor, weather, kept)
            if kept.stuck:
                assert used is None, tag
                continue
            if used is not None:
                assert used == sensor, tag
            if kept.warm and weather is None:
                assert used is None, tag  # the warm kind decides where the weather is lost
            if weather is not None and sensor is not None:
                warm_check = check is not None and check.status is OutdoorStatus.DEVIATES
                if kept.warm or warm_check:
                    assert used == (sensor if sensor <= weather else None), tag
                else:
                    assert used == _old_colder_wins(check, sensor, weather), tag
            if not kept.kept and (check is None or check.status is not OutdoorStatus.DEVIATES):
                assert used == sensor, tag


def test_property_the_stuck_value_never_comes_back_while_the_sensor_holds_it() -> None:
    """Over a day of five-minute steps with the weather lost for most of it and the analysis
    unknown, ok, or gone in turn: the stuck sensor is never the curve's."""
    import random

    for seed in range(20):
        rng = random.Random(1000 + seed)
        kept = follow(NOT_REJECTED, stuck_check(25.0), 25.0)
        for step in range(288):
            check = rng.choice(
                [None, verdict(OutdoorStatus.UNKNOWN, None), verdict(OutdoorStatus.OK, 0.0)]
            )
            reading = rng.choice([25.0, 25.05, 24.96, None])
            fresh = rng.random() < 0.2
            weather = -2.0 if fresh else None
            kept = follow(kept, check, reading, fresh=fresh, now=2000.0 + step * 300)
            assert kept.stuck, (seed, step)
            assert curve_sensor(check, kept, reading, weather) is None
