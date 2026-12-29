"""J4's scenario DB1: the plugin in the real VTherm Dashboard of a test Home Assistant (the
owner's decision of 2026-12-09: the dashboard's tests belong on the test instances, in the J4 pack).
CI's browser tests (``docs/en/development/plans/plan-u-dashboard-ui.md``, T1 to T3) mount the plugin
with a fake Home Assistant; DB1 has the VTherm Dashboard installed on the instance — the deploy
sends none — mount it, on the real instance, in a real browser — F33's case: the host assigns its
whole props, ``language`` included, and a read-only property of the plugin's element throws.

Step by step:

1. The browser: Chromium must start on the machine that runs J4 (``vt_dashboard.mjs``, with the
   page's browser tests' ``launch``); else DB1 is not run, and says why.
2. Registration: the dashboard's entry is loaded (none at all: DB1 is not run — the deploy sends no
   dashboard, it is installed on the instance apart); ``vtherm_dashboard/get_ui_plugins`` lists the
   plugin once, installed and ready, its ``js_url`` the plugin's dashboard module with its version.
3. The commands the dashboard's widgets and pages send, each answer in the shape the plugin's
   frontend reads (``frontend/src/alarms.ts``, ``dashboard-room.ts``, ``settings.ts``): ``alarms``;
   ``zone`` for each of VT's thermostats as the dashboard lists them (by ``vt_entry_id``), every
   room of the plugin's installation a room there; ``settings``; and ``settings/save`` with
   "General" left unanswered — refused, asking for its fields, nothing saved, nothing reloaded.
4. Mounting, at 1280 px in English and at 390 px in Polish: the dashboard's Overview with the
   plugin's four widgets, the plugin's tab with its nine pages, each room's thermostat overview
   with "This room and the boiler", Configuration with the plugin's settings. In each view: the
   dashboard loaded the plugin, which declares every contribution DB1 knows (``CONTRIBUTIONS``) and
   no other; each expected contribution mounted with the host's props, drawn, showing no error;
   no "could not be shown", no error in the browser's console or the page.
5. The plugin's entry reloaded, only with control off: the dashboard lists the plugin again, and
   the widgets and the room's widget still mount. With control on it is left out and said so — a
   reload hands the boiler back, and DB1 never touches control.

What it needs on the machine that runs J4: Node.js (``scripts/bootstrap_node.sh``), the page's
packages (``npm ci`` in ``frontend/``) and the headless Chromium
(``scripts/bootstrap_browser.sh``), run through ``scripts/env.sh``. The browser reaches only the
instance's own address (``lib.URL``), signed in with its token (``lib.TOKEN``), both handed to the
script in its environment; a request to another address is refused and noted. It changes nothing
on the instance but the reload, made only with control off, and runs on an instance of any role,
as it finds it: the runner neither switches control off before it nor resets after it
(``LOOKS_ONLY``; on 2026-12-10 that switch-off cost a starts measurement its window).

Usage: HA_INSTANCE=N scripts/env.sh python devenv/j4/vt_dashboard.py DB1
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import time
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import lib
from run import ANY_ROLE, LOOKS_ONLY, SCENARIOS, NotRun, Run, main

PLUGIN = "vtherm_smart_boiler"
DASHBOARD = "vtherm_dashboard"
# The plugin's dashboard module as the plugin serves it (``panel.STATIC_URL``,
# ``panel.DASHBOARD_MODULE``); its address carries its version (``dashboard.async_module_url``).
MODULE_PATH = f"/{PLUGIN}_frontend/vtherm-smart-boiler-dashboard.js"
# What the plugin declares to the dashboard (``frontend/src/dashboard/``): its tab and the tab's
# pages in order, its four widgets on the Overview, the widget on each thermostat's overview and
# the entry in Configuration. ``tests/test_j4_dashboard.py`` holds these against those sources.
TAB = f"{PLUGIN}.tab"
PAGES = (
    "overview",
    "burner",
    "analyses",
    "use",
    "analyses_energy",
    "analyses_diagnostics",
    "journal",
    "status",
    "settings",
)
WIDGETS = tuple(f"{PLUGIN}.widget.{name}" for name in ("alarms", "boiler_now", "curve", "last_24h"))
CURVE_WIDGET = f"{PLUGIN}.widget.curve"  # only where control sets the water (``widgets.ts``)
ROOM_WIDGET = f"{PLUGIN}.widget.room"
SETTINGS = f"{PLUGIN}.settings"
CONTRIBUTIONS: dict[str, tuple[str, ...]] = {
    "top_tab": (TAB,),
    "tab_page": tuple(f"{TAB}.{page}" for page in PAGES),
    "global_widget": WIDGETS,
    "thermostat_widget": (ROOM_WIDGET,),
    "general_config": (SETTINGS,),
}
# The props each hook's element must get: those the dashboard SDK 0.3.1 declares
# (``HookPropsMap``), and ``language``, which the dashboard 0.3.1 passes on these three hooks
# though the SDK declares it nowhere — F33's case, which DB1 is there to exercise.
PROPS: dict[str, frozenset[str]] = {
    "tab_page": frozenset({"hass", "narrow", "language"}),
    "global_widget": frozenset({"hass", "narrow", "language"}),
    "thermostat_widget": frozenset({"hass", "narrow", "thermostatId", "language"}),
    "general_config": frozenset({"hass", "narrow", "values", "errors", "proposeChanges"}),
}
# The dashboard's panel (its ``const.PANEL_URL_PATH``) and its routes, as the browser tests open
# them (``frontend/e2e/dashboard.mjs``).
PANEL = "/vtherm"
THERMOSTAT_PAGE = "core.top.thermostats/{id}/core.page.thermostat_overview"
CONFIGURATION_PAGE = f"core.top.configuration/{SETTINGS}"
# The two windows: a desktop in English, a phone in Polish, whose longer words test the layout
# harder (``frontend/e2e/browser.mjs``, ``WIDTHS``).
WINDOWS = ((1280, "en"), (390, "pl"))
# What the plugin's frontend reads of each answer (``frontend/src/alarms.ts``, ``dashboard-room.ts``,
# ``settings.ts``).
ALARM_LEVELS = frozenset({"alarm", "warning"})
CHECK_STATES = frozenset({"ok", "problem", "unknown", "off", "not_set_up"})
SHORTFALL_WINDOWS = frozenset({"recent", "baseline"})
ROLES = frozenset({"room", "outside", "parent", "unknown"})
WINDOW_STATES = frozenset({"open", "warming_back", "closed"})
ITEM_STATES = frozenset({"ok", "missing", "off"})
STOP_KINDS = frozenset(
    {"errors", "warning", "more", "confirm", "refused", "not_offered", "aborted", "not_saved"}
)
GENERAL = "level"  # the settings' "General" (``settings_ws``: "level_hidden" is shown as it)
# The browser script and what it needs here.
SCRIPT = Path(__file__).with_name("vt_dashboard.mjs")
PLAYWRIGHT = lib.ROOT / "frontend" / "node_modules" / "playwright"
BROWSE_LIMIT_S = 1800.0  # 30 views at most 45 s each, and the browser's start
RELOAD_LIMIT_S = 120.0  # the plugin's entry loaded again after its reload
AFTER_RELOAD_S = 30.0  # its entities back, its widgets' condition holding again
SAVE_SETTLE_S = 5.0  # a reload a save set off would be in the journal by then


# --- the answers, as the plugin's frontend reads them (pure) -----------------------------------


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _str_or_none(value: Any) -> bool:
    return value is None or isinstance(value, str)


def _strings(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(one, str) for one in value)


def _short(value: Any) -> str:
    return repr(value)[:200]


def _shortfall(value: Any) -> bool:
    """I31.10: what a trend lacks — its window, the samples it has and needs, the recent
    window's hours."""
    return (
        isinstance(value, Mapping)
        and value.get("window") in SHORTFALL_WINDOWS
        and isinstance(value.get("samples"), int)
        and not isinstance(value.get("samples"), bool)
        and value["samples"] >= 0
        and isinstance(value.get("needed"), int)
        and not isinstance(value.get("needed"), bool)
        and value["needed"] > value["samples"]
        and (value.get("hours") is None or _number(value.get("hours")))
    )


