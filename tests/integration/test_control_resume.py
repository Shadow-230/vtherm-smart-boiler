"""W32: the "Restore control" button instead of the return by itself (``research/2026-12-25-w32-
resume-button-spec.md``, R1–R10) — written from that specification, asserted at control's level:
what is written to the boiler, the latch, the issue, the stored state.

R1: nothing brings a latch back by itself, however long it is quiet. R3: the entry's one latch
issue is fixable for every cause, its fix flow one empty form. R4: confirming does what switching
control off and on does, in one go, the wish never stored "off"; every blocker, the data's
freshness and VT's decision judge the step as ever. R5: the other controller still writing makes
control step aside again at once. R6: the boundaries — busy, stopping, gone, not loaded, no
control, a unit that only hands back, control off, no latch, confirmed twice, wrong data. R7: off
and on and ``set_control`` work as before.

The rig — the gateway, VT's zones and the boiler signals as fakes — is the control tests'.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest
from homeassistant.components.repairs import DOMAIN as REPAIRS
from homeassistant.components.repairs import ConfirmRepairFlow
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.repairs import async_create_fix_flow

from .test_control import (  # the rig fixture comes with them
    CH_ECHO,
    CONFIRMED,
    EXPECTED,
    HAND_BACK,
    START,
    START_TRACE_S,
    FakeNumber,
    FakeRelay,
    Rig,
    _external_switch_rig,
    add_current_entry,
    break_monitor,
    calling,
    guard_rewritten_at,
    held_entity,
    issue,
    low_setpoint_off,  # noqa: F401
    name_of,
    refresh,
    relay,  # noqa: F401
    rig,  # noqa: F401
    seed_stores,
    set_up,
    start,
    start_relay,
    start_relay_with_stored,
    start_with_stored,
    stored_control,
    taken_with,
    unit_of,
    vt_central_boiler,
    without_control,
)
from .test_control import options as rig_options

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

LATCH = "control_latched"
OWED = "hand_back_owed"
NO_DEMAND = {"hvac_action": "idle", "valve_open_percent": 0, "on_percent": 0.0}
GONE = "no_such_entry"


# --- the rig's scenes and the user's button -----------------------------------------------------


async def until_aside(rig: Rig, steps: int = 40) -> None:
    """Run until control has stepped aside (handed back, latched)."""
    for _ in range(steps):
        await rig.advance(10)
        if rig.state("sensor", "control_state").state == "handed_back":
            return
    raise AssertionError("control did not step aside")


async def step_aside(rig: Rig, topology: str = "gateway_with_thermostat", **control: Any) -> None:
    """Control on through the gateway; another controller writes 60 °C and keeps it: the plugin
    steps aside — the latch, the whole safe hand-back, the latch issue. Then it is gone."""
    if topology == "gateway_standalone":
        rig.gateway.thermostat = 0.0  # without the override the gateway reads 0
        rig.gateway.publish()
    await start(rig, topology=topology, **control)
    await rig.switch(True)
    await rig.advance(30)
    rig.gateway.forced = 60.0
    await until_aside(rig)
    assert rig.state("sensor", "control_state").attributes["latched_by"] == ["outside_change"]
    assert issue(rig, LATCH) is not None
    rig.gateway.forced = None  # the other controller is gone
    rig.gateway.publish()


async def flow_manager(hass: HomeAssistant) -> Any:
    assert await async_setup_component(hass, REPAIRS, {})
    repairs = hass.data[REPAIRS]  # a dict up to 2026.11, a RepairsData from 2026.12
    return getattr(repairs, "flow_manager", None) or repairs["flow_manager"]


async def open_repair(hass: HomeAssistant, issue_id: str) -> tuple[Any, dict[str, Any]]:
    """The user opens the issue's repair: Home Assistant's flow manager, the flow's first result."""
    manager = await flow_manager(hass)
    return manager, await manager.async_init(DOMAIN, data={"issue_id": issue_id})


async def confirm_repair(hass: HomeAssistant, issue_id: str) -> dict[str, Any]:
    """The user opens the repair and confirms: the flow's last result, whether it ended at its
    first step or after the form."""
    manager, result = await open_repair(hass, issue_id)
    if result["type"] is FlowResultType.FORM:
        result = await manager.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    return result


async def restore(rig: Rig) -> dict[str, Any]:
    """The user confirms the latch issue's repair."""
    found = issue(rig, LATCH)
    assert found is not None
    result = await confirm_repair(rig.hass, found.issue_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    return result


def aside(rig: Rig) -> list[str]:
    return list(rig.state("sensor", "control_state").attributes["latched_by"])


def control_on(rig: Rig) -> bool:
    return rig.state("binary_sensor", "control").state == "on"


def mark_saves(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, dict[str, Any]]]:
    """Every immediate save of the control state from now on: what the boiler had been sent at
    that moment, and what was stored."""
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    unit = unit_of(rig)
    original = coordinator.async_save_control_now
    saves: list[tuple[int, dict[str, Any]]] = []

    async def spy(*args: Any, **kwargs: Any) -> Any:
        saves.append((len(rig.gateway.calls), copy.deepcopy(unit.stored())))
        return await original(*args, **kwargs)

    monkeypatch.setattr(coordinator, "async_save_control_now", spy)
    return saves


def raise_a_latch_issue(rig: Rig, entry_id: str, **changes: Any) -> str:
    """A latch issue as the plugin raises it, for a boundary the plugin's own run does not reach."""
    issue_id = f"{LATCH}_{entry_id}"
    ir.async_create_issue(
        rig.hass,
        DOMAIN,
        issue_id,
        is_fixable=True,
        is_persistent=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=LATCH,
        translation_placeholders={"target": "-", "value": "-"},
        data={"entry_id": entry_id},
        **changes,
    )
    return issue_id


# --- R3: the issue is fixable, its fix flow one empty form -----------------------------------


@pytest.mark.parametrize(
    ("topology", "severity"),
    [
        ("gateway_standalone", ir.IssueSeverity.ERROR),
        ("gateway_with_thermostat", ir.IssueSeverity.WARNING),
    ],
)
async def test_the_latch_issue_is_fixable_and_its_flow_is_one_empty_form(
    rig: Rig, topology: str, severity: ir.IssueSeverity
) -> None:
    """R3: fixable with the entry's id as its data; severity, id, key, placeholders and
    persistence as before; its flow's one step ``confirm`` shows an empty form whose description
    carries the issue's placeholders."""
    await step_aside(rig, topology)
    found = issue(rig, LATCH)
    assert found is not None
    assert found.is_fixable
    assert found.data == {"entry_id": rig.entry.entry_id}  # type: ignore[union-attr]
    assert found.severity is severity
    assert found.translation_key == LATCH
    assert not found.is_persistent
    assert found.translation_placeholders is not None
    assert set(found.translation_placeholders) == {"target", "value"}
    flow = await async_create_fix_flow(rig.hass, found.issue_id, found.data)
    assert not isinstance(flow, ConfirmRepairFlow)  # the plugin's own: it resumes control
    _manager, shown = await open_repair(rig.hass, found.issue_id)
    assert shown["type"] is FlowResultType.FORM
    assert shown["step_id"] == "confirm"
    assert dict(shown["data_schema"].schema) == {}
    assert shown["description_placeholders"] == found.translation_placeholders


