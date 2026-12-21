"""W40 (``docs/en/development/plans/plan-w40-outdoor-day-mean.md``, W40-D1 (a), W40-D2 (a) with
(a1), W40-D3 (a)): a rejected outdoor sensor stays out of the heating curve, at control's level,
in Home Assistant.

The sensor found stuck, or reading too warm, is left out of the curve. Where the weather entity is
then lost for over an hour, the curve follows the weather entity's own recorded day, never the bad
sensor's readings; and the finding is kept — through the check lapsing to "unknown" or "ok", a
restart and a reload — until the sensor itself moves 0.1 K (the stuck kind) or a check judged with
the weather fresh finds it good (the warm kind). What is asserted is what is written to the boiler
(the setpoint), the Control state's outdoor source and reasons, the repair issue, the alarm
"Control: outdoor sensor left out" and what the store keeps.

The check's finding is given the way the monitor's analysis leaves it (``analysed``): the real
analysis would judge a rig that has run minutes "unknown". Values are examples, no installation's:
a sensor stuck at 10 °C, a weather entity at −5 °C, its recorded day before at −7 °C.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import logging
import math
from dataclasses import replace
from typing import Any

import pytest
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator
from custom_components.vtherm_smart_boiler.core.curve import curve_of
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signal_check import OutdoorCheck, OutdoorStatus
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import WEATHER_ENTITY, analyse_now
from .test_alarms import register
from .test_control import (  # the rig fixture comes with them
    START,
    Rig,
    _refresh_with,
    add_current_entry,
    earned,
    options,
    outdoor_lost_issue,
    rig,  # noqa: F401
    seed_control,
    set_up,
)
from .test_control_mixing import MIXED, TARGET, devices, mixing_options
from .test_outdoor_cutoff_control import analysed, control_state, set_weather

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

HOUR_S = 3600.0
STUCK_C = 10.0  # the sensor's stuck value
WEATHER_C = -5.0  # the weather entity now
OLDER_C = -7.0  # the weather entity's recorded day before it was lost
ALARM = "alarm_outdoor_sensor_suspect"


def curve_at(outdoor: float) -> float:
    """The setpoint the rig's straight curve (slope 1) gives at ``outdoor``."""
    return round(curve_of(1.0, 0.0).flow(outdoor), 1)


def stuck(value: float = STUCK_C, hours: float = 13.0) -> OutdoorCheck:
    """The analysis' finding: stuck at ``value`` for ``hours`` (its tail's value and start)."""
    return OutdoorCheck(
        OutdoorStatus.STUCK,
        value - WEATHER_C,
        86400.0,
        stuck_value=value,
        stuck_since=START.timestamp() - hours * HOUR_S,
    )


def deviating(difference: float) -> OutdoorCheck:
    return OutdoorCheck(OutdoorStatus.DEVIATES, difference, 86400.0)


def verdict(status: OutdoorStatus, difference: float | None = 0.0) -> OutdoorCheck:
    return OutdoorCheck(status, difference, 86400.0)


def alarm(rig: Rig) -> str:
    return rig.state("binary_sensor", ALARM).state


def reasons(rig: Rig) -> list[str]:
    return control_state(rig).attributes["reasons"]


def source(rig: Rig) -> str:
    return control_state(rig).attributes["outdoor_source"]


def curve_outdoor(rig: Rig) -> float | None:
    return control_state(rig).attributes["curve_outdoor"]


def sensor_entity(rig: Rig) -> str:
    return options(rig.zones)["signals"]["outdoor"]


def kept(rig: Rig) -> dict[str, Any] | None:
    """What control's state keeps of the rejection (the store's ``outdoor_rejection``)."""
    assert rig.entry is not None
    return rig.entry.runtime_data.control.stored().get("outdoor_rejection")


def never_at(rig: Rig, outdoor: float, since: int = 0) -> None:
    """No setpoint written was the curve at ``outdoor`` — the sensor's stuck value."""
    assert curve_at(outdoor) not in rig.gateway.setpoints()[since:], outdoor


def stored_rejection(rig: Rig, **change: Any) -> dict[str, Any]:
    """A kept stuck rejection as control stores it, with the two entities it was judged by."""
    return {
        "sensor": sensor_entity(rig),
        "weather": WEATHER_ENTITY,
        "stuck_value": STUCK_C,
        "stuck_since": START.timestamp() - 13 * HOUR_S,
    } | change


async def left_out_rig(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    check: OutdoorCheck | None = None,
    *,
    weather: float | None = WEATHER_C,
    outdoor: float = STUCK_C,
    older: float | None = OLDER_C,
    gateway: bool = False,
    control: bool = True,
    weather_entity: bool = True,
    **control_options: Any,
) -> MockConfigEntry:
    """The sensor reads ``outdoor``, the weather entity ``weather``, with a recorded day of
    ``older`` before; the analysis says ``check`` (stuck at ``outdoor`` by default); control on,
    with ``control_options`` over the rig's."""
    rig.outdoor = outdoor
    rig.live()
    set_weather(rig, weather)
    if gateway:
        register(rig, rig.boiler.entity(Signal.OUTDOOR), "opentherm_gw")
    extra = {"weather": WEATHER_ENTITY} if weather_entity else {}
    entry = add_current_entry(rig, options(rig.zones, **control_options) | extra)
    await set_up(rig, entry)
    if older is not None:
        history = entry.runtime_data.history
        history.weather.prepend(Series([(START.timestamp() - 8 * HOUR_S, older)]))
    await analysed(rig, entry, monkeypatch, check or stuck(outdoor))
    if control:
        await rig.switch(True)
    return entry


