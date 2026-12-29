"""What the Boiler page reads (``docs/en/development/plans/plan-i10-boiler-page.md``, I10.2): the
installation, the curve's points with the settings' checks — for the settings in use or for draft
values, nothing saved — and the daily summaries; each from the running entry only."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.curve import HeatingCurve, curve_of
from custom_components.vtherm_smart_boiler.core.daily import DaySummary
from custom_components.vtherm_smart_boiler.core.limits import FlowLimits, limit_flow
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.websocket_api import (
    MIXING_ENTITY_KEYS,
    MIXING_VIEW_KEYS,
    async_setup_websocket,
    installation_view,
)

from .harness import FakeBoiler
from .test_control import (  # the rig fixture comes with them
    EXPECTED,
    STRAIGHT_CIRCUIT,
    Rig,
    add_current_entry,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
    start,
)
from .test_setup import entity_id, entry_for, setup

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DAY = 86400.0


class Client:
    """A signed-in user's WebSocket connection, one command at a time."""

    def __init__(self, ws: Any) -> None:
        self.ws = ws
        self.next_id = 1

    async def ask(self, command: str, **fields: Any) -> dict[str, Any]:
        self.next_id += 1
        await self.ws.send_json({"id": self.next_id, "type": f"{DOMAIN}/{command}", **fields})
        reply = await self.ws.receive_json()
        assert reply["id"] == self.next_id
        return reply


async def connect(hass: HomeAssistant, hass_ws_client: Any) -> Client:
    assert await async_setup_component(hass, "websocket_api", {})
    return Client(await hass_ws_client(hass))


async def monitoring(hass: HomeAssistant):
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    return boiler, entry


async def test_nothing_running_answers_not_running(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    async_setup_websocket(hass)
    async_setup_websocket(hass)  # once per run: a second call changes nothing
    client = await connect(hass, hass_ws_client)
    for command in ("installation", "curve", "days", "burns", "journal", "hot_water", "curve/save"):
        reply = await client.ask(command)
        assert reply["success"] is False, command
        assert reply["error"]["code"] == "not_running"


async def test_the_installation_of_a_monitor_only_entry(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)

    reply = await client.ask("installation")
    assert reply["success"] is True
    view = reply["result"]
    assert view["entry_id"] == entry.entry_id
    assert view["title"] == "Boiler"
    assert view["page_version"] is None  # no frontend in this test: no page served
    assert view["signals"] == {
        Signal.FLAME.value: boiler.entity(Signal.FLAME),
        Signal.FLOW.value: boiler.entity(Signal.FLOW),
    }
    assert view["entities"]["connection"] == entity_id(hass, entry, "binary_sensor", "connection")
    assert "sidebar_page" not in view["entities"]  # a setting since 2026-12-05, no switch
    assert set(view["boiler"]) == {
        "type", "dhw", "condensing", "dhw_priority", "condensing_return",
    }  # fmt: skip
    assert view["boiler"]["condensing_return"] == 55.0  # I22.9: no fuel said, natural gas's
    assert view["hot_water_controls"] == {}  # I14.20: none picked
    assert view["curve"] is None  # monitoring only: control sets no water
    assert view["heat_demand"] is None  # no helper picked without control (I14.16)
    assert view["short_burn_min"] == 10.0  # the monitor's default
    assert view["vt_reload_needed"] is False  # I14.4: VT handed its rooms over
    assert view["vt_thresholds"] is None  # I14.12: not asked without control, no tile
    assert view["zones_call"] is None  # I16.3: no thresholds, no helper: nothing to judge
    # F39: the feature of each entity this run created that belongs to one, by its key — the
    # burner's figures and the frequent starts to the cycles; none for an entity of no feature,
    # none for one not created.
    features_of = view["features_of"]
    assert features_of["alarm_frequent_starts"] == features_of["starts_per_hour"] == "cycles"
    assert set(features_of) <= set(view["entities"])
    assert "connection" not in features_of
    assert "alarm_low_flow" not in features_of  # no pump signal: not created
    for circuit in view["circuits"]:
        assert set(circuit) == {
            "id", "name", "control", "fixed_temperature", "max_flow", "needed", "zones",
            "mixing_target", "mixing_temperature", "mixing_slope", "mixing_shift", "mixing_drive",
            "mixing_sensor", "mixing_setpoint", "supply_sensor", "return_sensor", "own_water",
            # W32: the water of its own — whether other automation's has a mixer, the choice,
            # what the choice uses, and the same of the floor rooms on a shared circuit.
            "has_mixer", "water_choice", "water_slope", "water_shift", "water_temperature",
            "floor_choice", "floor_slope", "floor_shift", "floor_temperature", "water_excess",
        }  # fmt: skip
        assert {key: circuit[key] for key in MIXING_VIEW_KEYS} == dict.fromkeys(MIXING_VIEW_KEYS)
        # Nothing answered: no choice, no number, no mixer — the page draws nothing of its own.
        own = ("has_mixer", "water_choice", "water_slope", "water_shift", "water_temperature")
        floor = ("floor_choice", "floor_slope", "floor_shift", "floor_temperature")
        assert {key: circuit[key] for key in (*own, *floor)} == dict.fromkeys((*own, *floor))
        # I29.2: no mixing circuit, so neither of its entities.
        entities = {key: circuit[key] for key in MIXING_ENTITY_KEYS}
        assert entities == dict.fromkeys(MIXING_ENTITY_KEYS)

    reply = await client.ask("curve")
    assert reply["success"] is False
    assert reply["error"]["code"] == "no_curve"


@pytest.mark.parametrize(
    ("heat_source", "condensing_return"),
    [("gas", 55.0), ("lpg", 51.0), ("oil", 47.0), ("other", 55.0), ("electric", 55.0)],
)
async def test_the_installation_sends_the_heat_sources_condensing_return(
    hass: HomeAssistant, hass_ws_client: Any, heat_source: str, condensing_return: float
) -> None:
    """I22.9: the page draws the condensing line at the heat source's own return — LPG's and
    oil's dew points lie below natural gas's 55 °C, which the page once used for every fuel; a
    fuel not said, "other" or electric keep gas's, as the monitor does."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    stored = {**entry_for(boiler).options, "boiler": {"heat_source": heat_source}}
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=stored)
    await setup(hass, entry)
    client = await connect(hass, hass_ws_client)
    view = (await client.ask("installation"))["result"]
    assert view["boiler"]["condensing_return"] == condensing_return
    assert entry.runtime_data.config.monitor.monitor.condensing_return == condensing_return


async def test_the_days_oldest_first_and_from_a_moment(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    _boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    coordinator = entry.runtime_data
    coordinator.daily = {
        start: DaySummary.empty(start, start + DAY) for start in (3 * DAY, 1 * DAY, 2 * DAY)
    }

    reply = await client.ask("days")
    assert [day["start"] for day in reply["result"]["days"]] == [DAY, 2 * DAY, 3 * DAY]
    assert reply["result"]["days"][0] == DaySummary.empty(DAY, 2 * DAY).to_dict()
    # The weeks, as core.weekly reckons them over every day kept: one block of three days here.
    (week,) = reply["result"]["weeks"]
    assert (week["start"], week["end"], week["days"]) == (-3 * DAY, 4 * DAY, 3)
    assert week["per_degree_day"] is None
    reply = await client.ask("days", since=2 * DAY)
    assert [day["start"] for day in reply["result"]["days"]] == [2 * DAY, 3 * DAY]


async def test_the_days_come_with_their_energy_signature(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """I10.7: the signature as core.signature fits it through the heating threshold in use —
    here the class default, 15 °C: eight cold days on one line, a warm one shown, not fitted."""
    _boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    temperatures = [-6.0, -4.0, -2.0, 0.0, 2.0, 4.0, 6.0, 8.0, 17.0]
    # W63-D10: the signature takes the days measured with the gas source in force, by their key.
    entry.runtime_data.gas_key = "a-source"
    entry.runtime_data.daily = {
        k * DAY: replace(
            DaySummary.empty(k * DAY, (k + 1) * DAY),
            observed_s=DAY,
            outdoor_mean=t,
            gas=max(0.2, 12.0 - 0.8 * t),
            gas_key="a-source",
        )
        for k, t in enumerate(temperatures)
    }
    signature = (await client.ask("days"))["result"]["signature"]
    assert [day["fitted"] for day in signature["days"]] == [True] * 8 + [False]
    line = signature["observing"]["line"]
    assert (line["slope"], line["intercept"]) == (pytest.approx(-0.8), pytest.approx(12.0))
    assert (line["days"], line["balance"]) == (8, pytest.approx(15.0))
    # W63-D11: each group says its heating days and the kelvins they spread over.
    assert (signature["observing"]["days"], signature["observing"]["spread_k"]) == (
        8,
        pytest.approx(14.0),
    )
    assert signature["control"] == {
        "line": None,
        "reason": "too_few_days",
        "days": 0,
        "spread_k": None,
    }
    assert signature["left_out"] == 0
    assert signature["comparison"] is None
    assert (await client.ask("days"))["result"]["gas_unit"] is None  # no gas meter here


async def test_the_weeks_take_their_band_from_the_signatures_scatter(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """I13.5: fourteen cold days, each off the line by ±0.5 in turn: the watched line's scatter
    gives each week's band around its gas per degree-day; the comparison, with no controlled
    days, stays none."""
    _boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    entry.runtime_data.daily = {
        k * DAY: replace(
            DaySummary.empty(k * DAY, (k + 1) * DAY),
            observed_s=DAY,
            outdoor_mean=-6.0 + k,
            gas=12.0 - 0.8 * (-6.0 + k) + (0.5 if k % 2 else -0.5),
            degree_days=15.0 - (-6.0 + k),
        )
        for k in range(14)
    }
    result = (await client.ask("days"))["result"]
    weeks = result["weeks"]
    assert len(weeks) == 2
    for week in weeks:
        assert week["low"] < week["per_degree_day"] < week["high"]
    assert result["signature"]["comparison"] is None


# --- W63-D9 to D11: the gas source, the signature's days left out, the answer's new keys --------

DAYS_KEYS = {"days", "weeks", "signature", "gas_unit", "gas_source", "gas_rates_offered"}
SIGNATURE_KEYS = {
    "days",
    "observing",
    "control",
    "comparison",
    "min_days",
    "min_spread_k",
    "left_out",
}
RATES = {"gas_at_min_power": 3.0, "gas_at_max_power": 12.0}


async def gas_entry(
    hass: HomeAssistant,
    *signals: Signal,
    parameters: dict[str, float] | None = None,
    **boiler_section: Any,
):
    """A monitor-only entry mapping the flame and flow and ``signals``, with ``parameters`` beside
    the boiler's powers and ``boiler_section`` as its boiler section."""
    fake = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, *signals))
    fake.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(fake)
    stored = dict(entry.options)
    if boiler_section:
        stored["boiler"] = boiler_section
    if parameters is not None:
        stored["parameters"] = {"boiler_min_power": 4.0, "boiler_max_power": 25.0} | parameters
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=stored)
    await setup(hass, entry)
    return fake, entry


