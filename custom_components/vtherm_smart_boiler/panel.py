"""The Boiler page in Home Assistant's sidebar, and its parts as cards
(``docs/en/development/plans/plan-0.2-i10.md``).

The plugin serves its built page from ``frontend/`` and puts it in the sidebar for every user;
the setting "Boiler page in the sidebar", in the options' "General", takes it away and puts it
back — at once, with no reload. While the entry runs, the same module is loaded on every page of
Home Assistant, so its cards are in the card picker (I10.8), whatever the setting; it goes when
the entry unloads. The sidebar's title is a plain string, so it is read here from the page's own
translations, in Home Assistant's language. Home Assistant's frontend shows a custom page's title
as given — it translates only its own pages' titles —, so the title cannot follow each user's
profile: it follows Home Assistant's own language (Settings → System → General), and changes at
once when that language does (the owner's decision of 2026-12-06), while the page itself follows
the user's profile. Without Home Assistant's frontend running — a minimal setup, the tests —
nothing is registered, and nothing else depends on it: the page only shows what the plugin already
exposes.

I15.4 (the owner's decision 7 of 2026-11-30): the page keeps its translated name and its icon,
for every user. Whoever wants another name, icon or order builds a dashboard from the plugin's
cards, where all of that is Home Assistant's own; the order and hiding in the sidebar are Home
Assistant's anyway. Whether it is in the sidebar was a switch on the plugin's device until the
owner looked for it in the settings (2026-12-05): it is a setting of "General" now.
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_CORE_CONFIG_UPDATE
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback

from .const import DOMAIN, sidebar_page_on

_LOGGER = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).parent / "frontend"
TRANSLATIONS_DIR = FRONTEND_DIR / "translations"
PANEL_MODULE = "vtherm-smart-boiler-panel.js"
# The VTherm Dashboard's module (plan-vtherm-dashboard.md, VD2): served beside the page's, it
# imports the page's module and declares the plugin's contributions to the dashboard.
DASHBOARD_MODULE = "vtherm-smart-boiler-dashboard.js"
PANEL_ELEMENT = "vtherm-smart-boiler-panel"  # the custom element the module defines
PANEL_URL_PATH = "vtherm-smart-boiler"  # the page's address: /vtherm-smart-boiler
PANEL_ICON = "mdi:water-boiler"
STATIC_URL = f"/{DOMAIN}_frontend"
FALLBACK_TITLE = "Boiler"  # only where no translation file can be read
_DATA = f"{DOMAIN}_panel"


def frontend_running(hass: HomeAssistant) -> bool:
    """Whether Home Assistant's frontend and HTTP server are up to take a page."""
    return "frontend" in hass.config.components and getattr(hass, "http", None) is not None


def page_texts(language: str) -> dict[str, str]:
    """The page's texts in ``language`` ("pt-BR" falls back to "pt") by dotted key
    ("panel.title"), as the page looks them up; English where the language has no text, or only
    a blank one, or no file that can be read. The sidebar's title, and the AI assistants' tools
    (``plan-mcp.md``), say the plugin's codes in them. Reads files: run it in the executor."""
    found: dict[str, str] = {}
    for code in reversed(dict.fromkeys((language, language.split("-")[0], "en"))):
        try:
            texts: Any = json.loads((TRANSLATIONS_DIR / f"{code}.json").read_text("utf-8"))
        except OSError, ValueError:
            continue
        found.update(_flat(texts))
    return found


def _flat(texts: Any, prefix: str = "") -> dict[str, str]:
    """A tree of texts by dotted key; what is not a text, or only a blank one, left out."""
    if not isinstance(texts, dict):
        return {}
    found: dict[str, str] = {}
    for key, value in texts.items():
        if isinstance(value, dict):
            found.update(_flat(value, f"{prefix}{key}."))
        elif isinstance(value, str) and value.strip():
            found[f"{prefix}{key}"] = value
    return found


def sidebar_title(language: str) -> str:
    """The page's name in the sidebar in ``language`` ("pt-BR" falls back to "pt"), else in
    English (``page_texts``). Reads files: run it in the executor."""
    return page_texts(language).get("panel.title", FALLBACK_TITLE)


def module_version(module: str = PANEL_MODULE) -> str:
    """A short digest of a built module, the page's by default: its address changes with its
    content, so a browser never keeps an old copy after an update. Reads the file: run it in the
    executor."""
    try:
        return hashlib.sha256((FRONTEND_DIR / module).read_bytes()).hexdigest()[:12]
    except OSError:
        return "missing"


