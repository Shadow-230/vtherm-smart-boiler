"""The AI assistants' tool for the Boiler page's Analyses tab, ``vtherm_smart_boiler__analyses``
(``research/2026-12-28-mcp-contract.md``, "A ninth tool"): the heating starts of the last days
and the energy signature, told from the running entry as the page's own command
(``vtherm_smart_boiler/days``) tells them — the same days and figures, only worded otherwise,
temperatures in Home Assistant's unit — and never an entity's ID or a room."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, timedelta
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler import llm as plugin_llm
from custom_components.vtherm_smart_boiler import websocket_api
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.building import (
    MIN_FIT_DAYS,
    MIN_OUTDOOR_SPREAD_K,
)
from custom_components.vtherm_smart_boiler.core.daily import DaySummary
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.websocket_api import own_entities

from .test_llm import answer, call, context, expose, exposure, tools
from .test_websocket import RATES, Client, connect, gas_entry, monitoring

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

TODAY = date(2026, 12, 10)
COLD = [-6.0, -4.0, -2.0, 0.0, 2.0, 4.0, 6.0, 8.0]
TEN = [-6.0, -4.5, -3.0, -1.5, 0.0, 1.5, 3.0, 4.5, 6.0, 7.5]
UNITS = [
    pytest.param("metric", "°C", id="celsius"),
    pytest.param("us", "°F", id="fahrenheit"),
]


@pytest.fixture(autouse=True)
def noon(freezer: Any) -> None:
    """Noon on 10 December in Home Assistant's test zone (US/Pacific): today's date is fixed."""
    freezer.move_to("2026-12-10 20:00:00+00:00")
    assert dt_util.now().date() == TODAY


def units(hass: HomeAssistant, system: str) -> None:
    if system == "us":
        hass.config.units = US_CUSTOMARY_SYSTEM


def to_f(celsius: float | None) -> float | None:
    return None if celsius is None else celsius * 9 / 5 + 32


def day_of(back: int, **fields: Any) -> DaySummary:
    """The local day ``back`` days before today, flame known for all of it, with ``fields``."""
    start = dt_util.start_of_local_day(TODAY - timedelta(days=back)).timestamp()
    end = dt_util.start_of_local_day(TODAY - timedelta(days=back - 1)).timestamp()
    values: dict[str, Any] = {"observed_s": end - start} | fields
    return replace(DaySummary.empty(start, end), **values)


def kept(*days: DaySummary) -> dict[float, DaySummary]:
    return {day.start: day for day in days}


def on_line(
    back: int, temperatures: list[float], slope: float, intercept: float, key: str, **fields: Any
) -> list[DaySummary]:
    return [
        day_of(back + k, outdoor_mean=t, gas=intercept + slope * t, gas_key=key, **fields)
        for k, t in enumerate(temperatures)
    ]


def wavy(
    back: int, slope: float, intercept: float, error: float, key: str, **fields: Any
) -> list[DaySummary]:
    """Ten days off their line by ``error``, in runs of two (the signature's own scatter)."""
    warmer = fields.pop("warmer", 0.0)
    return [
        day_of(
            back + k,
            outdoor_mean=t + warmer,
            gas=intercept + slope * (t + warmer) + error * (1 if k % 4 < 2 else -1),
            gas_key=key,
            **fields,
        )
        for k, t in enumerate(TEN)
    ]


async def exposed(hass: HomeAssistant, entry: Any, *more: str) -> None:
    """One of the plugin's entities exposed to Assist, so the tools are offered, and ``more``."""
    await exposure(hass)
    expose(hass, next(iter(own_entities(hass, entry.runtime_data).values())))
    for entity in more:
        expose(hass, entity)


# --- the starts -----------------------------------------------------------------------------


def starts_house() -> dict[float, DaySummary]:
    """Nine days back from yesterday (1 to 9 days back: ``b``): a whole day has ``b`` starts at
    07:00 and 2 at 19:00 and an outdoor mean of -``b``; the day 5 back has no summary, the day 3
    back was seen for half of it (99 starts); 07:00 was not seen on the days 9 and 8 back, 03:00 on
    4 of the days. Today's, one ahead's and a day long ago's summaries are there, to be left out."""
    days = []
    for b in (9, 8, 7, 6, 4, 3, 2, 1):
        hours = [b if h == 7 else 2 if h == 19 else 0 for h in range(24)]
        unseen = {9: (7,), 8: (7,), 7: (3,), 6: (3,), 4: (3,), 2: (3,)}.get(b)
        fields: dict[str, Any] = {"observed_s": 0.5 * 86400} if b == 3 else {}
        days.append(
            day_of(
                b,
                starts=99 if b == 3 else b + 2,
                outdoor_mean=-float(b),
                hourly_starts=tuple(hours),
                unseen_hours=unseen,
                **fields,
            )
        )
    return kept(*days, day_of(0, starts=77), day_of(-1, starts=88), day_of(60, starts=66))


@pytest.mark.parametrize(("system", "unit"), UNITS)
async def test_the_starts_of_the_last_days_as_the_page_counts_them(
    hass: HomeAssistant, system: str, unit: str
) -> None:
    _boiler, entry = await monitoring(hass)
    units(hass, system)
    entry.runtime_data.daily = starts_house()
    await exposed(hass, entry)

    found = await answer(hass, "analyses")
    assert found["temperature_unit"] == unit
    starts = found["burner_starts"]
    days = starts["days"]
    assert [d["date"] for d in days] == [f"2026-12-{n:02d}" for n in range(1, 10)]
    assert [(d["starts"], d["data"]) for d in days] == [
        (11, "whole"),
        (10, "whole"),
        (9, "whole"),
        (8, "whole"),
        (None, "none"),
        (6, "whole"),
        (99, "part"),
        (4, "whole"),
        (3, "whole"),
    ]
    for day, b in zip(days, range(9, 0, -1), strict=True):
        if day["data"] == "none":
            assert day["outdoor"] is None  # the gap knows nothing, not even a temperature
        else:  # a half-seen day keeps its temperature
            assert day["outdoor"] == pytest.approx(-b if unit == "°C" else to_f(-b), abs=0.051)

    # The last 7 days are the days 7 to 1 back: five whole ones, the gap and the half-seen day
    # among them adding nothing; the 7 before them are the two oldest, too few for a mean.
    week = starts["last_7_days"]
    assert (week["whole_days"], week["starts_a_day"]) == (5, 6.0)
    assert week["outdoor"] == pytest.approx(-4.0 if unit == "°C" else to_f(-4.0), abs=0.051)
    assert starts["week_before"] == {"whole_days": 2, "starts_a_day": None, "outdoor": None}
    every = starts["all_days"]  # seven whole days: 51 starts, -37 degrees
    assert (every["whole_days"], every["starts_a_day"]) == (7, round(51 / 7, 2))
    assert every["outdoor"] == pytest.approx(
        round(-37 / 7, 1) if unit == "°C" else to_f(-37 / 7), abs=0.051
    )

    hours = starts["by_hour"]
    assert len(hours) == 24
    assert hours[7] == pytest.approx(4.0)  # the days 7, 6, 4, 2, 1 back saw it: 20 starts
    assert hours[19] == pytest.approx(2.0)
    assert hours[5] == 0.0  # seen, no start
    assert hours[3] is None  # seen whole on three days only


async def test_the_starts_with_no_day_kept_are_told_as_nothing_known(hass: HomeAssistant) -> None:
    _boiler, entry = await monitoring(hass)
    entry.runtime_data.daily = kept(day_of(0, starts=4), day_of(-2, starts=4), day_of(50, starts=4))
    await exposed(hass, entry)
    starts = (await answer(hass, "analyses"))["burner_starts"]
    nothing = {"whole_days": 0, "starts_a_day": None, "outdoor": None}
    assert starts == {
        "days": [],
        "last_7_days": nothing,
        "week_before": nothing,
        "all_days": nothing,
        "by_hour": [None] * 24,
    }


# --- the signature --------------------------------------------------------------------------


async def meter_house(
    hass: HomeAssistant, hass_ws_client: Any, *signals: Signal, **section: Any
) -> tuple[Any, Client, str, str]:
    """A monitor-only entry with a gas meter reading in m³: its coordinator, the page's command,
    the key of its gas source and the meter's entity."""
    fake, entry = await gas_entry(hass, Signal.GAS_METER, *signals, **section)
    meter = fake.entity(Signal.GAS_METER)
    hass.states.async_set(meter, "1234.5", {"unit_of_measurement": "m³"})
    coordinator = entry.runtime_data
    assert coordinator.gas_key  # a meter is a source with a key
    await exposed(hass, entry)
    return coordinator, await connect(hass, hass_ws_client), coordinator.gas_key, meter


def agrees(told: dict[str, Any], page: dict[str, Any], system: str) -> None:
    """The tool's energy signature against the page command's (``page``: its ``signature``),
    figure for figure: temperatures and spreads in the unit of ``system``, the rest as they are."""

    def c(value: float) -> float | None:
        return value if system == "metric" else to_f(value)

    def k(value: float | None) -> float | None:
        return value if system == "metric" or value is None else value * 9 / 5

    tol = {"abs": 0.051}
    assert told["days_left_out"] == page["left_out"]
    assert told["days_needed"] == page["min_days"]
    assert told["outdoor_spread_needed"] == pytest.approx(k(page["min_spread_k"]), abs=0.051)
    for group in ("observing", "control"):
        got, was = told[group], page[group]
        assert got["days"] == was["days"], group
        assert got["reason"] == was["reason"], group
        if was["spread_k"] is None:
            assert got["outdoor_spread"] is None
        else:
            assert got["outdoor_spread"] == pytest.approx(k(was["spread_k"]), abs=0.0051)
        line = was["line"]
        if line is None:
            assert got["line"] is None, group
            continue
        found = got["line"]
        assert found["days"] == line["days"]
        assert found["outdoor_from"] == pytest.approx(c(line["low"]), **tol)
        assert found["outdoor_to"] == pytest.approx(c(line["high"]), **tol)
        at_from = line["intercept"] + line["slope"] * line["low"]
        at_to = line["intercept"] + line["slope"] * line["high"]
        assert found["gas_a_day_at_from"] == pytest.approx(at_from, abs=0.0051)
        assert found["gas_a_day_at_to"] == pytest.approx(at_to, abs=0.0051)
        assert found["gas_ends_at"] == pytest.approx(c(line["balance"]), **tol)
        assert found["r_squared"] == pytest.approx(line["r_squared"], abs=0.0051)
    compared = page["comparison"]
    if compared is None:
        assert told["comparison"] is None
        return
    got = told["comparison"]
    assert got["outdoor"] == pytest.approx(c(compared["outdoor"]), **tol)
    assert got["observing_gas_a_day"] == pytest.approx(compared["observing"], abs=0.0051)
    assert got["control_gas_a_day"] == pytest.approx(compared["control"], abs=0.0051)

    def percent(change: float | None) -> Any:
        """No less than all of it: the page's cap, a change below -100 % is -100 %."""
        return None if change is None else pytest.approx(max(-100.0, 100 * change), **tol)

    assert got["change_percent"] == percent(compared["change"])
    assert got["change_percent_low"] == percent(compared["change_low"])
    assert got["change_percent_high"] == percent(compared["change_high"])
    assert got["difference_shown"] is compared["shown"]


@pytest.mark.parametrize(("system", "unit"), UNITS)
async def test_the_signature_agrees_with_the_pages_command_and_counts_the_days_left_out(
    hass: HomeAssistant, hass_ws_client: Any, system: str, unit: str
) -> None:
    coordinator, client, key, _meter = await meter_house(hass, hass_ws_client)
    units(hass, system)
    coordinator.daily = kept(
        *on_line(12, COLD, -0.8, 12.0, key),
        *on_line(20, COLD, -0.7, 10.5, key, controlled_s=7200.0),
        *on_line(28, [-6.0, 0.0, 6.0], -0.8, 12.0, "another source"),  # not in the line
        day_of(31, outdoor_mean=17.0, gas=0.2, gas_key=key),  # a warm day: shown, not fitted
    )
    page = (await client.ask("days"))["result"]
    told = (await answer(hass, "analyses"))["energy_signature"]

    assert page["signature"]["comparison"] is not None  # the comparison is really there
    assert page["signature"]["observing"]["line"] is not None
    assert page["signature"]["control"]["line"] is not None
    agrees(told, page["signature"], system)
    assert (told["gas_source"], told["gas_unit"]) == ("meter", "m³")
    assert told["days_left_out"] == 3
    assert (told["days_needed"], told["observing"]["days"]) == (MIN_FIT_DAYS, 8)
    assert told["comparison"]["change_percent"] == pytest.approx(-12.5, abs=0.051)  # 9.8 / 11.2
    assert told["comparison"]["difference_shown"] is True
    spread = MIN_OUTDOOR_SPREAD_K if unit == "°C" else MIN_OUTDOOR_SPREAD_K * 9 / 5
    assert told["outdoor_spread_needed"] == pytest.approx(spread, abs=0.051)
    assert (await answer(hass, "analyses"))["temperature_unit"] == unit


async def test_before_the_first_look_the_threshold_is_none_as_the_page_has_it(
    hass: HomeAssistant, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No look at the boiler yet: every day with gas is a heating day, so the warm days of the
    controlled group stand in its line; the watched line's range reaches zero at the compared
    temperature, so the change has no range and no difference is shown."""
    coordinator, client, key, _meter = await meter_house(hass, hass_ws_client)
    coordinator.daily = kept(
        *wavy(12, -0.8, 7.0, 2.5, key),
        *wavy(24, -0.2, 4.0, 0.3, key, controlled_s=7200.0, warmer=10.0),
    )
    threshold_of = websocket_api._heating_threshold

    def before_the_first_look(asked: Any) -> float | None:
        # The monitor's data gone for this read alone: the entities, set up already, need it.
        looked, asked.data = asked.data, None
        try:
            return threshold_of(asked)
        finally:
            asked.data = looked

    monkeypatch.setattr(websocket_api, "_heating_threshold", before_the_first_look)
    page = (await client.ask("days"))["result"]["signature"]
    told = (await answer(hass, "analyses"))["energy_signature"]
    assert page["comparison"] is not None
    assert (page["comparison"]["change_low"], page["comparison"]["change_high"]) == (None, None)
    agrees(told, page, "metric")
    assert told["comparison"]["change_percent_low"] is None
    assert told["comparison"]["change_percent_high"] is None
    assert told["comparison"]["difference_shown"] is False
    assert told["control"]["line"] is not None


async def test_a_change_range_below_all_of_the_gas_is_capped_at_minus_100_percent(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """The watched days lie on a clean line; the controlled days are scattered, and at the warm
    edge of their range, where the two meet, their range reaches below zero gas: the change's
    low end is below -100 % on the page's command (raw) and -100 % here — never less."""
    coordinator, client, key, _meter = await meter_house(hass, hass_ws_client)
    noise = [-1.5, 2.5, -2.5, 2.5, -2.5, 2.5, -2.0, 1.0]
    coordinator.daily = kept(
        *on_line(12, [6.0, 7.0, 8.0, 9.0, 10.0, 12.0, 14.0], -0.8, 12.0, key),
        *[
            day_of(30 + k, outdoor_mean=t, gas=7.0 - 0.7 * t + n, gas_key=key, controlled_s=7200.0)
            for k, (t, n) in enumerate(zip(COLD, noise, strict=True))
        ],
    )
    page = (await client.ask("days"))["result"]["signature"]
    assert page["comparison"] is not None
    assert page["comparison"]["change_low"] < -1.0  # the raw figure goes below all of it
    assert page["comparison"]["change"] > -1.0
    signature = (await answer(hass, "analyses"))["energy_signature"]
    told = signature["comparison"]
    assert told["change_percent_low"] == -100.0
    assert -100.0 < told["change_percent"] < 0.0
    assert told["change_percent_high"] >= told["change_percent"]
    agrees(signature, page, "metric")


@pytest.mark.parametrize(
    ("reason", "temperatures", "gas"),
    [
        ("too_few_days", COLD[:3], [10.0, 9.0, 8.0]),
        (
            "too_little_spread",
            [-2.0, -1.0, 0.0, 1.0, 2.0, 1.0, 0.0, -1.0],
            [12 - 0.8 * t for t in [-2.0, -1.0, 0.0, 1.0, 2.0, 1.0, 0.0, -1.0]],
        ),
        ("not_heating", COLD, [5.0 + 0.3 * t for t in COLD]),
        ("too_scattered", COLD, [10.0, 2.0, 11.0, 3.0, 9.0, 1.0, 10.0, 2.0]),
    ],
)
async def test_a_group_without_a_line_says_why_as_the_page_does(
    hass: HomeAssistant,
    hass_ws_client: Any,
    reason: str,
    temperatures: list[float],
    gas: list[float],
) -> None:
    coordinator, client, key, _meter = await meter_house(hass, hass_ws_client)
    coordinator.daily = kept(
        *[
            day_of(12 + k, outdoor_mean=t, gas=g, gas_key=key)
            for k, (t, g) in enumerate(zip(temperatures, gas, strict=True))
        ]
    )
    page = (await client.ask("days"))["result"]["signature"]
    told = (await answer(hass, "analyses"))["energy_signature"]
    assert told["observing"]["reason"] == reason
    assert told["observing"]["line"] is None
    assert told["observing"]["days"] == len(temperatures)
    assert told["comparison"] is None
    agrees(told, page, "metric")
    assert told["control"]["reason"] == "too_few_days"  # no day of it at all
    assert (told["control"]["days"], told["control"]["outdoor_spread"]) == (0, None)


@pytest.mark.parametrize(
    ("signals", "parameters", "section"),
    [
        ((), None, {}),  # gas use not asked: off
        ((), None, {"gas_use": True}),  # asked, nothing to measure it by
        ((), None, {"heat_source": "oil"}),  # an oil boiler: no gas to tell
        ((), None, {"heat_source": "electric", "gas_use": True}),
        ((Signal.MODULATION,), RATES, {"gas_use": False}),
        ((Signal.MODULATION,), {"gas_at_min_power": 3.0}, {"gas_use": True}),  # one rate only
        ((), None, {"heat_source": "gas", "connection": "relay", "relay_reads_boiler": False}),
    ],
    ids=["off", "nothing", "oil", "electric", "modulation_off", "one_rate", "relay_reads_nothing"],
)
async def test_without_a_gas_source_no_day_stands_in_a_line_and_the_starts_are_still_told(
    hass: HomeAssistant,
    hass_ws_client: Any,
    signals: tuple[Signal, ...],
    parameters: dict[str, float] | None,
    section: dict[str, Any],
) -> None:
    _fake, entry = await gas_entry(hass, *signals, parameters=parameters, **section)
    client = await connect(hass, hass_ws_client)
    coordinator = entry.runtime_data
    assert coordinator.gas_key == ""
    await exposed(hass, entry)
    coordinator.daily = kept(*on_line(12, COLD, -0.8, 12.0, ""))
    page = (await client.ask("days"))["result"]
    found = await answer(hass, "analyses")
    told = found["energy_signature"]

    assert told["gas_source"] == page["gas_source"] != "meter"
    assert told["gas_unit"] is None
    assert (told["observing"]["days"], told["observing"]["line"]) == (0, None)
    assert told["observing"]["reason"] == "too_few_days"
    assert told["comparison"] is None
    assert told["days_left_out"] == 8  # the page counts them so too
    agrees(told, page["signature"], "metric")
    # The starts do not need a gas source: the days are there.
    shown = found["burner_starts"]["days"]
    assert shown[0]["date"] == str(TODAY - timedelta(days=19))
    assert shown[-1]["data"] == "none"  # the day before yesterday


@pytest.mark.parametrize(
    "stored",
    [
        {"outdoor_mean": float("nan")},
        {"outdoor_mean": float("inf")},
        {"observed_s": float("nan"), "starts": 3},
        {"hourly_starts": (1,) * 24, "unseen_hours": (30,)},
    ],
    ids=["outdoor_nan", "outdoor_inf", "observed_nan", "unseen_hour_out_of_range"],
)
async def test_the_answer_is_json_and_tells_no_entity_even_with_wrong_values_stored(
    hass: HomeAssistant, hass_ws_client: Any, stored: dict[str, Any]
) -> None:
    coordinator, _client, key, meter = await meter_house(hass, hass_ws_client)
    expose(hass, meter)  # exposed too: the tool names no entity all the same
    days = [
        *on_line(12, COLD, -0.8, 12.0, key),
        *on_line(20, COLD, -0.7, 10.5, key, controlled_s=7200.0),
        *[replace(d, **stored) for d in on_line(1, COLD[:4], -0.8, 12.0, key)],
    ]
    coordinator.daily = kept(*days)
    result = await call(hass, "analyses")
    assert result.error is False, result.data
    text = json.dumps(result.data, allow_nan=False)  # NaN and infinity are no JSON
    assert meter not in text
    own = set(own_entities(hass, coordinator).values())
    assert not any(entity in text for entity in own)
    assert not [leaf for leaf in leaves(result.data) if plugin_llm.ENTITY_ID.match(leaf)]


def leaves(value: Any) -> list[str]:
    """Every text in a nested answer, keys included."""
    if isinstance(value, dict):
        return [t for k, v in value.items() for t in [str(k), *leaves(v)]]
    if isinstance(value, list | tuple):
        return [t for v in value for t in leaves(v)]
    return [value] if isinstance(value, str) else []


@pytest.mark.parametrize(("system", "spread"), [("metric", 8.0), ("us", 14.4)])
async def test_with_no_day_kept_the_answer_has_every_key_and_says_nothing_known(
    hass: HomeAssistant, system: str, spread: float
) -> None:
    _boiler, entry = await monitoring(hass)
    units(hass, system)
    entry.runtime_data.daily = {}
    await exposed(hass, entry)
    found = await answer(hass, "analyses")
    nothing = {"days": 0, "outdoor_spread": None, "reason": "too_few_days", "line": None}
    assert found["energy_signature"] == {
        "gas_source": "off",
        "gas_unit": None,
        "observing": nothing,
        "control": nothing,
        "comparison": None,
        "days_left_out": 0,
        "days_needed": MIN_FIT_DAYS,
        "outdoor_spread_needed": spread,
    }
    assert set(found) == {"temperature_unit", "burner_starts", "energy_signature"}
    assert found["burner_starts"]["days"] == []


# --- wrong arguments, the plugin not running -----------------------------------------------


@pytest.mark.parametrize(
    "args",
    [
        {"anything": 1},
        {"days": 7},
        {"hours": 24},  # another tool's argument
        {"group": "building"},
        {"temperature_unit": "°F"},
        {"anything": None},
    ],
)
async def test_arguments_are_refused_the_tool_takes_none(
    hass: HomeAssistant, args: dict[str, Any]
) -> None:
    _boiler, entry = await monitoring(hass)
    await exposed(hass, entry)
    result = await call(hass, "analyses", **args)
    assert (result.error, result.data["error"]) == (True, "invalid_arguments")
    assert result.data["message"]
    tool = tools(hass)[f"{DOMAIN}__analyses"]
    for wrong in ([], [1], "days"):
        result = await tool.async_call(
            hass,
            llm.ToolInput(tool_name=tool.name, tool_args=wrong),  # type: ignore[arg-type]
            context(),
        )
        assert (result.error, result.data["error"]) == (True, "invalid_arguments"), wrong


async def test_not_running_the_tool_answers_that_and_not_an_exception(
    hass: HomeAssistant,
) -> None:
    _boiler, entry = await monitoring(hass)
    await exposed(hass, entry)
    tool = tools(hass)[f"{DOMAIN}__analyses"]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    result = await tool.async_call(
        hass, llm.ToolInput(tool_name=tool.name, tool_args={}), context()
    )
    assert (result.error, result.data["error"]) == (True, "not_running")
