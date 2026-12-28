"""W21 (``plan-w21-vt-safety-warning.md``, "Tests"): the plugin's alarm about the outdoor sensor,
before and after VT's safety mode, through Home Assistant — VT's thermostats as the harness hands
them over (``FakeZones``), VT's safety event, the monitor's alarm and its repair issue.

The alarm ``alarm_outdoor_silent`` (a warning) and the issue ``vt_outdoor_silent_<entry id>``
(placeholders ``entity``, ``since``, ``rooms``; "–" where there is none) follow the rule of
``core.vt_safety`` (its own tests: ``tests/core/test_vt_safety.py``): each room by its own outdoor
clock, **cut** (VT's "start", or off with its safety reason; the clock past the delay, past 1.5
times it where the sensor still reads) or **early** (the sensor gone for half the delay, the room
heating at a duty VT will cut). The real VT is in ``test_vendor_vt_safety.py``.

What must not change: the commands to the boiler. The alarm is information only — the same day
with the alarm on and off gives the same commands, on the water path and on a relay, and an error
inside the rule changes none.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import logging
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler import vtherm_link
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.alarms import (
    HELD,
    NO_ZONE_DATA,
    UNKNOWN_HOLD_S,
    UNKNOWN_INPUT,
    Alarm,
    AlarmKind,
)
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics

from .harness import FakeZoneThermostat, restart_entry
from .test_control import (  # the rig fixture comes with them
    Rig,
    add_entry,
    options,
    outdoor_lost_issue,
    rig,  # noqa: F401
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

MINUTE = 60.0
HOUR = 3600.0
DELAY_MIN = 60.0  # VT's default safety delay
DELAY = DELAY_MIN * MINUTE
SENSOR = "sensor.fake_vt_outdoor"
OTHER_SENSOR = "sensor.fake_vt_outdoor_other"
CELSIUS = {"unit_of_measurement": "°C", "device_class": "temperature"}
ALARM = "alarm_outdoor_silent"
KEY = "vt_outdoor_silent"
LIVING_NAME = "fake living"
SAFETY_OFF = "hvac_off_safety_detection"
OUTDOOR_CLOCK = "last_ext_temperature_measure"
OVER_SWITCH = "thermostat_over_switch"
OVER_VALVE = "thermostat_over_valve"
OVER_CLIMATE = "thermostat_over_climate"
KEEP = object()  # a value left as it is
ABSENT = object()  # a member VT does not give


class Bench:
    """VT's rooms as this test file sets them: each room's type, safety settings, outdoor sensor
    and outdoor clock (VT's ``last_ext_temperature_measure``, which the harness's thermostat gives
    as a member and rebuilds at every set — kept here and put back each time)."""

    def __init__(self, rig: Rig) -> None:
        self.rig = rig
        self.clocks: dict[str, Any] = {}

    def room(
        self,
        zone: str = "living",
        *,
        kind: str = OVER_SWITCH,
        delay: object = DELAY_MIN,
        minimum: object = 0.5,
        cycle: object = 5,
        sensor: object = SENSOR,
        clock: object = KEEP,
        **show: Any,
    ) -> None:
        """A room over ``kind`` with these settings (``None``: the setting is missing), shown as
        ``show`` says (``state``, ``duty``, ``action``, ``reason``, ``specific``, other
        attributes)."""
        zones = self.rig.zones
        if zone not in zones.thermostats:
            zones.add(zone, hvac_action="idle")
        zones.configure(
            zone,
            thermostat_type=kind,
            safety_delay_min=delay,
            safety_min_on_percent=minimum,
            cycle_min=cycle,
            external_temperature_sensor_entity_id=sensor,
        )
        self.show(zone, **show)
        if clock is not KEEP:
            self.clocks[zone] = clock
            self.put(zone)

    def show(
        self,
        zone: str = "living",
        *,
        state: str = "heat",
        duty: float | None = 0.6,
        action: str = "heating",
        reason: str | None = None,
        specific: dict[str, Any] | None = None,
        **attributes: Any,
    ) -> None:
        """The room as VT shows it now (the clock put back after)."""
        specifics = dict(specific or {})
        if reason is not None:
            specifics["hvac_off_reason"] = reason
        self.rig.zones.set(
            zone,
            state,
            hvac_action=action,
            on_percent=duty,
            specific_states=specifics,
            **attributes,
        )
        self.put(zone)

    def put(self, zone: str) -> None:
        members = self.rig.zones.thermostats[zone].members
        clock = self.clocks.get(zone, ABSENT)
        if clock is ABSENT:
            members.pop(OUTDOOR_CLOCK, None)
        else:
            members[OUTDOOR_CLOCK] = clock

    def clock(self, value: object, *zones: str) -> None:
        for zone in zones or tuple(self.rig.zones.thermostats):
            self.clocks[zone] = value
            self.put(zone)

    def start(self, zone: str = "living") -> None:
        """VT's safety event "start" for a room."""
        self.rig.zones.vt_event(zone, "safety", True)

    def reload(self, zone: str = "living", *, duty: object = KEEP) -> None:
        """VT reloads the thermostat: it hands a new one over (another serial), driven as the
        room was last shown — its duty not known yet where ``duty`` is ``None`` — and, as VT sets
        its clocks to "now", the outdoor clock too."""
        zones = self.rig.zones
        zones.stop(zone)
        zones.thermostats[zone] = replace(
            zones.thermostats[zone], settings=dict(zones.thermostats[zone].settings), members={}
        )
        state, values = zones.last[zone]
        if duty is not KEEP:
            values = values | {"on_percent": duty}
        zones.last[zone] = (state, values)
        zones.hand(zone)
        self.clocks[zone] = stamp(self.rig, 0.0)
        self.put(zone)


def stamp(rig: Rig, age: float) -> datetime:
    """A VT clock ``age`` seconds old: a time with a time zone."""
    return dt_util.utcnow() - timedelta(seconds=age)


@pytest.fixture
def bench(rig: Rig) -> Bench:
    return Bench(rig)


