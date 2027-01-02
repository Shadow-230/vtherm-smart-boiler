"""Diagnostics download, redacted: entity IDs are replaced by stable placeholders and the
gateway's identifiers hidden; what is not personal — service names, versions — stays readable.
An entry whose setup failed has no runtime data: its diagnostics give the options, its state and
the control state read from its store, redacted alike (review question 20)."""

from __future__ import annotations

import logging
import math
import re
from collections.abc import Mapping
from dataclasses import asdict
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from . import feature_manager
from .config_flow import picked_vt_thresholds
from .control_config import ControlOptions, comfort_correction_offered
from .coordinator import SmartBoilerCoordinator, async_read_control_state
from .core.curve import slope_of
from .core.guards import REWRITE_WINDOW_S
from .core.history import history_size
from .core.journal import Kind, entry_to_stored
from .core.off_hold import OffHold
from .core.outdoor_cutoff import CutoffState
from .core.parameters import ParameterKey, Source
from .core.relay import REWRITE_WINDOW_S as RELAY_REWRITE_WINDOW_S
from .core.starts import StartsLook, split_starts
from .core.why import why_to_stored, without_names
from .failed_reads import count_failed, failures_told, read_failed, read_worked
from .gateway_health import gateway_view, ignition_view
from .vtherm_link import read_zone_boiler_demand, vt_holds_valves

_LOGGER = logging.getLogger(__name__)

ENTITY_ID = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
# Identifiers of the user's devices (an MQTT node name often holds a MAC address).
REDACTED_KEYS = frozenset({"gateway_id", "mqtt_node", "mqtt_top"})
# I17.4: each guard's one rewrite after another controller — its name here, its key in the
# stored control state, and how long it is kept.
REWRITES = (
    ("setpoint", "rewritten_at", REWRITE_WINDOW_S),
    ("heating", "heating_rewritten_at", REWRITE_WINDOW_S),
    ("relay", "relay_rewritten_at", RELAY_REWRITE_WINDOW_S),
)


class _Redactor:
    """Replaces every entity ID with ``entity_N``, the same N for the same ID, and hides device
    identifiers. An entity ID is what Home Assistant knows as one, or what an option names as
    one; a service name or a version only looks like one and stays."""

    def __init__(self, hass: HomeAssistant, entities: frozenset[str] = frozenset()) -> None:
        self._hass = hass
        self._registry = er.async_get(hass)
        self._entities = entities
        self._names: dict[str, str] = {}

    def _is_entity(self, value: str) -> bool:
        """Home Assistant's registry first: a VT room is found there, its state never looked at
        (I12.11); an entity outside the registry by its state."""
        return bool(ENTITY_ID.match(value)) and (
            value in self._entities
            or self._registry.async_get(value) is not None
            or self._hass.states.get(value) is not None
        )

    def __call__(self, value: Any) -> Any:
        if isinstance(value, str) and self._is_entity(value):
            return self._names.setdefault(value, f"entity_{len(self._names) + 1}")
        if isinstance(value, Mapping):
            return {
                self(key): "**redacted**" if key in REDACTED_KEYS and item else self(item)
                for key, item in value.items()
            }
        if isinstance(value, list | tuple):
            return [self(item) for item in value]
        if isinstance(value, set | frozenset):  # a zone's active devices (I8.8b), in order
            return [self(item) for item in sorted(value, key=str)]
        return value


def _rewrites(stored: Mapping[str, Any], now: float) -> dict[str, Any]:
    """I17.4 (J4's O2): each guard's one rewrite after another controller, kept for its day
    across sessions and restarts (decision 6) — when it was used, from when the next is allowed
    and whether it is spent now; ``None`` where none is stored, or it cannot be read. Read only:
    a spent one is why another change steps aside at once."""
    found: dict[str, Any] = {}
    for name, key, window in REWRITES:
        used = stored.get(key)
        if isinstance(used, bool) or not isinstance(used, int | float) or not math.isfinite(used):
            found[name] = None
            continue
        found[name] = {
            "used_at": dt_util.utc_from_timestamp(used).isoformat(),
            "next_allowed_from": dt_util.utc_from_timestamp(used + window).isoformat(),
            "spent": now - used < window,
        }
    return found


