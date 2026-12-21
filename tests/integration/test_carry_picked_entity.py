"""I23.5 corrections (``docs/en/development/plans/plan-i23-5-settings-save.md``, D5 (a), R2.1 and R2.3) on a
picked entity: a settings save that carries control through a setpoint entity the plugin was
given, with its heating switch where it has one.

Two corrections are tested here, both at what the boiler's device is sent — the fake setpoint
entity's and heating switch's writes — and at the journal:

- The final keep-alive writes the heating switch "on" as well as the setpoint, where the switch
  is declared expiring (it lapses by itself, like the setpoint). Where that write fails, the
  hand-back follows and the journal never says "kept at save". Without a heating switch nothing
  is written to any switch.
- The final keep-alive's setpoint is put on the entity's own step, inside the saved maximum:
  a save that only lowers the maximum to a value off the entity's grid still carries, with a
  value the entity takes.

The rig is the control tests' (fake entities that record their writes); the timeout hand-back is
the one a picked entity has, the device's own timeout stored as one minute.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import logging
from collections.abc import Callable
from typing import Any

import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.vtherm_smart_boiler import CARRY_KEY
from custom_components.vtherm_smart_boiler import control as control_module

from .carry_run_support import Failing, Gate, hold_before_the_unit, kinds, settle
from .test_control import (  # the rig fixture comes with them
    LOWEST,
    FakeNumber,
    FakeSwitch,
    Rig,
    issue,
    low_setpoint_off,  # noqa: F401
    rig,  # noqa: F401
    start,
    unit_of,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

CONTROL_LOGGER = "custom_components.vtherm_smart_boiler.control"
HAND_BACK_KINDS = {"handed_back", "hand_back_unconfirmed"}


@pytest.fixture(autouse=True)
def _no_wait_for_a_late_report(monkeypatch: pytest.MonkeyPatch) -> None:
    """A stop waits up to ``STOP_REPORT_WAIT_S`` for a device that reports late; under the
    frozen clock of these tests that wait would never end."""
    monkeypatch.setattr(control_module, "STOP_REPORT_WAIT_S", 0.0)


@pytest.fixture
def arm(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> Callable[[], Gate]:
    """Holds the next setup back where it reads the device files — called once the route runs,
    not before (the first setup would wait too). The gate is opened at the test's end whatever
    happened, so a failing test never leaves the setup held for the teardown to wait on."""

    def hold() -> Gate:
        held = hold_before_the_unit(monkeypatch)
        request.addfinalizer(held.open.set)
        return held

    return hold


def picked(number: FakeNumber, switch: FakeSwitch | None) -> dict[str, Any]:
    """Control through a picked setpoint entity declared expiring, handed back by the device's
    own timeout (stored as one minute); with a heating switch declared expiring, or without."""
    control: dict[str, Any] = {
        "write_path": "entity",
        "setpoint_entity": number.entity_id,
        "write_type": "expiring",
        "hand_back": "timeout",
        "hand_back_timeout_min": 1,
        "confirmed_entity": number.entity_id,
        "topology": "virtual",
    }
    if switch is not None:
        control |= {"ch_entity": switch.entity_id, "ch_write_type": "expiring"}
    return control


async def holding(
    rig: Rig, *, switch: bool = True, step: float = 0.5
) -> tuple[FakeNumber, FakeSwitch]:
    """The route started, control on, a minute of writes under control. The entity shows the
    range and step a device does; the heating switch is registered either way (it is picked only
    where ``switch``), so a write to it can always be told."""
    number = FakeNumber(rig.hass, attributes={"min": 10.0, "max": 90.0, "step": step})
    number.register()
    heating_switch = FakeSwitch(rig.hass)
    heating_switch.register()
    await start(rig, **picked(number, heating_switch if switch else None))
    await rig.switch(True)
    await rig.advance(60)
    assert unit_of(rig).holding
    assert number.writes
    return number, heating_switch


def saved_with(rig: Rig, **control: Any) -> dict[str, Any]:
    """The entry's options with the control section's values changed, as a save writes them."""
    assert rig.entry is not None
    options = copy.deepcopy(dict(rig.entry.options))
    options["control"] |= control
    return options


def curve_moved(rig: Rig) -> dict[str, Any]:
    """A save that changes the control section without touching the route: a steeper curve."""
    assert rig.entry is not None
    curve = dict(rig.entry.options["control"].get("curve", {}))
    curve["slope"] = round(float(curve.get("slope", 1.0)) + 0.1, 2)
    return saved_with(rig, curve=curve)


async def tick(rig: Rig, seconds: float, step: float = 5.0) -> None:
    """The clock moves while a setup is held back: timers fire, nothing waits for the held task."""
    elapsed = 0.0
    while elapsed < seconds:
        rig.freezer.tick(step)
        elapsed += step
        rig.live()
        async_fire_time_changed(rig.hass)
        await settle()


async def reach(rig: Rig, gate: Gate, limit_s: float = 60.0) -> None:
    """The reload runs, the clock moving a second at a time, until the new setup stands at the
    gate (a stop that waits on a timer does not hold the test for good)."""
    elapsed = 0.0
    while not gate.reached.is_set():
        assert elapsed < limit_s, "the setup never reached the gate"
        await tick(rig, 1.0, step=1.0)
        elapsed += 1.0


# --- the final keep-alive writes the heating switch -------------------------------------------


async def test_the_final_keep_alive_writes_the_expiring_heating_switch_on_with_the_setpoint(
    rig: Rig, arm: Callable[[], Gate], caplog: pytest.LogCaptureFixture
) -> None:
    """D5 (a), R2.1: a picked entity whose setpoint and heating switch are both declared
    expiring. The save carries: the old run's last writes are the setpoint once more and the
    switch "on" — the switch lapses by itself like the setpoint, so it too is renewed —, the
    old run logs that control was carried and the journal says "kept at save", nothing is
    handed back (no lowest water written), no hand-back is owed. The new run then holds the
    boiler as before."""
    caplog.set_level(logging.INFO, logger=CONTROL_LOGGER)
    number, switch = await holding(rig)
    last = number.writes[-1]
    gate = arm()
    written, switched = len(number.writes), len(switch.writes)
    rig.hass.config_entries.async_update_entry(rig.entry, options=curve_moved(rig))
    await reach(rig, gate)
    assert number.writes[written:] == [last]  # the setpoint once more, the lowest never
    assert switch.writes[switched:] == [True]  # the heating switch kept on with it
    assert "Control carried through the settings save" in caplog.text  # the old run's INFO line
    assert issue(rig, "hand_back_owed") is None

    gate.open.set()  # the journal is read once the new run stands
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    assert "kept_at_save" in kinds(rig)
    assert LOWEST not in number.writes[written:]  # nothing was ever handed back
    assert not HAND_BACK_KINDS & set(kinds(rig))
    assert False not in switch.writes[switched:]  # the heating switch never turned off
    assert unit_of(rig).holding
    assert issue(rig, "hand_back_owed") is None


async def test_a_heating_switch_write_that_fails_in_the_keep_alive_hands_the_boiler_back(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    arm: Callable[[], Gate],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """R2.3: the switch's "on" cannot be written in the final keep-alive — its service raises —
    so the save cannot say the boiler is held. The hand-back follows through the device's own
    timeout (the lowest water written), the journal never says "kept at save", no carry is left
    in memory, and nothing raises. Once the switch works again the new run takes the boiler on
    afresh (the owed hand-back first, today's rules after a restart)."""
    number, _switch = await holding(rig)
    failing = Failing(("input_boolean",))
    failing.install(monkeypatch)
    gate = arm()
    written = len(number.writes)
    failing.on = True
    rig.hass.config_entries.async_update_entry(rig.entry, options=curve_moved(rig))
    await reach(rig, gate)
    assert ("input_boolean", "turn_on") in failing.refused  # the keep-alive did try the switch
    assert LOWEST in number.writes[written:]  # the hand-back's lowest water
    assert rig.hass.data.get(CARRY_KEY, {}) == {}  # no carry for the new run

    failing.on = False
    gate.open.set()
    await rig.hass.async_block_till_done()
    await rig.advance(60)
    assert "kept_at_save" not in kinds(rig)
    assert HAND_BACK_KINDS & set(kinds(rig))
    assert rig.state("binary_sensor", "control").state == "on"
    assert unit_of(rig).holding
    assert "carried through the settings save is taken up" not in caplog.text


async def test_a_picked_entity_without_a_heating_switch_carries_with_no_switch_write(
    rig: Rig, arm: Callable[[], Gate], low_setpoint_off: None
) -> None:
    """The same route with no heating switch picked (off is a low setpoint): unchanged — the
    setpoint once more, nothing written to any switch, "kept at save" in the journal, nothing
    handed back."""
    number, switch = await holding(rig, switch=False)
    last = number.writes[-1]
    gate = arm()
    written = len(number.writes)
    calls = len(rig.services)
    rig.hass.config_entries.async_update_entry(rig.entry, options=curve_moved(rig))
    await reach(rig, gate)
    assert number.writes[written:] == [last]
    assert switch.writes == []  # no switch picked: none written, ever
    assert not [c for c in rig.services[calls:] if c[0] == "input_boolean"]

    gate.open.set()  # the journal is read once the new run stands
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    assert "kept_at_save" in kinds(rig)
    assert not HAND_BACK_KINDS & set(kinds(rig))
    assert LOWEST not in number.writes[written:]
    assert switch.writes == []
    assert unit_of(rig).holding


# --- the final keep-alive on the entity's step -------------------------------------------------


@pytest.mark.parametrize(
    ("step", "maximum", "written"),
    [
        (0.5, 35.3, 35.0),  # lowered, off the grid: snapped down, inside the maximum
        (0.5, 35.5, 35.5),  # lowered, on the grid: unchanged
        (0.5, 60.3, None),  # above the last setpoint, off the grid: nothing to clamp
        (1.0, 35.7, 35.0),  # a coarser step: the whole degree below
    ],
    ids=["off_grid_lowered", "on_grid_lowered", "off_grid_not_binding", "coarse_step"],
)
async def test_a_save_that_only_lowers_the_maximum_carries_with_a_value_on_the_entitys_step(
    rig: Rig,
    arm: Callable[[], Gate],
    step: float,
    maximum: float,
    written: float | None,
) -> None:
    """The saved maximum is off the setpoint entity's grid (or on it). The save changes nothing
    else of the route, so it carries: the final keep-alive writes the last setpoint inside the
    saved maximum and on the entity's step — never above the maximum, never a value the entity
    would not take, never below the lowest water — and nothing is handed back. A maximum on the
    grid is written as it is; one above the last setpoint leaves it as it was."""
    number, _switch = await holding(rig, step=step)
    last = number.writes[-1]
    expected = last if written is None else written
    assert last > maximum or written is None  # the case's premise: the maximum binds
    gate = arm()
    count = len(number.writes)
    rig.hass.config_entries.async_update_entry(rig.entry, options=saved_with(rig, hard_max=maximum))
    await reach(rig, gate)
    keep = number.writes[count:]
    assert keep == [expected]
    assert LOWEST <= keep[0] <= max(maximum, last)
    assert (keep[0] - 10.0) / step == pytest.approx(round((keep[0] - 10.0) / step))  # on the grid

    gate.open.set()  # the journal is read once the new run stands
    await rig.hass.async_block_till_done()
    await rig.advance(30)
    assert "kept_at_save" in kinds(rig)
    assert LOWEST not in number.writes[count:]
    assert not HAND_BACK_KINDS & set(kinds(rig))
    assert unit_of(rig).holding