def cold_days(
    count: int, first: int = 0, gas_key: str = "", offset: float = 0.0
) -> dict[float, DaySummary]:
    """Cold days on a line (12 − 0.8 °C each), each of the gas source ``gas_key``."""
    return {
        (first + k) * DAY: replace(
            DaySummary.empty((first + k) * DAY, (first + k + 1) * DAY),
            observed_s=DAY,
            outdoor_mean=-6.0 + 2 * (k % 8),
            gas=12.0 + offset - 0.8 * (-6.0 + 2 * (k % 8)),
            gas_key=gas_key,
        )
        for k in range(count)
    }


async def test_the_answer_keeps_every_key_and_adds_the_new_ones(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    _boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    entry.runtime_data.daily = {0.0: DaySummary.empty(0.0, DAY)}
    result = (await client.ask("days"))["result"]
    assert set(result) == DAYS_KEYS
    assert set(result["signature"]) == SIGNATURE_KEYS
    assert isinstance(result["gas_source"], str)
    assert isinstance(result["gas_rates_offered"], bool)
    for fit in ("observing", "control"):
        assert set(result["signature"][fit]) == {"line", "reason", "days", "spread_k"}
    assert result["signature"]["left_out"] == 0


async def test_each_day_comes_with_its_unseen_hours_and_its_gas_source(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    _boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    entry.runtime_data.daily = {
        0.0: replace(DaySummary.empty(0.0, DAY), unseen_hours=(3, 4), gas_key="a-source"),
        DAY: replace(DaySummary.empty(DAY, 2 * DAY), unseen_hours=()),
        2 * DAY: DaySummary.empty(2 * DAY, 3 * DAY),  # kept before both: none known
    }
    days = (await client.ask("days"))["result"]["days"]
    assert [(d["unseen_hours"], d["gas_key"]) for d in days] == [
        ([3, 4], "a-source"),
        ([], ""),
        (None, ""),
    ]
    since = (await client.ask("days", since=DAY))["result"]["days"]
    assert [(d["unseen_hours"], d["gas_key"]) for d in since] == [([], ""), (None, "")]


@pytest.mark.parametrize(
    ("signals", "parameters", "section", "expected"),
    [
        ((Signal.GAS_METER,), None, {}, "meter"),
        ((Signal.GAS_METER,), None, {"gas_use": True}, "meter"),
        ((Signal.GAS_METER, Signal.MODULATION), RATES, {}, "meter"),
        ((Signal.MODULATION,), RATES, {}, "modulation"),
        ((Signal.MODULATION,), RATES, {"gas_use": True}, "modulation"),
        ((Signal.GAS_METER,), None, {"gas_use": False}, "off"),
        ((Signal.MODULATION,), RATES, {"gas_use": False}, "off"),
        ((), None, {"gas_use": False}, "off"),
        ((), None, {}, "off"),
        ((), None, {"gas_use": True}, "none"),
        ((Signal.MODULATION,), {"gas_at_min_power": 3.0}, {"gas_use": True}, "none"),
        ((Signal.MODULATION,), None, {"gas_use": True}, "none"),
        ((), None, {"heat_source": "oil"}, "not_offered"),
        ((), None, {"heat_source": "oil", "gas_use": True}, "not_offered"),
        ((), None, {"heat_source": "oil", "gas_use": False}, "not_offered"),
        ((), None, {"heat_source": "electric", "gas_use": True}, "none"),
    ],
    ids=[
        "meter",
        "meter_switched_on",
        "meter_before_modulation",
        "modulation",
        "modulation_switched_on",
        "meter_gas_use_off",
        "modulation_gas_use_off",
        "nothing_gas_use_off",
        "nothing",
        "on_nothing_to_measure_by",
        "modulation_one_rate",
        "modulation_no_rates",
        "oil",
        "oil_gas_use_on",
        "oil_gas_use_off",
        "electric",
    ],
)
async def test_the_days_name_the_gas_source_in_force(
    hass: HomeAssistant,
    hass_ws_client: Any,
    signals: tuple[Signal, ...],
    parameters: dict[str, float] | None,
    section: dict[str, Any],
    expected: str,
) -> None:
    _fake, _entry = await gas_entry(hass, *signals, parameters=parameters, **section)
    client = await connect(hass, hass_ws_client)
    assert (await client.ask("days"))["result"]["gas_source"] == expected


@pytest.mark.parametrize(
    ("section", "offered"),
    [
        ({}, True),  # a fuel not said keeps every field
        ({"heat_source": "gas"}, True),
        ({"heat_source": "lpg"}, True),
        ({"heat_source": "other"}, True),
        ({"heat_source": "electric"}, False),
        ({"heat_source": "oil"}, False),
        ({"heat_source": "gas", "gas_use": False}, True),  # offered whatever the switch says
        ({"heat_source": "oil", "gas_use": True}, False),
        ({"heat_source": "electric", "gas_use": True}, False),
        # A relay that reads nothing else shows no modulation, so no rates to enter.
        ({"heat_source": "gas", "connection": "relay", "relay_reads_boiler": False}, False),
        ({"heat_source": "gas", "connection": "relay"}, False),  # flame and flow only mapped
        ({"heat_source": "gas", "connection": "relay", "relay_reads_boiler": True}, True),
        ({"connection": "relay", "relay_reads_boiler": False}, False),
        ({"heat_source": "oil", "connection": "relay", "relay_reads_boiler": True}, False),
        ({"heat_source": "gas", "connection": "opentherm_gw"}, True),
        # Answers this version cannot read are no fuel and no relay: the fields stay.
        ({"heat_source": "steam"}, True),
        ({"heat_source": 5}, True),
        ({"heat_source": ["oil"]}, True),
        ({"heat_source": "gas", "connection": ["relay"]}, True),
        ({"heat_source": "gas", "connection": "relay", "relay_reads_boiler": "no"}, False),
    ],
    ids=[
        "fuel_not_said",
        "gas",
        "lpg",
        "other",
        "electric",
        "oil",
        "gas_use_off",
        "oil_gas_use_on",
        "electric_gas_use_on",
        "relay_reads_nothing_else",
        "relay_no_answer",
        "relay_reads_boiler",
        "relay_reads_nothing_else_no_fuel",
        "oil_relay_reads_boiler",
        "gateway",
        "fuel_unknown_text",
        "fuel_a_number",
        "fuel_a_list",
        "connection_a_list",
        "relay_answer_a_text",
    ],
)
async def test_the_days_say_whether_the_settings_offer_the_gas_rates(
    hass: HomeAssistant, hass_ws_client: Any, section: dict[str, Any], offered: bool
) -> None:
    await gas_entry(hass, **section)
    client = await connect(hass, hass_ws_client)
    result = (await client.ask("days"))["result"]
    assert result["gas_rates_offered"] is offered


async def test_a_meter_with_a_unit_gives_it_and_an_estimate_gives_none(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    fake, _entry = await gas_entry(hass, Signal.GAS_METER)
    client = await connect(hass, hass_ws_client)
    meter = fake.entity(Signal.GAS_METER)
    hass.states.async_set(meter, "1234.5", {"unit_of_measurement": "m³"})
    result = (await client.ask("days"))["result"]
    assert (result["gas_source"], result["gas_unit"]) == ("meter", "m³")
    hass.states.async_set(meter, "1234.5", {"unit_of_measurement": "kWh"})  # it follows
    assert (await client.ask("days"))["result"]["gas_unit"] == "kWh"


@pytest.mark.parametrize(
    "state",
    ["unavailable", "unknown", "no_unit", "empty_unit", "gone"],
)
async def test_a_meter_whose_unit_is_not_known_now_is_still_a_meter(
    hass: HomeAssistant, hass_ws_client: Any, state: str
) -> None:
    """The source is the settings'; the unit is what the entity says now. A meter that says none
    is a meter with no unit — never an estimate, which the page words by the source."""
    fake, _entry = await gas_entry(hass, Signal.GAS_METER)
    client = await connect(hass, hass_ws_client)
    meter = fake.entity(Signal.GAS_METER)
    if state == "gone":
        hass.states.async_remove(meter)
    elif state == "no_unit":
        hass.states.async_set(meter, "1234.5", {})
    elif state == "empty_unit":
        hass.states.async_set(meter, "1234.5", {"unit_of_measurement": ""})
    else:
        hass.states.async_set(meter, state, {})
    result = (await client.ask("days"))["result"]
    assert (result["gas_source"], result["gas_unit"]) == ("meter", None)


async def test_an_estimate_from_the_modulation_has_no_unit(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    fake, _entry = await gas_entry(hass, Signal.MODULATION, parameters=RATES)
    client = await connect(hass, hass_ws_client)
    # A state with a unit on the modulation sensor is not a gas unit.
    hass.states.async_set(fake.entity(Signal.MODULATION), "40", {"unit_of_measurement": "%"})
    result = (await client.ask("days"))["result"]
    assert (result["gas_source"], result["gas_unit"]) == ("modulation", None)


async def test_the_signature_takes_only_the_days_of_the_gas_source_in_force(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """D10: two sources never in one line — the days of the other source, and those kept with no
    source, are left out and counted, and the groups' days and spread are those of the line."""
    _boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    coordinator = entry.runtime_data
    coordinator.gas_key = "b"
    coordinator.daily = (
        cold_days(8, 0, "a", offset=5.0) | cold_days(8, 20, "b") | cold_days(2, 40, "")
    )
    signature = (await client.ask("days"))["result"]["signature"]
    assert [d["start"] for d in signature["days"]] == [(20 + k) * DAY for k in range(8)]
    assert signature["left_out"] == 10
    line = signature["observing"]["line"]
    assert (line["slope"], line["intercept"]) == (pytest.approx(-0.8), pytest.approx(12.0))
    assert (signature["observing"]["days"], signature["observing"]["spread_k"]) == (
        8,
        pytest.approx(14.0),
    )
    # The same days, the other source in force.
    coordinator.gas_key = "a"
    signature = (await client.ask("days"))["result"]["signature"]
    assert [d["start"] for d in signature["days"]] == [k * DAY for k in range(8)]
    assert signature["left_out"] == 10
    assert signature["observing"]["line"]["intercept"] == pytest.approx(17.0)
    # Every day is still in the days the answer carries.
    assert len((await client.ask("days"))["result"]["days"]) == 18


async def test_the_signature_shows_no_day_where_no_gas_source_is_in_force(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    _boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    coordinator = entry.runtime_data
    assert coordinator.gas_key == ""  # no gas source mapped here
    coordinator.daily = cold_days(8, 0, "") | cold_days(8, 20, "a")
    result = (await client.ask("days"))["result"]
    signature = result["signature"]
    assert signature["days"] == []
    assert signature["observing"]["line"] is None
    assert signature["observing"]["reason"] == "too_few_days"
    assert (signature["observing"]["days"], signature["observing"]["spread_k"]) == (0, None)
    assert signature["comparison"] is None
    # Each of the 16 days would have been shown but for its source: all are counted as left out.
    assert signature["left_out"] == 16
    assert len(result["days"]) == 16  # the days themselves are all there


async def restart(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    *,
    meter: str | None = None,
    gas_use: bool | None = None,
):
    """Unload the entry (which writes its store), change its options as the settings would —
    the gas meter picked, the gas use switched — and set it up again: a new coordinator that
    reads the days the old one kept. Returns it."""
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    changed = dict(entry.options)
    if meter is not None:
        changed["signals"] = {**changed["signals"], "gas_meter": meter}
    if gas_use is not None:
        changed["boiler"] = {**changed.get("boiler", {}), "gas_use": gas_use}
    hass.config_entries.async_update_entry(entry, options=changed)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry.runtime_data


async def metered_house(hass: HomeAssistant, hass_ws_client: Any):
    """A monitor-only entry with a registered gas meter A, a second registered meter B, and a
    client; the coordinator keeps eight cold days long past, measured with meter A."""
    from homeassistant.helpers import entity_registry as er
    from homeassistant.util import dt as dt_util

    registry = er.async_get(hass)
    fake = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.GAS_METER))
    fake.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    meter_a = registry.async_get_or_create(
        "sensor", "fake", "gas_meter", suggested_object_id="fake_gas_meter"
    ).entity_id
    meter_b = registry.async_get_or_create(
        "sensor", "fake", "gas_meter_b", suggested_object_id="other_gas_meter"
    ).entity_id
    entry = entry_for(fake)
    assert entry.options["signals"]["gas_meter"] == meter_a
    await setup(hass, entry)
    client = await connect(hass, hass_ws_client)
    now = dt_util.utcnow().timestamp()
    first = int(now // DAY) - 150
    coordinator = entry.runtime_data
    coordinator._keep_days(list(cold_days(8, first).values()), now)
    return entry, client, (meter_a, meter_b), now, first


def shown_and_left_out(result: dict[str, Any]) -> tuple[list[float], int]:
    signature = result["signature"]
    return [day["start"] for day in signature["days"]], signature["left_out"]


async def test_another_meter_leaves_the_older_days_out_and_the_first_brings_them_back(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]
) -> None:
    """D9's table through the coordinator and the page's answer: the kept days stay as they were
    stamped; the signature shows those of the meter in force and counts the others as left out.
    Another meter picked: the old days are left out; back to the first: they show again; the
    same meter renamed: nothing changes."""
    from homeassistant.helpers import entity_registry as er

    entry, client, (meter_a, meter_b), now, first = await metered_house(hass, hass_ws_client)
    key_a = entry.runtime_data.gas_key
    assert key_a != ""
    a_days = [(first + k) * DAY for k in range(8)]
    result = (await client.ask("days"))["result"]
    assert result["gas_source"] == "meter"
    assert shown_and_left_out(result) == (a_days, 0)

    # Another meter is picked.
    coordinator = await restart(hass, entry, meter=meter_b)
    key_b = coordinator.gas_key
    assert key_b not in ("", key_a)
    result = (await client.ask("days"))["result"]
    assert result["gas_source"] == "meter"
    assert shown_and_left_out(result) == ([], 8)
    kept = [day for day in result["days"] if day["start"] in a_days]
    assert [day["gas_key"] for day in kept] == [key_a] * 8  # the old days keep their key
    # Days summarised with meter B come in under B's key.
    b_days = cold_days(3, first + 20)
    coordinator._keep_days(list(b_days.values()), now)
    result = (await client.ask("days"))["result"]
    assert shown_and_left_out(result) == (sorted(b_days), 8)

    # Back to meter A: its days show again, those of B are now the ones left out.
    coordinator = await restart(hass, entry, meter=meter_a)
    assert coordinator.gas_key == key_a
    result = (await client.ask("days"))["result"]
    assert shown_and_left_out(result) == (a_days, 3)
    keys = {day["start"]: day["gas_key"] for day in result["days"]}
    assert {keys[start] for start in a_days} == {key_a}
    assert {keys[start] for start in b_days} == {key_b}

    # The same meter renamed: its registry source stays, so the key and the days do.
    renamed = "sensor.renamed_gas_meter"
    er.async_get(hass).async_update_entity(meter_a, new_entity_id=renamed)
    coordinator = await restart(hass, entry, meter=renamed)
    assert coordinator.gas_key == key_a
    assert shown_and_left_out((await client.ask("days"))["result"]) == (a_days, 3)


async def test_gas_use_off_shows_no_day_and_changes_no_key_and_on_again_shows_them(
    hass: HomeAssistant, hass_ws_client: Any, hass_storage: dict[str, Any]
) -> None:
    entry, client, _meters, _now, first = await metered_house(hass, hass_ws_client)
    key_a = entry.runtime_data.gas_key
    a_days = [(first + k) * DAY for k in range(8)]

    coordinator = await restart(hass, entry, gas_use=False)
    assert coordinator.gas_key == ""
    result = (await client.ask("days"))["result"]
    assert result["gas_source"] == "off"
    shown, left_out = shown_and_left_out(result)
    assert shown == []
    assert left_out == 8  # each would have been shown but for the source
    kept = [day for day in result["days"] if day["start"] in a_days]
    assert [day["gas_key"] for day in kept] == [key_a] * 8  # the days' keys are not touched
    assert {day.gas_key for day in coordinator.daily.values() if day.start in a_days} == {key_a}

    coordinator = await restart(hass, entry, gas_use=True)
    assert coordinator.gas_key == key_a  # the same source: the same key
    result = (await client.ask("days"))["result"]
    assert result["gas_source"] == "meter"
    assert shown_and_left_out(result) == (a_days, 0)


async def test_the_days_of_a_source_that_comes_back_count_again(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """Gas use off and on again with the same source: the key in force is the same, so the older
    days are shown again as soon as the key is."""
    _boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    coordinator = entry.runtime_data
    coordinator.daily = cold_days(8, 0, "a")
    for key, shown in (("a", 8), ("", 0), ("b", 0), ("a", 8)):
        coordinator.gas_key = key
        signature = (await client.ask("days"))["result"]["signature"]
        assert len(signature["days"]) == shown, key


async def test_the_weeks_keep_their_band_from_every_day_whatever_the_source(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """D10: the Use tab's weeks mix every source, as before — a second signature with no key
    works out their band — so a second source changes nothing there."""
    _boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    coordinator = entry.runtime_data

    def fourteen(keys: tuple[str, str]) -> dict[float, DaySummary]:
        return {
            k * DAY: replace(
                DaySummary.empty(k * DAY, (k + 1) * DAY),
                observed_s=DAY,
                outdoor_mean=-6.0 + k,
                gas=12.0 - 0.8 * (-6.0 + k) + (0.5 if k % 2 else -0.5),
                degree_days=15.0 - (-6.0 + k),
                gas_key=keys[0] if k < 7 else keys[1],
            )
            for k in range(14)
        }

    coordinator.gas_key = "a"
    coordinator.daily = fourteen(("a", "a"))
    one_source = (await client.ask("days"))["result"]
    coordinator.daily = fourteen(("a", "b"))
    two_sources = (await client.ask("days"))["result"]
    assert len(one_source["signature"]["days"]) == 14
    assert len(two_sources["signature"]["days"]) == 7  # the signature shows one source only
    assert two_sources["signature"]["left_out"] == 7
    assert len(two_sources["weeks"]) == 2
    assert two_sources["weeks"] == one_source["weeks"]
    for week in two_sources["weeks"]:
        assert week["low"] < week["per_degree_day"] < week["high"]


async def test_asking_for_the_days_writes_nothing_to_the_boiler(
    rig: Rig, hass_ws_client: Any
) -> None:
    """Control's level: the days, with sources mixed and a key in force or none, are read only —
    the setpoint control writes is the curve's, as on any day, and the days command adds nothing
    to what was written."""
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    coordinator = rig.entry.runtime_data
    await rig.switch(True)
    await rig.advance(30)
    written = list(rig.gateway.calls)
    assert ("setpoint", EXPECTED) in written
    coordinator.daily = cold_days(8, 0, "a") | cold_days(8, 20, "b") | cold_days(3, 40, "")
    for key in ("a", "b", ""):
        coordinator.gas_key = key
        reply = await client.ask("days")
        assert reply["success"] is True
        assert set(reply["result"]) == DAYS_KEYS
    assert rig.gateway.calls == written


async def test_the_curve_as_control_decides_it(rig: Rig, hass_ws_client: Any) -> None:
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    loop = rig.entry.runtime_data.config.control.loop.control

    view = (await client.ask("installation"))["result"]
    curve = view["curve"]
    assert curve is not None
    # I14.11: the slope and shift from the 20 °C reference, and the water at −15 °C they give.
    assert (curve["slope"], curve["shift"]) == (1.0, 0.0)
    assert (curve["room"], curve["design_outdoor"], curve["design_flow"]) == (20, -15, 55)
    assert (curve["hard_min"], curve["hard_max"]) == (loop.limits.hard_min, loop.limits.hard_max)
    assert "room_auto" not in curve
    assert "exponent" not in curve
    assert curve["advanced"] is (rig.entry.options.get("level") == "advanced")
    # I22 (the owner's decision of 2026-12-08): the comfort correction is not offered, and the
    # page is told nothing of it.
    assert not {"comfort_correction", "correction_max_k", "comfort_correction_offered"} & set(curve)

    reply = await client.ask("curve", outdoor_from=-20, outdoor_to=20, step=1)
    assert reply["success"] is True
    points = reply["result"]["points"]
    assert len(points) == 41
    for outdoor, water in points:
        assert water == pytest.approx(
            limit_flow(
                loop.curve.flow(outdoor), loop.limits, loop.circuit_max, loop.boiler_max
            ).value
        )
    assert reply["result"]["problems"] == []


async def test_the_rooms_do_not_bend_the_curve(rig: Rig, hass_ws_client: Any) -> None:
    """I14.11: the curve is straight (``CURVE_BEND``), whatever the rooms — one circuit, the
    living room listed with convectors and the bedroom a radiator: before, the rooms chose the
    exponent (I12.17)."""
    from custom_components.vtherm_smart_boiler.core.curve import CURVE_BEND

    rig.zones.add("bedroom", hvac_action="idle")
    living = rig.zones.entities["living"]
    entry_options = options(rig.zones) | {"circuits": [STRAIGHT_CIRCUIT | {"convectors": [living]}]}
    await set_up(rig, add_entry(rig, entry_options))
    coordinator = rig.entry.runtime_data
    assert coordinator.config.control.loop.control.curve.exponent == CURVE_BEND
    assert coordinator.control_now().loop.control.curve.exponent == CURVE_BEND
    client = await connect(rig.hass, hass_ws_client)
    view = (await client.ask("installation"))["result"]
    assert view["curve"]["slope"] == 1.0
    # I14.16: the helper VT's central boiler switches, for the page's heat-demand lane.
    assert view["heat_demand"] == rig.zones.helper


async def test_a_lowest_water_not_entered_is_sent_as_none(rig: Rig, hass_ws_client: Any) -> None:
    """The owner's decision of 2026-11-30: a standard boiler without its manual's lowest water —
    control waits — sends none, so the page shows "—" and asks for the value, never the 20 °C
    that only stands in; one entered is sent as it is."""
    entry_options = options(rig.zones)
    entry_options["boiler"] = {**entry_options["boiler"], "technology": "standard"}
    await set_up(rig, add_current_entry(rig, entry_options))  # as stored now: no migration
    assert rig.entry is not None
    assert rig.entry.runtime_data.config.control.lowest_water_stand_in
    client = await connect(rig.hass, hass_ws_client)
    view = (await client.ask("installation"))["result"]
    assert view["curve"]["hard_min"] is None
    entered = {"hard_min": 60.0, "hard_min_for": "standard"}
    assert rig.hass.config_entries.async_update_entry(
        rig.entry, options={**entry_options, "control": {**entry_options["control"], **entered}}
    )
    await rig.hass.async_block_till_done()
    view = (await client.ask("installation"))["result"]
    assert view["curve"]["hard_min"] == 60.0


async def test_the_view_names_each_room_as_the_plugin_does(rig: Rig, hass_ws_client: Any) -> None:
    """I14.8: the rooms' names for the Rooms tile — a thermostat a parent drives by the parent's
    name, so two thermostats of one room name it once; the parent itself is no room."""
    rig.zones.stand_in.entry_infos |= {"used_by_controls_central_boiler": True}
    living = rig.zones.entities["living"]
    bedroom = rig.zones.add("bedroom", hvac_action="idle")
    kitchen = rig.zones.add("kitchen")
    rig.zones.configure(
        "kitchen",
        used_by_controls_central_boiler=False,
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[living],
    )
    await set_up(rig, add_entry(rig, options(rig.zones)))
    await rig.advance(60)
    client = await connect(rig.hass, hass_ws_client)
    names = (await client.ask("installation"))["result"]["room_names"]
    assert (names[living], names[bedroom]) == ("fake kitchen", "fake bedroom")
    assert kitchen not in names


async def test_a_draft_is_checked_as_the_settings_check_it(rig: Rig, hass_ws_client: Any) -> None:
    """A preview: draft values give their points and the settings' own problems, by their
    translation keys; nothing is saved."""
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    options = dict(rig.entry.options)

    # 20 + 0.2 · 35 − 5 = 22 °C at −15 °C: the lowest water above the whole curve.
    reply = await client.ask("curve", slope=0.2, shift=-5, step=5)
    assert reply["result"]["problems"] == ["hard_min_not_below_design_flow"]
    draft = curve_of(1.2, 2.0)
    reply = await client.ask("curve", slope=1.2, shift=2, step=5)
    points = dict(reply["result"]["points"])
    limits = rig.entry.runtime_data.config.control.loop.control.limits
    assert points[-10] == pytest.approx(limit_flow(draft.flow(-10), limits).value)
    assert reply["result"]["problems"] == []
    assert dict(rig.entry.options) == options  # nothing saved


@pytest.mark.parametrize(
    "fields",
    [{"slope": 0}, {"hard_min": 60, "hard_max": 50}, {"slope": -1, "shift": 3}],
)
async def test_values_that_make_no_curve_are_named(
    rig: Rig, hass_ws_client: Any, fields: dict[str, float]
) -> None:
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    reply = await client.ask("curve", **fields)
    assert reply["success"] is True
    assert reply["result"] == {"points": [], "problems": ["invalid_curve"]}


async def test_the_lowest_water_above_a_cap_is_named(rig: Rig, hass_ws_client: Any) -> None:
    """PB-26 as the settings name it: the lowest water above a circuit's highest."""
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    coordinator = rig.entry.runtime_data
    config = coordinator.config
    loop = replace(
        config.control.loop, control=replace(config.control.loop.control, circuit_max=40.0)
    )
    coordinator.config = replace(config, control=replace(config.control, loop=loop))
    reply = await client.ask("curve", hard_min=45, step=5)
    assert "hard_min_above_max" in reply["result"]["problems"]
    assert {water for _o, water in reply["result"]["points"]} == {40.0}  # the cap wins


async def test_a_backwards_range_is_refused(rig: Rig, hass_ws_client: Any) -> None:
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    reply = await client.ask("curve", outdoor_from=10, outdoor_to=-10)
    assert reply["success"] is False
    assert reply["error"]["code"] == "invalid_range"
    reply = await client.ask("curve", step=0)  # the schema's own bounds
    assert reply["success"] is False


def test_flow_limits_refuse_what_the_command_names_invalid() -> None:
    """The command's ``invalid_curve`` stands on these refusals."""
    with pytest.raises(ValueError, match="hard limits"):
        FlowLimits(hard_min=60, hard_max=50)
    with pytest.raises(ValueError, match="exponent"):
        HeatingCurve(exponent=0)


# I10.4: the curve saved from the page — an administrator only — through the plugin's own
# settings, so every check and the save are theirs.


def stored_curve(entry: Any) -> tuple[float | None, float | None]:
    curve = entry.options.get("control", {}).get("curve", {})
    return curve.get("slope"), curve.get("shift")


async def test_a_curve_saved_from_the_page_is_saved_as_the_settings_save_it(
    rig: Rig, hass_ws_client: Any
) -> None:
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    entry = rig.entry
    before = dict(entry.options)

    reply = await client.ask("curve/save", slope=1.1, shift=1.5)
    assert reply["success"] is True
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)  # the settings' one reload
    assert stored_curve(entry) == (1.1, 1.5)
    # Nothing else of the options changed but what the curve's form writes.
    changed = {k for k in set(before) | set(entry.options) if before.get(k) != entry.options.get(k)}
    assert changed <= {"control"}
    assert rig.hass.config_entries.options.async_progress() == []
    view = (await client.ask("installation"))["result"]
    assert (view["curve"]["slope"], view["curve"]["shift"]) == (1.1, 1.5)


async def test_a_curve_saved_from_the_page_keeps_every_other_stored_setting(
    rig: Rig, hass_ws_client: Any
) -> None:
    """J4 I10.10, F16: the page's save answers with what the form shows, so a stored shift and
    every other control setting stay as they were — only the asked change is saved."""
    await start(rig)
    entry = rig.entry
    control = entry.options["control"]
    rig.hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            "level": "advanced",
            "control": {**control, "curve": {"slope": 1.0, "shift": 1.5}},
        },
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    before = entry.options["control"]
    client = await connect(rig.hass, hass_ws_client)

    reply = await client.ask("curve/save", slope=1.2)
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    after = entry.options["control"]
    assert after["curve"] == {"slope": 1.2, "shift": 1.5}
    assert {key: after.get(key) for key in before if key != "curve"} == {
        key: value for key, value in before.items() if key != "curve"
    }


async def test_a_curve_the_settings_refuse_is_named_and_nothing_changes(
    rig: Rig, hass_ws_client: Any
) -> None:
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    before = dict(rig.entry.options)
    # The settings' own first refusal, by its field and translation key: here the lowest water
    # is not below the water at the hardest frost (22 °C).
    reply = await client.ask("curve/save", slope=0.2, shift=-5)
    assert reply["result"] == {
        "saved": False, "errors": {"hard_min": "hard_min_not_below_design_flow"},
    }  # fmt: skip
    reply = await client.ask("curve/save", slope=0.1)  # outside the field's own bounds
    assert reply["result"] == {"saved": False, "errors": {"slope": "out_of_range"}}
    assert dict(rig.entry.options) == before
    assert rig.hass.config_entries.options.async_progress() == []  # no settings left open


async def test_the_shift_is_saved_at_both_levels(rig: Rig, hass_ws_client: Any) -> None:
    """I14.11: the shift is the settings' at both levels — the offset, its forerunner, was the
    advanced level's only."""
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    entry = rig.entry
    for level, shift in (("simple", 2.0), ("advanced", -1.5)):
        rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "level": level})
        await rig.hass.async_block_till_done(wait_background_tasks=True)
        reply = await client.ask("curve/save", shift=shift)
        assert reply["result"]["saved"] is True
        await rig.hass.async_block_till_done(wait_background_tasks=True)
        assert stored_curve(entry) == (1.0, shift)


async def test_a_save_the_settings_would_take_the_user_through_is_not_made(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A save the settings would stop for — here a confirmation — is not made from the page:
    the answer names the step, for the user to finish in the settings."""
    from custom_components.vtherm_smart_boiler import config_flow

    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    before = dict(rig.entry.options)

    async def confirm(self: Any, user_input: Any = None) -> Any:
        return self.async_show_form(step_id="confirm_blocking")

    monkeypatch.setattr(config_flow.SmartBoilerOptionsFlow, "async_step_save", confirm)
    reply = await client.ask("curve/save", slope=1.1)
    assert reply["result"] == {
        "saved": False, "errors": {"base": "needs_settings"}, "step": "confirm_blocking",
    }  # fmt: skip
    assert dict(rig.entry.options) == before
    assert rig.hass.config_entries.options.async_progress() == []


async def test_the_pages_save_is_not_refused_by_a_settings_window_left_open(
    rig: Rig, hass_ws_client: Any
) -> None:
    """I19.7: the page's save opens its own settings window as it saves, so it is saved with no
    window open and with one open beside it; the window left open, saved after, stops — it
    would undo the page's curve — and the page's curve stays."""
    from .test_options_meanwhile import assert_refused, edited_window, save

    await start(rig)
    hass, entry = rig.hass, rig.entry
    client = await connect(hass, hass_ws_client)
    assert hass.config_entries.options.async_progress() == []
    reply = await client.ask("curve/save", slope=1.1)
    assert reply["result"] == {"saved": True, "errors": {}}
    await hass.async_block_till_done(wait_background_tasks=True)
    assert stored_curve(entry) == (1.1, 0.0)
    flow_id = await edited_window(hass, entry.entry_id)
    reply = await client.ask("curve/save", slope=1.3)
    assert reply["result"] == {"saved": True, "errors": {}}
    await hass.async_block_till_done(wait_background_tasks=True)
    page_saved = dict(entry.options)
    assert stored_curve(entry) == (1.3, 0.0)
    assert_refused(hass, await save(hass, flow_id))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert dict(entry.options) == page_saved


async def test_a_change_during_the_pages_save_is_not_saved_over(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """I19.7: a change stored while the page's own save runs — a rename the plugin follows, say
    — is not saved over: the page says the settings changed meanwhile, nothing of its own is
    saved, the journal names no page save, and no settings window stays open. Saved again, it
    goes through."""
    from custom_components.vtherm_smart_boiler import websocket_api

    await start(rig)
    hass, entry = rig.hass, rig.entry
    client = await connect(hass, hass_ws_client)
    meanwhile = {**entry.options, "level": "advanced"}
    form_values = websocket_api._form_values

    def values_then_a_change(schema: Any) -> dict[str, Any]:
        hass.config_entries.async_update_entry(entry, options=meanwhile)
        return form_values(schema)

    monkeypatch.setattr(websocket_api, "_form_values", values_then_a_change)
    reply = await client.ask("curve/save", slope=1.1)
    assert reply["result"] == {"saved": False, "errors": {"base": "changed_meanwhile"}}
    assert dict(entry.options) == meanwhile
    assert hass.config_entries.options.async_progress() == []
    journal = entry.runtime_data.journal
    assert journal is None or journal._page_save is None
    await hass.async_block_till_done(wait_background_tasks=True)
    monkeypatch.setattr(websocket_api, "_form_values", form_values)
    reply = await client.ask("curve/save", slope=1.1)
    assert reply["result"] == {"saved": True, "errors": {}}
    await hass.async_block_till_done(wait_background_tasks=True)
    assert stored_curve(entry) == (1.1, 0.0)
    assert entry.options["level"] == "advanced"


async def test_only_an_administrator_saves_the_curve(
    rig: Rig, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    await start(rig)
    assert await async_setup_component(rig.hass, "websocket_api", {})
    client = Client(await hass_ws_client(rig.hass, hass_read_only_access_token))
    before = dict(rig.entry.options)
    reply = await client.ask("curve/save", slope=1.1)
    assert reply["success"] is False
    assert reply["error"]["code"] == "unauthorized"
    assert dict(rig.entry.options) == before
    assert (await client.ask("installation"))["success"] is True  # reading stays open


async def _level(rig: Rig, level: str) -> None:
    entry = rig.entry
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "level": level})
    await rig.hass.async_block_till_done(wait_background_tasks=True)


async def test_the_page_offers_what_the_settings_bound(rig: Rig, hass_ws_client: Any) -> None:
    """I14.12: the view names what the page may change, each with the settings' own bounds,
    step and unit — the slope and shift at both levels, the ramp and the decision interval at
    the advanced one — and the pace control keeps; VT's two thresholds as picked, none here.
    I14.13: with the value the form shows; the shift a difference, in °C, never K."""
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    await _level(rig, "simple")
    view = (await client.ask("installation"))["result"]
    curve = view["curve"]
    slope = rig.entry.options["control"]["curve"]["slope"]
    assert curve["page"] == {
        "slope": {"min": 0.2, "max": 4.0, "step": 0.05, "unit": None, "value": slope},
        "shift": {"min": -15.0, "max": 15.0, "step": 0.5, "unit": "°C", "value": 0.0},
    }
    assert (curve["ramp_k_per_min"], curve["decision_interval_min"]) == (1.0, 5.0)
    assert view["vt_thresholds"] == {"devices": None, "power": None}
    await _level(rig, "advanced")
    page = (await client.ask("installation"))["result"]["curve"]["page"]
    assert page["ramp_k_per_min"] == {
        "min": 0.1,
        "max": 10.0,
        "step": 0.1,
        "unit": "°C/min",
        "value": 1.0,
    }
    assert page["decision_interval_min"] == {
        "min": 1.0,
        "max": 30.0,
        "step": 1,
        "unit": "min",
        "value": 5.0,
    }


async def test_the_pace_is_saved_from_the_page_at_the_advanced_level(
    rig: Rig, hass_ws_client: Any
) -> None:
    """I14.12: the ramp and the decision interval saved from the page through the settings, and
    control runs them; journaled as control's. Outside the form's bounds, refused; at the simple
    level, not offered — nothing changes either way."""
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    await _level(rig, "advanced")
    reply = await client.ask("curve/save", ramp_k_per_min=0.5, decision_interval_min=10)
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    control = rig.entry.options["control"]
    assert (control["ramp_k_per_min"], control["decision_interval_min"]) == (0.5, 10)
    loop = rig.entry.runtime_data.config.control.loop.control
    assert (loop.ramp_k_per_min, loop.decision_interval_s) == (0.5, 600.0)
    entries = (await client.ask("journal"))["result"]["entries"]
    saved = [e for e in entries if e["kind"] == "settings"]
    assert (saved[-1]["subject"], saved[-1]["reasons"]) == ("page", ["control"])

    reply = await client.ask("curve/save", ramp_k_per_min=20)
    assert reply["result"] == {"saved": False, "errors": {"ramp_k_per_min": "out_of_range"}}
    assert rig.entry.options["control"]["ramp_k_per_min"] == 0.5
    await _level(rig, "simple")
    before = dict(rig.entry.options)
    reply = await client.ask("curve/save", ramp_k_per_min=0.8)
    assert reply["error"]["code"] == "not_available"
    assert dict(rig.entry.options) == before
    assert rig.hass.config_entries.options.async_progress() == []


@pytest.mark.parametrize("key", ["slope", "shift", "ramp_k_per_min", "decision_interval_min"])
@pytest.mark.parametrize("value", ["nan", "NaN", "inf", "-inf", "Infinity"])
async def test_a_value_that_is_not_a_number_is_refused_by_its_field(
    rig: Rig, hass_ws_client: Any, key: str, value: str
) -> None:
    """I19.10: the page sends "nan" or an infinite value for the slope, the shift, the ramp or
    the decision interval: refused by that field as outside what the settings accept — never
    "finish in the settings", where nothing would be left to finish. Nothing is saved and no
    settings are left open."""
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    await _level(rig, "advanced")  # the ramp and the interval are the advanced level's
    before = dict(rig.entry.options)
    reply = await client.ask("curve/save", **{key: value})
    assert reply["success"] is True
    assert reply["result"] == {"saved": False, "errors": {key: "out_of_range"}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert dict(rig.entry.options) == before
    assert rig.hass.config_entries.options.async_progress() == []


async def test_a_curve_without_a_slope_shows_its_default(rig: Rig, hass_ws_client: Any) -> None:
    """I14.12 (the owner's decision of 2026-11-30): the curve has a default. A section without a
    slope (a hand edit — a save stores one) shows and runs on the default its rooms give,
    radiators here: 1.2; control does not wait for it. Saved from the page, the slope is the
    page's — and the default is stored with it."""
    await start(rig)
    entry = rig.entry
    control = {k: v for k, v in entry.options["control"].items() if k != "curve"}
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "control": control})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    client = await connect(rig.hass, hass_ws_client)
    curve = (await client.ask("installation"))["result"]["curve"]
    assert (curve["slope"], curve["shift"]) == (1.2, 0.0)
    assert not [b for b in entry.runtime_data.control.blockers_for_on(0.0) if "curve" in b]

    reply = await client.ask("curve/save", shift=1.0)
    assert reply["result"] == {"saved": True, "errors": {}}
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert stored_curve(entry) == (1.2, 1.0)


async def test_the_view_names_vts_thresholds_as_picked(rig: Rig, hass_ws_client: Any) -> None:
    """I14.12 (N30): the entities the settings name for VT's two thresholds, for the page's
    tile, which reads their states itself. I16.3: one picked but not there, the other not
    picked — neither is known, so no room is judged."""
    await start(rig)
    entry = rig.entry
    picked = {"vt_device_threshold_entity": "number.vt_devices"}
    control = {**entry.options["control"], **picked}
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "control": control})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    client = await connect(rig.hass, hass_ws_client)
    view = (await client.ask("installation"))["result"]
    assert view["vt_thresholds"] == {"devices": "number.vt_devices", "power": None}
    found = view["zones_call"]
    assert (found["devices"], found["power_w"]) == (None, None)
    assert [zone["answer"] for zone in found["zones"]] == ["unknown"]


