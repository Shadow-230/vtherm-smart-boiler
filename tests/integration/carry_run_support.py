"""What the tests of a settings save that carries control (I23.5, ``plan-i23-5-settings-save.md``)
share: the three routes of the simulator that lapse by itself — a gateway beside an OpenTherm
thermostat, a stand-alone gateway, EMS-ESP's options —, a control section changed by a save or left
as it was, a setup held back at a chosen place, and what the boiler's device was sent.

Written from the plan: what a test reads is the simulator's command log, its override and its
demand, the repair issues and the journal; never the control unit's private fields.
"""

from __future__ import annotations

import asyncio
import copy
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

import pytest
from homeassistant.core import ServiceRegistry
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.vtherm_smart_boiler.const import DOMAIN

from .harness import VT_HELPER
from .test_acceptance import LOWEST, Rig, start

HAND_BACK_OWED = "hand_back_owed"
NOT_HEATED = "setup_failed_not_heated"
STOPPED_HEATING = "control_stopped_heating"
# The lowest water temperature the entries of these tests are stored with (the migration keeps
# 0.2.1's value in a minor version 1 entry).
LOWEST_WATER = LOWEST

EMS_ESP_CONTROL: dict[str, Any] = {
    "write_path": "entity",
    "setpoint_entity": "number.boiler_sim_flow_setpoint",
    "write_type": "expiring",
    "hand_back": "timeout",
    "topology": "virtual",
    "vt_boiler_helper": VT_HELPER,
}
EMS_ESP_BOILER = {
    "class": "flow_setpoint",
    "dhw": "combi",
    "connection": "ems_esp",
    "control_mode": "full",
}


@dataclass(frozen=True)
class Route:
    """One lapsing route of the simulator: how it is started, what its device was sent, and
    what the whole hand-back is on it."""

    name: str
    sim: dict[str, Any] = field(default_factory=dict)
    control: dict[str, Any] = field(default_factory=dict)
    entry_options: dict[str, Any] | None = None
    gateway: bool = True  # written through opentherm_gw; else through a setpoint entity
    stops_heating: bool = False  # a hand-back or a lapse stops heating (a stand-alone gateway)

    async def start(self, rig: Rig) -> None:
        await start(
            rig,
            sim=dict(self.sim) or None,
            entry_options=copy.deepcopy(self.entry_options),
            **self.control,
        )

    def log(self, rig: Rig) -> list[tuple[str, Any]]:
        """Everything the boiler's device was sent through the route, in order."""
        raw = rig.sim.commands.gateway if self.gateway else rig.sim.commands.entity
        return [(kind, value) for _t, kind, value in raw if kind in ("setpoint", "ch")]

    def whole_hand_back(self) -> list[tuple[str, Any]]:
        """The whole hand-back: ``CS=<lowest>``, ``CH=1``, ``CS=0`` on a gateway; the lowest,
        then nothing more, on a timeout entity."""
        if self.gateway:
            return [("setpoint", LOWEST_WATER), ("ch", True), ("setpoint", 0.0)]
        return [("setpoint", LOWEST_WATER)]


GATEWAY = Route("gateway", stops_heating=False)
STANDALONE = Route(
    "standalone",
    sim={"topology": "standalone"},
    control={"topology": "gateway_standalone"},
    stops_heating=True,
)
EMS_ESP = Route(
    "ems_esp",
    sim={"device": "ems_esp"},
    control=EMS_ESP_CONTROL,
    entry_options={"boiler": EMS_ESP_BOILER},
    gateway=False,
)
ROUTES = [GATEWAY, STANDALONE, EMS_ESP]


def route_ids(routes: list[Route] | None = None) -> list[str]:
    return [route.name for route in routes or ROUTES]


async def heating(rig: Rig, route: Route, seconds: float = 60.0) -> None:
    """The route started, control switched on, and a minute of heating under control."""
    await route.start(rig)
    await rig.switch(True)
    await rig.advance(seconds)
    assert rig.sim.plant.override_active(rig.now())
    assert rig.state("sensor", "control_state").state == "heating"
    assert rig.entry is not None


