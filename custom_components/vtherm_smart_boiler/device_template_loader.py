"""Device templates (``docs/en/development/plans/plan-t-device-templates-2.md``): the files that
ship in ``device_templates/``, read once per run and checked; a file that fails is told (T3).

Each file describes one device (``core.device_template``). The folder is read in an executor with
Home Assistant's own YAML loader; each file's fields are checked with Home Assistant's schemas
(probatio, voluptuous's successor) — their types, their words, and no field the format does not
have, so the water limits and the write guards can never be set from a file — then with the
rules in ``core``, and against the integrations Home Assistant knows: a route through a cloud
monitors only. A file that fails is not used, and a repair issue names it; so is one that gives a
key twice, as which value it meant is not known. Two files that give the same route are both left
out: which one is right is not known. A folder that holds no file, or fewer than the plugin ships —
the routes its English texts name; an update stopped halfway, say — raises a repair issue that
names the folder and the connections no file there gives (I19.10). One file kept elsewhere — the
documentation's annotated example, ``docs/en/specification/device-template.yaml`` — is read and
checked the same way (``load_template_file``); it is never a device.

Every route a checked file gives is a connection, whether or not the code names it (T10): the
setup's first panel offers it, an entry stores its id, and all it does comes from its file — a new
device is its file and its translated name. What a connection can do — its control modes, its boiler
class, its topologies and its write path — comes from its file (T4): the run's read puts it where
the forms, the options and control look it up (``control_config.use_device_files``), before any of
them does — at the setup, in the setup and options forms, and before an entry's migration. A route
no checked file gives — its file failed or is missing, two files give it, the read failed, or a
later version's route an entry stored — monitors only: control is neither offered nor started for
it, and a control that held the boiler hands it back. What the forms ask comes from the file too
(T5): the interface's own fields, the writable entity's write types, its hand-back default and its
ticks, the signals step's hint, and the entities the signals' panels suggest — a route no checked
file gives suggests none. So does the safety layer control runs with (T6): how heating stops, the
lowest lapsing setpoint, the hand-back and what confirms it — a route no checked file gives runs
with its write path's own, so a hand-back owed still goes out, and is judged, through the path the
boiler was taken with. So does the writing (T7): a gateway's commands, topic and payloads, and each
value's repeat — a route no checked file gives writes as its path's writer did before the files. And
the readings (T8): the topics heard for report times, how the gateway's own entities are told, their
zero rule and fault gate, and the "never repeats" warning — a connection no checked file gives keeps
the code's own readings, so the monitor's freshness and alarms do not go blind. What the user should
know about a device — its known limits — the Heating panel shows from the file, each a text of the
translations: a file that names a limit the English texts do not have is refused.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

# Home Assistant validates with probatio, voluptuous's successor (2026.9; typed from 2026.10).
import probatio as vol

from .const import DOMAIN
from .control_config import (
    ConnectionAbilities,
    abilities_from_file,
    use_device_files,
)
from .core import device_template as dt
from .failed_reads import count_failed
from .transport.entities import CLOUD_IOT_CLASSES

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

FOLDER = Path(__file__).parent / "device_templates"
# The English texts, the source every language copies (the key-parity test): a known limit's text
# is looked up there.
TEXTS = Path(__file__).parent / "translations" / "en.json"
SUFFIX = ".yaml"
# I24.2, live state: the device files as read in this run; told again at each start.
ISSUE = "device_template_invalid"
DATA_KEY = f"{DOMAIN}_device_templates"
LOCK_KEY = f"{DOMAIN}_device_templates_lock"
PROBLEM_LENGTH = 300  # what the repair issue shows of a problem
ID_NOT_FILE_NAME = "id_not_file_name"
LIMIT_WITHOUT_TEXT = "known_limit_without_text"
NOT_READ = "not_read"
# I19.10: a key one mapping of a file gives twice — Home Assistant's YAML loader keeps the last and
# only logs it, so which value the file meant is not known.
KEY_TWICE = "key_given_twice"
# I19.10: the folder holds no file, or fewer than the plugin ships — an update stopped halfway, say.
# The routes the plugin ships are those its English texts name (T10: a device is its file and its
# translated name).
MISSING_ISSUE = "device_templates_missing"
ROUTE_NAMES = "selector.connection.options"


def _number(value: Any) -> float:
    """A number as YAML gives it: never a boolean, never infinite."""
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise vol.Invalid("expected a number")
    return float(value)


def _whole(value: Any) -> int:
    """A whole number as YAML gives it: never a boolean — ``true`` is 1 to Python."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise vol.Invalid("expected a whole number")
    return value