def listing_problems(answer: Any) -> list[str]:
    """``vtherm_dashboard/get_ui_plugins``: the plugin listed once, installed and ready, its
    ``js_url`` the plugin's dashboard module on its own path, with its version."""
    plugins = answer.get("plugins") if isinstance(answer, Mapping) else None
    if not isinstance(plugins, list):
        return [f"no plugin list: {_short(answer)}"]
    ours = [p for p in plugins if isinstance(p, Mapping) and p.get("id") == PLUGIN]
    if not ours:
        listed = [p.get("id") for p in plugins if isinstance(p, Mapping)]
        return [f"{PLUGIN} is not listed: {listed}"]
    problems = [f"listed {len(ours)} times"] if len(ours) > 1 else []
    found = ours[0]
    if found.get("source") != "installed":
        problems.append(f"its source is {found.get('source')!r}, not installed")
    if found.get("state") != "ready":
        problems.append(
            f"its state is {found.get('state')!r} ({found.get('reason')!r}, "
            f"{_short(found.get('details'))}), not ready"
        )
    url = found.get("js_url")
    parts = urlsplit(url) if isinstance(url, str) else None
    if parts is None or parts.path != MODULE_PATH or not parse_qs(parts.query).get("v"):
        problems.append(f"its js_url is {url!r}, not {MODULE_PATH} with its version")
    return problems


