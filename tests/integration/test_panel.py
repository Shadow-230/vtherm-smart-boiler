"""The Boiler page in the sidebar (``docs/en/development/plans/plan-0.2-i10.md``, I10.1): put
there for every user with its title in Home Assistant's language, taken away and put back by the
setting "Boiler page in the sidebar" in the options' "General" — at once and with no reload where
it is the only change (the owner, 2026-12-05: a switch on the plugin's device before) —, gone with
the entry, and nothing at all without Home Assistant's frontend. The switch's choice is kept at
the update, and the switch goes. Its cards (I10.8): the module loaded on every page of Home
Assistant while the entry runs, whatever the setting, and no longer once it unloads. The tests
have no frontend package, so its functions and the HTTP server are stand-ins here."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_CORE_CONFIG_UPDATE
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, mock_restore_cache

from custom_components.vtherm_smart_boiler.config_flow import SmartBoilerConfigFlow
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.panel import (
    FRONTEND_DIR,
    PANEL_ELEMENT,
    PANEL_ICON,
    PANEL_MODULE,
    PANEL_URL_PATH,
    STATIC_URL,
)

from .harness import FakeBoiler
from .test_setup import entry_for, setup

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

SWITCH_ID = "switch.boiler_page"  # the retired switch, as an earlier version registered it


@dataclass
class Frontend:
    register: AsyncMock
    remove: MagicMock
    serve: AsyncMock
    add_script: MagicMock
    remove_script: MagicMock


@pytest.fixture
def frontend(hass: HomeAssistant) -> Iterator[Frontend]:
    """Home Assistant's frontend as running: the HTTP server and the panel functions."""
    hass.config.components.add("frontend")
    hass.http = MagicMock()
    hass.http.async_register_static_paths = AsyncMock()
    with (
        patch("homeassistant.components.panel_custom.async_register_panel") as register,
        patch("homeassistant.components.frontend.async_remove_panel") as remove,
        patch("homeassistant.components.frontend.add_extra_js_url") as add_script,
        patch("homeassistant.components.frontend.remove_extra_js_url") as remove_script,
    ):
        yield Frontend(
            register, remove, hass.http.async_register_static_paths, add_script, remove_script
        )


def boiler_of(hass: HomeAssistant) -> FakeBoiler:
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    return boiler


def current_entry(hass: HomeAssistant, minor: int | None = None, **extra: Any) -> MockConfigEntry:
    """An entry stored by this version (or by ``minor``), with ``extra`` options."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options=dict(entry_for(boiler_of(hass)).options) | extra,
        version=1,
        minor_version=SmartBoilerConfigFlow.MINOR_VERSION if minor is None else minor,
    )


async def started(hass: HomeAssistant) -> MockConfigEntry:
    entry = entry_for(boiler_of(hass))
    await setup(hass, entry)
    return entry


async def answer_and_save(hass: HomeAssistant, form: dict[str, Any], answers: dict) -> None:
    menu = await hass.config_entries.options.async_configure(form["flow_id"], answers)
    assert menu["type"] is FlowResultType.MENU
    done = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "save"}
    )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)


async def general(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, Any]:
    """The options' "General", opened."""
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    assert menu["menu_options"][0] == "level"  # first on the menu (I15.4)
    return await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "level"}
    )


async def save_general(hass: HomeAssistant, entry: MockConfigEntry, **answers: Any) -> None:
    """The options' "General" answered as it shows, with ``answers``, and saved."""
    form = await general(hass, entry)
    shown = {"level": entry.options.get("level", "simple"), "restore_defaults": False}
    await answer_and_save(hass, form, shown | answers)


def registered(frontend: Frontend) -> tuple[str, str, bool]:
    kwargs = frontend.register.await_args.kwargs
    return kwargs["sidebar_title"], kwargs["sidebar_icon"], kwargs["require_admin"]


def offered(form: dict[str, Any]) -> bool:
    """What "General" offers for the page."""
    return bool(form["data_schema"]({"level": "simple"})["sidebar_page"])