def control_changed(rig: Rig) -> dict[str, Any]:
    """The entry's options with the heating curve's slope moved: the control section changes
    (it holds the curve), the route does not."""
    assert rig.entry is not None
    options = copy.deepcopy(dict(rig.entry.options))
    curve = dict(options["control"].get("curve", {}))
    curve["slope"] = round(float(curve.get("slope", 1.0)) + 0.01, 2)
    options["control"]["curve"] = curve
    return options


def control_unchanged(rig: Rig) -> dict[str, Any]:
    """The options with a value moved outside the control section — a save the plugin reloads
    for all the same."""
    assert rig.entry is not None
    options = copy.deepcopy(dict(rig.entry.options))
    parameters = dict(options.get("parameters", {}))
    parameters["boiler_max_power"] = float(parameters.get("boiler_max_power", 15.0)) + 1.0
    options["parameters"] = parameters
    return options


async def settle(turns: int = 60) -> None:
    """Let what is ready run, with no time passing and without waiting for tasks that are held
    on purpose (``async_block_till_done`` would wait for them for good)."""
    for _ in range(turns):
        await asyncio.sleep(0)


async def save(rig: Rig, options: dict[str, Any]) -> None:
    """A settings save, as the settings window and the Boiler page make it: the options written
    and the reload that follows run to their end."""
    assert rig.entry is not None
    rig.hass.config_entries.async_update_entry(rig.entry, options=options)
    await rig.hass.async_block_till_done()


async def pass_time(
    rig: Rig, seconds: float, step: float = 10.0, demand: list[bool] | None = None
) -> None:
    """The clock moves while a setup is held (the plugin's own timers are let go then, the
    simulated boiler and the zones go on); nothing here waits for a task held on purpose.
    ``demand``: the boiler's demand after each step is added to it."""
    elapsed = 0.0
    while elapsed < seconds:
        rig.freezer.tick(step)
        elapsed += step
        async_fire_time_changed(rig.hass)
        await settle()
        rig.mirror_zones()
        if demand is not None:
            demand.append(bool(rig.sim.last.demand))


def times_heating_stopped(demand: list[bool]) -> int:
    """How many times the boiler's demand fell in the trace."""
    return sum(1 for before, after in pairwise(demand) if before and not after)


class Gate:
    """A function of the setup that waits, once, until the test lets it go: holds the next
    setup back at that place."""

    def __init__(self) -> None:
        self.reached = asyncio.Event()
        self.open = asyncio.Event()
        self.hits = 0

    def install(
        self, monkeypatch: pytest.MonkeyPatch, owner: object, name: str, *, after: int = 0
    ) -> None:
        """``owner.name`` waits at its ``after + 1``-th call from now on (the earlier ones pass)."""
        original: Callable[..., Awaitable[Any]] = getattr(owner, name)

        async def held(*args: Any, **kwargs: Any) -> Any:
            self.hits += 1
            if self.hits == after + 1 and not self.open.is_set():
                self.reached.set()
                await self.open.wait()
            return await original(*args, **kwargs)

        monkeypatch.setattr(owner, name, held)

    async def held(self) -> None:
        """Wait until the setup stands at the gate (the reload before it has run its course)."""
        await self.reached.wait()


def hold_before_the_unit(monkeypatch: pytest.MonkeyPatch) -> Gate:
    """The next setup waits where it reads the device files — after it took the carry, before
    its control unit is built."""
    from custom_components.vtherm_smart_boiler import device_template_loader

    gate = Gate()
    gate.install(monkeypatch, device_template_loader, "async_read_device_files")
    return gate


def hold_the_next_setup(monkeypatch: pytest.MonkeyPatch) -> Gate:
    """The next setup waits before it begins — the carry still in memory, not yet taken."""
    from custom_components import vtherm_smart_boiler

    gate = Gate()
    gate.install(monkeypatch, vtherm_smart_boiler, "async_setup_entry")
    return gate


