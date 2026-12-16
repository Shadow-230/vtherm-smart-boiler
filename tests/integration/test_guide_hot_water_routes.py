"""Plan 0.2.5, item 7: the user guide's "Hot water now" example per route — OpenTherm Gateway
(its action, and the MQTT variant beside it) and EMS-ESP —, run as written, English and Polish
alike, with the user's entities put in and the services they call replaced by recorders.

The rule stays (I22): the plugin writes nothing to hot water; the user's automation acts on the
request's binary sensor. The raise is the normal value plus the step, under the entity's own
highest value (and only above the normal value: a bound that reads 0 after a gateway reset
raises nothing); the put-back writes the normal value at the request's end, at Home Assistant's
start and after 10 minutes above it with no request on; each writes only where the value
differs, since the gateway keeps every hot-water setpoint in memory that wears. Every test
checks what was written and that nothing above the highest value, or without a difference, was.
ESPHome has no example of its own: the guide says it is the generic one."""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component

from .test_hot_water_request import (
    LIMIT_S,
    START,
    Tank,
    advance,
    ask,
    set_up,
    settle,
    tank_entry,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ROOT = Path(__file__).resolve().parents[2]
GUIDES = {
    "en": ROOT / "docs" / "en" / "user-guide" / "user-guide.md",
    "pl": ROOT / "docs" / "pl" / "user-guide" / "user-guide.md",
}
REQUEST = "binary_sensor.boiler_hot_water_heat_now_request"
NORMAL_ENTITY = "input_number.hot_water_setpoint_normal"
CURRENT = "sensor.hw_reported"
UPPER = "sensor.hw_upper"
SELECTED = "number.hw_selected"
GATEWAY = "gw"
STEP = 6.0
CELSIUS = {"unit_of_measurement": "°C", "device_class": "temperature"}


@dataclass(frozen=True)
class Route:
    key: str
    marker: str  # in the aliases of the route's block
    placeholders: dict[str, str]
    current: str
    highest_is_attribute: bool


ROUTES = {
    "otgw": Route(
        "otgw",
        "(OTGW)",
        {
            "sensor.your_hot_water_setpoint_upper_bound": UPPER,
            "sensor.your_hot_water_setpoint_reported": CURRENT,
            "your_gateway_id": GATEWAY,
        },
        CURRENT,
        False,
    ),
    "otgw_mqtt": Route(
        "otgw_mqtt",
        "(OTGW)",
        {
            "sensor.your_hot_water_setpoint_upper_bound": UPPER,
            "sensor.your_hot_water_setpoint_reported": CURRENT,
            "your_gateway_id": GATEWAY,
            "your_top_topic": "otgw-top",
            "your_node_id": "node1",
        },
        CURRENT,
        False,
    ),
    "ems": Route(
        "ems",
        "(EMS-ESP)",
        {"number.your_selected_hot_water_temperature": SELECTED},
        SELECTED,
        True,
    ),
}


def yaml_blocks(language: str) -> list[str]:
    text = GUIDES[language].read_text(encoding="utf-8")
    return re.findall(r"```yaml\n(.*?)```", text, re.S)


def one_block(language: str, *needles: str) -> str:
    (found,) = [b for b in yaml_blocks(language) if all(n in b for n in needles)]
    return found


def automations(language: str, route: Route) -> list[dict[str, Any]]:
    """The route's two automations as the guide writes them, the user's entities put in."""
    text = one_block(language, "automation:", route.marker)
    for placeholder, stand_in in route.placeholders.items():
        text = text.replace(placeholder, stand_in)
    loaded = yaml.safe_load(text)["automation"]
    assert len(loaded) == 2
    if route.key == "otgw_mqtt":
        loaded = with_mqtt_action(language, loaded, route)
    return list(loaded)


def with_mqtt_action(
    language: str, loaded: list[dict[str, Any]], route: Route
) -> list[dict[str, Any]]:
    """The OTGW pair with the guide's snippet as the action of both, as the guide says; the
    payload's template is the raise's, and "normal" instead in the put-back."""
    snippet_text = one_block(language, "maxdhwsetpt", "your_top_topic")
    assert "your_top_topic/set/your_node_id/maxdhwsetpt" in snippet_text
    for placeholder, stand_in in route.placeholders.items():
        snippet_text = snippet_text.replace(placeholder, stand_in)
    (action,) = yaml.safe_load(snippet_text)
    assert action["action"] == "mqtt.publish"
    assert action["data"]["payload"] == "{{ raised }}"
    raise_action = copy.deepcopy(action)
    put_back_action = copy.deepcopy(action)
    put_back_action["data"]["payload"] = "{{ normal }}"
    out = copy.deepcopy(loaded)
    out[0]["actions"] = [raise_action]
    out[1]["actions"] = [put_back_action]
    return out


def without_aliases(loaded: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in a.items() if k != "alias"} for a in loaded]


