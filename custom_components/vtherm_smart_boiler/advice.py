"""I24 (the owner's decisions of 2026-12-08): the advice repair issues that last.

Each repair issue the plugin raises is one of two kinds (``docs/en/technical/technical.md``,
"Repair issues"):

- **advice**, from an analysis or a check of the settings: created persistent, listed in the
  entry's advice store with what its text and its rule need, created again from that list at the
  start before any analysis runs, never deleted at an unload, a reload, a settings save or Home
  Assistant's stop; deleted only when its rule judges its cause gone, when the input it rests on
  is no longer picked in the settings, or with the entry. Home Assistant then keeps the user's
  "Ignore" by itself. An input unavailable for a while changes nothing. One that comes back after
  its cause was gone is a new issue, shown again.
- **the live state** of control or of a signal: each keeps its own rule (a blocker, a hand-back
  owed, a signal stuck now …), next to its name in the code.

This module holds the advice kinds (``ADVICE_KINDS``), the store, and the issues' lifecycle
(``AdviceIssues``); each rule stays where it was and tells this module what it finds. The list's
format and checks are in ``core.advice``.
"""

from __future__ import annotations

import inspect
import logging
from collections.abc import Callable, Iterable
from typing import Any

from homeassistant.core import HomeAssistant, valid_entity_id
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import ADVICE_STORE_VERSION, DOMAIN, advice_store_key
from .core.advice import (
    Advice,
    AdviceKind,
    advice_issue_id,
    advice_key_of,
    read_advice,
    retired_issue_ids,
    stored_advice,
)
from .failed_reads import count_failed

_LOGGER = logging.getLogger(__name__)

# --- The advice kinds: each issue's name, with its kind and one line of reason ----------------
# I22.17, I24.3: a room VT's central boiler can never call for alone — advice from the look at
# the rooms' waits against VT's thresholds; one issue per room, so "Ignore" holds for each.
ROOM_CANNOT_CALL = "room_cannot_call"
# K4: a room VT switches in cycles shorter than the boiler's fuel allows — advice from a check of
# VT's settings for each room; one issue per room: each is set apart in VT.
ZONE_CYCLE_SHORT = "zone_cycle_short"
# I12.11: a thermostat VT's central boiler does not count — advice from a check of VT's settings;
# one issue per thermostat (review of I24, finding 1), fixable: its fix flow marks that one
# "outside the boiler on purpose".
NOT_COUNTED = "vt_thermostats_not_counted"
# X6: the lowest water temperature's suggestion — advice from the week's analysis.
LOWEST_WATER = "lowest_water_suggestion"
# W32: its text where the house has more than one water: judged by the main curve's hours alone.
LOWEST_WATER_MAIN_CURVE = "lowest_water_suggestion_main_curve"
# G11 E: the boiler at its power limit — advice from the long-burn analysis; it goes with the
# burn's class, as before.
POWER_LIMIT = "boiler_power_limit"
# I13.5: the hot-water split suspected — advice from the kept days' analysis.
DHW_SPLIT = "dhw_split_suspect"
# I19.11: flow and return swapped, an outdoor sensor indoors — advice from the plausibility
# analysis of the last day.
FLOW_RETURN_SWAPPED = "flow_return_swapped"
OUTDOOR_INDOOR = "outdoor_sensor_indoor"
OUTDOOR_INDOOR_WEATHER = "outdoor_sensor_indoor_weather"
# I6: an ESPHome sensor that never repeats an unchanged value — advice from a check of the
# device's set-up (``force_update``) in a run's first hours; one issue per sensor.
ESPHOME_REPEATS = "esphome_no_repeats"
# P-94: a heating circuit without rooms — advice from a check of the settings, raised again from
# the options at every setup (they are its list, so it is not in the store); one issue per
# circuit, its ID ending in the circuit's internal ID (``empty_circuit_issue_id``).
EMPTY_CIRCUIT = "installation_empty_circuit"