async def async_serve(hass: HomeAssistant) -> str:
    """Serve the built files, once per run of Home Assistant — it cannot be undone — and return
    the module's address, which changes with its content."""
    # Defined there; Home Assistant 2026.10 does not re-export it from the package yet.
    from homeassistant.components.http.server import StaticPathConfig

    data: dict[str, Any] = hass.data.setdefault(_DATA, {})
    if not data.get("served"):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(FRONTEND_DIR), cache_headers=True)]
        )
        data["served"] = True
    version = await hass.async_add_executor_job(module_version)
    data["version"] = version
    return f"{STATIC_URL}/{PANEL_MODULE}?v={version}"


def served_version(hass: HomeAssistant) -> str | None:
    """The version of the page this run serves, as its address carries it; ``None`` before it is
    served. A page still open from before an update runs an older one, and says so (the owner,
    2026-12-05)."""
    version = hass.data.get(_DATA, {}).get("version")
    return version if isinstance(version, str) else None


async def async_show_panel(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Put the page in the sidebar for every user, under its translated name and its icon;
    ``False`` where the frontend is not running. A page already there is replaced in one step:
    nothing awaits between taking the old registration away and making the new one, so a user
    on the page stays on it (F17)."""
    if not frontend_running(hass):
        _LOGGER.debug("Home Assistant's frontend is not running: no Boiler page")
        return False
    from homeassistant.components import frontend, panel_custom

    module_url = await async_serve(hass)
    title = await hass.async_add_executor_job(sidebar_title, hass.config.language)
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_ELEMENT,
        sidebar_title=title,
        sidebar_icon=PANEL_ICON,
        module_url=module_url,
        # Everyone sees it; changes in it are an administrator's.
        require_admin=False,
        config={"entry_id": entry.entry_id},
    )
    data: dict[str, Any] = hass.data.setdefault(_DATA, {})
    data["shown"] = True
    data["title"] = title
    return True


@callback
def async_hide_panel(hass: HomeAssistant) -> None:
    """Take the page out of the sidebar; nothing where it is not there."""
    if not frontend_running(hass):
        return
    from homeassistant.components import frontend

    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    hass.data.setdefault(_DATA, {})["shown"] = False


def panel_shown(hass: HomeAssistant) -> bool:
    """Whether this run put the page in the sidebar and has not taken it away since."""
    return hass.data.get(_DATA, {}).get("shown") is True


async def async_apply_setting(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The page as the setting "Boiler page in the sidebar" says, at setup: put there — one a
    reload kept replaced in one step (F17) — or taken away."""
    if sidebar_page_on(entry.options):
        await async_show_panel(hass, entry)
    else:
        async_hide_panel(hass)


async def async_setting_saved(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """A save that reloads nothing: the page shown or hidden at once where the setting changed;
    left as it is otherwise, so a user on it stays there."""
    if sidebar_page_on(entry.options) != panel_shown(hass):
        await async_apply_setting(hass, entry)


@callback
def async_follow_language(hass: HomeAssistant, entry: ConfigEntry) -> CALLBACK_TYPE:
    """The sidebar's title follows Home Assistant's language at once: a change of the core
    configuration that names the language, while the page is shown, puts it again under its title
    in that language — replaced in one step, so a user on it stays there (F17). Returns the
    listener's removal, for the unload."""

    @callback
    def _changed(event: Event) -> None:
        if "language" in event.data and panel_shown(hass) and sidebar_page_on(entry.options):
            entry.async_create_task(hass, _async_retitle(hass, entry), "Boiler page title")

    return hass.bus.async_listen(EVENT_CORE_CONFIG_UPDATE, _changed)


async def _async_retitle(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The page put again where its title in Home Assistant's language is not the one it has —
    a display's matter: failing, it leaves the page as it was."""
    try:
        title = await hass.async_add_executor_job(sidebar_title, hass.config.language)
        if not panel_shown(hass) or hass.data.get(_DATA, {}).get("title") == title:
            return
        await async_show_panel(hass, entry)
    except Exception:
        _LOGGER.exception("The Boiler page's title could not follow the language")


async def async_add_cards(hass: HomeAssistant) -> bool:
    """Load the module on every page of Home Assistant, so the cards are in the card picker
    (I10.8); ``False`` where the frontend is not running. Its address follows its content: an
    older one, from before an update, is taken away first."""
    if not frontend_running(hass):
        return False
    from homeassistant.components import frontend

    url = await async_serve(hass)
    data: dict[str, Any] = hass.data.setdefault(_DATA, {})
    old = data.get("cards")
    if old == url:
        return True
    if old is not None:
        frontend.remove_extra_js_url(hass, old)
    frontend.add_extra_js_url(hass, url)
    data["cards"] = url
    return True


@callback
def async_remove_cards(hass: HomeAssistant) -> None:
    """The entry unloads: the cards' module is no longer loaded on new pages."""
    url = hass.data.get(_DATA, {}).pop("cards", None)
    if url is None or not frontend_running(hass):
        return
    from homeassistant.components import frontend

    frontend.remove_extra_js_url(hass, url)
