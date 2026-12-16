"""I23.5.6 (b), negative: the stop. Where a save may not carry control — a route that holds its
value, a timeout the device does not keep to a minute, a route the save changed, control
switched off or out of the options, a hand-back owed, a write that failed, a latch, "off", a cap,
a mixing drive, a store that fails, a step that hangs, a final keep-alive that fails — the
unload hands back as it did before: the whole hand-back through the route the boiler was taken
with, journaled ``handed_back``, never ``kept_at_save``. Written from
``plan-0.2.5-i23-5.md`` ("The rule built" R1, R2; "Tests", "Negative: the stop"), not from the
code.
"""

# The control tests' fixtures are imported by name: each test's parameter of that name is the
# fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.journal import Kind

from .carry_helpers import (
    OLD_WATER,
    TIMEOUT_ENTITY,
    Up,
    bring_up,
    changed,
    collect_issues,
    lowered,
    owed_issue,
    owed_issue_events,
    save,
    settle_reload,
)
from .test_control import (  # the fixtures come with them
    HAND_BACK,
    LOWEST,
    FakeNumber,
    FakeRelay,
    FakeSwitch,
    Rig,
    add_entry,
    held_entity,
    low_setpoint_off,  # noqa: F401
    options,
    relay,  # noqa: F401
    relay_options,
    rig,  # noqa: F401
    set_up,
)

pytestmark = [
    pytest.mark.usefixtures("enable_custom_integrations"),
    pytest.mark.usefixtures("low_setpoint_off"),
]


@pytest.fixture(autouse=True)
def _no_wait_for_a_late_report(monkeypatch: pytest.MonkeyPatch) -> None:
    """The stop's hand-back waits up to ``STOP_REPORT_WAIT_S`` of real time for a device that
    reports late; the fakes never do, and a save's reload would wait it out at every save."""
    from custom_components.vtherm_smart_boiler import control

    monkeypatch.setattr(control, "STOP_REPORT_WAIT_S", 0.0)


def interval(minutes: int = 2) -> Callable[[dict[str, Any]], None]:
    """A save that changes the decision interval only — outside every route."""

    def change(saved: dict[str, Any]) -> None:
        saved["control"]["decision_interval_min"] = minutes

    return change


def whole(calls: list[tuple[str, Any]]) -> bool:
    """The whole gateway hand-back, ``CS=<lowest>``, ``CH=1``, ``CS=0``, in a row."""
    return any(calls[i : i + 3] == HAND_BACK for i in range(len(calls)))


def journal_after_save(up: Up) -> list[Kind]:
    """The journal's kinds from the last settings save on."""
    kinds = up.journal_kinds()
    return kinds[len(kinds) - 1 - kinds[::-1].index(Kind.SETTINGS) :]


def assert_handed_back_not_kept(up: Up, *, timeout_route: bool = False) -> None:
    """The save's reload handed the boiler back: ``handed_back`` in the journal after the
    settings entry, and never ``kept_at_save``. On a timeout route the device shows the release
    only once its own timeout has run, so the stop journals it as not confirmed yet (as it did
    before): ``timeout_route`` accepts that kind in its place."""
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    after = journal_after_save(up)
    if timeout_route:
        assert Kind.HANDED_BACK in after or Kind.HAND_BACK_UNCONFIRMED in after
    else:
        assert Kind.HANDED_BACK in after


# --- routes that hold what they are given ---------------------------------------------------


async def test_a_held_entity_is_handed_back_whole_at_the_save(rig: Rig) -> None:
    """An ESPHome-style held setpoint, value hand-back: the device keeps what it is given and
    the plugin could never let it go by lapsing — the save hands the value back, then control
    takes the boiler again."""
    number = FakeNumber(rig.hass, value=45.0)
    number.register()
    entry = add_entry(rig, options(rig.zones, **held_entity(number)))
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(60)
    up = Up(rig, "held", number)
    before = len(number.writes)
    collect = collect_issues(rig)
    await save(up, interval())
    since = number.writes[before:]
    assert 50.0 in since[:2], since  # the hand-back value (after the lowest), first
    assert since[-1] not in (50.0, LOWEST)  # then the new run's own water
    assert_handed_back_not_kept(up)
    assert owed_issue_events(collect, entry.entry_id) == []
    assert rig.state("binary_sensor", "control").state == "on"


