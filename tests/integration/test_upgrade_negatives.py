"""I19.10, the testing session's list §3, item 10: what an update, or a step back, can leave.

- A control store from a newer version — a version this one cannot read, or a newer minor version
  with fields this one does not know: the entry loads cautiously, nothing crashes.
- The options' migrations from minor version 1 with every section malformed — of another type,
  with keys missing, with keys this version does not know: each step migrates them without
  raising; the entry then loads, or stops with its reason in the user's words (PB-06), and a
  boiler the last run held is not forgotten.
- A boiler held at the update from the version before: its last command given again, or the
  hand-back first, as decision 3 says.

The rig — the gateway, VT's zones and the boiler signals as fakes — is the control tests'.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import logging
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CoreState, HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN, UNREADABLE_ISSUE

from .test_control import (  # the rig fixture comes with them
    EXPECTED,
    HAND_BACK,
    RESTORED,
    Rig,
    control_key,
    issue,
    not_started,
    options,
    restorable,
    rig,  # noqa: F401
    seed_control,
    seed_main,
    seed_stores,
    set_up,
    started,
    taken_with,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

OWED = "hand_back_owed"


def entry_of(rig: Rig, entry_options: dict[str, Any], minor: int = 1) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=entry_options, minor_version=minor
    )
    entry.add_to_hass(rig.hass)
    return entry


def seed_newer(
    hass_storage: dict[str, Any],
    entry: MockConfigEntry,
    data: dict[str, Any],
    *,
    version: int = 2,
    minor: int = 1,
) -> None:
    """The control store as a newer version wrote it: ``version`` 2, which this version cannot
    read, or version 1 with a newer ``minor``."""
    key = control_key(entry)
    hass_storage[key] = {"version": version, "minor_version": minor, "key": key, "data": data}


def control_on(rig: Rig) -> bool:
    return rig.state("binary_sensor", "control").state == "on"


# --- a control store from a newer version ----------------------------------------------------


async def test_a_control_store_this_version_cannot_read_is_taken_as_holding_the_boiler(
    rig: Rig, hass_storage: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    """A newer version stored the control state as version 2, with fields this one does not
    know; the entry store's copy owes nothing. Home Assistant refuses the store: with control
    configured the plugin takes it that it held the boiler (answer K) — the full hand-back first,
    the notice, control off and quiet. The store is then written again as this version's: a
    newer version reads it again through its own migration."""
    entry = entry_of(rig, options(rig.zones))
    seed_main(hass_storage, entry, control={"controlling": False, "hand_back_pending": False})
    newer = {"controlling": False, "enabled": True, "a_later_field": {"x": 1}}
    seed_newer(hass_storage, entry, newer)
    await set_up(rig, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert "Could not read the stored data" in caplog.text
    assert "taken as holding the boiler" in caplog.text
    assert not entry.runtime_data.control_readable
    await rig.advance(30)
    assert rig.gateway.calls[:3] == HAND_BACK
    # Its notice went once the hand-back showed (SB-39).
    assert issue(rig, UNREADABLE_ISSUE) is None
    assert not control_on(rig)  # the wish was in the store it could not read
    count = len(rig.gateway.calls)
    await rig.advance(180)
    assert len(rig.gateway.calls) == count
    stored = hass_storage[control_key(entry)]
    assert (stored["version"], stored["minor_version"]) == (1, 1)
    assert "a_later_field" not in stored["data"]


async def test_a_control_store_this_version_cannot_read_never_gives_its_command_again(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """The newer store and the entry store's copy both say the boiler is held, with a last
    command, the wish on and the options it was taken with. Decision 3 gives a last command again
    only from a store that could be read: the full hand-back first, never the stored 45 °C. The
    copy's wish is read, though: control then takes the boiler anew."""
    rig.hass.set_state(CoreState.starting)
    not_started(rig)
    entry = entry_of(rig, options(rig.zones))
    held = restorable(rig)
    seed_main(hass_storage, entry, control=held)
    seed_newer(hass_storage, entry, held)
    await set_up(rig, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert not entry.runtime_data.control_readable
    await rig.advance(60)
    assert rig.gateway.calls[:3] == HAND_BACK
    assert ("setpoint", RESTORED) not in rig.gateway.calls
    rig.hass.set_state(CoreState.running)
    started(rig)
    await rig.advance(900)
    # The wish the entry store's copy holds is a clear "on": after the hand-back a new session
    # takes the boiler, from the curve — never with the stored command.
    assert control_on(rig)
    assert ("setpoint", RESTORED) not in rig.gateway.calls
    assert rig.gateway.setpoints()[-1] == pytest.approx(EXPECTED, abs=0.5)


@pytest.mark.parametrize("held", ["owed", "restorable"])
async def test_a_newer_minor_version_is_read_as_it_is(
    rig: Rig, hass_storage: dict[str, Any], held: str
) -> None:
    """Home Assistant reads a newer minor version of the same version as it is — a newer minor
    version promises an older one can read it. The fields this version knows count, the others
    are left out: an owed hand-back goes out first; a run that held the boiler with every
    condition of decision 3 met has its last command given again. The store is written again as
    this version's, and no notice is raised."""
    rig.hass.set_state(CoreState.starting)
    not_started(rig)
    entry = entry_of(rig, options(rig.zones))
    seed_main(hass_storage, entry)
    known = {"hand_back_pending": True} if held == "owed" else restorable(rig)
    seed_newer(hass_storage, entry, known | {"a_later_field": {"x": 1}}, version=1, minor=2)
    await set_up(rig, entry)
    await rig.advance(10)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.control_readable
    assert issue(rig, UNREADABLE_ISSUE) is None
    if held == "owed":
        assert rig.gateway.calls[:3] == HAND_BACK
    else:
        assert rig.gateway.calls[:2] == [("setpoint", RESTORED), ("ch", True)]
        assert ("setpoint", 0.0) not in rig.gateway.calls
    stored = hass_storage[control_key(entry)]
    assert (stored["version"], stored["minor_version"]) == (1, 1)
    assert "a_later_field" not in stored["data"]


# --- the migrations from minor version 1, every section malformed -----------------------------

# Every key the options have held at the top, since minor version 1.
SECTIONS = (
    "level",
    "signals",
    "weather",
    "boiler",
    "parameters",
    "circuits",
    "zones",
    "building",
    "reference_room",
    "monitor",
    "freshness",
    "control",
    "sidebar",
    "sidebar_page",
    "setup_left",
    "hot_water",
)

# Each section of another type, or a mapping with keys missing or unknown.
SHAPES: dict[str, Any] = {
    "text": "garbage",
    "list": ["garbage", 5],
    "number": 7,
    "nothing": None,
    "empty": {},
    "unknown_keys": {"a_later_key": {"x": 1}},
}

# Each section a mapping or list of its own shape, every value of the wrong type.
WRONG_VALUES: dict[str, Any] = {
    "level": 5,
    "signals": {"flame": 5, "flow": ["x"], "pressure": {"x": 1}, "ch_setpoint": 3},
    "weather": "weather.gone",
    "boiler": {"class": 3, "dhw": [], "shared_return": "x"},
    "parameters": {"boiler_min_power": "x", "heating_threshold": [], "design_outdoor": "x"},
    "circuits": [{"id": 3, "zones": "x", "max_flow": "x", "control": 5}, "garbage", 5],
    "zones": [{"entity_id": 5, "emitter": 3}, "x", None],
    "building": {"design_load_kw": "x", "design_outdoor": []},
    "reference_room": 5,
    "monitor": {"pressure_low_warning": "x", "pressure_low_alarm": [], "mode": 5},
    "freshness": {"flow": "x"},
    "control": {
        "write_path": 5,
        "curve": "x",
        "hard_min": "x",
        "hard_max": [],
        "alarm_reactions": "x",
        "reference_room": 5,
        "comfort_correction": "x",
        "topology": 5,
        "modulation_cap": "x",
        "frost_limit": [],
    },
    "sidebar": [],
    "sidebar_page": "x",
    "setup_left": "x",
    "hot_water": "x",
}


def malformed(shape: str) -> dict[str, Any]:
    if shape == "wrong_values":
        return dict(WRONG_VALUES)
    return dict.fromkeys(SECTIONS, SHAPES[shape])


ALL_SHAPES = [*SHAPES, "wrong_values"]
# The shape whose options this version can read once migrated: every section none. Every other
# stops the entry at the first section it cannot read (``EntryConfig.from_options``).
READ = {"nothing"}


@pytest.mark.parametrize("shape", ALL_SHAPES)
async def test_each_migration_step_takes_malformed_sections(
    hass: HomeAssistant, shape: str
) -> None:
    """From each minor version this one migrates from, every section malformed: the steps from
    there on run to this version's minor version without raising."""
    from custom_components.vtherm_smart_boiler import async_migrate_entry
    from custom_components.vtherm_smart_boiler.config_flow import SmartBoilerConfigFlow

    current = SmartBoilerConfigFlow.MINOR_VERSION
    for minor in range(1, current):
        entry = MockConfigEntry(
            domain=DOMAIN, title="Boiler", data={}, options=malformed(shape), minor_version=minor
        )
        entry.add_to_hass(hass)
        assert await async_migrate_entry(hass, entry), minor
        assert (entry.version, entry.minor_version) == (1, current), minor
        await hass.config_entries.async_remove(entry.entry_id)


@pytest.mark.parametrize("shape", ALL_SHAPES)
async def test_an_entry_of_minor_version_1_with_every_section_malformed(
    rig: Rig, hass_storage: dict[str, Any], shape: str
) -> None:
    """Minor version 1, every section malformed, and a control store that says the boiler is
    held: the migrations run to this version's minor version. Options it can read then run the
    entry; others stop it with the reason in the user's words, naming what to correct (PB-06).
    Either way nothing crashes, nothing is written to the boiler while no control section can
    be read, and the hand-back owed is not forgotten: its repair issue."""
    from custom_components.vtherm_smart_boiler.config_flow import SmartBoilerConfigFlow

    entry = entry_of(rig, malformed(shape))
    seed_control(hass_storage, entry, {"controlling": True})
    await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    rig.entry = entry
    assert entry.minor_version == SmartBoilerConfigFlow.MINOR_VERSION
    if shape in READ:
        assert entry.state is ConfigEntryState.LOADED
    else:
        assert entry.state is ConfigEntryState.SETUP_ERROR
        assert entry.reason is not None
        assert entry.reason.startswith("These settings cannot be used (")
        assert entry.reason.endswith("Open the settings and correct them")
    await rig.advance(60)
    assert rig.gateway.calls == []
    assert issue(rig, OWED) is not None


@pytest.mark.xfail(
    strict=True,
    reason="PB-06: options of another shape stop the entry with their reason; the monitor does "
    "not run over sections it cannot read — the owner's decision whether it should",
)
async def test_every_section_malformed_still_runs_the_monitor(rig: Rig) -> None:
    """The testing session's list (§3, 10): with every section malformed the entry loads, the
    monitor at least. Today it stops with its reason instead."""
    entry = entry_of(rig, malformed("text"))
    await set_up(rig, entry)
    assert entry.state is ConfigEntryState.LOADED


@pytest.mark.parametrize("weather", [["weather.home"], {"entity_id": "weather.home"}, 7])
async def test_a_weather_option_that_is_no_entity_stops_the_entry_with_its_reason(
    rig: Rig, hass_storage: dict[str, Any], caplog: pytest.LogCaptureFixture, weather: Any
) -> None:
    """A weather option that is no entity ID — a list, a mapping, a number: the entry stops
    with its reason, naming it, as for a section of another shape (PB-06) — never a crash
    before the stored control state is read, which forgot the hand-back the last run owed."""
    caplog.set_level(logging.ERROR)
    entry = entry_of(rig, options(rig.zones) | {"weather": weather})
    seed_control(hass_storage, entry, {"controlling": True})
    await rig.hass.config_entries.async_setup(entry.entry_id)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    rig.entry = entry
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.reason is not None
    assert entry.reason.startswith("These settings cannot be used (weather)")
    assert issue(rig, OWED) is not None
    assert "TypeError" not in caplog.text


@pytest.mark.parametrize("empty", [None, "", {}])
async def test_an_empty_weather_option_is_none(
    rig: Rig, hass_storage: dict[str, Any], empty: Any
) -> None:
    """Negative: an empty weather option — nothing, an empty text or mapping — is no weather, as
    before: the entry runs."""
    entry = entry_of(rig, options(rig.zones) | {"weather": empty})
    seed_control(hass_storage, entry, {})
    await set_up(rig, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.config.weather is None


# --- a boiler held at the update from the version before ---------------------------------------

# The options' minor version the plugin stored before its Boiler page's switch became a setting
# (32): its control section is this one's.
BEFORE = 31


@pytest.mark.parametrize("stop", ["crash", "clean"])
async def test_a_boiler_held_at_the_update_gets_its_last_command_again(
    rig: Rig, hass_storage: dict[str, Any], stop: str
) -> None:
    """The version before held the boiler — stopped by a crash, or cleanly with its hand-back
    made — with its last command, the wish on and the options it took the boiler with. Updated,
    the entry migrates to this version's minor version, which leaves the control section as it
    was: decision 3 gives the last command again at once, no hand-back first."""
    from custom_components.vtherm_smart_boiler.config_flow import SmartBoilerConfigFlow
    from custom_components.vtherm_smart_boiler.control_config import section_as_migrated

    rig.hass.set_state(CoreState.starting)
    not_started(rig)
    # The control section as an entry of that minor version holds it: every earlier step made.
    section = section_as_migrated(taken_with(rig))
    entry = entry_of(rig, options(rig.zones) | {"control": section}, minor=BEFORE)
    changes = {} if stop == "crash" else {"controlling": False}
    seed_stores(hass_storage, entry, restorable(rig, taken_with=section, **changes), "0.2.2")
    await set_up(rig, entry)
    assert entry.minor_version == SmartBoilerConfigFlow.MINOR_VERSION
    assert dict(entry.options["control"]) == section
    await rig.advance(10)
    assert rig.gateway.calls[:2] == [("setpoint", RESTORED), ("ch", True)]
    assert ("setpoint", 0.0) not in rig.gateway.calls
    assert control_on(rig)
    assert issue(rig, OWED) is None


# The curve as the plugin stored it before minor version 28: its design flow temperature.
OLD_CURVE = {"design_flow": 55.0, "offset": 0.0, "room": 20.0, "room_mode": "manual"}


async def test_a_boiler_held_at_an_update_that_rewrites_its_curve(
    rig: Rig, hass_storage: dict[str, Any]
) -> None:
    """An update from minor version 27, whose migrations rewrite the curve as its slope and shift
    (28): the options the boiler was taken with are read as the migrations leave them, so they
    still match — the last command is given again, no hand-back first."""
    rig.hass.set_state(CoreState.starting)
    not_started(rig)
    # The control section as an entry of minor version 27 holds it: the comfort correction's
    # answer stored (7), the curve's room temperature as entered (8).
    section = taken_with(rig, curve=OLD_CURVE) | {"comfort_correction": False}
    entry = entry_of(rig, options(rig.zones) | {"control": section}, minor=27)
    seed_stores(hass_storage, entry, restorable(rig, taken_with=section), "0.2.2")
    await set_up(rig, entry)
    assert "slope" in entry.options["control"]["curve"]
    await rig.advance(10)
    assert rig.gateway.calls[:2] == [("setpoint", RESTORED), ("ch", True)]
    assert ("setpoint", 0.0) not in rig.gateway.calls