def _route_id(value: Any) -> str:
    """A route's id as an entry stores it (T10): every id a file gives can be read back."""
    if not dt.is_route_id(value):
        raise vol.Invalid("expected a route's id")
    return str(value)


def _words(words: Collection[str]) -> Any:
    return vol.In(sorted(words))


def _list_of(validator: Any) -> Any:
    return vol.All([validator], vol.Unique())


_SLUG = vol.Match(r"^[a-z][a-z0-9_]*$")
_KEY = vol.Match(r"^[a-z0-9_]+(\.[a-z0-9_]+)+$")  # a translation key, never a text
# A choice's text in the translations' selectors: the signals step reads its hint from there (T5).
_CHOICE_KEY = vol.Match(r"^selector\.[a-z0-9_]+\.options\.[a-z0-9_]+$")
_SECONDS = vol.All(_number, vol.Range(min=1, max=86400))
_CELSIUS = vol.All(_number, vol.Range(min=0, max=100))
_TEXT = vol.All(str, vol.Length(min=1, max=200))

_SETPOINT = {
    vol.Required("write_type"): _words(dt.WRITE_TYPES),
    vol.Optional("fixed", default=False): bool,
    vol.Optional("expires_after_s"): _SECONDS,
    vol.Optional("repeat_every_s"): _SECONDS,
    vol.Optional("min_c"): _CELSIUS,
    vol.Optional("zero_releases", default=False): bool,
}
_CH = {
    vol.Required("off_method"): _words(dt.OFF_METHODS),
    vol.Optional("write_type"): _words(dt.WRITE_TYPES),
    vol.Optional("fixed", default=False): bool,
    vol.Optional("expires_after_s"): _SECONDS,
    vol.Optional("repeat_every_s"): _SECONDS,
    vol.Optional("off_setpoint_c"): _CELSIUS,
    vol.Optional("falls_back_s"): _SECONDS,
}
_HAND_BACK = {
    vol.Required("confirmed_by"): _words(dt.CONFIRMED_BY),
    vol.Optional("method"): _words(dt.HAND_BACK_METHODS),
    vol.Optional("timeout_s"): _SECONDS,
}
_DHW = {
    # Any word here: the rule in ``core`` refuses all but "none", and says so.
    vol.Required("write"): _SLUG,
    vol.Required("active_source"): _words(dt.DHW_ACTIVE_SOURCES),
    vol.Required("enable_kept_by"): vol.Any(
        _words(dt.DHW_ENABLE_KEPT_BY),
        {_words(dt.TOPOLOGIES): _words(dt.DHW_ENABLE_KEPT_BY)},
    ),
    vol.Required("flow_during_draw"): _words(dt.DHW_FLOW_DURING_DRAW),
    vol.Optional("signals", default=list): _list_of(_words(dt.DHW_SIGNALS)),
    vol.Optional("setpoint_control_stored", default="unknown"): _words(dt.DHW_SETPOINT_STORED),
}
_BEHAVIOUR = {
    vol.Optional("topologies", default=list): _list_of(_words(dt.TOPOLOGIES)),
    vol.Optional("setpoint"): _SETPOINT,
    vol.Optional("ch"): _CH,
    vol.Optional("hand_back"): _HAND_BACK,
    vol.Optional("on_ha_stop"): {
        vol.Required("effect"): _words(dt.HA_STOP_EFFECTS),
        vol.Optional("within_s"): _SECONDS,
    },
    vol.Optional("safety"): {
        # T5: a tick the writable entity's form has, each keeping control off until ticked.
        vol.Optional("must_confirm", default=list): _list_of(_words(dt.CONFIRMATIONS)),
        vol.Optional("known_limits", default=list): _list_of(_SLUG),
    },
    vol.Required("dhw"): _DHW,
    vol.Optional("fault_details"): {vol.Required("needs_indication"): bool},
}
_TRANSPORT = {
    vol.Required("type"): _words(dt.TRANSPORTS),
    vol.Optional("domain"): _SLUG,
    vol.Optional("setpoint_command"): _SLUG,
    vol.Optional("ch_command"): _SLUG,
    vol.Optional("command_topic"): _TEXT,
    vol.Optional("payloads"): {
        vol.Required("setpoint_decimals"): vol.All(_whole, vol.Range(min=0, max=2)),
        vol.Required("ch_on"): _TEXT,
        vol.Required("ch_off"): _TEXT,
    },
    vol.Optional("reachable_by", default="none"): _words(dt.REACHABLE_BY),
}
_READINGS = {
    vol.Required("report_mode"): _words(dt.REPORT_MODES),
    vol.Optional("report_every_s"): _SECONDS,
    vol.Optional("heartbeat_s"): _SECONDS,
    vol.Optional("zero_rule", default="none"): _words(dt.ZERO_RULES),
    vol.Optional("listen_prefix"): _TEXT,
    vol.Optional("listen"): {vol.Any(dt.EVERY_SIGNAL, _SLUG): vol.Any(_TEXT, [_TEXT])},
    vol.Optional("fields"): {_SLUG: _TEXT},  # I19.4: each signal's field on a JSON topic
    vol.Optional("repeat_warning"): {
        vol.Required("platform"): _SLUG,
        vol.Required("after_s"): _SECONDS,
    },
}
_SUGGEST = {
    vol.Optional("by", default=dt.NO_SUGGESTION): _words(dt.SUGGEST_BY),
    vol.Optional("keys"): {
        _SLUG: vol.Any(_SLUG, {vol.Required("domain"): _SLUG, vol.Required("key"): _TEXT})
    },
    vol.Optional("last_domains"): {_SLUG: _list_of(_SLUG)},
}
_ROUTE = {
    vol.Required("id"): vol.All(_SLUG, _route_id),
    vol.Optional("integration"): _SLUG,
    vol.Optional("link"): _words(dt.LINKS),
    vol.Required("verified"): _words(dt.VERIFIED),
    vol.Required("boiler_class"): _words(dt.BOILER_CLASSES),
    vol.Required("control_modes"): vol.All(_list_of(_words(dt.CONTROL_MODES)), vol.Length(min=1)),
    vol.Optional("setup_fields", default=list): _list_of(_words(dt.SETUP_FIELDS)),
    vol.Required("transport"): _TRANSPORT,
    vol.Optional("gateway_source", default="none"): _words(dt.GATEWAY_SOURCES),
    vol.Required("readings"): _READINGS,
    vol.Optional("suggest"): _SUGGEST,
    vol.Optional("texts"): {vol.Optional("hint"): _CHOICE_KEY},
}
# Every field the format has; anything else — a water limit, a guard — is refused.
TEMPLATE_SCHEMA = vol.Schema(
    {
        # A whole number: YAML's ``true`` is 1 to ``In``, never a version (I19.10).
        vol.Required("schema_version"): vol.All(_whole, vol.In([dt.SCHEMA_VERSION])),
        vol.Required("id"): _SLUG,
        vol.Required("name_key"): _KEY,
        vol.Required("protocol"): _words(dt.PROTOCOLS),
        vol.Required("behaviour"): _BEHAVIOUR,
        vol.Required("access"): vol.All([_ROUTE], vol.Length(min=1)),
    },
    extra=vol.PREVENT_EXTRA,
)


