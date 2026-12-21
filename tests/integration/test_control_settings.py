"""I11.1 (``docs/en/development/plans/plan-i11-control-switch.md``): control switched in the plugin's
settings — the tick "Control on" in "Control mode", applied at "Save and finish" as the switch
applied it: off at once with the safe hand-back, on refused while a blocker that needs the user
remains, on saved with other changes taken by the reload's run."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import asyncio
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

from custom_components.vtherm_smart_boiler.const import CONTROL_RESTARTING
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import FakeBoiler
from .test_control import (  # the rig fixture comes with them
    DEVICE_FILE_NOT_CHECKED,
    EXPECTED,
    HAND_BACK,
    FakeNumber,
    FakeSwitch,
    Rig,
    add_current_entry,
    add_entry,
    blockers,
    gateway_entry_options,
    held_entity,
    options,
    ran_before,
    rig,  # noqa: F401
    set_up,
    start,
)
from .test_setup import entry_for, setup

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

# I19.7: a window's save after the options were saved elsewhere stores nothing of its copy; the
# control switch it applied all the same is told.
SWITCHED = "changed_meanwhile_switched"


# W33: where the mode controls, "Control mode" shows the outdoor cut-off with its defaults.
CUTOFF_SHOWN = {
    "outdoor_cutoff": True,
    "outdoor_cutoff_temperature": 20.0,
    "outdoor_cutoff_band": 1.0,
}


def shown(form: dict[str, Any]) -> dict[str, Any]:
    """The values a form shows: each field's default."""
    values: dict[str, Any] = {}
    for marker in form["data_schema"].schema:
        default = getattr(marker, "default", None)
        if callable(default):
            value = default()
            if value is not None and repr(value) != "...":
                values[str(marker)] = value
    return values


async def mode_form(hass: HomeAssistant, entry_id: str) -> dict[str, Any]:
    options = hass.config_entries.options
    flow = await options.async_init(entry_id)
    form = await options.async_configure(flow["flow_id"], {"next_step_id": "mode"})
    assert form["step_id"] == "mode"
    return form


async def save_with(rig: Rig, **answers: Any) -> dict[str, Any]:
    """ "Control mode" answered with what it shows and ``answers``, then "Save and finish"."""
    assert rig.entry is not None
    options = rig.hass.config_entries.options
    form = await mode_form(rig.hass, rig.entry.entry_id)
    menu = await options.async_configure(form["flow_id"], {**shown(form), **answers})
    assert menu["type"] is FlowResultType.MENU
    done = await options.async_configure(form["flow_id"], {"next_step_id": "save"})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    return done


def control_on(rig: Rig) -> bool:
    return rig.state("binary_sensor", "control").state == "on"


async def started(rig: Rig, **control: Any) -> None:
    """The rig started, then "Control mode" saved once as it shows: the rig's entry lacks what
    the form writes, so its first save reloads; after it, a save without changes does not."""
    await start(rig, **control)
    done = await save_with(rig)
    assert done["type"] is FlowResultType.CREATE_ENTRY


async def test_the_tick_switches_control_on_and_off_without_a_reload(rig: Rig) -> None:
    await started(rig)
    assert rig.entry is not None
    running = rig.entry.runtime_data
    form = await mode_form(rig.hass, rig.entry.entry_id)
    assert shown(form)["control_on"] is False  # the wish as it stands
    rig.hass.config_entries.options.async_abort(form["flow_id"])

    done = await save_with(rig, control_on=True)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert rig.entry.runtime_data is running  # applied, not reloaded
    assert control_on(rig)
    await rig.advance(60)
    assert ("setpoint", EXPECTED) in rig.gateway.calls

    form = await mode_form(rig.hass, rig.entry.entry_id)
    assert shown(form)["control_on"] is True
    rig.hass.config_entries.options.async_abort(form["flow_id"])
    done = await save_with(rig, control_on=False)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert rig.gateway.calls[-3:] == HAND_BACK  # the safe hand-back at once
    assert not control_on(rig)


