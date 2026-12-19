"""J4's X1 (``devenv/j4/device_files.py``, I19.12): the gateway's device file broken on the
instance while control holds the boiler and Home Assistant restarted, then the good file back and
restarted again — run here as written, on the runner's ``HA`` in-process (``j4_inprocess.py``) with
the simulator's gateway. The commands the runner sends to the test machine run in a local shell,
on a copy of the plugin's device files laid out as an instance's directory, which the plugin reads
here. A restart reaches the plugin as Home Assistant's clean one does: the entry stopped with its
hand-back, the run's device-file read and the issues no restart keeps gone, the entry started
again. Nothing connects anywhere.

X1 passes on the plugin, and fails where the check would let the broken file through — so it can
tell. Stopped half-way, it still leaves the good file, read again."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import probatio as vol
import pytest
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler import device_template_loader as loader
from custom_components.vtherm_smart_boiler.const import DOMAIN

from .j4_inprocess import Runs, failed, in_sequence, passed, runner  # noqa: F401
from .test_acceptance import Rig, rig, start  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

FILES = Path("custom_components") / "vtherm_smart_boiler" / "device_templates"
# Instance 1's boiler as the setup script answers it (``setup_instance._sb_common``): its
# connection stored, which the device files give.
BOILER = {
    "class": "flow_setpoint",
    "dhw": "combi",
    "connection": "opentherm_gw",
    "control_mode": "full",
    "heat_source": "gas",
}


def shell(command: str, timeout: int = 120) -> str:
    """The runner's ``lib.ssh`` here: the command in a local shell; what it printed."""
    done = subprocess.run(
        ["bash", "-c", command], capture_output=True, text=True, timeout=timeout, check=False
    )
    return done.stdout


def instance(tmp_path: Path) -> Path:
    """A test instance's directory as the deploy leaves it: its marker and the plugin's device
    files."""
    directory = tmp_path / "instance"
    shutil.copytree(loader.FOLDER, directory / FILES)
    (directory / ".vtherm-smart-boiler-test-ha").touch()
    return directory


async def set_up(rig: Rig) -> None:
    """Instance 1's base, its connection stored as the setup script stores it."""
    await start(rig, entry_options={"level": "advanced", "boiler": BOILER})


async def restart(rig: Rig) -> None:
    """Home Assistant restarted cleanly, as it reaches the plugin: the entry stopped — the stop's
    hand-back made —, the run's device-file read and the plugin's issues no restart keeps gone,
    the entry started again."""
    hass = rig.hass
    assert rig.entry is not None
    assert await hass.config_entries.async_unload(rig.entry.entry_id)
    await hass.async_block_till_done()
    hass.data.pop(loader.DATA_KEY, None)
    registry = ir.async_get(hass)
    for (domain, issue_id), issue in list(registry.issues.items()):
        if domain == DOMAIN and not issue.is_persistent:
            ir.async_delete_issue(hass, domain, issue_id)
    assert await hass.config_entries.async_setup(rig.entry.entry_id)
    await hass.async_block_till_done()