async def test_the_rooms_that_cannot_call_the_boiler_alone_and_their_wait(rig: Rig) -> None:
    """I16.3 (the owner's decision 7 of 2026-12-01): each room against VT's thresholds as the
    plugin reads them from the entities picked — a 300 W floor loop never reaches 800 W alone, a
    1500 W room does from 54 % of its demand (``>=``), a room of two spread switches against a
    device threshold of 2 only above 50 % (strictly) — and how long the floor loop waited at full
    demand while VT's helper was off: an hour of its two at full demand. A parent over another
    thermostat is left out; a child is named by its parent and itself."""
    zones = rig.zones
    zones.configure(
        "living",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.living_heater"],
        device_power=1500.0,
    )
    zones.add("floor", hvac_action="heating", on_percent=1.0)
    zones.configure(
        "floor",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.floor_pump"],
        device_power=0.3,
        power_unit="kw",
    )
    zones.add("bath")
    zones.configure(
        "bath",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.bath_a", "switch.bath_b"],
        device_power=0,
    )
    zones.add("hall")
    zones.thermostats["hall"].name = "Hall"
    zones.configure(
        "hall",
        thermostat_type="thermostat_over_climate",
        underlying_entity_ids=[zones.entities["floor"]],
        device_power=5000.0,
    )
    rig.hass.states.async_set("number.vt_devices", "2")
    rig.hass.states.async_set("number.vt_power", "800", {"unit_of_measurement": "W"})
    zones.set_helper("off")
    await start(
        rig,
        vt_device_threshold_entity="number.vt_devices",
        vt_power_threshold_entity="number.vt_power",
    )
    await rig.advance(3600, step=300)
    zones.set_helper("on")
    await rig.advance(3600, step=300)
    # The view as the installation command answers it (two hours on, a sign-in has lapsed).
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    found = installation_view(rig.hass, coordinator)["zones_call"]
    assert (found["devices"], found["power_w"]) == (2, 800.0)
    by_room = {zone["entity_id"]: zone for zone in found["zones"]}
    assert set(by_room) == {zones.entities[room] for room in ("living", "floor", "bath")}
    bath = by_room[zones.entities["bath"]]
    assert (bath["answer"], bath["from_percent"], bath["decided_by"]) == ("above", 50, "devices")
    floor = by_room[zones.entities["floor"]]
    assert (floor["name"], floor["answer"], floor["from_percent"]) == (
        "Hall (fake floor)",
        "never",
        None,
    )
    assert (floor["decided_by"], floor["partial"]) == (None, False)
    assert floor["day"]["full_s"] == pytest.approx(7200, abs=600)
    assert floor["day"]["waiting_s"] == pytest.approx(3600, abs=600)
    assert floor["week"] == floor["day"]
    living = by_room[zones.entities["living"]]
    assert (living["answer"], living["from_percent"], living["decided_by"]) == (
        "from",
        54,
        "power",
    )
    assert living["day"]["full_s"] == 0.0  # at 60 % all along
    assert found["activation_delay_s"] == 0.0  # VT's default: nothing left out
    # VT's activation delay, as VT's settings give it now, is left out of each wait (the owner,
    # 2026-12-05): the floor loop's one wait loses its first ten minutes, its time at full demand
    # none.
    rig.zones.stand_in.entry_infos["central_boiler_activation_delay_sec"] = 600
    delayed = installation_view(rig.hass, coordinator)["zones_call"]
    assert delayed["activation_delay_s"] == 600.0
    (floor_delayed,) = (z for z in delayed["zones"] if z["entity_id"] == zones.entities["floor"])
    assert floor_delayed["day"]["waiting_s"] == pytest.approx(floor["day"]["waiting_s"] - 600)
    assert floor_delayed["day"]["full_s"] == floor["day"]["full_s"]
    rig.hass.states.async_set("number.vt_devices", "1")  # changed on the page: read anew
    found = installation_view(rig.hass, coordinator)["zones_call"]
    assert {zone["answer"] for zone in found["zones"]} == {"yes"}