def sensor(rig: Rig, state: str = "5.0", name: str = SENSOR) -> None:
    rig.hass.states.async_set(name, state, CELSIUS)


async def refresh(rig: Rig) -> None:
    assert rig.entry is not None
    await rig.entry.runtime_data.async_refresh()
    await rig.hass.async_block_till_done()


async def jump(rig: Rig, seconds: float) -> None:
    """Time passes in one step — the monitor takes one look at the end, not each 30 s: the rule's
    boundaries are in seconds of its own clocks."""
    rig.freezer.tick(seconds)
    rig.live()
    await refresh(rig)


async def house(rig: Rig, bench: Bench, *, control: bool = False, **living: Any) -> None:
    """The living room as ``living`` says (a duty of 60 %, its clock fresh), the sensor reading;
    the entry set up — control off, only the monitor, unless ``control`` — and settled."""
    sensor(rig)
    living.setdefault("clock", stamp(rig, 0.0))
    bench.room("living", **living)
    entry_options = options(rig.zones)
    if not control:
        entry_options.pop("control")
    await set_up(rig, add_entry(rig, entry_options))
    await rig.advance(30)


async def lose(
    rig: Rig, bench: Bench, state: str = "unavailable", *zones: str, clock: object = KEEP
) -> None:
    """The outdoor sensor goes — its state ``state`` (or none at all: ``"missing"``) — and every
    room's outdoor clock is that moment (VT passes the unavailable reading over: its clock is the
    last real value's), looked at once, at that very moment."""
    if state == "missing":
        rig.hass.states.async_remove(SENSOR)
    else:
        sensor(rig, state)
    bench.clock(stamp(rig, 0.0) if clock is KEEP else clock, *zones)
    await refresh(rig)


async def new_value(rig: Rig, bench: Bench, value: str = "6.5") -> None:
    """The sensor reports a new value now: its state and VT's outdoor clock."""
    sensor(rig, value)
    bench.clock(stamp(rig, 0.0))
    await refresh(rig)


def alarm(rig: Rig) -> Alarm:
    assert rig.entry is not None
    return rig.entry.runtime_data.data.alarms[AlarmKind.OUTDOOR_SILENT]


def shown(rig: Rig) -> str:
    return rig.state("binary_sensor", ALARM).state


def is_on(rig: Rig) -> bool:
    return shown(rig) == "on"


def silent_issue(rig: Rig) -> ir.IssueEntry | None:
    assert rig.entry is not None
    return ir.async_get(rig.hass).async_get_issue(DOMAIN, f"{KEY}_{rig.entry.entry_id}")


def attributes(rig: Rig) -> dict[str, Any]:
    return dict(rig.state("binary_sensor", ALARM).attributes)


def told(rig: Rig) -> dict[str, str]:
    found = silent_issue(rig)
    assert found is not None
    assert found.translation_placeholders is not None
    return dict(found.translation_placeholders)


def healthy(rig: Rig) -> None:
    """The monitor goes on: its last refresh succeeded and its other alarms are judged."""
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    assert coordinator.last_update_success
    assert len(coordinator.data.alarms) > 1


async def cut_room(rig: Rig, bench: Bench, gone: str = "unavailable", **living: Any) -> None:
    """A room at 10 % (VT's safety rate), the sensor gone (``gone``: its state, or "missing"),
    VT's "start" given, two hours on: the alarm is on."""
    await house(rig, bench, **({"duty": 0.1} | living))
    await lose(rig, bench, gone)
    bench.start()
    await jump(rig, 2 * HOUR)
    assert is_on(rig)


# --- early: the sensor is plainly gone --------------------------------------------------------


async def test_early_the_alarm_and_its_issue_come_at_half_the_delay_not_before(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench)
    assert shown(rig) == "off"
    assert silent_issue(rig) is None
    assert attributes(rig)["sensors"] == []
    assert attributes(rig)["rooms_held"] == []
    await lose(rig, bench)
    gone_at = dt_util.utcnow()
    await jump(rig, DELAY / 2 - 30.0)
    assert shown(rig) == "off"
    assert silent_issue(rig) is None
    await jump(rig, 30.0)
    assert is_on(rig)
    assert alarm(rig).active is True
    found = attributes(rig)
    assert found["level"] == "warning"
    assert found["sensors"] == [SENSOR]
    assert found["rooms_held"] == []  # VT has cut nothing yet
    assert datetime.fromisoformat(found["silent_since"]).timestamp() == pytest.approx(
        gone_at.timestamp(), abs=1.0
    )
    issue = silent_issue(rig)
    assert issue is not None
    assert issue.translation_key == KEY
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.is_fixable is False
    placeholders = told(rig)
    assert set(placeholders) == {"entity", "since", "rooms"}
    assert SENSOR in placeholders["entity"]
    assert placeholders["since"] not in ("", "–", "None")
    assert placeholders["rooms"] == "–"  # no room is named before VT has cut one


async def test_a_new_outdoor_value_ends_the_alarm_and_the_issue_at_once(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench)
    await lose(rig, bench)
    await jump(rig, DELAY / 2)
    assert is_on(rig)
    await new_value(rig, bench)
    assert shown(rig) == "off"
    assert silent_issue(rig) is None
    assert attributes(rig)["sensors"] == []


async def test_early_no_second_alarm_after_the_early_time_is_over_with_no_start(
    rig: Rig, bench: Bench
) -> None:
    """VT's check is switched off, or the room is cut and VT's "start" was missed: by the delay
    plus two cycles the early warning is over — VT has checked the room at least once — and stays
    over."""
    await house(rig, bench)
    await lose(rig, bench)
    await jump(rig, DELAY / 2)
    assert is_on(rig)
    await jump(rig, DELAY / 2 + 2 * 5 * MINUTE + 30.0)
    assert shown(rig) == "off"
    assert silent_issue(rig) is None
    for _ in range(3):
        await jump(rig, 2 * HOUR)
        assert shown(rig) == "off"