async def test_a_blocker_that_needs_the_user_refuses_the_tick(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On refused, as the switch refused it: the first blocker's own text and the count of the
    others; nothing changes, and the menu shows again."""
    await started(rig)
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    monkeypatch.setattr(
        unit, "blockers", lambda _now: ("thermostat_kind_unknown", "vt_central_boiler_active")
    )
    refused = await save_with(rig, control_on=True)
    assert refused["step_id"] == "control_blocked"
    placeholders = refused["description_placeholders"]
    assert "Boiler interface" in placeholders["first"]  # the blocker's own text
    assert placeholders["more"] == "1"
    menu = await rig.hass.config_entries.options.async_configure(refused["flow_id"], {})
    assert menu["type"] is FlowResultType.MENU
    rig.hass.config_entries.options.async_abort(menu["flow_id"])
    assert not control_on(rig)
    assert rig.gateway.calls == []


async def test_blockers_that_pass_on_their_own_are_waited_for(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Home Assistant starting and the like refuse nothing: control is on and waits."""
    await started(rig)
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    monkeypatch.setattr(unit, "blockers", lambda _now: ("ha_starting",))
    done = await save_with(rig, control_on=True)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert control_on(rig)


async def test_the_tick_saved_with_other_changes_is_taken_by_the_next_run(rig: Rig) -> None:
    """Saved with another change, which reloads the entry: the wish is kept for the reload's
    run, which takes the boiler with the new options — this run, its options being replaced,
    never takes it. I15.4: the other change in another item of the same save, the hot-water
    priority."""
    from . import control_chain

    await started(rig)
    assert rig.entry is not None
    running = rig.entry.runtime_data
    before = len(rig.gateway.calls)
    options = rig.hass.config_entries.options
    form = await mode_form(rig.hass, rig.entry.entry_id)
    menu = await options.async_configure(form["flow_id"], {**shown(form), "control_on": True})
    water = await options.async_configure(menu["flow_id"], {"next_step_id": "hot_water"})
    answer = {k: v for k, v in control_chain.form_values(water).items() if v is not None}
    answer["dhw_priority"] = not answer["dhw_priority"]
    menu = await options.async_configure(water["flow_id"], answer)
    assert menu["type"] is FlowResultType.MENU
    done = await options.async_configure(menu["flow_id"], {"next_step_id": "save"})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert rig.entry.runtime_data is not running  # reloaded
    assert control_on(rig)
    assert ("setpoint", 0.0) not in rig.gateway.calls[before:]  # nothing held, nothing given back
    await rig.advance(60)
    assert ("setpoint", EXPECTED) in rig.gateway.calls[before:]


async def test_the_tick_is_not_shown_without_control(hass: HomeAssistant) -> None:
    """An entry that only monitors: "Control mode" shows no tick."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    form = await mode_form(hass, entry.entry_id)
    assert "control_on" not in shown(form)
    hass.config_entries.options.async_abort(form["flow_id"])
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_only_an_administrator_reaches_the_tick(
    rig: Rig, hass_client_no_auth: Any, hass_read_only_access_token: str
) -> None:
    """Home Assistant opens the settings to an administrator only: a user without the rights
    cannot start them."""
    await started(rig)
    assert rig.entry is not None
    assert await async_setup_component(rig.hass, "config", {})
    client = await hass_client_no_auth()
    reply = await client.post(
        "/api/config/config_entries/options/flow",
        json={"handler": rig.entry.entry_id},
        headers={"Authorization": f"Bearer {hass_read_only_access_token}"},
    )
    assert reply.status == 401


# --- I11.2: the action for automations -----------------------------------------------------


async def set_control(rig: Rig, enabled: bool, user_id: str | None = None) -> None:
    """The action as an automation calls it (no user), or as a person does (``user_id``)."""
    from homeassistant.core import Context

    await rig.hass.services.async_call(
        "vtherm_smart_boiler",
        "set_control",
        {"enabled": enabled},
        blocking=True,
        context=Context(user_id=user_id),
    )


async def test_an_automation_switches_control_on_and_off(rig: Rig) -> None:
    await started(rig)
    await set_control(rig, True)
    assert control_on(rig)
    await rig.advance(60)
    assert ("setpoint", EXPECTED) in rig.gateway.calls
    await set_control(rig, False)
    assert rig.gateway.calls[-3:] == HAND_BACK
    assert not control_on(rig)


async def test_a_person_calling_the_action_is_sent_to_the_settings(
    rig: Rig, hass_admin_user: Any
) -> None:
    """The user's decision of 2026-11-22: control is switched in the settings — an
    administrator too is refused here, from a dashboard, a script or the developer tools."""
    from homeassistant.exceptions import ServiceValidationError

    await started(rig)
    with pytest.raises(ServiceValidationError) as raised:
        await set_control(rig, True, user_id=hass_admin_user.id)
    assert raised.value.translation_key == "control_in_settings"
    assert not control_on(rig)


async def test_the_action_refuses_on_as_the_settings_do(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    from homeassistant.exceptions import ServiceValidationError

    await started(rig)
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    monkeypatch.setattr(unit, "blockers", lambda _now: ("thermostat_kind_unknown",))
    with pytest.raises(ServiceValidationError) as raised:
        await set_control(rig, True)
    assert raised.value.translation_key == "blocked_thermostat_kind_unknown"
    assert raised.value.translation_placeholders is not None
    assert raised.value.translation_placeholders["count"] == "0"
    assert not control_on(rig)


async def test_the_action_says_when_the_boiler_did_not_take_the_hand_back(rig: Rig) -> None:
    from homeassistant.exceptions import HomeAssistantError

    await started(rig)
    await set_control(rig, True)
    await rig.advance(20)
    rig.gateway.connected = False
    rig.live()
    with pytest.raises(HomeAssistantError) as raised:
        await set_control(rig, False)
    assert raised.value.translation_key == "hand_back_failed"
    assert not control_on(rig)


async def test_the_action_goes_with_the_entry(hass: HomeAssistant) -> None:
    """Registered while the entry runs; without control it says so."""
    from homeassistant.core import Context
    from homeassistant.exceptions import ServiceValidationError

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    with pytest.raises(ServiceValidationError) as raised:
        await hass.services.async_call(
            "vtherm_smart_boiler", "set_control", {"enabled": True}, blocking=True,
            context=Context(),
        )  # fmt: skip
    assert raised.value.translation_key == "control_not_running"
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not hass.services.has_service("vtherm_smart_boiler", "set_control")


def _gateway_configuration() -> dict[str, Any]:
    """J4's gateway configuration (devenv/config/configuration.yaml)."""
    from pathlib import Path

    import yaml

    path = Path(__file__).resolve().parents[2] / "devenv/config/configuration.yaml"
    return dict(yaml.safe_load(path.read_text(encoding="utf-8")))


async def test_the_j4_automation_switches_control(rig: Rig) -> None:
    """J4's I2 (the test session's review of 2026-11-22, point 7): the test configuration's
    automation "J4 set control" (devenv/config/configuration.yaml) switches control through the
    action — an automation's call, with no user — on and off with the safe hand-back."""
    config = _gateway_configuration()
    await started(rig)
    boolean = {"j4_set_control": config["input_boolean"]["j4_set_control"]}
    assert await async_setup_component(rig.hass, "input_boolean", {"input_boolean": boolean})
    assert await async_setup_component(rig.hass, "automation", {"automation": config["automation"]})
    await rig.hass.async_block_till_done()

    async def flip(service: str) -> None:
        await rig.hass.services.async_call(
            "input_boolean", service, {"entity_id": "input_boolean.j4_set_control"}, blocking=True
        )
        await rig.hass.async_block_till_done(wait_background_tasks=True)

    await flip("turn_on")
    assert control_on(rig)
    await rig.advance(60)
    assert ("setpoint", EXPECTED) in rig.gateway.calls
    await flip("turn_off")
    assert not control_on(rig)
    assert rig.gateway.calls[-3:] == HAND_BACK


# --- O1 (I17.3): nothing taken before the blockers of a run's own options are judged ---------


async def test_a_start_with_control_on_and_a_blocker_takes_nothing(rig: Rig) -> None:
    """The control store says "on", the options carry a blocker (the gateway's thermostat
    terminals not answered): the run's first step judges them, and nothing is written to the
    boiler — at the setup, nor in the minutes after."""
    entry = add_current_entry(rig, options(rig.zones, thermostat_kind=None))
    ran_before(rig, entry, {"enabled": True})
    await set_up(rig, entry)
    assert rig.gateway.calls == []
    await rig.advance(600)
    assert control_on(rig)  # the wish, kept: control waits for the blocker
    assert "thermostat_kind_unknown" in rig.state("binary_sensor", "control").attributes["blockers"]
    assert rig.gateway.calls == []


async def test_a_reload_that_brings_a_blocker_hands_back_and_takes_nothing(rig: Rig) -> None:
    """Control holds the boiler; options that bring a blocker are stored: the run being
    replaced hands back at its stop, and the reload's run, with the wish on, takes nothing."""
    await started(rig)
    await set_control(rig, True)
    await rig.advance(60)
    assert ("setpoint", EXPECTED) in rig.gateway.calls
    assert rig.entry is not None
    control = {k: v for k, v in rig.entry.options["control"].items() if k != "thermostat_kind"}
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, "control": control}
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.gateway.calls[-3:] == HAND_BACK  # the stop's hand-back
    after = len(rig.gateway.calls)
    await rig.advance(600)
    assert control_on(rig)
    assert "thermostat_kind_unknown" in rig.state("binary_sensor", "control").attributes["blockers"]
    assert rig.gateway.calls[after:] == []


