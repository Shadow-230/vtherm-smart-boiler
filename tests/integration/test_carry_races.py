"""I23.5.6 (b), negative: races. A settings save's reload is not the only thing that stops the
plugin: Home Assistant's stop, a disable, a removal, a manual reload and a setup retry take the
same ``setup_lock`` and the same unit. Wherever one of them gets there first, or is already
there, the boiler is handed back whole and no carry is left behind. Written from
``plan-i23-5-settings-save.md`` ("Facts" 2–4, rule R1.8, "Negative: races"), not from the code.
"""

# The control tests' fixtures are imported by name.
# ruff: noqa: F811

from __future__ import annotations

import asyncio

import pytest
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler import CARRY_KEY, CARRY_REQUEST_KEY
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.journal import Kind

from .carry_helpers import OLD_WATER, Up, bring_up, changed, owed_issue
from .test_carry_refused import (
    _no_wait_for_a_late_report,  # noqa: F401
    interval,
    journal_after_save,
    whole,
)
from .test_control import (
    HAND_BACK,
    Rig,
    low_setpoint_off,  # noqa: F401
    rig,  # noqa: F401
    settle,
)

pytestmark = [
    pytest.mark.usefixtures("enable_custom_integrations"),
    pytest.mark.usefixtures("low_setpoint_off"),
]


def hand_backs(rig: Rig, since: int = 0) -> int:
    """How many whole hand-backs the gateway got since its ``since``-th call."""
    calls = rig.gateway.calls[since:]
    return sum(1 for i in range(len(calls)) if calls[i : i + 3] == HAND_BACK)


def nothing_in_memory(rig: Rig) -> None:
    """No carry and no request left in Home Assistant's data for any entry."""
    assert rig.hass.data.get(CARRY_KEY, {}) == {}
    assert rig.hass.data.get(CARRY_REQUEST_KEY, {}) == {}


def saved(up: Up) -> None:
    """The options saved: the listener's reload starts as a task of its own."""
    up.rig.hass.config_entries.async_update_entry(up.entry, options=changed(up.entry, interval()))


# --- Home Assistant stopping during the save ----------------------------------------------


async def test_home_assistant_stopping_first_hands_back_whole_and_the_reload_carries_nothing(
    rig: Rig,
) -> None:
    """Home Assistant's stop begins: Stage 1 runs the shutdown jobs while its state still reads
    "running". The unit's job hands back — its first call slow — and a save's reload that comes
    meanwhile waits for the unit: its unload's stop finds the unit stopped and carries
    nothing. The boiler gets the whole hand-back once, no final keep-alive, no carry stays in
    memory, and the journal says handed back."""
    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)
    journal = up.entry.runtime_data.journal
    gate = asyncio.Event()
    rig.gateway.block_hand_back = gate  # the stop's hand-back starts, its first call hangs
    stopping = asyncio.ensure_future(rig.hass.async_stop())
    await settle(rounds=100)
    assert rig.gateway.calls[-1] == ("ch", True)  # the job is in its hand-back
    saved(up)  # the save's reload comes while the job holds the unit
    await settle(rounds=100)
    gate.set()
    await settle(stopping, rounds=500)
    await stopping
    since = rig.gateway.calls[before:]
    # The first thing the boiler gets is the whole hand-back, with no final keep-alive before it.
    # What the reload's new run does after it — it may start in the stopping Home Assistant, write
    # again and be handed back a second time, depending on timing — is the plan's accepted gap
    # ("a reload whose new run starts after Stage 1 began", today's matter, not changed here):
    # so at least one whole hand-back; every hand-back the boiler gets is a whole one (a lowest
    # setpoint is always followed by ``CH=1`` and ``CS=0``); the first run's journal (read from
    # the object taken before the stop: the entry may be unloaded by now) says handed back.
    assert since[:3] == HAND_BACK, since
    for i, call in enumerate(since):
        if call == HAND_BACK[0]:
            assert since[i : i + 3] == HAND_BACK, since
    assert hand_backs(rig, before) >= 1
    kinds = [e.kind for e in journal.entries]
    assert Kind.HANDED_BACK in kinds
    assert Kind.KEPT_AT_SAVE not in kinds
    nothing_in_memory(rig)