ADVICE_KINDS: dict[str, AdviceKind] = {
    ROOM_CANNOT_CALL: AdviceKind(frozenset({ROOM_CANNOT_CALL}), subjects=True),
    ZONE_CYCLE_SHORT: AdviceKind(frozenset({ZONE_CYCLE_SHORT}), subjects=True),
    NOT_COUNTED: AdviceKind(frozenset({NOT_COUNTED}), subjects=True, fixable=True),
    LOWEST_WATER: AdviceKind(
        frozenset({LOWEST_WATER, LOWEST_WATER_MAIN_CURVE, f"{LOWEST_WATER}_boiler"})
    ),
    POWER_LIMIT: AdviceKind(frozenset({POWER_LIMIT})),
    DHW_SPLIT: AdviceKind(frozenset({DHW_SPLIT})),
    FLOW_RETURN_SWAPPED: AdviceKind(frozenset({FLOW_RETURN_SWAPPED})),
    OUTDOOR_INDOOR: AdviceKind(frozenset({OUTDOOR_INDOOR})),
    OUTDOOR_INDOOR_WEATHER: AdviceKind(frozenset({OUTDOOR_INDOOR_WEATHER})),
    ESPHOME_REPEATS: AdviceKind(frozenset({ESPHOME_REPEATS}), subjects=True),
}
# I24.3: the one issue for all rooms an earlier version raised, deleted once at the update
# (``core.advice.retired_issue_ids``: with the one issue for all of each kind now raised per
# room, thermostat or sensor).
OLD_KEYS = ("rooms_cannot_call",)
# A change of state alone (a room's wait, say) is written within this; a change of what the
# issues show, at once.
STATE_SAVE_DELAY_S = 600.0


def _links_entries() -> bool:
    """Whether Home Assistant links an issue to its config entry (``config_entry_id``): it then
    hides the issue while the entry is disabled and deletes it with the entry. Older versions
    lack it; the plugin's own removal deletes it there."""
    try:
        return "config_entry_id" in inspect.signature(ir.async_create_issue).parameters
    except TypeError, ValueError:
        return False


LINKS_ENTRIES = _links_entries()


def create_lasting_issue(
    hass: HomeAssistant,
    entry_id: str,
    issue_id: str,
    *,
    translation_key: str,
    placeholders: dict[str, str] | None = None,
    fixable: bool = False,
    data: dict[str, str | int | float | None] | None = None,
    severity: ir.IssueSeverity = ir.IssueSeverity.WARNING,
) -> None:
    """An advice issue: persistent — Home Assistant shows it from its start, before the entry
    loads —, linked to its entry where Home Assistant can."""
    if LINKS_ENTRIES and hass.config_entries.async_get_entry(entry_id) is not None:
        # Passed through a mapping: Home Assistant 2026.10, the oldest supported, has no such
        # parameter, and its stubs would refuse the keyword (``LINKS_ENTRIES`` guards the call).
        link: dict[str, Any] = {"config_entry_id": entry_id}
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            **link,
            is_fixable=fixable,
            is_persistent=True,
            severity=severity,
            translation_key=translation_key,
            translation_placeholders=placeholders,
            data=data,
        )
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=fixable,
        is_persistent=True,
        severity=severity,
        translation_key=translation_key,
        translation_placeholders=placeholders,
        data=data,
    )


def advice_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """The advice issues raised, written atomically: small, written as they change."""
    return Store(hass, ADVICE_STORE_VERSION, advice_store_key(entry_id), atomic_writes=True)


def room_key(hass: HomeAssistant, entity_id: str) -> str:
    """I24.3: a room's — or a thermostat's, a sensor's — stable key in its issue's ID: its
    entity's registry entry, which stays when the entity is renamed; the entity ID for one
    outside the registry. Never a name."""
    found = er.async_get(hass).async_get(entity_id)
    return found.id if found is not None else entity_id


def room_of_key(hass: HomeAssistant, key: str) -> str | None:
    """The entity a key names now; ``None`` where the registry no longer lists it, or lists it
    disabled — gone as a removed one, as Home Assistant runs no disabled entity."""
    found = er.async_get(hass).async_get(key)
    if found is not None:
        return None if found.disabled else found.entity_id
    return key if valid_entity_id(key) else None


