"""W64: J4's V13 (``devenv/j4/vt_boiler.py``), the boiler's own pause, proven in process before it
ever runs on the test Home Assistant (``docs/en/development/plans/plan-w64-boiler-pause.md``, rules
R1 to R8 and the J4 section).

V13 runs here against ``Bench``, a gateway instance in miniature on its own clock, moved only by the
runner's waits — nothing connects anywhere. The bench plays, from the plan and the simulator's
documented behaviour (not from the code under test):

- VT's central boiler: its helper on while the rooms calling reach its threshold, off at once below;
- the simulator's burner with its restart lockout (``set_lockout``), its pump — running while
  heating is commanded, running on for its overrun after the demand ends, standing in the restart
  wait once the overrun is over where ``pump_stands`` was set, never in a hot-water run — and a
  hot-water draw whose burner starts after the diverter's changeover (the pump sensor reads on in
  a draw);
- the plugin: heating on VT's helper, VT's "off" held while heat flows, the settings the scenario
  changes (the switch "Count the boiler's own pauses", which reloads the plugin and so forgets what
  the pump's signal showed), and "Gives no heat" with its reason and ``boiler_pauses`` by R1 to R8.

A sound plugin passes. A broken one is played by an option of the bench, each meant to be caught by
a check of V13 of its own: the sensor never on in the pause, on without its minute, on while the
pump runs on, held on after the burner returns, on with another reason, on with the switch off,
never ``counted``, off between two reasons of one gap, no hot-water reason, heating switched off
by the pause, no setpoint repeats; and where the pause cannot come about — the burner never
stopping, the lockout ignored, the pump never standing or never running on, the draw never
ending, the signals missing or stale, the settings not offered or not saved — V13 fails or skips
clearly, and does not hang. Every run is checked for what V13 puts back: the simulator's lockout
and pump, the switch, control, VT's threshold and the rooms."""

# The fixture ``runner`` is imported by name: each test's parameter of that name is the fixture
# pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import math
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any, NamedTuple

import pytest

from .j4_inprocess import runner  # noqa: F401

START = 1_768_197_600.0  # 2026-01-12 06:00 UTC
HELPER = "input_boolean.j4_vt_central_boiler"
THRESHOLD = "number.central_configuration_boiler_activation_threshold"
FLAME = "binary_sensor.boiler_sim_flame"
DHW = "binary_sensor.boiler_sim_dhw_active"
PUMP = "binary_sensor.boiler_sim_pump_running"
COUNT_PAUSES = "count_pauses"
# The runner's three rooms (``run.ZONES``): each one's setpoint; its room is 3 K below it.
ROOM_SETPOINTS = {"zone_living": 20.5, "zone_bedroom": 19.5, "zone_bath": 22.0}
PROFILE_LOCKOUT_S = 180.0  # the simulator's own restart lockout, as V13 puts it back
PAUSE = "boiler_pause"
SHOWN: Any = object()  # the settings' form as the bench shows it (``form``)
LAG_S = 2  # the plugin sees the simulator's report this many seconds late
DRAW_S = 120.0  # hot water: nothing is judged for belief for this long after it (plan, R5)
MOVED = 5000.0  # V13 on any bench ends within this many seconds of its clock: no hang


class Seen(NamedTuple):
    """What the simulator reported in one second."""

    flame: bool
    pump: bool
    dhw: bool