def _outdoor_silence(coordinator: SmartBoilerCoordinator) -> dict[str, Any]:
    """W21: the last finding of the look at the outdoor sensor's silence (``None``: none judged
    now) and the watch it follows. Read only."""
    try:
        finding = coordinator.outdoor_finding
        told = {
            "finding": None if finding is None else asdict(finding),
            "watch": asdict(coordinator.link.safety_watch()),
        }
    except Exception:  # the diagnostics still answer, with what could be read
        text = "Could not read the outdoor sensor's watch for the diagnostics"
        read_failed(coordinator.hass, "diagnostics_outdoor_sensor", _LOGGER, text)
        return {"finding": None, "watch": None, "failed": True}
    read_worked(coordinator.hass, "diagnostics_outdoor_sensor")
    return told


def _valve_guard(coordinator: SmartBoilerCoordinator) -> dict[str, Any] | None:
    """W61: the limit of open valves — the settings as control reads them and what makes a stored
    value unusable (``None``: nothing), the guard's state at the last step (its status and since
    when, the sum of the openings, the sums a start needs and heating stops below, since when the
    sum is below the stop in a burn and since when everything is shut in it, the valves and relays
    it counts as closed because they cannot be read, the rooms it cannot serve, the relays on with
    since when; W66: the rooms whose mark "too small to heat alone" counts now, the sum without
    any mark, ``None`` where none counts; W67: the rooms near freezing that lift the limits now, and
    all the rooms near freezing), what the plugin holds back and whether that is known, whether VT's
    call would heat the rooms, whether anyone wants the heat a hold keeps back, the lock's alarm
    (what it names, by entity ID, and the figures it told; never a name) and who tells VT whether
    its boiler may heat (``boiler_decider``) with what VT's thresholds would say. Valves, relays and
    rooms by entity ID, for the redaction to replace.
    ``None`` without control. A part that cannot be read fails the section, never the file: it
    says ``failed`` (the decider's part, on its own)."""
    try:
        told = _read_valve_guard(coordinator)
    except Exception:  # the diagnostics still answer, with what could be read
        text = "Could not read the limit of open valves for the diagnostics"
        read_failed(coordinator.hass, "diagnostics_valve_guard", _LOGGER, text)
        return {"failed": True}
    read_worked(coordinator.hass, "diagnostics_valve_guard")
    return told


def _decider(coordinator: SmartBoilerCoordinator) -> dict[str, Any] | None:
    """W61: who tells VT whether its boiler may heat, and what VT's thresholds would say; the part
    says ``failed`` where it cannot be read."""
    decider = coordinator.boiler_decider
    if decider is None:
        return None
    try:
        told = {"state": decider.state.value, "would_call": decider.would_call}
    except Exception:  # the rest of the section is still given
        text = "Could not read VT's boiler decider for the diagnostics"
        read_failed(coordinator.hass, "diagnostics_decider", _LOGGER, text)
        return {"failed": True}
    read_worked(coordinator.hass, "diagnostics_decider")
    return told


def _guard_entities(coordinator: SmartBoilerCoordinator) -> frozenset[str]:
    """W61: every entity ID the guard's state and the lock name in the control status, which the
    dump of ``status`` carries as it is — also one that is gone altogether. Read from the two
    plain states, whatever part of the section may fail."""
    control = coordinator.control
    if control is None:
        return frozenset()
    guard, lock = control.status.guard, control.status.lock
    return _named_entities(None if guard is None else asdict(guard)) | _named_entities(
        None if lock is None else asdict(lock)
    )


def _read_valve_guard(coordinator: SmartBoilerCoordinator) -> dict[str, Any] | None:
    control = coordinator.control
    if control is None:
        return None
    status = control.status
    config = control.options.loop.control.valve_guard
    guard = status.guard
    lock = status.lock
    told, lifted = control.lock_told, control.limits_lifted_by
    return {
        "settings": None if config is None else asdict(config),
        "problem": control.options.valve_guard_problem,
        "state": None
        if guard is None
        else {
            "status": guard.status.value,
            "since": _moment(guard.since),
            "sum": guard.sum_pct,
            "start_above": guard.start,
            "stop_below": guard.stop,
            "below_since": _moment(guard.below_since),
            "shut_since": _moment(guard.shut_since),
            "started_at": _moment(guard.started_at),
            "all_read": guard.all_read,
            "not_known": list(guard.not_known),
            "locked_rooms": list(guard.lock_rooms),
            "relays_on": {device: _moment(since) for device, since in guard.relays_on},
            "small_rooms": list(guard.small_rooms),
            "all_pct": guard.all_pct,
            "limits_lifted_by": None if lifted is None else list(lifted),
            "near_freezing": list(control.near_freezing),
        },
        "held": None if status.held is None else status.held.value,
        "held_known": status.held_known,
        "may_start": status.may_start,
        "heat_wanted": status.heat_wanted,
        "lock": None
        if lock is None
        else {
            "rooms": list(lock.rooms),
            "valves": list(lock.devices),
            "circuits": list(lock.circuits),
            "sum": None if told is None else told.sum_pct,
            "limit": None if told is None else told.limit_pct,
            "frost": None if told is None else told.frost,
        },
        "decider": _decider(coordinator),
    }