def hold_before_the_platforms(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> Gate:
    """The next setup waits where it forwards the platforms — its control unit built and the
    carry taken up, before the first step can write."""
    gate = Gate()
    gate.install(monkeypatch, rig.hass.config_entries, "async_forward_entry_setups")
    return gate


ALARMS_OFF = (
    "alarm_hand_back_failed",
    "alarm_write_failed",
    "alarm_write_ignored",
    "alarm_outside_change",
    "alarm_control_error",
)


def control_unit(rig: Rig) -> Any:
    """The running entry's control unit (the one place a test reads its session)."""
    assert rig.entry is not None
    return rig.entry.runtime_data.control


def assert_taken_up_cleanly(rig: Rig) -> None:
    """Control on and heating, no latch for another controller, no lost command counted, no
    alarm of a failed write or hand-back, no blocker."""
    assert rig.state("binary_sensor", "control").state == "on"
    assert rig.state("binary_sensor", "control").attributes["blockers"] == []
    assert rig.state("sensor", "control_state").state == "heating"
    for alarm in ALARMS_OFF:
        assert rig.state("binary_sensor", alarm).state == "off", alarm
    session = control_unit(rig)._session.loop
    assert not session.control.latched
    assert session.losses == ()


def last_setpoint(log: list[tuple[str, Any]]) -> float:
    """The last setpoint a log holds."""
    return next(value for kind, value in reversed(log) if kind == "setpoint")


def control_changed_much(rig: Rig) -> dict[str, Any]:
    """As ``control_changed`` with a slope move the water shows: the new session's setpoint is
    told from the old one at a glance."""
    options = control_changed(rig)
    curve = dict(options["control"]["curve"])
    curve["slope"] = round(float(curve["slope"]) + 0.09, 2)
    options["control"]["curve"] = curve
    return options


def age_the_last_write(rig: Rig, route: Route, age_s: float) -> None:
    """The clock moves — no timer fires, nothing runs — until the last setpoint the plugin wrote
    to the device is ``age_s`` old: a save made just before a keep-alive was due."""
    raw = rig.sim.commands.gateway if route.gateway else rig.sim.commands.entity
    written = max(t for t, kind, _value in raw if kind == "setpoint")
    move = age_s - (rig.now() - written)
    assert move >= 0, (age_s, rig.now() - written)
    rig.freezer.tick(move)


class Failing:
    """The plugin's writes to the boiler's device made to fail while ``on``: a service of the
    gateway's or of the setpoint entity's domain raises, nothing reaches the device (the
    simulator's log shows none). The test's own calls to the simulator are untouched."""

    def __init__(self, domains: tuple[str, ...] = ("opentherm_gw", "number")) -> None:
        self.on = False
        self.domains = domains
        self.refused: list[tuple[str, str]] = []

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        original = ServiceRegistry.async_call
        failing = self

        async def async_call(registry: ServiceRegistry, *args: Any, **kwargs: Any) -> Any:
            domain = args[0] if args else kwargs.get("domain")
            service = args[1] if len(args) > 1 else kwargs.get("service")
            if failing.on and domain in failing.domains:
                failing.refused.append((str(domain), str(service)))
                raise HomeAssistantError(f"{domain}.{service} could not be sent")
            return await original(registry, *args, **kwargs)

        monkeypatch.setattr(ServiceRegistry, "async_call", async_call)


def issue(rig: Rig, key: str) -> ir.IssueEntry | None:
    assert rig.entry is not None
    return ir.async_get(rig.hass).async_get_issue(DOMAIN, f"{key}_{rig.entry.entry_id}")


def issues_of_the_entry(rig: Rig) -> set[str]:
    assert rig.entry is not None
    registry = ir.async_get(rig.hass)
    return {
        key.removesuffix(f"_{rig.entry.entry_id}")
        for domain, key in registry.issues
        if domain == DOMAIN and key.endswith(rig.entry.entry_id)
    }


def kinds(rig: Rig) -> list[str]:
    """The journal's entries as kinds, oldest first (the journal survives a reload)."""
    assert rig.entry is not None
    return [str(entry.kind.value) for entry in rig.entry.runtime_data.journal.entries]