@pytest.mark.parametrize(
    ("vt_version", "power_w", "from_percent"),
    [
        ("13.0.0", 1500.0, 100),  # VT 13 keeps the fraction: 1.5 kW, a 1500 W room calls at full
        ("12.1.1", 1000.0, 67),  # VT 12 truncates it to 1 kW: the room calls from two thirds
        (None, 1500.0, 100),  # VT's version not known: read as VT 13
    ],
)
async def test_the_rooms_are_judged_against_the_power_threshold_as_the_running_vt_reads_it(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    vt_version: str | None,
    power_w: float,
    from_percent: int,
) -> None:
    """VT 13's decimal kW threshold (its #2376): 1.5 kW is 1500 W for the advice, not 1000 W as
    up to VT 12.1.1 reads it — the number the view and the "a room cannot call" advice get."""
    from custom_components.vtherm_smart_boiler import vtherm_link

    monkeypatch.setattr(vtherm_link, "vt_version", lambda hass: vt_version)
    rig.zones.configure(
        "living",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.living_heater"],
        device_power=1500.0,
    )
    rig.hass.states.async_set("number.vt_devices", "5")
    rig.hass.states.async_set("number.vt_power", "1.5", {"unit_of_measurement": "kW"})
    rig.zones.set_helper("off")
    await start(
        rig,
        vt_device_threshold_entity="number.vt_devices",
        vt_power_threshold_entity="number.vt_power",
    )
    await rig.advance(600, step=300)
    assert rig.entry is not None
    found = installation_view(rig.hass, rig.entry.runtime_data)["zones_call"]
    assert (found["devices"], found["power_w"]) == (5, power_w)
    (living,) = [z for z in found["zones"] if z["entity_id"] == rig.zones.entities["living"]]
    assert (living["answer"], living["from_percent"], living["decided_by"]) == (
        "from",
        from_percent,
        "power",
    )


