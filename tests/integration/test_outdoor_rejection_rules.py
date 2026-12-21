"""W40 after the code's critique (``docs/en/development/plans/plan-w40-outdoor-day-mean.md``,
W40-D2, "Added after the code's critique (2026-12-21)"): the three rules the first build left open,
and the cases the critique found, at control's level, in Home Assistant.

- **The colder one wins over the stand-in.** A sensor kept as reading warm errs warm, so with no
  weather reading the curve takes the colder of the stand-in (the held value, or the day's mean)
  and that sensor's fresh reading. The stand-in is kept apart — never lowered by the sensor, so a
  sensor reading warmer again puts the curve back on exactly it, also across a restart; the source
  stays the stand-in's, so the cut-off keeps to ``no_live_reading`` and the repair issue stays;
  the cold-day value stays whatever the sensor reads; the stuck kind is never used.
- **A gateway's 0 is no evidence**: exactly 0.0 on a gateway path neither ends the stuck kind nor
  counts as a move away from the stuck value; the next other value does.
- **The alarm says why and since when**: its attributes ``reason`` (``stuck`` before ``warm``) and
  ``since``; a stored stuck value whose time cannot be read is kept, counted from now.
- Each verdict is taken once; a renamed entity keeps the finding; a real analysis' verdict; the
  repair issue's ``reason`` in Home Assistant's language; a finding made while the control store
  fails is stored once it works.

What is asserted is what is written to the boiler (the setpoint), the Control state's
``outdoor_source`` and ``curve_outdoor``, the cut-off's status, the alarm and its attributes, the
repair issue and the store. Values are examples, no installation's.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.vtherm_smart_boiler.core.curve import curve_of
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signal_check import OutdoorStatus
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import WEATHER_ENTITY, analyse_now
from .test_alarms import register
from .test_control import (  # the rig fixture comes with them
    START,
    Rig,
    _refresh_with,
    add_current_entry,
    control_key,
    options,
    outdoor_lost_issue,
    rig,  # noqa: F401
    set_up,
    stored_control,
)
from .test_control_debt import control_writes_failing
from .test_control_mixing import MIXED, TARGET, devices, mixing_options
from .test_outdoor_cutoff_control import analysed, control_state, set_weather
from .test_outdoor_cutoff_control import status as cutoff_status
from .test_outdoor_rejection_control import (
    ALARM,
    HOUR_S,
    OLDER_C,
    STUCK_C,
    WEATHER_C,
    alarm,
    curve_at,
    curve_outdoor,
    deviating,
    kept,
    left_out_rig,
    never_at,
    restarted,
    sensor_entity,
    source,
    stored_rejection,
    stuck,
    verdict,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

TRANSLATIONS = (
    Path(__file__).resolve().parents[2] / "custom_components/vtherm_smart_boiler/translations"
)
NOW_S = START.timestamp()


def alarm_attributes(rig: Rig) -> dict[str, Any]:
    return dict(rig.state("binary_sensor", ALARM).attributes)


def moment(value: Any) -> float:
    """A time as the alarm's attribute gives it: an ISO string, a datetime or a number."""
    if isinstance(value, datetime):
        return value.timestamp()
    if isinstance(value, str):
        return datetime.fromisoformat(value).timestamp()
    return float(value)


def last_setpoint(rig: Rig) -> float:
    return rig.gateway.setpoints()[-1]


async def warm_kept_and_lost(rig: Rig, monkeypatch: pytest.MonkeyPatch, **extra: Any) -> Any:
    """The sensor kept as reading warm (2 °C against the weather's −5 °C), the weather entity
    carrying the curve a little while, then lost for 400 s: the stand-in is the held −5 °C. No
    ramp: what is checked is the outdoor value the curve takes, so each setpoint is the curve's
    at the next decision rather than a step of the ramp towards it."""
    extra.setdefault("ramp_k_per_min", "")  # stored empty: no ramp (None keeps the default)
    entry = await left_out_rig(rig, monkeypatch, deviating(7.0), outdoor=2.0, **extra)
    await rig.advance(120)
    assert source(rig) == "weather"
    set_weather(rig, None)
    await rig.advance(400)
    assert source(rig) == "held"
    assert curve_outdoor(rig) == WEATHER_C
    return entry


