"""The writable setpoint's device as one of the plugin's device files describes it (T9 of
``docs/en/development/plans/plan-t-device-templates-2.md``).

The simulator reads the file the plugin ships — never a copy of its values — and the plugin's own
check comes first, its schema and its rules (``device_template_loader.check_template``): a file
the plugin refuses is refused here too, with the reason, whatever its shape (I19.10). What it
takes is what the device does with a write (``simulation.DeviceBehaviour``):

- the setpoint's write type: ``expiring`` lapses ``expires_after_s`` after the last write, as
  EMS-ESP's ``selflowtemp``; ``held`` is kept until the device restarts, then back at its initial
  value, as ESPHome's ``t_set`` (the initial value is the user's own setting, so the simulator's
  configuration gives it, not the file);
- the heating switch's write type, where the file gives ``expiring`` or ``held``;
- "off" as a setpoint (``ch.off_method: setpoint``): the file's ``off_setpoint_c`` stops heating
  while it is repeated, and lapses as any setpoint — EMS-ESP's "Force Heating Off".

Only a file with a route through an entity, and a setpoint it declares expiring or held, describes
a device of the entity path. On a test instance the plugin and the simulator are side by side in
``/config/custom_components``; in the repository the plugin is under the root's
``custom_components``.
"""

from __future__ import annotations

import importlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.util.yaml import load_yaml_dict

from custom_components.vtherm_smart_boiler.core.device_template import (
    OFF_BY_SETPOINT,
    DeviceTemplate,
)

from .simulation import DeviceBehaviour, WriteType

PLUGIN = "vtherm_smart_boiler"
FOLDER = "device_templates"
SUFFIX = ".yaml"
ENTITY_TRANSPORT = "entity"
# The plugin's loader, whose check — its schema, then its rules — a file must pass. Reached by
# name at run time, as the fault injector reaches the plugin: the simulator's modules import only
# the plugin's core (P55).
LOADER = f"custom_components.{PLUGIN}.device_template_loader"
# The setpoint's write types a device of the simulator may have: what control writes with.
TAKEN_TYPES = {WriteType.EXPIRING.value: WriteType.EXPIRING, WriteType.HELD.value: WriteType.HELD}


class DeviceFileError(ValueError):
    """A device file the simulator cannot take: missing, unreadable, refused by the plugin's
    rules, or not a device of the entity path."""


def device_folder(here: Path | None = None) -> Path:
    """The plugin's device files: beside the simulator's component (a test instance), else under
    the repository's own ``custom_components`` (``here``: this component's folder)."""
    here = Path(__file__).resolve().parent if here is None else here
    beside, root = here.parent, here.parent.parent.parent
    for components in (beside, root / "custom_components"):
        folder = components / PLUGIN / FOLDER
        if folder.is_dir():
            return folder
    raise DeviceFileError(f"the plugin's device files are not found from {here}")


def read_device(name: str, folder: Path | None = None) -> DeviceBehaviour:
    """The device file ``<name>.yaml``, checked by the plugin's rules, as the simulator takes it.
    It reads the disk: in Home Assistant, for the executor."""
    folder = device_folder() if folder is None else folder
    path = folder / f"{name}{SUFFIX}"
    if not name or "/" in name or not path.is_file():
        raise DeviceFileError(f"no device file {name!r} in {folder}")
    try:
        data = load_yaml_dict(path)
    except (HomeAssistantError, OSError) as err:
        raise DeviceFileError(f"{path.name}: {err}") from err
    return behaviour_of(data, path.name)


def _map(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _seconds(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float) or value <= 0:
        return None
    return float(value)


def _checked(data: object, name: str) -> DeviceTemplate:
    """The file as the plugin's loader checks it; what it refuses raises ``DeviceFileError``."""
    loader: Any = importlib.import_module(LOADER)
    try:
        template: DeviceTemplate = loader.check_template(data, name)
    except loader.TemplateError as err:
        raise DeviceFileError(f"{name}: the plugin's rules refuse it: {err}") from err
    return template


def behaviour_of(data: object, name: str) -> DeviceBehaviour:
    """What the device in a file's ``data`` does with a write; ``name`` says which file. The file
    is checked as the plugin's loader checks it — its schema (the shape, the words, the fields
    the format has), its ``id`` against ``name``, then the rules —, so whatever the plugin
    refuses is refused here with the reason, never a crash (I19.10)."""
    template = _checked(data, name)
    if not any(
        _map(route.get("transport")).get("type") == ENTITY_TRANSPORT for route in template.routes
    ):
        raise DeviceFileError(f"{name}: no route through an entity")
    setpoint = _map(template.behaviour.get("setpoint"))
    write_type = TAKEN_TYPES.get(str(setpoint.get("write_type")))
    if write_type is None:
        raise DeviceFileError(
            f"{name}: its setpoint is {setpoint.get('write_type')!r}, not expiring or held"
        )
    expires = _seconds(setpoint.get("expires_after_s"))
    if write_type is WriteType.EXPIRING and expires is None:
        raise DeviceFileError(f"{name}: an expiring setpoint without its expires_after_s")
    ch = _map(template.behaviour.get("ch"))
    off = ch.get("off_setpoint_c") if ch.get("off_method") == OFF_BY_SETPOINT else None
    return DeviceBehaviour(
        device=template.id,
        write_type=write_type,
        expires_after_s=expires if write_type is WriteType.EXPIRING else None,
        ch_write_type=TAKEN_TYPES.get(str(ch.get("write_type"))),
        off_setpoint=None if off is None else float(off),
    )