async def test_a_value_hand_back_on_an_expiring_setpoint_is_handed_back_at_the_save(
    rig: Rig,
) -> None:
    """The setpoint lapses, but the hand-back is a value, not the timeout: the save writes the
    value and hands back as before."""
    number = FakeNumber(rig.hass, value=45.0)
    number.register()
    value_back = TIMEOUT_ENTITY | {
        "hand_back": "value",
        "hand_back_value": 50,
        "hand_back_value_effect": "own_control",
        "setpoint_entity": number.entity_id,
        "confirmed_entity": number.entity_id,
    }
    await set_up(rig, add_entry(rig, options(rig.zones, **value_back)))
    await rig.switch(True)
    await rig.advance(60)
    up = Up(rig, "value", number)
    before = len(number.writes)
    await save(up, interval())
    assert 50.0 in number.writes[before : before + 2], number.writes[before:]
    assert_handed_back_not_kept(up)


async def test_a_switch_hand_back_is_handed_back_at_the_save(rig: Rig) -> None:
    """The hand-back turns off an entity that enables external control (expiring, so the
    setpoint lapses too): not the timeout — the save turns it off, then control takes it again."""
    number = FakeNumber(rig.hass, value=45.0)
    number.register()
    external = FakeSwitch(rig.hass, entity_id="input_boolean.fake_external", on=False)
    external.register()
    switched = TIMEOUT_ENTITY | {
        "hand_back": "switch",
        "hand_back_entity": external.entity_id,
        "hand_back_entity_write_type": "expiring",
        "setpoint_entity": number.entity_id,
        "confirmed_entity": number.entity_id,
    }
    await set_up(rig, add_entry(rig, options(rig.zones, **switched)))
    await rig.switch(True)
    await rig.advance(60)
    up = Up(rig, "switch", number)
    assert external.writes[-1] is True  # held on while control has the boiler
    before = len(external.writes)
    await save(up, interval())
    assert False in external.writes[before:]  # turned off at the unload
    assert_handed_back_not_kept(up)


async def test_a_held_heating_switch_on_an_expiring_setpoint_hands_back(rig: Rig) -> None:
    """EMS-ESP's options with a heating switch picked that holds what it is given (R1.6, fact
    21: a held switch that is written is never carried): the save hands back — the lowest water
    temperature on the timeout route — and journals it."""
    number = FakeNumber(rig.hass, value=45.0)
    number.register()
    heating = FakeSwitch(rig.hass)
    heating.register()
    entity = TIMEOUT_ENTITY | {
        "setpoint_entity": number.entity_id,
        "confirmed_entity": number.entity_id,
        "ch_entity": heating.entity_id,
        "ch_write_type": "held",
        "hand_back_timeout_min": 1,
    }
    found = options(rig.zones, **entity)
    found["boiler"] |= {"connection": "ems_esp", "control_mode": "full"}
    await set_up(rig, add_entry(rig, found))
    await rig.switch(True)
    await rig.advance(60)
    up = Up(rig, "held_switch", number)
    before = len(number.writes)
    await save(up, interval())
    assert LOWEST in number.writes[before:]
    assert_handed_back_not_kept(up, timeout_route=True)


async def test_the_relay_goes_to_its_rest_state_at_the_save(rig: Rig, relay: FakeRelay) -> None:
    """A relay on the thermostat terminals never lapses by itself: the save hands it to its
    rest state, off, and the new run switches it on again."""
    entry = add_entry(rig, relay_options(rig.zones))
    assert await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done()
    rig.entry = entry
    await rig.switch(True)
    assert relay.calls == [True]
    up = Up(rig, "relay")
    await save(up, interval())
    assert relay.calls[:2] == [True, False]  # the rest state at the unload
    await rig.advance(10)
    assert relay.calls[-1] is True  # the new run takes it again
    assert_handed_back_not_kept(up)


# --- the device's timeout on a picked entity --------------------------------------------------