class TemplateError(Exception):
    """A file that fails its check: the reason, as the repair issue shows it."""


@dataclass(frozen=True, slots=True)
class BrokenFile:
    name: str  # the file's name in the folder
    problem: str


@dataclass(frozen=True, slots=True)
class MissingFiles:
    """The routes the plugin ships that no file in the folder gives (I19.10)."""

    folder: str  # the folder read, by its path
    routes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LoadedTemplates:
    """The files that passed, those that did not, and the routes no file there gives."""

    templates: tuple[dt.DeviceTemplate, ...] = ()
    broken: tuple[BrokenFile, ...] = ()
    missing: MissingFiles | None = None

    def route(self, route_id: str) -> tuple[dt.DeviceTemplate, Mapping[str, Any]] | None:
        """The device and route that give a connection; ``None`` where no checked file does."""
        for template in self.templates:
            route = template.route(route_id)
            if route is not None:
                return template, route
        return None

    def abilities(self) -> dict[str, ConnectionAbilities]:
        """What each connection can do, from the files that passed (T4), by each route's id —
        every route they give, whether or not the code names it (T10); a connection none of
        them gives is left out — it monitors only."""
        return {
            str(route["id"]): abilities_from_file(template.behaviour, route)
            for template in self.templates
            for route in template.routes
        }


