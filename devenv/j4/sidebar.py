"""J4's scenario for the Boiler page's sidebar settings (I14.22, plan-0.2-i14.md), on the gateway
instance: saved with control on, the page takes its new title, icon and audience at once — read
back from Home Assistant's own list of panels (``get_panels``) — with no reload of the entry and
no hand-back; the defaults saved back the same way. The bench did not check it (J4 on qas
478f7da).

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
ITEM = ("sidebar",)  # the options' item "Boiler page in the sidebar"
SETTINGS = {"title": "J4 Boiler", "icon": "mdi:fire", "admins_only": True}
DEFAULTS = {"title": None, "icon": None, "admins_only": False}  # empty: the page's own
SETTLE_S = 10.0  # the save applies the settings at once; a little for the frontend's event


async def panel(r: Run) -> dict[str, Any] | None:
    """The page as Home Assistant lists it to the frontend, or ``None`` where it is not there."""
    panels = await r.ha.ws_cmd({"type": "get_panels"})
    found = (panels or {}).get(PANEL)
    return found if isinstance(found, dict) else None


def shown(found: dict[str, Any] | None) -> tuple[Any, Any, Any]:
    """The page's title, icon and whether only administrators see it."""
    found = found or {}
    return found.get("title"), found.get("icon"), found.get("require_admin")


async def _saved_without_a_reload(r: Run, entry_id: str, changes: dict[str, Any], what: str):
    """``changes`` saved in the sidebar item while control holds the boiler; the page as listed
    after, with what the save did to control checked: no reload, no hand-back."""
    t = time.time()
    await save_options(r.ha.rest, entry_id, changes, ITEM, required=list(changes))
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
    """I14.22: the Boiler page's sidebar settings saved with control on — the title, the icon
    and "administrators only" taken at once, as Home Assistant lists its panels (get_panels),
    with no reload and no hand-back; the defaults saved back the same way"""
    entry_id = (await r.ha.entry("vtherm_smart_boiler"))["entry_id"]
    before = await panel(r)
    r.check(before is not None, f"the page is in the sidebar: {shown(before)}")
    await r.switch(True)
    await r.ha.wait(60)
    r.check(await r.override(), "control holds the boiler")
    try:
        after = await _saved_without_a_reload(r, entry_id, SETTINGS, "saved")
        wanted = (SETTINGS["title"], SETTINGS["icon"], SETTINGS["admins_only"])
        r.check(shown(after) == wanted, f"the page as saved: {shown(after)}")
    finally:
        back = await _saved_without_a_reload(r, entry_id, DEFAULTS, "back to the defaults")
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