class Rig:
    """The route's entities and the recorders of the services its automations call. Every write
    that arrives is kept in ``written`` (its value) and, unless ``reflect`` is off, shown at once
    as the entity's value, as a gateway reporting back would; anything not as the guide's
    commands go in ``bad``."""

    def __init__(self, hass: HomeAssistant, route: Route, reflect: bool = True) -> None:
        self.hass = hass
        self.route = route
        self.reflect = reflect
        self.written: list[float] = []
        self.bad: list[str] = []
        self.current: float | str = 50.0
        self.highest: float | str | None = 65.0
        hass.services.async_register("opentherm_gw", "set_hot_water_setpoint", self._otgw)
        hass.services.async_register("mqtt", "publish", self._mqtt)

    def _write(self, value: float) -> None:
        self.written.append(value)
        if self.reflect:
            self.current = value
            self.publish()

    async def _otgw(self, call: ServiceCall) -> None:
        if call.data.get("gateway_id") != GATEWAY or set(call.data) != {
            "gateway_id",
            "temperature",
        }:
            self.bad.append(f"otgw call {dict(call.data)}")
            return
        self._write(float(call.data["temperature"]))

    async def _mqtt(self, call: ServiceCall) -> None:
        topic = str(call.data.get("topic"))
        payload = call.data.get("payload")
        if topic == "ems-esp/boiler":
            body = json.loads(str(payload))  # the guide's payload is valid JSON
            if set(body) != {"cmd", "data"} or body["cmd"] != "dhw.seltemp":
                self.bad.append(f"ems payload {payload!r}")
                return
            self._write(float(body["data"]))
        elif topic == "otgw-top/set/node1/maxdhwsetpt":
            self._write(float(str(payload)))
        else:
            self.bad.append(f"mqtt topic {topic!r}")

    def publish(self) -> None:
        if self.route.highest_is_attribute:
            attrs: dict[str, Any] = {**CELSIUS, "min": 20, "step": 1}
            if self.highest is not None:
                attrs["max"] = self.highest
            self.hass.states.async_set(SELECTED, str(self.current), attrs)
        else:
            self.hass.states.async_set(CURRENT, str(self.current), CELSIUS)
            if self.highest is None:
                self.hass.states.async_remove(UPPER)
            else:
                self.hass.states.async_set(UPPER, str(self.highest), CELSIUS)

    def normal(self, value: float | str) -> None:
        self.hass.states.async_set(NORMAL_ENTITY, str(value), {"min": 0, "max": 90})

    def request(self, state: str) -> None:
        self.hass.states.async_set(REQUEST, state)

    def show(self, current: float | str | None = None, highest: float | str | None = -1) -> None:
        """Change what the entities show (a highest value of -1: leave it)."""
        if current is not None:
            self.current = current
        if highest != -1:
            self.highest = highest
        self.publish()


@pytest.fixture(params=sorted(GUIDES))
def language(request: pytest.FixtureRequest) -> str:
    return str(request.param)


@pytest.fixture(params=list(ROUTES))
def route(request: pytest.FixtureRequest) -> Route:
    return ROUTES[str(request.param)]


@pytest.fixture(autouse=True)
def clock(freezer: Any) -> None:
    freezer.move_to(START)