async def test_control_on_while_the_run_is_ending_is_refused(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A run whose stop has begun takes no wish — it would be lost with it: "Control on" is
    refused in the settings and by an automation, with its own text, and nothing is written."""
    from homeassistant.exceptions import ServiceValidationError

    await started(rig)
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    form = await mode_form(rig.hass, rig.entry.entry_id)  # shown while the run still runs
    await unit.async_stop()
    options = rig.hass.config_entries.options
    menu = await options.async_configure(form["flow_id"], {**shown(form), "control_on": True})
    refused = await options.async_configure(menu["flow_id"], {"next_step_id": "save"})
    assert refused["step_id"] == "control_blocked"
    assert refused["description_placeholders"]["first"].startswith("The plugin is restarting")
    options.async_abort(refused["flow_id"])
    with pytest.raises(ServiceValidationError) as raised:
        await set_control(rig, True)
    assert raised.value.translation_key == "blocked_control_restarting"
    assert not control_on(rig)
    assert rig.gateway.calls == []


@pytest.mark.parametrize("changed", [False, True], ids=["same_options", "options_changed"])
async def test_on_while_the_run_stops_meanwhile_is_refused(rig: Rig, changed: bool) -> None:
    """ "On" waits for a control step to end, and the run's stop begins meanwhile: it can
    neither switch this run on nor be kept for the next, so it is refused — whether the options
    stored are the run's or not."""
    await started(rig)
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    options = dict(rig.entry.options)
    if changed:
        options["boiler"] = {**options["boiler"], "dhw_priority": False}
    async with unit._lock:  # a control step under way
        switching = rig.hass.async_create_task(unit.async_switch_on(options))
        await asyncio.sleep(0)
        stopping = rig.hass.async_create_task(unit.async_stop())
        await asyncio.sleep(0)
    assert await switching == [CONTROL_RESTARTING]
    await stopping
    assert not unit.enabled
    assert rig.gateway.calls == []


async def test_options_that_cannot_be_read_control_nothing(rig: Rig) -> None:
    await started(rig)
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    assert await unit.async_switch_on({"signals": "unreadable"}) == ["no_write_path"]
    assert not unit.enabled


# --- I17.3, follow-up 1: "Control off" is never lost -----------------------------------------


@pytest.fixture
def gates(rig: Rig) -> Iterator[list[asyncio.Event]]:
    """The events a test holds a reload or a hand-back with, all set at its end, before the
    rig's: a test that fails while one is held fails rather than waits."""
    held: list[asyncio.Event] = []
    yield held
    for gate in held:
        gate.set()


def hold_reloads(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, gates: list[asyncio.Event]
) -> asyncio.Event:
    """A reload waits for the event before it begins: the options stored, the run before them
    still running."""
    gate = asyncio.Event()
    gates.append(gate)
    reload = rig.hass.config_entries.async_reload

    async def held(entry_id: str) -> bool:
        await gate.wait()
        return await reload(entry_id)

    monkeypatch.setattr(rig.hass.config_entries, "async_reload", held)
    return gate


async def turns(rig: Rig, count: int = 20) -> None:
    """The event loop turned over, without waiting for a held task."""
    for _ in range(count):
        await asyncio.sleep(0)


def store_wish(rig: Rig) -> object:
    assert rig.entry is not None
    return rig.storage[f"vtherm_smart_boiler.{rig.entry.entry_id}.control"]["data"]["enabled"]


async def switch_off_by(
    rig: Rig, by: str, form: dict[str, Any] | None = None, *, saved_since: bool = False
) -> None:
    """Control switched off in the settings — through ``form``, the control mode's form shown
    earlier — or by an automation. ``saved_since``: the options were saved since ``form``'s
    window opened, so its save stores nothing of its copy (I19.7); off is still applied."""
    if by == "action":
        await set_control(rig, False)
        return
    assert form is not None
    options = rig.hass.config_entries.options
    menu = await options.async_configure(form["flow_id"], {**shown(form), "control_on": False})
    done = await options.async_configure(menu["flow_id"], {"next_step_id": "save"})
    if saved_since:
        assert (done["type"], done["reason"]) == (FlowResultType.ABORT, SWITCHED)
    else:
        assert done["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("by", ["settings", "action"])
async def test_off_while_the_run_stops_is_kept_for_the_next_run(
    rig: Rig, gates: list[asyncio.Event], by: str
) -> None:
    """Control holds the boiler; a save reloads the entry and the run's stop is under way — the
    gateway slow — when control is switched off. Never refused, never lost. Since I23.5 the
    gateway's setpoint lapses by itself, so the stop carries control through the save (its final
    keep-alive, journaled ``kept_at_save``, no CS=0), and the next run starts off, takes nothing
    and makes the whole hand-back the old run skipped (R3.5). I19.7: in the settings, off is
    given in a window opened before that save, which stores nothing of its copy — off still
    applies."""
    from custom_components.vtherm_smart_boiler.core.journal import Kind

    await started(rig)
    await set_control(rig, True)
    await rig.advance(60)
    assert ("setpoint", EXPECTED) in rig.gateway.calls
    assert rig.entry is not None
    running = rig.entry.runtime_data
    unit = running.control
    form = await mode_form(rig.hass, rig.entry.entry_id) if by == "settings" else None
    gate = asyncio.Event()
    gates.append(gate)
    rig.gateway.block_hand_back = gate
    boiler = {**rig.entry.options["boiler"], "dhw_priority": False}
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, "boiler": boiler}
    )
    await turns(rig)
    assert unit.stopping
    assert rig.entry.runtime_data is running
    switching = rig.hass.async_create_task(switch_off_by(rig, by, form, saved_since=True))
    await turns(rig)
    assert switching.done()  # never waits for the stop's hand-back
    await switching
    gate.set()
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry.runtime_data is not running
    # I23.5 (R3.5): the gateway lapses the setpoint by itself, so the save's stop carried control
    # — the final keep-alive, no CS=0 —, and the new run, starting off, makes the hand-back the
    # old run skipped, whole. Nothing is lost, and nothing else is written after it.
    kinds = [e.kind for e in rig.entry.runtime_data.journal.entries]
    assert kinds[-3:] == [Kind.KEPT_AT_SAVE, Kind.STOPPED, Kind.STARTED]
    assert kinds.count(Kind.KEPT_AT_SAVE) == 1
    assert Kind.HANDED_BACK not in kinds[kinds.index(Kind.KEPT_AT_SAVE) :]
    assert rig.gateway.calls[-5:-3] == [("setpoint", EXPECTED), ("ch", True)]  # the keep-alive
    assert rig.gateway.calls[-3:] == HAND_BACK  # the new run's, whole
    assert rig.gateway.override is None
    after = len(rig.gateway.calls)
    await rig.advance(600)
    assert not control_on(rig)
    assert store_wish(rig) is False
    assert rig.gateway.calls[after:] == []


