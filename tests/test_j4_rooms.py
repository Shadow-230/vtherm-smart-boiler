"""J4's W2 checks its precondition before it starts (I12.26, ``devenv/j4/rooms.py``): where VT's
bath zone reads no window sensor — or another one — the scenario reads NOT RUN with the reason,
changing nothing; where it reads the simulator's bath window, it starts.

The runner's ``lib.py`` reads the test instances' access data when imported, so a stand-in takes
its place here, as in ``tests/test_j4_q5.py``: nothing connects anywhere."""

from __future__ import annotations

import importlib
import sys
import types
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

J4 = Path(__file__).resolve().parents[1] / "devenv" / "j4"
BATH = "climate.zone_bath"
WINDOW = "binary_sensor.boiler_sim_zone_bath_window"


class Started(Exception):
    """W2 went past its precondition: it asked Home Assistant to change something."""


@pytest.fixture
def j4(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, Any]]:
    """The runner's ``run`` and ``rooms`` modules, loaded with a stand-in ``lib``."""
    lib = types.ModuleType("lib")
    lib.__dict__.update(
        CONTAINER="ha-test",
        DEPLOYED_COMMIT="0123456789abcdef0123456789abcdef01234567",
        HA=object,
        ROLE_ENTITY="input_text.j4_role",
        ROOT=J4.parents[1],
        SIGNALS=(),
        ssh=None,
    )
    monkeypatch.syspath_prepend(str(J4))
    before = set(sys.modules)
    monkeypatch.setitem(sys.modules, "lib", lib)
    rooms = importlib.import_module("rooms")
    yield sys.modules["run"], rooms
    for name in set(sys.modules) - before:
        del sys.modules[name]


class FakeHA:
    def __init__(self, states: dict[str, dict[str, Any]]) -> None:
        self.states = states

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        return self.states.get(entity_id)

    async def call(self, *args: Any, **data: Any) -> None:
        raise Started


def _run(run: Any, window_manager: dict[str, Any] | None) -> Any:
    class Recorded(run.Run):
        asked: list[str]

        async def zones(self, mode: str = "heat") -> None:
            self.asked.append("zones")

        async def switch(self, on: bool, refusal_ok: bool = False) -> dict:
            self.asked.append("switch")
            return {}

    attributes = {} if window_manager is None else {"window_manager": window_manager}
    r = Recorded(FakeHA({BATH: {"state": "heat", "attributes": attributes}}), {})
    r.asked = []
    return r


@pytest.mark.parametrize(
    "window_manager",
    [
        pytest.param(None, id="no_window_configured"),
        pytest.param({"window_sensor_entity_id": None}, id="automatic_only"),
        pytest.param({"window_sensor_entity_id": "binary_sensor.other"}, id="another_sensor"),
    ],
)
async def test_w2_is_not_run_without_the_bath_window_in_vt(
    j4, window_manager: dict[str, Any] | None
) -> None:
    run, rooms = j4
    r = _run(run, window_manager)
    with pytest.raises(run.NotRun, match=WINDOW):
        await rooms.W2(r)
    assert r.asked == []


async def test_w2_starts_with_the_bath_window_in_vt(j4) -> None:
    run, rooms = j4
    r = _run(run, {"window_sensor_entity_id": WINDOW, "window_state": "off"})
    with pytest.raises(Started):
        await rooms.W2(r)
    assert r.asked == ["zones", "zones"]  # the zones set, then put back after the stop


def test_the_room_scenarios_are_registered(j4) -> None:
    run, rooms = j4
    assert run.SCENARIOS["T2"] is rooms.T2
    assert run.SCENARIOS["T3"] is rooms.T3
    assert run.SCENARIOS["W2"] is rooms.W2
    assert run.SCENARIOS["T4"] is rooms.T4  # I14.8: the parent over two children
    assert run.SCENARIOS["T5"] is rooms.T5  # I14.8: a zone outside the boiler, by the repair
    for sid in ("T2", "T3", "W2", "T4", "T5"):
        assert run.scenario_roles(sid) == {"gateway"}
    with pytest.raises(RuntimeError, match="taken twice"):
        rooms._register()


async def test_t4_is_not_run_without_the_living_rooms_second_device(j4) -> None:
    """T4's second device is a helper of the gateway's configuration: an instance deployed
    before it reads NOT RUN, and nothing is made in VT."""
    run, rooms = j4
    r = _run(run, None)
    with pytest.raises(run.NotRun, match=r"input_boolean\.j4_living_heater"):
        await rooms.T4(r)
    assert r.asked == []


