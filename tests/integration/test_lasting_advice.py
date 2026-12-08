"""I24 (the owner's decisions of 2026-12-08): an advice repair issue lasts — through a reload, a
settings save and Home Assistant's restart, with the user's "Ignore" — and goes only when its
cause is judged gone, when its input is no longer picked in the settings, or with the entry. Shown
on the plausibility warnings (``core.plausibility``) and checked for every advice kind's input;
the live state's issues keep their own rule (``test_stuck_draw``, ``test_stuck_request``: gone at
an unload, as before)."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import advice as advice_module
from custom_components.vtherm_smart_boiler.advice import (
    ADVICE_KINDS,
    DHW_SPLIT,
    ESPHOME_REPEATS,
    FLOW_RETURN_SWAPPED,
    LOWEST_WATER,
    NOT_COUNTED,
    OUTDOOR_INDOOR,
    OUTDOOR_INDOOR_WEATHER,
    POWER_LIMIT,
    ROOM_CANNOT_CALL,
    ZONE_CYCLE_SHORT,
    create_lasting_issue,
)
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator
from custom_components.vtherm_smart_boiler.core.advice import Advice, stored_advice
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import (
    WEATHER_ENTITY,
    FakeBoiler,
    analyse_now,
    analysis_idle,
    issues_as_loaded,
    restart_entry,
)
from .test_plausibility import INDOOR, SWAPPED, burn, issue, judged, rooms_and_outdoor, set_up

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def ignored(found: ir.IssueEntry | None) -> bool:
    return found is not None and found.dismissed_version is not None


def store_key(entry: Any) -> str:
    return f"{DOMAIN}.{entry.entry_id}.advice"


async def swapped(hass: HomeAssistant, entry: Any) -> ir.IssueEntry:
    """Flow and return swapped for 90 minutes of heating: the warning raised."""
    burn(entry, dt_util.utcnow().timestamp(), judged(90.0))
    await analyse_now(entry.runtime_data)
    found = issue(hass, entry, SWAPPED)
    assert found is not None
    return found


@pytest.fixture
def no_analysis(monkeypatch: pytest.MonkeyPatch) -> None:
    """No analysis runs at a setup: what a test sees then is the start's alone."""

    async def nothing(_self: Any) -> None:
        return None

    monkeypatch.setattr(SmartBoilerCoordinator, "async_run_analysis", nothing)


async def test_an_ignored_warning_lasts_through_a_reload_a_save_and_a_restart(
    hass: HomeAssistant,
) -> None:
    """Persistent, ignored: a reload, a settings save and a restart each find it there, still
    ignored and whole; the analyses that follow keep it while nothing tells (no break)."""
    entry = await set_up(hass)
    raised = await swapped(hass, entry)
    assert raised.is_persistent
    ir.async_ignore_issue(hass, DOMAIN, raised.issue_id, True)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert ignored(issue(hass, entry, SWAPPED))
    before = entry.runtime_data
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "weather": WEATHER_ENTITY}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data is not before  # the save set the entry up again
    assert ignored(issue(hass, entry, SWAPPED))
    await restart_entry(hass, entry)
    found = issue(hass, entry, SWAPPED)
    assert ignored(found)
    assert found is not None
    assert found.active
    assert found.translation_placeholders == raised.translation_placeholders
    await analyse_now(entry.runtime_data)
    assert ignored(issue(hass, entry, SWAPPED))


