"""I22.19 (the owner, 2026-12-08, after the gateway's restart that day): a restart of the boiler's
interface leaves a trace. The restart indicator showing one journals it — when, and the seconds
until control sent its commands again (none while control does not hold the boiler) — and keeps
its moment, like the plugin's downtimes, for the breaks and the starts. Nothing is sent because
of it (not chosen: the commands at once on the rise).

Negative: the indicator unavailable, unknown, not a number or gone; going back; jumping by more
than one; rising with no change in the read-back; a rise while control is off, and control
letting go before its next write. Each: nothing more written to the boiler, no crash, an entry
only for a restart."""

# The control tests' ``rig`` fixtures are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811
from __future__ import annotations

import logging
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import coordinator as coordinator_module
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.interface_restart import QUIET_S
from custom_components.vtherm_smart_boiler.core.journal import Entry, Kind

from .harness import analyse_now
from .test_alarms import register
from .test_control import (  # the rig fixtures come with them
    EXPECTED,
    HAND_BACK,
    START,
    Rig,
    options,
    rig,  # noqa: F401
    seed_stores,
    set_up,
    start,
    unit_of,
)
from .test_setup import STOPPED, _alive_key, _restart
from .test_websocket import Client, connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

INDICATOR = "sensor.gateway_reboot_count"  # a restart counter, as the OTGW firmware's
DAY = 86400.0


async def held(rig: Rig) -> None:
    """Control holds the boiler through the gateway; the indicator reads 3 restarts."""
    rig.hass.states.async_set(INDICATOR, "3")
    await start(rig, restart_entity=INDICATOR)
    await rig.advance(310)
    await rig.switch(True)
    await rig.advance(150)  # held: the start phase is over


async def show(rig: Rig, value: str | None) -> float:
    """The indicator shows ``value`` (``None``: the entity gone), as the device reports it,
    between two control steps; when."""
    if value is None:
        rig.hass.states.async_remove(INDICATOR)
    else:
        rig.hass.states.async_set(INDICATOR, value)
    await rig.hass.async_block_till_done()
    return dt_util.utcnow().timestamp()


def restarts(rig: Rig) -> list[Entry]:
    assert rig.entry is not None
    journal = rig.entry.runtime_data.journal
    return [entry for entry in journal.entries if entry.kind is Kind.INTERFACE_RESTART]


def kept(rig: Rig) -> list[float]:
    assert rig.entry is not None
    return list(rig.entry.runtime_data.interface_restarts)


