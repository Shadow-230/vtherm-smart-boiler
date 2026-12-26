"""W53 and W54 through Home Assistant: the minimum flow temperature for mild weather judged on the
days' water bands — one step, "short everywhere", "undecided" (the burns that cannot be judged),
the attributes and their units, the stored bands of every wrong shape (the counting rule 2
included), the lowest water's moment that is stored, and that nothing is written to the boiler
through any of it.

Written from the plan (``plan-w34-measured-values.md``, W53) and the contract, not from the code.
The judgement itself is the core tests' (``tests/core/test_lowest_water.py``); here the days'
bands are put into the coordinator's kept days and the sensor and the issue are read.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.daily import DaySummary
from custom_components.vtherm_smart_boiler.core.parameters import ParameterKey, Source
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.water_bands import WaterBand, WaterBands

from .harness import FakeBoiler, analyse_now
from .test_building import house_days, measured_value
from .test_control import (
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
    short_burns,
    start,
)
from .test_setup import entity_id, entry_for, setup
from .test_waters_past import stop_and_start

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DAY = 86400.0
HOUR = 3600.0
NOW = datetime(2026, 2, 1, tzinfo=UTC)
SUGGESTION = "lowest_water_suggestion"


def bands_of(*bands: tuple[int, ...]) -> WaterBands:
    """One list of bands ``(low, counted, short[, undecided])``, as the main curve's and as the
    device's."""
    listed = tuple(WaterBand(*band) for band in bands)
    return WaterBands(main=listed, device=listed)


def day_with(start: float, key: str, bands: WaterBands | None) -> DaySummary:
    return DaySummary(
        start, start + DAY, DAY, 10, 10, 0, HOUR, 10 * HOUR, 0.0, 0.0, None, None,
        outdoor_mean=4.0, heat_kwh=100.0, settings=key, water_bands=bands,
    )  # fmt: skip


async def device_house(
    hass: HomeAssistant, freezer: Any, **extra: Any
) -> tuple[Any, Any, FakeBoiler]:
    """A monitor-only entry, the CH setpoint signal mapped: the boiler's own curve or a device sets
    the water. Set up at ``NOW``."""
    freezer.move_to(NOW)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.CH_SETPOINT))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0, Signal.CH_SETPOINT: 30.0})
    entry = entry_for(boiler, **extra)
    await setup(hass, entry)
    return entry, entry.runtime_data, boiler


async def judge(coordinator: Any, *days: WaterBands | None) -> None:
    """The days kept — one a day, ending 12 days ago — with these bands, and an analysis."""
    key = coordinator.settings_key
    first = NOW.timestamp() - (12 + len(days)) * DAY
    coordinator.daily = {
        first + i * DAY: day_with(first + i * DAY, key, bands) for i, bands in enumerate(days)
    }
    await analyse_now(coordinator)


def state(hass: HomeAssistant, entry: Any) -> Any:
    found = hass.states.get(entity_id(hass, entry, "sensor", SUGGESTION))
    assert found is not None
    return found


def issue(hass: HomeAssistant, entry: Any) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{SUGGESTION}_{entry.entry_id}")


# --- what is judged -----------------------------------------------------------------------------


async def test_one_step_is_the_judged_bands_upper_edge_never_the_warm_bands(
    hass: HomeAssistant, freezer
) -> None:
    """25 of 30 burns short at 30–32 °C and 5 of 30 at 34–36 °C: 32 °C, not 34; the sensor's
    attributes tell the judged band, every band and the burns a band needs; the issue names the
    band; no option changed."""
    entry, coordinator, _boiler = await device_house(hass, freezer)
    before = dict(entry.options)
    await judge(coordinator, bands_of((30, 30, 25), (34, 30, 5)))
    found = state(hass, entry)
    assert float(found.state) == 32.0
    attributes = found.attributes
    assert attributes["state"] == "suggestion"
    assert (attributes["reference"], attributes["reference_to"]) == (30.0, 32.0)
    assert (attributes["counted_burns"], attributes["short_share"]) == (
        30,
        pytest.approx(83.3, abs=0.1),
    )
    assert attributes["band_burns_needed"] == 20
    assert attributes["bands"] == [
        {"from": 30.0, "to": 32.0, "counted": 30, "short": 25, "undecided": 0},
        {"from": 34.0, "to": 36.0, "counted": 30, "short": 5, "undecided": 0},
    ]
    assert attributes["undecided_burns"] == 0
    raised = issue(hass, entry)
    assert raised is not None
    assert raised.translation_placeholders is not None
    assert raised.translation_placeholders["reference"] == "30–32 °C"
    assert raised.translation_placeholders["value"] == "32 °C"
    assert dict(entry.options) == before


