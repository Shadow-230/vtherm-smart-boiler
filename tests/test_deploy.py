"""The test deployment (P55): files, never links into vendor/, and a dry run that connects
nowhere."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/deploy_test.sh"


@pytest.mark.skipif(
    not (ROOT / "vendor/custom_components/versatile_thermostat").is_dir(),
    reason="vendor/ is not set up (docs/en/development/plans/plan-0.1.md, A5)",
)
def test_the_dry_run_lists_files_and_connects_nowhere(tmp_path: Path) -> None:
    # Anything that could reach the host fails loudly and leaves a mark.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    marker = tmp_path / "connected"
    for tool in ("ssh", "scp", "rsync", "sftp"):
        fake = bin_dir / tool
        fake.write_text(f'#!/bin/sh\ntouch "{marker}"\nexit 97\n')
        fake.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    result = subprocess.run(
        ["bash", str(SCRIPT), "--dry-run"],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert not marker.exists()
    entries = result.stdout.splitlines()[1:]  # after the "Would deploy to" line
    names = {line.split()[-1] for line in entries}
    for expected in (
        "compose.yaml",
        "compose.vendored.yaml",
        "config/configuration.yaml",
        "custom_components/vtherm_smart_boiler/manifest.json",
        "custom_components/versatile_thermostat/manifest.json",
        "custom_components/vtherm_smartpi/manifest.json",
        "custom_components/boiler_sim/manifest.json",
        "custom_components/boiler_sim/plant.py",
        "custom_components/opentherm_gw/manifest.json",
        "custom_components/opentherm_gw/translations/en.json",
        "custom_components/j4_faults/manifest.json",
    ):
        assert expected in names, expected
    assert not [line for line in entries if line.startswith("l")], "links in the archive"
    assert not [name for name in names if "__pycache__" in name or name.endswith(".pyc")]
    assert not [name for name in names if name.startswith(("sim/", "vendor/", "plugin/"))]


def test_the_dry_run_reads_no_private_file(tmp_path: Path) -> None:
    """P-107: the dry run lists what would go, and reads nothing private — a
    ``devenv/local.env`` that fails when sourced does not stop it, and no host from it is
    printed. The script runs from a copy of its root, so the real file is never touched."""
    root = tmp_path / "root"
    (root / "scripts").mkdir(parents=True)
    script = root / "scripts/deploy_test.sh"
    script.write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")
    (root / "devenv/config").mkdir(parents=True)
    (root / "devenv/compose.yaml").symlink_to(ROOT / "devenv/compose.yaml")
    (root / "devenv/compose.vendored.yaml").symlink_to(ROOT / "devenv/compose.vendored.yaml")
    (root / "devenv/config/configuration.yaml").symlink_to(
        ROOT / "devenv/config/configuration.yaml"
    )
    (root / "devenv/local.env").write_text(
        "TEST_HA_HOST=leaked.example\necho POISONED >&2\nexit 42\n", encoding="utf-8"
    )
    (root / "custom_components").mkdir()
    (root / "custom_components/vtherm_smart_boiler").symlink_to(
        ROOT / "custom_components/vtherm_smart_boiler"
    )
    (root / "sim/custom_components").mkdir(parents=True)
    for name in ("boiler_sim", "opentherm_gw", "j4_faults"):
        (root / "sim/custom_components" / name).symlink_to(ROOT / "sim/custom_components" / name)
    for name in ("versatile_thermostat", "vtherm_smartpi"):
        stub = root / "vendor/custom_components" / name
        stub.mkdir(parents=True)
        (stub / "manifest.json").write_text("{}", encoding="utf-8")
    result = subprocess.run(
        ["bash", str(script), "--dry-run"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "POISONED" not in result.stderr
    assert "leaked.example" not in result.stdout + result.stderr
    assert result.stdout.splitlines()[0] == (
        "Would deploy to the test HA named in devenv/local.env:"
    )


def test_an_unknown_argument_is_refused(tmp_path: Path) -> None:
    """PB-90: run from a copy of its root with stub vendor/ folders, no ``devenv/local.env``
    and no key, and with fake ssh, scp, rsync and sftp first in PATH that leave a mark — so a
    regression in the argument check could never reach the test HA from a plain test run."""
    root = tmp_path / "root"
    (root / "scripts").mkdir(parents=True)
    script = root / "scripts/deploy_test.sh"
    script.write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")
    for name in ("versatile_thermostat", "vtherm_smartpi"):
        (root / "vendor/custom_components" / name).mkdir(parents=True)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    marker = tmp_path / "connected"
    for tool in ("ssh", "scp", "rsync", "sftp"):
        fake = bin_dir / tool
        fake.write_text(f'#!/bin/sh\ntouch "{marker}"\nexit 97\n')
        fake.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    result = subprocess.run(
        ["bash", str(script), "--now"],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
        check=False,
    )
    assert result.returncode == 2
    assert "usage" in result.stderr
    assert not marker.exists()


def test_ssh_reads_no_configuration_but_its_own() -> None:
    """T7: ~/.ssh/config or /etc/ssh/ssh_config could send the deploy elsewhere (a Host alias, a
    ProxyJump) or reuse a connection; only devenv/local.env says where it goes."""
    script = SCRIPT.read_text(encoding="utf-8")
    for option in (
        "-F /dev/null",
        "IdentitiesOnly=yes",
        "BatchMode=yes",
        "ControlMaster=no",
        "ControlPath=none",
        "GlobalKnownHostsFile=/dev/null",
    ):
        assert option in script, option
    assert "unset TEST_HA_HOST" in script  # nothing from the calling environment


def test_the_stub_goes_only_where_compose_mounts_it() -> None:
    """P-37: the test-only gateway stub is packed and mounted for the test Home Assistant, as
    every other integration under test, and the script names it among those it replaces."""
    compose = (ROOT / "devenv/compose.yaml").read_text(encoding="utf-8")
    assert "./custom_components/opentherm_gw:/config/custom_components/opentherm_gw:ro" in compose
    script = SCRIPT.read_text(encoding="utf-8")
    assert "boiler_sim opentherm_gw j4_faults)" in script
    assert "custom_components/boiler_sim custom_components/opentherm_gw" in script
    assert "./custom_components/j4_faults:/config/custom_components/j4_faults:ro" in compose


def _copy_root(tmp_path: Path, test_ha_dir: str, extra: str = "") -> Path:
    """A copy of the script's root with stub vendor/ folders, a local.env naming an unreachable
    host and the given directory (``extra``: more lines of it), and no SSH key — so a run that
    got past the directory check would still stop at the missing key before any connection."""
    root = tmp_path / "root"
    (root / "scripts").mkdir(parents=True)
    script = root / "scripts/deploy_test.sh"
    script.write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")
    for name in ("versatile_thermostat", "vtherm_smartpi"):
        (root / "vendor/custom_components" / name).mkdir(parents=True)
    (root / "devenv/config").mkdir(parents=True)
    (root / "devenv/config/configuration.yaml").write_text("{}\n", encoding="utf-8")
    (root / "devenv/local.env").write_text(
        f"TEST_HA_HOST=host.invalid\nTEST_HA_SSH_USER=nobody\nTEST_HA_DIR='{test_ha_dir}'\n"
        + extra,
        encoding="utf-8",
    )
    return script


@pytest.mark.parametrize(
    "test_ha_dir",
    ["/opt/", "/opt/..", "/opt/./", "//etc", "/opt/./ha", "/srv/ha/", "/opt/../etc", "/opt/h a"],
)
def test_a_directory_that_only_looks_deeper_is_refused(tmp_path: Path, test_ha_dir: str) -> None:
    """PB-87: "/opt/.." is "/", "//etc" is "/etc"; such a TEST_HA_DIR, a trailing slash and an
    unusual character are refused before anything else happens."""
    script = _copy_root(tmp_path, test_ha_dir)
    result = subprocess.run(
        ["bash", str(script)], capture_output=True, text=True, timeout=30, check=False
    )
    assert result.returncode == 1
    assert "TEST_HA_DIR must be" in result.stderr


def test_a_plain_directory_passes_the_check(tmp_path: Path) -> None:
    """The check refuses only what it should: a plain path goes on, and stops at the missing
    key (the copy has none), so nothing connects."""
    script = _copy_root(tmp_path, "/srv/test-ha")
    result = subprocess.run(
        ["bash", str(script)], capture_output=True, text=True, timeout=30, check=False
    )
    assert result.returncode == 1
    assert "id_ed25519 is missing" in result.stderr


def test_the_host_must_show_the_test_marker_before_anything_changes() -> None:
    """PB-87: on the host, the marker the user creates at J2 is checked before anything is
    unpacked, replaced or restarted, and a missing directory is not created."""
    script = SCRIPT.read_text(encoding="utf-8")
    remote = script[script.index('pack | "${SSH[@]}"') :]
    marker = remote.index("if [ ! -f '$MARKER' ]")
    assert "MARKER=.vtherm-smart-boiler-test-ha" in script
    for change in ("rm -rf", "tar -x", "mv ", "> .env", "docker compose"):
        assert remote.index(change) > marker, change
    assert "mkdir -p '$TEST_HA_DIR'" not in script


@pytest.mark.parametrize(
    "arguments",
    [["--instance", "9"], ["--instance", "0"], ["--instance"], ["--instance", "2x"]],
)
def test_an_unknown_instance_is_refused(tmp_path: Path, arguments: list[str]) -> None:
    """Test instances 1 to 8 exist: anything else is refused before anything is read."""
    script = _copy_root(tmp_path, "/srv/test-ha")
    result = subprocess.run(
        ["bash", str(script), *arguments], capture_output=True, text=True, timeout=30, check=False
    )
    assert result.returncode == 2
    assert "usage" in result.stderr


@pytest.mark.parametrize(
    ("instance", "extra", "message"),
    [
        ("2", "", "TEST_HA_DIR_2 is empty"),
        ("4", "TEST_HA_DIR_2=/srv/test-ha-2\n", "TEST_HA_DIR_4 is empty"),
        ("2", "TEST_HA_DIR_2=/srv/test-ha\n", "TEST_HA_DIR_2 must not be TEST_HA_DIR"),
        ("2", "TEST_HA_DIR_2=/srv/test-ha/\n", "TEST_HA_DIR_2 must not be TEST_HA_DIR"),
        (
            "3",
            "TEST_HA_DIR_2=/srv/test-ha-2\nTEST_HA_DIR_3=/srv/test-ha-2\n",
            "TEST_HA_DIR_3 must not be TEST_HA_DIR_2",
        ),
        ("1", "TEST_HA_DIR_4=/srv/test-ha\n", "TEST_HA_DIR must not be TEST_HA_DIR_4"),
        ("5", "TEST_HA_DIR_5=/srv/test-ha/\n", "TEST_HA_DIR_5 must not be TEST_HA_DIR"),
        (
            "8",
            "TEST_HA_DIR_8=/srv/test-ha-8\nTEST_HA_DIR_6=/srv/test-ha-8\n",
            "TEST_HA_DIR_8 must not be TEST_HA_DIR_6",
        ),
        ("2", "TEST_HA_DIR_2=/srv/..\n", "TEST_HA_DIR must be"),
        ("3", "TEST_HA_DIR_3=/srv/test-ha-3\n", "id_ed25519 is missing"),
    ],
    ids=[
        "missing",
        "missing_4",
        "same_as_first",
        "same_with_slash",
        "same_as_second",
        "first_same_as_fourth",
        "fifth_same_as_first",
        "eighth_same_as_sixth",
        "looks_deeper",
        "plain",
    ],
)
def test_each_instance_has_a_directory_of_its_own(
    tmp_path: Path, instance: str, extra: str, message: str
) -> None:
    """No instance deploys into another one's directory, and each directory passes the same
    check; a plain one goes on and stops at the missing key, so nothing connects."""
    script = _copy_root(tmp_path, "/srv/test-ha", extra)
    result = subprocess.run(
        ["bash", str(script), "--instance", instance],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 1
    assert message in result.stderr


def test_each_instance_gets_its_own_container_and_port() -> None:
    """The first instance stays ha-test on 8123; instance N = 2-8 is ha-test-N on 8122 + N. The
    script writes them into the .env beside compose.yaml, which compose reads for the name and
    the published port."""
    compose = (ROOT / "devenv/compose.yaml").read_text(encoding="utf-8")
    assert "container_name: ${HA_CONTAINER:-ha-test}" in compose
    assert '"${HA_PORT:-8123}:8123"' in compose
    script = SCRIPT.read_text(encoding="utf-8")
    assert "    CONTAINER=ha-test\n    DIR_VAR=TEST_HA_DIR\n" in script
    assert '    CONTAINER="ha-test-$INSTANCE"\n    DIR_VAR="TEST_HA_DIR_$INSTANCE"\n' in script
    assert "PORT=$((8122 + INSTANCE))" in script
    assert "HA_CONTAINER=%s" in script
    assert "HA_PORT=%s" in script


@pytest.mark.skipif(
    not (ROOT / "vendor/custom_components/versatile_thermostat").is_dir(),
    reason="vendor/ is not set up (docs/en/development/plans/plan-0.1.md, A5)",
)
def test_a_chosen_configuration_goes_as_configuration_yaml(tmp_path: Path) -> None:
    """``--config starts`` sends devenv/config/starts.yaml as the instance's configuration.yaml
    — the size listed is that file's — and nothing else under config/; the dry run connects
    nowhere."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    marker = tmp_path / "connected"
    for tool in ("ssh", "scp", "rsync", "sftp"):
        fake = bin_dir / tool
        fake.write_text(f'#!/bin/sh\ntouch "{marker}"\nexit 97\n')
        fake.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    result = subprocess.run(
        ["bash", str(SCRIPT), "--dry-run", "--instance", "2", "--config", "starts"],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert not marker.exists()
    configs = [line.split() for line in result.stdout.splitlines()[1:] if " config/" in line]
    assert [fields[-1] for fields in configs] == ["config/configuration.yaml"]
    assert int(configs[0][2]) == (ROOT / "devenv/config/starts.yaml").stat().st_size


@pytest.mark.parametrize(
    ("name", "code", "message"),
    [
        ("../configuration", 2, "usage"),
        ("Starts", 2, "usage"),
        ("", 2, "usage"),
        ("missing", 1, "devenv/config/missing.yaml does not exist"),
    ],
)
def test_an_unknown_configuration_is_refused(
    tmp_path: Path, name: str, code: int, message: str
) -> None:
    """Only a plain name of a file in devenv/config/ is taken."""
    script = _copy_root(tmp_path, "/srv/test-ha")
    result = subprocess.run(
        ["bash", str(script), "--dry-run", "--config", name],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == code
    assert message in result.stderr


def test_the_starts_configuration_is_the_in_process_comparisons_house() -> None:
    """J4's starts criterion in the test HA runs the house of tests/sim/test_control_loop.py's
    comparison: the large condensing boiler on its own regulation without a wall thermostat,
    three radiator zones on switch valves, and a ±3 K daily swing around a mean set per run."""
    text = (ROOT / "devenv/config/starts.yaml").read_text(encoding="utf-8")
    for expected in (
        "boiler: condensing_large",
        "zones: radiators",
        "valves: switch",
        "topology: with_thermostat",
        "action: boiler_sim.set_outdoor",
        "input_number.j4_outdoor_mean",
        "+ 3 * cos(2 * pi * (hour - 15) / 24)",
    ):
        assert expected in text, expected
    assert "wall_thermostat" not in text.split("boiler_sim:")[1].split("input_number:")[0]


def test_the_fault_injector_is_never_part_of_the_release() -> None:
    """J4's fault injector reaches into the plugin: it lives with the simulator, outside the
    plugin's folder — the only one a release ships — and the test configuration names it."""
    assert (ROOT / "sim/custom_components/j4_faults/manifest.json").is_file()
    assert not (ROOT / "custom_components/j4_faults").exists()
    plugin = (ROOT / "custom_components/vtherm_smart_boiler").rglob("*.py")
    assert not [p for p in plugin if "j4_faults" in p.read_text(encoding="utf-8")]
    assert "\nj4_faults:\n" in (ROOT / "devenv/config/configuration.yaml").read_text(
        encoding="utf-8"
    )
    assert "j4_faults" not in (ROOT / "devenv/config/starts.yaml").read_text(encoding="utf-8")
    for name in ("relay", "entity", "standalone"):
        text = (ROOT / f"devenv/config/{name}.yaml").read_text(encoding="utf-8")
        assert "\nj4_faults:\n" in text, name


# --- Versions only on the user's word (2026-11-17): --own-vt and --ha, the remote part run here --


def _deploy_root(tmp_path: Path, *, vendor: bool = True) -> tuple[Path, Path, Path]:
    """A copy of the deploy's root — the script, devenv/ (compose files, the configuration, a
    local.env naming an instance directory here, a dummy key), the plugin, the simulator's
    integrations and, with ``vendor``, stub vendored VT and SmartPI — and fake ``ssh`` and
    ``docker``: ssh runs the remote part here with the stream on its input, docker writes what
    it was asked into a log. Nothing connects anywhere. Returns the script, the instance's
    directory and the docker log."""
    root = tmp_path / "root"
    (root / "scripts").mkdir(parents=True)
    script = root / "scripts/deploy_test.sh"
    script.write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")
    (root / "devenv/config").mkdir(parents=True)
    for name in ("compose.yaml", "compose.vendored.yaml"):
        (root / "devenv" / name).write_text(
            (ROOT / "devenv" / name).read_text(encoding="utf-8"), encoding="utf-8"
        )
    (root / "devenv/config/configuration.yaml").write_text("{}\n", encoding="utf-8")
    components = [root / "custom_components/vtherm_smart_boiler"] + [
        root / "sim/custom_components" / name
        for name in ("boiler_sim", "opentherm_gw", "j4_faults")
    ]
    if vendor:
        components += [
            root / "vendor/custom_components" / name
            for name in ("versatile_thermostat", "vtherm_smartpi")
        ]
    for component in components:
        component.mkdir(parents=True)
        (component / "manifest.json").write_text('{"version": "vendored"}', encoding="utf-8")
    instance = tmp_path / "instance"
    instance.mkdir()
    (instance / ".vtherm-smart-boiler-test-ha").write_text("", encoding="utf-8")
    (root / "devenv/local.env").write_text(
        f"TEST_HA_HOST=host.invalid\nTEST_HA_SSH_USER=nobody\nTEST_HA_DIR='{instance}'\n",
        encoding="utf-8",
    )
    (root / "devenv/ssh").mkdir()
    (root / "devenv/ssh/id_ed25519").write_text("not a key\n", encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "ssh").write_text('#!/bin/sh\nfor last; do :; done\nexec sh -c "$last"\n')
    log = tmp_path / "docker.log"
    (bin_dir / "docker").write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n')
    for tool in ("ssh", "docker"):
        (bin_dir / tool).chmod(0o755)
    return script, instance, log


def _run(script: Path, tmp_path: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}"}
    return subprocess.run(
        ["bash", str(script), *arguments],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
        check=False,
    )


def _env(instance: Path) -> dict[str, str]:
    lines = (instance / ".env").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines)


OLD_COMPOSE = (
    "services:\n  homeassistant:\n"
    "    image: ghcr.io/home-assistant/home-assistant:2026.9.3"
    "  # the version the plugin is built on\n"
)


def test_a_deploy_keeps_the_home_assistant_version_the_instance_runs(tmp_path: Path) -> None:
    """Versions change only on the user's word: without --ha, an instance deployed before keeps
    the image its compose.yaml named, then the one its .env keeps; VT and SmartPI as vendored,
    their compose file in COMPOSE_FILE."""
    script, instance, log = _deploy_root(tmp_path)
    (instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    result = _run(script, tmp_path)
    assert result.returncode == 0, result.stderr
    env = _env(instance)
    assert env["HA_VERSION"] == "2026.9.3"
    assert env["COMPOSE_FILE"] == "compose.yaml:compose.vendored.yaml"
    assert (instance / "custom_components/versatile_thermostat/manifest.json").is_file()
    assert "${HA_VERSION:?" in (instance / "compose.yaml").read_text(encoding="utf-8")
    assert log.read_text(encoding="utf-8").splitlines() == [
        "compose up -d",
        "compose restart homeassistant",
    ]
    again = _run(script, tmp_path)
    assert again.returncode == 0, again.stderr
    assert _env(instance)["HA_VERSION"] == "2026.9.3"  # from its .env now


def test_ha_sets_the_version_on_the_users_word(tmp_path: Path) -> None:
    script, instance, _log = _deploy_root(tmp_path)
    (instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    result = _run(script, tmp_path, "--ha", "2026.11.1")
    assert result.returncode == 0, result.stderr
    assert _env(instance)["HA_VERSION"] == "2026.11.1"
    kept = _run(script, tmp_path)
    assert kept.returncode == 0, kept.stderr
    assert _env(instance)["HA_VERSION"] == "2026.11.1"


def test_an_unknown_version_stops_the_deploy_before_anything_changes(tmp_path: Path) -> None:
    """A new instance without --ha: neither a .env nor a compose.yaml to keep a version from —
    the deploy stops, nothing unpacked, written or started."""
    script, instance, log = _deploy_root(tmp_path)
    result = _run(script, tmp_path)
    assert result.returncode == 4
    assert "--ha VERSION" in result.stderr
    assert sorted(path.name for path in instance.iterdir()) == [".vtherm-smart-boiler-test-ha"]
    assert not log.exists()


def test_own_vt_sends_neither_vt_nor_smartpi_and_mounts_the_instances_own(
    tmp_path: Path,
) -> None:
    """--own-vt (the user, 2026-11-17): VT and SmartPI are neither sent nor mounted — vendor/
    is not even needed — and COMPOSE_FILE leaves compose.vendored.yaml out, so the instance runs
    those installed in its own config/custom_components; the plugin and the simulator go as
    always."""
    script, instance, log = _deploy_root(tmp_path, vendor=False)
    (instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    for name in ("versatile_thermostat", "vtherm_smartpi"):
        own = instance / "config/custom_components" / name
        own.mkdir(parents=True)
        (own / "manifest.json").write_text('{"version": "own"}', encoding="utf-8")
    dry = _run(script, tmp_path, "--dry-run", "--own-vt")
    assert dry.returncode == 0, dry.stderr
    assert "versatile_thermostat" not in dry.stdout
    assert "vtherm_smartpi" not in dry.stdout
    assert "the instance's own" in dry.stdout
    result = _run(script, tmp_path, "--own-vt")
    assert result.returncode == 0, result.stderr
    assert _env(instance)["COMPOSE_FILE"] == "compose.yaml"
    assert not (instance / "custom_components/versatile_thermostat").exists()
    assert (instance / "custom_components/vtherm_smart_boiler/manifest.json").is_file()
    for name in ("versatile_thermostat", "vtherm_smartpi"):
        manifest = instance / "config/custom_components" / name / "manifest.json"
        assert manifest.read_text(encoding="utf-8") == '{"version": "own"}'
    assert "compose up -d" in log.read_text(encoding="utf-8")


def test_own_vt_without_vt_in_the_instance_stops_before_anything_changes(tmp_path: Path) -> None:
    script, instance, log = _deploy_root(tmp_path, vendor=False)
    (instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    result = _run(script, tmp_path, "--own-vt")
    assert result.returncode == 5
    assert "versatile_thermostat of its own" in result.stderr
    assert (instance / "compose.yaml").read_text(encoding="utf-8") == OLD_COMPOSE
    assert not (instance / ".env").exists()
    assert not (instance / ".incoming").exists()
    assert not log.exists()


@pytest.mark.parametrize(
    "arguments", [["--ha"], ["--ha", "--own-vt"], ["--ha", "2026.11;rm"], ["--ha", "a b"]]
)
def test_a_bad_home_assistant_version_is_refused(tmp_path: Path, arguments: list[str]) -> None:
    script, _instance, log = _deploy_root(tmp_path)
    result = _run(script, tmp_path, *arguments)
    assert result.returncode == 2
    assert "usage" in result.stderr
    assert not log.exists()


# --- W37.7: the deploy records what it put on the test Home Assistant ---------------------------
#
# The record: the commit the checkout's HEAD names, its tree, and how many files in the deployed
# paths differ from it. The dry run prints it; a real deploy prints it too and keeps it in
# deployed.txt beside the instance. Where git gives no answer the record says "unknown" — never
# a commit that is not the script's root's own. Every root here is a copy with its own git
# repository (or none), made in the test's temporary folder with the real git.

HEADING = "Uncommitted changes in the deployed paths:"
RECORD_LINE = re.compile(
    r"Record: commit (?P<commit>[0-9a-f]{40}|unknown), tree (?P<tree>[0-9a-f]{40}|unknown), "
    r"uncommitted changes in the deployed paths: (?P<changes>none|[1-9][0-9]*|unknown)\."
)
PLUGIN = "custom_components/vtherm_smart_boiler"
DEPLOYED_FILES = [
    "devenv/compose.yaml",
    "devenv/compose.vendored.yaml",
    "devenv/config/configuration.yaml",
    f"{PLUGIN}/manifest.json",
    "sim/custom_components/boiler_sim/manifest.json",
    "sim/custom_components/opentherm_gw/manifest.json",
    "sim/custom_components/j4_faults/manifest.json",
]
# Tracked in every test repository, none of them in the deployed paths: a document, a test, a
# script, another configuration, and folders whose names only start like a deployed one's.
OUTSIDE_FILES = [
    "README.md",
    "docs/guide.md",
    "tests/test_example.py",
    "scripts/helper.sh",
    "devenv/config/other.yaml",
    "devenv/config/starts.yaml",
    "custom_components/vtherm_smart_boiler_extra/module.py",
    "custom_components/other_integration/module.py",
    "sim/notes.md",
    "sim/custom_components/boiler_sim_extra/module.py",
]
UNKNOWN_RECORD = ("unknown", "unknown", "unknown")
FIXED_HASH = "0123456789abcdef0123456789abcdef01234567"
GIT = shutil.which("git")


class Repo(NamedTuple):
    script: Path
    instance: Path
    log: Path
    root: Path
    commit: str
    tree: str


def _plain_env() -> dict[str, str]:
    """The calling environment without any git variable, and no global or system git
    configuration: a test's own git never depends on the machine's settings."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_CONFIG_GLOBAL"] = "/dev/null"
    env["GIT_CONFIG_SYSTEM"] = "/dev/null"
    return env


def _git(root: Path, *arguments: str) -> str:
    assert GIT, "git is needed for the deploy's record tests"
    done = subprocess.run(
        [GIT, "-C", str(root), *arguments],
        capture_output=True,
        text=True,
        env=_plain_env(),
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _append(root: Path, relative: str) -> None:
    with (root / relative).open("a", encoding="utf-8") as handle:
        handle.write("# changed\n")


def _init_repo(root: Path, *, commit: bool = True, sha256: bool = False) -> None:
    """A repository of the root's own with an invented identity set locally. Only the files the
    script's root really tracks are added: the local file, the key and vendor/ stay untracked."""
    _git(root, "init", "-q", *(["--object-format=sha256"] if sha256 else []))
    _git(root, "config", "user.name", "Test")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "commit.gpgsign", "false")
    _git(
        root,
        "add",
        ".gitignore",
        "scripts",
        "docs",
        "tests",
        "README.md",
        "devenv/compose.yaml",
        "devenv/compose.vendored.yaml",
        "devenv/config",
        "custom_components",
        "sim",
    )
    if commit:
        _git(root, "commit", "-q", "-m", "first")


def _repo(
    base: Path,
    *,
    vendor: bool = True,
    repo: bool = True,
    commit: bool = True,
    sha256: bool = False,
    gitignore: str = "*.ignored\n",
) -> Repo:
    script, instance, log = _deploy_root(base, vendor=vendor)
    root = script.parents[1]
    for relative in OUTSIDE_FILES:
        _write(root, relative, "v1\n")
    _write(root, ".gitignore", gitignore)
    # A second file in the plugin's folder, so that git keeps the folder when a test removes
    # the manifest from the index.
    _write(root, f"{PLUGIN}/__init__.py", "")
    # Files with a content of their own, so that git can tell a rename from a deletion and a
    # new file (it pairs only files that are alike, and never empty ones).
    _write(root, f"{PLUGIN}/module.py", "def run() -> int:\n    return 1\n" * 4)
    _write(root, "docs/unique.md", "A document that only this file holds.\n" * 4)
    commit_id = tree_id = ""
    if repo:
        _init_repo(root, commit=commit, sha256=sha256)
        if commit:
            commit_id = _git(root, "rev-parse", "HEAD")
            tree_id = _git(root, "rev-parse", "HEAD^{tree}")
    return Repo(script, instance, log, root, commit_id, tree_id)


def _go(
    script: Path,
    base: Path,
    *arguments: str,
    env: dict[str, str] | None = None,
    path: str | None = None,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the script with the stand-in ``ssh`` and ``docker`` of ``base/bin`` first in PATH
    (or with ``path`` as the whole PATH), no git variable of the calling environment, and
    ``env`` added."""
    run_env = _plain_env()
    run_env["PATH"] = path or f"{base / 'bin'}{os.pathsep}{os.environ['PATH']}"
    run_env.update(env or {})
    return subprocess.run(
        ["bash", str(script), *arguments],
        capture_output=True,
        text=True,
        env=run_env,
        cwd=cwd,
        timeout=60,
        check=False,
    )


def _deploy(
    repo: Repo, base: Path, *arguments: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """A real deploy (to the stand-in host) with the Home Assistant version given."""
    return _go(repo.script, base, "--ha", "2026.1.1", *arguments, env=env)


def _record(stdout: str) -> tuple[str, str, str]:
    """The one ``Record:`` line of the output: (commit, tree, changes as the line says them)."""
    lines = [line for line in stdout.splitlines() if line.startswith("Record:")]
    assert len(lines) == 1, stdout
    found = RECORD_LINE.fullmatch(lines[0])
    assert found, lines[0]
    return found["commit"], found["tree"], found["changes"]


def _kept(instance: Path, *, unknown_time: bool = False) -> dict[str, str]:
    """deployed.txt: exactly four lines, in this order, each in its form (with
    ``unknown_time``, the time says "unknown" instead of a time near now)."""
    text = (instance / "deployed.txt").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert [line.split("=", 1)[0] for line in lines] == [
        "DEPLOYED_AT",
        "COMMIT",
        "TREE",
        "CHANGES",
    ], text
    kept = dict(line.split("=", 1) for line in lines)
    if unknown_time:
        assert kept["DEPLOYED_AT"] == "unknown", text
    else:
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", kept["DEPLOYED_AT"]), text
        stamp = datetime.strptime(kept["DEPLOYED_AT"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        assert abs((datetime.now(UTC) - stamp).total_seconds()) < 120, text
    assert re.fullmatch(r"[0-9a-f]{40}|unknown", kept["COMMIT"]), text
    assert re.fullmatch(r"[0-9a-f]{40}|unknown", kept["TREE"]), text
    assert re.fullmatch(r"[0-9]+|unknown", kept["CHANGES"]), text
    return kept


def _kept_changes(printed: str) -> str:
    return "0" if printed == "none" else printed


def _listed(stderr: str) -> list[str] | None:
    """The files listed under the heading on standard error, sorted; None without a heading."""
    lines = stderr.splitlines()
    if HEADING not in lines:
        return None
    assert lines.count(HEADING) == 1, stderr
    return sorted(lines[lines.index(HEADING) + 1 :])


def _snapshot(base: Path) -> dict[str, object]:
    found: dict[str, object] = {}
    for path in sorted(base.rglob("*")):
        key = str(path.relative_to(base))
        if path.is_symlink():
            found[key] = ("link", os.readlink(path))
        elif path.is_dir():
            found[key] = ("dir",)
        else:
            found[key] = (path.read_bytes(), path.stat().st_mtime_ns)
    return found


def _assert_unknown_everywhere(
    repo: Repo,
    base: Path,
    *,
    env: dict[str, str] | None = None,
    path: str | None = None,
) -> None:
    """No git answer: the dry run and the deploy go on as before, with the same exit code and
    output, the record says "unknown" three times, and no commit-like value appears."""
    dry = _go(repo.script, base, "--dry-run", env=env, path=path)
    assert dry.returncode == 0, dry.stderr
    assert dry.stdout.splitlines()[:3] == [
        "Would deploy to the test HA named in devenv/local.env:",
        "VT and SmartPI: as vendored.",
        "Home Assistant: the version the instance runs.",
    ]
    assert any(
        line.endswith("custom_components/vtherm_smart_boiler/manifest.json")
        for line in (dry.stdout.splitlines()[3:])
    )
    assert _record(dry.stdout) == UNKNOWN_RECORD
    assert HEADING not in dry.stderr
    real = _go(repo.script, base, "--ha", "2026.1.1", env=env, path=path)
    assert real.returncode == 0, real.stderr
    assert "Deployed to host.invalid" in real.stdout
    assert _record(real.stdout) == UNKNOWN_RECORD
    assert HEADING not in real.stderr
    kept = _kept(repo.instance)
    assert (kept["COMMIT"], kept["TREE"], kept["CHANGES"]) == UNKNOWN_RECORD
    assert _env(repo.instance)["HA_VERSION"] == "2026.1.1"
    everything = dry.stdout + real.stdout + (repo.instance / "deployed.txt").read_text()
    assert not re.search(r"[0-9a-f]{40}", everything), everything


# --- The record, where the root is a repository of its own ---


def test_the_dry_run_names_the_commit_and_tree(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[:3] == [
        "Would deploy to the test HA named in devenv/local.env:",
        "VT and SmartPI: as vendored.",
        "Home Assistant: the version the instance runs.",
    ]
    assert len(repo.commit) == 40
    assert lines[3] == (
        f"Record: commit {repo.commit}, tree {repo.tree}, "
        "uncommitted changes in the deployed paths: none."
    )
    names = {line.split()[-1] for line in lines[4:]}
    assert {"compose.yaml", f"{PLUGIN}/manifest.json"} <= names
    assert "deployed.txt" not in names
    assert result.stderr == ""
    assert "DEPLOYED_AT" not in result.stdout  # the time is in the kept file only


def test_the_dry_run_shows_the_commit_the_head_names_after_a_new_commit(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write(repo.root, f"{PLUGIN}/added.py", "x = 1\n")
    _git(repo.root, "add", PLUGIN)
    _git(repo.root, "commit", "-q", "-m", "second")
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    new_commit = _git(repo.root, "rev-parse", "HEAD")
    assert new_commit != repo.commit
    assert _record(result.stdout) == (
        new_commit,
        _git(repo.root, "rev-parse", "HEAD^{tree}"),
        "none",
    )


def test_a_detached_head_is_recorded(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _git(repo.root, "checkout", "-q", "--detach")
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "none")


def test_a_deploy_keeps_the_record_beside_the_instance(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    result = _deploy(repo, tmp_path)
    assert result.returncode == 0, result.stderr
    kept = _kept(repo.instance)
    assert (kept["COMMIT"], kept["TREE"], kept["CHANGES"]) == (repo.commit, repo.tree, "0")
    lines = result.stdout.splitlines()
    deployed = next(i for i, line in enumerate(lines) if line.startswith("Deployed to "))
    printed = next(i for i, line in enumerate(lines) if line.startswith("Record:"))
    assert printed > deployed
    assert _record(result.stdout) == (repo.commit, repo.tree, "none")
    assert "DEPLOYED_AT" not in result.stdout
    assert HEADING not in result.stderr
    # The record is its own file: the instance's .env keeps its five settings, nothing more.
    assert set(_env(repo.instance)) == {
        "HA_CONTAINER",
        "HA_PORT",
        "TZ",
        "HA_VERSION",
        "COMPOSE_FILE",
    }
    assert (repo.instance / PLUGIN / "manifest.json").is_file()


def test_the_dry_run_and_the_deploy_record_the_same_state(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _append(repo.root, f"{PLUGIN}/manifest.json")
    _write(repo.root, "sim/custom_components/boiler_sim/extra.py", "x = 1\n")
    dry = _go(repo.script, tmp_path, "--dry-run")
    real = _deploy(repo, tmp_path)
    assert dry.returncode == 0, dry.stderr
    assert real.returncode == 0, real.stderr
    assert _record(dry.stdout) == _record(real.stdout) == (repo.commit, repo.tree, "2")
    assert _listed(dry.stderr) == _listed(real.stderr)
    assert _kept(repo.instance)["CHANGES"] == "2"


def test_the_deploy_time_is_utc_whatever_the_machines_zone(tmp_path: Path) -> None:
    """DEPLOYED_AT is the deploying machine's UTC time: a zone far from UTC, set in the
    environment and in the local file, does not move it."""
    repo = _repo(tmp_path)
    local = repo.root / "devenv/local.env"
    local.write_text(local.read_text(encoding="utf-8") + "export TZ=UTC-14\n", encoding="utf-8")
    result = _deploy(repo, tmp_path, env={"TZ": "UTC-14"})
    assert result.returncode == 0, result.stderr
    assert _kept(repo.instance)["DEPLOYED_AT"].endswith("Z")  # _kept checks it is near UTC now


def test_the_record_of_the_real_checkout(tmp_path: Path) -> None:
    """The script run from the repository itself (a work tree may keep its git folder
    elsewhere): the commit and tree of its HEAD."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for tool in ("ssh", "scp", "rsync", "sftp"):
        fake = bin_dir / tool
        fake.write_text("#!/bin/sh\nexit 97\n")
        fake.chmod(0o755)
    done = _go(SCRIPT, tmp_path, "--dry-run", "--own-vt", cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    commit, tree, changes = _record(done.stdout)
    assert commit == _git(ROOT, "rev-parse", "HEAD")
    assert tree == _git(ROOT, "rev-parse", "HEAD^{tree}")
    assert changes != "unknown"


@pytest.mark.parametrize("name", ["a b", "it's"])
def test_a_root_whose_path_has_a_space_or_a_quote_is_recorded(tmp_path: Path, name: str) -> None:
    base = tmp_path / name
    base.mkdir()
    repo = _repo(base)
    result = _go(repo.script, base, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "none")


def test_a_root_reached_through_a_link_is_recorded(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    link = tmp_path / "link"
    link.symlink_to(repo.root, target_is_directory=True)
    result = _go(link / "scripts/deploy_test.sh", tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "none")


def test_the_record_does_not_depend_on_the_working_directory(tmp_path: Path) -> None:
    """The script is run from another repository: the record is still its own root's."""
    repo = _repo(tmp_path)
    other = tmp_path / "elsewhere"
    other.mkdir()
    _write(other, "file.txt", "other\n")
    _git(other, "init", "-q")
    _git(other, "config", "user.name", "Test")
    _git(other, "config", "user.email", "test@example.invalid")
    _git(other, "add", "file.txt")
    _git(other, "commit", "-q", "-m", "other")
    assert _git(other, "rev-parse", "HEAD") != repo.commit
    result = _go(repo.script, tmp_path, "--dry-run", cwd=other)
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "none")


def test_own_vt_records_the_same_way(tmp_path: Path) -> None:
    repo = _repo(tmp_path, vendor=False)
    (repo.instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    for name in ("versatile_thermostat", "vtherm_smartpi"):
        own = repo.instance / "config/custom_components" / name
        own.mkdir(parents=True)
        (own / "manifest.json").write_text('{"version": "own"}', encoding="utf-8")
    dry = _go(repo.script, tmp_path, "--dry-run", "--own-vt")
    assert dry.returncode == 0, dry.stderr
    result = _go(repo.script, tmp_path, "--own-vt")
    assert result.returncode == 0, result.stderr
    assert _record(dry.stdout) == _record(result.stdout) == (repo.commit, repo.tree, "none")
    assert _kept(repo.instance)["COMMIT"] == repo.commit


# --- Uncommitted changes in the deployed paths ---


@pytest.mark.parametrize("path", DEPLOYED_FILES)
def test_a_change_in_each_deployed_path_is_counted(tmp_path: Path, path: str) -> None:
    repo = _repo(tmp_path)
    _append(repo.root, path)
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "1")
    assert _listed(result.stderr) == [f" M {path}"]


def _modify(root: Path) -> None:
    _append(root, f"{PLUGIN}/manifest.json")


def _stage(root: Path) -> None:
    _modify(root)
    _git(root, "add", f"{PLUGIN}/manifest.json")


def _modify_after_staging(root: Path) -> None:
    _stage(root)
    _append(root, f"{PLUGIN}/manifest.json")


def _delete(root: Path) -> None:
    (root / PLUGIN / "manifest.json").unlink()


def _stage_deletion(root: Path) -> None:
    _git(root, "rm", "-q", f"{PLUGIN}/manifest.json")


def _stage_new(root: Path) -> None:
    _write(root, f"{PLUGIN}/new.py", "x = 1\n")
    _git(root, "add", f"{PLUGIN}/new.py")


def _untracked(root: Path) -> None:
    _write(root, f"{PLUGIN}/new.py", "x = 1\n")


def _ignored(root: Path) -> None:
    _write(root, f"{PLUGIN}/cache.ignored", "x\n")


@pytest.mark.parametrize(
    ("change", "code", "name"),
    [
        (_modify, " M", "manifest.json"),
        (_stage, "M ", "manifest.json"),
        (_modify_after_staging, "MM", "manifest.json"),
        (_delete, " D", "manifest.json"),
        (_stage_deletion, "D ", "manifest.json"),
        (_stage_new, "A ", "new.py"),
        (_untracked, "??", "new.py"),
        (_ignored, "!!", "cache.ignored"),
    ],
    ids=[
        "modified",
        "staged",
        "modified_after_staging",
        "deleted",
        "staged_deletion",
        "staged_new",
        "untracked",
        "ignored",
    ],
)
def test_every_kind_of_change_is_counted_and_listed(
    tmp_path: Path, change: object, code: str, name: str
) -> None:
    repo = _repo(tmp_path)
    change(repo.root)  # type: ignore[operator]
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "1")
    assert _listed(result.stderr) == [f"{code} {PLUGIN}/{name}"]
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert _record(real.stdout) == (repo.commit, repo.tree, "1")
    assert _listed(real.stderr) == [f"{code} {PLUGIN}/{name}"]
    assert _kept(repo.instance)["CHANGES"] == "1"


def test_each_changed_file_is_counted_once_and_all_are_listed(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _modify_after_staging(repo.root)  # staged and changed again: one file
    (repo.root / "sim/custom_components/boiler_sim/manifest.json").unlink()
    _write(repo.root, "sim/custom_components/j4_faults/data/a.json", "{}\n")
    _write(repo.root, "sim/custom_components/j4_faults/data/b.json", "{}\n")
    _ignored(repo.root)
    _append(repo.root, "devenv/compose.yaml")
    expected = sorted(
        [
            f"MM {PLUGIN}/manifest.json",
            " D sim/custom_components/boiler_sim/manifest.json",
            "?? sim/custom_components/j4_faults/data/a.json",
            "?? sim/custom_components/j4_faults/data/b.json",
            f"!! {PLUGIN}/cache.ignored",
            " M devenv/compose.yaml",
        ]
    )
    dry = _go(repo.script, tmp_path, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "6")
    assert _listed(dry.stderr) == expected
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert _record(real.stdout) == (repo.commit, repo.tree, "6")
    assert _listed(real.stderr) == expected
    assert _kept(repo.instance)["CHANGES"] == "6"


@pytest.mark.parametrize(
    "gitignore",
    ["*.ignored\n", "*.ignored\n__pycache__/\n*.pyc\n"],
    ids=["seen_by_git", "ignored_by_git"],
)
def test_pycache_folders_and_pyc_files_are_not_counted(tmp_path: Path, gitignore: str) -> None:
    """The stream leaves them out, so what git sees there is not what is deployed."""
    repo = _repo(tmp_path, gitignore=gitignore)
    for relative in (
        f"{PLUGIN}/__pycache__/module.cpython-314.pyc",
        f"{PLUGIN}/__pycache__/notes.txt",
        f"{PLUGIN}/stray.pyc",
        "sim/custom_components/boiler_sim/__pycache__/other.cpython-314.pyc",
        "sim/custom_components/j4_faults/sub/__pycache__/more.txt",
        "sim/custom_components/opentherm_gw/stray.pyc",
    ):
        _write(repo.root, relative, "x\n")
    dry = _go(repo.script, tmp_path, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "none")
    assert _listed(dry.stderr) is None
    assert dry.stderr == ""
    _untracked(repo.root)  # one real change beside them: only that one
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert _record(real.stdout) == (repo.commit, repo.tree, "1")
    assert _listed(real.stderr) == [f"?? {PLUGIN}/new.py"]
    assert _kept(repo.instance)["CHANGES"] == "1"


@pytest.mark.parametrize("relative", OUTSIDE_FILES)
def test_a_changed_file_outside_the_deployed_paths_is_not_counted(
    tmp_path: Path, relative: str
) -> None:
    repo = _repo(tmp_path)
    _append(repo.root, relative)
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "none")
    assert result.stderr == ""


@pytest.mark.parametrize(
    "relative",
    [
        "docs/new.md",
        "docs/skipped.ignored",
        "devenv/config/new.yaml",
        "devenv/local.env.bak",
        "custom_components/vtherm_smart_boiler_extra/new.py",
        "custom_components/vtherm_smart_boiler.bak/new.py",
        "sim/custom_components/other_sim/new.py",
        "sim/custom_components/boiler_sim_extra/new.py",
        "vendor/custom_components/versatile_thermostat/extra.py",
        "tests/__pycache__/x.pyc",
    ],
)
def test_a_new_file_outside_the_deployed_paths_is_not_counted(
    tmp_path: Path, relative: str
) -> None:
    repo = _repo(tmp_path)
    _write(repo.root, relative, "x\n")
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "none")
    assert result.stderr == ""


def test_a_deleted_file_outside_the_deployed_paths_is_not_counted(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo.root / "docs/guide.md").unlink()
    (repo.root / "devenv/config/other.yaml").unlink()
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "none")


@pytest.mark.parametrize(
    ("arguments", "path", "counted"),
    [
        ((), "devenv/config/configuration.yaml", True),
        ((), "devenv/config/starts.yaml", False),
        ((), "devenv/config/other.yaml", False),
        (("--config", "starts"), "devenv/config/starts.yaml", True),
        (("--config", "starts"), "devenv/config/configuration.yaml", False),
        (("--config", "starts"), "devenv/config/other.yaml", False),
        (("--config", "starts", "--instance", "2"), "devenv/config/starts.yaml", True),
    ],
    ids=[
        "default_changed",
        "default_other_starts",
        "default_other_other",
        "starts_changed",
        "starts_other_configuration",
        "starts_other_other",
        "starts_instance_2",
    ],
)
def test_only_the_chosen_configuration_counts(
    tmp_path: Path, arguments: tuple[str, ...], path: str, counted: bool
) -> None:
    repo = _repo(tmp_path)
    _append(repo.root, path)
    result = _go(repo.script, tmp_path, "--dry-run", *arguments)
    assert result.returncode == 0, result.stderr
    if counted:
        assert _record(result.stdout) == (repo.commit, repo.tree, "1")
        assert _listed(result.stderr) == [f" M {path}"]
    else:
        assert _record(result.stdout) == (repo.commit, repo.tree, "none")
        assert result.stderr == ""


def test_a_chosen_configuration_that_git_does_not_know_yet_is_counted(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write(repo.root, "devenv/config/fresh.yaml", "{}\n")
    result = _go(repo.script, tmp_path, "--dry-run", "--config", "fresh")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "1")
    assert _listed(result.stderr) == ["?? devenv/config/fresh.yaml"]


def test_a_file_with_quotes_and_shell_text_in_its_name_is_only_counted(tmp_path: Path) -> None:
    """A name is data: it is counted and listed, and nothing of it runs here or on the host."""
    repo = _repo(tmp_path)
    _write(repo.root, f"{PLUGIN}/a b'c$(touch INJECTED)`touch INJECTED`.py", "x = 1\n")
    dry = _go(repo.script, tmp_path, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "1")
    listed = _listed(dry.stderr)
    assert listed is not None
    assert len(listed) == 1
    assert "INJECTED" in listed[0]
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert _record(real.stdout) == (repo.commit, repo.tree, "1")
    assert _kept(repo.instance)["CHANGES"] == "1"
    assert not list(tmp_path.rglob("INJECTED"))


# --- Each deploy's record, and the refusals ---


def test_each_deploy_replaces_the_record(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    first = _deploy(repo, tmp_path)
    assert first.returncode == 0, first.stderr
    one = _kept(repo.instance)
    assert (one["COMMIT"], one["TREE"], one["CHANGES"]) == (repo.commit, repo.tree, "0")
    _write(repo.root, f"{PLUGIN}/added.py", "x = 1\n")
    _git(repo.root, "add", PLUGIN)
    _git(repo.root, "commit", "-q", "-m", "second")
    new_commit = _git(repo.root, "rev-parse", "HEAD")
    new_tree = _git(repo.root, "rev-parse", "HEAD^{tree}")
    second = _deploy(repo, tmp_path)
    assert second.returncode == 0, second.stderr
    two = _kept(repo.instance)
    assert (two["COMMIT"], two["TREE"], two["CHANGES"]) == (new_commit, new_tree, "0")
    assert new_commit != one["COMMIT"]
    assert new_tree != one["TREE"]
    _append(repo.root, f"{PLUGIN}/added.py")
    third = _deploy(repo, tmp_path)
    assert third.returncode == 0, third.stderr
    three = _kept(repo.instance)  # still four lines: replaced, not appended to
    assert (three["COMMIT"], three["TREE"], three["CHANGES"]) == (new_commit, new_tree, "1")


def test_each_instance_keeps_its_own_record(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    second = tmp_path / "instance2"
    second.mkdir()
    (second / ".vtherm-smart-boiler-test-ha").write_text("", encoding="utf-8")
    local = repo.root / "devenv/local.env"
    local.write_text(
        local.read_text(encoding="utf-8") + f"TEST_HA_DIR_2='{second}'\n", encoding="utf-8"
    )
    assert _deploy(repo, tmp_path).returncode == 0
    _write(repo.root, f"{PLUGIN}/added.py", "x = 1\n")
    _git(repo.root, "add", PLUGIN)
    _git(repo.root, "commit", "-q", "-m", "second")
    new_commit = _git(repo.root, "rev-parse", "HEAD")
    _append(repo.root, f"{PLUGIN}/added.py")
    result = _deploy(repo, tmp_path, "--instance", "2")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout)[0] == new_commit
    first_kept = _kept(repo.instance)
    second_kept = _kept(second)
    assert (first_kept["COMMIT"], first_kept["CHANGES"]) == (repo.commit, "0")
    assert (second_kept["COMMIT"], second_kept["CHANGES"]) == (new_commit, "1")
    assert (repo.instance / ".env").read_text() != (second / ".env").read_text()


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
@pytest.mark.parametrize("case", ["no_marker", "unknown_version", "own_vt_without_vt"])
def test_a_deploy_that_stops_before_anything_changes_leaves_the_record_as_it_was(
    tmp_path: Path, case: str, earlier: bool
) -> None:
    repo = _repo(tmp_path, vendor=case != "own_vt_without_vt")
    arguments: tuple[str, ...] = ()
    if case == "no_marker":
        (repo.instance / ".vtherm-smart-boiler-test-ha").unlink()
        arguments, code = ("--ha", "2026.1.1"), 3
    elif case == "unknown_version":
        code = 4
    else:
        (repo.instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
        arguments, code = ("--own-vt",), 5
    old = b"DEPLOYED_AT=old\nCOMMIT=old\nTREE=old\nCHANGES=\xff\n"
    if earlier:
        (repo.instance / "deployed.txt").write_bytes(old)
    result = _go(repo.script, tmp_path, *arguments)
    assert result.returncode == code, result.stderr
    assert "Deployed to" not in result.stdout
    assert "Record:" not in result.stdout
    if earlier:
        assert (repo.instance / "deployed.txt").read_bytes() == old
    else:
        assert not (repo.instance / "deployed.txt").exists()


# --- The dry run changes nothing ---


def test_the_dry_run_writes_nothing_not_even_into_the_repository(tmp_path: Path) -> None:
    """A plain ``git status`` refreshes the index file when a tracked file's time moved: the
    dry run must leave every byte and time under the root, the repository's folder included,
    as it was, and write no deployed.txt anywhere."""
    repo = _repo(tmp_path)
    tracked = repo.root / PLUGIN / "manifest.json"
    later = tracked.stat().st_mtime + 10
    os.utime(tracked, (later, later))  # same content, another time
    _untracked(repo.root)
    before = _snapshot(tmp_path)
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "1")
    assert _snapshot(tmp_path) == before
    assert not list(tmp_path.rglob("deployed.txt"))
    assert _git(repo.root, "status", "--porcelain", "--", "custom_components") == (
        f"?? {PLUGIN}/new.py"
    )


# --- No git answer: the record says unknown, never a commit ---


@pytest.fixture(scope="session")
def path_without_git(tmp_path_factory: pytest.TempPathFactory) -> str:
    """A PATH with every tool of the machine's own PATH but git."""
    folder = tmp_path_factory.mktemp("without-git")
    seen: set[str] = set()
    for directory in os.environ["PATH"].split(os.pathsep):
        if not directory or not Path(directory).is_dir():
            continue
        for entry in Path(directory).iterdir():
            if entry.name in seen or entry.name.startswith("git"):
                continue
            if entry.is_file() and os.access(entry, os.X_OK):
                (folder / entry.name).symlink_to(entry)
                seen.add(entry.name)
    assert shutil.which("git", path=str(folder)) is None
    return f"{folder}"


@pytest.fixture(scope="session")
def path_without_grep(tmp_path_factory: pytest.TempPathFactory) -> str:
    """A PATH with every tool of the machine's own PATH but grep."""
    folder = tmp_path_factory.mktemp("without-grep")
    seen: set[str] = set()
    for directory in os.environ["PATH"].split(os.pathsep):
        if not directory or not Path(directory).is_dir():
            continue
        for entry in Path(directory).iterdir():
            if entry.name in seen or entry.name in ("grep", "egrep", "fgrep"):
                continue
            if entry.is_file() and os.access(entry, os.X_OK):
                (folder / entry.name).symlink_to(entry)
                seen.add(entry.name)
    assert shutil.which("grep", path=str(folder)) is None
    return f"{folder}"


def test_a_root_without_a_repository_says_unknown(tmp_path: Path) -> None:
    repo = _repo(tmp_path, repo=False)
    _assert_unknown_everywhere(repo, tmp_path, env={"GIT_CEILING_DIRECTORIES": str(tmp_path)})


def test_a_root_inside_this_repository_says_unknown(tmp_path: Path) -> None:
    """pytest's folders live under the repository's .tmp/: a copied root without a repository
    of its own sits inside the checkout, whose commit is never its record."""
    repo = _repo(tmp_path, repo=False)
    _assert_unknown_everywhere(repo, tmp_path)


def test_a_root_inside_another_repository_says_unknown(tmp_path: Path) -> None:
    base = tmp_path / "outer"
    base.mkdir()
    repo = _repo(base, repo=False)
    _git(base, "init", "-q")
    _git(base, "config", "user.name", "Test")
    _git(base, "config", "user.email", "test@example.invalid")
    _git(base, "add", "-A")
    _git(base, "commit", "-q", "-m", "outer")
    outer_commit = _git(base, "rev-parse", "HEAD")
    outer_tree = _git(base, "rev-parse", "HEAD^{tree}")
    _assert_unknown_everywhere(repo, base)
    for value in (outer_commit, outer_tree):
        assert value not in (repo.instance / "deployed.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize("damage", ["empty_git_folder", "broken_head"])
def test_a_damaged_repository_says_unknown(tmp_path: Path, damage: str) -> None:
    repo = _repo(tmp_path, repo=damage == "broken_head")
    if damage == "empty_git_folder":
        (repo.root / ".git").mkdir()
    else:
        (repo.root / ".git/HEAD").write_text("not a reference\n", encoding="utf-8")
    _assert_unknown_everywhere(repo, tmp_path)


def test_a_repository_without_a_commit_says_unknown(tmp_path: Path) -> None:
    repo = _repo(tmp_path, commit=False)
    _write(repo.root, f"{PLUGIN}/new.py", "x = 1\n")  # files are there, staged or not
    _assert_unknown_everywhere(repo, tmp_path)


def test_a_repository_of_another_hash_form_says_unknown(tmp_path: Path) -> None:
    """A SHA-256 repository's commit is 64 digits: not the form the record takes."""
    repo = _repo(tmp_path, sha256=True)
    assert len(_git(repo.root, "rev-parse", "HEAD")) == 64
    _assert_unknown_everywhere(repo, tmp_path)


def test_without_git_in_the_path_the_record_says_unknown(
    tmp_path: Path, path_without_git: str
) -> None:
    repo = _repo(tmp_path)
    path = f"{tmp_path / 'bin'}{os.pathsep}{path_without_git}"
    _assert_unknown_everywhere(repo, tmp_path, path=path)


@pytest.mark.parametrize(
    "output",
    [b"", b"fatal: something broke\n", f"{FIXED_HASH}\n".encode()],
    ids=["silent", "text", "hash"],
)
def test_a_git_that_fails_says_unknown(tmp_path: Path, output: bytes) -> None:
    repo = _repo(tmp_path)
    (tmp_path / "answer.bin").write_bytes(output)
    stand_in = tmp_path / "bin/git"
    stand_in.write_text(f'#!/bin/sh\ncat "{tmp_path}/answer.bin"\nexit 1\n')
    stand_in.chmod(0o755)
    _assert_unknown_everywhere(repo, tmp_path)


@pytest.mark.parametrize(
    "answer",
    [
        "quote",
        "command_substitution",
        "backticks",
        "semicolon",
        "short_hash",
        "too_short",
        "too_long",
        "upper_case",
        "two_lines",
        "hash_then_command",
        "text_after_hash",
        "empty",
    ],
)
def test_a_git_answer_in_another_form_says_unknown_and_runs_nothing(
    tmp_path: Path, answer: str
) -> None:
    """A stand-in git passes everything on to the real one except a lone hash, which it
    replaces: whatever it says instead is data, never a record and never a command."""
    assert GIT
    repo = _repo(tmp_path)
    injected = tmp_path / "INJECTED"
    payloads = {
        "quote": f"abc'; touch {injected}; echo '\n",
        "command_substitution": f"$(touch {injected})\n",
        "backticks": f"`touch {injected}`\n",
        "semicolon": f"{FIXED_HASH}; touch {injected}\n",
        "short_hash": f"{FIXED_HASH[:7]}\n",
        "too_short": f"{FIXED_HASH[:39]}\n",
        "too_long": f"{FIXED_HASH}0\n",
        "upper_case": f"{FIXED_HASH.upper()}\n",
        "two_lines": f"{FIXED_HASH}\n{FIXED_HASH}\n",
        "hash_then_command": f"{FIXED_HASH}\ntouch {injected}\n",
        "text_after_hash": f"{FIXED_HASH} extra\n",
        "empty": "",
    }
    bin_dir = tmp_path / "bin"
    (bin_dir / "payload.bin").write_text(payloads[answer], encoding="utf-8")
    stand_in = bin_dir / "git"
    stand_in.write_text(
        "#!/bin/sh\n"
        f'tmp="{bin_dir}/answer.$$"\n'
        f'"{GIT}" "$@" > "$tmp"\n'
        "status=$?\n"
        'if [ -s "$tmp" ] && ! grep -Eav \'^[0-9a-f]{40}$\' "$tmp" > /dev/null; then\n'
        f'    cat "{bin_dir}/payload.bin"\n'
        "else\n"
        '    cat "$tmp"\n'
        "fi\n"
        'rm -f "$tmp"\n'
        "exit $status\n"
    )
    stand_in.chmod(0o755)
    _assert_unknown_everywhere(repo, tmp_path)
    assert not list(tmp_path.rglob("INJECTED"))
    assert FIXED_HASH not in (repo.instance / "deployed.txt").read_text(encoding="utf-8")


def test_an_unreadable_index_keeps_the_commit_and_says_unknown_for_the_changes(
    tmp_path: Path,
) -> None:
    repo = _repo(tmp_path)
    (repo.root / ".git/index").write_bytes(b"not an index")
    dry = _go(repo.script, tmp_path, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "unknown")
    assert HEADING not in dry.stderr
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert _record(real.stdout) == (repo.commit, repo.tree, "unknown")
    kept = _kept(repo.instance)
    assert (kept["COMMIT"], kept["TREE"], kept["CHANGES"]) == (repo.commit, repo.tree, "unknown")


@pytest.mark.parametrize(
    ("case", "code"),
    [("no_marker", 3), ("unknown_version", 4), ("own_vt_without_vt", 5)],
)
def test_no_git_answer_changes_no_refusal(
    tmp_path: Path, path_without_git: str, case: str, code: int
) -> None:
    """A refused deploy refuses with the same exit code whether or not git answers."""
    repo = _repo(tmp_path, vendor=case != "own_vt_without_vt")
    arguments: tuple[str, ...] = ()
    if case == "no_marker":
        (repo.instance / ".vtherm-smart-boiler-test-ha").unlink()
        arguments = ("--ha", "2026.1.1")
    elif case == "own_vt_without_vt":
        (repo.instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
        arguments = ("--own-vt",)
    result = _go(
        repo.script,
        tmp_path,
        *arguments,
        path=f"{tmp_path / 'bin'}{os.pathsep}{path_without_git}",
    )
    assert result.returncode == code, result.stderr
    assert not (repo.instance / "deployed.txt").exists()


# --- The calling environment's git variables are ignored ---


def _other_repository(tmp_path: Path) -> Path:
    other = tmp_path / "other"
    other.mkdir()
    _write(other, "file.txt", "other\n")
    _git(other, "init", "-q")
    _git(other, "config", "user.name", "Test")
    _git(other, "config", "user.email", "test@example.invalid")
    _git(other, "add", "file.txt")
    _git(other, "commit", "-q", "-m", "other")
    return other


def _git_variables(name: str, other: Path, root: Path) -> dict[str, str]:
    variables = {
        "git_dir": {"GIT_DIR": f"{other}/.git"},
        "work_tree": {"GIT_WORK_TREE": f"{other}"},
        "index_file": {"GIT_INDEX_FILE": f"{other}/.git/index"},
        "git_dir_and_work_tree": {"GIT_DIR": f"{other}/.git", "GIT_WORK_TREE": f"{other}"},
        "all_three": {
            "GIT_DIR": f"{other}/.git",
            "GIT_WORK_TREE": f"{other}",
            "GIT_INDEX_FILE": f"{other}/.git/index",
        },
        "other_git_dir_over_this_root": {"GIT_DIR": f"{other}/.git", "GIT_WORK_TREE": f"{root}"},
        "git_dir_that_is_not_there": {"GIT_DIR": f"{other}/missing"},
    }
    return variables[name]


GIT_VARIABLE_CASES = [
    "git_dir",
    "work_tree",
    "index_file",
    "git_dir_and_work_tree",
    "all_three",
    "other_git_dir_over_this_root",
    "git_dir_that_is_not_there",
]


@pytest.mark.parametrize("name", GIT_VARIABLE_CASES)
def test_the_calling_environments_git_variables_do_not_change_the_record(
    tmp_path: Path, name: str
) -> None:
    repo = _repo(tmp_path)
    other = _other_repository(tmp_path)
    assert _git(other, "rev-parse", "HEAD") != repo.commit
    _append(repo.root, f"{PLUGIN}/manifest.json")
    variables = _git_variables(name, other, repo.root)
    dry = _go(repo.script, tmp_path, "--dry-run", env=variables)
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "1")
    assert _listed(dry.stderr) == [f" M {PLUGIN}/manifest.json"]
    real = _deploy(repo, tmp_path, env=variables)
    assert real.returncode == 0, real.stderr
    kept = _kept(repo.instance)
    assert (kept["COMMIT"], kept["TREE"], kept["CHANGES"]) == (repo.commit, repo.tree, "1")


@pytest.mark.parametrize("name", GIT_VARIABLE_CASES)
def test_the_calling_environments_git_variables_do_not_make_a_record_of_a_root_without_one(
    tmp_path: Path, name: str
) -> None:
    repo = _repo(tmp_path, repo=False)
    other = _other_repository(tmp_path)
    variables = _git_variables(name, other, repo.root)
    variables["GIT_CEILING_DIRECTORIES"] = str(tmp_path)
    _assert_unknown_everywhere(repo, tmp_path, env=variables)
    assert _git(other, "rev-parse", "HEAD") not in (repo.instance / "deployed.txt").read_text()


# --- After the review: the count is of files, one by one ---

IGNORE_CACHE = "*.ignored\ncache/\n"


@pytest.mark.parametrize(
    "folder",
    [
        PLUGIN,
        "sim/custom_components/boiler_sim",
        "sim/custom_components/opentherm_gw",
        "sim/custom_components/j4_faults",
    ],
)
def test_each_file_of_an_ignored_folder_counts_on_its_own(tmp_path: Path, folder: str) -> None:
    """A folder a .gitignore rule matches is no single entry: each file in it is a file the
    stream takes, so it counts and stands on its own line."""
    repo = _repo(tmp_path, gitignore=IGNORE_CACHE)
    names = ["a.txt", "b.txt", "deeper/c.txt"]
    for name in names:
        _write(repo.root, f"{folder}/cache/{name}", "x\n")
    expected = sorted(f"!! {folder}/cache/{name}" for name in names)
    dry = _go(repo.script, tmp_path, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "3")
    assert _listed(dry.stderr) == expected
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert _record(real.stdout) == (repo.commit, repo.tree, "3")
    assert _listed(real.stderr) == expected
    assert _kept(repo.instance)["CHANGES"] == "3"


def test_files_of_an_untracked_folder_count_one_by_one_without_the_pycache(
    tmp_path: Path,
) -> None:
    repo = _repo(tmp_path)
    for name in ("one.py", "deeper/two.py", "deeper/more/three.py"):
        _write(repo.root, f"{PLUGIN}/fresh/{name}", "x\n")
    _write(repo.root, f"{PLUGIN}/fresh/__pycache__/one.cpython-314.pyc", "x\n")
    _write(repo.root, f"{PLUGIN}/fresh/deeper/stray.pyc", "x\n")
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "3")
    assert _listed(result.stderr) == sorted(
        f"?? {PLUGIN}/fresh/{name}" for name in ("one.py", "deeper/two.py", "deeper/more/three.py")
    )


@pytest.mark.parametrize(
    "files",
    [
        ["__pycache__/x.pyc"],
        ["__pycache__/x.pyc", "__pycache__/deeper/y.pyc"],
        ["x.pyc", "deeper/__pycache__/y.pyc"],
        ["__pycache__/notes.txt"],
    ],
    ids=["one_pyc", "two_pyc", "pyc_and_nested_pycache", "other_file_in_pycache"],
)
def test_an_ignored_folder_holding_only_pycache_content_is_none(
    tmp_path: Path, files: list[str]
) -> None:
    repo = _repo(tmp_path, gitignore=IGNORE_CACHE)
    for name in files:
        _write(repo.root, f"{PLUGIN}/cache/{name}", "x\n")
    dry = _go(repo.script, tmp_path, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "none")
    assert dry.stderr == ""
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert _kept(repo.instance)["CHANGES"] == "0"


def test_pycache_content_is_left_out_of_a_folder_that_also_holds_files(tmp_path: Path) -> None:
    repo = _repo(tmp_path, gitignore=IGNORE_CACHE)
    for name in ("a.txt", "deeper/b.txt", "__pycache__/c.pyc", "d.pyc"):
        _write(repo.root, f"{PLUGIN}/cache/{name}", "x\n")
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "2")
    assert _listed(result.stderr) == [f"!! {PLUGIN}/cache/a.txt", f"!! {PLUGIN}/cache/deeper/b.txt"]


def test_only_a_folder_named_pycache_and_only_the_pyc_suffix_are_left_out(tmp_path: Path) -> None:
    """Names that merely look like the left-out ones are files the stream takes."""
    repo = _repo(tmp_path)
    _write(repo.root, f"{PLUGIN}/notes.pyc.txt", "x\n")
    _write(repo.root, f"{PLUGIN}/not__pycache__/file.py", "x\n")
    _write(repo.root, f"{PLUGIN}/left.pyc", "x\n")
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "2")
    assert _listed(result.stderr) == [
        f"?? {PLUGIN}/not__pycache__/file.py",
        f"?? {PLUGIN}/notes.pyc.txt",
    ]


@pytest.mark.parametrize(
    "relative",
    [
        "docs/cache/a.txt",
        "devenv/config/cache/a.txt",
        "custom_components/other_integration/cache/a.txt",
        "custom_components/vtherm_smart_boiler_extra/cache/a.txt",
        "sim/custom_components/boiler_sim_extra/cache/a.txt",
        "sim/cache/a.txt",
        "docs/skipped.ignored",
    ],
)
def test_an_ignored_file_or_folder_outside_the_deployed_paths_is_none(
    tmp_path: Path, relative: str
) -> None:
    repo = _repo(tmp_path, gitignore=IGNORE_CACHE)
    _write(repo.root, relative, "x\n")
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "none")
    assert result.stderr == ""


@pytest.mark.parametrize("gitignore", ["*.ignored\n", IGNORE_CACHE], ids=["untracked", "ignored"])
def test_an_empty_folder_is_no_file(tmp_path: Path, gitignore: str) -> None:
    repo = _repo(tmp_path, gitignore=gitignore)
    (repo.root / PLUGIN / "cache/empty/deeper").mkdir(parents=True)
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "none")