async def test_home_assistant_stopping_while_the_unloads_keep_alive_hangs_leaves_no_carry(
    rig: Rig,
) -> None:
    """The reverse order, a gap the plan accepts for a lapsing route: the save's unload is
    already writing its final keep-alive — slowly — when Home Assistant's stop begins. The
    carry is not passed to a new run (Home Assistant is stopping): none stays in memory, nothing
    is written afterwards, nothing raises; the boiler's setpoint lapses by itself and the next
    start follows today's rules."""
    up = await bring_up(rig, "gateway_thermostat")
    gate = asyncio.Event()
    rig.gateway.block = gate  # the final keep-alive hangs
    saved(up)
    await settle(rounds=100)
    stopping = asyncio.ensure_future(rig.hass.async_stop())
    await settle(rounds=100)
    gate.set()
    await settle(stopping, rounds=500)
    await stopping
    nothing_in_memory(rig)
    count = len(rig.gateway.calls)
    await rig.hass.async_block_till_done()
    assert len(rig.gateway.calls) == count  # nothing more once the stop is over


# --- a disable ---------------------------------------------------------------------------


async def test_a_disable_holding_the_lock_first_hands_back_and_the_save_sets_nothing_up(
    rig: Rig,
) -> None:
    """The entry is being disabled — its unload's hand-back slow — when a save comes: the save's
    reload finds the lock held, so it asks for no carry; the disable's unload hands back whole;
    the save's reload then sets nothing up, the entry stays disabled, no carry is left."""
    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)
    gate = asyncio.Event()
    rig.gateway.block_hand_back = gate
    disabling = asyncio.ensure_future(
        rig.hass.config_entries.async_set_disabled_by(up.entry.entry_id, ConfigEntryDisabler.USER)
    )
    await settle(rounds=100)
    assert rig.gateway.calls[-1] == ("ch", True)  # the disable's hand-back is under way
    saved(up)
    await settle(rounds=100)
    gate.set()
    await settle(disabling, rounds=500)
    await disabling
    await rig.hass.async_block_till_done()
    assert rig.gateway.calls[before:] == HAND_BACK, rig.gateway.calls[before:]
    assert up.entry.state is ConfigEntryState.NOT_LOADED
    assert up.entry.disabled_by is ConfigEntryDisabler.USER
    nothing_in_memory(rig)
    assert owed_issue(rig) is None  # the hand-back was made


async def test_a_disable_set_while_the_saves_reload_waits_for_the_lock_hands_back(
    rig: Rig,
) -> None:
    """The lock is held (a setup retry, say) when the save comes, and the entry is disabled
    meanwhile: whichever reload takes the lock first unloads a disabled entry — never a carry:
    the whole hand-back, the entry left disabled and not set up."""
    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)
    await up.entry.setup_lock.acquire()
    try:
        saved(up)
        await settle(rounds=100)
        disabling = asyncio.ensure_future(
            rig.hass.config_entries.async_set_disabled_by(
                up.entry.entry_id, ConfigEntryDisabler.USER
            )
        )
        await settle(rounds=100)
        assert up.entry.disabled_by is ConfigEntryDisabler.USER
    finally:
        up.entry.setup_lock.release()
    await settle(disabling, rounds=500)
    await disabling
    await rig.hass.async_block_till_done()
    since = rig.gateway.calls[before:]
    assert whole(since), since
    assert ("setpoint", OLD_WATER) not in since  # no final keep-alive
    assert up.entry.state is ConfigEntryState.NOT_LOADED
    nothing_in_memory(rig)


# --- a removal ---------------------------------------------------------------------------