@pytest.mark.parametrize(
    ("duty", "expected"), [(0.4999, False), (0.5, True), (0.0, False)], ids=["under", "at", "zero"]
)
async def test_early_the_duty_must_reach_the_rooms_safety_minimum(
    rig: Rig, bench: Bench, duty: float, expected: bool
) -> None:
    await house(rig, bench, duty=duty)
    await lose(rig, bench)
    await jump(rig, DELAY / 2)
    assert is_on(rig) is expected


async def test_early_a_room_without_a_duty_yet_gives_no_warning(rig: Rig, bench: Bench) -> None:
    await house(rig, bench)
    bench.reload(duty=None)  # a new thermostat, VT's power hook not called yet
    await lose(rig, bench)
    await jump(rig, DELAY / 2)
    assert shown(rig) == "off"


async def test_gone_with_every_room_at_zero_on_a_summer_day_is_no_alarm(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench, duty=0.0, action="idle")
    await lose(rig, bench)
    for _ in range(6):
        await jump(rig, 2 * HOUR)
        assert shown(rig) == "off"


async def test_gone_in_the_evening_demand_in_the_morning_is_on_with_vts_start(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench, duty=0.0, action="idle")
    await lose(rig, bench)
    await jump(rig, 10 * HOUR)
    assert shown(rig) == "off"
    bench.show(duty=0.8)  # the morning: VT's algorithm asks for much heat
    await refresh(rig)
    assert shown(rig) == "off"  # VT has not checked yet
    bench.start()
    bench.show(duty=0.1)  # VT cut it
    await refresh(rig)
    assert is_on(rig)
    assert attributes(rig)["rooms_held"] == [LIVING_NAME]


async def test_every_sensor_state_that_is_gone_counts_as_gone(rig: Rig, bench: Bench) -> None:
    await house(rig, bench)
    for how in ("unavailable", "unknown", "missing"):
        await new_value(rig, bench)
        await lose(rig, bench, how)
        await jump(rig, DELAY / 2)
        assert is_on(rig), how
        await new_value(rig, bench)
        assert shown(rig) == "off", how


@pytest.mark.parametrize("state", ["abc", "nan", "5.0", ""], ids=["text", "nan", "number", "empty"])
async def test_a_sensor_that_reads_a_text_or_nan_still_reads_so_no_early_warning(
    rig: Rig, bench: Bench, state: str
) -> None:
    await house(rig, bench)
    await lose(rig, bench, state)
    await jump(rig, DELAY / 2)
    await jump(rig, DELAY / 4)
    assert shown(rig) == "off"


async def test_a_sensor_back_for_a_moment_and_gone_again_starts_the_half_delay_anew(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench)
    await lose(rig, bench)
    await jump(rig, DELAY / 2 - 300.0)
    await new_value(rig, bench)
    assert shown(rig) == "off"
    await lose(rig, bench)
    await jump(rig, DELAY / 2 - 30.0)
    assert shown(rig) == "off"
    await jump(rig, 30.0)
    assert is_on(rig)


async def test_two_sensors_one_gone_names_its_rooms_only(rig: Rig, bench: Bench) -> None:
    await house(rig, bench)
    sensor(rig, name=OTHER_SENSOR)
    bench.room("den", sensor=OTHER_SENSOR, clock=stamp(rig, 0.0))
    await lose(rig, bench, "unavailable", "living")
    await jump(rig, DELAY / 2)
    assert is_on(rig)
    assert attributes(rig)["sensors"] == [SENSOR]
    assert OTHER_SENSOR not in told(rig)["entity"]
    await new_value(rig, bench)  # the sensor is back
    assert shown(rig) == "off"


# --- cut: VT's "start" came -------------------------------------------------------------------


async def test_cut_with_the_sensor_gone_counts_one_second_past_the_delay(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench, duty=0.1)  # VT's safety rate
    await new_value(rig, bench)  # the clock counted from here
    bench.start()
    # The sensor goes at the delay itself: not gone for long enough for the early warning.
    rig.freezer.tick(DELAY)
    rig.live()
    sensor(rig, "unavailable")
    await refresh(rig)
    assert shown(rig) == "off"
    await jump(rig, 1.0)
    assert is_on(rig)
    assert attributes(rig)["rooms_held"] == [LIVING_NAME]
    assert told(rig)["rooms"] == LIVING_NAME
    assert SENSOR in told(rig)["entity"]


async def test_cut_with_the_sensor_still_reading_counts_one_second_past_one_and_a_half_delays(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench, duty=0.1)
    await new_value(rig, bench)  # the clock counted from here
    bench.start()
    await jump(rig, 1.5 * DELAY)
    assert shown(rig) == "off"
    await jump(rig, 1.0)
    assert is_on(rig)
    assert attributes(rig)["rooms_held"] == [LIVING_NAME]
    await new_value(rig, bench)
    assert shown(rig) == "off"
    assert silent_issue(rig) is None


async def test_a_sensor_standing_still_with_no_start_is_no_alarm(rig: Rig, bench: Bench) -> None:
    await house(rig, bench, duty=0.1)
    for _ in range(4):
        await jump(rig, 3 * HOUR)
        assert shown(rig) == "off"


@pytest.mark.parametrize("period_min", [55, 58, 62, 64])
async def test_a_weather_service_that_refreshes_every_55_to_64_minutes_gives_no_alarm(
    rig: Rig, bench: Bench, period_min: int
) -> None:
    """The sensor reads, a new value each hour or so; VT cuts the room each time its clock passes
    the delay, and the new value ends it: no alarm in six hours."""
    await house(rig, bench, duty=0.6)
    last, cut = dt_util.utcnow(), False
    for _ in range(72):
        await jump(rig, 5 * MINUTE)
        age = (dt_util.utcnow() - last).total_seconds()
        if age >= period_min * MINUTE:
            await new_value(rig, bench, f"{5 + period_min / 100:.2f}")
            last, cut = dt_util.utcnow(), False
        elif age > DELAY and not cut:
            bench.start()
            bench.show(duty=0.1)
            cut = True
            await refresh(rig)
        assert shown(rig) == "off", period_min
        assert silent_issue(rig) is None