@pytest.mark.parametrize(
    "stored",
    [
        pytest.param({}, id="nothing_stored"),
        pytest.param({"hand_back_timeout_min": None}, id="empty"),
        pytest.param({"hand_back_timeout_min": 5}, id="five_minutes"),
        pytest.param({"hand_back_timeout_min": 61}, id="sixty_one_hand_edited"),
        pytest.param({"hand_back_timeout_min": 0}, id="zero"),
        pytest.param({"hand_back_timeout_min": -1}, id="negative"),
        pytest.param({"hand_back_timeout_min": 0.5}, id="half_a_minute"),
        pytest.param({"hand_back_timeout_min": "abc"}, id="text"),
        pytest.param({"hand_back_timeout_min": "1"}, id="one_as_text"),
        pytest.param({"hand_back_timeout_min": True}, id="a_flag"),
        pytest.param({"hand_back_timeout_min": float("nan")}, id="nan"),
        pytest.param({"hand_back_timeout_min": float("inf")}, id="infinite"),
    ],
)
async def test_a_picked_entity_whose_timeout_is_not_one_minute_hands_back(
    rig: Rig, stored: dict[str, Any]
) -> None:
    """D5 and R1.6: a picked entity carries only with the device's timeout stored as exactly
    1 min — read raw; nothing stored, an empty field, 5 min, 61 (a hand edit), text (even "1"),
    a flag, NaN or infinite never carry: the save hands back, the lowest water temperature on
    the timeout route."""
    number = FakeNumber(rig.hass, value=45.0)
    number.register()
    entity = TIMEOUT_ENTITY | {
        "setpoint_entity": number.entity_id,
        "confirmed_entity": number.entity_id,
    }
    await set_up(rig, add_entry(rig, options(rig.zones, **entity, **stored)))
    await rig.switch(True)
    await rig.advance(60)
    up = Up(rig, "picked", number)
    before = len(number.writes)
    await save(up, interval())
    assert LOWEST in number.writes[before:], number.writes[before:]
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert rig.state("binary_sensor", "control").state == "on"  # control resumes, afresh


# --- control switched off, or taken out of the options --------------------------------------


async def test_control_switched_off_in_the_same_save_is_handed_back_before_the_reload(
    rig: Rig,
) -> None:
    """The settings window switches control off and saves another change with it: the switch
    hands back at once — the whole hand-back, no keep-alive before it —, and the reload's run
    starts off and writes nothing."""
    from homeassistant.data_entry_flow import FlowResultType

    from . import control_chain
    from .test_control_settings import control_on, mode_form, shown, started

    await started(rig)
    await rig.switch(True)
    await rig.advance(60)
    assert rig.entry is not None
    running = rig.entry.runtime_data
    before = len(rig.gateway.calls)
    options_flow = rig.hass.config_entries.options
    form = await mode_form(rig.hass, rig.entry.entry_id)
    menu = await options_flow.async_configure(form["flow_id"], {**shown(form), "control_on": False})
    water = await options_flow.async_configure(menu["flow_id"], {"next_step_id": "hot_water"})
    answer = {k: v for k, v in control_chain.form_values(water).items() if v is not None}
    answer["dhw_priority"] = not answer["dhw_priority"]
    menu = await options_flow.async_configure(water["flow_id"], answer)
    done = await options_flow.async_configure(menu["flow_id"], {"next_step_id": "save"})
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert rig.entry.runtime_data is not running  # reloaded
    since = rig.gateway.calls[before:]
    assert since == HAND_BACK, since  # nothing but the whole hand-back, once
    assert not control_on(rig)
    await rig.advance(120)
    assert rig.gateway.calls[before:] == HAND_BACK  # the new run starts off: writes nothing
    assert Kind.KEPT_AT_SAVE not in [e.kind for e in rig.entry.runtime_data.journal.entries]


@pytest.mark.parametrize(
    "taken_out",
    [
        pytest.param("no_control_section", id="no_control_section"),
        pytest.param("monitoring_only", id="monitoring_only"),
    ],
)
async def test_control_taken_out_of_the_options_is_handed_back_at_the_unload(
    rig: Rig, taken_out: str
) -> None:
    """The saved options hold no control section, or control as "Monitoring only": the unload
    hands back whole through the route the boiler was taken with, and nothing is written by
    the reload's run."""
    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)

    def change(saved: dict[str, Any]) -> None:
        if taken_out == "no_control_section":
            del saved["control"]
        else:
            saved["control"] |= {"topology": "monitor_mode"}

    await save(up, change)
    assert rig.gateway.calls[before:] == HAND_BACK, rig.gateway.calls[before:]
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert Kind.HANDED_BACK in journal_after_save(up)
    await rig.advance(120)
    assert rig.gateway.calls[before:] == HAND_BACK  # nothing written afterwards


def _no_helper(saved: dict[str, Any]) -> None:
    del saved["control"]["vt_boiler_helper"]  # VT's central boiler helper not named any more


