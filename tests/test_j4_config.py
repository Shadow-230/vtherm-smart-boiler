"""J4's test configurations (devenv/config/*.yaml): each names its role for the runner and
base.py (input_text.j4_role, the test session's review of 2026-11-22), each holds the helper VT's
central boiler switches (I12.8), and the gateway's carries the automation through which J4's I2
switches control."""

from __future__ import annotations

# The fixture ``j4`` is imported by name: the test's parameter of that name is the fixture pytest
# injects, not a redefinition.
# ruff: noqa: F811
import importlib.util
from pathlib import Path

import pytest
import yaml

from tests.test_j4_scenarios import j4  # noqa: F401

DEVENV = Path(__file__).resolve().parents[1] / "devenv"
CONFIG = DEVENV / "config"
ROLES = {
    "configuration": "gateway",
    "relay": "relay",
    "entity": "entity",
    "standalone": "standalone",
    "starts": "starts",
}


def _load(name: str) -> dict:
    return yaml.safe_load((CONFIG / f"{name}.yaml").read_text(encoding="utf-8"))


def _options():
    """The runner's options, by their file: a pure module, as tests/integration/test_j4_walk.py
    loads it."""
    spec = importlib.util.spec_from_file_location("j4_options", DEVENV / "j4" / "options.py")
    assert spec is not None
    assert spec.loader is not None
    options = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(options)
    return options


def test_every_configuration_is_listed() -> None:
    assert {path.stem for path in CONFIG.glob("*.yaml")} == set(ROLES)


@pytest.mark.parametrize(("name", "role"), sorted(ROLES.items()))
def test_each_configuration_names_its_role(name: str, role: str) -> None:
    assert _load(name)["input_text"]["j4_role"]["initial"] == role


@pytest.mark.parametrize("name", sorted(ROLES))
def test_each_configuration_holds_vt_s_boiler_helper(name: str) -> None:
    """I12.8: without the helper VT's central boiler switches, control stays blocked in every
    role, not only the gateway's (the test session's review of 2026-11-26)."""
    domain, object_id = _options().VT_HELPER.split(".")
    assert object_id in _load(name)[domain]


def test_the_runner_times_the_plugin_s_hold_on_vt_s_off() -> None:
    """I17.1: the runner's timings after VT's "off" (L1, R1, R13, E7) wait the plugin's own hold."""
    from custom_components.vtherm_smart_boiler.core.controller import VT_OFF_HOLD_S

    assert _options().VT_OFF_HOLD_S == VT_OFF_HOLD_S == 120.0


@pytest.mark.parametrize(
    ("shown", "hold"),
    [
        (150, 150.0),  # learned
        (30.0, 30.0),  # the minimum
        (120.0, 120.0),  # the default, shown
        (0, 0.0),  # none: VT's "off" applied at once (the owner's decision of 2026-12-09)
        (0.0, 0.0),
    ],
)
def test_the_runner_reads_the_hold_in_force(shown: object, hold: float) -> None:
    """I26.2: the runner times its waits by the hold Control state shows, 0 s included."""
    assert _options().hold_in_force(shown) == hold


@pytest.mark.parametrize(
    "shown",
    [
        None,  # missing: a plugin from before I26
        float("nan"),
        float("inf"),
        float("-inf"),
        -1,
        -0.5,
        "150",  # a string, even of a number
        "",
        "unknown",
        True,  # a truth value is no number of seconds
        False,
        [150],
        {"s": 150},
    ],
)
def test_the_runner_falls_back_to_the_default_hold_on_mixed_up_input(shown: object) -> None:
    """I26.2: missing, not a number, NaN, infinite or negative — the default, 120 s."""
    options = _options()
    assert options.hold_in_force(shown) == options.VT_OFF_HOLD_S == 120.0


def test_the_runner_reads_the_hold_by_the_plugin_s_attribute_names() -> None:
    """I26.2: Control state's ``vt_off_hold_s`` and ``vt_off_hold_source``."""
    options = _options()
    assert options.VT_OFF_HOLD_ATTRIBUTE == "vt_off_hold_s"
    assert options.VT_OFF_HOLD_SOURCE_ATTRIBUTE == "vt_off_hold_source"


def test_the_runner_waits_the_plugin_s_return_after_a_repeated_loss() -> None:
    """L43: the clean state after a lost link waits as long as the plugin before control takes
    the boiler again (I13.2)."""
    from custom_components.vtherm_smart_boiler.core.controller import OUTAGE_BACK_REPEAT_S

    assert _options().LINK_BACK_REPEAT_S == OUTAGE_BACK_REPEAT_S == 600.0


