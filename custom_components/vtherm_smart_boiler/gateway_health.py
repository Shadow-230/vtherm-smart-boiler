"""How often the boiler's interface restarted, for the user (W29,
``docs/en/development/plans/plan-w29-gateway-health.md``).

One answer, put together here once, for the Boiler page's card (the command ``gateway``), the
assistants' status tool and the diagnostics — in the form every group of the boiler's own data
takes (``plan-w26-boiler-counters.md``, B3): its state, its readings, its facts, its lists and its
notes, each note a code with its values. No text and no entity ID in it; times are seconds since the
epoch.

Information only: no alarm, no limit, no colour. Nothing is sent to the interface and control reads
nothing of it. The count is ``core.interface_restart``'s, kept by the coordinator and fed by the
unit that runs control. An error stays here (B8): the group's state and facts are then ``None``.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .core.interface_restart import WEEK, totals
from .transport.entities import restart_reading

if TYPE_CHECKING:
    from .coordinator import SmartBoilerCoordinator

_LOGGER = logging.getLogger(__name__)

OK, UNAVAILABLE = "ok", "unavailable"
# The notes: since when it is counted, and how long Home Assistant was off in that time.
COUNTED_SINCE, HA_OFF = "counted_since", "ha_off"
HOUR = 3600.0
_FAILING = f"{DOMAIN}_gateway_health_failing"  # in hass.data: logged once per run of failures


def gateway_view(
    hass: HomeAssistant, coordinator: SmartBoilerCoordinator, now: float
) -> dict[str, Any] | None:
    """The group "The boiler's interface" at ``now``; ``None`` where the unit that runs control
    follows no restart indicator — a unit blocked or switched off follows it all the same, one
    that only hands back does not count. ``state``: whether the indicator can be read now. The two
    counts are ``None`` where it cannot: not known, never none. Never raises."""
    unit = coordinator.control
    if unit is None or unit.hand_back_only:
        return None
    entity = unit.options.restart_entity
    if not entity:
        return None
    group: dict[str, Any] = {
        "state": None,
        "readings": [],  # the indicator is no signal
        "facts": None,
        "lists": {},
        "notes": [],
    }
    try:
        count = coordinator.interface_watch
        if unit.restart_count_failing or count is None or count.entity != entity:
            return group  # it could not be counted: the unit has logged why
        known = restart_reading(hass.states.get(entity))[0] is not None
        found = totals(count, now)
        facts = {
            "restarts_24h": found.last_24h if known else None,
            "restarts_7d": found.last_7d if known else None,
            "more": found.more,
            "last_restart": found.last,
            "since": found.since,
        }
        notes = []
        if not known or now - found.since < WEEK:
            notes.append(_note(COUNTED_SINCE, at=found.since))
        off = _overlap(coordinator.down, max(found.since, now - WEEK), now)
        if off > HOUR:
            notes.append(_note(HA_OFF, hours=round(off / HOUR, 1)))
    except Exception:  # the page, the assistants and the diagnostics go on without it
        if not hass.data.get(_FAILING):
            hass.data[_FAILING] = True
            _LOGGER.exception("The restarts of the boiler's interface could not be put together")
        return group
    hass.data.pop(_FAILING, None)
    return group | {"state": OK if known else UNAVAILABLE, "facts": facts, "notes": notes}


def _note(code: str, **values: float) -> dict[str, Any]:
    return {"code": code, "signal": None, "values": values}


def _overlap(intervals: Iterable[tuple[float, float]], start: float, end: float) -> float:
    """The seconds of ``[start, end]`` the intervals cover, those that overlap counted once."""
    covered, reached = 0.0, start
    for since, until in sorted(intervals):
        begin, stop = max(since, reached), min(until, end)
        if stop > begin:
            covered += stop - begin
            reached = stop
    return covered