def alarms_problems(answer: Any) -> list[str]:
    """``alarms``: the alarms on now, those that cannot be judged and the check points, each with
    the parts the widgets read (``alarms.ts``, ``AlarmsView``)."""
    if not isinstance(answer, Mapping):
        return [f"not an object: {_short(answer)}"]
    problems = [
        f"no list {key!r}"
        for key in ("alarms", "unknown", "checks")
        if not isinstance(answer.get(key), list)
    ]
    if problems:
        return problems
    for alarm in answer["alarms"]:
        if not (
            isinstance(alarm, Mapping)
            and isinstance(alarm.get("key"), str)
            and alarm.get("level") in ALARM_LEVELS
            and all(_str_or_none(alarm.get(key)) for key in ("entity_id", "reason", "finding"))
            and all(alarm.get(key) is None or _number(alarm.get(key)) for key in ("limit", "since"))
            and (alarm.get("why") is None or isinstance(alarm.get("why"), Mapping))
        ):
            problems.append(f"an alarm: {_short(alarm)}")
    if not _strings(answer["unknown"]):
        problems.append(f"unknown: {_short(answer['unknown'])}")
    # I31.10: what each unknown trend lacks; a plugin from before has none.
    shortfalls = answer.get("shortfalls", {})
    if not (
        isinstance(shortfalls, Mapping)
        and all(key in answer["unknown"] and _shortfall(v) for key, v in shortfalls.items())
    ):
        problems.append(f"shortfalls: {_short(shortfalls)}")
    for check in answer["checks"]:
        if not (
            isinstance(check, Mapping)
            and isinstance(check.get("key"), str)
            and check.get("state") in CHECK_STATES
            and _strings(check.get("codes"))
            and (check.get("value") is None or _number(check.get("value")))
        ):
            problems.append(f"a check point: {_short(check)}")
    if not answer["checks"]:
        problems.append("no check point")
    return problems


