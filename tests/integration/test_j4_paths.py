"""J4's path scenarios (``devenv/j4/paths.py``) in sequence, as the full J4 on ``qas`` 9924a54 ran
them: each between the runner's own resets, as written, on the runner's ``HA`` in-process
(``j4_inprocess.py``) with the simulator — nothing connects anywhere. VT's climates carry the
bench's names (``climate.zone_living`` …), which the scenarios name.

U2 after U1 (L32, I17.5): the underfloor circuit's curve follows the lower of the outdoor
temperature and its mean, kept across reloads (I12.22) and over 12 h for an underfloor circuit
(I13.8). After U1 at −5 °C, U2 at +5 °C read a mean of 2.0–2.4 °C on the bench and the water
rightly stopped at the circuit's 40 °C maximum: "the maximum said so" failed. Each now starts
the mean at its own outdoor temperature, its control memory forgotten with the temperature set."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import sys
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er

from .harness import VT_PLATFORM
from .j4_inprocess import Runs, in_sequence, passed, runner  # noqa: F401
from .test_acceptance import ENTITY_CONTROL, Rig, rig, start  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

BENCH_ZONES = ("zone_living", "zone_bedroom", "zone_bath")


def bench_names(rig: Rig) -> None:
    """VT's climates registered under the bench's names before the rig adds them: the rig's
    zones take the entries made here."""
    registry = er.async_get(rig.hass)
    for zone in BENCH_ZONES:
        registry.async_get_or_create(
            "climate", VT_PLATFORM, f"fake_{zone}", suggested_object_id=zone
        )


async def entity_path(rig: Rig) -> None:
    """Instance 7, the entity path: a held flow setpoint and heating switch, the advanced level
    the setup script gives it."""
    bench_names(rig)
    await start(
        rig, sim={"write_type": "held"}, entry_options={"level": "advanced"}, **ENTITY_CONTROL
    )


async def _u1_then_u2(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> Runs:
    _ha, done = await in_sequence(
        ("U1", "U2"),
        rig,
        runner,
        monkeypatch,
        clients,
        admin,
        started=entity_path,
        modules=("run", "paths"),
    )
    return done


async def test_u2_after_u1_starts_its_own_outdoor_mean(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """L32: U1 at −5 °C, held at the maximum and saying so; then U2 at +5 °C, the curve's mean at
    +5 °C, nothing held back. Both pass."""
    done = await _u1_then_u2(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    passed(done, "U1")
    passed(done, "U2")
    assert "ok   the maximum said so: True" in done["U1"][1].notes
    assert "ok   the maximum said so: False" in done["U2"][1].notes


async def test_u2_after_u1_with_the_mean_kept_is_held_at_the_maximum(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """What the bench showed, and why: with the control memory kept, U1 holds the water at the
    maximum all the same — the lower of −5 °C and the older mean — and its new check finds the
    mean elsewhere; U2 then starts from U1's mean, under +5 °C for hours, so the curve reads
    colder and the maximum holds the water — the plugin's rule, and the scenario's start was
    wrong."""
    runner("run")
    runner("paths")

    async def kept(r: Any) -> None:
        return None

    monkeypatch.setattr(sys.modules["paths"], "forget_control_memory", kept)
    done = await _u1_then_u2(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    failed = {
        sid: [n.split(":")[0] for n in done[sid][1].notes if n.startswith("FAIL")]
        for sid in ("U1", "U2")
    }
    assert failed["U1"] == ["FAIL the curve's outdoor mean at the scenario's -5.0 °C"], failed
    assert "ok   the maximum said so: True" in done["U1"][1].notes
    assert "FAIL the maximum said so" in failed["U2"], done["U2"][1].notes