async def test_the_page_is_in_the_sidebar_for_everyone(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    hass.config.language = "pl"
    entry = await started(hass)

    frontend.serve.assert_awaited_once()
    (served,) = frontend.serve.await_args.args[0]
    assert (served.url_path, served.path) == (STATIC_URL, str(FRONTEND_DIR))
    frontend.register.assert_awaited_once()
    kwargs = frontend.register.await_args.kwargs
    assert kwargs["frontend_url_path"] == PANEL_URL_PATH
    assert kwargs["webcomponent_name"] == PANEL_ELEMENT
    assert kwargs["sidebar_title"] == "Kocioł"  # Home Assistant's language
    assert kwargs["sidebar_icon"] == PANEL_ICON
    assert kwargs["require_admin"] is False
    assert kwargs["config"] == {"entry_id": entry.entry_id}
    # The address changes with the page's content: no browser keeps an old copy.
    assert kwargs["module_url"].startswith(f"{STATIC_URL}/{PANEL_MODULE}?v=")
    assert not kwargs["module_url"].endswith("?v=missing")
    # On by default — the update wrote it (minor version 32) —, and no switch for it any more.
    assert entry.options["sidebar_page"] is True
    domains = {
        e.domain for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    }
    assert "switch" not in domains


async def test_an_unknown_language_gets_the_english_title(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    hass.config.language = "de"
    await started(hass)
    assert frontend.register.await_args.kwargs["sidebar_title"] == "Boiler"


def language_listeners(hass: HomeAssistant) -> int:
    return hass.bus.async_listeners().get(EVENT_CORE_CONFIG_UPDATE, 0)


async def test_the_title_follows_home_assistants_language_at_once(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """The owner's decision of 2026-12-06: Home Assistant's frontend shows a custom page's title
    as given, so the title is in Home Assistant's own language (Settings → System → General), not
    each user's — and follows a change of it at once, with no reload: the page is put again
    under its new title in one step, a user on it staying there (F17). A change of anything else
    registers nothing."""
    hass.config.language = "en"
    entry = await started(hass)
    running = entry.runtime_data
    assert registered(frontend)[0] == "Boiler"
    frontend.register.reset_mock()
    frontend.remove.reset_mock()
    order = MagicMock()
    order.attach_mock(frontend.remove, "remove")
    order.attach_mock(frontend.register, "register")

    await hass.config.async_update(language="pl")
    await hass.async_block_till_done()
    assert registered(frontend) == ("Kocioł", PANEL_ICON, False)
    assert [call[0] for call in order.mock_calls] == ["remove", "register"]
    assert frontend.register.await_args.kwargs["config"] == {"entry_id": entry.entry_id}
    assert entry.runtime_data is running  # not reloaded

    frontend.register.reset_mock()
    await hass.config.async_update(location_name="Home", language="pl")  # the same language
    await hass.async_block_till_done()
    frontend.register.assert_not_awaited()
    await hass.config.async_update(language="en")
    await hass.async_block_till_done()
    assert registered(frontend)[0] == "Boiler"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_language_event_without_a_new_language_changes_nothing(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """Wrong or missing data in the event: the title is read from Home Assistant's own language,
    never from the event — an event naming no language, or a wrong one while the language stays,
    registers nothing; a language the page has no texts for gets the English title."""
    hass.config.language = "pl"
    entry = await started(hass)
    frontend.register.reset_mock()
    for data in ({}, {"language": None}, {"language": 5}, {"language": "en"}, {"time_zone": "x"}):
        hass.bus.async_fire(EVENT_CORE_CONFIG_UPDATE, data)
        await hass.async_block_till_done()
    frontend.register.assert_not_awaited()
    await hass.config.async_update(language="xx")
    await hass.async_block_till_done()
    assert registered(frontend)[0] == "Boiler"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_language_change_puts_no_page_set_off_in_the_sidebar(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """With "Boiler page in the sidebar" off, a language change puts no page there; shown again,
    the page takes the language then set."""
    hass.config.language = "en"
    entry = current_entry(hass, sidebar_page=False)
    await setup(hass, entry)
    await hass.config.async_update(language="pl")
    await hass.async_block_till_done()
    frontend.register.assert_not_awaited()
    await save_general(hass, entry, sidebar_page=True)
    assert registered(frontend)[0] == "Kocioł"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_the_unload_stops_following_the_language(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """The entry's listener goes with it: unloaded, a language change registers nothing; a
    reload leaves one listener, not two."""
    before = language_listeners(hass)
    entry = await started(hass)
    assert language_listeners(hass) == before + 1
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert language_listeners(hass) == before + 1
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert language_listeners(hass) == before
    frontend.register.reset_mock()
    await hass.config.async_update(language="pl")
    await hass.async_block_till_done()
    frontend.register.assert_not_awaited()


async def test_the_setting_alone_hides_and_shows_the_page_at_once(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """2026-12-05: "Boiler page in the sidebar" saved alone takes the page away and puts it back
    at once, with no reload — the run goes on, and control with it; "General" offers the choice
    saved; the files are served once, the cards left as they are."""
    entry = await started(hass)
    running = entry.runtime_data
    frontend.remove.reset_mock()

    assert offered(await general(hass, entry)) is True
    hass.config_entries.options.async_abort(
        next(iter(hass.config_entries.options.async_progress()))["flow_id"]
    )
    await save_general(hass, entry, sidebar_page=False)
    assert entry.options["sidebar_page"] is False
    frontend.remove.assert_called_once_with(hass, PANEL_URL_PATH, warn_if_unknown=False)
    assert frontend.register.await_count == 1
    assert entry.runtime_data is running  # not reloaded
    form = await general(hass, entry)
    assert offered(form) is False

    frontend.remove.reset_mock()
    await answer_and_save(hass, form, {"level": "simple", "sidebar_page": True})
    assert entry.options["sidebar_page"] is True
    assert frontend.register.await_count == 2
    assert registered(frontend) == ("Boiler", PANEL_ICON, False)
    assert entry.runtime_data is running
    frontend.serve.assert_awaited_once()  # the files are served once per run
    frontend.add_script.assert_called_once()  # the cards as they were


async def test_a_save_that_changes_nothing_of_the_page_registers_nothing(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """The level alone changed: no reload, and the page as it was."""
    entry = await started(hass)
    running = entry.runtime_data
    frontend.register.reset_mock()
    frontend.remove.reset_mock()
    await save_general(hass, entry, level="advanced")
    assert entry.options["level"] == "advanced"
    frontend.register.assert_not_awaited()
    frontend.remove.assert_not_called()
    assert entry.runtime_data is running


async def test_the_setting_with_another_change_reloads(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """Saved with any other change, the entry reloads as before, and its start puts the page as
    the setting says: hidden, it stays out of the sidebar through the reload and the next one;
    shown again, it comes back with its own name and icon."""
    entry = await started(hass)
    running = entry.runtime_data
    frontend.register.reset_mock()
    other = {"boiler_min_power": 5.0, "boiler_max_power": 25.0}
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "sidebar_page": False, "parameters": other}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    reloaded = entry.runtime_data
    assert reloaded is not running
    frontend.register.assert_not_awaited()
    frontend.remove.assert_called_with(hass, PANEL_URL_PATH, warn_if_unknown=False)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    frontend.register.assert_not_awaited()

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "sidebar_page": True, "parameters": {}}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data is not reloaded
    assert registered(frontend) == ("Boiler", PANEL_ICON, False)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_page_set_off_is_not_put_in_the_sidebar(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """Set off, the start puts no page in the sidebar — one a reload kept is taken away — and
    the cards are loaded all the same."""
    entry = current_entry(hass, sidebar_page=False)
    await setup(hass, entry)
    frontend.register.assert_not_awaited()
    frontend.remove.assert_called_once_with(hass, PANEL_URL_PATH, warn_if_unknown=False)
    frontend.serve.assert_awaited_once()  # for the cards, which do not follow the setting
    frontend.add_script.assert_called_once()


async def test_the_page_stays_through_a_reload(hass: HomeAssistant, frontend: Frontend) -> None:
    """J4 I10.10, F17: a reload — a settings save, the page's own curve save — must not take the
    page out of the sidebar while the user is on it (Home Assistant's frontend then throws them
    off it with an error). Nothing takes it away at the unload; the start registers it again in
    one step, its old registration replaced."""
    entry = await started(hass)
    frontend.remove.reset_mock()
    order = MagicMock()
    order.attach_mock(frontend.remove, "remove")
    order.attach_mock(frontend.register, "register")

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [call[0] for call in order.mock_calls] == ["remove", "register"]
    frontend.serve.assert_awaited_once()
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("how", ["disabled", "removed"])
async def test_the_page_goes_with_the_entry(
    hass: HomeAssistant, frontend: Frontend, how: str
) -> None:
    """The entry disabled or removed: the page leaves the sidebar."""
    from homeassistant.config_entries import ConfigEntryDisabler

    entry = await started(hass)
    frontend.remove.reset_mock()
    if how == "disabled":
        assert await hass.config_entries.async_set_disabled_by(
            entry.entry_id, ConfigEntryDisabler.USER
        )
    else:
        assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    frontend.remove.assert_called_with(hass, PANEL_URL_PATH, warn_if_unknown=False)


async def test_without_the_frontend_nothing_is_registered(hass: HomeAssistant) -> None:
    """A minimal setup without Home Assistant's frontend: the setting is saved, no page."""
    with (
        patch("homeassistant.components.panel_custom.async_register_panel") as register,
        patch("homeassistant.components.frontend.async_remove_panel") as remove,
        patch("homeassistant.components.frontend.add_extra_js_url") as add_script,
        patch("homeassistant.components.frontend.remove_extra_js_url") as remove_script,
    ):
        entry = await started(hass)
        running = entry.runtime_data
        await save_general(hass, entry, sidebar_page=False)
        await save_general(hass, entry, sidebar_page=True)
        assert entry.options["sidebar_page"] is True
        assert entry.runtime_data is running
        assert await hass.config_entries.async_unload(entry.entry_id)
    register.assert_not_called()
    remove.assert_not_called()
    add_script.assert_not_called()
    remove_script.assert_not_called()


async def test_the_cards_are_loaded_while_the_entry_runs(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """I10.8: the page's module on every page of Home Assistant, at its versioned address, so
    its cards are in the card picker; once per address across a reload; gone at unload."""
    entry = await started(hass)
    frontend.add_script.assert_called_once()
    (_hass, url) = frontend.add_script.call_args.args
    assert url == frontend.register.await_args.kwargs["module_url"]  # the page's own module
    assert url.startswith(f"{STATIC_URL}/{PANEL_MODULE}?v=")

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    frontend.remove_script.assert_called_once_with(hass, url)
    assert frontend.add_script.call_count == 2

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert frontend.remove_script.call_count == 2
    assert frontend.remove_script.call_args.args == (hass, url)


async def test_a_new_module_takes_the_place_of_the_old(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """After an update the module's address changes: the old one is taken away first."""
    from custom_components.vtherm_smart_boiler.panel import (
        async_add_cards,
        module_version,
        served_version,
    )

    await started(hass)
    assert served_version(hass) == module_version()  # the page served now, by its address
    (_hass, old) = frontend.add_script.call_args.args
    with patch("custom_components.vtherm_smart_boiler.panel.module_version", return_value="new"):
        assert await async_add_cards(hass)
        assert await async_add_cards(hass)  # the same address again: nothing to do
    frontend.remove_script.assert_called_once_with(hass, old)
    assert frontend.add_script.call_args.args == (hass, f"{STATIC_URL}/{PANEL_MODULE}?v=new")
    assert frontend.add_script.call_count == 2
    # The version served now: a page still open from before says to reload (the owner,
    # 2026-12-05).
    assert served_version(hass) == "new"


async def test_cards_that_cannot_be_loaded_stop_nothing(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """I10.10's scope check, gap 2 (b): the cards fail to load — a display's matter — and the
    entry runs all the same: the monitor, control, the page."""
    frontend.add_script.side_effect = RuntimeError("the cards cannot be loaded")
    entry = await started(hass)
    assert entry.state is ConfigEntryState.LOADED
    frontend.register.assert_awaited_once()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_page_that_cannot_be_put_in_place_stops_nothing(
    hass: HomeAssistant, frontend: Frontend, caplog: pytest.LogCaptureFixture
) -> None:
    """The page fails to register — a display's matter —: the entry runs all the same, its
    cards loaded, and a save of the setting alone is made, with no reload, the failure logged."""
    frontend.register.side_effect = RuntimeError("the page cannot be registered")
    entry = await started(hass)
    assert entry.state is ConfigEntryState.LOADED
    assert "The Boiler page could not be put in place" in caplog.text
    frontend.add_script.assert_called_once()
    running = entry.runtime_data
    await save_general(hass, entry, sidebar_page=False)  # not shown: nothing to take away
    await save_general(hass, entry, sidebar_page=True)
    assert "The Boiler page could not be shown or hidden" in caplog.text
    assert entry.options["sidebar_page"] is True
    assert entry.runtime_data is running
    assert await hass.config_entries.async_unload(entry.entry_id)


# --- I15.4: the page keeps its own name and icon (the owner's decision 7 of 2026-11-30) ---------


async def test_the_page_keeps_its_own_name_and_icon_for_everyone(
    hass: HomeAssistant, frontend: Frontend
) -> None:
    """Whoever wants another name, icon or order builds a dashboard from the plugin's cards:
    the page keeps its translated name and its icon, for every user — sidebar settings still
    stored (a hand edit after the migration that drops them) are read by nothing — and the
    options have no item for it."""
    stored = {"sidebar": {"title": "Heating", "icon": "mdi:fire", "admins_only": True}}
    entry = current_entry(hass, **stored)
    await setup(hass, entry)
    assert entry.options["sidebar"] == stored["sidebar"]  # kept as edited, read by nothing
    frontend.register.assert_awaited_once()
    assert registered(frontend) == ("Boiler", PANEL_ICON, False)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    assert "sidebar" not in menu["menu_options"]
    hass.config_entries.options.async_abort(menu["flow_id"])


# --- 2026-12-05: the switch's choice kept at the update ------------------------------------------


@pytest.mark.parametrize(
    ("switch", "now", "kept", "on"),
    [
        ("enabled", None, "on", True),
        ("enabled", None, "off", False),
        ("disabled", None, "on", False),
        (None, None, None, True),
        ("enabled", None, None, True),
        ("enabled", "off", None, False),
        ("enabled", "on", "off", True),
        ("enabled", "unavailable", "off", False),
    ],
    ids=[
        "last_on",
        "last_off",
        "disabled",
        "never_created",
        "nothing_kept",
        "known_off_now",
        "known_now_first",
        "placeholder_now",
    ],
)
async def test_the_switchs_choice_is_kept_at_the_update(
    hass: HomeAssistant,
    frontend: Frontend,
    switch: str | None,
    now: str | None,
    kept: str | None,
    on: bool,
) -> None:
    """Minor version 32: the setting takes the switch's last state — the one Home Assistant knows
    now, else the one it kept from the last run (a placeholder such as "unavailable" is no
    state) —: off where it was off or the switch is disabled, on otherwise, a switch never
    created too. The switch's registry entry goes at the setup, and the page follows the
    setting."""
    entry = current_entry(hass, minor=31)
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    if switch is not None:
        registry.async_get_or_create(
            "switch",
            DOMAIN,
            f"{entry.entry_id}_sidebar_page",
            suggested_object_id="boiler_page",
            config_entry=entry,
            disabled_by=er.RegistryEntryDisabler.USER if switch == "disabled" else None,
        )
    if kept is not None:
        mock_restore_cache(hass, [State(SWITCH_ID, kept)])
    if now is not None:
        hass.states.async_set(SWITCH_ID, now)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert entry.minor_version == 32
    assert entry.options["sidebar_page"] is on
    assert registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_sidebar_page") is None
    assert frontend.register.await_count == (1 if on else 0)


async def test_the_switchs_last_state_as_home_assistant_2026_10_keeps_it(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Home Assistant 2026.10 keeps the last states by entity ID, with no lookup of its own: the
    migration reads them there."""
    from homeassistant.helpers import restore_state

    from custom_components.vtherm_smart_boiler import async_migrate_entry

    entry = current_entry(hass, minor=31)
    entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "switch",
        DOMAIN,
        f"{entry.entry_id}_sidebar_page",
        suggested_object_id="boiler_page",
        config_entry=entry,
    )
    last = SimpleNamespace(state=State(SWITCH_ID, "off"))
    monkeypatch.setattr(
        restore_state, "async_get", lambda _hass: SimpleNamespace(last_states={SWITCH_ID: last})
    )
    assert await async_migrate_entry(hass, entry)
    assert (entry.minor_version, entry.options["sidebar_page"]) == (32, False)
