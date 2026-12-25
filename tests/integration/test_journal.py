"""The plugin's journal (``docs/en/development/plans/plan-i10-boiler-page.md``, I10.6), in Home
Assistant: control taken and handed back, the heat call and the water, an alarm, the settings
saved from the page and from the settings, the plugin's starts and stops — kept in its own store
across a reload and removed with the entry, read by the page through
``vtherm_smart_boiler/journal``."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.helpers.issue_registry import async_get as issue_registry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.journal import entry_to_stored

from .test_control import (  # the rig fixture comes with them
    EXPECTED,
    HAND_BACK,
    Rig,
    rig,  # noqa: F401
    start,
)
from .test_websocket import Client, connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def journal(client: Client, **fields: Any) -> list[dict[str, Any]]:
    reply = await client.ask("journal", **fields)
    assert reply["success"] is True
    assert (reply["result"]["days"], reply["result"]["max"]) == (14, 2000)
    entries: list[dict[str, Any]] = reply["result"]["entries"]
    assert [e["at"] for e in entries] == sorted(e["at"] for e in entries)
    return entries


def kinds(entries: list[dict[str, Any]]) -> list[str]:
    return [entry["kind"] for entry in entries]


async def test_control_taken_heating_and_handed_back(rig: Rig, hass_ws_client: Any) -> None:
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    assert kinds(await journal(client)) == ["started"]

    await rig.switch(True)
    await rig.advance(60)
    entries = await journal(client)
    took = next(e for e in entries if e["kind"] == "took_over")
    call = next(e for e in entries if e["kind"] == "call_on")
    water = next(e for e in entries if e["kind"] == "water")
    assert "demand" in call["reasons"]
    assert water["value"] == EXPECTED
    assert "previous" not in water  # the first water of the session
    assert took["at"] <= call["at"]

    await rig.switch(False)
    entries = await journal(client)
    back = next(e for e in entries if e["kind"] == "handed_back")
    assert back["reasons"] == ["control_off"]
    assert {"kind": "call_off", "at": back["at"], "reasons": ["not_controlling"]} in entries
    # From a moment on, only what came after it.
    assert kinds(await journal(client, since=back["at"])) == ["handed_back", "call_off"]


async def test_a_reload_under_control_journals_the_hand_back_and_the_takeover(
    rig: Rig, hass_ws_client: Any
) -> None:
    """J4 I10.10, F18 (B1, B3, a page's save): the unload hands the boiler back before the
    stop, and the start takes it again — both journaled, around "stopped" and "started"."""
    await start(rig)
    await rig.switch(True)
    await rig.advance(60)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    client = await connect(rig.hass, hass_ws_client)
    entries = await journal(client)
    stop = kinds(entries).index("stopped")
    assert kinds(entries)[stop - 1 : stop + 3] == [
        "handed_back", "stopped", "started", "took_over",
    ]  # fmt: skip
    assert "reasons" not in entries[stop - 1]  # the stop's own: the next entry says why
    assert "water" in kinds(entries)[stop + 3 :]
    # I20.5: the stop and the start say why: a reload.
    assert (entries[stop]["cause"], entries[stop + 1]["cause"]) == ("reload", "reload")


async def test_home_assistant_stopping_under_control_journals_the_hand_back(rig: Rig) -> None:
    """The hand-back runs as a shutdown job, before the stop event that journals the stop —
    I20.5: Home Assistant stopping, as its cause."""
    from custom_components.vtherm_smart_boiler.core.journal import Cause, Kind

    await start(rig)
    await rig.switch(True)
    await rig.advance(60)
    assert rig.entry is not None
    journal = rig.entry.runtime_data.journal
    await rig.hass.async_stop()
    assert [e.kind for e in journal.entries][-2:] == [Kind.HANDED_BACK, Kind.STOPPED]
    assert journal.entries[-1].cause == Cause.HOME_ASSISTANT


@pytest.mark.parametrize("what", ["lowest_water_found", "probe_not_followed"])
async def test_what_a_probe_found_is_journaled_until_the_stop_and_never_after_it(
    rig: Rig, what: str
) -> None:
    """W32: the stop ends the run's journal; a probe that ends late adds nothing behind it."""
    from custom_components.vtherm_smart_boiler.core.journal import Kind

    await start(rig)
    assert rig.entry is not None
    journal = rig.entry.runtime_data.journal
    now = rig.freezer.time_to_freeze.timestamp()
    getattr(journal, what)(now, 38.0, 30.0)
    entry = journal.entries[-1]
    assert (entry.kind, entry.value, entry.previous) == (Kind(what), 38.0, 30.0)
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    before = list(journal.entries)
    assert before[-1].kind == Kind.STOPPED
    getattr(journal, what)(now + 1.0, 39.0, 31.0)
    assert list(journal.entries) == before


async def test_a_building_value_reset_or_restored_after_the_stop_is_not_journaled(
    rig: Rig,
) -> None:
    """W34: both are journaled while the run lasts, the value and who pressed with them; one that
    comes late adds nothing behind the stop."""
    from custom_components.vtherm_smart_boiler.core.journal import Kind

    await start(rig)
    assert rig.entry is not None
    journal = rig.entry.runtime_data.journal
    now = rig.freezer.time_to_freeze.timestamp()
    journal.building_reset(now, "loss_coefficient", 0.2, "a-user")
    journal.building_restored(now, "loss_coefficient", None)
    reset, restored = list(journal.entries)[-2:]
    assert (reset.kind, reset.value, reset.user) == (Kind.BUILDING_RESET, 0.2, "a-user")
    assert (restored.kind, restored.user) == (Kind.BUILDING_RESTORED, None)
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    before = list(journal.entries)
    assert before[-1].kind == Kind.STOPPED
    journal.building_reset(now + 1.0, "loss_coefficient", 0.3, "a-user")
    journal.building_restored(now + 1.0, "loss_coefficient", "a-user")
    assert list(journal.entries) == before


async def pressure_low(rig: Rig) -> None:
    """The pressure below the "add water" level: its alarm on after five minutes."""
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    from .harness import FakeBoiler
    from .test_control import SIGNALS, add_entry, options

    rig.boiler = FakeBoiler(rig.hass, (*SIGNALS, Signal.PRESSURE))
    rig.boiler.set(Signal.PRESSURE, 1.5)
    rig.live()
    entry_options = options(rig.zones)
    entry_options["signals"][Signal.PRESSURE.value] = rig.boiler.entity(Signal.PRESSURE)
    entry_options["monitor"] = entry_options.get("monitor", {}) | {"add_water_below": 0.8}
    entry = add_entry(rig, entry_options)
    assert await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done()
    rig.entry = entry
    rig.boiler.set(Signal.PRESSURE, 0.5)
    await rig.advance(400)
    assert rig.state("binary_sensor", "alarm_pressure_low").state == "on"


PRESSURE = "alarm_pressure_low"


async def test_a_reload_ends_the_alarms_on_and_opens_them_again_still_on(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """I20.5: the stop ends each alarm still on — "the plugin stopped", how long it lasted —
    before the stop; after the start, an alarm still on is journaled again "still on after the
    restart", with when it first came on, read back from the store; its end then counts from
    there. The monitor judges anew after a reload (the pressure's alarm waits again), so the
    alarm is held on here as the journal sees it."""
    from dataclasses import replace

    from custom_components.vtherm_smart_boiler import journal as journal_module
    from custom_components.vtherm_smart_boiler.core.journal import STILL_ON, Ended, Kind

    await pressure_low(rig)
    assert rig.entry is not None
    entries = rig.entry.runtime_data.journal.entries
    raised = next(e for e in entries if e.kind is Kind.ALARM_ON and e.subject == PRESSURE)
    assert raised.cause is None
    real = journal_module.observed

    def held_on(coordinator: Any) -> Any:
        seen = real(coordinator)
        return replace(seen, alarms={**seen.alarms, PRESSURE: "warning"})

    monkeypatch.setattr(journal_module, "observed", held_on)
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    entries = rig.entry.runtime_data.journal.entries
    stop = [e.kind for e in entries].index(Kind.STOPPED)
    end = entries[stop - 1]
    assert (end.kind, end.subject, end.cause) == (Kind.ALARM_OFF, PRESSURE, Ended.STOPPED)
    assert end.duration == pytest.approx(end.at - raised.at, abs=1)
    assert (entries[stop + 1].kind, entries[stop + 1].cause) == (Kind.STARTED, "reload")
    again = [e for e in entries[stop + 1 :] if e.subject == PRESSURE]
    assert [(e.kind, e.cause, e.level) for e in again] == [(Kind.ALARM_ON, STILL_ON, "warning")]
    assert again[0].since == pytest.approx(raised.at, abs=0.1)

    monkeypatch.setattr(journal_module, "observed", real)  # the monitor's own: clear
    await rig.advance(60)
    ends = [e for e in rig.entry.runtime_data.journal.entries if e.kind is Kind.ALARM_OFF]
    assert (ends[-1].subject, ends[-1].cause) == (PRESSURE, Ended.CLEARED)
    assert ends[-1].duration == pytest.approx(ends[-1].at - raised.at, abs=1)


async def test_home_assistant_stopping_ends_the_alarms_on(rig: Rig) -> None:
    from custom_components.vtherm_smart_boiler.core.journal import Cause, Ended, Kind

    await pressure_low(rig)
    assert rig.entry is not None
    journal = rig.entry.runtime_data.journal
    await rig.hass.async_stop()
    end, stop = journal.entries[-2:]
    assert (end.kind, end.subject, end.cause) == (Kind.ALARM_OFF, PRESSURE, Ended.STOPPED)
    assert (stop.kind, stop.cause) == (Kind.STOPPED, Cause.HOME_ASSISTANT)


async def test_a_new_version_starts_as_an_update(rig: Rig) -> None:
    """I20.5: the store keeps the plugin's version; a start under another one is an update."""
    from custom_components.vtherm_smart_boiler.core.journal import Cause

    await start(rig)
    entry = rig.entry
    assert entry is not None
    key = f"{DOMAIN}.{entry.entry_id}.journal"
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await rig.hass.async_block_till_done()
    data = rig.storage[key]["data"]
    assert isinstance(data["plugin"], str)
    data["plugin"] = "0.0.1"
    assert await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert entry.runtime_data.journal.entries[-1].cause == Cause.UPDATE


async def test_a_hand_back_still_owed_at_the_stop_is_journaled_as_not_confirmed(rig: Rig) -> None:
    """The gateway gone at the unload: the hand-back stays owed (a repair issue says so), and
    the journal never says it was made — it says it is not confirmed yet, so the stop leaves a
    trace beside its issue."""
    from custom_components.vtherm_smart_boiler.core.journal import Kind

    await start(rig)
    await rig.switch(True)
    await rig.advance(60)
    assert rig.entry is not None
    journal = rig.entry.runtime_data.journal
    rig.hass.services.async_remove("opentherm_gw", "set_control_setpoint")
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert issue_registry(rig.hass).async_get_issue(DOMAIN, f"hand_back_owed_{rig.entry.entry_id}")
    assert [e.kind for e in journal.entries][-2:] == [Kind.HAND_BACK_UNCONFIRMED, Kind.STOPPED]
    assert Kind.HANDED_BACK not in [e.kind for e in journal.entries]


async def test_a_hand_back_owed_from_before_the_stop_is_not_journaled_at_it(rig: Rig) -> None:
    """Negative: control no longer held the boiler when the stop came — its hand-back was made
    and journaled before — so the stop journals no hand-back of either kind."""
    from custom_components.vtherm_smart_boiler.core.journal import Kind

    await start(rig)
    await rig.switch(True)
    await rig.advance(60)
    await rig.switch(False)
    await rig.advance(60)
    assert rig.entry is not None
    journal = rig.entry.runtime_data.journal
    made = [e.kind for e in journal.entries].count(Kind.HANDED_BACK)
    assert made == 1
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    kinds_now = [e.kind for e in journal.entries]
    assert kinds_now[-1] == Kind.STOPPED
    assert kinds_now.count(Kind.HANDED_BACK) == made
    assert Kind.HAND_BACK_UNCONFIRMED not in kinds_now


async def test_a_journal_that_cannot_be_written_at_the_unload_stops_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """I10.10's scope check, gap 2 (a): the journal written at the unload fails — a store that
    cannot be saved — and the unload goes on: the hand-back made first, the platforms unloaded,
    nothing left running."""
    from homeassistant.config_entries import ConfigEntryState

    await start(rig)
    await rig.switch(True)
    await rig.advance(60)
    entry = rig.entry
    assert entry is not None

    async def fail() -> None:
        raise OSError("the store cannot be written")

    monkeypatch.setattr(entry.runtime_data.journal, "async_stop", fail)
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert rig.gateway.calls[-3:] == HAND_BACK
    count = len(rig.gateway.calls)
    await rig.advance(300)
    assert len(rig.gateway.calls) == count  # no control clock left running


async def test_a_journal_failing_at_a_settings_save_does_not_stop_the_save(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Gap 2 (d): the journal's note of a settings save fails; the save reloads the entry all
    the same, with what was saved."""
    from homeassistant.config_entries import ConfigEntryState

    await start(rig)
    entry = rig.entry
    assert entry is not None
    old = entry.runtime_data

    def fail(_changed: Any) -> None:
        raise RuntimeError("the journal failed")

    monkeypatch.setattr(old.journal, "settings_saved", fail)
    control = dict(entry.options["control"])
    control["curve"] = {**control["curve"], "slope": 1.05}
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "control": control})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data is not old  # reloaded
    assert entry.runtime_data.options["control"]["curve"]["slope"] == 1.05


async def test_an_alarm_raised_is_journaled(rig: Rig, hass_ws_client: Any) -> None:
    await start(rig)
    rig.hass.services.async_remove("opentherm_gw", "set_control_setpoint")
    await rig.switch(True)
    client = await connect(rig.hass, hass_ws_client)
    raised = [e for e in await journal(client) if e["kind"] == "alarm_on"]
    assert {"subject": "alarm_write_failed", "level": "alarm"}.items() <= raised[0].items()


async def test_the_settings_saved_from_the_page_then_from_the_settings(
    rig: Rig, hass_ws_client: Any
) -> None:
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    entry = rig.entry
    assert entry is not None

    reply = await client.ask("curve/save", slope=1.1, shift=1.5)
    assert reply["result"]["saved"] is True
    await rig.hass.async_block_till_done(wait_background_tasks=True)  # the settings' reload
    entries = await journal(client)
    # Read back from the store by the entry set up again: the save, the stop, the new start.
    assert kinds(entries) == ["started", "settings", "stopped", "started"]
    assert (entries[1]["subject"], entries[1]["reasons"]) == ("page", ["curve"])
    # I20.5: the first start cannot tell why (a journal of its own, Home Assistant running);
    # the save's stop and the start after it say "the settings".
    assert [e["cause"] for e in entries if "cause" in e] == ["unknown", "settings", "settings"]

    # A save the page refuses leaves nothing behind for the next save.
    reply = await client.ask("curve/save", slope=0.2, shift=-5)
    assert reply["result"]["saved"] is False
    control = dict(entry.options["control"])
    control["curve"] = {**control["curve"], "slope": 1.05}
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "control": control})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    entries = await journal(client)
    saved = [e for e in entries if e["kind"] == "settings"]
    assert (saved[-1]["subject"], saved[-1]["reasons"]) == ("settings", ["control"])

    # The level of detail changes only what the settings show: no reload, nothing journaled.
    level = "simple" if entry.options.get("level") == "advanced" else "advanced"
    rig.hass.config_entries.async_update_entry(entry, options={**entry.options, "level": level})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert len(await journal(client)) == len(entries)


# --- I22.19: what a settings save changed, field by field ------------------------------------


def change(field: str, before: Any, after: Any, unit: str | None = None) -> dict[str, Any]:
    return {"field": field, "before": before, "after": after, "unit": unit, "redacted": False}


async def test_a_save_from_the_page_and_from_the_settings_says_before_and_after(
    rig: Rig, hass_ws_client: Any
) -> None:
    """I22.19: each save lists each field it changed, before → after with its unit — the page's
    save, which goes through the settings' own form, as the settings' — in the store, and so in
    the page's answer; read back by the run the save started."""
    await start(rig)
    client = await connect(rig.hass, hass_ws_client)
    entry = rig.entry
    assert entry is not None

    reply = await client.ask("curve/save", slope=1.1, shift=1.5)
    assert reply["result"]["saved"] is True
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    saved = [e for e in await journal(client) if e["kind"] == "settings"]
    assert saved[-1]["subject"] == "page"
    assert change("control.curve.slope", 1.0, 1.1) in saved[-1]["changes"]
    assert change("control.curve.shift", None, 1.5, "K") in saved[-1]["changes"]

    control = dict(entry.options["control"])
    control["curve"] = {**control["curve"], "slope": 1.05}
    flow = entry.options["signals"]["flow"]
    signals = {**entry.options["signals"], "flow": "sensor.another_flow"}
    options = {**entry.options, "control": control, "signals": signals}
    rig.hass.config_entries.async_update_entry(entry, options=options)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    saved = [e for e in await journal(client) if e["kind"] == "settings"]
    assert saved[-1]["subject"] == "settings"
    # Only what changed — and an entity as its ID: the store is the user's own; the AI
    # assistants' journal and the diagnostics hide it.
    assert saved[-1]["changes"] == [
        change("signals.flow", flow, "sensor.another_flow"),
        change("control.curve.slope", 1.1, 1.05),
    ]


async def test_the_mqtt_topics_are_journaled_only_as_changed(rig: Rig) -> None:
    """I22.19 (the owner's decision 2a): the MQTT top topic and node say only that they changed,
    wherever they are stored — never their values, in the store or anywhere it is read."""
    await start(rig)
    entry = rig.entry
    assert entry is not None
    journal_now = entry.runtime_data.journal
    before = {"boiler": {"connection": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "otgw-1"}}
    after = {"boiler": {"connection": "otgw_mqtt", "mqtt_top": "GW2", "mqtt_node": "otgw-2"}}
    journal_now.settings_saved(["boiler"], before, after)
    saved = journal_now.entries[-1]
    assert [(c.field, c.before, c.after, c.redacted) for c in saved.changes] == [
        ("boiler.mqtt_top", None, None, True),
        ("boiler.mqtt_node", None, None, True),
    ]
    written = str(entry_to_stored(saved))  # what the store writes and the page reads
    assert not any(value in written for value in ("OTGW", "GW2", "otgw-1", "otgw-2"))


async def test_a_save_whose_changes_cannot_be_worked_out_is_journaled_without_them(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Options of a shape nothing reads, or a failure working out the changes: the save is
    journaled all the same, its sections named, its changes left out — and logged."""
    from custom_components.vtherm_smart_boiler import journal as journal_module

    await start(rig)
    entry = rig.entry
    assert entry is not None
    journal_now = entry.runtime_data.journal
    journal_now.settings_saved(["control"], {"control": "not a section"}, {"control": [1, 2]})
    assert journal_now.entries[-1].changes[0].field == "control"

    def fail(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("cannot compare")

    monkeypatch.setattr(journal_module, "option_changes", fail)
    journal_now.settings_saved(["control"])
    saved = journal_now.entries[-1]
    assert (saved.reasons, saved.changes) == (("control",), ())
    assert "could not work out what the settings save changed" in caplog.text


async def test_kept_in_its_own_store_and_removed_with_the_entry(
    rig: Rig, hass_ws_client: Any
) -> None:
    await start(rig)
    entry = rig.entry
    assert entry is not None
    key = f"{DOMAIN}.{entry.entry_id}.journal"
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await rig.hass.async_block_till_done()
    stored = rig.storage[key]["data"]["entries"]
    assert [e["kind"] for e in stored] == ["started", "stopped"]

    # A store that cannot be read starts an empty journal; the plugin runs all the same.
    rig.storage[key] = {"version": 1, "key": key, "data": {"entries": ["damaged", {"at": "x"}]}}
    assert await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done()
    client = await connect(rig.hass, hass_ws_client)
    assert kinds(await journal(client)) == ["started"]

    assert await rig.hass.config_entries.async_remove(entry.entry_id)
    await rig.hass.async_block_till_done()
    assert key not in rig.storage


async def test_a_store_that_cannot_be_read_starts_an_empty_journal(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from homeassistant.helpers.storage import Store

    from custom_components.vtherm_smart_boiler.journal import Journal

    async def broken(_store: Store[Any]) -> None:
        raise ValueError("not JSON")

    monkeypatch.setattr(Store, "async_load", broken)
    kept = Journal(rig.hass, "x")
    await kept.async_load()
    assert kept.entries == ()
    assert "The journal could not be read" in caplog.text


async def test_a_failure_to_follow_is_logged_once_and_changes_nothing(
    rig: Rig, hass_ws_client: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from custom_components.vtherm_smart_boiler import journal as module

    real = module.follow
    monkeypatch.setattr(module, "follow", lambda *_args: 1 / 0)
    await start(rig)
    await rig.switch(True)
    await rig.advance(60)
    assert caplog.text.count("The journal could not follow a change") == 1
    assert rig.state("sensor", "control_state").state == "heating"  # control went on as ever
    monkeypatch.setattr(module, "follow", real)
    await rig.switch(False)
    client = await connect(rig.hass, hass_ws_client)
    # Followed again: the baseline is set by the first look that works.
    assert kinds(await journal(client))[0] == "started"


def test_a_look_without_the_monitors_data_or_control_sees_nothing() -> None:
    from types import SimpleNamespace

    from custom_components.vtherm_smart_boiler.core.journal import Observed
    from custom_components.vtherm_smart_boiler.journal import observed

    look = observed(SimpleNamespace(data=None, control=None))  # type: ignore[arg-type]
    assert look == Observed(False, None, None, None, (), {})
