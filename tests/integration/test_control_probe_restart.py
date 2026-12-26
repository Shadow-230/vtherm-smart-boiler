"""W32 (Q2 points 5, 7; "After the approval"): what a probe leaves behind, and what a restart,
a settings save, switching off and on and Home Assistant's stop in the middle of one do with it.

The probe's value is never the stored last command and never the value from before the plugin:
the boiler is not left on it, and it is not taken for the boiler's own lowest water. The day's
probes — with a verdict and without — are stored and read back, whatever the store holds.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import math
from typing import Any

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .probe_support import (
    FLOOR,
    FloorNumber,
    ems_esp_options,
    guard,
    start_ems_esp,
    ticking,
    until,
    warmer,
)
from .test_control import (
    Rig,
    rig,  # noqa: F401
    seed_stores,
    set_up,
    stored_control,
    unit_of,
)
from .test_control_probe import attributes, boiler

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DAY = 86400.0


async def raised(rig: Rig, number: FloorNumber) -> float:
    """Run until a probe is on the boiler; returns its value."""
    assert await until(rig, lambda: attributes(rig).get("setpoint_probe") == "raised")
    value = attributes(rig)["setpoint_probe_value"]
    assert number.attempts[-1] == pytest.approx(value, abs=0.05)
    return float(number.attempts[-1])


def never_taken_for_the_boilers(rig: Rig, probe: float) -> None:
    """The probe's value is neither the value from before the plugin nor the lowest water."""
    state = guard(rig)
    assert state.baseline is None or state.baseline != pytest.approx(probe, abs=0.05)
    assert state.lowest_water is None or state.lowest_water != pytest.approx(probe, abs=0.05)
    shown = attributes(rig).get("boiler_lowest_water")
    assert shown is None or shown != pytest.approx(probe, abs=0.05)


async def run_on_and_watch(rig: Rig, probe: float, seconds: float = 900.0) -> None:
    """Run ``seconds`` and say, at every step, that the probe's value is never taken for the
    boiler's lowest water."""
    spent = 0.0
    while spent < seconds:
        await rig.advance(10)
        spent += 10
        never_taken_for_the_boilers(rig, probe)


# --- the probe's value is stored beside the request, never as the command ------------------------


