"""W33 (``docs/en/development/plans/plan-w33-outdoor-cutoff.md``, R2, R3, W33-D3, W33-D15 to
W33-D17): the outdoor input of the cut-off, at control's level, in Home Assistant.

With the cut-off at its defaults (on, 20 °C, 1 K), VT's helper on and a room calling, a warm
outdoor reading holds central heating off: the command written is VT's "off" and nothing lights
the burner. What the outdoor input does is judged by what is written to the boiler, the Control
state's mode, reasons and status, the binary sensor and the journal:

- a dropout under the hour stays held; over the hour the cut-off lets go and heating follows VT,
  on the day's mean or the cold-day value as the curve takes them (never compared);
- a sensor the monitor's check rejects gives way to the weather entity at once; a sensor that is
  merely without a reading lets the weather entity stand in for the hour (W33-D16);
- a source that has sent no report for 6 hours is let go; a repeat of the same value, or an MQTT
  message heard for the signal, is a report (W33-D17);
- wrong input — text, NaN, infinity, a reading past its range, the gateway's 0.0 after a reset,
  a unit that is not the user's — is no reading.

The rig — the gateway, VT's zones and the boiler signals as fakes — is the control tests'.
"""

# The control tests' ``rig`` and ``mqtt_rig`` fixtures are imported by name: each test's
# parameter of that name is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant.common import async_fire_mqtt_message