# --- After the review: the record's life on the host ---

ALL_COMPONENTS = [
    "vtherm_smart_boiler",
    "versatile_thermostat",
    "vtherm_smartpi",
    "boiler_sim",
    "opentherm_gw",
    "j4_faults",
]
OLD_RECORD = b"DEPLOYED_AT=old\nCOMMIT=old\nTREE=old\nCHANGES=\xff\n"


def _standin(
    base: Path,
    name: str,
    *,
    fail_on: str | None = None,
    log: Path | None = None,
    only: str | None = None,
    before_failing: str = "",
) -> None:
    """A stand-in for a tool the host's command uses, first in PATH. It hands every call on to
    the real tool, except: calls not matching ``only`` are never touched; with ``log`` each
    call is written down with whether deployed.txt is there at that moment; a call whose
    arguments contain ``fail_on`` runs ``before_failing`` and exits 1."""
    real = shutil.which(name)
    assert real, name
    lines = ["#!/bin/sh"]
    if only:
        lines.append(f'case " $*" in {only}) ;; *) exec "{real}" "$@" ;; esac')
    if log:
        lines.append(
            "if [ -e deployed.txt ] || [ -L deployed.txt ]; then state=present; "
            "else state=absent; fi"
        )
        lines.append(f'echo "{name} $state $*" >> "{log}"')
    if fail_on:
        before = f"{before_failing}; " if before_failing else ""
        lines.append(f'case "$*" in *"{fail_on}"*) {before}exit 1 ;; esac')
    lines.append(f'exec "{real}" "$@"')
    stand_in = base / "bin" / name
    stand_in.write_text("\n".join(lines) + "\n", encoding="utf-8")
    stand_in.chmod(0o755)


