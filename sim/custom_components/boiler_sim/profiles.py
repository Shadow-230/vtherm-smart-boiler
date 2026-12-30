"""Generic profiles: boiler classes, houses and circuits. Typical values, no particular device."""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise

from custom_components.vtherm_smart_boiler.core.installation import EmitterType

# A maker's restart-wait table (W32; test-only): (setpoint °C, wait s) — Vaillant ecoTEC plus VU
# ..6/6-5, installation guide 0020238195_08, p. 29, factory setting 20 min: the higher the water
# the boiler works to, the shorter its wait after the burner stopped. Used by no profile by
# default; a scenario names it through ``BoilerProfile.lockout_table``.
VAILLANT_LOCKOUT: tuple[tuple[float, float], ...] = (
    (30.0, 990.0),
    (40.0, 780.0),
    (50.0, 570.0),
    (60.0, 360.0),
    (70.0, 150.0),
    (75.0, 60.0),
)


@dataclass(frozen=True, slots=True)
class BoilerProfile:
    """A boiler with its own weather curve and on/off hysteresis around the setpoint.

    The burner stops when the flow exceeds the setpoint by ``hysteresis_off_k`` and restarts
    when it falls ``hysteresis_on_k`` below, no sooner than ``anti_cycle_s`` after stopping (its
    restart lockout; 5 K each side, provisional, K4). The pump runs on for ``pump_overrun_s``
    after the heating demand ends (5 min, a common factory value; provisional, K4). Its curve:
    ``setpoint = curve_offset + curve_slope · (20 − outdoor)``, clamped.

    Two options, both off by default (W32, test-only). ``lowest_water``: the boiler's own lowest
    heating water — the setpoint it works to is never below it, whoever asked (not the highest:
    ``plant.boiler_setpoint`` is unchanged). ``lockout_table``: (setpoint °C, wait s) points,
    setpoints rising — the wait after the burner stopped by itself or by a fall of the setpoint,
    by the setpoint the boiler works to now, linear between the points and flat outside them;
    empty: ``anti_cycle_s``. After hot water and after the heating demand ended the wait is at
    most ``anti_cycle_s``. Simplified: the wait is looked up when the burner would start, not
    when it stopped.

    A third option, off by default and used by no profile (W64, test-only): ``pump_stands_in_wait``
    — the boiler's own pause. While heating is asked for and the burner waits out its restart
    wait after a stop, the pump runs its overrun (``pump_overrun_s``) counted from the burner's
    stop and then stands until the wait is over; then pump and burner as before. Never in a
    hot-water run, never while the burner burns; a stop by the heating demand ending keeps its
    own overrun. While the pump stands no circuit circulates. Real boilers differ: a Vaillant
    ecoTEC plus keeps its pump running through the wait in its factory setting d.18 "Comfort" and
    runs it intermittently in "Eco", so only the second makes this pause. It is what the plugin's
    "Gives no heat" in the boiler's own pause (W64) is tried against.
    """

    min_power_kw: float
    max_power_kw: float
    water_volume_l: float
    hysteresis_on_k: float = 5.0
    hysteresis_off_k: float = 5.0
    anti_cycle_s: float = 180.0
    pump_overrun_s: float = 300.0
    condensing: bool = True
    curve_offset: float = 25.0
    curve_slope: float = 1.0
    min_setpoint: float = 25.0
    max_setpoint: float = 70.0
    dhw_flow: float = 70.0
    dhw_changeover_s: float = 60.0  # burner off while the diverter valve switches to DHW
    pump_flow_kw_per_k: float = 1.0  # water flow times heat capacity
    lowest_water: float | None = None
    lockout_table: tuple[tuple[float, float], ...] = ()
    pump_stands_in_wait: bool = False

    def __post_init__(self) -> None:
        if self.lowest_water is not None and not math.isfinite(self.lowest_water):
            raise ValueError("the boiler's lowest water must be a finite number")
        previous: float | None = None
        for setpoint, wait in self.lockout_table:
            if not (math.isfinite(setpoint) and math.isfinite(wait)):
                raise ValueError("the lockout table holds a point that is no finite number")
            if wait < 0.0:
                raise ValueError("the lockout table holds a negative wait")
            if previous is not None and setpoint <= previous:
                raise ValueError("the lockout table's setpoints must be rising")
            previous = setpoint

    def restart_wait_s(self, setpoint: float) -> float:
        """The wait before the burner may start again, by the setpoint the boiler works to."""
        table = self.lockout_table
        if not table:
            return self.anti_cycle_s
        if setpoint <= table[0][0]:
            return table[0][1]
        for (low, wait_low), (high, wait_high) in pairwise(table):
            if setpoint <= high:
                return wait_low + (wait_high - wait_low) * (setpoint - low) / (high - low)
        return table[-1][1]


# The restart lockout of the relay and boiler scenarios (Z3, rule 8): a common factory setting
# of an on/off boiler's burner anti-cycling, adjustable 2–60 min on such boilers; test-only — the
# profiles below keep their own.
LONG_RESTART_LOCKOUT_S = 20 * 60.0

