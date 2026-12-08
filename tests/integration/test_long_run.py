"""G11 E: a long burn that does not reach the rooms — told on a monitor-only entry too."""

from __future__ import annotations

import json
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import CLIENT_ID, MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics

from .harness import FakeBoiler, FakeZones
from .test_websocket import Client

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

SIGNALS = (Signal.FLAME, Signal.FLOW, Signal.CH_SETPOINT, Signal.MODULATION)
STEP = 300.0  # a look every five minutes


async def set_up(hass: HomeAssistant, boiler: FakeBoiler, zones: FakeZones) -> MockConfigEntry:
    options = {
        "signals": boiler.mapping(),
        "zones": [{"entity_id": entity} for entity in zones.entities.values()],
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def rooms(
    zones: FakeZones,
    living: float,
    bedroom: float,
    living_valve: int = 100,
    bedroom_valve: int = 30,
) -> None:
    """Both rooms heating to 21 °C, their valves open as given."""
    zones.set(
        "living",
        current_temperature=living,
        temperature=21.0,
        hvac_action="heating",
        valve_open_percent=living_valve,
        on_percent=living_valve / 100.0,
    )
    zones.set(
        "bedroom",
        current_temperature=bedroom,
        temperature=21.0,
        hvac_action="heating",
        valve_open_percent=bedroom_valve,
        on_percent=bedroom_valve / 100.0,
    )


async def burn(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    freezer: Any,
    boiler: FakeBoiler,
    zones: FakeZones,
    hours: float,
    water: dict[Signal, float],
    living: Any = 19.0,
    bedroom: float = 21.0,
    bedroom_valve: int = 30,
) -> None:
    """The flame on for ``hours``, a look every five minutes; ``living`` a temperature or a
    function of the hours burnt."""
    for i in range(round(hours * 3600 / STEP) + 1):
        temperature = living(i * STEP / 3600) if callable(living) else living
        rooms(zones, temperature, bedroom, bedroom_valve=bedroom_valve)
        boiler.set_many({Signal.FLAME: True, **water})
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        freezer.tick(STEP)


@pytest.fixture
async def rig(hass: HomeAssistant, zones: FakeZones):
    zones.add("living")
    zones.add("bedroom")
    # The living room cool from the start: a sudden fall while it heats would read as a window
    # probably open (G11 F), and leave it out.
    rooms(zones, 19.0, 21.0)
    boiler = FakeBoiler(hass, SIGNALS)
    boiler.set_many(
        {Signal.FLAME: False, Signal.FLOW: 40.0, Signal.CH_SETPOINT: 45.0, Signal.MODULATION: 0.0}
    )
    entry = await set_up(hass, boiler, zones)
    return entry, boiler


HOLDING = {Signal.FLOW: 45.0, Signal.CH_SETPOINT: 45.0, Signal.MODULATION: 60.0}


def sensor(hass: HomeAssistant) -> Any:
    found = [
        state
        for state in hass.states.async_all("binary_sensor")
        if state.entity_id.endswith("long_burn_without_warming")
    ]
    assert len(found) == 1
    return found[0]


async def test_a_room_short_for_three_hours_with_the_water_at_its_setpoint(
    hass: HomeAssistant, zones: FakeZones, freezer: Any, rig: Any
) -> None:
    """Three hours of flame, the living room short and not warming, the flow at its setpoint,
    the bedroom at its setpoint: that room's own finding, not the curve's (I16.1, the owner's
    decision 3) — information only: no repair issue. Before three hours, nothing."""
    entry, boiler = rig
    await burn(hass, entry, freezer, boiler, zones, 2.75, HOLDING)
    assert sensor(hass).state == "off"
    await burn(hass, entry, freezer, boiler, zones, 0.5, HOLDING)
    state = sensor(hass)
    assert state.state == "on"
    assert state.attributes["reason"] == "room_not_warming"
    assert state.attributes["zones"] == [zones.entities["living"]]
    assert state.attributes["rooms"] == ["fake living"]
    assert state.attributes["neighbour_window"] == []
    assert state.attributes["paused"] is False
    assert state.attributes["kept"]["room_not_warming_runs"] == 1
    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, f"boiler_power_limit_{entry.entry_id}") is None
    )


