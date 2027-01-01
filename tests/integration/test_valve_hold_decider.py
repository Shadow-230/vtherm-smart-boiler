"""W9 (``docs/en/development/plans/plan-w61-enough-flow.md``, R21, R32): when "Keep the last valves
open until the pump stops" asks for VT's one decider place.

VT has one place for a plugin it asks before its boiler's command, and another plugin may need it.
The tick alone takes it only where valves may be held: with a VT that lets them be held and no
bypass or low-loss header. What else can hold heating back — the limit of open valves, the least
pause, the outdoor cut-off — takes it as before, whatever the tick is. A changed option sets the
entry up anew, and the place is right again.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.boiler_decider import DeciderState

from .guard_support import try_mode
from .test_boiler_decider import (
    VtApi,
    asked,
    entry_decider,
    fresh_api,  # noqa: F401
    install_vt,
    other_decider,
)
from .test_control import Rig, rig  # noqa: F401
from .valve_hold_support import (
    BAD,
    SWITCH,
    bad_id,
    regulated,
    running,
    stored,
    vt,
    vt14,  # noqa: F401
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "vt14")

ALONE = {"outdoor_cutoff": False}  # the cut-off, on by default, would take the place by itself
OTHERS = {
    "limit": ALONE | {"valve_guard": True},
    "pause": ALONE | {"least_pause": True, "least_pause_min": 5},
    "cutoff": {"outdoor_cutoff": True},
}


async def house(rig: Rig, *, bypass: bool = False, **control: Any) -> VtApi:
    """A house with a valve VT regulates on a straight circuit, and a VT that asks a decider."""
    api: VtApi = install_vt(rig.hass)
    regulated(rig)
    await running(rig, boiler={"bypass": bypass}, **control)
    return api


def taken(rig: Rig, api: VtApi) -> bool:
    """Whether the plugin holds VT's place; the decider's own word must say the same."""
    decider = entry_decider(rig)
    holder = api.get_central_boiler_decider()
    assert holder in (None, decider)
    assert decider.state is (DeciderState.OFF if holder is None else DeciderState.US)
    return holder is decider


async def change(rig: Rig, section: str, **values: Any) -> None:
    """A stored option changed, as a save does it: the entry is set up anew."""
    assert rig.entry is not None
    found = copy.deepcopy(dict(rig.entry.options))
    found[section] = {**found[section], **values}
    before = rig.entry.runtime_data
    rig.hass.config_entries.async_update_entry(rig.entry, options=found)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert rig.entry.runtime_data is not before


async def test_the_tick_alone_takes_the_place_where_valves_may_be_held(rig: Rig) -> None:
    api = await house(rig, **ALONE, **{SWITCH: True})
    assert taken(rig, api)
    assert entry_decider(rig).decide_central_boiler(asked(True)) is None  # VT's thresholds decide


async def test_the_tick_alone_leaves_the_place_free_with_a_bypass(rig: Rig) -> None:
    """It does nothing there, so it keeps no other plugin out: one that comes gets the place."""
    api = await house(rig, bypass=True, **ALONE, **{SWITCH: True})
    assert not taken(rig, api)
    other = other_decider()
    api.register_central_boiler_decider(other)
    await rig.advance(60)
    assert api.get_central_boiler_decider() is other


@pytest.mark.parametrize("value", [False, *BAD], ids=bad_id)
async def test_a_tick_that_is_no_stored_yes_takes_no_place(rig: Rig, value: Any) -> None:
    """Negative (off, wrong type, NaN, empty)."""
    assert not taken(rig, await house(rig, **ALONE, **{SWITCH: value}))


@pytest.mark.parametrize("version", ["13.1.1", "12.1.1", "", "abc", None])
async def test_with_an_older_vt_the_tick_alone_takes_no_place(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, version: str | None
) -> None:
    """Negative: such a VT, or one not known, lets no valve be held."""
    vt(monkeypatch, version)
    assert not taken(rig, await house(rig, **ALONE, **{SWITCH: True}))


@pytest.mark.parametrize("bypass", [False, True])
@pytest.mark.parametrize("value", [None, True])
@pytest.mark.parametrize("what", sorted(OTHERS))
async def test_what_holds_heating_back_takes_the_place_as_before(
    rig: Rig, what: str, value: bool | None, bypass: bool
) -> None:
    given = OTHERS[what] | ({} if value is None else {SWITCH: value})
    assert taken(rig, await house(rig, bypass=bypass, **given))


async def test_a_bypass_ticked_later_frees_the_place_and_unticked_takes_it_again(rig: Rig) -> None:
    api = await house(rig, **ALONE, **{SWITCH: True})
    assert taken(rig, api)
    await change(rig, "boiler", bypass=True)
    assert not taken(rig, api)
    await change(rig, "boiler", bypass=False)
    assert taken(rig, api)


async def test_the_tick_set_and_taken_away_in_the_form_takes_and_frees_the_place(rig: Rig) -> None:
    api = await house(rig, **ALONE)
    assert not taken(rig, api)
    assert (await try_mode(rig, **{SWITCH: True})).saved
    assert stored(rig) == {SWITCH: True}
    assert taken(rig, api)
    assert (await try_mode(rig, **{SWITCH: False})).saved
    assert not taken(rig, api)


async def test_beside_a_bypass_the_place_follows_the_pause_not_the_tick(rig: Rig) -> None:
    api = await house(rig, bypass=True, **OTHERS["pause"], **{SWITCH: True})
    assert taken(rig, api)
    await change(rig, "control", least_pause=False)
    assert not taken(rig, api)
    await change(rig, "control", least_pause=True)
    assert taken(rig, api)
