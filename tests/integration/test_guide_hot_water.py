"""I25.2 (J4's L51): the user guide's answer to the hot-water request, run as written — the
English and the Polish guide's YAML, with only the user's entity put in — against the real
plugin. The raise is the normal value plus the step, under the entity's own maximum; the
put-back writes the normal value at the request's end (the plugin's event), at Home
Assistant's start, and after 10 minutes above it with no request on; each writes only where
the value differs. A crash during a request can no longer move the setpoint up: an earlier
example kept the value it found, so each such crash raised it by a step, towards scalding."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.vtherm_smart_boiler.const import HOT_WATER_REQUEST_ENDED_EVENT

from .test_hot_water_request import (
    CONTROL,
    LIMIT_S,
    T0,
    Tank,
    advance,
    ask,
    entity,
    set_up,
    settle,
    store_key,
    tank_entry,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ROOT = Path(__file__).resolve().parents[2]
GUIDES = {
    "en": ROOT / "docs" / "en" / "user-guide" / "user-guide.md",
    "pl": ROOT / "docs" / "pl" / "user-guide" / "user-guide.md",
}
# The guide's names: the user's entity it stands for, the helper the user creates, and the
# request's sensor of an entry named "Boiler".
EXAMPLE_ENTITY = "number.your_hot_water_setpoint"
NORMAL = "input_number.hot_water_setpoint_normal"
REQUEST = "binary_sensor.boiler_hot_water_heat_now_request"
STEP = 6.0


def example(language: str) -> list[dict[str, Any]]:
    """The guide's two automations — the raise and the put-back —, the user's entity put in."""
    text = GUIDES[language].read_text(encoding="utf-8")
    blocks = re.findall(r"```yaml\n(.*?)```", text, re.S)
    (found,) = [b for b in blocks if HOT_WATER_REQUEST_ENDED_EVENT in b]
    text = found.replace(EXAMPLE_ENTITY, CONTROL)
    assert "your_" not in text, "a placeholder of the guide is left"
    automations = yaml.safe_load(text)["automation"]
    assert len(automations) == 2
    return automations


async def answered(hass: HomeAssistant, language: str, normal: float | None = 50.0) -> None:
    """The helper at the tank's normal setpoint, and the guide's automations."""
    helper: dict[str, Any] = {"min": 0, "max": 90, "step": 0.5}
    if normal is not None:
        helper["initial"] = normal
    assert await async_setup_component(
        hass, "input_number", {"input_number": {NORMAL.split(".")[1]: helper}}
    )
    assert await async_setup_component(hass, "automation", {"automation": example(language)})
    await settle(hass)


@pytest.fixture(params=sorted(GUIDES))
def language(request: pytest.FixtureRequest) -> str:
    return str(request.param)


@pytest.fixture
def tank(hass: HomeAssistant, freezer: Any) -> Tank:
    from .test_hot_water_request import START

    freezer.move_to(START)
    tank = Tank(hass)
    tank.set_control(50.0)
    return tank


def test_both_guides_hold_the_same_example() -> None:
    """The Polish twin's automations are the English ones, their aliases aside."""

    def without_aliases(automations: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{k: v for k, v in a.items() if k != "alias"} for a in automations]

    assert without_aliases(example("en")) == without_aliases(example("pl"))


async def test_a_request_raises_and_its_end_puts_the_normal_value_back(
    hass: HomeAssistant, freezer: Any, tank: Tank, language: str
) -> None:
    await answered(hass, language)
    entry = tank_entry(tank)
    await set_up(hass, entry)
    assert entity(hass, entry, "binary_sensor", "hot_water_request") == REQUEST
    await ask(hass)
    assert tank.written == [50.0 + STEP]
    await advance(hass, freezer, 30)
    tank.charge(True)
    await settle(hass)
    assert tank.written == [50.0 + STEP, 50.0]
    await advance(hass, freezer, 20 * 60, step=30)
    assert tank.written == [50.0 + STEP, 50.0]  # nothing more: the value is the normal one


async def test_the_raise_stays_under_the_entitys_maximum(
    hass: HomeAssistant, freezer: Any, tank: Tank, language: str
) -> None:
    tank.set_control(50.0, max=54)
    await answered(hass, language)
    await set_up(hass, tank_entry(tank))
    await ask(hass)
    assert tank.written == [54.0]
    await advance(hass, freezer, LIMIT_S)  # no charge: the limit ends it, the event puts back
    assert tank.written == [54.0, 50.0]


@pytest.mark.parametrize("highest", [50.0, 49.5, 40.0, 0.0, -5.0])
async def test_a_maximum_not_above_the_normal_value_raises_nothing(
    hass: HomeAssistant, freezer: Any, tank: Tank, language: str, highest: float
) -> None:
    """The raise needs the entity's maximum above the normal value: at it or below it (a bound
    that reads 0 included), no write, whatever the request does; the put-back, as written, does
    not look at the maximum."""
    tank.set_control(50.0, max=highest)
    await answered(hass, language)
    await set_up(hass, tank_entry(tank))
    await ask(hass)
    assert tank.written == []
    await advance(hass, freezer, LIMIT_S)  # the limit ends the request: the setpoint is normal
    assert tank.written == []


@pytest.mark.parametrize("maximum", ["unknown", "unavailable", "", "nan", "n/a"])
async def test_a_maximum_that_is_not_a_number_or_is_missing_raises_nothing(
    hass: HomeAssistant, tank: Tank, language: str, maximum: str
) -> None:
    tank.set_control(50.0, max=maximum)
    await answered(hass, language)
    await set_up(hass, tank_entry(tank))
    await ask(hass)
    assert tank.written == []