def zone_problems(answer: Any) -> list[str]:
    """``zone``: one of VT's thermostats as the room widget reads it (``dashboard-room.ts``,
    ``ZoneAnswer``)."""
    if not isinstance(answer, Mapping):
        return [f"not an object: {_short(answer)}"]
    problems: list[str] = []
    if answer.get("role") not in ROLES:
        problems.append(f"role {answer.get('role')!r}")
    if not _str_or_none(answer.get("entity_id")):
        problems.append(f"entity_id {answer.get('entity_id')!r}")
    for key in ("calling", "critical"):
        if answer.get(key) is not None and not isinstance(answer.get(key), bool):
            problems.append(f"{key} {answer.get(key)!r}")
    circuits = answer.get("circuits")
    if not isinstance(circuits, list):
        problems.append(f"circuits {_short(circuits)}")
    else:
        problems += [
            f"a circuit: {_short(circuit)}"
            for circuit in circuits
            if not (
                isinstance(circuit, Mapping)
                and isinstance(circuit.get("id"), str)
                and isinstance(circuit.get("name"), str)
                and _str_or_none(circuit.get("control"))
                and (circuit.get("critical") is None or isinstance(circuit.get("critical"), bool))
            )
        ]
    if answer.get("deficit") is not None and not _number(answer.get("deficit")):
        problems.append(f"deficit {answer.get('deficit')!r}")
    if answer.get("window") is not None and answer.get("window") not in WINDOW_STATES:
        problems.append(f"window {answer.get('window')!r}")
    if not isinstance(answer.get("on_purpose"), bool):
        problems.append(f"on_purpose {answer.get('on_purpose')!r}")
    if not _strings(answer.get("children")):
        problems.append(f"children {_short(answer.get('children'))}")
    return problems


def room_problems(answer: Any, climate: Any, rooms: Iterable[str]) -> list[str]:
    """A thermostat of the plugin's installation is a room to the widget, by its climate; one
    the widget calls a room is one of the installation's."""
    if not isinstance(answer, Mapping):
        return []
    inside = climate in set(rooms)
    if inside and (answer.get("role") != "room" or answer.get("entity_id") != climate):
        return [
            f"{climate} is a room of the installation, the widget's {answer.get('role')!r} "
            f"({answer.get('entity_id')!r})"
        ]
    if not inside and answer.get("role") == "room":
        return [f"a room, not in the installation: {answer.get('entity_id')!r}"]
    return []


def form_problems(form: Any) -> list[str]:
    """A form of the options flow as the settings show it (``settings.ts``, ``SettingsForm``)."""
    if not isinstance(form, Mapping):
        return [f"a form: {_short(form)}"]
    problems = [
        f"a form's {key} {_short(form.get(key))}"
        for key in ("step_id", "title", "description", "token")
        if not isinstance(form.get(key), str)
    ]
    problems += [
        f"a form's {key} {_short(form.get(key))}"
        for key in ("values", "errors", "error_texts")
        if not isinstance(form.get(key), Mapping)
    ]
    fields = form.get("fields")
    if not isinstance(fields, list):
        return [*problems, f"a form's fields {_short(fields)}"]
    problems += [
        f"a field: {_short(field)}"
        for field in fields
        if not (
            isinstance(field, Mapping)
            and all(isinstance(field.get(key), str) for key in ("name", "label", "helper"))
        )
    ]
    return problems


def settings_problems(answer: Any) -> list[str]:
    """``settings``: the options flow's items with their forms, as the settings page and
    Configuration's entry read them (``settings.ts``, ``SettingsView``)."""
    if not isinstance(answer, Mapping):
        return [f"not an object: {_short(answer)}"]
    problems = [
        f"{key} {_short(answer.get(key))}"
        for key in ("entry_id", "title", "level", "stored_level")
        if not isinstance(answer.get(key), str)
    ]
    problems += [
        f"{key} {answer.get(key)!r}"
        for key in ("running", "hidden_advanced")
        if not isinstance(answer.get(key), bool)
    ]
    if not isinstance(answer.get("selectors"), Mapping):
        problems.append(f"selectors {_short(answer.get('selectors'))}")
    items = answer.get("items")
    if not isinstance(items, list) or not items:
        return [*problems, f"items {_short(items)}"]
    for item in items:
        if not (
            isinstance(item, Mapping)
            and isinstance(item.get("item"), str)
            and isinstance(item.get("label"), str)
            and item.get("state") in ITEM_STATES
            and isinstance(item.get("missing"), int)
            and isinstance(item.get("forms"), list)
        ):
            problems.append(f"an item: {_short(item)}")
            continue
        for form in item["forms"]:
            problems += [f"{item['item']}: {p}" for p in form_problems(form)]
    if GENERAL not in [i.get("item") for i in items if isinstance(i, Mapping)]:
        problems.append(f'no "General" ({GENERAL})')
    return problems


