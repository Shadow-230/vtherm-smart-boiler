"""I26.3: the J4 runner's part of I26 (``docs/en/development/plans/plan-i26-off-hold.md``) — the
hold of VT's "off" in force read from Control state, the scenarios that wait on or judge it, and V7,
VT's call that ends before the burner lights.

The scenarios run here against ``Bench``, a gateway instance in miniature on its own clock, moved
only by the runner's waits — nothing connects anywhere. Its plugin follows I26.1 — VT's "off" held,
and VT's activation delay held through, only while heat flows — or, for the negative cases, holds
by time alone as before I26, shows a hold it does not keep, or ends a hold early. The plugin's own
I26 is tested in ``tests/core`` and through ``control.py``. V7, V6 and R19 need VT's central
boiler — its device threshold and activation delay —, which only the real VT under ``vendor/``
has: the bench stands in for it here. Last, the simulator itself: the call V7 brings about ends
before ignition, and a heating command held on after it lights the burner."""

# The fixture ``runner`` is imported by name: each test's parameter of that name is the fixture
# pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import math
import re
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

from .j4_inprocess import runner  # noqa: F401

CONFIG = Path(__file__).resolve().parents[2] / "devenv" / "config"
START = 1_768_197_600.0  # 2026-01-12 06:00 UTC
HELPER = "input_boolean.j4_vt_central_boiler"
THRESHOLD = "number.central_configuration_boiler_activation_threshold"
CH = "binary_sensor.otgw_sim_boiler_master_ch_enabled"
FLAME = "binary_sensor.boiler_sim_flame"
DHW = "binary_sensor.boiler_sim_dhw_active"
FLOW = "sensor.boiler_sim_flow"
SETPOINT = "sensor.boiler_sim_ch_setpoint"
ROOMS = 3  # the three rooms calling: VT's device count
# The runner's three rooms (``run.ZONES``): each one's setpoint; its room is 3 K below it.
ROOM_SETPOINTS = {"zone_living": 20.5, "zone_bedroom": 19.5, "zone_bath": 22.0}
ROOM_ENTITIES = [f"climate.{zone}" for zone in ROOM_SETPOINTS]
WATER = 40.0  # the setpoint the boiler works to
SIM_WATER = 50.0  # the simulator's setpoint under control: its water (35 °C) far enough below
MISSING: Any = object()


