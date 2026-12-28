"""W21 with the real VT (the pinned 13.0.2; ``plan-w21-vt-safety-warning.md``, "Tests", the last
lines of "What must not change"): the outdoor sensor is gone while the room's own thermometer
reports; VT's safety manager, not a stand-in, runs the clocks.

- the warning comes **before** VT's "start" where the sensor is plainly gone (W21-Q1 (b));
- a sensor that stands still gets none until VT has cut a room and the clock is past 1.5 times
  the delay, and a new value ends it at once;
- **fact 2 of the plan** — at a safety rate of 0 VT puts the room off, its algorithm then asks
  for 0, VT ends the safety mode at its next check and starts it again, as long as the sensor is
  silent — was inferred from the code, never run: ``test_vt_at_a_safety_rate_of_0_...`` shows what
  VT does, and the warning stays on through it.

Written from the plan and the contract; helpers are the real-VT tests' (``test_vendor.py``).
"""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .conftest import requires_vendor
from .test_vendor import (
    LIVING,
    heat_to,
    later,
    started_with_the_plugin,
    vt_thermostat,
)

pytestmark = [requires_vendor, pytest.mark.usefixtures("enable_custom_integrations")]

MINUTE = 60.0
OUTDOOR = "sensor.outdoor_temperature"  # the sensor ``vt_thermostat`` names
ROOM = "sensor.living_temperature"
CELSIUS = {"unit_of_measurement": "°C", "device_class": "temperature"}
DELAY_MIN = 10  # VT's safety delay in these tests, minutes
ALARM_KEY = "alarm_outdoor_silent"
ISSUE_KEY = "vt_outdoor_silent"
SAFETY_EVENT = "versatile_thermostat_safety_event"


def room_entry(**changes: Any) -> Any:
    """The living room: a safety delay of ``DELAY_MIN``, VT's safety minimum at 40 % (TPI asks
    about 76 % below the target, so VT can cut it) and its safety rate at 30 %; ``changes``
    replace VT's own keys."""
    from custom_components.versatile_thermostat import const as vt

    return vt_thermostat(**({vt.CONF_SAFETY_DELAY_MIN: DELAY_MIN} | changes))


def alarm_state(hass: HomeAssistant, entry: Any) -> str | None:
    found = er.async_get(hass).async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_{ALARM_KEY}"
    )
    state = None if found is None else hass.states.get(found)
    return None if state is None else state.state


def silence_issue(hass: HomeAssistant, entry: Any) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{ISSUE_KEY}_{entry.entry_id}")


class Watch:
    """The test's eyes: VT's safety events as they come, in order with the minute they came
    at, and what the plugin said at each look."""

    def __init__(self, hass: HomeAssistant, entry: Any, freezer: Any) -> None:
        self.hass, self.entry, self.freezer = hass, entry, freezer
        self.began = dt_util.utcnow()
        self.events: list[tuple[float, str]] = []
        self.alarm: list[tuple[float, str | None]] = []
        self.reasons: list[tuple[float, dict[str, Any]]] = []
        self.flip = False
        hass.bus.async_listen(SAFETY_EVENT, self._note)

    def minutes(self) -> float:
        return (dt_util.utcnow() - self.began).total_seconds() / MINUTE

    def _note(self, event: Any) -> None:
        self.events.append((self.minutes(), event.data["type"]))

    async def step(self, seconds: float = MINUTE, *, room_reports: bool = True) -> None:
        """Time passes; the room's own thermometer reports a changed value (its clock moves
        while the outdoor sensor's does not); the plugin takes a look."""
        if room_reports:
            self.flip = not self.flip
            self.hass.states.async_set(ROOM, "19.1" if self.flip else "19.0", CELSIUS)
        await later(self.hass, self.freezer, seconds)
        await self.entry.runtime_data.async_refresh()
        await self.hass.async_block_till_done()
        self.alarm.append((self.minutes(), alarm_state(self.hass, self.entry)))
        state = self.hass.states.get(LIVING)
        shown: dict[str, Any] = {}
        if state is not None:
            specific = state.attributes.get("specific_states") or {}
            manager = state.attributes.get("safety_manager") or {}
            shown = {
                "mode": state.state,
                "off_reason": specific.get("hvac_off_reason"),
                "safety": manager.get("safety_state"),
            }
        self.reasons.append((self.minutes(), shown))

    def first_alarm(self) -> float | None:
        return next((at for at, state in self.alarm if state == "on"), None)

    def starts(self) -> list[float]:
        return [at for at, kind in self.events if kind == "start"]

    def ends(self) -> list[float]:
        return [at for at, kind in self.events if kind == "end"]