def unanswered(settings: Any) -> tuple[str, str] | None:
    """The item and form a save leaves unanswered: "General"'s, or the first with fields."""
    items = settings.get("items") if isinstance(settings, Mapping) else None
    found: list[tuple[str, str]] = []
    for item in items if isinstance(items, list) else []:
        forms = item.get("forms") if isinstance(item, Mapping) else None
        for form in forms if isinstance(forms, list) else []:
            if (
                isinstance(form, Mapping)
                and form.get("fields")
                and isinstance(form.get("step_id"), str)
            ):
                found.append((str(item.get("item")), form["step_id"]))
    general = [one for one in found if one[0] == GENERAL]
    return next(iter(general or found), None)


def save_problems(answer: Any, item: str, step: str) -> list[str]:
    """``settings/save`` with ``step`` of ``item`` unanswered: refused, nothing saved, the form
    shown for the user to answer (``settings.ts``, ``SaveAnswer``)."""
    if not isinstance(answer, Mapping):
        return [f"not an object: {_short(answer)}"]
    if answer.get("saved") is not False:
        return [f"saved: {answer.get('saved')!r}"]
    stop = answer.get("stop")
    if not isinstance(stop, Mapping) or stop.get("kind") not in STOP_KINDS:
        return [f"stop: {_short(stop)}"]
    problems: list[str] = []
    if (stop.get("kind"), stop.get("item")) != ("more", item):
        problems.append(
            f"stopped as {stop.get('kind')!r} at {stop.get('item')!r}, not more at {item!r}"
        )
    form = stop.get("form")
    problems += form_problems(form)
    if isinstance(form, Mapping) and form.get("step_id") != step:
        problems.append(f"the form {form.get('step_id')!r}, not {step!r}")
    return problems


# --- what the browser saw (pure) --------------------------------------------------------------


def hook_of(contribution: str) -> str | None:
    return next((hook for hook, ids in CONTRIBUTIONS.items() if contribution in ids), None)


def definition_problems(definition: Any) -> list[str]:
    """The plugin's definition as the dashboard's registry holds it: every contribution DB1
    knows, by hook, and no other."""
    if not isinstance(definition, Mapping):
        return [f"no definition of the plugin in the dashboard: {_short(definition)}"]
    problems: list[str] = []
    for hook in sorted(set(CONTRIBUTIONS) | set(definition)):
        declared = list(definition.get(hook) or [])
        known = list(CONTRIBUTIONS.get(hook, ()))
        if missing := [c for c in known if c not in declared]:
            problems.append(f"{hook} lacks {missing}")
        if unknown := [c for c in declared if c not in known]:
            problems.append(f"{hook} has {unknown}, which DB1 does not know")
    return problems