def _contradictory_topology(saved: dict[str, Any]) -> None:
    saved["control"] |= {"topology": "gateway_standalone", "thermostat_kind": "opentherm"}


def _control_of_another_shape(saved: dict[str, Any]) -> None:
    saved["control"] = ["not", "a", "section"]


def _signals_of_another_shape(saved: dict[str, Any]) -> None:
    saved["signals"] = "flame"


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(_no_helper, id="vt_helper_not_named"),
        pytest.param(_contradictory_topology, id="contradictory_topology"),
        pytest.param(_control_of_another_shape, id="control_of_another_shape"),
        pytest.param(_signals_of_another_shape, id="signals_of_another_shape"),
    ],
)
async def test_saved_options_with_a_blocker_or_unreadable_are_handed_back_at_the_unload(
    rig: Rig, change: Callable[[dict[str, Any]], None]
) -> None:
    """Saved options that bring a blocker (no helper, a topology its answer contradicts) or
    cannot be read: the run being replaced hands back whole at the unload; the reload's own
    reports are as before — control does not take the boiler. Nothing raises."""
    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)
    await save(up, change)
    assert rig.gateway.calls[before:][:3] == HAND_BACK, rig.gateway.calls[before:]
    if rig.entry is not None and hasattr(rig.entry, "runtime_data"):  # the setup may have failed
        assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    after = len(rig.gateway.calls)
    await rig.advance(120)
    assert rig.gateway.calls[after:] == []  # control takes nothing under a blocker
    assert owed_issue(rig) is None  # the hand-back was made


# --- a hand-back owed, a read-back that shows another value, a write that failed ---------------


async def test_a_hand_back_already_owed_is_not_carried(rig: Rig) -> None:
    """The earlier hand-back — control switched off — never got through (the gateway keeps its
    override): a debt is owed when the save comes. No keep-alive, no carry: the stop tries
    again, and the debt stays shown with its persistent issue, as today."""
    up = await bring_up(rig, "gateway_thermostat")
    rig.gateway.ignore_release = True  # CS=0 returns, the gateway keeps the override
    await rig.switch(False)
    assert up.unit.hand_back_owed
    before = len(rig.gateway.calls)
    await save(up, interval())
    since = rig.gateway.calls[before:]
    assert [v for kind, v in since if kind == "setpoint" and v > LOWEST] == []  # no keep-alive
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert Kind.HANDED_BACK not in journal_after_save(up)  # never said to be made
    found = owed_issue(rig)
    assert found is not None
    assert found.is_persistent


@pytest.mark.parametrize("route", ["gateway_thermostat", "ems_esp_one_minute"])
async def test_a_read_back_showing_another_value_is_handed_back(rig: Rig, route: str) -> None:
    """At the save the device shows a value that is not the plugin's — the override lapsed, or
    a third value: it is not held any more, so nothing is kept alive: the hand-back."""
    up = await bring_up(rig, route)
    before = len(up.calls())
    if up.number is not None:
        up.number.publish(52.0)  # the device's own value, not the plugin's 37.3
    else:
        rig.gateway.override = None  # lapsed: the thermostat's own request shows
        rig.gateway.publish()
    await save(up, interval())
    since = up.calls()[before:]
    assert lowered(since) != [], since
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    if up.gateway:
        assert whole(since)


async def test_the_last_setpoint_write_failing_is_handed_back_on_an_entity(rig: Rig) -> None:
    """The step before the save wrote the setpoint and the service raised: the last write did
    not go through, so the carry cannot be dated from it — the hand-back, the lowest water
    temperature, and no final keep-alive of the refused value."""
    up = await bring_up(rig, "ems_esp_one_minute")
    assert up.number is not None
    up.number.refuse = OLD_WATER  # the next keep-alive's value raises
    await rig.advance(40)  # a keep-alive is due: it fails
    before = len(up.number.writes)
    await save(up, interval())
    assert LOWEST in up.number.writes[before:], up.number.writes[before:]
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()


async def test_the_last_setpoint_write_failing_is_handed_back_on_a_gateway(rig: Rig) -> None:
    """The gateway's last write was reported failed (a timeout): the carry is refused and the
    whole hand-back is sent, owed and shown as today."""
    up = await bring_up(rig, "gateway_thermostat")
    rig.gateway.fail_after = True
    await rig.advance(40)  # a keep-alive is due: it arrives, the call reports a failure
    before = len(rig.gateway.calls)
    await save(up, interval())
    since = rig.gateway.calls[before:]
    assert since[:3] == HAND_BACK, since
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()


