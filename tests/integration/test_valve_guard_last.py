"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``, "Restart, unload, crash"): the two
ends of a hold the other tests leave loose. Written from the plan, not from the code.

- **A step that fails while the limit holds, and the tidy-up of what the limit told fails too.**
  The plan: a step of the plugin fails, as today — the boiler is handed back, the sensor "Heating
  held" turns unavailable, VT is told nothing (``None``), and the error's blocker and repair come.
  Where clearing the alarm's own state fails as well, none of that may be lost and nothing may
  crash: the hand-back stands, the writes to the boiler stop, and the next step after control is
  switched on again holds as before.
- **Control removed since a history with holds was kept.** A hold in the kept history must not last
  for ever: with control gone nothing tells it on, and the series ends with an unknown at the
  start.
"""

# The control tests' ``rig`` and ``relay`` fixtures, and the decider tests' ``fresh_api``, are
# imported by name: each test's parameter of that name is the fixture pytest injects.
# ruff: noqa: F811

from __future__ import annotations

import threading
from typing import Any

import pytest

import custom_components.vtherm_smart_boiler as integration
from custom_components.vtherm_smart_boiler import control as control_module
from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

from .test_boiler_decider import asked, fresh_api  # noqa: F401
from .test_control import (  # the fixtures come with them
    FakeRelay,
    Rig,
    relay,  # noqa: F401
    rig,  # noqa: F401
    without_control,
)
from .test_history_copy import Recorder
from .test_valve_guard_history import history, now
from .test_valve_guard_history_copy import (
    HELD,
    again,
    hold_in_a_copy,
    plain,
    recorded,  # noqa: F401
    values,
)
from .valve_guard_house import (
    LOCK_ISSUE,
    MINUTE,
    PATHS,
    lose,
    obeying_vt,
    open_house,
    valve_room,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")
both_paths = pytest.mark.parametrize("path", PATHS)
LOCK_TOLD = 4 * MINUTE + 20


def broken(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError("boom")


# --- a failed step while the limit holds -------------------------------------------------------


@both_paths
async def test_a_failed_step_is_handed_back_though_the_limits_own_tidy_up_fails_too(
    rig: Rig, relay: FakeRelay, path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lock's alarm is on, heating held; a step fails and, as control is handed back, ending
    what the limit told raises as well. No crash; control stays handed back with its error's
    blocker; the sensor is unavailable and VT is told nothing — never a hold nobody ends."""
    vt = obeying_vt(rig)
    valve_room(rig, "living", 60)
    house = await open_house(rig, path, relay, settle=True)
    lose(rig, "living")
    await house.run(LOCK_TOLD)
    assert house.alarm().state == "on"
    assert vt.answers[-1] is False
    house.allow_error = True
    with monkeypatch.context() as patch:
        patch.setattr(control_module, "loop_step", broken)
        patch.setattr(control_module.ControlUnit, "_end_guard_told", broken)
        await house.run(20)
        assert "control_error" in rig.entry.runtime_data.control.status.blockers
        assert house.held().state == "unavailable"
        assert vt.answers[-1] is None
        assert vt.api.get_central_boiler_decider().decide_central_boiler(asked()) is None
    # Switched off and on again once the fault is gone, the hold is back and VT is told "no".
    await rig.switch(False)
    await rig.switch(True)
    house.allow_error = False
    await house.run(30)
    assert house.held().state == "on"
    assert vt.answers[-1] is False


@both_paths
async def test_a_failed_step_never_leaves_the_sensor_on_where_the_tidy_up_fails(
    rig: Rig, relay: FakeRelay, path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the limit holding at a plain step (no lock), a failing step and a failing tidy-up:
    "Heating held" does not stay on for a hold nobody follows any more."""
    vt = obeying_vt(rig)
    valve_room(rig, "living", 30)
    house = await open_house(rig, path, relay, settle=True)
    await house.run(3 * MINUTE)
    assert house.held().state == "on"
    house.allow_error = True
    with monkeypatch.context() as patch:
        patch.setattr(control_module, "loop_step", broken)
        patch.setattr(control_module.ControlUnit, "_end_guard_told", broken)
        await house.run(20)
        assert house.held().state != "on"
        assert vt.answers[-1] is None
    assert house.issue(LOCK_ISSUE) is None


# --- control removed since a history with holds was kept ---------------------------------------


@pytest.mark.parametrize("read_first", [True, False], ids=["read-first", "sensor-gone-first"])
async def test_a_hold_in_the_kept_history_does_not_last_once_control_is_removed(
    rig: Rig, recorded: Recorder, monkeypatch: pytest.MonkeyPatch, read_first: bool
) -> None:
    """The copy ends in a hold. Control is removed from the settings and the entry set up again:
    nothing tells a hold on any more, so the series ends not known at the start — and no hold
    stands now, however the copy ended.

    The history is read beside the setup, whose last step takes the sensor "Heating held" out of
    the registry: either may come first, and both are brought about here. With the sensor gone
    first the recorder is not asked for it, and the series is empty: no hold either."""
    copy = await hold_in_a_copy(rig, recorded)
    assert rig.entry is not None
    assert copy.held[-1][1] == HELD
    rig.hass.config_entries.async_update_entry(
        rig.entry, options=without_control(dict(rig.entry.options))
    )
    gone = threading.Event()
    left: list[tuple[Any, ...]] = []
    remove = integration._remove_stale_entities
    read_copy = coordinator_module.history_from_stored

    def removed(*args: Any) -> None:
        if read_first:
            left.append(args)  # once the history is read, below
        else:
            remove(*args)
            gone.set()

    def read(*args: Any) -> Any:
        assert read_first or gone.wait(10)
        return read_copy(*args)

    monkeypatch.setattr(integration, "_remove_stale_entities", removed)
    monkeypatch.setattr(coordinator_module, "history_from_stored", read)
    await again(rig, copy=None)
    for args in left:
        remove(*args)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert len(left) == read_first
    assert rig.entry.runtime_data.control is None
    kept = plain(rig)
    if read_first:
        assert kept[-1][1] is None, kept
        assert kept[-1][0] <= now()
    else:
        assert kept == []
    assert history(rig).held_back(now()) is False
    assert history(rig).hold_at(now()) is None


async def test_a_history_without_holds_stays_without_them_when_control_is_removed(
    rig: Rig, recorded: Recorder
) -> None:
    """Negative: nothing kept, nothing invented — removing control writes no sample of its own
    into a series that holds none."""
    await hold_in_a_copy(rig, recorded)
    assert rig.entry is not None
    options = without_control(dict(rig.entry.options))
    rig.storage.pop(f"vtherm_smart_boiler.{rig.entry.entry_id}.history", None)
    rig.hass.config_entries.async_update_entry(rig.entry, options=options)
    await again(rig, copy=False)
    assert rig.entry.runtime_data.control is None
    assert HELD not in values(rig)