def _least_pause(control: Any) -> dict[str, Any]:
    """W4: the least pause after heating. ``settings``: the option as control reads it (``None``
    off); ``problem``: whether a stored value cannot be used, so the pause is off; ``waits``:
    whether it runs now (``None`` while not known: before control's first step, after a failed
    one, while it waits for data); ``ends_at``: when it ends, ``None`` while it does not run."""
    option = control.options.loop.control.least_pause
    problem = control.options.least_pause_problem
    status = control.status
    until = status.pause_until
    usable = option is not None and option.on and not problem
    return {
        "settings": None if option is None else asdict(option),
        "problem": problem,
        "waits": (None if not status.held_known else until is not None) if usable else False,
        "ends_at": _moment(until),
    }


def _valve_hold(coordinator: SmartBoilerCoordinator) -> dict[str, Any] | None:
    """W9: the last valves held open until the boiler's pump stops. ``on``: the option as control
    reads it; ``vt_lets``: whether the running VT lets a valve be held; ``valves``: each valve with
    a note — held, being closed or left by an earlier run —, its room, since when, why it is being
    closed and whether it did not close in time; ``shut_by_us``: each valve read closed after a
    late writing of the plugin's, though VT had opened it. Valves and rooms by entity ID, for the
    redaction to replace; never a name. ``None`` without control. A part that cannot be read fails
    the section, never the file: it says ``failed``."""
    control = coordinator.control
    if control is None:
        return None
    try:
        shown = coordinator.valve_writer.shown
        told = {
            "on": control.options.loop.control.hold_last_valves,
            "vt_lets": vt_holds_valves(coordinator.hass),
            "valves": [
                {
                    "room": held.room_id,
                    "valve": held.valve,
                    "state": held.state,
                    "since": _moment(held.since),
                    "cause": None if held.cause is None else held.cause.value,
                    "did_not_close": held.stuck,
                }
                for held in shown.valves
            ],
            "shut_by_us": [{"room": room, "valve": valve} for room, valve in shown.shut_by_us],
            # W68: why VT closed a valve itself, the last time for each.
            "not_held": [
                {
                    "room": kept.room_id,
                    "valve": kept.valve,
                    "cause": kept.cause.value,
                    "at": _moment(kept.at),
                }
                for kept in coordinator.valve_writer.not_held
            ],
        }
    except Exception:  # the diagnostics still answer, with what could be read
        text = "Could not read the valves held open for the diagnostics"
        read_failed(coordinator.hass, "diagnostics_held_valves", _LOGGER, text)
        return {"failed": True}
    read_worked(coordinator.hass, "diagnostics_held_valves")
    return told


def _held_entities(coordinator: SmartBoilerCoordinator) -> frozenset[str]:
    """W9: every valve and room the control status names as held open, which the dump of
    ``status`` carries as it is — also one that is gone altogether; W68: those not held open too."""
    control = coordinator.control
    if control is None:
        return frozenset()
    try:
        not_held = {
            entity
            for kept in coordinator.valve_writer.not_held
            for entity in (kept.room_id, kept.valve)
        }
    except Exception:  # then "valve_hold" failed too and names none of them
        count_failed(coordinator.hass, "diagnostics_held_valves")
        _LOGGER.debug("Could not read the valves not held open for the diagnostics", exc_info=True)
        not_held = set()
    return _named_entities(asdict(control.status.held_valves)) | not_held