async def test_a_safety_rate_of_0_in_and_out_for_an_hour_is_on_without_a_break_and_written_once(
    rig: Rig, bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    created: list[dict[str, str]] = []
    original = ir.async_create_issue

    def spy(hass: Any, domain: str, issue_id: str, **kwargs: Any) -> None:
        if issue_id.startswith(KEY):
            created.append(dict(kwargs["translation_placeholders"]))
        original(hass, domain, issue_id, **kwargs)

    monkeypatch.setattr(ir, "async_create_issue", spy)
    await house(rig, bench)
    await lose(rig, bench)
    await jump(rig, DELAY / 2)
    assert is_on(rig)
    await jump(rig, DELAY / 2 + 2 * MINUTE)  # VT's delay passes: it cuts the room — to 0
    off = {"state": "off", "duty": 0.0, "action": "off", "reason": SAFETY_OFF}
    for step in range(12):  # an hour: VT in, out, in, out
        if step % 2 == 0:
            bench.start()
            bench.show(**off)
        else:
            bench.show(duty=0.6)  # VT ended its safety mode: the room heats for a cycle
        await jump(rig, 5 * MINUTE)
        assert is_on(rig), step
        assert attributes(rig)["rooms_held"] == [LIVING_NAME], step
    assert [one["rooms"] for one in created] == ["–", LIVING_NAME]  # rewritten once: room named


async def test_a_minimum_of_0_with_a_rate_of_0_the_room_off_all_the_time_is_on(
    rig: Rig, bench: Bench
) -> None:
    """VT cuts a room at any demand (its minimum is 0) and switches it off (its rate is 0): the
    room is off with VT's safety reason all the time; whether the plugin heard VT's "start" or
    not, it counts as cut."""
    off = {"state": "off", "duty": 0.0, "action": "off", "reason": SAFETY_OFF}
    await house(rig, bench, minimum=0.0, **off)
    await lose(rig, bench)
    await jump(rig, DELAY / 2 - 1.0)
    assert shown(rig) == "off"
    await jump(rig, 1.0)  # the sensor gone for half the delay: a room cut already counts too
    assert is_on(rig)
    assert attributes(rig)["rooms_held"] == [LIVING_NAME]
    await jump(rig, DELAY)
    assert is_on(rig)
    assert attributes(rig)["rooms_held"] == [LIVING_NAME]


# --- while cut: a window, power shedding, the user -------------------------------------------


async def test_a_window_opened_while_cut_and_closed_counts_again_also_between_vts_checks(
    rig: Rig, bench: Bench
) -> None:
    await cut_room(rig, bench)
    bench.show(state="off", duty=0.0, action="off", reason="hvac_off_window_detection")
    await refresh(rig)
    assert shown(rig) == "off"  # the room is off for a window, not for VT's safety
    assert silent_issue(rig) is None
    await jump(rig, 10 * MINUTE)
    bench.show(duty=0.1)  # closed — VT has had no check, no new "start"
    await refresh(rig)
    assert is_on(rig)
    assert attributes(rig)["rooms_held"] == [LIVING_NAME]


async def test_power_shedding_keeps_the_room_cut(rig: Rig, bench: Bench) -> None:
    await cut_room(rig, bench)
    bench.show(duty=0.0, action="idle")  # VT's power shedding: the room asks for nothing
    await refresh(rig)
    assert is_on(rig)


async def test_the_user_switching_the_room_off_stops_it_counting_and_on_again_counts_it(
    rig: Rig, bench: Bench
) -> None:
    await cut_room(rig, bench)
    bench.show(state="off", duty=0.0, action="off", reason="hvac_off_manual")
    await refresh(rig)
    assert shown(rig) == "off"
    bench.show(duty=0.1)
    await refresh(rig)
    assert is_on(rig)


async def test_a_room_cooling_does_not_count(rig: Rig, bench: Bench) -> None:
    await cut_room(rig, bench)
    bench.show(state="cool", duty=0.1, action="cooling")
    await refresh(rig)
    assert shown(rig) == "off"


# --- reloads ----------------------------------------------------------------------------------


async def test_one_room_reloaded_while_another_is_cut_the_alarm_stays_on(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench, duty=0.1)
    sensor(rig)
    bench.room("den", duty=0.1, clock=stamp(rig, 0.0))
    await lose(rig, bench)
    bench.start("living")
    bench.start("den")
    await jump(rig, 2 * HOUR)
    assert attributes(rig)["rooms_held"] == ["fake den", LIVING_NAME]
    bench.reload("den")  # VT reloads one room: its clocks are "now", the sensor is gone
    await refresh(rig)
    assert is_on(rig)  # the other room is still cut
    assert attributes(rig)["rooms_held"] == [LIVING_NAME]


async def test_vt_reloaded_with_the_sensor_still_gone_is_off_and_on_again_at_half_the_delay(
    rig: Rig, bench: Bench
) -> None:
    await cut_room(rig, bench)
    bench.show(duty=0.6)
    bench.reload("living")
    await refresh(rig)
    assert shown(rig) == "off"
    assert silent_issue(rig) is None
    await jump(rig, DELAY / 2 - 30.0)
    assert shown(rig) == "off"
    await jump(rig, 30.0)
    assert is_on(rig)


async def test_vt_reloaded_with_the_sensor_standing_still_and_acting_at_its_first_check_is_on(
    rig: Rig, bench: Bench
) -> None:
    """The sensor reads: the reloaded room takes the state's own, old time (VT's fact 5) and VT
    cuts it at its first check."""
    await house(rig, bench, duty=0.1)
    bench.reload("living")
    bench.clock(stamp(rig, 3 * HOUR))
    await refresh(rig)
    assert shown(rig) == "off"  # no "start" yet
    bench.start()
    await refresh(rig)
    assert is_on(rig)
    assert attributes(rig)["rooms_held"] == [LIVING_NAME]


async def test_the_plugins_reload_while_a_room_is_cut_is_on_at_the_first_refresh(
    rig: Rig, bench: Bench
) -> None:
    await cut_room(rig, bench)
    assert rig.entry is not None
    key = vtherm_link.SAFETY_WATCH_KEY
    kept = dict(rig.hass.data[key].cuts)
    assert kept
    await restart_entry(rig.hass, rig.entry)
    assert dict(rig.hass.data[key].cuts) == kept  # kept for this run of Home Assistant
    await refresh(rig)
    assert is_on(rig)
    assert attributes(rig)["rooms_held"] == [LIVING_NAME]
    assert silent_issue(rig) is not None


async def test_a_start_missed_in_the_gap_of_the_plugins_reload_is_off_until_the_next_start(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench, duty=0.1)
    await lose(rig, bench)
    await jump(rig, 2 * HOUR)
    assert shown(rig) == "off"
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    bench.start()  # nobody listens: the plugin is stopped
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await refresh(rig)
    assert shown(rig) == "off"
    bench.start()
    await refresh(rig)
    assert is_on(rig)


async def test_a_start_missed_in_the_gap_with_a_safety_rate_of_0_is_on_at_the_first_refresh(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench, duty=0.1)
    await lose(rig, bench)
    await jump(rig, 2 * HOUR)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    bench.show(state="off", duty=0.0, action="off", reason=SAFETY_OFF)
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await refresh(rig)
    assert is_on(rig)


async def test_the_entry_stopping_takes_the_issue_with_it(rig: Rig, bench: Bench) -> None:
    await cut_room(rig, bench)
    assert silent_issue(rig) is not None
    assert rig.entry is not None
    entry_id = rig.entry.entry_id
    assert await rig.hass.config_entries.async_unload(entry_id)
    await rig.hass.async_block_till_done()
    assert ir.async_get(rig.hass).async_get_issue(DOMAIN, f"{KEY}_{entry_id}") is None


# --- wrong, missing and mixed-up input --------------------------------------------------------


class Raises:
    """A thermostat member whose reading fails."""

    def __get__(self, obj: object, owner: type | None = None) -> object:
        raise RuntimeError("VT's property failed")


CLOCKS = [
    pytest.param(ABSENT, id="missing"),
    pytest.param(None, id="none"),
    pytest.param("2026-01-12T08:00:00+00:00", id="text"),
    pytest.param(1.7e9, id="number"),
    pytest.param(True, id="bool"),
    pytest.param(datetime(2026, 1, 12, 8, 0), id="no_time_zone"),
    pytest.param(datetime.max.replace(tzinfo=dt_util.UTC), id="beyond_a_timestamp"),
]


@pytest.mark.parametrize("clock", CLOCKS)
async def test_an_outdoor_clock_that_cannot_be_read_leaves_the_room_out_and_the_monitor_goes_on(
    rig: Rig, bench: Bench, clock: object
) -> None:
    await house(rig, bench, duty=0.1)
    await lose(rig, bench, clock=clock)
    bench.start()
    await jump(rig, 2 * HOUR)
    healthy(rig)
    assert alarm(rig).active is not True
    assert shown(rig) != "on"
    assert silent_issue(rig) is None


async def test_an_outdoor_clock_whose_property_raises_leaves_the_room_out(
    rig: Rig, bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    await house(rig, bench, duty=0.1)
    await lose(rig, bench)
    monkeypatch.setattr(FakeZoneThermostat, OUTDOOR_CLOCK, Raises(), raising=False)
    bench.start()
    await jump(rig, 2 * HOUR)
    healthy(rig)
    assert shown(rig) != "on"


async def test_an_outdoor_clock_in_the_future_counts_as_now(rig: Rig, bench: Bench) -> None:
    await house(rig, bench, duty=0.1)
    await lose(rig, bench, clock=stamp(rig, -10 * HOUR))
    bench.start()
    await jump(rig, 2 * HOUR)
    assert shown(rig) == "off"


@pytest.mark.parametrize(
    ("delay", "expected"),
    [
        (60, True),
        (1, True),
        (None, False),
        (0, False),
        (-5, False),
        (float("nan"), False),
        (float("inf"), False),
        (True, False),
        ("60", False),
        ("abc", False),
        ([60], False),
    ],
    ids=[
        "valid",
        "one_minute",
        "missing",
        "zero",
        "negative",
        "nan",
        "inf",
        "bool",
        "text",
        "text_abc",
        "list",
    ],
)
async def test_a_delay_missing_zero_negative_or_not_a_number_leaves_the_room_out(
    rig: Rig, bench: Bench, delay: object, expected: bool
) -> None:
    """VT checks nothing without a delay, and no default of 60 minutes is made up for it: where
    the delay cannot be read the plugin says nothing — however long the sensor is silent."""
    await house(rig, bench, duty=0.1, delay=delay)
    await lose(rig, bench)
    bench.start()
    await jump(rig, 5 * HOUR)
    healthy(rig)
    assert is_on(rig) is expected


@pytest.mark.parametrize(
    ("minimum", "expected"),
    [
        (0.4, True),
        (0.0, True),  # a duty above 0 is still needed, and there is one
        (0.5, False),  # VT's own, as is 0.45 under it
        (None, False),  # missing: VT's 0.5
        (float("nan"), False),
        (-0.2, False),
        ("0.1", False),
        (True, False),
        (1.5, False),  # above 1: kept, never met
    ],
    ids=["below", "zero", "at_the_duty", "missing", "nan", "negative", "text", "bool", "above_one"],
)
async def test_a_minimum_that_cannot_be_read_is_vts_own_half_never_none(
    rig: Rig, bench: Bench, minimum: object, expected: bool
) -> None:
    await house(rig, bench, duty=0.45, minimum=minimum)
    await lose(rig, bench)
    await jump(rig, DELAY / 2)
    healthy(rig)
    assert is_on(rig) is expected


@pytest.mark.parametrize(
    ("sensor_setting", "expected"),
    [(SENSOR, True), (None, False), (5, False), ("", False), (["sensor.a"], False)],
    ids=["valid", "missing", "number", "empty", "list"],
)
async def test_an_outdoor_sensor_not_named_or_not_a_text_cannot_be_gone(
    rig: Rig, bench: Bench, sensor_setting: object, expected: bool
) -> None:
    await house(rig, bench, sensor=sensor_setting)
    await lose(rig, bench)
    await jump(rig, DELAY / 2)
    healthy(rig)
    assert is_on(rig) is expected


async def test_an_outdoor_sensor_that_has_no_such_entity_is_gone(rig: Rig, bench: Bench) -> None:
    await house(rig, bench, sensor="sensor.no_such_entity")
    bench.clock(stamp(rig, 0.0))
    await refresh(rig)
    await jump(rig, DELAY / 2)
    assert is_on(rig)
    assert attributes(rig)["sensors"] == ["sensor.no_such_entity"]


KINDS = [
    pytest.param({"kind": OVER_CLIMATE}, id="over_climates"),
    pytest.param(
        {
            "kind": OVER_CLIMATE,
            "specific": {"is_device_active": False},
            "auto_regulation_mode": "auto_regulation_valve",
        },
        id="regulated_by_valve",
    ),
    pytest.param({"state": "cool", "action": "cooling"}, id="cooling"),
    pytest.param({"state": "off", "action": "off", "duty": 0.0}, id="off"),
    pytest.param({"duty": None}, id="no_duty_yet"),
]


@pytest.mark.parametrize("living", KINDS)
async def test_rooms_vt_never_cuts_or_that_do_not_heat_give_no_alarm(
    rig: Rig, bench: Bench, living: dict[str, Any]
) -> None:
    extra = {key: living[key] for key in ("auto_regulation_mode",) if key in living}
    shape = {key: value for key, value in living.items() if key not in extra}
    await house(rig, bench, **shape)
    for key, value in extra.items():
        rig.zones.configure("living", **{key: value})
    await lose(rig, bench)
    if living.get("kind") == OVER_CLIMATE:
        bench.start()  # VT never cuts a room over climates; a start for one counts for nothing
    await jump(rig, DELAY / 2)
    await jump(rig, 2 * HOUR)
    healthy(rig)
    assert shown(rig) == "off"
    assert silent_issue(rig) is None


async def test_a_thermostat_whose_type_is_not_told_is_not_judged(rig: Rig, bench: Bench) -> None:
    await house(rig, bench, kind=None)
    await lose(rig, bench)
    await jump(rig, DELAY / 2)
    assert shown(rig) == "off"


@pytest.mark.parametrize(
    "event",
    [
        {"type": "start", "entity_id": "climate.nobody_knows"},
        {"type": "start"},
        {"type": "start", "entity_id": 5},
        {"type": "start", "entity_id": ["climate.fake_living"]},
        {"type": "start", "entity_id": None},
        {"type": ["start"], "entity_id": "climate.fake_living"},
        {"type": "pause", "entity_id": "climate.fake_living"},
        {"entity_id": "climate.fake_living"},
        {"type": "end", "entity_id": "climate.fake_living"},
        {},
    ],
    ids=[
        "unknown_room",
        "no_entity",
        "entity_a_number",
        "entity_a_list",
        "entity_none",
        "type_a_list",
        "other_type",
        "no_type",
        "end_alone",
        "empty",
    ],
)
async def test_a_safety_event_the_plugin_cannot_use_marks_nothing(
    rig: Rig, bench: Bench, event: dict[str, Any]
) -> None:
    await house(rig, bench, duty=0.1)
    await lose(rig, bench)
    data = dict(event)
    if data.get("entity_id") == "climate.fake_living":
        data["entity_id"] = rig.zones.entities["living"]
    rig.hass.bus.async_fire("versatile_thermostat_safety_event", data)
    await rig.hass.async_block_till_done()
    await jump(rig, 2 * HOUR)
    healthy(rig)
    assert shown(rig) == "off"
    bench.start()  # a real one afterwards still works
    await refresh(rig)
    assert is_on(rig)


async def test_a_room_removed_while_cut_is_no_more_named(rig: Rig, bench: Bench) -> None:
    await house(rig, bench, duty=0.1)
    sensor(rig)
    bench.room("den", duty=0.1, clock=stamp(rig, 0.0))
    await lose(rig, bench)
    bench.start("living")
    bench.start("den")
    await jump(rig, 2 * HOUR)
    assert attributes(rig)["rooms_held"] == ["fake den", LIVING_NAME]
    rig.zones.stop("den")
    er.async_get(rig.hass).async_remove(rig.zones.entities["den"])
    await refresh(rig)
    assert is_on(rig)
    assert attributes(rig)["rooms_held"] == [LIVING_NAME]
    assert "fake den" not in told(rig)["rooms"]


async def test_every_thermostat_gone_while_vt_reloads_the_state_is_held_an_hour_then_unknown(
    rig: Rig, bench: Bench
) -> None:
    await cut_room(rig, bench)
    rig.zones.withdraw()  # VT hands no thermostat over: it reloads them all
    await jump(rig, 30 * MINUTE)
    assert alarm(rig).active is True
    assert alarm(rig).reason == HELD
    assert is_on(rig)
    assert silent_issue(rig) is not None  # what it said stays while it is held
    await jump(rig, UNKNOWN_HOLD_S)
    assert alarm(rig).active is None
    assert alarm(rig).reason == NO_ZONE_DATA
    assert shown(rig) == "unknown"
    assert silent_issue(rig) is None


async def test_no_room_at_all_is_unknown_never_off(rig: Rig) -> None:
    rig.zones.withdraw()
    entry_options = options(rig.zones)
    entry_options.pop("control")
    await set_up(rig, add_entry(rig, entry_options))
    await rig.advance(30)
    await refresh(rig)
    assert alarm(rig).active is None
    assert alarm(rig).reason == NO_ZONE_DATA
    assert shown(rig) == "unknown"
    assert silent_issue(rig) is None


async def test_the_clock_set_back_is_no_crash_and_the_rule_goes_on(rig: Rig, bench: Bench) -> None:
    await cut_room(rig, bench)
    rig.freezer.move_to(dt_util.utcnow() - timedelta(minutes=10))
    await refresh(rig)
    healthy(rig)
    await jump(rig, 30 * MINUTE)
    healthy(rig)
    assert is_on(rig)


# --- an error inside the rule, and what the alarm must never change --------------------------


@pytest.mark.parametrize("where", ["outdoor_silence", "safety_rooms"])
async def test_an_error_inside_the_rule_leaves_the_monitor_going_and_is_logged_once_per_run(
    rig: Rig,
    bench: Bench,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    where: str,
) -> None:
    await house(rig, bench)
    original = getattr(vtherm_link.VThermLink, where)
    calls: list[int] = []

    def failing(self: object, *args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        raise RuntimeError("the rule failed")

    def lines() -> int:
        return len(
            [
                record
                for record in caplog.records
                if record.levelno >= logging.WARNING
                and "outdoor sensor" in record.getMessage().lower()
                and "silence" in record.getMessage().lower()
            ]
        )

    monkeypatch.setattr(vtherm_link.VThermLink, where, failing)
    for _ in range(4):
        await jump(rig, 5 * MINUTE)
        healthy(rig)
    assert calls
    assert alarm(rig).active is False  # cannot be judged: the last state is held, an hour
    assert alarm(rig).reason == HELD
    assert silent_issue(rig) is None
    assert lines() == 1  # four failures, one line
    await jump(rig, UNKNOWN_HOLD_S)
    assert alarm(rig).active is None  # then unknown, never "OK"
    assert alarm(rig).reason == UNKNOWN_INPUT
    assert shown(rig) == "unknown"
    assert lines() == 1
    monkeypatch.setattr(vtherm_link.VThermLink, where, original)
    await jump(rig, 5 * MINUTE)
    assert alarm(rig).active is False
    monkeypatch.setattr(vtherm_link.VThermLink, where, failing)
    for _ in range(3):
        await jump(rig, 5 * MINUTE)
    assert lines() == 2  # a new run of failures is told again


async def test_an_error_while_the_alarm_is_on_holds_it_for_an_hour_not_off(
    rig: Rig, bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    await cut_room(rig, bench)

    def failing(self: object, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("the rule failed")

    monkeypatch.setattr(vtherm_link.VThermLink, "outdoor_silence", failing)
    await jump(rig, 20 * MINUTE)
    healthy(rig)
    assert alarm(rig).active is True
    assert alarm(rig).reason == HELD
    await jump(rig, UNKNOWN_HOLD_S)
    assert alarm(rig).active is None


async def test_a_failure_noting_vts_start_is_logged_once_and_the_rooms_trust_follows_as_before(
    rig: Rig, bench: Bench, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """``_safety_room`` raises while VT's "start" is noted for the watch: one line per run of
    failures, the monitor goes on, the room's trust (``_safety``, which control reads) follows
    the very same event — the room is left out as with no failure —, no mark is made; the next
    good event marks the room again and a new run of failures is told again."""
    await house(rig, bench, duty=0.1)
    await lose(rig, bench)
    assert rig.entry is not None
    link = rig.entry.runtime_data.link
    living = rig.zones.entities["living"]
    assert link.zone(living).room_sensor_lost is False
    original = vtherm_link.VThermLink._safety_room
    armed = [True]

    def failing(self: Any, entity_id: str) -> Any:
        if armed[0]:
            raise RuntimeError("the room could not be read")
        return original(self, entity_id)

    def lines() -> int:
        return len(
            [
                record
                for record in caplog.records
                if record.levelno >= logging.WARNING
                and "outdoor sensor's watch" in record.getMessage()
            ]
        )

    monkeypatch.setattr(vtherm_link.VThermLink, "_safety_room", failing)
    for _ in range(3):  # one run of failures: VT sends "start" again and again
        bench.start()
        await rig.hass.async_block_till_done()
    assert lines() == 1
    assert link.zone(living).room_sensor_lost is True  # the trust followed the event
    assert dict(rig.hass.data[vtherm_link.SAFETY_WATCH_KEY].cuts) == {}  # nothing marked
    armed[0] = False  # the refresh reads the rooms: the failure was the event's alone
    await jump(rig, 2 * HOUR)
    healthy(rig)
    assert shown(rig) == "off"  # no mark: VT's start was missed
    bench.start()  # the next good event marks the room again
    await refresh(rig)
    assert is_on(rig)
    assert attributes(rig)["rooms_held"] == [LIVING_NAME]
    assert lines() == 1
    armed[0] = True
    bench.start()  # a new run of failures is told again
    await rig.hass.async_block_till_done()
    assert lines() == 2


@pytest.mark.parametrize("path", ["relay", "valve"])
async def test_the_same_day_with_the_alarm_on_off_or_failing_gives_the_same_commands(
    rig: Rig, bench: Bench, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    """Control on, the room heating on a relay or on a valve, the boiler written through the
    gateway. The alarm only informs: the same minutes of the same day — the room asking the same,
    the plugin's own outdoor value as it was — with the alarm off, on, and with the rule raising
    an error, write the same to the boiler, and hand back nothing."""
    sensor(rig)
    if path == "relay":
        rig.zones.give_relays("living", ["on"], device_active=True)
        shape: dict[str, Any] = {"specific": {"is_device_active": True}}
    else:
        rig.zones.give_valves("living", 60)
        shape = {"valve_open_percent": 60}
    kind = OVER_SWITCH if path == "relay" else OVER_VALVE
    await house(rig, bench, control=True, kind=kind, duty=0.6, **shape)
    assert rig.entry is not None
    await rig.switch(True)
    await rig.advance(120, step=30)

    async def window() -> tuple[list[tuple[str, Any]], list[int], set[tuple[str, str]]]:
        """What was written in the next five minutes, in order, and the moments of the
        setpoints counted from the window's start: a write missing, doubled or late differs."""
        first, first_time = len(rig.gateway.calls), len(rig.gateway.times)
        began = dt_util.utcnow().timestamp()
        await rig.advance(300, step=30)
        moments = [round(t - began) for t in rig.gateway.times[first_time:]]
        return list(rig.gateway.calls[first:]), moments, rig.plugin_calls()

    off_calls, off_moments, off_services = await window()
    assert off_calls
    assert len(off_calls) >= 10  # a write every 30 s for five minutes
    assert off_moments == sorted(off_moments)
    assert shown(rig) == "off"

    await lose(rig, bench)
    bench.start()
    await rig.advance(DELAY / 2 + 60, step=30)
    await refresh(rig)
    assert is_on(rig)
    on_calls, on_moments, on_services = await window()
    assert is_on(rig)
    assert on_calls == off_calls
    assert on_moments == off_moments
    assert on_services == off_services

    def failing(self: object, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("the rule failed")

    monkeypatch.setattr(vtherm_link.VThermLink, "outdoor_silence", failing)
    broken_calls, broken_moments, broken_services = await window()
    assert alarm(rig).reason in (HELD, UNKNOWN_INPUT)
    assert broken_calls == off_calls
    assert broken_moments == off_moments
    assert broken_services == off_services
    assert ("setpoint", 0.0) not in rig.gateway.calls  # nothing was handed back
    assert rig.state("sensor", "control_state").state == "heating"


async def test_outdoor_lost_comes_and_goes_beside_this_issue_and_thermometer_quiet_never_returns(
    rig: Rig, bench: Bench
) -> None:
    await house(rig, bench, control=True)
    await rig.switch(True)
    await lose(rig, bench)
    await rig.advance(DELAY / 2 + 60, step=30)
    await refresh(rig)
    assert is_on(rig)
    assert outdoor_lost_issue(rig) is None
    rig.outdoor = None  # type: ignore[assignment]  # the plugin's own outdoor value is lost too
    await rig.advance(20 * MINUTE, step=30)
    assert outdoor_lost_issue(rig) is not None
    assert silent_issue(rig) is not None
    rig.outdoor = 5.0
    await rig.advance(2 * MINUTE, step=30)
    assert outdoor_lost_issue(rig) is None
    assert silent_issue(rig) is not None  # the two have their own causes
    await new_value(rig, bench)
    assert silent_issue(rig) is None
    quiet = [
        issue_id
        for (domain, issue_id) in ir.async_get(rig.hass).issues
        if domain == DOMAIN and issue_id.startswith("thermometer_quiet")
    ]
    assert quiet == []


# --- what the user is shown -------------------------------------------------------------------


@pytest.mark.parametrize("how", ["unavailable", "missing", "room_removed"])
async def test_the_diagnostics_show_the_finding_and_the_watch_with_no_entity_id(
    rig: Rig, bench: Bench, how: str
) -> None:
    """No entity ID anywhere in the document, keys included — the outdoor sensor's, whether it
    still has a state or none at all, and the rooms': one removed while cut as well (the watch
    kept its mark; its key must not be the entity ID, nor remain)."""
    entities = [SENSOR]
    if how == "room_removed":
        await house(rig, bench, duty=0.1)
        sensor(rig)
        bench.room("den", duty=0.1, clock=stamp(rig, 0.0))
        await lose(rig, bench)
        bench.start("living")
        bench.start("den")
        await jump(rig, 2 * HOUR)
        entities += [rig.zones.entities["living"], rig.zones.entities["den"]]
        rig.zones.stop("den")
        er.async_get(rig.hass).async_remove(rig.zones.entities["den"])
        await refresh(rig)
    else:
        await cut_room(rig, bench, how)
        entities.append(rig.zones.entities["living"])
    assert is_on(rig)
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    found = _find(result, "outdoor_silence")
    assert found is not None
    assert found["finding"] is not None
    assert found["finding"]["held"]
    assert found["watch"]["cuts"]
    text = json.dumps(result)
    for entity in entities:
        assert entity not in text, entity


def _find(document: Any, key: str) -> Any:
    if isinstance(document, dict):
        if key in document:
            return document[key]
        for item in document.values():
            found = _find(item, key)
            if found is not None:
                return found
    elif isinstance(document, list):
        for item in document:
            found = _find(item, key)
            if found is not None:
                return found
    return None


async def test_the_alarm_entity_is_registered_in_every_installation(rig: Rig, bench: Bench) -> None:
    await house(rig, bench)
    assert rig.entry is not None
    assert er.async_get(rig.hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"{rig.entry.entry_id}_{ALARM}"
    )


TRANSLATIONS = Path(vtherm_link.__file__).parent / "translations"
PLACEHOLDERS = ("{entity}", "{since}", "{rooms}")


@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_alarm_and_its_issue_are_translated_with_their_placeholders(language: str) -> None:
    document = json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))
    issue = document["issues"][KEY]
    assert issue["title"].strip()
    for placeholder in PLACEHOLDERS:
        assert placeholder in issue["description"], (language, placeholder)
    entity = document["entity"]["binary_sensor"][ALARM]
    assert entity["name"].strip()
    attributes_ = entity["state_attributes"]
    for attribute in ("level", "reason", "sensors", "silent_since", "rooms_held"):
        assert attributes_[attribute]["name"].strip(), (language, attribute)
    for reason in (HELD, UNKNOWN_INPUT, NO_ZONE_DATA):
        assert attributes_["reason"]["state"][reason].strip(), (language, reason)


def test_the_alarm_has_an_icon() -> None:
    icons = json.loads((TRANSLATIONS.parent / "icons.json").read_text(encoding="utf-8"))
    assert ALARM in icons["entity"]["binary_sensor"]