def another_save(rig: Rig) -> dict[str, Any]:
    """The options saved elsewhere — the page, a repair, another window: one answer changed.
    Returns what is stored."""
    assert rig.entry is not None
    boiler = {**rig.entry.options["boiler"], "dhw_priority": False}
    stored = {**rig.entry.options, "boiler": boiler}
    rig.hass.config_entries.async_update_entry(rig.entry, options=stored)
    return stored


async def test_on_in_a_window_opened_before_another_save_is_not_switched(rig: Rig) -> None:
    """I19.7: "Control on" ticked in a window opened before the options were saved elsewhere:
    the window stores nothing of its copy, and on is not switched either — it is judged against
    the options a save stores, and none is. Control stays off, the other save stays."""
    await started(rig)
    assert rig.entry is not None
    form = await mode_form(rig.hass, rig.entry.entry_id)
    stored = another_save(rig)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    options = rig.hass.config_entries.options
    menu = await options.async_configure(form["flow_id"], {**shown(form), "control_on": True})
    done = await options.async_configure(menu["flow_id"], {"next_step_id": "save"})
    assert (done["type"], done["reason"]) == (FlowResultType.ABORT, "changed_meanwhile")
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(600)
    assert not control_on(rig)
    assert store_wish(rig) is not True
    assert dict(rig.entry.options) == stored
    assert ("setpoint", EXPECTED) not in rig.gateway.calls