def _docker_standin(base: Path, log: Path, *, fail_on: str | None = None) -> None:
    """Writes each call with whether deployed.txt is there; fails where the arguments hold
    ``fail_on``."""
    lines = [
        "#!/bin/sh",
        "if [ -f deployed.txt ]; then r=present; else r=absent; fi",
        f'echo "$* record=$r" >> "{log}"',
    ]
    if fail_on:
        lines.append(f'case "$*" in *"{fail_on}"*) exit 1 ;; esac')
    docker = base / "bin" / "docker"
    docker.write_text("\n".join(lines) + "\n", encoding="utf-8")
    docker.chmod(0o755)


def _unlock(folder: Path) -> None:
    if folder.exists():
        for path in [folder, *folder.rglob("*")]:
            if path.is_dir() and not path.is_symlink():
                path.chmod(0o755)


def _needs_permissions() -> None:
    if os.geteuid() == 0:
        pytest.skip("root ignores directory permissions: this case cannot be brought about")


def _assert_stopped(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode != 0
    assert "Deployed to" not in result.stdout
    assert "Record:" not in result.stdout


def _no_record(instance: Path) -> bool:
    path = instance / "deployed.txt"
    return not path.exists() and not path.is_symlink()


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
def test_the_earlier_record_goes_after_the_unpacking_and_before_the_first_replacement(
    tmp_path: Path, earlier: bool
) -> None:
    repo = _repo(tmp_path)
    steps = tmp_path / "steps.log"
    docker_log = tmp_path / "docker-state.log"
    _standin(tmp_path, "tar", log=steps, only='*" -x"*')
    _standin(tmp_path, "mv", log=steps)
    _docker_standin(tmp_path, docker_log)
    if earlier:
        (repo.instance / "deployed.txt").write_bytes(OLD_RECORD)
    result = _deploy(repo, tmp_path)
    assert result.returncode == 0, result.stderr
    entries = steps.read_text(encoding="utf-8").splitlines()
    assert entries[0].startswith("tar present " if earlier else "tar absent "), entries
    moves = [line for line in entries if line.startswith("mv ")]
    assert moves
    assert all(line.startswith("mv absent ") for line in moves), entries
    started = docker_log.read_text(encoding="utf-8").splitlines()
    assert len(started) == 2
    assert all(line.endswith("record=present") for line in started), started
    kept = _kept(repo.instance)
    assert (kept["COMMIT"], kept["TREE"], kept["CHANGES"]) == (repo.commit, repo.tree, "0")


def test_an_earlier_record_with_other_content_is_replaced_whole(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo.instance / "deployed.txt").write_bytes(OLD_RECORD * 20 + b"no end of line")
    result = _deploy(repo, tmp_path)
    assert result.returncode == 0, result.stderr
    kept = _kept(repo.instance)  # exactly four lines
    assert kept["COMMIT"] == repo.commit
    assert b"old" not in (repo.instance / "deployed.txt").read_bytes()


def test_a_read_only_earlier_record_is_replaced(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo.instance / "deployed.txt").write_bytes(OLD_RECORD)
    (repo.instance / "deployed.txt").chmod(0o444)
    result = _deploy(repo, tmp_path)
    assert result.returncode == 0, result.stderr
    assert _kept(repo.instance)["COMMIT"] == repo.commit


def test_an_earlier_record_that_is_a_link_is_replaced_not_followed(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    elsewhere = tmp_path / "elsewhere.txt"
    elsewhere.write_text("keep\n", encoding="utf-8")
    (repo.instance / "deployed.txt").symlink_to(elsewhere)
    result = _deploy(repo, tmp_path)
    assert result.returncode == 0, result.stderr
    assert not (repo.instance / "deployed.txt").is_symlink()
    assert elsewhere.read_text(encoding="utf-8") == "keep\n"
    assert _kept(repo.instance)["COMMIT"] == repo.commit


BREAKAGES = {
    "read_only_config_folder": None,
    "read_only_components_folder": None,
    "mv_fails_on_the_configuration": "config/configuration.yaml",
    "mv_fails_on_the_first_component": "custom_components/vtherm_smart_boiler",
    "mv_fails_on_the_last_component": "custom_components/j4_faults",
}


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
@pytest.mark.parametrize("breakage", list(BREAKAGES))
def test_a_deploy_that_breaks_off_half_way_leaves_no_record_at_all(
    tmp_path: Path, breakage: str, earlier: bool
) -> None:
    """Some files are replaced, not all: the host holds a mix, so neither the earlier record
    (it names the earlier files) nor a new one (the new files are not all there) may stand."""
    repo = _repo(tmp_path)
    instance = repo.instance
    locked: Path | None = None
    if breakage.startswith("read_only"):
        _needs_permissions()
        locked = instance / ("config" if "config" in breakage else "custom_components")
        locked.mkdir()
        locked.chmod(0o555)
    else:
        _standin(tmp_path, "mv", fail_on=BREAKAGES[breakage] or "")
    if earlier:
        (instance / "deployed.txt").write_bytes(OLD_RECORD)
    try:
        result = _deploy(repo, tmp_path)
    finally:
        if locked:
            locked.chmod(0o755)
    assert (instance / "compose.yaml").is_file()  # the break came after the first replacement
    _assert_stopped(result)
    assert _no_record(instance)
    assert not (instance / ".env").exists()
    assert not repo.log.exists()  # no container was started


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
@pytest.mark.parametrize("failing", ["up", "restart"])
@pytest.mark.parametrize("dirty", [False, True], ids=["clean", "uncommitted_change"])
def test_a_failed_start_of_the_containers_keeps_the_new_record(
    tmp_path: Path, failing: str, earlier: bool, dirty: bool
) -> None:
    repo = _repo(tmp_path)
    docker_log = tmp_path / "docker-state.log"
    _docker_standin(tmp_path, docker_log, fail_on=f"compose {failing}")
    if earlier:
        (repo.instance / "deployed.txt").write_bytes(OLD_RECORD)
    if dirty:
        _append(repo.root, f"{PLUGIN}/manifest.json")
    result = _deploy(repo, tmp_path)
    assert result.returncode != 0
    assert "Deployed to" not in result.stdout
    kept = _kept(repo.instance)
    assert (kept["COMMIT"], kept["TREE"], kept["CHANGES"]) == (
        repo.commit,
        repo.tree,
        "1" if dirty else "0",
    )
    for name in ALL_COMPONENTS:  # the files the record names are all in place
        assert (repo.instance / "custom_components" / name / "manifest.json").is_file(), name
    assert (repo.instance / "compose.yaml").is_file()
    assert (repo.instance / "config/configuration.yaml").is_file()
    started = docker_log.read_text(encoding="utf-8").splitlines()
    assert started[0].startswith("compose up")
    assert started[0].endswith("record=present")
    assert any(line.startswith(f"compose {failing}") for line in started)


# --- After the review: a failed unpacking stops the deploy ---


def _stale_incoming(instance: Path) -> None:
    """What an earlier deploy left in .incoming: a whole tree that would be put in place if the
    host's command went on."""
    stale = instance / ".incoming"
    for relative in ("compose.yaml", "compose.vendored.yaml", "config/configuration.yaml"):
        _write(stale, relative, "STALE\n")
    for name in ALL_COMPONENTS:
        _write(stale, f"custom_components/{name}/manifest.json", "STALE\n")


def _without_incoming(instance: Path) -> dict[str, object]:
    return {k: v for k, v in _snapshot(instance).items() if not k.startswith(".incoming")}


def _assert_nothing_replaced(
    result: subprocess.CompletedProcess[str], repo: Repo, before: dict[str, object]
) -> None:
    _assert_stopped(result)
    assert _without_incoming(repo.instance) == before  # files, .env and deployed.txt as they were
    assert not repo.log.exists()  # no container was started


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
@pytest.mark.parametrize("locked", ["whole_folder", "folder_inside"])
def test_an_old_incoming_folder_that_cannot_be_removed_stops_the_deploy(
    tmp_path: Path, locked: str, earlier: bool
) -> None:
    _needs_permissions()
    repo = _repo(tmp_path)
    instance = repo.instance
    _stale_incoming(instance)
    (instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    if earlier:
        (instance / "deployed.txt").write_bytes(OLD_RECORD)
    before = _without_incoming(instance)
    target = instance / ".incoming" / ("custom_components" if locked == "folder_inside" else "")
    target.chmod(0o555)
    try:
        result = _deploy(repo, tmp_path)
    finally:
        _unlock(instance / ".incoming")
    _assert_nothing_replaced(result, repo, before)
    assert (instance / "compose.yaml").read_text(encoding="utf-8") == OLD_COMPOSE


@pytest.mark.parametrize("earlier", [True, False], ids=["earlier_record", "no_earlier_record"])
@pytest.mark.parametrize("step", ["removing", "making", "extracting", "extracting_half"])
def test_each_step_of_the_unpacking_stops_the_deploy_when_it_fails(
    tmp_path: Path, step: str, earlier: bool
) -> None:
    repo = _repo(tmp_path)
    instance = repo.instance
    (instance / "compose.yaml").write_text(OLD_COMPOSE, encoding="utf-8")
    if step == "removing":
        _stale_incoming(instance)  # writable: only the stand-in refuses to remove it
        _standin(tmp_path, "rm", fail_on=".incoming")
    elif step == "making":
        _standin(tmp_path, "mkdir", fail_on=".incoming")
    elif step == "extracting":
        _standin(
            tmp_path,
            "tar",
            only='*" -x"*',
            fail_on="-x",
            before_failing="cat > /dev/null",
        )
    else:
        _standin(
            tmp_path,
            "tar",
            only='*" -x"*',
            fail_on="-x",
            before_failing="cat > /dev/null; printf 'PARTIAL\\n' > .incoming/compose.yaml",
        )
    if earlier:
        (instance / "deployed.txt").write_bytes(OLD_RECORD)
    before = _without_incoming(instance)
    result = _deploy(repo, tmp_path)
    _assert_nothing_replaced(result, repo, before)
    for path in instance.rglob("*"):
        if ".incoming" not in path.parts and path.is_file():
            assert b"STALE" not in path.read_bytes()
            assert b"PARTIAL" not in path.read_bytes()


def test_an_old_incoming_folder_that_can_be_removed_is_no_problem(tmp_path: Path) -> None:
    """Left by a deploy that broke off: removed, its files never put in place."""
    repo = _repo(tmp_path)
    _stale_incoming(repo.instance)
    _write(repo.instance / ".incoming", "extra/other.txt", "STALE\n")
    (repo.instance / "deployed.txt").write_bytes(OLD_RECORD)
    result = _deploy(repo, tmp_path)
    assert result.returncode == 0, result.stderr
    assert not (repo.instance / ".incoming").exists()
    for path in repo.instance.rglob("*"):
        if path.is_file():
            assert b"STALE" not in path.read_bytes(), path
    assert not (repo.instance / "extra").exists()
    kept = _kept(repo.instance)
    assert (kept["COMMIT"], kept["TREE"]) == (repo.commit, repo.tree)


# --- After the independent review: every git variable, the time, renames, the tree, the list ---

EXTRA_GIT_VARIABLES = {
    "common_dir_other": lambda o, r: {"GIT_COMMON_DIR": f"{o}/.git"},
    "common_dir_nonsense": lambda o, r: {"GIT_COMMON_DIR": f"{o}/missing"},
    "object_directory_other": lambda o, r: {"GIT_OBJECT_DIRECTORY": f"{o}/.git/objects"},
    "object_directory_nonsense": lambda o, r: {"GIT_OBJECT_DIRECTORY": f"{o}/missing"},
    "alternates_other": lambda o, r: {"GIT_ALTERNATE_OBJECT_DIRECTORIES": f"{o}/.git/objects"},
    "alternates_nonsense": lambda o, r: {"GIT_ALTERNATE_OBJECT_DIRECTORIES": "::/nowhere:"},
    "namespace": lambda o, r: {"GIT_NAMESPACE": "other"},
    "namespace_nonsense": lambda o, r: {"GIT_NAMESPACE": "../../x//"},
    "ceiling_the_root": lambda o, r: {"GIT_CEILING_DIRECTORIES": f"{r}"},
    "ceiling_nonsense": lambda o, r: {"GIT_CEILING_DIRECTORIES": "relative:/nowhere"},
    "parameters_quote_path": lambda o, r: {"GIT_CONFIG_PARAMETERS": "'core.quotepath'='false'"},
    "parameters_work_tree": lambda o, r: {"GIT_CONFIG_PARAMETERS": f"'core.worktree'='{o}'"},
    "parameters_nonsense": lambda o, r: {"GIT_CONFIG_PARAMETERS": "not a setting"},
    "count_hide_untracked": lambda o, r: {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "status.showUntrackedFiles",
        "GIT_CONFIG_VALUE_0": "no",
    },
    "count_branch_line": lambda o, r: {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "status.branch",
        "GIT_CONFIG_VALUE_0": "true",
    },
    "count_renames": lambda o, r: {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "status.renames",
        "GIT_CONFIG_VALUE_0": "copies",
    },
    "count_work_tree": lambda o, r: {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "core.worktree",
        "GIT_CONFIG_VALUE_0": f"{o}",
    },
    "count_nonsense": lambda o, r: {"GIT_CONFIG_COUNT": "many"},
    "count_without_its_key": lambda o, r: {"GIT_CONFIG_COUNT": "1"},
}


@pytest.mark.parametrize("name", list(EXTRA_GIT_VARIABLES))
def test_every_git_variable_of_the_calling_environment_is_ignored(
    tmp_path: Path, name: str
) -> None:
    """Pointed at another repository (the same branch name, another commit) or at nonsense, or
    a setting handed through the environment: the record is this checkout's, with its count and
    list, and never "unknown" because of them."""
    repo = _repo(tmp_path)
    other = _other_repository(tmp_path)
    assert _git(other, "rev-parse", "--abbrev-ref", "HEAD") == _git(
        repo.root, "rev-parse", "--abbrev-ref", "HEAD"
    )
    assert _git(other, "rev-parse", "HEAD") != repo.commit
    _modify(repo.root)
    _untracked(repo.root)
    variables = EXTRA_GIT_VARIABLES[name](other, repo.root)
    expected = sorted([f" M {PLUGIN}/manifest.json", f"?? {PLUGIN}/new.py"])
    dry = _go(repo.script, tmp_path, "--dry-run", env=variables)
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "2")
    assert _listed(dry.stderr) == expected
    real = _deploy(repo, tmp_path, env=variables)
    assert real.returncode == 0, real.stderr
    assert _record(real.stdout) == (repo.commit, repo.tree, "2")
    assert _listed(real.stderr) == expected
    kept = _kept(repo.instance)
    assert (kept["COMMIT"], kept["TREE"], kept["CHANGES"]) == (repo.commit, repo.tree, "2")


@pytest.mark.parametrize("name", list(EXTRA_GIT_VARIABLES))
def test_the_other_git_variables_make_no_record_of_a_root_without_one(
    tmp_path: Path, name: str
) -> None:
    repo = _repo(tmp_path, repo=False)
    other = _other_repository(tmp_path)
    variables = EXTRA_GIT_VARIABLES[name](other, repo.root)
    _assert_unknown_everywhere(repo, tmp_path, env=variables)
    assert _git(other, "rev-parse", "HEAD") not in (repo.instance / "deployed.txt").read_text()


QUOTE_PATH_SETTINGS = {
    "parameters": {"GIT_CONFIG_PARAMETERS": "'core.quotepath'='false'"},
    "count": {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "core.quotePath",
        "GIT_CONFIG_VALUE_0": "false",
    },
}


@pytest.mark.parametrize("setting", list(QUOTE_PATH_SETTINGS))
def test_a_quoting_setting_of_the_environment_does_not_change_the_list(
    tmp_path: Path, setting: str
) -> None:
    """A file of a non-ASCII name among the changes: the count, the printed line and the list
    are as without the setting."""
    repo = _repo(tmp_path)
    _write(repo.root, f"{PLUGIN}/café.py", "x = 1\n")
    _write(repo.root, f"{PLUGIN}/a b.py", "x = 1\n")
    without = _go(repo.script, tmp_path, "--dry-run")
    assert without.returncode == 0, without.stderr
    assert _record(without.stdout) == (repo.commit, repo.tree, "2")
    listed = _listed(without.stderr)
    assert listed is not None
    assert len(listed) == 2
    variables = QUOTE_PATH_SETTINGS[setting]
    with_setting = _go(repo.script, tmp_path, "--dry-run", env=variables)
    assert with_setting.returncode == 0, with_setting.stderr
    assert with_setting.stdout == without.stdout
    assert with_setting.stderr == without.stderr
    real = _deploy(repo, tmp_path, env=variables)
    assert real.returncode == 0, real.stderr
    assert _listed(real.stderr) == listed
    assert _kept(repo.instance)["CHANGES"] == "2"


# --- The time of the record ---

GOOD_TIME = "2026-12-20T19:50:26Z"
DATE_ANSWERS = {
    "fails": ("", 1),
    "fails_after_a_valid_time": (f"{GOOD_TIME}\n", 1),
    "prints_nothing": ("", 0),
    "other_form_text": ("Sun Dec 20 19:50:26 UTC 2026\n", 0),
    "other_form_space": ("2026-12-20 19:50:26\n", 0),
    "other_form_offset": ("2026-12-20T19:50:26+00:00\n", 0),
    "no_zone_mark": ("2026-12-20T19:50:26\n", 0),
    "lower_case_z": ("2026-12-20T19:50:26z\n", 0),
    "quote": ("'; touch {inj}; '\n", 0),
    "command_substitution": ("$(touch {inj})\n", 0),
    "backticks": ("`touch {inj}`\n", 0),
    "two_lines": (f"{GOOD_TIME}\n2026-12-20T19:50:27Z\n", 0),
    "valid_then_command": (f"{GOOD_TIME}\ntouch {{inj}}\n", 0),
    "valid_then_semicolon": (f"{GOOD_TIME}; touch {{inj}}\n", 0),
}


def _date_standin(base: Path, text: str, code: int) -> None:
    (base / "bin/date-answer.txt").write_text(text, encoding="utf-8")
    stand_in = base / "bin/date"
    stand_in.write_text(f'#!/bin/sh\ncat "{base}/bin/date-answer.txt"\nexit {code}\n')
    stand_in.chmod(0o755)


@pytest.mark.parametrize("answer", list(DATE_ANSWERS))
def test_a_time_that_is_not_in_the_form_says_unknown_and_the_deploy_goes_on(
    tmp_path: Path, answer: str
) -> None:
    repo = _repo(tmp_path)
    text, code = DATE_ANSWERS[answer]
    _date_standin(tmp_path, text.replace("{inj}", str(tmp_path / "INJECTED")), code)
    dry = _go(repo.script, tmp_path, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "none")
    assert not list(tmp_path.rglob("deployed.txt"))
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert "Deployed to host.invalid" in real.stdout
    assert _record(real.stdout) == (repo.commit, repo.tree, "none")
    kept = _kept(repo.instance, unknown_time=True)
    assert (kept["COMMIT"], kept["TREE"], kept["CHANGES"]) == (repo.commit, repo.tree, "0")
    assert not list(tmp_path.rglob("INJECTED"))
    assert sorted(path.name for path in repo.instance.iterdir()) == [
        ".env",
        ".vtherm-smart-boiler-test-ha",
        "compose.vendored.yaml",
        "compose.yaml",
        "config",
        "custom_components",
        "deployed.txt",
    ]


def test_a_time_in_the_form_is_kept_as_the_machine_gives_it(tmp_path: Path) -> None:
    """The other side of the boundary: a stand-in that answers in the form is taken whole."""
    repo = _repo(tmp_path)
    _date_standin(tmp_path, f"{GOOD_TIME}\n", 0)
    result = _deploy(repo, tmp_path)
    assert result.returncode == 0, result.stderr
    assert (repo.instance / "deployed.txt").read_text(encoding="utf-8").splitlines()[0] == (
        f"DEPLOYED_AT={GOOD_TIME}"
    )


# --- A renamed file counts as two ---


def _rename_staged(root: Path, old: str, new: str) -> None:
    (root / new).parent.mkdir(parents=True, exist_ok=True)
    _git(root, "mv", old, new)


def _rename_unstaged(root: Path, old: str, new: str) -> None:
    (root / new).parent.mkdir(parents=True, exist_ok=True)
    (root / old).rename(root / new)


RENAMES = {"staged": _rename_staged, "unstaged": _rename_unstaged}


@pytest.mark.parametrize("how", list(RENAMES))
def test_a_renamed_file_counts_as_two_each_under_its_own_name(tmp_path: Path, how: str) -> None:
    repo = _repo(tmp_path)
    RENAMES[how](repo.root, f"{PLUGIN}/module.py", f"{PLUGIN}/renamed.py")
    gone, new = (" D", "??") if how == "unstaged" else ("D ", "A ")
    expected = sorted([f"{gone} {PLUGIN}/module.py", f"{new} {PLUGIN}/renamed.py"])
    dry = _go(repo.script, tmp_path, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "2")
    assert _listed(dry.stderr) == expected
    assert "->" not in dry.stderr
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert _listed(real.stderr) == expected
    assert _kept(repo.instance)["CHANGES"] == "2"


@pytest.mark.parametrize("how", list(RENAMES))
def test_a_rename_between_two_deployed_paths_counts_as_two(tmp_path: Path, how: str) -> None:
    repo = _repo(tmp_path)
    target = "sim/custom_components/boiler_sim/module.py"
    RENAMES[how](repo.root, f"{PLUGIN}/module.py", target)
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "2")
    listed = _listed(result.stderr)
    assert listed is not None
    assert len(listed) == 2
    assert any(line.endswith(f" {PLUGIN}/module.py") for line in listed)
    assert any(line.endswith(f" {target}") for line in listed)


@pytest.mark.parametrize("how", list(RENAMES))
@pytest.mark.parametrize(
    "new_name",
    [
        "module.pyc",
        "__pycache__/module.py",
        "__pycache__/module.cpython-314.pyc",
        "sub/__pycache__/other.py",
    ],
)
def test_a_committed_file_renamed_to_a_left_out_name_is_a_missing_file(
    tmp_path: Path, how: str, new_name: str
) -> None:
    """The only change: the stream lacks a committed file, so the count is 1 and the gone file
    is listed — never "none"."""
    repo = _repo(tmp_path)
    RENAMES[how](repo.root, f"{PLUGIN}/module.py", f"{PLUGIN}/{new_name}")
    code = " D" if how == "unstaged" else "D "
    dry = _go(repo.script, tmp_path, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "1")
    assert _listed(dry.stderr) == [f"{code} {PLUGIN}/module.py"]
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert _kept(repo.instance)["CHANGES"] == "1"


@pytest.mark.parametrize("how", list(RENAMES))
def test_a_file_renamed_out_of_the_deployed_paths_counts_once(tmp_path: Path, how: str) -> None:
    repo = _repo(tmp_path)
    RENAMES[how](repo.root, f"{PLUGIN}/module.py", "docs/moved.py")
    code = " D" if how == "unstaged" else "D "
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "1")
    assert _listed(result.stderr) == [f"{code} {PLUGIN}/module.py"]