class Bench:
    """A gateway instance in miniature, a second at a time on its own clock (``now``).

    The world: the burner lights while heating is commanded and its restart lockout (``lockout_s``,
    from its last stop; a hot-water second is a stop) is over, unless ``ignores_lockout``, and goes
    out with heating off (``burner_sticks``: it burns on). The pump runs while heating is commanded,
    and ``overrun_s`` after it ends; with ``pump_stands`` it stands in the wait once ``overrun_s``
    after the last stop is over (``pump_ignores_stands``: the option has no effect;
    ``pump_stuck_on``: it never stops). A hot-water draw (``start_dhw``): the burner out for the
    diverter's 60 s, then burning; the pump sensor on all through; ``dhw_never_ends``,
    ``dhw_ignored`` for a broken one. ``ignores_zero_lockout``: a lockout of 0 s is not taken.

    The plugin follows the plan: heating on VT's helper, held ``hold`` s after VT's "off" while heat
    flows. ``count_pauses`` is the switch. "Gives no heat" by R1 to R8, in this order: off with no
    room calling, ``vt_not_calling`` while heating is not commanded, ``hot_water`` in a draw, then
    the pause — on, ``boiler_pause``, where the pump's signal is believed (R5: seen running on for
    30 s after a burn for heating with the flame out; lost with the pump off for 60 s in a burn),
    flame, pump and hot water off for ``wait_s`` (R2), or at once where the sensor was on already
    (R3); off at the step that sees either on (R4). ``boiler_pauses``: ``waiting_for_pump`` until
    the pump is believed, then ``counted``; none with the switch off. It steps every ``tick_s``
    and at once on a call of the runner, and reads the simulator ``LAG_S`` s late.

    Broken, one at a time: ``never_pause``, ``wait_s`` (0: at once; large: late), ``ignores_pump``,
    ``end_after_s`` (stays on after what ends it), ``reason`` (another name), ``ignores_switch``
    (with ``keeps_belief``: what the pump's signal showed survives the reload),
    ``attr_when_off``, ``never_believes``, ``attr_stuck``, ``on_while_burning``, ``stays_between``
    False, ``hot_water_reason`` False, ``pause_writes_off``, ``repeats_setpoint`` False,
    ``never_heats``.

    The settings: ``form`` is what "Heating" shows (``SHOWN``: the switch as stored);
    ``save_fails_from`` the number of the save (1 on) from which every save is refused;
    ``no_threshold_entity``;
    ``rejects_put_back``: the simulator answers the lockout put back with an error;
    ``fails_put_back`` (``lockout``, ``threshold``, ``rooms``): that step's call is lost with a
    connection error; ``repeats_off_before_on``: the plugin repeats "off" once more just before
    each "on" (sound); ``silent_writes``: it commands nothing;
    ``hidden`` and ``unavailable``: entities not shown, or shown unavailable."""

    def __init__(
        self,
        *,
        hold: float = 120.0,
        tick_s: int = 10,
        lag_s: int = LAG_S,
        lockout_s: float = PROFILE_LOCKOUT_S,
        overrun_s: float = 300.0,
        count_pauses: bool = False,
        ignores_lockout: bool = False,
        burner_sticks: bool = False,
        pump_ignores_stands: bool = False,
        pump_stuck_on: bool = False,
        dhw_never_ends: bool = False,
        dhw_ignored: bool = False,
        ignores_zero_lockout: bool = False,
        never_pause: bool = False,
        wait_s: float = 60.0,
        ignores_pump: bool = False,
        end_after_s: float = 0.0,
        reason: str = PAUSE,
        ignores_switch: bool = False,
        keeps_belief: bool = False,
        attr_when_off: str | None = None,
        never_believes: bool = False,
        attr_stuck: str | None = None,
        on_while_burning: bool = False,
        stays_between: bool = True,
        hot_water_reason: bool = True,
        pause_writes_off: bool = False,
        repeats_setpoint: bool = True,
        never_heats: bool = False,
        form: Any = SHOWN,
        save_fails_from: int | None = None,
        no_threshold_entity: bool = False,
        rejects_put_back: bool = False,
        fails_put_back: frozenset[str] = frozenset(),
        repeats_off_before_on: bool = False,
        silent_writes: bool = False,
        hidden: frozenset[str] = frozenset(),
        unavailable: frozenset[str] = frozenset(),
    ) -> None:
        self.now = START
        self.hold, self.tick_s, self.lag_s = hold, tick_s, lag_s
        self.lockout_s, self.overrun_s = lockout_s, overrun_s
        self.ignores_lockout, self.burner_sticks = ignores_lockout, burner_sticks
        self.pump_ignores_stands, self.pump_stuck_on = pump_ignores_stands, pump_stuck_on
        self.dhw_never_ends, self.dhw_ignored = dhw_never_ends, dhw_ignored
        self.ignores_zero_lockout = ignores_zero_lockout
        self.never_pause, self.wait_s, self.ignores_pump = never_pause, wait_s, ignores_pump
        self.end_after_s, self.reason_name = end_after_s, reason
        self.ignores_switch, self.attr_when_off = ignores_switch, attr_when_off
        self.keeps_belief = keeps_belief
        self.never_believes, self.attr_stuck = never_believes, attr_stuck
        self.on_while_burning, self.stays_between = on_while_burning, stays_between
        self.hot_water_reason, self.pause_writes_off = hot_water_reason, pause_writes_off
        self.repeats_setpoint, self.never_heats = repeats_setpoint, never_heats
        self.form, self.save_fails_from = form, save_fails_from
        self.no_threshold_entity = no_threshold_entity
        self.rejects_put_back, self.fails_put_back = rejects_put_back, fails_put_back
        self.repeats_off_before_on, self.silent_writes = repeats_off_before_on, silent_writes
        self.set_values = 0
        self.hidden, self.unavailable = hidden, unavailable
        # The rooms as a reset leaves them: satisfied; V13 makes them call and puts them back
        self.setpoints = dict.fromkeys(ROOM_SETPOINTS, 15.0)
        self.temps = {zone: setpoint - 3.0 for zone, setpoint in ROOM_SETPOINTS.items()}
        # VT
        self.threshold, self.helper, self.off_since = 1.0, "off", None
        # the world
        self.flame = self.pump = self.burner = False
        self.last_stop = -math.inf
        self.demand_end: float | None = None
        self.had_demand = False
        self.pump_stands = False
        self.dhw_until: float | None = None
        self.dhw_since: float | None = None
        self.hist: dict[int, Seen] = {}
        # the plugin
        self.control = False
        self.count = count_pauses
        self.heating = False
        self._forget()
        # the log
        self.gw: list[tuple[float, str, object]] = []
        self.calls: list[tuple[float, str, str, dict[str, Any]]] = []
        self.saves: list[dict[str, Any]] = []
        self.save_count = 0

    def _forget(self) -> None:
        """The plugin's memory, which a reload or switching control off clears (plan, R5)."""
        self.believed, self.burn, self.read_off = False, False, True
        self.quiet_until = -math.inf
        self.pump_on_since: float | None = None
        self.pump_off_since: float | None = None
        self.quiet_since: float | None = None
        self.end_since: float | None = None
        self.sensor_on, self.sensor_reason = False, None
        self.shown, self.reason = "unavailable", None

    # --- the world, a second at a time -------------------------------------------------------

    def _dhw(self) -> bool:
        return self.dhw_until is not None and self.now < self.dhw_until

    def calling_zones(self) -> list[str]:
        return [
            zone for zone, setpoint in self.setpoints.items() if setpoint - self.temps[zone] >= 1.0
        ]

    def _vt(self) -> bool:
        before = self.helper
        self.helper = "on" if len(self.calling_zones()) >= self.threshold else "off"
        if before == "on" and self.helper == "off":
            self.off_since = self.now
        return before != self.helper

    def _world(self) -> None:
        heats, now = self.heating, self.now
        if heats:
            self.demand_end = None
        elif self.had_demand:
            self.demand_end = now  # the heating demand ends now: the pump runs on
        self.had_demand = heats
        if self._dhw():
            if self.dhw_since is None:
                self.dhw_since = now
            self.burner = False  # the heating burner is out all through the draw
            self.last_stop = now
            self.pump = False  # the circulation goes to the tank
            self.flame = now - self.dhw_since >= 60.0  # the draw's burn, after the changeover
        else:
            self.dhw_since = None
            overrun = self.demand_end is not None and now - self.demand_end < self.overrun_s
            self.pump = heats or overrun or self.pump_stuck_on
            if self.burner and not heats and not self.burner_sticks:
                self.burner, self.last_stop = False, now
            elif heats and (self.ignores_lockout or now - self.last_stop >= self.lockout_s):
                self.burner = True
            self.flame = self.burner
            standing = (
                self.pump_stands
                and not self.pump_ignores_stands
                and not self.burner
                and self.overrun_s <= now - self.last_stop < self.lockout_s
            )
            if self.pump and heats and standing and not self.pump_stuck_on:
                self.pump = False  # the boiler's own pause: the pump stands in the restart wait
        self.hist[int(now)] = Seen(self.flame, self.pump or self._dhw(), self._dhw())

    def _seen(self) -> Seen:
        """The simulator's report ``lag_s`` seconds old, the newest one there is at that age (the
        plugin steps before the world of its own second)."""
        at = int(self.now) - self.lag_s
        first = min(self.hist, default=at)
        while at not in self.hist and at > first:
            at -= 1
        return self.hist.get(at, Seen(False, False, False))

    # --- the plugin ---------------------------------------------------------------------------

    def _plugin(self) -> None:
        seen = self._seen()
        heat = False
        if self.control and not self.never_heats:
            if self.helper == "on":
                heat = True
            elif (
                self.heating
                and seen.flame
                and not seen.dhw
                and self.off_since is not None
                and self.now - self.off_since < self.hold
            ):
                heat = True  # VT's "off" held while heat flows
        self._set_heating(heat)
        self._no_heat(seen, heat)
        repeat = self.control and self.heating and self.repeats_setpoint
        if (
            repeat
            and int(self.now - START) % 30 == 0
            and (self.now, "setpoint", 40.0) not in self.gw
        ):
            self.gw.append((self.now, "setpoint", 40.0))
        if self.pause_writes_off and self.shown == "on" and self.reason == self.reason_name:
            self._set_heating(False)

    def _set_heating(self, heat: bool) -> None:
        if heat != self.heating and not self.silent_writes:
            if heat and self.repeats_off_before_on:  # the last repeat of "off", just before "on"
                self.gw.append((self.now, "ch", False))
            self.gw.append((self.now, "ch", heat))
        self.heating = heat

    def _judge_belief(self, seen: Seen, heat: bool) -> None:
        """R5: the pump's signal earns belief by running on 30 s after a burn for heating, the
        flame out; loses it by standing off 60 s in a burn for heating. Not judged in hot water,
        for ``DRAW_S`` after it, and until it has read off since (a tank's pump running on earns
        none); belief earned before stays."""
        if seen.dhw:
            self.burn, self.quiet_until = False, self.now + DRAW_S
            self.pump_on_since = self.pump_off_since = None
            self.read_off = False
            return
        if not seen.pump:
            self.read_off = True
        if self.now < self.quiet_until or not self.read_off:
            return
        if heat and seen.flame:
            self.burn, self.pump_on_since = True, None
            if seen.pump:
                self.pump_off_since = None
            else:
                self.pump_off_since = (
                    self.now if self.pump_off_since is None else self.pump_off_since
                )
                if self.now - self.pump_off_since >= 60.0:
                    self.believed = False
        elif self.burn and not seen.flame:
            self.pump_off_since = None
            if not seen.pump:
                self.pump_on_since = None
            else:
                self.pump_on_since = self.now if self.pump_on_since is None else self.pump_on_since
                if self.now - self.pump_on_since >= 30.0 and not self.never_believes:
                    self.believed = True

    def _no_heat(self, seen: Seen, heat: bool) -> None:
        if not self.control:
            self._forget()
            return
        counting = self.count or self.ignores_switch
        if counting:
            self._judge_belief(seen, heat)
        calling = bool(self.calling_zones())
        ok = (
            counting
            and not self.never_pause
            and calling
            and heat
            and self.believed
            and not seen.flame
            and not seen.dhw
            and (self.ignores_pump or not seen.pump)
        )
        on, reason = False, None
        if not calling:
            pass
        elif not heat:
            on, reason = True, "vt_not_calling"
        elif seen.dhw and self.hot_water_reason:
            on, reason = True, "hot_water"
        elif ok:
            self.quiet_since = self.now if self.quiet_since is None else self.quiet_since
            held = self.sensor_on and self.stays_between
            if held or self.now - self.quiet_since >= self.wait_s:
                on, reason = True, self.reason_name
            self.end_since = None
        elif counting and not self.never_pause and self.on_while_burning and heat and seen.flame:
            on, reason = True, self.reason_name
        if not ok:
            self.quiet_since = None
            ended = self.sensor_on and self.sensor_reason == self.reason_name and not on
            if ended and self.end_after_s > 0:  # held on after what ends it
                self.end_since = self.now if self.end_since is None else self.end_since
                if self.now - self.end_since < self.end_after_s:
                    on, reason = True, self.reason_name
            else:
                self.end_since = None
        self.sensor_on, self.sensor_reason = on, reason
        self.shown, self.reason = ("on" if on else "off"), reason

    def _pauses(self) -> str | None:
        if self.attr_stuck is not None and self.count:
            return self.attr_stuck
        if not self.count:
            return self.attr_when_off
        return "counted" if self.believed else "waiting_for_pump"

    # --- the clock ------------------------------------------------------------------------------

    def settle(self, event: bool = True) -> None:
        changed = self._vt()
        if event or changed or int(self.now - START) % self.tick_s == 0:
            self._plugin()
        self._world()

    def tick(self, seconds: float) -> None:
        end = self.now + seconds
        while self.now < end:
            self.now = min(end, self.now + 1.0)
            self.settle(event=False)

    # --- the runner's HA ------------------------------------------------------------------------

    async def wait(self, seconds: float) -> None:
        self.tick(seconds)

    async def until(self, predicate: Any, within: float, poll: float = 2.0) -> float | None:
        began = self.now
        while self.now - began < within:
            if await predicate():
                return self.now - began
            self.tick(poll)
        return None

    def since(self, t: float, kind: str | None = None) -> list[tuple[float, str, object]]:
        return [c for c in self.gw if c[0] >= t and (kind is None or c[1] == kind)]

    async def state_of(self, entity_id: str) -> dict[str, Any] | None:
        on = {True: "on", False: "off"}
        seen = self._seen()  # Home Assistant shows the simulator's report, the plugin reads it too
        no_heat: dict[str, Any] = {}
        if self.shown == "on":
            no_heat["reason"] = self.reason
        pauses = self._pauses()
        if pauses is not None:
            no_heat["boiler_pauses"] = pauses
        states: dict[str, tuple[str, dict[str, Any]]] = {
            "control_state": (
                "heating" if self.heating else "idle",
                {"vt_off_hold_s": self.hold, "vt_off_hold_source": "learned"},
            ),
            "control": (on[self.control], {}),
            "no_heat": (self.shown, no_heat),
            HELPER: (self.helper, {}),
            THRESHOLD: (str(self.threshold), {}),
            FLAME: (on[seen.flame], {}),
            PUMP: (on[seen.pump], {}),
            DHW: (on[seen.dhw], {}),
        }
        if entity_id not in states or entity_id in self.hidden:
            return None
        state, attrs = states[entity_id]
        if entity_id in self.unavailable:
            state, attrs = "unavailable", {}
        return {"state": state, "attributes": attrs}

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        return await self.state_of(entity_id)

    def _lost(self, service: str, data: dict[str, Any]) -> bool:
        """The put-back's own calls lost (``fails_put_back``): the lockout put back (180 s), the
        third threshold write of a sound run (its last), the rooms' modes (only the put back sets
        them)."""
        lockout = service == "set_lockout" and float(data["seconds"]) == PROFILE_LOCKOUT_S
        threshold = service == "set_value" and self.set_values == 3
        rooms = service == "set_hvac_mode"
        return (
            ("lockout" in self.fails_put_back and lockout)
            or ("threshold" in self.fails_put_back and threshold)
            or ("rooms" in self.fails_put_back and rooms)
        )

    async def call(self, domain: str, service: str, **data: Any) -> dict[str, str] | None:
        """A service call; an error comes back as ``{"error": ...}``, as the runner's HA has it."""
        self.calls.append((self.now, domain, service, data))
        if (
            self.rejects_put_back
            and service == "set_lockout"
            and float(data["seconds"]) == PROFILE_LOCKOUT_S
        ):
            return {"error": "the simulator took no such lockout"}
        if service == "set_value":
            self.set_values += 1
        if self._lost(service, data):
            raise ConnectionError(f"{service} lost")
        if (domain, service) == ("number", "set_value"):
            self.threshold = float(data["value"])
        elif (domain, service) == ("climate", "set_temperature"):
            self.setpoints[str(data["entity_id"]).removeprefix("climate.")] = float(
                data["temperature"]
            )
        elif (domain, service) == ("boiler_sim", "set_room_temperature"):
            self.temps[str(data["zone"])] = float(data["temperature"])
        elif (domain, service) == ("boiler_sim", "set_lockout"):
            seconds = float(data["seconds"])
            if not (seconds == 0 and self.ignores_zero_lockout):
                self.lockout_s = seconds
                self.pump_stands = bool(data.get("pump_stands", False))
        elif (domain, service) == ("boiler_sim", "start_dhw") and not self.dhw_ignored:
            ends = math.inf if self.dhw_never_ends else self.now + float(data["minutes"]) * 60.0
            self.dhw_until = ends
        self.settle()

    async def ws_cmd(self, payload: dict[str, Any]) -> Any:
        assert payload["type"] == "config/entity_registry/list"
        if self.no_threshold_entity:
            return []
        return [
            {
                "platform": "versatile_thermostat",
                "unique_id": "boiler_activation_threshold",
                "entity_id": THRESHOLD,
            }
        ]

    async def rest(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        raise AssertionError("V13 asks the settings only through options_shown and save_options")

    async def entry(self, domain: str, title: str | None = None) -> dict[str, Any]:
        assert domain == "vtherm_smart_boiler"
        return {"entry_id": "entry-1", "domain": domain}

    async def entities(self) -> dict[str, str]:
        return {}

    async def issues(self) -> list[dict[str, Any]]:
        return []

    # --- the settings -----------------------------------------------------------------------------

    async def options_shown(self, _rest: Any, _entry: str, item: str) -> dict[str, Any] | None:
        assert item == "heating"
        if self.form is SHOWN:
            return {COUNT_PAUSES: self.count}
        return self.form  # type: ignore[no-any-return]

    async def save_options(
        self, _rest: Any, _entry: str, changes: dict[str, Any], items: Any, **kwargs: Any
    ) -> dict[str, Any]:
        assert tuple(items) == ("heating",)
        assert set(kwargs["required"]) == {COUNT_PAUSES} == set(changes)
        self.save_count += 1
        if self.save_fails_from is not None and self.save_count >= self.save_fails_from:
            raise self.refused(f"save {self.save_count} refused", {"errors": {"base": "refused"}})
        self.saves.append(dict(changes))
        self.count = bool(changes[COUNT_PAUSES])
        believed = self.believed
        self._forget()  # the plugin reloads
        self.believed = believed and self.keeps_belief
        return {"type": "create_entry"}

    refused: Callable[[str, dict[str, Any]], Exception]  # the runner's ``OptionsNotSaved``

    def services(self, service: str) -> list[dict[str, Any]]:
        return [data for _t, _domain, name, data in self.calls if name == service]


# --- the runner's modules on the bench ---------------------------------------------------------


@pytest.fixture
def j4(runner: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """The runner's modules with ``Bench``'s clock as theirs, and the settings' two functions
    (``options_shown``, ``save_options``) answered by the bench: they speak to the instance's REST
    API, which a scenario tests elsewhere."""
    vt_boiler = runner("vt_boiler")
    run = runner("run")
    walk = runner("walk")
    benches: list[Bench] = []
    clock = SimpleNamespace(time=lambda: benches[-1].now if benches else START)
    monkeypatch.setattr(run, "time", clock)
    monkeypatch.setattr(vt_boiler, "time", clock)

    async def options_shown(rest: Any, entry: str, item: str) -> Any:
        return await benches[-1].options_shown(rest, entry, item)

    async def save_options(rest: Any, entry: str, changes: Any, items: Any, **kwargs: Any) -> Any:
        return await benches[-1].save_options(rest, entry, changes, items, **kwargs)

    monkeypatch.setattr(vt_boiler, "options_shown", options_shown)
    monkeypatch.setattr(vt_boiler, "save_options", save_options)
    Bench.refused = walk.OptionsNotSaved
    return SimpleNamespace(run=run, vt=vt_boiler, walk=walk, benches=benches)


def runner_on(j4: Any, bench: Bench) -> Any:
    """``Run`` on the bench, control switched by its own flag (the options' tick, I11)."""
    j4.benches.append(bench)

    class Switched(j4.run.Run):
        async def switch(self, on: bool, refusal_ok: bool = False) -> dict[str, Any]:
            bench.control = on
            bench.settle()
            return {}

    return Switched(bench, {})


async def play(j4: Any, bench: Bench) -> tuple[Any, BaseException | None]:
    """V13 on the bench: the run, and what it raised, if anything."""
    r = runner_on(j4, bench)
    try:
        await j4.vt.V13(r)
    except Exception as err:
        return r, err
    return r, None


def failed(r: Any) -> list[str]:
    return [n for n in r.notes if n.startswith("FAIL")]


def put_back(bench: Bench, *, switch: bool = False) -> None:
    """V13's end, whichever way it ended: the simulator's own lockout with its pump running as
    before, control off, VT's threshold as it was, the rooms' modes and setpoints set as the base
    has them, the switch as it was."""
    assert bench.services("set_lockout")[-1] == {"seconds": PROFILE_LOCKOUT_S}
    assert bench.lockout_s == PROFILE_LOCKOUT_S
    assert bench.pump_stands is False
    assert not bench.control
    assert bench.threshold == 1.0
    assert bench.count is switch
    assert bench.setpoints == ROOM_SETPOINTS
    modes = [d for _t, _d, name, d in bench.calls if name == "set_hvac_mode"]
    assert modes == [] or all(d.get("hvac_mode") == "heat" for d in modes[-3:])
    assert bench.now - START < MOVED  # it ended: no hang


def put_back_untouched(bench: Bench) -> None:
    """V13 skipped before it changed anything: nothing sent, nothing saved."""
    assert bench.calls == []
    assert bench.saves == []
    assert not bench.control
    assert bench.count is False
    assert bench.lockout_s == PROFILE_LOCKOUT_S


def told_in(r: Any) -> float:
    """The seconds the check on the pause after the draw names: ``boiler_pause <n> s after``."""
    note = next(n for n in r.notes if "the pump stands: boiler_pause" in n)
    return float(note.split("boiler_pause ")[1].split(" s")[0])


# --- the plugin is sound ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("tick_s", "lag_s"),
    [(10, 2), (10, 0), (5, 5), (10, 10), (1, 0)],
    ids=["step-10-lag-2", "step-10-no-lag", "step-5-lag-5", "step-10-lag-10", "step-1"],
)
async def test_v13_passes_on_a_sound_plugin(j4: Any, tick_s: int, lag_s: int) -> None:
    bench = Bench(tick_s=tick_s, lag_s=lag_s)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert r.ok, r.notes
    assert not failed(r)
    assert len([n for n in r.notes if n.startswith("ok")]) >= 15, r.notes
    lo, hi = j4.vt.PAUSE_TOLD_S
    assert lo <= told_in(r) <= hi
    put_back(bench)
    assert bench.saves == [{COUNT_PAUSES: True}, {COUNT_PAUSES: False}, {COUNT_PAUSES: False}]


async def test_v13_passes_and_puts_the_switch_back_on_where_it_was_on(j4: Any) -> None:
    bench = Bench(count_pauses=True)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert r.ok, r.notes
    assert bench.saves[-1] == {COUNT_PAUSES: True}
    put_back(bench, switch=True)


async def test_v13_passes_where_the_plugin_repeats_one_last_off_before_it_heats(j4: Any) -> None:
    """The plugin repeats its "off" once more just before VT's helper turns on: the "off" before
    VT's call is not heating switched off in a pause — only what follows the first "on" counts."""
    bench = Bench(repeats_off_before_on=True)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert r.ok, r.notes
    assert ("ch", False) in r.cmds(0.0, "ch")  # the repeat was there
    put_back(bench)


async def test_v13_passes_with_no_hold_of_vt_s_off(j4: Any) -> None:
    """A hold of 0 s (VT's "off" applied at once): the burner out at once, the pump runs on."""
    bench = Bench(hold=0.0)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert r.ok, r.notes
    put_back(bench)


async def test_v13_brings_about_each_step_of_the_pause(j4: Any) -> None:
    """The scenario's story on the bench, step by step: the burner lit on VT's call; the pump seen
    running on after the stop; the pump standing in the wait with the burner out; the pause told
    from ``vt_not_calling`` to ``boiler_pause`` on one gap; a draw; the pause told again; the
    burner back at the end."""
    bench = Bench()
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert r.ok, r.notes
    sim = [
        (name, data) for _t, _d, name, data in bench.calls if name in ("set_lockout", "start_dhw")
    ]
    assert sim[0] == ("set_lockout", {"seconds": 1800.0, "pump_stands": True})
    assert ("start_dhw", {"minutes": 3.0}) in sim
    assert ("set_lockout", {"seconds": 0}) in sim
    assert sim[-1] == ("set_lockout", {"seconds": PROFILE_LOCKOUT_S})
    thresholds = [data["value"] for _t, _d, name, data in bench.calls if name == "set_value"]
    assert thresholds[0] == 9  # raised above any count first
    assert thresholds[1:] == [1.0, 1.0]  # then put back, and at the end
    notes = " ".join(r.notes)
    for said in (
        "the burner burning on VT's call",
        "the pump seen running on after the burn",
        "VT calls inside the boiler's wait: from vt_not_calling to boiler_pause with no 'off'",
        "a hot-water draw: gives no heat for hot_water",
        "the pump stands: boiler_pause",
        "heating commanded all through the pauses",
        "the switch off, the pump standing",
    ):
        assert f"ok   {said}" in notes, (said, r.notes)


def test_v13_is_registered_for_the_gateway(j4: Any) -> None:
    assert j4.run.SCENARIOS["V13"] is j4.vt.V13
    assert j4.run.scenario_roles("V13") == {"gateway"}


# --- the plugin is broken: the check that must catch it ---------------------------------------

# Each broken plugin, the check of V13 that must fail. A failed check is a note starting "FAIL ".
BROKEN = [
    pytest.param(
        {"never_pause": True},
        ["VT calls inside the boiler's wait", "the pump stands: boiler_pause"],
        id="sensor-never-on-in-the-pause",
    ),
    pytest.param(
        {"wait_s": 0.0}, ["the pump stands: boiler_pause"], id="on-at-once-without-its-minute"
    ),
    pytest.param(
        {"wait_s": 20.0}, ["the pump stands: boiler_pause"], id="on-after-a-third-of-the-minute"
    ),
    pytest.param({"wait_s": 150.0}, ["the pump stands: boiler_pause"], id="on-far-too-late"),
    pytest.param(
        {"ignores_pump": True},
        ["the pump runs on after the draw"],
        id="on-while-the-pump-runs-on",
    ),
    pytest.param(
        {"end_after_s": 60.0},
        ["then gives no heat off"],
        id="held-on-after-the-burner-returns",
    ),
    pytest.param(
        {"reason": "boiler_wait"},
        ["VT calls inside the boiler's wait", "the pump stands: boiler_pause"],
        id="on-with-another-reason",
    ),
    pytest.param(
        {"ignores_switch": True, "keeps_belief": True},
        ["the switch off, the pump standing"],
        id="on-with-the-switch-off",
    ),
    pytest.param(
        {"attr_when_off": "counted"},
        ["the switch off, the pump standing"],
        id="boiler-pauses-shown-with-the-switch-off",
    ),
    pytest.param(
        {"never_believes": True},
        ["the pump seen running on after the burn"],
        id="boiler-pauses-never-counted",
    ),
    pytest.param(
        {"attr_stuck": "waiting_for_pump"},
        ["the pump seen running on after the burn"],
        id="boiler-pauses-stuck-waiting",
    ),
    pytest.param(
        {"attr_stuck": "counted"},
        ["after the reload the pump's signal is not believed yet"],
        id="boiler-pauses-counted-from-the-start",
    ),
    pytest.param(
        {"silent_writes": True},
        ["heating commanded all through the pauses"],
        id="heating-never-commanded",
    ),
    pytest.param(
        {"on_while_burning": True},
        ["then gives no heat off"],
        id="on-while-the-burner-burns",
    ),
    pytest.param(
        {"stays_between": False},
        ["VT calls inside the boiler's wait: from vt_not_calling"],
        id="off-between-the-two-reasons-of-one-gap",
    ),
    pytest.param(
        {"hot_water_reason": False},
        ["a hot-water draw: gives no heat for hot_water"],
        id="no-hot-water-reason",
    ),
    pytest.param(
        {"pause_writes_off": True},
        ["heating commanded all through the pauses"],
        id="the-pause-switches-heating-off",
    ),
    pytest.param(
        {"repeats_setpoint": False}, ["the setpoint repeated as before"], id="no-setpoint-repeats"
    ),
    pytest.param(
        {"ignores_zero_lockout": True},
        ["the wait over: the pump or the burner is back", "then gives no heat off"],
        id="the-wait-never-ends",
    ),
    pytest.param(
        {"dhw_ignored": True},
        ["a hot-water draw: gives no heat for hot_water"],
        id="no-draw-comes",
    ),
]


@pytest.mark.parametrize(("broken", "caught"), BROKEN)
async def test_v13_fails_with_the_check_that_catches_a_broken_plugin(
    j4: Any, broken: dict[str, Any], caught: list[str]
) -> None:
    bench = Bench(**broken)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert not r.ok, r.notes
    fails = failed(r)
    for said in caught:
        assert any(said in f for f in fails), (said, r.notes)
    put_back(bench)


async def test_v13_catches_a_plugin_that_never_heats_and_stops_there(j4: Any) -> None:
    bench = Bench(never_heats=True)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert len(failed(r)) == 1, r.notes
    assert "heating on VT's call" in failed(r)[0]
    assert bench.services("start_dhw") == []
    put_back(bench)


async def test_v13_stops_where_the_burner_does_not_go_out(j4: Any) -> None:
    """The pause cannot come about: one failure after VT's "off", nothing judged, all put back."""
    bench = Bench(burner_sticks=True)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert len(failed(r)) == 1, r.notes
    assert "VT's 'off': the burner out" in failed(r)[0]
    assert bench.services("start_dhw") == []
    put_back(bench)


async def test_v13_stops_where_the_draw_never_ends(j4: Any) -> None:
    bench = Bench(dhw_never_ends=True)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert any("the draw is over" in f for f in failed(r)), r.notes
    put_back(bench)


async def test_v13_fails_where_the_burner_lights_in_the_wait_and_skips_without_a_standing_pump(
    j4: Any,
) -> None:
    """The restart lockout not kept: VT's call lights the burner at once, so there is no pause to
    tell — the check on it fails — and the pump never stands: the run is skipped, not failed or
    hung."""
    bench = Bench(ignores_lockout=True)
    r, err = await play(j4, bench)
    assert isinstance(err, j4.run.NotRun), (err, r.notes)
    assert "never stood" in str(err)
    assert any("VT calls inside the boiler's wait" in f for f in failed(r)), r.notes
    put_back(bench)


# --- the pause cannot come about: skipped, with its reason ------------------------------------


async def test_v13_is_not_run_where_the_pump_never_stands(j4: Any) -> None:
    """The simulator without the option: the pump runs all the wait (a boiler whose pump never
    stops), so the sensor is never told — and V13 says it did not run."""
    bench = Bench(pump_ignores_stands=True)
    r, err = await play(j4, bench)
    assert isinstance(err, j4.run.NotRun), (err, r.notes)
    assert "never stood" in str(err)
    put_back(bench)


async def test_v13_is_not_run_where_the_pump_never_stops_at_all(j4: Any) -> None:
    bench = Bench(pump_stuck_on=True)
    r, err = await play(j4, bench)
    assert isinstance(err, j4.run.NotRun), (err, r.notes)
    assert "never stood" in str(err)
    assert not any(n.startswith("ok   the pump seen running on") for n in r.notes)
    put_back(bench)


async def test_v13_is_not_run_where_the_pump_is_never_seen_running_on(j4: Any) -> None:
    """A boiler with no overrun: the pump's signal is never believed, which is no fault of the
    plugin's — skipped, with the reason."""
    bench = Bench(overrun_s=0.0)
    r, err = await play(j4, bench)
    assert isinstance(err, j4.run.NotRun), (err, r.notes)
    assert "not seen running on" in str(err)
    put_back(bench)


@pytest.mark.parametrize(
    "form",
    [None, {}, {COUNT_PAUSES: "on"}, {COUNT_PAUSES: 1}, {COUNT_PAUSES: None}, {"bypass": True}],
    ids=["no-form", "empty", "string", "number", "none", "another-switch"],
)
async def test_v13_is_not_run_where_the_settings_do_not_ask_the_switch(j4: Any, form: Any) -> None:
    """An instance without the switch, or a form that gives it as no yes or no: nothing is sent
    or saved."""
    bench = Bench(form=form)
    r, err = await play(j4, bench)
    assert isinstance(err, j4.run.NotRun), (err, r.notes)
    assert "Count the boiler's own pauses" in str(err)
    put_back_untouched(bench)


async def test_v13_is_not_run_where_vt_shows_no_threshold(j4: Any) -> None:
    bench = Bench(no_threshold_entity=True)
    r, err = await play(j4, bench)
    assert isinstance(err, j4.run.NotRun), (err, r.notes)
    assert "device threshold" in str(err)
    put_back_untouched(bench)


# --- signals missing or stale -----------------------------------------------------------------


@pytest.mark.parametrize("shown", ["hidden", "unavailable"])
@pytest.mark.parametrize(
    ("entity", "outcome"),
    [
        (PUMP, "not-run"),  # no pump signal, no pause to look at
        (FLAME, "fails"),  # the burner's going out cannot be seen
        ("no_heat", "fails"),  # the sensor itself is not there
    ],
    ids=["pump", "flame", "sensor"],
)
async def test_v13_does_not_pass_or_hang_where_a_signal_is_missing_or_stale(
    j4: Any, entity: str, outcome: str, shown: str
) -> None:
    bench = Bench(**{shown: frozenset({entity})})
    r, err = await play(j4, bench)
    if outcome == "not-run":
        assert isinstance(err, j4.run.NotRun), (err, r.notes)
    else:
        assert err is None, (err, r.notes)
    assert not r.ok or isinstance(err, j4.run.NotRun), r.notes
    put_back(bench)


# --- put back where V13 stops in its middle or the settings are not saved ---------------------


@pytest.mark.parametrize("fails_from", [1, 2, 3], ids=["first-save", "switch-off", "put-back"])
async def test_v13_puts_everything_back_where_a_save_is_refused(j4: Any, fails_from: int) -> None:
    """A refused save raises (the instance's settings are in question) — and the lockout, control,
    VT's threshold and the rooms are put back first; the refusal is raised after them."""
    bench = Bench(save_fails_from=fails_from)
    r, err = await play(j4, bench)
    assert isinstance(err, ExceptionGroup), (err, r.notes)  # what was not put back, told
    assert [type(e) for e in err.exceptions] == [j4.walk.OptionsNotSaved]
    assert bench.services("set_lockout")[-1] == {"seconds": PROFILE_LOCKOUT_S}
    assert bench.lockout_s == PROFILE_LOCKOUT_S
    assert bench.pump_stands is False
    assert not bench.control
    assert bench.threshold == 1.0
    assert bench.setpoints == ROOM_SETPOINTS
    assert bench.now - START < MOVED


@pytest.mark.parametrize(
    "lost",
    [
        {"lockout"},
        {"threshold"},
        {"rooms"},
        {"lockout", "threshold"},
        {"lockout", "threshold", "rooms"},
    ],
    ids=["lockout", "threshold", "rooms", "lockout-and-threshold", "all-three"],
)
async def test_v13_puts_the_switch_back_and_says_so_where_a_put_back_step_fails(
    j4: Any, lost: set[str]
) -> None:
    """A step of the put back lost (a connection error, not an answered error): every step after
    it still runs — control off, the switch saved as it was, what else was lost not stopping what
    comes after — and V13 raises the failures together, naming each."""
    bench = Bench(fails_put_back=frozenset(lost), count_pauses=True)
    r, err = await play(j4, bench)
    assert isinstance(err, ExceptionGroup), (err, r.notes)
    assert len(err.exceptions) == len(lost)
    assert all(isinstance(e, ConnectionError) for e in err.exceptions)
    assert not bench.control
    assert bench.saves[-1] == {COUNT_PAUSES: True}  # the switch as it was, saved last
    assert bench.count is True
    if "lockout" not in lost:
        assert bench.lockout_s == PROFILE_LOCKOUT_S
    if "threshold" not in lost:
        assert bench.threshold == 1.0
    if "rooms" not in lost:
        assert bench.setpoints == ROOM_SETPOINTS


async def test_v13_puts_the_switch_back_where_a_check_fails_and_a_put_back_step_fails(
    j4: Any,
) -> None:
    """A check in the middle fails (the burner never goes out) and the lockout's put back is lost:
    the threshold, control and the switch are still put back; the failure is raised."""
    bench = Bench(burner_sticks=True, fails_put_back=frozenset({"lockout"}))
    r, err = await play(j4, bench)
    assert isinstance(err, ExceptionGroup), (err, r.notes)
    assert any("the burner out" in n for n in failed(r)), r.notes
    assert bench.threshold == 1.0
    assert not bench.control
    assert bench.count is False
    assert bench.setpoints == ROOM_SETPOINTS


async def test_v13_puts_everything_back_where_a_check_in_its_middle_fails(j4: Any) -> None:
    """A check fails at VT's call inside the wait (a plugin that never tells the pause) and V13
    goes on to the end, where it puts back: asserted for each of its states."""
    bench = Bench(never_pause=True, count_pauses=True)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert not r.ok, r.notes
    put_back(bench, switch=True)


async def test_v13_puts_everything_back_where_it_stops_early(j4: Any) -> None:
    """V13 returns half-way (the burner never lights): the switch on was saved, so it is saved
    back, the rooms' setpoints set again, control off."""
    bench = Bench(never_heats=True, count_pauses=True)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert not r.ok, r.notes
    assert bench.saves == [{COUNT_PAUSES: True}, {COUNT_PAUSES: True}]
    put_back(bench, switch=True)
    # the same with the switch off before: saved on, then back off
    bench = Bench(never_heats=True)
    r, err = await play(j4, bench)
    assert bench.saves == [{COUNT_PAUSES: True}, {COUNT_PAUSES: False}]
    put_back(bench)


async def test_v13_ends_with_control_off_and_the_rooms_set_as_the_base_has_them(j4: Any) -> None:
    bench = Bench()
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert r.ok, r.notes
    last = {
        data["entity_id"]: data["temperature"]
        for _t, _d, name, data in bench.calls
        if name == "set_temperature"
    }
    assert last == {f"climate.{zone}": target for zone, target in ROOM_SETPOINTS.items()}
    assert not bench.control


# --- faults found in V13 itself: each asserts what V13 should do, and is expected to fail
# --- until it does (``xfail`` strict: a fixed V13 turns it red, to be taken out) --------------


@pytest.mark.xfail(
    strict=True,
    reason="V13 line 1721 on: the switch-off run has no burn and overrun before its pause, so no "
    "pump signal is ever believed there: a plugin that ignores the switch passes",
)
async def test_v13_catches_a_plugin_that_ignores_the_switch_though_it_forgets_at_the_reload(
    j4: Any,
) -> None:
    """The plan wants "the same again with the switch off": the pump seen running on after a burn
    for heating, then standing. With the switch off V13 only lights the burner and draws hot
    water, so a plugin that ignores the switch but earns belief only from an overrun (as the plan's
    R5 has it, and forgets it at the reload the switch's save makes) tells no pause there, and V13
    passes it."""
    bench = Bench(ignores_switch=True)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert not r.ok, r.notes


@pytest.mark.xfail(
    strict=True,
    reason="V13 lines 1667 and 1750: float() of VT's threshold state 'unavailable' raises in the "
    "run, and again in the put back, which then never writes: the threshold stays raised",
)
async def test_v13_with_an_unavailable_threshold_is_not_run_or_puts_it_back(j4: Any) -> None:
    bench = Bench(unavailable=frozenset({THRESHOLD}))
    r, err = await play(j4, bench)
    assert err is None or isinstance(err, j4.run.NotRun), (err, r.notes)
    assert bench.threshold == 1.0


@pytest.mark.xfail(
    strict=True,
    reason="V13 line 1749: the put-back of the lockout is not read: an error answer passes, and "
    "the simulator keeps the 30-minute wait with its standing pump for the next scenario",
)
async def test_v13_fails_where_the_simulator_refuses_the_lockout_put_back(j4: Any) -> None:
    bench = Bench(rejects_put_back=True)
    r, err = await play(j4, bench)
    assert err is None, (err, r.notes)
    assert not r.ok or bench.lockout_s == PROFILE_LOCKOUT_S, r.notes


# --- the bench itself plays the plan ----------------------------------------------------------


def _fresh(**options: Any) -> Bench:
    """A bench with control on, VT calling, heating, the burner burning and the pump on."""
    bench = Bench(count_pauses=True, **options)
    bench.setpoints = dict(ROOM_SETPOINTS)
    bench.control = True
    bench.settle()
    bench.tick(5)
    assert bench.heating
    assert bench.flame
    assert bench.pump
    return bench


async def test_the_bench_s_pump_runs_on_after_the_stop_and_then_stands() -> None:
    """The simulator as the plan and ``plant.py`` document it: after the demand ends the pump runs
    on 300 s; it stands in the restart wait only with ``pump_stands`` and only once the overrun
    after the burner's stop is over, never while it burns."""
    bench = _fresh()
    await bench.call("boiler_sim", "set_lockout", seconds=1800.0, pump_stands=True)
    bench.control = False
    bench.settle()
    bench.tick(1)
    assert not bench.flame
    bench.tick(290)
    assert (await bench.state(PUMP) or {})["state"] == "on"
    bench.tick(20)
    assert (await bench.state(PUMP) or {})["state"] == "off"
    bench.control = True
    bench.settle()
    bench.tick(30)
    assert bench.heating
    assert (await bench.state(PUMP) or {})["state"] == "off"  # standing, the burner locked out
    assert (await bench.state(FLAME) or {})["state"] == "off"
    await bench.call("boiler_sim", "set_lockout", seconds=0)
    bench.tick(3)
    assert (await bench.state(PUMP) or {})["state"] == "on"
    assert (await bench.state(FLAME) or {})["state"] == "on"


async def _to_the_standing_pump(bench: Bench) -> None:
    """The scenario's start on the bench, by hand: the burner burning, VT's threshold raised, the
    burner out after the hold, the pump run on and stood, the threshold put back."""
    await bench.call("boiler_sim", "set_lockout", seconds=1800.0, pump_stands=True)
    await bench.call("number", "set_value", entity_id=THRESHOLD, value=9)
    bench.tick(bench.hold + 15)
    assert not bench.flame
    bench.tick(400)
    assert not bench.pump
    await bench.call("number", "set_value", entity_id=THRESHOLD, value=1.0)


def _seconds_to_on(bench: Bench) -> float | None:
    """From the pump standing with the burner out, the seconds until the sensor shows the pause."""
    began = bench.now
    while bench.now - began < 200:
        bench.tick(1)
        if bench.shown == "on":
            return bench.now - began
    return None


async def test_the_bench_tells_the_pause_from_vt_not_calling_with_no_off_between() -> None:
    """R3 on the bench itself, so that V13 is not proven against a bench that always agrees: the
    sensor on as ``vt_not_calling`` stays on, its reason changing, once VT calls again."""
    bench = _fresh(tick_s=1, lag_s=1)
    assert bench.shown == "off"
    assert bench._pauses() == "waiting_for_pump"
    await bench.call("boiler_sim", "set_lockout", seconds=1800.0, pump_stands=True)
    await bench.call("number", "set_value", entity_id=THRESHOLD, value=9)
    bench.tick(bench.hold + 15)
    assert not bench.flame
    bench.tick(400)
    assert bench._pauses() == "counted"  # the pump seen running on after the burn
    assert (bench.shown, bench.reason) == ("on", "vt_not_calling")
    await bench.call("number", "set_value", entity_id=THRESHOLD, value=1.0)
    assert (bench.shown, bench.reason) == ("on", PAUSE)


async def test_the_bench_waits_60_s_with_the_sensor_off_before_it_tells_the_pause() -> None:
    """R2 on the bench: after a draw the pump runs on, the sensor off; once the pump stands and the
    burner is out, the pause is told 60 s later, not before."""
    bench = _fresh(tick_s=1, lag_s=1)
    await _to_the_standing_pump(bench)
    await bench.call("boiler_sim", "start_dhw", minutes=1.0)
    bench.tick(5)
    assert (bench.shown, bench.reason) == ("on", "hot_water")
    while bench.shown == "on" or not bench.pump:  # the draw over, the pump runs on after it
        bench.tick(1)
    assert bench.shown == "off"
    while bench.pump:  # until the pump stands
        bench.tick(1)
    assert bench.shown == "off"
    took = _seconds_to_on(bench)
    assert took is not None
    assert 60 <= took <= 62, took  # at 59 s still off


async def test_the_bench_never_tells_the_pause_where_the_pump_was_not_seen_running_on() -> None:
    """R5: a boiler with no overrun never earns the pump's signal: no pause, however long both stand
    — and the attribute says it waits for the pump."""
    bench = _fresh(tick_s=1, lag_s=1, overrun_s=0.0)
    await _to_the_standing_pump(bench)
    assert bench._pauses() == "waiting_for_pump"
    assert _seconds_to_on(bench) is None
    assert (bench.shown, bench.reason) == ("off", None)


async def test_the_bench_ends_the_pause_at_the_step_that_sees_the_burner_back() -> None:
    """R4: the sensor off at the step that sees the flame or the pump on."""
    bench = _fresh(tick_s=1, lag_s=1)
    await _to_the_standing_pump(bench)
    assert (bench.shown, bench.reason) == ("on", PAUSE)  # on since VT called again, one gap
    await bench.call("boiler_sim", "set_lockout", seconds=0)
    bench.tick(3)
    assert bench.pump
    assert bench.shown == "off"