async def test_no_curve_to_save_without_control(hass: HomeAssistant, hass_ws_client: Any) -> None:
    await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    reply = await client.ask("curve/save", slope=1.1)
    assert reply["success"] is False
    assert reply["error"]["code"] == "not_available"
    assert hass.config_entries.options.async_progress() == []


async def test_the_burns_are_the_monitors_own(hass: HomeAssistant, hass_ws_client: Any) -> None:
    """I10.5: the page draws the burns of the monitor's last analysis, as it classified them."""
    from types import SimpleNamespace

    from custom_components.vtherm_smart_boiler.core.cycles import Burn, BurnKind, ClassifiedBurn

    _boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    coordinator = entry.runtime_data
    coordinator.analysis = None
    assert (await client.ask("burns"))["result"] == {"at": None, "burns": []}
    coordinator.analysis = SimpleNamespace(
        at=5000.0,
        day=SimpleNamespace(
            burns=[
                ClassifiedBurn(Burn(1000.0, 1600.0, True, True), BurnKind.CH, 1.0),
                ClassifiedBurn(Burn(2000.0, 2300.0, True, False), BurnKind.DHW, 0.9),
            ]
        ),
    )
    assert (await client.ask("burns"))["result"] == {
        "at": 5000.0,
        "burns": [
            {"start": 1000.0, "end": 1600.0, "kind": "ch", "start_seen": True, "end_seen": True},
            {"start": 2000.0, "end": 2300.0, "kind": "dhw", "start_seen": True, "end_seen": False},
        ],
    }