async def test_an_entity_without_a_maximum_raises_nothing(
    hass: HomeAssistant, tank: Tank, language: str
) -> None:
    await answered(hass, language)
    await set_up(hass, tank_entry(tank))
    hass.states.async_set(CONTROL, "50.0", {"min": 40, "step": 1})
    await ask(hass)
    assert tank.written == []


@pytest.mark.parametrize(
    ("found", "written"), [(55.5, []), (56.5, []), (55.4, [56.0]), (56.6, [56.0])]
)
async def test_the_raise_writes_only_beyond_the_tolerance_of_half_a_degree(
    hass: HomeAssistant, tank: Tank, language: str, found: float, written: list[float]
) -> None:
    """A value within 0.5 of the target (56) is where a boiler that rounds to whole degrees
    leaves it: no write at every request."""
    tank.set_control(found)
    await answered(hass, language)
    await set_up(hass, tank_entry(tank))
    await ask(hass)
    assert tank.written == written


async def test_a_crash_during_a_request_cannot_creep(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any], language: str
) -> None:
    """Home Assistant cut off during a request, the setpoint left raised: the start's end puts
    the normal value back; the next request raises from the normal value, not from the raise."""
    tank.set_control(50.0 + STEP)
    await answered(hass, language)
    entry = tank_entry(tank)
    hass_storage[store_key(entry)] = {
        "version": 1,
        "key": store_key(entry),
        "data": {"asked_at": T0 - 60.0, "last": None},
    }
    await set_up(hass, entry)
    assert tank.written == [50.0]
    await ask(hass)
    await advance(hass, freezer, LIMIT_S)
    assert tank.written == [50.0, 50.0 + STEP, 50.0]
    assert max(tank.written) == 50.0 + STEP


@pytest.mark.parametrize(
    ("found", "written"),
    [(56.0, [50.0]), (50.0, []), (49.5, []), (50.5, []), (50.6, [50.0]), (49.4, [50.0])],
    ids=["raised", "same", "half_below", "half_above", "beyond_above", "beyond_below"],
)
async def test_home_assistants_start_puts_the_normal_value_back(
    hass: HomeAssistant, tank: Tank, language: str, found: float, written: list[float]
) -> None:
    """The event missed — the put-back stopped by Home Assistant's stop before it wrote: the
    start writes the normal value, only where the setpoint differs."""
    from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
    from homeassistant.core import CoreState

    hass.set_state(CoreState.starting)
    tank.set_control(found)
    await answered(hass, language)
    await set_up(hass, tank_entry(tank))
    assert tank.written == []
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await settle(hass)
    assert tank.written == written


async def test_a_setpoint_above_the_normal_one_comes_back_after_10_minutes(
    hass: HomeAssistant, freezer: Any, tank: Tank, language: str
) -> None:
    """The safety net: raised by hand, or left raised by anything else, with no request on."""
    await answered(hass, language)
    await set_up(hass, tank_entry(tank))
    tank.set_control(60.0)
    await advance(hass, freezer, 9 * 60, step=30)
    assert tank.written == []
    await advance(hass, freezer, 2 * 60, step=30)
    assert tank.written == [50.0]


async def test_a_request_holds_the_safety_net(
    hass: HomeAssistant, freezer: Any, tank: Tank, language: str
) -> None:
    """While a request is on the raise stays: the safety net counts its 10 minutes only with no
    request on, and the request's end puts the value back first."""
    tank.set_control(60.0)
    await answered(hass, language)
    await set_up(hass, tank_entry(tank))
    await advance(hass, freezer, 8 * 60, step=30)
    await ask(hass)  # the raise is 56 °C: written, below the 60 °C set by hand
    await advance(hass, freezer, 4 * 60, step=30)
    assert tank.written == [50.0 + STEP]  # 12 minutes above, but a request on since 8
    await advance(hass, freezer, 60, step=30)
    assert tank.written == [50.0 + STEP, 50.0]  # the limit's end


async def test_nothing_is_written_without_a_normal_value(
    hass: HomeAssistant, freezer: Any, tank: Tank, language: str
) -> None:
    """The helper not set — unknown: no raise, no put-back, whatever the setpoint."""
    await answered(hass, language)
    hass.states.async_set(NORMAL, "unknown", {"min": 0, "max": 90})
    await set_up(hass, tank_entry(tank))
    tank.set_control(60.0)
    await ask(hass)
    await advance(hass, freezer, 15 * 60, step=30)
    assert tank.written == []


async def test_the_put_back_waits_for_the_setpoint_to_be_known(
    hass: HomeAssistant, freezer: Any, tank: Tank, language: str
) -> None:
    """Just after a start the entity may not know its value yet: no write on a guess; once it
    shows the raise, the safety net puts the normal value back after its 10 minutes."""
    tank.set_control("unknown")
    await answered(hass, language)
    await set_up(hass, tank_entry(tank))
    await ask(hass)  # the raise writes: what the entity showed does not matter to it
    tank.set_control("unknown")
    await advance(hass, freezer, LIMIT_S)
    assert tank.written == [50.0 + STEP]
    tank.set_control(50.0 + STEP)
    await advance(hass, freezer, 11 * 60, step=30)
    assert tank.written == [50.0 + STEP, 50.0]