def test_the_gateway_configuration_switches_control_by_an_automation() -> None:
    config = _load("configuration")
    assert "j4_set_control" in config["input_boolean"]
    (automation,) = [a for a in config["automation"] if a["id"] == "j4_set_control"]
    (trigger,) = automation["triggers"]
    assert trigger["entity_id"] == "input_boolean.j4_set_control"
    (action,) = automation["actions"]
    assert action["action"] == "vtherm_smart_boiler.set_control"
    assert "enabled" in action["data"]


def test_the_gateway_bedroom_is_light_and_the_starts_house_is_the_comparisons() -> None:
    """L15: the gateway's configuration, where Q1 and Q5 run with SmartPI in the bedroom, has the
    light bedroom; the starts criterion's keeps the radiator zones of the in-process comparison
    (tests/sim/test_control_loop.py), and every role the recalibrated house (L16)."""
    assert _load("configuration")["boiler_sim"]["zones"] == "radiators_light_bedroom"
    assert _load("starts")["boiler_sim"]["zones"] == "radiators"
    for name in ROLES:
        assert _load(name)["boiler_sim"]["house"] == "average", name


# --- L37: the starts criterion's curve (J4 on qas 9924a54) -------------------------------------

# The criterion's outdoor temperatures (docs/en/testing/test-environment.md §5): +8 °C and −5 °C,
# each with the ±3 K daily swing of starts.yaml's automation.
STARTS_MEANS = (8.0, -5.0)
STARTS_SWING_K = 3.0


def _starts_outdoors() -> list[float]:
    """Every half kelvin of the criterion's two ranges."""
    steps = round(2 * STARTS_SWING_K / 0.5)
    return [m - STARTS_SWING_K + 0.5 * i for m in STARTS_MEANS for i in range(steps + 1)]


def _over_own(slope: float, shift: float) -> list[float]:
    """The plugin's curve (``curve_of``, bent) less the starts boiler's own water, at each of
    the criterion's outdoor temperatures."""
    from custom_components.boiler_sim.plant import boiler_setpoint
    from custom_components.boiler_sim.profiles import BOILERS

    from custom_components.vtherm_smart_boiler.core.curve import curve_of

    boiler = BOILERS[_load("starts")["boiler_sim"]["boiler"]]
    curve = curve_of(slope, shift)
    return [curve.flow(t) - boiler_setpoint(boiler, t) for t in _starts_outdoors()]


def test_the_starts_base_runs_the_boilers_own_water() -> None:
    """L37 (J4 on qas 9924a54): the starts criterion compares control with the boiler's own
    regulation, so both must run the same water. The boiler's own curve is straight, the
    plugin's bends (``CURVE_BEND``): the boiler's own slope and shift (1, 5 K) gave 2.3 K more
    at +8 °C and 1.4 K more at −5 °C. The base's slope and shift are fitted to the boiler's
    curve at the criterion's outdoor temperatures: within 0.25 K over both ranges, and no slope
    and shift on the Boiler page's steps does better."""
    base = _options().BASE_STARTS
    slope, shift = base["slope"], base["shift"]
    assert isinstance(slope, float)
    assert isinstance(shift, float)
    after = _over_own(slope, shift)
    assert max(abs(d) for d in after) <= 0.25, after
    best = min(
        max(abs(d) for d in _over_own(s / 100, h / 10))
        for s in range(round(slope * 100) - 10, round(slope * 100) + 11)
        for h in range(round(shift * 10) - 20, round(shift * 10) + 21)
    )
    assert max(abs(d) for d in after) <= best + 1e-9
    # Before the fit: the boiler's own numbers on the plugin's bent curve, hotter throughout.
    before = _over_own(1.0, 5.0)
    assert min(before) > 1.0
    assert max(before) > 2.3


# --- L48: EMS-ESP's boiler data on the bench's broker (N11) -------------------------------------


