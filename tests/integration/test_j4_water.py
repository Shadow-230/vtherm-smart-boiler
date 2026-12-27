"""J4's scenarios for the water by the circuits that call (W32, ``devenv/j4/water.py``, WC1 to WC7),
as written, on the runner's ``HA`` in-process (``j4_inprocess.py``) with the gateway instance's own
simulator — nothing connects anywhere. VT's three rooms are stood in for under the bench's names,
each room's setpoint the simulated room's target. Each scenario passes on the plugin, puts back what
it changed, and fails where the plugin goes wrong."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from custom_components.vtherm_smart_boiler import config, control_config, repairs
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core import controller
from custom_components.vtherm_smart_boiler.core import water as core_water

from .harness import VT_HELPER
from .j4_inprocess import Runs, failed, in_sequence, passed, runner  # noqa: F401
from .test_acceptance import Rig, rig, start  # noqa: F401
from .test_j4_mixing import vt_rooms
from .test_j4_paths import bench_names

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

CONFIG = Path(__file__).resolve().parents[2] / "devenv" / "config" / "configuration.yaml"
BOILER = {"class": "flow_setpoint", "dhw": "combi", "control_mode": "full"}
SCENARIOS = ("WC1", "WC2", "WC3", "WC4", "WC5", "WC6", "WC7")


class _Loader(yaml.SafeLoader):
    """Home Assistant's own tags read as nothing: only the simulator's section is used."""


_Loader.add_multi_constructor("!", lambda _loader, _suffix, _node: None)


async def gateway(rig: Rig) -> None:
    """Instance 1: its simulator, the rooms' valves its own — VT drives them on the bench —, and the
    advanced level the setup script gives it."""
    sim = yaml.load(CONFIG.read_text(encoding="utf-8"), Loader=_Loader)["boiler_sim"]
    bench_names(rig)
    vt_rooms(rig)
    await start(
        rig,
        sim=sim | {"valves": "thermostatic"},
        entry_options={"level": "advanced", "boiler": BOILER},
        curve={"slope": 0.97, "shift": 1.3},
    )


@pytest.fixture
def bench(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> Any:
    """A scenario on the instance; its options, minor version and circuits are as before it."""
    runner("run")
    water, upgrade = runner("water"), runner("upgrade")
    monkeypatch.setattr(upgrade, "HELPER", VT_HELPER)

    # As in ``test_j4_mixing.py``: the harness's rooms call at full duty at once, with no cycle, and
    # the simulator's valves are its own.
    async def at_once(_r: Any, _zones: Any) -> float:
        return 0.0

    monkeypatch.setattr(water, "full_duty", at_once)
    found: dict[str, Any] = {}

    async def started(rig: Rig) -> None:
        await gateway(rig)
        assert rig.entry is not None
        found["options"] = copy.deepcopy(dict(rig.entry.options))
        found["circuits"] = rig.sim.plant.circuits

    async def run(sid: str) -> Runs:
        _ha, done = await in_sequence(
            (sid,),
            rig,
            runner,
            monkeypatch,
            (hass_client_no_auth, hass_ws_client),
            (hass_admin_user, hass_admin_credential),
            started=started,
            modules=("run", "water"),
        )
        (entry,) = rig.hass.config_entries.async_entries(DOMAIN)
        assert (dict(entry.options), entry.minor_version) == (
            found["options"],
            sys.modules["upgrade_stores"].CURRENT_MINOR,
        )
        assert rig.sim.plant.circuits == found["circuits"]
        assert rig.sim.outdoor == 3.0
        return done

    return run


@pytest.mark.parametrize("sid", SCENARIOS)
async def test_the_scenario_passes_on_the_plugin(bench: Any, sid: str) -> None:
    done = await bench(sid)
    passed(done, sid)


async def test_the_valves_circuit_gets_its_setting(
    rig: Rig, bench: Any, runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """WC6 beside what no entity of the simulator shows: with the boiler's water at the circuit's
    curve + 8 K, the water after the fixed valve is at its setting of 35 °C."""
    runner("run")
    water = runner("water")
    judged = water.given
    after: dict[str, float] = {}

    async def given(r: Any, group: str, expected: Any, what: str) -> None:
        await judged(r, group, expected, what)
        await r.ha.wait(600)
        (valve,) = rig.sim.plant.circuits
        after[group] = valve.mixed

    monkeypatch.setattr(water, "given", given)
    done = await bench("WC6")
    passed(done, "WC6")
    assert after[water.SECOND] == pytest.approx(water.VALVE, abs=0.5)
    assert after[water.MAIN] == pytest.approx(water.VALVE, abs=0.5)


# --- each scenario fails where the plugin goes wrong --------------------------------------------


async def test_wc1_fails_where_the_update_blocks_control(
    bench: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An update that asks a house of one circuit too: control stands."""
    asked = control_config.circuit_blockers

    def blocked(installation: Any, *args: Any) -> dict[str, tuple[str, ...]]:
        return {**asked(installation, *args), "circuits_water_not_answered": ("main",)}

    monkeypatch.setattr(control_config, "circuit_blockers", blocked)
    # It is switched on before the update, by a plugin that did not ask yet.
    monkeypatch.setattr(sys.modules["water"], "heat", _no_heat)
    done = await bench("WC1")
    assert {"control runs by itself", "no blocker"} <= set(failed(done, "WC1"))


