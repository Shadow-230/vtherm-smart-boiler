"""I23.5.6 (b): a settings save while control heats through a route that lapses by itself — the
unloading side. The save's reload hands nothing back and writes the last setpoint once more; the
next run takes control up. Written from ``plan-i23-5-settings-save.md`` ("What each route holds at
the save", "The rule built", "Tests"), not from the code.

Every test asserts at control's level: what the boiler's device was sent, the journal, the repair
issues and that nothing raises. "The whole hand-back" is ``CS=<lowest>``, ``CH=1``, ``CS=0`` on a
gateway, the lowest then nothing on a timeout entity, the value or the switch on a held one.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.journal import Cause, Kind

from .carry_helpers import (
    LAPSING_ROUTES,
    NEW_SLOPE,
    NEW_WATER,
    OLD_WATER,
    Up,
    bring_up,
    changed,
    collect_issues,
    lowered,
    owed_issue,
    owed_issue_events,
    save,
    slope,
)
from .test_control import (  # the rig fixture comes with them
    CH_ECHO,
    LOWEST,
    Rig,
    low_setpoint_off,  # noqa: F401
    plugin_shutdown_jobs,
    rig,  # noqa: F401
    state_trackers,
)

pytestmark = [
    pytest.mark.usefixtures("enable_custom_integrations"),
    # Decision 11 blocks a setpoint entity without a heating switch (a picked entity's route)
    # until the owner lifts it at K4: lifted in its one place, as the other control tests do.
    pytest.mark.usefixtures("low_setpoint_off"),
]


def after_save(kinds: list[Kind]) -> list[Kind]:
    """The journal's kinds from the settings save on."""
    return kinds[len(kinds) - 1 - kinds[::-1].index(Kind.SETTINGS) :]


# --- positive: each lapsing route ----------------------------------------------------------


@pytest.mark.parametrize("route", LAPSING_ROUTES)
async def test_a_save_on_a_lapsing_route_hands_nothing_back(rig: Rig, route: str) -> None:
    """On every route whose setpoint lapses by itself — ``opentherm_gw`` stand-alone and with an
    OpenTherm thermostat, with and without a connection's device file, the firmware's MQTT,
    EMS-ESP's options (the device's timeout 1 min stored, and the file's 60 s), a picked entity
    — control heats; a save changes the curve's slope only. No ``CS=0``, no ``CS=<lowest>``, no
    setpoint at the lowest on an entity; the last setpoint goes out once more (D3, with ``CH=1``
    on a gateway); the new run writes the new water within its first step; the journal reads
    settings, kept at the save, stopped (settings), started (settings), took over — never
    handed back; no "hand-back owed" issue at any moment; one loop, one shutdown job, the same
    state trackers as before (TB-33)."""
    up = await bring_up(rig, route)
    assert ("setpoint", OLD_WATER) in up.calls()
    jobs, trackers = plugin_shutdown_jobs(rig.hass), state_trackers(rig.hass)
    before = len(up.calls())
    events = collect_issues(rig)
    await save(up, slope())
    since = up.calls()[before:]
    assert lowered(since) == [], since
    assert ("setpoint", 0.0) not in since
    # The final keep-alive: the last setpoint once more — once — before the new run's own.
    assert since[0] == ("setpoint", OLD_WATER), since
    assert since.count(("setpoint", OLD_WATER)) == 1
    if up.gateway:
        assert since[1] == ("ch", True), since  # CH=1 as the old run lets go
    await rig.advance(10)  # the new run's first step
    since = up.calls()[before:]
    assert ("setpoint", NEW_WATER) in since
    assert lowered(since) == []
    kinds = after_save(up.journal_kinds())
    assert kinds[:5] == [
        Kind.SETTINGS,
        Kind.KEPT_AT_SAVE,
        Kind.STOPPED,
        Kind.STARTED,
        Kind.TOOK_OVER,
    ]
    assert Kind.HANDED_BACK not in up.journal_kinds()
    assert Kind.HAND_BACK_UNCONFIRMED not in up.journal_kinds()
    stopped = [e for e in up.entry.runtime_data.journal.entries if e.kind is Kind.STOPPED][-1]
    started = [e for e in up.entry.runtime_data.journal.entries if e.kind is Kind.STARTED][-1]
    assert (stopped.cause, started.cause) == (Cause.SETTINGS, Cause.SETTINGS)
    assert owed_issue_events(events, up.entry.entry_id) == []
    assert owed_issue(rig) is None
    assert not up.unit.hand_back_owed
    assert rig.state("sensor", "control_state").state == "heating"
    assert rig.state("binary_sensor", "control").state == "on"
    assert up.entry.options["control"]["curve"]["slope"] == NEW_SLOPE
    assert plugin_shutdown_jobs(rig.hass) == jobs
    assert state_trackers(rig.hass) == trackers
    # One loop: a minute on, the writes are what one loop sends (a keep-alive per half minute).
    count = len(up.calls())
    await rig.advance(60)
    assert 1 <= len(up.calls()) - count <= (4 if up.gateway else 3)
    assert lowered(up.calls()[before:]) == []