# --- a latch, an internal error -------------------------------------------------------------


async def test_a_latch_is_kept_and_nothing_is_carried(rig: Rig) -> None:
    """Another controller holds its own value: the plugin rewrote once, then stepped aside —
    handed back and latched. A save then carries nothing, keeps the latch, and the reload's run
    does not fight the other controller."""
    up = await bring_up(rig, "gateway_thermostat")
    rig.gateway.forced = 60.0
    await rig.advance(200)
    assert rig.state("sensor", "control_state").state == "handed_back"
    assert up.unit.stored()["latched"] is True
    before = len(rig.gateway.calls)
    await save(up, interval())
    await rig.advance(120)
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert [v for kind, v in rig.gateway.calls[before:] if kind == "setpoint" and v > LOWEST] == []
    assert up.entry.runtime_data.control.stored()["latched"] is True  # the latch kept
    assert rig.state("sensor", "control_state").state == "handed_back"


async def test_an_internal_error_is_kept_and_nothing_is_carried(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A step that raised handed back and blocked control until it is switched off and on: a
    save carries nothing and writes nothing to the boiler; the block stays."""
    from custom_components.vtherm_smart_boiler import control as control_module

    up = await bring_up(rig, "gateway_thermostat")

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(control_module, "loop_step", broken)
    await rig.advance(10)
    assert rig.state("binary_sensor", "alarm_control_error").state == "on"
    monkeypatch.undo()
    before = len(rig.gateway.calls)
    await save(up, interval())
    await rig.advance(60)
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert [v for kind, v in rig.gateway.calls[before:] if kind == "setpoint" and v > LOWEST] == []
    assert "control_error" in rig.state("binary_sensor", "control").attributes["blockers"]


# --- "off" as the last command ---------------------------------------------------------------


async def test_a_save_while_control_holds_off_hands_back_whole_and_leaves_no_ch_off(
    rig: Rig,
) -> None:
    """D4: the rooms stopped calling and control holds "off" — heating switched off, ``CH=0``
    — when the save comes: it is not carried (a ``CH=0`` left in the gateway would mask any later
    controller's setpoint): the whole hand-back, ``CH=1`` included; no ``CH=0`` after it."""
    up = await bring_up(rig, "gateway_thermostat")
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.advance(130)  # VT's "off" is held two minutes
    assert rig.gateway.calls[-1] == ("ch", False)
    before = len(rig.gateway.calls)
    await save(up, interval())
    since = rig.gateway.calls[before:]
    assert since[:3] == HAND_BACK, since
    # No CH=0 left behind by the unload: the first heating write is the hand-back's CH=1. (The
    # reload's run decides "off" afresh and may write its own CH=0 after the hand-back.)
    assert next(v for kind, v in since if kind == "ch") is True
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()


async def test_a_save_while_ems_esp_holds_off_hands_back_whole(rig: Rig) -> None:
    """EMS-ESP's "off" is the setpoint 0, repeated: not carried (D4), the lowest water
    temperature is written as the hand-back, not left at 0 for a lapse to the panel's."""
    up = await bring_up(rig, "ems_esp_one_minute")
    assert up.number is not None
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.advance(130)
    assert up.number.writes[-1] == 0.0
    before = len(up.number.writes)
    await save(up, interval())
    assert LOWEST in up.number.writes[before:], up.number.writes[before:]
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()


# --- a legacy cap, a mixing drive, a store that fails ----------------------------------------


async def test_a_legacy_modulation_cap_in_force_is_handed_back_and_released(rig: Rig) -> None:
    """R1.5: a cap an earlier version applied is still in force (its entity keeps the value):
    the save is not carried. The hand-back is made and the cap's release goes on as before."""
    from .test_control import FakeCap

    cap = FakeCap(rig.hass, stuck=True)
    cap.register()

    def with_cap(saved: dict[str, Any]) -> None:
        saved["control"]["modulation_cap_entity"] = cap.entity_id

    up = await bring_up(rig, "ems_esp_one_minute", edit=with_cap)
    assert up.number is not None
    # The stored flag of a cap in force, as the last version left it (set on the running unit,
    # whose release the cap's entity does not show).
    up.unit._cap.in_force = True
    before = len(up.number.writes)
    await save(up, interval())
    assert LOWEST in up.number.writes[before:], up.number.writes[before:]
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert 100.0 in cap.writes  # the cap's release, as before


async def test_a_mixing_drive_holding_its_entity_is_handed_back_with_the_boiler(rig: Rig) -> None:
    """R1.5: a mixing valve the plugin drives is open when the save comes: the carry is refused
    — the whole boiler hand-back, and the mixing drive's own — and control starts afresh."""
    from .test_control_mixing import VALVE, mixed, start_mixing

    writes = await start_mixing(rig)
    mixed(rig, "20.0")
    await rig.switch(True)
    await rig.advance(90)
    assert [v for e, v in writes if e == VALVE][-1] > 0  # the valve is open
    up = Up(rig, "mixing")
    before = len(rig.gateway.calls)
    valve_before = len([1 for e, _ in writes if e == VALVE])
    await save(up, interval())
    since = rig.gateway.calls[before:]
    assert since[:3] == HAND_BACK, since
    assert len([1 for e, _ in writes if e == VALVE]) > valve_before  # the drive handed back too
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()


@pytest.mark.parametrize("route", ["gateway_thermostat", "ems_esp_one_minute"])
async def test_a_control_store_that_is_failing_is_not_carried(rig: Rig, route: str) -> None:
    """PB-16: the control store has failed to write: a carry that rests on a stored state the
    next run cannot read is refused — the whole hand-back, nothing kept alive before it."""
    up = await bring_up(rig, route)
    before = len(up.calls())
    up.entry.runtime_data.control_store_failing = True
    await save(up, interval())
    since = up.calls()[before:]
    assert lowered(since) != [], since
    assert since[0][1] <= LOWEST, since  # the hand-back first: no keep-alive of the water
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()


@pytest.mark.parametrize("route", ["gateway_thermostat", "ems_esp_one_minute"])
async def test_a_store_write_that_fails_after_the_final_keep_alive_hands_back(
    rig: Rig, route: str
) -> None:
    """R2.3: the final keep-alive went out, then the control state could not be stored: the
    hand-back follows within the same budget — whole — and no carry is left for the next run
    (the stored state says the boiler is not held)."""
    from .test_control_debt import control_writes_failing

    up = await bring_up(rig, route)
    before = len(up.calls())
    with control_writes_failing(rig) as failed:  # as a full disk fails: logged and swallowed
        await save(up, interval())
    assert failed, "the control store was never written"
    since = up.calls()[before:]
    assert since[0] == ("setpoint", OLD_WATER), since  # the final keep-alive went out first
    assert lowered(since) != [], since  # then the hand-back
    if up.gateway:
        assert whole(since)
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert Kind.HANDED_BACK in journal_after_save(up) or Kind.HAND_BACK_UNCONFIRMED in (
        journal_after_save(up)
    )


# --- a step running, a final keep-alive that fails ------------------------------------------


async def test_a_step_running_when_the_stop_begins_is_cancelled_and_handed_back(
    rig: Rig,
) -> None:
    """R1.8: a keep-alive hangs on a slow gateway when the save's reload begins. The step is
    cancelled — its state is not trusted — no carry: the whole hand-back, which the slow
    setpoint does not hold up."""
    import asyncio

    from pytest_homeassistant.common import async_fire_time_changed

    from .carry_helpers import settle_reload
    from .test_control import settle

    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)
    rig.gateway.block = asyncio.Event()
    rig.freezer.tick(30)
    rig.live()
    async_fire_time_changed(rig.hass)  # the keep-alive: its call hangs
    await settle(rounds=50)
    assert rig.gateway.setpoints()[-1] == OLD_WATER
    rig.hass.config_entries.async_update_entry(up.entry, options=changed(up.entry, interval()))
    await settle(rounds=200)
    rig.gateway.block.set()
    await settle_reload(rig)
    since = rig.gateway.calls[before:]
    assert whole(since), since
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert Kind.HANDED_BACK in journal_after_save(up)


async def test_a_gateway_read_back_that_is_unavailable_at_the_save_is_owed(rig: Rig) -> None:
    """R1.3: the gateway's read-back is unavailable when the save comes — the carry could not
    be dated from a write the device shows. No keep-alive; the hand-back is sent, cannot be
    confirmed, stays owed with its persistent issue, and is journaled as not confirmed."""
    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)
    rig.gateway.read_back_shown = "unavailable"
    rig.gateway.publish()
    await save(up, interval())
    since = rig.gateway.calls[before:]
    assert since[:3] == HAND_BACK, since
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    # The gateway's CH echo still confirms the release, so it is judged made; were it not,
    # the hand-back stays owed with its persistent issue. Never silent: one of the two.
    after = journal_after_save(up)
    found = owed_issue(rig)
    if Kind.HANDED_BACK not in after:
        assert found is not None
        assert found.is_persistent
    else:
        assert found is None