async def test_both_rooms_short_have_the_water_too_cool(
    hass: HomeAssistant, zones: FakeZones, freezer: Any, rig: Any
) -> None:
    """The shortness spread over the house — both rooms short and not warming, the flow at its
    setpoint: the water too cool for them, counted once for the run."""
    entry, boiler = rig
    await burn(hass, entry, freezer, boiler, zones, 3.25, HOLDING, bedroom=20.0, bedroom_valve=100)
    state = sensor(hass)
    assert state.attributes["reason"] == "water_too_cool"
    assert state.attributes["zones"] == sorted(zones.entities[z] for z in ("living", "bedroom"))
    assert state.attributes["kept"]["water_too_cool_runs"] == 1


async def test_a_window_open_long_pauses_the_water_too_cool(
    hass: HomeAssistant, zones: FakeZones, freezer: Any, rig: Any
) -> None:
    """I16.1: the bedroom's window sensor — the one its thermostat's ``entry_infos`` names — on
    for the whole run: the bedroom is left out, and the living room's shortness is not told as
    the water too cool; the sensor says the judgement is paused, and by which room. The window
    closed, the bedroom not back near its temperature before the opening: the pause holds, at
    most an hour; then it is told."""
    entry, boiler = rig
    window = zones.thermostats["bedroom"].window_sensor
    hass.states.async_set(window, "on")
    await burn(hass, entry, freezer, boiler, zones, 3.25, HOLDING, bedroom=20.0, bedroom_valve=100)
    state = sensor(hass)
    assert state.state == "off"
    assert state.attributes["paused"] is True
    assert state.attributes["paused_by"] == ["fake bedroom"]
    hass.states.async_set(window, "off")
    await burn(hass, entry, freezer, boiler, zones, 0.5, HOLDING, bedroom=20.0, bedroom_valve=100)
    assert sensor(hass).attributes["paused"] is True
    await burn(hass, entry, freezer, boiler, zones, 0.5, HOLDING, bedroom=20.0, bedroom_valve=100)
    state = sensor(hass)
    assert state.attributes["paused"] is False
    assert state.attributes["reason"] == "water_too_cool"


async def test_a_flame_off_while_vt_does_not_call_ends_the_run(
    hass: HomeAssistant, zones: FakeZones, freezer: Any, rig: Any
) -> None:
    """I16.1: the boiler asked for heat 15 min, then 10 min not — its CH setpoint down to 10 °C,
    under the rooms' targets, as the owner's own automation sets it, the flame off — and again:
    each request is a run of its own, never three hours; the 30-min bridge is for a boiler
    cycling under a standing request. Negative: the setpoint kept up, the gaps are bridged."""
    entry, boiler = rig
    for setpoint_off, told in ((10.0, "off"), (45.0, "on")):
        for _cycle in range(9):
            await burn(hass, entry, freezer, boiler, zones, 0.25, HOLDING, bedroom=20.0)
            boiler.set_many({Signal.FLAME: False, Signal.CH_SETPOINT: setpoint_off})
            for _look in range(2):
                await entry.runtime_data.async_refresh()
                await hass.async_block_till_done()
                freezer.tick(STEP)
        assert sensor(hass).state == told


async def test_the_boiler_at_its_power_limit_is_a_warning(
    hass: HomeAssistant, zones: FakeZones, freezer: Any, rig: Any
) -> None:
    """The room short, the flow 3 K below its setpoint at 95 % modulation: the boiler can give
    no more — the sensor says so, and a warning repair issue names the room; it goes with the
    flame: the power limit needs the flame on throughout, and nothing found ends the cause named
    at once (I20.3 holds a cause only against another one)."""
    entry, boiler = rig
    water = {Signal.FLOW: 42.0, Signal.CH_SETPOINT: 45.0, Signal.MODULATION: 95.0}
    await burn(hass, entry, freezer, boiler, zones, 3.25, water)
    assert sensor(hass).attributes["reason"] == "power_limit"
    issue_id = f"boiler_power_limit_{entry.entry_id}"
    found = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert found is not None
    assert found.severity is ir.IssueSeverity.WARNING
    assert found.translation_placeholders["entities"] == zones.entities["living"]
    boiler.set(Signal.FLAME, False)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert sensor(hass).state == "off"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