# --- positive: the saved limits, the guards' memory, two saves, a rename -------------------


@pytest.mark.parametrize("route", ["gateway_thermostat", "ems_esp_one_minute"])
async def test_the_saved_limits_hold_at_once(rig: Rig, route: str) -> None:
    """PB-11: the circuit's maximum lowered by the save below the water written. The final
    keep-alive and the new run's writes are both within the new maximum — the boiler never gets
    the old water again — and control goes on, nothing handed back."""

    def with_maximum(saved: dict[str, Any]) -> None:
        saved["circuits"][0]["max_flow"] = 45.0

    up = await bring_up(rig, route, edit=with_maximum)
    assert ("setpoint", OLD_WATER) in up.calls()
    lower = 30.0
    before = len(up.calls())

    def lowered_maximum(saved: dict[str, Any]) -> None:
        saved["circuits"][0]["max_flow"] = lower

    await save(up, lowered_maximum)
    await rig.advance(40)
    written = [v for kind, v in up.calls()[before:] if kind == "setpoint"]
    assert written, "nothing was written after the save"
    assert max(written) <= lower, written
    assert written[0] == lower  # the final keep-alive, brought within the limits
    assert lowered(up.calls()[before:]) == []
    assert Kind.HANDED_BACK not in up.journal_kinds()
    assert rig.state("sensor", "control_state").state == "heating"
    assert owed_issue(rig) is None


GUARD_MEMORY = (
    "rewritten_at",
    "baseline",
    "heating_rewritten_at",
    "heating_baseline",
    "fallback_at",
    "heating_fallback_at",
    "latched",
)


def guard_memory(up: Up) -> dict[str, Any]:
    stored = up.unit.stored()
    return {key: stored[key] for key in GUARD_MEMORY}


async def test_the_guards_memory_on_a_gateway_survives_the_carried_reload(rig: Rig) -> None:
    """The one rewrite of the day (another controller held a value), the heating switch's value
    from before the plugin and its last fall-back without a trace are the guards' memory: a
    carried reload keeps every one of them as it was — a new run that forgot them would fight
    another controller again, or take a fall-back for the first."""
    rig.gateway.ch = False  # the heating switch's value from before the plugin
    rig.gateway.publish()
    up = await bring_up(rig, "gateway_thermostat", ch_confirmed_entity=CH_ECHO)
    await rig.advance(310)  # past the guard's trace window of an outage (5 min)
    rig.gateway.ch = False  # dropped: a fall-back without a trace, the first within the hour
    await rig.advance(10)
    rig.gateway.forced = 60.0  # another controller holds a value: the one rewrite
    await rig.advance(20)
    rig.gateway.forced = None
    rig.gateway.publish()
    await rig.advance(30)
    before = guard_memory(up)
    assert before["rewritten_at"] is not None
    assert before["baseline"] is not None
    assert before["heating_baseline"] == 0.0  # off, as the stored level reads it
    assert before["heating_fallback_at"] is not None
    assert not before["latched"]
    await save(up, slope())
    await rig.advance(10)
    assert guard_memory(up) == before
    assert Kind.HANDED_BACK not in up.journal_kinds()
    assert rig.state("sensor", "control_state").state == "heating"