async def into_the_days_mean(rig: Rig) -> float:
    """Two hours on (the weather still lost): the stand-in is the weather's day, about −7 °C."""
    await rig.advance(2 * HOUR_S + 200, step=60.0)
    assert source(rig) == "average_24h"
    mean = curve_outdoor(rig)
    assert mean is not None
    assert OLDER_C - 0.01 <= mean <= OLDER_C + 0.1
    return mean


# --- 1. the colder one wins over the stand-in ---------------------------------------------------


async def test_a_warm_kept_sensor_colder_than_the_held_value_carries_the_curve(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Within the hour the stand-in is the held −5 °C. The sensor, kept as reading warm, reads
    −9 °C, then −11 °C: the curve is at the sensor's value and the setpoint the curve there —
    colder asks for more heat, which the valves throttle. The source stays ``held``, the alarm
    and the cut-off's ``below`` (no hold) as they were. Reading −6 °C, still below the stand-in:
    still the sensor's. Reading 2 °C, above it: exactly the stand-in — −5 °C, not the lowest
    value seen — again: no ratchet."""
    await warm_kept_and_lost(rig, monkeypatch)
    before = last_setpoint(rig)
    assert before == curve_at(WEATHER_C)
    for value in (-9.0, -11.0):
        rig.outdoor = value
        await rig.advance(310)
        assert source(rig) == "held", value
        assert curve_outdoor(rig) == value
        assert last_setpoint(rig) == curve_at(value)
        assert alarm(rig) == "on"
        assert cutoff_status(rig) != "holding"
    rig.outdoor = -6.0
    await rig.advance(310)
    assert source(rig) == "held"
    used = curve_outdoor(rig)
    assert used is not None
    assert used <= -6.0
    assert last_setpoint(rig) == curve_at(used)
    rig.outdoor = 2.0
    await rig.advance(310)
    assert source(rig) == "held"
    assert curve_outdoor(rig) == WEATHER_C  # exactly the stand-in again
    assert last_setpoint(rig) == before
    assert alarm(rig) == "on"
    assert kept(rig) is not None
    never_at(rig, 2.0)


async def test_after_the_hour_the_colder_sensor_beats_the_days_mean_and_the_mean_is_kept_apart(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The weather lost past the hour: the stand-in is the weather's day (about −7 °C). The sensor
    kept as reading warm reads −12 °C: the curve takes it, the source stays ``average_24h``, the
    repair issue stays (its left-out text), the cut-off keeps to ``no_live_reading``. The sensor
    back above the mean — also at 25 °C, past the cut-off's threshold, and at exactly 20 °C, the
    threshold itself — the curve is exactly the mean again, the water as before, the cut-off
    never holding; the sensor colder again, the curve follows it; warmer, the mean again."""
    await warm_kept_and_lost(rig, monkeypatch)
    mean = await into_the_days_mean(rig)
    before = last_setpoint(rig)
    assert before == pytest.approx(curve_at(mean), abs=0.2)
    assert cutoff_status(rig) == "no_live_reading"
    for value in (-12.0, 25.0, -20.0, 20.0, 2.0):
        rig.outdoor = value
        await rig.advance(310)
        assert source(rig) == "average_24h", value
        if value < mean:
            assert curve_outdoor(rig) == value
            assert last_setpoint(rig) == curve_at(value)
        else:
            assert curve_outdoor(rig) == mean, value  # exactly the mean, not the lowest seen
            assert last_setpoint(rig) == before, value
        assert cutoff_status(rig) == "no_live_reading", value
        assert alarm(rig) == "on", value
        issue = outdoor_lost_issue(rig)
        assert issue is not None, value
        assert issue.translation_key == "outdoor_lost_average_24h_left_out", value


async def test_a_reload_while_the_colder_sensor_is_used_keeps_the_stand_in_not_the_lower_value(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A restart in the middle: the sensor reads −9 °C and carries the curve under the held
    −5 °C. After the reload it still does; the sensor then reading warmer, the curve is on −5 °C,
    the stand-in — what was stored is the stand-in, not the lower value."""
    entry = await warm_kept_and_lost(rig, monkeypatch)
    rig.outdoor = -9.0
    await rig.advance(310)
    assert curve_outdoor(rig) == -9.0
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(120)
    assert kept(rig) is not None
    assert source(rig) == "held"
    assert curve_outdoor(rig) == -9.0
    rig.outdoor = 2.0
    await rig.advance(310)
    assert source(rig) == "held"
    assert curve_outdoor(rig) == WEATHER_C
    assert last_setpoint(rig) == curve_at(WEATHER_C)
    never_at(rig, 2.0)


@pytest.mark.parametrize(
    ("state", "unit"),
    [
        ("unavailable", "°C"),
        ("unknown", "°C"),
        ("nan", "°C"),
        ("inf", "°C"),
        ("abc", "°C"),
        ("61.0", "°C"),  # past the plausible range
        ("-61.0", "°C"),
        ("-9.0", "%"),  # a unit that is no temperature
    ],
    ids=str,
)
async def test_a_colder_sensor_that_is_lost_or_wrong_gives_the_curve_back_to_the_stand_in(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, state: str, unit: str
) -> None:
    """The sensor reads −9 °C and carries the curve under the held −5 °C; then it is unavailable,
    unknown, text, NaN, infinite, out of range or in a unit that is no temperature: no reading —
    the curve is exactly the stand-in, nothing is written that the stand-in would not give, and
    nothing is handed back."""
    await warm_kept_and_lost(rig, monkeypatch)
    rig.outdoor = -9.0
    await rig.advance(310)
    assert curve_outdoor(rig) == -9.0
    rig.outdoor_reported = False
    await _refresh_with(rig, Signal.OUTDOOR, state, unit)
    await rig.advance(310)
    assert source(rig) == "held"
    assert curve_outdoor(rig) == WEATHER_C
    assert last_setpoint(rig) == curve_at(WEATHER_C)
    assert ("setpoint", 0.0) not in rig.gateway.calls
    assert kept(rig) is not None
    assert alarm(rig) == "on"


async def test_the_cold_day_value_stays_whatever_a_warm_kept_sensor_reads(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Too little of the weather recorded for a mean: the cold-day value (the fallback water, the
    curve at its design point) stands in. The sensor kept as reading warm then reads −12 °C — or
    25 °C —: the setpoint is the cold day's, unchanged, the source ``cold_day``, no curve value."""
    entry = await left_out_rig(rig, monkeypatch, deviating(7.0), outdoor=2.0, older=None)
    history = entry.runtime_data.history
    history.signals[Signal.OUTDOOR].prepend(Series([(NOW_S - 20 * HOUR_S, 2.0)]))
    history.weather = Series()
    await rig.advance(120)
    set_weather(rig, None)
    await rig.advance(3 * HOUR_S, step=60.0)
    assert source(rig) == "cold_day"
    assert control_state(rig).state == "fallback"
    cold = last_setpoint(rig)
    for value in (-12.0, 25.0, -30.0):
        rig.outdoor = value
        await rig.advance(310)
        assert source(rig) == "cold_day", value
        assert curve_outdoor(rig) is None, value
        assert control_state(rig).state == "fallback", value
        assert last_setpoint(rig) == cold, value
        assert alarm(rig) == "on", value
    issue = outdoor_lost_issue(rig)
    assert issue is not None
    assert issue.translation_key == "outdoor_lost_cold_day_left_out"


async def test_a_mixed_circuit_on_its_own_curve_follows_the_same_value(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A mixed circuit reads the same effective outdoor value: the weather lost for two hours,
    the day's mean the stand-in, the sensor kept as reading warm reading −18 °C: its target (the
    controller's entity) is the curve at −18 °C — much warmer water than at the mean, still under
    the floor's 40 °C cap — and, the sensor warm again, back to the curve at the mean."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    rig.outdoor = 2.0
    rig.live()
    set_weather(rig, WEATHER_C)
    mixed = mixing_options(rig, "target", mixing_target="curve", mixing_slope=0.5)
    entry = add_current_entry(rig, mixed | {"weather": WEATHER_ENTITY})
    await set_up(rig, entry)
    entry.runtime_data.history.weather.prepend(Series([(NOW_S - 8 * HOUR_S, OLDER_C)]))
    await analysed(rig, entry, monkeypatch, deviating(7.0))
    await rig.switch(True)
    await rig.advance(120)
    set_weather(rig, None)
    floor_curve = curve_of(0.5, 0.0)

    async def run(seconds: float) -> None:
        for _ in range(int(seconds // 300)):  # the mixed water's sensor reporting on
            attributes = {"unit_of_measurement": "°C", "device_class": "temperature"}
            rig.hass.states.async_set(MIXED, "29.0", attributes, force_update=True)
            await rig.advance(300, step=60.0)

    await run(2 * HOUR_S + 300)
    assert source(rig) == "average_24h"
    targets = [value for entity, value in writes if entity == TARGET]
    assert targets
    at_the_mean = targets[-1]
    assert at_the_mean == pytest.approx(floor_curve.flow(OLDER_C), abs=1.5)
    rig.outdoor = -18.0
    await run(900)
    assert source(rig) == "average_24h"
    colder = [value for entity, value in writes if entity == TARGET][-1]
    assert colder == pytest.approx(floor_curve.flow(-18.0), abs=1.5)
    assert colder > at_the_mean + 3.0
    rig.outdoor = 2.0
    await run(900)
    back = [value for entity, value in writes if entity == TARGET][-1]
    assert back == pytest.approx(at_the_mean, abs=1.0)


@pytest.mark.parametrize("kinds", ["stuck", "both"])
async def test_a_sensor_kept_as_stuck_is_never_used_even_where_it_reads_below_the_stand_in(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch, kinds: str
) -> None:
    """The stuck kind, alone or beside the warm one, reading −12 °C — below the held −5 °C and
    below the day's mean: never the curve's, in the held hour and after it."""
    control: dict[str, Any] = {
        "outdoor_rejection": stored_rejection(rig, stuck_value=-12.0)
        | ({"warm_since": NOW_S - HOUR_S} if kinds == "both" else {}),
        "outdoor": {
            "average": WEATHER_C,
            "effective": WEATHER_C,
            "source": "held",
            "updated_at": NOW_S - 120.0,
        },
    }
    await restarted(rig, hass_storage, monkeypatch, control, weather=None, outdoor=-12.0)
    await rig.switch(True)
    await rig.advance(310)
    assert source(rig) == "held"
    assert curve_outdoor(rig) == WEATHER_C
    never_at(rig, -12.0)
    await rig.advance(2 * HOUR_S, step=60.0)
    assert source(rig) == "average_24h"
    mean = curve_outdoor(rig)
    assert mean is not None
    assert mean > -12.0 + 3.0
    never_at(rig, -12.0)
    assert alarm(rig) == "on"


async def test_with_a_fresh_weather_reading_nothing_changes(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The weather back after an episode of the colder sensor: the rule is today's, step by step —
    the sensor colder than the weather is the curve's, warmer, the weather's."""
    await warm_kept_and_lost(rig, monkeypatch)
    rig.outdoor = -9.0
    await rig.advance(310)
    set_weather(rig, -3.0)
    await rig.advance(60)
    assert source(rig) == "sensor"
    assert curve_outdoor(rig) == -9.0
    rig.outdoor = 2.0
    await rig.advance(60)
    assert source(rig) == "weather"
    used = curve_outdoor(rig)
    assert used is not None
    assert used <= -3.0  # the weather's value, smoothed as it always is: never the sensor's 2 °C
    assert alarm(rig) == "on"


# --- 2. a gateway's 0 ---------------------------------------------------------------------------


@pytest.mark.parametrize("stuck_at", [0.3, 1.5])
@pytest.mark.parametrize(
    ("then", "ends"),
    [
        (0.0, False),  # the stuck value read again after the 0: kept
        (0.05, False),  # under the 0.1 K band: kept
        (0.2, True),  # 0.1 K or more away: ends
        (-0.5, True),
    ],
    ids=["same_again", "inside_band", "two_tenths_away", "half_a_degree_below"],
)
async def test_after_a_gateways_zero_the_next_other_value_decides(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, stuck_at: float, then: float, ends: bool
) -> None:
    """A gateway path, the sensor kept as stuck near 0 °C: a reading of exactly 0.0 changes
    nothing; the next value decides — the stuck value again (or inside the band) keeps the
    finding, one 0.1 K or more away ends it, and the sensor carries the curve again."""
    await left_out_rig(rig, monkeypatch, stuck(stuck_at), outdoor=stuck_at, gateway=True)
    await rig.advance(120)
    before = kept(rig)
    assert before is not None
    rig.outdoor_reported = False
    await _refresh_with(rig, Signal.OUTDOOR, "0.0", "°C")
    await rig.advance(120)
    assert kept(rig) == before
    assert source(rig) != "sensor"
    value = round(stuck_at + then, 2)
    await _refresh_with(rig, Signal.OUTDOOR, str(value), "°C")
    await rig.advance(120)
    assert (kept(rig) is None) is ends
    assert (source(rig) == "sensor") is ends
    assert (alarm(rig) == "off") is ends


# --- 3. the alarm's attributes; the stored time -------------------------------------------------


@pytest.mark.parametrize("kind", ["stuck", "warm", "both"])
async def test_the_alarm_says_why_and_since_when(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    """On for the stuck kind, the warm kind and both: ``reason`` is ``stuck`` (stuck before warm)
    or ``warm``, ``since`` the time the kind was kept from — the tail's start for the stuck kind,
    the moment of the verdict for the warm one."""
    stored: dict[str, Any] = {"sensor": sensor_entity(rig), "weather": WEATHER_ENTITY}
    if kind in ("stuck", "both"):
        stored |= {"stuck_value": STUCK_C, "stuck_since": NOW_S - 13 * HOUR_S}
    if kind in ("warm", "both"):
        stored |= {"warm_since": NOW_S - HOUR_S}
    await restarted(rig, hass_storage, monkeypatch, {"outdoor_rejection": stored})
    await rig.switch(True)
    await rig.advance(120)
    assert alarm(rig) == "on"
    attributes = alarm_attributes(rig)
    assert attributes["reason"] == ("warm" if kind == "warm" else "stuck")
    assert attributes["since"] is not None
    since = moment(attributes["since"])
    if kind == "stuck":
        assert since == pytest.approx(NOW_S - 13 * HOUR_S, abs=2.0)
    elif kind == "warm":
        assert since == pytest.approx(NOW_S - HOUR_S, abs=2.0)
    else:
        assert NOW_S - 13 * HOUR_S - 2.0 <= since <= NOW_S + 300.0


async def test_the_alarms_attributes_are_none_while_it_is_off(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing kept: off, no reason, no time; and again once the finding ends."""
    await left_out_rig(rig, monkeypatch, verdict(OutdoorStatus.OK, 0.5), outdoor=-4.5)
    await rig.advance(120)
    assert alarm(rig) == "off"
    attributes = alarm_attributes(rig)
    assert attributes.get("reason") is None
    assert attributes.get("since") is None


async def test_the_alarms_attributes_go_when_the_finding_ends(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await left_out_rig(rig, monkeypatch)
    await rig.advance(120)
    assert alarm(rig) == "on"
    assert alarm_attributes(rig)["reason"] == "stuck"
    rig.outdoor = 3.0  # the sensor moves
    await rig.advance(60)
    assert alarm(rig) == "off"
    attributes = alarm_attributes(rig)
    assert attributes.get("reason") is None
    assert attributes.get("since") is None


@pytest.mark.parametrize(
    "time", ["missing", "yesterday", "", math.nan, math.inf, -math.inf, None, [1.0]], ids=str
)
async def test_a_stuck_value_whose_time_cannot_be_read_is_kept_counted_from_now(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch, time: Any
) -> None:
    """A broken time is no evidence that the sensor is good: the stuck value stays, its time is
    now — in what control stores and in the alarm's ``since`` —, the sensor never carries the
    curve, nothing is dropped, nothing crashes."""
    stored: dict[str, Any] = {
        "sensor": sensor_entity(rig),
        "weather": WEATHER_ENTITY,
        "stuck_value": STUCK_C,
    }
    if time != "missing":
        stored["stuck_since"] = time
    await restarted(rig, hass_storage, monkeypatch, {"outdoor_rejection": stored})
    await rig.switch(True)
    await rig.advance(120)
    assert source(rig) == "weather"
    never_at(rig, STUCK_C)
    now_kept = kept(rig)
    assert now_kept is not None
    assert now_kept["stuck_value"] == STUCK_C
    assert math.isfinite(now_kept["stuck_since"])
    assert NOW_S - 5.0 <= now_kept["stuck_since"] <= NOW_S + 300.0
    assert alarm(rig) == "on"
    assert NOW_S - 5.0 <= moment(alarm_attributes(rig)["since"]) <= NOW_S + 300.0
    assert ("setpoint", 0.0) not in rig.gateway.calls


@pytest.mark.parametrize("value", ["10", None, math.nan, math.inf, "missing"], ids=str)
async def test_a_stored_stuck_time_without_a_readable_value_is_dropped_and_control_goes_on(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch, value: Any
) -> None:
    """The stuck value is the evidence: a string, NaN, infinite or missing, the record is dropped;
    control goes on as today — the sensor carries the curve — and nothing is handed back."""
    stored: dict[str, Any] = {
        "sensor": sensor_entity(rig),
        "weather": WEATHER_ENTITY,
        "stuck_since": NOW_S - HOUR_S,
    }
    if value != "missing":
        stored["stuck_value"] = value
    await restarted(rig, hass_storage, monkeypatch, {"outdoor_rejection": stored})
    await rig.switch(True)
    await rig.advance(120)
    assert source(rig) == "sensor"
    assert kept(rig) is None
    assert alarm(rig) == "off"
    assert ("setpoint", 0.0) not in rig.gateway.calls


@pytest.mark.parametrize("warm_since", ["yesterday", math.nan, math.inf, None, [1.0]], ids=str)
async def test_a_stored_warm_time_that_cannot_be_read_does_not_crash_control(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch, warm_since: Any
) -> None:
    """The plan names the stuck kind's time only; the warm kind's is left to the code — dropped
    or kept from now. Either way control starts, hands nothing back, and writes the curve at
    the weather or at the sensor, never anything else."""
    stored = {"sensor": sensor_entity(rig), "weather": WEATHER_ENTITY, "warm_since": warm_since}
    await restarted(rig, hass_storage, monkeypatch, {"outdoor_rejection": stored})
    await rig.switch(True)
    await rig.advance(120)
    assert source(rig) in ("sensor", "weather")
    assert last_setpoint(rig) in (curve_at(STUCK_C), curve_at(WEATHER_C))
    assert ("setpoint", 0.0) not in rig.gateway.calls


# --- 4. each verdict is taken once --------------------------------------------------------------


async def test_a_verdict_is_taken_once_not_at_every_step(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The sensor kept as reading warm, the weather lost. An analysis "ok" comes while it is lost —
    it can judge nothing about the weather — and the finding stays. The weather back, with no new
    analysis: the old "ok" is not handed over again as if made with the weather fresh — still
    kept, the alarm on, and the weather lost again the sensor is not the curve's. The next
    analysis "ok", with the weather fresh, ends it."""
    entry = await warm_kept_and_lost(rig, monkeypatch)
    coordinator = entry.runtime_data
    assert coordinator.analysis is not None
    coordinator.analysis = replace(coordinator.analysis, outdoor=verdict(OutdoorStatus.OK, 1.0))
    await rig.advance(310)  # taken while the weather is lost: ends nothing
    assert kept(rig) is not None
    assert alarm(rig) == "on"
    set_weather(rig, WEATHER_C)  # back, with no new analysis
    await rig.advance(310)
    assert source(rig) == "weather"
    assert kept(rig) is not None
    assert alarm(rig) == "on"
    set_weather(rig, None)  # lost again: the sensor is still left out
    await rig.advance(900)
    assert source(rig) == "held"
    assert curve_outdoor(rig) == WEATHER_C
    never_at(rig, 2.0)
    assert kept(rig) is not None
    assert alarm(rig) == "on"
    set_weather(rig, WEATHER_C)
    await rig.advance(60)
    assert kept(rig) is not None
    # The next analysis, a new one, "ok" with the weather fresh: the sensor is judged good.
    assert coordinator.analysis is not None
    coordinator.analysis = replace(coordinator.analysis, outdoor=verdict(OutdoorStatus.OK, 0.5))
    await rig.advance(60)
    assert kept(rig) is None
    assert alarm(rig) == "off"
    set_weather(rig, None)
    await rig.advance(310)
    assert source(rig) == "sensor"
    assert curve_outdoor(rig) is not None


# --- 5. a renamed entity ------------------------------------------------------------------------


def renamed(rig: Rig, old: str, new: str, state: str, attributes: dict[str, Any]) -> None:
    """The user renames the entity: the registry follows, and its state under the new ID."""
    er.async_get(rig.hass).async_update_entity(old, new_entity_id=new)
    rig.hass.states.async_remove(old)
    rig.hass.states.async_set(new, state, attributes)


@pytest.mark.parametrize("which", ["sensor", "weather"])
async def test_a_renamed_entity_keeps_the_finding_after_the_reload_and_in_the_store(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch, which: str
) -> None:
    """Both kinds kept. The outdoor sensor — or the weather entity — renamed: the plugin follows
    it into its options and reloads, and the finding is still kept after the reload and in the
    store, under the new names. The weather's rename must not read as another weather entity
    (that drops the warm kind): it is the same one."""
    sensor = sensor_entity(rig)
    register(rig, sensor, "fake_boiler")
    register(rig, WEATHER_ENTITY, "fake_weather")
    stored = stored_rejection(rig, warm_since=NOW_S - HOUR_S)
    entry = await restarted(rig, hass_storage, monkeypatch, {"outdoor_rejection": stored})
    await rig.switch(True)
    await rig.advance(120)
    before = kept(rig)
    assert before is not None
    assert "stuck_value" in before
    assert "warm_since" in before
    new_sensor, new_weather = sensor, WEATHER_ENTITY
    if which == "sensor":
        new_sensor = "sensor.renamed_outdoor"
        renamed(rig, sensor, new_sensor, "10.0", {"unit_of_measurement": "°C"})
    else:
        new_weather = "weather.renamed_home"
        renamed(
            rig,
            WEATHER_ENTITY,
            new_weather,
            "cloudy",
            {"temperature": WEATHER_C, "temperature_unit": "°C"},
        )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(60)
    assert entry.options["signals"]["outdoor"] == new_sensor
    assert entry.options["weather"] == new_weather
    after = kept(rig)
    assert after is not None
    assert after["sensor"] == new_sensor
    assert after["weather"] == new_weather
    assert after["stuck_value"] == before["stuck_value"]
    assert after["warm_since"] == before["warm_since"]
    assert alarm(rig) == "on"
    never_at(rig, STUCK_C)
    saved = stored_control(hass_storage, rig)["outdoor_rejection"]
    assert saved["sensor"] == new_sensor
    assert saved["weather"] == new_weather
    assert saved["stuck_value"] == before["stuck_value"]
    assert saved["warm_since"] == before["warm_since"]
    assert control_key(entry) in hass_storage


# --- 6. one real verdict ------------------------------------------------------------------------


async def test_a_flat_sensor_against_a_weather_that_moves_is_left_out_by_the_real_analysis(
    rig: Rig,
) -> None:
    """No injected check: the history holds 20 hours of a sensor flat at −2 °C beside a weather
    entity that moved 4 K (−8 to −4 °C, 4 K on average off the sensor — under the 6 K that would
    call it warm); the real analysis finds it stuck, the sensor is left out and the setpoint is
    the weather's. The sensor's first change of 0.2 K brings it back, and the analyses that
    follow, with its tail gone, do not keep it out."""
    flat = -2.0
    rig.outdoor = flat
    rig.live()
    set_weather(rig, WEATHER_C)
    entry = add_current_entry(rig, options(rig.zones) | {"weather": WEATHER_ENTITY})
    await set_up(rig, entry)
    coordinator = entry.runtime_data
    history = coordinator.history
    history.signals[Signal.OUTDOOR].prepend(Series([(NOW_S - 20 * HOUR_S, flat)]))
    history.weather.prepend(Series([(NOW_S - 20 * HOUR_S, -8.0), (NOW_S - 10 * HOUR_S, -4.0)]))
    await analyse_now(coordinator)
    assert coordinator.analysis is not None
    check = coordinator.analysis.outdoor
    assert check is not None
    assert check.status is OutdoorStatus.STUCK  # the premise: the real verdict
    await rig.switch(True)
    await rig.advance(310)
    assert source(rig) == "weather"
    assert curve_outdoor(rig) == WEATHER_C
    assert last_setpoint(rig) == curve_at(WEATHER_C)
    never_at(rig, flat)
    assert alarm(rig) == "on"
    assert kept(rig) is not None
    rig.outdoor = flat + 0.2
    await rig.advance(310)
    assert source(rig) == "sensor"
    assert kept(rig) is None
    assert alarm(rig) == "off"


# --- 7. the issue's reason in the language; a store that fails ----------------------------------


@pytest.mark.parametrize("language", ["en", "pl"])
@pytest.mark.parametrize("kind", ["stuck", "warm"])
async def test_the_issues_reason_is_the_kinds_text_in_home_assistants_language(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, language: str, kind: str
) -> None:
    """The repair issue names why the sensor is left out in words, in the instance's language —
    never the code (``stuck``, ``warm``). Where the issue's text takes a ``reason`` placeholder it
    is the alarm's text for that kind."""
    rig.hass.config.language = language
    sensor_value = STUCK_C if kind == "stuck" else 2.0
    check = stuck() if kind == "stuck" else deviating(7.0)
    await left_out_rig(rig, monkeypatch, check, outdoor=sensor_value)
    await rig.advance(120)
    set_weather(rig, None)
    await rig.advance(2 * HOUR_S + 200, step=60.0)
    issue = outdoor_lost_issue(rig)
    assert issue is not None
    placeholders = issue.translation_placeholders or {}
    for value in placeholders.values():
        assert value not in ("stuck", "warm"), placeholders  # no raw code reaches the user
    if "reason" in placeholders:
        texts = json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))
        alarm_texts = texts["entity"]["binary_sensor"]["alarm_outdoor_sensor_suspect"]
        expected = alarm_texts["state_attributes"]["reason"]["state"][kind]
        assert placeholders["reason"] == expected


async def test_a_finding_made_while_the_control_store_fails_is_stored_once_it_works_again(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The sensor was good; the control store then fails and the analysis finds it stuck. The
    finding is kept in memory — nothing wrong is written to the boiler for want of a store, the
    sensor is left out — and, the store working again, it is stored: a restart would not
    forget it."""
    entry = await left_out_rig(rig, monkeypatch, verdict(OutdoorStatus.OK, 0.5), outdoor=STUCK_C)
    coordinator = entry.runtime_data
    await rig.advance(120)
    assert kept(rig) is None
    assert "outdoor_rejection" not in stored_control(hass_storage, rig)
    with control_writes_failing(rig) as failed:
        assert coordinator.analysis is not None
        coordinator.analysis = replace(coordinator.analysis, outdoor=stuck())
        await rig.advance(130)
        assert failed  # a store that fails
        assert kept(rig) is not None
        assert "outdoor_rejection" not in stored_control(hass_storage, rig)
        assert source(rig) != "sensor"
    await rig.advance(20 * 60.0, step=30.0)  # the store's retry, then the hold after it
    saved = stored_control(hass_storage, rig).get("outdoor_rejection")
    assert saved is not None
    assert saved["stuck_value"] == STUCK_C
    assert saved["sensor"] == sensor_entity(rig)
    assert saved["weather"] == WEATHER_ENTITY
    assert kept(rig) is not None
    assert alarm(rig) == "on"