def in_registry(hass: HomeAssistant, entity_id: str) -> bool:
    """Whether Home Assistant's registry lists the entity, enabled: one that may come back."""
    found = er.async_get(hass).async_get(entity_id)
    return found is not None and not found.disabled


def empty_circuit_issue_id(entry_id: str, circuit: str) -> str:
    """The issue of one circuit without rooms: ``installation_empty_circuit_<entry>_<circuit>``,
    by the circuit's internal ID — never its name."""
    return advice_issue_id(EMPTY_CIRCUIT, entry_id, circuit)


def empty_circuit_issue_ids(hass: HomeAssistant, entry_id: str) -> list[str]:
    """Every issue of a circuit without rooms the registry holds for the entry, the one for all
    an earlier version raised (``installation_empty_circuit_<entry>``) included."""
    base = advice_issue_id(EMPTY_CIRCUIT, entry_id)
    return [
        issue_id
        for domain, issue_id in list(ir.async_get(hass).issues)
        if domain == DOMAIN and (issue_id == base or issue_id.startswith(f"{base}_"))
    ]


def delete_entry_advice(hass: HomeAssistant, entry_id: str) -> None:
    """The entry is removed: every advice issue of it goes, whatever its store says."""
    for domain, issue_id in list(ir.async_get(hass).issues):
        if domain == DOMAIN and (
            advice_key_of(issue_id, entry_id, ADVICE_KINDS) is not None
            or issue_id in retired_issue_ids(entry_id, ADVICE_KINDS, OLD_KEYS)
        ):
            ir.async_delete_issue(hass, DOMAIN, issue_id)
    for issue_id in empty_circuit_issue_ids(hass, entry_id):
        ir.async_delete_issue(hass, DOMAIN, issue_id)