def _control(
    coordinator: SmartBoilerCoordinator,
    valve_guard: dict[str, Any] | None,
    valve_hold: dict[str, Any] | None,
) -> dict[str, Any] | None:
    control = coordinator.control
    if control is None:
        return None
    status = control.status
    stored = control.stored()
    return {
        "enabled": control.enabled,
        "allowed_services": sorted(f"{d}.{s}" for d, s in control.allowed_services),
        "status": asdict(status)
        | {
            "alarms": sorted(a.value for a in status.alarms),
            "unknown_alarms": sorted(a.value for a in status.unknown_alarms),
        },
        # The value the session learned (P-38), in K; the status carries it too.
        "comfort_correction": status.correction,
        # I22 (the owner's decision of 2026-12-08): whether it can be switched on in this
        # version (not) and whether control runs it — off where not offered, whatever is stored.
        "comfort_correction_offered": comfort_correction_offered(),
        "comfort_correction_on": control.options.loop.control.comfort_correction,
        # W55: the setpoint's fall after a warmer circuit, K a minute, as control reads it; None:
        # the ramp's rate, empty or where the setting does not apply.
        "fall_k_per_min": control.options.loop.control.fall_k_per_min,
        # W33: the outdoor cut-off — the option as control reads it, and its state with the value
        # it read (``status.cutoff`` above has the same state, its times as timestamps).
        "outdoor_cutoff": _cutoff(control.options, status.cutoff, status.cutoff_holds),
        # W61: the limit of open valves, and who tells VT's central boiler whether it may heat.
        "valve_guard": valve_guard,
        # W4: the least pause after heating — the option as control reads it, what makes a stored
        # value unusable, whether it runs now and until when (``status.pause_until`` above has
        # the same end as a timestamp).
        "least_pause": _least_pause(control),
        # W9: the last valves held open until the boiler's pump stops (``status.held_valves`` above
        # has the same as of control's last step).
        "valve_hold": valve_hold,
        "stored": stored,
        "rewrites": _rewrites(stored, dt_util.utcnow().timestamp()),
        # W32 (Q2): whether this connection may probe the boiler's setpoint; the day's probes, a
        # probe's value the boiler may still hold and what is shown now are in "stored", "status".
        "setpoint_probe_allowed": control.options.loop.setpoint_guard.probe,
        "vt_off_hold": _off_hold(control.off_hold),
        "mixing": _mixing(control.options),
        "own_water": _own_water(control.options),
        **_second(control.options),
    }


def _second(options: ControlOptions) -> dict[str, Any]:
    """W32 (R6.3): the circuit the boiler mixes itself, as control reads it — through what it is
    set, its entities, its highest water and whether its pump command carries the water; nothing
    without one. What it does now is the status's ``second_circuit``, its hold in ``stored``."""
    return {} if options.second is None else {"second_circuit": asdict(options.second)}


def _cutoff(options: ControlOptions, state: CutoffState | None, holds: bool) -> dict[str, Any]:
    """W33: the outdoor cut-off — whether it is on, the threshold and the band as control reads
    them, what makes a stored value unusable (``None``: nothing), its status now, since when,
    whether control holds heating off by it now (``ControlStatus.cutoff_holds``, the rule the
    binary sensor and the history read) or it would hold while control does not, and the outdoor
    value it read with its source and when that source last reported. Before control's first
    step its state is not known yet: those fields are empty. Nothing personal: no entity is
    named."""
    config = options.loop.control.outdoor_cutoff
    setting = {
        "on": config is not None and config.on,
        "threshold": None if config is None else config.threshold,
        "band": None if config is None else config.band,
        # The problem as the stored options were parsed: the repair issue and the log name it.
        "problem": options.outdoor_cutoff_problem,
    }
    if state is None:
        return setting | {
            "status": None,
            "holding": None,
            "would_hold": None,
            "since": None,
            "outdoor": None,
            "source": None,
            "reported_at": None,
        }
    return setting | {
        "status": state.status.value,
        "holding": holds,
        "would_hold": state.holding and not holds,
        "since": _moment(state.since),
        "outdoor": state.value,
        "source": None if state.source is None else state.source.value,
        "reported_at": _moment(state.reported_at),
    }


def _moment(t: float | None) -> str | None:
    """A Unix time as ISO 8601; ``None`` for none and for one that is no moment (NaN, ±inf)."""
    if t is None:
        return None
    try:
        return dt_util.utc_from_timestamp(t).isoformat()
    except ValueError, OverflowError, OSError:
        return None


