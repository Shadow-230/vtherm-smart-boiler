"""J4's fault injector: test only, for the dedicated test Home Assistant alone.

What the in-process acceptance tests make happen with patches and seeded stores, made to happen
in a real Home Assistant, so J4 can run those scenarios there too
(docs/en/development/plans/plan-0.2.md, J4):

- ``monitor``: the plugin's own monitor fails, or works again (answer I);
- ``restart_with_stores``: the plugin's entry stopped, its stores replaced or removed — what a
  crash, a lost or damaged file, or another version leaves — and started again (V1, answer K);
  with ``options`` and ``minor_version``, the entry as an earlier version stored it, so Home
  Assistant runs the plugin's migrations at the start, and with ``leftovers`` the entities such
  a version left in the entity registry (J4's upgrade scenarios, ``devenv/j4/upgrade.py``); the
  hot-water request's store too, so that J4's request scenarios start from no request of an
  earlier one, and the removed built-in "heat now" store, so that a start finds the return an
  earlier version still owed (``devenv/j4/tank.py``); the history's copy removed, so that the
  start reads the recorder in full, as an options save that changes what the history is read
  from does (T1, F29);
- ``restore_entry``: the options and minor version the entry had before the first such start,
  the leftovers made then removed, and started again;
- ``stored_entry``: the entry's version, minor version and options, as a response, read only;
- ``remove_options``: answers removed from a section of the plugin's options, as an entry made
  by an earlier version lacks them (answer K).

scripts/deploy_test.sh sends it to the test Home Assistant only; it is never part of the
plugin's release. It reaches into the plugin's coordinator, so it follows that code's names.
"""

from __future__ import annotations

import importlib
import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigEntryDisabler
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

DOMAIN = "j4_faults"
PLUGIN = "vtherm_smart_boiler"
CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)
# The stores of the plugin's entry, by name: the entry store, the control store, the store of
# the removed built-in "heat now" (I14.21; read once by a start since I22.4), the history's copy
# (I14.23) and the hot-water request's (I22.2).
STORES = {
    "main": "",
    "control": ".control",
    "heat_now": ".heat_now",
    "history": ".history",
    "hot_water_request": ".hot_water_request",
}
_LOGGER = logging.getLogger(__name__)


def _coordinator_class() -> Any:
    try:
        module = importlib.import_module(f"custom_components.{PLUGIN}.coordinator")
    except ImportError as err:
        raise ServiceValidationError("The plugin is not loaded") from err
    return module.SmartBoilerCoordinator


