"""What Zone Boiler Demand says of the boiler now, read from its heat call (the owner,
2027-01-01).

Zone Boiler Demand for Versatile Thermostat answers VT's central boiler zone by zone; VT's two
thresholds then decide only while it gives no answer. Its binary sensor shows that answer, and its
attributes why and with what figures. The plugin shows them — on the page, to the AI assistants
and in the diagnostics — and nothing more: control never reads them.

Three cases, by ``DemandNow.decides``: it decides (VT asks it and it answers), it stands aside (VT
does not ask it, or it has no answer), or what it does cannot be read. Nothing is filled in: a
figure of a wrong type, out of range or against the others is not known. Pure, and the same rules
as the page's (``frontend/src/zone-boiler-demand.ts``).
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

# Its attribute ``control``: whether VT follows it.
ACTIVE = "active"
CONTROLS = frozenset({ACTIVE, "waiting", "unsupported", "taken", "not_configured"})

# Its heat call's state, with the answer it gives VT then (the attribute ``answer``); "unknown":
# it has no answer, and VT's thresholds decide.
_ANSWERS = {"on": "heat", "off": "idle"}
_NO_ANSWER = "unknown"
_OTHER_ANSWERS = frozenset({"heat", "idle", "defer"})
_CODE = re.compile(r"[a-z_]+")


@dataclass(frozen=True, slots=True)
class DemandNow:
    """Zone Boiler Demand now. The figures, in watts, only while it decides."""

    decides: bool | None = None  # False: it stands aside; None: it cannot be read
    heat: bool | None = None  # its answer, while it decides
    control: str | None = None
    reason: str | None = None  # its own code, such as ``below_limit``
    asked_w: float | None = None  # what the zones by power ask for together
    start_w: float | None = None  # from which they start the boiler (VT's power threshold)
    end_w: float | None = None  # below which their call ends, while they hold it
    zones: int | None = None  # how many zones count now


def demand_now(state: str | None, attributes: Mapping[str, Any] | None) -> DemandNow:
    """What the heat call says: its state and its attributes, as Home Assistant holds them."""
    given = attributes if isinstance(attributes, Mapping) else {}
    control = given.get("control")
    readable = state in _ANSWERS or state == _NO_ANSWER
    if not readable or not isinstance(control, str) or control not in CONTROLS:
        return DemandNow()
    reason = _code(given.get("reason"))
    if control != ACTIVE or state == _NO_ANSWER:
        return DemandNow(decides=False, control=control, reason=reason)
    answer = given.get("answer")
    if isinstance(answer, str) and answer in _OTHER_ANSWERS and answer != _ANSWERS[str(state)]:
        return DemandNow()
    heat = state == "on"
    start = _watts(given.get("vt_power_threshold")) or None  # 0: the threshold is off
    end = _watts(given.get("end_w")) if heat else None
    if end is not None and start is not None and end > start:
        end = None
    return DemandNow(
        decides=True,
        heat=heat,
        control=control,
        reason=reason,
        asked_w=_watts(given.get("asked_w")),
        start_w=start,
        end_w=end,
        zones=_zones(given.get("zones_calling")),
    )


def _code(value: object) -> str | None:
    return value if isinstance(value, str) and _CODE.fullmatch(value) else None


def _watts(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) and number >= 0 else None


def _zones(value: object) -> int | None:
    if not isinstance(value, list | tuple):
        return None
    return sum(
        1
        for zone in value
        if isinstance(zone, Mapping)
        and isinstance(name := zone.get("zone"), str)
        and name.strip() != ""
    )