async def rig_up(
    hass: HomeAssistant,
    language: str,
    route: Route,
    *,
    normal: float | str = 50.0,
    current: float | str = 50.0,
    highest: float | str | None = 65.0,
    request: str | None = "off",
    starting: bool = False,
    reflect: bool = True,
) -> Rig:
    """The states as given, then the guide's automations. ``request`` None leaves the request's
    sensor to the plugin; ``starting`` leaves Home Assistant starting, until ``start``."""
    rig = Rig(hass, route, reflect)
    rig.normal(normal)
    rig.show(current, highest)
    if request is not None:
        rig.request(request)
    if starting:
        hass.set_state(CoreState.starting)
    assert await async_setup_component(
        hass, "automation", {"automation": automations(language, route)}
    )
    await settle(hass)
    return rig


async def start(hass: HomeAssistant) -> None:
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await settle(hass)


# The guide's text ---------------------------------------------------------------------------


@pytest.mark.parametrize("key", list(ROUTES))
def test_the_polish_block_is_the_english_one(key: str) -> None:
    """Each route's automations in the Polish guide are the English ones, their aliases aside."""
    route = ROUTES[key]
    assert without_aliases(automations("en", route)) == without_aliases(automations("pl", route))


@pytest.mark.parametrize("key", ["otgw", "ems"])
def test_the_aliases_name_the_route(language: str, key: str) -> None:
    route = ROUTES[key]
    for automation in automations(language, route):
        assert route.marker in automation["alias"]


def test_the_two_languages_hold_the_same_blocks() -> None:
    """The same number of YAML blocks with the same call to the boiler in both guides."""
    for needle in ("opentherm_gw.set_hot_water_setpoint", "ems-esp/boiler", "maxdhwsetpt"):
        counts = {lang: sum(needle in b for b in yaml_blocks(lang)) for lang in GUIDES}
        assert counts["en"] == counts["pl"] >= 1


def test_esphome_uses_the_generic_example(language: str) -> None:
    """No block of its own: the text sends to the generic example, in both languages."""
    text = GUIDES[language].read_text(encoding="utf-8")
    (paragraph,) = [p for p in text.split("\n\n") if p.startswith("**ESPHome OpenTherm.**")]
    assert "generic example" in paragraph or "przykład ogólny" in paragraph
    assert not any("esphome" in b.lower() for b in yaml_blocks(language))


@pytest.mark.parametrize("key", ["otgw", "ems"])
def test_every_guide_action_writes_a_number_with_a_cautious_shape(language: str, key: str) -> None:
    """The raise is conditioned on a readable normal value and highest value, the put-back on no
    request on: the guards the plan names are in the text, not only in what a run shows."""
    raise_, back = automations(language, ROUTES[key])
    raise_text = json.dumps(raise_)
    back_text = json.dumps(back)
    assert "is_number(normal)" in raise_text
    assert "is_number(highest)" in raise_text
    assert "highest | float > normal | float" in raise_text
    assert "is_number(normal)" in back_text
    assert "is_number(current)" in back_text
    assert "is_state('binary_sensor.boiler_hot_water_heat_now_request', 'on')" in back_text
    assert back["max_exceeded"] == "silent"
    kinds = {(t["trigger"], t.get("event")) for t in back["triggers"]}
    assert ("homeassistant", "start") in kinds
    assert any(t["trigger"] == "template" and t["for"] == {"minutes": 10} for t in back["triggers"])


# What the automations do --------------------------------------------------------------------


async def test_a_request_raises_and_its_end_puts_the_normal_value_back(
    hass: HomeAssistant, freezer: Any, language: str, route: Route
) -> None:
    rig = await rig_up(hass, language, route)
    rig.request("on")
    await settle(hass)
    assert rig.written == [50.0 + STEP]
    await advance(hass, freezer, 60, step=30)
    rig.request("off")
    await settle(hass)
    assert rig.written == [50.0 + STEP, 50.0]
    await advance(hass, freezer, 20 * 60, step=30)
    assert rig.written == [50.0 + STEP, 50.0]  # nothing more: the value is the normal one
    assert rig.bad == []


