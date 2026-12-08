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

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.vtherm_smart_boiler import coordinator as coordinator_module
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.interface_restart import QUIET_S
from custom_components.vtherm_smart_boiler.core.journal import Entry, Kind

from .harness import analyse_now
from .test_control import (  # the rig fixtures come with them
    EXPECTED,
    HAND_BACK,
    Rig,
    rig,  # noqa: F401
    start,
)
from .test_setup import STOPPED, _alive_key, _restart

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