async def test_a_good_band_only_far_above_gives_the_same_one_step(
    hass: HomeAssistant, freezer
) -> None:
    """Good only at 44–46 °C: the suggestion is still 32 °C — the good band's temperature would be
    a floor far too high on mild days."""
    entry, coordinator, _boiler = await device_house(hass, freezer)
    await judge(coordinator, bands_of((30, 30, 25), (44, 30, 0)))
    assert float(state(hass, entry).state) == 32.0


async def test_short_at_every_band_seen_gives_no_value_and_no_issue(
    hass: HomeAssistant, freezer
) -> None:
    """A cold week on a device, short at 38–40 °C alone: ``short_everywhere`` — nothing seen says
    warmer water would help — not 40 °C. The sensor is ``unknown`` (it takes no text), the issue
    is dropped, and the state is the new one."""
    entry, coordinator, _boiler = await device_house(hass, freezer)
    await judge(coordinator, bands_of((30, 30, 25), (34, 30, 5)))
    assert issue(hass, entry) is not None
    await judge(coordinator, bands_of((38, 30, 28)))
    found = state(hass, entry)
    assert found.state == "unknown"
    assert found.attributes["state"] == "short_everywhere"
    assert found.attributes["reference"] == 38.0
    assert issue(hass, entry) is None
    await judge(coordinator, bands_of((38, 30, 28), (42, 25, 24)))  # two bands, both mostly short
    assert state(hass, entry).attributes["state"] == "short_everywhere"
    assert issue(hass, entry) is None


@pytest.mark.parametrize(
    ("bands", "expected"),
    [
        ([(30, 19, 19)], "no_data"),  # 19 burns: too few
        ([(30, 20, 20)], "short_everywhere"),  # 20: enough, all short, nothing warmer seen
        ([(30, 20, 10)], "good_enough"),  # exactly one half short: not mostly short
        ([(30, 20, 11), (34, 20, 0)], "suggestion"),  # just over half
        ([(30, 20, 11), (34, 19, 0)], "short_everywhere"),  # the warmer band has too few burns
        ([(30, 21, 5)], "good_enough"),
    ],
    ids=["nineteen", "twenty", "half", "over_half", "warmer_too_few", "twentyone"],
)
async def test_the_edges_of_the_judgement(
    hass: HomeAssistant, freezer, bands: list[tuple[int, int, int]], expected: str
) -> None:
    entry, coordinator, _boiler = await device_house(hass, freezer)
    await judge(coordinator, bands_of(*bands))
    found = state(hass, entry)
    assert found.attributes["state"] == expected
    assert (found.state != "unknown") is (expected == "suggestion")
    assert (issue(hass, entry) is not None) is (expected == "suggestion")
    if expected == "no_data":  # the fullest band's count is told
        assert found.attributes["counted_burns"] == 19


async def test_the_bands_edges_are_in_home_assistants_unit(hass: HomeAssistant, freezer) -> None:
    """°F: the suggestion, the reference and the bands' edges are temperatures, as the sensor has
    always told them; the counts are numbers."""
    entry, coordinator, _boiler = await device_house(hass, freezer)
    hass.config.units = US_CUSTOMARY_SYSTEM
    await judge(coordinator, bands_of((30, 30, 25, 3), (34, 30, 5)))
    found = state(hass, entry)
    assert float(found.state) == pytest.approx(89.6, abs=0.1)
    assert found.attributes["reference"] == pytest.approx(86.0, abs=0.1)
    assert found.attributes["reference_to"] == pytest.approx(89.6, abs=0.1)
    first = found.attributes["bands"][0]
    assert first["from"] == pytest.approx(86.0, abs=0.1)
    assert first["to"] == pytest.approx(89.6, abs=0.1)
    assert (first["counted"], first["short"], first["undecided"]) == (30, 25, 3)
    assert found.attributes["undecided_burns"] == 3  # a count, never converted
    raised = issue(hass, entry)
    assert raised is not None
    assert raised.translation_placeholders is not None
    assert raised.translation_placeholders["reference"] == "86–90 °F"