@pytest.mark.parametrize("how", list(RENAMES))
def test_a_file_renamed_into_the_deployed_paths_counts_once(tmp_path: Path, how: str) -> None:
    repo = _repo(tmp_path)
    RENAMES[how](repo.root, "docs/unique.md", f"{PLUGIN}/unique.md")
    code = "??" if how == "unstaged" else "A "
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "1")
    assert _listed(result.stderr) == [f"{code} {PLUGIN}/unique.md"]


# --- The commit read, the tree not (and the other way round) ---

QUESTION_ANSWERS = {
    "fails": ("", 1),
    "prints_nothing": ("", 0),
    "text": ("not an object\n", 0),
    "short_hash": (f"{FIXED_HASH[:7]}\n", 0),
    "too_long": (f"{FIXED_HASH}0\n", 0),
    "upper_case": (f"{FIXED_HASH.upper()}\n", 0),
    "two_lines": (f"{FIXED_HASH}\n{FIXED_HASH}\n", 0),
    "quote": ("abc'; touch {inj}; echo '\n", 0),
    "command_substitution": ("$(touch {inj})\n", 0),
    "hash_then_command": (f"{FIXED_HASH}\ntouch {{inj}}\n", 0),
}


@pytest.mark.parametrize("answer", list(QUESTION_ANSWERS))
@pytest.mark.parametrize("question", ["tree", "commit"])
def test_one_question_of_git_without_a_valid_answer_makes_the_whole_record_unknown(
    tmp_path: Path, question: str, answer: str
) -> None:
    """A stand-in git passes everything on to the real one except one question: for the tree
    (the ``rev-parse --verify`` whose argument ends in ``^{tree}``) or for the commit (the one
    for ``HEAD``). The other is answered correctly, and still no half record: never the commit
    with an unknown tree, never the tree with an unknown commit."""
    assert GIT
    repo = _repo(tmp_path)
    text, code = QUESTION_ANSWERS[answer]
    bin_dir = tmp_path / "bin"
    (bin_dir / "answer.txt").write_text(
        text.replace("{inj}", str(tmp_path / "INJECTED")), encoding="utf-8"
    )
    pattern = "*'^{tree}')" if question == "tree" else "HEAD | *'^{commit}')"
    stand_in = bin_dir / "git"
    stand_in.write_text(
        "#!/bin/sh\n"
        "for last; do :; done\n"
        'case "$last" in\n'
        f'    {pattern} cat "{bin_dir}/answer.txt"; exit {code} ;;\n'
        "esac\n"
        f'exec "{GIT}" "$@"\n'
    )
    stand_in.chmod(0o755)
    _assert_unknown_everywhere(repo, tmp_path)
    assert not list(tmp_path.rglob("INJECTED"))
    assert repo.commit not in (repo.instance / "deployed.txt").read_text(encoding="utf-8")
    assert repo.tree not in (repo.instance / "deployed.txt").read_text(encoding="utf-8")