from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signal_check import OutdoorCheck, OutdoorStatus
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .cutoff_support import BINARY_SENSOR, JOURNAL_END, JOURNAL_START, REASON, with_cutoff
from .harness import BOILER_ENTITIES, WEATHER_ENTITY, analyse_now
from .test_alarms import register
from .test_control import (  # the rig fixtures come with them
    DEFAULT_LOWEST,
    OTGW_NODE,
    OTGW_TOP,
    START,
    OtgwFirmware,
    Rig,
    _refresh_with,
    add_current_entry,
    earned,
    mqtt_rig,  # noqa: F401
    options,
    outdoor_lost_issue,
    rig,  # noqa: F401
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

HOUR_S = 3600.0
FROZEN_H = 6


def warm(rig: Rig, outdoor: float = 25.0) -> None:
    """The outdoor sensor reads ``outdoor`` from the start, so the curve's mean is it too."""
    rig.outdoor = outdoor
    rig.live()


def control_state(rig: Rig) -> Any:
    return rig.state("sensor", "control_state")


def status(rig: Rig) -> str:
    return control_state(rig).attributes["outdoor_cutoff"]


def lit(calls: list[Any]) -> bool:
    """Whether the gateway was told heating on."""
    return ("ch", True) in calls


async def started(rig: Rig, entry_options: dict[str, Any] | None = None, **cutoff: Any) -> Any:
    """The rig's entry set up (a current one: no upgrade notice) and control switched on."""
    entry = add_current_entry(rig, with_cutoff(entry_options or options(rig.zones), **cutoff))
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(130)
    return entry


def without_outdoor_sensor(rig: Rig, **extra: Any) -> dict[str, Any]:
    entry_options = options(rig.zones) | extra
    entry_options["signals"] = {k: v for k, v in entry_options["signals"].items() if k != "outdoor"}
    return entry_options


def set_weather(rig: Rig, value: float | None, unit: str = "°C") -> None:
    if value is None:
        rig.hass.states.async_set(WEATHER_ENTITY, "unavailable", {})
    else:
        rig.hass.states.async_set(
            WEATHER_ENTITY, "cloudy", {"temperature": value, "temperature_unit": unit}
        )


async def assert_holds(rig: Rig, calls_from: int, reason: bool = True) -> None:
    assert not lit(rig.gateway.calls[calls_from:])
    state = control_state(rig)
    assert state.state == "idle"
    assert state.attributes["heating_on"] is False
    assert (REASON in state.attributes["reasons"]) is reason
    assert status(rig) == "holding"
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "on"


# --- a live reading ------------------------------------------------------------------------


async def test_a_warm_sensor_holds_heating_off_and_says_why(rig: Rig) -> None:
    """25 °C outdoors, the room calling, VT's helper on: heating is held off — VT's "off", CH=0,
    never a hand-back —, the mode idle with the reason ``outdoor_cutoff``, the binary sensor
    on, the call and the "boiler gives no heat" signal naming it."""
    warm(rig)
    await started(rig)
    assert rig.hass.states.get(rig.zones.helper).state == "on"  # VT calls
    assert not lit(rig.gateway.calls)
    assert ("ch", False) in rig.gateway.calls
    assert ("setpoint", 0.0) not in rig.gateway.calls  # no hand-back
    await assert_holds(rig, 0)
    attributes = control_state(rig).attributes
    assert attributes["outdoor_source"] == "sensor"
    assert attributes["outdoor_cutoff_threshold"] == 20.0
    assert attributes["outdoor_cutoff_band"] == 1.0
    assert attributes["outdoor_cutoff_since"] is not None
    assert "activation_delay" not in attributes["reasons"]
    called = rig.state("binary_sensor", "boiler_called")
    assert (called.state, called.attributes["call_reason"]) == ("off", REASON)
    no_heat = rig.state("binary_sensor", "no_heat")
    assert (no_heat.state, no_heat.attributes["reason"]) == ("on", REASON)


async def test_the_band_and_the_strict_threshold_at_control(rig: Rig) -> None:
    """Holding at 25: 19.5 °C is inside the band (20 − 1 = 19) — still held —, 18.5 °C ends it at
    that step; from below, 19.5 °C and 20.0 °C do not start it (strictly above), 20.5 °C does."""
    warm(rig)
    await started(rig)
    sent = len(rig.gateway.calls)
    rig.outdoor = 19.5
    await rig.advance(30)
    await assert_holds(rig, sent)
    rig.outdoor = 18.5
    await rig.advance(20)
    assert lit(rig.gateway.calls[sent:])
    assert control_state(rig).state == "heating"
    assert status(rig) == "below"
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "off"
    for value in (19.5, 20.0):
        rig.outdoor = value
        await rig.advance(30)
        assert control_state(rig).state == "heating", value
        assert status(rig) == "below", value
    mark = len(rig.gateway.calls)
    rig.outdoor = 20.5
    await rig.advance(30)
    assert control_state(rig).state == "idle"
    assert status(rig) == "holding"
    # VT's "off" on the gateway: CH=0, the control setpoint kept up beside it (its keep-alive,
    # in either order within a step), never a hand-back.
    after = rig.gateway.calls[mark:]
    assert ("ch", False) in after
    assert not lit(after)
    assert [call for call in rig.gateway.calls if call[0] == "ch"][-1] == ("ch", False)
    assert ("setpoint", 0.0) not in after


async def test_the_lower_of_the_reading_and_its_mean_decides(rig: Rig) -> None:
    """The curve's effective value is the lower of the current reading and its 3 h mean: an
    outdoor temperature that has been cold all day and jumps to 25 °C does not cut heating until
    the mean follows."""
    warm(rig, 5.0)
    await started(rig)
    rig.outdoor = 25.0
    await rig.advance(30 * 60, step=60)
    assert control_state(rig).state == "heating"
    assert status(rig) == "below"
    assert rig.state("binary_sensor", BINARY_SENSOR).state != "on"


async def test_the_weather_entity_alone_holds_heating_off(rig: Rig) -> None:
    """No outdoor sensor picked, the weather entity at 25 °C: off, the source ``weather``."""
    set_weather(rig, 25.0)
    entry_options = without_outdoor_sensor(rig, weather=WEATHER_ENTITY)
    await started(rig, entry_options)
    await assert_holds(rig, 0)
    assert control_state(rig).attributes["outdoor_source"] == "weather"


async def test_without_an_outdoor_source_the_cutoff_never_holds(rig: Rig) -> None:
    """No sensor and no weather entity picked: no refusal anywhere, heating follows VT, the
    status ``no_live_reading`` (W33-D11)."""
    await started(rig, without_outdoor_sensor(rig))
    assert lit(rig.gateway.calls)
    assert control_state(rig).state in ("heating", "fallback")
    assert status(rig) == "no_live_reading"
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "off"
    assert REASON not in control_state(rig).attributes["reasons"]


async def test_a_warm_day_with_the_cutoff_off_heats(rig: Rig) -> None:
    """The option off: heating follows VT at any outdoor temperature, as before W33."""
    warm(rig, 30.0)
    await started(rig, outdoor_cutoff=False)
    assert lit(rig.gateway.calls)
    assert status(rig) == "off"
    assert REASON not in control_state(rig).attributes["reasons"]


# --- units and wrong input ------------------------------------------------------------------------


async def test_a_sensor_in_fahrenheit_is_read_in_celsius(rig: Rig) -> None:
    """77 °F is 25 °C: held off, the threshold shown in Home Assistant's °F."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    rig.outdoor_reported = False
    rig.hass.states.async_set(
        BOILER_ENTITIES[Signal.OUTDOOR], "77.0", {"unit_of_measurement": "°F"}
    )
    await started(rig)
    await assert_holds(rig, 0)
    assert control_state(rig).attributes["outdoor_source"] == "sensor"


async def test_a_unitless_sensor_in_fahrenheit_is_refused_as_today(rig: Rig) -> None:
    """I14.2: with Home Assistant in °F a sensor that gives no unit is no reading — no guess
    whether 77 is °F or °C. The curve's fallbacks follow, and so does the cut-off: no live
    reading, heating as VT calls."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    rig.outdoor_reported = False
    rig.hass.states.async_set(BOILER_ENTITIES[Signal.OUTDOOR], "77.0", {})
    await started(rig)
    assert lit(rig.gateway.calls)
    assert status(rig) == "no_live_reading"


@pytest.mark.parametrize(
    ("state", "unit"),
    [
        ("unavailable", "°C"),
        ("unknown", "°C"),
        ("abc", "°C"),
        ("", "°C"),
        ("nan", "°C"),
        ("inf", "°C"),
        ("-inf", "°C"),
        ("61.0", "°C"),  # past the plausible range, −60…60 °C
        ("0.0", "°C"),  # the gateway's reading after a reset: unknown, not 0 °C
        ("35.0", "%"),  # a unit that is no temperature
    ],
    ids=str,
)
async def test_a_dropout_under_the_hour_stays_held(rig: Rig, state: str, unit: str) -> None:
    """The sensor shows no reading after 25 °C — each kind of wrong or missing input — with no
    weather entity: the curve holds its last value, the cut-off keeps acting on it for the hour:
    still off at 59 minutes, the source ``held``, nothing written that lights the burner, no
    hand-back; the outdoor repair comes after 15 minutes. The outdoor sensor is the gateway's
    (registered by ``opentherm_gw``), so its 0.0 after 25 °C is a reset's, unknown (PB-21)."""
    warm(rig)
    register(rig, rig.boiler.entity(Signal.OUTDOOR), "opentherm_gw")
    await started(rig)
    sent = len(rig.gateway.calls)
    rig.outdoor_reported = False
    await _refresh_with(rig, Signal.OUTDOOR, state, unit)
    await rig.advance(10 * 60, step=60)
    assert outdoor_lost_issue(rig) is None  # a short dropout tells nothing
    await rig.advance(49 * 60, step=60)
    await assert_holds(rig, sent)
    assert control_state(rig).attributes["outdoor_source"] == "held"
    assert outdoor_lost_issue(rig) is not None
    assert ("setpoint", 0.0) not in rig.gateway.calls
    assert rig.state("binary_sensor", "alarm_boiler_link_lost").state == "off"


@pytest.mark.parametrize("mean", [25.0, None], ids=["day_mean_25", "too_little_recorded"])
async def test_a_dropout_over_the_hour_lets_go_and_heating_follows_vt(
    rig: Rig, mean: float | None
) -> None:
    """At 61 minutes the curve takes the day's mean (25 °C recorded) or the cold-day value
    (too little recorded): the cut-off lets go at once — heating follows VT, the path's "on" is
    written —, the status ``no_live_reading``, the binary sensor off, the journal's end entry;
    the day's mean is never compared, whatever its value. The outdoor repair stays."""
    warm(rig)
    entry = await started(rig)
    if mean is not None:
        earlier = START.timestamp() - 8 * HOUR_S
        entry.runtime_data.history.signals[Signal.OUTDOOR].prepend(Series([(earlier, mean)]))
    sent = len(rig.gateway.calls)
    rig.outdoor = None  # type: ignore[assignment]
    await rig.advance(59 * 60, step=60)
    await assert_holds(rig, sent)
    await rig.advance(3 * 60, step=60)  # 62 minutes since the last reading
    assert lit(rig.gateway.calls[sent:])
    state = control_state(rig)
    # the day's mean serves the curve as a reading; the cold-day value is the fallback setpoint
    assert state.state == ("heating" if mean is not None else "fallback")
    assert state.attributes["outdoor_source"] == ("average_24h" if mean is not None else "cold_day")
    assert status(rig) == "no_live_reading"
    assert REASON not in state.attributes["reasons"]
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "off"
    assert outdoor_lost_issue(rig) is not None
    # The journal read in the coordinator: a WebSocket client is closed, and a new one's token
    # expired, after an hour of frozen time.
    entries = entry.runtime_data.journal.entries
    assert [e.kind.value for e in entries].count(JOURNAL_START) == 1
    ended = [e for e in entries if e.kind.value == JOURNAL_END]
    assert len(ended) == 1
    assert ended[0].cause == "no_live_reading"


@pytest.mark.parametrize(("back", "holds"), [(25.0, True), (20.1, True), (19.5, False)])
async def test_the_reading_back_after_the_hour_is_compared_at_once(
    rig: Rig, back: float, holds: bool
) -> None:
    """Released past the hour; the sensor back at 25 °C or 20.1 °C: off at that step, with no
    re-arm delay. Back at 19.5 °C — inside the band, but coming from "not holding" — heating
    goes on."""
    warm(rig)
    await started(rig)
    rig.outdoor = None  # type: ignore[assignment]
    await rig.advance(63 * 60, step=60)
    assert control_state(rig).state == "fallback"  # too little recorded: the cold-day value heats
    sent = len(rig.gateway.calls)
    rig.outdoor = back
    await rig.advance(10)
    assert (control_state(rig).state == "idle") is holds
    assert (status(rig) == "holding") is holds
    if holds:
        assert rig.gateway.calls[-1] == ("ch", False)
        assert not lit(rig.gateway.calls[sent:])
    else:
        assert status(rig) == "below"
        assert not any(call == ("ch", False) for call in rig.gateway.calls[sent:])


async def test_a_stale_sensor_stays_held_for_the_hour(rig: Rig) -> None:
    """A sensor that earned an age limit and then stops reporting is stale by it: no reading, so
    the curve's hour, then the release — the frozen rule's six hours do not wait for it."""
    warm(rig)
    entry = await started(rig)
    earned(entry, {"outdoor": 600.0})
    sent = len(rig.gateway.calls)
    rig.outdoor_reported = False
    await rig.advance(40 * 60, step=60)
    await assert_holds(rig, sent)
    assert control_state(rig).attributes["outdoor_source"] == "held"
    # The curve's hour counts from its last fresh reading — up to the limit's 10 minutes after
    # the last report —, so it ends 70 minutes after that report at the latest.
    await rig.advance(25 * 60, step=60)
    await assert_holds(rig, sent)
    await rig.advance(10 * 60, step=60)
    assert control_state(rig).state == "fallback"  # the cold-day value, too little recorded
    assert status(rig) == "no_live_reading"


# --- the weather entity standing in (W33-D16) ---------------------------------------------------


async def two_sources(rig: Rig, weather: float) -> Any:
    """Sensor at 25 °C and a weather entity beside it; control on, holding on the sensor."""
    warm(rig)
    set_weather(rig, weather)
    return await started(rig, options(rig.zones) | {"weather": WEATHER_ENTITY})


async def test_the_sensor_lost_the_weather_entity_stands_in_for_the_hour(rig: Rig) -> None:
    """Holding on the sensor at 25 °C, the sensor unavailable, the weather entity at 25 °C: off,
    the source ``weather``. The weather entity at 18 °C: still off for the hour after the
    sensor's last reading — the value shown, not compared; at 61 minutes it decides: heats."""
    await two_sources(rig, 25.0)
    sent = len(rig.gateway.calls)
    rig.outdoor = None  # type: ignore[assignment]
    await rig.advance(5 * 60, step=60)
    await assert_holds(rig, sent)
    assert control_state(rig).attributes["outdoor_source"] == "weather"
    set_weather(rig, 18.0)
    await rig.advance(50 * 60, step=60)  # 55 minutes after the sensor's last reading
    await assert_holds(rig, sent)
    assert control_state(rig).attributes["outdoor_source"] == "weather"
    await rig.advance(8 * 60, step=60)  # 63 minutes
    assert lit(rig.gateway.calls[sent:])
    assert control_state(rig).state == "heating"
    assert status(rig) == "below"


async def test_a_sensor_that_comes_and_goes_never_starts_the_boiler(rig: Rig) -> None:
    """The sensor back and lost again several times within the hour while the weather entity
    reads 18 °C: no start — the cut-off keeps its state; each reading of the sensor starts the
    hour again."""
    await two_sources(rig, 18.0)
    sent = len(rig.gateway.calls)
    for _ in range(5):
        rig.outdoor = None  # type: ignore[assignment]
        await rig.advance(8 * 60, step=60)
        rig.outdoor = 25.0
        await rig.advance(2 * 60, step=60)
    await assert_holds(rig, sent)
    assert not lit(rig.gateway.calls[sent:])


async def analysed(
    rig: Rig, entry: Any, monkeypatch: pytest.MonkeyPatch, check: OutdoorCheck
) -> None:
    """The monitor's finding about the outdoor sensor, as the monitor's own analysis leaves it
    (the same pattern as the curve's tests)."""
    coordinator = entry.runtime_data
    await analyse_now(coordinator)
    real = coordinator.analysis
    assert real is not None

    async def no_analysis(*_args: Any) -> None:
        return None  # the monitor's own analysis would replace the finding meanwhile

    monkeypatch.setattr(coordinator, "async_run_analysis", no_analysis)
    coordinator.analysis = replace(real, outdoor=check)


@pytest.mark.parametrize("kind", ["stuck", "deviating_warm"])
async def test_a_sensor_the_check_rejects_gives_way_to_the_weather_at_once(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    """A sensor stuck at 25 °C, or reading far warmer than the weather entity (12 °C): the curve
    takes the weather entity, and the cut-off compares it at once — no hour of waiting: heats at
    that step. W40: a stuck finding carries the tail's value — the sensor's own, 25 °C — and
    start."""
    check = (
        OutdoorCheck(
            OutdoorStatus.STUCK,
            13.0,
            86400.0,
            stuck_value=25.0,
            stuck_since=START.timestamp() - 13 * HOUR_S,
        )
        if kind == "stuck"
        else OutdoorCheck(OutdoorStatus.DEVIATES, 13.0, 86400.0)
    )
    entry = await two_sources(rig, 12.0)
    assert status(rig) == "holding"  # the sensor is live and not doubted yet
    sent = len(rig.gateway.calls)
    await analysed(rig, entry, monkeypatch, check)
    await rig.advance(30)
    assert lit(rig.gateway.calls[sent:])
    assert control_state(rig).state == "heating"
    assert control_state(rig).attributes["outdoor_source"] == "weather"
    assert status(rig) == "below"


async def test_a_sensor_the_check_rejects_without_a_weather_reading_holds_the_hour_then_goes(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The weather entity unavailable: the curve's hour on ``held``, then the release."""
    entry = await two_sources(rig, 12.0)
    set_weather(rig, None)
    sent = len(rig.gateway.calls)
    stuck = OutdoorCheck(
        OutdoorStatus.STUCK,
        13.0,
        86400.0,
        stuck_value=25.0,  # W40: the tail's value and start, as the analysis gives them
        stuck_since=START.timestamp() - 13 * HOUR_S,
    )
    await analysed(rig, entry, monkeypatch, stuck)
    await rig.advance(30 * 60, step=60)
    await assert_holds(rig, sent)
    assert control_state(rig).attributes["outdoor_source"] == "held"
    await rig.advance(40 * 60, step=60)
    assert control_state(rig).state == "fallback"  # the cold-day value, too little recorded
    assert status(rig) == "no_live_reading"


# --- a sensor kept out (W40) ---------------------------------------------------------------
# (``docs/en/development/plans/plan-w40-outdoor-day-mean.md``, W40-D2 (a)): the finding that the
# sensor is stuck is kept by control, so the cut-off never compares a stuck 25 °C again — not when
# the check lapses, not with no reading, not across a restart.


def stuck_at_25() -> OutdoorCheck:
    return OutdoorCheck(
        OutdoorStatus.STUCK,
        22.0,
        86400.0,
        stuck_value=25.0,
        stuck_since=START.timestamp() - 13 * HOUR_S,
    )


async def test_a_check_that_lapses_never_hands_a_stuck_hot_sensor_back_to_the_cutoff(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Holding on the sensor stuck at 25 °C, the weather entity at 3 °C. The check says stuck:
    the weather decides, heating goes on. Then the check lapses — unknown, ok, nothing — also
    with the weather lost for the hour and after it: the sensor is never compared again, heating
    is never switched off by the cut-off, and the hold the sensor started is not restarted."""
    entry = await two_sources(rig, 3.0)
    assert status(rig) == "holding"  # the sensor is live and not doubted yet
    await analysed(rig, entry, monkeypatch, stuck_at_25())
    await rig.advance(30)
    assert control_state(rig).state == "heating"
    assert status(rig) == "below"
    assert control_state(rig).attributes["outdoor_source"] == "weather"
    sent = len(rig.gateway.calls)
    coordinator = entry.runtime_data
    unknown = OutdoorCheck(OutdoorStatus.UNKNOWN)
    for later in (unknown, OutdoorCheck(OutdoorStatus.OK, 0.0, 86400.0), None):
        assert coordinator.analysis is not None
        coordinator.analysis = replace(coordinator.analysis, outdoor=later)
        await rig.advance(310)
        assert status(rig) == "below"
        assert control_state(rig).state == "heating"
    set_weather(rig, None)
    for later in (unknown, OutdoorCheck(OutdoorStatus.OK, 0.0, 86400.0), None):
        coordinator.analysis = replace(coordinator.analysis, outdoor=later)
        await rig.advance(25 * 60, step=60)
        assert not any(call == ("ch", False) for call in rig.gateway.calls[sent:])
    assert control_state(rig).attributes["outdoor_source"] == "cold_day"  # too little recorded
    assert status(rig) == "no_live_reading"
    assert control_state(rig).state == "fallback"
    assert not lit_off(rig, sent)
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "off"
    assert REASON not in control_state(rig).attributes["reasons"]


def lit_off(rig: Rig, sent: int) -> bool:
    """Whether heating was switched off (CH=0) by the path since ``sent`` calls."""
    return any(call == ("ch", False) for call in rig.gateway.calls[sent:])


async def test_a_wobbling_stuck_sensor_changes_neither_the_cutoff_nor_the_setpoint(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Stuck at 25 °C and reporting 25.0, 25.05, 24.96 … for three hours while the analysis says
    stuck, unknown and ok in turn: no wobble under 0.1 K ends the finding — the cut-off's state
    does not change, the source stays the weather's, and the setpoint does not move with it."""
    entry = await two_sources(rig, 3.0)
    await analysed(rig, entry, monkeypatch, stuck_at_25())
    await rig.advance(1800, step=60)  # the water's first rise, 1 K a minute, is over
    assert status(rig) == "below"
    sent = len(rig.gateway.calls)
    first = rig.gateway.setpoints()[-1]
    coordinator = entry.runtime_data
    readings = [25.0, 25.05, 24.96, 25.04, 24.95]
    checks = [stuck_at_25(), OutdoorCheck(OutdoorStatus.UNKNOWN), OutdoorCheck(OutdoorStatus.OK)]
    for i in range(36):
        assert coordinator.analysis is not None
        coordinator.analysis = replace(coordinator.analysis, outdoor=checks[i % 3])
        rig.outdoor = readings[i % 5]
        await rig.advance(300, step=60)
        assert status(rig) == "below", i
        assert control_state(rig).attributes["outdoor_source"] == "weather", i
    assert not lit_off(rig, sent)
    written = [value for kind, value in rig.gateway.calls[sent:] if kind == "setpoint"]
    assert written
    assert all(value == pytest.approx(first, abs=0.05) for value in written)


async def test_a_stuck_sensor_without_a_reading_still_gives_way_to_the_weather_at_once(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Holding on the sensor at 25 °C; the check says stuck while the sensor reports nothing at
    all: the sensor is left out without a reading of its own, and the cut-off compares the weather
    entity (12 °C) at once — heats at that step — instead of holding the last 25 °C for the hour."""
    entry = await two_sources(rig, 12.0)
    assert status(rig) == "holding"
    sent = len(rig.gateway.calls)
    await analysed(rig, entry, monkeypatch, stuck_at_25())
    rig.outdoor = None  # type: ignore[assignment]
    await rig.advance(30)
    assert lit(rig.gateway.calls[sent:])
    assert control_state(rig).state == "heating"
    assert control_state(rig).attributes["outdoor_source"] == "weather"
    assert status(rig) == "below"


async def test_with_control_off_the_cutoff_never_compares_a_stuck_sensor_and_on_it_heats(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Control off (the cut-off runs all the same): the sensor stuck at 25 °C is found stuck, the
    weather entity lost, the check lapses. Switched on, heating is not held off by the sensor —
    no "off" is written, the water is the fallback's — and the reason is not the cut-off's."""
    warm(rig)
    set_weather(rig, 3.0)
    entry_options = with_cutoff(options(rig.zones) | {"weather": WEATHER_ENTITY})
    entry = add_current_entry(rig, entry_options)
    await set_up(rig, entry)
    await analysed(rig, entry, monkeypatch, stuck_at_25())
    await rig.advance(130)
    set_weather(rig, None)
    coordinator = entry.runtime_data
    assert coordinator.analysis is not None
    coordinator.analysis = replace(
        coordinator.analysis, outdoor=OutdoorCheck(OutdoorStatus.UNKNOWN)
    )
    await rig.advance(2 * HOUR_S, step=60)
    assert rig.gateway.calls == []  # control is off
    await rig.switch(True)
    sent = len(rig.gateway.calls)
    await rig.advance(130)
    assert lit(rig.gateway.calls[sent:])
    assert not lit_off(rig, sent)
    assert REASON not in control_state(rig).attributes["reasons"]
    assert status(rig) == "no_live_reading"
    assert control_state(rig).attributes["outdoor_source"] == "cold_day"


@pytest.mark.parametrize("weather", [3.0, None], ids=["weather_carries", "weather_lost"])
async def test_a_restart_with_a_kept_stuck_sensor_never_holds_on_it(
    rig: Rig,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    weather: float | None,
) -> None:
    """The control store holds a stuck finding at 25 °C; the cut-off is nothing of its own to
    keep (it starts "not holding"). Before the first analysis and after it (which says unknown),
    the 25 °C is never compared: with the weather entity at 3 °C it heats; with it lost, the
    cut-off has no live reading to hold on — heating follows VT, never off by the cut-off."""
    from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator

    from .test_control import seed_control

    original = SmartBoilerCoordinator.async_run_analysis

    async def no_analysis(*_args: Any) -> None:
        return None

    monkeypatch.setattr(SmartBoilerCoordinator, "async_run_analysis", no_analysis)
    warm(rig)
    set_weather(rig, weather)
    entry_options = with_cutoff(options(rig.zones) | {"weather": WEATHER_ENTITY})
    entry = add_current_entry(rig, entry_options)
    stored = {
        "sensor": entry_options["signals"]["outdoor"],
        "weather": WEATHER_ENTITY,
        "stuck_value": 25.0,
        "stuck_since": START.timestamp() - 13 * HOUR_S,
    }
    seed_control(hass_storage, entry, {"outdoor_rejection": stored})
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(130)
    assert entry.runtime_data.analysis is None
    assert control_state(rig).state in ("heating", "fallback")
    assert status(rig) != "holding"
    assert lit(rig.gateway.calls)
    assert not lit_off(rig, 0)
    monkeypatch.setattr(SmartBoilerCoordinator, "async_run_analysis", original)
    await analyse_now(entry.runtime_data)
    await rig.advance(310)
    assert control_state(rig).state in ("heating", "fallback")
    assert status(rig) != "holding"
    assert not lit_off(rig, 0)
    assert REASON not in control_state(rig).attributes["reasons"]
    assert control_state(rig).attributes["outdoor_source"] != "sensor"


# --- a frozen reading (W33-D17) ------------------------------------------------------------


async def frozen_sensor(rig: Rig) -> None:
    """The sensor reports 25 °C once and then only on a change, which it never makes: no age
    limit earned, so the curve goes on using it."""
    warm(rig)
    entry = add_current_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    await rig.switch(True)
    rig.outdoor_reported = False


@pytest.mark.parametrize("source", ["sensor", "weather"])
async def test_a_source_silent_for_six_hours_is_let_go(rig: Rig, source: str) -> None:
    """Holding at 25 °C; off at 5 h 58 min without a report; at 6 h 02 min heating follows VT,
    the status ``no_live_reading`` with the source still shown. The weather entity alone
    likewise."""
    if source == "sensor":
        await frozen_sensor(rig)
    else:
        set_weather(rig, 25.0)
        await set_up(
            rig, add_current_entry(rig, without_outdoor_sensor(rig, weather=WEATHER_ENTITY))
        )
        await rig.switch(True)
    sent = len(rig.gateway.calls)
    await rig.advance(FROZEN_H * 3600 - 2 * 60, step=60)
    await assert_holds(rig, sent)
    await rig.advance(4 * 60, step=60)
    assert lit(rig.gateway.calls[sent:])
    assert control_state(rig).state == "heating"
    assert status(rig) == "no_live_reading"
    assert control_state(rig).attributes["outdoor_source"] == source
    assert rig.state("binary_sensor", BINARY_SENSOR).state == "off"


async def test_the_same_value_reported_again_is_a_report(rig: Rig) -> None:
    """Re-reported at 5 h 58 min with the state unchanged (a new ``last_reported``): the count
    starts again — still off at 5 h 58 min after that, heating at 6 h 02 min."""
    await frozen_sensor(rig)
    await rig.advance(FROZEN_H * 3600 - 2 * 60, step=60)
    assert status(rig) == "holding"
    rig.hass.states.async_set(
        BOILER_ENTITIES[Signal.OUTDOOR], "25.0", {"unit_of_measurement": "°C"}
    )
    sent = len(rig.gateway.calls)
    await rig.advance(FROZEN_H * 3600 - 2 * 60, step=60)
    await assert_holds(rig, sent)
    await rig.advance(4 * 60, step=60)
    assert control_state(rig).state == "heating"
    assert status(rig) == "no_live_reading"


@pytest.mark.parametrize(("value", "holds"), [("25.0", True), ("19.5", False)])
async def test_a_fresh_report_brings_the_cutoff_back_by_the_band(
    rig: Rig, value: str, holds: bool
) -> None:
    """After the release a report brings it back with no delay: at 25 °C it holds at that step;
    at 19.5 °C — from "not holding", in the band — it does not."""
    await frozen_sensor(rig)
    await rig.advance(FROZEN_H * 3600 + 4 * 60, step=60)
    assert status(rig) == "no_live_reading"
    rig.hass.states.async_set(BOILER_ENTITIES[Signal.OUTDOOR], value, {"unit_of_measurement": "°C"})
    await rig.advance(10)
    assert (status(rig) == "holding") is holds
    assert (control_state(rig).state == "idle") is holds


async def test_an_mqtt_message_heard_for_the_signal_is_a_report(
    mqtt_rig: Rig, mqtt_client_mock: Any
) -> None:
    """I19.4: the OTGW firmware's outdoor value, an MQTT entity that writes only on a change; the
    same value sent again writes no state, but the plugin hears the message and counts it as the
    signal's report: still off at 5 h 58 min after it, heating at 6 h 02 min."""
    rig = mqtt_rig
    firmware = OtgwFirmware(rig.hass)
    read_back = await firmware.start()
    topic = f"{OTGW_TOP}/value/{OTGW_NODE}/Toutside"
    config = {
        "name": "Outside",
        "state_topic": topic,
        "unique_id": f"{OTGW_NODE}-Toutside",
        "unit_of_measurement": "°C",
        "device_class": "temperature",
    }
    async_fire_mqtt_message(
        rig.hass, f"homeassistant/sensor/{OTGW_NODE}/Toutside/config", json.dumps(config)
    )
    await rig.hass.async_block_till_done()
    async_fire_mqtt_message(rig.hass, topic, "25.0")
    await rig.hass.async_block_till_done()
    outdoor = er.async_get(rig.hass).async_get_entity_id("sensor", "mqtt", f"{OTGW_NODE}-Toutside")
    assert outdoor is not None
    entry_options = options(
        rig.zones,
        write_path="otgw_mqtt",
        mqtt_top=OTGW_TOP,
        mqtt_node=OTGW_NODE,
        gateway_id=None,
        confirmed_entity=read_back,
    )
    # The interface's topics in the boiler section too: the report times listen there.
    entry_options["boiler"] |= {
        "connection": "otgw_mqtt",
        "control_mode": "full",
        "mqtt_top": OTGW_TOP,
        "mqtt_node": OTGW_NODE,
    }
    entry_options["signals"]["outdoor"] = outdoor
    rig.outdoor_reported = False
    await set_up(rig, add_current_entry(rig, entry_options))
    await rig.switch(True)
    await rig.advance(130)
    assert status(rig) == "holding"
    # about 5 h 56 min after the value's first message, sent before the 130 s above
    await rig.advance(FROZEN_H * 3600 - 4 * 60 - 130, step=60)
    assert status(rig) == "holding"
    async_fire_mqtt_message(rig.hass, topic, "25.0")  # the same value again: no state written
    await rig.hass.async_block_till_done()
    await rig.advance(FROZEN_H * 3600 - 2 * 60, step=60)
    assert status(rig) == "holding"
    await rig.advance(4 * 60, step=60)
    assert status(rig) == "no_live_reading"
    assert control_state(rig).state == "heating"
    # Unloaded here, and MQTT's unsubscribe cooldown let run: no timer left behind.
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.advance(10)


# --- the end of a hold and what restarts it ------------------------------------------------


async def test_a_restart_while_holding_holds_again_once_the_recognition_period_ends(
    rig: Rig,
) -> None:
    """Nothing about the cut-off is stored: after a reload the state starts "not holding" and
    the readings at 25 °C bring it back — heating is not switched on meanwhile. The reload's
    unload hands back first, as it does today (its CH=1 is the hand-back's, not heating's)."""
    warm(rig)
    entry = await started(rig)
    sent = len(rig.gateway.calls)
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    # the lowest water temperature at its default (an entry stored by this version), CH=1, CS=0
    assert rig.gateway.calls[sent : sent + 3] == [
        ("setpoint", DEFAULT_LOWEST),
        ("ch", True),
        ("setpoint", 0.0),
    ]
    await rig.advance(300, step=10)
    await assert_holds(rig, sent + 3)


async def test_vts_stopped_and_the_cutoff_together_keep_heating_off(rig: Rig) -> None:
    """VT's "Stopped" (its zones off) while the cut-off holds: off, no hand-back; back to Auto,
    VT calling, still off — the cut-off holds."""
    warm(rig)
    await started(rig)
    sent = len(rig.gateway.calls)
    rig.zones.set(
        "living", "off", hvac_action="off", valve_open_percent=0, on_percent=0.0,
        specific_states={"hvac_off_reason": "hvac_off_central_mode"},
    )  # fmt: skip
    await rig.advance(60)
    assert not lit(rig.gateway.calls[sent:])
    assert ("setpoint", 0.0) not in rig.gateway.calls
    rig.zones.set("living", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    await rig.advance(60)
    await assert_holds(rig, sent)


async def test_a_circuit_run_by_other_automation_still_heats_under_the_cutoff(rig: Rig) -> None:
    """R3: a circuit asking through its entity (it may feed a tank) still gets heat on top of
    the cut-off as on top of VT: the reason ``circuit_asks``, the water at its need; once it stops
    asking, heating is off again under the cut-off."""
    from .test_control import FLOOR_ASKS, with_circuit

    warm(rig)
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    floor = {
        "id": "floor",
        "control": "separate",
        "max_flow": 45,
        "request_entity": FLOOR_ASKS,
        "needed_temperature": 40,
    }
    entry_options = with_circuit(rig, {}) | {
        "zones": [{"entity_id": rig.zones.entities["living"], "circuit": "main"}]
    }
    entry_options["circuits"].append(floor)
    await started(rig, entry_options)
    state = control_state(rig)
    assert state.state == "heating"
    assert "circuit_asks" in state.attributes["reasons"]
    assert lit(rig.gateway.calls)
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    sent = len(rig.gateway.calls)
    await rig.advance(60)
    await assert_holds(rig, sent)
