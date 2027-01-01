"""W4, after the critique's second look (``research/2026-12-31-plan-w61/fixes-7-pause.md``, points
1, 3 and 4; the plan's "What Smart Boiler gives out"): what control's own series, ``History.held``,
holds after the control runs — ``coordinator._hold_of`` and ``ControlStatus.without_pause`` at their
source, beside the pure series the history's tests make by hand — and what the boiler is told
when a write of "off" fails at the step that stops heating.

Written from those texts, not from the code. The house is that of ``test_least_pause.py``: one room
on a valve, VT's helper the test sets, both write paths.

Waiting for the coder's branch (second look): the reason "Heating held" shows at the step that the
limit ended (point 1), the kind of the limit's hold under a pause (point 3) and the cut-off not
named while a tank asks in a pause (point 4).
"""

# The control tests' ``rig`` and ``relay`` fixtures are imported by name: each test's parameter of
# that name is the fixture pytest injects.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.vtherm_smart_boiler.core.history import HoldKind
from custom_components.vtherm_smart_boiler.core.series import Series

from .test_control import (
    FLOOR_ASKS,
    FakeRelay,
    Rig,
    _RelayEntity,
    relay,  # noqa: F401
    rig,  # noqa: F401
)
from .test_least_pause import PAUSE, PAUSE_S, call_again, first_heat, heated_house, now, stop
from .test_valve_guard_history import history
from .valve_guard_house import (
    MINUTE,
    PATHS,
    TOO_CLOSED,
    House,
    asking,
    open_house,
    quiet,
    valve_room,
    with_tank,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

both_paths = pytest.mark.parametrize("path", PATHS)
IDLE, HELD, NONE = HoldKind.IDLE, HoldKind.HELD, HoldKind.NONE


def kinds_since(rig: Rig, since: float) -> list[Any]:
    """The kinds ``History.held`` kept from ``since`` on, each change once, as ``HoldKind``s."""
    found: list[Any] = []
    for sample in history(rig).held:
        if sample.t >= since and sample.value is not None:
            kind = HoldKind(sample.value)
            if not found or found[-1] != kind:
                found.append(kind)
    return found


async def burning(
    rig: Rig, path: str, relay: FakeRelay | None, *, minutes: int = 5, **settings: Any
) -> House:
    """One room on a valve that asks, VT's helper on, the limit on, the pause on, a burn running."""
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(
        rig, path, relay, least_pause=True, least_pause_min=minutes, **settings
    )
    await house.run(3 * MINUTE)
    assert house.heats()
    return house


async def until_stopped(house: House, limit: float = 10 * MINUTE) -> float:
    """Step by step to the step at which control stops heating; what the sensor and the series
    said at that very step is read by the caller. The moment of that step."""
    elapsed = 0.0
    while house.control_state().attributes["heating_on"] is not False:
        assert elapsed < limit, "heating never stopped"
        await house.run(10)
        elapsed += 10
    return now(house.rig)


async def cutoff_stops_heating(house: House, rig: Rig) -> float:
    """A warm spell: the outdoor reading jumps to 25 °C; the curve's mean follows within hours
    (the cut-off judges the lower of the two), and the cut-off then stops the burn. The moment
    of the step at which heating stopped, found to the minute."""
    rig.outdoor = 25.0
    rig.live()
    for _ in range(400):
        await rig.advance(60, step=60)
        if house.control_state().attributes["heating_on"] is False:
            return now(rig)
    raise AssertionError("the cut-off never stopped heating")


# --- B: the series control writes while it runs ---------------------------------------------


@both_paths
async def test_vts_off_ends_the_burn_then_a_pause_nobody_wants_then_a_room_calls(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """VT's "off" ends the burn: the series says idle while nobody calls, the pause from the step a
    room calls (the same series as without the limit's words), none once it is over — never a hold
    that ended the burn, and the return is told from the call."""
    house = await heated_house(rig, path, relay)
    stopped = await stop(house, rig)
    await house.run(60)
    called = now(rig)
    call_again(rig)
    await house.run(PAUSE_S + 90)
    assert kinds_since(rig, stopped - 1) == [IDLE, HoldKind.PAUSE, NONE]
    found = history(rig)
    assert not found.ended_by_hold(stopped - 150, stopped)
    returned = found.wanted_held_again(stopped - 5, stopped + PAUSE_S)
    assert returned is not None
    assert called - 10 <= returned <= called + 20
    assert found.hold_at(called + 60) is HoldKind.PAUSE
    assert found.held_wanted_s(stopped, stopped + PAUSE_S + 60) == 0.0  # no minutes of heat lost


@both_paths
async def test_a_pause_nobody_wanted_heat_in_is_idle_to_its_end(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    house = await heated_house(rig, path, relay)
    stopped = await stop(house, rig)
    await house.run(PAUSE_S + 60)
    assert kinds_since(rig, stopped - 1) == [IDLE, NONE]
    assert not history(rig).ended_by_hold(stopped - 150, stopped)
    assert history(rig).wanted_held_again(stopped - 5, stopped + PAUSE_S + 60) is None


@both_paths
async def test_the_limit_ends_the_burn_and_the_pause_follows_in_the_same_step(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Point 1, 3: the only calling valve is too closed for the wait: heating stops, the pause
    begins at that step. "Heating held" says the limit's reason at that step and the pause's from
    the next; the series keeps the limit's hold as "held" all along — the pause under it is not a
    kind of its own while the limit holds with heat wanted — so the burn counts as ended by the
    hold. Nothing heats until the limit lets go and the pause is over."""
    house = await burning(rig, path, relay)
    burn_began = now(rig) - 3 * MINUTE
    rig.zones.set_valve("living", 10)
    stopped = await until_stopped(house)
    assert house.told("reason") == TOO_CLOSED  # the step that ended the burn
    await house.run(10)
    assert house.told("reason") == PAUSE
    await house.run(PAUSE_S - 60)
    assert house.told("reason") == PAUSE
    await house.run(120)
    assert house.told("reason") == TOO_CLOSED  # the pause is over, the limit holds on
    assert not house.heats()
    assert kinds_since(rig, stopped - 1) == [HELD]
    assert history(rig).ended_by_hold(burn_began, stopped)


@both_paths
async def test_the_limit_gone_before_the_pause_ends_leaves_the_pause_from_there(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Point 3: with the limit gone before the pause ends, the kind is the pause from there: the
    limit's hold while it holds, the pause until its end, then none."""
    house = await burning(rig, path, relay, minutes=10)
    rig.zones.set_valve("living", 10)
    stopped = await until_stopped(house)
    await house.run(60)
    rig.zones.set_valve("living", 80)
    opened = now(rig)
    await house.run(10 * MINUTE + 120)
    assert kinds_since(rig, stopped - 1) == [HELD, HoldKind.PAUSE, NONE]
    found = history(rig)
    changes = [s for s in found.held if s.t > stopped - 1]
    first_pause = next(s.t for s in changes if s.value == HoldKind.PAUSE)
    assert opened - 5 <= first_pause <= opened + 40
    ended = next(s.t for s in changes if s.value == NONE)
    assert stopped + 600 - 20 <= ended <= stopped + 600 + 20
    assert found.ended_by_hold(stopped - 200, stopped)


@both_paths
async def test_the_limit_under_the_pause_on_a_burn_vt_ended_is_the_same_as_without_the_pause(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Point 3's check: VT's "off" ends the burn, a room calls 20 s later while the valves are too
    closed for a new burn: the limit holds a step later, under the pause. The series is what it
    is without the pause (idle, then the limit's hold); a burn VT's "off" ended does not turn into
    "ended by a hold" only because of the pause — the answer is the one of the series without it."""
    house = await burning(rig, path, relay)
    burn_began = now(rig) - 3 * MINUTE
    quiet(rig, "living")
    rig.zones.set_helper("off")
    stopped = await until_stopped(house)
    await house.run(20)
    rig.zones.set_valve("living", 10)
    asking(rig, "living")
    rig.zones.set_helper("on")
    await house.run(4 * MINUTE)
    assert kinds_since(rig, stopped - 1) == [IDLE, HELD]
    assert HoldKind.PAUSE not in kinds_since(rig, stopped - 1)
    # The answer is that of the series without the pause (idle, then the limit's hold): the same
    # as a history made of those two samples alone says.
    found = history(rig)
    plain = type(found)(held=Series([(s.t, s.value) for s in found.held]))
    assert found.ended_by_hold(burn_began, stopped) is plain.ended_by_hold(burn_began, stopped)


@both_paths
async def test_the_cutoff_and_the_limit_under_a_pause_keep_their_own_rules(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Both under the outdoor cut-off: the series is "held" while the cut-off holds, as without
    the pause, whatever else; once it lifts and the limit still holds, still the limit's hold; the
    pause is a kind only where neither holds — and never while the cut-off does."""
    house = await burning(rig, path, relay, minutes=10, cutoff=True)
    stopped = await cutoff_stops_heating(house, rig)
    await house.run(60)
    rig.zones.set_valve("living", 10)  # the valves are too closed for a new start as well
    await house.run(120)
    assert rig.state("binary_sensor", "outdoor_cutoff").state == "on"
    assert kinds_since(rig, stopped - 1) == [HELD]
    rig.outdoor = 5.0
    rig.live()
    await house.run(120)
    assert rig.state("binary_sensor", "outdoor_cutoff").state == "off"
    assert kinds_since(rig, stopped - 1) == [HELD]  # the limit holds on
    rig.zones.set_valve("living", 80)
    await house.run(stopped + 10 * MINUTE + 60 - now(rig))
    sequence = kinds_since(rig, stopped - 1)
    assert sequence[0] is HELD
    assert sequence[-1] is NONE
    assert HoldKind.PAUSE in sequence
    assert HELD not in sequence[sequence.index(HoldKind.PAUSE) :]
    found = history(rig)
    for sample in found.held:
        if sample.value == HoldKind.PAUSE:
            assert found.outdoor_cutoff.value_at(sample.t) is not True


@both_paths
async def test_the_cutoff_ending_the_burn_is_the_cutoffs_hold_in_the_pause(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """A warm spell ends the burn: the cut-off's hold stands in the series as its own rules say,
    the pause under it is no kind of its own while it holds; once it lifts the pause is told to its
    end."""
    house = await burning(rig, path, relay, minutes=10, guard=None, cutoff=True)
    stopped = await cutoff_stops_heating(house, rig)
    await house.run(2 * MINUTE)
    assert kinds_since(rig, stopped - 1) == [HELD]
    assert history(rig).outdoor_cutoff.value_at(now(rig)) is True
    rig.outdoor = 5.0
    rig.live()
    await house.run(10 * MINUTE + 60)
    sequence = kinds_since(rig, stopped - 1)
    assert sequence[0] is HELD
    assert sequence[-1] is NONE
    assert sequence.count(HoldKind.PAUSE) <= 1


# --- point 4: the cut-off is not named while a tank asks inside a pause ----------------------


@pytest.mark.parametrize("own_way", [False, True])
async def test_a_tank_asking_in_a_pause_is_not_held_by_the_cutoff(rig: Rig, own_way: bool) -> None:
    """Point 4: in a pause, while a circuit run by other automation asks, heating is off by the
    pause, not by the cut-off: the sensor "Outdoor cut-off" is off and the series says the pause.
    With no circuit asking the cut-off holds as before, in the pause too — and again once the tank
    stops."""
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    valve_room(rig, "living", 60)
    rig.zones.set_helper("on")
    house = await open_house(
        rig,
        guard=None,
        cutoff=True,
        least_pause=True,
        least_pause_min=10,
        circuits=with_tank(own_way=own_way),
    )
    await house.run(3 * MINUTE)
    assert house.heats()
    stopped = await cutoff_stops_heating(house, rig)
    await house.run(60)
    assert rig.state("binary_sensor", "outdoor_cutoff").state == "on"  # no tank asks: as now
    assert kinds_since(rig, stopped - 1)[-1] is HELD
    rig.hass.states.async_set(FLOOR_ASKS, "on")
    await house.run(60)
    assert not house.heats()  # the pause is above a passing circuit
    assert PAUSE in house.reasons()
    assert "outdoor_cutoff" not in house.reasons()
    assert rig.state("binary_sensor", "outdoor_cutoff").state == "off"
    assert kinds_since(rig, stopped - 1)[-1] is HoldKind.PAUSE
    rig.hass.states.async_set(FLOOR_ASKS, "off")
    await house.run(60)
    assert rig.state("binary_sensor", "outdoor_cutoff").state == "on"
    assert kinds_since(rig, stopped - 1)[-1] is HELD


# --- D: a write of "off" that fails at the step that stops heating ---------------------------
#
# The plan and the contract say nothing of a write that fails as the pause begins. What is
# asserted is the safe outcome only: nothing starts heat in the pause, heat is asked for again
# by its end at the latest, nothing hangs, no step fails.


async def ran_out(house: House, rig: Rig, stopped: float) -> None:
    """The pause runs out: no "on" before it does, and heat is asked for by its end."""
    await house.run(stopped + PAUSE_S - 30 - now(rig))
    assert house.control_state().attributes["heating_on"] is False
    assert PAUSE in house.reasons()
    began = await first_heat(house, rig, 3 * MINUTE)
    assert began is not None
    assert PAUSE_S <= began - stopped <= PAUSE_S + 60
    assert "control_error" not in house.control_state().attributes["blockers"]


@pytest.mark.parametrize("mode", ["deaf", "raises"])
async def test_a_write_of_off_that_fails_leaves_the_pause_as_long_as_set_and_starts_no_heat(
    rig: Rig, mode: str
) -> None:
    """The gateway's "off" is not taken, or its call raises: the pause still counts from the step
    that decided it, no "on" is written in it, and heat is asked for at its end."""
    house = await heated_house(rig, "water", None)
    quiet(rig, "living")
    rig.zones.set_helper("off")
    if mode == "deaf":
        rig.gateway.deaf = True
    else:
        rig.gateway.fail_after = True
    house.allow_error = True  # a failing call may leave a step an error of its own
    stopped = await until_stopped(house)
    call_again(rig)
    await house.run(60)
    rig.gateway.deaf = rig.gateway.fail_after = False
    sent = house.mark()
    house.allow_error = False
    await house.run(PAUSE_S - 120)
    assert not any(call == ("ch", True) for call in house.record()[sent:])
    assert not any(call == ("ch", True) for call in rig.gateway.lost)
    await ran_out(house, rig, stopped)


async def test_a_relay_that_did_not_take_off_leaves_the_pause_as_long_as_set(
    rig: Rig, relay: FakeRelay, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The relay's "off" call fails once at the step that stops heating: the pause counts from that
    step, the call goes again, and no "on" is sent before the pause is over."""
    house = await heated_house(rig, "relay", relay)
    original = _RelayEntity.async_turn_off
    failing = {"off": True}

    async def turn_off(self: Any, **kwargs: Any) -> None:
        if failing["off"]:
            failing["off"] = False
            raise HomeAssistantError("the relay did not answer")
        await original(self, **kwargs)

    monkeypatch.setattr(_RelayEntity, "async_turn_off", turn_off)
    quiet(rig, "living")
    rig.zones.set_helper("off")
    house.allow_error = True
    stopped = await until_stopped(house)
    call_again(rig)
    await house.run(60)
    house.allow_error = False
    sent = house.mark()
    await house.run(PAUSE_S - 120)
    assert True not in house.record()[sent:]
    await ran_out(house, rig, stopped)