async def living_room(hass: HomeAssistant, freezer: Any, **changes: Any) -> tuple[Any, Watch]:
    entry = await started_with_the_plugin(hass, room_entry(**changes))
    # The room's thermometer reports from here on; the outdoor sensor is read once more at the
    # start, so its clock is the start's.
    hass.states.async_set(ROOM, "19.0", CELSIUS)
    hass.states.async_set(OUTDOOR, "5.0", CELSIUS)
    await heat_to(hass, 21.0)
    await later(hass, freezer, 10.0)
    await entry.runtime_data.async_refresh()
    watch = Watch(hass, entry, freezer)
    return entry, watch


def sensor_gone(hass: HomeAssistant, state: str = "unavailable") -> None:
    hass.states.async_set(OUTDOOR, state)


# --- the warning comes before VT's "start" ---------------------------------------------------


async def test_with_the_sensor_gone_the_warning_comes_before_vts_start(
    hass: HomeAssistant, freezer: Any
) -> None:
    """The outdoor sensor goes ``unavailable`` while the room's thermometer reports. VT's delay
    is 10 minutes, so VT cuts the room at its next check past 10 minutes — the plugin warns at
    half the delay, 5 minutes, and the repair issue names the sensor. The warning is on before
    VT's "start" came."""
    entry, watch = await living_room(hass, freezer)
    sensor_gone(hass)
    await watch.step(10.0)
    assert alarm_state(hass, entry) == "off"
    assert silence_issue(hass, entry) is None
    for _ in range(30):
        await watch.step()
        if watch.starts():
            break
    assert watch.starts(), "VT never cut the room: the test's set-up is wrong"
    first = watch.first_alarm()
    assert first is not None
    assert first < watch.starts()[0], (first, watch.events)
    assert first <= DELAY_MIN / 2 + 2  # half the delay, within a step or two of the look
    # Still on after VT's cut, and the room is named by the issue.
    await watch.step()
    assert alarm_state(hass, entry) == "on"
    found = silence_issue(hass, entry)
    assert found is not None
    assert found.translation_placeholders is not None
    assert OUTDOOR in found.translation_placeholders["entity"]
    # The sensor back with a new value: both go at once, VT ends its safety mode.
    hass.states.async_set(OUTDOOR, "5.4", CELSIUS)
    await watch.step(10.0)
    assert alarm_state(hass, entry) == "off"
    assert silence_issue(hass, entry) is None


@pytest.mark.parametrize("how", ["unknown", "missing"])
async def test_the_alarm_is_on_while_the_sensor_is_unknown_or_missing_too(
    hass: HomeAssistant, freezer: Any, how: str
) -> None:
    """``unavailable`` (the test above), ``unknown`` and a state gone altogether are one thing
    for the rule."""
    entry, watch = await living_room(hass, freezer)
    if how == "missing":
        hass.states.async_remove(OUTDOOR)
    else:
        sensor_gone(hass, how)
    await watch.step(10.0)
    for _ in range(8):
        await watch.step()
    assert alarm_state(hass, entry) == "on"


async def test_a_sensor_standing_still_is_no_alarm_before_vts_cut_and_1_5_delays(
    hass: HomeAssistant, freezer: Any
) -> None:
    """The sensor reads — its value stands still. VT cuts the room once its clock is past the
    delay (10 minutes); the plugin says nothing until the clock is past 1.5 times the delay
    (15 minutes), and then does; a new value ends it at once. The room's own thermometer
    reports all the time."""
    entry, watch = await living_room(hass, freezer)
    for _ in range(30):
        await watch.step()
        if watch.starts():
            break
    assert watch.starts(), "VT never cut the room: the test's set-up is wrong"
    assert alarm_state(hass, entry) == "off"  # VT has cut; the clock is not 1.5 delays old yet
    assert silence_issue(hass, entry) is None
    for _ in range(10):
        await watch.step()
    assert alarm_state(hass, entry) == "on"
    first = watch.first_alarm()
    assert first is not None
    assert first > 1.5 * DELAY_MIN - 1  # not before 1.5 times the delay, a step's grace
    assert silence_issue(hass, entry) is not None
    hass.states.async_set(OUTDOOR, "5.2", CELSIUS)
    await watch.step(30.0)
    assert alarm_state(hass, entry) == "off"
    assert silence_issue(hass, entry) is None


# --- fact 2: a safety rate of 0 ---------------------------------------------------------------