def _mixing(options: ControlOptions) -> list[dict[str, Any]]:
    """I28.5: each circuit behind a mixing valve the plugin runs, as control reads it — its
    maximum, what its water follows (the fixed temperature, or its curve's slope and shift),
    its drive and entities, whether its settings are complete and its floor's limiter is
    confirmed; its excess, added for the boiler's water. Its state now is the status's
    ``mixing``."""
    driven = {m.circuit_id: m for m in options.loop.control.mixing}
    found: list[dict[str, Any]] = []
    for item in options.mixing:
        circuit = driven.get(item.circuit_id)
        curve = None if circuit is None else circuit.curve
        found.append(
            {
                "circuit": item.circuit_id,
                "drive": None if item.drive is None else item.drive.value,
                "sensor": item.sensor,
                "entity": item.entity,
                "complete": item.complete,
                "limiter_missing": item.limiter_missing,
                "maximum": None if circuit is None else circuit.maximum,
                "target_mode": None if circuit is None else circuit.target_mode.value,
                "fixed": None if circuit is None else circuit.fixed,
                "slope": None if curve is None else round(slope_of(curve), 2),
                "shift": None if curve is None else curve.offset,
                "excess_k": None if circuit is None else circuit.excess,
            }
        )
    return found


def _own_water(options: ControlOptions) -> list[dict[str, Any]]:
    """W32: each other group with an answer of its own about its water, as control reads it — a
    circuit's, or the floor rooms' of a straight one (``<circuit>:floor``): what it follows with
    its values, its mixer, its highest water and the excess added for the boiler's water."""
    return [
        {
            "group": group.group_id,
            "choice": group.choice.value,
            "fixed": group.fixed,
            "slope": None if group.curve is None else round(slope_of(group.curve), 2),
            "shift": None if group.curve is None else group.curve.offset,
            "mixer": group.mixer.value,
            "highest": group.highest,
            "excess_k": group.excess if group.takes_excess else None,
        }
        for group in options.loop.control.own_water
    ]


def _off_hold(hold: OffHold) -> dict[str, Any]:
    """I26.2: the hold of VT's "off" in force, its rule, the length it moves toward and when it
    last moved; and what the last working-out found — the samples (VT's offs at which heat
    flowed), the returns among them and their share, the returns' 80th percentile, and VT's
    delay they were told with (``None``: not known, nothing told)."""
    found = hold.evidence
    return {
        "hold_s": hold.hold_s,
        "source": hold.source.value,
        "target_s": hold.target_s,
        "moved_at": None
        if hold.moved_at is None
        else dt_util.utc_from_timestamp(hold.moved_at).isoformat(),
        "samples": found.samples,
        "returns": found.returns,
        "share": None if found.share is None else round(found.share, 3),
        "returns_percentile_s": found.percentile_s,
        "vt_activation_delay_s": found.delay_s,
    }


def _zones_call(coordinator: SmartBoilerCoordinator, entry: ConfigEntry) -> dict[str, Any] | None:
    picked = picked_vt_thresholds(entry.options)
    if picked is None:
        return None
    thresholds, views = coordinator.zones_call(picked, dt_util.utcnow().timestamp())
    marked = coordinator.small_rooms
    return {
        "thresholds": asdict(thresholds),
        "activation_delay_s": coordinator.link.activation_delay(),  # left out of each wait
        "zones": {
            view.zone_id: {
                "call": asdict(view.call),
                # W66: the user's mark "too small to heat alone" holds; ``call`` stays VT's own.
                "marked": view.zone_id in marked,
                "day": None if view.day is None else asdict(view.day),
                "week": None if view.week is None else asdict(view.week),
            }
            for view in views
        },
    }


def _starts(look: StartsLook | None) -> dict[str, Any] | None:
    """I16.4: the window's starts — each with its trigger and what is kept of it, its rooms by
    their zones only — split, with their likely cause; ``None`` while not raised."""
    if look is None:
        return None
    return {
        "window_s": look.window_s,
        "cause": None if look.cause is None else look.cause.value,
        "split": look.split.to_dict(),
        "starts": [asdict(start) for start in look.starts],
    }


