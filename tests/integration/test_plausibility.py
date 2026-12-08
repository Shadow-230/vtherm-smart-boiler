"""I19.11: the plausibility warnings rise and go with the analysis — flow and return swapped, an
indoor sensor picked as outdoor — naming their entities; nothing reaches control
(``core.plausibility``)."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.history import ZoneSeries
from custom_components.vtherm_smart_boiler.core.plausibility import SWAP_START_S
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import WEATHER_ENTITY, FakeBoiler, analyse_now, analysis_idle

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

SWAPPED = "flow_return_swapped"
INDOOR = "outdoor_sensor_indoor"
INDOOR_WEATHER = "outdoor_sensor_indoor_weather"
MINUTE = 60.0
HOUR = 3600.0
DAY = 86400.0
SIGNALS = (Signal.FLAME, Signal.FLOW, Signal.RETURN, Signal.DHW_ACTIVE, Signal.OUTDOOR)


async def set_up(hass: HomeAssistant, **extra: Any) -> Any:
    boiler = FakeBoiler(hass, SIGNALS)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={"signals": boiler.mapping()} | extra,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await analysis_idle(entry.runtime_data)
    return entry


def issue(hass: HomeAssistant, entry: Any, key: str) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{key}_{entry.entry_id}")


def burn(
    entry: Any,
    now: float,
    minutes: float,
    flow: float | None = 40.0,
    back: float | None = 50.0,
    dhw: bool | None = False,
) -> None:
    """One heating burn ending now, of ``minutes``, the readings steady through it."""
    history = entry.runtime_data.history
    start = now - minutes * MINUTE
    history.signals[Signal.FLAME] = Series([(now - DAY, False), (start, True), (now, False)])
    history.signals[Signal.FLOW] = Series([(now - DAY, flow)])
    history.signals[Signal.RETURN] = Series([(now - DAY, back)])
    history.signals[Signal.DHW_ACTIVE] = Series([(now - DAY, dhw)])


def judged(minutes: float) -> float:
    """A burn's length that judges ``minutes``, its first minutes left out."""
    return SWAP_START_S / MINUTE + minutes


@pytest.mark.parametrize(("minutes", "raised"), [(59.0, False), (61.0, True)])
async def test_a_return_above_the_flow_for_over_an_hour_of_heating_is_named(
    hass: HomeAssistant, minutes: float, raised: bool
) -> None:
    entry = await set_up(hass)
    now = dt_util.utcnow().timestamp()
    burn(entry, now, judged(minutes))
    await analyse_now(entry.runtime_data)
    found = issue(hass, entry, SWAPPED)
    assert (found is not None) is raised
    if found is None:
        return
    assert found.translation_key == SWAPPED
    assert found.severity is ir.IssueSeverity.WARNING
    assert not found.is_fixable
    assert found.translation_placeholders == {
        "flow": "sensor.fake_boiler_flow",
        "return": "sensor.fake_boiler_return",
        "margin": "5 °C",
        "hours": "1",
    }


async def test_the_swap_warning_stays_while_nothing_tells_and_goes_with_a_break(
    hass: HomeAssistant,
) -> None:
    entry = await set_up(hass)
    now = dt_util.utcnow().timestamp()
    burn(entry, now, judged(90.0))
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, SWAPPED) is not None
    burn(entry, now, judged(90.0), flow=None)  # unknown: no break
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, SWAPPED) is not None
    burn(entry, now, judged(30.0), flow=55.0, back=45.0)  # the right way round
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, SWAPPED) is None


@pytest.mark.parametrize(
    ("flow", "back", "dhw"),
    [(55.0, 45.0, False), (40.0, 50.0, True), (40.0, 50.0, None), (40.0, 45.0, False)],
    ids=["healthy", "hot_water", "hot_water_unknown", "within_5K"],
)
async def test_no_swap_warning_where_none_is_due(
    hass: HomeAssistant, flow: float, back: float, dhw: bool | None
) -> None:
    """A healthy burn, a hot-water draw — the return may read anything —, a draw that cannot be
    told, and a return above the flow only within two sensors' tolerance."""
    entry = await set_up(hass)
    now = dt_util.utcnow().timestamp()
    burn(entry, now, judged(180.0), flow, back, dhw)
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, SWAPPED) is None


def rooms_and_outdoor(
    entry: Any,
    now: float,
    outdoor: float,
    calling_h: float = 8.0,
    weather: float | None = None,
) -> None:
    """Two rooms at 20 and 22 °C over two days, calling the last ``calling_h`` hours; the
    outdoor sensor steady; the weather entity where given."""
    history = entry.runtime_data.history
    begin = now - 2 * DAY
    history.signals[Signal.OUTDOOR] = Series([(begin, outdoor)])
    history.zones = {
        name: ZoneSeries(
            name,
            temperature=Series([(begin, temperature)]),
            calling=Series([(begin, False), (now - calling_h * HOUR, True)]),
        )
        for name, temperature in (("climate.one", 20.0), ("climate.two", 22.0))
    }
    history.weather = Series() if weather is None else Series([(begin, weather)])