async def test_days_without_bands_say_nothing_and_the_bands_only_move_with_each_analysis(
    hass: HomeAssistant, freezer
) -> None:
    """Days kept before the bands (none), and days of other settings, add nothing to the evidence;
    the sensor's bands are recorded nowhere: they are not in the recorder's attributes."""
    from custom_components.vtherm_smart_boiler.sensor import BoilerSensor

    entry, coordinator, _boiler = await device_house(hass, freezer)
    await judge(coordinator, None, None, bands_of((30, 30, 25), (34, 30, 5)), None)
    assert float(state(hass, entry).state) == 32.0
    first = NOW.timestamp() - 40 * DAY
    coordinator.daily = {
        first + i * DAY: day_with(first + i * DAY, "another settings", bands_of((30, 30, 25)))
        for i in range(3)
    }
    await analyse_now(coordinator)
    assert state(hass, entry).attributes["state"] == "no_data"
    for name in (
        "bands",
        "reference_to",
        "band_burns_needed",
        "estimate_outdoor",
        "undecided_burns",
    ):
        assert name in BoilerSensor._unrecorded_attributes, name


# --- W54: the burns that cannot be judged ---------------------------------------------------------


@pytest.mark.parametrize(
    ("bands", "expected", "undecided"),
    [
        ([(30, 20, 10, 0)], "good_enough", 0),
        ([(30, 20, 5, 5)], "good_enough", 5),  # the most exactly a half
        ([(30, 20, 5, 6)], "undecided", 6),
        ([(30, 20, 10, 1)], "undecided", 1),  # the least exactly a half
        ([(30, 20, 0, 20)], "undecided", 20),
        ([(30, 19, 0, 19)], "no_data", 19),  # 19 burns of any kind are too few
        ([(30, 20, 11, 9)], "short_everywhere", 9),
        ([(30, 20, 11, 0), (34, 20, 10, 0)], "suggestion", 0),
        ([(30, 20, 11, 0), (34, 20, 10, 1)], "undecided", 1),  # the warmer band is not known
        ([(30, 20, 11, 0), (34, 20, 10, 1), (38, 20, 2)], "suggestion", 0),
    ],
    ids=[
        "half", "most_half", "most_over", "least_half", "all_undecided", "nineteen", "short",
        "warmer_good", "warmer_not_known", "good_further_up",
    ],
)  # fmt: skip
async def test_the_edges_with_undecided_burns(
    hass: HomeAssistant, freezer, bands: list[tuple[int, ...]], expected: str, undecided: int
) -> None:
    """The verdict as the sensor tells it: the state, no value but for a suggestion, the repair
    issue only for a suggestion, and the judged band's undecided burns — the band named, which is
    the warmer one where that is the band not known."""
    entry, coordinator, _boiler = await device_house(hass, freezer)
    await judge(coordinator, bands_of(*bands))
    found = state(hass, entry)
    assert found.attributes["state"] == expected
    assert (found.state != "unknown") is (expected == "suggestion")
    assert (issue(hass, entry) is not None) is (expected == "suggestion")
    assert found.attributes["undecided_burns"] == undecided


async def test_undecided_has_no_value_no_issue_and_drops_the_one_shown_before(
    hass: HomeAssistant, freezer
) -> None:
    """A band not known: the sensor is ``unknown`` (it takes no text) and its attributes tell the
    state, the burns counted, the least share short (a percentage) and the undecided burns; the
    repair issue a suggestion raised is gone — its figures no longer hold; no option changed."""
    entry, coordinator, _boiler = await device_house(hass, freezer)
    before = dict(entry.options)
    await judge(coordinator, bands_of((30, 30, 25), (34, 30, 5)))
    assert issue(hass, entry) is not None
    await judge(coordinator, bands_of((30, 30, 12, 6), (34, 30, 5)))
    found = state(hass, entry)
    assert found.state == "unknown"
    attributes = found.attributes
    assert attributes["state"] == "undecided"
    assert (attributes["reference"], attributes["reference_to"]) == (30.0, 32.0)
    assert attributes["counted_burns"] == 30
    assert attributes["undecided_burns"] == 6
    assert attributes["short_share"] == pytest.approx(40.0)  # the least: 12 of 30
    assert attributes["bands"][0] == {
        "from": 30.0, "to": 32.0, "counted": 30, "short": 12, "undecided": 6,
    }  # fmt: skip
    assert issue(hass, entry) is None
    assert dict(entry.options) == before


