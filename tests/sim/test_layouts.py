"""L74: the simulator's circuit layouts, switched on by a setting and a service, on the running
component (no real Home Assistant) — written from the spec
(``research/2026-12-25-l74-simulator-layouts-spec.md``), not from the code.

``circuits`` (YAML and the service ``set_circuits``: ``straight``, ``fixed_valve``,
``boiler_mixed``), the boiler's own lowest water in the read-back and the boiler's water, and an
installation without any of it exactly as before. The second circuit is in
``test_second_circuit.py``."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pytest
import voluptuous as vol
import yaml
from custom_components.boiler_sim.circuits import (
    FixedValveCircuit,
    PumpedCircuit,
)
from custom_components.boiler_sim.profiles import BOILERS
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from tests.sim.test_mixing_component import (  # the same helpers and shapes
    MIXED,
    TARGET,
    advance,
    number,
    scenario,
    setup,
    write,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.fixture
def hass_config_dir(tmp_path: Path) -> str:
    """A fresh, empty configuration directory per test, under its ``tmp_path``."""
    config = tmp_path / "config"
    config.mkdir()
    return str(config)


LIVING, BEDROOM, BATH = "zone_living", "zone_bedroom", "zone_bath"  # the shared loop's rooms
SECOND = (  # the second circuit's entities
    "number.boiler_sim_second_setpoint",
    "switch.boiler_sim_second_heating",
    "binary_sensor.boiler_sim_second_present",
    "binary_sensor.boiler_sim_second_active",
    "sensor.boiler_sim_second_read_back",
    "sensor.boiler_sim_second_water",
)
CONTROL_SETPOINT = "sensor.boiler_sim_control_setpoint"

STRAIGHT = {"kind": "straight", "id": "pump", "zones": [BEDROOM]}
FIXED = {"kind": "fixed_valve", "id": "valve", "zones": [BATH], "setting": 35.0}
MIXED2 = {"kind": "boiler_mixed", "id": "second", "zones": [LIVING], "device": "boiler"}
FITTED = [STRAIGHT, FIXED]

# Where the spec says a refusal: a service raises ``ServiceValidationError``, the YAML is not set
# up.
VALUES: list[list[dict[str, Any]]] = [
    [STRAIGHT | {"zones": [BEDROOM, BEDROOM]}],  # a room twice in a circuit
    [STRAIGHT, FIXED | {"zones": [BEDROOM]}],  # a room on two circuits
    [STRAIGHT | {"zones": ["zone_attic"]}],  # an unknown room
    [STRAIGHT | {"zones": []}],
    [STRAIGHT, FIXED | {"id": "pump"}],  # an ID twice
    [{k: v for k, v in FIXED.items() if k != "setting"}],  # a fixed valve without its setting
    [{k: v for k, v in STRAIGHT.items() if k != "id"}],
    [{k: v for k, v in STRAIGHT.items() if k != "zones"}],
    [{k: v for k, v in STRAIGHT.items() if k != "kind"}],
    [STRAIGHT | {"kind": "bypass"}],
    [FIXED | {"setting": math.nan}],
    [FIXED | {"setting": math.inf}],
    [FIXED | {"max_share": 0.0}],
    [FIXED | {"max_share": 1.5}],
    [FIXED | {"max_share": math.nan}],
    [FIXED | {"tau_s": 0.0}],
    [FIXED | {"tau_s": -10.0}],
    [STRAIGHT | {"flow_kw_per_k": 0.0}],
    [STRAIGHT | {"flow_kw_per_k": math.nan}],
    [STRAIGHT | {"flow_kw_per_k": math.inf}],
    [STRAIGHT | {"water_l": 0.0}],
    [STRAIGHT | {"water_l": math.nan}],
    [MIXED2, MIXED2 | {"id": "third", "zones": [BATH]}],  # at most one the boiler mixes
    [MIXED2 | {"device": "banana"}],
]
SHAPES: list[Any] = ["pump", [None], ["pump"], [STRAIGHT | {"zones": "zone_bedroom"}]]


def layout(hass: HomeAssistant) -> list[tuple[str, tuple[str, ...]]]:
    """The circuits with water of their own in the plant, as (ID, rooms)."""
    return [(c.setup.circuit_id, c.setup.zones) for c in hass.data["boiler_sim"].sim.plant.circuits]


def snapshot(hass: HomeAssistant) -> dict[str, Any]:
    """What a change of layout must not touch: the rooms, the water, the burner, the clock, the
    overrides and the counters."""
    sim = hass.data["boiler_sim"].sim
    return {
        "t": sim.t,
        "rooms": list(sim.plant.room),
        "water": sim.plant.water,
        "burner": sim.plant.burner,
        "ignore_writes": sim.ignore_writes,
        "counters": dict(sim.counters),
        "override": sim.plant.override_setpoint,
    }


async def cool(hass: HomeAssistant, *zones: str, to: float = 14.0) -> None:
    for zone in zones:
        await scenario(hass, "set_room_temperature", zone=zone, temperature=to)


def room(hass: HomeAssistant, zone: str) -> float:
    return float(hass.data["boiler_sim"].sim.room(zone))


async def fit(hass: HomeAssistant, *circuits: dict[str, Any]) -> None:
    await scenario(hass, "set_circuits", circuits=list(circuits))


async def run_heating(hass: HomeAssistant, freezer: Any, seconds: float) -> bool:
    """Advance ``seconds``; whether the burner burned at any time."""
    sim = hass.data["boiler_sim"].sim
    burned = False
    for _ in range(int(seconds // 10)):
        await advance(hass, freezer, 10)
        burned = burned or sim.last.flame
    return burned


# --- the layouts, through YAML and through the service -------------------------------------------


@pytest.mark.parametrize("through", ["yaml", "service"])
async def test_each_kind_is_fitted_with_its_values(
    hass: HomeAssistant, freezer: Any, through: str
) -> None:
    items = [
        STRAIGHT | {"flow_kw_per_k": 0.4, "water_l": 20.0},
        FIXED | {"max_share": 0.5, "tau_s": 90.0, "flow_kw_per_k": 0.3, "water_l": 40.0},
    ]
    if through == "yaml":
        assert await setup(hass, freezer, circuits=items)
    else:
        assert await setup(hass, freezer)
        await fit(hass, *items)
    assert layout(hass) == [("pump", (BEDROOM,)), ("valve", (BATH,))]
    pump, valve = hass.data["boiler_sim"].sim.plant.circuits
    assert type(pump) is PumpedCircuit
    assert type(valve) is FixedValveCircuit
    assert (pump.setup.flow_kw_per_k, pump.setup.water_l) == (0.4, 20.0)
    assert valve.setup.setting == 35.0
    assert (valve.setup.max_share, valve.setup.tau_s) == (0.5, 90.0)
    assert (valve.setup.flow_kw_per_k, valve.setup.water_l) == (0.3, 40.0)


@pytest.mark.parametrize("through", ["yaml", "service"])
async def test_the_defaults_of_a_circuit_are_the_setups_own(
    hass: HomeAssistant, freezer: Any, through: str
) -> None:
    if through == "yaml":
        assert await setup(hass, freezer, circuits=FITTED)
    else:
        assert await setup(hass, freezer)
        await fit(hass, *FITTED)
    pump, valve = hass.data["boiler_sim"].sim.plant.circuits
    assert (pump.setup.flow_kw_per_k, pump.setup.water_l) == (0.6, 30.0)
    assert (valve.setup.max_share, valve.setup.tau_s) == (0.6, 60.0)
    assert (valve.setup.flow_kw_per_k, valve.setup.water_l) == (0.6, 50.0)


async def test_a_fitted_circuit_runs_in_the_plant(hass: HomeAssistant, freezer: Any) -> None:
    """A pumped circuit on the bedroom takes the boiler's water while the room asks for heat."""
    assert await setup(hass, freezer)
    await fit(hass, STRAIGHT)
    await cool(hass, BEDROOM, BATH, LIVING)
    await advance(hass, freezer, 900)
    circuit = hass.data["boiler_sim"].sim.plant.circuits[0]
    assert circuit.flowing
    assert circuit.water > 25.0