async def test_the_probes_value_is_stored_beside_the_request_and_goes_when_the_boiler_lets_it_go(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """While a probe runs the control store holds its value (``probe_held``) and the request as the
    last command; once the boiler shows its own water again, nothing is held, and the day's probe
    is stored with its verdict."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    request = number.attempts[0]
    probe = await raised(rig, number)
    stored = stored_control(hass_storage, rig)
    assert stored["probe_held"] == pytest.approx(probe, abs=0.05)
    assert stored["last_command"]["setpoint"] == request
    assert assert_no_probe_as_command(stored, probe)
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    await rig.advance(300)
    stored = unit_of(rig).stored()
    assert stored["probe_held"] is None
    assert stored["last_command"]["setpoint"] == request
    assert len(stored["probes"]) == 1  # the one with a verdict, for its day
    assert stored["probes_ended"] == []


def assert_no_probe_as_command(stored: dict[str, Any], probe: float) -> bool:
    command = stored.get("last_command") or {}
    return command.get("setpoint") != pytest.approx(probe, abs=0.05)


async def test_the_days_probes_outlive_a_session(rig: Rig) -> None:
    """Control switched off and on again: the probes of the day are still counted, as the day's
    one rewrite is, and the lowest water found is not carried over."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)
    stored_before = unit_of(rig).stored()["probes"]
    assert len(stored_before) == 1
    await rig.switch(False)
    await rig.switch(True)
    assert unit_of(rig).stored()["probes"] == stored_before
    assert guard(rig).probes == tuple(stored_before)
    assert guard(rig).lowest_water is None  # a new session finds it again


# --- in the middle of a probe --------------------------------------------------------------------


async def test_switching_off_in_the_middle_of_a_probe_does_not_leave_the_boiler_on_it(
    rig: Rig,
) -> None:
    """Q2 point 7: the hand-back must leave the probe's value too; after it the request goes out
    again once control is switched on, and the probe's value is never the boiler's lowest water."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    probe = await raised(rig, number)
    sent = len(number.attempts)
    await rig.switch(False)
    handed = number.attempts[sent:]
    assert handed
    assert all(value < probe - 1.0 for value in handed), handed  # the lowest water, no probe
    await rig.advance(120)
    assert number.attempts[-1] < probe - 1.0
    await rig.switch(True)
    await run_on_and_watch(rig, probe)
    assert attributes(rig).get("boiler_lowest_water") == pytest.approx(FLOOR, abs=0.05)
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"


async def test_a_settings_save_in_the_middle_of_a_probe_ends_it_and_hands_back(rig: Rig) -> None:
    """Q2 point 7: the settings are saved while a probe runs. The reload hands back (a carry
    would repeat the request while the boiler holds the probe's value, so none is made); the
    boiler is not left on the probe's value, and the new run starts with no probe."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    probe = await raised(rig, number)
    entry = rig.entry
    assert entry is not None
    sent = len(number.attempts)
    new = copy.deepcopy(dict(entry.options))
    new["control"] = {**new["control"], "hand_back_timeout_min": 7}
    rig.hass.config_entries.async_update_entry(entry, options=new)
    await ticking(rig, rig.hass.async_block_till_done(wait_background_tasks=True))
    after = number.attempts[sent:]
    assert after
    assert after[0] < probe - 1.0  # the hand-back first: the lowest water
    assert probe not in after[1:]  # and the probe is not asked for again
    await run_on_and_watch(rig, probe)
    assert attributes(rig).get("boiler_lowest_water") == pytest.approx(FLOOR, abs=0.05)
    assert number.attempts[-1] < probe - 1.0


async def test_home_assistants_stop_in_the_middle_of_a_probe_hands_back(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """Home Assistant stops while the boiler holds the probe's value: the hand-back runs as a
    shutdown job and what goes out last is not the probe's value. The boiler does not show the
    hand-back (it holds the value), so it stays owed — with the probe's value stored beside it."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    probe = await raised(rig, number)
    number.forced = probe  # the boiler keeps the value it was given
    number.show()
    await ticking(rig, rig.hass.async_stop())
    assert number.attempts[-1] < probe - 1.0
    stored = stored_control(hass_storage, rig)
    assert stored["hand_back_pending"] is True
    assert stored["probe_held"] == pytest.approx(probe, abs=0.05)
    assert stored["last_command"]["setpoint"] != pytest.approx(probe, abs=0.05)


async def test_an_owed_hand_back_that_finds_the_probes_value_is_not_another_controllers(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The unload's hand-back went out but the boiler still shows the probe's value, so it stays
    owed with that value stored. At the next start the boiler shows it: it is the plugin's own —
    no other controller, no hand-back failed — and it is given back again; once the boiler lets go
    the debt is paid and nothing is held."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    probe = await raised(rig, number)
    number.forced = probe
    number.show()
    entry = rig.entry
    assert entry is not None
    await ticking(rig, rig.hass.config_entries.async_unload(entry.entry_id))
    stored = stored_control(hass_storage, rig)
    assert stored["hand_back_pending"] is True
    assert stored["probe_held"] == pytest.approx(probe, abs=0.05)
    sent = len(number.attempts)
    await set_up(rig, entry)
    await rig.advance(60)
    assert number.attempts[sent] < probe - 1.0  # given back again, first
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"
    never_taken_for_the_boilers(rig, probe)
    number.forced = None  # the boiler lets the probe's value go
    number.given = None
    number.show()
    await rig.advance(600)
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"
    assert unit_of(rig).stored()["probe_held"] is None
    assert unit_of(rig).stored()["hand_back_pending"] is False


async def test_a_restart_after_a_crash_in_the_middle_of_a_probe_hands_back_and_forgets_it(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The control store was written when the probe began (its value beside the request); Home
    Assistant crashes, so no hand-back was made, and the boiler still shows the probe's value.
    The next start gives back what the last run held — the probe's value is the plugin's own, not
    another controller's —, takes the boiler again, and never takes it for the boiler's lowest
    water or the value from before the plugin; the lowest water is found anew."""
    number = boiler(rig)
    await start_ems_esp(rig, number)
    request = number.attempts[0]
    probe = await raised(rig, number)
    left = copy.deepcopy(stored_control(hass_storage, rig))
    assert left["controlling"] is True
    assert left["probe_held"] == pytest.approx(probe, abs=0.05)
    assert left["last_command"]["setpoint"] == request
    entry = rig.entry
    assert entry is not None
    await ticking(rig, rig.hass.config_entries.async_unload(entry.entry_id))
    seed_stores(hass_storage, entry, left, "0.2.2")
    number.given = probe  # a crash made no hand-back: the boiler still holds the probe's value
    number.show()
    sent = len(number.attempts)
    await set_up(rig, entry)
    await rig.advance(30)
    handed = number.attempts[sent:]
    assert handed
    assert handed[0] < probe - 1.0  # given back first, the probe's value left
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"
    assert rig.state("binary_sensor", "alarm_hand_back_failed").state == "off"
    await run_on_and_watch(rig, probe, 1200)
    assert attributes(rig).get("boiler_lowest_water") == pytest.approx(FLOOR, abs=0.05)
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"


# --- what the control store holds, wrong or missing ----------------------------------------------


async def start_with_store(
    rig: Rig, hass_storage: dict[str, Any], number: FloorNumber, **control: Any
) -> MockConfigEntry:
    """EMS-ESP's entry over the stores an earlier run left: control wanted on, nothing held."""
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=ems_esp_options(rig, number)
    )
    entry.add_to_hass(rig.hass)
    seed_stores(hass_storage, entry, {"enabled": True} | control, "0.2.2")
    await set_up(rig, entry)
    rig.entry = entry
    return entry


def now() -> float:
    return dt_util.utcnow().timestamp()


@pytest.mark.parametrize(
    "bad",
    [
        "yesterday",
        7,
        {"at": 1.0},
        [math.nan],
        [math.inf],
        ["x"],
        [None],
        [True],
        [[1.0]],
        [-math.inf],
    ],
    ids=repr,
)
@pytest.mark.parametrize("key", ["probes", "probes_ended"])
async def test_the_days_probes_that_cannot_be_read_count_for_none(
    rig: Rig, hass_storage: dict[str, Any], key: str, bad: Any
) -> None:
    """A wrong type, NaN or infinity, a flag, nested or missing values: no crash, no value that is
    not a time is kept, and control goes on writing its request."""
    number = boiler(rig)
    await start_with_store(rig, hass_storage, number, **{key: bad})
    await rig.advance(60)
    kept = getattr(guard(rig), key)
    assert all(isinstance(t, float) and math.isfinite(t) for t in kept), kept
    stored = unit_of(rig).stored()[key]
    assert all(isinstance(t, float) and math.isfinite(t) for t in stored), stored
    assert number.attempts[0] > 0.0
    assert rig.state("binary_sensor", "control").state == "on"


@pytest.mark.parametrize("key", ["probes", "probes_ended"])
async def test_a_missing_or_empty_record_of_probes_is_none(
    rig: Rig, hass_storage: dict[str, Any], key: str
) -> None:
    """An older store has neither; an empty list is none: a probe may be made."""
    number = boiler(rig)
    await start_with_store(rig, hass_storage, number, **({} if key == "probes" else {key: []}))
    assert getattr(guard(rig), key) == ()
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)


async def test_probes_older_than_a_day_are_forgotten(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The count is the last 24 hours': three probes from two days ago leave room for one now."""
    number = boiler(rig)
    old = now() - 2 * DAY
    await start_with_store(
        rig, hass_storage, number, probes=[old, old + 10, old + 20], probes_ended=[old, old + 5]
    )
    assert guard(rig).probes == ()
    assert guard(rig).probes_ended == ()
    assert await until(rig, lambda: attributes(rig).get("boiler_lowest_water") is not None)


@pytest.mark.parametrize("key", ["probes", "probes_ended"])
async def test_three_probes_of_the_day_leave_no_fourth_and_the_value_is_judged_as_before(
    rig: Rig, hass_storage: dict[str, Any], key: str
) -> None:
    """After three probes within 24 hours — with a verdict, or ended without one — no more is made
    that day, and the warmer value is judged as before: control gives the boiler back. Nothing is
    asked for above the request."""
    number = boiler(rig)
    recent = [now() - 3600.0, now() - 7200.0, now() - 10800.0]
    await start_with_store(rig, hass_storage, number, **{key: recent})
    request_seen = None
    assert await until(
        rig, lambda: rig.state("binary_sensor", "alarm_outside_change").state == "on", 3600
    )
    request_seen = number.attempts[0]
    assert not warmer(number, request_seen)
    assert attributes(rig).get("setpoint_probe") is None


@pytest.mark.parametrize("count", [50, 1000])
async def test_far_too_many_stored_probes_are_no_more_than_the_day_allows(
    rig: Rig, hass_storage: dict[str, Any], count: int
) -> None:
    """A store with far more entries than a day can have: no crash, and it counts as spent."""
    number = boiler(rig)
    recent = [now() - 60.0 * (i + 1) for i in range(count)]
    await start_with_store(rig, hass_storage, number, probes=recent)
    assert await until(
        rig, lambda: rig.state("binary_sensor", "alarm_outside_change").state == "on", 3600
    )
    assert not warmer(number, number.attempts[0])


async def test_probes_dated_in_the_future_are_never_a_crash_nor_a_probe_value(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The clock was set back, or the store was edited: times after now. Control starts and writes;
    whatever is kept is a finite time, and nothing above the highest water is written."""
    number = boiler(rig)
    future = now() + 5 * DAY
    await start_with_store(rig, hass_storage, number, probes=[future], probes_ended=[future])
    await rig.advance(900)
    assert all(math.isfinite(t) for t in guard(rig).probes + guard(rig).probes_ended)
    assert max(number.attempts) <= 70.0
    assert rig.state("binary_sensor", "control").state == "on" or (
        rig.state("binary_sensor", "alarm_outside_change").state == "on"
    )


@pytest.mark.parametrize(
    "bad", ["x", math.nan, math.inf, -math.inf, True, [], {"v": 1}, -5.0, 0.0, 1e9], ids=repr
)
async def test_a_probe_value_in_the_store_that_cannot_be_read_is_no_value(
    rig: Rig, hass_storage: dict[str, Any], bad: Any
) -> None:
    """``probe_held`` of the wrong type, not finite, a flag, negative, zero or absurd: none is
    held — control does not hand back for a value that cannot be real, does not write it and
    does not keep it."""
    number = boiler(rig)
    await start_with_store(rig, hass_storage, number, probe_held=bad)
    await rig.advance(60)
    assert unit_of(rig).stored()["probe_held"] is None
    assert bad not in number.attempts or bad is True
    assert rig.state("binary_sensor", "control").state == "on"
    assert rig.state("binary_sensor", "alarm_outside_change").state == "off"


@pytest.mark.parametrize("bad", [None, "yesterday", math.nan, math.inf, True, [], -1.0])
async def test_the_one_rewrite_of_the_day_that_cannot_be_read_is_none(
    rig: Rig, hass_storage: dict[str, Any], bad: Any
) -> None:
    """``rewritten_at`` beside the probes: missing (None), a wrong type or not a number is none
    — the day's rewrite is free —, and control starts."""
    number = boiler(rig)
    await start_with_store(rig, hass_storage, number, rewritten_at=bad)
    await rig.advance(60)
    kept = guard(rig).rewritten_at
    assert kept is None or (isinstance(kept, float) and math.isfinite(kept))
    assert rig.state("binary_sensor", "control").state == "on"