@pytest.mark.parametrize(
    ("stored", "key", "placeholders"),
    [
        (["outside_change"], "control_latched", {"target": "-", "value": "-"}),
        (["heating_off_ignored"], "control_latched_heating_off_ignored", None),
        (["heating_on_ignored"], "control_latched_heating_on_ignored", None),
        (["write_ignored"], "control_latched_write_ignored", None),
        (["pressure_low"], "control_latched_other", {"alarm": "pressure_low"}),
    ],
    ids=["outside_change", "heating_off", "heating_on", "write_ignored", "other"],
)
async def test_a_stored_latch_of_every_cause_is_raised_fixable_at_the_start(
    rig: Rig,
    hass_storage: dict[str, Any],
    stored: list[str],
    key: str,
    placeholders: dict[str, str] | None,
) -> None:
    """R3: every cause and text is fixable, also the issue a stored latch keeps and a start
    raises as it was left; control is restored from it as from a latch of this run."""
    await start_with_stored(
        rig,
        hass_storage,
        {"enabled": True, "latched": True, "latched_by": stored},
        "0.2.2",
        topology="gateway_standalone",
    )
    await rig.advance(120)  # past the wait for the switch to restore its state
    assert control_on(rig)  # the stored wish: on
    found = issue(rig, LATCH)
    assert found is not None
    assert found.translation_key == key
    assert found.translation_placeholders == placeholders
    assert found.is_fixable
    assert found.data == {"entry_id": rig.entry.entry_id}  # type: ignore[union-attr]
    assert rig.gateway.calls == []  # latched: nothing written
    # A latch of any cause — "heating off ignored" and "heating on ignored", themselves
    # blockers, among them — is restored by the button, never refused (R9).
    result = await restore(rig)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert aside(rig) == []
    assert issue(rig, LATCH) is None
    assert rig.gateway.setpoints()[-1] == EXPECTED


@pytest.mark.parametrize(
    ("stored", "key"),
    [
        (["outside_change"], "control_latched_relay_off"),
        (["relay_off_not_taken"], "control_latched_relay_off_not_taken"),
        (["heating_off_ignored"], "control_latched_relay_heating_off_ignored"),
        (["heating_on_ignored"], "control_latched_relay_heating_on_ignored"),
    ],
)
async def test_a_relays_latch_issue_is_fixable_with_its_relay_named(
    rig: Rig, relay: FakeRelay, hass_storage: dict[str, Any], stored: list[str], key: str
) -> None:
    """R3: all the relay texts are fixable too, each with the relay named."""
    await start_relay_with_stored(rig, hass_storage, {"latched": True, "latched_by": stored})
    await rig.advance(20)
    found = issue(rig, LATCH)
    assert found is not None
    assert found.translation_key == key
    assert found.translation_placeholders == {"relay": name_of(rig, relay.entity_id)}
    assert found.is_fixable
    assert found.data == {"entry_id": rig.entry.entry_id}  # type: ignore[union-attr]


@pytest.mark.usefixtures("low_setpoint_off")
async def test_the_switchs_latch_issue_is_fixable_too(rig: Rig) -> None:
    """R3: the text for a switch another controller operates (its own key) is fixable."""
    _number, external = await _external_switch_rig(rig)
    external.on = False  # someone switches external control off while the plugin holds it
    external.publish()
    await until_aside(rig, 60)
    found = issue(rig, LATCH)
    assert found is not None
    assert found.translation_key == "control_latched_switch"
    assert found.is_fixable
    assert found.data == {"entry_id": rig.entry.entry_id}  # type: ignore[union-attr]


# --- R1: nothing brings a latch back by itself ---------------------------------------------


@pytest.mark.parametrize("topology", ["gateway_standalone", "gateway_with_thermostat"])
@pytest.mark.parametrize("stored", [True, False], ids=["old_on", "old_off"])
async def test_a_latch_stays_through_hours_of_quiet_even_with_the_old_options_stored(
    rig: Rig, topology: str, stored: bool
) -> None:
    """R1, R2: the stored options of the return by itself — an entry already at the current
    version that still carries them (a hand edit), a True above all — are read as nothing: hours
    of quiet, the thermostat's value or the released override's 0 shown, and the latch, its issue
    and the boiler's hand-back stay; nothing is written."""
    if topology == "gateway_standalone":
        rig.gateway.thermostat = 0.0
        rig.gateway.publish()
    await set_up(
        rig,
        add_current_entry(
            rig,
            rig_options(
                rig.zones,
                topology=topology,
                return_after_outside_change=stored,
                return_after_switch_hand_back=stored,
            ),
        ),
    )
    await rig.switch(True)
    await rig.advance(30)
    rig.gateway.forced = 60.0
    await until_aside(rig)
    rig.gateway.forced = None
    rig.gateway.publish()
    calls = len(rig.gateway.calls)
    await rig.advance(6 * 3600, step=60.0)
    assert aside(rig) == ["outside_change"]
    assert rig.state("sensor", "control_state").state == "handed_back"
    assert issue(rig, LATCH) is not None
    assert len(rig.gateway.calls) == calls


# --- R4: confirming restores control as switching off and on does ----------------------------


@pytest.mark.parametrize("how", ["resume", "off_on"])
@pytest.mark.parametrize("topology", ["gateway_standalone", "gateway_with_thermostat"])
async def test_confirming_restores_control_as_switching_off_and_on_does(
    rig: Rig,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    topology: str,
    how: str,
) -> None:
    """R4: the latch, the session and the latch issue go; control takes the boiler again as a new
    session — what it writes is its own decision, the curve's water and heating on —; the one
    rewrite the guard used is kept for its day; the wish stays on and is stored on, never "off"
    in between; the state is stored before the step writes."""
    await step_aside(rig, topology)
    rewritten = guard_rewritten_at(rig)
    mark = len(rig.gateway.calls)
    saves = mark_saves(rig, monkeypatch)
    if how == "resume":
        result = await restore(rig)
        assert result["type"] is FlowResultType.CREATE_ENTRY
    else:
        await rig.switch(False)
        await rig.switch(True)
    await rig.advance(20)
    assert aside(rig) == []
    assert issue(rig, LATCH) is None
    assert control_on(rig)
    assert rig.state("sensor", "control_state").state in ("heating", "idle")
    assert rig.gateway.setpoints()[-1] == EXPECTED
    assert ("setpoint", 0.0) not in rig.gateway.calls[mark:]  # nothing handed back again
    if topology == "gateway_standalone":
        assert ("ch", True) in rig.gateway.calls[mark:]
    stored = stored_control(hass_storage, rig)
    assert stored["enabled"] is True
    assert stored["latched"] is False
    assert not stored.get("latched_by")
    assert unit_of(rig).enabled
    assert guard_rewritten_at(rig) == rewritten  # kept for its day
    if how == "resume":
        assert saves, "the state is stored before the step"
        assert all(snapshot["enabled"] is True for _writes, snapshot in saves)
        # The first save of the latch's end comes before anything was sent to the boiler.
        cleared = next(row for row in saves if row[1]["latched"] is False)
        assert cleared[0] == mark


async def test_confirming_runs_one_control_step_and_never_forces_heat(rig: Rig) -> None:
    """R4: VT's decision judges the step: no zone calls — nothing heats, the boiler is not told
    to; the wish stays on; control resumes by itself once VT calls."""
    await step_aside(rig, "gateway_standalone")
    calling(rig, False)  # VT does not call for heat
    mark = len(rig.gateway.calls)
    result = await restore(rig)
    assert result["type"] is FlowResultType.CREATE_ENTRY  # no demand is no blocker (R9)
    await rig.advance(20)
    assert aside(rig) == []
    assert ("ch", True) not in rig.gateway.calls[mark:]
    assert EXPECTED not in rig.gateway.setpoints()[mark:]
    assert rig.state("sensor", "control_state").state != "heating"
    assert control_on(rig)
    calling(rig)
    await rig.advance(30)
    assert rig.state("sensor", "control_state").state == "heating"
    assert ("ch", True) in rig.gateway.calls[mark:]