def view_problems(seen: Mapping[str, Any], expect: Sequence[str]) -> list[str]:
    """One view as the browser saw it: signed in, the dashboard's panel there, the plugin loaded
    by the dashboard; each expected contribution mounted with the host's props for its hook and
    drawn; no contribution failed or showing an error; no "could not be shown"; no error in the
    console or the page."""
    problems: list[str] = []
    if seen.get("problem"):
        problems.append(str(seen["problem"]))
    else:
        if seen.get("signed_in") is False:
            problems.append("not signed in: the token was refused")
        if not seen.get("panel"):
            problems.append("the dashboard's panel is not there")
        if seen.get("registered") is not True:
            problems.append("the dashboard did not load the plugin")
        mounted = {
            str(one.get("id")): one for one in seen.get("mounted") or [] if isinstance(one, Mapping)
        }
        for contribution in expect:
            one = mounted.get(contribution)
            if one is None:
                problems.append(f"{contribution} not mounted")
                continue
            if not one.get("failure") and not one.get("rendered"):
                problems.append(f"{contribution} drew nothing")
            wanted = PROPS.get(hook_of(contribution) or "", frozenset())
            if lacking := sorted(wanted - set(one.get("props") or [])):
                problems.append(f"{contribution}: the host's props lack {lacking}")
        if CURVE_WIDGET in mounted and CURVE_WIDGET not in expect:
            problems.append(f"{CURVE_WIDGET} mounted where it is not expected: no curve")
        for contribution, one in mounted.items():
            if one.get("failure"):
                problems.append(f"{contribution} could not be shown: {one['failure']}")
            if one.get("alerts"):
                problems.append(f"{contribution} shows an error: {one['alerts']}")
        problems += [f"the dashboard's issue: {issue}" for issue in seen.get("issues") or []]
        problems += [f'"could not be shown": {text}' for text in seen.get("texts") or []]
    problems += [str(error) for error in seen.get("errors") or []]
    return problems


def views_plan(
    rooms: Sequence[Mapping[str, Any]],
    windows: Iterable[tuple[int, str]] = WINDOWS,
    curve: bool = True,
) -> list[dict[str, Any]]:
    """The views opened, at each window: the Overview with the widgets, the tab's pages, each
    room's thermostat overview, Configuration's entry. ``rooms``: VT's thermostats the plugin
    knows as rooms, as the dashboard lists them (``id``, ``name``). ``curve``: whether the
    installation has a heating curve — without one its widget is not shown (W57)."""
    overview = [widget for widget in WIDGETS if curve or widget != CURVE_WIDGET]
    views: list[dict[str, Any]] = []
    for width, lang in windows:
        at = {"width": width, "lang": lang}
        views.append({"name": "the Overview", "path": PANEL, "expect": list(overview), **at})
        views += [
            {
                "name": f"the tab's {page}",
                "path": f"{PANEL}/{TAB}/{TAB}.{page}",
                "expect": [f"{TAB}.{page}"],
                **at,
            }
            for page in PAGES
        ]
        views += [
            {
                "name": f"{room.get('name') or room['id']}'s overview",
                "path": f"{PANEL}/{THERMOSTAT_PAGE.format(id=room['id'])}",
                "expect": [ROOM_WIDGET],
                **at,
            }
            for room in rooms
        ]
        views.append(
            {
                "name": "Configuration",
                "path": f"{PANEL}/{CONFIGURATION_PAGE}",
                "expect": [SETTINGS],
                **at,
            }
        )
    return views


# --- the browser ---------------------------------------------------------------------------


async def browse(plan: Mapping[str, Any]) -> dict[str, Any]:
    """The browser script run on ``plan``: its answer — ``{"browser": False, "why": ...}`` where
    it cannot run here. The instance's address and token go to it in its environment only."""
    node = shutil.which("node")
    if node is None:
        return {
            "browser": False,
            "why": "no Node.js here: scripts/bootstrap_node.sh, then run through scripts/env.sh",
        }
    if not PLAYWRIGHT.is_dir():
        return {
            "browser": False,
            "why": "no Playwright in frontend/node_modules: npm ci in frontend/",
        }
    # Node reads the browser script and its modules only now: they must still be the deployed
    # commit's, as they were when this run began (lib's check at import).
    changed = await asyncio.to_thread(lib.runner_changed)
    if changed is not None:
        raise RuntimeError(f"the runner's files changed since this run began: {changed}")
    env = {
        **os.environ,
        "J4_HA_URL": str(getattr(lib, "URL", "")),
        "J4_HA_TOKEN": str(getattr(lib, "TOKEN", "")),
    }
    proc = await asyncio.create_subprocess_exec(
        node,
        str(SCRIPT),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
    )
    try:
        out, err = await asyncio.wait_for(
            proc.communicate(json.dumps(plan).encode()), BROWSE_LIMIT_S
        )
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise RuntimeError(f"the browser did not finish within {BROWSE_LIMIT_S:g} s") from None
    lines = out.decode(errors="replace").strip().splitlines()
    if not lines:
        tail = err.decode(errors="replace").strip()[-300:]
        raise RuntimeError(f"the browser script answered nothing (exit {proc.returncode}): {tail}")
    found = json.loads(lines[-1])
    return (
        found
        if isinstance(found, dict)
        else {"browser": False, "why": f"its answer: {_short(found)}"}
    )


