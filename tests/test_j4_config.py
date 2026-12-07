"""J4's test configurations (devenv/config/*.yaml): each names its role for the runner and
base.py (input_text.j4_role, the test session's review of 2026-11-22), each holds the helper VT's
central boiler switches (I12.8), and the gateway's carries the automation through which J4's I2
switches control."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import yaml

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