async def _no_heat(_r: Any, _zones: Any) -> None:
    return None


async def test_wc2_fails_where_control_goes_on_without_an_answer(
    bench: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A plugin that takes the first straight circuit's curve for both and asks nothing."""
    monkeypatch.setattr(control_config, "circuit_blockers", lambda *_args: {})
    done = await bench("WC2")
    what = failed(done, "WC2")
    assert "after the update" in what
    assert "nothing written in 120 s" in what


async def test_wc3_fails_without_the_hold(bench: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(core_water, "hold_s", lambda _cycles: 60.0)
    done = await bench("WC3")
    (what,) = failed(done, "WC3")
    assert what.startswith("the hold of 900 s over after")


async def test_wc3_fails_where_the_water_rises_by_the_ramp(
    bench: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W55: the warmer rooms' water reached a kelvin a minute."""
    monkeypatch.setattr(controller, "_joins", lambda *_args: False)
    done = await bench("WC3")
    assert failed(done, "WC3") == ["the setpoint rises at once"]


async def test_wc4_fails_where_only_the_calling_circuits_limit_counts(
    bench: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The highest water of the circuit that does not call left out."""
    read = config._circuits

    def without(data: Any) -> Any:
        return read([{k: v for k, v in c.items() if v != 45.0} for c in data])

    monkeypatch.setattr(config, "_circuits", without)
    done = await bench("WC4")
    assert "never written above it" in failed(done, "WC4")


async def test_wc5_fails_where_the_main_curve_is_everyones(
    bench: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The floor's own water stored and not followed: only the floor calls, and the boiler still
    gives the main curve's."""
    monkeypatch.setattr(control_config, "own_water", lambda *_args: ((), ()))
    done = await bench("WC5")
    assert failed(done, "WC5") == ["only the floor", "a radiator room too"]


async def test_wc6_fails_without_the_excess(bench: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(core_water, "excess_now", lambda _group, _water: 0.0)
    done = await bench("WC6")
    assert "only the valve's circuit" in failed(done, "WC6")


THE_FALL = "the setpoints written fall at 3 K a minute, not at 1 nor at once"


async def test_wc7_fails_where_the_water_falls_by_the_ramp(
    bench: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fall's own rate stored and not followed: a kelvin a minute."""
    monkeypatch.setattr(controller, "_falls", lambda *_args: False)
    done = await bench("WC7")
    assert failed(done, "WC7") == [THE_FALL]


async def test_wc7_fails_where_the_water_falls_at_once(
    bench: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    ramp = controller._ramp

    def at_once(
        previous: Any, target: float, cap: float, step_s: float, rate: Any, *rest: Any
    ) -> tuple[float, bool]:
        return ramp(previous, target, cap, step_s, None if rate == 3.0 else rate, *rest)

    monkeypatch.setattr(controller, "_ramp", at_once)
    done = await bench("WC7")
    assert failed(done, "WC7") == [THE_FALL]


async def test_wc7_puts_the_settings_back_where_it_breaks_off(
    rig: Rig, bench: Any, runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A scenario stopped half-way leaves neither the fall's rate nor the second circuit."""
    runner("run")
    seen: list[dict[str, Any]] = []

    async def broken(_r: Any) -> None:
        (entry,) = rig.hass.config_entries.async_entries(DOMAIN)
        seen.append(copy.deepcopy(dict(entry.options)))
        raise RuntimeError("broken off")

    monkeypatch.setattr(runner("water"), "_held_then_falls", broken)
    with pytest.raises(RuntimeError, match="broken off"):
        await bench("WC7")
    assert seen[0]["control"]["fall_k_per_min"] == 3.0
    assert len(seen[0]["circuits"]) == 2
    (entry,) = rig.hass.config_entries.async_entries(DOMAIN)
    assert "fall_k_per_min" not in entry.options["control"]
    assert len(entry.options["circuits"]) == 1
    assert rig.sim.plant.circuits == ()


def _steps(start: float, end: float, by: float, every: float) -> list[tuple[float, float]]:
    count = round((start - end) / by)
    return [(1000.0 + i * every, start - by * (i + 1)) for i in range(count)]


@pytest.mark.parametrize(
    ("sent", "pace"),
    [
        (_steps(40.0, 30.0, 1.0, 20.0), 3.0),
        (_steps(40.0, 30.0, 1.0, 60.0), 1.0),
        ([(1000.0, 30.0), (1030.0, 30.0)], None),  # at once, then sent again
        ([(1000.0, 40.0), (1030.0, 40.0)], None),  # no fall at all
        ([], None),
    ],
)
def test_the_falls_pace_is_read_from_the_writes(
    runner: Any, sent: list[tuple[float, float]], pace: float | None
) -> None:
    """Values sent again before, in and after the fall change nothing of its pace."""
    runner("run")
    water = runner("water")
    again = [(t + 5.0, value) for t, value in sent]
    found, values = water.fall_of([(0.0, 40.0), (30.0, 40.0), *sorted(sent + again)])
    assert found == (None if pace is None else pytest.approx(pace))
    assert values[:1] == ([] if not sent or sent[-1][1] == 40.0 else [40.0])


@pytest.mark.parametrize(
    ("sent", "wrong"),
    [
        (_steps(40.0, 30.0, 1.0, 20.0), []),
        (_steps(40.0, 29.0, 1.0, 20.0), ["never written below 30"]),
        ([(500.0, 39.0), *_steps(39.0, 30.0, 1.0, 20.0)], ["nothing else written during the hold"]),
        ([], [THE_FALL, "never written below 30"]),
    ],
)
def test_wc7_judges_the_writes(
    runner: Any, sent: list[tuple[float, float]], wrong: list[str]
) -> None:
    runner("run")
    water = runner("water")

    class Ha:
        def since(self, t: float, _kind: str) -> list[tuple[float, str, object]]:
            return [(at, "setpoint", value) for at, value in sent if at >= t]

    r = sys.modules["run"].Run(Ha(), {})
    water._judge_fall(r, 100.0, 1010.0, 40.0)
    told = [n.removeprefix("FAIL ") for n in r.notes if n.startswith("FAIL")]
    if sent and sent[0][0] == 500.0:
        told = [n for n in told if not n.startswith(THE_FALL)]  # its start is the early write
    assert len(told) == len(wrong), r.notes
    assert all(n.startswith(w) for n, w in zip(told, wrong, strict=True)), r.notes


# --- the runner's own numbers and names, held against the plugin ---------------------------------


def test_the_scenarios_are_the_gateways(runner: Any) -> None:
    runner("run")
    water = runner("water")
    run = sys.modules["run"]
    for sid in SCENARIOS:
        assert run.SCENARIOS[sid] is getattr(water, sid)
        assert run.scenario_roles(sid) == {"gateway"}


def test_the_names_are_the_plugins(runner: Any) -> None:
    from custom_components.vtherm_smart_boiler import config_flow

    runner("run")
    water = runner("water")
    assert control_config.CIRCUITS_WATER_NOT_ANSWERED == water.WATER_BLOCKER
    assert f"{repairs.CIRCUIT_WATER_ISSUE}_" == water.WATER_ISSUE
    assert controller.MAIN_GROUP == water.MAIN
    assert control_config.floor_group("main") == water.FLOOR
    assert controller.Reason.LIMIT_CIRCUIT_MAX.value == water.CAPPED
    assert core_water.HOLD_S == water.HOLD_S
    assert controller.JOIN_BELOW_K == water.JOIN_BELOW_K
    lowest, highest = control_config.CONTROL_BOUNDS[control_config.FALL_RATE]
    assert control_config.FALL_RATE == "fall_k_per_min"  # as WC7 stores it
    assert lowest <= water.FALL_RATE <= highest
    warnings = [
        {config_flow.FLOOR_CHOICE: config_flow.FLOOR_OWN_WATER, "max_flow": config_flow.HOT_FLOOR}
    ]
    assert warnings == water.FLOOR_WARNINGS
    assert water.FLOOR_HIGHEST > config_flow.HOT_FLOOR_ABOVE_C


def test_the_options_of_0_2_8(runner: Any) -> None:
    """The runner's entry of 0.2.8 is a present one without what W32 added to a circuit — every
    such key of the plugin's —, with the two options minor version 36 takes away."""
    stores = runner("upgrade_stores")
    assert stores.RETURN_REMOVED == control_config.RETURN_REMOVED
    assert stores.RELEASE_028_MINOR == stores.CURRENT_MINOR - 1
    since = {
        config.HAS_MIXER,
        config.BOILER_CONTROLS_CIRCUIT,
        config.SECOND_PUMP_WITH_SETPOINT,
        *config.SECOND_ENTITIES,
        *(
            getattr(config, f"{of}_{key}")
            for of in ("WATER", "FLOOR")
            for key in ("CHOICE", "SLOPE", "SHIFT", "TEMPERATURE")
        ),
        config.WATER_EXCESS,
    }
    assert set(stores.CIRCUIT_SINCE_028) == since
    now = {
        "circuits": [{"id": "main", "zones": ["climate.a"], "water_choice": "fixed"}],
        "control": {"write_path": "opentherm_gw"},
        "level": "advanced",
    }
    kept = copy.deepcopy(now)
    assert stores.release_028_options(now) == {
        "circuits": [{"id": "main", "zones": ["climate.a"]}],
        "control": {
            "write_path": "opentherm_gw",
            "return_after_outside_change": True,
            "return_after_switch_hand_back": True,
        },
        "level": "advanced",
    }
    assert now == kept
