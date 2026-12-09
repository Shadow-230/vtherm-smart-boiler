"""A hot-water tank behind the simulated boiler (test only); no Home Assistant imports.

The boiler charges the tank by its own setpoint and switch-on difference: a charge starts once
the tank is more than the difference below the setpoint and stops once it reaches the setpoint.
Hot water has priority: the plant runs the burner for the tank meanwhile, and heating pauses
(``plant``'s DHW run). The boiler follows its setpoint live: raised past the tank's temperature
plus the difference, a charge starts at once; lowered during a charge, the charge stops at the
new setpoint. The tank cools with each draw — cold water mixing in at the draw's rate — and, with
``loss_k_per_h``, standing (none by default, so no charge starts on its own during another
scenario); it warms with the burner's power while it charges.

What the boiler reports of it, as OpenTherm has them: its temperature (ID 26) and its setpoint as
the boiler confirms it (ID 56). The setpoint is kept as a gateway keeps the hot-water setpoint it
was sent — an OTGW's ``SW=`` in its EEPROM: every write is counted, the last ones logged, and the
component stores the setpoint at each write and starts again from it, through a restart and a
crash alike (``memory``, ``restore``).

Scenario controls (J4's hot-water request scenarios, ``devenv/j4/tank.py``): a charge held off —
the boiler's hot-water timer outside its program —, and the confirmed setpoint frozen, now or once
a number of further writes have been confirmed, as a boiler that stops answering ID 56 leaves the
gateway's last value. Every value here is a test-only one.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

WATER_KWH_PER_L_K = 4.186 / 3600.0
HOUR = 3600.0
WRITES_LOGGED = 50  # the last writes kept with their time, for J4's checks


@dataclass(frozen=True, slots=True)
class TankSetup:
    """The tank and the boiler's own regulation of it, at the simulator's start: its setpoint
    and switch-on difference (the boiler's own), its temperature, its volume, the setpoint's
    bounds as the boiler takes them, the cold water and a draw's rate."""

    setpoint: float = 50.0
    difference_k: float = 5.0
    temperature: float = 48.0
    volume_l: float = 150.0
    setpoint_min: float = 40.0
    setpoint_max: float = 65.0
    setpoint_step: float = 1.0
    cold_water: float = 10.0
    draw_l_per_min: float = 8.0
    loss_k_per_h: float = 0.0


class Tank:
    """The tank as the boiler runs it; advance it with ``regulate`` and ``advance``."""

    def __init__(self, setup: TankSetup) -> None:
        self.setup = setup
        self.setpoint = setup.setpoint
        self.difference_k = setup.difference_k
        self.temperature = setup.temperature
        self.charging = False
        self.held = False  # no charge while held: the boiler's hot-water timer outside its program
        self.draw_until: float | None = None
        self.draw_l_per_min = setup.draw_l_per_min
        self.frozen_at: float | None = None  # the confirmed setpoint (ID 56) frozen at this value
        self.freeze_after: int | None = None  # writes still confirmed before it freezes
        self.write_count = 0  # writes of the setpoint, through a restart too (``memory``)
        self.writes: list[tuple[float, float]] = []  # the last ``WRITES_LOGGED``: (time, value)
        self.restored: float | None = None  # the setpoint the component started again from

    # --- the setpoint ---------------------------------------------------------------------

    def bounded(self, value: float) -> float:
        """A setpoint as the boiler takes it: within its bounds."""
        setup = self.setup
        return min(setup.setpoint_max, max(setup.setpoint_min, value))

    def write(self, now: float, value: float) -> float:
        """A write of the setpoint (the user's entity, through the gateway): counted and logged;
        the boiler takes it within its bounds at once. The confirmation follows it unless frozen;
        with ``freeze_after`` writes left, it freezes once this many have been confirmed."""
        taken = self.bounded(value)
        self.write_count += 1
        self.writes.append((now, value))
        del self.writes[:-WRITES_LOGGED]
        self.setpoint = taken
        if self.freeze_after is not None:
            self.freeze_after -= 1
            if self.freeze_after <= 0:
                self.frozen_at, self.freeze_after = taken, None
        return taken

    def confirmed(self) -> float:
        """The setpoint the boiler confirms (ID 56): its own, unless frozen."""
        return self.setpoint if self.frozen_at is None else self.frozen_at

    def freeze(self, after_writes: int = 0) -> None:
        """The confirmation frozen: at once, at what it shows now; or after ``after_writes``
        further writes, each confirmed, at the last of them."""
        if after_writes <= 0:
            self.frozen_at, self.freeze_after = self.confirmed(), None
        else:
            self.frozen_at, self.freeze_after = None, after_writes

    def thaw(self) -> None:
        """The confirmation follows the boiler's setpoint again."""
        self.frozen_at = self.freeze_after = None

    # --- the water ------------------------------------------------------------------------

    def draw(self, now: float, minutes: float, l_per_min: float | None = None) -> None:
        """Hot water drawn at a tap for ``minutes`` from ``now``."""
        self.draw_until = now + minutes * 60.0
        self.draw_l_per_min = self.setup.draw_l_per_min if l_per_min is None else l_per_min

    def drawing(self, t: float) -> bool:
        return self.draw_until is not None and t < self.draw_until

    def regulate(self, enabled: bool) -> bool:
        """The boiler's own regulation now — whether it charges: never with hot water disabled
        or the charge held; a charge runs until the setpoint; one starts below the setpoint less
        the switch-on difference."""
        if not enabled or self.held:
            self.charging = False
        elif self.charging:
            self.charging = self.temperature < self.setpoint
        else:
            self.charging = self.temperature < self.setpoint - self.difference_k
        return self.charging

    def advance(self, t: float, dt: float, heat_kw: float) -> None:
        """The ``dt`` seconds up to ``t``: a draw and the standing loss cool the tank,
        ``heat_kw`` — the burner while it charges — warms it."""
        if dt <= 0:
            return
        setup = self.setup
        if self.draw_until is not None:
            ran = min(dt, max(0.0, self.draw_until - (t - dt)))
            if t >= self.draw_until:
                self.draw_until = None
            share = min(1.0, self.draw_l_per_min * ran / 60.0 / setup.volume_l)
            self.temperature -= (self.temperature - setup.cold_water) * share
        self.temperature -= setup.loss_k_per_h * dt / HOUR
        self.temperature += heat_kw * dt / HOUR / (setup.volume_l * WATER_KWH_PER_L_K)

    # --- the gateway's memory -------------------------------------------------------------

    def memory(self) -> dict[str, Any]:
        """What survives a restart: the setpoint, as the gateway keeps it, and its writes."""
        return {
            "setpoint": self.setpoint,
            "write_count": self.write_count,
            "writes": [list(w) for w in self.writes],
        }

    def restore(self, data: Mapping[str, Any]) -> None:
        """Back from what ``memory`` kept; anything it cannot read stays at the start's."""
        setpoint = data.get("setpoint")
        if isinstance(setpoint, (int, float)) and not isinstance(setpoint, bool):
            self.setpoint = self.restored = self.bounded(float(setpoint))
        count = data.get("write_count")
        if isinstance(count, int) and not isinstance(count, bool) and count >= 0:
            self.write_count = count
        writes = data.get("writes")
        if isinstance(writes, list):
            self.writes = [w for w in map(_write, writes) if w is not None][-WRITES_LOGGED:]


def _write(raw: object) -> tuple[float, float] | None:
    """A logged write as stored: ``[time, value]``; ``None`` for anything else."""
    if not isinstance(raw, list | tuple) or len(raw) != 2:
        return None
    if not all(isinstance(x, int | float) and not isinstance(x, bool) for x in raw):
        return None
    return float(raw[0]), float(raw[1])