class AdviceIssues:
    """The advice issues of one entry's run (I24.1): restored at its start, raised and dropped
    by its rules, written to its store; after the stop it changes nothing — the next run owns
    them."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._hass = hass
        self._entry_id = entry_id
        self._store = advice_store(hass, entry_id)
        self._raised: dict[str, Advice] = {}  # by issue ID
        self._restored = False
        self._stopped = False
        self._dirty = False
        self._save_due: float | None = None

    async def async_load(self) -> tuple[Advice, ...]:
        """What the last run listed; nothing from a store that is missing, cannot be read or is
        of a newer version — the analyses decide again."""
        try:
            data = await self._store.async_load()
        except Exception:  # a newer version, a damaged file: nothing from it
            count_failed(self._hass, "advice")
            _LOGGER.warning(
                "The advice issues the last run raised could not be read; the analyses decide "
                "again",
                exc_info=True,
            )
            return ()
        found = read_advice(data, ADVICE_KINDS)
        records = data.get("issues") if isinstance(data, dict) else None
        if data is not None and (not isinstance(records, list) or len(found) < len(records)):
            _LOGGER.warning(
                "Some advice issues the last run raised could not be read; the analyses decide "
                "again for them"
            )
            self._dirty = True  # written as it is now at the stop, not left half-read
        return found

    def restore(self, found: Iterable[Advice], keep: Callable[[Advice], bool]) -> list[Advice]:
        """At the start, before any analysis: each listed issue created again — but one whose
        input ``keep`` says is no longer picked, which goes, and a fixable one Home Assistant no
        longer holds (its fix flow ended it). An advice issue of this entry the list does not
        hold — the store lost, or one of an earlier shape — goes; an earlier version's issue not
        persistent is left, inactive, for its rule to raise again with its "Ignore". Returns the
        ones kept, for their rules to go on."""
        registry = ir.async_get(self._hass)
        listed = {advice.issue_id(self._entry_id): advice for advice in found}
        retired = retired_issue_ids(self._entry_id, ADVICE_KINDS, OLD_KEYS)
        for (domain, issue_id), issue in list(registry.issues.items()):
            if domain != DOMAIN or issue_id in listed:
                continue
            if issue_id in retired or (
                issue.is_persistent
                and advice_key_of(issue_id, self._entry_id, ADVICE_KINDS) is not None
            ):
                ir.async_delete_issue(self._hass, DOMAIN, issue_id)
        kept: list[Advice] = []
        for issue_id, advice in listed.items():
            if not keep(advice):
                ir.async_delete_issue(self._hass, DOMAIN, issue_id)
                self._dirty = True
                continue
            if advice.fixable and registry.async_get_issue(DOMAIN, issue_id) is None:
                self._dirty = True
                continue
            self._create(issue_id, advice)
            kept.append(advice)
        self._raised = {advice.issue_id(self._entry_id): advice for advice in kept}
        self._restored = True
        if self._dirty:
            self._schedule(0.0)
        return kept

    def raised(self, key: str) -> dict[str | None, Advice]:
        """The issues of one kind raised now, by subject (``None`` for one issue per entry)."""
        return {advice.subject: advice for advice in self._raised.values() if advice.key == key}

    def get(self, key: str, subject: str | None = None) -> Advice | None:
        return self._raised.get(advice_issue_id(key, self._entry_id, subject))

    def show(self, advice: Advice) -> None:
        """Raise ``advice``, or bring it up to date: written to Home Assistant only when what it
        shows changes — its wording too, in place under the same ID, so Home Assistant keeps the
        user's "Ignore" (review of I24, finding 2)."""
        if self._stopped:
            return
        issue_id = advice.issue_id(self._entry_id)
        was = self._raised.get(issue_id)
        if was == advice:
            return
        if was is None or was.shown() != advice.shown():
            self._create(issue_id, advice)
            delay = 0.0
        else:
            delay = STATE_SAVE_DELAY_S  # its rule's state alone
        self._raised[issue_id] = advice
        self._changed(delay)

    def drop(self, key: str, subject: str | None = None) -> None:
        """The issue's cause is judged gone: deleted with its "Ignore" — also one this run did
        not raise, as an earlier version's left inactive, so the cause coming back is shown
        again. Its rule calls it only on that judgement, never while it cannot tell."""
        if self._stopped:
            return
        issue_id = advice_issue_id(key, self._entry_id, subject)
        ir.async_delete_issue(self._hass, DOMAIN, issue_id)
        if self._raised.pop(issue_id, None) is not None:
            self._changed(0.0)

    async def async_stop(self) -> None:
        """The run ends — an unload, a reload, a settings save: the list written now, and no
        issue deleted. The next run creates them again."""
        if self._stopped:
            return
        self._stopped = True
        if not (self._restored and self._dirty):
            return
        try:
            await self._store.async_save(self._data())
        except Exception:  # a full disk, say: the next start decides again from the analyses
            count_failed(self._hass, "advice")
            _LOGGER.warning("Could not write the advice issues raised", exc_info=True)

    def _create(self, issue_id: str, advice: Advice) -> None:
        # A fix flow reads the entry, and the one room, thermostat or sensor, from the data.
        data: dict[str, str | int | float | None] | None = None
        if advice.fixable:
            data = {"entry_id": self._entry_id}
            if advice.subject is not None:
                data["subject"] = advice.subject
        create_lasting_issue(
            self._hass,
            self._entry_id,
            issue_id,
            translation_key=advice.translation_key,
            placeholders=dict(advice.placeholders),
            fixable=advice.fixable,
            data=data,
        )

    def _data(self) -> dict[str, Any]:
        self._save_due = None
        self._dirty = False
        return stored_advice(self._raised.values())

    def _changed(self, delay: float) -> None:
        self._dirty = True
        if self._restored:
            self._schedule(delay)

    def _schedule(self, delay: float) -> None:
        """A delayed write, scheduled only when it comes sooner than the one pending: the
        store's own timer starts again with each call."""
        due = dt_util.utcnow().timestamp() + delay
        if self._save_due is None or due < self._save_due:
            self._save_due = due
            self._store.async_delay_save(self._data, delay)
