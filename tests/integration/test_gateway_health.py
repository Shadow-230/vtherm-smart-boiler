"""W29.4 (``docs/en/development/plans/plan-w29-gateway-health.md``): how often the boiler's
interface restarted, for the user — the group "The boiler's interface" in the base's form of a group
(``plan-w26-boiler-counters.md``, B3), put together once and given to the Boiler page's command
``gateway`` (any signed-in user, read only), the diagnostics (key ``gateway_health``) and the
assistants' status tool (``gateway_health``, its moments as ISO times).

The group is ``None`` unless the unit that runs control follows a restart indicator — also while
that unit is blocked or switched off. Its ``state`` is ``ok`` or ``unavailable`` (the indicator's
health now), ``readings`` and ``lists`` are empty, ``facts`` are the two counts, ``more``, the last
restart and since when, ``notes`` are ``counted_since`` and ``ha_off``. Not known is never 0.

Negative: no entry running, no control, no indicator, the indicator not known, an error in the
count or in putting the group together (state and facts ``None``, never an exception), the
stores' wrong shapes. Nothing here is written to the boiler or reaches control."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

import pytest
from homeassistant.setup import async_setup_component

from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.gateway_health import gateway_view

from .test_control import (  # the rig fixture comes with them
    EXPECTED,
    START,
    Rig,
    add_entry,
    options,
    rig,  # noqa: F401
    set_up,
    start,
)
from .test_interface_restart import (
    DAY,
    INDICATOR,
    NOW,
    count_of,
    facts_of,
    group,
    held,
    seeded,
    show,
    unloaded_records,
    watch_of,
)
from .test_llm import answer, expose, exposure
from .test_websocket import Client, connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

HOUR = 3600.0


async def view(rig: Rig, now: float | None = None) -> dict[str, Any] | None:
    """The group, put together as the command, the diagnostics and the tool do."""
    assert rig.entry is not None
    return gateway_view(
        rig.hass,
        rig.entry.runtime_data,
        NOW if now is None else now,
    )


def notes_of(found: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    assert found is not None
    return {note["code"]: note for note in found["notes"]}


# --- the page's command ---


async def test_an_ordinary_signed_in_user_reads_the_group_in_the_base_form(
    rig: Rig, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    """Read only, for any signed-in user (not an administrator): the answer is ``at`` and the
    group, with the five keys every group has; times are seconds since the epoch; no text and no
    entity ID in it."""
    await held(rig)
    at = await show(rig, "4")
    await rig.advance(30)
    assert await async_setup_component(rig.hass, "websocket_api", {})
    client = Client(await hass_ws_client(rig.hass, hass_read_only_access_token))
    reply = await client.ask("gateway")
    assert reply["success"] is True, reply
    result = reply["result"]
    assert set(result) == {"at", "gateway"}
    assert result["at"] == pytest.approx(at + 30, abs=5)
    found = result["gateway"]
    assert set(found) == {"state", "readings", "facts", "lists", "notes"}
    assert found["state"] == "ok"
    assert (found["readings"], found["lists"]) == ([], {})
    facts = found["facts"]
    assert set(facts) == {"restarts_24h", "restarts_7d", "more", "last_restart", "since"}
    assert (facts["restarts_24h"], facts["restarts_7d"], facts["more"]) == (1, 1, False)
    assert facts["last_restart"] == pytest.approx(at, abs=1)
    assert isinstance(facts["since"], float | int)
    assert not isinstance(facts["since"], bool)
    assert INDICATOR not in json.dumps(reply)  # no entity ID
    for note in found["notes"]:
        assert set(note) == {"code", "signal", "values"}
        assert note["signal"] is None  # a note of the whole group


async def test_the_command_says_not_running_where_no_entry_runs(
    rig: Rig, hass_ws_client: Any
) -> None:
    await held(rig)
    client = await connect(rig.hass, hass_ws_client)
    assert (await group(client)) is not None
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    reply = await client.ask("gateway")
    assert reply["success"] is False
    assert reply["error"]["code"] == "not_running"


async def test_the_group_is_none_where_the_entry_has_no_control(
    rig: Rig, hass_ws_client: Any
) -> None:
    no_control = options(rig.zones)
    del no_control["control"]
    await set_up(rig, add_entry(rig, no_control))
    client = await connect(rig.hass, hass_ws_client)
    assert await group(client) is None


async def test_the_group_is_none_where_control_follows_no_indicator(
    rig: Rig, hass_ws_client: Any
) -> None:
    await start(rig)
    await rig.advance(60)
    client = await connect(rig.hass, hass_ws_client)
    assert await group(client) is None


async def test_the_group_is_there_while_control_is_switched_off(
    rig: Rig, hass_ws_client: Any
) -> None:
    """The unit that runs control follows the indicator whether it holds the boiler or not: the
    count goes on while control is off. Nothing is written to the boiler."""
    rig.hass.states.async_set(INDICATOR, "3")
    await start(rig, restart_entity=INDICATOR)
    await rig.advance(60)
    client = await connect(rig.hass, hass_ws_client)
    at = await show(rig, "4")
    await rig.advance(30)
    found = await group(client)
    assert found is not None
    assert found["state"] == "ok"
    assert facts_of(found)["restarts_24h"] == 1
    assert facts_of(found)["last_restart"] == pytest.approx(at, abs=1)
    assert rig.gateway.calls == []


# --- what the facts say at a moment ---


async def test_the_windows_end_now_and_the_count_ages(rig: Rig) -> None:
    """One restart: in the last 24 hours and the 7 days; 25 hours later only in the 7 days; 8
    days later in neither. The last restart and since when stay."""
    await held(rig)
    at = await show(rig, "4")
    await rig.advance(30)
    now = at + 30
    facts = facts_of(await view(rig, now))
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (1, 1)
    facts = facts_of(await view(rig, now + 25 * HOUR))
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (0, 1)
    assert facts["last_restart"] == pytest.approx(at, abs=1)
    facts = facts_of(await view(rig, now + 8 * DAY))
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (0, 0)
    assert facts["last_restart"] == pytest.approx(at, abs=1)


async def test_since_when_it_is_counted_is_told_for_under_seven_days_and_always_with_unavailable(
    rig: Rig,
) -> None:
    await held(rig)
    await rig.advance(30)
    now = NOW + 460
    found = await view(rig, now)
    assert found is not None
    assert found["state"] == "ok"
    since = notes_of(found)["counted_since"]
    assert since["signal"] is None
    assert since["values"] == {"at": pytest.approx(facts_of(found)["since"])}
    assert "counted_since" not in notes_of(await view(rig, now + 7 * DAY + HOUR))  # a week on
    await show(rig, "unavailable")
    found = await view(rig, now + 8 * DAY)  # unavailable: always
    assert found is not None
    assert found["state"] == "unavailable"
    assert "counted_since" in notes_of(found)


@pytest.mark.parametrize("shown", ["unavailable", "unknown", "many", "nan", None])
async def test_an_indicator_not_known_never_reads_nought(rig: Rig, shown: str | None) -> None:
    """The indicator is no signal, but its health is the state: unavailable where it is
    unavailable, unknown, a text, NaN or gone — the two counts ``None``, ``more`` as it was."""
    await held(rig)
    await show(rig, shown)
    await rig.advance(30)
    found = await view(rig, NOW + 600)
    assert found is not None
    assert found["state"] == "unavailable"
    facts = facts_of(found)
    assert facts["restarts_24h"] is None
    assert facts["restarts_7d"] is None
    assert facts["more"] is False


# --- Home Assistant off ---


@pytest.mark.parametrize(
    ("alive_at", "since", "hours"),
    [
        (NOW - 59 * 60.0, NOW - 3 * DAY, None),  # under an hour: no note
        (NOW - 61 * 60.0, NOW - 3 * DAY, 1.0),  # over an hour: told, one decimal
        (NOW - 61 * 60.0, NOW - 30 * 60.0, None),  # most of it before the count began: not told
        (NOW - 5 * HOUR, NOW - 3 * DAY, 5.0),
    ],
)
async def test_home_assistant_off_for_over_an_hour_is_told(
    rig: Rig,
    hass_storage: dict[str, Any],
    hass_ws_client: Any,
    alive_at: float,
    since: float,
    hours: float | None,
) -> None:
    """The last-run record's downtimes inside the 7 days and after the count began, over an
    hour in all: "Home Assistant was off for {h} h in this time" — restarts then are not
    counted. 59 and 61 minutes are the boundary."""
    await seeded(
        rig,
        hass_storage,
        alive={"alive_at": alive_at, "interface_watch": watch_of(since=since, moments=())},
    )
    client = await connect(rig.hass, hass_ws_client)
    found = await group(client)
    assert found is not None
    notes = notes_of(found)
    if hours is None:
        assert "ha_off" not in notes
    else:
        assert notes["ha_off"]["values"] == {"hours": hours}
        assert notes["ha_off"]["signal"] is None
    assert found["state"] == "ok"
    assert facts_of(found)["restarts_24h"] == 0  # none counted: it knows nothing of the time off


async def test_the_downtimes_are_added_over_an_hour_in_all(
    rig: Rig, hass_storage: dict[str, Any], hass_ws_client: Any
) -> None:
    """Two downtimes, each under an hour, over an hour together: told, with their sum."""
    await seeded(
        rig,
        hass_storage,
        alive={
            "alive_at": NOW - 1500.0,  # the 25 minutes since the last run
            "down": [[NOW - 3 * HOUR, NOW - 3 * HOUR + 2400.0]],  # and 40 minutes before
            "interface_watch": watch_of(moments=()),
        },
    )
    client = await connect(rig.hass, hass_ws_client)
    notes = notes_of(await group(client))
    assert notes["ha_off"]["values"] == {"hours": 1.1}


async def test_a_downtime_older_than_the_seven_days_is_not_told(
    rig: Rig, hass_storage: dict[str, Any], hass_ws_client: Any
) -> None:
    await seeded(
        rig,
        hass_storage,
        alive={
            "alive_at": NOW - 60.0,
            "down": [[NOW - 9 * DAY, NOW - 9 * DAY + 5 * HOUR]],
            "interface_watch": watch_of(since=NOW - 20 * DAY, moments=()),
        },
    )
    client = await connect(rig.hass, hass_ws_client)
    assert "ha_off" not in notes_of(await group(client))


# --- an error stays where it is ---


async def test_an_error_putting_the_group_together_gives_no_state_and_no_facts_and_logs_once(
    rig: Rig, hass_ws_client: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """B8: the count cannot be read (it is no count): the group's state and facts are ``None``,
    its readings stay (none here), the command still succeeds, and the line in the log is one
    per run of failures, however often it is asked. Control is not touched."""
    caplog.set_level(logging.WARNING)
    await held(rig)
    client = await connect(rig.hass, hass_ws_client)
    calls = list(rig.gateway.calls)
    assert rig.entry is not None
    rig.entry.runtime_data.interface_watch = object()
    for _ in range(3):
        found = await group(client)
        assert found is not None
        assert (found["state"], found["facts"]) == (None, None)
        assert found["readings"] == []
    errors = [
        record
        for record in caplog.records
        if record.name.startswith("custom_components.vtherm_smart_boiler")
        and record.levelno >= logging.WARNING
        and record.exc_info
    ]
    assert len(errors) == 1
    await rig.advance(60)
    assert rig.state("sensor", "control_state").state == "heating"
    assert {v for kind, v in rig.gateway.calls[len(calls) :] if kind == "setpoint"} <= {EXPECTED}


async def test_the_group_has_no_state_after_an_error_in_the_count_until_it_is_counted_again(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator

    await held(rig)
    client = await connect(rig.hass, hass_ws_client)
    original = SmartBoilerCoordinator.count_interface_restart

    def boom(self: Any, at: float) -> None:
        raise RuntimeError("the count is broken")

    monkeypatch.setattr(SmartBoilerCoordinator, "count_interface_restart", boom)
    await show(rig, "4")
    await rig.advance(30)
    found = await group(client)
    assert found is not None
    assert (found["state"], found["facts"]) == (None, None)
    monkeypatch.setattr(SmartBoilerCoordinator, "count_interface_restart", original)
    await rig.advance(600)
    await show(rig, "5")
    await rig.advance(30)
    found = await group(client)
    assert found is not None
    assert found["state"] == "ok"
    assert facts_of(found)["restarts_24h"] == 1
    assert count_of(rig) is not None


# --- the diagnostics ---


async def test_the_diagnostics_hold_the_group_under_gateway_health(rig: Rig) -> None:
    await held(rig)
    at = await show(rig, "4")
    await rig.advance(30)
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    found = result["gateway_health"]
    assert found["state"] == "ok"
    facts = found["facts"]
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (1, 1)
    assert facts["last_restart"] == pytest.approx(at, abs=1)
    assert INDICATOR not in json.dumps(found)
    json.dumps(result)  # it is plain data: a download of it works


async def test_the_diagnostics_hold_none_where_no_indicator_is_followed(rig: Rig) -> None:
    await start(rig)
    await rig.advance(60)
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert "gateway_health" in result
    assert result["gateway_health"] is None


async def test_the_diagnostics_go_on_after_an_error_in_the_count(rig: Rig) -> None:
    await held(rig)
    assert rig.entry is not None
    rig.entry.runtime_data.interface_watch = object()
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    found = result["gateway_health"]
    assert (found["state"], found["facts"]) == (None, None)
    assert set(result) - {"gateway_health"}  # the rest of the diagnostics are still there
    json.dumps(result)


# --- the assistants' status tool ---


async def tool_rig(rig: Rig, **control: Any) -> None:
    """The entry running, its "Control state" exposed to the assistant."""
    await start(rig, **control)
    await rig.advance(60)
    await exposure(rig.hass)
    expose(rig.hass, rig.entity("sensor", "control_state"))


async def test_the_status_tool_gives_the_group_with_iso_times(rig: Rig) -> None:
    """``last_restart``, ``since`` and the notes' ``at`` are ISO times, not epoch seconds."""
    rig.hass.states.async_set(INDICATOR, "3")
    await tool_rig(rig, restart_entity=INDICATOR)
    at = await show(rig, "4")
    await rig.advance(30)
    data = await answer(rig.hass, "boiler_status")
    found = data["gateway_health"]
    assert found["state"] == "ok"
    facts = found["facts"]
    assert (facts["restarts_24h"], facts["restarts_7d"], facts["more"]) == (1, 1, False)
    assert datetime.fromisoformat(facts["last_restart"]).timestamp() == pytest.approx(at, abs=1)
    since = datetime.fromisoformat(facts["since"]).timestamp()
    assert since == pytest.approx(START.timestamp(), abs=120)
    note = notes_of(found)["counted_since"]
    assert datetime.fromisoformat(note["values"]["at"]).timestamp() == pytest.approx(since, abs=1)
    assert INDICATOR not in json.dumps(found)