BOILERS: dict[str, BoilerProfile] = {
    "condensing_small": BoilerProfile(2.5, 15.0, 40.0),
    "condensing_large": BoilerProfile(4.0, 25.0, 60.0),
    "non_condensing": BoilerProfile(
        9.0,
        24.0,
        80.0,
        hysteresis_on_k=8.0,
        hysteresis_off_k=6.0,
        condensing=False,
        curve_offset=35.0,
        min_setpoint=40.0,
        max_setpoint=80.0,
    ),
    # Oversized and holding little water: in mild weather it starts every few minutes, as fast
    # as its restart lockout lets it (PB-92: with 8 L and a 30-s lockout it started about every
    # minute, and its starts depended on the simulator's step). Its 2-K band each side, 3 K
    # before (L36, J4 on qas 9924a54): under control at +10 °C with VT's rooms at their
    # setpoints the water first cools slowly, and E6's hour gave 5 starts, on the bench as in
    # the model; now 13 (``tests/sim/test_control_loop.py``). Test-only, as every profile here.
    "short_cycling": BoilerProfile(
        8.0,
        24.0,
        25.0,
        hysteresis_on_k=2.0,
        hysteresis_off_k=2.0,
    ),
}


@dataclass(frozen=True, slots=True)
class HouseProfile:
    """The whole house as one mass: loss coefficient, heat capacity and internal gains."""

    loss_kw_per_k: float
    capacity_kwh_per_k: float
    gains_kw: float

    def design_load_kw(self, indoor: float = 20.0, outdoor: float = -15.0) -> float:
        return self.loss_kw_per_k * (indoor - outdoor)

    @property
    def time_constant_h(self) -> float:
        """How fast the house follows a change: its capacity over its loss coefficient."""
        return self.capacity_kwh_per_k / self.loss_kw_per_k


HOUSES: dict[str, HouseProfile] = {
    # A time constant of 22 h, about 0.65 K an hour of cooling at +3 °C with the heating off
    # (L16, the user's decision of 2026-11-22: 10 kWh/K, 40 h, looked like a house that hardly
    # loses heat). The capacity only sets how fast the rooms change: where they settle — the
    # curves the scenarios use — depends on the loss, the gains and the emitters.
    "average": HouseProfile(0.25, 5.5, 0.5),
    "well_insulated": HouseProfile(0.12, 12.0, 0.4),
    "leaky": HouseProfile(0.45, 8.0, 0.6),
}


@dataclass(frozen=True, slots=True)
class ZoneProfile:
    """A zone: its share of the house, emitter, setpoint and valve band.

    ``reference_output_kw`` is the emitter output at the type's reference condition; ``None``
    sizes it from the house design load times ``oversize``. ``capacity_kwh_per_k`` is the zone's
    own heat capacity; ``None`` gives it its share of the house's, so that it follows a change
    as fast as the house.
    """

    zone_id: str
    share: float
    emitter: EmitterType = EmitterType.RADIATOR
    target: float = 20.5
    valve_band_k: float = 1.0
    reference_output_kw: float | None = None
    oversize: float = 1.6
    capacity_kwh_per_k: float | None = None


def radiator_zones() -> tuple[ZoneProfile, ...]:
    return (
        ZoneProfile("zone_living", 0.5),
        ZoneProfile("zone_bedroom", 0.3, target=19.5),
        ZoneProfile("zone_bath", 0.2, target=22.0),
    )


# L15: the bedroom of the gateway's configuration, where SmartPI learns. Learning from scratch
# it heats until the room is 0.5 K over its setpoint (20.0 °C) and stops heating until it is
# 0.3 K under it, phase after phase; with its share of the house and a radiator sized like the
# others' the default curve holds it at about 20.0 °C — the end of a heating phase is never
# reached (J4 of 2026-11-21/22: 19.8 °C after 27 h). Light, with a radiator 2.5 times its design
# load, it swings through a phase in about an hour (``tests/sim/test_plant.py``).
LIGHT_BEDROOM_KWH_PER_K = 0.5
LIGHT_BEDROOM_OVERSIZE = 2.5


def light_bedroom_zones() -> tuple[ZoneProfile, ...]:
    """The radiator zones with the bedroom light and its radiator large (``LIGHT_BEDROOM_…``)."""
    return (
        ZoneProfile("zone_living", 0.5),
        ZoneProfile(
            "zone_bedroom",
            0.3,
            target=19.5,
            oversize=LIGHT_BEDROOM_OVERSIZE,
            capacity_kwh_per_k=LIGHT_BEDROOM_KWH_PER_K,
        ),
        ZoneProfile("zone_bath", 0.2, target=22.0),
    )


def underfloor_zones() -> tuple[ZoneProfile, ...]:
    return (
        ZoneProfile("zone_ground", 0.6, EmitterType.UNDERFLOOR, valve_band_k=0.6, oversize=1.2),
        ZoneProfile("zone_upstairs", 0.4, EmitterType.UNDERFLOOR, valve_band_k=0.6, oversize=1.2),
    )


def shared_loop_zones() -> tuple[ZoneProfile, ...]:
    """Radiators and underfloor on one unmixed loop."""
    return (
        ZoneProfile("zone_living", 0.5, EmitterType.UNDERFLOOR, valve_band_k=0.6, oversize=1.2),
        ZoneProfile("zone_bedroom", 0.3, target=19.5),
        ZoneProfile("zone_bath", 0.2, target=22.0),
    )
