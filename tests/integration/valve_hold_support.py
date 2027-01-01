"""W9 (``docs/en/development/plans/plan-w61-enough-flow.md``, "The settings", R32 to R41): what the
tests of "Keep the last valves open until the pump stops" share — the setting, its notes, and what
the assistants' tools and the diagnostics tell of it.

Everything of the plugin's is real, the writer of valves too; VT is played: its version is the
test's (``vt``, as the pinned VT is 13), and ``vt_asks`` is its question before it writes a valve,
put to the plugin's own feature manager.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from vtherm_api import ValveCommandCause, ValveWriteDecision, ValveWriteRequest

from custom_components.vtherm_smart_boiler import vtherm_link
from custom_components.vtherm_smart_boiler.vtherm_link import HANDED_OVER_KEY

from .guard_support import abort_open, asks_decider, fields_of, guard_text, open_mode
from .harness import FakeZones
from .test_control import Rig, add_current_entry, options, set_up

TEXTS = Path(__file__).parents[2] / "custom_components/vtherm_smart_boiler/translations"

SWITCH = "hold_last_valves"
NO_ROOMS_YET = "hold_last_valves_no_rooms_yet"
NO_FLAME, SELDOM, LEFT_OUT = "hold_note_no_flame", "hold_note_seldom", "hold_note_left_out"
BYPASS, NO_ROOM = "hold_note_bypass", "hold_note_no_room"  # a stored yes that does nothing now
NOTES = (NO_FLAME, SELDOM, LEFT_OUT, BYPASS, NO_ROOM)
REGULATED = "over_climate_valve"  # a head whose valve VT regulates in percent
VALVE = "number.fake_living_valve_0"
ROOM = "climate.fake_living"
ASKS = {"hvac_action": "heating", "valve_open_percent": 60, "on_percent": 0.6}
# What is no yes: wrong type, a number for a flag, NaN, a list, nothing.
BAD: list[Any] = ["yes", "true", "on", "", 1, 1.0, 0, 2, float("nan"), None, [True], {"on": True}]


def bad_id(value: Any) -> str:
    return f"{type(value).__name__}-{str(value)[:10]}".replace(" ", "_")


def vt(monkeypatch: pytest.MonkeyPatch, version: str | None) -> None:
    """The running VT's version as its manifest tells it; ``None``: not loaded, or not known."""
    monkeypatch.setattr(vtherm_link, "vt_version", lambda _hass: version)
    asks_decider(monkeypatch, True)


@pytest.fixture
def vt14(monkeypatch: pytest.MonkeyPatch) -> None:
    vt(monkeypatch, "14.0.0")


def texts(language: str) -> dict[str, Any]:
    found: dict[str, Any] = json.loads((TEXTS / f"{language}.json").read_text(encoding="utf-8"))
    return found


def note(key: str, language: str = "en", **words: str) -> str:
    """A note as the form shows it, with its words in."""
    text: str = texts(language)["selector"]["mode_note"]["options"][key]
    for name, value in words.items():
        text = text.replace("{" + name + "}", value)
    return text


def regulated(rig: Rig, room: str = "living", opening: Any = 60) -> str:
    """A room whose valve VT regulates in percent; its valve's entity."""
    return rig.zones.give_valves(room, opening, kind=REGULATED)[0]


def house(
    rig: Rig,
    level: str | None = "advanced",
    *,
    circuits: list[dict[str, Any]] | None = None,
    boiler: dict[str, Any] | None = None,
    without: tuple[str, ...] = (),
    base: dict[str, Any] | None = None,
    **control: Any,
) -> dict[str, Any]:
    """The options of the rig's house at ``level``: a gateway with a flame signal, one straight
    circuit — ``without``: signals left out; ``control``: keys of the control section."""
    found = dict(options(rig.zones) if base is None else base)
    if level is not None:
        found["level"] = level
    if circuits is not None:
        found["circuits"] = circuits
    found["boiler"] = {**found["boiler"], **(boiler or {})}
    found["signals"] = {k: v for k, v in found["signals"].items() if k not in without}
    found["control"] = {**found["control"], **control}
    return found


async def running(rig: Rig, level: str | None = "advanced", **given: Any) -> MockConfigEntry:
    """``house`` set up."""
    entry = add_current_entry(rig, house(rig, level, **given))
    await set_up(rig, entry)
    return entry


def nothing_told(hass: HomeAssistant, zones: FakeZones) -> None:
    """VT has handed no thermostat over in this run: as in a first setup, or while it starts."""
    zones.withdraw()
    hass.data.pop(HANDED_OVER_KEY, None)


def stored(rig: Rig) -> dict[str, Any]:
    """The option as the entry holds it; empty where it was never written."""
    assert rig.entry is not None
    control = rig.entry.options["control"]
    return {SWITCH: control[SWITCH]} if SWITCH in control else {}


async def shown(rig: Rig) -> tuple[bool, str]:
    """Whether "Control mode" shows the tick, and the notes under the form's description."""
    form = await open_mode(rig)
    found = SWITCH in fields_of(form), guard_text(form)
    abort_open(rig)
    return found


def notes_in(text: str, language: str = "en") -> set[str]:
    """Which of the option's notes stand in ``text``, by what each says before its words."""
    return {key for key in NOTES if note(key, language).split("{")[0] in text}


async def notes(rig: Rig) -> set[str]:
    """Which of the option's notes the form names now."""
    return notes_in((await shown(rig))[1])


# --- VT's question at a valve, and a hold -----------------------------------------------------


async def vt_asks(rig: Rig, value: int, room: str = "living") -> ValveWriteDecision | None:
    """VT is about to write ``value`` percent to the room's valve, for its regulation."""
    valve = rig.zones.thermostats[room].settings["opening_degree_entity_ids"][0]
    request = ValveWriteRequest(
        climate_entity_id=f"climate.fake_{room}_head",
        opening_degree_entity_id=valve,
        closing_degree_entity_id=None,
        percent_open=value,
        opening_degree=value,
        requested_opening_degree=value,
        max_opening_degree=100.0,
        hvac_mode="heat",
        cause=ValveCommandCause.REGULATION,
    )
    decision: ValveWriteDecision | None = await rig.zones.managers[room].async_before_valve_write(
        request
    )
    return decision


async def heats(rig: Rig, **given: Any) -> None:
    """The house set up and heating for its one room, the flame on, its valve opened by VT."""
    regulated(rig)
    rig.zones.set("living", **ASKS)
    rig.flame = True
    given.setdefault("outdoor_cutoff", False)
    await running(rig, **given)
    await rig.switch(True)
    await rig.advance(120)
    assert ("ch", True) in rig.gateway.calls
    assert await vt_asks(rig, 60) is None  # an opening is VT's own


async def held(rig: Rig, **given: Any) -> None:
    """``heats``, and then the last valve held open: VT wanted it closed, the plugin keeps it."""
    await heats(rig, **{SWITCH: True} | given)
    decision = await vt_asks(rig, 0)
    assert decision is not None
    assert decision.handled is True
    assert decision.opening_degree == 0
    await rig.advance(10)


def valve_writes(rig: Rig) -> list[tuple[str, str, dict[str, Any]]]:
    """Every writing of the plugin's to a room's valve."""
    assert rig.spy is not None
    return [call for call in rig.spy.plugin_calls() if call[0] in ("number", "input_number")]