async def hold_a_blocker(
    rig: Rig, which: str, monkeypatch: pytest.MonkeyPatch
) -> Callable[[], None]:
    """A lasting blocker of control, and the call that lifts it."""
    if which == "monitor_failed":
        breaker = break_monitor(monkeypatch)
        breaker.failing = True
        await refresh(rig)
        await rig.advance(310)  # five minutes of failed refreshes

        def lift_monitor() -> None:
            breaker.failing = False

        return lift_monitor
    if which == "vt_helper":
        vt_central_boiler(rig, False)  # VT's central boiler is not set up

        def lift() -> None:
            vt_central_boiler(rig, True)

        return lift
    rig.hass.set_state(CoreState.starting)  # Home Assistant is starting

    def lift_start() -> None:
        rig.hass.set_state(CoreState.running)

    return lift_start


@pytest.mark.parametrize("which", ["vt_helper", "ha_starting", "monitor_failed"])
async def test_confirming_with_a_lasting_blocker_is_refused_and_changes_nothing(
    rig: Rig, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch, which: str
) -> None:
    """R9: anything else that keeps control from the boiler — VT's central boiler not set up,
    Home Assistant starting, the monitor failing — refuses the button: the flow aborts
    ``blocked``, nothing is written, the latch, the wish and the issue stay as they were, and the
    notice does not go;
    once the blocker is gone, the same button restores control."""
    await step_aside(rig)
    lift = await hold_a_blocker(rig, which, monkeypatch)
    await rig.advance(20)
    found = issue(rig, LATCH)
    assert found is not None
    manager, shown = await open_repair(rig.hass, found.issue_id)
    calls = len(rig.gateway.calls)
    rewritten = guard_rewritten_at(rig)
    result = await manager.async_configure(shown["flow_id"], {})
    await rig.hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "blocked"
    assert len(rig.gateway.calls) == calls
    assert aside(rig) == ["outside_change"]
    assert issue(rig, LATCH) is not None  # an abort leaves the notice
    assert control_on(rig)  # the wish stays on
    assert stored_control(hass_storage, rig)["enabled"] is True
    assert stored_control(hass_storage, rig)["latched"] is True
    assert guard_rewritten_at(rig) == rewritten
    await rig.advance(60)
    assert len(rig.gateway.calls) == calls
    lift()
    await rig.advance(90)  # the monitor counts as well after a minute without a failure
    result = await restore(rig)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await rig.advance(30)
    assert aside(rig) == []
    assert rig.gateway.setpoints()[-1] == EXPECTED