async def heating_only(hass: HomeAssistant):
    """A monitored boiler without hot water — every burn heats — and with its return."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.RETURN))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0, Signal.RETURN: 25.0})
    options = {**entry_for(boiler).options, "boiler": {"dhw": "none"}}
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    await setup(hass, entry)
    return entry


def burning(
    coordinator: Any, burns: list[tuple[float, float]], since: float, condensing_from: float
) -> None:
    """The flame of ``burns`` (start, end), off from ``since`` between them, put into the
    coordinator's history; the return at 60 °C, then at 45 °C from ``condensing_from``."""
    from custom_components.vtherm_smart_boiler.core.series import Series

    flame: Series[bool] = Series([(since, False)])
    for on, off in sorted(burns):
        flame.append(on, True)
        flame.append(off, False)
    history = coordinator.history
    history.signals[Signal.FLAME] = flame
    history.signals[Signal.RETURN] = Series([(since, 60.0), (condensing_from, 45.0)])


def sensor_value(hass: HomeAssistant, entry: Any, key: str) -> float | None:
    state = hass.states.get(entity_id(hass, entry, "sensor", key))
    assert state is not None, key
    return None if state.state == "unknown" else float(state.state)


async def test_the_burns_of_the_last_24_h_are_the_analysis_own(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """I18.1: the window of the last 24 h holds the analysis's burns — the one across its start
    found whole, as a day's summary finds it — and the Burner tab's tiles for it are the
    sensors' own, computed by their own functions."""
    from custom_components.vtherm_smart_boiler.sensor import BURNER_METRICS, burner_metrics

    from .harness import analyse_now

    entry = await heating_only(hass)
    coordinator = entry.runtime_data
    client = await connect(hass, hass_ws_client)
    now = datetime.now(UTC).timestamp()  # the analysis reads the clock a moment later
    minute = 60.0
    burns = [(now - DAY - 10 * minute, now - DAY + 20 * minute)]  # across the window's start
    burns += [
        (now - 20 * 3600.0 + k * 7200.0, now - 20 * 3600.0 + k * 7200.0 + (k + 4) * minute)
        for k in range(9)
    ]
    # The return condenses from halfway through the window's part of the first burn: the part
    # before the window, at 60 °C, must not count in the window's condensing share.
    burning(coordinator, burns, now - 2 * DAY, condensing_from=now - DAY + 10 * minute)
    await analyse_now(coordinator)
    analysed = coordinator.analysis
    default = (await client.ask("burns"))["result"]
    assert default["at"] == analysed.at
    assert set(default) == {"at", "burns"}  # without a window: the answer as before

    result = (await client.ask("burns", start=analysed.at - DAY, end=analysed.at))["result"]
    assert (result["start"], result["end"]) == (analysed.at - DAY, analysed.at)
    assert result["at"] >= analysed.at
    first, *rest = result["burns"]
    assert rest == default["burns"][1:]
    # The analysis cuts the burn across its start; the window finds it whole, its start seen.
    assert default["burns"][0]["start"] == analysed.at - DAY
    assert default["burns"][0]["start_seen"] is False
    assert (first["start"], first["end"], first["start_seen"]) == (*burns[0], True)
    assert result["heating"]["starts"] == 9
    assert result["heating"]["complete_burns"] == 9
    assert result["heating"]["short_burns"] == 6  # 4 to 9 minutes: under the 10 of the default
    assert result["metrics"] == burner_metrics(analysed.day)
    for key in BURNER_METRICS:
        assert result["metrics"][key]["value"] == sensor_value(hass, entry, key), key
    starts = result["metrics"]["starts_per_hour"]
    assert starts["unit"] == "/h"
    assert starts["attributes"] == {"starts": 9, "unknown_kind_starts": 0}
    assert result["metrics"]["median_burn"]["value"] == 8.0
    assert result["metrics"]["short_burn_share"]["attributes"] == {"under_3_min": 0.0}
    # 82 of the window's 92 minutes of burning below the condensing line.
    assert result["metrics"]["condensing_share"]["value"] == pytest.approx(89.1, abs=0.1)


async def test_a_whole_days_burns_count_as_its_day_summary(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """I18.1: the window of a complete local day counts its heating burns as the analysis's
    summary of that day — a burn across midnight whole, in the day it started."""
    from custom_components.vtherm_smart_boiler.const import HISTORY_DAYS
    from custom_components.vtherm_smart_boiler.coordinator import local_days

    from .harness import analyse_now

    entry = await heating_only(hass)
    coordinator = entry.runtime_data
    client = await connect(hass, hass_ws_client)
    now = datetime.now(UTC).timestamp()
    first, last = local_days(now - HISTORY_DAYS * DAY, now)[-2]  # the day before yesterday
    minute = 60.0
    burns = [
        (first - 10 * minute, first + 20 * minute),  # the day before's, its time partly here
        (first + 3600.0, first + 3600.0 + 2 * minute),
        (first + 7200.0, first + 7200.0 + 7 * minute),
        (first + 10 * 3600.0, first + 10 * 3600.0 + 25 * minute),
        (last - 5 * minute, last + 15 * minute),  # this day's, its time partly the next
    ]
    burning(coordinator, burns, first - DAY, condensing_from=first)
    await analyse_now(coordinator)
    [day] = [day for day in coordinator.analysis.new_days if day.start == first]

    result = (await client.ask("burns", start=first, end=last))["result"]
    heating = result["heating"]
    assert (
        heating["starts"],
        heating["complete_burns"],
        heating["short_burns"],
        heating["very_short_burns"],
    ) == (day.starts, day.complete_burns, day.short_burns, day.very_short_burns)
    assert heating["burn_s"] == pytest.approx(day.burn_s)
    assert (day.starts, day.complete_burns, day.short_burns, day.very_short_burns) == (4, 4, 2, 1)
    assert [(burn["start"], burn["end"]) for burn in result["burns"]] == burns


async def test_a_window_the_history_cannot_hold_is_refused(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """I18.1: a window that ends before it starts, one longer than the history, one wholly
    outside it, are refused each with its own code; one only partly inside is cut to the
    history — never before its first day, never past now. Both ends or neither."""
    from custom_components.vtherm_smart_boiler.const import HISTORY_DAYS
    from custom_components.vtherm_smart_boiler.websocket_api import (
        WINDOW_OUTSIDE,
        WINDOW_REVERSED,
        WINDOW_TOO_LONG,
    )

    await heating_only(hass)
    client = await connect(hass, hass_ws_client)
    now = datetime.now(UTC).timestamp()
    history = HISTORY_DAYS * DAY
    for first, last, code in (
        (now - DAY, now - 2 * DAY, WINDOW_REVERSED),
        (now - DAY, now - DAY, WINDOW_REVERSED),
        (now - history - 3600.0, now, WINDOW_TOO_LONG),
        (now - history - 2 * DAY, now - history - DAY, WINDOW_OUTSIDE),
        (now + 3600.0, now + 2 * 3600.0, WINDOW_OUTSIDE),
        ("nan", now, WINDOW_OUTSIDE),
    ):
        reply = await client.ask("burns", start=first, end=last)
        assert reply["success"] is False, (first, last)
        assert reply["error"]["code"] == code, (first, last)
    reply = await client.ask("burns", start=now - DAY)
    assert reply["error"]["code"] == "invalid_format"
    # Partly inside: cut to the history's first moment and to now.
    result = (await client.ask("burns", start=now - history - 3600.0, end=now - DAY))["result"]
    assert result["start"] == pytest.approx(result["at"] - history)
    assert result["end"] == now - DAY
    result = (await client.ask("burns", start=now - DAY, end=now + DAY))["result"]
    assert (result["start"], result["end"]) == (now - DAY, result["at"])
    # The whole history at once: as long as it may be.
    result = (await client.ask("burns", start=now - history, end=now))["result"]
    assert result["burns"] == []
    assert result["heating"]["starts"] == 0
    assert result["metrics"]["median_burn"]["value"] is None


async def hot_water_entry(hass: HomeAssistant, dhw: str, **signals: str):
    """A monitored boiler with hot water of the kind ``dhw``, its ``signals`` mapped too."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0, Signal.DHW_ACTIVE: False})
    entry = entry_for(boiler)
    options = {
        **entry.options,
        "boiler": {"dhw": dhw},
        "signals": {**entry.options["signals"], **signals},
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    await setup(hass, entry)
    return entry


async def test_the_hot_water_charges_as_the_history_shows_them(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """I14.20: the boiler's charges from its own "hot water active" and the tank's temperature —
    the last one ended, the one running, today's, and for a tank the start difference they show;
    the user's hot-water controls named in the installation."""
    from custom_components.vtherm_smart_boiler.core.series import Series

    now = datetime.now(UTC).timestamp()  # the command reads the clock a moment later
    entry = await hot_water_entry(
        hass,
        "storage",
        dhw_temperature="sensor.tank",
        dhw_setpoint="sensor.tank_setpoint",
        dhw_enable_control="switch.dhw_enable",
    )
    client = await connect(hass, hass_ws_client)
    view = (await client.ask("installation"))["result"]
    assert view["hot_water_controls"] == {"dhw_enable_control": "switch.dhw_enable"}
    assert view["boiler"]["dhw_priority"] is True
    history = entry.runtime_data.history
    hour = 3600.0
    active: list[tuple[float, bool | None]] = []
    tank: list[tuple[float, float | None]] = []
    for k in range(4):  # a charge every 6 hours, 20 minutes long, the last one running
        start = now - (3 - k) * 6 * hour - 600.0
        active += [(start - 60.0, False), (start, True)]
        tank += [(start - 120.0, 50.0 - k), (start + 1260.0, 55.0)]
        if k < 3:
            active.append((start + 1200.0, False))
    history.signals[Signal.DHW_ACTIVE] = Series(active)
    history.signals[Signal.DHW_TEMPERATURE] = Series(tank)
    history.signals[Signal.DHW_SETPOINT] = Series([(now - 2 * DAY, 55.0)])

    result = (await client.ask("hot_water", since=now - 7 * hour))["result"]
    assert result["mapped"] is True
    last = result["last"]
    assert (last["start"], last["end"], last["seconds"]) == (
        now - 6 * hour - 600.0,
        now - 6 * hour + 600.0,
        1200.0,
    )
    assert (last["temperature_start"], last["temperature_end"]) == (48.0, 55.0)
    assert result["ongoing"]["start"] == now - 600.0
    assert result["ongoing"]["end"] is None
    assert result["count"] == 2
    assert result["seconds"] == pytest.approx(1800.0, abs=30.0)
    assert result["start_difference"] == {"kelvin": 6.5, "charges": 4}
    assert result["min_charges"] == 3
    # Without ``since``: from Home Assistant's own midnight.
    assert (await client.ask("hot_water"))["result"]["since"] <= now


async def test_no_hot_water_charges_without_hot_water_active_or_on_a_combi(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """I14.20: nothing without "hot water active"; a combi's runs show no start difference —
    there is no tank to fall below its setpoint."""
    from custom_components.vtherm_smart_boiler.core.series import Series

    _boiler, entry = await monitoring(hass)
    client = await connect(hass, hass_ws_client)
    result = (await client.ask("hot_water"))["result"]
    assert result["mapped"] is False
    assert (result["last"], result["ongoing"], result["count"]) == (None, None, 0)
    assert result["start_difference"] is None
    await hass.config_entries.async_unload(entry.entry_id)

    entry = await hot_water_entry(hass, "combi", dhw_setpoint="sensor.tank_setpoint")
    history = entry.runtime_data.history
    history.signals[Signal.DHW_ACTIVE] = Series(
        [(1000.0 + 3600.0 * k + d, v) for k in range(4) for d, v in ((0.0, True), (300.0, False))]
    )
    history.signals[Signal.DHW_SETPOINT] = Series([(0.0, 55.0)])
    result = (await client.ask("hot_water", since=0.0))["result"]
    assert result["mapped"] is True
    assert result["start_difference"] is None


async def test_a_number_picked_alone_for_the_hot_water_setpoint_serves_both(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """I14.20: one writable number picked for the setpoint (EMS-ESP's) is read as the setpoint
    too; a water heater alone is not — its state is its mode."""
    entry = await hot_water_entry(hass, "storage", dhw_setpoint_control="number.dhw_seltemp")
    client = await connect(hass, hass_ws_client)
    view = (await client.ask("installation"))["result"]
    assert view["signals"]["dhw_setpoint"] == "number.dhw_seltemp"
    assert view["hot_water_controls"] == {"dhw_setpoint_control": "number.dhw_seltemp"}
    await hass.config_entries.async_unload(entry.entry_id)
    await hot_water_entry(hass, "storage", dhw_setpoint_control="water_heater.boiler")
    view = (await client.ask("installation"))["result"]
    assert "dhw_setpoint" not in view["signals"]


async def test_a_hot_water_section_left_by_a_dev_build_is_read_by_nothing(
    hass: HomeAssistant, hass_ws_client: Any
) -> None:
    """I14.20: I14.18's options section, never released, on a dev or test instance: the entry
    runs, and the plugin has no number entity any more."""
    from homeassistant.config_entries import ConfigEntryState
    from homeassistant.helpers import entity_registry as er

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    left = {"hot_water_setpoint": True, "hot_water_entity": "number.x", "hot_water_gateway": "gw"}
    entry = entry_for(boiler, hot_water=left)
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    registry = er.async_get(hass)
    own = er.async_entries_for_config_entry(registry, entry.entry_id)
    assert [e for e in own if e.domain == "number"] == []
    client = await connect(hass, hass_ws_client)
    assert (await client.ask("installation"))["result"]["hot_water_controls"] == {}


async def test_the_pages_commands_failing_to_register_stop_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """I10.10's scope check, gap 2 (c): registering the page's commands fails; the entry starts
    all the same — the monitor and control run — only the page has nothing to read."""
    from homeassistant.config_entries import ConfigEntryState

    from custom_components.vtherm_smart_boiler import websocket_api

    def fail(_hass: HomeAssistant) -> None:
        raise RuntimeError("the commands cannot be registered")

    monkeypatch.setattr(websocket_api, "async_setup_websocket", fail)
    await start(rig)
    assert rig.entry is not None
    assert rig.entry.state is ConfigEntryState.LOADED
    await rig.switch(True)
    assert rig.gateway.calls  # control writes