async def x1(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> tuple[Runs, Path]:
    """X1 on instance 1's base, its instance's directory a copy here; the device files' folder
    the plugin read."""
    directory = instance(tmp_path)
    folder = directory / FILES
    read = loader.load_templates
    monkeypatch.setattr(loader, "load_templates", lambda: read(folder))
    device_files = runner("device_files")
    monkeypatch.setattr(sys.modules["lib"], "DIR", str(directory))
    monkeypatch.setattr(sys.modules["lib"], "ssh", shell)

    async def restart_clean(r: Any) -> None:  # as ``tank.restart_clean``: back, then 30 s
        await restart(rig)
        await r.ha.wait(30)
        r.ent.update(await r.ha.entities())

    monkeypatch.setattr(device_files, "restart_clean", restart_clean)
    _ha, done = await in_sequence(
        ("X1",),
        rig,
        runner,
        monkeypatch,
        clients,
        admin,
        started=set_up,
        modules=("device_files",),
    )
    return done, folder


def assert_good_file_read(rig: Rig, folder: Path) -> None:
    """The instance as X1 must leave it: the shipped file, no copy beside it, read again."""
    assert (folder / "otgw.yaml").read_bytes() == (loader.FOLDER / "otgw.yaml").read_bytes()
    assert [path.name for path in folder.parent.iterdir()] == ["device_templates"]
    kept = rig.hass.data[loader.DATA_KEY]
    assert kept.broken == ()
    assert kept.route("opentherm_gw") is not None
    assert not [
        issue_id
        for (domain, issue_id) in ir.async_get(rig.hass).issues
        if domain == DOMAIN and issue_id.startswith(loader.ISSUE)
    ]


async def test_x1_passes_on_the_plugin_and_leaves_the_good_file(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    done, folder = await x1(
        rig,
        runner,
        monkeypatch,
        tmp_path,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    passed(done, "X1")
    notes = done["X1"][1].notes
    assert any("the repair issue names the file" in n and "max_c" in n for n in notes), notes
    assert_good_file_read(rig, folder)


async def test_x1_fails_where_the_check_lets_the_broken_file_through(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The check off: a schema that drops a field the format does not have instead of refusing
    the file. The plugin then keeps controlling with the broken file, and X1 says so."""
    loose = vol.Schema(loader.TEMPLATE_SCHEMA.schema, extra=vol.REMOVE_EXTRA)
    monkeypatch.setattr(loader, "TEMPLATE_SCHEMA", loose)
    done, folder = await x1(
        rig,
        runner,
        monkeypatch,
        tmp_path,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    found = failed(done, "X1")
    for check in (
        "the repair issue names the file and its problem",
        "the connection monitors only",
        "the boiler handed back at the stop and not taken again",
        "the simulator's gateway shows no override",
        '"Control mode" keeps full control, waiting for the file',
    ):
        assert check in found, (check, found)
    assert (folder / "otgw.yaml").read_bytes() == (loader.FOLDER / "otgw.yaml").read_bytes()


CUTOFF_CHECK = "the cut-off's fields shown while the file blocks, kept by the save"


async def test_x1_checks_the_cutoff_s_fields_while_the_file_blocks(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """L62: on the plugin X1's note names the three fields with their values, as shown before
    and after the save."""
    done, _folder = await x1(
        rig,
        runner,
        monkeypatch,
        tmp_path,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    passed(done, "X1")
    options = runner("options")
    notes = [n for n in done["X1"][1].notes if CUTOFF_CHECK in n]
    assert len(notes) == 1, done["X1"][1].notes
    assert notes[0].startswith("ok"), notes[0]
    for key in options.CUTOFF_FIELDS:
        assert notes[0].count(f"{key!r}:") == 2, notes[0]  # before the save and after it


@pytest.mark.parametrize("fault", ["hidden", "changed_by_the_save"])
async def test_x1_fails_where_the_cutoff_s_fields_are_hidden_or_the_save_changes_them(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
    fault: str,
) -> None:
    """L62: the fields hidden in "Control mode" while the stored full control waits for the
    file, or a save that stores another band than the one shown: X1 fails that check."""
    from custom_components.vtherm_smart_boiler import config_flow

    saves: list[dict[str, Any]] = []
    if fault == "hidden":
        monkeypatch.setattr(config_flow, "cutoff_shown", lambda *_args, **_kwargs: False)
    else:
        applied = config_flow.apply_cutoff

        def apply_other_band(options: dict[str, Any], user_input: dict[str, Any]) -> None:
            applied(options, user_input)
            saves.append(dict(user_input))
            # Another band at every save (X1 saves "Control mode" more than once): the form read
            # after the save differs from the one read before it.
            band = 1.0 + 0.1 * len(saves)
            options["control"] = {**options.get("control", {}), "outdoor_cutoff_band": band}

        monkeypatch.setattr(config_flow, "apply_cutoff", apply_other_band)
    done, folder = await x1(
        rig,
        runner,
        monkeypatch,
        tmp_path,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert fault == "hidden" or saves, "the save never reached apply_cutoff"
    assert CUTOFF_CHECK in failed(done, "X1"), done["X1"][1].notes
    assert (folder / "otgw.yaml").read_bytes() == (loader.FOLDER / "otgw.yaml").read_bytes()


async def test_x1_stopped_half_way_leaves_the_good_file_read_again(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """X1 stops after the restart on the broken file: the good file goes back, and Home
    Assistant restarts on it — the run's read is the good one again, the issue gone."""
    device_files = runner("device_files")

    async def stops(*_args: Any) -> None:
        raise RuntimeError("stopped half-way")

    monkeypatch.setattr(device_files, "_broken_read", stops)
    with pytest.raises(RuntimeError, match="stopped half-way"):
        await x1(
            rig,
            runner,
            monkeypatch,
            tmp_path,
            (hass_client_no_auth, hass_ws_client),
            (hass_admin_user, hass_admin_credential),
        )
    assert_good_file_read(rig, tmp_path / "instance" / FILES)