async def test_a_good_band_with_undecided_burns_still_has_no_number(
    hass: HomeAssistant, freezer
) -> None:
    """``good_enough`` stays without a value, as before; the undecided burns are told beside."""
    entry, coordinator, _boiler = await device_house(hass, freezer)
    await judge(coordinator, bands_of((30, 30, 3, 10)))
    found = state(hass, entry)
    assert found.state == "unknown"
    assert found.attributes["state"] == "good_enough"
    assert found.attributes["undecided_burns"] == 10
    assert issue(hass, entry) is None


async def test_days_of_undecided_burns_are_summed_by_the_sensor(
    hass: HomeAssistant, freezer
) -> None:
    """Three kept days of one band: the burns, the short and the undecided are summed over them."""
    entry, coordinator, _boiler = await device_house(hass, freezer)
    day = bands_of((30, 10, 2, 4))
    await judge(coordinator, day, day, day)
    found = state(hass, entry)
    assert found.attributes["state"] == "undecided"
    assert found.attributes["counted_burns"] == 30
    assert found.attributes["undecided_burns"] == 12
    assert found.attributes["bands"][0]["undecided"] == 12


async def test_days_stored_with_the_counting_rule_read_back_the_same(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """The store holds ``rule`` 2 and four numbers a band, and a restart reads the days back as
    they were — the undecided burns included; the kept day is otherwise unchanged."""
    from dataclasses import replace

    entry, coordinator, _boiler = await device_house(hass, freezer)
    key = coordinator.settings_key
    days = house_days(NOW.timestamp() - 30 * DAY, 0.25, 16.0, key, count=21)
    bands = bands_of((30, 30, 12, 6), (34, 30, 5))
    coordinator.daily = {s: replace(d, water_bands=bands) for s, d in days.items()}
    await coordinator.async_save_now()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    saved = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]["daily"]
    assert len(saved) == 21
    for stored_day in saved.values():
        assert stored_day["water_bands"] == {
            "rule": 2,
            "main": [[30, 30, 12, 6], [34, 30, 5, 0]],
            "device": [[30, 30, 12, 6], [34, 30, 5, 0]],
        }
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert all(day.water_bands == bands for day in entry.runtime_data.daily.values())
    assert len(entry.runtime_data.daily) == 21


