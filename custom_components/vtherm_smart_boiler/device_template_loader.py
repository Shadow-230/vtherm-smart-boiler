"""Device templates (T3 of ``docs/en/development/plans/plan-device-templates-2.md``): the files that
ship in ``device_templates/``, read once per run and checked; a file that fails is told.

Each file describes one device (``core.device_template``). The folder is read in an executor with
Home Assistant's own YAML loader; each file's fields are checked with Home Assistant's schemas
(probatio, voluptuous's successor) — their types, their words, and no field the format does not
have, so the water limits and the write guards can never be set from a file — then with the
rules in ``core``, and against the integrations Home Assistant knows: a route through a cloud
monitors only. A file that fails is not used, and a repair issue names it. Two files that give
the same route are both left out: which one is right is not known.

Nothing uses the templates yet: control, the forms and the readings still take the code's own
tables (the plan's T4 to T8). A route no checked file gives offers monitoring only
(``LoadedTemplates.control_modes``), for when they do.
"""

from __future__ import annotations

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
from .core import device_template as dt
from .transport.entities import CLOUD_IOT_CLASSES

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

FOLDER = Path(__file__).parent / "device_templates"
SUFFIX = ".yaml"
ISSUE = "device_template_invalid"
DATA_KEY = f"{DOMAIN}_device_templates"
PROBLEM_LENGTH = 300  # what the repair issue shows of a problem
ID_NOT_FILE_NAME = "id_not_file_name"
NOT_READ = "not_read"


def _number(value: Any) -> float:
    """A number as YAML gives it: never a boolean, never infinite."""
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise vol.Invalid("expected a number")
    return float(value)


def _words(words: Collection[str]) -> Any:
    return vol.In(sorted(words))


def _list_of(validator: Any) -> Any:
    return vol.All([validator], vol.Unique())


_SLUG = vol.Match(r"^[a-z][a-z0-9_]*$")
_KEY = vol.Match(r"^[a-z0-9_]+(\.[a-z0-9_]+)+$")  # a translation key, never a text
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
        vol.Optional("must_confirm", default=list): _list_of(_SLUG),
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
        vol.Required("setpoint_decimals"): vol.All(int, vol.Range(min=0, max=2)),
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
    vol.Optional("repeat_warning"): {
        vol.Required("platform"): _SLUG,
        vol.Required("after_s"): _SECONDS,
    },
}
_SUGGEST = {
    vol.Optional("by", default="none"): _words(dt.SUGGEST_BY),
    vol.Optional("keys"): {
        _SLUG: vol.Any(_SLUG, {vol.Required("domain"): _SLUG, vol.Required("key"): _TEXT})
    },
    vol.Optional("last_domains"): {_SLUG: _list_of(_SLUG)},
}
_ROUTE = {
    vol.Required("id"): _SLUG,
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
    vol.Optional("texts"): {vol.Optional("hint"): _KEY},
}
# Every field the format has; anything else — a water limit, a guard — is refused.
TEMPLATE_SCHEMA = vol.Schema(
    {
        vol.Required("schema_version"): vol.In([dt.SCHEMA_VERSION]),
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
class LoadedTemplates:
    """The files that passed, and those that did not."""

    templates: tuple[dt.DeviceTemplate, ...] = ()
    broken: tuple[BrokenFile, ...] = ()

    def route(self, route_id: str) -> tuple[dt.DeviceTemplate, Mapping[str, Any]] | None:
        """The device and route that give a connection; ``None`` where no checked file does."""
        for template in self.templates:
            route = template.route(route_id)
            if route is not None:
                return template, route
        return None

    def control_modes(self, route_id: str) -> tuple[str, ...]:
        """The modes a connection offers: monitoring only where no checked file gives it — a
        file that failed its check leaves its connections at monitoring."""
        found = self.route(route_id)
        if found is None:
            return (dt.MONITOR,)
        return tuple(found[1]["control_modes"])


def check_template(data: object, name: str) -> dt.DeviceTemplate:
    """A file's content, checked: its fields, then the rules; ``name`` is the file's name, which
    its ``id`` must match."""
    try:
        checked = TEMPLATE_SCHEMA(data)
    except vol.Invalid as err:
        raise TemplateError(str(err)) from err
    found = dt.problems(checked)
    if f"{checked['id']}{SUFFIX}" != name:
        found.append(f"{ID_NOT_FILE_NAME}: id")
    if found:
        raise TemplateError("; ".join(found))
    return dt.template_from(checked)


def load_templates(folder: Path = FOLDER) -> LoadedTemplates:
    """Every file in the folder, checked, in the order of their names. It reads the disk: for
    the executor."""
    from homeassistant.exceptions import HomeAssistantError
    from homeassistant.util.yaml import load_yaml_dict

    if not folder.is_dir():
        return LoadedTemplates(broken=(BrokenFile(folder.name, NOT_READ),))
    checked: list[dt.DeviceTemplate] = []
    broken: list[BrokenFile] = []
    for path in sorted(folder.glob(f"*{SUFFIX}")):
        try:
            checked.append(check_template(load_yaml_dict(path), path.name))
        except (HomeAssistantError, OSError, TemplateError) as err:
            broken.append(BrokenFile(path.name, str(err) or NOT_READ))
    return _without_clashes(checked, broken)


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


async def async_device_templates(hass: HomeAssistant) -> LoadedTemplates:
    """The device templates, read once per run (in an executor) and checked; each file that
    fails raises a repair issue for this run."""
    from homeassistant.helpers import issue_registry as ir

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
    hass.data[DATA_KEY] = loaded
    for item in loaded.broken:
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
    return loaded