# --- The list that cannot be read ---

STATUS_ANSWERS = {
    "fails": ("", 1),
    "fails_with_a_message": ("fatal: unable to read the index\n", 128),
    "fails_after_part_of_a_list": (" M custom_components/vtherm_smart_boiler/manifest.json\n", 1),
}


@pytest.mark.parametrize("answer", list(STATUS_ANSWERS))
def test_a_status_question_that_fails_keeps_the_commit_and_says_unknown_for_the_changes(
    tmp_path: Path, answer: str
) -> None:
    assert GIT
    repo = _repo(tmp_path)
    text, code = STATUS_ANSWERS[answer]
    bin_dir = tmp_path / "bin"
    (bin_dir / "answer.txt").write_text(text, encoding="utf-8")
    stand_in = bin_dir / "git"
    stand_in.write_text(
        "#!/bin/sh\n"
        'case " $* " in\n'
        f'    *" status "*) cat "{bin_dir}/answer.txt"; exit {code} ;;\n'
        "esac\n"
        f'exec "{GIT}" "$@"\n'
    )
    stand_in.chmod(0o755)
    dry = _go(repo.script, tmp_path, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "unknown")
    assert _listed(dry.stderr) is None
    assert "manifest.json" not in dry.stderr
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert "Deployed to host.invalid" in real.stdout
    assert _record(real.stdout) == (repo.commit, repo.tree, "unknown")
    assert _listed(real.stderr) is None
    kept = _kept(repo.instance)
    assert (kept["COMMIT"], kept["TREE"], kept["CHANGES"]) == (repo.commit, repo.tree, "unknown")