async def _views(r: Run, views: list[dict[str, Any]], when: str) -> None:
    """The views opened in the browser and each judged; the definition the dashboard holds,
    once."""
    seen = await browse({"plugin": PLUGIN, "views": views})
    if not seen.get("browser") or seen.get("problem"):
        r.check(False, f"{when}: the browser did not run: {seen.get('why') or seen.get('problem')}")
        return
    shown = {
        (v.get("name"), v.get("width")): v
        for v in seen.get("views") or []
        if isinstance(v, Mapping)
    }
    definition = next((v.get("definition") for v in shown.values() if v.get("definition")), None)
    problems = definition_problems(definition)
    r.check(
        not problems,
        f"{when}: the plugin declares every contribution: {problems or sorted(CONTRIBUTIONS)}",
    )
    for view in views:
        one = shown.get((view["name"], view["width"]))
        label = f"{when}: {view['name']} at {view['width']} px ({view['lang']})"
        if one is None:
            r.check(False, f"{label}: not opened")
            continue
        problems = view_problems(one, view["expect"])
        r.check(not problems, f"{label}: {problems or 'mounted, drawn, no error'}")
        if one.get("blocked"):
            r.note(f"{label}: requests to other addresses refused: {one['blocked'][:3]}")


# --- the scenario --------------------------------------------------------------------------


def reloads(kinds: Iterable[str]) -> Counter[str]:
    """The journal's stops and starts of the plugin's run, by kind."""
    return Counter(kind for kind in kinds if kind in ("stopped", "started"))


async def _ask(r: Run, kind: str, **fields: Any) -> Any:
    """A command's answer, or its refusal in words — for the checks to say."""
    try:
        return await r.ha.ws_cmd({"type": kind, **fields})
    except RuntimeError as err:
        return f"refused: {err}"


async def _dashboard_entry(r: Run) -> dict[str, Any] | None:
    _status, entries = await r.ha.rest("GET", "/api/config/config_entries/entry")
    found = [e for e in entries or [] if isinstance(e, Mapping) and e.get("domain") == DASHBOARD]
    return dict(found[0]) if found else None