@pytest.mark.parametrize("burning", [True, False], ids=["still_burning", "burn_over"])
async def test_the_power_limit_lasts_through_a_restart_until_its_burn_ends(
    hass: HomeAssistant, zones: FakeZones, freezer: Any, rig: Any, burning: bool
) -> None:
    """I24.1: advice that lasts — after a restart mid-burn the issue is there from the start,
    still ignored; it goes with its burn: at the first look that finds the flame off — the burn
    ended while the plugin was down —, else once the flame goes out, as a power limit found in
    the run goes with the flame."""
    from .harness import restart_entry

    entry, boiler = rig
    water = {Signal.FLOW: 42.0, Signal.CH_SETPOINT: 45.0, Signal.MODULATION: 95.0}
    await burn(hass, entry, freezer, boiler, zones, 3.25, water)
    issue_id = f"boiler_power_limit_{entry.entry_id}"
    registry = ir.async_get(hass)
    found = registry.async_get_issue(DOMAIN, issue_id)
    assert found is not None
    assert found.is_persistent
    ir.async_ignore_issue(hass, DOMAIN, issue_id, True)
    boiler.set(Signal.FLAME, burning)
    await restart_entry(hass, entry)
    found = registry.async_get_issue(DOMAIN, issue_id)
    if not burning:
        assert found is None  # the first look found no burn
        return
    assert found is not None
    assert found.dismissed_version is not None
    await burn(hass, entry, freezer, boiler, zones, 0.5, water)
    assert registry.async_get_issue(DOMAIN, issue_id) is not None
    boiler.set(Signal.FLAME, False)
    freezer.tick(STEP)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, issue_id) is None


@pytest.mark.parametrize("restarted", [True, False], ids=["after_a_restart", "in_a_run"])
async def test_an_unknown_flame_leaves_the_power_limit_issue_as_it_is(
    hass: HomeAssistant, zones: FakeZones, freezer: Any, rig: Any, restarted: bool
) -> None:
    """I24.1 (review of I24, finding 3): the flame unknown for a while — at the first looks
    after a restart, or within the run — changes nothing: the issue stays, still ignored. Known
    off, its burn is over and it goes, as before."""
    from .harness import restart_entry

    entry, boiler = rig
    water = {Signal.FLOW: 42.0, Signal.CH_SETPOINT: 45.0, Signal.MODULATION: 95.0}
    await burn(hass, entry, freezer, boiler, zones, 3.25, water)
    issue_id = f"boiler_power_limit_{entry.entry_id}"
    registry = ir.async_get(hass)
    assert registry.async_get_issue(DOMAIN, issue_id) is not None
    ir.async_ignore_issue(hass, DOMAIN, issue_id, True)
    boiler.set(Signal.FLAME, None)
    if restarted:
        await restart_entry(hass, entry)
    for _look in range(3):
        freezer.tick(STEP)
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    found = registry.async_get_issue(DOMAIN, issue_id)
    assert found is not None
    assert found.dismissed_version is not None
    boiler.set(Signal.FLAME, False)
    freezer.tick(STEP)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, issue_id) is None


async def test_rooms_over_their_setpoints_have_the_water_too_hot(
    hass: HomeAssistant, zones: FakeZones, freezer: Any, rig: Any
) -> None:
    entry, boiler = rig
    await burn(hass, entry, freezer, boiler, zones, 3.25, HOLDING, living=21.5, bedroom=21.4)
    assert sensor(hass).attributes["reason"] == "water_too_hot"


async def test_a_room_that_warms_is_no_case(
    hass: HomeAssistant, zones: FakeZones, freezer: Any, rig: Any
) -> None:
    """The living room short but rising 0.6 K over the three hours: it gets there — nothing."""
    entry, boiler = rig
    await burn(hass, entry, freezer, boiler, zones, 3.25, HOLDING, living=lambda h: 19.0 + 0.2 * h)
    assert sensor(hass).state == "off"