def _n11():
    """The runner's N11 module, read for its numbers only: its imports need the runner's
    stand-in ``lib``, so the constants are taken from its source."""
    import ast

    tree = ast.parse((DEVENV / "j4" / "ems_esp_mqtt.py").read_text(encoding="utf-8"))
    found: dict[str, object] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            try:
                found[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                continue
    return found


def test_only_the_entity_instance_reads_ems_esp_over_mqtt() -> None:
    """The MQTT sensor N11 maps: on the entity instance alone, by the unique ID N11 finds it by,
    on EMS-ESP's nested boiler data under the base the plugin's form suggests, reading the field
    the plugin's device file names for the return — and nothing without it."""
    from custom_components.vtherm_smart_boiler import device_template_loader as loader

    assert [name for name in ROLES if "mqtt" in _load(name)] == ["entity"]
    (sensor,) = _load("entity")["mqtt"]["sensor"]
    n11 = _n11()
    assert sensor["unique_id"] == n11["SENSOR_ID"]
    assert sensor["state_topic"] == n11["TOPIC"] == "ems-esp/boiler_data"
    template = yaml.safe_load((loader.FOLDER / "ems_esp.yaml").read_text(encoding="utf-8"))
    (access,) = template["access"]
    readings = access["readings"]
    assert "boiler_data" in readings["listen"]["*"]
    assert readings["fields"][n11["SIGNAL"]] == n11["FIELD"] == "rettemp"
    assert "value_json.rettemp is defined else ''" in sensor["value_template"]
    assert (sensor["device_class"], sensor["unit_of_measurement"]) == ("temperature", "°C")


@pytest.fixture
def setup_instance(monkeypatch: pytest.MonkeyPatch):
    """The setup script, loaded from ``devenv/j4`` with its pure siblings; sys.modules as it was
    after (as tests/integration/test_j4_setup.py loads it)."""
    import importlib
    import sys

    monkeypatch.syspath_prepend(str(DEVENV / "j4"))
    before = set(sys.modules)
    yield importlib.import_module("setup_instance")
    for name in set(sys.modules) - before:
        del sys.modules[name]


def test_the_mixing_roles_heat_the_floor_behind_a_valve(setup_instance) -> None:
    """I28.6: the stand-alone and the entity configurations heat the living room's floor behind a
    mixing valve — the layout with the living room underfloor, the valve on its room alone —, each
    with the drive the setup script gives the plugin's circuit there (A, a target, on the
    stand-alone; B, a position, on the entity path); no other role has one. The gateway's and the
    starts' houses stay as their scenarios need them."""
    drives = setup_instance.MIXING_ROLES
    assert drives == {"standalone": "target", "entity": "position"}
    for name, role in ROLES.items():
        sim = _load(name)["boiler_sim"]
        if role not in drives:
            assert "mixing" not in sim, name
            continue
        assert sim["zones"] == "shared_loop", name
        assert sim["mixing"]["zones"] == [setup_instance.MIXING_ZONE], name
        assert sim["mixing"]["drive"] == drives[role], name
    for drive, (key, entity) in setup_instance.MIXING_ENTITIES.items():
        circuit = setup_instance.mixing_circuit(drive)
        assert circuit[key] == entity
        assert circuit["mixing_drive"] == drive
        assert circuit["floor_limiter"] is True  # EN 1264-4: control is blocked without it
        assert (
            circuit["zones"] == circuit["underfloor"] == [f"climate.{setup_instance.MIXING_ZONE}"]
        )


def test_the_runner_waits_as_the_plugin_earns_and_judges_a_limit() -> None:
    from custom_components.vtherm_smart_boiler.const import TICK_SECONDS
    from custom_components.vtherm_smart_boiler.core import freshness

    n11 = _n11()
    assert n11["HEARTBEATS_NEEDED"] == freshness.HEARTBEATS_NEEDED
    assert n11["FRESHNESS_FLOOR_S"] == freshness.FRESHNESS_FLOOR_S
    assert n11["LOOK_S"] == TICK_SECONDS


def test_v11_is_registered_on_the_gateway_and_only_there(j4) -> None:
    """W46: Boiler now's three states, brought about with the rooms and VT's helper — the
    gateway's configuration; the other roles do not run it."""
    run, vt_boiler = j4
    assert run.SCENARIOS["V11"] is vt_boiler.V11
    assert run.scenario_roles("V11") == {"gateway"}
    assert vt_boiler.SETTLE_S == 15.0


def test_the_broker_runs_only_with_its_profile_and_inside_its_network() -> None:
    """compose.yaml's broker: Eclipse Mosquitto 2.x pinned to its exact version, started only
    with its profile — a deploy starts neither it nor its pull —, no port published, its name
    the instance's, listening on 1883 for the instance's Home Assistant."""
    import re

    compose = yaml.safe_load((DEVENV / "compose.yaml").read_text(encoding="utf-8"))
    mqtt = compose["services"]["mqtt"]
    assert re.fullmatch(r"eclipse-mosquitto:2\.\d+\.\d+", mqtt["image"])
    assert mqtt["profiles"] == ["mqtt"]
    assert "ports" not in mqtt
    assert mqtt["container_name"] == "${HA_CONTAINER:-ha-test}-mqtt"
    script = mqtt["entrypoint"][-1]
    assert "listener 1883" in script
    assert "allow_anonymous true" in script
    assert script.endswith("exec mosquitto -c /tmp/mosquitto.conf")
    assert "profiles" not in compose["services"]["homeassistant"]