def _whys(coordinator: SmartBoilerCoordinator) -> dict[str, Any]:
    """I16.2: the last evidence the journal keeps of each kind of event — when it came on, what
    it found and why — its rooms by their zones only, as everywhere here."""
    journal = coordinator.journal
    found: dict[str, Any] = {}
    for entry in reversed(journal.entries if journal is not None else ()):
        subject = entry.subject
        # I20.5: a change of finding is an entry of its own, with its own evidence.
        raised = entry.kind in (Kind.ALARM_ON, Kind.ALARM_CHANGED)
        if not raised or entry.why is None or subject is None:
            continue
        found.setdefault(
            subject,
            {"at": entry.at, "reasons": list(entry.reasons)}
            | why_to_stored(without_names(entry.why)),
        )
    return found


def _settings_saves(coordinator: SmartBoilerCoordinator) -> list[dict[str, Any]]:
    """I22.19: each settings save the journal keeps, oldest first, with each field it changed
    before → after — entities replaced as everywhere here (a renamed one's old ID too), the
    gateway's identifiers hidden; the MQTT top topic and node are never kept."""
    journal = coordinator.journal
    saves: list[dict[str, Any]] = []
    for entry in journal.entries if journal is not None else ():
        if entry.kind is not Kind.SETTINGS:
            continue
        stored = entry_to_stored(entry)
        for change in stored.get("changes", ()):
            if change["field"].rsplit(".", 1)[-1] not in REDACTED_KEYS:
                continue
            for side in ("before", "after"):
                if change[side] is not None:
                    change[side] = "**redacted**"
        stored.pop("user", None)  # a Home Assistant user's ID never leaves in the download
        saves.append(stored)
    return saves


def _building_resets(coordinator: SmartBoilerCoordinator) -> list[dict[str, Any]]:
    """W34: each reset of a measured building value and each undo the journal keeps, oldest
    first — when, which value, what it was — with ``by_person`` where a person pressed, never the
    Home Assistant user's ID or name."""
    journal = coordinator.journal
    found: list[dict[str, Any]] = []
    for entry in journal.entries if journal is not None else ():
        if entry.kind not in (Kind.BUILDING_RESET, Kind.BUILDING_RESTORED):
            continue
        stored = entry_to_stored(entry)
        stored["by_person"] = stored.pop("user", None) is not None
        found.append(stored)
    return found


def _changed_entities(saves: list[dict[str, Any]]) -> frozenset[str]:
    """Every entity ID the saves' values name, also one renamed or removed since — never a
    field's name, which only looks like one."""
    values = [
        change[side]
        for save in saves
        for change in save.get("changes", ())
        for side in ("before", "after")
    ]
    return _named_entities(values)