@pytest.mark.parametrize(("highest", "raised"), [(54.0, 54.0), (51.0, 51.0), (56.0, 56.0)])
async def test_the_raise_stays_under_the_highest_value(
    hass: HomeAssistant, language: str, route: Route, highest: float, raised: float
) -> None:
    rig = await rig_up(hass, language, route, highest=highest)
    rig.request("on")
    await settle(hass)
    assert rig.written == [raised]
    assert max(rig.written) <= highest
    rig.request("off")
    await settle(hass)
    assert rig.written == [raised, 50.0]


@pytest.mark.parametrize("highest", [0.0, 50.0, 49.5, 40.0, -5.0])
async def test_a_highest_value_not_above_the_normal_one_raises_nothing(
    hass: HomeAssistant, language: str, route: Route, highest: float
) -> None:
    """An upper bound that reads 0 after a gateway reset, or sits at the normal value: no raise
    (a write of 0 would be a hot-water setpoint of 0), and the request's end finds nothing to
    put back."""
    rig = await rig_up(hass, language, route, highest=highest)
    rig.request("on")
    await settle(hass)
    assert rig.written == []
    rig.request("off")
    await settle(hass)
    assert rig.written == []
    assert rig.bad == []


@pytest.mark.parametrize("bad", ["unavailable", "unknown", "n/a", "", "nan", "inf", "1e999x"])
async def test_a_highest_value_not_a_number_raises_nothing(
    hass: HomeAssistant, language: str, route: Route, bad: str
) -> None:
    rig = await rig_up(hass, language, route, highest=bad)
    rig.request("on")
    await settle(hass)
    assert rig.written == []
    rig.request("off")
    await settle(hass)
    assert rig.written == []


async def test_a_highest_value_that_is_missing_raises_nothing(
    hass: HomeAssistant, language: str, route: Route
) -> None:
    """EMS-ESP's number without the attribute `max`; the gateway's upper-bound sensor gone from
    the states."""
    rig = await rig_up(hass, language, route, highest=None)
    rig.request("on")
    await settle(hass)
    assert rig.written == []
    assert rig.bad == []


@pytest.mark.parametrize("bad", ["unavailable", "unknown", "n/a", "", "nan", "inf"])
async def test_a_normal_value_not_a_number_writes_nothing(
    hass: HomeAssistant, freezer: Any, language: str, route: Route, bad: str
) -> None:
    """The helper not set, or lost: no raise, no put-back at the request's end, at the start or
    by the safety net, whatever the setpoint shows."""
    rig = await rig_up(hass, language, route, normal=bad, current=60.0, starting=True)
    await start(hass)
    assert rig.written == []
    rig.request("on")
    await settle(hass)
    rig.request("off")
    await advance(hass, freezer, 15 * 60, step=30)
    assert rig.written == []


@pytest.mark.parametrize("bad", ["unavailable", "unknown", "n/a", "nan"])
async def test_a_current_value_not_known_gets_no_put_back(
    hass: HomeAssistant, freezer: Any, language: str, route: Route, bad: str
) -> None:
    """Just after a start the entity may not know its value: the raise writes (under the highest
    value), the put-back waits; once the entity shows the raise, the safety net puts the normal
    value back after 10 minutes."""
    rig = await rig_up(hass, language, route, current=bad, reflect=False)
    rig.request("on")
    await settle(hass)
    assert rig.written == [50.0 + STEP]
    rig.request("off")
    await advance(hass, freezer, 15 * 60, step=30)
    assert rig.written == [50.0 + STEP]  # still not known: no write on a guess
    rig.show(50.0 + STEP)
    await advance(hass, freezer, 11 * 60, step=30)
    assert rig.written == [50.0 + STEP, 50.0]
    assert max(rig.written) <= 65.0