def _plain(value: Any) -> Any:
    """Stored options as plain dicts and lists, for a response or to be stored again."""
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def _plugin_entry(hass: HomeAssistant) -> ConfigEntry:
    entries = hass.config_entries.async_entries(PLUGIN)
    if len(entries) != 1:
        raise ServiceValidationError(f"Expected one entry of {PLUGIN}, found {len(entries)}")
    return entries[0]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """The services; nothing changes until one is called."""
    original: dict[str, Any] = {}

    async def monitor(call: ServiceCall) -> None:
        cls = _coordinator_class()
        if call.data["failing"]:
            if "compute" not in original:
                original["compute"] = cls._compute

                def broken(self: Any, now: float) -> Any:
                    raise RuntimeError("j4_faults: the monitor cannot compute (test only)")

                cls._compute = broken
            _LOGGER.warning("Test only: the plugin's monitor fails from now on")
        elif "compute" in original:
            cls._compute = original.pop("compute")
            _LOGGER.warning("Test only: the plugin's monitor works again")

    # The entry as it was before the first start as another version stored it, and the leftovers
    # made then: ``restore_entry`` puts it back.
    before: dict[str, Any] = {}

    def as_stored_before(entry: ConfigEntry, data: dict[str, Any]) -> None:
        """The entry's options and minor version as an earlier version stored them — the entry
        is stopped, so its migrations run when it starts — and the entities that version left
        in the registry."""
        if "options" not in data and "minor_version" not in data and not data.get("leftovers"):
            return
        before.setdefault("options", _plain(entry.options))
        before.setdefault("minor_version", entry.minor_version)
        hass.config_entries.async_update_entry(
            entry,
            options=data.get("options", entry.options),
            minor_version=data.get("minor_version", entry.minor_version),
        )
        registry = er.async_get(hass)
        for leftover in data.get("leftovers", []):
            made = registry.async_get_or_create(
                leftover["domain"],
                PLUGIN,
                f"{entry.entry_id}_{leftover['key']}",
                config_entry=entry,
                suggested_object_id=f"smart_boiler_{leftover['key']}",
            )
            before.setdefault("leftovers", []).append(made.entity_id)

    async def restart_with_stores(call: ServiceCall) -> None:
        entry = _plugin_entry(hass)
        await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
        # Whatever the stopped entry still had in flight — its last saves — ends first, so it
        # cannot write over the stores replaced below.
        await hass.async_block_till_done()
        as_stored_before(entry, dict(call.data))
        if "minor_version" in call.data:
            # W33: an earlier version's storage had no outdoor cut-off notice; the one the
            # deploy's own migration raised goes, so Y1 and Y2 see their migration raise it.
            ir.async_delete_issue(hass, entry.domain, f"outdoor_cutoff_on_{entry.entry_id}")
        for name, suffix in STORES.items():
            store = Store[Any](
                hass, call.data.get(f"{name}_version", 1), f"{PLUGIN}.{entry.entry_id}{suffix}"
            )
            if call.data.get(f"{name}_removed"):
                await store.async_remove()
            elif name in call.data:
                await store.async_save(call.data[name])
        _LOGGER.warning("Test only: the plugin starts on replaced stores: %s", sorted(call.data))
        await hass.config_entries.async_set_disabled_by(entry.entry_id, None)

    async def restore_entry(call: ServiceCall) -> None:
        entry = _plugin_entry(hass)
        if not before:
            return
        await hass.config_entries.async_set_disabled_by(entry.entry_id, ConfigEntryDisabler.USER)
        await hass.async_block_till_done()
        hass.config_entries.async_update_entry(
            entry, options=before["options"], minor_version=before["minor_version"]
        )
        registry = er.async_get(hass)
        for entity_id in before.get("leftovers", []):
            if registry.async_get(entity_id) is not None:
                registry.async_remove(entity_id)
        before.clear()
        # The one-time warning Y1 brings about (W18-D2 b): deleted, not ignored — an ignored issue
        # stays ignored at the next Y1 run, which would then not see it raised.
        ir.async_delete_issue(hass, entry.domain, f"modulation_cap_not_released_{entry.entry_id}")
        # W33: the upgrade's one-time notice that the outdoor cut-off is on (Y1, Y2), deleted
        # likewise, so the next Y1 or Y2 run sees it raised again rather than acknowledged.
        ir.async_delete_issue(hass, entry.domain, f"outdoor_cutoff_on_{entry.entry_id}")
        _LOGGER.warning("Test only: the plugin's entry restored as it was before")
        await hass.config_entries.async_set_disabled_by(entry.entry_id, None)

    async def stored_entry(call: ServiceCall) -> ServiceResponse:
        entry = _plugin_entry(hass)
        return {
            "version": entry.version,
            "minor_version": entry.minor_version,
            "options": _plain(entry.options),
        }

    async def remove_options(call: ServiceCall) -> None:
        entry = _plugin_entry(hass)
        section = call.data["section"]
        values = {
            k: v
            for k, v in (entry.options.get(section) or {}).items()
            if k not in call.data["keys"]
        }
        _LOGGER.warning(
            "Test only: %s removed from the plugin's %s options", call.data["keys"], section
        )
        hass.config_entries.async_update_entry(entry, options={**entry.options, section: values})
        await hass.config_entries.async_reload(entry.entry_id)

    hass.services.async_register(
        DOMAIN, "monitor", monitor, vol.Schema({vol.Required("failing"): cv.boolean})
    )
    store_fields: dict[Any, Any] = {}
    for name in STORES:
        store_fields[vol.Optional(name)] = dict
        store_fields[vol.Optional(f"{name}_version")] = vol.All(vol.Coerce(int), vol.Range(min=1))
        store_fields[vol.Optional(f"{name}_removed")] = cv.boolean
    store_fields[vol.Optional("options")] = dict
    store_fields[vol.Optional("minor_version")] = vol.All(vol.Coerce(int), vol.Range(min=1))
    store_fields[vol.Optional("leftovers")] = [
        vol.Schema({vol.Required("domain"): cv.string, vol.Required("key"): cv.string})
    ]
    hass.services.async_register(
        DOMAIN, "restart_with_stores", restart_with_stores, vol.Schema(store_fields)
    )
    hass.services.async_register(DOMAIN, "restore_entry", restore_entry, vol.Schema({}))
    hass.services.async_register(
        DOMAIN,
        "stored_entry",
        stored_entry,
        vol.Schema({}),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "remove_options",
        remove_options,
        vol.Schema({vol.Required("section"): cv.string, vol.Required("keys"): [cv.string]}),
    )
    return True