async def test_the_service_replaces_every_circuit_the_mixing_one_included(
    hass: HomeAssistant, freezer: Any
) -> None:
    assert await setup(hass, freezer, mixing={"zones": [LIVING]}, circuits=[STRAIGHT])
    sim = hass.data["boiler_sim"].sim
    assert sim.mixing is not None
    assert hass.states.get(MIXED).state != "unavailable"  # type: ignore[union-attr]
    before = snapshot(hass)
    await fit(hass, FIXED | {"zones": [LIVING, BATH]})  # the living room free of the mixing valve
    assert layout(hass) == [("valve", (LIVING, BATH))]
    assert sim.mixing is None
    assert hass.states.get(MIXED).state == "unavailable"  # type: ignore[union-attr]
    assert hass.states.get(TARGET).state == "unavailable"  # type: ignore[union-attr]
    with pytest.raises(ServiceValidationError):
        await scenario(hass, "stick_mixing_valve")
    assert snapshot(hass) == before  # rooms, water, burner, clock and overrides stay


@pytest.mark.parametrize("put_back", [{"circuits": []}, {}])
async def test_the_yaml_s_own_layout_is_put_back(
    hass: HomeAssistant, freezer: Any, put_back: dict[str, Any]
) -> None:
    """An empty list, or no ``circuits`` at all, brings back the YAML's circuits and its mixing
    circuit."""
    assert await setup(hass, freezer, mixing={"zones": [LIVING]}, circuits=[STRAIGHT])
    await fit(hass, FIXED | {"zones": [LIVING]})
    assert hass.data["boiler_sim"].sim.mixing is None
    await scenario(hass, "set_circuits", **put_back)
    sim = hass.data["boiler_sim"].sim
    assert layout(hass) == [("pump", (BEDROOM,))]
    assert sim.mixing is not None
    assert sim.mixing.setup.zones == (LIVING,)
    assert hass.states.get(MIXED).state != "unavailable"  # type: ignore[union-attr]
    await scenario(hass, "stick_mixing_valve")  # its services answer again


