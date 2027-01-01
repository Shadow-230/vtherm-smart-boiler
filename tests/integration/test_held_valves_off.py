"""W9 (``docs/en/development/plans/plan-w61-enough-flow.md``; contract
``research/2026-12-31-plan-w61/contract-w9-2.md``, section 5, "What must not change"): with "Keep
the last valves open until the pump stops" off, or a Versatile Thermostat older than 14, everything
is as without the feature.

Written from the plan and the contract, not from the code. The same hours of a house are played
twice in each test, once with the option never stored and once as the test says: the boiler gets the
same commands at the same steps, the sensors say the same, the plugin has the same entities and the
valves are read no more often. Each test takes two to three seconds: two runs of half an hour, as
what must be the same is the whole run, not one step of it.
"""

# The fixtures are imported by name: each test's parameter of that name is the fixture pytest
# injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.vtherm_link import VThermLink

from .held_valves_support import (
    ONLY,
    head_room,
    holding_house,
    stand_in,  # noqa: F401
    vt_holds,
    writer,
)
from .test_control import (  # the fixtures come with them
    OUTDOOR,
    START,
    FakeRelay,
    Rig,
    relay,  # noqa: F401
    rig,  # noqa: F401
)
from .valve_guard_house import (
    MINUTE,
    PATHS,
    Seen,
    asking,
    lose,
    quiet,
    relay_room,
    relay_says,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "stand_in")

both_paths = pytest.mark.parametrize("path", PATHS)
with_and_without_the_limit = pytest.mark.parametrize("guard", [None, True], ids=["plain", "limit"])


@dataclass
class Played:
    writes: list[Any]  # what the boiler was told, in order
    told: list[Seen]  # what each step left
    entities: set[str]
    reads: int  # how often the rooms' valves were read
    diagnostics: set[str]  # the names of control's diagnostics
    on: bool  # what the writer was told of the option


def turns(rig: Rig, actuator: str) -> list[Callable[[], None]]:
    """A day's turns in short: the rooms call and stop, hot water runs, a valve is lost, a relay
    clicks, VT's "Stopped" and back, a colder day."""

    def bath_stops() -> None:
        quiet(rig, "bath")
        rig.zones.set_helper("off")

    def living_calls() -> None:
        asking(rig, "living")
        rig.zones.set_helper("on")

    def stopped() -> None:
        reason = {"hvac_off_reason": "hvac_off_central_mode"}
        rig.zones.set("living", "off", hvac_action="off", specific_states=reason)
        rig.zones.set_helper("off")

    return [
        living_calls,
        lambda: asking(rig, "bath"),
        lambda: quiet(rig, "living"),
        lambda: setattr(rig, "dhw", True),
        lambda: setattr(rig, "dhw", False),
        lambda: relay_says(rig, actuator, "on"),
        lambda: lose(rig, "living"),
        bath_stops,
        lambda: lose(rig, "living", "60"),
        living_calls,
        stopped,
        living_calls,
        lambda: setattr(rig, "outdoor", -5.0),
    ]


async def play(
    rig: Rig, path: str, relay: FakeRelay, monkeypatch: pytest.MonkeyPatch, **settings: Any
) -> Played:
    """The whole run on a fresh entry, removed at its end."""
    rig.freezer.move_to(START)
    rig.flame, rig.dhw, rig.outdoor = False, False, OUTDOOR
    rig.zones.set_helper("off")
    head_room(rig, "living", asks=False)
    actuator = relay_room(rig, "bath", "off", asks=False)
    rig.live()
    rig.gateway.calls.clear()
    relay.calls.clear()
    reads = 0
    openings = VThermLink.openings

    def counted(self: VThermLink, *args: Any, **kwargs: Any) -> Any:
        nonlocal reads
        reads += 1
        return openings(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(VThermLink, "openings", counted)
        house = await holding_house(rig, path, relay, **settings)
        told = []
        for turn in turns(rig, actuator):
            turn()
            rig.flame = house.heats()
            told += await house.run(2 * MINUTE, step=30)
    entry = rig.entry
    assert entry is not None
    entities = {
        found.unique_id.removeprefix(entry.entry_id)
        for found in er.async_entries_for_config_entry(er.async_get(rig.hass), entry.entry_id)
    }
    seen = [one for one in writer(rig).seen if one is not None]
    diagnostics = await async_get_config_entry_diagnostics(rig.hass, entry)
    played = Played(
        house.record(),
        told,
        entities,
        reads,
        set(diagnostics) | set(diagnostics.get("control") or {}),
        any(one.house.on for one in seen),
    )
    await rig.switch(False)
    await rig.hass.config_entries.async_remove(entry.entry_id)
    await rig.hass.async_block_till_done()
    return played


@both_paths
@with_and_without_the_limit
@pytest.mark.parametrize(
    ("stored", "new_enough"),
    [(False, True), (True, False), ("true", True)],
    ids=["off", "vt_13", "a_word"],
)
async def test_off_the_house_is_as_ever(
    rig: Rig,
    relay: FakeRelay,
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    guard: bool | None,
    stored: Any,
    new_enough: bool,
) -> None:
    """The option off, on with a VT too old for it, or junk in the settings: over the same turns the
    boiler, the sensors, the entities and the readings are those of a house without the option."""
    vt_holds(monkeypatch, new_enough)
    plain = await play(rig, path, relay, monkeypatch, guard=guard, hold_last_valves=...)
    off = await play(rig, path, relay, monkeypatch, guard=guard, hold_last_valves=stored)
    heating = [step.heats for step in plain.told]
    assert any(heating)
    assert not all(heating)
    assert off.writes == plain.writes
    assert off.told == plain.told
    assert off.entities == plain.entities
    assert off.diagnostics == plain.diagnostics
    assert not any("valve_held" in key or "valve_not_closed" in key for key in off.entities)
    assert off.reads == plain.reads
    assert (off.reads == 0) is (guard is None)
    assert off.on is plain.on is False


@both_paths
@with_and_without_the_limit
async def test_on_with_nothing_held_the_boiler_gets_the_same(
    rig: Rig, relay: FakeRelay, monkeypatch: pytest.MonkeyPatch, path: str, guard: bool | None
) -> None:
    """The option on and no valve held all day: step by step the boiler and the sensors are those
    of a house without it; only "Heating held" may be there where it was not, and off."""
    vt_holds(monkeypatch, True)
    plain = await play(rig, path, relay, monkeypatch, guard=guard, hold_last_valves=...)
    on = await play(rig, path, relay, monkeypatch, guard=guard, hold_last_valves=True)
    assert on.on is True
    assert on.writes == plain.writes
    assert not any(ONLY in step.reasons for step in on.told)
    if guard is None:
        assert {step.held for step in on.told} == {"off"}
        assert [replace(step, held=None) for step in on.told] == plain.told
    else:
        assert on.told == plain.told