@pytest.mark.parametrize("dirty", [False, True], ids=["clean", "uncommitted_change"])
@pytest.mark.parametrize("failure", ["exit_2", "exit_2_after_output", "missing"])
def test_a_filter_that_fails_says_unknown_for_the_changes_never_none(
    tmp_path: Path, failure: str, dirty: bool, request: pytest.FixtureRequest
) -> None:
    """The tool that filters git's list fails: the count is not known — not 0, not "none".
    (Nothing else the deploy runs calls grep, so a stand-in that always fails touches only the
    record's own call.)"""
    repo = _repo(tmp_path)
    if dirty:
        _modify(repo.root)
    path: str | None = None
    if failure == "missing":
        path = f"{tmp_path / 'bin'}{os.pathsep}{request.getfixturevalue('path_without_grep')}"
    else:
        text = "?? custom_components/vtherm_smart_boiler/new.py\n" if "output" in failure else ""
        (tmp_path / "bin/grep-answer.txt").write_text(text, encoding="utf-8")
        stand_in = tmp_path / "bin/grep"
        stand_in.write_text(f'#!/bin/sh\ncat "{tmp_path}/bin/grep-answer.txt"\nexit 2\n')
        stand_in.chmod(0o755)
    dry = _go(repo.script, tmp_path, "--dry-run", path=path)
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout) == (repo.commit, repo.tree, "unknown")
    assert _listed(dry.stderr) is None
    real = _go(repo.script, tmp_path, "--ha", "2026.1.1", path=path)
    assert real.returncode == 0, real.stderr
    assert _record(real.stdout) == (repo.commit, repo.tree, "unknown")
    kept = _kept(repo.instance)
    assert (kept["COMMIT"], kept["TREE"], kept["CHANGES"]) == (repo.commit, repo.tree, "unknown")


