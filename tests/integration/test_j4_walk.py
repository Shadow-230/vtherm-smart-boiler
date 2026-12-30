"""J4's runner saves the plugin's options through Home Assistant's REST API (``devenv/j4/walk.py``,
with instance 1's base in ``devenv/j4/options.py``): walked here through the real options flow,
over the same REST API, on the simulator the test instances run — so a change to the forms that
would make the runner's saves fail fails here first, with no test Home Assistant (I8)."""

# The acceptance tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.setup import async_setup_component

from .test_acceptance import (  # the rig fixture comes with them
    CH_ENABLED,
    CONFIRMED,
    ENTITY_CONTROL,
    RELAY,
    Rig,
    rig,  # noqa: F401
    start,
    start_relay,
)
from .test_j4_page import OverWebSocket
from .test_websocket import connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

J4 = Path(__file__).resolve().parents[2] / "devenv" / "j4"


def _module(name: str) -> ModuleType:
    """A module of the runner, by its file: the runner's own ``lib`` reads the test instances'
    access data, so only these two pure modules are loaded."""
    spec = importlib.util.spec_from_file_location(f"j4_{name}", J4 / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


walk = _module("walk")
j4_options = _module("options")


async def _rest(rig: Rig, hass_client: Any) -> Any:
    """The runner's ``rest``, on Home Assistant's own HTTP API; the instances' helper of VT's
    central boiler there (I12.8). The WebSocket API is set up first, for the page's command
    (``_page``): the test client starts the web server, whose routes then freeze (Home Assistant
    2026.10 refuses a view registered after)."""
    assert await async_setup_component(rig.hass, "websocket_api", {})
    assert await async_setup_component(rig.hass, "config", {})
    rig.hass.states.async_set(j4_options.VT_HELPER, "off")
    client = await hass_client()

    async def rest(method: str, path: str, body: dict[str, Any] | None) -> tuple[int, Any]:
        response = await client.request(method, path, json=body)
        try:
            return response.status, await response.json()
        except ValueError:
            return response.status, await response.text()

    return rest


async def _page(rig: Rig, hass_ws_client: Any) -> Any:
    """The runner's WebSocket command (``HA.ws_cmd``), on the plugin's real commands: what the
    Boiler page saves goes there (I14.12)."""
    return OverWebSocket(await connect(rig.hass, hass_ws_client)).ws_cmd


def _entry_id(rig: Rig) -> str:
    assert rig.entry is not None
    return rig.entry.entry_id


def _control(rig: Rig) -> dict[str, Any]:
    assert rig.entry is not None
    return dict(rig.entry.options["control"])


ONE_CIRCUIT = {"level": "advanced", "circuits": [{"id": "main", "control": "unmixed_shared"}]}


def test_the_runner_saves_on_the_page_what_the_page_saves() -> None:
    """I14.12: the runner's list of the page's numbers is the plugin's own."""
    from custom_components.vtherm_smart_boiler.config_flow import PAGE_KEYS

    assert walk.PAGE_KEYS == PAGE_KEYS


@pytest.mark.parametrize("connected", [False, True], ids=["before_connection", "connected"])
async def test_instance_1_base_is_asked_and_saved(
    rig: Rig, hass_client: Any, hass_ws_client: Any, connected: bool
) -> None:
    """Every key of instance 1's base is asked by a form or the Boiler page (I14.12: the curve's
    slope and shift, the ramp and the decision interval) — those asked only in some
    installations aside — and saved where the plugin keeps it: the read-backs among the
    signals, the curve's values in its section, the circuit without a maximum of its own. An
    entry made before the connection question picks its path in the control device; one with
    its connection does not."""
    boiler = {"class": "flow_setpoint", "dhw": "combi"}
    if connected:
        boiler |= {"connection": "opentherm_gw", "control_mode": "full", "heat_source": "gas"}
    await start(rig, entry_options=ONE_CIRCUIT | {"boiler": boiler})
    rest = await _rest(rig, hass_client)
    base = j4_options.BASE_GATEWAY
    required = set(base) - j4_options.ASKED_SOMETIMES
    page = await _page(rig, hass_ws_client)
    result = await walk.save_options(
        rest, _entry_id(rig), base, j4_options.GATEWAY_ITEMS, required=required, page=page
    )
    await rig.hass.async_block_till_done()
    assert result["type"] == "create_entry"
    assert rig.entry is not None
    options = rig.entry.options
    assert options["signals"]["ch_setpoint"] == CONFIRMED
    assert options["signals"]["ch_enabled"] == CH_ENABLED
    control = _control(rig)
    assert control["topology"] == "gateway_with_thermostat"
    assert control["thermostat_kind"] == "opentherm"
    assert control["curve"] == {"slope": 0.97, "shift": 1.3}  # I14.11, saved on the page
    assert control["hard_min"] == 20.0
    # I14.12: the base's ramp and interval are the defaults the page shows: nothing to save.
    assert (await walk.save_page(page, base)) == {"type": "unchanged"}
    assert not control.get("comfort_correction")  # I22: not offered, so no form asks it
    assert control["vt_boiler_helper"] == j4_options.VT_HELPER
    assert "activation_delay_s" not in control
    assert not {"frost_limit", "frost_release", "frost_zone"} & set(control)  # I12.10: VT's
    assert options["circuits"][0].get("max_flow") is None
    # Asked where it applies: the path, by an entry made before the connection question.
    asked = set(result["seen"])
    assert ("control" in asked) is not connected


async def test_a_circuit_maximum_is_set_then_the_base_puts_it_back(
    rig: Rig, hass_client: Any, hass_ws_client: Any
) -> None:
    """E1: the curve's former hard maximum is the circuit's now — 48 °C set with a curve above
    it (its slope saved on the Boiler page, I14.12), and the base takes the maximum away again,
    with its too-hot alarm."""
    await start(rig, entry_options=ONE_CIRCUIT)
    rest = await _rest(rig, hass_client)
    page = await _page(rig, hass_ws_client)
    base = j4_options.BASE_GATEWAY
    change = {"max_flow": 48.0, "slope": 0.8}
    await walk.save_options(
        rest, _entry_id(rig), base | change, j4_options.GATEWAY_ITEMS, required=change, page=page
    )
    await rig.hass.async_block_till_done()
    assert rig.entry is not None
    assert rig.entry.options["circuits"][0]["max_flow"] == 48.0
    assert _control(rig)["curve"]["slope"] == 0.8
    await walk.save_options(rest, _entry_id(rig), base, j4_options.GATEWAY_ITEMS, page=page)
    await rig.hass.async_block_till_done()
    circuit = rig.entry.options["circuits"][0]
    assert circuit.get("max_flow") is None
    assert circuit.get("max_flow_alarm") is None
    assert _control(rig)["curve"]["slope"] == 0.97


async def test_a_field_no_form_asks_saves_nothing(rig: Rig, hass_client: Any) -> None:
    """Negative: a key no form asks any more — the curve's ceiling band, gone in I8 — stops the
    save, strictly with an error; otherwise its errors come back. Nothing is saved either way,
    and the flow is closed."""
    await start(rig, entry_options=ONE_CIRCUIT)
    rest = await _rest(rig, hass_client)
    before = _control(rig)
    change = j4_options.BASE_GATEWAY | {"ceiling_band": 10.0, "slope": 0.85}
    with pytest.raises(walk.OptionsNotSaved, match="ceiling_band"):
        await walk.save_options(
            rest, _entry_id(rig), change, j4_options.GATEWAY_ITEMS, required=["ceiling_band"]
        )
    result = await walk.save_options(
        rest,
        _entry_id(rig),
        change,
        j4_options.GATEWAY_ITEMS,
        required=["ceiling_band"],
        strict=False,
    )
    assert result["errors"]
    assert _control(rig) == before
    assert not rig.hass.config_entries.options.async_progress()


async def test_a_refused_answer_comes_back_with_its_errors(
    rig: Rig, hass_client: Any, hass_ws_client: Any
) -> None:
    """A form that refuses its answer — the lowest water above the water at the hardest frost —
    comes back with its errors, and a strict save raises; so does the Boiler page's save
    (I14.12), before any form is saved, and one the page does not offer. G3: an on/off contact
    on the gateway's thermostat terminals is taken by the form (the switch refuses it) or
    refused there; the runner sees which."""
    await start(rig, entry_options=ONE_CIRCUIT)
    rest = await _rest(rig, hass_client)
    page = await _page(rig, hass_ws_client)
    assert (await walk.save_page(page, {"slope": 0.6}))["type"] == "saved"  # 41 °C at −15 °C
    await rig.hass.async_block_till_done()
    change = j4_options.BASE_GATEWAY | {"hard_min": 50.0}
    result = await walk.save_options(
        rest, _entry_id(rig), change, j4_options.GATEWAY_ITEMS, strict=False
    )
    assert result["errors"]
    with pytest.raises(walk.OptionsNotSaved):
        await walk.save_options(rest, _entry_id(rig), change, j4_options.GATEWAY_ITEMS)
    before = _control(rig)
    # 20 + 0.2 · 35 − 15 = 12 °C at −15 °C: below the lowest 20 °C, refused on the page.
    steep = j4_options.BASE_GATEWAY | {"slope": 0.2, "shift": -15.0}
    result = await walk.save_options(
        rest, _entry_id(rig), steep, j4_options.GATEWAY_ITEMS, strict=False, page=page
    )
    assert result["errors"] == {"hard_min": "hard_min_not_below_design_flow"}
    with pytest.raises(walk.OptionsNotSaved, match="hard_min"):
        await walk.save_page(page, {"slope": 0.2, "shift": -15.0})
    assert _control(rig) == before
    simple = {**rig.entry.options, "level": "simple"} if rig.entry is not None else {}
    rig.hass.config_entries.async_update_entry(rig.entry, options=simple)
    await rig.hass.async_block_till_done()
    pace = {"ramp_k_per_min": 0.5}
    result = await walk.save_page(page, pace, required=pace, strict=False)
    assert result["missing"] == ["ramp_k_per_min"]  # the advanced level's only
    result = await walk.save_options(
        rest,
        _entry_id(rig),
        j4_options.BASE_GATEWAY | {"thermostat_kind": "on_off"},
        j4_options.GATEWAY_ITEMS,
        required=["thermostat_kind"],
        strict=False,
    )
    await rig.hass.async_block_till_done()
    assert result.get("errors") or _control(rig)["thermostat_kind"] == "on_off"


async def test_monitoring_only_refuses_the_control_switch(rig: Rig, hass_client: Any) -> None:
    """G2: "monitor mode" is no longer a topology but the control mode "monitoring only" (I8,
    decision B7), in its own item: saved, switching control on is refused and the switch stays
    off; full control again keeps the control section as it was."""
    boiler = {"class": "flow_setpoint", "dhw": "combi", "connection": "opentherm_gw"}
    boiler |= {"control_mode": "full", "heat_source": "gas"}
    await start(rig, entry_options=ONE_CIRCUIT | {"boiler": boiler})
    rest = await _rest(rig, hass_client)
    await walk.save_options(
        rest, _entry_id(rig), {"control_mode": "monitor"}, ("mode",), required=["control_mode"]
    )
    await rig.hass.async_block_till_done()
    assert rig.entry is not None
    assert rig.entry.options["boiler"]["control_mode"] == "monitor"
    with pytest.raises(HomeAssistantError):
        await rig.switch(True)
    assert rig.state("binary_sensor", "control").state == "off"
    await walk.save_options(
        rest, _entry_id(rig), {"control_mode": "full"}, ("mode",), required=["control_mode"]
    )
    await rig.hass.async_block_till_done()
    assert rig.entry.options["boiler"]["control_mode"] == "full"
    assert _control(rig)["topology"] == "gateway_with_thermostat"


async def test_control_is_switched_through_the_settings(rig: Rig, hass_client: Any) -> None:
    """I11.5: J4's runner switches control as an administrator does — "Control mode", "Control
    on", saved (plan-i11-control-switch.md) — on, then off with the hand-back; with monitoring only,
    on is refused with the blocker's own text and nothing changes. The circuit answered as the
    instances' (I14.1): only monitoring only blocks control — the save changes nothing else
    (I15.4: the mode panel asks no technology), so "on" is taken at once."""
    boiler = {"class": "flow_setpoint", "dhw": "combi", "connection": "opentherm_gw"}
    boiler |= {"control_mode": "full", "heat_source": "gas"}
    circuit = {"id": "main", "control": "unmixed_shared", "unmixed_underfloor": "no"}
    await start(rig, entry_options=ONE_CIRCUIT | {"boiler": boiler, "circuits": [circuit]})
    rest = await _rest(rig, hass_client)
    entry_id = _entry_id(rig)

    await walk.save_options(
        rest, entry_id, {"control_on": True}, ("mode",), required=["control_on"]
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.state("binary_sensor", "control").state == "on"
    await walk.save_options(rest, entry_id, {"control_on": False}, ("mode",))
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.state("binary_sensor", "control").state == "off"

    await walk.save_options(rest, entry_id, {"control_mode": "monitor"}, ("mode",))
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    refused = await walk.save_options(rest, entry_id, {"control_on": True}, ("mode",), strict=False)
    assert refused["errors"] == {"control_on": "control_blocked"}
    assert refused["description_placeholders"]["first"]  # the blocker's own text
    assert rig.state("binary_sensor", "control").state == "off"
    assert rig.hass.config_entries.options.async_progress() == []  # the flow closed


async def test_the_relay_path_walks_its_device_and_behaviour(rig: Rig, hass_client: Any) -> None:
    """R8 and the relay's settings (instance 6): the relay's own settings in the control device,
    VT's central boiler's helper in the behaviour (I12.8)."""
    await start_relay(rig)
    other = "input_boolean.j4_other_helper"
    rig.hass.states.async_set(other, "off")
    rest = await _rest(rig, hass_client)
    change = {
        "relay_power_on_state": "last",
        "relay_off_timer": "none",
        "relay_repeat_s": None,
        "vt_boiler_helper": other,
    }
    items = ("control", "control_behaviour")
    required = [k for k, v in change.items() if v is not None]
    await walk.save_options(rest, _entry_id(rig), change, items, required=required)
    await rig.hass.async_block_till_done()
    control = _control(rig)
    assert control["relay_entity"] == RELAY
    assert control["relay_power_on_state"] == "last"
    assert control["vt_boiler_helper"] == other
    result = await walk.save_options(
        rest,
        _entry_id(rig),
        {"relay_is_separate_contact": False},
        ("control",),
        required=["relay_is_separate_contact"],
        strict=False,
    )
    await rig.hass.async_block_till_done()  # the reload a save starts, done before teardown
    assert result.get("errors") or _control(rig)["relay_is_separate_contact"] is False


async def test_the_entity_path_answers_a_form_shown_again(rig: Rig, hass_client: Any) -> None:
    """N7 (instance 7): the hand-back method changed to a switch shows the entity's form again
    with the switch's fields (I8, decision A2), answered as a user fills them in; the value
    hand-back is put back the same way."""
    await start(rig, sim={"write_type": "held"}, **ENTITY_CONTROL)
    rest = await _rest(rig, hass_client)
    external = "switch.boiler_sim_external_control"
    change = {
        "hand_back": "switch",
        "hand_back_entity": external,
        "hand_back_entity_write_type": "held",
    }
    result = await walk.save_options(rest, _entry_id(rig), change, ("control",), required=change)
    await rig.hass.async_block_till_done()
    control = _control(rig)
    assert (control["hand_back"], control["hand_back_entity"]) == ("switch", external)
    assert "control_entity" in result["seen"]
    back = {"hand_back": "value", "hand_back_value": 0}
    await walk.save_options(rest, _entry_id(rig), back, ("control",), required=back)
    await rig.hass.async_block_till_done()
    control = _control(rig)
    assert (control["hand_back"], control["hand_back_value"]) == ("value", 0)


# --- O1 (I17.3): "Control on" after a save that brings a blocker ------------------------------

# The heating switch of the entity path (instance 7's), and the level the instances run at.
CH_SWITCH = str(ENTITY_CONTROL["ch_entity"])
ADVANCED = {"level": "advanced"}
# The blocker's text as the window "Control not switched on" shows it.
NO_HEATING_SWITCH_TEXT = "Control needs a heating on/off switch"


def _boiler_writes(rig: Rig) -> list[tuple[float, str, object]]:
    """Every command that reached the simulated boiler — through the setpoint entity and the
    heating switch, or through the gateway — since the simulator started."""
    return [*rig.sim.commands.entity, *rig.sim.commands.gateway]


def _control_on(rig: Rig) -> bool:
    return rig.state("binary_sensor", "control").state == "on"


async def test_o1_control_on_just_after_a_save_that_brings_a_blocker_is_refused(
    rig: Rig, hass_client: Any
) -> None:
    """O1 (J4 N4 on qas 9924a54, its first run), as the runner saves it: the heating switch
    taken out ("this change stops control", saved anyway), then "Control on" at once. The
    control mode's form then shows the "off" setpoint the switch hid, which the stored options
    lack, so the switch's save changed them — and "on" was kept for the reload's run without
    being judged: the run waited for its blocker, and took the boiler once the switch was put
    back. Refused now with the blocker's own text; nothing is written to the boiler at any
    moment, nor once the switch is put back; with no blocker left, "on" takes the boiler."""
    await start(rig, sim={"write_type": "held"}, entry_options=ADVANCED, **ENTITY_CONTROL)
    rest = await _rest(rig, hass_client)
    entry_id = _entry_id(rig)
    assert "off_setpoint" not in _control(rig)  # hidden by the heating switch, never stored
    notes: list[str] = []
    out = {"ch_entity": None, "ch_write_type": "unknown"}
    saved = await walk.save_options(rest, entry_id, out, ("control",), note=notes.append)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert saved["type"] == "create_entry"
    assert any("'confirm_blocking' confirmed" in note for note in notes)
    assert "ch_entity" not in _control(rig)

    refused = await walk.save_options(
        rest, entry_id, {"control_on": True}, ("mode",), required=["control_on"], strict=False
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert refused["errors"] == {"control_on": "control_blocked"}
    assert refused["description_placeholders"]["first"].startswith(NO_HEATING_SWITCH_TEXT)
    assert not _control_on(rig)
    assert "off_setpoint" not in _control(rig)  # nothing saved
    await rig.advance(120)
    assert _boiler_writes(rig) == []

    back = {"ch_entity": CH_SWITCH, "ch_write_type": "held"}
    await walk.save_options(rest, entry_id, back, ("control",), required=list(back))
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(120)
    assert not _control_on(rig)
    assert _boiler_writes(rig) == []  # the switch back took nothing on its own

    done = await walk.save_options(
        rest, entry_id, {"control_on": True}, ("mode",), required=["control_on"]
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert done["type"] == "create_entry"
    assert _control_on(rig)
    await rig.advance(120)
    kinds = {kind for _t, kind, _value in rig.sim.commands.entity}
    assert {"setpoint", "ch"} <= kinds, rig.sim.commands.entity  # the normal path takes it


async def test_o1_control_on_saved_with_a_change_that_brings_a_blocker_is_refused(
    rig: Rig, hass_client: Any
) -> None:
    """O1's other route, with another blocker (G3's): "Control on" ticked in the same save as
    an on/off contact on the gateway's thermostat terminals. The save changes the options, so
    "on" was kept for the reload's run unjudged. Refused now: nothing is saved — the answer
    stays as it was — control stays off and nothing is written, nor once the answer that fits
    is saved again."""
    await start(rig, entry_options=ONE_CIRCUIT)
    rest = await _rest(rig, hass_client)
    entry_id = _entry_id(rig)
    change = {"thermostat_kind": "on_off", "control_on": True}
    refused = await walk.save_options(
        rest, entry_id, change, j4_options.GATEWAY_ITEMS, required=list(change), strict=False
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert refused["errors"] == {"control_on": "control_blocked"}
    assert "on/off contact" in refused["description_placeholders"]["first"]
    assert _control(rig)["thermostat_kind"] == "opentherm"  # nothing saved
    assert not _control_on(rig)
    await rig.advance(120)
    assert _boiler_writes(rig) == []

    fits = {"thermostat_kind": "opentherm"}
    await walk.save_options(rest, entry_id, fits, j4_options.GATEWAY_ITEMS, required=list(fits))
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(120)
    assert not _control_on(rig)
    assert _boiler_writes(rig) == []


@pytest.mark.parametrize("blocker", [True, False], ids=["no_heating_switch", "no_blocker"])
async def test_o1_control_on_while_a_save_is_still_settling(
    rig: Rig, hass_client: Any, monkeypatch: pytest.MonkeyPatch, blocker: bool
) -> None:
    """O1 with the save still settling: a save stored, its reload held — the running entry
    still runs with the options before it — then "Control on" at once, in the settings and by
    an automation. The run being replaced judged it against its own options and took the boiler
    until the reload. Judged now against the options stored: with the heating switch taken out,
    refused, and nothing is written to the boiler at any moment, before the reload or after it;
    with a change that brings no blocker (the hot-water priority), the wish is kept for the
    reload's run, which takes the boiler — the run being replaced writes nothing. The "off"
    setpoint is stored already, so the switch's own save changes nothing."""
    await start(
        rig, sim={"write_type": "held"}, entry_options=ADVANCED, off_setpoint=10.0, **ENTITY_CONTROL
    )
    rest = await _rest(rig, hass_client)
    entry_id = _entry_id(rig)
    assert rig.entry is not None
    running = rig.entry.runtime_data
    gate = asyncio.Event()
    reload = rig.hass.config_entries.async_reload

    async def held(reloaded: str) -> bool:
        await gate.wait()
        return await reload(reloaded)

    monkeypatch.setattr(rig.hass.config_entries, "async_reload", held)
    before = dict(rig.entry.options)
    if blocker:
        change: dict[str, Any] = {"ch_entity": None, "ch_write_type": "unknown"}
        await walk.save_options(rest, entry_id, change, ("control",))
    else:
        change = {"dhw_priority": False}
        await walk.save_options(rest, entry_id, change, ("hot_water",), required=list(change))
    assert rig.entry.options != before  # stored, its reload still to come
    assert rig.entry.runtime_data is running

    switched = await walk.save_options(
        rest, entry_id, {"control_on": True}, ("mode",), required=["control_on"], strict=False
    )
    action: str | None = None
    assert rig.spy is not None
    try:  # an automation's call: the action's answer, without waiting for the held reload
        await rig.hass.services.async_call(
            "vtherm_smart_boiler", "set_control", {"enabled": True}, blocking=True,
            context=rig.spy.own,
        )  # fmt: skip
    except ServiceValidationError as err:
        action = err.translation_key
    assert rig.entry.runtime_data is running  # neither started the reload
    assert _boiler_writes(rig) == []  # the run being replaced took nothing
    if blocker:
        assert switched["errors"] == {"control_on": "control_blocked"}
        assert switched["description_placeholders"]["first"].startswith(NO_HEATING_SWITCH_TEXT)
        assert action == "blocked_no_heating_switch"
    else:
        assert switched["type"] == "create_entry"
        assert action is None

    gate.set()
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry.runtime_data is not running  # reloaded
    await rig.advance(120)
    if blocker:
        assert not _control_on(rig)
        assert _boiler_writes(rig) == []
    else:
        assert _control_on(rig)  # the wish, kept for the reload's run
        kinds = {kind for _t, kind, _value in rig.sim.commands.entity}
        assert {"setpoint", "ch"} <= kinds, rig.sim.commands.entity


async def test_e7_adds_a_circuit_run_by_other_automation_and_removes_it(
    rig: Rig, hass_client: Any
) -> None:
    """E7: "Add circuit" with a circuit run by other automation — its form shown again once the
    type reveals the request's fields (I8, decision A2), answered as a user fills them in — then
    the same circuit's tick removes it, back to instance 1's one circuit."""
    rig.hass.states.async_set(j4_options.CIRCUIT_ASKS_ENTITY, "off")
    await start(rig, entry_options=ONE_CIRCUIT)
    rest = await _rest(rig, hass_client)
    change = j4_options.CIRCUIT_ASKS
    result = await walk.save_options(
        rest, _entry_id(rig), change, ("add_circuit",), required=list(change)
    )
    await rig.hass.async_block_till_done()
    assert result["type"] == "create_entry"
    assert rig.entry is not None
    circuits = rig.entry.options["circuits"]
    assert len(circuits) == 2
    added = circuits[1]
    assert added["control"] == "separate"
    assert added["request_entity"] == j4_options.CIRCUIT_ASKS_ENTITY
    assert added["needed_temperature"] == 50.0
    remove = j4_options.REMOVE_CIRCUIT
    await walk.save_options(rest, _entry_id(rig), remove, ("circuit_2",), required=list(remove))
    await rig.hass.async_block_till_done()
    assert [c["id"] for c in rig.entry.options["circuits"]] == ["main"]


class _Scripted:
    """The runner's ``rest`` with the options flow's answers scripted: the menu at the start,
    then each answer in turn; every call is kept."""

    def __init__(self, *answers: dict[str, Any]) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, str, Any]] = []

    async def __call__(self, method: str, path: str, body: Any) -> tuple[int, Any]:
        self.calls.append((method, path, body))
        if method == "DELETE":
            return 200, {}
        if method == "POST" and path == walk.FLOW:
            return 200, {"type": "menu", "flow_id": "f1", "menu_options": ["circuit_2", "save"]}
        return 200, self.answers.pop(0) if self.answers else {"type": "create_entry"}

    def posted(self) -> list[Any]:
        return [body for method, _path, body in self.calls if method == "POST"]


def _circuit_form(errors: dict[str, str] | None) -> dict[str, Any]:
    return {
        "type": "form",
        "step_id": "circuit",
        "flow_id": "f1",
        "errors": errors or {},
        "data_schema": [{"name": "max_flow", "default": 45.0}],
    }


async def test_a_form_that_only_warns_of_a_steep_slope_is_answered_again_and_saved() -> None:
    """D: the same answers submitted again after ``floor_slope_kept``, as a person confirms
    it — once per showing — with a note; then the menu and the save."""
    rest = _Scripted(
        _circuit_form({"underfloor": "floor_slope_kept"}),
        _circuit_form(None),
        {"type": "menu", "flow_id": "f1", "menu_options": ["circuit_2", "save"]},
    )
    notes: list[str] = []
    result = await walk.save_options(
        rest,
        "entry",
        {"max_flow": 40.0},
        ("circuit_2",),
        required=["max_flow"],
        note=notes.append,
        confirm=("floor_slope_kept",),
    )
    assert result["type"] == "create_entry"
    body = {"max_flow": 40.0}
    assert [b for b in rest.posted() if b == body] == [body, body]  # shown with it, then again
    assert any("floor_slope_kept" in note for note in notes)
    assert not [c for c in rest.calls if c[0] == "DELETE"]


@pytest.mark.parametrize(
    "errors",
    [
        {"max_flow": "max_flow_hot_floor"},  # another warning is a scenario's point
        {"underfloor": "floor_slope_kept", "max_flow": "max_flow_needed_for_underfloor"},
        {"underfloor": "floor_slope_kept", "name": "refused"},
    ],
)
async def test_any_other_error_even_beside_the_slope_warning_still_refuses_and_saves_nothing(
    errors: dict[str, str],
) -> None:
    rest = _Scripted(_circuit_form(errors))
    result = await walk.save_options(
        rest,
        "entry",
        {"max_flow": 40.0},
        ("circuit_2",),
        required=["max_flow"],
        strict=False,
        confirm=("floor_slope_kept",),
    )
    assert result["errors"] == errors
    assert [c for c in rest.calls if c[0] == "DELETE"]  # the flow closed
    assert {"next_step_id": "save"} not in rest.posted()
    with pytest.raises(walk.OptionsNotSaved):
        await walk.save_options(
            _Scripted(_circuit_form(errors)),
            "entry",
            {"max_flow": 40.0},
            ("circuit_2",),
            confirm=("floor_slope_kept",),
        )


async def test_the_slope_warning_is_a_refusal_unless_the_caller_names_it() -> None:
    """Without ``confirm`` the warning is an error like every other: nothing is saved; naming
    another warning does not confirm it either."""
    errors = {"underfloor": "floor_slope_kept"}
    for confirm in ((), ("max_flow_hot_floor",)):
        rest = _Scripted(_circuit_form(errors))
        result = await walk.save_options(
            rest,
            "entry",
            {"max_flow": 40.0},
            ("circuit_2",),
            required=["max_flow"],
            strict=False,
            confirm=confirm,
        )
        assert result["errors"] == errors
        assert [c for c in rest.calls if c[0] == "DELETE"]
        assert {"next_step_id": "save"} not in rest.posted()
        with pytest.raises(walk.OptionsNotSaved):
            await walk.save_options(
                _Scripted(_circuit_form(errors)),
                "entry",
                {"max_flow": 40.0},
                ("circuit_2",),
                confirm=confirm,
            )


async def test_a_slope_warning_that_never_goes_is_not_answered_endlessly() -> None:
    warned = _circuit_form({"underfloor": "floor_slope_kept"})
    rest = _Scripted(*[warned] * 50)
    result = await walk.save_options(
        rest,
        "entry",
        {"max_flow": 40.0},
        ("circuit_2",),
        required=["max_flow"],
        strict=False,
        confirm=("floor_slope_kept",),
    )
    assert "again and again" in result["errors"]["base"]
    assert len(rest.posted()) <= walk.MAX_SHOWINGS + 2
    assert {"next_step_id": "save"} not in rest.posted()