async def test_an_internal_error_held_with_the_latch_does_not_refuse_the_button(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R9: an internal error is cleared by off and on, so it does not refuse the button either:
    the error is gone with the resume, the latch too."""
    await step_aside(rig)
    unit = unit_of(rig)
    original = type(unit)._async_step

    async def broken(self: Any, now: float) -> None:
        raise RuntimeError("a bug")

    monkeypatch.setattr(type(unit), "_async_step", broken)
    await rig.advance(40)
    assert "control_error" in rig.state("binary_sensor", "control").attributes["blockers"]
    monkeypatch.setattr(type(unit), "_async_step", original)
    result = await restore(rig)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await rig.advance(30)
    assert "control_error" not in rig.state("binary_sensor", "control").attributes["blockers"]
    assert aside(rig) == []
    assert rig.gateway.setpoints()[-1] == EXPECTED


# --- R10: the unit's own answer ----------------------------------------------------------------


async def test_async_resume_answers_none_where_done_or_nothing_to_do(rig: Rig) -> None:
    """R10: ``async_resume()`` returns None where it restored control, and where there was
    nothing to do (no latch any more) — and the second call writes nothing."""
    await step_aside(rig)
    unit = unit_of(rig)
    assert await unit.async_resume() is None
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(20)
    assert aside(rig) == []
    calls = len(rig.gateway.calls)
    assert await unit.async_resume() is None  # no latch any more
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert len(rig.gateway.calls) == calls
    assert control_on(rig)


async def test_async_resume_answers_entry_busy_while_the_unit_is_stopping(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R10: a unit that is stopping answers "entry_busy" and changes nothing."""
    await step_aside(rig)
    unit = unit_of(rig)
    calls = len(rig.gateway.calls)
    monkeypatch.setattr(unit, "_stopping", True)
    try:
        assert await unit.async_resume() == "entry_busy"
    finally:
        monkeypatch.setattr(unit, "_stopping", False)
    assert len(rig.gateway.calls) == calls
    assert aside(rig) == ["outside_change"]


async def test_async_resume_answers_blocked_where_a_blocker_holds(rig: Rig) -> None:
    """R10: a lasting blocker — VT's central boiler not set up — makes it answer "blocked",
    nothing changed; the answer is not a message to show, but the abort's reason."""
    await step_aside(rig)
    unit = unit_of(rig)
    vt_central_boiler(rig, False)
    await rig.advance(20)
    calls = len(rig.gateway.calls)
    assert await unit.async_resume() == "blocked"
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert len(rig.gateway.calls) == calls
    assert aside(rig) == ["outside_change"]
    assert issue(rig, LATCH) is not None
    vt_central_boiler(rig, True)
    await rig.advance(20)
    assert await unit.async_resume() is None
    await rig.advance(30)
    assert aside(rig) == []


async def test_confirming_without_fresh_data_writes_nothing_until_it_is_there(rig: Rig) -> None:
    """R4: freshness judges the step as ever: the boiler's flow stale, no write; fresh again,
    control writes by itself."""
    await step_aside(rig)
    rig.flow_reported = False  # the boiler's flow is not reported any more, and shows nothing
    rig.boiler.set(Signal.FLOW, None)
    await rig.advance(60)
    mark = len(rig.gateway.calls)
    result = await restore(rig)
    assert result["type"] is FlowResultType.CREATE_ENTRY  # a stale link is no blocker (R9)
    await rig.advance(120)  # short of the five minutes after which the link counts as lost
    assert rig.gateway.calls[mark:] == []
    assert aside(rig) == []
    assert control_on(rig)
    assert rig.state("sensor", "control_state").state == "waiting_data"
    rig.flow_reported = True
    await rig.advance(40)
    assert rig.gateway.setpoints()[-1] == EXPECTED


@pytest.mark.usefixtures("low_setpoint_off")
async def test_confirming_restores_control_through_a_setpoint_entity(rig: Rig) -> None:
    """R4, the entity path: the other controller holds its own value over the plugin's; it is
    gone, the user confirms — control writes its value to the entity again."""
    number = FakeNumber(rig.hass)
    number.register()
    await start(rig, **held_entity(number))
    await rig.switch(True)
    await rig.advance(30)
    number.forced = number.value = 60.0
    number.publish(60.0)
    await until_aside(rig)
    number.forced = None
    number.value = 50.0
    number.publish(number.value)
    writes = len(number.writes)
    await restore(rig)
    await rig.advance(20)
    assert aside(rig) == []
    assert issue(rig, LATCH) is None
    assert number.writes[writes:][-1] == EXPECTED
    assert unit_of(rig).enabled


async def test_confirming_restores_control_through_a_relay(rig: Rig, relay: FakeRelay) -> None:
    """R4, the relay path: the relay switched by an automation twice within a day made control
    step aside; the automation stopped, the user confirms — the relay gets the command again."""
    calling(rig, False)
    await start_relay(rig, relay_rest_state="off")
    await rig.switch(True)
    await rig.advance(START_TRACE_S)
    relay.switch(True)
    await rig.advance(10)
    await rig.advance(130)  # past the rewrite's own confirmation window
    relay.switch(True)
    await rig.advance(20)
    relay.switch(not relay.on)  # the automation again, at once
    await rig.advance(600)
    assert rig.state("sensor", "control_state").state == "handed_back"
    assert issue(rig, LATCH) is not None
    relay.switch(False)  # the automation is stopped: the relay rests
    calling(rig)  # VT calls for heat
    await rig.advance(10)
    calls = len(relay.calls)
    await restore(rig)
    await rig.advance(130)
    assert aside(rig) == []
    assert issue(rig, LATCH) is None
    assert relay.calls[calls:][-1] is True
    assert relay.on
    assert control_on(rig)


@pytest.mark.parametrize("how", ["resume", "off_on"])
async def test_an_owed_hand_back_stays_owed_and_is_followed(rig: Rig, how: str) -> None:
    """R4: the latch's hand-back went out, and its release never shows: the debt stays owed
    through the confirmation — as after off and on — and is followed: control is back on, the
    wish stays on, and once the release shows the debt is paid, nothing is left latched and the
    plugin does not step aside again for its own hand-back."""
    rig.gateway.ignore_release = True
    await step_aside(rig, "gateway_standalone")
    unit = unit_of(rig)
    assert unit.hand_back_owed
    if how == "resume":
        await restore(rig)
    else:
        await rig.switch(False)
        await rig.switch(True)
    await rig.advance(20)
    assert aside(rig) == []
    assert control_on(rig)
    assert rig.gateway.setpoints()[-1] == EXPECTED  # the debt folded into the session's first write
    rig.gateway.ignore_release = False
    await rig.advance(130)
    assert not unit.hand_back_owed
    assert aside(rig) == []
    assert issue(rig, LATCH) is None
    assert issue(rig, OWED) is None
    assert control_on(rig)
    assert rig.gateway.setpoints()[-1] == EXPECTED


# --- R5: the other controller still writes --------------------------------------------------


async def test_the_kept_rewrite_makes_control_step_aside_again_at_the_first_change(
    rig: Rig,
) -> None:
    """R5: the one rewrite the guard used is kept for its day: the user confirms, control takes
    the boiler, and the other controller writes again — control steps aside at once, with no
    second rewrite and the issue raised anew."""
    await step_aside(rig)
    assert guard_rewritten_at(rig) is not None
    await restore(rig)
    await rig.advance(30)  # confirmed and held
    assert aside(rig) == []
    sent = rig.gateway.setpoints().count(EXPECTED)
    rig.gateway.forced = 60.0  # the other controller is back
    await until_aside(rig)
    assert aside(rig) == ["outside_change"]
    assert rig.gateway.setpoints().count(EXPECTED) == sent  # no second rewrite
    found = issue(rig, LATCH)
    assert found is not None
    assert found.is_fixable
    assert found.active


async def test_a_latch_set_again_by_the_resumes_own_step_is_still_told(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R6: Home Assistant deletes the issue right after the flow ends; a latch the resume's own
    step sets again must still be told, as an owed hand-back is (``tell_left``)."""
    await step_aside(rig)
    armed: list[bool] = []
    original = control_module.loop_step

    def latching(loop: Any, *args: Any, **kwargs: Any) -> Any:
        new, out = original(loop, *args, **kwargs)
        if armed:
            armed.clear()
            new = replace(
                new, control=replace(new.control, latched=True, latched_by=("outside_change",))
            )
        return new, out

    monkeypatch.setattr(control_module, "loop_step", latching)
    found = issue(rig, LATCH)
    assert found is not None
    manager, shown = await open_repair(rig.hass, found.issue_id)
    armed.append(True)
    result = await manager.async_configure(shown["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert not armed, "the resume ran no control step"
    told = issue(rig, LATCH)
    assert told is not None
    assert told.is_fixable
    assert aside(rig) == ["outside_change"]


# --- R6: the boundaries --------------------------------------------------------------------


async def test_a_busy_entry_aborts_the_confirmation_and_changes_nothing(rig: Rig) -> None:
    """R6: the entry is being set up, unloaded or reloaded — its setup lock held: the flow aborts
    ``entry_busy``, nothing is written, the latch and its issue stay; confirmed again once idle,
    control is restored."""
    await step_aside(rig)
    found = issue(rig, LATCH)
    assert found is not None
    calls = len(rig.gateway.calls)
    assert rig.entry is not None
    manager, shown = await open_repair(rig.hass, found.issue_id)
    await rig.entry.setup_lock.acquire()
    try:
        result = await manager.async_configure(shown["flow_id"], {})
    finally:
        rig.entry.setup_lock.release()
    await rig.hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "entry_busy"
    assert len(rig.gateway.calls) == calls
    assert aside(rig) == ["outside_change"]
    assert issue(rig, LATCH) is not None  # an abort leaves the issue
    assert not unit_of(rig).stopping
    await restore(rig)
    assert aside(rig) == []


@pytest.mark.parametrize(
    "state", [ConfigEntryState.SETUP_IN_PROGRESS, ConfigEntryState.UNLOAD_IN_PROGRESS]
)
async def test_an_entry_setting_up_or_unloading_aborts_the_confirmation(
    rig: Rig, state: ConfigEntryState
) -> None:
    await step_aside(rig)
    found = issue(rig, LATCH)
    assert found is not None
    calls = len(rig.gateway.calls)
    assert rig.entry is not None
    manager, shown = await open_repair(rig.hass, found.issue_id)
    rig.entry.mock_state(rig.hass, state)
    try:
        result = await manager.async_configure(shown["flow_id"], {})
    finally:
        rig.entry.mock_state(rig.hass, ConfigEntryState.LOADED)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "entry_busy"
    assert len(rig.gateway.calls) == calls
    assert aside(rig) == ["outside_change"]


async def test_a_run_that_is_stopping_aborts_the_confirmation(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R6: the unit is stopping — its entry not yet marked unloading: abort ``entry_busy``,
    nothing changed."""
    await step_aside(rig)
    found = issue(rig, LATCH)
    assert found is not None
    calls = len(rig.gateway.calls)
    manager, shown = await open_repair(rig.hass, found.issue_id)
    unit = unit_of(rig)
    monkeypatch.setattr(unit, "_stopping", True)
    try:
        result = await manager.async_configure(shown["flow_id"], {})
    finally:
        monkeypatch.setattr(unit, "_stopping", False)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "entry_busy"
    assert len(rig.gateway.calls) == calls
    assert aside(rig) == ["outside_change"]
    assert unit.enabled


@pytest.mark.parametrize("data", [{"entry_id": GONE}], ids=["entry_gone"])
async def test_an_entry_that_is_gone_aborts_not_running(rig: Rig, data: dict[str, str]) -> None:
    """R6: the issue's entry is not there: abort ``not_running``, nothing written."""
    await step_aside(rig)
    calls = len(rig.gateway.calls)
    issue_id = raise_a_latch_issue(rig, GONE)
    result = await confirm_repair(rig.hass, issue_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_running"
    assert len(rig.gateway.calls) == calls
    assert aside(rig) == ["outside_change"]  # the entry that runs is not touched


async def test_an_entry_removed_while_the_flow_is_open_aborts_not_running(rig: Rig) -> None:
    await step_aside(rig)
    found = issue(rig, LATCH)
    assert found is not None
    assert rig.entry is not None
    manager, shown = await open_repair(rig.hass, found.issue_id)
    assert await rig.hass.config_entries.async_remove(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    calls = len(rig.gateway.calls)
    result = await manager.async_configure(shown["flow_id"], {})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_running"
    assert len(rig.gateway.calls) == calls


async def test_an_entry_that_is_not_loaded_aborts_not_running(rig: Rig) -> None:
    """R6: unloaded — disabled, or its settings unreadable — the entry has no unit to resume:
    abort ``not_running``, nothing written."""
    await step_aside(rig)
    found = issue(rig, LATCH)
    assert found is not None
    assert rig.entry is not None
    manager, shown = await open_repair(rig.hass, found.issue_id)
    assert await rig.hass.config_entries.async_unload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    assert rig.entry.state is ConfigEntryState.NOT_LOADED
    calls = len(rig.gateway.calls)
    result = await manager.async_configure(shown["flow_id"], {})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_running"
    assert len(rig.gateway.calls) == calls


async def test_an_entry_without_control_aborts_not_running(rig: Rig) -> None:
    """R6: monitoring only — no control unit: abort ``not_running``, nothing written."""
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=without_control(rig_options(rig.zones))
    )
    entry.add_to_hass(rig.hass)
    await set_up(rig, entry)
    assert entry.runtime_data.control is None
    issue_id = raise_a_latch_issue(rig, entry.entry_id)
    result = await confirm_repair(rig.hass, issue_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_running"
    await rig.advance(60)
    assert rig.gateway.calls == []


@pytest.mark.usefixtures("low_setpoint_off")
async def test_a_unit_that_only_hands_back_aborts_not_running_and_writes_nothing(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """R6: control left the options while a hand-back is owed — the unit that only hands back
    never takes the boiler: abort ``not_running``; the debt stays owed and is its own."""
    number = FakeNumber(rig.hass, value=45.0)
    number.register()
    number.set_available(False)  # the debt cannot be paid yet
    control = held_entity(number)
    state = {
        "controlling": True,
        "hand_back_pending": True,
        "latched": True,
        "latched_by": ["outside_change"],
        "taken_with": taken_with(rig, **control),
    }
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=without_control(rig_options(rig.zones))
    )
    entry.add_to_hass(rig.hass)
    seed_stores(hass_storage, entry, state, "0.2.2")
    await set_up(rig, entry)
    unit = entry.runtime_data.hand_back_unit
    assert unit is not None
    assert entry.runtime_data.control is None
    issue_id = raise_a_latch_issue(rig, entry.entry_id)
    result = await confirm_repair(rig.hass, issue_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_running"
    assert number.writes == []  # no new session, nothing taken
    assert unit.hand_back_owed  # the debt stays owed


async def test_confirming_with_control_switched_off_meanwhile_switches_nothing_on(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """R6: the user (or an automation, in another window) switched control off while the
    confirmation was open: the flow ends, nothing is written to the boiler, control is NOT
    switched on, and the wish stays off."""
    await step_aside(rig)
    found = issue(rig, LATCH)
    assert found is not None
    manager, shown = await open_repair(rig.hass, found.issue_id)
    await rig.switch(False)
    calls = len(rig.gateway.calls)
    result = await manager.async_configure(shown["flow_id"], {})
    await rig.hass.async_block_till_done()
    assert result["type"] in (FlowResultType.CREATE_ENTRY, FlowResultType.ABORT)
    assert len(rig.gateway.calls) == calls
    assert not control_on(rig)
    assert not unit_of(rig).enabled
    assert stored_control(hass_storage, rig)["enabled"] is False
    await rig.advance(60)
    assert len(rig.gateway.calls) == calls


async def test_confirming_after_off_and_on_meanwhile_restarts_nothing(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """R6: off and on by an automation cleared the latch while the confirmation was open: no latch
    any more — the flow ends, nothing is written, control is not restarted."""
    await step_aside(rig)
    found = issue(rig, LATCH)
    assert found is not None
    manager, shown = await open_repair(rig.hass, found.issue_id)
    await rig.switch(False)
    await rig.switch(True)
    await rig.advance(30)
    assert aside(rig) == []
    calls = len(rig.gateway.calls)
    rewritten = guard_rewritten_at(rig)
    result = await manager.async_configure(shown["flow_id"], {})
    await rig.hass.async_block_till_done()
    assert result["type"] in (FlowResultType.CREATE_ENTRY, FlowResultType.ABORT)
    assert len(rig.gateway.calls) == calls
    assert control_on(rig)
    assert unit_of(rig).enabled
    assert guard_rewritten_at(rig) == rewritten
    assert stored_control(hass_storage, rig)["enabled"] is True


async def test_confirming_twice_the_second_does_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R6: two windows hold the confirmation: the first restores control, the second finds no
    latch — nothing is written, and control is not stepped aside, stopped or restarted."""
    await step_aside(rig)
    found = issue(rig, LATCH)
    assert found is not None
    manager, first = await open_repair(rig.hass, found.issue_id)
    second = await manager.async_init(DOMAIN, data={"issue_id": found.issue_id})
    assert second["flow_id"] != first["flow_id"]
    done = await manager.async_configure(first["flow_id"], {})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await rig.advance(20)
    assert aside(rig) == []
    calls = len(rig.gateway.calls)
    saves = mark_saves(rig, monkeypatch)
    rewritten = guard_rewritten_at(rig)
    again = await manager.async_configure(second["flow_id"], {})
    await rig.hass.async_block_till_done()
    assert again["type"] in (FlowResultType.CREATE_ENTRY, FlowResultType.ABORT)
    assert len(rig.gateway.calls) == calls
    assert aside(rig) == []
    assert control_on(rig)
    assert guard_rewritten_at(rig) == rewritten
    assert all(snapshot["enabled"] is True for _writes, snapshot in saves)
    await rig.advance(20)
    assert rig.state("sensor", "control_state").state in ("heating", "idle")


@pytest.mark.parametrize(
    "data",
    [
        None,
        {},
        {"entry_id": None},
        {"entry_id": 5},
        {"entry_id": ["abc"]},
        {"entry_id": {"id": "abc"}},
        {"entry": "abc"},
    ],
    ids=repr,
)
async def test_issue_data_missing_or_of_a_wrong_type_gets_the_plain_confirmation(
    rig: Rig, data: dict[str, Any] | None
) -> None:
    """R6: Home Assistant's own confirm flow, no resume, no crash: the latch stays, nothing is
    written."""
    await step_aside(rig)
    found = issue(rig, LATCH)
    assert found is not None
    calls = len(rig.gateway.calls)
    flow = await async_create_fix_flow(rig.hass, found.issue_id, data)
    assert isinstance(flow, ConfirmRepairFlow)
    flow.hass = rig.hass
    flow.handler = DOMAIN
    flow.issue_id = found.issue_id
    result = await flow.async_step_confirm({})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await rig.advance(30)
    assert len(rig.gateway.calls) == calls
    assert aside(rig) == ["outside_change"]


async def test_other_issues_of_the_entry_keep_their_own_flows(rig: Rig) -> None:
    """R3's negative: only the latch issue resumes control — the error issue of an internal
    error (R8) and the other control issues get their plain confirmation."""
    entry_id = "abc"
    for issue_id in (
        f"control_error_{entry_id}",
        f"control_stopped_heating_{entry_id}",
        f"hand_back_control_error_{entry_id}",
        f"hand_back_boiler_link_lost_{entry_id}",
    ):
        flow = await async_create_fix_flow(rig.hass, issue_id, {"entry_id": entry_id})
        assert isinstance(flow, ConfirmRepairFlow), issue_id


# --- R7: off and on, and the action ---------------------------------------------------------


async def test_off_and_on_and_the_action_work_as_before(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """R7: ``set_control`` on while control is on and latched is no restore — nothing is
    written, the latch stays; off clears the latch and its issue and stores the wish off; on
    takes the boiler as a new session and stores it on."""
    await step_aside(rig)
    calls = len(rig.gateway.calls)
    await rig.switch(True)
    await rig.advance(20)
    assert len(rig.gateway.calls) == calls
    assert aside(rig) == ["outside_change"]
    assert issue(rig, LATCH) is not None
    await rig.switch(False)
    assert stored_control(hass_storage, rig)["enabled"] is False
    assert issue(rig, LATCH) is None
    await rig.switch(True)
    assert aside(rig) == []
    assert stored_control(hass_storage, rig)["enabled"] is True
    assert rig.gateway.setpoints()[-1] == EXPECTED
    assert issue(rig, LATCH) is None


async def test_the_error_issue_of_an_internal_error_is_still_cleared_by_off_and_on(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R8: not part of this change — an internal error keeps its own issue and is cleared by any
    change of the switch; there is no button for it."""
    await start(rig)
    unit = unit_of(rig)
    original = type(unit)._async_step

    async def broken(self: Any, now: float) -> None:
        raise RuntimeError("a bug")

    monkeypatch.setattr(type(unit), "_async_step", broken)
    await rig.switch(True)
    await rig.advance(40)
    assert "control_error" in rig.state("sensor", "control_state").attributes["blockers"]
    errors = [
        i
        for (domain, _key), i in ir.async_get(rig.hass).issues.items()
        if domain == DOMAIN and i.translation_key == "hand_back_control_error"
    ]
    assert errors
    assert not any(i.is_fixable for i in errors)
    monkeypatch.setattr(type(unit), "_async_step", original)
    await rig.switch(False)
    await rig.switch(True)
    assert "control_error" not in rig.state("sensor", "control_state").attributes["blockers"]


# --- R2: an old stored session after the update ----------------------------------------------


@pytest.mark.parametrize("key", ["return_after_outside_change", "return_after_switch_hand_back"])
@pytest.mark.parametrize("value", [True, False])
async def test_an_old_stored_session_with_the_option_gives_no_needless_hand_back(
    rig: Rig, hass_storage: dict[str, Any], key: str, value: bool
) -> None:
    """R2: the control section stored with the control state (``taken_with``) by the version
    before — the option on or off in it — is read as the migration leaves the options, so the
    first update alone never makes the stored section differ from the options: the restart
    restores the last command as ever, with no hand-back first."""
    from homeassistant.core import CoreState

    from .test_control import RESTORED, not_started, restorable

    rig.hass.set_state(CoreState.starting)
    not_started(rig)
    stored = restorable(rig, taken_with=taken_with(rig) | {key: value})
    await start_with_stored(rig, hass_storage, stored, "0.2.2")
    await rig.advance(10)
    assert rig.gateway.calls[:2] == [("setpoint", RESTORED), ("ch", True)]
    assert ("setpoint", 0.0) not in rig.gateway.calls  # never handed back first
    assert not unit_of(rig).hand_back_owed
    assert control_on(rig)


# --- W32: the restored session finds another controller that never lets go ----------------------
#
# ``research/2026-12-25-w32-restored-still-held-spec.md`` (S1–S8, the two amendments): the other
# controller keeps its value across the button — the gateway fake's ``forced`` stays set — and
# across off and on; the plugin asks for its own, reads the other's, and within about six minutes
# (S8) steps aside again: latched by ``outside_change``, the whole safe hand-back, the repair back,
# nothing written after. Where the step aside was not on the setpoint's own read-back, or nothing
# says what the other controller showed, the session is an ordinary one: "ignored from the start".

TOPOLOGIES = ["gateway_standalone", "gateway_with_thermostat"]
HOW = ["resume", "off_on"]
SEEN = {
    "target": CONFIRMED,
    "value": "62.0 °C",
}  # what the latch's issue stores (``_note_step_aside``)


def hold(rig: Rig, value: float | None) -> None:
    """The other controller holds ``value`` on the gateway, over every write, until told else."""
    rig.gateway.forced = value
    rig.gateway.publish()


async def end_session(rig: Rig, how: str) -> None:
    """The user ends the session: the button, or switching control off and on."""
    if how == "resume":
        result = await restore(rig)
        assert result["type"] is FlowResultType.CREATE_ENTRY
    else:
        await rig.switch(False)
        await rig.switch(True)


async def until_latched_again(rig: Rig, limit_s: float) -> float:
    """Seconds until control has stepped aside again — latched by ``outside_change`` anew."""
    elapsed = 0.0
    while elapsed < limit_s:
        await rig.advance(10)
        elapsed += 10.0
        if "outside_change" in aside(rig):
            return elapsed
    raise AssertionError(f"control did not step aside again within {limit_s:.0f} s")


async def assert_aside_for_good(rig: Rig) -> None:
    """Stepped aside the way another controller makes it: the whole safe hand-back was the last
    thing written, the latch's repair is back and fixable, the alarm names another controller and
    no ignored write; and nothing more is written however long the other one holds."""
    assert rig.state("sensor", "control_state").state == "handed_back"
    found = issue(rig, LATCH)
    assert found is not None
    assert found.is_fixable
    assert rig.state("binary_sensor", "alarm_outside_change").state == "on"
    assert rig.state("binary_sensor", "alarm_write_ignored").state == "off"
    calls = list(rig.gateway.calls)
    await rig.advance(600)
    assert rig.gateway.calls == calls
    assert rig.gateway.calls[-3:] == HAND_BACK


async def assert_ordinary_ignored(rig: Rig, seconds: float = 900.0) -> None:
    """An ordinary session whose setpoint is never taken: "ignored from the start" — information
    only, no step aside, no latch, no outside-change alarm; heating goes on through on/off."""
    await rig.advance(seconds)
    assert "outside_change" not in aside(rig)
    assert aside(rig) == []
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"
    assert rig.state("binary_sensor", "alarm_write_ignored").state == "on"
    assert rig.state("sensor", "control_state").state == "heating"
    assert issue(rig, LATCH) is None
    assert control_on(rig)
    count = len(rig.gateway.setpoints())
    await rig.advance(300)
    assert len(rig.gateway.setpoints()) == count  # the setpoint is not written again


@pytest.mark.parametrize("held", [60.0, 62.0], ids=["same_value", "another_value"])
@pytest.mark.parametrize("how", HOW)
@pytest.mark.parametrize("topology", TOPOLOGIES)
async def test_s2_s6_s8_a_restored_session_steps_aside_again_while_the_other_holds(
    rig: Rig, topology: str, how: str, held: float
) -> None:
    """S2, S4', S6, S8: the other controller holds its value across the button — or across off and
    on — whether the very value it showed at the latch or another: control asks for its own, reads
    the other's, and in about six minutes (not at once, not later than eight) steps aside again:
    latched by ``outside_change``, the safe hand-back last, the repair back, nothing written
    after. Where the other holds the value it had at the latch, S6 does not matter; where
    another, it must not."""
    await step_aside(rig, topology)
    await rig.advance(START_TRACE_S)  # the plugin's own start is a trace: no attempt counts
    hold(rig, held)
    mark = len(rig.gateway.calls)
    await end_session(rig, how)
    elapsed = await until_latched_again(rig, 480.0)
    assert elapsed >= 300.0  # three attempts of 120 s, not a step aside at the first sight
    assert aside(rig) == ["outside_change"]
    assert rig.gateway.setpoints()[mark:].count(EXPECTED) >= 3  # it did ask, three times
    await assert_aside_for_good(rig)


@pytest.mark.parametrize("topology", TOPOLOGIES)
async def test_s2_pressing_the_button_again_repeats_it(rig: Rig, topology: str) -> None:
    """S2: the other controller never lets go: each press of "Restore control" is followed by the
    same step aside, again and again — nothing is left worse by the second or third."""
    await step_aside(rig, topology)
    await rig.advance(START_TRACE_S)  # the plugin's own start is a trace: no attempt counts
    for held in (62.0, 60.0, 70.0):
        hold(rig, held)
        await end_session(rig, "resume")
        assert await until_latched_again(rig, 480.0) >= 300.0
        await assert_aside_for_good(rig)


@pytest.mark.parametrize("how", HOW)
async def test_s2_a_day_later_one_rewrite_goes_out_before_the_step_aside(
    rig: Rig, how: str
) -> None:
    """S2 (the one rewrite not spent — restored more than a day after it): a fourth send, the
    rewrite, comes after the three attempts, and only when it too is not read back within 120 s
    control steps aside: within 12 minutes, the same hand-back and repair."""
    await step_aside(rig, "gateway_standalone")
    await rig.advance(25 * 3600, step=300.0)
    hold(rig, 62.0)
    mark = len(rig.gateway.calls)
    await end_session(rig, how)
    elapsed = await until_latched_again(rig, 720.0)
    assert elapsed >= 420.0  # later than the spent rewrite's six minutes
    assert rig.gateway.setpoints()[mark:].count(EXPECTED) >= 4  # three attempts and the rewrite
    await assert_aside_for_good(rig)


@pytest.mark.parametrize("how", HOW)
@pytest.mark.parametrize("topology", TOPOLOGIES)
async def test_s2_the_other_controller_gone_control_heats_on_for_an_hour(
    rig: Rig, topology: str, how: str
) -> None:
    """S2, S7, negative: the other controller let go before the button: the plugin's value is read
    back, control heats as in any restored session, and an hour later still — no step aside, no
    ignored write, no hand-back written."""
    await step_aside(rig, topology)  # the other controller is gone
    mark = len(rig.gateway.calls)
    await end_session(rig, how)
    await rig.advance(3600, step=30.0)
    assert aside(rig) == []
    assert issue(rig, LATCH) is None
    assert rig.state("sensor", "control_state").state == "heating"
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"
    assert rig.state("binary_sensor", "alarm_write_ignored").state == "off"
    assert rig.gateway.setpoints()[-1] == EXPECTED
    assert ("setpoint", 0.0) not in rig.gateway.calls[mark:]
    assert control_on(rig)


async def start_with_a_stored_latch(
    rig: Rig,
    hass_storage: dict[str, Any],
    latched_by: list[str],
    seen: Any,
    topology: str,
    held: float = 62.0,
) -> None:
    """A run restarted over a latch an earlier run stored, the other controller holding ``held``
    from before it started; past the five minutes the unit's own start counts as a trace."""
    if topology == "gateway_standalone":
        rig.gateway.thermostat = 0.0
    hold(rig, held)
    control: dict[str, Any] = {
        "enabled": True,
        "latched": True,
        "latched_by": latched_by,
        "rewritten_at": START.timestamp() - 3600.0,  # the day's rewrite is spent
    }
    if seen is not None:
        control["step_aside_seen"] = seen
    await start_with_stored(rig, hass_storage, control, topology=topology)
    await rig.advance(310)
    assert set(aside(rig)) == set(latched_by)
    assert issue(rig, LATCH) is not None


@pytest.mark.parametrize("how", HOW)
@pytest.mark.parametrize("topology", TOPOLOGIES)
@pytest.mark.parametrize(
    "latched_by",
    [["outside_change"], ["pressure_low", "outside_change"]],
    ids=["outside_change", "outside_change_among_others"],
)
async def test_s4_a_latch_stored_before_a_restart_steps_aside_again_too(
    rig: Rig,
    hass_storage: dict[str, Any],
    topology: str,
    how: str,
    latched_by: list[str],
) -> None:
    """S4', S4'': the latch of another controller on the setpoint's read-back — with its value —
    comes back from the store after a restart: the button or off and on, the other still
    holding another value — the same step aside, whether ``outside_change`` is the latch's only
    cause or one of several."""
    await start_with_a_stored_latch(rig, hass_storage, latched_by, SEEN, topology, held=64.0)
    await end_session(rig, how)
    await until_latched_again(rig, 480.0)
    assert "outside_change" in aside(rig)
    assert rig.state("binary_sensor", "alarm_outside_change").state == "on"
    assert rig.state("sensor", "control_state").state == "handed_back"
    calls = list(rig.gateway.calls)
    await rig.advance(600)
    assert rig.gateway.calls == calls  # nothing written after


NOT_A_SETPOINT_LATCH = [
    pytest.param(["write_ignored"], SEEN, id="write_ignored_latch"),
    pytest.param(["outside_change"], None, id="no_value_stored"),
    pytest.param(["outside_change"], {}, id="empty_value_stored"),
    pytest.param(["outside_change"], {"target": CONFIRMED}, id="no_value"),
    pytest.param(["outside_change"], {"value": "62.0 °C"}, id="no_target"),
    pytest.param(["outside_change"], {"target": CONFIRMED, "value": "-"}, id="value_dash"),
    pytest.param(["outside_change"], {"target": CONFIRMED, "value": "unknown"}, id="value_word"),
    pytest.param(["outside_change"], {"target": CONFIRMED, "value": ""}, id="value_empty"),
    pytest.param(["outside_change"], {"target": CONFIRMED, "value": "nan °C"}, id="value_nan"),
    pytest.param(["outside_change"], {"target": CONFIRMED, "value": "inf °C"}, id="value_inf"),
    pytest.param(["outside_change"], {"target": CONFIRMED, "value": 62.0}, id="value_a_number"),
    pytest.param(["outside_change"], {"target": CONFIRMED, "value": ["62.0"]}, id="value_a_list"),
    pytest.param(["outside_change"], {"target": 7, "value": "62.0 °C"}, id="target_a_number"),
    pytest.param(["outside_change"], "62.0 °C", id="seen_a_string"),
    pytest.param(["outside_change"], ["62.0 °C"], id="seen_a_list"),
    pytest.param(["outside_change"], {"target": CH_ECHO, "value": "off"}, id="heating_switch"),
    pytest.param(
        ["outside_change"], {"target": "switch.some_external", "value": "on"}, id="other_switch"
    ),
    pytest.param(
        ["outside_change"],
        {"target": "sensor.not_the_read_back", "value": "62.0 °C"},
        id="other_target",
    ),
]


@pytest.mark.parametrize("how", HOW)
@pytest.mark.parametrize(("latched_by", "seen"), NOT_A_SETPOINT_LATCH)
async def test_s4_a_latch_not_found_on_the_setpoints_read_back_is_an_ordinary_session(
    rig: Rig, hass_storage: dict[str, Any], latched_by: list[str], seen: Any, how: str
) -> None:
    """S4'' (and the owner's open question kept): a stored latch of the setpoint's ignored write,
    one from the heating switch or another switch, from an unknown target, with a value missing
    or that is no number (a string, nan, inf, a list), or a seen record of the wrong shape: the
    button, or off and on, starts an ordinary session — the setpoint ignored from the start,
    information only, heating goes on; no step aside, however long the other one holds."""
    await start_with_a_stored_latch(rig, hass_storage, latched_by, seen, "gateway_standalone")
    mark = len(rig.gateway.calls)
    await end_session(rig, how)
    await assert_ordinary_ignored(rig, 1200.0)
    assert ("ch", True) in rig.gateway.calls[mark:]  # heating goes on through on/off
    assert ("setpoint", 0.0) not in rig.gateway.calls[mark:]  # no hand-back


@pytest.mark.parametrize(
    ("seen_value", "held", "again"),
    [
        ("62.0 °C", 30.0, False),  # lower than asked and not the latch's: the boiler's limit
        ("30.0 °C", 30.0, True),  # lower than asked but the very value of the latch
        ("62.0 °C", 62.0, True),  # the latch's value, above what is asked
        ("62.0 °C", 50.0, True),  # above what is asked, not the latch's
    ],
    ids=["limit_like", "lower_equal_latch", "latch_value", "above_asked"],
)
@pytest.mark.parametrize("how", HOW)
async def test_s2_a_lower_read_back_is_the_boilers_limit_unless_it_is_the_latchs_value(
    rig: Rig,
    hass_storage: dict[str, Any],
    seen_value: str,
    held: float,
    again: bool,
    how: str,
) -> None:
    """S2'': the read-back below every value control asked and another than the latch's may be the
    boiler's own limit, which must not cost a stand-alone house its heating: "ignored from the
    start" as today. Equal to the latch's value, or not below what was asked, it is another
    controller."""
    seen = {"target": CONFIRMED, "value": seen_value}
    await start_with_a_stored_latch(
        rig, hass_storage, ["outside_change"], seen, "gateway_standalone", held=held
    )
    await end_session(rig, how)
    if again:
        await until_latched_again(rig, 480.0)
        await assert_aside_for_good(rig)
    else:
        await assert_ordinary_ignored(rig, 1200.0)


# --- S5': what stays as it was ---------------------------------------------------------------


async def ordinary_session(rig: Rig, hass_storage: dict[str, Any], how: str, topology: str) -> None:
    """A session that follows no step aside — the other controller holding its value from before
    the plugin — brought about as ``how`` says."""
    standalone = topology == "gateway_standalone"
    if how == "restart":
        if standalone:
            rig.gateway.thermostat = 0.0
        hold(rig, 62.0)
        await start_with_stored(
            rig,
            hass_storage,
            {"enabled": True, "rewritten_at": START.timestamp() - 3600.0},
            topology=topology,
        )
        await rig.advance(310)
        return
    if how == "first_start":
        if standalone:
            rig.gateway.thermostat = 0.0
        hold(rig, 62.0)
        await start(rig, topology=topology)
        await rig.advance(310)
        await rig.switch(True)
        return
    if how == "off_on_with_no_latch":
        if standalone:
            rig.gateway.thermostat = 0.0
            rig.gateway.publish()
        await start(rig, topology=topology)
        await rig.advance(310)
        await rig.switch(True)
        await rig.advance(60)
    else:  # twice: a flagged session, ended by hand again, with nothing latched in it
        await step_aside(rig, topology)
        await end_session(rig, "resume" if how == "after_resume" else "off_on")
        await rig.advance(60)
        assert aside(rig) == []
    await rig.switch(False)
    hold(rig, 62.0)
    await rig.switch(True)


@pytest.mark.parametrize(
    "how",
    ["first_start", "restart", "off_on_with_no_latch", "after_resume", "after_off_on"],
)
@pytest.mark.parametrize("topology", TOPOLOGIES)
async def test_s5_the_other_starts_stay_ignored_from_the_start(
    rig: Rig, hass_storage: dict[str, Any], topology: str, how: str
) -> None:
    """S5', the flag serves one session (S4'): a first start, a restart, off and on with no
    ``outside_change`` latch before, and off and on once more after a restored session in which
    nothing latched — the other controller holding its value from before the plugin — end in
    "ignored from the start", as today: information only, no step aside, heating goes on; and the
    setpoint is not written again. (Unchanged behaviour: these pass without the new code.)"""
    await ordinary_session(rig, hass_storage, how, topology)
    await assert_ordinary_ignored(rig, 1200.0)


@pytest.mark.parametrize(
    ("seen_value", "held", "again"),
    [
        ("86.0 °F", 30.0, True),  # 30 °C: converted, it is the very value held
        ("143.6 °F", 30.0, False),  # 62 °C: not the value held, a lower one: the boiler's limit
        ("143.6 °F", 64.0, True),  # 62 °C: the other one holds above what was asked
        ("303.15 K", 30.0, True),  # Kelvin: 30 °C likewise
        ("30.0 xyz", 30.0, False),  # a broken unit: no value, an ordinary session
        ("30.0 °X", 30.0, False),
        ("30.0", 30.0, False),  # no unit
        ("30.0 °C extra", 30.0, False),
    ],
    ids=[
        "f_equal",
        "f_other",
        "f_above",
        "kelvin",
        "unit_word",
        "unit_degree",
        "no_unit",
        "trailing",
    ],
)
@pytest.mark.parametrize("how", HOW)
async def test_s4_a_stored_value_is_read_in_its_own_unit_and_a_broken_unit_is_no_value(
    rig: Rig,
    hass_storage: dict[str, Any],
    seen_value: str,
    held: float,
    again: bool,
    how: str,
) -> None:
    """S4'': the value the latch stored is read with its unit and converted to °C before it is
    compared with the read-back: 86.0 °F is 30 °C, so a lower value held equal to it is the other
    controller; a unit that is none (a word, an unknown sign, none, a tail) makes it no value at
    all — an ordinary session, "ignored from the start", whatever the number."""
    seen = {"target": CONFIRMED, "value": seen_value}
    await start_with_a_stored_latch(
        rig, hass_storage, ["outside_change"], seen, "gateway_standalone", held=held
    )
    await end_session(rig, how)
    if again:
        await until_latched_again(rig, 480.0)
        await assert_aside_for_good(rig)
    else:
        await assert_ordinary_ignored(rig, 1200.0)


@pytest.mark.parametrize("topology", TOPOLOGIES)
async def test_s4_a_reload_between_off_and_on_makes_an_ordinary_session(
    rig: Rig, topology: str
) -> None:
    """S4' (reported, not worked round: no stored key): control stepped aside, the user switches it
    off, the entry is reloaded — the memory of the setpoint seen is the run's, not stored — and
    then on, the other controller still holding its value: "ignored from the start" as for any
    start after a reload; no step aside."""
    await step_aside(rig, topology)
    hold(rig, 62.0)
    await rig.switch(False)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    await rig.advance(310)  # the unit's own start is a trace for five minutes
    await rig.switch(True)
    await assert_ordinary_ignored(rig, 1200.0)