async def test_a_warning_the_registry_lost_comes_back_from_the_store(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The issue registry lost it while Home Assistant was down: the start creates it again from
    the advice store, before any analysis runs, as it read."""
    entry = await set_up(hass)
    raised = await swapped(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    ir.async_delete_issue(hass, DOMAIN, raised.issue_id)

    async def nothing(_self: Any) -> None:
        return None

    monkeypatch.setattr(SmartBoilerCoordinator, "async_run_analysis", nothing)
    assert await hass.config_entries.async_setup(entry.entry_id)
    found = issue(hass, entry, SWAPPED)
    assert found is not None
    assert found.is_persistent
    assert found.translation_placeholders == raised.translation_placeholders


@pytest.mark.parametrize(
    "stored",
    [
        None,
        {"version": 1, "key": "k", "data": "not a list"},
        {"version": 1, "key": "k", "data": {"issues": [{"key": "bogus"}, 3, None]}},
        {"version": 99, "key": "k", "data": {"issues": []}},
    ],
    ids=["missing", "malformed", "records_wrong", "newer_version"],
)
async def test_a_store_that_cannot_be_read_raises_nothing_and_the_analysis_decides_again(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    stored: dict[str, Any] | None,
) -> None:
    """Missing, malformed, from a newer version: nothing is raised from it, the setup goes on,
    and the issue it would have listed goes — the analysis decides again, and a warning it
    raises again is shown, not ignored."""
    entry = await set_up(hass)
    raised = await swapped(hass, entry)
    ir.async_ignore_issue(hass, DOMAIN, raised.issue_id, True)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    if stored is None:
        hass_storage.pop(store_key(entry), None)
    else:
        hass_storage[store_key(entry)] = {**stored, "key": store_key(entry)}
    original = SmartBoilerCoordinator.async_run_analysis

    async def nothing(_self: Any) -> None:
        return None

    monkeypatch.setattr(SmartBoilerCoordinator, "async_run_analysis", nothing)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert issue(hass, entry, SWAPPED) is None
    monkeypatch.setattr(SmartBoilerCoordinator, "async_run_analysis", original)
    found = await swapped(hass, entry)
    assert not ignored(found)


@pytest.mark.parametrize(
    ("dropped", "key"),
    [(Signal.RETURN, SWAPPED), (Signal.OUTDOOR, INDOOR)],
    ids=["return", "outdoor"],
)
async def test_a_warning_whose_input_is_no_longer_picked_goes(
    hass: HomeAssistant, dropped: Signal, key: str
) -> None:
    """Its input unpicked in the settings: at the setup the save makes, the warning goes,
    ignored or not."""
    entry = await set_up(hass)
    burn(entry, dt_util.utcnow().timestamp(), judged(90.0))
    rooms_and_outdoor(entry, dt_util.utcnow().timestamp(), 21.0)
    await analyse_now(entry.runtime_data)
    found = issue(hass, entry, key)
    assert found is not None
    ir.async_ignore_issue(hass, DOMAIN, found.issue_id, True)
    signals = {k: v for k, v in entry.options["signals"].items() if k != dropped.value}
    hass.config_entries.async_update_entry(entry, options={**entry.options, "signals": signals})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert issue(hass, entry, key) is None


async def test_an_unavailable_input_changes_nothing(hass: HomeAssistant) -> None:
    """The flow and return entities away for a while, over a reload: the warning stays."""
    entry = await set_up(hass)
    await swapped(hass, entry)
    for entity in (entry.options["signals"]["flow"], entry.options["signals"]["return"]):
        hass.states.async_set(entity, "unavailable")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, SWAPPED) is not None


async def test_the_indoor_warning_goes_on_by_its_rule_after_a_restart(hass: HomeAssistant) -> None:
    """Restored, the outdoor sensor's warning goes on as its rule says: kept while the analysis
    cannot tell (the house not calling), gone once the reading leaves the rooms' range."""
    entry = await set_up(hass)
    now = dt_util.utcnow().timestamp()
    rooms_and_outdoor(entry, now, 21.0)
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, INDOOR) is not None
    await restart_entry(hass, entry)
    assert entry.runtime_data._indoor_issue == INDOOR
    rooms_and_outdoor(entry, now, 21.0, calling_h=0.0)  # summer: cannot tell
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, INDOOR) is not None
    rooms_and_outdoor(entry, now, 4.0)
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, INDOOR) is None


