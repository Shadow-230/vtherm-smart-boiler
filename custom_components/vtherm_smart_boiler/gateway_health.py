"""How often the boiler's interface restarted, and how often the boiler failed to light or lost its
flame, for the user (W29, ``docs/en/development/plans/plan-w29-gateway-health.md``).

Two answers, put together here once, for the Boiler page's card (the command ``gateway``), the
assistants' status tool and the diagnostics — in the form every group of the boiler's own data
takes (``plan-w26-boiler-counters.md``, B3): its state, its readings, its facts, its lists and its
notes, each note a code with its values. No text and no entity ID in it; times are seconds since the
epoch.

Information only: no alarm, no limit, no colour. Nothing is sent to the interface and control reads
nothing of it. The restarts' count is ``core.interface_restart``'s, kept by the coordinator and fed
by the unit that runs control; the ignition's (W29.8) are the boiler's own counters, their rises
read out of the monitor's history as the alarm on unstable ignition reads them. An error stays in
its own group (B8): the group's state and facts are then ``None``.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .core.alarms import counter_rises
from .core.interface_restart import DAY, WEEK, totals
from .core.signal_check import SignalStatus
from .core.signals import Signal
from .transport.entities import restart_reading

if TYPE_CHECKING:
    from .coordinator import MonitorData, SmartBoilerCoordinator

_LOGGER = logging.getLogger(__name__)

OK, UNAVAILABLE = "ok", "unavailable"
# The notes: since when it is counted, how long Home Assistant was off in that time, and a
# boiler's count that reads 0 — which some boilers answer and never count.
COUNTED_SINCE, HA_OFF, ZERO = "counted_since", "ha_off", "zero"
HOUR = 3600.0
# In hass.data, one for each group: logged once per run of failures.
_FAILING = f"{DOMAIN}_gateway_health_failing"
_IGNITION_FAILING = f"{DOMAIN}_ignition_health_failing"
# W29.8: the boiler's own counts, in the order they are shown.
IGNITION_SIGNALS = (Signal.FAILED_IGNITIONS, Signal.FLAME_LOSSES)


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


def ignition_view(
    hass: HomeAssistant, coordinator: SmartBoilerCoordinator, now: float
) -> dict[str, Any] | None:
    """W29.8: the boiler's own counts of failed ignitions and of flame losses at ``now``; ``None``
    where neither is mapped — whether control runs or a restart indicator is set plays no part.
    ``readings``: each mapped count as the monitor last saw it, its state the Signals card's.
    ``facts``: how much each rose in the last 24 hours and 7 days, as the alarm on unstable
    ignition counts it (``core.alarms.counter_rises``); ``None`` where it is not known — not
    mapped, not reported now, no value in that time, the recorder's history not read yet after a
    start —, never 0. ``state`` says nothing here: each reading has its own. After an error the
    readings stay. Never raises."""
    mapped = [signal for signal in IGNITION_SIGNALS if signal in coordinator.config.signals]
    if not mapped:
        return None
    group: dict[str, Any] = {
        "state": None,
        "readings": [_count_reading(None, signal) for signal in mapped],  # until they are read
        "facts": None,
        "lists": {},
        "notes": [],
    }
    try:
        readings = [_count_reading(coordinator.data, signal) for signal in mapped]
        group["readings"] = readings
        facts: dict[str, int | None] = {
            f"{signal.value}_{span}": None for signal in IGNITION_SIGNALS for span in ("24h", "7d")
        }
        notes = []
        for signal, reading in zip(mapped, readings, strict=True):
            series = coordinator.history.signal(signal)
            if reading["state"] == OK and coordinator.history_back:
                facts[f"{signal.value}_24h"] = counter_rises(series, now - DAY, now)
                facts[f"{signal.value}_7d"] = counter_rises(series, now - WEEK, now)
            week = series.segments(now - WEEK, now)
            since = next((part.start for part in week if part.value is not None), None)
            if coordinator.history_back and since is not None and since - (now - WEEK) > HOUR:
                notes.append(_note(COUNTED_SINCE, signal, at=since))
            if reading["value"] == 0:
                notes.append(_note(ZERO, signal))
    except Exception:  # the restarts beside it, the page, the assistants and the diagnostics go on
        if not hass.data.get(_IGNITION_FAILING):
            hass.data[_IGNITION_FAILING] = True
            _LOGGER.exception("The boiler's ignition counts could not be put together")
        return group
    hass.data.pop(_IGNITION_FAILING, None)
    return group | {"facts": facts, "notes": notes}


def _count_reading(data: MonitorData | None, signal: Signal) -> dict[str, Any]:
    """A count of the boiler as the monitor saw it at its last look (``data``; none before its
    first): its state by ``core.signal_check``, the one the Signals card shows."""
    health = None if data is None else data.health.get(signal)
    number = None if data is None else data.snapshot.number(signal)
    known = health is not None and health.status in (SignalStatus.OK, SignalStatus.STALE)
    return {
        "signal": signal.value,
        "state": health.status.value if health is not None and known else UNAVAILABLE,
        "value": int(number) if number is not None and known else None,
        "unit": None,
        "reported_at": None if data is None else data.snapshot.reading(signal).reported_at,
        "feeds": None,
    }


def _note(code: str, signal: Signal | None = None, **values: float) -> dict[str, Any]:
    return {"code": code, "signal": None if signal is None else signal.value, "values": values}


def _overlap(intervals: Iterable[tuple[float, float]], start: float, end: float) -> float:
    """The seconds of ``[start, end]`` the intervals cover, those that overlap counted once."""
    covered, reached = 0.0, start
    for since, until in sorted(intervals):
        begin, stop = max(since, reached), min(until, end)
        if stop > begin:
            covered += stop - begin
            reached = stop
    return covered
