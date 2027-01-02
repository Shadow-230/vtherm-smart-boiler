"""Decision 3 (user guide 4.7, "After a restart"; ``docs/en/technical/technical.md``, the restore):
the plugin gives its last command again at once only where the control section it took the boiler
with is the one it has now; where that section changed, the boiler is handed back first and the
command is not given again.

The two sides are read the same way: the stored one was once read through the entry migrations
(``control_config.section_as_migrated``), which write the comfort correction's "off" into a
section that holds no answer, and the entry's own was not. No form stores that answer since the
correction is no longer offered, so every entry set up since then looked changed at each restart
and the boiler was handed back first (the testbed's second round).

Written from those rules, not from the code:

- an entry as the forms store one today, its control store taken from a real run, restarted after
  a crash and after a clean stop: the last command goes out at once, nothing is handed back first,
  it is kept through the recognition period — on the water path and on the relay's;
- the same over the options the real forms wrote, so a field the forms stop storing later is caught
  too;
- the comfort correction's answer on one side and not on the other: ``False`` against nothing is
  unchanged, in either direction; ``True`` against nothing, or against ``False``, is changed;
- negative: a real change of the control section, and a stored section that is missing, ``None``,
  empty, a list, a text or a number: no crash, the command not given again, the boiler handed back
  where the store says it was held;
- a settings save's carry that lapsed before the first write, over an entry without the answer:
  where the section is unchanged the command is given again as after a restart.
"""

# The control tests' ``rig`` and ``relay`` fixtures are imported by name: each test's parameter of
# that name is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import logging
from typing import Any

import pytest
from homeassistant.util.dt import utcnow
from pytest_homeassistant.common import async_fire_time_changed