async def test_an_outdoor_sensor_reading_like_the_rooms_is_named(hass: HomeAssistant) -> None:
    """Without a weather entity: within 3 K of the rooms all day while the house called 8 h;
    kept while the house does not call; gone once the reading leaves the rooms' range."""
    entry = await set_up(hass)
    now = dt_util.utcnow().timestamp()
    rooms_and_outdoor(entry, now, 21.0)
    await analyse_now(entry.runtime_data)
    found = issue(hass, entry, INDOOR)
    assert found is not None
    assert found.severity is ir.IssueSeverity.WARNING
    assert not found.is_fixable
    assert found.translation_placeholders == {
        "entity": "sensor.fake_boiler_outdoor",
        "hours": "24",
        "band": "3 °C",
        "mean": "21 °C",
        "rooms": "21 °C",
        "called": "6",
        "base": "15.5 °C",
    }
    assert issue(hass, entry, INDOOR_WEATHER) is None
    rooms_and_outdoor(entry, now, 21.0, calling_h=0.0)  # summer: cannot tell
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, INDOOR) is not None
    rooms_and_outdoor(entry, now, 4.0)
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, INDOOR) is None


async def test_with_a_weather_entity_a_large_lasting_difference_names_both(
    hass: HomeAssistant,
) -> None:
    """The weather entity 18 K colder all day names both entities, whatever the house called;
    without its data the house's call decides, worded for it; the weather close by: none."""
    entry = await set_up(hass, weather=WEATHER_ENTITY)
    now = dt_util.utcnow().timestamp()
    rooms_and_outdoor(entry, now, 21.0, calling_h=0.0, weather=3.0)
    await analyse_now(entry.runtime_data)
    found = issue(hass, entry, INDOOR_WEATHER)
    assert found is not None
    assert found.translation_placeholders == {
        "entity": "sensor.fake_boiler_outdoor",
        "hours": "24",
        "band": "3 °C",
        "mean": "21 °C",
        "rooms": "21 °C",
        "weather": WEATHER_ENTITY,
        "weather_mean": "3 °C",
        "deviation": "6 °C",
    }
    assert issue(hass, entry, INDOOR) is None
    rooms_and_outdoor(entry, now, 21.0)  # the weather's data gone: the house decides
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, INDOOR_WEATHER) is None
    assert issue(hass, entry, INDOOR) is not None
    rooms_and_outdoor(entry, now, 21.0, weather=18.0)  # 3 K apart: a warm day
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, INDOOR) is None
    assert issue(hass, entry, INDOOR_WEATHER) is None


async def test_the_warnings_are_worded_in_home_assistants_unit(hass: HomeAssistant) -> None:
    hass.config.units = US_CUSTOMARY_SYSTEM
    entry = await set_up(hass)
    now = dt_util.utcnow().timestamp()
    burn(entry, now, judged(90.0))
    rooms_and_outdoor(entry, now, 21.0)
    await analyse_now(entry.runtime_data)
    swapped = issue(hass, entry, SWAPPED)
    assert swapped is not None
    assert swapped.translation_placeholders["margin"] == "9 °F"
    indoor = issue(hass, entry, INDOOR)
    assert indoor is not None
    placeholders = indoor.translation_placeholders
    assert (placeholders["band"], placeholders["mean"], placeholders["base"]) == (
        "5 °F",
        "70 °F",
        "59.9 °F",
    )


async def test_the_warnings_change_nothing_and_go_with_the_entry(hass: HomeAssistant) -> None:
    """Both raised: no service is called for them, no option changes; an unload keeps them —
    advice that lasts (I24.1) —, and the entry's removal takes them."""
    entry = await set_up(hass)
    now = dt_util.utcnow().timestamp()
    options = dict(entry.options)
    calls: list[Any] = []
    hass.bus.async_listen("call_service", calls.append)
    burn(entry, now, judged(90.0))
    rooms_and_outdoor(entry, now, 21.0)
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, SWAPPED) is not None
    assert issue(hass, entry, INDOOR) is not None
    await hass.async_block_till_done()
    assert calls == []
    assert dict(entry.options) == options
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert issue(hass, entry, SWAPPED) is not None
    assert issue(hass, entry, INDOOR) is not None
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert issue(hass, entry, SWAPPED) is None
    assert issue(hass, entry, INDOOR) is None


async def test_without_their_signals_no_warning(hass: HomeAssistant) -> None:
    """Only the flame and the flow mapped: neither check is made."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": boiler.mapping()}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await analyse_now(entry.runtime_data)
    assert entry.runtime_data.analysis.swap is None
    assert entry.runtime_data.analysis.indoor is None
    for key in (SWAPPED, INDOOR, INDOOR_WEATHER):
        assert issue(hass, entry, key) is None
