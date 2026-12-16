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
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import probatio
import pytest
import yaml
from homeassistant.components.mqtt.services import MQTT_PUBLISH_SCHEMA
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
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
UPPER_PLACEHOLDER = "sensor.your_hot_water_setpoint_upper_bound"
CURRENT_PLACEHOLDER = "sensor.your_hot_water_setpoint_reported"
# The schema of `opentherm_gw.set_hot_water_setpoint` as the integration builds it in its
# `services.py` (not importable: it is made inside the setup function): the gateway's id and a
# temperature from 0 to 90, coerced to a number; any other key is refused.
OTGW_SETPOINT_SCHEMA = probatio.Schema(
    {
        probatio.Required("gateway_id"): probatio.All(cv.string),
        probatio.Required("temperature"): probatio.All(
            probatio.Coerce(float), probatio.Range(min=0, max=90)
        ),
    }
)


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
            UPPER_PLACEHOLDER: UPPER,
            CURRENT_PLACEHOLDER: CURRENT,
            "your_gateway_id": GATEWAY,
        },
        CURRENT,
        False,
    ),
    "otgw_mqtt": Route(
        "otgw_mqtt",
        "(OTGW)",
        {
            UPPER_PLACEHOLDER: UPPER,
            CURRENT_PLACEHOLDER: CURRENT,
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


def put_in(text: str, placeholders: dict[str, str]) -> str:
    """The user's entities put in for the guide's placeholders; none is left."""
    for placeholder, stand_in in placeholders.items():
        text = text.replace(placeholder, stand_in)
    assert "your_" not in text, "a placeholder of the guide is left"
    return text


def automations(
    language: str, route: Route, placeholders: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    """The route's two automations as the guide writes them, the user's entities put in (the
    route's own, unless ``placeholders`` replaces them)."""
    text = put_in(
        one_block(language, "automation:", route.marker), placeholders or route.placeholders
    )
    loaded = yaml.safe_load(text)["automation"]
    assert len(loaded) == 2
    if route.key == "otgw_mqtt":
        loaded = with_mqtt_actions(language, loaded, placeholders or route.placeholders)
    return list(loaded)


def with_mqtt_actions(
    language: str, loaded: list[dict[str, Any]], placeholders: dict[str, str]
) -> list[dict[str, Any]]:
    """The OTGW pair with the guide's two snippets as the actions, as the guide says: the one
    that sends ``{{ raised }}`` goes into the raise, the one that sends ``{{ normal }}`` into the
    put-back."""
    snippets = [
        b
        for b in yaml_blocks(language)
        if "maxdhwsetpt" in b and "your_top_topic" in b and "automation:" not in b
    ]
    assert len(snippets) == 2
    by_payload: dict[str, list[dict[str, Any]]] = {}
    for snippet in snippets:
        text = put_in(snippet, placeholders)
        actions = yaml.safe_load(text)["actions"]
        (action,) = actions
        assert action["action"] == "mqtt.publish"
        assert action["data"]["topic"] == "otgw-top/set/node1/maxdhwsetpt"
        by_payload[action["data"]["payload"]] = actions
    assert set(by_payload) == {"{{ raised }}", "{{ normal }}"}
    out = copy.deepcopy(loaded)
    out[0]["actions"] = copy.deepcopy(by_payload["{{ raised }}"])
    out[1]["actions"] = copy.deepcopy(by_payload["{{ normal }}"])
    return out


def without_aliases(loaded: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in a.items() if k != "alias"} for a in loaded]


class Rig:
    """The route's entities and the recorders of the services its automations call. Every write
    that arrives is kept in ``written`` (its value) and, unless ``reflect`` is off, shown at once
    as the entity's value, as a gateway reporting back would; anything not as the guide's
    commands go in ``bad``. The services take the real services' schemas (the MQTT publish's is
    the integration's own; the gateway's is its range of 0 to 90), so a key or a value they would
    refuse never reaches ``written``. ``rounding`` makes the entity show a write rounded to the
    whole degree ("half_up", or "floor"), as a boiler that takes whole degrees does."""

    def __init__(
        self,
        hass: HomeAssistant,
        route: Route,
        reflect: bool = True,
        rounding: str | None = None,
    ) -> None:
        self.hass = hass
        self.route = route
        self.reflect = reflect
        self.rounding = rounding
        self.written: list[float] = []
        self.bad: list[str] = []
        self.current: float | str = 50.0
        self.highest: float | str | None = 65.0
        hass.services.async_register(
            "opentherm_gw", "set_hot_water_setpoint", self._otgw, schema=OTGW_SETPOINT_SCHEMA
        )
        hass.services.async_register("mqtt", "publish", self._mqtt, schema=MQTT_PUBLISH_SCHEMA)

    def _write(self, value: float) -> None:
        self.written.append(value)
        if self.reflect:
            if self.rounding == "half_up":
                value = float(math.floor(value + 0.5))
            elif self.rounding == "floor":
                value = float(math.floor(value))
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
    rounding: str | None = None,
    placeholders: dict[str, str] | None = None,
) -> Rig:
    """The states as given, then the guide's automations. ``request`` None leaves the request's
    sensor out (to the plugin, or missing); ``starting`` leaves Home Assistant starting, until
    ``start``; ``placeholders`` replaces the route's own."""
    rig = Rig(hass, route, reflect, rounding)
    rig.normal(normal)
    rig.show(current, highest)
    if request is not None:
        rig.request(request)
    if starting:
        hass.set_state(CoreState.starting)
    assert await async_setup_component(
        hass, "automation", {"automation": automations(language, route, placeholders)}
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
    """A search of the text only: the raise names a readable normal value and a highest value
    above it, the put-back no request on and a readable current value. It proves nothing about
    what the guards do; the behaviour tests below run them (a highest value that is 0, unknown or
    below the normal one, a normal value or a current value that is not a number, a request on)."""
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


@pytest.mark.parametrize(
    ("current", "highest"),
    [
        ("56.0", 65.0),
        ("56", 65.0),
        (54.0, 54.0),  # the highest value is the target
        (55.5, 65.0),  # within the tolerance of 0.5, below and above the target
        (56.5, 65.0),
        (53.5, 54.0),
    ],
)
async def test_a_value_already_at_the_target_is_not_written(
    hass: HomeAssistant, language: str, route: Route, current: float | str, highest: float
) -> None:
    """The raise's target is the normal value plus the step, or the highest value when that is
    lower: the entity already there, or within 0.5 of it (however it writes the number), no
    write."""
    rig = await rig_up(hass, language, route, current=current, highest=highest)
    rig.request("on")
    await settle(hass)
    assert rig.written == []


@pytest.mark.parametrize(("current", "written"), [(55.4, 56.0), (56.6, 56.0), (50.0, 56.0)])
async def test_a_value_outside_the_tolerance_of_the_target_is_written(
    hass: HomeAssistant, language: str, route: Route, current: float, written: float
) -> None:
    rig = await rig_up(hass, language, route, current=current)
    rig.request("on")
    await settle(hass)
    assert rig.written == [written]


@pytest.mark.parametrize("state", ["off", "unavailable", "unknown"])
async def test_a_request_not_on_raises_nothing(
    hass: HomeAssistant, language: str, route: Route, state: str
) -> None:
    """The raise follows the request's turn to on only: the sensor off, lost or unknown, and its
    return from "unavailable" to "off", write nothing."""
    rig = await rig_up(hass, language, route, request="unavailable")
    rig.request(state)
    await settle(hass)
    rig.request("off")
    await settle(hass)
    assert rig.written == []
    assert rig.bad == []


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


@pytest.mark.parametrize("lost", ["unavailable", "unknown"])
async def test_a_request_that_is_lost_leaves_the_net_to_put_back(
    hass: HomeAssistant, freezer: Any, language: str, route: Route, lost: str
) -> None:
    """The request's sensor unavailable while raised: no end event, but not "on" either — the
    net puts the normal value back after 10 minutes."""
    rig = await rig_up(hass, language, route)
    rig.request("on")
    await settle(hass)
    assert rig.written == [50.0 + STEP]
    rig.request(lost)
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
    """The raise and the put-back running at once, in either order: the raise writes 56 °C (under
    the highest value of 60), the put-back — after it — writes the normal value, or — before it,
    finding the setpoint normal already — nothing, and the safety net puts the normal value back
    within 11 minutes. Either way the writes are 56 then 50, never more."""
    rig = await rig_up(hass, language, route, highest=60.0)
    rig.request("on")
    rig.request("off")
    await settle(hass)
    assert rig.written in ([50.0 + STEP], [50.0 + STEP, 50.0])
    await advance(hass, freezer, 11 * 60, step=30)
    assert rig.written == [50.0 + STEP, 50.0]
    assert max(rig.written) <= 60.0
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


# The put-back where the highest value is not above the normal one ----------------------------


async def staged(
    hass: HomeAssistant,
    freezer: Any,
    language: str,
    route: Route,
    trigger: str,
    current: float,
    **kwargs: Any,
) -> Rig:
    """The rig as one of the put-back's three triggers needs it, the setpoint at ``current``,
    and the trigger brought about. ``start``: Home Assistant starting, then started; ``end``: the
    request on, then off; ``net``: the setpoint normal when the automations load, then
    ``current`` shown, and the minutes pass (the net waits for a setpoint that turns above)."""
    if trigger == "net":
        rig = await rig_up(hass, language, route, **kwargs)
        rig.show(current)
        await advance(hass, freezer, 11 * 60, step=30)
        return rig
    extra = {"starting": True} if trigger == "start" else {"request": "on"}
    rig = await rig_up(hass, language, route, current=current, **extra, **kwargs)
    if trigger == "start":
        await start(hass)
    else:
        rig.request("off")
        await settle(hass)
    return rig


@pytest.mark.parametrize(
    ("trigger", "current"),
    [("start", 60.0), ("end", 60.0), ("start", 72.0), ("end", 72.0), ("net", 72.0)],
)
async def test_a_highest_value_below_the_normal_one_gets_no_put_back(
    hass: HomeAssistant, freezer: Any, language: str, route: Route, trigger: str, current: float
) -> None:
    """The normal value 70 is above what the boiler takes (65): the gateway's and EMS-ESP's
    actions refuse no value, so a put-back would write it, over and over. At Home Assistant's
    start, at the request's end and from the net, nothing is written (the net needs a setpoint
    above 70.5; 72 stands for one set by hand)."""
    rig = await staged(hass, freezer, language, route, trigger, current, normal=70.0, highest=65.0)
    await advance(hass, freezer, 12 * 60, step=30)
    assert rig.written == []
    assert rig.bad == []


@pytest.mark.parametrize("trigger", ["start", "end", "net"])
@pytest.mark.parametrize("highest", [0.0, None, "unavailable", "unknown", "n/a", -5.0])
async def test_a_highest_value_that_is_0_or_unknown_still_gets_the_put_back(
    hass: HomeAssistant,
    freezer: Any,
    language: str,
    route: Route,
    trigger: str,
    highest: float | str | None,
) -> None:
    """A bound that reads 0 after a gateway reset, or is not known: the raise waits, but a
    raised setpoint comes down — one write of the normal value, never repeated."""
    rig = await staged(hass, freezer, language, route, trigger, 56.0, highest=highest)
    assert rig.written == [50.0]
    await advance(hass, freezer, 12 * 60, step=30)
    assert rig.written == [50.0]
    assert rig.bad == []


@pytest.mark.parametrize("trigger", ["start", "end"])
async def test_a_highest_value_equal_to_the_normal_one_still_gets_the_put_back(
    hass: HomeAssistant, freezer: Any, language: str, route: Route, trigger: str
) -> None:
    """The put-back is guarded only where the highest value is below the normal one: where they
    are equal the normal value is what the boiler takes, and it is written."""
    rig = await staged(hass, freezer, language, route, trigger, 60.0, highest=50.0)
    assert rig.written == [50.0]


@pytest.mark.parametrize("trigger", ["start", "end"])
async def test_a_normal_value_of_0_is_put_back(
    hass: HomeAssistant, freezer: Any, language: str, route: Route, trigger: str
) -> None:
    """The lower edge of the helper's range (0 to 90): 0 is a number, not "nothing"."""
    rig = await staged(hass, freezer, language, route, trigger, 6.0, normal=0.0)
    assert rig.written == [0.0]


@pytest.mark.parametrize("trigger", ["start", "end"])
async def test_a_normal_value_of_95_is_put_back_at_most_once_and_under_the_highest_value(
    hass: HomeAssistant, freezer: Any, language: str, route: Route, trigger: str
) -> None:
    """A stored value beyond the helper's range (90): written once at most, nothing above the
    highest value of 100; the gateway's own range (0 to 90) refuses it, so there nothing is
    written, and the automation's run fails, logged."""
    rig = await staged(hass, freezer, language, route, trigger, 100.0, normal=95.0, highest=100.0)
    assert len(rig.written) <= 1
    assert max(rig.written, default=0.0) <= 100.0
    if route.key == "otgw":
        assert rig.written == []
    # A refused write leaves the setpoint above the normal value: the net tries once more.
    await advance(hass, freezer, 11 * 60, step=30)
    assert len(rig.written) <= 2
    assert max(rig.written, default=0.0) <= 100.0


async def test_a_normal_value_of_0_raises_by_the_step(
    hass: HomeAssistant, language: str, route: Route
) -> None:
    rig = await rig_up(hass, language, route, normal=0.0, current=0.0)
    rig.request("on")
    await settle(hass)
    assert rig.written == [STEP]
    rig.request("off")
    await settle(hass)
    assert rig.written == [STEP, 0.0]


async def test_a_normal_value_of_95_raises_only_to_the_highest_value(
    hass: HomeAssistant, language: str, route: Route
) -> None:
    rig = await rig_up(hass, language, route, normal=95.0, current=95.0, highest=100.0)
    rig.request("on")
    await settle(hass)
    assert len(rig.written) <= 1
    assert max(rig.written, default=0.0) <= 100.0
    rig.request("off")
    await settle(hass)
    assert len(rig.written) <= 2
    assert max(rig.written, default=0.0) <= 100.0


# The tolerance of 0.5 -----------------------------------------------------------------------


@pytest.mark.parametrize("current", [49.5, 49.6, 50.4, 50.5])
async def test_a_value_within_half_a_degree_of_the_normal_one_is_not_put_back(
    hass: HomeAssistant, freezer: Any, language: str, route: Route, current: float
) -> None:
    """A boiler that rounds to whole degrees must not set off a write at every trigger: at the
    start, at the request's end and from the net (which needs more than 0.5 above), nothing."""
    rig = await rig_up(
        hass, language, route, current=current, request="on", starting=True, reflect=False
    )
    await start(hass)
    assert rig.written == []
    rig.request("off")
    await settle(hass)
    assert rig.written == []
    await advance(hass, freezer, 12 * 60, step=30)
    assert rig.written == []


@pytest.mark.parametrize("current", [49.4, 50.51, 50.6])
async def test_a_value_beyond_half_a_degree_of_the_normal_one_is_put_back(
    hass: HomeAssistant, language: str, route: Route, current: float
) -> None:
    rig = await rig_up(hass, language, route, current=current, starting=True)
    await start(hass)
    assert rig.written == [50.0]


async def test_a_value_just_above_the_normal_one_comes_back_from_the_net(
    hass: HomeAssistant, freezer: Any, language: str, route: Route
) -> None:
    rig = await rig_up(hass, language, route)
    rig.show(50.6)
    await advance(hass, freezer, 9 * 60, step=30)
    assert rig.written == []
    await advance(hass, freezer, 2 * 60, step=30)
    assert rig.written == [50.0]


@pytest.mark.parametrize("rounding", ["half_up", "floor"])
async def test_a_boiler_that_rounds_to_whole_degrees_is_written_once_per_trigger(
    hass: HomeAssistant, freezer: Any, language: str, route: Route, rounding: str
) -> None:
    """A normal value of 49.5 on an entity that shows whole degrees: the raise (55.5) and the
    put-back (49.5) each write once; what the entity then shows, within 0.5 of the target, starts
    no second write — not at once, not from the net, not at the next start."""
    shown = 50.0 if rounding == "half_up" else 49.0
    rig = await rig_up(
        hass,
        language,
        route,
        normal=49.5,
        current=shown,
        starting=True,
        rounding=rounding,
    )
    await start(hass)
    assert rig.written == []
    for cycle in range(3):
        rig.request("on")
        await settle(hass)
        assert len(rig.written) == 2 * cycle + 1
        rig.request("off")
        await settle(hass)
        assert len(rig.written) == 2 * cycle + 2
        await advance(hass, freezer, 12 * 60, step=30)
        assert len(rig.written) == 2 * cycle + 2
    assert rig.written == [55.5, 49.5] * 3
    assert rig.bad == []


# Mixed-up input -----------------------------------------------------------------------------


@pytest.mark.parametrize("mixup", ["swapped", "same"])
@pytest.mark.parametrize("key", ["otgw", "otgw_mqtt"])
async def test_the_highest_and_the_current_entity_mixed_up_write_at_most_once_per_trigger(
    hass: HomeAssistant, freezer: Any, language: str, key: str, mixup: str
) -> None:
    """The user puts the upper-bound sensor where the reported one goes and the reverse, or the
    same sensor in both places (the EMS-ESP example reads both from one number, so it has no such
    slip): nothing above the real highest value (65), and no trigger — the start, the request on,
    its end, the net — writes more than once."""
    route = ROUTES[key]
    other = CURRENT if mixup == "same" else UPPER
    placeholders = {**route.placeholders, UPPER_PLACEHOLDER: CURRENT, CURRENT_PLACEHOLDER: other}
    rig = await rig_up(
        hass, language, route, current=56.0, starting=True, placeholders=placeholders
    )
    stages = []
    await start(hass)
    stages.append(len(rig.written))
    rig.request("on")
    await settle(hass)
    stages.append(len(rig.written))
    rig.request("off")
    await settle(hass)
    stages.append(len(rig.written))
    await advance(hass, freezer, 12 * 60, step=30)
    stages.append(len(rig.written))
    steps = [b - a for a, b in zip([0, *stages], stages, strict=False)]
    assert all(step <= 1 for step in steps), steps
    assert max(rig.written, default=0.0) <= 65.0
    assert rig.bad == []


@pytest.mark.parametrize("trigger", ["start", "net"])
async def test_a_missing_request_sensor_still_lets_the_value_be_put_back(
    hass: HomeAssistant, freezer: Any, language: str, route: Route, trigger: str
) -> None:
    """The request's sensor is gone from the states (the plugin not loaded, or its entry
    removed): there is no request to raise for, and the start and the net put the normal value
    back, once each."""
    if trigger == "start":
        rig = await rig_up(hass, language, route, current=56.0, request=None, starting=True)
        await start(hass)
    else:
        rig = await rig_up(hass, language, route, request=None)
        rig.show(60.0)
        await advance(hass, freezer, 11 * 60, step=30)
    assert hass.states.get(REQUEST) is None
    assert rig.written == [50.0]
    await advance(hass, freezer, 12 * 60, step=30)
    assert rig.written == [50.0]
    assert rig.bad == []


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