def _parameters(coordinator: SmartBoilerCoordinator) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key in ParameterKey:
        parameter = coordinator.parameters.get(key)
        estimates = {
            source.value: {"value": e.value, "confidence": e.confidence}
            for source in Source
            if (e := parameter.estimate(source)) is not None
        }
        if estimates:
            effective = parameter.effective()
            result[key.value] = {
                "effective": None if effective is None else effective.value,
                "sources": estimates,
            }
    return result


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    coordinator = getattr(entry, "runtime_data", None)
    if not isinstance(coordinator, SmartBoilerCoordinator):
        return await _async_not_running(hass, entry)
    data = coordinator.data
    # Every entity the options name — and those the stored control state names, such as the
    # options the boiler was taken with — also one that is away now (P-30).
    unit = coordinator.control or coordinator.hand_back_unit
    stored = unit.stored() if unit is not None else coordinator.stored_control
    saves = _settings_saves(coordinator)  # I22.19
    # W21: the outdoor sensors and rooms the alarm's watch and finding name are hidden wherever
    # they stand in the file, also one that is gone altogether — deleted, renamed, a template that
    # no longer loads — which the registry and the states no longer know.
    silence = _outdoor_silence(coordinator)
    # W61: the valves, relays and rooms the limit of open valves names, and its status' copy of
    # them, are hidden wherever they stand, also one that is gone altogether — a valve that is
    # not read is often that.
    valves = _valve_guard(coordinator)
    hold = _valve_hold(coordinator)  # W9: likewise
    redact = _Redactor(
        hass,
        _named_entities(entry.options)
        | _named_entities(stored)
        | _changed_entities(saves)
        | _named_entities(silence)
        | _named_entities(valves)
        | _guard_entities(coordinator)
        | _named_entities(hold)
        | _held_entities(coordinator),
    )
    analysis = data.analysis
    summary: dict[str, Any] | None = None
    if analysis is not None:
        week, day = analysis.week, analysis.day
        summary = {
            "at": analysis.at,
            "failing": coordinator.analysis_failing,  # its last run failed (PB-18)
            "diagnosis": analysis.diagnosis.diagnosis.value,
            "reasons": [asdict(reason) for reason in analysis.diagnosis.reasons],
            "days_under_control": analysis.diagnosis.days_under_control,
            "burn_split_guessed": analysis.diagnosis.burn_split_guessed,
            # I20.2: the burner's breaks of the history kept by cause and outdoor band.
            "breaks": None
            if analysis.diagnosis.breaks is None
            else analysis.diagnosis.breaks.to_dict(),
            "day": {
                "heating": asdict(day.heating),
                "dhw": asdict(day.dhw),
                "condensing": None if day.condensing is None else asdict(day.condensing),
            },
            "week": {
                "heating": asdict(week.heating),
                "degree_days": None if week.degree_days is None else asdict(week.degree_days),
                "gas_per_degree_day": week.gas_per_degree_day,
                "other_gas": week.other_gas,
                "load_below_min": None
                if week.load_below_min is None
                else asdict(week.load_below_min),
                "by_outdoor": {str(low): asdict(stats) for low, stats in week.by_outdoor.items()},
            },
            "trends": {kind.value: asdict(alarm) for kind, alarm in analysis.trends.items()},
            "fit": None if analysis.fit is None else asdict(analysis.fit),
            # I16.4: the last day's heating starts by trigger, as the analysis classed them.
            "starts_by_trigger": split_starts(
                analysis.starts, coordinator.config.monitor.monitor.short_burn_s
            ).to_dict(),
        }
    document: dict[str, Any] = redact(
        {
            # I14.13: the plugin's own record, whatever Home Assistant shows: every temperature
            # in °C, every difference in degrees Celsius.
            "units": {"plugin": "°C", "home_assistant": hass.config.units.temperature_unit},
            "options": dict(entry.options),
            "capabilities": asdict(data.capabilities),
            "vt_feature_manager": _feature_manager(hass),
            # I12.11: the rooms — the thermostats VT hands over and its central boiler counts —
            # and those it hands over and does not count.
            "rooms": coordinator.link.rooms(),
            "thermostats_not_counted": coordinator.link.not_counted(),
            "monitoring_since": data.monitoring_since,
            # P-95: when the plugin was not running, unknown in what is read back.
            "downtimes": [[since, until] for since, until in coordinator.down],
            # W29: how often the boiler's interface restarted, as the page's card has it.
            "gateway_health": gateway_view(hass, coordinator, dt_util.utcnow().timestamp()),
            # W29.8: the boiler's own counts of failed ignitions and flame losses, likewise.
            "ignition_health": ignition_view(hass, coordinator, dt_util.utcnow().timestamp()),
            "history_samples": {
                signal.value: len(series) for signal, series in coordinator.history.signals.items()
            }
            | {
                "weather": len(coordinator.history.weather),
                # I14.19: what the history holds in all, the rooms with it.
                "rooms": sum(
                    len(series)
                    for zone in coordinator.history.zones.values()
                    for series in zone.series()
                ),
                "total": history_size(coordinator.history),
            },
            # What the start-up read: the history's copy used or why not, the recorder's rows per
            # entity, the samples kept and how long it took (``None`` until it is done).
            "history_start": coordinator.start_read,
            "signals": {s.value: asdict(h) for s, h in data.health.items()},
            # Y4: by what the configuration gives (the entities follow it), and by what is
            # known now (the "Features" sensor).
            "features": {f.value: asdict(state) for f, state in data.features.items()},
            "features_now": {f.value: asdict(state) for f, state in data.features_now.items()},
            "parameters": _parameters(coordinator),
            # G11: the long burn now, and the counts kept for 0.4's tuning.
            "long_run": {
                "found": None
                if coordinator.long_run.found is None
                else coordinator.long_run.found.value,
                "rooms": list(coordinator.long_run.rooms_named),
                # I16.1: the rooms perhaps cooled by a neighbour's window, the windows pausing.
                "neighbour_window": list(coordinator.long_run.neighbour_window),
                "paused_by": list(coordinator.long_run.paused_by),
                "burning_s": coordinator.long_run.burning_s,
                "kept": dict(coordinator.long_run_totals),
            },
            # I16.2: the last evidence of each kind of event the journal keeps.
            "why": _whys(coordinator),
            # I22.19: each settings save the journal keeps, with what it changed.
            "settings_saves": saves,
            # I16.4: while frequent starts are raised, the starts of their window by trigger.
            "frequent_starts": _starts(data.starts),
            # P-90: where the user reset a measured building value, the moment it happened.
            "fit_since": {key.value: at for key, at in coordinator.fit_since.items()},
            # W34: how each reset can be undone (the moment before it), the early values shown
            # only, and the resets and undos the journal keeps.
            "fit_undo": {
                key.value: {"at": undo.at, "before": undo.before}
                for key, undo in coordinator.fit_undo.items()
            },
            "early": {key.value: asdict(early) for key, early in coordinator.early.items()},
            "building_resets": _building_resets(coordinator),
            "zones": {
                zone_id: {
                    "circuits": list(view.circuit_ids),
                    "state": asdict(view.state),
                    "heat": asdict(view.heat),
                }
                for zone_id, view in data.zones.items()
            },
            # I16.3: VT's thresholds as read now, and each room's answer — can it call the
            # boiler by itself — with its wait at full demand; ``None`` without control.
            "zones_call": _zones_call(coordinator, entry),
            # What Zone Boiler Demand says of the boiler, where it is set up; no zone is named.
            "zone_boiler_demand": None
            if (demand := read_zone_boiler_demand(hass)) is None
            else asdict(demand),
            "critical": {cid: asdict(c) for cid, c in data.critical.items()},
            "alarms": {kind.value: asdict(alarm) for kind, alarm in data.alarms.items()},
            # W21: what the outdoor sensor's alarm judged by — the rooms that count, those VT has
            # cut, their sensors — and the watch it follows: VT's last "start" for each room and
            # since when each sensor has been gone.
            "outdoor_silence": silence,
            "analysis": summary,
            "control": _control(coordinator, valves, hold),
            "forecasts": {
                "snapshots": data.forecast_snapshots,
                "unsupported": sorted(k.value for k in coordinator.forecasts.unsupported)
                if coordinator.forecasts is not None
                else [],
            },
        }
    )
    # W68: what could not be read in this run, this file's own sections among it. Codes, classes of
    # errors and the plugin's own lines: nothing to hide in it.
    return document | {"read_failures": failures_told(hass)}


