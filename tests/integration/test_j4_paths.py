"""J4's path scenarios (``devenv/j4/paths.py``) in sequence, as the full J4 on ``qas`` 9924a54 ran
them: each between the runner's own resets, as written, on the runner's ``HA`` in-process
(``j4_inprocess.py``) with the simulator — nothing connects anywhere. VT's climates carry the
bench's names (``climate.zone_living`` …), which the scenarios name.

U2 after U1 (L32, I17.5): the underfloor circuit's curve follows the lower of the outdoor
temperature and its mean, kept across reloads (I12.22) and over 12 h for an underfloor circuit
(I13.8). After U1 at −5 °C, U2 at +5 °C read a mean of 2.0–2.4 °C on the bench and the water
rightly stopped at the circuit's 40 °C maximum: "the maximum said so" failed. Each now starts
the mean at its own outdoor temperature, its control memory forgotten with the temperature set.

R7 (L33, I17.5): the reload must fall while VT calls. On the bench VT's valves closed 51–57 s after
the rooms were made to call, and the relay was never on before the reload. R7 now waits for the
relay on for good and checks VT calling and the relay on just before the reload."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import sys
import time
from typing import Any

import pytest
from homeassistant.helpers import entity_registry as er

from .harness import VT_HELPER, VT_PLATFORM
from .j4_inprocess import Runs, in_sequence, passed, runner  # noqa: F401
from .test_acceptance import (  # noqa: F401
    ENTITY_CONTROL,
    LOWEST,
    RELAY_CONTROL,
    RELAY_SIGNALS,
    Rig,
    rig,
    start,
)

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


# --- L33 (I17.5): R7, the reload while VT calls -------------------------------------------------

VT_NEXT_CYCLE_S = 200.0  # when VT's next cycle opens the valves after the call


async def relay_path(rig: Rig) -> None:
    """Instance 6, the relay path: an on/off boiler whose room-thermostat terminals the relay
    closes, the advanced level the setup script gives it."""
    bench_names(rig)
    await start(
        rig,
        sim={"relay": {"start_up": "off"}},
        entry_options={
            "level": "advanced",
            "signals": RELAY_SIGNALS,
            "boiler": {"class": "on_off", "dhw": "combi"},
            "control": RELAY_CONTROL,
        },
    )


class VtAtItsNextCycle:
    """VT's central boiler as the bench's VT gives it once the rooms are made to call: a cycle
    that began before the call keeps its valves as they were — closed, the rooms having been at
    their setpoints — until VT's next cycle, ``VT_NEXT_CYCLE_S`` on; then it follows the rooms
    again. The helper is held off until then."""

    def __init__(self, rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
        self.rig = rig
        self.called_at: float | None = None
        paths = sys.modules["paths"]
        rooms_call, mirror = paths.rooms_call, rig.mirror_zones

        async def calling(r: Any, call: bool) -> None:
            await rooms_call(r, call)
            if call and self.called_at is None:
                self.called_at = rig.now()

        def mirrored() -> None:
            mirror()
            self.helper()

        monkeypatch.setattr(paths, "rooms_call", calling)
        monkeypatch.setattr(rig, "mirror_zones", mirrored)

    def helper(self) -> None:
        zones = self.rig.zones
        if self.called_at is None or self.rig.now() - self.called_at >= VT_NEXT_CYCLE_S:
            if not zones.follow:
                zones.follow = True
                zones.follow_zones()
            return
        zones.set_helper("off")


async def r7_before(r: Any) -> None:
    """R7 as it was before I17.5: the rooms called, control on, the relay waited for 2 min at
    most, the reload 30 s later whatever it showed."""
    paths = sys.modules["paths"]
    await paths.rooms_call(r, True)
    await r.switch(True)
    await r.ha.until(lambda: paths.relay_is(r, True), 120, 1)
    await r.ha.wait(30)
    entry = await r.ha.entry("vtherm_smart_boiler")
    t = time.time()
    await r.ha.rest("POST", f"/api/config/config_entries/entry/{entry['entry_id']}/reload")
    await r.ha.wait(30)
    c = paths.relay_cmds(r, t)
    r.check(c[:1] == [False] and True in c, f"off at the stop, then on again: {c}")
    r.check(await paths.relay_is(r, True), "on")


async def _r7(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> Any:
    runner("run")
    paths = runner("paths")
    monkeypatch.setattr(paths, "VT_HELPER", VT_HELPER)  # the harness's helper
    VtAtItsNextCycle(rig, monkeypatch)
    _ha, done = await in_sequence(
        ("R7",),
        rig,
        runner,
        monkeypatch,
        clients,
        admin,
        started=relay_path,
        modules=("run", "paths"),
    )
    return done["R7"][1]


async def test_r7_reloads_with_the_relay_on_while_vt_calls(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """L33 (J4 on qas 9924a54): VT opens its valves only at its next cycle after the call. R7
    waits for the relay on for good, checks VT calling and the relay on just before the
    reload, and passes: off at the stop, on again at once."""
    r = await _r7(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    assert r.ok, r.notes
    assert "ok   VT calling and the relay on before the reload: VT on, relay True" in r.notes


async def test_r7_as_before_reloads_with_the_relay_never_on(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """What the bench showed, and why: R7 as it was waited 2 min for the relay and reloaded
    30 s later whatever it showed; with VT's valves closed until its next cycle, the relay was
    never on before the reload, so nothing was off at the stop."""
    runner("run")
    runner("paths")  # its scenarios registered first: R7 as it was takes its place
    monkeypatch.setitem(sys.modules["run"].SCENARIOS, "R7", r7_before)
    r = await _r7(
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    failed = [n.split(":")[0] for n in r.notes if n.startswith("FAIL")]
    assert failed == ["FAIL off at the stop, then on again", "FAIL on"], r.notes


# --- T9: N9 and N10, the entity instance as a device file describes its device ------------------

# The bench's entry, as setup_instance.py makes it: the connection "another entity" and the
# boiler's answers the connection's form shows again.
BENCH_BOILER = {
    "class": "flow_setpoint",
    "dhw": "combi",
    "connection": "other_entity",
    "heat_source": "gas",
    "type": "combi",
    "technology": "condensing",
    "control_mode": "full",
    "dhw_priority": True,
}


async def bench_entity_path(rig: Rig) -> None:
    """Instance 7 as setup_instance.py sets it up: the entity path's held flow setpoint and
    heating switch, through the connection "another entity", at the advanced level."""
    bench_names(rig)
    await start(
        rig,
        sim={"write_type": "held"},
        entry_options={"level": "advanced", "boiler": BENCH_BOILER},
        **ENTITY_CONTROL,
    )


@pytest.mark.parametrize("sid", ["N9", "N10"])
async def test_the_device_file_scenarios_pass_and_leave_the_base(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
    sid: str,
) -> None:
    """T9: N9 (EMS-ESP's lapsing setpoint, "off" as 0) and N10 (ESPHome's held setpoint through
    the device's restart) pass on the simulator following the plugin's own files, and leave the
    entry and the simulator as the instance's base — the connection "another entity" with its
    answers, the simulator's own device."""
    runner("run")
    paths = runner("paths")
    monkeypatch.setattr(paths, "LOWEST", LOWEST)  # the harness's lowest water temperature
    rooms_call = paths.rooms_call

    async def calling(r: Any, call: bool) -> None:
        """Here no VT takes the rooms' setpoints: their heads close with every room warmer."""
        await rooms_call(r, call)
        if not call:
            for index, zone in enumerate(rig.sim.zones):
                rig.sim.set_room(zone.zone_id, rig.sim.plant.targets[index] + 3.0)

    monkeypatch.setattr(paths, "rooms_call", calling)
    _ha, done = await in_sequence(
        (sid,),
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
        started=bench_entity_path,
        modules=("run", "paths"),
    )
    passed(done, sid)
    if sid == "N10":
        # L41 (J4 on qas 69ece67): on one entity, written and read back, the plugin shows the
        # hand-back unverified, by design — N10 says so, and asks only that it no longer waits.
        (shown,) = [n for n in done[sid][1].notes if "hand-back no longer waiting" in n]
        assert shown.startswith("ok   no hand-back alarm"), shown
        assert "unverified" in shown, shown
    assert rig.entry is not None
    options = rig.entry.options
    assert options["boiler"]["connection"] == "other_entity"
    control = options["control"]
    # The bench's base, but the helper (the harness has its own), the connection (the boiler's)
    # and the mixing circuit's (I28: the instance's second circuit, which this rig has not).
    base = {
        key: value
        for key, value in sys.modules["run"].BASE_EXPECT["entity"].items()
        if key not in ("vt_boiler_helper", "boiler.connection") and not key.startswith("mixing.")
    }
    assert {key: control.get(key) for key in base} == base
    assert control["ch_entity"] == "switch.boiler_sim_ch_enable"
    assert rig.sim.config == rig.sim.configured  # the simulator's own device again