@pytest.mark.usefixtures("no_analysis")
async def test_an_earlier_version_s_ignored_warning_keeps_its_ignore(hass: HomeAssistant) -> None:
    """The update: an earlier version raised the warning not persistent, the user ignored it,
    and Home Assistant restarted (inactive, its text gone). The start leaves it; raised again by
    the analysis under the same ID, it is still ignored — and persistent now."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.RETURN, Signal.DHW_ACTIVE))
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": boiler.mapping()}
    )
    entry.add_to_hass(hass)
    old = f"{SWAPPED}_{entry.entry_id}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        old,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=SWAPPED,
        translation_placeholders={"flow": "-", "return": "-", "margin": "-", "hours": "-"},
    )
    ir.async_ignore_issue(hass, DOMAIN, old, True)
    issues_as_loaded(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    left = ir.async_get(hass).async_get_issue(DOMAIN, old)
    assert left is not None
    assert not left.active
    # The analysis raises it again (as ``_warn_plausibility`` does).
    entry.runtime_data._show_advice(
        SWAPPED, True, {"flow": "a", "return": "b", "margin": "5", "hours": "1"}
    )
    found = ir.async_get(hass).async_get_issue(DOMAIN, old)
    assert ignored(found)
    assert found is not None
    assert found.active
    assert found.is_persistent


async def test_an_earlier_version_s_ignored_warning_goes_once_its_cause_is_judged_gone(
    hass: HomeAssistant,
) -> None:
    """I24.1, finding 5 of the review: an earlier version's warning — not persistent, ignored,
    inactive after the restart, never raised by this run — is left while the analysis cannot
    tell; once it judges the cause gone (a break: the flow above the return) it is deleted, so
    the cause coming back is a new issue, shown again."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.RETURN, Signal.DHW_ACTIVE))
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": boiler.mapping()}
    )
    entry.add_to_hass(hass)
    old = f"{SWAPPED}_{entry.entry_id}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        old,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=SWAPPED,
        translation_placeholders={"flow": "-", "return": "-", "margin": "-", "hours": "-"},
    )
    ir.async_ignore_issue(hass, DOMAIN, old, True)
    issues_as_loaded(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    await analysis_idle(entry.runtime_data)
    now = dt_util.utcnow().timestamp()
    burn(entry, now, judged(90.0), flow=None)  # the flow unknown: cannot tell
    await analyse_now(entry.runtime_data)
    assert ignored(issue(hass, entry, SWAPPED))
    burn(entry, now, judged(30.0), flow=55.0, back=45.0)  # the right way round: a break
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, SWAPPED) is None
    found = await swapped(hass, entry)
    assert not ignored(found)


