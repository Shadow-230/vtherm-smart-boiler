"""The Boiler page in Home Assistant's sidebar, and its parts as cards
(``docs/en/development/plans/plan-0.2-i10.md``).

The plugin serves its built page from ``frontend/`` and puts it in the sidebar for every user;
the switch "Boiler page in the sidebar" takes it away and puts it back. While the entry runs, the
same module is loaded on every page of Home Assistant, so its cards are in the card picker
(I10.8); it goes when the entry unloads. The sidebar's title is a
plain string, so it is read here from the page's own translations, in Home Assistant's language.
Without Home Assistant's frontend running — a minimal setup, the tests — nothing is registered,
and nothing else depends on it: the page only shows what the plugin already exposes.

I14.22 (the owner, 2026-11-30): the page's title, its icon and whether only administrators see
it are the plugin's settings, given to the registration itself — ``panel_custom``'s own
``sidebar_title``, ``sidebar_icon`` and ``require_admin``, in Home Assistant 2026.10.4 as in
2026.11 — and a save applies them at once by registering the page again, as a start does. Home
Assistant's Dashboards page lists only its own panels and the dashboards users make, so it
cannot list this one. Overrides an administrator stored for the page through Home Assistant's
``frontend/update_panel`` are Home Assistant's own and win over these, key by key.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN, SIDEBAR, SIDEBAR_ADMINS_ONLY, SIDEBAR_ICON, SIDEBAR_TITLE

_LOGGER = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).parent / "frontend"
TRANSLATIONS_DIR = FRONTEND_DIR / "translations"
PANEL_MODULE = "vtherm-smart-boiler-panel.js"
PANEL_ELEMENT = "vtherm-smart-boiler-panel"  # the custom element the module defines
PANEL_URL_PATH = "vtherm-smart-boiler"  # the page's address: /vtherm-smart-boiler
PANEL_ICON = "mdi:water-boiler"
STATIC_URL = f"/{DOMAIN}_frontend"
FALLBACK_TITLE = "Boiler"  # only where no translation file can be read
_DATA = f"{DOMAIN}_panel"


@dataclass(frozen=True)
class PageSettings:
    """The page's sidebar settings as stored (I14.22): ``title`` ``None`` for the translated
    default name."""

    title: str | None = None
    icon: str = PANEL_ICON
    admins_only: bool = False


def page_settings(options: Mapping[str, Any]) -> PageSettings:
    """The sidebar settings in ``options``; each one missing, empty or of another shape — a
    hand edit, say — reads as its default: today's page, for everyone."""
    stored = options.get(SIDEBAR)
    if not isinstance(stored, Mapping):
        return PageSettings()
    title, icon = stored.get(SIDEBAR_TITLE), stored.get(SIDEBAR_ICON)
    return PageSettings(
        title=title.strip() if isinstance(title, str) and title.strip() else None,
        icon=icon.strip() if isinstance(icon, str) and icon.strip() else PANEL_ICON,
        admins_only=stored.get(SIDEBAR_ADMINS_ONLY) is True,
    )


def frontend_running(hass: HomeAssistant) -> bool:
    """Whether Home Assistant's frontend and HTTP server are up to take a page."""
    return "frontend" in hass.config.components and getattr(hass, "http", None) is not None


def sidebar_title(language: str) -> str:
    """The page's name in the sidebar in ``language`` ("pt-BR" falls back to "pt"), else in
    English. Reads files: run it in the executor."""
    for code in dict.fromkeys((language, language.split("-")[0], "en")):
        path = TRANSLATIONS_DIR / f"{code}.json"
        try:
            texts: Any = json.loads(path.read_text(encoding="utf-8"))
        except OSError, ValueError:
            continue
        title = texts.get("panel", {}).get("title") if isinstance(texts, dict) else None
        if isinstance(title, str) and title.strip():
            return title
    return FALLBACK_TITLE


def module_version() -> str:
    """A short digest of the built page: its address changes with its content, so a browser
    never keeps an old copy after an update. Reads the file: run it in the executor."""
    try:
        return hashlib.sha256((FRONTEND_DIR / PANEL_MODULE).read_bytes()).hexdigest()[:12]
    except OSError:
        return "missing"


async def _async_serve(hass: HomeAssistant) -> str:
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
    return f"{STATIC_URL}/{PANEL_MODULE}?v={version}"


async def async_show_panel(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Put the page in the sidebar with the entry's sidebar settings — by default for every
    user, under its translated name; ``False`` where the frontend is not running. A page already
    there is replaced in one step: nothing awaits between taking the old registration away and
    making the new one, so a user on the page stays on it (F17)."""
    if not frontend_running(hass):
        _LOGGER.debug("Home Assistant's frontend is not running: no Boiler page")
        return False
    from homeassistant.components import frontend, panel_custom

    settings = page_settings(entry.options)
    module_url = await _async_serve(hass)
    title = settings.title or await hass.async_add_executor_job(sidebar_title, hass.config.language)
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_ELEMENT,
        sidebar_title=title,
        sidebar_icon=settings.icon,
        module_url=module_url,
        # Off by default: everyone sees it; changes in it are an administrator's.
        require_admin=settings.admins_only,
        config={"entry_id": entry.entry_id},
    )
    hass.data.setdefault(_DATA, {})["shown"] = settings
    return True


async def async_apply_page_settings(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """A save changed the options without a reload (I14.22): the page, where it is in the
    sidebar, takes its new sidebar settings at once; ``True`` where it was registered again.
    A page the switch keeps out of the sidebar stays out: it takes them when shown."""
    shown = hass.data.get(_DATA, {}).get("shown")
    if shown is None or shown == page_settings(entry.options):
        return False
    return await async_show_panel(hass, entry)


@callback
def async_hide_panel(hass: HomeAssistant) -> None:
    """Take the page out of the sidebar; nothing where it is not there."""
    if not frontend_running(hass):
        return
    from homeassistant.components import frontend

    hass.data.get(_DATA, {}).pop("shown", None)
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)


async def async_add_cards(hass: HomeAssistant) -> bool:
    """Load the module on every page of Home Assistant, so the cards are in the card picker
    (I10.8); ``False`` where the frontend is not running. Its address follows its content: an
    older one, from before an update, is taken away first."""
    if not frontend_running(hass):
        return False
    from homeassistant.components import frontend

    url = await _async_serve(hass)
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