async def look_with_bedroom_off(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    freezer: Any,
    boiler: FakeBoiler,
    zones: FakeZones,
    hours: float,
    off_reason: str,
) -> None:
    """The flame on, the living room short, VT holding the bedroom off for ``off_reason``."""
    for _i in range(round(hours * 3600 / STEP) + 1):
        zones.set(
            "living",
            current_temperature=19.0,
            temperature=21.0,
            hvac_action="heating",
            valve_open_percent=100,
            on_percent=1.0,
        )
        reason = {"hvac_off_reason": off_reason}
        zones.set(
            "bedroom", "off", current_temperature=17.0, hvac_action="off", specific_states=reason
        )
        boiler.set_many({Signal.FLAME: True, **HOLDING})
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        freezer.tick(STEP)


async def test_a_room_vt_holds_off_for_its_window_still_pauses(
    hass: HomeAssistant, zones: FakeZones, freezer: Any, rig: Any
) -> None:
    """I16.1: VT holding the bedroom off for its window (``hvac_off_reason``) for the whole run:
    the bedroom is not judged, but its window pauses "the water too cool" for the living room
    alone. Its window closed, VT not yet turning it back on: still watched — the hold runs while
    it is not back near its temperature before the opening, at most an hour."""
    entry, boiler = rig
    await look_with_bedroom_off(
        hass, entry, freezer, boiler, zones, 3.25, "hvac_off_window_detection"
    )
    state = sensor(hass)
    assert state.state == "off"
    assert state.attributes["paused_by"] == ["fake bedroom"]
    await look_with_bedroom_off(hass, entry, freezer, boiler, zones, 0.75, "hvac_off_manual")
    assert sensor(hass).attributes["paused_by"] == ["fake bedroom"]
    await look_with_bedroom_off(hass, entry, freezer, boiler, zones, 0.5, "hvac_off_manual")
    state = sensor(hass)
    assert state.attributes["paused_by"] == []
    assert state.attributes["reason"] == "water_too_cool"


async def test_a_quick_humidity_rise_is_named_in_the_why(
    hass: HomeAssistant, zones: FakeZones, freezer: Any, rig: Any
) -> None:
    """I20.4: the living room's humidity, from the sensor VT names for it, up 10 points within
    the half hour before the long burn comes on: its why names the room, as a hint; the finding
    is the same. Without VT's humidity, nothing (the test above)."""
    entry, boiler = rig
    zones.configure("living", humidity_sensor_entity_id="sensor.living_humidity")
    hass.states.async_set("sensor.living_humidity", "50")
    await burn(hass, entry, freezer, boiler, zones, 2.5, HOLDING)
    hass.states.async_set("sensor.living_humidity", "60")
    await burn(hass, entry, freezer, boiler, zones, 0.75, HOLDING)
    assert sensor(hass).attributes["reason"] == "room_not_warming"
    found = {fact.key: fact.value for fact in entry.runtime_data.whys["long_burn"].facts}
    assert found["humidity_rose"] == (zones.entities["living"],)
    assert found["rule_humidity_rise"] == 6.0


def facts(raw: list[list[Any]]) -> dict[str, Any]:
    return {key: value for key, value, _unit in raw}


async def page(hass: HomeAssistant, hass_ws_client: Any, user: Any, credential: Any) -> Client:
    """The page's connection, signed in now: a token made at the test's start has run out after
    hours of frozen time."""
    assert await async_setup_component(hass, "websocket_api", {})
    refresh = await hass.auth.async_create_refresh_token(user, CLIENT_ID, credential=credential)
    token = hass.auth.async_create_access_token(refresh)
    return Client(await hass_ws_client(hass, access_token=token))