# --- the stored bands ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "bands",
        7,
        [],
        {},
        {"rule": 2, "main": "x", "device": []},
        {"rule": 2, "main": [], "device": 5},
        {"rule": 2, "main": [[31, 5, 1, 0]], "device": []},  # an odd edge
        {"rule": 2, "main": [[8, 5, 1, 0]], "device": []},  # out of range
        {"rule": 2, "main": [[92, 5, 1, 0]], "device": []},
        {"rule": 2, "main": [[30, 5, 1, 0], [30, 6, 2, 0]], "device": []},  # twice
        {"rule": 2, "main": [[30, 5, 6, 0]], "device": []},  # short above counted
        {"rule": 2, "main": [[30, -1, 0, 0]], "device": []},
        {"rule": 2, "main": [[30, 5000, 1, 0]], "device": []},
        {"rule": 2, "main": [[30, math.inf, 1, 0]], "device": []},
        {"rule": 2, "main": [[30, 5.5, 1, 0]], "device": []},
        {"rule": 2, "main": [[30, "5", 1, 0]], "device": []},
        {"rule": 2, "main": [[30, 5]], "device": []},
        {"rule": 2, "main": [[True, 5, 1, 0]], "device": []},
        # W54: the counting rule and the undecided burns.
        {"main": [[30, 25, 10]], "device": [[32, 21, 1]]},  # as 0.3.0-rc.1 stored them
        {"main": [], "device": []},  # no rule
        {"rule": 1, "main": [], "device": []},
        {"rule": True, "main": [], "device": []},
        {"rule": "2", "main": [], "device": []},
        {"rule": 2, "main": [[30, 25, 10]], "device": []},  # the rule, three numbers
        {"rule": 2, "main": [[30, 5, 3, 3]], "device": []},  # short + undecided above counted
        {"rule": 2, "main": [[30, 5, 0, -1]], "device": []},
        {"rule": 2, "main": [[30, 5, 0, 1.5]], "device": []},
        {"rule": 2, "main": [[30, 5, 0, math.nan]], "device": []},
    ],
    ids=[
        "none", "text", "number", "list", "empty", "main_text", "device_number", "odd_edge",
        "edge_low", "edge_high", "twice", "short_above", "negative", "huge", "infinite",
        "fraction", "count_text", "two_numbers", "boolean_edge", "release_candidate", "no_rule",
        "rule_one", "rule_bool", "rule_text", "rule_three_numbers", "undecided_over",
        "undecided_negative", "undecided_fraction", "undecided_nan",
    ],
)  # fmt: skip
async def test_stored_bands_of_a_wrong_shape_are_none_and_the_day_and_the_loss_stay(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer, bad: Any
) -> None:
    """Negative: a day whose stored bands cannot be true keeps its heat and its place — the heat
    loss rests on it — and has no bands; the suggestion says nothing from it."""
    entry, coordinator, _boiler = await device_house(hass, freezer)
    key = coordinator.settings_key
    days = house_days(NOW.timestamp() - 30 * DAY, 0.25, 16.0, key, count=21)
    from dataclasses import replace

    coordinator.daily = {
        s: replace(d, water_bands=bands_of((30, 30, 25), (34, 30, 5))) for s, d in days.items()
    }
    await coordinator.async_save_now()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    saved = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]["daily"]
    assert len(saved) == 21
    for stored_day in saved.values():
        stored_day["water_bands"] = bad
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    assert len(coordinator.daily) == 21
    assert all(day.water_bands is None for day in coordinator.daily.values())
    await analyse_now(coordinator)
    assert measured_value(entry, ParameterKey.LOSS_COEFFICIENT) == pytest.approx(0.25, abs=1e-3)
    assert state(hass, entry).attributes["state"] in ("no_data", "inactive")
    assert issue(hass, entry) is None


async def test_a_store_of_0_2_8_without_bands_loads_whole(
    hass: HomeAssistant, hass_storage: dict[str, Any], freezer
) -> None:
    """Days stored by 0.2.8 have no ``water_bands`` at all: they load with none, and nothing else
    of them is changed; this version's store holds the field and reads back the same."""
    entry, coordinator, _boiler = await device_house(hass, freezer)
    key = coordinator.settings_key
    from dataclasses import replace

    days = house_days(NOW.timestamp() - 30 * DAY, 0.25, 16.0, key, count=21)
    coordinator.daily = {s: replace(d, water_bands=bands_of((30, 30, 25))) for s, d in days.items()}
    await coordinator.async_save_now()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    data = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]
    assert all("water_bands" in day for day in data["daily"].values())  # written now
    for day in data["daily"].values():
        day.pop("water_bands")  # as 0.2.8 stored them
    data.pop("lowest_since", None)
    data.pop("fit_undo", None)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = entry.runtime_data
    assert len(coordinator.daily) == 21
    assert [d.heat_kwh for _s, d in sorted(coordinator.daily.items())] == [
        d.heat_kwh for _s, d in sorted(days.items())
    ]
    assert all(day.water_bands is None for day in coordinator.daily.values())


# --- the lowest water set and its moment ----------------------------------------------------------


async def test_a_usual_curve_with_the_default_lowest_water_now_counts_burns(rig: Rig) -> None:
    """The fault itself: the setting at 20 °C (the default for a condensing boiler) and a usual
    curve, whose water at mild weather is 23.5 °C, gave "not enough burns" for ever, as the
    reference was the setting ±1 K. The band 22–24 °C counts now; no command goes to the boiler
    and the setting is not changed."""
    await start(rig, hard_min=20.0)
    await rig.switch(True)
    await rig.advance(20)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    written = list(rig.gateway.calls)
    before = dict(rig.entry.options)
    now = dt_util.utcnow().timestamp()
    short_burns(coordinator, now, 23.5, read_back=False, then=(33.5, 620.0, 20))
    await analyse_now(coordinator)
    found = rig.state("sensor", SUGGESTION)
    assert found.attributes["state"] == "suggestion"
    assert (found.attributes["reference"], found.attributes["reference_to"]) == (22.0, 24.0)
    assert float(found.state) == 24.0  # one step: the band's upper edge
    assert found.attributes["bands"][0]["counted"] == 30
    assert rig.gateway.calls == written
    assert dict(rig.entry.options) == before