async def test_putting_back_where_the_yaml_has_none_leaves_none(
    hass: HomeAssistant, freezer: Any
) -> None:
    assert await setup(hass, freezer)
    await fit(hass, STRAIGHT)
    await scenario(hass, "set_circuits", circuits=[])
    assert layout(hass) == []
    assert hass.data["boiler_sim"].sim.mixing is None


@pytest.mark.parametrize("circuits", VALUES)
async def test_a_service_layout_that_contradicts_itself_is_refused_and_changes_nothing(
    hass: HomeAssistant, freezer: Any, circuits: list[dict[str, Any]]
) -> None:
    assert await setup(
        hass, freezer, mixing={"zones": [LIVING]}, circuits=[STRAIGHT], second_circuit=True
    )
    before, fitted = snapshot(hass), layout(hass)
    with pytest.raises(ServiceValidationError):
        await fit(hass, *circuits)
    assert layout(hass) == fitted == [("pump", (BEDROOM,))]
    assert hass.data["boiler_sim"].sim.mixing is not None  # the mixing circuit not taken out
    assert snapshot(hass) == before


@pytest.mark.parametrize("circuits", SHAPES)
async def test_a_service_layout_of_the_wrong_shape_is_refused(
    hass: HomeAssistant, freezer: Any, circuits: Any
) -> None:
    assert await setup(hass, freezer, circuits=[STRAIGHT])
    with pytest.raises((ServiceValidationError, vol.Invalid)):
        await scenario(hass, "set_circuits", circuits=circuits)
    assert layout(hass) == [("pump", (BEDROOM,))]


@pytest.mark.parametrize("circuits", VALUES)
async def test_a_yaml_layout_that_contradicts_itself_is_not_set_up(
    hass: HomeAssistant, freezer: Any, circuits: list[dict[str, Any]]
) -> None:
    assert not await setup(hass, freezer, circuits=circuits, second_circuit=True)


async def test_a_yaml_room_on_the_mixing_circuit_and_another_is_not_set_up(
    hass: HomeAssistant, freezer: Any
) -> None:
    conf = {"circuits": [STRAIGHT | {"zones": [LIVING]}], "mixing": {"zones": [LIVING]}}
    assert not await setup(hass, freezer, **conf)


# --- the boiler's own lowest water ------------------------------------------------------------


async def test_without_a_lowest_water_the_boiler_has_none(
    hass: HomeAssistant, freezer: Any
) -> None:
    assert await setup(hass, freezer)
    assert hass.data["boiler_sim"].sim.plant.boiler.lowest_water is None


async def test_the_yaml_sets_the_lowest_water(hass: HomeAssistant, freezer: Any) -> None:
    assert await setup(hass, freezer, lowest_water=45.0)
    assert hass.data["boiler_sim"].sim.plant.boiler.lowest_water == 45.0


@pytest.mark.parametrize("value", [19.9, 70.1, math.nan, "warm"])
async def test_a_yaml_lowest_water_outside_its_range_is_not_set_up(
    hass: HomeAssistant, freezer: Any, value: Any
) -> None:
    assert not await setup(hass, freezer, lowest_water=value)


@pytest.mark.parametrize("value", [20.0, 45.5, 70.0])
async def test_the_service_sets_the_lowest_water_within_its_range(
    hass: HomeAssistant, freezer: Any, value: float
) -> None:
    assert await setup(hass, freezer)
    await scenario(hass, "set_lowest_water", temperature=value)
    assert hass.data["boiler_sim"].sim.plant.boiler.lowest_water == value