async def test_the_why_of_a_long_burn_is_kept_with_its_journal_entry(
    hass: HomeAssistant,
    zones: FakeZones,
    freezer: Any,
    rig: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """I16.2: as the long burn comes on, what the rule saw is kept with the journal's entry —
    its class, the water's means, each room — and read by the page; a new class while it stays
    on — once it has held for half an hour (I20.3) — is an entry of its own, with its own (I20.5:
    a change, old and new). Both kept through a reload; the diagnostics carry the last, without
    the rooms' names or their IDs."""
    entry, boiler = rig
    await burn(hass, entry, freezer, boiler, zones, 3.25, HOLDING)
    client = await page(hass, hass_ws_client, hass_admin_user, hass_admin_credential)

    async def raised() -> list[dict[str, Any]]:
        reply = await client.ask("journal")
        return [
            e
            for e in reply["result"]["entries"]
            if e["kind"] in ("alarm_on", "alarm_changed") and e["subject"] == "long_burn"
        ]

    (on,) = await raised()
    assert (on["level"], on["reasons"]) == ("warning", ["room_not_warming"])
    found = facts(on["why"]["facts"])
    assert found["finding"] == "room_not_warming"
    assert (found["flow_mean"], found["setpoint_mean"], found["modulation_mean"]) == (45, 45, 60)
    assert found["run_length"] >= 3 * 3600
    rows = {row["key"]: row for row in on["why"]["rows"]}
    living = rows[zones.entities["living"]]
    assert living["label"] == "fake living"
    assert facts(living["facts"]) == {
        "emitter": "radiator",
        "deficit": 2.0,
        "demand": 100.0,
        "rise": 0.0,
        "over": 10800.0,
        "status": "short_not_warming",
    }
    assert facts(rows[zones.entities["bedroom"]]["facts"])["status"] == "fine"
    assert on["why"]["rows"][0]["key"] == zones.entities["living"]  # the room named first

    await burn(hass, entry, freezer, boiler, zones, 0.4, HOLDING, bedroom=20.0, bedroom_valve=100)
    assert sensor(hass).attributes["reason"] == "room_not_warming"  # one cause per run
    await burn(hass, entry, freezer, boiler, zones, 0.1, HOLDING, bedroom=20.0, bedroom_valve=100)
    assert sensor(hass).attributes["reason"] == "water_too_cool"  # the other held 30 min
    client = await page(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    first, second = await raised()
    assert (second["kind"], second["reasons"]) == ("alarm_changed", ["water_too_cool"])
    assert (second["was_reason"], second["was_level"]) == ("room_not_warming", "warning")
    assert facts(second["why"]["facts"])["finding"] == "water_too_cool"
    assert first == on

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    kept = await raised()
    assert kept[:2] == [first, second]  # read back from the journal's store
    # I20.5: still on after the reload, where the run says so, since it first came on.
    assert all(e["cause"] == "still_on" and e["since"] == first["at"] for e in kept[2:])

    result = await async_get_config_entry_diagnostics(hass, entry)
    why = result["why"]["long_burn"]
    assert why["reasons"] == ["water_too_cool"]
    assert facts(why["facts"])["finding"] == "water_too_cool"
    assert all("label" not in row for row in why["rows"])
    text = json.dumps(result["why"])
    for gone in (*zones.entities.values(), "fake living", "fake bedroom"):
        assert gone not in text


async def test_the_why_names_a_room_whose_thermometer_is_quiet(
    hass: HomeAssistant,
    zones: FakeZones,
    freezer: Any,
    rig: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """I20.7: the living room's thermometer quiet — VT's last measurement older than that
    thermostat's safety delay in VT, 30 min here — is named in the long burn's why, its row with
    how long ago VT measured it; the bedroom, measured all the time, is not. No repair issue."""
    entry, boiler = rig
    zones.configure("living", safety_delay_min=30)
    freezer.tick(1.0)
    measured = dt_util.utcnow()
    zones.thermostats["living"].measured = measured  # its reading flat from now on
    await burn(hass, entry, freezer, boiler, zones, 3.25, HOLDING)
    client = await page(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    reply = await client.ask("journal")
    (on,) = [
        e
        for e in reply["result"]["entries"]
        if e["kind"] == "alarm_on" and e["subject"] == "long_burn"
    ]
    living, bedroom = zones.entities["living"], zones.entities["bedroom"]
    assert facts(on["why"]["facts"])["quiet_thermometers"] == [living]
    rows = {row["key"]: facts(row["facts"]) for row in on["why"]["rows"]}
    assert rows[living]["last_measured"] >= 3 * 3600
    assert "last_measured" not in rows[bedroom]
    assert not [
        issue_id
        for domain, issue_id in ir.async_get(hass).issues
        if domain == DOMAIN and issue_id.startswith("thermometer_quiet")
    ]