async def test_a_restart_while_controlling_is_journaled_once_the_commands_went_out_again(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The counter rises with no change in the read-back (the gateway kept control's setpoint):
    nothing is sent because of it; at control's next write — its keep-alive — the journal
    gets the restart, with the seconds it took. Its moment is kept, and the analysis reads it."""
    await held(rig)
    calls = list(rig.gateway.calls)
    at = await show(rig, "4")
    assert rig.gateway.calls == calls  # nothing sent at the rise
    assert restarts(rig) == []  # waits for control's commands
    assert kept(rig) == [at]
    await rig.advance(40)
    sent = next(t for t in rig.gateway.times if t > at)  # the step before wrote at ``at``
    [entry] = restarts(rig)
    assert entry.at == at
    assert entry.duration == pytest.approx(sent - at)
    assert 0 < entry.duration <= 40
    written = [value for kind, value in rig.gateway.calls[len(calls) :] if kind == "setpoint"]
    assert set(written) == {EXPECTED}  # as before: no other value
    # The analysis reads the moment from its copy of the history.
    seen: dict[str, Any] = {}
    real = coordinator_module.analyse

    def spy(history: Any, *args: Any, **kwargs: Any) -> Any:
        seen["restarts"] = history.interface_restarts
        return real(history, *args, **kwargs)

    monkeypatch.setattr(coordinator_module, "analyse", spy)
    assert rig.entry is not None
    await analyse_now(rig.entry.runtime_data)
    assert seen["restarts"] == (at,)


async def test_a_restart_while_control_is_off_is_journaled_at_once_without_a_duration(
    rig: Rig,
) -> None:
    """Control configured but off: the restart is journaled at once, with no duration; nothing
    is written to the boiler; its moment is kept for the analyses all the same."""
    rig.hass.states.async_set(INDICATOR, "3")
    await start(rig, restart_entity=INDICATOR)
    await rig.advance(60)
    at = await show(rig, "4")
    [entry] = restarts(rig)
    assert (entry.at, entry.duration) == (at, None)
    assert kept(rig) == [at]
    await rig.advance(60)
    assert rig.gateway.calls == []


async def test_a_jump_and_a_value_going_back_are_one_restart(rig: Rig) -> None:
    """The counter jumps by more than one, then goes back (an old value sent again): one
    restart, one entry, one moment. A restart after the quiet is a new one."""
    await held(rig)
    calls = len(rig.gateway.calls)
    at = await show(rig, "6")
    await show(rig, "3")
    await show(rig, "6")
    assert len(rig.gateway.calls) == calls  # nothing sent at once
    await rig.advance(40)
    assert [entry.at for entry in restarts(rig)] == [at]
    assert kept(rig) == [at]
    await rig.advance(QUIET_S)
    again = await show(rig, "7")
    await rig.advance(40)
    assert [entry.at for entry in restarts(rig)] == [at, again]
    assert kept(rig) == [at, again]


@pytest.mark.parametrize("shown", ["unavailable", "unknown", "many", None])
async def test_an_indicator_not_known_shows_no_restart(rig: Rig, shown: str | None) -> None:
    """Unavailable, unknown, not a number or gone, and back with the value it had: no restart —
    its own outage is a trace for control, not an entry. Back with another value: the restart
    it made meanwhile, once."""
    await held(rig)
    calls = len(rig.gateway.calls)
    await show(rig, shown)
    await show(rig, "3")
    await rig.advance(40)
    assert restarts(rig) == []
    assert kept(rig) == []
    await show(rig, shown)
    at = await show(rig, "4")
    assert len(rig.gateway.calls) > calls  # control went on writing as before
    await rig.advance(40)
    assert [entry.at for entry in restarts(rig)] == [at]
    assert rig.state("sensor", "control_state").state == "heating"


async def test_control_letting_go_before_its_next_write_journals_no_duration(rig: Rig) -> None:
    """The restart waits for control's commands; control is switched off first: the hand-back
    is no command of control's — the restart is journaled without a duration."""
    await held(rig)
    at = await show(rig, "4")
    calls = len(rig.gateway.calls)
    await rig.switch(False)
    assert rig.gateway.calls[calls:] == HAND_BACK
    [entry] = restarts(rig)
    assert (entry.at, entry.duration) == (at, None)
    await rig.advance(60)
    assert len(restarts(rig)) == 1


async def test_an_unload_while_a_restart_waits_journals_it_before_the_stop(rig: Rig) -> None:
    """The entry unloads before control wrote again: the restart is journaled without a
    duration, in its place by time, before the stop."""
    await held(rig)
    at = await show(rig, "4")
    assert rig.entry is not None
    journal = rig.entry.runtime_data.journal
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    kinds = [entry.kind for entry in journal.entries]
    [entry] = [e for e in journal.entries if e.kind is Kind.INTERFACE_RESTART]
    assert (entry.at, entry.duration) == (at, None)
    assert kinds.index(Kind.INTERFACE_RESTART) < kinds.index(Kind.STOPPED)
    assert [e.at for e in journal.entries] == sorted(e.at for e in journal.entries)
    stored = rig.storage[f"{DOMAIN}.{rig.entry.entry_id}.journal"]["data"]["entries"]
    assert {"at": round(at, 1), "kind": "interface_restart"} in stored


async def test_the_moments_are_kept_through_a_reload(rig: Rig) -> None:
    """Kept like the downtimes: in the last-run record (written every ten minutes and at the
    stop) with a copy in the entry's store, and read back at the next start."""
    await held(rig)
    at = await show(rig, "4")
    await rig.advance(40)
    assert rig.entry is not None
    entry_id = rig.entry.entry_id
    assert await rig.hass.config_entries.async_unload(entry_id)
    await rig.hass.async_block_till_done()
    alive = rig.storage[f"{DOMAIN}.{entry_id}.alive"]["data"]
    main = rig.storage[f"{DOMAIN}.{entry_id}"]["data"]
    assert alive["interface_restarts"] == [at]
    assert main["interface_restarts"] == [at]
    assert await rig.hass.config_entries.async_setup(entry_id)
    await rig.hass.async_block_till_done()
    assert kept(rig) == [at]


@pytest.mark.parametrize(
    ("record", "main", "expected"),
    [
        # The last-run record's, the newest within the rolling history.
        ([STOPPED - 3600.0, STOPPED - 9 * DAY], [STOPPED - 60.0], [STOPPED - 3600.0]),
        # A record without them (written before I22.19) or damaged: the main store's copy.
        (None, [STOPPED - 60.0], [STOPPED - 60.0]),
        ("damaged", [STOPPED - 60.0], [STOPPED - 60.0]),
        # Neither readable: none. Items that are not a moment are left out.
        ("damaged", {"at": STOPPED}, []),
        ([STOPPED - 60.0, "x", None, True, float("nan")], None, [STOPPED - 60.0]),
    ],
)
async def test_the_moments_read_back_at_a_start(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
    record: object,
    main: object,
    expected: list[float],
) -> None:
    alive: dict[str, Any] = {"alive_at": STOPPED, "down": []}
    if record is not None:
        alive["interface_restarts"] = record
    stored: dict[str, Any] = {"monitoring_since": STOPPED - 30 * DAY}
    if main is not None:
        stored["interface_restarts"] = main
    entry = await _restart(
        hass, hass_storage, freezer, monkeypatch, alive={"data": alive}, main=stored
    )
    assert entry.runtime_data.interface_restarts == expected
    assert _alive_key(entry) in hass_storage


# --- W29: the count of the interface's restarts, for the user -----------------------------------
#
# The plan: plan-w29-gateway-health.md (W29.1, W29.4, "Tests"). The count is the user's alone:
# control reads none of it, and an error in it changes nothing control writes.

NOW = START.timestamp()
OTHER = "sensor.other_gateway_counter"
PLUGIN_LOGGER = "custom_components.vtherm_smart_boiler"


async def group(client: Client) -> dict[str, Any] | None:
    """The page's command: the group "The boiler's interface", or ``None`` where no restart
    indicator is followed."""
    reply = await client.ask("gateway")
    assert reply["success"] is True, reply
    assert isinstance(reply["result"]["at"], float | int)
    return reply["result"]["gateway"]


def facts_of(found: dict[str, Any] | None) -> dict[str, Any]:
    assert found is not None
    assert found["facts"] is not None
    return found["facts"]


def count_of(rig: Rig) -> Any:
    assert rig.entry is not None
    return rig.entry.runtime_data.interface_watch


def logged(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    """The plugin's warnings and errors so far."""
    return [
        record
        for record in caplog.records
        if record.name.startswith(PLUGIN_LOGGER) and record.levelno >= logging.WARNING
    ]


def says_null(record: dict[str, Any]) -> None:
    """The record holds the key, with ``null``: an answer, not a key left out."""
    assert "interface_watch" in record
    assert record["interface_watch"] is None


def watch_of(
    entity: str = INDICATOR,
    since: float = NOW - 3 * DAY,
    moments: tuple[float, ...] = (NOW - 7200.0, NOW - 3600.0),
) -> dict[str, Any]:
    """The count as the stores keep it."""
    return {
        "entity": entity,
        "since": since,
        "moments": list(moments),
        "last": moments[-1] if moments else None,
    }


async def seeded(
    rig: Rig,
    hass_storage: dict[str, Any],
    *,
    alive: dict[str, Any] | None,
    main: dict[str, Any] | None = None,
    control: dict[str, Any] | None = None,
    entry_options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    """The entry set up over the stores an earlier run left: ``alive`` the last-run record's
    keys beside its own (``None``: no record), ``main`` the main store's. By default control
    follows the indicator."""
    rig.hass.states.async_set(INDICATOR, "3")
    asked = {"restart_entity": INDICATOR} if control is None else control
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options=entry_options if entry_options is not None else options(rig.zones, **asked),
    )
    entry.add_to_hass(rig.hass)
    seed_stores(
        hass_storage, entry, {}, "0.2.2", **({"monitoring_since": NOW - 30 * DAY} | (main or {}))
    )
    if alive is not None:
        hass_storage[_alive_key(entry)] = {
            "version": 1,
            "key": _alive_key(entry),
            "data": {"alive_at": NOW - 600.0, "down": []} | alive,
        }
    await set_up(rig, entry)
    return entry


async def unloaded_records(rig: Rig) -> tuple[dict[str, Any], dict[str, Any]]:
    """The entry stopped: the last-run record and the main store as it leaves them."""
    assert rig.entry is not None
    entry_id = rig.entry.entry_id
    assert await rig.hass.config_entries.async_unload(entry_id)
    await rig.hass.async_block_till_done()
    return (
        rig.storage[f"{DOMAIN}.{entry_id}.alive"]["data"],
        rig.storage[f"{DOMAIN}.{entry_id}"]["data"],
    )


async def set_up_again(rig: Rig) -> None:
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_setup(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)


async def reconfigure(rig: Rig, **control: Any) -> None:
    """The control section changed in the options (as the form saves it): ``None`` takes a key
    away. The entry reloads."""
    assert rig.entry is not None
    section = {
        key: value
        for key, value in ({**rig.entry.options["control"], **control}).items()
        if value is not None
    }
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, "control": section}
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)


# --- the count follows each restart shown ---


async def test_the_count_follows_each_restart_the_indicator_shows(
    rig: Rig, hass_ws_client: Any
) -> None:
    """The first change is counted; the next once ten minutes have passed since the last one
    counted. The group's facts are the plan's: both counts, the last restart, since when."""
    await held(rig)
    client = await connect(rig.hass, hass_ws_client)
    found = await group(client)
    assert found is not None
    assert found["state"] == "ok"
    assert (found["readings"], found["lists"]) == ([], {})
    facts = facts_of(found)
    assert set(facts) == {"restarts_24h", "restarts_7d", "more", "last_restart", "since"}
    assert (facts["restarts_24h"], facts["restarts_7d"], facts["more"]) == (0, 0, False)
    assert facts["last_restart"] is None
    assert facts["since"] == pytest.approx(NOW, abs=120)  # followed from the unit's start
    first = await show(rig, "4")
    await rig.advance(30)
    facts = facts_of(await group(client))
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (1, 1)
    assert facts["last_restart"] == pytest.approx(first, abs=1)
    await rig.advance(QUIET_S)
    second = await show(rig, "5")
    await rig.advance(30)
    facts = facts_of(await group(client))
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (2, 2)
    assert facts["last_restart"] == pytest.approx(second, abs=1)
    assert count_of(rig).moments == pytest.approx((first, second), abs=1)


async def test_a_change_every_six_minutes_is_counted_every_second_time_and_journaled_once(
    rig: Rig, hass_ws_client: Any
) -> None:
    """The journal's quiet slides with each change (one entry, one moment for the analyses);
    the count's runs from the last restart counted: of seven changes, six minutes apart, four
    count. The last restart is the seventh."""
    await held(rig)
    client = await connect(rig.hass, hass_ws_client)
    moments = []
    for k in range(7):
        moments.append(await show(rig, str(4 + k)))
        await rig.advance(6 * 60)
    facts = facts_of(await group(client))
    assert facts["restarts_24h"] == 4
    assert facts["last_restart"] == pytest.approx(moments[-1], abs=1)
    assert [entry.at for entry in restarts(rig)] == [moments[0]]
    assert kept(rig) == [moments[0]]
    assert unit_of(rig).restart_count_failing is False


@pytest.mark.parametrize("shown", ["unavailable", "unknown", "many", "nan", None])
async def test_an_indicator_not_known_is_unavailable_never_nought(
    rig: Rig, hass_ws_client: Any, shown: str | None
) -> None:
    """Unavailable, unknown, a text, NaN or gone: the state is unavailable and the two counts
    are not known — never 0, whatever was counted before. Back with the value it had, the
    count is what it was."""
    await held(rig)
    client = await connect(rig.hass, hass_ws_client)
    await show(rig, "4")
    await rig.advance(30)
    assert facts_of(await group(client))["restarts_24h"] == 1
    await show(rig, shown)
    await rig.advance(30)
    found = await group(client)
    assert found is not None
    assert found["state"] == "unavailable"
    facts = facts_of(found)
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (None, None)
    assert isinstance(facts["more"], bool)
    assert any(note["code"] == "counted_since" for note in found["notes"])  # always, then
    await show(rig, "4")
    await rig.advance(30)
    found = await group(client)
    assert found is not None
    assert found["state"] == "ok"
    assert facts_of(found)["restarts_24h"] == 1


@pytest.mark.parametrize("shown", [["unavailable", "3"], ["many", "3"], ["nan", "3"], ["99", "3"]])
async def test_a_wrong_reading_writes_nothing_because_of_the_count(
    rig: Rig, hass_ws_client: Any, shown: list[str]
) -> None:
    """The indicator unavailable, a text, NaN, or jumping and going back: control goes on as
    before — only its own setpoint, no hand-back, no step aside —, and the count says what the
    readings showed: a jump is one restart, the rest none."""
    await held(rig)
    client = await connect(rig.hass, hass_ws_client)
    for value in shown:
        await show(rig, value)
    await rig.advance(120)
    assert set(rig.gateway.setpoints()) == {EXPECTED}
    assert rig.state("sensor", "control_state").state == "heating"
    facts = facts_of(await group(client))
    assert facts["restarts_24h"] == (1 if shown[0] == "99" else 0)


async def test_swapping_the_indicator_for_another_begins_the_count_anew(
    rig: Rig, hass_ws_client: Any
) -> None:
    """Another indicator picked: counted from now, with nothing of the old one's; the old
    one's own changes count no more. Nothing is written because of the swap."""
    await held(rig)
    await show(rig, "4")
    await rig.advance(30)
    before = count_of(rig)
    assert len(before.moments) == 1
    rig.hass.states.async_set(OTHER, "10")
    await reconfigure(rig, restart_entity=OTHER)
    written = len(rig.gateway.calls)  # the reload's own hand-back is before this
    await rig.advance(60)
    client = await connect(rig.hass, hass_ws_client)
    facts = facts_of(await group(client))
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (0, 0)
    assert facts["since"] > before.since
    assert count_of(rig).entity == OTHER
    await show(rig, "5")  # the old one moves: no restart of the new one
    await rig.advance(30)
    assert facts_of(await group(client))["restarts_24h"] == 0
    rig.hass.states.async_set(OTHER, "11")
    await rig.advance(30)
    assert facts_of(await group(client))["restarts_24h"] == 1
    # Nothing written because of the swap: control's own setpoint, and no step aside.
    assert {v for kind, v in rig.gateway.calls[written:] if kind == "setpoint"} <= {EXPECTED}


async def test_taking_the_indicator_away_empties_the_count_and_it_begins_anew_when_set_again(
    rig: Rig, hass_ws_client: Any
) -> None:
    await held(rig)
    client = await connect(rig.hass, hass_ws_client)
    await show(rig, "4")
    await rig.advance(30)
    assert facts_of(await group(client))["restarts_24h"] == 1
    await reconfigure(rig, restart_entity=None)
    await rig.advance(60)
    assert await group(client) is None  # no indicator: no group
    assert count_of(rig) is None
    alive, main = await unloaded_records(rig)
    assert "interface_watch" in alive
    assert alive["interface_watch"] is None
    assert main["interface_watch"] is None
    await reconfigure(rig, restart_entity=INDICATOR)  # the entry is unloaded: set it up
    await set_up_again(rig)
    await rig.advance(60)
    facts = facts_of(await group(client))
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (0, 0)  # the old count is gone


# --- the count through a reload, a crash, a rename ---


async def test_the_count_is_kept_in_the_last_run_record_and_the_main_store(
    rig: Rig, hass_ws_client: Any
) -> None:
    """Stored as ``interface_watch`` in the last-run record with a copy in the main store, and
    read back at the next start with its start, its moments and its last restart."""
    await held(rig)
    before_since = count_of(rig).since
    at = await show(rig, "4")
    await rig.advance(30)
    alive, main = await unloaded_records(rig)
    for record in (alive, main):
        stored = record["interface_watch"]
        assert stored["entity"] == INDICATOR
        assert stored["since"] == pytest.approx(before_since)
        assert stored["moments"] == pytest.approx([at], abs=1)
        assert stored["last"] == pytest.approx(at, abs=1)
    await set_up_again(rig)
    client = await connect(rig.hass, hass_ws_client)
    facts = facts_of(await group(client))
    assert facts["restarts_24h"] == 1
    assert facts["last_restart"] == pytest.approx(at, abs=1)
    assert facts["since"] == pytest.approx(before_since)  # not begun again


async def test_a_renamed_indicator_keeps_its_count(rig: Rig, hass_ws_client: Any) -> None:
    """The user renames the entity: the plugin follows it into its options, and it is the same
    indicator — its count goes on under the new ID."""
    register(rig, INDICATOR, "fake_gateway")
    await held(rig)
    at = await show(rig, "4")
    await rig.advance(30)
    new = "sensor.gateway_restarts_renamed"
    er.async_get(rig.hass).async_update_entity(INDICATOR, new_entity_id=new)
    rig.hass.states.async_remove(INDICATOR)
    rig.hass.states.async_set(new, "4")
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(60)
    assert rig.entry is not None
    assert rig.entry.options["control"]["restart_entity"] == new
    assert count_of(rig).entity == new
    client = await connect(rig.hass, hass_ws_client)
    facts = facts_of(await group(client))
    assert facts["restarts_24h"] == 1
    assert facts["last_restart"] == pytest.approx(at, abs=1)


WATCH_CASES = [
    pytest.param(watch_of(moments=(NOW - 100.0,)), watch_of(), "record", id="record first"),
    pytest.param("no key", watch_of(), "main", id="record without the key, main's copy"),
    pytest.param("no record", watch_of(), "main", id="no record at all, main's copy"),
    pytest.param("damaged", watch_of(), "main", id="record damaged, main's copy"),
    pytest.param([1.0, 2.0], watch_of(), "main", id="record a list, main's copy"),
    pytest.param(True, watch_of(), "main", id="record a flag, main's copy"),
    pytest.param(12.0, watch_of(), "main", id="record a number, main's copy"),
    pytest.param(
        {"entity": INDICATOR, "moments": []}, watch_of(), "main", id="record without since"
    ),
    pytest.param(
        {"entity": INDICATOR, "since": float("nan"), "moments": []},
        watch_of(),
        "main",
        id="record with since NaN",
    ),
    pytest.param(None, watch_of(), "fresh", id="record null: an answer, the older copy stays"),
    pytest.param("damaged", "damaged", "fresh", id="both damaged"),
    pytest.param("no key", "no key", "fresh", id="neither has it"),
    pytest.param("no record", None, "fresh", id="no record, main null"),
    pytest.param(
        watch_of(entity=OTHER), watch_of(entity=OTHER), "fresh", id="of another indicator: anew"
    ),
]


@pytest.mark.parametrize(("record", "main", "expected"), WATCH_CASES)
async def test_the_count_read_back_at_a_start(
    rig: Rig,
    hass_storage: dict[str, Any],
    record: object,
    main: object,
    expected: str,
) -> None:
    """A restart of Home Assistant or a crash (the last-run record is the last periodic write):
    the record's count first; where it is missing, has no such key or is damaged, the main
    store's copy; where neither can be read, none and it begins anew from now. A record saying
    ``null`` is an answer: the main store's older copy never comes back over it. A count of
    another indicator is never taken."""
    alive: dict[str, Any] | None
    if record == "no record":
        alive = None
    elif record == "no key":
        alive = {}
    else:
        alive = {"interface_watch": record}
    stored_main: dict[str, Any] = {} if main == "no key" else {"interface_watch": main}
    entry = await seeded(rig, hass_storage, alive=alive, main=stored_main)
    count = entry.runtime_data.interface_watch
    assert count is not None  # the indicator is followed
    assert count.entity == INDICATOR
    if expected == "fresh":
        assert (count.moments, count.last) == ((), None)
        assert count.since == pytest.approx(NOW, abs=120)
    else:
        wanted = watch_of(moments=(NOW - 100.0,)) if expected == "record" else main
        assert isinstance(wanted, dict)
        assert list(count.moments) == wanted["moments"]
        assert count.since == wanted["since"]
        assert count.last == wanted["last"]


async def test_the_count_loads_as_none_where_the_options_have_no_control(
    rig: Rig, hass_storage: dict[str, Any], hass_ws_client: Any
) -> None:
    """The trap: a record holding a count, but no control in the options (control taken out,
    or an installation that only watches): the count is none — never one followed that nothing
    runs — the page's group is none, and the record leaves ``null`` behind."""
    no_control = options(rig.zones)
    del no_control["control"]
    entry = await seeded(
        rig,
        hass_storage,
        alive={"interface_watch": watch_of()},
        main={"interface_watch": watch_of()},
        entry_options=no_control,
    )
    assert entry.runtime_data.interface_watch is None
    client = await connect(rig.hass, hass_ws_client)
    assert await group(client) is None
    alive, main = await unloaded_records(rig)
    assert alive["interface_watch"] is None
    assert main["interface_watch"] is None


async def test_the_count_is_none_where_control_follows_no_indicator(
    rig: Rig, hass_storage: dict[str, Any], hass_ws_client: Any
) -> None:
    """Control configured but no restart indicator picked: a stored count is not kept, none is
    followed, and the record leaves ``null``."""
    entry = await seeded(
        rig,
        hass_storage,
        alive={"interface_watch": watch_of()},
        main={"interface_watch": watch_of()},
        control={},
    )
    assert entry.runtime_data.interface_watch is None
    client = await connect(rig.hass, hass_ws_client)
    assert await group(client) is None
    alive, _main = await unloaded_records(rig)
    assert alive["interface_watch"] is None


async def test_a_count_of_another_indicator_is_not_taken_over(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The stores hold the count of an indicator the options no longer name: the new one is
    counted from now, with none of the old one's moments."""
    entry = await seeded(rig, hass_storage, alive={"interface_watch": watch_of(entity=OTHER)})
    count = entry.runtime_data.interface_watch
    assert (count.entity, count.moments) == (INDICATOR, ())
    assert count.since == pytest.approx(NOW, abs=120)


# --- an error in the count never disturbs control ---


async def lost_command_with_a_trace(rig: Rig, indicator: str, calls: int) -> None:
    """The indicator shows a restart and the gateway lost control's override (the plan's
    fall-back with a trace): control writes it again."""
    if indicator == "uptime":
        rig.hass.states.async_set(
            INDICATOR, "12", {"unit_of_measurement": "s", "device_class": "duration"}
        )
    else:
        rig.hass.states.async_set(INDICATOR, "4")
    rig.gateway.override = None
    await rig.advance(10)
    assert rig.gateway.setpoints()[calls:] == [EXPECTED]  # sent again at once


@pytest.mark.parametrize("indicator", ["counter", "uptime"])
@pytest.mark.parametrize("broken", ["none", "count", "follow", "count_and_drop"])
async def test_an_error_in_the_count_leaves_control_as_it_was(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    indicator: str,
    broken: str,
) -> None:
    """The plan's case: the count raises at each change (or from the unit's start, or the count
    cannot even be dropped). The restart is handled as before — the lost command sent again at
    once, with the trace, the verdict on a later fall-back without one the same, no hand-back,
    no alarm, nothing written but control's own setpoint —, journaled with its seconds, its
    moment kept for the analyses. ``none`` is the version before: the same assertions."""
    from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator

    attributes = (
        {"unit_of_measurement": "s", "device_class": "duration"} if indicator == "uptime" else {}
    )
    rig.hass.states.async_set(INDICATOR, "5000" if indicator == "uptime" else "3", attributes)

    def boom(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("the count is broken")

    if broken in ("count", "count_and_drop"):
        monkeypatch.setattr(SmartBoilerCoordinator, "count_interface_restart", boom)
    if broken == "follow":
        monkeypatch.setattr(SmartBoilerCoordinator, "follow_restart_count", boom)
    if broken == "count_and_drop":
        monkeypatch.setattr(SmartBoilerCoordinator, "drop_restart_count", boom)
    await start(rig, restart_entity=INDICATOR)
    await rig.advance(310)
    await rig.switch(True)
    await rig.advance(150)  # held: the start phase is over
    calls = len(rig.gateway.setpoints())
    at = dt_util.utcnow().timestamp()
    await lost_command_with_a_trace(rig, indicator, calls)
    guard = unit_of(rig)._session.loop.setpoint
    assert guard.fallbacks == ()  # a lost command with a trace primes nothing
    await rig.advance(600)
    rig.gateway.override = None  # again, now with no trace
    await rig.advance(10)
    assert unit_of(rig)._session.loop.setpoint.rewritten_at is None  # only the first such
    assert set(rig.gateway.setpoints()) == {EXPECTED}  # never a hand-back, never another value
    assert ("ch", False) not in rig.gateway.calls
    assert rig.state("sensor", "control_state").state == "heating"
    for alarm in ("hand_back_failed", "outside_change", "write_ignored", "commands_lost"):
        assert rig.state("binary_sensor", f"alarm_{alarm}").state == "off", alarm
    [entry] = restarts(rig)  # the journal, as without the error
    assert entry.at == pytest.approx(at, abs=10)
    assert entry.duration is not None
    assert len(kept(rig)) == 1  # the moment for the analyses
    assert unit_of(rig).restart_count_failing is (broken != "none")


async def test_an_error_in_the_count_is_logged_once_and_the_count_is_not_known_meanwhile(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    hass_ws_client: Any,
) -> None:
    """The count raises at each change: one log line for the run of failures, however many
    changes; the group's state and facts are none (B8) until a restart is counted again —
    then it begins anew from that restart, and a count that lacks one never comes back."""
    from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator

    caplog.set_level(logging.WARNING)
    await held(rig)
    client = await connect(rig.hass, hass_ws_client)
    original = SmartBoilerCoordinator.count_interface_restart

    def boom(self: Any, at: float) -> None:
        raise RuntimeError("the count is broken")

    monkeypatch.setattr(SmartBoilerCoordinator, "count_interface_restart", boom)
    before = len(logged(caplog))
    for value in ("4", "5", "6"):
        await show(rig, value)
        await rig.advance(QUIET_S)
    assert len(logged(caplog)) - before == 1  # once per run of failures
    assert unit_of(rig).restart_count_failing is True
    found = await group(client)
    assert found is not None
    assert (found["state"], found["facts"]) == (None, None)
    assert (found["readings"], found["lists"]) == ([], {})
    assert count_of(rig) is None  # the count that lacks restarts is not kept
    # Counted again: from that restart on, as new.
    monkeypatch.setattr(SmartBoilerCoordinator, "count_interface_restart", original)
    at = await show(rig, "7")
    await rig.advance(30)
    assert unit_of(rig).restart_count_failing is False
    found = await group(client)
    assert found is not None
    assert found["state"] == "ok"
    facts = facts_of(found)
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (1, 1)
    assert facts["since"] == pytest.approx(at, abs=2)
    assert facts["last_restart"] == pytest.approx(at, abs=2)
    # A new run of failures is logged once more.
    monkeypatch.setattr(SmartBoilerCoordinator, "count_interface_restart", boom)
    await rig.advance(QUIET_S)
    await show(rig, "8")
    await rig.advance(QUIET_S)
    await show(rig, "9")
    await rig.advance(30)
    assert len(logged(caplog)) - before == 2


async def test_the_count_is_stored_as_null_after_an_error_and_not_brought_back(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any
) -> None:
    """After an error in the count the records say ``null`` — an answer, so the older copy of
    the main store cannot come back over it — and the next start counts anew."""
    from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator

    await held(rig)
    await show(rig, "4")  # counted
    await rig.advance(30)

    def boom(self: Any, at: float) -> None:
        raise RuntimeError("the count is broken")

    monkeypatch.setattr(SmartBoilerCoordinator, "count_interface_restart", boom)
    await rig.advance(QUIET_S)
    await show(rig, "5")
    await rig.advance(30)
    alive, main = await unloaded_records(rig)
    says_null(alive)
    says_null(main)
    assert isinstance(alive["interface_restarts"], list)  # the rest of the record is saved
    assert alive["alive_at"] > 0
    assert main["down"] == alive["down"]
    await set_up_again(rig)
    client = await connect(rig.hass, hass_ws_client)
    facts = facts_of(await group(client))
    assert (facts["restarts_24h"], facts["restarts_7d"]) == (0, 0)  # begun anew, no older copy


async def test_an_error_storing_the_count_leaves_the_rest_of_the_record_and_logs_once(
    rig: Rig, caplog: pytest.LogCaptureFixture
) -> None:
    """The count cannot be put into the stores (here: it is no count): ``null`` is stored for it,
    never the key left out, one log line for the run of failures, and the last-run record and
    the main store are otherwise saved as ever."""
    caplog.set_level(logging.WARNING)
    await held(rig)
    await show(rig, "4")
    await rig.advance(30)
    assert rig.entry is not None
    rig.entry.runtime_data.interface_watch = object()
    before = len([r for r in logged(caplog) if r.exc_info])
    alive, main = await unloaded_records(rig)
    says_null(alive)
    says_null(main)
    assert alive["alive_at"] > 0
    assert alive["interface_restarts"] == pytest.approx(main["interface_restarts"])
    assert len(alive["interface_restarts"]) == 1
    assert len([r for r in logged(caplog) if r.exc_info]) - before == 1


@pytest.mark.parametrize("broken", ["follow", "count_and_follow"])
async def test_an_error_following_the_indicator_at_the_start_leaves_control_running(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hass_ws_client: Any, broken: str
) -> None:
    """The unit's start cannot follow the indicator: control starts and heats all the same,
    and the page's group has no state and no facts."""
    from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator

    def boom(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("the count is broken")

    monkeypatch.setattr(SmartBoilerCoordinator, "follow_restart_count", boom)
    if broken == "count_and_follow":
        monkeypatch.setattr(SmartBoilerCoordinator, "count_interface_restart", boom)
    await held(rig)
    assert set(rig.gateway.setpoints()) == {EXPECTED}
    assert rig.state("sensor", "control_state").state == "heating"
    assert unit_of(rig).restart_count_failing is True
    client = await connect(rig.hass, hass_ws_client)
    found = await group(client)
    assert found is not None
    assert (found["state"], found["facts"]) == (None, None)
    await show(rig, "4")
    await rig.advance(40)
    assert set(rig.gateway.setpoints()) == {EXPECTED}
    assert [entry.at for entry in restarts(rig)] != []  # still journaled


async def test_an_error_reading_the_stored_count_leaves_the_rest_of_the_record_read(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """Of another shape than a count — a list, a text, a flag — in both stores: the count is
    left out and begins anew, and the restarts kept for the analyses are read as ever."""
    entry = await seeded(
        rig,
        hass_storage,
        alive={"interface_watch": ["x"], "interface_restarts": [NOW - 60.0]},
        main={"interface_watch": True, "interface_restarts": [NOW - 120.0]},
    )
    assert entry.runtime_data.interface_restarts == [NOW - 60.0]
    count = entry.runtime_data.interface_watch
    assert (count.entity, count.moments) == (INDICATOR, ())
    assert unit_of(rig).restart_count_failing is False