async def test_a_save_elsewhere_while_off_hands_back_is_kept_and_off_too(
    rig: Rig, gates: list[asyncio.Event]
) -> None:
    """I19.7: the options saved elsewhere while the window's save switches control off — its
    hand-back under way, the gateway slow: off is applied, the window stores nothing of its copy,
    and says so; the other save stays, and its reload's run starts off and takes nothing."""
    await started(rig)
    await set_control(rig, True)
    await rig.advance(60)
    assert rig.entry is not None
    running = rig.entry.runtime_data
    form = await mode_form(rig.hass, rig.entry.entry_id)
    options = rig.hass.config_entries.options
    menu = await options.async_configure(form["flow_id"], {**shown(form), "control_on": False})
    gate = asyncio.Event()
    gates.append(gate)
    rig.gateway.block_hand_back = gate
    saving = rig.hass.async_create_task(
        options.async_configure(menu["flow_id"], {"next_step_id": "save"})
    )
    await turns(rig)
    assert not saving.done()  # the off's hand-back held
    stored = another_save(rig)
    await turns(rig)
    gate.set()
    done = await saving
    assert (done["type"], done["reason"]) == (FlowResultType.ABORT, SWITCHED)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry.runtime_data is not running
    after = len(rig.gateway.calls)
    await rig.advance(600)
    assert not control_on(rig)
    assert store_wish(rig) is False
    assert dict(rig.entry.options) == stored
    assert rig.gateway.calls[after:] == []


async def test_off_while_the_stop_begins_meanwhile_is_kept(rig: Rig) -> None:
    """Off waits for a control step to end, and the run's stop begins meanwhile: kept for the
    next run, which starts off."""
    await started(rig)
    await set_control(rig, True)
    await rig.advance(60)
    assert rig.entry is not None
    unit = rig.entry.runtime_data.control
    async with unit._lock:  # a control step under way
        switching = rig.hass.async_create_task(unit.async_set_enabled(False))
        await asyncio.sleep(0)
        stopping = rig.hass.async_create_task(unit.async_stop())
        await asyncio.sleep(0)
    assert await switching is True
    await stopping
    assert unit.wish is False
    assert rig.gateway.calls[-3:] == HAND_BACK  # the stop's
    after = len(rig.gateway.calls)
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(600)
    assert not control_on(rig)
    assert rig.gateway.calls[after:] == []


async def test_a_wish_already_met_at_the_save_changes_nothing(rig: Rig) -> None:
    """ "On" answered in the control mode, and an automation switches control on before the
    save: the save finds the wish met and changes nothing — no second switching, no
    hand-back."""
    await started(rig)
    assert rig.entry is not None
    form = await mode_form(rig.hass, rig.entry.entry_id)
    options = rig.hass.config_entries.options
    menu = await options.async_configure(form["flow_id"], {**shown(form), "control_on": True})
    await set_control(rig, True)
    await rig.advance(60)
    calls = list(rig.gateway.calls)
    assert ("setpoint", EXPECTED) in calls
    done = await options.async_configure(menu["flow_id"], {"next_step_id": "save"})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert control_on(rig)
    assert rig.gateway.calls == calls


@pytest.mark.parametrize("wish", [False, True], ids=["off", "on"])
async def test_a_save_with_no_run_left(rig: Rig, wish: bool) -> None:
    """The control mode answered while a run ran, saved once it has ended and before the next
    starts: off is kept for the next run, which starts off; on is refused — no run can take
    it."""
    await started(rig)
    if not wish:
        await set_control(rig, True)
        await rig.advance(60)
    assert rig.entry is not None
    entry = rig.entry
    form = await mode_form(rig.hass, entry.entry_id)
    options = rig.hass.config_entries.options
    menu = await options.async_configure(form["flow_id"], {**shown(form), "control_on": wish})
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await rig.hass.async_block_till_done()
    done = await options.async_configure(menu["flow_id"], {"next_step_id": "save"})
    if wish:
        assert done["step_id"] == "control_blocked"
        assert done["description_placeholders"]["first"].startswith("The plugin is restarting")
        options.async_abort(done["flow_id"])
    else:
        assert done["type"] is FlowResultType.CREATE_ENTRY
    after = len(rig.gateway.calls)
    assert await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(600)
    assert not control_on(rig)
    assert rig.gateway.calls[after:] == []