class Bench:
    """A gateway instance in miniature, a second at a time on its own clock (``now``):

    - VT's central boiler: its helper on while the three rooms reach its threshold, after its
      activation delay (``delay_s``), at once without one; off at once below it, or "Stopped".
      Below it during the delay, the delay is cancelled and begins anew once the rooms reach it
      again (VT 12.1.0); ``vt_cancels_delay`` False: it runs on, the helper on at its end where
      the rooms reach the threshold by then (up to VT 12.0.0). ``dips``: the rooms stop calling
      — the last valve closes — between these seconds after VT's first announcement, and call
      again (W47).
    - The plugin's control (``control``): heating on VT's helper; VT's "off" held ``hold`` s and
      VT's wait held through (at most its delay and 30 s) where the last step heated — only while
      heat flows (I26.1, ``needs_flame``), or by time alone as before I26; ``holds_wait`` False: a
      plugin that never holds through VT's wait; ``heats_on_wait``: a plugin that heats as soon
      as VT waits. W47: the plugin keeps **its own announced wait**, as the real one does
      (``_vt_delay_end``): set at each of VT's announcements to that moment and VT's delay,
      cleared once VT's helper is on or 60 s after its end, never at VT's cancel — so it holds its
      delay and 30 s from the newest announcement, whether VT's wait is still running or not.
      ``sees_cancel``: the plugin as the bench had it before W47, clearing its wait where VT
      cancels its own. Control state shows ``activation_at``, the announced end (ISO with its time
      zone; ``None`` while no wait runs). It steps every ``tick_s`` and at once on VT's helper.
      Control state shows
      ``shown`` (the hold's attribute; ``MISSING``: none), and the reason ``activation_delay``
      while VT waits and nothing heats; "Gives no heat", ``vt_not_calling`` while the rooms call
      under VT's threshold.
    - The burner: lit while heating is enabled and its restart lockout (``lockout_s``, from its
      last stop) is over, unless ``ignores_lockout``; out with heating off; out by itself, too
      hot, ``flame_out_after`` s after VT's first "off" (or "Stopped"), then not lit again; off
      through a hot-water run, which counts as a stop. ``flame_shown`` False: no flame entity.
    - W46: the rooms call while a room's setpoint is 1 K or more above its temperature (the
      runner's ``rooms``: its setpoint to 15 °C, or its temperature 3 K below it); VT's helper
      counts them. During the hold of VT's "off" Control state's reasons say ``hold_reason``:
      ``vt_off_held``, as the plugin does since W46, or ``demand`` — the plugin before it.
      **Calling for heat** (``demand_count``) counts the rooms calling and lists them, and the
      circuit; ``count_stuck``: it stays at the three rooms (a plugin that does not see them stop);
      ``demand_shown`` False: it is not there. ``idle_extra``: reasons left in Control state once
      the hold is over (a plugin that does not drop the hold's reason). Control state also shows
      ``unknown_zones`` (none) and the Heat call's reason as ``call_reason``."""

    def __init__(
        self,
        *,
        hold: float = 120.0,
        shown: Any = None,
        needs_flame: bool = True,
        holds_wait: bool = True,
        tick_s: int = 1,
        delay_s: float = 0.0,
        lockout_s: float = 180.0,
        ignores_lockout: bool = False,
        flame_out_after: float | None = None,
        flame_shown: bool = True,
        vt_follows_threshold: bool = True,
        stopped_held: bool = False,
        vt_cancels_delay: bool = True,
        heats_on_wait: bool = False,
        hold_reason: str = "vt_off_held",
        count_stuck: bool = False,
        demand_shown: bool = True,
        idle_extra: tuple[str, ...] = (),
        dips: tuple[tuple[float, float], ...] = (),
        sees_cancel: bool = False,
    ) -> None:
        self.now = START
        self.dips = dips
        self.sees_cancel = sees_cancel
        self.hold_reason = hold_reason
        self.count_stuck = count_stuck
        self.demand_shown = demand_shown
        self.idle_extra = idle_extra
        self.setpoints = dict(ROOM_SETPOINTS)
        self.temps = {zone: setpoint - 3.0 for zone, setpoint in ROOM_SETPOINTS.items()}
        self.hold = hold
        self.shown = hold if shown is None else shown
        self.needs_flame = needs_flame
        self.holds_wait = holds_wait
        self.tick_s = tick_s
        self.delay_s = delay_s
        self.lockout_s = lockout_s
        self.ignores_lockout = ignores_lockout
        self.flame_out_after = flame_out_after
        self.flame_shown = flame_shown
        self.vt_follows_threshold = vt_follows_threshold
        self.stopped_held = stopped_held
        self.vt_cancels_delay = vt_cancels_delay
        self.heats_on_wait = heats_on_wait
        self.threshold = 1.0
        self.stopped = False
        self.helper = "on"
        self.wait_until: float | None = None
        self.wait_since: float | None = None
        # W47: the plugin's own announced wait — VT's latest announcement and its end
        self.announced: tuple[float, float] | None = None
        self.announcements: list[float] = []  # every announcement of VT's, as it came
        self.news = False  # an announcement came: the plugin steps at once (``_request_step``)
        self.first_announced: float | None = None
        self.off_since: float | None = None
        self.first_off: float | None = None
        self.control = False
        self.heating = False
        self.reasons: list[str] = []
        self.flame = False
        self.too_hot = False
        self.last_stop = -math.inf
        self.dhw_until: float | None = None
        self.clipped = False  # the boiler's setpoint clipped behind the gateway (V9): too hot
        self.gw: list[tuple[float, str, object]] = []
        self.calls: list[tuple[float, str, str, dict[str, Any]]] = []
        self.kinds: list[tuple[float, str]] = []
        self.flames_lit: list[float] = []

    # --- the world, a second at a time -------------------------------------------------------

    def _dhw(self) -> bool:
        return self.dhw_until is not None and self.now < self.dhw_until

    def _dipping(self) -> bool:
        """The last valve closed: no room calls, between a dip's two moments (W47)."""
        if self.first_announced is None:
            return False
        since = self.now - self.first_announced
        return any(begin <= since < end for begin, end in self.dips)

    def calling_zones(self) -> list[str]:
        """The rooms calling now: their setpoint 1 K or more above their temperature."""
        if self._dipping():
            return []
        return [
            f"climate.{zone}"
            for zone, setpoint in self.setpoints.items()
            if setpoint - self.temps[zone] >= 1.0
        ]

    def _vt(self) -> bool:
        before = self.helper
        wants = not self.stopped and (
            len(self.calling_zones()) >= self.threshold or not self.vt_follows_threshold
        )
        if not wants:
            runs_on = not self.vt_cancels_delay and self.wait_until is not None
            if not runs_on or self.now >= self.wait_until:  # up to 12.0.0: no call at its end
                self.wait_until, self.wait_since = None, None
                if self.sees_cancel:  # the plugin of before W47: it saw VT's cancel
                    self.announced = None
            self.helper = "off"
        elif self.helper == "off":
            if self.delay_s <= 0:
                self.helper = "on"
            elif self.wait_until is None:
                self.wait_until, self.wait_since = self.now + self.delay_s, self.now
                # W47: VT announces its wait; the plugin takes the announcement as it stands
                self.announced = (self.now, self.now + self.delay_s)
                self.announcements.append(self.now)
                self.news = True  # the real plugin steps at once on an announcement
                if self.first_announced is None:
                    self.first_announced = self.now
            elif self.now >= self.wait_until:
                self.helper, self.wait_until, self.wait_since = "on", None, None
        if self.announced is not None and (
            self.helper == "on" or self.now > self.announced[1] + 60.0
        ):  # ``_vt_delay_end``: VT's helper on, or past the end and the slack of 60 s
            self.announced = None
        if before == "on" and self.helper == "off":
            self.off_since = self.now
            self.first_off = self.now if self.first_off is None else self.first_off
        return before != self.helper

    def _plugin(self) -> None:
        flows = self.flame and not self._dhw()
        heat, reasons = False, ["no_demand", *self.idle_extra]
        if not self.control:
            heat, reasons = False, []
        elif self.helper == "on" or (self.heats_on_wait and self.announced is not None):
            heat, reasons = True, ["demand"]
        elif self.heating and not (self.stopped and not self.stopped_held):
            may = flows or not self.needs_flame or not self.flame_shown
            waits = self.announced is not None and self.holds_wait
            if may and waits and self.now - self.announced[0] < self.delay_s + 30:
                heat, reasons = True, ["activation_delay_held"]
                if not any(kind == "delay_hold" for _t, kind in self.kinds):
                    self.kinds.append((self.now, "delay_hold"))
            elif may and self.off_since is not None and self.now - self.off_since < self.hold:
                heat, reasons = True, [self.hold_reason]  # W46: ``demand`` before it
        if self.control and not heat and self.announced is not None:
            reasons = [*reasons, "activation_delay"]
        if heat != self.heating:
            self.gw.append((self.now, "ch", heat))
            if not heat:
                self.kinds.append((self.now, "call_off"))
        self.heating, self.reasons = heat, reasons

    def _burner(self) -> None:
        if self._dhw():
            self.flame, self.last_stop = False, self.now
            return
        out_at = None if self.first_off is None else self.first_off + (self.flame_out_after or 0)
        too_hot = self.flame_out_after is not None and out_at is not None and self.now >= out_at
        if self.flame and (too_hot or self.clipped):  # out by itself, and not lit again
            self.flame, self.too_hot, self.last_stop = False, True, self.now
            return
        if self.flame and not self.heating:
            self.flame, self.last_stop = False, self.now
        elif (
            not self.flame
            and self.heating
            and not self.too_hot
            and (self.ignores_lockout or self.now - self.last_stop >= self.lockout_s)
        ):
            self.flame = True
            self.flames_lit.append(self.now)

    def settle(self, event: bool = True) -> None:
        changed = self._vt() or self.news
        self.news = False
        if event or changed or int(self.now - START) % self.tick_s == 0:
            self._plugin()
        self._burner()
        if event or changed:
            self._plugin()
            self._burner()

    def tick(self, seconds: float) -> None:
        end = self.now + seconds
        while self.now < end:
            self.now = min(end, self.now + 1.0)
            self.settle(event=False)

    # --- the runner's HA ------------------------------------------------------------------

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

    async def state(self, entity_id: str) -> dict[str, Any] | None:
        on = {True: "on", False: "off"}
        # The call's reason as the plugin gives it, on Control state and on the Heat call alike:
        # none while the boiler is called, ``no_demand`` with nothing calling.
        called = {"call_reason": None if self.heating else "no_demand"}
        attributes: dict[str, Any] = {
            "reasons": list(self.reasons),
            "unknown_zones": [],
            **called,
        }
        if self.shown is not MISSING:
            attributes |= {"vt_off_hold_s": self.shown, "vt_off_hold_source": "learned"}
        # W47: the plugin's announced end of VT's wait, ISO with its time zone; none while no wait
        attributes["activation_at"] = (
            None
            if self.announced is None
            else datetime.fromtimestamp(self.announced[1], tz=UTC).isoformat()
        )
        calling = self.calling_zones()
        count = len(calling) if not self.count_stuck else ROOMS
        states: dict[str, Any] = {
            "control_state": ("heating" if self.heating else "idle", attributes),
            "control": (on[self.control], {}),
            "boiler_called": (on[self.heating], called),
            HELPER: (self.helper, {}),
            THRESHOLD: (str(self.threshold), {}),
            "no_heat": (
                ("on", {"reason": "vt_not_calling"})
                if self.control and self.helper == "off" and len(calling) < self.threshold
                else ("off", {})
            ),
            CH: (on[self.heating], {}),
            DHW: (on[self._dhw()], {}),
            FLOW: (str(WATER + (5.5 if self.flame_out_after is not None else -3.0)), {}),
            SETPOINT: (str(WATER), {}),
        }
        if self.demand_shown:  # "Calling for heat": the rooms calling and the circuits asking
            shown_zones = calling if not self.count_stuck else list(ROOM_ENTITIES)
            states["demand_count"] = (
                str(count),
                {"calling_zones": shown_zones, "calling_circuits": ["circuit"] if count else []},
            )
        if self.flame_shown:
            states[FLAME] = (on[self.flame], {})
        if entity_id not in states:
            return None
        state, attrs = states[entity_id]
        return {"state": state, "attributes": attrs}

    async def call(self, domain: str, service: str, **data: Any) -> None:
        self.calls.append((self.now, domain, service, data))
        if (domain, service) == ("number", "set_value"):
            self.threshold = float(data["value"])
        elif (domain, data.get("option")) == ("select", "Stopped"):
            self.stopped = True
            self.first_off = self.now if self.first_off is None else self.first_off
        elif (domain, service) == ("climate", "set_temperature"):  # a room's setpoint
            self.setpoints[str(data["entity_id"]).removeprefix("climate.")] = float(
                data["temperature"]
            )
        elif (domain, service) == ("boiler_sim", "set_room_temperature"):  # the simulator's room
            self.temps[str(data["zone"])] = float(data["temperature"])
        elif (domain, service) == ("climate", "set_hvac_mode"):
            pass  # the rooms' mode: no change in what they ask for
        elif (domain, service) == ("boiler_sim", "set_lockout"):
            self.lockout_s = float(data["seconds"])
        elif (domain, service) == ("boiler_sim", "start_dhw"):
            self.dhw_until = self.now + float(data["minutes"]) * 60.0
        elif (domain, service) == ("boiler_sim", "clip_setpoint"):
            assert data.get("at") == "boiler"  # behind the gateway: it shows control's setpoint
            self.clipped = data.get("value") is not None
            if not self.clipped:
                self.too_hot = False
        self.settle()

    async def ws_cmd(self, payload: dict[str, Any]) -> Any:
        if payload["type"] == "config/entity_registry/list":
            return [
                {
                    "platform": "versatile_thermostat",
                    "unique_id": "boiler_activation_threshold",
                    "entity_id": THRESHOLD,
                }
            ]
        assert payload["type"] == "vtherm_smart_boiler/journal"
        return {"entries": [{"kind": k} for t, k in self.kinds if t >= payload["since"]]}

    async def rest(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        assert (method, path) == ("GET", "/api/config/config_entries/entry")
        titles = ("Central configuration", "zone_living", "zone_bedroom", "zone_bath")
        return 200, [
            {"domain": "versatile_thermostat", "title": title, "entry_id": title}
            for title in titles
        ]

    async def issues(self) -> list[dict[str, Any]]:
        return []

    def services(self, service: str) -> list[dict[str, Any]]:
        return [data for _t, domain, name, data in self.calls if name == service]


@pytest.fixture
def j4(runner: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """The runner's modules (``run``, ``vt_boiler``) with ``Bench``'s clock as theirs; VT's own
    form stands in for by setting the bench's activation delay."""
    vt_boiler = runner("vt_boiler")
    run = runner("run")
    benches: list[Bench] = []
    clock = SimpleNamespace(time=lambda: benches[-1].now if benches else START)
    monkeypatch.setattr(run, "time", clock)
    monkeypatch.setattr(vt_boiler, "time", clock)

    async def set_vt_fields(_rest: Any, _entry: str, step: str, fields: dict[str, Any]) -> bool:
        assert step == "central_boiler"
        benches[-1].delay_s = float(fields[vt_boiler.DELAY])
        return True

    monkeypatch.setattr(vt_boiler, "set_vt_fields", set_vt_fields)
    return SimpleNamespace(run=run, vt=vt_boiler, benches=benches, load=runner)


def runner_on(j4: Any, bench: Bench) -> Any:
    """``Run`` on the bench, control switched by its own flag (the options' tick, I11)."""
    j4.benches.append(bench)

    class Switched(j4.run.Run):
        async def switch(self, on: bool, refusal_ok: bool = False) -> dict[str, Any]:
            bench.control = on
            bench.settle()
            return {}

    return Switched(bench, {})


def failed(r: Any) -> list[str]:
    return [n for n in r.notes if n.startswith("FAIL")]


# --- the hold in force (I26.2) -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("shown", "hold", "said"),
    [
        (150, 150.0, "from learned"),
        (0, 0.0, "from learned"),  # none: VT's "off" applied at once
        (MISSING, 120.0, "shown None: the default"),
        (float("nan"), 120.0, "the default"),
        (-30.0, 120.0, "the default"),
        ("150", 120.0, "the default"),
        (True, 120.0, "the default"),
    ],
    ids=["learned", "zero", "missing", "nan", "negative", "string", "bool"],
)
async def test_the_runner_reads_the_hold_from_control_state(
    j4: Any, shown: Any, hold: float, said: str
) -> None:
    r = runner_on(j4, Bench(shown=shown))
    assert await r.vt_off_hold() == hold
    assert f"the hold of VT's 'off' in force: {hold:g} s" in r.notes[-1], r.notes
    assert said in r.notes[-1]


def test_the_hold_s_bounds_tell_an_off_at_once_from_the_shortest_learned_hold(j4: Any) -> None:
    """I26.2: 30 s is the shortest hold above none — E5 and V7 judge sooner than it; a 0-s hold
    tells nothing from an "off" at once, so each judges by its own bound and says so."""
    run, vt = j4.run, j4.vt
    assert run.e5_bound(30.0) < 30.0
    assert run.e5_told(30.0)
    assert vt.short_bound(30.0) < 30.0
    assert vt.short_told(30.0)
    assert run.e5_bound(120.0) == run.E5_STOP_S < run.VT_OFF_HOLD_S
    assert vt.short_bound(120.0) == vt.SHORT_OFF_S
    assert not run.e5_told(0.0)
    assert run.e5_bound(0.0) == run.E5_STOP_S
    assert not vt.short_told(0.0)
    assert vt.short_bound(0.0) == vt.SHORT_OFF_S
    assert vt.GAP_S + vt.GAP_MARGIN_S <= 30.0  # the shortest hold still meets VT's wait


# --- L1: never a burner start while VT's "off" is held (I26.1) --------------------------------


def _look(flame: str, helper: str = "off", dhw: str = "off", helper_at: str = "t0") -> dict:
    return {
        FLAME: {"state": flame, "last_changed": "f"},
        HELPER: {"state": helper, "last_changed": helper_at},
        DHW: {"state": dhw, "last_changed": "d0"},
    }


@pytest.mark.parametrize(
    ("before", "now", "heating_on", "lit"),
    [
        (_look("off"), _look("on"), True, True),  # the hold lit the burner
        (_look("off"), _look("on"), False, False),  # heating off: not the hold
        (_look("off"), _look("on", helper_at="t1"), True, False),  # VT called in between
        (_look("off", helper="on"), _look("on"), True, False),  # VT's call at the first look
        (_look("off"), _look("on", dhw="on"), True, False),  # hot water
        (_look("on"), _look("on"), True, False),  # a burn going on
        ({}, _look("on"), True, False),  # nothing shown before
        (_look("off"), {FLAME: {"state": "on"}}, True, False),  # the helper not shown
    ],
    ids=[
        "lit",
        "heating-off",
        "vt-called",
        "vt-on",
        "hot-water",
        "burning",
        "unknown",
        "no-helper",
    ],
)
def test_l1_tells_a_start_lit_by_the_hold(
    j4: Any, before: dict, now: dict, heating_on: bool, lit: bool
) -> None:
    assert j4.run.lit_in_hold(before, now, heating_on) is lit


# --- V6 and R19: VT's "off", then its wait, held while heat flows (I23, I26.1) ----------------


async def _v6(j4: Any, bench: Bench) -> Any:
    r = runner_on(j4, bench)
    await j4.vt.V6(r)
    return r


async def test_v6_passes_with_the_burner_burning_through_both_holds(j4: Any) -> None:
    bench = Bench()
    r = await _v6(j4, bench)
    assert r.ok, r.notes
    assert not bench.too_hot
    assert bench.delay_s == 0.0
    assert any(n.startswith("ok   the reason activation_delay_held") for n in r.notes)


async def test_v6_passes_where_the_burner_goes_out_by_itself_and_heating_follows(j4: Any) -> None:
    """I26.1: the flame out, too hot, during the hold through VT's wait — heating off at the
    plugin's next step, on again at VT's "on"."""
    bench = Bench(flame_out_after=60.0, tick_s=10)
    r = await _v6(j4, bench)
    assert r.ok, r.notes
    assert bench.too_hot
    assert any("heat stopped flowing" in n for n in r.notes)
    assert any(n.startswith("ok   heating off from 30 s after heat stopped") for n in r.notes)


async def test_v6_fails_where_heating_is_held_on_after_the_flame_went_out(j4: Any) -> None:
    """The rule before I26: the holds by time alone — heating on after the flame went out."""
    bench = Bench(flame_out_after=60.0, needs_flame=False)
    r = await _v6(j4, bench)
    fails = failed(r)
    assert any("not held on without heat" in f for f in fails), r.notes
    assert any("the hold ended once heat stopped" in f for f in fails), r.notes


async def test_v6_fails_where_the_hold_through_vt_s_wait_ends_with_the_burner_burning(
    j4: Any,
) -> None:
    """A plugin that never holds through VT's wait: heating ends at its hold of "off" while the
    burner was not too hot to stop by itself — the flame went out because heating ended."""
    bench = Bench(holds_wait=False)
    r = await _v6(j4, bench)
    assert any(f.startswith("FAIL the burner went out by itself") for f in failed(r)), r.notes


async def test_v6_fails_where_vt_s_off_is_not_held_at_all(j4: Any) -> None:
    """A plugin that shows a 120-s hold and keeps none: the burner never burns on after VT's
    "off" — the run shows no hold."""
    bench = Bench(hold=0.0, shown=120.0)
    r = await _v6(j4, bench)
    assert failed(r)[0].startswith("FAIL VT's 'off' held while the burner burned"), r.notes


async def test_v6_with_a_0_s_hold_wants_vt_s_off_applied_at_once(j4: Any) -> None:
    """I26.2's ``none``: VT's "off" applies at once, and nothing is held through its wait."""
    bench = Bench(hold=0.0)
    r = await _v6(j4, bench)
    assert r.ok, r.notes
    assert any("the hold in force is 0 s" in n for n in r.notes)


async def test_v6_fails_where_a_0_s_hold_is_shown_and_heating_held(j4: Any) -> None:
    bench = Bench(hold=120.0, shown=0)
    r = await _v6(j4, bench)
    assert any("heating off from 30 s after VT's 'off'" in f for f in failed(r)), r.notes


async def test_v6_judges_by_time_where_the_flame_is_not_shown(j4: Any) -> None:
    bench = Bench(flame_shown=False)
    r = await _v6(j4, bench)
    assert r.ok, r.notes


async def test_v6_fails_where_the_burner_never_burns_before_vt_s_off(j4: Any) -> None:
    """I26.1: a hold only lets a running burn go on — no burn, no V6: one failure, VT's
    threshold and delay put back."""
    bench = Bench(lockout_s=3600.0)
    bench.last_stop = START
    r = await _v6(j4, bench)
    assert len(failed(r)) == 1, r.notes
    assert "the burner burning on VT's call" in failed(r)[0], r.notes
    assert bench.threshold == 1.0
    assert bench.delay_s == 0.0


# --- V7: VT's call that ends before the burner lights (I26.1, I26.3) ---------------------------


async def _v7(j4: Any, bench: Bench) -> Any:
    r = runner_on(j4, bench)
    await j4.vt.V7(r)
    return r


def _put_back(bench: Bench) -> None:
    """V7's end: the boiler's own lockout, control off, VT's threshold as it was."""
    assert bench.services("set_lockout")[-1] == {"seconds": 180.0}
    assert not bench.control
    assert bench.threshold == 1.0


async def test_v7_passes_where_vt_s_off_applies_at_once_with_the_flame_off(j4: Any) -> None:
    bench = Bench()
    r = await _v7(j4, bench)
    assert r.ok, r.notes
    assert bench.flames_lit == []
    assert bench.services("start_dhw") == [{"minutes": 0.5}]
    assert {"seconds": 0} in bench.services("set_lockout")  # lifted after VT's "off"
    _put_back(bench)


async def test_v7_fails_where_the_hold_keeps_heating_on_and_lights_the_burner(j4: Any) -> None:
    """The rule before I26 (plan-i26-off-hold.md): VT's "off" held 2 minutes whatever
    the flame — the gateway's CH enable on, control heating, and the burner lit once free."""
    bench = Bench(needs_flame=False)
    r = await _v7(j4, bench)
    fails = failed(r)
    assert fails[0].startswith("FAIL the gateway's CH enable off at once after VT's 'off'"), fails
    assert fails[1].startswith("FAIL control idle with its CH command off"), fails
    assert any(f.startswith("FAIL no ignition after VT's 'off'") for f in fails), fails
    assert bench.flames_lit
    _put_back(bench)


async def test_v7_fails_where_the_burner_lit_during_the_call(j4: Any) -> None:
    """A lockout that does not hold the burner: the call did not end before ignition, and the run
    proves nothing — said so."""
    bench = Bench(ignores_lockout=True)
    r = await _v7(j4, bench)
    assert any(f.startswith("FAIL the call ended before the burner lit") for f in failed(r))
    _put_back(bench)


async def test_v7_stops_where_vt_does_not_go_quiet(j4: Any) -> None:
    """VT's helper not off under the raised threshold: one failure, no hot-water run, put back."""
    bench = Bench(vt_follows_threshold=False)
    r = await _v7(j4, bench)
    assert len(failed(r)) == 1, r.notes
    assert "VT not calling" in failed(r)[0], r.notes
    assert bench.services("start_dhw") == []
    _put_back(bench)


async def test_v7_passes_with_a_0_s_hold_and_says_it_tells_nothing_by_time(j4: Any) -> None:
    bench = Bench(hold=0.0)
    r = await _v7(j4, bench)
    assert r.ok, r.notes
    assert any("too short to tell" in n for n in r.notes)


async def test_v7_with_a_30_s_hold_still_tells_an_off_at_once(j4: Any) -> None:
    """The shortest learned hold, kept whatever the flame: off after 30 s, later than V7's bound."""
    bench = Bench(hold=30.0, needs_flame=False)
    r = await _v7(j4, bench)
    assert failed(r)[0].startswith("FAIL the gateway's CH enable off at once"), r.notes


def test_v7_is_registered_for_the_gateway(j4: Any) -> None:
    assert j4.run.SCENARIOS["V7"] is j4.vt.V7
    assert j4.run.scenario_roles("V7") == {"gateway"}


# --- V8: hot water during the hold of VT's "off" ends it (I26.1; J4 on qas bdc1a78) ------------


async def _v8(j4: Any, bench: Bench) -> Any:
    r = runner_on(j4, bench)
    await j4.vt.V8(r)
    return r


async def test_v8_passes_where_hot_water_ends_the_hold_at_once(j4: Any) -> None:
    bench = Bench()
    r = await _v8(j4, bench)
    assert r.ok, r.notes
    assert bench.services("start_dhw") == [{"minutes": j4.vt.DHW_HOLD_RUN_MIN}]
    off = [t for t, kind, value in bench.gw if kind == "ch" and value is False]
    dhw_at = next(t for t, _d, name, _data in bench.calls if name == "start_dhw")
    assert off
    assert off[0] - dhw_at <= j4.vt.HOLD_END_S
    assert not bench.control
    assert bench.threshold == 1.0


async def test_v8_fails_where_the_hold_goes_on_through_hot_water(j4: Any) -> None:
    """The rule before I26: VT's "off" held for its time whatever the burner heats — heating on
    through the hot-water run until the hold is over."""
    bench = Bench(needs_flame=False)
    r = await _v8(j4, bench)
    fails = failed(r)
    assert fails
    assert fails[0].startswith("FAIL heating off within 30 s of hot water starting"), fails
    assert not bench.control
    assert bench.threshold == 1.0


async def test_v8_fails_where_vt_s_off_is_not_held_before_hot_water(j4: Any) -> None:
    """A 0-s hold shown as 120 s: heating off at VT's "off" — nothing to end, said so, no run."""
    bench = Bench(hold=0.0, shown=120.0)
    r = await _v8(j4, bench)
    assert failed(r)[0].startswith("FAIL VT's 'off' held while the burner burns"), r.notes
    assert bench.services("start_dhw") == []


@pytest.mark.parametrize("hold", [30.0, 0.0])
async def test_v8_is_not_run_where_the_hold_is_too_short_to_tell(j4: Any, hold: float) -> None:
    bench = Bench(hold=hold)
    r = runner_on(j4, bench)
    with pytest.raises(j4.run.NotRun, match="too short to tell"):
        await j4.vt.V8(r)
    assert bench.services("start_dhw") == []
    assert not bench.control
    assert bench.threshold == 1.0


def test_v8_is_registered_for_the_gateway(j4: Any) -> None:
    assert j4.run.SCENARIOS["V8"] is j4.vt.V8
    assert j4.run.scenario_roles("V8") == {"gateway"}


# --- V9: the burner going out by itself during the hold ends it (I26.1; the list of 2026-12-12) --


async def _v9(j4: Any, bench: Bench) -> Any:
    r = runner_on(j4, bench)
    await j4.vt.V9(r)
    return r


async def test_v9_passes_where_the_flame_going_out_ends_the_hold_at_once(j4: Any) -> None:
    bench = Bench()
    r = await _v9(j4, bench)
    assert r.ok, r.notes
    vt = j4.vt
    clips = bench.services("clip_setpoint")
    assert clips == [{"at": "boiler", "value": vt.CLIP_C}, {"at": "boiler"}]
    clipped_at = next(t for t, _d, name, _data in bench.calls if name == "clip_setpoint")
    off = [t for t, kind, value in bench.gw if kind == "ch" and value is False]
    assert off
    assert off[0] - clipped_at <= vt.FLAME_OUT_S + vt.HOLD_END_S
    assert bench.services("start_dhw") == []  # the burner's own stop, not hot water
    assert not bench.control
    assert bench.threshold == 1.0
    assert not bench.clipped


async def test_v9_fails_where_the_hold_goes_on_after_the_flame_went_out(j4: Any) -> None:
    """The rule before I26: VT's "off" held for its time whatever the burner does — heating on
    with no flame until the hold is over."""
    bench = Bench(needs_flame=False)
    r = await _v9(j4, bench)
    fails = failed(r)
    assert fails
    assert fails[0].startswith("FAIL heating off within 30 s of the flame going out"), fails
    assert not bench.control
    assert not bench.clipped


async def test_v9_fails_where_vt_s_off_is_not_held_before_the_flame_goes_out(j4: Any) -> None:
    """A 0-s hold shown as 120 s: heating off at VT's "off" — nothing to end, said so, no clip."""
    bench = Bench(hold=0.0, shown=120.0)
    r = await _v9(j4, bench)
    assert failed(r)[0].startswith("FAIL VT's 'off' held while the burner burns"), r.notes
    assert [c for c in bench.services("clip_setpoint") if c.get("value") is not None] == []


@pytest.mark.parametrize("hold", [30.0, 0.0])
async def test_v9_is_not_run_where_the_hold_is_too_short_to_tell(j4: Any, hold: float) -> None:
    bench = Bench(hold=hold)
    r = runner_on(j4, bench)
    with pytest.raises(j4.run.NotRun, match="too short to tell"):
        await j4.vt.V9(r)
    assert not bench.control
    assert bench.threshold == 1.0


def test_v9_is_registered_for_the_gateway(j4: Any) -> None:
    assert j4.run.SCENARIOS["V9"] is j4.vt.V9
    assert j4.run.scenario_roles("V9") == {"gateway"}


# --- V8 and V9: the reason of the hold of VT's "off" (W46.5) -----------------------------------


@pytest.mark.parametrize("scenario", ["V8", "V9"])
async def test_v8_and_v9_check_that_the_hold_says_vt_off_held_and_not_demand(
    j4: Any, scenario: str
) -> None:
    """At their look ``held`` the reasons hold ``vt_off_held`` and not ``demand``: the bench of
    the plugin since W46 passes — the whole run, as before."""
    bench = Bench()
    r = runner_on(j4, bench)
    await getattr(j4.vt, scenario)(r)
    assert r.ok, r.notes


@pytest.mark.parametrize("scenario", ["V8", "V9"])
async def test_v8_and_v9_fail_where_the_hold_still_says_demand(j4: Any, scenario: str) -> None:
    """The plugin before W46 (the fault J4 saw): the hold's reason is ``demand`` — one failed
    check, naming the reason; the rest of the run is as before and puts everything back."""
    bench = Bench(hold_reason="demand")
    r = runner_on(j4, bench)
    await getattr(j4.vt, scenario)(r)
    fails = failed(r)
    assert len(fails) == 1, r.notes
    assert "vt_off_held" in fails[0] or "demand" in fails[0], fails
    assert not bench.control
    assert bench.threshold == 1.0


@pytest.mark.parametrize("scenario", ["V8", "V9"])
async def test_v8_and_v9_keep_their_own_first_failure_before_the_reason(
    j4: Any, scenario: str
) -> None:
    """A hold that is not held at all (0 s of it, 120 s shown) stays the first failure; the reason
    check does not take its place."""
    bench = Bench(hold=0.0, shown=120.0, hold_reason="demand")
    r = runner_on(j4, bench)
    await getattr(j4.vt, scenario)(r)
    assert failed(r)[0].startswith("FAIL VT's 'off' held while the burner burns"), r.notes


# --- V11: Boiler now's three states (I26, W45, W46) --------------------------------------------


async def _v11(j4: Any, bench: Bench) -> Any:
    r = runner_on(j4, bench)
    await j4.vt.V11(r)
    return r


async def _outcome(j4: Any, bench: Bench) -> str:
    """``pass``, ``fail`` (a failed check) or ``notrun`` (a result of its own: never a pass)."""
    r = runner_on(j4, bench)
    try:
        await j4.vt.V11(r)
    except j4.run.NotRun:
        return "notrun"
    return "pass" if r.ok else "fail"


def _put_back_v11(bench: Bench) -> None:
    """V11's end: control off, the rooms as before (their setpoints back), VT's threshold."""
    assert not bench.control
    assert bench.setpoints == ROOM_SETPOINTS
    assert bench.threshold == 1.0


async def test_v11_passes_on_the_bench_of_the_plugin_since_w46(j4: Any) -> None:
    bench = Bench()
    r = await _v11(j4, bench)
    assert r.ok, r.notes
    assert not failed(r)
    _put_back_v11(bench)
    # the rooms really stopped calling and VT's helper really went off during the run
    assert any(kind == "ch" and value is False for _t, kind, value in bench.gw)
    assert bench.first_off is not None


async def test_v11_passes_with_a_learned_30_s_hold(j4: Any) -> None:
    """The shortest learned hold still tells the hold's reason from the others."""
    bench = Bench(hold=30.0)
    assert await _outcome(j4, bench) == "pass"
    _put_back_v11(bench)


async def test_v11_passes_where_the_flame_is_not_shown(j4: Any) -> None:
    bench = Bench(flame_shown=False)
    assert await _outcome(j4, bench) == "pass"
    _put_back_v11(bench)


async def test_v11_fails_on_the_bench_of_the_plugin_before_w46(j4: Any) -> None:
    """The hold says ``demand``: the three states' words would say VT calls while it does not."""
    bench = Bench(hold_reason="demand")
    r = await _v11(j4, bench)
    # The hold's looks: the reasons say ``demand`` where ``vt_off_held`` is wanted; the calling
    # look and the idle ones are right.
    assert failed(r), r.notes
    assert any(
        "VT's 'off' held, the reasons ['demand'] — vt_off_held wanted, demand not" in f
        for f in failed(r)
    ), r.notes
    assert not any("VT calling" in f or "nothing calling" in f for f in failed(r)), r.notes
    _put_back_v11(bench)


async def test_v11_fails_where_calling_for_heat_stays_above_zero(j4: Any) -> None:
    """A count that does not see the rooms stop: in the hold it shows what is not true."""
    bench = Bench(count_stuck=True)
    r = await _v11(j4, bench)
    assert failed(r), r.notes
    assert any("Calling for heat 3, not 0" in f for f in failed(r)), r.notes
    _put_back_v11(bench)


async def test_v11_fails_where_calling_for_heat_is_not_there(j4: Any) -> None:
    bench = Bench(demand_shown=False)
    r = await _v11(j4, bench)
    assert failed(r), r.notes
    assert any("VT calling: Calling for heat None, not a number" in f for f in failed(r)), r.notes
    _put_back_v11(bench)


async def test_v11_fails_where_the_hold_s_reason_stays_once_it_is_over(j4: Any) -> None:
    """The last look is idle: the hold's reason left in the reasons is wrong there."""
    bench = Bench(idle_extra=("vt_off_held",))
    r = await _v11(j4, bench)
    assert failed(r), r.notes
    assert any(": idle, the reasons" in f and "'vt_off_held'" in f for f in failed(r)), r.notes
    assert any("nothing calling: the reasons" in f and "with vt_off_held" in f for f in failed(r))
    _put_back_v11(bench)


async def test_v11_fails_where_demand_stays_once_the_hold_is_over(j4: Any) -> None:
    bench = Bench(idle_extra=("demand",))
    r = await _v11(j4, bench)
    assert failed(r), r.notes
    assert any(": idle, the reasons" in f and "'demand'" in f for f in failed(r)), r.notes
    assert any("nothing calling: the reasons" in f and "with demand" in f for f in failed(r))
    _put_back_v11(bench)


@pytest.mark.parametrize("hold", [0.0, 19.0])
async def test_v11_is_not_run_where_the_hold_in_force_is_under_20_s(j4: Any, hold: float) -> None:
    """A hold the looks cannot see is no result: ``NotRun``, said why — and the rooms put back
    while control stays as the runner left it (off)."""
    bench = Bench(hold=hold)
    r = runner_on(j4, bench)
    with pytest.raises(j4.run.NotRun):
        await j4.vt.V11(r)
    assert bench.setpoints == ROOM_SETPOINTS
    assert not bench.control


async def test_v11_is_never_a_pass_where_the_burner_never_burns(j4: Any) -> None:
    """No burn on VT's call, no hold to look at: a failed check or a ``NotRun``, never a pass."""
    bench = Bench(lockout_s=3600.0)
    bench.last_stop = START
    r = runner_on(j4, bench)
    await j4.vt.V11(r)
    assert not r.ok
    assert any("the burner burning on VT's call" in f for f in failed(r)), r.notes
    _put_back_v11(bench)


async def test_v11_is_never_a_pass_where_vt_s_helper_never_goes_off(j4: Any) -> None:
    """VT keeps calling whatever the rooms do: no hold ever happens — no pass."""
    bench = Bench(vt_follows_threshold=False)
    assert await _outcome(j4, bench) != "pass"
    assert not bench.control
    assert bench.setpoints == ROOM_SETPOINTS


async def test_v11_is_never_a_pass_where_the_flame_goes_out_at_once(j4: Any) -> None:
    """Heat stops flowing before any look of the hold: the hold ends (I26.1) — nothing judged."""
    bench = Bench(flame_out_after=1.0, tick_s=10)
    assert await _outcome(j4, bench) != "pass"
    assert not bench.control
    assert bench.setpoints == ROOM_SETPOINTS


async def test_now_shown_reads_the_calling_state_from_the_bench(j4: Any, runner: Any) -> None:
    """The readings the three states are judged by, as the runner reads them — the calling state
    right: nothing wrong by ``now_problems``'s ``calls``."""
    problems = runner("page_checks").now_problems
    bench = Bench()
    r = runner_on(j4, bench)
    await r.switch(True)
    await bench.wait(60)
    shown = await j4.vt.now_shown(r)
    assert problems("calls", shown) == [], shown
    assert problems("held", shown) != []
    assert problems("none", shown) != []


async def test_now_shown_finds_calling_for_heat_missing(j4: Any, runner: Any) -> None:
    problems = runner("page_checks").now_problems
    bench = Bench(demand_shown=False)
    r = runner_on(j4, bench)
    await r.switch(True)
    await bench.wait(60)
    shown = await j4.vt.now_shown(r)
    assert problems("calls", shown) != [], shown


async def test_now_shown_follows_the_hold_and_its_end(j4: Any, runner: Any) -> None:
    """The rooms satisfied: the hold's reading right for ``held``, then ``none`` once it is over."""
    problems = runner("page_checks").now_problems
    bench = Bench()
    r = runner_on(j4, bench)
    await r.switch(True)
    await bench.wait(60)  # heating, the burner lit
    await j4.vt.rooms(r, calling=False)
    await bench.wait(40)
    held = await j4.vt.now_shown(r)
    assert problems("held", held) == [], held
    await bench.wait(200)
    none = await j4.vt.now_shown(r)
    assert problems("none", none) == [], none


def test_v11_is_registered_for_the_gateway(j4: Any) -> None:
    assert j4.run.SCENARIOS["V11"] is j4.vt.V11
    assert j4.run.scenario_roles("V11") == {"gateway"}


# --- the bench keeps what V6, R19 and V7 need (W46) --------------------------------------------


async def test_v6_still_passes_with_the_reason_vt_off_held_in_the_hold(j4: Any) -> None:
    bench = Bench()
    r = await _v6(j4, bench)
    assert r.ok, r.notes


async def test_v7_still_passes_with_the_reason_vt_off_held_in_the_hold(j4: Any) -> None:
    bench = Bench()
    r = await _v7(j4, bench)
    assert r.ok, r.notes


# --- V10: VT's activation delay cancelled and begun anew (VT 12.1.0; the owner, 2026-12-15) ----


async def _v10(j4: Any, bench: Bench) -> Any:
    r = runner_on(j4, bench)
    await j4.vt.V10(r)
    return r


async def test_v10_passes_where_vt_cancels_its_delay_and_the_plugin_waits_the_fresh_one(
    j4: Any,
) -> None:
    bench = Bench()
    r = await _v10(j4, bench)
    assert r.ok, r.notes
    vt = j4.vt
    thresholds = [(t, data["value"]) for t, _d, name, data in bench.calls if name == "set_value"]
    assert [value for _t, value in thresholds[:4]] == [
        vt.ABOVE_ANY_COUNT,
        1.0,
        vt.ABOVE_ANY_COUNT,
        1.0,
    ]
    came_back = thresholds[3][0]
    lit = [t for t, kind, value in bench.gw if kind == "ch" and value is True]
    assert lit[-1] - came_back >= vt.DELAY_S  # heating only once the fresh delay is over
    assert not bench.control
    assert bench.threshold == 1.0
    assert bench.delay_s == 0.0


async def test_v10_fails_where_vts_first_delay_runs_on(j4: Any) -> None:
    """Up to VT 12.0.0: the first delay runs on through the call's end, VT's helper on at its
    end."""
    bench = Bench(vt_cancels_delay=False)
    r = await _v10(j4, bench)
    fails = failed(r)
    assert fails
    assert fails[0].startswith("FAIL past the first delay's end"), fails
    assert "VT's helper on 1" in fails[0], fails  # 120 s into the first delay
    assert not bench.control
    assert bench.threshold == 1.0


async def test_v10_fails_where_the_plugin_heats_on_vts_wait(j4: Any) -> None:
    """A plugin that heats as soon as VT waits, not heating before (I23: the valves first)."""
    bench = Bench(heats_on_wait=True)
    r = await _v10(j4, bench)
    fails = failed(r)
    assert any("the plugin heating" in fail for fail in fails), fails
    assert not bench.control


def test_v10_is_registered_for_the_gateway(j4: Any) -> None:
    assert j4.run.SCENARIOS["V10"] is j4.vt.V10
    assert j4.run.scenario_roles("V10") == {"gateway"}


# --- W47: the bench's plugin keeps its own announced wait, as the real one does ----------------


async def _wait_begun(bench: Bench) -> float:
    """Control on, VT's delay 120 s, VT's threshold raised and put back: VT's wait begun. Returns
    its announcement's moment."""
    bench.delay_s = 120.0
    bench.control = True
    bench.settle()
    await bench.call("number", "set_value", entity_id=THRESHOLD, value=9)
    assert bench.helper == "off"
    await bench.call("number", "set_value", entity_id=THRESHOLD, value=1.0)
    assert bench.announcements, "VT announced no wait"
    return bench.announcements[-1]


async def _activation_at(bench: Bench) -> Any:
    shown = await bench.state("control_state")
    assert shown is not None
    return shown["attributes"]["activation_at"]


async def test_the_bench_shows_the_announced_end_with_its_time_zone_until_vts_on() -> None:
    bench = Bench()
    assert await _activation_at(bench) is None  # no wait yet
    began = await _wait_begun(bench)
    shown = await _activation_at(bench)
    assert isinstance(shown, str)
    end = datetime.fromisoformat(shown)
    assert end.tzinfo is not None
    assert end.timestamp() == began + 120.0
    bench.tick(119)
    assert await _activation_at(bench) == shown
    bench.tick(1)  # VT's helper on at its end
    assert bench.helper == "on"
    assert await _activation_at(bench) is None


async def test_the_bench_plugin_keeps_its_wait_where_vt_cancels_its_own_and_takes_a_fresh_one() -> (
    None
):
    """VT 12.1: the last valve closes at 111 s, opens again at 140 s. VT cancels without a word
    and announces anew; the plugin holds its announced end meanwhile and takes the fresh one."""
    bench = Bench(dips=((111.0, 140.0),))
    began = await _wait_begun(bench)
    first = await _activation_at(bench)
    bench.tick(112)  # VT cancelled at 111 s
    assert bench.wait_until is None
    assert bench.announced == (began, began + 120.0)
    assert await _activation_at(bench) == first
    bench.tick(29)  # 141 s: VT's fresh delay, announced at 140 s
    assert bench.announcements == [began, began + 140.0]
    assert bench.announced == (began + 140.0, began + 260.0)
    assert datetime.fromisoformat(await _activation_at(bench)).timestamp() == began + 260.0
    bench.tick(120)  # 261 s: VT's helper on
    assert bench.helper == "on"
    assert await _activation_at(bench) is None


async def test_the_bench_plugin_clears_its_wait_60_s_after_its_end_where_no_fresh_one_comes() -> (
    None
):
    bench = Bench(dips=((111.0, 10_000.0),))
    began = await _wait_begun(bench)
    bench.tick(179)  # 59 s after the end
    assert bench.announced == (began, began + 120.0)
    assert await _activation_at(bench) is not None
    bench.tick(2)  # 61 s after it
    assert bench.announced is None
    assert await _activation_at(bench) is None
    assert bench.helper == "off"


async def test_the_bench_plugin_of_before_w47_clears_its_wait_where_vt_cancels() -> None:
    bench = Bench(dips=((111.0, 140.0),), sees_cancel=True)
    await _wait_begun(bench)
    bench.tick(110)
    assert bench.announced is not None
    bench.tick(2)  # VT cancelled at 111 s
    assert bench.announced is None
    assert await _activation_at(bench) is None


async def test_the_bench_plugin_holds_its_delay_and_30_s_from_the_newest_announcement() -> None:
    """Heating held on through the wait while the burner burns: 150 s from the newest
    announcement. VT announces at 0 s, cancels at 111 s and announces anew at 140 s, then cancels
    again at 150 s for good: the plugin holds to the fresh announcement and 150 s, not the first."""
    bench = Bench(dips=((111.0, 140.0), (150.0, 10_000.0)))
    bench.control = True
    bench.settle()
    bench.tick(60)  # the flame lit
    assert bench.flame
    began = await _wait_begun(bench)
    bench.tick(140)
    fresh = bench.announcements[1]
    assert fresh == began + 140.0
    bench.tick(149)  # 149 s after the fresh announcement, 289 s after the first
    assert bench.now == fresh + 149.0
    assert bench.heating
    assert "activation_delay_held" in bench.reasons
    bench.tick(1)  # 150 s after the fresh announcement, no newer one: the hold is over
    assert not bench.heating
    assert bench.gw[-1][0] == fresh + 150.0
    assert "activation_delay" in bench.reasons  # the wait is still announced, nothing held


@pytest.mark.parametrize("tick_s", [1, 10])
async def test_the_bench_plugin_steps_at_once_on_an_announcement(tick_s: int) -> None:
    """``_request_step``: an announcement is seen at once, not at the clock's next step."""
    bench = Bench(tick_s=tick_s, dips=((111.0, 143.0),))
    bench.control = True
    bench.settle()
    bench.tick(60)
    began = await _wait_begun(bench)
    steps: list[float] = []
    stepped = bench._plugin

    def spy() -> None:
        steps.append(bench.now)
        stepped()

    bench._plugin = spy  # type: ignore[method-assign]
    bench.tick(143)  # START + 203 s: not on a step of a 10-s clock
    assert bench.announcements == [began, began + 143.0]
    assert (began + 143.0) in steps  # a step at the announcement's second, whatever the clock's
    assert bench.heating
    bench.tick(7)  # 150 s from the first announcement, 7 s from the fresh one
    assert bench.heating
    assert "activation_delay_held" in bench.reasons


# --- W47: V6 and R19 on VT's fresh delays, with the plugin's own wait (the bench) --------------


async def _delay_hold(j4: Any, bench: Bench, sid: str) -> Any:
    j4.load("paths")  # R19 registers itself when its module is imported
    r = runner_on(j4, bench)
    await j4.run.SCENARIOS[sid](r)
    return r


def _ch_off_between(bench: Bench, begin: float, end: float) -> list[float]:
    return [
        t for t, kind, value in bench.gw if kind == "ch" and value is False and begin <= t < end
    ]


def _put_back_w47(bench: Bench) -> None:
    assert bench.delay_s == 0.0  # VT's delay put back
    assert bench.threshold == 1.0  # and VT's threshold
    assert not bench.control


@pytest.mark.parametrize("sid", ["V6", "R19"])
@pytest.mark.parametrize(
    "dips",
    [
        ((111.0, 140.0),),  # efc68e8c: the last valve closed 9 s before the end, VT's "on" at 260 s
        ((111.0, 148.0),),  # a fresh delay announced 28 s after the end: the hold goes on
        ((111.0, 140.0), (250.0, 258.0)),  # a second fresh delay: "on" at 378 s
    ],
    ids=["efc68e8c", "e+28", "two-fresh"],
)
async def test_v6_and_r19_pass_where_vt_cancels_its_delay_and_announces_it_anew(
    j4: Any, sid: str, dips: tuple
) -> None:
    """VT 12.1 (the J4 run of efc68e8c): VT cancels, the plugin keeps its announced wait and heats
    on, VT's fresh delay comes and its "on" past the old window — awaited, judged as before."""
    bench = Bench(dips=dips)
    r = await _delay_hold(j4, bench, sid)
    assert r.ok, r.notes
    assert len(bench.announcements) == len(dips) + 1
    first, last = bench.announcements[0], bench.announcements[-1]
    assert last + 120 - first > 240  # VT's "on" comes past the old window of 240 s
    assert _ch_off_between(bench, first - 20, last + 120) == []  # heating held to VT's "on"
    assert any(n.startswith("ok   heating at every look") for n in r.notes), r.notes
    assert any(n.startswith("ok   the reason activation_delay_held") for n in r.notes), r.notes
    assert any(n.startswith("ok   Heat call on at every look") for n in r.notes), r.notes
    _put_back_w47(bench)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_v6_and_r19_pass_where_vts_delay_runs_on_up_to_vt_12_0(j4: Any, sid: str) -> None:
    """The delay runs through the call's dip (VT up to 12.0.0): no fresh announcement, as today."""
    bench = Bench(vt_cancels_delay=False, dips=((111.0, 115.0),))
    r = await _delay_hold(j4, bench, sid)
    assert r.ok, r.notes
    assert len(bench.announcements) == 1
    _put_back_w47(bench)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_v6_and_r19_fail_where_the_fresh_delays_go_past_the_cap(j4: Any, sid: str) -> None:
    """Fresh delays announced every 114 s: VT's "on" at 805 s, past the cap of 720 s — the failure
    names the cap and the ends seen, and the wait is not carried on to VT's "on"."""
    dips = tuple((111.0 + 114.0 * k, 115.0 + 114.0 * k) for k in range(6))
    bench = Bench(dips=dips)
    r = await _delay_hold(j4, bench, sid)
    assert len(bench.announcements) == 7
    fails = failed(r)
    assert len(fails) == 1, r.notes
    assert fails[0].startswith("FAIL VT's 'on' not seen within"), fails
    seen = re.search(r"not seen within (\d+(?:\.\d+)?) s", fails[0])
    assert seen is not None, fails
    assert 720 <= float(seen.group(1)) <= 730, fails
    assert re.search(r"cap 720(?:\.0)? s", fails[0]), fails
    tail = fails[0].split("announced to end at", 1)[1]
    for end in ("+120 s", "+235 s", "+805 s"):  # as the message gives them: from the put-back
        assert end in tail, fails
    assert j4.vt.ON_WAIT_MAX_S == 720
    _put_back_w47(bench)


@pytest.mark.parametrize("sid", ["V6", "R19"])
@pytest.mark.parametrize("dip_end", [149.0, 150.0, 200.0], ids=["e+29", "e+30", "e+80"])
async def test_v6_and_r19_are_not_run_where_a_fresh_delay_comes_at_the_plugins_bound(
    j4: Any, sid: str, dip_end: float
) -> None:
    """A fresh delay announced 29 s or more after the end of the one before: the plugin's hold may
    have ended by its rule — NOT RUN, saying why."""
    bench = Bench(dips=((111.0, dip_end),))
    with pytest.raises(j4.run.NotRun, match="not judged") as stopped:
        await _delay_hold(j4, bench, sid)
    said = re.search(r"announced (\d+) s after the end of the one before", str(stopped.value))
    assert said is not None, str(stopped.value)
    assert int(said.group(1)) == int(dip_end - 120.0), str(stopped.value)
    _put_back_w47(bench)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_v6_and_r19_with_a_0_s_hold_judge_a_late_fresh_delay_as_unheld_not_skip_it(
    j4: Any, sid: str
) -> None:
    """A hold in force of 0 s holds nothing through VT's wait, so a fresh delay announced past the
    plugin's bound is nothing to skip: no NOT RUN, no note — judged by ``judge_unheld`` (heating
    off), VT's threshold and delay put back. (The bench sends no relay command, so R19's own check
    of the relay's "off" is the one failure there.)"""
    bench = Bench(hold=0.0, dips=((111.0, 200.0),))
    r = await _delay_hold(j4, bench, sid)  # no NotRun
    first = bench.announcements[0]
    assert bench.announcements == [first, first + 200.0]
    assert any("the hold in force is 0 s" in n for n in r.notes), r.notes
    assert not any("fresh delay was announced" in n for n in r.notes), r.notes
    assert any(n.startswith("ok   nothing held through VT's wait") for n in r.notes), r.notes
    assert any(n.startswith("ok   heating off from 30 s after VT's 'off'") for n in r.notes)
    if sid == "V6":
        assert r.ok, r.notes
    else:
        assert [f.split(":")[0] for f in failed(r)] == ["FAIL an 'off' to the boiler at VT's 'off'"]
    _put_back_w47(bench)


async def test_the_plugin_stopped_by_its_bound_is_what_the_not_run_stands_for(j4: Any) -> None:
    """VT's fresh delay 80 s after the earlier end: the bench's plugin, its hold over at 150 s,
    is not heating when it comes — the case the run does not judge."""
    bench = Bench(dips=((111.0, 200.0),))
    with pytest.raises(j4.run.NotRun):
        await _delay_hold(j4, bench, "V6")
    first = bench.announcements[0]
    assert len(_ch_off_between(bench, first + 150, first + 200)) == 1
    assert bench.announcements == [first, first + 200.0]


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_v6_and_r19_judge_a_fresh_delay_28_s_after_the_end_and_fail_a_plugin_that_stops(
    j4: Any, sid: str
) -> None:
    """The edge under the bound is judged, not skipped: the plugin of before W47 (it stops at VT's
    cancel) fails there, where the flame is not shown, on "heating at every look"."""
    bench = Bench(dips=((111.0, 148.0),), sees_cancel=True, flame_shown=False)
    r = await _delay_hold(j4, bench, sid)
    assert any(f.startswith("FAIL heating at every look") for f in failed(r)), r.notes
    _put_back_w47(bench)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_v6_and_r19_fail_a_plugin_that_stops_heating_at_vts_cancel(j4: Any, sid: str) -> None:
    """The bench as before W47 — holding only on VT's own wait, which VT cancels at 111 s: the
    plugin stops, and the burner goes out while it was not too hot: a failure, not a pass nor NOT
    RUN."""
    bench = Bench(dips=((111.0, 140.0),), sees_cancel=True)
    r = await _delay_hold(j4, bench, sid)
    assert any(f.startswith("FAIL the burner went out by itself") for f in failed(r)), r.notes
    assert not r.ok
    _put_back_w47(bench)


@pytest.mark.parametrize("sid", ["V6", "R19"])
async def test_v6_and_r19_without_a_cancel_or_a_fresh_delay_are_as_before(
    j4: Any, sid: str
) -> None:
    bench = Bench()
    r = await _delay_hold(j4, bench, sid)
    assert r.ok, r.notes
    assert len(bench.announcements) == 1
    _put_back_w47(bench)


# --- E5: "Stopped" told from the hold in force, the burner burning (I26.1, I26.2) -------------


async def _e5(j4: Any, bench: Bench) -> Any:
    bench.reasons = []
    r = runner_on(j4, bench)
    await j4.run.SCENARIOS["E5"](r)
    return r


async def test_e5_passes_where_stopped_ends_heating_at_once(j4: Any) -> None:
    r = await _e5(j4, Bench(hold=30.0))
    assert r.ok, r.notes


async def test_e5_fails_where_stopped_waits_a_learned_30_s_hold(j4: Any) -> None:
    """A 30-s hold kept against "Stopped": the CH enable off after it, past E5's 25 s."""
    r = await _e5(j4, Bench(hold=30.0, stopped_held=True))
    fails = failed(r)
    assert fails[0].startswith("FAIL the gateway's CH enable off at once after Stopped"), fails
    assert fails[1].startswith("FAIL control idle with its CH command off"), fails


async def test_e5_accepts_a_0_s_hold_and_says_it_tells_nothing(j4: Any) -> None:
    r = await _e5(j4, Bench(hold=0.0, stopped_held=True))
    assert r.ok, r.notes
    assert any("too short to tell Stopped" in n for n in r.notes)


async def test_e5_fails_where_the_flame_goes_out_before_the_ch_enable(j4: Any) -> None:
    """ "Stopped" held like any "off", ended by the flame going out at once: the quick "off" is
    the hold's end, not "Stopped"'s — the run proves nothing about it (as L49)."""
    bench = Bench(stopped_held=True, flame_out_after=1.0, tick_s=10)
    r = await _e5(j4, bench)
    assert any(f.startswith("FAIL heat flowing until the gateway's CH enable") for f in failed(r))


async def test_e5_fails_where_the_burner_never_burns_before_stopped(j4: Any) -> None:
    bench = Bench(lockout_s=3600.0)
    bench.last_stop = START
    r = await _e5(j4, bench)
    assert len(failed(r)) == 1, r.notes
    assert "the burner burning before Stopped" in failed(r)[0], r.notes
    assert not bench.stopped


# --- the simulator: a call that ends before ignition, and what a hold would light -------------


def _gateway_simulation() -> Any:
    """Instance 1's simulator as its configuration sets it up, under control: the plugin's
    setpoint in force, heating off."""
    from custom_components.boiler_sim import CONFIG_SCHEMA, sim_config
    from custom_components.boiler_sim.simulation import Simulation

    conf = yaml.safe_load((CONFIG / "configuration.yaml").read_text(encoding="utf-8"))
    validated = CONFIG_SCHEMA({"boiler_sim": conf["boiler_sim"]})["boiler_sim"]
    s = Simulation(sim_config(validated), START)
    s.gateway_setpoint(START, SIM_WATER)
    s.gateway_heating(START, False)
    return s


def _run(s: Any, start: float, seconds: int) -> list[bool]:
    """The flame every second for ``seconds`` from ``start``, the setpoint kept alive."""
    flames = []
    for i in range(1, seconds + 1):
        now = start + i
        if i % 30 == 0:
            s.gateway_setpoint(now, SIM_WATER)
        flames.append(s.advance(now).flame)
    return flames


@pytest.mark.parametrize("held", [False, True], ids=["off-at-once", "held-2-min"])
def test_the_simulator_brings_about_a_call_that_ends_before_ignition(j4: Any, held: bool) -> None:
    """V7's mechanism in the simulator itself: a hot-water run of 30 s lights no flame (the
    diverter's 60 s) and starts the restart lockout; VT's call of 10 s lights none either; with
    the lockout lifted after VT's "off", heating off lights nothing for the 2-min hold and more —
    heating held on (the rule before I26) lights the burner within it."""
    from custom_components.boiler_sim.profiles import BOILERS

    vt = j4.vt
    conf = yaml.safe_load((CONFIG / "configuration.yaml").read_text(encoding="utf-8"))
    boiler = BOILERS[conf["boiler_sim"]["boiler"]]
    assert vt.SHORT_DHW_MIN * 60 < boiler.dhw_changeover_s
    s = _gateway_simulation()
    t = START
    assert not any(_run(s, t, 60))
    t += 60
    s.plant.boiler = replace(s.plant.boiler, anti_cycle_s=vt.SHORT_LOCKOUT_S)
    s.start_dhw(t, vt.SHORT_DHW_MIN)
    assert not any(_run(s, t, 40))
    t += 40
    assert not s.last.dhw
    s.gateway_heating(t, True)  # VT's call
    assert not any(_run(s, t, 10))
    t += 10
    assert s.gateway_ch_enable() is True
    if not held:
        s.gateway_heating(t, False)  # VT's "off", applied at once
    s.plant.boiler = replace(s.plant.boiler, anti_cycle_s=0.0)
    flames = _run(s, t, 120 + 30)
    assert any(flames[:120]) is held


def test_v7_puts_back_the_boiler_s_own_lockout(j4: Any) -> None:
    """The gateway's and the relay's configurations run condensing_small with its own lockout."""
    from custom_components.boiler_sim.profiles import BOILERS

    for name in ("configuration", "relay"):
        conf = yaml.safe_load((CONFIG / f"{name}.yaml").read_text(encoding="utf-8"))["boiler_sim"]
        assert "restart_lockout_s" not in conf, name
        assert BOILERS[conf["boiler"]].anti_cycle_s == j4.vt.PROFILE_LOCKOUT_S, name
    assert j4.vt.SHORT_LOCKOUT_S <= 3600  # the simulator's set_lockout takes it
