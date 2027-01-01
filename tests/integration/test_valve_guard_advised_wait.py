"""W61, the wait the form advises with relays
(``research/2026-12-31-plan-w61/fixes-8-opening-time.md``, "After the critique",
point 1): the opening time that counts plus 7 minutes, rounded up to whole minutes, between 10
and 15. ``guard_note_wait_short`` shows where the wait is under it, with that number; nothing is
refused.

Written from the decision, not from the code. Texts are English (Home Assistant's default here).
"""

# The control tests' ``rig`` fixture is imported by name.
# ruff: noqa: F811

from __future__ import annotations

import math
from typing import Any

import pytest

from .guard_support import OPENING, SWITCH, WAIT, asks_decider, running, try_mode, with_guard
from .harness import vt_central_settings
from .test_control import Rig, rig  # noqa: F401
from .test_valve_guard_settings import notes, relay, valves

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

MARKER = "brings many more starts"


def _id(value: object) -> str:
    return f"{type(value).__name__}-{str(value)[:10]}"


class Houses:
    """A relay room, the guard on; ``set`` stores another field or wait and VT's delay anew."""

    def __init__(self, rig: Rig, entry: Any) -> None:
        self.rig = rig
        self.entry = entry

    async def set(self, *, field: Any = None, delay: Any = None, wait: Any = None) -> None:
        keys = {key: value for key, value in ((OPENING, field), (WAIT, wait)) if value is not None}
        self.rig.hass.config_entries.async_update_entry(
            self.entry, options=with_guard(dict(self.entry.options), **keys)
        )
        await self.rig.hass.async_block_till_done(wait_background_tasks=True)
        self.rig.zones.stand_in.entry_infos = vt_central_settings(
            central_boiler_activation_delay_sec=delay
        )


async def advised_house(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, *, field: Any, delay: Any, wait: Any
) -> Houses:
    asks_decider(monkeypatch, True)
    relay(rig, cycle_min=30)
    entry = await running(rig, **{SWITCH: True, OPENING: field, WAIT: wait})
    house = Houses(rig, entry)
    await house.set(delay=delay)
    return house


# (the field in minutes, VT's delay in seconds, the advised wait)
ROWS = [
    (3, None, 10),
    (3, 0, 10),
    (3, 60, 10),  # VT's short delay changes nothing
    (0, 0, 10),
    (0, 120, 10),
    (1, None, 10),
    (4, None, 11),
    (5, None, 12),
    (8, None, 15),
    (10, None, 15),
    (3, 240, 11),  # VT's longer delay counts
    (3, 210, 11),  # half a minute: 3.5 + 7 = 10.5 up to 11
    (3, 270, 12),  # 4.5 + 7 = 11.5 up to 12
    (3, 300, 12),
    (3, 600, 12),  # VT's delay counts 5 minutes at most
    (0, 600, 12),
    (8, 600, 15),  # the field above 5 minutes counts whole
    (5, 120, 12),
]


@pytest.mark.parametrize(("field", "delay", "advised"), ROWS)
async def test_the_note_shows_under_the_advised_wait_and_not_at_it(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    field: int,
    delay: Any,
    advised: int,
) -> None:
    """At the number: nothing said. One minute under: the note, with the number in it."""
    house = await advised_house(rig, monkeypatch, field=field, delay=delay, wait=advised)
    assert MARKER not in await notes(rig), "at the advised wait"
    await house.set(field=field, delay=delay, wait=advised - 1)
    text = await notes(rig)
    assert MARKER in text, "just under the advised wait"
    assert f"under {advised} minutes" in text


@pytest.mark.parametrize(("field", "delay", "advised"), ROWS)
async def test_a_wait_above_the_advised_one_is_quiet(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    field: int,
    delay: Any,
    advised: int,
) -> None:
    await advised_house(rig, monkeypatch, field=field, delay=delay, wait=15)
    assert MARKER not in await notes(rig)


@pytest.mark.parametrize("wait", [1, 2, 5, 9])
async def test_a_short_wait_is_named_for_any_opening_time_and_never_refused(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, wait: int
) -> None:
    await advised_house(rig, monkeypatch, field=3, delay=None, wait=wait)
    assert MARKER in await notes(rig)
    tried = await try_mode(rig, **{SWITCH: True})
    assert tried.saved, wait


async def test_a_longer_field_raises_the_advised_wait_the_note_names(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A wait of 10 is enough for 3 minutes, and not for 5 (12) nor for 8 (15): the same wait,
    three opening times, three answers."""
    seen = {}
    house = await advised_house(rig, monkeypatch, field=3, delay=None, wait=10)
    for field in (3, 5, 8):
        await house.set(field=field, delay=None, wait=10)
        seen[field] = await notes(rig)
    assert MARKER not in seen[3]
    assert "under 12 minutes" in seen[5]
    assert "under 15 minutes" in seen[8]


async def test_vts_longer_delay_raises_the_advised_wait_the_note_names(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    await advised_house(rig, monkeypatch, field=3, delay=None, wait=10)
    assert MARKER not in await notes(rig)
    rig.zones.stand_in.entry_infos = vt_central_settings(central_boiler_activation_delay_sec=300)
    assert "under 12 minutes" in await notes(rig)
    rig.zones.stand_in.entry_infos = vt_central_settings(central_boiler_activation_delay_sec=60)
    assert MARKER not in await notes(rig)  # back: VT's short delay changes nothing


async def test_a_wait_at_the_fields_end_is_quiet_even_where_the_time_is_longest(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """15 is the top of the wait's range: a field of 10 minutes advises 15, and 15 satisfies it."""
    house = await advised_house(rig, monkeypatch, field=10, delay=600, wait=15)
    assert MARKER not in await notes(rig)
    await house.set(field=10, delay=600, wait=14)
    assert "under 15 minutes" in await notes(rig)


async def test_with_valves_alone_no_advice_whatever_the_time_or_the_wait(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No relay: the opening time is not asked and 2 minutes are enough."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: True, OPENING: 8, WAIT: 1})
    rig.zones.stand_in.entry_infos = vt_central_settings(central_boiler_activation_delay_sec=600)
    assert MARKER not in await notes(rig)


@pytest.mark.parametrize(
    "delay", ["soon", "", True, [], math.nan, math.inf, -math.inf, -60, 10**400], ids=_id
)
async def test_a_wrong_vt_delay_leaves_the_advice_to_the_field(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, delay: Any
) -> None:
    """VT's delay that cannot be read is not known: the field's 3 minutes advise 10; the form
    opens, and says nothing at 10 and the note at 9."""
    house = await advised_house(rig, monkeypatch, field=3, delay=delay, wait=10)
    assert MARKER not in await notes(rig)
    await house.set(field=3, delay=delay, wait=9)
    text = await notes(rig)
    assert "under 10 minutes" in text
    assert "{" not in text
    assert "}" not in text