def test_a_filter_that_works_gives_the_count_beside_it(tmp_path: Path) -> None:
    """The other side of the boundary: with the machine's own grep the same changes count."""
    repo = _repo(tmp_path)
    _modify(repo.root)
    result = _go(repo.script, tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _record(result.stdout) == (repo.commit, repo.tree, "1")


# --- The checkout's own settings and replaced objects ---


def test_the_checkouts_own_quoting_setting_does_not_change_the_list(tmp_path: Path) -> None:
    """``core.quotePath false`` in the repository's own configuration, with a non-ASCII name and
    a name with a space among the changes: the count, the printed line and the list are as
    without it."""
    repo = _repo(tmp_path)
    _write(repo.root, f"{PLUGIN}/café.py", "x = 1\n")
    _write(repo.root, f"{PLUGIN}/a b.py", "x = 1\n")
    without = _go(repo.script, tmp_path, "--dry-run")
    assert without.returncode == 0, without.stderr
    assert _record(without.stdout) == (repo.commit, repo.tree, "2")
    listed = _listed(without.stderr)
    assert listed is not None
    assert len(listed) == 2
    _git(repo.root, "config", "core.quotePath", "false")
    assert _git(repo.root, "config", "--get", "core.quotePath") == "false"
    with_setting = _go(repo.script, tmp_path, "--dry-run")
    assert with_setting.returncode == 0, with_setting.stderr
    assert with_setting.stdout == without.stdout
    assert with_setting.stderr == without.stderr
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert _record(real.stdout) == (repo.commit, repo.tree, "2")
    assert _listed(real.stderr) == listed
    assert _kept(repo.instance)["CHANGES"] == "2"


def test_a_replaced_head_commit_is_not_followed(tmp_path: Path) -> None:
    """A replacement for the HEAD commit that points at another commit with another tree: the
    record names HEAD's real commit and that commit's real tree, never the other one's."""
    repo = _repo(tmp_path)
    branch = _git(repo.root, "rev-parse", "--abbrev-ref", "HEAD")
    _git(repo.root, "checkout", "-q", "-b", "other-line")
    _write(repo.root, "docs/other.md", "Another document, on another line.\n")
    _git(repo.root, "add", "docs/other.md")
    _git(repo.root, "commit", "-q", "-m", "other")
    other_commit = _git(repo.root, "rev-parse", "HEAD")
    other_tree = _git(repo.root, "rev-parse", "HEAD^{tree}")
    _git(repo.root, "checkout", "-q", branch)
    _git(repo.root, "replace", repo.commit, other_commit)
    # The precondition: a plain question about the tree now answers the other one.
    assert other_tree != repo.tree
    assert _git(repo.root, "rev-parse", "HEAD^{tree}") == other_tree
    assert _git(repo.root, "rev-parse", "HEAD") == repo.commit
    dry = _go(repo.script, tmp_path, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert _record(dry.stdout)[:2] == (repo.commit, repo.tree)
    real = _deploy(repo, tmp_path)
    assert real.returncode == 0, real.stderr
    assert _record(real.stdout)[:2] == (repo.commit, repo.tree)
    kept = _kept(repo.instance)
    assert (kept["COMMIT"], kept["TREE"]) == (repo.commit, repo.tree)
    assert other_tree not in (repo.instance / "deployed.txt").read_text(encoding="utf-8")