async def test_off_saved_while_the_next_run_sets_up_is_that_runs(
    rig: Rig, gates: list[asyncio.Event]
) -> None:
    """O1 (I17.3): "off" answered while a run ran, saved while the next run sets up — its
    stores read, the hand-back the last run left owed under way with a slow gateway, the run
    not yet reachable by the settings. That run starts off and takes nothing: the "off" skips
    no run, and is not left for the one after it."""
    from homeassistant.config_entries import ConfigEntryState
    from homeassistant.exceptions import HomeAssistantError

    await started(rig)
    await set_control(rig, True)
    await rig.advance(60)
    assert ("setpoint", EXPECTED) in rig.gateway.calls
    assert rig.entry is not None
    entry = rig.entry
    form = await mode_form(rig.hass, entry.entry_id)
    options = rig.hass.config_entries.options
    menu = await options.async_configure(form["flow_id"], {**shown(form), "control_on": False})
    # The stop's hand-back does not get through: the next run makes it first, at its setup.
    rig.gateway.release_error = lambda: HomeAssistantError("timed out")
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await rig.hass.async_block_till_done()
    rig.gateway.release_error = None
    # Set up again with another slope: the last command is not given again (decision 3).
    control = entry.options["control"]
    curve = {**control["curve"], "slope": control["curve"]["slope"] + 0.1}
    rig.hass.config_entries.async_update_entry(
        entry, options={**entry.options, "control": {**control, "curve": curve}}
    )
    unloaded = len(rig.gateway.calls)
    gate = asyncio.Event()
    gates.append(gate)
    rig.gateway.block_hand_back = gate
    setting_up = rig.hass.async_create_task(rig.hass.config_entries.async_setup(entry.entry_id))
    await turns(rig)
    assert entry.state is ConfigEntryState.SETUP_IN_PROGRESS
    assert rig.gateway.block_hand_back is None  # the owed hand-back waits for the gateway
    assert getattr(entry, "runtime_data", None) is None
    done = await options.async_configure(menu["flow_id"], {"next_step_id": "save"})
    # The slope stored meanwhile: the window saves nothing of its copy, but its "off" (I19.7).
    assert done["type"] is FlowResultType.ABORT
    assert done["reason"] == "changed_meanwhile_switched"
    gate.set()
    assert await setting_up
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(600)
    assert not control_on(rig)
    assert store_wish(rig) is False
    assert ("setpoint", EXPECTED) not in rig.gateway.calls[unloaded:]


async def test_off_handed_over_reaches_a_run_set_up_while_the_flow_imported(rig: Rig) -> None:
    """O1 (I17.3): "off" saved with no run to take it — the entry between two runs. While the
    settings import what hands it over, the next run comes up with the stored "on": the "off"
    goes to that run, which switches off with its hand-back, not to the run after it."""
    from homeassistant.helpers import importlib as ha_importlib

    await started(rig)
    await set_control(rig, True)
    await rig.advance(60)
    assert rig.entry is not None
    entry = rig.entry
    form = await mode_form(rig.hass, entry.entry_id)
    options = rig.hass.config_entries.options
    menu = await options.async_configure(form["flow_id"], {**shown(form), "control_on": False})
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await rig.hass.async_block_till_done()
    real = ha_importlib.async_import_module
    set_up: list[bool] = []

    async def importing(hass: HomeAssistant, name: str) -> Any:
        if name.endswith(".coordinator") and not set_up:
            set_up.append(False)  # the setup's own import of it passes
            set_up[0] = await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
            assert entry.runtime_data.control.enabled  # the stored "on"
        return await real(hass, name)

    ha_importlib.async_import_module = importing  # type: ignore[assignment]
    try:
        done = await options.async_configure(menu["flow_id"], {"next_step_id": "save"})
    finally:
        ha_importlib.async_import_module = real  # type: ignore[assignment]
    assert set_up == [True]
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(600)
    assert not control_on(rig)
    assert store_wish(rig) is False


async def test_off_that_waited_out_the_reload_is_the_running_runs(rig: Rig) -> None:
    """O1 (I17.3): "off" waits while a write of the control store holds the run; a reload
    begins, its stop gives up on the write after its budget, and the next run starts with the
    stored "on". Once the write ends, the "off" reaches the run that ended: the run now running
    takes it, with its hand-back — it is not left for the run after it."""
    from datetime import timedelta

    from homeassistant.util import dt as dt_util
    from pytest_homeassistant.common import async_fire_time_changed

    from custom_components.vtherm_smart_boiler.control import STOP_BUDGET_S

    await started(rig)
    await set_control(rig, True)
    await rig.advance(60)
    assert rig.entry is not None
    entry = rig.entry
    unit = entry.runtime_data.control
    async with unit._lock:  # a slow write of the control store
        switching = rig.hass.async_create_task(unit.async_set_enabled(False))
        await asyncio.sleep(0)
        reloading = rig.hass.async_create_task(rig.hass.config_entries.async_reload(entry.entry_id))
        await turns(rig)
        assert unit.stopping
        later = dt_util.utcnow() + timedelta(seconds=STOP_BUDGET_S)
        async_fire_time_changed(rig.hass, later, fire_all=True)  # the stop's budget runs out
        assert await reloading
        assert entry.runtime_data.control is not unit
    assert await switching is True
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    after = len(rig.gateway.calls)
    await rig.advance(600)
    assert not control_on(rig)
    assert store_wish(rig) is False
    assert ("setpoint", EXPECTED) not in rig.gateway.calls[after:]
    # Switched on again in this run, the reload's run takes it: no "off" was left for it.
    await set_control(rig, True)
    assert await rig.hass.config_entries.async_reload(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(60)
    assert control_on(rig)


@pytest.mark.parametrize("by", ["settings", "action"])
async def test_off_takes_back_an_on_kept_for_the_reload(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, gates: list[asyncio.Event], by: str
) -> None:
    """ "On" kept for the reload's run — a save still settling — then "off" before the reload:
    the latest wish wins, shown so in the settings; the reload's run starts off and takes
    nothing."""
    await started(rig)
    assert rig.entry is not None
    gate = hold_reloads(rig, monkeypatch, gates)
    boiler = {**rig.entry.options["boiler"], "dhw_priority": False}
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, "boiler": boiler}
    )
    await turns(rig)
    await set_control(rig, True)  # kept for the reload's run
    unit = rig.entry.runtime_data.control
    assert unit.wish is True
    assert not control_on(rig)  # this run, being replaced, takes nothing
    form = await mode_form(rig.hass, rig.entry.entry_id) if by == "settings" else None
    if form is not None:
        assert shown(form)["control_on"] is True  # the wish as it stands
    await switch_off_by(rig, by, form)
    assert unit.wish is False
    gate.set()
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(600)
    assert not control_on(rig)
    assert store_wish(rig) is False
    assert rig.gateway.calls == []