@pytest.mark.parametrize(("current", "request_state"), [("56.0", "on"), ("56", "on"), (54.0, "on")])
async def test_a_value_already_at_the_target_is_not_written(
    hass: HomeAssistant, language: str, route: Route, current: float | str, request_state: str
) -> None:
    """The raise's target is the normal value plus the step, or the highest value when that is
    lower: the entity already there (however it writes the number), no write."""
    rig = await rig_up(
        hass, language, route, current=current, highest=54.0 if current == 54.0 else 65.0
    )
    rig.request(request_state)
    await settle(hass)
    assert rig.written == []


@pytest.mark.parametrize("current", [50.0, "50", "50.0", "50.00"])
async def test_a_value_already_normal_is_not_written(
    hass: HomeAssistant, freezer: Any, language: str, route: Route, current: float | str
) -> None:
    """The put-back at the request's end, at the start and by the net writes only where the
    value differs: the OTGW stores every write in its EEPROM."""
    rig = await rig_up(hass, language, route, current=current, starting=True, reflect=False)
    await start(hass)
    assert rig.written == []
    rig.request("on")
    await settle(hass)
    assert rig.written == [50.0 + STEP]  # the raise: it differs; the entity does not follow
    rig.request("off")
    await advance(hass, freezer, 12 * 60, step=30)
    assert rig.written == [50.0 + STEP]  # the put-back finds the value normal: no write


async def test_home_assistants_start_puts_the_normal_value_back(
    hass: HomeAssistant, language: str, route: Route
) -> None:
    """The event missed, the setpoint left raised: the start writes the normal value."""
    rig = await rig_up(hass, language, route, current=56.0, starting=True)
    assert rig.written == []
    await start(hass)
    assert rig.written == [50.0]


async def test_a_request_on_at_start_gets_no_put_back(
    hass: HomeAssistant, freezer: Any, language: str, route: Route
) -> None:
    """The request on when Home Assistant starts, the setpoint raised: the put-back waits for the
    request to end; nothing is written at the start nor by the net while it is on."""
    rig = await rig_up(hass, language, route, current=56.0, request="on", starting=True)
    await start(hass)
    assert rig.written == []
    await advance(hass, freezer, 12 * 60, step=30)
    assert rig.written == []
    rig.request("off")
    await settle(hass)
    assert rig.written == [50.0]


async def test_a_setpoint_above_the_normal_one_comes_back_after_10_minutes(
    hass: HomeAssistant, freezer: Any, language: str, route: Route
) -> None:
    rig = await rig_up(hass, language, route)
    rig.show(60.0)
    await advance(hass, freezer, 9 * 60, step=30)
    assert rig.written == []
    await advance(hass, freezer, 2 * 60, step=30)
    assert rig.written == [50.0]


async def test_a_setpoint_below_the_normal_one_is_left_to_the_net(
    hass: HomeAssistant, freezer: Any, language: str, route: Route
) -> None:
    """The net acts above the normal value only; a lower setpoint, set by hand, is not raised
    by it."""
    rig = await rig_up(hass, language, route, current=45.0)
    await advance(hass, freezer, 15 * 60, step=30)
    assert rig.written == []


async def test_a_request_on_holds_the_safety_net(
    hass: HomeAssistant, freezer: Any, language: str, route: Route
) -> None:
    rig = await rig_up(hass, language, route, current=60.0)
    await advance(hass, freezer, 8 * 60, step=30)
    rig.request("on")
    await settle(hass)
    assert rig.written == [50.0 + STEP]  # written: 56 differs from the 60 set by hand
    rig.show(60.0)
    rig.written.clear()
    await advance(hass, freezer, 12 * 60, step=30)
    assert rig.written == []  # a request on: no put-back by the net
    rig.request("off")
    await settle(hass)
    assert rig.written == [50.0]


async def test_a_request_that_is_lost_leaves_the_net_to_put_back(
    hass: HomeAssistant, freezer: Any, language: str, route: Route
) -> None:
    """The request's sensor unavailable while raised: no end event, but not "on" either — the
    net puts the normal value back after 10 minutes."""
    rig = await rig_up(hass, language, route)
    rig.request("on")
    await settle(hass)
    assert rig.written == [50.0 + STEP]
    rig.request("unavailable")
    await advance(hass, freezer, 9 * 60, step=30)
    assert rig.written == [50.0 + STEP]
    await advance(hass, freezer, 2 * 60, step=30)
    assert rig.written == [50.0 + STEP, 50.0]