async def test_vt_at_a_safety_rate_of_0_goes_in_and_out_while_the_sensor_is_silent(
    hass: HomeAssistant, freezer: Any
) -> None:
    """The plan's fact 2, inferred from VT's code and never run: at a rate of 0 VT switches the
    room off (reason ``hvac_off_safety_detection``), the algorithm then asks for 0, VT ends the
    safety mode at its next check, the room heats, and VT starts it again — for as long as the
    outdoor sensor is silent. Here VT runs it: the sensor gone, an hour and a half of minutes,
    the room's thermometer reporting each minute. Seen on 2026-12-28 with VT 13.0.2: the first
    "start" at the delay (minute 10), then an "end" and a "start" every other minute, the room
    off with its safety reason and heating again in turn, for the whole time. The events do not
    strictly alternate (a "start" may come twice in a row, an "end" twice, two in one minute),
    so the plugin must not rely on VT's "end" — and does not."""
    from custom_components.versatile_thermostat import const as vt

    _, watch = await living_room(hass, freezer, **{vt.CONF_SAFETY_DEFAULT_ON_PERCENT: 0.0})
    sensor_gone(hass)
    for _ in range(90):
        await watch.step()
    assert watch.events[0][1] == "start"
    assert DELAY_MIN <= watch.events[0][0] <= DELAY_MIN + 2
    assert len(watch.starts()) >= 10, watch.events
    assert len(watch.ends()) >= 10, watch.events
    modes = {(shown["mode"], shown["off_reason"]) for _, shown in watch.reasons}
    assert ("off", "hvac_off_safety_detection") in modes
    assert ("heat", None) in modes
    # After the first start the room is cut in and out for the whole time: both again late on.
    late = {(shown["mode"], shown["off_reason"]) for at, shown in watch.reasons if at > 80}
    assert late == {("off", "hvac_off_safety_detection"), ("heat", None)}


async def test_at_a_safety_rate_of_0_the_warning_stays_on_without_a_break_and_names_the_room(
    hass: HomeAssistant, freezer: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With VT going in and out (the test above), the warning is on from the early time to the
    end of the hour and a half with no break, the room named in ``rooms_held``, and the repair
    issue written once (its text only changes with its placeholders)."""
    from custom_components.versatile_thermostat import const as vt

    created: list[str] = []  # the issue's "rooms" each time it is written
    original = ir.async_create_issue

    def spy(hass_: HomeAssistant, domain: str, issue_id: str, **kwargs: Any) -> None:
        if issue_id.startswith(ISSUE_KEY):
            created.append(kwargs["translation_placeholders"]["rooms"])
        original(hass_, domain, issue_id, **kwargs)

    monkeypatch.setattr(ir, "async_create_issue", spy)
    entry, watch = await living_room(hass, freezer, **{vt.CONF_SAFETY_DEFAULT_ON_PERCENT: 0.0})
    sensor_gone(hass)
    for _ in range(90):
        await watch.step()
    first = watch.first_alarm()
    assert first is not None
    assert first <= DELAY_MIN / 2 + 2
    after = [state for at, state in watch.alarm if at >= first]
    assert after == ["on"] * len(after), watch.alarm
    attributes = hass.states.get(
        er.async_get(hass).async_get_entity_id(
            "binary_sensor", DOMAIN, f"{entry.entry_id}_{ALARM_KEY}"
        )
    ).attributes
    assert list(attributes["rooms_held"]) == ["Living"]
    assert list(attributes["sensors"]) == [OUTDOOR]
    # Written when the warning came (no room cut yet: "–") and once more when VT's first
    # "start" named the room; the in and out that follows changes nothing it says.
    assert created == ["–", "Living"], created


def test_vtherm_api_declares_the_outdoor_clock_the_plugin_reads() -> None:
    """``last_ext_temperature_measure``: declared since ``vtherm_api`` 0.14.1 beside the room's,
    a time with a time zone or ``None`` (``InterfaceTemperatureTimestampRuntime``)."""
    from vtherm_api.interfaces import InterfaceTemperatureTimestampRuntime

    assert hasattr(InterfaceTemperatureTimestampRuntime, "last_ext_temperature_measure")
    assert hasattr(InterfaceTemperatureTimestampRuntime, "last_temperature_measure")


async def test_a_real_vt_thermostat_gives_its_outdoor_clock_as_a_time_with_a_zone(
    hass: HomeAssistant, freezer: Any
) -> None:
    from datetime import datetime

    from custom_components.vtherm_smart_boiler.vtherm_link import vt_thermostat as handed_over

    await living_room(hass, freezer)
    thermostat = handed_over(hass, LIVING)
    clock = thermostat.last_ext_temperature_measure
    assert isinstance(clock, datetime)
    assert clock.tzinfo is not None
    assert (dt_util.utcnow() - clock).total_seconds() < 3600
    infos = thermostat.entry_infos
    assert infos["external_temperature_sensor_entity_id"] == OUTDOOR
    assert infos["safety_min_on_percent"] == 0.4
    assert infos["safety_delay_min"] == DELAY_MIN