# Nothing read: every connection monitors only.
NOTHING_READ = LoadedTemplates(broken=(BrokenFile(FOLDER.name, NOT_READ),))


def _named(texts: Path, key: str) -> frozenset[str]:
    """The names under ``key`` in the English ``texts``, each with a text; none where they
    cannot be read. It reads the disk: for the executor."""
    try:
        node: Any = json.loads(texts.read_text(encoding="utf-8"))
        for part in key.split("."):
            node = node[part]
    except OSError, ValueError, LookupError, TypeError:
        return frozenset()
    if not isinstance(node, Mapping):
        return frozenset()
    return frozenset(name for name, text in node.items() if isinstance(text, str) and text)


def limit_texts(texts: Path = TEXTS) -> frozenset[str]:
    """The known limits the English texts name (``dt.LIMIT_TEXTS``), each with a text. It reads
    the disk: for the executor. No limit where they cannot be read: every file that names one
    is then refused."""
    return _named(texts, dt.LIMIT_TEXTS)


def shipped_routes(texts: Path = TEXTS) -> frozenset[str]:
    """The routes the plugin ships: each has its name in the English texts (``ROUTE_NAMES``;
    T10). It reads the disk: for the executor. None where they cannot be read — then no file
    can be told missing."""
    return _named(texts, ROUTE_NAMES)


def _routes_in(data: Mapping[str, Any]) -> set[str]:
    """The routes a file gives by their ids, read whether or not it passes its check: a file
    that is there but fails is told by its own issue, not as missing."""
    access = data.get("access")
    if not isinstance(access, list):
        return set()
    return {
        route["id"]
        for route in access
        if isinstance(route, Mapping) and isinstance(route.get("id"), str)
    }


def keys_given_twice(text: str) -> list[str]:
    """Each key that one mapping of the YAML ``text`` gives twice, with its line, in the file's
    order (I19.10). Home Assistant's YAML loader keeps the last and only logs it; which value
    the file meant is not known, so the file is refused. The same key in two mappings is not
    twice. YAML that cannot be read raises ``TemplateError``."""
    # Home Assistant's own YAML library, read for its nodes: it ships no types.
    import yaml  # type: ignore[import-untyped]

    try:
        root = yaml.compose(text, Loader=yaml.SafeLoader)
    except yaml.YAMLError as err:
        raise TemplateError(str(err)) from err
    found: list[tuple[int, str]] = []
    visited: set[int] = set()
    todo: list[Any] = [root]
    while todo:
        node = todo.pop()
        if node is None or id(node) in visited:
            continue  # an empty file, or a node an alias gives again
        visited.add(id(node))
        if isinstance(node, yaml.MappingNode):
            keys: set[str] = set()
            for key, value in node.value:
                if isinstance(key, yaml.ScalarNode):
                    if key.value in keys:
                        found.append((int(key.start_mark.line) + 1, str(key.value)))
                    keys.add(key.value)
                todo.append(value)
        elif isinstance(node, yaml.SequenceNode):
            todo.extend(node.value)
    return [f"{key} (line {line})" for line, key in sorted(found)]


def check_template(
    data: object, name: str, limits: Collection[str] | None = None
) -> dt.DeviceTemplate:
    """A file's content, checked: its fields, then the rules; ``name`` is the file's name, which
    its ``id`` must match; each known limit it names needs its text among ``limits`` — by
    default the shipped English texts'."""
    try:
        checked = TEMPLATE_SCHEMA(data)
    except vol.Invalid as err:
        raise TemplateError(str(err)) from err
    found = dt.problems(checked)
    if f"{checked['id']}{SUFFIX}" != name:
        found.append(f"{ID_NOT_FILE_NAME}: id")
    named = (checked["behaviour"].get("safety") or {}).get("known_limits", ())
    if named:
        texts = limit_texts() if limits is None else limits
        found.extend(f"{LIMIT_WITHOUT_TEXT}: {limit}" for limit in named if limit not in texts)
    if found:
        raise TemplateError("; ".join(found))
    return dt.template_from(checked)