async def test_the_status_tool_has_no_restart_yet_as_none_not_nought(rig: Rig) -> None:
    rig.hass.states.async_set(INDICATOR, "3")
    await tool_rig(rig, restart_entity=INDICATOR)
    data = await answer(rig.hass, "boiler_status")
    facts = data["gateway_health"]["facts"]
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (0, 0)  # counted, none seen
    assert facts["last_restart"] is None


async def test_the_status_tool_says_none_where_no_indicator_is_followed(rig: Rig) -> None:
    await tool_rig(rig)
    data = await answer(rig.hass, "boiler_status")
    assert "gateway_health" in data
    assert data["gateway_health"] is None


async def test_the_status_tool_goes_on_after_an_error_in_the_count(rig: Rig) -> None:
    rig.hass.states.async_set(INDICATOR, "3")
    await tool_rig(rig, restart_entity=INDICATOR)
    assert rig.entry is not None
    rig.entry.runtime_data.interface_watch = object()
    data = await answer(rig.hass, "boiler_status")
    found = data["gateway_health"]
    assert (found["state"], found["facts"]) == (None, None)
    assert data["control"] is not None  # the rest of the answer


async def test_the_unloaded_stores_leave_the_group_as_it_was(rig: Rig, hass_ws_client: Any) -> None:
    """A reload: what the stores kept is what the command says afterwards."""
    await held(rig)
    await show(rig, "4")
    await rig.advance(30)
    client = await connect(rig.hass, hass_ws_client)
    before = facts_of(await group(client))
    await unloaded_records(rig)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    after = facts_of(await group(client))
    assert after["restarts_24h"] == before["restarts_24h"] == 1
    assert after["since"] == pytest.approx(before["since"])
    assert after["last_restart"] == pytest.approx(before["last_restart"])