async def test_a_final_keep_alive_that_fails_is_a_hand_back_owed_and_shown(rig: Rig) -> None:
    """The final keep-alive's service call reports a failure (a timeout): the carry is given
    up and the hand-back goes out — whole, though the gateway reports failures too — and is
    owed, shown and journaled as not confirmed, as it is today."""
    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)
    events = collect_issues(rig)
    rig.gateway.fail_after = True
    await save(up, interval())
    since = rig.gateway.calls[before:]
    assert ("setpoint", OLD_WATER) in since[:2]  # the final keep-alive was tried
    assert whole(since), since  # then the hand-back, through the same route
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    after = journal_after_save(up)
    assert Kind.HAND_BACK_UNCONFIRMED in after
    assert Kind.HANDED_BACK not in after[: after.index(Kind.STOPPED)]
    assert rig.entry is not None
    raised = owed_issue_events(events, rig.entry.entry_id)
    assert raised  # shown, as today (the next setup settles it)
    assert raised[0][0] == "create"


async def test_a_final_keep_alive_that_hangs_falls_back_to_the_hand_back(rig: Rig) -> None:
    """The setpoint service hangs: the final keep-alive is given up at ``STOP_WRITE_TIMEOUT_S``
    and the hand-back — whose writes the slow setpoint does not hold — is made whole in the
    budget that is left, and journaled as made."""
    import asyncio

    from pytest_homeassistant.common import async_fire_time_changed

    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)
    rig.gateway.block = asyncio.Event()  # a control setpoint hangs; the hand-back's do not
    assert rig.entry is not None
    rig.hass.config_entries.async_update_entry(rig.entry, options=changed(rig.entry, interval()))
    for _ in range(30):  # the clock is frozen: tick it past the write's cap, one second a time
        rig.freezer.tick(1.0)
        async_fire_time_changed(rig.hass)
        for _ in range(30):
            await asyncio.sleep(0)
        if whole(rig.gateway.calls[before:]):
            break
    assert whole(rig.gateway.calls[before:]), rig.gateway.calls[before:]  # within the cap
    rig.gateway.block.set()
    await settle_reload(rig)
    since = rig.gateway.calls[before:]
    assert whole(since), since
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert Kind.HANDED_BACK in journal_after_save(up)
    assert owed_issue(rig) is None