async def test_a_removal_holding_the_lock_first_hands_back_and_leaves_no_carry(rig: Rig) -> None:
    """The entry is being removed — its unload's hand-back slow — when a save comes: the removal
    holds ``setup_lock``, so the save asks for no carry; the unload hands back whole; the entry
    is gone and the save's reload has nothing to reload; no carry in memory, no debt left."""
    up = await bring_up(rig, "gateway_thermostat")
    entry_id = up.entry.entry_id
    before = len(rig.gateway.calls)
    gate = asyncio.Event()
    rig.gateway.block_hand_back = gate
    removing = asyncio.ensure_future(rig.hass.config_entries.async_remove(entry_id))
    await settle(rounds=100)
    assert rig.gateway.calls[-1] == ("ch", True)
    saved(up)
    await settle(rounds=100)
    gate.set()
    await settle(removing, rounds=500)
    await removing
    await rig.hass.async_block_till_done()
    assert rig.gateway.calls[before:] == HAND_BACK, rig.gateway.calls[before:]
    assert rig.hass.config_entries.async_get_entry(entry_id) is None
    nothing_in_memory(rig)
    registry = ir.async_get(rig.hass)
    assert registry.async_get_issue(DOMAIN, f"hand_back_owed_{entry_id}") is None


async def test_a_removal_that_comes_after_the_saves_carry_hands_back_in_its_unload(
    rig: Rig,
) -> None:
    """The save's unload carries (its final keep-alive hangs meanwhile) and the entry is removed
    before the new run is up: the removal takes the lock after the reload; the run it unloads
    hands the boiler back, whole, in the removal's unload — the debt the carry skipped is not
    lost — and nothing stays behind."""
    up = await bring_up(rig, "gateway_thermostat")
    entry_id = up.entry.entry_id
    before = len(rig.gateway.calls)
    gate = asyncio.Event()
    rig.gateway.block = gate  # the final keep-alive hangs (not the hand-back's writes)
    saved(up)
    await settle(rounds=100)
    removing = asyncio.ensure_future(rig.hass.config_entries.async_remove(entry_id))
    await settle(rounds=100)
    gate.set()
    await settle(removing, rounds=800)
    await removing
    await rig.hass.async_block_till_done()
    since = rig.gateway.calls[before:]
    assert whole(since), since  # whoever ran last handed the boiler back whole
    assert rig.hass.config_entries.async_get_entry(entry_id) is None
    nothing_in_memory(rig)


# --- a manual reload, a setup retry holding the lock -------------------------------------


async def test_a_manual_reload_holding_the_lock_first_hands_back_the_save_then_carries_none(
    rig: Rig,
) -> None:
    """A manual reload (``async_reload``) is under way — its unload's hand-back slow — when a
    save comes: the save asks for no carry (the lock is held). The reload's unload hands back
    whole; the save's reload then unloads the run the first one set up, which never carried:
    nothing is kept alive, no ``kept_at_save`` is journaled, one loop at the end."""
    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)
    gate = asyncio.Event()
    rig.gateway.block_hand_back = gate
    reloading = asyncio.ensure_future(rig.hass.config_entries.async_reload(up.entry.entry_id))
    await settle(rounds=100)
    assert rig.gateway.calls[-1] == ("ch", True)
    saved(up)
    await settle(rounds=100)
    gate.set()
    await settle(reloading, rounds=500)
    await reloading
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(30)
    since = rig.gateway.calls[before:]
    assert since[:3] == HAND_BACK, since  # the manual reload's, whole
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert ("setpoint", OLD_WATER) not in since[:3]
    assert up.entry.state is ConfigEntryState.LOADED
    nothing_in_memory(rig)
    count = len(rig.gateway.calls)
    await rig.advance(60)
    assert 1 <= len(rig.gateway.calls) - count <= 4  # one loop


async def test_a_save_while_a_setup_retry_holds_the_lock_makes_no_request(rig: Rig) -> None:
    """R1.8: the options listener asks for a carry only where ``setup_lock`` exists and is free
    right before it awaits the reload. With the lock held by something else (a setup retry) no
    request is made: the unload that follows hands back whole, with no keep-alive and no carry,
    and journals it."""
    up = await bring_up(rig, "gateway_thermostat")
    before = len(rig.gateway.calls)
    await up.entry.setup_lock.acquire()
    try:
        saved(up)
        await settle(rounds=100)
        assert rig.hass.data.get(CARRY_REQUEST_KEY, {}) == {}
    finally:
        up.entry.setup_lock.release()
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    await rig.advance(30)
    since = rig.gateway.calls[before:]
    assert since[:3] == HAND_BACK, since
    assert Kind.KEPT_AT_SAVE not in up.journal_kinds()
    assert Kind.HANDED_BACK in journal_after_save(up)
    nothing_in_memory(rig)