# --- I17.3, follow-up 2: the run-time blockers judged for the options being stored -----------


async def on_while_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, gates: list[asyncio.Event], stored: dict[str, Any]
) -> str | None:
    """These options stored, their reload still to come, then "on" by an automation: the
    refusal's key, ``None`` where none. The reload done after."""
    from homeassistant.exceptions import ServiceValidationError

    assert rig.entry is not None
    gate = hold_reloads(rig, monkeypatch, gates)
    rig.hass.config_entries.async_update_entry(rig.entry, options=stored)
    await turns(rig)
    refused: str | None = None
    try:
        await set_control(rig, True)
    except ServiceValidationError as err:
        refused = err.translation_key
    gate.set()
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    return refused


def with_control(rig: Rig, **control: Any) -> dict[str, Any]:
    assert rig.entry is not None
    return {**rig.entry.options, "control": {**rig.entry.options["control"], **control}}


def two_targets(rig: Rig) -> tuple[FakeNumber, FakeSwitch]:
    """A setpoint entity and a heating switch, neither driven by a zone."""
    number = FakeNumber(rig.hass, attributes={"min": 0, "max": 100})
    number.register()
    switch = FakeSwitch(rig.hass)
    switch.register()
    return number, switch


async def test_on_refused_for_a_gateway_the_options_being_stored_name_without_its_integration(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, gates: list[asyncio.Event]
) -> None:
    await start(rig)
    stored = with_control(rig, gateway_id="another_gw")
    refused = await on_while_stored(rig, monkeypatch, gates, stored)
    assert refused == "blocked_gateway_not_set_up"
    await rig.advance(60)
    assert not control_on(rig)
    assert "gateway_not_set_up" in rig.state("binary_sensor", "control").attributes["blockers"]
    assert rig.gateway.calls == []


async def test_on_refused_with_vt_too_old_whatever_the_options_being_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, gates: list[asyncio.Event]
) -> None:
    from custom_components.vtherm_smart_boiler import vtherm_link

    monkeypatch.setattr(vtherm_link, "vt_version", lambda _hass: "10.6.3")
    await start(rig)
    assert rig.entry is not None
    boiler = {**rig.entry.options["boiler"], "dhw_priority": False}
    stored = {**rig.entry.options, "boiler": boiler}
    refused = await on_while_stored(rig, monkeypatch, gates, stored)
    assert refused == "blocked_vt_too_old"
    await rig.advance(60)
    assert not control_on(rig)
    assert rig.gateway.calls == []


async def test_on_refused_for_a_heating_switch_a_zone_drives_in_the_options_being_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, gates: list[asyncio.Event]
) -> None:
    number, switch = two_targets(rig)
    driven = FakeSwitch(rig.hass, entity_id="input_boolean.fake_ch_driven")
    driven.register()
    await start(rig, **held_entity(number, ch_entity=switch.entity_id, ch_write_type="held"))
    rig.zones.configure("living", underlying_entity_ids=[driven.entity_id])
    await rig.advance(10)
    assert "entity_used_by_zone" not in rig.state("binary_sensor", "control").attributes["blockers"]
    stored = with_control(rig, ch_entity=driven.entity_id)
    refused = await on_while_stored(rig, monkeypatch, gates, stored)
    assert refused == "blocked_entity_used_by_zone"
    await rig.advance(60)
    assert not control_on(rig)
    assert "entity_used_by_zone" in rig.state("binary_sensor", "control").attributes["blockers"]
    assert (number.writes, switch.writes, driven.writes) == ([], [], [])


@pytest.mark.parametrize("by", ["settings", "action"])
async def test_on_refused_for_a_setpoint_entity_out_of_range_in_the_options_being_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, gates: list[asyncio.Event], by: str
) -> None:
    """The setpoint entity of the options being stored takes at most 50 °C, below the water
    control may write: refused with that blocker's own text, in the settings too."""
    number, switch = two_targets(rig)
    narrow = FakeNumber(
        rig.hass, entity_id="input_number.fake_flow_narrow", attributes={"min": 20, "max": 50}
    )
    narrow.publish(narrow.value)
    await start(rig, **held_entity(number, ch_entity=switch.entity_id, ch_write_type="held"))
    stored = with_control(rig, setpoint_entity=narrow.entity_id, confirmed_entity=narrow.entity_id)
    if by == "action":
        refused = await on_while_stored(rig, monkeypatch, gates, stored)
        assert refused == "blocked_setpoint_outside_entity_range"
    else:
        assert rig.entry is not None
        gate = hold_reloads(rig, monkeypatch, gates)
        rig.hass.config_entries.async_update_entry(rig.entry, options=stored)
        await turns(rig)
        form = await mode_form(rig.hass, rig.entry.entry_id)
        options = rig.hass.config_entries.options
        menu = await options.async_configure(form["flow_id"], {**shown(form), "control_on": True})
        done = await options.async_configure(menu["flow_id"], {"next_step_id": "save"})
        assert done["step_id"] == "control_blocked"
        assert done["description_placeholders"]["first"].startswith("The setpoint entity")
        options.async_abort(done["flow_id"])
        gate.set()
        await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(60)
    assert not control_on(rig)
    assert (
        "setpoint_outside_entity_range"
        in (rig.state("binary_sensor", "control").attributes["blockers"])
    )
    assert (number.writes, narrow.writes, switch.writes) == ([], [], [])


