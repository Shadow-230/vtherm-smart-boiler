"""J4's N11 (``devenv/j4/ems_esp_mqtt.py``, L48) in-process: the entity instance as the setup
script makes it (``test_j4_paths.bench_entity_path``), Home Assistant's MQTT on the tests' broker
stand-in — whose publish reaches the subscribers, as the bench's broker does —, and the entity
instance's MQTT sensor for EMS-ESP's return from ``devenv/config/entity.yaml`` itself. N11 runs as
written, on the runner's ``HA`` in-process (``j4_inprocess.py``) — nothing connects anywhere.

It passes on the plugin, and puts the entry back as the instance's base; with the plugin made to
take every message as a report, as before #369 (I19.4), it fails on the messages without the
return's value."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import pytest
import yaml

from .j4_inprocess import Runs, in_sequence, passed, runner  # noqa: F401
from .test_acceptance import LOWEST, Rig, rig  # noqa: F401
from .test_j4_paths import bench_entity_path

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "mock_hass_config")

ENTITY_YAML = yaml.safe_load(
    (Path(__file__).resolve().parents[2] / "devenv/config/entity.yaml").read_text()
)


async def _n11(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    mqtt_mock_entry: Callable[[], Any],
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> Runs:
    await mqtt_mock_entry()
    runner("run")
    paths = runner("paths")
    monkeypatch.setattr(paths, "LOWEST", LOWEST)  # the harness's lowest water temperature
    _ha, done = await in_sequence(
        ("N11",),
        rig,
        runner,
        monkeypatch,
        clients,
        admin,
        started=bench_entity_path,
        modules=("run", "paths", "ems_esp_mqtt"),
    )
    return done


@pytest.mark.parametrize("hass_config", [{"mqtt": ENTITY_YAML["mqtt"]}])
async def test_n11_passes_and_leaves_the_base(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    mqtt_mock_entry: Callable[[], Any],
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A valid message reports the return; empty, unreadable and field-less ones do not, and it
    goes stale past its limit though they keep coming; the entry back on "another entity",
    the return on the simulator's sensor."""
    done = await _n11(
        rig,
        runner,
        monkeypatch,
        mqtt_mock_entry,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    passed(done, "N11")
    assert rig.entry is not None
    options = rig.entry.options
    assert options["boiler"]["connection"] == "other_entity"
    assert options["signals"]["return"] == "sensor.boiler_sim_return"
    assert rig.sim.config == rig.sim.configured  # the simulator's own device again


@pytest.mark.parametrize("hass_config", [{"mqtt": ENTITY_YAML["mqtt"]}])
async def test_n11_fails_where_every_message_is_a_report(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    mqtt_mock_entry: Callable[[], Any],
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    from custom_components.vtherm_smart_boiler.transport import mqtt_reports

    def every_message(_payload: Any, signals: Iterable[str], _fields: Any = None) -> set[str]:
        return set(signals)

    monkeypatch.setattr(mqtt_reports, "signals_reported", every_message)
    done = await _n11(
        rig,
        runner,
        monkeypatch,
        mqtt_mock_entry,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    failed = [n for n in done["N11"][1].notes if n.startswith("FAIL")]
    assert len(failed) == 1, done["N11"][1].notes
    assert failed[0].startswith("FAIL empty, unreadable and field-less messages report nothing")