def load_templates(folder: Path = FOLDER, texts: Path = TEXTS) -> LoadedTemplates:
    """Every file in the folder, checked, in the order of their names — each known limit against
    the English ``texts``; a file that gives a key twice is refused. The routes the plugin ships
    (``shipped_routes``) that no file there gives are told missing: the folder emptied, or half
    emptied — an update stopped halfway, say. It reads the disk: for the executor."""
    from homeassistant.exceptions import HomeAssistantError
    from homeassistant.util.yaml import load_yaml_dict

    if not folder.is_dir():
        return LoadedTemplates(broken=(BrokenFile(folder.name, NOT_READ),))
    limits = limit_texts(texts)
    checked: list[dt.DeviceTemplate] = []
    broken: list[BrokenFile] = []
    given: set[str] = set()
    for path in sorted(folder.glob(f"*{SUFFIX}")):
        try:
            data = load_yaml_dict(path)
            given |= _routes_in(data)
            checked.append(_checked_file(path, data, path.name, limits))
        except (HomeAssistantError, OSError, TemplateError) as err:
            broken.append(BrokenFile(path.name, str(err) or NOT_READ))
    loaded = _without_clashes(checked, broken)
    missing = tuple(sorted(shipped_routes(texts) - given))
    return replace(loaded, missing=MissingFiles(str(folder), missing)) if missing else loaded


def load_template_file(
    path: Path, name: str | None = None, texts: Path = TEXTS
) -> dt.DeviceTemplate:
    """One device file, read and checked as the folder's files are: Home Assistant's YAML
    loader, no key given twice, its fields, then the rules — each known limit against the
    English ``texts``. ``name`` is the file's name in the folder, which its ``id`` must match: by
    default its own; a file kept elsewhere — the documentation's annotated example — names the
    one it would have there. A file that fails raises ``TemplateError``; one that cannot be read,
    Home Assistant's error or the system's. It reads the disk: for the executor."""
    from homeassistant.util.yaml import load_yaml_dict

    data = load_yaml_dict(path)
    return _checked_file(path, data, path.name if name is None else name, limit_texts(texts))


def _checked_file(
    path: Path, data: object, name: str, limits: Collection[str]
) -> dt.DeviceTemplate:
    """A file read from ``path`` as ``data``, checked under ``name``: a key given twice
    refuses it, then ``check_template``."""
    twice = keys_given_twice(path.read_text(encoding="utf-8"))
    if twice:
        raise TemplateError("; ".join(f"{KEY_TWICE}: {key}" for key in twice))
    return check_template(data, name, limits)


def _without_clashes(
    checked: Iterable[dt.DeviceTemplate], broken: Iterable[BrokenFile]
) -> LoadedTemplates:
    """Each route given once: files that give the same route are all left out."""
    templates = tuple(checked)
    counts = Counter(route for template in templates for route in template.route_ids)
    clashing = {route for route, count in counts.items() if count > 1}
    kept: list[dt.DeviceTemplate] = []
    told = list(broken)
    for template in templates:
        shared = sorted(clashing.intersection(template.route_ids))
        if shared:
            told.append(
                BrokenFile(
                    f"{template.id}{SUFFIX}", f"{dt.ROUTE_IDS_NOT_UNIQUE}: {', '.join(shared)}"
                )
            )
        else:
            kept.append(template)
    return LoadedTemplates(tuple(kept), tuple(sorted(told, key=lambda b: b.name)))