# --- T4: the stored mode waits for a broken device file (found building J4's X1) -------------


def device_files_copied(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """The run's device files read from a copy of the shipped ones, which the test changes as
    an update would."""
    from custom_components.vtherm_smart_boiler import device_template_loader as loader

    folder = tmp_path / "device_templates"
    shutil.copytree(loader.FOLDER, folder)
    read = loader.load_templates
    monkeypatch.setattr(loader, "load_templates", lambda: read(folder))
    return folder


async def restart(rig: Rig) -> None:
    """Home Assistant restarted cleanly, as the plugin sees it: the entry stopped with its
    hand-back, the run's device-file read gone, the entry started again — reading the files
    again (I19.8)."""
    from custom_components.vtherm_smart_boiler import device_template_loader as loader

    assert rig.entry is not None
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    rig.hass.data.pop(loader.DATA_KEY, None)
    await set_up(rig, rig.entry)


def modes_shown(form: dict[str, Any]) -> list[str]:
    """The modes the form's "Control mode" offers."""
    found = (v for m, v in form["data_schema"].schema.items() if str(m) == "control_mode")
    return list(next(found).config["options"])


def stored_mode(rig: Rig) -> str:
    assert rig.entry is not None
    return str(rig.entry.options["boiler"]["control_mode"])


async def test_a_broken_device_file_keeps_the_stored_mode(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """T4: an update broke the gateway's device file while control held the boiler. "Control
    mode" keeps the stored mode — its default, beside monitoring only, with a note that control
    waits for the file — so "Control on" unticked switches control off and the mode stays
    stored, and a save of the connection's screen keeps it too; the blocker keeps control off
    meanwhile. The good file back and Home Assistant restarted: the mode as before, no note, and
    "Control on" takes the boiler with full control."""
    folder = device_files_copied(monkeypatch, tmp_path)
    good = (folder / "otgw.yaml").read_text(encoding="utf-8")
    await set_up(rig, add_entry(rig, gateway_entry_options(rig)))
    assert (await save_with(rig))["type"] is FlowResultType.CREATE_ENTRY  # as ``started``
    assert (await save_with(rig, control_on=True))["type"] is FlowResultType.CREATE_ENTRY
    await rig.advance(30)
    assert ("setpoint", EXPECTED) in rig.gateway.calls

    (folder / "otgw.yaml").write_text(good.replace("min_c: 8", "max_c: 90"), encoding="utf-8")
    await restart(rig)
    assert rig.entry is not None
    assert blockers(rig) == [DEVICE_FILE_NOT_CHECKED]
    assert control_on(rig)  # on, waiting
    form = await mode_form(rig.hass, rig.entry.entry_id)
    assert modes_shown(form) == ["full", "monitor"]
    # W33: the stored mode controls, so the outdoor cut-off shows too, with its defaults.
    assert shown(form) == {"control_on": True, "control_mode": "full", **CUTOFF_SHOWN}
    assert form["description_placeholders"]["waits"].startswith("\n\nControl waits for the")
    options = rig.hass.config_entries.options
    options.async_abort(form["flow_id"])
    calls = len(rig.gateway.calls)
    done = await save_with(rig, control_on=False)  # never refused
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert not control_on(rig)
    assert stored_mode(rig) == "full"
    # Another screen saved as it shows: the mode is not asked again, and stays.
    menu = await options.async_init(rig.entry.entry_id)
    form = await options.async_configure(menu["flow_id"], {"next_step_id": "connection"})
    menu = await options.async_configure(form["flow_id"], {**shown(form), "heat_source": "gas"})
    assert menu["type"] is FlowResultType.MENU
    done = await options.async_configure(menu["flow_id"], {"next_step_id": "save"})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert stored_mode(rig) == "full"
    await rig.advance(60)
    assert blockers(rig) == [DEVICE_FILE_NOT_CHECKED]
    assert rig.gateway.calls[calls:] == []  # nothing taken

    (folder / "otgw.yaml").write_text(good, encoding="utf-8")
    await restart(rig)
    assert DEVICE_FILE_NOT_CHECKED not in blockers(rig)
    assert not control_on(rig)  # off, as it was left
    form = await mode_form(rig.hass, rig.entry.entry_id)
    assert modes_shown(form) == ["full", "monitor"]
    assert shown(form) == {"control_on": False, "control_mode": "full", **CUTOFF_SHOWN}
    assert form["description_placeholders"]["waits"] == ""
    options.async_abort(form["flow_id"])
    calls = len(rig.gateway.calls)
    done = await save_with(rig, control_on=True)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert control_on(rig)
    await rig.advance(30)
    assert ("setpoint", EXPECTED) in rig.gateway.calls[calls:]