async def test_a_later_hand_back_on_ems_esp_is_judged_against_the_value_from_before(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The value the device showed before the first session (45) is the baseline the release is
    judged against: after a carried reload a real hand-back — control switched off — is judged
    against it still, not against the plugin's own last value, and is confirmed when the device
    is back at it."""
    up = await bring_up(rig, "ems_esp_one_minute")
    assert up.number is not None
    assert guard_memory(up)["baseline"] == 45.0
    await save(up, slope())
    await rig.advance(30)
    assert guard_memory(up)["baseline"] == 45.0
    assert Kind.HANDED_BACK not in up.journal_kinds()
    await rig.switch(False)
    assert up.number.writes[-1] == LOWEST  # the lowest, then nothing more
    stored = hass_storage[f"{DOMAIN}.{up.entry.entry_id}.control"]["data"]
    assert stored["release_baseline"] == 45.0
    written = len(up.number.writes)
    await rig.advance(60)
    assert len(up.number.writes) == written
    assert up.unit.hand_back_owed
    up.number.publish(45.0)  # the device's own timeout ran out: its own value
    await rig.advance(10)
    assert not up.unit.hand_back_owed
    assert Kind.HANDED_BACK in up.journal_kinds()


# --- positive: two saves in a row, a rename --------------------------------------------------


@pytest.mark.parametrize("together", [False, True], ids=["one_after_the_other", "both_at_once"])
@pytest.mark.parametrize("route", ["gateway_thermostat", "ems_esp_one_minute"])
async def test_two_saves_in_a_row_hand_back_at_most_once(
    rig: Rig, route: str, together: bool
) -> None:
    """Two saves while control heats — the second after the first's reload, and the second
    while the first's reload is still running: at most one hand-back, never a value outside the
    circuit's limits, one loop at the end, control on with the second save's settings."""

    def with_maximum(saved: dict[str, Any]) -> None:
        saved["circuits"][0]["max_flow"] = 40.0

    up = await bring_up(rig, route, edit=with_maximum)
    jobs, trackers = plugin_shutdown_jobs(rig.hass), state_trackers(rig.hass)
    before = len(up.calls())
    if together:
        rig.hass.config_entries.async_update_entry(up.entry, options=changed(up.entry, slope(1.2)))
        rig.hass.config_entries.async_update_entry(up.entry, options=changed(up.entry, slope(1.3)))
        await rig.hass.async_block_till_done(wait_background_tasks=True)
    else:
        await save(up, slope(1.2))
        await save(up, slope(1.3))
    await rig.advance(40)
    since = up.calls()[before:]
    setpoints = [v for kind, v in since if kind == "setpoint"]
    assert setpoints.count(0.0) <= 1
    assert all(v == 0.0 or LOWEST <= v <= 40.0 for v in setpoints), setpoints
    assert len([v for v in setpoints if v <= LOWEST]) <= (3 if up.gateway else 1)  # one hand-back
    assert up.entry.options["control"]["curve"]["slope"] == 1.3
    assert rig.state("binary_sensor", "control").state == "on"
    assert rig.state("sensor", "control_state").state == "heating"
    assert plugin_shutdown_jobs(rig.hass) == jobs
    assert state_trackers(rig.hass) == trackers
    count = len(up.calls())
    await rig.advance(60)
    assert 1 <= len(up.calls()) - count <= (4 if up.gateway else 3)  # one loop


@pytest.mark.parametrize("route", ["gateway_thermostat", "ems_esp_one_minute"])
async def test_an_entity_renamed_outside_the_route_keeps_the_carry(rig: Rig, route: str) -> None:
    """The rename follower writes the options when an entity they name gets another ID: an
    entity outside the write route (a boiler signal, a room's entity) is carried as a save —
    no hand-back, the final keep-alive, control on."""

    def with_return(saved: dict[str, Any]) -> None:
        saved["signals"]["return"] = "sensor.fake_return"

    registry = er.async_get(rig.hass)
    registry.async_get_or_create(
        "sensor", "fake_boiler", "return", suggested_object_id="fake_return"
    )
    rig.hass.states.async_set("sensor.fake_return", "30.0", {"unit_of_measurement": "°C"})
    up = await bring_up(rig, route, edit=with_return)
    before = len(up.calls())
    registry.async_update_entity("sensor.fake_return", new_entity_id="sensor.boiler_return")
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert up.entry.options["signals"]["return"] == "sensor.boiler_return"
    await rig.advance(10)
    since = up.calls()[before:]
    assert lowered(since) == []
    assert Kind.KEPT_AT_SAVE in up.journal_kinds()
    assert Kind.HANDED_BACK not in up.journal_kinds()
    assert owed_issue(rig) is None
    assert rig.state("sensor", "control_state").state == "heating"