async def test_the_lowest_water_set_and_its_moment_are_stored_and_move_with_the_setting(
    rig: Rig,
) -> None:
    """``lowest_since``: the setting seen at the first look (moment not known), kept through a
    restart and a reload; changed in the settings, it moves to that moment — and after another
    restart stays there."""
    await start(rig, hard_min=20.0)
    await rig.switch(True)
    await rig.advance(20)
    assert rig.entry is not None
    entry = rig.entry
    coordinator = entry.runtime_data
    await analyse_now(coordinator)
    assert coordinator._lowest_since == (20.0, None)
    await coordinator.async_save_now()
    assert rig.storage[f"{DOMAIN}.{entry.entry_id}"]["data"]["lowest_since"] == {
        "value": 20.0,
        "at": None,
    }
    await stop_and_start(rig)  # a restart
    coordinator = entry.runtime_data
    await analyse_now(coordinator)
    assert coordinator._lowest_since == (20.0, None)

    moved_to = {**entry.options["control"], "hard_min": 26.0}
    rig.hass.config_entries.async_update_entry(
        entry, options={**entry.options, "control": moved_to}
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)  # the reload
    coordinator = entry.runtime_data
    await analyse_now(coordinator)
    assert coordinator._lowest_since is not None
    assert coordinator._lowest_since[0] == 26.0
    moment = coordinator._lowest_since[1]
    assert moment is not None
    assert moment == pytest.approx(dt_util.utcnow().timestamp(), abs=5)
    await stop_and_start(rig)
    coordinator = entry.runtime_data
    await analyse_now(coordinator)
    assert coordinator._lowest_since == (26.0, pytest.approx(moment, abs=1e-6))


async def test_after_a_change_of_the_setting_every_band_counts_only_the_days_since(
    rig: Rig,
) -> None:
    """The plugin sets the water at 30 °C since a moment; burns kept from before it, in colder
    weather, are not counted in any band: 30 long burns at 32–34 °C from before the raise give
    ``no_data``, not ``good_enough``."""
    await start(rig, hard_min=30.0)
    await rig.switch(True)
    await rig.advance(20)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    now = dt_util.utcnow().timestamp()
    coordinator._lowest_since = (30.0, now - 2 * DAY)  # changed two days ago
    key = coordinator.settings_key
    coordinator.daily = {
        now - 5 * DAY: day_with(now - 5 * DAY, key, bands_of((32, 30, 0))),
        now - 4 * DAY: day_with(now - 4 * DAY, key, bands_of((32, 30, 0))),
    }
    await analyse_now(coordinator)
    assert rig.state("sensor", SUGGESTION).attributes["state"] == "no_data"
    coordinator.daily[now - DAY] = day_with(now - DAY, key, bands_of((32, 30, 0)))
    await analyse_now(coordinator)
    found = rig.state("sensor", SUGGESTION)
    assert found.attributes["state"] == "good_enough"  # the 30 burns since the change count
    assert found.attributes["bands"] == [
        {"from": 32.0, "to": 34.0, "counted": 30, "short": 0, "undecided": 0}
    ]


async def test_a_band_not_known_where_the_plugin_sets_the_water_writes_nothing_and_drops_the_issue(
    rig: Rig,
) -> None:
    """W54: the verdict ``undecided`` is only advice: the boiler gets no command, the settings are
    not changed, the repair issue a suggestion raised before is gone, and the sensor has no
    value."""
    await start(rig, hard_min=30.0)
    await rig.switch(True)
    await rig.advance(20)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    key = coordinator.settings_key
    now = dt_util.utcnow().timestamp()
    coordinator._lowest_since = (30.0, None)
    written = list(rig.gateway.calls)
    before = dict(rig.entry.options)

    async def judged(*bands: tuple[int, ...]) -> None:
        coordinator.daily = {now - 3 * DAY: day_with(now - 3 * DAY, key, bands_of(*bands))}
        await analyse_now(coordinator)

    await judged((30, 30, 25), (34, 30, 5))
    assert issue_of(rig) is not None
    await judged((30, 30, 12, 6), (34, 30, 5))
    found = rig.state("sensor", SUGGESTION)
    assert found.attributes["state"] == "undecided"
    assert found.state == "unknown"
    assert found.attributes["undecided_burns"] == 6
    assert issue_of(rig) is None
    assert rig.gateway.calls == written
    assert dict(rig.entry.options) == before