async def test_a_request_sensor_turning_on_again_while_on_writes_once(
    hass: HomeAssistant, language: str, route: Route
) -> None:
    """An attribute change of the sensor, with the state staying on, is no new request."""
    rig = await rig_up(hass, language, route)
    rig.request("on")
    await settle(hass)
    hass.states.async_set(REQUEST, "on", {"seconds_left": 120})
    await settle(hass)
    hass.states.async_set(REQUEST, "on", {"seconds_left": 60})
    await settle(hass)
    assert rig.written == [50.0 + STEP]


async def test_a_flapping_request_writes_twice_per_request_and_never_above_the_maximum(
    hass: HomeAssistant, freezer: Any, language: str, route: Route
) -> None:
    rig = await rig_up(hass, language, route, highest=55.0)
    for _ in range(4):
        rig.request("on")
        await advance(hass, freezer, 10)
        rig.request("off")
        await advance(hass, freezer, 10)
    assert rig.written == [55.0, 50.0] * 4
    assert max(rig.written) <= 55.0
    assert rig.bad == []


async def test_a_request_on_and_off_in_one_instant_ends_at_the_normal_value(
    hass: HomeAssistant, freezer: Any, language: str, route: Route
) -> None:
    """The raise and the put-back running at once, in either order: whatever was written stays
    under the highest value, and within 11 minutes the setpoint is the normal one (the put-back
    or, when it ran first, the safety net)."""
    rig = await rig_up(hass, language, route, highest=60.0)
    rig.request("on")
    rig.request("off")
    await settle(hass)
    await advance(hass, freezer, 11 * 60, step=30)
    assert max(rig.written, default=0.0) <= 60.0
    assert rig.current == 50.0
    assert rig.bad == []


async def test_a_failing_write_does_not_crash_the_next_request(
    hass: HomeAssistant, freezer: Any, language: str, route: Route
) -> None:
    """The service failing (the gateway did not answer): the automation's run fails and is
    logged; the next request still raises."""
    rig = await rig_up(hass, language, route)
    original = rig._write
    calls = {"n": 0}

    def flaky(value: float) -> None:
        calls["n"] += 1
        if calls["n"] == 1:
            from homeassistant.exceptions import HomeAssistantError

            raise HomeAssistantError("the gateway did not answer")
        original(value)

    rig._write = flaky  # type: ignore[method-assign]
    rig.request("on")
    await settle(hass)
    assert rig.written == []
    rig.request("off")
    await settle(hass)
    rig.request("on")
    await settle(hass)
    assert rig.written == [50.0 + STEP]


# With the real plugin -----------------------------------------------------------------------


async def test_the_plugins_request_runs_the_route_end_to_end(
    hass: HomeAssistant, freezer: Any, language: str, route: Route
) -> None:
    """The plugin's own request sensor drives the guide's automations: a press raises, the
    boiler heating hot water ends the request and puts the value back; so does the limit's end;
    the plugin writes nothing itself."""
    tank = Tank(hass)
    rig = await rig_up(hass, language, route, request=None)
    entry = tank_entry(tank)
    await set_up(hass, entry)
    await ask(hass)
    assert rig.written == [50.0 + STEP]
    await advance(hass, freezer, 30)
    tank.charge(True)
    await settle(hass)
    assert rig.written == [50.0 + STEP, 50.0]
    tank.charge(False)
    await settle(hass)
    await ask(hass)
    assert rig.written[-1] == 50.0 + STEP
    await advance(hass, freezer, LIMIT_S)  # no charge: the limit ends it
    assert rig.written == [50.0 + STEP, 50.0, 50.0 + STEP, 50.0]
    assert tank.written == []  # the plugin's own entity was never written
    assert rig.bad == []
