"""I19.5: a room thermometer quiet for longer than VT's own safety delay (the owner's choice of
2026-12-06); I20.7: named where the plugin judges the room, no longer a repair issue.

A thermometer can freeze and still look available. VT's safety mode catches that only for a
thermostat over switches whose demand is at least its safety minimum (VT 10.6.5
``feature_safety_manager.py`` 117-147). VT stamps its last measurement from the sensor's
``last_updated`` (``base_thermostat.py`` 2394, 2448), and many sensors report only on a change: a
room sitting flat below its setpoint on a fully open valve — the water too cold for it — reads
just like a frozen one, and it is the very room that must raise the water. So a quiet room is not
left out of anything (``core.zones.room_trusted`` does not judge the age), and nothing in control
changes for it.

**Where it is named** (I20.7, the owner's decision of 2026-12-06): a repair issue warned of a
quiet room even where nothing of the boiler was at stake, so it went. The room is named, with how
long ago VT measured it, where the plugin judges that room: the long burn's why
(``core.long_run.long_run_why``). No publication gives a time after which a steady room's sensor
is suspect (``research/2026-12-06-i20-literature/``): the threshold is the user's own VT setting.

**The age** is VT's own rule with the user's own setting: quiet once VT's last measurement is
further from now than that thermostat's safety delay. Just at the delay it is not, as in VT.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

from .readings import ZoneState

# VT's own default safety delay, in minutes, where a thermostat's settings give none: VT 10.6.5
# ``config_schema.py:502`` (``vol.Required(CONF_SAFETY_DELAY_MIN, default=60)``, the advanced
# step of VT's central entry and of a thermostat with settings of its own, ``config_flow.py``
# 1182, 1194, 1209).
VT_SAFETY_DELAY_MIN = 60.0
MINUTE = 60.0


def safety_delay_s(safety_delay_min: object) -> float:
    """A thermostat's safety delay in seconds, from its setting in VT, in minutes
    (``safety_delay_min``). VT's form takes any whole number from 0; a value missing, of
    another type, negative or not finite is not known, and VT's own default stands
    (``VT_SAFETY_DELAY_MIN``) — never no check at all."""
    if (
        isinstance(safety_delay_min, int | float)
        and not isinstance(safety_delay_min, bool)
        and math.isfinite(safety_delay_min)
        and safety_delay_min >= 0
    ):
        return float(safety_delay_min) * MINUTE
    return VT_SAFETY_DELAY_MIN * MINUTE


def thermometer_quiet(*, measured_at: float | None, now: float, delay_s: float) -> bool:
    """VT's last measurement of a room (``measured_at``, epoch seconds, VT's clock) is further
    from ``now`` than the thermostat's safety delay (``delay_s``, from ``safety_delay_s``). A
    measurement ahead of the clock (the clock set back) counts the same way: within the delay it
    is fresh, further ahead it cannot be checked. A time or a clock that is not a finite number
    cannot be checked either: quiet. ``None`` — not known — is not judged."""
    if measured_at is None:
        return False
    if not (math.isfinite(measured_at) and math.isfinite(now)):
        return True
    return abs(now - measured_at) > delay_s


def quiet_rooms(zones: Iterable[ZoneState], now: float) -> dict[str, float | None]:
    """The rooms whose thermometer is quiet now (``thermometer_quiet``, by each thermostat's own
    delay), each with how long ago VT last measured it — ``None`` where that cannot be told: the
    time or the clock not a finite number, or the measurement ahead of the clock. A room never
    measured, or whose thermostat's settings were not read (``safety_delay_s`` ``None``), is not
    judged."""
    quiet: dict[str, float | None] = {}
    for zone in zones:
        measured_at, delay = zone.temperature_at, zone.safety_delay_s
        if delay is None or not thermometer_quiet(measured_at=measured_at, now=now, delay_s=delay):
            continue
        age = None if measured_at is None else now - measured_at
        quiet[zone.zone_id] = age if age is not None and math.isfinite(age) and age >= 0 else None
    return quiet