async def test_a_persistent_advice_issue_its_store_does_not_list_goes(hass: HomeAssistant) -> None:
    """Of this entry, persistent, of an advice kind, yet not listed — its store lost after it
    was raised: nothing would ever judge it, so it goes at the start. Another entry's stays."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": boiler.mapping()}
    )
    entry.add_to_hass(hass)
    mine, other = f"{DHW_SPLIT}_{entry.entry_id}", f"{DHW_SPLIT}_another"
    for issue_id in (mine, other):
        create_lasting_issue(
            hass,
            entry.entry_id,
            issue_id,
            translation_key=DHW_SPLIT,
            placeholders={"change": "-5.0", "days": "30"},
        )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    registry = ir.async_get(hass)
    assert registry.async_get_issue(DOMAIN, mine) is None
    assert registry.async_get_issue(DOMAIN, other) is not None


async def test_the_entry_s_removal_takes_every_advice_issue_and_its_store(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    entry = await set_up(hass)
    now = dt_util.utcnow().timestamp()
    burn(entry, now, judged(90.0))
    rooms_and_outdoor(entry, now, 21.0)
    await analyse_now(entry.runtime_data)
    assert issue(hass, entry, SWAPPED) is not None
    assert issue(hass, entry, INDOOR) is not None
    await hass.async_block_till_done()
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert issue(hass, entry, SWAPPED) is None
    assert issue(hass, entry, INDOOR) is None
    assert store_key(entry) not in hass_storage


@pytest.mark.parametrize("links", [True, False], ids=["linked", "not_linked"])
async def test_an_advice_issue_is_linked_to_its_entry_where_home_assistant_can(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, links: bool
) -> None:
    """Home Assistant versions that link an issue to its entry hide it while the entry is
    disabled and delete it with the entry; older ones get it unlinked, deleted by the plugin.
    Linking is tried only where this Home Assistant takes ``config_entry_id``, by the same check
    the plugin makes at run time (its oldest supported version may not)."""
    if links and not advice_module._links_entries():
        pytest.skip("this Home Assistant cannot link an issue to its entry")
    monkeypatch.setattr(advice_module, "LINKS_ENTRIES", links)
    entry = await set_up(hass)
    found = await swapped(hass, entry)
    # Home Assistant 2026.10's issue entries have no ``config_entry_id`` at all.
    assert getattr(found, "config_entry_id", None) == (entry.entry_id if links else None)


REMOVED_KEY = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"  # a registry entry's key, the entry removed
SIGNAL_SETS = {
    "all": (Signal.FLAME, Signal.FLOW, Signal.RETURN, Signal.MODULATION, Signal.OUTDOOR),
    "flame_only": (Signal.FLAME,),
}


@pytest.mark.parametrize(
    ("advice", "signals", "applies"),
    [
        (Advice(LOWEST_WATER, LOWEST_WATER), "flame_only", True),
        (Advice(DHW_SPLIT, DHW_SPLIT), "flame_only", True),
        (Advice(POWER_LIMIT, POWER_LIMIT), "all", True),
        (Advice(POWER_LIMIT, POWER_LIMIT), "flame_only", False),
        (Advice(FLOW_RETURN_SWAPPED, FLOW_RETURN_SWAPPED), "all", True),
        (Advice(FLOW_RETURN_SWAPPED, FLOW_RETURN_SWAPPED), "flame_only", False),
        (Advice(OUTDOOR_INDOOR, OUTDOOR_INDOOR), "all", True),
        (Advice(OUTDOOR_INDOOR, OUTDOOR_INDOOR), "flame_only", False),
        (Advice(OUTDOOR_INDOOR_WEATHER, OUTDOOR_INDOOR_WEATHER), "all", False),  # no weather
        (Advice(NOT_COUNTED, NOT_COUNTED, subject=REMOVED_KEY), "flame_only", False),
        (Advice(NOT_COUNTED, NOT_COUNTED), "flame_only", False),  # no thermostat: mixed up
        (Advice(ESPHOME_REPEATS, ESPHOME_REPEATS, subject="sensor.gone"), "all", False),
        (Advice(ESPHOME_REPEATS, ESPHOME_REPEATS), "all", False),  # no sensor: mixed up
        (Advice(ROOM_CANNOT_CALL, ROOM_CANNOT_CALL, subject="climate.gone"), "all", False),
        (Advice(ROOM_CANNOT_CALL, ROOM_CANNOT_CALL), "all", False),  # no room: mixed up
        (Advice(ZONE_CYCLE_SHORT, ZONE_CYCLE_SHORT, subject="climate.gone"), "all", False),
    ],
    ids=lambda value: value if isinstance(value, str | bool) else value.key,
)
async def test_each_kind_rests_on_its_input(
    hass: HomeAssistant, advice: Advice, signals: str, applies: bool
) -> None:
    """I24.1: what each advice kind rests on — the signals its analysis reads, the weather
    entity, VT's thresholds and the room for a room's issue, control for the short cycles, the
    thermostat or the ESPHome sensor it names. ``climate.gone`` and ``sensor.gone`` are in no
    registry and no state: removed; ``REMOVED_KEY`` is the registry key of an entry removed."""
    boiler = FakeBoiler(hass, SIGNAL_SETS[signals])
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": boiler.mapping()}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert advice.key in ADVICE_KINDS
    assert entry.runtime_data._advice_applies(advice) is applies


@pytest.mark.usefixtures("no_analysis")
async def test_a_listed_issue_whose_input_went_while_home_assistant_was_down_goes(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """The store lists a power-limit warning and an ESPHome one, but the settings now map no
    modulation and no ESPHome sensor: both go at the start; the lowest water's stays."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": boiler.mapping()}
    )
    entry.add_to_hass(hass)
    listed = [
        Advice(POWER_LIMIT, POWER_LIMIT, {"zones": "Bath", "entities": "x", "gap": "2 °C"}),
        Advice(
            ESPHOME_REPEATS,
            ESPHOME_REPEATS,
            {"entity": "sensor.x"},
            subject="sensor.x",
            state={"entity": "sensor.x"},
        ),
        Advice(LOWEST_WATER, LOWEST_WATER, {"value": "40 °C"}),
    ]
    for found in listed:
        create_lasting_issue(
            hass,
            entry.entry_id,
            found.issue_id(entry.entry_id),
            translation_key=found.translation_key,
            placeholders=dict(found.placeholders),
        )
    hass_storage[store_key(entry)] = {
        "version": 1,
        "key": store_key(entry),
        "data": stored_advice(listed),
    }
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = ir.async_get(hass)
    assert registry.async_get_issue(DOMAIN, f"{POWER_LIMIT}_{entry.entry_id}") is None
    assert registry.async_get_issue(DOMAIN, listed[1].issue_id(entry.entry_id)) is None
    assert registry.async_get_issue(DOMAIN, f"{LOWEST_WATER}_{entry.entry_id}") is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    kept = hass_storage[store_key(entry)]["data"]["issues"]
    assert [record["key"] for record in kept] == [LOWEST_WATER]


# --- the advice issues' own lifecycle, at its edges ---------------------------------------------


def entry_of(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options={})
    entry.add_to_hass(hass)
    return entry