def issue_of(rig: Rig) -> ir.IssueEntry | None:
    assert rig.entry is not None
    return ir.async_get(rig.hass).async_get_issue(DOMAIN, f"{SUGGESTION}_{rig.entry.entry_id}")


async def test_a_suggestion_keeps_its_issue_and_the_users_ignore_through_a_new_judgement(
    rig: Rig,
) -> None:
    """The entity and the issue keep their keys: ignored, the issue stays ignored as the evidence
    is judged again with another band, and ``short_everywhere`` drops it."""
    await start(rig, hard_min=30.0)
    await rig.switch(True)
    await rig.advance(20)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    key = coordinator.settings_key
    now = dt_util.utcnow().timestamp()
    coordinator._lowest_since = (30.0, None)

    async def judged(*bands: tuple[int, int, int]) -> None:
        coordinator.daily = {now - 3 * DAY: day_with(now - 3 * DAY, key, bands_of(*bands))}
        await analyse_now(coordinator)

    await judged((30, 30, 25), (34, 30, 5))
    found = ir.async_get(rig.hass).async_get_issue(DOMAIN, f"{SUGGESTION}_{rig.entry.entry_id}")
    assert found is not None
    ir.async_ignore_issue(rig.hass, DOMAIN, found.issue_id, True)
    await judged((30, 30, 24), (34, 25, 5))  # judged again, same band, other counts
    again = ir.async_get(rig.hass).async_get_issue(DOMAIN, found.issue_id)
    assert again is not None
    assert again.dismissed_version is not None
    await judged((30, 30, 29))
    assert rig.state("sensor", SUGGESTION).attributes["state"] == "short_everywhere"
    assert ir.async_get(rig.hass).async_get_issue(DOMAIN, found.issue_id) is None
    assert rig.state("sensor", SUGGESTION).state == "unknown"


async def test_the_estimate_from_power_tells_its_outdoor_temperature_and_needs_both_values(
    rig: Rig,
) -> None:
    """W53-4: with the minimum power entered, a curve, and both building values counting, the
    estimate is the curve's water at the crossover, with its outdoor temperature; with the loss
    only an early value (no value that counts), a named gap and no figure. Nothing of it is the
    suggestion."""
    entry_options = options(rig.zones, hard_min=20.0)
    entry_options["parameters"] = {"boiler_min_power": 3.0, "boiler_max_power": 25.0}
    await set_up(rig, add_entry(rig, entry_options))
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    now = dt_util.utcnow().timestamp()
    coordinator.daily = house_days(now - 30 * DAY, 0.25, 15.0, coordinator.settings_key, count=21)
    await analyse_now(coordinator)
    assert measured_value(rig.entry, ParameterKey.LOSS_COEFFICIENT) == pytest.approx(0.25)
    found = rig.state("sensor", SUGGESTION).attributes
    assert found["estimate_from_power"] is not None
    assert found["estimate_gap"] is None
    # 15 − 3 / 0.25 = 3 °C outdoors, the diagnosis's own crossover.
    assert found["estimate_outdoor"] == pytest.approx(3.0, abs=0.2)
    # With the loss reset and only days since it, no value counts: a gap, no figure.
    await coordinator.async_reset_measured(ParameterKey.LOSS_COEFFICIENT)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await analyse_now(coordinator)
    found = rig.state("sensor", SUGGESTION).attributes
    assert found["estimate_from_power"] is None
    assert found["estimate_gap"] is not None
    assert found["estimate_outdoor"] is None
    measured = coordinator.parameters.get(ParameterKey.LOSS_COEFFICIENT).estimate(Source.MEASURED)
    assert measured is None
