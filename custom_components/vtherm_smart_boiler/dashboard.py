"""The plugin in the VTherm Dashboard (``docs/en/development/plans/plan-vd-vtherm-dashboard.md``,
VD1): the dashboard VT's configuration and supervision moved to (VT 11.0.0) shows the plugin's
own widgets and pages, for those who use it. The dashboard is never required — it is only an
after-dependency, set up first where it is installed — and nothing here reaches heating: the
plugin only tells VT's API (``register_ui_plugin``, ``vtherm_api`` 0.11.0 on) where the module
that declares its contributions is served.

Where the dashboard is loaded, the API exists and can take a plugin, and Home Assistant's
frontend serves the plugin's files, the plugin is declared once in the entry's run, under its
own domain, with the dashboard versions it was built for (decision 4: the whole 0.x line, its
pre-releases included). A dashboard set up while the entry runs — installed, then added — gets
it as it loads. The unload withdraws it, from the API it was declared to. Without the dashboard
nothing happens and nothing is logged. ``vtherm_api>=0.9.0`` stays the requirement: the
capability is detected, and the dashboard's own requirement brings it wherever the dashboard is.

The API's registry takes the same declaration again as a no-op and refuses the same identifier
declared otherwise with a ``ValueError`` (``vtherm_api`` 0.14.1, ``VThermAPI.register_ui_plugin``):
a refusal — or any error of the API — is logged once in Home Assistant's run and never raised;
a declaration the plugin did not make is never withdrawn.

The module's address (``panel.DASHBOARD_MODULE``) carries its own version, so a browser never
keeps an old copy, and the version of the page's module: the dashboard's module imports the page's
module by the very address the cards load on every page (``panel.async_add_cards``), so the
browser runs it once and the plugin's elements are defined once (plan, "Two copies of our
elements").
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.const import EVENT_COMPONENT_LOADED
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback

from . import feature_manager, panel
from .const import DOMAIN
from .failed_reads import count_failed

_LOGGER = logging.getLogger(__name__)

PLUGIN_ID = DOMAIN
DASHBOARD_DOMAIN = "vtherm_dashboard"
# Decision 4: the whole 0.x line; "-0" lets its pre-releases in (">=0.3" refuses 0.3.0-beta1).
DASHBOARD_VERSIONS = ">=0.3.0-0,<1.0"
_DATA = f"{DOMAIN}_dashboard"  # what lasts the whole run of Home Assistant


def _api(hass: HomeAssistant) -> Any | None:
    """VT's API where it can take a dashboard plugin, else ``None``. Never raises."""
    api = feature_manager.existing_api(hass)
    if api is None:
        return None
    try:
        able = callable(getattr(api, "register_ui_plugin", None))
    except Exception:  # an API that cannot even say: as without the method
        count_failed(hass, "page")
        _LOGGER.debug("VT's API could not be asked for the dashboard's plugins", exc_info=True)
        return None
    if not able:
        _LOGGER.debug("VT's API takes no dashboard plugin (vtherm_api older than 0.11.0)")
        return None
    return api


async def async_module_url(hass: HomeAssistant) -> str:
    """The dashboard module's address on the plugin's own path: its own version, and the
    version of the page's module it imports — the one the cards load. Serves the files first,
    once per run (``panel.async_serve``)."""
    await panel.async_serve(hass)
    page = panel.served_version(hass)
    own = await hass.async_add_executor_job(panel.module_version, panel.DASHBOARD_MODULE)
    return f"{panel.STATIC_URL}/{panel.DASHBOARD_MODULE}?v={own}&panel={page}"


class DashboardPlugin:
    """The plugin's declaration to the dashboard for one run of the entry."""

    def __init__(self, hass: HomeAssistant, url: str) -> None:
        self._hass = hass
        self._url = url
        self._api: Any | None = None  # the API it was declared to
        self._unsub: CALLBACK_TYPE | None = None
        self._shared: dict[str, Any] = hass.data.setdefault(_DATA, {"logged": False})

    def start(self) -> None:
        if not self._declare():
            self._unsub = self._hass.bus.async_listen(EVENT_COMPONENT_LOADED, self._on_loaded)

    @callback
    def _on_loaded(self, event: Event) -> None:
        if event.data.get("component") == DASHBOARD_DOMAIN and self._declare() and self._unsub:
            self._unsub()
            self._unsub = None

    def _declare(self) -> bool:
        """Declared where the dashboard is loaded and the API takes it; ``False`` only while the
        dashboard is not loaded — its loading is awaited then."""
        if DASHBOARD_DOMAIN not in self._hass.config.components:
            return False
        api = _api(self._hass)
        if api is None:
            return True
        try:
            api.register_ui_plugin(PLUGIN_ID, self._url, DASHBOARD_VERSIONS)
        except Exception as err:
            if self._shared["logged"]:
                _LOGGER.debug("The VTherm Dashboard's plugin was refused again: %s", err)
            elif isinstance(err, ValueError):
                _LOGGER.warning(
                    "The VTherm Dashboard's plugin is not shown: VT's API already has another "
                    "plugin named %s (%s)",
                    PLUGIN_ID,
                    err,
                )
            else:
                count_failed(self._hass, "page")
                _LOGGER.warning("Could not declare the VTherm Dashboard's plugin", exc_info=True)
            self._shared["logged"] = True
            return True
        self._api = api
        return True

    @callback
    def stop(self) -> None:
        """The entry unloads: nothing awaited any more, and the declaration withdrawn from the
        API it was made to — never one the plugin did not make."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        api, self._api = self._api, None
        if api is None:
            return
        try:
            unregister = getattr(api, "unregister_ui_plugin", None)
            if callable(unregister):
                unregister(PLUGIN_ID)
        except Exception:
            count_failed(self._hass, "page")
            _LOGGER.debug("Could not withdraw the VTherm Dashboard's plugin", exc_info=True)


async def async_start(hass: HomeAssistant) -> CALLBACK_TYPE | None:
    """At the end of the entry's setup: the plugin declared, or awaited by the dashboard's
    loading; the stop to run at the unload, or ``None`` where Home Assistant's frontend does not
    run (nothing serves the module then)."""
    if not panel.frontend_running(hass):
        return None
    plugin = DashboardPlugin(hass, await async_module_url(hass))
    plugin.start()
    return plugin.stop