# --- the stuck sensor, the weather entity lost ---------------------------------------------


async def test_a_stuck_sensor_with_the_weather_lost_follows_the_weathers_mean(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W40-D1 (a), W40-D3 (a): the sensor stuck at 10 °C, the weather entity at −5 °C. Lost, the
    last value holds for the hour — the setpoint as before —; then the curve follows the weather
    entity's recorded day (−7 °C), never 10 °C: the setpoint is the curve at that mean, the repair
    issue says the sensor is left out, the alarm is on all along. The check lapsing to "unknown"
    and to "ok" changes nothing; the weather back takes the curve at once and takes the issue
    away; the sensor's own change (0.1 K or more) takes it back."""
    entry = await left_out_rig(rig, monkeypatch)
    coordinator = entry.runtime_data
    await rig.advance(120)
    assert source(rig) == "weather"
    assert "outdoor_weather" in reasons(rig)
    assert "outdoor_sensor" not in reasons(rig)
    assert curve_outdoor(rig) == WEATHER_C
    assert rig.gateway.setpoints()[-1] == curve_at(WEATHER_C)
    assert alarm(rig) == "on"
    assert outdoor_lost_issue(rig) is None
    set_weather(rig, None)
    await rig.advance(400)
    assert source(rig) == "held"
    assert "outdoor_held" in reasons(rig)
    assert rig.gateway.setpoints()[-1] == curve_at(WEATHER_C)  # the water as before
    assert outdoor_lost_issue(rig) is None  # a short dropout tells nothing
    await rig.advance(600)
    issue = outdoor_lost_issue(rig)
    assert issue is not None
    assert issue.translation_key == "outdoor_lost_held_left_out"
    assert issue.translation_placeholders is not None
    assert issue.translation_placeholders["until"]
    assert issue.severity is ir.IssueSeverity.WARNING
    assert not issue.is_persistent
    assert alarm(rig) == "on"
    await rig.advance(2 * HOUR_S, step=60.0)
    assert source(rig) == "average_24h"
    assert "outdoor_average" in reasons(rig)
    mean = curve_outdoor(rig)
    assert mean is not None
    assert OLDER_C - 0.01 <= mean <= OLDER_C + 0.1  # the weather's day, not 10 °C
    assert rig.gateway.setpoints()[-1] == pytest.approx(curve_at(mean), abs=0.2)
    issue = outdoor_lost_issue(rig)
    assert issue is not None
    assert issue.translation_key == "outdoor_lost_average_24h_left_out"
    assert alarm(rig) == "on"
    held = rig.gateway.setpoints()[-1]
    for later in (verdict(OutdoorStatus.UNKNOWN, None), verdict(OutdoorStatus.OK, 0.0), None):
        assert coordinator.analysis is not None
        coordinator.analysis = replace(coordinator.analysis, outdoor=later)
        await rig.advance(310)  # the lapse: the sensor still reads its stuck value
        assert source(rig) == "average_24h"
        assert rig.gateway.setpoints()[-1] == held
        assert alarm(rig) == "on"
    never_at(rig, STUCK_C)
    set_weather(rig, WEATHER_C)
    await rig.advance(30)
    assert source(rig) == "weather"
    assert outdoor_lost_issue(rig) is None
    assert alarm(rig) == "on"  # the sensor is still left out
    never_at(rig, STUCK_C)
    rig.outdoor = 3.0  # it moves: the evidence it is alive
    await rig.advance(30)
    assert source(rig) == "sensor"
    assert alarm(rig) == "off"
    assert kept(rig) is None


async def test_a_warm_deviating_sensor_with_the_weather_lost_follows_the_weathers_mean(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W40-D2 (a): the sensor reads 7 K warmer than the weather entity (2 °C against −5 °C). With
    the weather fresh the colder of the two is used, as always — the weather's −5 °C; lost, the
    warm sensor stays out whatever the check then says, and after the hour the curve follows the
    weather's day, never 2 °C. The weather back and the check ok: it is judged good — the sensor
    carries the curve again and the alarm goes off."""
    entry = await left_out_rig(rig, monkeypatch, deviating(7.0), outdoor=2.0)
    coordinator = entry.runtime_data
    await rig.advance(120)
    assert source(rig) == "weather"
    assert alarm(rig) == "on"
    set_weather(rig, None)
    await rig.advance(2 * HOUR_S + 600, step=60.0)
    assert source(rig) == "average_24h"
    mean = curve_outdoor(rig)
    assert mean is not None
    assert OLDER_C - 0.01 <= mean <= OLDER_C + 0.1
    assert rig.gateway.setpoints()[-1] == pytest.approx(curve_at(mean), abs=0.2)
    assert alarm(rig) == "on"
    issue = outdoor_lost_issue(rig)
    assert issue is not None
    assert issue.translation_key == "outdoor_lost_average_24h_left_out"
    for later in (verdict(OutdoorStatus.OK, 1.0), verdict(OutdoorStatus.UNKNOWN, None)):
        assert coordinator.analysis is not None
        coordinator.analysis = replace(coordinator.analysis, outdoor=later)
        await rig.advance(310)  # still without the weather: nothing shows it good
        assert source(rig) == "average_24h"
        assert alarm(rig) == "on"
    never_at(rig, 2.0)
    coordinator.analysis = replace(coordinator.analysis, outdoor=verdict(OutdoorStatus.OK, 1.0))
    set_weather(rig, WEATHER_C)
    await rig.advance(30)  # a check judged with the weather fresh: ok
    assert source(rig) == "sensor"
    assert alarm(rig) == "off"
    assert outdoor_lost_issue(rig) is None


async def test_a_warm_deviating_sensor_colder_now_is_used_and_the_alarm_does_not_flicker(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the weather fresh the rule is today's, step by step: a sensor warmer on average but
    colder than the weather right now is used (−9 °C against −5 °C); warmer again, the weather
    is. The alarm says "left out" throughout — it follows the kept state, not the step."""
    await left_out_rig(rig, monkeypatch, deviating(7.0), outdoor=-9.0)
    await rig.advance(120)
    assert source(rig) == "sensor"
    assert curve_outdoor(rig) == -9.0
    assert alarm(rig) == "on"
    for value, used in ((2.0, "weather"), (-9.0, "sensor"), (2.0, "weather"), (-6.0, "sensor")):
        rig.outdoor = value
        await rig.advance(60)
        assert source(rig) == used, value
        assert alarm(rig) == "on", value
    never_at(rig, 2.0)


async def test_a_sensor_reading_colder_than_the_weather_is_used_and_raises_no_alarm(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W40-D3 (a): 7 K colder than the weather entity (−12 °C against −5 °C): the curve uses it,
    as today, so nothing is left out — the weather lost too, the sensor carries the curve, no
    stand-in, no repair issue, the alarm off. The hidden "Outdoor sensor problem" is not this
    alarm's."""
    await left_out_rig(rig, monkeypatch, deviating(-7.0), outdoor=-12.0)
    await rig.advance(120)
    assert source(rig) == "sensor"
    assert alarm(rig) == "off"
    set_weather(rig, None)
    await rig.advance(2 * HOUR_S, step=60.0)
    assert source(rig) == "sensor"
    assert curve_outdoor(rig) == -12.0
    assert rig.gateway.setpoints()[-1] == curve_at(-12.0)
    assert outdoor_lost_issue(rig) is None
    assert alarm(rig) == "off"


@pytest.mark.parametrize("lost", ["unavailable", "stale", "absent"])
@pytest.mark.parametrize("kind", ["stuck", "warm"])
async def test_each_way_the_weather_is_lost_leaves_the_sensor_out(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, lost: str, kind: str
) -> None:
    """The weather entity unavailable, stale past its own age limit (30 min), or gone from Home
    Assistant: the same outcome for a stuck sensor and for a warm one — after the hour the
    weather's recorded day, the repair issue's left-out text, the alarm on, and never the
    sensor's value."""
    sensor_value = STUCK_C if kind == "stuck" else 2.0
    check = stuck() if kind == "stuck" else deviating(7.0)
    entry = await left_out_rig(rig, monkeypatch, check, outdoor=sensor_value)
    await rig.advance(120)
    if lost == "unavailable":
        set_weather(rig, None)
    elif lost == "stale":
        earned(entry, {"weather": 1800.0})  # its own age limit; no report comes again
    else:
        rig.hass.states.async_remove(WEATHER_ENTITY)
    await rig.advance(3 * HOUR_S, step=60.0)
    assert source(rig) == "average_24h"
    mean = curve_outdoor(rig)
    assert mean is not None
    assert mean < 0.0  # the weather's day (about −7 °C), not the sensor's
    assert rig.gateway.setpoints()[-1] == pytest.approx(curve_at(mean), abs=0.2)
    never_at(rig, sensor_value)
    issue = outdoor_lost_issue(rig)
    assert issue is not None
    assert issue.translation_key == "outdoor_lost_average_24h_left_out"
    assert alarm(rig) == "on"


async def test_without_a_weather_entity_the_sensor_is_used_as_today(rig: Rig) -> None:
    """No weather entity set: nothing to check the sensor with, no finding to keep — a sensor
    reading 10 °C carries the curve, no stand-in, no issue."""
    rig.outdoor = STUCK_C
    rig.live()
    entry = add_current_entry(rig, options(rig.zones))
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(2 * HOUR_S, step=60.0)
    assert source(rig) == "sensor"
    assert curve_outdoor(rig) == STUCK_C
    assert rig.gateway.setpoints()[-1] == curve_at(STUCK_C)
    assert outdoor_lost_issue(rig) is None
    assert kept(rig) is None


async def test_a_sound_sensor_is_never_left_out(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """An "ok" check and a sensor close to the weather: nothing is kept, nothing changes from
    today — the sensor carries the curve, the alarm is off."""
    await left_out_rig(rig, monkeypatch, verdict(OutdoorStatus.OK, 0.5), outdoor=-4.5)
    await rig.advance(2 * HOUR_S, step=60.0)
    assert source(rig) == "sensor"
    assert alarm(rig) == "off"
    assert kept(rig) is None


async def test_the_sensor_left_out_without_a_reading_of_its_own_follows_the_weather(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W40-D2 (a), fact 3: the stuck sensor has no reading right now (unavailable), the weather
    entity lost too: after the hour the weather's day — not "no sensor, no reason to say why",
    and not the cold-day value while there is a mean."""
    await left_out_rig(rig, monkeypatch)
    await rig.advance(120)
    rig.outdoor = None  # type: ignore[assignment]
    set_weather(rig, None)
    await rig.advance(2 * HOUR_S, step=60.0)
    assert source(rig) == "average_24h"
    mean = curve_outdoor(rig)
    assert mean is not None
    assert OLDER_C - 0.01 <= mean <= OLDER_C + 0.1
    issue = outdoor_lost_issue(rig)
    assert issue is not None
    assert issue.translation_key == "outdoor_lost_average_24h_left_out"
    assert kept(rig) is not None  # no reading ends nothing
    rig.outdoor = STUCK_C  # back, still the same value: still left out
    await rig.advance(60)
    assert source(rig) == "average_24h"
    never_at(rig, STUCK_C)


@pytest.mark.parametrize("recorded", ["empty", "two_hours"])
async def test_too_little_of_the_weather_recorded_is_the_cold_day(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, recorded: str
) -> None:
    """A fresh install, or the history's copy lost at a restart: the weather entity's record under
    6 hours — the sensor's own, however long, makes up for none of it. After the hour the cold-day
    value, the cold-day left-out text, the fallback water (the curve at its design point, hotter
    than any curve at 10 °C), and still never the sensor."""
    entry = await left_out_rig(rig, monkeypatch, older=None)
    history = entry.runtime_data.history
    history.signals[Signal.OUTDOOR].prepend(Series([(START.timestamp() - 20 * HOUR_S, STUCK_C)]))
    history.weather = Series()
    if recorded == "two_hours":
        history.weather = Series([(START.timestamp() - 2 * HOUR_S, OLDER_C)])
    await rig.advance(120)
    set_weather(rig, None)
    await rig.advance(3 * HOUR_S, step=60.0)
    state = control_state(rig)
    assert state.state == "fallback"
    assert source(rig) == "cold_day"
    assert "outdoor_unknown" in state.attributes["reasons"]
    assert curve_outdoor(rig) is None
    assert rig.gateway.setpoints()[-1] > curve_at(STUCK_C)
    never_at(rig, STUCK_C)
    issue = outdoor_lost_issue(rig)
    assert issue is not None
    assert issue.translation_key == "outdoor_lost_cold_day_left_out"
    assert issue.translation_placeholders is not None
    assert issue.translation_placeholders["cold_day_outdoor"] == "−15 °C"
    assert alarm(rig) == "on"


async def test_a_day_later_the_mean_is_held_and_a_weather_reading_ends_it(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The weather lost for a day and more: the mean taken after the hour stays held, whatever
    the sensor does not do; the weather entity back takes the curve at once — the left-out sensor
    never does."""
    await left_out_rig(rig, monkeypatch)
    await rig.advance(60)
    set_weather(rig, None)
    await rig.advance(2 * HOUR_S, step=60.0)
    assert source(rig) == "average_24h"
    held = curve_outdoor(rig)
    assert held is not None
    assert held < 0.0
    await rig.advance(24 * HOUR_S, step=300.0)  # a day later: the same, held
    assert source(rig) == "average_24h"
    assert curve_outdoor(rig) == held
    never_at(rig, STUCK_C)
    set_weather(rig, -3.0)
    await rig.advance(30)
    assert source(rig) == "weather"


# --- control off and on, the mixed circuit -----------------------------------------------------


async def test_the_state_is_followed_with_control_off_and_the_first_setpoint_is_not_the_sensors(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The kept state follows every control step, control on or off (the cut-off runs with it
    off): switched off, the weather is lost, the sensor still stuck — the curve's source is not
    the sensor, whatever the check then says; switched on, the first setpoint written is not the
    curve at the stuck value."""
    entry = await left_out_rig(rig, monkeypatch, control=False)
    coordinator = entry.runtime_data
    await rig.advance(120)
    set_weather(rig, None)
    assert coordinator.analysis is not None
    unknown = verdict(OutdoorStatus.UNKNOWN, None)
    coordinator.analysis = replace(coordinator.analysis, outdoor=unknown)  # the lapse
    await rig.advance(2 * HOUR_S, step=60.0)
    assert rig.gateway.calls == []  # control is off: nothing written
    assert kept(rig) is not None  # the finding followed every step
    await rig.switch(True)
    await rig.advance(60)
    assert rig.gateway.setpoints()
    never_at(rig, STUCK_C)
    assert rig.gateway.setpoints()[0] == pytest.approx(curve_at(OLDER_C), abs=0.3)
    assert source(rig) == "average_24h"


async def test_a_mixed_circuit_follows_the_weathers_mean_not_the_stuck_sensor(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A mixed circuit on a curve of its own reads the same effective outdoor value: with the
    sensor left out and the weather lost, its target (the controller's entity) is the curve at
    the weather's day — warmer water than any curve at 10 °C — never that of the stuck value."""
    rig.zones.add("bath", hvac_action="heating", valve_open_percent=60, on_percent=0.6)
    writes = devices(rig.hass)
    rig.outdoor = STUCK_C
    rig.live()
    set_weather(rig, WEATHER_C)
    mixed = mixing_options(rig, "target", mixing_target="curve", mixing_slope=0.5)
    entry = add_current_entry(rig, mixed | {"weather": WEATHER_ENTITY})
    await set_up(rig, entry)
    entry.runtime_data.history.weather.prepend(Series([(START.timestamp() - 8 * HOUR_S, OLDER_C)]))
    await analysed(rig, entry, monkeypatch, stuck())
    await rig.switch(True)
    await rig.advance(120)
    set_weather(rig, None)
    for _ in range(24):  # two hours, the mixed water's sensor reporting on
        attributes = {"unit_of_measurement": "°C", "device_class": "temperature"}
        rig.hass.states.async_set(MIXED, "29.0", attributes, force_update=True)
        await rig.advance(300, step=60.0)
    assert source(rig) == "average_24h"
    floor_curve = curve_of(0.5, 0.0)
    targets = [value for entity, value in writes if entity == TARGET]
    assert targets
    assert targets[-1] == pytest.approx(floor_curve.flow(OLDER_C), abs=1.5)
    assert targets[-1] > floor_curve.flow(STUCK_C) + 3.0
    never_at(rig, STUCK_C)


# --- the kept state through a restart and a reload -----------------------------------------


async def restarted(
    rig: Rig,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    control: dict[str, Any],
    *,
    weather: float | None = WEATHER_C,
    outdoor: float = STUCK_C,
    weather_entity: bool = True,
    analysis: bool = False,
    older: float | None = OLDER_C,
) -> MockConfigEntry:
    """The entry set up over the control store an earlier run left. By default no analysis runs
    (the class's own is replaced): control starts with none, as after a restart before the first
    one."""
    rig.outdoor = outdoor
    rig.live()
    set_weather(rig, weather)
    extra = {"weather": WEATHER_ENTITY} if weather_entity else {}
    entry = add_current_entry(rig, options(rig.zones) | extra)
    seed_control(hass_storage, entry, control)
    if not analysis:

        async def no_analysis(*_args: Any) -> None:
            return None

        monkeypatch.setattr(SmartBoilerCoordinator, "async_run_analysis", no_analysis)
    await set_up(rig, entry)
    if older is not None:
        entry.runtime_data.history.weather.prepend(
            Series([(START.timestamp() - 8 * HOUR_S, older)])
        )
    return entry


@pytest.mark.parametrize("state", ["weather", "held", "average_24h"])
async def test_a_restart_keeps_the_sensor_out_before_and_after_the_first_analysis(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    """The control store holds a stuck finding at 10 °C. Restarted with the weather entity
    carrying the curve, or lost with the last value held, or lost with an average already taken:
    before the first analysis the sensor is still left out — its 10 °C is never the curve —, and
    the first analysis (which says "unknown": a rig of minutes) changes nothing; the repair issue
    comes back with its left-out text where a stand-in serves."""
    now = START.timestamp()
    outdoor = {
        "weather": None,
        "held": {
            "average": 8.0,
            "effective": WEATHER_C,
            "source": "held",
            "updated_at": now - 600.0,
        },
        "average_24h": {
            "average": 8.0,
            "effective": -6.0,
            "source": "average_24h",
            "updated_at": now - 2 * HOUR_S,
        },
    }[state]
    control = {"outdoor_rejection": stored_rejection(rig)}
    if outdoor is not None:
        control["outdoor"] = outdoor
    original = SmartBoilerCoordinator.async_run_analysis
    weather = WEATHER_C if state == "weather" else None
    entry = await restarted(rig, hass_storage, monkeypatch, control, weather=weather)
    coordinator = entry.runtime_data
    assert coordinator.analysis is None  # no analysis yet
    await rig.switch(True)
    await rig.advance(120)
    expected, mean = {
        "weather": ("weather", WEATHER_C),
        "held": ("held", WEATHER_C),
        "average_24h": ("average_24h", -6.0),
    }[state]
    assert source(rig) == expected
    assert curve_outdoor(rig) == mean
    assert rig.gateway.setpoints()[-1] == curve_at(mean)
    assert alarm(rig) == "on"
    assert kept(rig) is not None
    monkeypatch.setattr(SmartBoilerCoordinator, "async_run_analysis", original)
    await analyse_now(coordinator)  # the first analysis judges the rig "unknown"
    assert coordinator.analysis is not None
    await rig.advance(310)
    assert source(rig) == expected
    assert curve_outdoor(rig) == mean
    assert alarm(rig) == "on"
    assert kept(rig) is not None
    if state == "weather":
        assert outdoor_lost_issue(rig) is None
    else:
        await rig.advance(1200, step=60.0)
        issue = outdoor_lost_issue(rig)
        assert issue is not None
        assert issue.translation_key == f"outdoor_lost_{state}_left_out"
    if state == "held":
        await rig.advance(HOUR_S, step=60.0)
        assert source(rig) == "average_24h"
        mean_now = curve_outdoor(rig)
        assert mean_now is not None
        assert OLDER_C - 0.01 <= mean_now <= OLDER_C + 0.1
    if state == "average_24h":
        await rig.advance(HOUR_S, step=60.0)
        assert curve_outdoor(rig) == -6.0  # held until a reading returns
    never_at(rig, STUCK_C)


async def test_a_reload_keeps_the_rejection_and_the_weathers_mean(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An options save that changes no entity (a reload): the finding is kept with the curve's
    outdoor mean — the sensor is not taken back by the new run's first steps, nor by its first
    analysis."""
    entry = await left_out_rig(rig, monkeypatch)
    await rig.advance(120)
    set_weather(rig, None)
    await rig.advance(2 * HOUR_S, step=60.0)
    before = kept(rig)
    assert before is not None
    assert before["stuck_value"] == STUCK_C
    assert before["sensor"] == sensor_entity(rig)
    assert before["weather"] == WEATHER_ENTITY
    assert source(rig) == "average_24h"
    mean = curve_outdoor(rig)
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(120)
    assert kept(rig) == before
    assert source(rig) == "average_24h"
    assert curve_outdoor(rig) == mean
    never_at(rig, STUCK_C)
    assert alarm(rig) == "on"


async def test_a_control_store_from_before_this_change_starts_as_today(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """No rejection in the store: the sensor carries the curve as it always did, nothing is kept
    until the analysis says so."""
    entry = await restarted(rig, hass_storage, monkeypatch, {"controlling": False})
    await rig.switch(True)
    await rig.advance(120)
    assert source(rig) == "sensor"
    assert curve_outdoor(rig) == STUCK_C
    assert alarm(rig) == "off"
    assert kept(rig) is None
    assert "outdoor_rejection" not in entry.runtime_data.control.stored()


@pytest.mark.parametrize(
    "raw",
    [
        "stuck",
        ["stuck_value", 10.0],
        5,
        True,
        {"kind": "stuck"},
        {"sensor": "x", "weather": "y", "kind": "stuck"},
        {"stuck_value": 10.0, "stuck_since": 1.0},  # no entities it was judged by
        {"sensor": "x", "weather": "y", "stuck_value": "10", "stuck_since": 1.0},
        {"sensor": "x", "weather": "y", "stuck_value": True, "stuck_since": 1.0},
        {"sensor": "x", "weather": "y", "stuck_value": math.nan, "stuck_since": 1.0},
        {"sensor": "x", "weather": "y", "stuck_value": math.inf, "stuck_since": 1.0},
        # W40, the code's critique: a stuck value whose time is missing, text, NaN or infinite is
        # kept, counted from now (test_a_stuck_value_whose_time_cannot_be_read_is_kept_from_now)
        {"sensor": "x", "weather": "y", "stuck_value": None, "stuck_since": 1.0},
        {"sensor": "x", "weather": "y", "stuck_since": 1.0},  # a time without its value
        # A warm time that cannot be read keeps the warm kind, counted from now
        # (tests/core/test_signal_check.py, test_a_warm_time_that_cannot_be_read_…).
        {"sensor": 5, "weather": ["w"], "stuck_value": 10.0, "stuck_since": 1.0},
    ],
    ids=str,
)
async def test_a_stored_rejection_of_a_wrong_shape_is_dropped_and_logged(
    rig: Rig,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    raw: Any,
) -> None:
    """Whatever shape the stored finding has, control starts (no crash, no hand-back), logs the
    unreadable field, goes on as today — the sensor carries the curve — and the first analysis
    judges again: stuck, it is left out again."""
    original = SmartBoilerCoordinator.async_run_analysis
    if isinstance(raw, dict) and raw.get("sensor") == "x":
        raw = {**raw, "sensor": sensor_entity(rig), "weather": WEATHER_ENTITY}
    with caplog.at_level(logging.WARNING):
        entry = await restarted(rig, hass_storage, monkeypatch, {"outdoor_rejection": raw})
    assert any("outdoor_rejection" in record.getMessage() for record in caplog.records)
    await rig.switch(True)
    await rig.advance(120)
    assert source(rig) == "sensor"
    assert kept(rig) is None
    assert ("setpoint", 0.0) not in rig.gateway.calls
    assert rig.gateway.setpoints()[-1] == curve_at(STUCK_C)
    monkeypatch.setattr(SmartBoilerCoordinator, "async_run_analysis", original)
    await analysed(rig, entry, monkeypatch, stuck())  # the first analysis: stuck
    await rig.advance(310)
    assert source(rig) == "weather"
    assert kept(rig) is not None
    assert alarm(rig) == "on"


async def test_a_stored_time_later_than_now_counts_from_now(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The wall clock was set back (PB-28): the stored start of the tail is a day ahead. The
    rejection is kept, counted from now."""
    later = START.timestamp() + 86400.0
    control = {"outdoor_rejection": stored_rejection(rig, stuck_since=later)}
    await restarted(rig, hass_storage, monkeypatch, control)
    await rig.switch(True)
    await rig.advance(120)
    assert source(rig) == "weather"
    stored = kept(rig)
    assert stored is not None
    assert stored["stuck_value"] == STUCK_C
    assert stored["stuck_since"] <= START.timestamp() + 300.0


# --- the settings --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("case", "change", "weather_entity", "used", "stays"),
    [
        ("the same entities", {}, True, "weather", True),
        ("the outdoor sensor changed", {"sensor": "sensor.another_outdoor"}, True, "sensor", False),
        ("the weather entity removed", {}, False, "sensor", False),
        ("the weather entity changed", {"weather": "weather.other_home"}, True, "weather", True),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
async def test_the_stuck_rejection_follows_the_settings(
    rig: Rig,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    case: str,
    change: dict[str, str],
    weather_entity: bool,
    used: str,
    stays: bool,
) -> None:
    """W40-D2 (a), with (a1): the stuck kind is dropped where the outdoor sensor's entity changed
    (another sensor) or the weather entity was removed (nothing left to check one with: used as
    today); it is kept where the weather entity changed to another — it says nothing about the
    weather entity — and then names the new one."""
    control = {"outdoor_rejection": stored_rejection(rig, **change)}
    await restarted(rig, hass_storage, monkeypatch, control, weather_entity=weather_entity)
    await rig.switch(True)
    await rig.advance(120)
    assert source(rig) == used, case
    stored = kept(rig)
    assert (stored is not None) is stays, case
    if stays:
        assert stored is not None
        assert stored["stuck_value"] == STUCK_C
        assert stored["sensor"] == sensor_entity(rig)
        assert stored["weather"] == WEATHER_ENTITY
    assert alarm(rig) == ("on" if stays else "off") if weather_entity else True


@pytest.mark.parametrize(
    ("change", "used", "stays"),
    [
        ({}, "weather", True),
        ({"weather": "weather.other_home"}, "sensor", False),
        ({"sensor": "sensor.another_outdoor"}, "sensor", False),
    ],
    ids=["same", "weather_changed", "sensor_changed"],
)
async def test_the_warm_rejection_follows_the_settings(
    rig: Rig,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    change: dict[str, str],
    used: str,
    stays: bool,
) -> None:
    """The warm kind was judged against the old weather entity: dropped with it, and with the
    sensor's entity. With the weather fresh at −5 °C and the sensor at 10 °C, a kept warm finding
    uses the colder one (the weather); dropped, the sensor carries the curve as today."""
    warm = {
        "sensor": sensor_entity(rig),
        "weather": WEATHER_ENTITY,
        "warm_since": START.timestamp() - HOUR_S,
    } | change
    await restarted(rig, hass_storage, monkeypatch, {"outdoor_rejection": warm})
    await rig.switch(True)
    await rig.advance(120)
    assert source(rig) == used
    assert (kept(rig) is not None) is stays


async def test_a_changed_weather_entity_keeps_the_stuck_kind_and_drops_the_warm_one(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """(a1): both kinds were kept against another weather entity: the stuck one stays, the warm
    one is gone — and what is stored names the new entity and holds no warm time."""
    both = stored_rejection(
        rig, weather="weather.other_home", warm_since=START.timestamp() - HOUR_S
    )
    await restarted(rig, hass_storage, monkeypatch, {"outdoor_rejection": both})
    await rig.switch(True)
    await rig.advance(120)
    stored = kept(rig)
    assert stored is not None
    assert stored["weather"] == WEATHER_ENTITY
    assert stored["stuck_value"] == STUCK_C
    assert "warm_since" not in stored
    assert source(rig) == "weather"


# --- wrong and missing readings ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("state", "unit"),
    [
        ("unknown", "°C"),
        ("unavailable", "°C"),
        ("abc", "°C"),
        ("", "°C"),
        ("nan", "°C"),
        ("inf", "°C"),
        ("61.0", "°C"),  # past the plausible range, −60…60 °C
        ("-61.0", "°C"),
        ("35.0", "%"),  # a unit that is no temperature
    ],
    ids=str,
)
async def test_a_sensor_reading_that_is_no_reading_neither_changes_nor_ends_the_rejection(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, state: str, unit: str
) -> None:
    """Wrong or missing, the reading is none: the kept finding is as it was — also once the sensor
    reports its stuck value again."""
    await left_out_rig(rig, monkeypatch)
    await rig.advance(120)
    before = kept(rig)
    assert before is not None
    rig.outdoor_reported = False
    await _refresh_with(rig, Signal.OUTDOOR, state, unit)
    await rig.advance(600)
    assert kept(rig) == before
    assert source(rig) != "sensor"
    assert alarm(rig) == "on"
    rig.hass.states.async_set(sensor_entity(rig), "10.0", {"unit_of_measurement": "°C"})
    await rig.advance(60)
    assert kept(rig) == before
    assert source(rig) != "sensor"
    never_at(rig, STUCK_C)


async def test_the_same_temperature_in_another_unit_is_no_change(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The entity moves from °C to °F: 10 °C as 50 °F is the same reading, read in °C — no change
    of 0.1 K, so the finding is kept."""
    await left_out_rig(rig, monkeypatch)
    await rig.advance(120)
    before = kept(rig)
    assert before is not None
    rig.outdoor_reported = False
    rig.hass.states.async_set(sensor_entity(rig), "50.0", {"unit_of_measurement": "°F"})
    await rig.advance(300)
    assert kept(rig) == before
    assert source(rig) != "sensor"
    never_at(rig, STUCK_C)


@pytest.mark.parametrize(
    ("gateway", "stuck_at", "reading", "ends"),
    [
        # A gateway's 0.0 after a far reading is its reset: no reading, nothing ends.
        (True, 10.0, "0.0", False),
        # The same 0.0 on another path is a real reading, 10 K from the stuck value: it ends.
        (False, 10.0, "0.0", True),
        # W40, the code's critique ("a gateway's 0 is no evidence"): near 0 °C the gateway's zero
        # rule takes an exact 0.0 for a real reading (``GatewayOutdoor``), but a reading of
        # exactly 0.0 on a gateway path neither ends the stuck kind nor counts as a move away
        # from the stuck value: stuck at 0.3 °C and at 1.5 °C, the finding is kept.
        (True, 0.3, "0.0", False),
        (True, 1.5, "0.0", False),
        # The same 0.0 on another path is a real reading, 0.3 and 1.5 K from the stuck value.
        (False, 0.3, "0.0", True),
        (False, 1.5, "0.0", True),
        (False, 0.3, "0.25", False),  # 0.05 K from the stuck value, under the band: kept
    ],
    ids=[
        "gateway_reset",
        "other_path",
        "gateway_near_zero",
        "gateway_1_5_near_zero",
        "other_near_zero",
        "other_1_5_zero",
        "inside_band",
    ],
)
async def test_the_gateways_zero_is_no_reading_where_it_is_a_reset(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    gateway: bool,
    stuck_at: float,
    reading: str,
    ends: bool,
) -> None:
    await left_out_rig(rig, monkeypatch, stuck(stuck_at), outdoor=stuck_at, gateway=gateway)
    await rig.advance(120)
    assert kept(rig) is not None
    rig.outdoor_reported = False
    await _refresh_with(rig, Signal.OUTDOOR, reading, "°C")
    await rig.advance(120)
    assert (kept(rig) is None) is ends
    assert (source(rig) == "sensor") is ends


@pytest.mark.parametrize(
    "attributes",
    [
        {},  # the temperature missing
        {"temperature": "abc", "temperature_unit": "°C"},
        {"temperature": "nan", "temperature_unit": "°C"},
        {"temperature": None, "temperature_unit": "°C"},
        {"temperature": 150.0, "temperature_unit": "°C"},  # past any plausible value
    ],
    ids=str,
)
async def test_a_weather_entity_without_a_usable_temperature_leaves_the_sensor_out_anyway(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, attributes: dict[str, Any]
) -> None:
    """The weather entity reads, but its temperature is missing, text, NaN or out of range: read
    as the weather path reads it — whatever that is, the stuck sensor does not return, nothing is
    handed back, and the kept finding stands."""
    await left_out_rig(rig, monkeypatch)
    await rig.advance(120)
    rig.hass.states.async_set(WEATHER_ENTITY, "cloudy", attributes)
    await rig.advance(2 * HOUR_S, step=60.0)
    assert source(rig) != "sensor"
    never_at(rig, STUCK_C)
    assert ("setpoint", 0.0) not in rig.gateway.calls
    assert kept(rig) is not None
    assert alarm(rig) == "on"


async def test_a_weather_temperature_in_fahrenheit_is_read_in_celsius(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """23 °F is −5 °C: the weather carries the curve at −5 °C, the sensor stays out."""
    await left_out_rig(rig, monkeypatch, weather=None)
    rig.hass.states.async_set(
        WEATHER_ENTITY, "cloudy", {"temperature": 23.0, "temperature_unit": "°F"}
    )
    await rig.advance(120)
    assert source(rig) == "weather"
    assert curve_outdoor(rig) == pytest.approx(-5.0, abs=0.06)
    never_at(rig, STUCK_C)


async def test_the_issue_does_not_outlive_control(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The stand-in's repair issue is told only while control holds the boiler: switched off, it
    goes — the finding itself is kept."""
    await left_out_rig(rig, monkeypatch)
    await rig.advance(120)
    set_weather(rig, None)
    await rig.advance(2 * HOUR_S, step=60.0)
    assert outdoor_lost_issue(rig) is not None
    await rig.switch(False)
    await rig.advance(30)
    assert outdoor_lost_issue(rig) is None
    assert kept(rig) is not None