async def DB1(r: Run):
    """the plugin in the real VTherm Dashboard: the dashboard lists it, installed and ready; the
    commands its widgets send answer as its frontend reads them, a save left unanswered refused;
    every contribution mounted by the dashboard in a real browser at 1280 px and 390 px — the
    host's whole props, language included (F33) —, drawn, with no error; and, control off, again
    after a reload of the plugin's entry (the owner, 2026-12-09)"""

    def told(what: str, problems: list[str]) -> bool:
        return r.check(not problems, f"{what}: {problems or 'as the frontend reads it'}")

    probe = await browse({"probe": True})
    if not probe.get("browser"):
        raise NotRun(f"no browser on the machine that runs J4: {probe.get('why')}")
    entry = await _dashboard_entry(r)
    if entry is None:
        raise NotRun(
            "the VTherm Dashboard has no entry on this instance: deploy it with its entry first"
        )
    if not r.check(
        entry.get("state") == "loaded", f"the dashboard's entry loaded: {entry.get('state')!r}"
    ):
        return
    told(
        "the dashboard lists the plugin",
        listing_problems(await _ask(r, f"{DASHBOARD}/get_ui_plugins")),
    )

    # The commands the widgets and pages send.
    told("alarms", alarms_problems(await _ask(r, f"{PLUGIN}/alarms")))
    listed = await _ask(r, f"{DASHBOARD}/get_thermostats")
    found = listed.get("thermostats") if isinstance(listed, Mapping) else None
    found = found if isinstance(found, list) else []
    thermostats = [t for t in found if isinstance(t, Mapping) and isinstance(t.get("id"), str)]
    r.check(
        bool(thermostats),
        f"VT's thermostats as the dashboard lists them: {[t.get('name') for t in thermostats] or _short(listed)}",
    )
    installation = await _ask(r, f"{PLUGIN}/installation")
    circuits = installation.get("circuits") if isinstance(installation, Mapping) else None
    curve = isinstance(installation, Mapping) and bool(installation.get("curve"))
    zones = {
        str(zone.get("entity_id"))
        for circuit in circuits or []
        for zone in circuit.get("zones") or []
        if isinstance(zone, Mapping)
    }
    rooms: list[Mapping[str, Any]] = []
    for thermostat in thermostats:
        answer = await _ask(r, f"{PLUGIN}/zone", vt_entry_id=thermostat["id"])
        told(
            f"zone for {thermostat.get('name')}",
            zone_problems(answer)
            + room_problems(answer, thermostat.get("climate_entity_id"), zones),
        )
        if isinstance(answer, Mapping) and answer.get("role") == "room":
            rooms.append(thermostat)
    r.check(bool(rooms), f"a room to show the room's widget on: {[t.get('name') for t in rooms]}")
    settings = await _ask(r, f"{PLUGIN}/settings", language="en")
    told("settings", settings_problems(settings))
    target = unanswered(settings)
    if r.check(target is not None, f"a form for the save to leave unanswered: {target}"):
        assert target is not None
        item, step = target
        asked = time.time()
        before = reloads(await r.journal(asked))  # the journal's slack may reach a start before
        saved = await _ask(r, f"{PLUGIN}/settings/save", sections={item: {step: {}}}, language="en")
        told(
            f"settings/save with {item}'s form unanswered, refused",
            save_problems(saved, item, step),
        )
        await r.ha.wait(SAVE_SETTLE_S)
        after = reloads(await r.journal(asked))
        r.check(
            after == before,
            f"the refused save reloaded nothing: {after - before or 'no stop, no start'}",
        )

    # The contributions mounted by the real dashboard.
    await _views(r, views_plan(rooms, curve=curve), "mounted")

    # The plugin's entry reloaded: listed again, its widgets mounted again — only with control
    # off, as a reload hands the boiler back (a starts measurement running beside it).
    if await r.s("control") != "off":
        r.note(
            "the plugin's entry not reloaded: control is on, and a reload would hand the boiler back"
        )
        return
    plugin = await r.ha.entry(PLUGIN)
    await r.ha.rest("POST", f"/api/config/config_entries/entry/{plugin['entry_id']}/reload")

    async def loaded() -> bool:
        return (await r.ha.entry(PLUGIN)).get("state") == "loaded"

    back = await r.ha.until(loaded, RELOAD_LIMIT_S)
    if not r.check(back is not None, f"the plugin's entry loaded again after its reload: {back}"):
        return
    await r.ha.wait(AFTER_RELOAD_S)
    told(
        "after the reload, the dashboard lists the plugin again",
        listing_problems(await _ask(r, f"{DASHBOARD}/get_ui_plugins")),
    )
    again = [
        view
        for view in views_plan(rooms[:1], WINDOWS[:1], curve)
        if view["path"] == PANEL or ROOM_WIDGET in view["expect"]
    ]
    await _views(r, again, "after the reload")


def _register() -> None:
    new = {f.__name__: f for f in (DB1,)}
    taken = sorted(set(new) & set(SCENARIOS))
    if taken:  # another module's scenario of the same name would be replaced without a word
        raise RuntimeError(f"scenario names taken twice: {taken}")
    SCENARIOS.update(new)
    ANY_ROLE.update(new)
    LOOKS_ONLY.update(new)


_register()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