from .carry_run_support import hold_before_the_platforms, settle
from .guard_support import try_mode
from .test_control import (
    RESTORED,
    START,
    FakeRelay,
    Rig,
    add_current_entry,
    control_key,
    not_started,
    options,
    relay,  # noqa: F401
    relay_options,
    rig,  # noqa: F401
    seed_stores,
    set_up,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

PATHS = ("water", "relay")
ABSENT = object()  # the answer is not stored at all
CORRECTION = "comfort_correction"


def entry_options(rig: Rig, path: str, **control: Any) -> dict[str, Any]:
    """The options of an entry as the forms store one today: a control section with no answer for
    the comfort correction."""
    found = (
        options(rig.zones, **control) if path == "water" else relay_options(rig.zones, **control)
    )
    assert CORRECTION not in found["control"]
    return found


def heats(rig: Rig, path: str, relay: FakeRelay) -> bool:
    """Whether the boiler is asked to heat now."""
    if path == "relay":
        return relay.on
    switched = [value for kind, value in rig.gateway.calls if kind == "ch"]
    return bool(switched) and switched[-1] is True


async def run_and_stop(
    rig: Rig, path: str, relay: FakeRelay, entry_opts: dict[str, Any], stop: str
) -> dict[str, Any]:
    """A real run of the unit: the entry set up, control on, the boiler heating for a minute. Then
    a crash (what the unit stored as it stood) or a clean stop (the store after the unload). Returns
    the control store the run left."""
    entry = add_current_entry(rig, copy.deepcopy(entry_opts))
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(60)
    assert heats(rig, path, relay)
    unit = entry.runtime_data.control
    left = copy.deepcopy(unit.stored())
    assert left["last_command"] is not None
    assert left["last_command"]["heating"] is True
    if stop == "clean":
        assert await rig.hass.config_entries.async_unload(entry.entry_id)
        await rig.hass.async_block_till_done()
        left = copy.deepcopy(rig.storage[control_key(entry)]["data"])
        assert left["last_command"] is not None
        assert left["last_command"]["heating"] is True
    else:
        assert await rig.hass.config_entries.async_unload(entry.entry_id)
        await rig.hass.async_block_till_done()
    return left


async def restarted(
    rig: Rig, path: str, relay: FakeRelay, entry_opts: dict[str, Any], left: dict[str, Any]
) -> None:
    """A new entry over the store the run left, as after a restart: nothing of the old run is
    written, VT's zones have not started yet (the recognition period)."""
    rig.gateway.calls.clear()
    relay.calls.clear()
    not_started(rig)
    entry = add_current_entry(rig, copy.deepcopy(entry_opts))
    seed_stores(rig.storage, entry, copy.deepcopy(left), "0.2.2")
    await set_up(rig, entry)


async def given_again_and_kept(
    rig: Rig, path: str, relay: FakeRelay, command: dict[str, Any]
) -> None:
    """The last command went out at once, nothing was handed back first, and it is kept through
    the recognition period."""
    await rig.advance(10)
    assert rig.entry is not None
    assert not rig.entry.runtime_data.control.hand_back_owed
    if path == "water":
        first, second = rig.gateway.calls[:2]
        # The gateway is written to a tenth of a degree.
        assert (first[0], second) == ("setpoint", ("ch", True))
        assert first[1] == pytest.approx(command["setpoint"], abs=0.06)
        await rig.advance(300, step=30)
        assert ("setpoint", 0.0) not in rig.gateway.calls
        assert set(rig.gateway.setpoints()) == {first[1]}  # kept, nothing decided anew
    else:
        assert relay.calls[:1] == [True]
        await rig.advance(300, step=30)
        assert False not in relay.calls
        assert relay.on


@pytest.mark.parametrize("stop", ["crash", "clean"])
@pytest.mark.parametrize("path", PATHS)
async def test_an_entry_as_the_forms_store_it_gives_its_last_command_again_at_once(
    rig: Rig, relay: FakeRelay, path: str, stop: str
) -> None:
    """An entry whose control section holds no answer for the comfort correction, as the forms
    store one today, its control store from a real run that heated: after a crash and after a clean
    stop the last command goes out at once, nothing is handed back first, and it is kept through the
    recognition period."""
    entry_opts = entry_options(rig, path)
    left = await run_and_stop(rig, path, relay, entry_opts, stop)
    assert CORRECTION not in left["taken_with"]  # what the run took the boiler with
    await restarted(rig, path, relay, entry_opts, left)
    await given_again_and_kept(rig, path, relay, left["last_command"])


async def test_an_entry_as_the_real_forms_store_it_gives_its_last_command_again(
    rig: Rig,
) -> None:
    """The same over the options the real forms wrote: the "Control mode" form saved as a user
    saves it. Whatever the forms store now — or stop storing later — the last command is given
    again after a restart."""
    entry = add_current_entry(rig, entry_options(rig, "water"))
    await set_up(rig, entry)
    assert (await try_mode(rig)).saved
    saved = copy.deepcopy(dict(entry.options))
    assert saved["control"]["write_path"]
    assert await rig.hass.config_entries.async_unload(entry.entry_id)
    await rig.hass.async_block_till_done()
    left = await run_and_stop(rig, "water", _NO_RELAY, saved, "crash")
    await restarted(rig, "water", _NO_RELAY, saved, left)
    await given_again_and_kept(rig, "water", _NO_RELAY, left["last_command"])


class _NoRelay:
    """The water path has no relay: the helpers take one all the same."""

    on = False
    calls: list[bool] = []  # noqa: RUF012


_NO_RELAY: Any = _NoRelay()


# --- the comfort correction's answer on one side and not on the other -----------------------------


def restorable_over(rig: Rig, taken: dict[str, Any], **changes: Any) -> dict[str, Any]:
    """The control store a run that held the boiler left: the last command given again if the
    options are as it took the boiler with."""
    return {
        "enabled": True,
        "controlling": True,
        "last_command": {"heating": True, "setpoint": RESTORED, "at": START.timestamp()},
        "taken_with": taken,
    } | changes


async def restart_over(rig: Rig, stored: Any, **control: Any) -> None:
    """A restart of an entry as the forms store one, ``control`` laid over its control section."""
    rig.gateway.calls.clear()
    not_started(rig)
    entry = add_current_entry(rig, options(rig.zones, **control))
    seed_stores(rig.storage, entry, stored, "0.2.2")
    await set_up(rig, entry)
    await rig.advance(60)


def given_again(rig: Rig) -> bool:
    """Whether the last command went out at once, nothing handed back before it."""
    return rig.gateway.calls[:2] == [("setpoint", RESTORED), ("ch", True)] and (
        ("setpoint", 0.0) not in rig.gateway.calls
    )


def handed_back_first(rig: Rig) -> bool:
    """Whether the owed hand-back went out and the last command was not given again."""
    return ("setpoint", 0.0) in rig.gateway.calls and RESTORED not in rig.gateway.setpoints()


@pytest.mark.parametrize(
    ("stored", "now", "unchanged"),
    [
        (ABSENT, ABSENT, True),
        (False, ABSENT, True),
        (ABSENT, False, True),
        (False, False, True),
        (True, True, True),
        (True, ABSENT, False),
        (ABSENT, True, False),
        (True, False, False),
        (False, True, False),
    ],
    ids=lambda value: "absent" if value is ABSENT else str(value),
)
async def test_the_comfort_correction_answer_on_one_side_only_changes_nothing_unless_it_is_on(
    rig: Rig, stored: Any, now: Any, unchanged: bool
) -> None:
    """``False`` against no answer is no change, either way; ``True`` against no answer or against
    ``False`` is one: the boiler is handed back first and the command is not given again."""
    taken = options(rig.zones)["control"] | ({} if stored is ABSENT else {CORRECTION: stored})
    await restart_over(
        rig, restorable_over(rig, taken), **({} if now is ABSENT else {CORRECTION: now})
    )
    if unchanged:
        assert given_again(rig)
    else:
        assert handed_back_first(rig)


# --- negative -----------------------------------------------------------------------------------


async def test_a_real_change_of_the_control_section_hands_back_first(rig: Rig) -> None:
    """Negative: the curve's slope moved since the boiler was taken: handed back first, the old
    command is not given again."""
    taken = options(rig.zones)["control"]
    await restart_over(rig, restorable_over(rig, taken), curve={"slope": 1.5})
    assert handed_back_first(rig)


async def test_a_changed_write_target_hands_back_first(rig: Rig) -> None:
    """Negative: the gateway the command goes to is another one now: handed back first (by the
    route the boiler was taken with), the command not given again."""
    taken = options(rig.zones)["control"] | {"gateway_id": "another_gateway"}
    await restart_over(rig, restorable_over(rig, taken))
    assert RESTORED not in rig.gateway.setpoints()


@pytest.mark.parametrize(
    "taken",
    [ABSENT, None, {}, [], ["write_path"], "text", 5, True, 1.5],
    ids=lambda value: "missing" if value is ABSENT else repr(value)[:20],
)
async def test_a_stored_section_of_another_shape_gives_no_command_again_and_crashes_nothing(
    rig: Rig, taken: Any
) -> None:
    """Negative: ``taken_with`` missing, ``None``, empty or of another shape: no crash, the last
    command is not given again, and the boiler is handed back where the store says it was held."""
    stored = restorable_over(rig, {})
    if taken is ABSENT:
        del stored["taken_with"]
    else:
        stored["taken_with"] = taken
    await restart_over(rig, stored)
    assert "control_error" not in rig.state("sensor", "control_state").attributes["blockers"]
    assert handed_back_first(rig)


# --- a settings save's carry that lapsed before the first write ---------------------------------


async def test_a_carry_that_lapsed_gives_the_last_command_again_over_an_entry_without_the_answer(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A settings save carries control through the reload; the reload's platforms are held past
    the carry's window, so it lapsed before the first write. Over an entry as the forms store one,
    the control section unchanged — the save moved a value outside it —, the last command is given
    again as after a restart: no hand-back, the boiler still held."""
    caplog.set_level(logging.INFO, logger="custom_components.vtherm_smart_boiler.control")
    entry = add_current_entry(rig, entry_options(rig, "water"))
    await set_up(rig, entry)
    await rig.switch(True)
    await rig.advance(60)
    before = rig.gateway.setpoints()[-1]
    written = len(rig.gateway.calls)
    gate = hold_before_the_platforms(rig, monkeypatch)
    changed = copy.deepcopy(dict(entry.options))
    changed["parameters"] = {**changed.get("parameters", {}), "boiler_max_power": 21.0}
    rig.hass.config_entries.async_update_entry(entry, options=changed)
    await gate.held()
    for _ in range(11):  # 55 seconds, the carry's window is a minute
        rig.freezer.tick(5)
        async_fire_time_changed(rig.hass, utcnow())
        await settle()
    gate.open.set()
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    tail = rig.gateway.calls[written:]
    assert "carry lapsed before the first write" in caplog.text  # the lapse is what ran
    assert ("setpoint", 0.0) not in tail
    assert ("setpoint", before) in tail
    assert rig.state("sensor", "control_state").state == "heating"