@pytest.mark.parametrize("value", [19.9, 70.1, -5.0, math.nan, math.inf, "warm"])
async def test_a_lowest_water_outside_its_range_is_refused_and_keeps_the_old(
    hass: HomeAssistant, freezer: Any, value: Any
) -> None:
    assert await setup(hass, freezer, lowest_water=45.0)
    with pytest.raises((ServiceValidationError, vol.Invalid)):
        await scenario(hass, "set_lowest_water", temperature=value)
    assert hass.data["boiler_sim"].sim.plant.boiler.lowest_water == 45.0


@pytest.mark.parametrize("call", [{}, {"temperature": None}])
async def test_an_empty_lowest_water_means_none(
    hass: HomeAssistant, freezer: Any, call: dict[str, Any]
) -> None:
    assert await setup(hass, freezer, lowest_water=45.0)
    await scenario(hass, "set_lowest_water", **call)
    assert hass.data["boiler_sim"].sim.plant.boiler.lowest_water is None


async def test_a_new_boiler_keeps_the_lowest_water(hass: HomeAssistant, freezer: Any) -> None:
    assert await setup(hass, freezer, lowest_water=45.0)
    await scenario(hass, "set_boiler", profile="short_cycling")
    boiler = hass.data["boiler_sim"].sim.plant.boiler
    assert boiler.lowest_water == 45.0
    assert boiler.anti_cycle_s == BOILERS["short_cycling"].anti_cycle_s  # the new one in force


@pytest.mark.parametrize(("shown", "read_back"), [(True, 45.0), (False, 35.0)])
async def test_the_read_back_shows_the_raised_value_unless_it_is_set_to_show_what_was_written(
    hass: HomeAssistant, freezer: Any, shown: bool, read_back: float
) -> None:
    """A boiler with a lowest water of 45 °C that is asked for 35 °C works to 45 °C; a real one
    shows that (default), and the choice ``shown`` false leaves the read-back at 35 °C. The
    boiler's water is the raised one either way."""
    assert await setup(hass, freezer, outdoor=15.0)
    await scenario(hass, "set_lowest_water", temperature=45.0, shown=shown)
    sim = hass.data["boiler_sim"].sim
    sim.gateway_setpoint(hass.data["boiler_sim"].now(), 35.0)
    assert sim.gateway_read_back() == read_back
    await advance(hass, freezer, 20)
    assert sim.gateway_read_back() == read_back
    assert sim.last.setpoint >= 45.0
    assert number(hass, CONTROL_SETPOINT) >= 45.0


async def test_a_request_above_the_lowest_water_is_read_back_as_asked(
    hass: HomeAssistant, freezer: Any
) -> None:
    assert await setup(hass, freezer, outdoor=15.0)
    await scenario(hass, "set_lowest_water", temperature=45.0)
    sim = hass.data["boiler_sim"].sim
    sim.gateway_setpoint(hass.data["boiler_sim"].now(), 55.0)
    assert sim.gateway_read_back() == 55.0


# --- an installation without any of it ----------------------------------------------------------


async def test_the_old_configuration_is_as_it_was(hass: HomeAssistant, freezer: Any) -> None:
    assert await setup(hass, freezer)
    sim = hass.data["boiler_sim"].sim
    assert sim.plant.circuits == ()
    assert sim.mixing is None
    assert sim.plant.boiler.lowest_water is None
    for entity_id in SECOND:
        assert hass.states.get(entity_id) is None, entity_id
    await scenario(hass, "set_circuits", circuits=[])  # nothing to put back: no change
    assert sim.plant.circuits == ()


async def test_the_old_mixing_configuration_is_as_it_was(hass: HomeAssistant, freezer: Any) -> None:
    assert await setup(hass, freezer, mixing={"zones": [LIVING], "drive": "target"})
    assert layout(hass) == []
    assert hass.data["boiler_sim"].sim.mixing is not None
    await write(hass, TARGET, 34.0)
    await advance(hass, freezer, 1800)
    assert number(hass, MIXED) == pytest.approx(34.0, abs=0.5)
    for entity_id in SECOND:
        assert hass.states.get(entity_id) is None, entity_id


def test_the_entity_test_instance_has_the_second_circuit_switched_on() -> None:
    config = Path(__file__).parents[2] / "devenv" / "config" / "entity.yaml"
    assert "second_circuit: true" in config.read_text(encoding="utf-8")
    assert (
        yaml.safe_load(config.read_text(encoding="utf-8"))["boiler_sim"]["second_circuit"] is True
    )