async def _async_cloud_routes(
    hass: HomeAssistant, templates: Iterable[dt.DeviceTemplate]
) -> dict[str, str]:
    """The templates with a route that controls through an integration whose manifest says it
    works through a cloud service, each with its problem. An integration Home Assistant does
    not know counts as local, as the entities' own check takes it."""
    from homeassistant.loader import async_get_integration

    found: dict[str, str] = {}
    for template in templates:
        for route in template.routes:
            domain = route.get("integration")
            if not domain or set(route["control_modes"]) == {dt.MONITOR}:
                continue
            try:
                integration = await async_get_integration(hass, str(domain))
            except Exception:  # not installed, or a manifest it cannot read: nothing is known
                continue
            if integration.iot_class in CLOUD_IOT_CLASSES:
                found[template.id] = f"{dt.CLOUD_ROUTE_CONTROLS}: {route['id']}"
    return found


async def async_read_device_files(hass: HomeAssistant) -> LoadedTemplates:
    """The device files for a use — the setup, the setup and options forms, an entry's
    migration —, read once per run (``async_device_templates``), one use at a time: uses side
    by side — two entries set up together — get the same result. A read that fails, or fails
    once read, leaves every connection at monitoring only, told by the log and a repair issue,
    and is kept for the run as well (I19.8): every later use gets "nothing read" until Home
    Assistant restarts — an entry's reload reads nothing again. Read again in the run, the files
    would lift a running entry's blocker while its options were taken without them; and every
    entry sees the same files for the whole run, as with a read that succeeds."""
    lock: asyncio.Lock = hass.data.setdefault(LOCK_KEY, asyncio.Lock())
    async with lock:
        try:
            return await async_device_templates(hass)
        except Exception:  # whatever failed, no connection controls without a checked file
            count_failed(hass, "device_files")
            _LOGGER.exception(
                "The device files could not be read: every connection monitors only until Home "
                "Assistant restarts"
            )
            use_device_files({})
            # Kept before the issue is raised: "nothing read" holds for the run even where
            # telling it fails.
            hass.data[DATA_KEY] = NOTHING_READ
            for item in NOTHING_READ.broken:
                _raise_issue(hass, item)
            return NOTHING_READ


async def async_device_templates(hass: HomeAssistant) -> LoadedTemplates:
    """The device templates, read once per run (in an executor) and checked; what each
    connection can do put where the code looks it up; each file that fails raises a repair
    issue for this run. The read is kept for the run only once all of that is done (I19.8): a
    failure in between leaves nothing kept, for ``async_read_device_files`` to keep "nothing
    read"."""
    loaded: LoadedTemplates | None = hass.data.get(DATA_KEY)
    if loaded is not None:
        return loaded
    loaded = await hass.async_add_executor_job(load_templates)
    cloud = await _async_cloud_routes(hass, loaded.templates)
    if cloud:
        loaded = replace(
            loaded,
            templates=tuple(t for t in loaded.templates if t.id not in cloud),
            broken=(
                *loaded.broken,
                *(BrokenFile(f"{key}{SUFFIX}", problem) for key, problem in cloud.items()),
            ),
        )
    use_device_files(loaded.abilities())
    for item in loaded.broken:
        _raise_issue(hass, item)
    if loaded.missing is not None:
        _raise_missing_issue(hass, loaded.missing)
    hass.data[DATA_KEY] = loaded
    return loaded


def _raise_issue(hass: HomeAssistant, item: BrokenFile) -> None:
    """A file that failed its check, told for this run: its connections monitor only."""
    from homeassistant.helpers import issue_registry as ir

    _LOGGER.error("The device file %s failed its check: %s", item.name, item.problem)
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"{ISSUE}_{Path(item.name).stem}",
        is_fixable=False,
        is_persistent=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key=ISSUE,
        translation_placeholders={
            "file": item.name,
            "problem": item.problem[:PROBLEM_LENGTH],
        },
    )


def _raise_missing_issue(hass: HomeAssistant, missing: MissingFiles) -> None:
    """The folder holds no file, or fewer than the plugin ships, told for this run: the
    connections no file there gives monitor only (I19.10)."""
    from homeassistant.helpers import issue_registry as ir

    connections = ", ".join(missing.routes)
    _LOGGER.error(
        "The folder %s lacks device files the plugin ships: no file there gives %s, which "
        "monitor only",
        missing.folder,
        connections,
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        MISSING_ISSUE,
        is_fixable=False,
        is_persistent=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key=MISSING_ISSUE,
        translation_placeholders={"folder": missing.folder, "connections": connections},
    )