async def test_a_hand_back_cut_by_the_budget_stays_owed_with_its_issue(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Every call hangs: the final keep-alive is given up after its cap, and the fallback
    hand-back runs out of what is left of the stop's budget — it stays owed, with its persistent
    issue and the log's error, as before. Nothing raises."""
    import asyncio
    import logging

    from pytest_homeassistant.common import async_fire_time_changed

    from custom_components.vtherm_smart_boiler import control as control_module

    monkeypatch.setattr(control_module, "STOP_BUDGET_S", 4.0)
    up = await bring_up(rig, "gateway_thermostat")
    rig.gateway.hang = asyncio.Event()  # every call hangs
    assert rig.entry is not None
    with caplog.at_level(logging.ERROR):
        rig.hass.config_entries.async_update_entry(
            rig.entry, options=changed(rig.entry, interval())
        )
        for _ in range(30):  # the clock is frozen: tick it, without waiting on the hung unload
            rig.freezer.tick(1.0)
            async_fire_time_changed(rig.hass)
            for _ in range(30):
                await asyncio.sleep(0)
            if any("ran out of time" in r.getMessage() for r in caplog.records):
                break
        # The unload is over (the next setup waits on the same hung device); the debt shows.
        found = owed_issue(rig)
        assert found is not None
        assert found.is_persistent
        rig.gateway.hang.set()  # the device answers again; the new run settles the debt
        await settle_reload(rig)
    assert any("ran out of time" in r.getMessage() for r in caplog.records)
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