def test_t4s_thermostats_are_the_room_and_its_parent(j4) -> None:
    """The second device's thermostat and the parent read the living room's thermometer; the
    parent drives the room's valve thermostat and the new one, and only the device's is counted
    by VT's central boiler; the gateway's configuration holds the device."""
    import yaml

    _run_module, rooms = j4

    def form(steps: list, step: str) -> dict:
        return next(s[2] for s in steps if s[:2] == ("form", step))

    heater, parent = rooms.heater_steps(), rooms.parent_steps()
    thermometer = "sensor.boiler_sim_zone_living_temperature"
    assert form(heater, "main")["temperature_sensor_entity_id"] == thermometer
    assert form(parent, "main")["temperature_sensor_entity_id"] == thermometer
    assert form(heater, "main")["used_by_controls_central_boiler"] is True
    assert form(parent, "main")["used_by_controls_central_boiler"] is False
    assert form(heater, "type")["underlying_entity_ids"] == [rooms.LIVING_HEATER]
    children = ["climate.zone_living", "climate.zone_living_heater"]
    assert form(parent, "type")["underlying_entity_ids"] == children
    config = yaml.safe_load((J4.parent / "config" / "configuration.yaml").read_text())
    assert rooms.LIVING_HEATER.split(".")[1] in config["input_boolean"]


# --- L47: T3 makes the bedroom call at VT's safety minimum before the freeze -----------------

BEDROOM = "climate.zone_bedroom"


class Frozen(Exception):
    """T3 froze the bedroom's thermometer."""


class BedroomHA:
    """VT's bedroom as T3 meets it: its duty read in turn from ``duties`` (the last one kept),
    its safety minimum 0.5 and safety off; nothing untrusted; a clock only the waits move."""

    rest = None  # VT's forms: ``set_vt_fields`` stands in

    def __init__(self, duties: list[float]) -> None:
        self.duties = duties
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self.elapsed = 0.0

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        if entity_id == BEDROOM:
            duty = self.duties.pop(0) if len(self.duties) > 1 else self.duties[0]
            safety = {"safety_state": "off", "safety_min_on_percent": 0.5}
            return {"state": "heat", "attributes": {"on_percent": duty, "safety_manager": safety}}
        if entity_id == "control_state":
            return {"state": "idle", "attributes": {"room_sensor_lost_zones": []}}
        return None

    async def entry(self, domain: str, title: str | None = None) -> dict[str, Any]:
        return {"entry_id": f"{domain}-{title}"}

    async def call(self, domain: str, service: str, **data: Any) -> None:
        self.calls.append((domain, service, data))
        if service == "freeze_room_sensor" and data.get("frozen", True):
            raise Frozen

    async def wait(self, seconds: float) -> None:
        self.elapsed += seconds

    async def until(self, predicate: Any, within: float, poll: float = 2.0) -> float | None:
        began = self.elapsed
        while self.elapsed - began < within:
            if await predicate():
                return self.elapsed - began
            self.elapsed += poll
        return None


def _t3(run: Any, rooms: Any, ha: BedroomHA, monkeypatch: pytest.MonkeyPatch) -> Any:
    async def own_fields(*_args: Any, **_kwargs: Any) -> bool:
        return True

    async def still(_r: Any) -> None:  # the outdoor nudges: not this test's subject
        return None

    monkeypatch.setattr(rooms, "set_vt_fields", own_fields)
    monkeypatch.setattr(rooms, "nudge_outdoor", still)

    class Switched(run.Run):
        async def switch(self, on: bool, refusal_ok: bool = False) -> dict:
            return {}

    return Switched(ha, {})


def _cooled(ha: BedroomHA) -> int:
    wanted = ("boiler_sim", "set_room_temperature", {"zone": "zone_bedroom", "temperature": 17.5})
    return ha.calls.index(wanted)


async def test_t3_freezes_only_once_the_bedroom_calls_at_vts_safety_minimum(
    j4, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L47 (J4 on qas 69ece67 and codes r, s): VT enters its safety mode only while the zone
    heats at its safety minimum or above (VT 10.6.5 ``feature_safety_manager.py``); at its target
    the bedroom did not, and T3 found nothing. T3 now sets the bedroom 2 K under its target after
    the clean state, waits until VT's duty reaches the minimum, checks it, and only then freezes
    the thermometer."""
    run, rooms = j4
    ha = BedroomHA([0.0, 0.2, 0.45, 0.6])
    r = _t3(run, rooms, ha, monkeypatch)
    with pytest.raises(Frozen):
        await rooms.T3(r)
    frozen = next(k for k, c in enumerate(ha.calls) if c[1] == "freeze_room_sensor")
    assert _cooled(ha) < frozen
    assert any(n.startswith("ok   the bedroom calls at VT's safety minimum") for n in r.notes)


async def test_t3_does_not_freeze_a_bedroom_short_of_vts_safety_minimum(
    j4, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On code r the bedroom's command stayed at 0.45 through the freeze, under VT's 0.5: T3
    now fails on its precondition, within its bound, and freezes nothing."""
    run, rooms = j4
    ha = BedroomHA([0.45])
    r = _t3(run, rooms, ha, monkeypatch)
    await rooms.T3(r)
    assert _cooled(ha) >= 0
    frozen = [c for c in ha.calls if c[1] == "freeze_room_sensor" and c[2].get("frozen", True)]
    assert frozen == []
    (failed,) = [n for n in r.notes if n.startswith("FAIL")]
    assert failed.startswith("FAIL the bedroom calls at VT's safety minimum"), failed
    assert "0.45" in failed
    assert ha.elapsed <= 60 + 60 + rooms.CALLING_WITHIN_S + 15
