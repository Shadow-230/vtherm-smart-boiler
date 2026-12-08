"""J4's scenario for the Boiler page in the sidebar (I14.22; I15.4, the owner's decision 7 of
2026-11-30: the page keeps its own name and icon; 2026-12-05: its switch became the setting
"Boiler page in the sidebar" in the options' "General"), on the gateway instance: with control
on, a save of that setting alone takes the page out of the sidebar and puts it back — as Home
Assistant lists its panels (``get_panels``) — with no reload of the entry and no hand-back; the
page keeps its own name and icon, for everyone.

Usage: HA_INSTANCE=1 scripts/env.sh python devenv/j4/sidebar.py P3
"""

from __future__ import annotations

import asyncio
import sys
import time
from typing import Any

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from run import SCENARIOS, Run, main
from walk import save_options

PANEL = "vtherm-smart-boiler"  # the page's address (the plugin's ``panel.PANEL_URL_PATH``)
TITLE = (
    "Smart Boiler"  # its name in every language (``panel.SIDEBAR_TITLE``; the owner, 2026-12-08)
)
ICON = "mdi:water-boiler"  # the page's own icon (the plugin's ``panel.PANEL_ICON``)
SETTING = "sidebar_page"  # "Boiler page in the sidebar" (the plugin's ``const.SIDEBAR_PAGE``)
# The options' "General", where the setting is: its menu item, with or without the note that
# hidden advanced settings are active.
GENERAL = ("level", "level_hidden")
SETTLE_S = 10.0  # the setting applies at once; a little for the frontend's event


async def panel(r: Run) -> dict[str, Any] | None:
    """The page as Home Assistant lists it to the frontend, or ``None`` where it is not there."""
    panels = await r.ha.ws_cmd({"type": "get_panels"})
    found = (panels or {}).get(PANEL)
    return found if isinstance(found, dict) else None


def shown(found: dict[str, Any] | None) -> tuple[Any, Any, Any]:
    """The page's title, icon and whether only administrators see it."""
    found = found or {}
    return found.get("title"), found.get("icon"), found.get("require_admin")


async def _saved(r: Run, on: bool, what: str) -> dict[str, Any] | None:
    """The setting saved ``on`` or off alone, as an administrator saves it, while control holds
    the boiler; the page as listed after, with what the save did to control checked: no reload,
    no hand-back."""
    t = time.time()
    entry = await r.ha.entry("vtherm_smart_boiler")
    await save_options(r.ha.rest, entry["entry_id"], {SETTING: on}, GENERAL, required=[SETTING])
    await r.ha.wait(SETTLE_S)
    kinds = await r.journal(t)
    r.check(
        not {"stopped", "started", "handed_back"} & set(kinds),
        f"{what}: no reload, no hand-back in the journal: {kinds}",
    )
    r.check(("setpoint", 0) not in r.cmds(t), f"{what}: nothing handed back: {r.cmds(t)}")
    r.check(
        await r.s("control") == "on" and await r.override(),
        f"{what}: control holds the boiler: {await r.s('control')}",
    )
    return await panel(r)


async def P3(r: Run):
    """The setting "Boiler page in the sidebar" saved alone takes the page out of the sidebar
    and puts it back with control on — as Home Assistant lists its panels (get_panels) — with no
    reload and no hand-back; the page keeps its own name, Smart Boiler, and icon, for everyone"""
    before = await panel(r)
    r.check(before is not None, f"the page is in the sidebar: {shown(before)}")
    r.check(
        shown(before) == (TITLE, ICON, False),
        f"named Smart Boiler, its own icon, for everyone: {shown(before)}",
    )
    await r.switch(True)
    await r.ha.wait(60)
    r.check(await r.override(), "control holds the boiler")
    try:
        hidden = await _saved(r, False, "hidden")
        r.check(hidden is None, f"the page out of the sidebar: {shown(hidden)}")
    finally:
        back = await _saved(r, True, "shown again")
        r.check(shown(back) == shown(before), f"the page as before: {shown(back)}")
        await r.switch(False)
        await r.ha.wait(10)


def _register() -> None:
    new = {f.__name__: f for f in (P3,)}
    taken = sorted(set(new) & set(SCENARIOS))
    if taken:  # another module's scenario of the same name would be replaced without a word
        raise RuntimeError(f"scenario names taken twice: {taken}")
    SCENARIOS.update(new)


_register()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