async def test_a_new_wording_keeps_its_issue_and_its_ignore(hass: HomeAssistant) -> None:
    """The lowest water's suggestion worded for the other device (control on or off): one issue,
    its wording changed in place, so the "Ignore" holds (review of I24, finding 2) — as for new
    figures; a change of its rule's state alone changes nothing shown."""
    entry = entry_of(hass)
    issues = advice_module.AdviceIssues(hass, entry.entry_id)
    issues.restore((), lambda _advice: True)
    first = Advice(LOWEST_WATER, LOWEST_WATER, {"value": "38 °C"})
    issues.show(first)
    issue_id = first.issue_id(entry.entry_id)
    ir.async_ignore_issue(hass, DOMAIN, issue_id, True)
    issues.show(Advice(LOWEST_WATER, LOWEST_WATER, {"value": "40 °C"}))
    assert ignored(ir.async_get(hass).async_get_issue(DOMAIN, issue_id))
    issues.show(Advice(LOWEST_WATER, LOWEST_WATER, {"value": "40 °C"}, state={"n": 1}))
    assert ignored(ir.async_get(hass).async_get_issue(DOMAIN, issue_id))
    issues.show(Advice(LOWEST_WATER, f"{LOWEST_WATER}_boiler", {"value": "40 °C"}))
    found = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert found is not None
    assert found.translation_key == f"{LOWEST_WATER}_boiler"
    assert ignored(found)


async def test_after_its_stop_a_run_changes_no_issue(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Stopped — the next run owns the issues —, a late analysis neither raises nor drops one;
    a second stop writes nothing again."""
    entry = entry_of(hass)
    issues = advice_module.AdviceIssues(hass, entry.entry_id)
    issues.restore((), lambda _advice: True)
    kept = Advice(DHW_SPLIT, DHW_SPLIT, {"change": "-5.0", "days": "30"})
    issues.show(kept)
    await issues.async_stop()
    assert [r["key"] for r in hass_storage[store_key(entry)]["data"]["issues"]] == [DHW_SPLIT]
    issues.drop(DHW_SPLIT)
    issues.show(Advice(LOWEST_WATER, LOWEST_WATER, {"value": "38 °C"}))
    registry = ir.async_get(hass)
    assert registry.async_get_issue(DOMAIN, kept.issue_id(entry.entry_id)) is not None
    assert registry.async_get_issue(DOMAIN, f"{LOWEST_WATER}_{entry.entry_id}") is None
    hass_storage.pop(store_key(entry))
    await issues.async_stop()
    assert store_key(entry) not in hass_storage


async def test_a_store_that_cannot_be_written_is_logged_and_the_stop_goes_on(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    entry = entry_of(hass)
    issues = advice_module.AdviceIssues(hass, entry.entry_id)
    issues.restore((), lambda _advice: True)
    issues.show(Advice(DHW_SPLIT, DHW_SPLIT, {"change": "-5.0", "days": "30"}))

    async def failing(_data: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(issues._store, "async_save", failing)
    await issues.async_stop()
    assert "Could not write the advice issues raised" in caplog.text


@pytest.mark.usefixtures("no_analysis")
async def test_a_fixable_issue_its_fix_flow_ended_is_not_raised_again_from_the_store(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """The store lists an uncounted thermostat's issue, but Home Assistant no longer holds it:
    its fix flow ended it. The start does not raise it again; its rule decides."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options={"signals": boiler.mapping()}
    )
    entry.add_to_hass(hass)
    listed = Advice(
        NOT_COUNTED,
        NOT_COUNTED,
        {"zone": "Bath", "entity": "climate.bath"},
        subject="climate.bath",
        state={"thermostat": "climate.bath"},
    )
    hass_storage[store_key(entry)] = {
        "version": 1,
        "key": store_key(entry),
        "data": stored_advice([listed]),
    }
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, listed.issue_id(entry.entry_id)) is None
    assert entry.runtime_data.advice.get(NOT_COUNTED, "climate.bath") is None
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass_storage[store_key(entry)]["data"]["issues"] == []


def test_without_a_signature_to_read_issues_are_not_linked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A Home Assistant whose function cannot be inspected: the plugin does not link its issues
    to the entry, and deletes them itself."""

    def broken(_function: Any) -> Any:
        raise ValueError("no signature")

    monkeypatch.setattr(advice_module.inspect, "signature", broken)
    assert advice_module._links_entries() is False