async def _async_not_running(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    """Question 20: an entry without runtime data — its setup failed, or it is not loaded —
    gives its options, its state and the control state its store holds, all redacted."""
    try:
        read = await async_read_control_state(hass, entry.entry_id, entry.options)
    except Exception:  # the diagnostics still answer, with what could be read
        text = "Could not read the stored control state for the diagnostics"
        read_failed(hass, "diagnostics_control_state", _LOGGER, text)
        state: dict[str, Any] = {}
        readable = False
    else:
        state, readable = dict(read.state), read.readable
        read_worked(hass, "diagnostics_control_state")
    redact = _Redactor(hass, _named_entities(entry.options) | _named_entities(state))
    document: dict[str, Any] = redact(
        {
            "options": dict(entry.options),
            "state": entry.state.value,
            "control_state": state,
            "control_readable": readable,
            "rewrites": _rewrites(state, dt_util.utcnow().timestamp()),
        }
    )
    return document | {"read_failures": failures_told(hass)}


def _feature_manager(hass: HomeAssistant) -> dict[str, Any]:
    registration = feature_manager.registration(hass)
    if registration is None:
        return {"state": None}
    return {"state": registration.state.value, "registered_at": registration.registered_at}


def _named_entities(value: Any) -> frozenset[str]:
    """Every entity ID the options name — also one that is away now — in any mapping, its keys
    too (a control state stored by an earlier version keys zones by their IDs): the entry's options
    are a read-only mapping (P-30)."""
    if isinstance(value, str):
        return frozenset({value}) if ENTITY_ID.match(value) else frozenset()
    if isinstance(value, Mapping):
        value = [*value.keys(), *value.values()]
    if isinstance(value, list | tuple):
        return frozenset().union(*(_named_entities(item) for item in value))
    return frozenset()
