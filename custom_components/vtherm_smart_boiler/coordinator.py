"""The coordinator: follows the mapped entities, keeps a rolling history and computes what the
plugin's entities publish.

Two paths. The quick one runs on state changes (debounced) and every 30 s: current readings,
signal check, hot water, the heat each zone gets, critical zones,
current alarms. The analysis runs every few minutes on a copy of the history, off the event loop:
summaries, diagnosis, trend warnings, report, outdoor check and building fit. After a restart the
boiler's signals and the helper VT's central boiler switches are rebuilt from the recorder, which
keeps these states anyway; never VT's climates (I12.7b). The rooms' history is the plugin's own:
each room as read through ``vtherm_api`` at every refresh and control step, changes only, kept
``HISTORY_DAYS`` in the rooms' store — written half an hour after a change and at a clean stop,
read back at the start, unknown from its last write on. The entry's own store holds only small
things: the monitoring start, measured parameters and when
the user reset one, the day summaries, a copy of when the plugin was down and a copy of the
control state (P-116). A small store of its own, the last-run record, keeps when the plugin last
ran — written every ten minutes and at a clean stop, so the entry's store is written only when
its own data changes: the time the plugin was down — a stop, a crash, a reload — is unknown in
what is read back (P-95). The control state goes into the history as well, live from the
control unit and back from the recorder's copy of its sensor, so each day knows its time under
control (P-96).

With the analysis it judges the lowest water temperature's evidence and shows a suggestion,
never applied (X6, decision 2); the quick path shows what the wall thermostat on a gateway keeps
after a hand-back. Each has its repair issue, raised here.

The building model's measured values — the heat loss and the heating threshold — feed the
monitor only; control never reads them (review question 11). Each can be reset by the user: the
measured value is forgotten and fitted again from the days that start after the reset only,
without touching the options — no reload, no hand-back (P-90); the reset can be undone while a
day from before it is kept, and goes into the journal (W34). Beside each, an early value from
the third heating day on is shown only — never a parameter, never read by control. The
installation's warnings (a
circuit without zones, underfloor heating on an unmixed circuit without a maximum) are shown as
repair issues (P-94).

Every feature is checked by what the configuration gives — which entities are created — by that
and the zones' valves as they report — which of them are available — and by what is known now,
which the "Features" sensor shows, each feature available, degraded or inactive with what it
lacks (the missing-data rule, Y4).

Y1's notifications are raised here too, control or not: "add water" below the threshold the user
took from the boiler's manual, high pressure and hot flue gas at their alarm level held five
minutes, the pressure trend's "risk of a leak", and the boiler's own fault — repair issues, each
saying what to do, closing after an hour of known readings in the normal range (the fault's when
it clears). An alarm that cannot judge holds its state for an hour, then shows unknown (S-16).

The control state — whether the boiler may hold a value of ours, an owed hand-back, latches —
lives in a store of its own, written at once and atomically; the entry's store keeps a copy.
One function reads it for every place that asks (``async_read_control_state``): a state that
cannot be read counts as "the plugin held the boiler" wherever control is configured. Home
Assistant's store logs a write that fails and goes on; the control store notes each write's
outcome, so a failed one is known (``control_store_failing``, ``control_store_failures``) and
control does not take the boiler until the store has written for a while without one (PB-16).
"""

from __future__ import annotations

import asyncio
import copy
import logging
import math
import time as monotonic_clock
import uuid
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, time, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import (
    CALLBACK_TYPE,
    CoreState,
    Event,
    EventStateChangedData,
    HassJob,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import const, feature_manager
from .advice import (
    DHW_SPLIT,
    EMPTY_CIRCUIT,
    ESPHOME_REPEATS,
    FLOW_RETURN_SWAPPED,
    LOWEST_WATER,
    LOWEST_WATER_MAIN_CURVE,
    NOT_COUNTED,
    OUTDOOR_INDOOR,
    OUTDOOR_INDOOR_WEATHER,
    POWER_LIMIT,
    ROOM_CANNOT_CALL,
    ZONE_CYCLE_SHORT,
    AdviceIssues,
    create_lasting_issue,
    empty_circuit_issue_id,
    empty_circuit_issue_ids,
    in_registry,
    room_key,
    room_of_key,
)
from .config import EntryConfig
from .config_flow import picked_vt_thresholds
from .const import (
    ALIVE_STORE_VERSION,
    CONTROL_STORE_MARKER,
    CONTROL_STORE_VERSION,
    DOMAIN,
    FORECAST_SECONDS,
    HISTORY_DAYS,
    HISTORY_STORE_VERSION,
    REFRESH_COOLDOWN_SECONDS,
    ROOMS_STORE_VERSION,
    SETUP_LEFT,
    STORAGE_VERSION,
    SUMMARY_SECONDS,
    TICK_SECONDS,
    UNREADABLE_ISSUE,
    alive_store_key,
    assumed_owed_state,
    control_state_owed,
    control_store_key,
    has_control_section,
    history_store_key,
    main_store_key,
    owes_hand_back,
    rooms_store_key,
    stored_flag,
)
from .control_config import (
    ControlOptions,
    Topology,
    WritePath,
    comfort_correction_offered,
    floor_group,
    readings_for,
    wall_thermostat_applies,
    with_rooms_curve,
)
from .core.advice import Advice
from .core.alarms import (
    CIRCUIT_NOT_MEASURED,
    HELD,
    SUSTAINED_S,
    UNKNOWN_HOLD_S,
    UNKNOWN_INPUT,
    Alarm,
    AlarmKind,
    Level,
    Notice,
    banded_alarm,
    circuit_flow,
    circuit_too_hot,
    fault_counts,
    fault_holds,
    follow_fault,
    follow_notice,
    frequent_starts,
    low_flow,
    outdoor_silent,
    pressure_alarms,
    settle,
    starts_limit,
    unstable_ignition,
)
from .core.analysis import Analysis, analyse
from .core.building import EarlyValue, heating_days, trusted, trusted_load_model
from .core.circuit_requests import OtherAutomation, circuits_passing
from .core.comfort_rules import heating_starts
from .core.controller import (
    ControlMode,
    HeldReason,
    OutageWindow,
    Reason,
    circuit_group,
    follow_outage,
    house_waters,
    is_short,
    water_given,
)
from .core.critical_zone import (
    CriticalZone,
    RoomReadings,
    WindowHold,
    critical_zone,
    follow_window,
    keep_readings,
)
from .core.daily import (
    DAY_MARGIN_S,
    KEEP_DAYS,
    RESUMMARISE_DAYS,
    DaySummary,
    days_to_summarise,
    impossible,
    keep_known_control,
    settings_key,
    summarize_day,
    with_water_bands,
)
from .core.dhw_check import check_dhw_split
from .core.diagnosis import LoadBasis
from .core.freshness import Rhythm, automatic_limit, observe, signal_limit
from .core.heat import Heat, heat_available, heat_through_any
from .core.history import (
    KEPT_BACK,
    History,
    HoldKind,
    UnitsSeen,
    ZoneSeries,
    hold_kind,
    rooms_from_stored,
    rooms_to_stored,
    water_from_stored,
    water_to_stored,
    with_downtime,
)
from .core.history_store import FORMAT as HISTORY_FORMAT
from .core.history_store import HELD as HOLDS
from .core.history_store import (
    OUTDOOR_CUTOFF,
    Kind,
    gap_start,
    history_from_named,
    history_from_stored,
    history_to_stored,
    known_again_from,
    named_series,
    recorder_covers,
    seeded_history,
)
from .core.installation import (
    CircuitControl,
    EmitterType,
    HeatSource,
    Installation,
    IssueCode,
    Severity,
)
from .core.interface_restart import (  # W29
    RestartCount,
    count_for,
    count_from_stored,
    count_restart,
    count_to_stored,
    moments_from_stored,  # I22.19
    tidy_count,
)
from .core.interface_restart import kept as kept_restarts  # I22.19
from .core.long_run import (
    HOLDING_K,
    LongRun,
    LongRunClass,
    RoomLook,
    asks_for_heat,
    follow_long_run,
    long_run_why,
    tally,
)
from .core.lowest_water import (
    WALL_THERMOSTAT_LOW,
    IssueOutcome,
    LowestWaterSuggestion,
    SetpointSource,
    SuggestionContext,
    WallFallback,
    WallWarning,
    WaterSetBy,
    entered_min_power,
    estimate_from_power,
    issue_outcome,
    suggest_lowest_water,
    wall_issue_due,
    wall_thermostat_fallback,
    wall_warning_since,
)
from .core.metrics import CH_KINDS, cycle_advice_for
from .core.monitor import MonitorOptions
from .core.off_hold import OffHold
from .core.parameters import Estimate, ParameterKey, ParameterSet, Source
from .core.plausibility import (
    HEATING_BASE_C,
    HEATING_CALL_S,
    INDOOR_WINDOW_S,
    ROOMS_BAND_K,
    SWAP_MARGIN_K,
    SWAP_STRETCH_S,
    WEATHER_DEVIATION_K,
    indoor_gone,
    indoor_warned,
    swap_gone,
    swap_warned,
)
from .core.quiet_thermometer import MINUTE, quiet_rooms
from .core.readings import BoilerSnapshot, ZoneState
from .core.series import Series, known_duration
from .core.signal_check import (
    FAULT_SIGNALS,
    ControlKind,
    Feature,
    FeatureState,
    OutdoorCheck,
    SignalHealth,
    SignalStatus,
    check_signals,
    features,
    link_connected,
)
from .core.signals import SIGNAL_SPECS, GatewayOutdoor, Signal, SignalKind, history_band
from .core.starts import (
    BoilerLoad,
    StartsLook,
    VtSetup,
    alarm_window,
    look_at_starts,
    starts_why,
    without_thresholds,
)
from .core.stops import StopsLook, keep_calling_why, look_at_stops, rest_period_s
from .core.stuck_draw import STUCK_DRAW_S, DrawHistory, DrawSeen, judge_draw, still_warned
from .core.stuck_request import STUCK_REQUEST_S, request_stuck
from .core.supply import circuit_return, circuit_supply
from .core.valve_guard import GuardStatus
from .core.vt_safety import OutdoorSilence
from .core.water import direct_cap
from .core.water_bands import WaterBands
from .core.water_source import DEVICE_WATER, MAIN_GROUP, ONE_WATER, HouseWaters
from .core.why import MAIN_CURVE, Row, Why
from .core.zone_call import (
    CallAnswer,
    CannotCallRoom,
    VtThresholds,
    ZoneCallView,
    ZoneLoad,
    cannot_call_room,
    rooms_cannot_call,
    zone_call,
)
from .core.zone_call import zones_call as judge_zones
from .core.zone_watch import ZoneWatch, follow_zones, no_zone_issue_due, silent_rooms
from .failed_reads import count_failed, read_failed, read_worked
from .forecasts import ForecastRecorder
from .transport.entities import (
    EntityTransport,
    gateway_signals,
    read_on_off,
    read_temperature,
    read_way_open,
    read_weather_temperature,
    reading_from_state,
    unitless,
    weather_from_state,
)
from .transport.mqtt_reports import MqttReports, mqtt_signals, report_topics
from .units import (
    format_difference,
    format_temperature,
    number_text,
    parse_binary,
    system_unit,
    to_shown,
)
from .valve_writer import HoldEvent, ValveWriter
from .vtherm_link import (
    ThermostatRole,
    VtCapabilities,
    VThermLink,
    ZoneAlgorithm,
    holds_thermostats,
    read_vt_thresholds,
    zone_boiler_demand_set_up,
)

if TYPE_CHECKING:
    from .boiler_decider import BoilerDecider
    from .control import ControlStatus, ControlUnit
    from .heat_now_return import HeatNowReturn
    from .hot_water_request import HotWaterRequest
    from .journal import Journal

_LOGGER = logging.getLogger(__name__)
HOUR = 3600.0
DAY = 86400.0
# Decision 3: every configured zone unknown for ten minutes — a repair issue in every mode, the
# monitor only included; its text follows what control does then (translation keys
# ``no_zone_known_off``, ``_handed_back``, ``_monitor``). I24.2, live state: what control does
# while no zone answers now.
NO_ZONE_KNOWN_ISSUE = "no_zone_known"
# W32, Q1: rooms VT counts but gives nothing of for ten minutes while another room is known: one
# warning naming them, for information only. I24.2, live state.
ROOMS_SILENT_ISSUE = "rooms_silent"
# W21: VT gets nothing new from the outdoor sensor — its alarm's repair issue, written while the
# alarm is on (``core.vt_safety``): one for all outdoor sensors, a warning, not fixable, for
# information only. I24.2, live state: it follows the alarm now and goes with the run.
VT_OUTDOOR_SILENT_ISSUE = "vt_outdoor_silent"
# What it says while nothing is known of what raised it (the alarm held through a failed look).
_OUTDOOR_SILENT_DEFAULTS = {"entity": "–", "since": "–", "rooms": "–"}
# X6: the wall thermostat on a gateway would keep the house cool after a hand-back (``_unknown``:
# it reports no setpoint); the lowest water temperature's suggestion (``_boiler``: worded for the
# device that sets the water). Warnings, not fixable. I24.2, live state: the wall thermostat's
# setpoint signal as it reads now.
WALL_ISSUE = "wall_thermostat_fallback"
# I6 (decision 9): an ESPHome sensor never seen repeating an unchanged value in the run's first
# six hours — its force_update is likely off, so a steady value cannot be told from a frozen one.
# T8: the platform and the six hours come from the connection's readings (its device file's
# ``readings.repeat_warning``). I24.2, advice: a check of the device's set-up; it lasts.
ESPHOME_REPEATS_ISSUE = ESPHOME_REPEATS
# G11 E: the boiler at its power limit in a long burn without warming. I24.2, advice: from the
# long-burn analysis; it lasts through a reload or a restart, and goes with the burn's class.
POWER_LIMIT_ISSUE = POWER_LIMIT
# The signals an ESP's sensors can repeat with force_update (its binary sensors cannot).
REPEATABLE_SIGNALS = frozenset(
    {
        Signal.FLOW,
        Signal.RETURN,
        Signal.MODULATION,
        Signal.PRESSURE,
        Signal.OUTDOOR,
        Signal.FLUE_GAS,
        Signal.CH_SETPOINT,
    }
)
# I24.2, advice: from the week's analysis; it lasts.
LOWEST_WATER_ISSUE = LOWEST_WATER
# I19.3: a draw read for longer than ``STUCK_DRAW_S`` without a break — "hot water active" stuck
# on, or the flame on while "heating active" reads off — is no draw for control; a warning, not
# fixable, names the signal until it does the other thing once (``core.stuck_draw``). I24.2, live
# state: a signal stuck now, and control no longer takes it for a draw meanwhile.
DHW_STUCK_ISSUE = "hot_water_signal_stuck"
HEATING_STUCK_ISSUE = "heating_signal_stuck_off"
# I19.5: a circuit's request entity read on for longer than ``STUCK_REQUEST_S`` without a break; a
# warning, not fixable, names the circuits and their entities until each reads off once; control
# is not changed (``core.stuck_request``). I24.2, live state: an entity stuck on now, gone the
# moment it reads off, and judged again from the kept history within a look after a restart.
REQUEST_STUCK_ISSUE = "circuit_request_stuck"
# I19.11: the plausibility warnings, from each analysis' last day (``core.plausibility``); not
# fixable, never a change to control. Flow and return swapped: kept until the flow reads above
# the return by the margin while the boiler heats. An indoor sensor picked as outdoor: worded
# for the weather entity that decided, or for the house's call for heat; kept while it cannot
# tell, gone once it does not hold. I24.2, advice: from the plausibility analysis; they last.
FLOW_RETURN_SWAPPED_ISSUE = FLOW_RETURN_SWAPPED
OUTDOOR_INDOOR_ISSUE = OUTDOOR_INDOOR
OUTDOOR_INDOOR_WEATHER_ISSUE = OUTDOOR_INDOOR_WEATHER
# I13.5: the hot-water self-check's information issue, while the gas classed as hot water follows
# the outdoor temperature (``core.dhw_check``). I24.2, advice: from the kept days; it lasts.
DHW_SPLIT_ISSUE = DHW_SPLIT
# K4 (the user's decision of 2026-11-17): VT zones that switch their heating on and off — VT's
# "over_switch" — in cycles shorter than the boiler's fuel allows, while the plugin controls the
# boiler, are named in a warning: each gap between their pulses stops the burner. 10 min for gas,
# 20 min for oil (the owner's decision of 2026-11-30, ``core.metrics.cycle_advice_for``: Honeywell
# DT90, BRE 2017); in the simulation 10–15 min cut the plugin's starts by a third to a half in
# mild weather, the rooms as warm (research, 2026-11-17). I24.2, advice: a check of VT's settings;
# I24.3: one issue per room, which lasts.
ZONE_CYCLE_ISSUE = ZONE_CYCLE_SHORT
# I12.11: the thermostats VT hands over that its central boiler does not count — no rooms of the
# plugin's — in one information issue. I24.2, advice: a check of VT's settings, which lasts; one
# issue for all, as its fix flow takes each thermostat apart.
NOT_COUNTED_ISSUE = NOT_COUNTED
ZONE_MAX_AGE_S: float | None = None  # one freshness rule: a steady room is not a stale one
# Y1's notifications: repair issues the plugin raises itself — warnings, not fixable
# (provisional, K4) — one per cause per entry, each saying what to do. They stay through a reload;
# the entry's removal takes them. I24.2, live state: each follows its signal now, as it did.
ADD_WATER_ISSUE = "add_water"
PRESSURE_HIGH_ISSUE = "pressure_high"
FLUE_GAS_HIGH_ISSUE = "flue_gas_high"
PRESSURE_FALLING_ISSUE = "pressure_falling"
BOILER_FAULT_ISSUE = "boiler_fault"
NOTICE_ISSUES = (
    ADD_WATER_ISSUE,
    PRESSURE_HIGH_ISSUE,
    FLUE_GAS_HIGH_ISSUE,
    PRESSURE_FALLING_ISSUE,
    BOILER_FAULT_ISSUE,
)
# "Add water" closes once the pressure has stayed this far above the threshold (Y1).
ADD_WATER_CLEAR_BAR = 0.1
# What a notification says when it is raised without a reading (none known).
_NOTICE_DEFAULTS: dict[str, dict[str, str]] = {
    ADD_WATER_ISSUE: {"value": "-", "threshold": "-"},
    PRESSURE_HIGH_ISSUE: {"value": "-", "limit": "-"},
    FLUE_GAS_HIGH_ISSUE: {"value": "-", "limit": "-"},
    PRESSURE_FALLING_ISSUE: {"change": "-"},
    BOILER_FAULT_ISSUE: {"entity": "-"},
    FLOW_RETURN_SWAPPED_ISSUE: {"flow": "-", "return": "-", "margin": "-", "hours": "-"},
    OUTDOOR_INDOOR_ISSUE: {
        "entity": "-",
        "hours": "-",
        "band": "-",
        "mean": "-",
        "rooms": "-",
        "called": "-",
        "base": "-",
    },
    OUTDOOR_INDOOR_WEATHER_ISSUE: {
        "entity": "-",
        "hours": "-",
        "band": "-",
        "mean": "-",
        "rooms": "-",
        "weather": "-",
        "weather_mean": "-",
        "deviation": "-",
    },
}
SAVE_DELAY_S = 120
# P-94: the installation's warnings, each a warning repair issue ``installation_<code>_<entry>``
# naming the circuits concerned, raised at every setup while the options hold it. I24.2: a circuit
# without rooms is advice, a check of the settings — persistent, raised again from the options at
# every setup (the options are its list), gone once they no longer hold it; the two underfloor
# warnings are live state, control's blockers while the options hold them.
INSTALLATION_ISSUE = "installation"
# I14.4: a warning repair issue while the setup's sections left for later are not confirmed. I24.2,
# advice: a check of the settings, as the installation's warnings.
SETUP_LEFT_ISSUE = "setup_unfinished"
INSTALLATION_WARNINGS = (
    IssueCode.EMPTY_CIRCUIT,
    IssueCode.UNDERFLOOR_WITHOUT_MAX_FLOW,
    IssueCode.UNDERFLOOR_NOT_ANSWERED,
)
# P-90: the measured values the user can reset, each fitted again from later days only.
RESETTABLE = (ParameterKey.LOSS_COEFFICIENT, ParameterKey.HEATING_THRESHOLD)
# P-80: the starts and ignition alarms count the burns the analysis classified; an analysis
# older than this (three missed runs) has stopped, and its burns judge nothing (provisional,
# K4): the alarms hold their state for an hour, then show unknown (S-16).
ANALYSIS_BURNS_MAX_AGE_S = 3 * SUMMARY_SECONDS
ANALYSIS_JOB = "The periodic analysis"
# P-95 (A11): the last-run record says when the plugin was last known to run (``alive_at``),
# written this often (provisional, K4) and at a clean stop — to a small store of its own, not the
# entry's store with a year of days in it (SD cards, eMMC). After a crash the downtime starts at
# its last write. Downtimes are kept as long as the rolling history.
ALIVE_SAVE_S = 10 * 60
# I12.7b: the rooms' store is written this long after a change — about 48 writes a day, not one
# every 30 s refresh (SD cards, eMMC) — and at a clean stop; a crash loses what came since its
# last write, read back as unknown. Each series keeps at most this many samples, the newest — a
# change every 70 s for eight days, far above a room's own pace (a TPI relay's ten-minute cycle
# is 2,300) — so a value flapping every refresh cannot grow the file without end.
ROOMS_SAVE_DELAY_S = 30 * 60
ROOMS_MAX_POINTS = 10_000
# The history's copy (a cache of what the recorder holds): written every hour once the history is
# whole — about 1.3 MB for 90,000 samples, so some 30 MB a day (SD cards, eMMC) — and at a clean
# stop, an unload and Home Assistant's; a crash costs a longer read of the recorder at the next
# start, nothing else. A copy with more samples than this in all — some 5 MB — is not written:
# an entity flapping on every report must not grow it without end (the recorder is read instead).
HISTORY_SAVE_S = 60 * 60
HISTORY_STORE_MAX_SAMPLES = 400_000
# Home Assistant gives all shutdown jobs 20 s together (Q3.3): control's hand-back 15 s of them,
# heat now's return 5 s, side by side; the copy written at the stop — about a second — is cut off
# at 5 s.
STOP_COPY_TIMEOUT_S = 5.0
# The full read of the recorder, where the copy cannot be used (the first start, other entities,
# more than eight days down): the newest day first, then an entity-day at a time, with
# ``const.HISTORY_READ_PAUSE_S`` after each read.
RECENT_S = 24 * HOUR
# A later piece is asked for from this much before its start: the recorder gives the rows strictly
# after the moment asked from, and a row at the piece's edge must not be lost.
EDGE_S = 0.001
# PB-65: the record names the Home Assistant run that wrote it (a token made once per run, kept
# in ``hass.data``); a setup in the same run — a reload, the entry enabled again — follows no
# stop of Home Assistant: the recorder ran through it, so no downtime is recorded.
RUN_KEY = f"{DOMAIN}_run"
# O1 (I17.3): the wish to control given while a run of an entry ends, by entry, handed to its next
# run in memory: the control store's last write may land after the next run has read it.
WISH_HANDOVER_KEY = f"{DOMAIN}_wish_handover"
# In the states recorded live since setup: the control unit's own state (P-96), not an entity's.
CONTROL_KEY = ""
# W33-D14: likewise, whether control held heating off by the outdoor cut-off — no entity ID has
# a space in it.
CUTOFF_KEY = " outdoor_cutoff"
# W61: likewise, what the plugin held back (``core.history.HoldKind``).
HELD_KEY = " held"
# W33-D14: the cut-off's series in the history's copy — fed live by the control unit
# (``_record_control_state``); where the copy is not used, or for the gap after it, rebuilt from
# the recorder through the plugin's "Outdoor cut-off" binary sensor, which shows the same rule.
# The same source in every copy, whether that sensor exists or not: the option switched on or
# off never makes a copy unusable.
CUTOFF_SOURCE: dict[str, Any] = {
    "source": "control",
    "unit": None,
    "kind": Kind.FLAG.value,
    "band": 0.0,
    "read": "control",
}
# W61: the holds' series likewise, rebuilt through the plugin's "Heating held" binary sensor.
HELD_SOURCE: dict[str, Any] = {**CUTOFF_SOURCE, "kind": Kind.TEXT.value}
UNAVAILABLE_STATES = ("unavailable", "unknown")
# W33-D14: the "Outdoor cut-off" binary sensor's recorded state as the cut-off's series takes it.
_CUTOFF_SHOWN: dict[str, bool] = {"on": True, "off": False}
# W61: "Heating held" likewise: its "on" does not say whether anyone wanted heat. An "on" of the
# least pause after heating (W4) is told apart (``_held_recorded``).
_HELD_SHOWN: dict[str, HoldKind] = {"on": HoldKind.SHOWN, "off": HoldKind.NONE}
# W61: between a hold and VT's activation delay after it a few steps may say "VT does not call";
# a long burn's held time goes on over that much (as ``control.HOLD_BRIDGE_S``).
HELD_BRIDGE_S = 60.0


# P-101: the entry of this integration, its runtime data typed.
type SmartBoilerConfigEntry = ConfigEntry[SmartBoilerCoordinator]


def _bar(value: float | None) -> str:
    return "-" if value is None else f"{value:.2f}"


def _local_minute(t: float) -> str:
    """A moment as a notice shows it: Home Assistant's local time, to the minute."""
    return dt_util.as_local(dt_util.utc_from_timestamp(t)).strftime("%Y-%m-%d %H:%M")


def _degrees(value: float | None, system: str) -> str:
    """A temperature in °C as a message names it, in Home Assistant's unit (I14.13)."""
    return "-" if value is None else format_temperature(value, system, 0)


# What changes often but matters little — the long-run counts, the day summaries — is saved at
# this pace, so the store is not rewritten every two minutes all winter. So is the entry store's
# copy of the control state while the boiler's hold and an owed hand-back stay as they are
# (PB-60).
SLOW_SAVE_DELAY_S = 15 * 60
# The automatic freshness limits (I6, decision 9): five times a source's own rhythm, within
# bounds — the boiler's signals by ``core.freshness.signal_limit`` (10 to 30 min, 12 h at most for
# a diagnostic one), 3 to 12 h for a weather entity that updates hourly or so (provisional, K4).
WEATHER_FLOOR_S, WEATHER_CAP_S = 3 * 3600.0, 12 * 3600.0
WEATHER_RHYTHM = "weather"
MONITOR_REFRESH = "The monitor refresh"  # the quick path, as its failure and recovery are logged
# I22.17: the check of the rooms that cannot call the boiler alone, as its failure is logged.
CANNOT_CALL_JOB = "The check of the rooms that cannot start the boiler alone"
# W66: the answer told of a room marked as too small to heat alone ("why.answer_marked").
ANSWER_MARKED = "marked"
# W21: the look at VT's outdoor clocks, and the notice that follows it, as their failures are
# logged; either failing leaves every other alarm and control as they are.
OUTDOOR_SILENT_JOB = "The look at the outdoor sensor's silence"
OUTDOOR_SILENT_NOTICE_JOB = "The notice of the outdoor sensor's silence"
LOWEST_WATER_JOB = "The lowest water temperature's evidence"
FORECAST_JOB = "Taking a forecast snapshot"
# W68: the jobs among the plugin's failed reads.
JOB_PLACES = {
    MONITOR_REFRESH: "monitor",
    ANALYSIS_JOB: "analysis",
    OUTDOOR_SILENT_JOB: "outdoor_silence",
    OUTDOOR_SILENT_NOTICE_JOB: "outdoor_silence_notice",
    CANNOT_CALL_JOB: "rooms_cannot_call",
    LOWEST_WATER_JOB: "lowest_water_evidence",
    FORECAST_JOB: "forecast_snapshot",
}


@dataclass(frozen=True, slots=True)
class ZoneView:
    zone_id: str
    name: str
    circuit_ids: tuple[str, ...]  # one, or each a zone split by its devices is in (I8.8b)
    state: ZoneState
    heat: Heat


@dataclass(frozen=True, slots=True)
class ResetLook:
    """W34: a reset of a measured building value that can be undone now — when it was made, how
    many earlier heating days would count again, and how many heating days have come since."""

    at: float
    days_before: int
    days_since: int


@dataclass(frozen=True, slots=True)
class FitUndo:
    """W34: the record that lets a reset be undone: ``at`` the reset's moment (the one in
    ``fit_since``), ``before`` the moment of the reset in force before it — ``None`` where there
    was none. The forgotten value itself is never kept."""

    at: float
    before: float | None


@dataclass(frozen=True, slots=True)
class MonitorData:
    now: float
    snapshot: BoilerSnapshot
    health: dict[Signal, SignalHealth]
    features: dict[Feature, FeatureState]
    # Every mapped link signal fresh and, on the relay path, the relay within reach; ``None``
    # with no link signal mapped and no relay (X8, R4).
    connected: bool | None
    zones: dict[str, ZoneView]  # the rooms VT hands over now (I12.11)
    critical: dict[str, CriticalZone]
    alarms: dict[AlarmKind, Alarm]
    analysis: Analysis | None
    monitoring_since: float
    forecast_snapshots: int
    capabilities: VtCapabilities
    parameters: ParameterSet
    # X6: the lowest water temperature's suggestion (the last analysis'), and what the wall
    # thermostat on a gateway keeps after a hand-back (``None`` where there is none to show).
    lowest_water: LowestWaterSuggestion | None = None
    wall_thermostat: WallFallback | None = None
    # Y4: ``features`` by what the configuration gives (the entities follow it); these by
    # what is known now — the "Features" sensor shows them.
    features_now: dict[Feature, FeatureState] = field(default_factory=dict)
    # I14.15: since the boiler last stopped, the rooms that keep calling while it never stops,
    # and how much of the day some room was active and VT called (``core.stops``).
    stops: StopsLook = field(default_factory=StopsLook)
    # I16.4: while frequent starts are raised, the starts of their window by trigger, with
    # their likely cause (``core.starts``); ``None`` otherwise.
    starts: StartsLook | None = None
    # W34: the early values of the heat loss and the heating threshold — shown only, never in
    # ``parameters`` — and, for each value whose reset can be undone now, that reset.
    early: dict[ParameterKey, EarlyValue] = field(default_factory=dict)
    resets: dict[ParameterKey, ResetLook] = field(default_factory=dict)


class SmartBoilerCoordinator(DataUpdateCoordinator[MonitorData]):
    """One installation: its boiler, circuits and VT zones."""

    config_entry: SmartBoilerConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, config: EntryConfig) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            # PB-62: no polling of Home Assistant's own — it runs only while an entity listens
            # and polling is enabled for the entry; the quick path has its own clock instead.
            update_interval=None,
            request_refresh_debouncer=Debouncer(
                hass, _LOGGER, cooldown=REFRESH_COOLDOWN_SECONDS, immediate=False
            ),
        )
        self.config = config
        # The options this instance runs with: another value of them is what needs a reload.
        self.options: dict[str, Any] = copy.deepcopy(dict(entry.options))
        control = config.control
        # T8: how the readings are taken — the connection's device file's, else the code's own.
        self.readings = readings_for(config.panel.connection, control.write_path)
        # P-17, Q3.9: the signals the OpenTherm Gateway reports, from the registries, once: its
        # integration's on every connection, and its MQTT ones where the readings tell them by
        # their device. Where the readings' zero rule or fault gate leaves those out, the
        # integration's own keep them.
        told_by_device = self.readings.told_by_device
        gateway = gateway_signals(hass, config.signals, told_by_device, control.confirmed_entity)
        own = gateway
        if told_by_device and not (self.readings.zero_rule and self.readings.fault_gate):
            own = gateway_signals(hass, config.signals)
        self.transport = EntityTransport(
            hass,
            config.signals,
            gateway if self.readings.zero_rule else own,
            gateway if self.readings.fault_gate else own,
        )
        self.reports = MqttReports()  # the interface's own MQTT messages (I6, decision 9)
        self.transport.heard = self.reports.heard
        self.link = VThermLink(hass)
        # W9: the only part that writes a room's valve; the rooms and openings it holds are marked.
        self.valve_writer = ValveWriter(hass, self, noted=self.journal_valve_hold)
        self.link.held = lambda: (self.valve_writer.held_rooms, self.valve_writer.held_valves)
        self.history = self._empty_history()
        # I12.7b: the rooms' history in a store of its own; nothing is written to it before it
        # was read (a setup that fails earlier must not write over what the last run kept).
        self._rooms_store = rooms_store(hass, entry.entry_id)
        self._rooms_read = False
        self._rooms_save_pending = False
        # The history's copy: written only once the history is whole — rebuilt from the copy and
        # the recorder, or read from the recorder in full — never a part of it (a cache).
        self._history_store = history_store(hass, entry.entry_id)
        self._history_whole = False
        self._history_too_big = False  # told once: a copy too big is not written
        # I17.2 (F29): each history entity's unit over time as its live states stated it, and
        # the last moment the last run saw them — a recorded state is read back in its unit then.
        self.units_seen: dict[str, UnitsSeen] = {}
        self._units_seen_at: float | None = None
        self._units_resumed: set[str] = set()  # the entities seen since this setup
        self._gap_from: float | None = None  # where the recorder was read from after the copy
        # What was recorded live since setup, kept until the recorder's history is merged in
        # (``_merge_older``): each followed state — and the control unit's state — as it came.
        self._live: list[tuple[str, Any, float]] | None = None
        # What the start-up read, for the log and the diagnostics.
        self.start_read: dict[str, Any] | None = None
        self._read_rows: dict[str, int] = {}
        self._older_rows: dict[str, int] = {}
        self.parameters = config.parameters
        # Days summarised with other settings no longer count (A4): the key of the current ones.
        self.settings_key = settings_key(summary_settings(config, self._registry_source))
        # W63: the key of the gas source in use, which the energy signature limits its days to
        # and each day kept is stamped with (``""``: none in force).
        self.gas_key = gas_key(config, self._registry_source)
        # Counts from the entry's creation (set when the store is read), so a lost store never
        # starts the monitoring period again.
        self.monitoring_since = dt_util.utcnow().timestamp()
        self.forecasts = (
            ForecastRecorder(hass, entry.entry_id, config.weather) if config.weather else None
        )
        self.analysis: Analysis | None = None
        # P-90: where the user reset a measured value, the moment: it is fitted from the days
        # that start from then on only. Stored with the entry's data.
        self.fit_since: dict[ParameterKey, float] = {}
        # W34: how each reset in force can be undone (stored beside ``fit_since``, whose form
        # stays), the early values the last analysis found (shown only; not stored — the first
        # analysis after a start works them out from the kept days), and a count of the resets
        # and undos of each value: an analysis that started before one takes neither the fit
        # nor the early value of that value (a count, not the moment: a reset and its undo
        # leave the moment as it was).
        self.fit_undo: dict[ParameterKey, FitUndo] = {}
        self.early: dict[ParameterKey, EarlyValue] = {}
        self._fit_epoch: dict[ParameterKey, int] = dict.fromkeys(RESETTABLE, 0)
        self._analysis_again = False  # a reset or an undo came while an analysis ran
        self._store = main_store(hass, entry.entry_id)
        self._control_store = control_store(hass, entry.entry_id, self._control_written)
        # PB-16: the last write of the control store failed — its outcome is noted by the store
        # itself, Home Assistant's store only logging it — and how many have failed so far.
        # Control does not take the boiler meanwhile, nor for a while after each failure;
        # nothing written yet counts as no failure.
        self.control_store_failing = False
        self.control_store_failures = 0
        # Nothing is written before both stores were read: a setup that fails earlier must not
        # write the defaults over what the last run left (P-04).
        self._loaded = False
        # The boiler's hold and an owed hand-back as last written to the entry store's copy: a
        # change of them is written there at once too.
        self._main_owed: tuple[bool, bool] | None = None
        self._unsubs: list[CALLBACK_TYPE] = []
        self._heat: dict[tuple[str, str], bool | None] = {}  # by zone and circuit
        # What each source has shown of its rhythm in this run, by signal and "weather" (I6).
        self._rhythms: dict[str, Rhythm] = {}
        # G11 E: the flame's run, and the counts kept for 0.4's tuning (stored).
        self.long_run = LongRun()
        self.long_run_totals: dict[str, float] = {}
        self._long_run_at: float | None = None
        # W61: wanted heat was kept back at the last look at it, and the last moment it was, VT's
        # activation delay after the hold included; ``None`` once that is over.
        self._heat_kept = False
        self._heat_kept_at: float | None = None
        # I16.2: each event's evidence by the journal's subject, taken as it came on; the journal
        # keeps it with the event's entry (live only: the journal's store keeps what was taken).
        self.whys: dict[str, Why] = {}
        # I16.4: what an event found, by its journal key, beside its why — frequent starts'
        # likely cause, taken as the event comes on or changes its level.
        self.findings: dict[str, str] = {}
        self._starts_look: StartsLook | None = None
        self._critical: dict[str, CriticalZone] = {}
        # I12.10: the critical zone's window rule — each room's own recent readings and where its
        # window stands (live only: empty after a restart).
        self._room_readings: dict[str, RoomReadings] = {}
        self._windows: dict[str, WindowHold] = {}
        self._alarms: dict[AlarmKind, Alarm] = {}
        self._circuit_alarms: dict[str, Alarm] = {}  # each circuit's too-hot alarm (decision 10)
        # Y1: since when each mapped fault signal has counted (the notification's own clock;
        # control keeps its own), the notifications' states, and what each open issue shows.
        self._fault_since: dict[Signal, float | None] = {}
        self._notices: dict[str, Notice] = {}
        self._notice_shown: dict[str, dict[str, str] | None] = {}
        # I19.3 and I19.5: the stuck signals' and circuit requests' warnings shown (live only: a
        # restart judges afresh, the runs' starts from the history).
        self._stuck_warned: dict[str, bool] = {}
        # I19.11: the plausibility warnings shown — taken back from the advice issues at a start
        # (I24.1), so each goes on by its rule.
        self._swap_warned = False
        self._indoor_issue: str | None = None
        self._analysing = False
        # A lasting failure of a periodic job is logged once, with its trace, and its end once.
        self._failing: set[str] = set()
        self._alive_stop_unsub: CALLBACK_TYPE | None = None
        self._zone_algorithms: dict[str, ZoneAlgorithm] = {}  # the last read of each (PB-47)
        # I22.17: each room's name as an issue of a room that cannot call last gave it, by its
        # entity — the rooms named and their figures are the advice issues' own (I24.3).
        self._cannot_call_names: dict[str, str] = {}
        # I24.1: the advice issues — they last through reloads and restarts, and "Ignore" holds.
        self.advice = AdviceIssues(hass, entry.entry_id)
        # G11 E: a power-limit issue the last run left — or one whose run ended with the flame
        # unknown —, until the flame is known again and this run's long burns judge it.
        self._power_limit_carried = False
        # The monitor's refreshes of the last ten minutes, each failed or not: control hands back
        # while they fail for five (V6); and the first failure of the current streak, shown.
        self._refreshes = OutageWindow()
        self.monitor_failed_since: float | None = None
        self._save_due: float | None = None  # when the pending delayed save runs
        # Day summaries for the diagnosis, kept for up to a year (docs/en/specification/scope.md
        # §10).
        self.daily: dict[float, DaySummary] = {}
        self._history_back = False  # the recorder's history has been read (or cannot be)
        # How far back the recorder reaches — the first day it had the flame's data — with the
        # settings key it was found under (stored): older days are not asked for again.
        self._reach: tuple[float, str] | None = None
        # P-95 (A11): the ``[from, to)`` intervals the plugin was not running, kept as long as the
        # rolling history: unknown time in what is read back from the recorder. The last-run
        # record keeps them, with the moment the plugin last ran; the entry's store a copy.
        self.down: list[tuple[float, float]] = []
        # I22.19: when the boiler's interface restarted, as control's restart indicator showed
        # it — oldest first, kept like the downtimes (as long as the rolling history, bounded):
        # the breaks and the starts count the stop it made and the start after it as that.
        self.interface_restarts: list[float] = []
        # W29: how often it restarted, for the user alone — the indicator counted, since when, its
        # counted restarts; ``None`` where none is followed. Kept in the same two stores.
        self.interface_watch: RestartCount | None = None
        self._interface_watch_unsaved = False  # it could not be stored: logged once
        self._alive_store = alive_store(hass, entry.entry_id)
        # P-96: the plugin's own control-state sensor, as the registry names it; its recorded
        # states tell the days under control.
        self._control_entity: str | None = None
        # W33-D14: likewise the plugin's own "Outdoor cut-off" binary sensor: its recorded states
        # rebuild the cut-off's series where the history's copy is not used.
        self._cutoff_entity: str | None = None
        self._held_entity: str | None = None  # W61: likewise "Heating held", for the holds' series
        self._stopped = False
        self._started_at: float | None = None  # when this run began following the entities
        # The entities the platforms create now (disabled ones too), by domain and unique ID —
        # the registry tells entities apart by both: an earlier version's entity of another
        # domain with the same unique ID (the Control switch, I11.3) is stale too.
        self.expected_entities: set[tuple[str, str]] = set()
        # The platforms that set themselves up for this run: only they say what is stale (PB-07).
        self.platforms_set_up: set[str] = set()
        self.control: ControlUnit | None = None
        # What the plugin decided and why, for the Boiler page (I10.6); set at setup.
        self.journal: Journal | None = None
        # -- I22 (agent A): the hot-water request, and what the removed built-in "heat now"
        # still owes; set at setup.
        self.hot_water_request: HotWaterRequest | None = None
        self.heat_now_return: HeatNowReturn | None = None
        # -- end of I22's attributes
        # W61: what VT asks before its boiler's command; set at setup, beside the control unit.
        self.boiler_decider: BoilerDecider | None = None
        # Control left the options while a hand-back was still owed: this unit only hands back.
        self.hand_back_unit: ControlUnit | None = None
        self.stored_control: dict[str, Any] = {}
        # Whether the stored control state could be read: a lost or damaged store gives no
        # last command to restore (decision 3, answer K).
        self.control_readable = True
        self._control_provider: Callable[[], dict[str, Any]] | None = None
        # The zones as the monitor follows them, for the repairs where no control unit runs — every
        # zone unknown (decision 3), silent rooms (W32, Q1); the kind of the first raised now.
        self._zone_watch = ZoneWatch()
        self._no_zone_issue: str | None = None
        self._silent_rooms_issue: tuple[str, ...] = ()  # the rooms the raised issue names
        # W21: the last finding of the look at the outdoor sensor's silence — what the alarm's
        # entity shows — and what its raised issue says (``None``: none raised).
        self.outdoor_finding: OutdoorSilence | None = None
        self._outdoor_silent_shown: dict[str, str] | None = None
        # X6: the suggestion the last analysis gave; the wall thermostat's warning since, and
        # the issues raised now (their translation key and placeholders).
        self.lowest_water: LowestWaterSuggestion | None = None
        # W53: the lowest water temperature the plugin set at the last look, and since when it
        # has been that (``None``: not known to have changed since monitoring began). Stored: a
        # band that holds it counts only the days begun after it (``SuggestionContext``).
        self._lowest_since: tuple[float, float | None] | None = None
        self._wall_since: float | None = None
        self._wall_issue: tuple[str, dict[str, str]] | None = None
        # P-39: the integration's entity texts in Home Assistant's language, loaded once at
        # setup (English where the language has none): what the coded lists are shown with.
        self.texts: dict[str, str] = {}

    async def async_load_texts(self) -> None:
        """The entity texts in Home Assistant's language, once (P-39). Without them the codes
        stand for themselves."""
        from homeassistant.helpers.translation import async_get_translations

        try:
            self.texts = await async_get_translations(
                self.hass, self.hass.config.language, "entity", {DOMAIN}
            )
            read_worked(self.hass, "entity_texts")
        except Exception:  # the texts are an extra: the codes are shown instead
            text = "Could not load the entity texts; the codes are shown instead"
            read_failed(self.hass, "entity_texts", _LOGGER, text)
            self.texts = {}

    # --- lifecycle ------------------------------------------------------------------------

    @property
    def loaded(self) -> bool:
        """Both stores have been read: what the last run left is known."""
        return self._loaded

    async def async_load(self) -> None:
        """Read both stores — first in setup, so a hand-back the last run left owed is known
        (and made) before anything else can fail —, then the advice issues the last run raised,
        created again before any analysis runs (I24.1)."""
        await self._async_load_store(dt_util.utcnow().timestamp())
        await self._async_restore_advice()

    async def _async_restore_advice(self) -> None:
        """I24.1: the advice issues the last run raised, created again — each whose input is
        still picked (``_advice_applies``) — and what their rules need taken back. A store that
        cannot be read gives none: the analyses decide again. Never fails the setup."""
        try:
            found = await self.advice.async_load()
            kept = self.advice.restore(found, self._advice_applies)
        except Exception:  # advice only: the monitor and control go on
            count_failed(self.hass, "advice")
            _LOGGER.exception("Could not restore the advice issues; the analyses decide again")
            return
        for advice in kept:
            self._take_advice_state(advice)

    def _advice_applies(self, advice: Advice) -> bool:
        """Whether the input an advice issue rests on is still picked in the settings (I24.1):
        VT's two thresholds for a room that cannot call; control for VT's short cycles; the
        signals each analysis reads; the entity an issue per room, thermostat or sensor names
        still in Home Assistant's registry, enabled — and the sensor still mapped, on a
        connection that checks repeats. An input unavailable for a while is still picked."""
        signals = self.config.signals
        key = advice.key
        entity = None if advice.subject is None else room_of_key(self.hass, advice.subject)
        if key in (ROOM_CANNOT_CALL, ZONE_CYCLE_SHORT, NOT_COUNTED, ESPHOME_REPEATS) and (
            entity is None
        ):
            return False
        if key == ROOM_CANNOT_CALL:
            picked = picked_vt_thresholds(self.config_entry.options) or {}
            return all(picked.get(name) for name in ("devices", "power"))
        if key == ZONE_CYCLE_SHORT:
            return self.config.control.configured
        needs = {
            LOWEST_WATER: (Signal.FLAME,),
            DHW_SPLIT: (Signal.FLAME,),
            POWER_LIMIT: (Signal.FLAME, Signal.FLOW, Signal.MODULATION),
            FLOW_RETURN_SWAPPED: (Signal.FLOW, Signal.RETURN, Signal.FLAME),
            OUTDOOR_INDOOR: (Signal.OUTDOOR,),
            OUTDOOR_INDOOR_WEATHER: (Signal.OUTDOOR,),
        }.get(key, ())
        if not all(signal in signals for signal in needs):
            return False
        if key == OUTDOOR_INDOOR_WEATHER:
            return bool(self.config.weather)
        if key == ESPHOME_REPEATS:
            return self.readings.repeat_platform is not None and entity in signals.values()
        return True

    def _take_advice_state(self, advice: Advice) -> None:
        """What a restored advice issue's rule needs to go on (I24.1)."""
        key = advice.key
        if key == ROOM_CANNOT_CALL:
            zone = room_of_key(self.hass, advice.subject or "")
            name = advice.placeholders.get("room")
            if zone is not None and name:
                self._cannot_call_names[zone] = name
        elif key == POWER_LIMIT:
            self._power_limit_carried = True
        elif key == FLOW_RETURN_SWAPPED:
            self._swap_warned = True
        elif key in (OUTDOOR_INDOOR, OUTDOOR_INDOOR_WEATHER):
            self._indoor_issue = key

    async def async_start(self) -> None:
        """Find VT, rebuild the history and start following the entities (after
        ``async_load``)."""
        now = dt_util.utcnow().timestamp()
        self._started_at = now
        topics = self._report_topics()
        if await self.reports.async_start(self.hass, topics, self.readings.message_fields):
            self._unsubs.append(self.reports.stop)
        await self.link.async_detect()
        # VT's safety and window events, and the start a room's measurement must be newer than
        # (I12, decision 8).
        self._unsubs.append(self.link.start(now))
        self._restore_notices()
        # W21: its issue is live state, the run's own: one left from an earlier run goes, and the
        # first refresh raises it again where the alarm holds (the watch outlives the reload).
        ir.async_delete_issue(
            self.hass, DOMAIN, f"{VT_OUTDOOR_SILENT_ISSUE}_{self.config_entry.entry_id}"
        )
        self._outdoor_silent_shown = None
        self.report_installation()
        await self._async_restore_rooms(now)
        # Current states seed the history too: without the recorder they are all there is, and
        # an entity that does not change would otherwise never enter it. Not VT's climates: the
        # rooms enter it from the plugin's own reads, at the first refresh (I12.7b). A state
        # written within the downtime that ends now — Home Assistant writes every state at its
        # start — counts from now, as the recorder's read-back has it (PB-65): the history kept
        # then, the copy of it too, is what a full read gives.
        self._live = []
        for entity_id in self._history_entities():
            state = self.hass.states.get(entity_id)
            if state is not None:
                at = known_again_from(state.last_updated.timestamp(), self.down)
                self._record(entity_id, state, at)
        if self.control is not None:
            # P-96: the time under control, as the unit shows it on its control-state sensor —
            # from the unit itself, so a first setup (the sensor not yet in the registry) or a
            # disabled sensor does not lose it; the recorder's copy fills what came before.
            self._record_control_state()
            self._unsubs.append(self.control.async_add_listener(self._record_control_state))
        helper = self.config.vt_boiler_helper
        followed = list(dict.fromkeys([*self.config.watched_entities, *filter(None, [helper])]))
        self._unsubs.append(
            async_track_state_change_event(self.hass, followed, self._handle_state_event)
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._async_analysis_tick, timedelta(seconds=SUMMARY_SECONDS)
            )
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._async_alive_tick, timedelta(seconds=ALIVE_SAVE_S)
            )
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._async_history_tick, timedelta(seconds=HISTORY_SAVE_S)
            )
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._async_quick_tick, timedelta(seconds=TICK_SECONDS)
            )
        )
        # PB-57: Home Assistant's stop unloads no entry, so the record is also written from a
        # shutdown job — the downtime of a clean stop starts at the stop.
        self._alive_stop_unsub = self.hass.async_add_shutdown_job(
            HassJob(self._async_alive_at_stop, f"{DOMAIN} last run")
        )
        if self.forecasts is not None:
            try:
                await self.forecasts.async_load(now)
            except Exception:  # forecasts are an extra: they never fail setup
                count_failed(self.hass, "stored_data")
                _LOGGER.exception("Could not load the stored forecasts; recording goes on")
            self._unsubs.append(
                async_track_time_interval(
                    self.hass, self._async_forecast_tick, timedelta(seconds=FORECAST_SECONDS)
                )
            )
        self.schedule_save()

    def async_start_background(self) -> None:
        """The recorder's history, then the first analysis — once Home Assistant has started,
        at once on a reload: its own start comes first, and every entity has its state by then,
        a unit the history's copy is checked against —, and the first forecast snapshot, without
        holding up setup."""
        self.check_zone_cycles()
        self._unsubs.append(async_at_started(self.hass, self._start_history))
        if self.forecasts is not None:
            self.config_entry.async_create_background_task(
                self.hass, self._async_forecast_tick(None), f"{DOMAIN} forecasts"
            )

    async def async_stop(self) -> None:
        """Stop every listener and timer and write what is pending."""
        self._stopped = True
        while self._unsubs:
            self._unsubs.pop()()
        if self._alive_stop_unsub is not None:  # not from the shutdown job, which keeps it
            self._alive_stop_unsub()
            self._alive_stop_unsub = None
        # I24.2: the live state's issues go with the run, the next run telling again; the advice
        # issues stay, written to their store (I24.1).
        for key in (
            NO_ZONE_KNOWN_ISSUE,
            ROOMS_SILENT_ISSUE,
            WALL_ISSUE,
            DHW_STUCK_ISSUE,
            HEATING_STUCK_ISSUE,
            REQUEST_STUCK_ISSUE,
            VT_OUTDOOR_SILENT_ISSUE,
        ):
            ir.async_delete_issue(self.hass, DOMAIN, f"{key}_{self.config_entry.entry_id}")
        self._no_zone_issue = None
        self._silent_rooms_issue = ()
        self._outdoor_silent_shown = None
        self._wall_issue = None
        await self.advice.async_stop()
        await self.async_shutdown()
        if self._loaded:
            await self._control_store.async_save(self._stored_control())
            # A clean stop: the downtime from here on (P-95).
            await self._async_save_alive()
            await self._store.async_save(self._stored_data())
        await self._async_save_rooms()
        # The history's copy, so the setup that follows — a reload: every options save but one of
        # only the level or the Boiler page in the sidebar (``NOT_RELOADED``) — reads the recorder
        # only since now.
        await self._async_save_history(at_stop=True)
        if self.forecasts is not None:
            await self.forecasts.async_stop()

    # --- storage --------------------------------------------------------------------------

    def unreadable_handed_back(self) -> None:
        """SB-39: a hand-back is confirmed — where the control state could not be read, the one
        that made: its notice goes. Where no hand-back is made (no unit to make it), the notice
        stays until a restart or the user's release."""
        if not self.control_readable:
            ir.async_delete_issue(
                self.hass, DOMAIN, f"{UNREADABLE_ISSUE}_{self.config_entry.entry_id}"
            )

    async def _async_load_store(self, now: float) -> None:
        """What the last run stored, field by field: a broken field is skipped, not the rest.
        The control state comes through ``async_read_control_state``: one that cannot be read
        where control is configured makes a full hand-back first. The monitoring start is the
        entry's creation; a lost store does not start it again."""
        entry = self.config_entry
        read = await async_read_control_state(
            self.hass, entry.entry_id, entry.options, main=self._store, control=self._control_store
        )
        stored = _mapping(read.main)
        self.monitoring_since = self._monitoring_start(stored, now)
        record = await _async_try_load(self._alive_store)
        self.down = _downtimes(
            record,
            read.main,
            now,
            _created_at(entry),
            _run_token(self.hass),
        )
        self.interface_restarts = _interface_restarts(record, read.main, now)  # I22.19
        # W29: with no control in the options nobody follows the indicator — a count kept through
        # that time would span restarts nobody saw.
        self.interface_watch = (
            _interface_watch(self.hass, record, read.main, now)
            if self.config.control.configured
            else None
        )
        self.stored_control = dict(read.state)
        handed = self.hass.data.get(WISH_HANDOVER_KEY, {}).pop(entry.entry_id, None)
        if handed is not None:
            self.stored_control["enabled"] = handed  # given while the last run ended (I17.3)
        self.control_readable = read.readable
        self._main_owed = _owed_flags(stored.get("control"))
        if read.owed and not read.readable:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                f"{UNREADABLE_ISSUE}_{entry.entry_id}",
                is_fixable=False,
                is_persistent=False,
                severity=ir.IssueSeverity.ERROR,
                translation_key=UNREADABLE_ISSUE,
            )
        daily = stored.get("daily")
        dropped: list[str] = []
        for key, data in daily.items() if isinstance(daily, dict) else ():
            try:
                day = DaySummary.from_dict(data)
            except KeyError, TypeError, ValueError:
                _LOGGER.warning("Ignoring an unreadable stored day summary")
                continue
            # I19.9: a day that cannot be true is dropped, named in one warning; the rest kept.
            if (why := impossible(day, now)) is not None:
                dropped.append(f"{key} ({why})")
            elif day.start >= now - KEEP_DAYS * DAY:
                self.daily[day.start] = day
        stamped = self._stamp_gas_key()
        if dropped:
            _LOGGER.warning(
                "Dropping %d stored day summaries that cannot be true, the others kept: %s",
                len(dropped),
                "; ".join(dropped),
            )
        measured = stored.get("measured")
        for key, data in measured.items() if isinstance(measured, dict) else ():
            try:
                share = data.get("range_share")  # I13.4; none kept before
                estimate = Estimate(
                    float(data["value"]),
                    Source.MEASURED,
                    float(data["confidence"]),
                    data.get("at"),
                    None if share is None else float(share),
                )
                self.parameters = self.parameters.with_estimate(ParameterKey(key), estimate)
            except KeyError, TypeError, ValueError:
                _LOGGER.warning("Ignoring an unreadable stored value for %s", key)
        self.fit_since = _fit_since(stored.get("fit_since"), now)
        self.fit_undo = _fit_undo(
            stored.get("fit_undo"), stored.get("fit_since"), self.fit_since, now
        )
        self._lowest_since = _lowest_since(stored.get("lowest_since"), now)
        self.units_seen, self._units_seen_at = _units_seen(stored.get("units_seen"))
        for entity_id in self._history_entities():
            # I17.2: each entity's unit now against the last one seen, at the same ``now`` the
            # downtime ending now ends at; an entity with no state yet, at its first one.
            self._note_unit(entity_id, self.hass.states.get(entity_id), now)
        self.long_run_totals = _totals(stored.get("long_runs"))
        self._reach = _reach(stored.get("reach"))
        self._loaded = True
        if stamped:
            self.schedule_save(SLOW_SAVE_DELAY_S)  # W63: the keys the days just took
        if read.rewrite:
            # Moved from a 0.2.1 store, or taken cautiously after a loss: written at once, so
            # the next start reads it from the control store.
            await self._control_store.async_save(self._stored_control())
            await self._store.async_save(self._stored_data())

    def _monitoring_start(self, stored: dict[str, Any], now: float) -> float:
        """The entry's creation; for an entry without one (migrated from Home Assistant's old
        storage, epoch 0), the stored start, else now."""
        at = _created_at(self.config_entry)
        if at is not None:
            return at
        raw = stored.get("monitoring_since")
        if raw is None:
            return now
        try:
            since = float(raw)
        except TypeError, ValueError:
            since = math.nan
        if not math.isfinite(since):
            _LOGGER.warning("Ignoring an unreadable start of monitoring: it starts again now")
            return now
        return since

    def _stored_data(self) -> dict[str, Any]:
        self._save_due = None
        measured = {}
        for key in (ParameterKey.LOSS_COEFFICIENT, ParameterKey.HEATING_THRESHOLD):
            estimate = self.parameters.get(key).estimate(Source.MEASURED)
            if estimate is not None:
                measured[key.value] = {
                    "value": estimate.value,
                    "confidence": estimate.confidence,
                    "at": estimate.at,
                    "range_share": estimate.range_share,
                }
        control = self._stored_control()
        self._main_owed = _owed_flags(control)
        return {
            "monitoring_since": self.monitoring_since,
            # A copy of the downtimes (P-95), written only with this store's own saves: what is
            # left of them should the last-run record be lost.
            "down": [[since, until] for since, until in self.down],
            # I22.19: a copy of the interface's restarts, the same way.
            "interface_restarts": list(self.interface_restarts),
            "interface_watch": self._stored_interface_watch(),  # W29: likewise
            "measured": measured,
            "fit_since": {key.value: at for key, at in self.fit_since.items()},
            # W34: how each reset in force is undone. An earlier version ignores it and drops
            # it at its next save; ``fit_since`` keeps its form, so it still honours the reset.
            "fit_undo": {
                key.value: {"at": undo.at, "before": undo.before}
                for key, undo in self.fit_undo.items()
                if self.fit_since.get(key) == undo.at
            },
            # W53: the lowest water temperature the plugin set, and since when (``None``: not
            # known to have changed since monitoring began).
            "lowest_since": None
            if self._lowest_since is None
            else {"value": self._lowest_since[0], "at": self._lowest_since[1]},
            "units_seen": self._stored_units_seen(),
            "daily": {str(int(start)): day.to_dict() for start, day in sorted(self.daily.items())},
            # G11 E: long runs without warming and the correction at its limit, for 0.4's tuning.
            "long_runs": dict(self.long_run_totals),
            # How far back the recorder reaches, with the settings it was found under.
            "reach": None
            if self._reach is None
            else {"since": self._reach[0], "settings": self._reach[1]},
            # A copy of the control state: the fallback, and what 0.2.1 reads after a downgrade.
            "control": control,
            CONTROL_STORE_MARKER: CONTROL_STORE_VERSION,
        }

    def _stored_units_seen(self) -> dict[str, Any]:
        """I17.2: each history entity's units seen within the reach of the recorder's reads, and
        now as the last moment they were seen."""
        now = dt_util.utcnow().timestamp()
        kept = set(self._history_entities())
        return {
            "seen_at": now,
            "entities": {
                entity_id: seen.kept_from(now - KEEP_DAYS * DAY).to_stored()
                for entity_id, seen in sorted(self.units_seen.items())
                if entity_id in kept
            },
        }

    def hand_over_wish(self, wish: bool) -> None:
        """O1 (I17.3): the entry's next run starts with this wish (``hand_over_wish``)."""
        hand_over_wish(self.hass, self.config_entry.entry_id, wish)

    def take_handed_wish(self) -> None:
        """O1 (I17.3): a wish handed over after this run read its stores — given while it set
        up, before the settings or the action could reach it — is this run's, not the next
        one's: taken where the setup makes the run reachable, with no wait in between."""
        handed = self.hass.data.get(WISH_HANDOVER_KEY, {}).pop(self.config_entry.entry_id, None)
        if handed is None:
            return
        self.stored_control["enabled"] = handed
        if self.control is not None:
            self.control.take_handed_wish(handed)

    def provide_stored_control(self, provider: Callable[[], dict[str, Any]]) -> None:
        """What control keeps across restarts comes from the unit that runs it; kept after the
        unit stops, for the last save."""
        self._control_provider = provider

    def _stored_control(self) -> dict[str, Any]:
        provider = self._control_provider
        return provider() if provider is not None else self.stored_control

    @property
    def control_state(self) -> dict[str, Any]:
        """The control state as it is now, as the next save stores it: the unit's own while one
        runs and after it has stopped, else what the last run left."""
        return self._stored_control()

    async def async_save_control_now(self) -> bool:
        """Write the control state at once: for what a crash must not lose (the controlling
        marker, a latch). The entry store's copy is written at once too when the boiler's hold
        or an owed hand-back changed, otherwise with the slow delayed save — the entry store
        holds up to a year of day summaries, and the control store is the one read (PB-60).
        Whether the control
        state may be taken as stored: ``False`` once a write of it failed and none has worked
        since (PB-16) — before the stores were read, or once stopped, nothing is written and
        nothing failed."""
        if not self._loaded or self._stopped:
            return True
        try:
            await self._control_store.async_save(self._stored_control())
        except Exception:  # an error the store does not log itself: it failed all the same
            count_failed(self.hass, "stored_data")
            _LOGGER.exception("Could not write the control state")
            self._control_written(False)
        if _owed_flags(self._stored_control()) != self._main_owed:
            await self.async_save_now()
        else:
            self.schedule_save(SLOW_SAVE_DELAY_S)  # PB-60: not the year of days every change
        return not self.control_store_failing

    def _control_written(self, ok: bool) -> None:
        """The outcome of a write of the control store (PB-16), each failure counted; told
        once when it changes."""
        if not ok:
            self.control_store_failures += 1
        if not ok and not self.control_store_failing:
            _LOGGER.error(
                "The control state could not be written (the log above has why): control does "
                "not take the boiler until it has written for a while again, and a hand-back "
                "already owed is still made"
            )
        elif ok and self.control_store_failing:
            _LOGGER.info("The control state can be written again")
        self.control_store_failing = not ok

    def schedule_control_save(self) -> None:
        """``async_save_control_now`` from code that cannot wait: written at the next turn of
        the event loop."""
        if not self._loaded or self._stopped:
            return
        self._control_store.async_delay_save(self._stored_control, 0)
        changed = _owed_flags(self._stored_control()) != self._main_owed
        self.schedule_save(0 if changed else SLOW_SAVE_DELAY_S)

    async def async_save_now(self) -> None:
        """Write the entry's store at once."""
        if not self._loaded or self._stopped:
            return
        await self._store.async_save(self._stored_data())

    def _add_water_bands(self, bands: Mapping[float, WaterBands]) -> None:
        """W53: the water bands of the history's kept days that have none — counted by the
        analysis from the raw history, which is whole for those days — given to them, nothing
        else of a day changed. Only days summarised under the settings in force: a day of other
        settings is summarised again, with its bands, and leaves its old ones out."""
        added = False
        for start, fresh in bands.items():
            kept = self.daily.get(start)
            if kept is None or kept.settings != self.settings_key:
                continue
            with_bands = with_water_bands(kept, fresh)
            if with_bands is not kept:
                self.daily[start] = with_bands
                added = True
        if added:
            self.schedule_save(SLOW_SAVE_DELAY_S)

    def _stamp_gas_key(self) -> bool:
        """W63: every stored day without a gas key takes the key in force, where there is one —
        whatever its ``settings``, which also cover entities that have nothing to do with the gas,
        so days without control would be lost for good if they had to match. A source changed
        while the days had no key stays unseen — before the first load with this field, while no
        source was in force, or under an older version, which drops the field —; between keyed
        days every change is told apart. With no key in force a day stays without. Whether any
        day changed."""
        if not self.gas_key:
            return False
        stamped = False
        for start, day in self.daily.items():
            if not day.gas_key:
                self.daily[start] = replace(day, gas_key=self.gas_key)
                stamped = True
        return stamped

    def _keep_days(self, days: Sequence[DaySummary], now: float) -> None:
        """Keep newly summarised days, over one summarised with other settings (keeping the
        time under control that one found, P-96; its water bands are not kept: they were
        counted under other settings, W53); drop those older than a year. W63: each day it adds
        is stamped with the gas key in force."""
        added = [
            replace(keep_known_control(day, kept), gas_key=self.gas_key)
            for day in days
            if (kept := self.daily.get(day.start)) is None or kept.settings != day.settings
        ]
        for day in added:
            self.daily[day.start] = day
        cutoff = now - KEEP_DAYS * DAY
        dropped = [start for start in self.daily if start < cutoff]
        for start in dropped:
            del self.daily[start]
        if added or dropped:
            self.schedule_save(SLOW_SAVE_DELAY_S)

    def expect_entities(self, platform: str, entities: list[Any]) -> None:
        """A platform's entities for this run — none where it creates none."""
        self.platforms_set_up.add(platform)
        self.expected_entities.update((platform, e.unique_id) for e in entities if e.unique_id)

    def schedule_save(self, delay: float = SAVE_DELAY_S) -> None:
        """Save within ``delay``. Each delayed save restarts the store's timer, so one is
        scheduled only when it comes sooner than the one pending: frequent updates would
        otherwise postpone the write for ever. A stopped installation saves nothing more: the
        one set up after a reload owns the store; nothing is saved before the store was read."""
        if self._stopped or not self._loaded:
            return
        due = dt_util.utcnow().timestamp() + delay
        if self._save_due is None or due < self._save_due:
            self._save_due = due
            self._store.async_delay_save(self._stored_data, delay)

    # --- history --------------------------------------------------------------------------

    @callback
    def _start_history(self, _hass: HomeAssistant) -> None:
        if not self._stopped:
            self.config_entry.async_create_background_task(
                self.hass, self._async_backfill_then_analyse(), f"{DOMAIN} analysis"
            )

    async def _async_backfill_then_analyse(self) -> None:
        now = dt_util.utcnow().timestamp()
        began = monotonic_clock.monotonic()
        reason: str | None = None
        try:
            reason = await self._async_restore_history(now)
            if reason is not None:
                await self._async_backfill(now)
                if self._history_whole:
                    # Read in full: a copy now, so a crash before the next hourly one does not
                    # read it all again.
                    await self._async_save_history()
        finally:
            # From now on the rolling history holds whatever the recorder could give: days
            # summarised from it are worth keeping; before, a few hours would pass for a day.
            self._history_back = True
            self._live = None  # merged, or the recorder could not give more
        await self._async_fill_days(now)
        self._log_start_read(reason, monotonic_clock.monotonic() - began)
        await self.async_run_analysis()

    async def _async_restore_history(self, now: float) -> str | None:
        """The rolling history from its copy, then the recorder only since the copy's end — the
        gap — read as a full read reads it, into the copy's series. ``None`` when done; else why
        the copy was not used, and nothing was changed: a copy in doubt is never used
        (``history_from_stored``), nor where the recorder's purge has passed the gap's start or
        the recorder cannot be read."""
        if "recorder" not in self.hass.config.components:
            return "no recorder"
        try:
            recorder, significant_states = _recorder(self.hass), _significant_states()
        except ImportError:
            return "no recorder"
        try:
            raw = await self._history_store.async_load()
        except Exception:  # another version, a read error: the recorder is read instead
            count_failed(self.hass, "history")
            _LOGGER.debug("The history's copy cannot be read", exc_info=True)
            return "the copy cannot be read"
        if raw is None:
            return "no copy yet"
        entity_ids = self._recorded_entities()
        fingerprint = _accepting_older_copy(raw, self._store_fingerprint())
        window = now - HISTORY_DAYS * DAY
        read = await self.hass.async_add_executor_job(
            history_from_stored, raw, fingerprint, now, window
        )
        if read.series is None or read.cut is None:
            return read.reason
        start = gap_start(read.cut, self.down)
        if not recorder_covers(_oldest_state(recorder), start):
            return "the recorder no longer reaches back to the copy's end"
        units = self._units(entity_ids)
        down = list(self.down)
        seeded = seeded_history(read, self.config.signals, start, window)
        rows: dict[str, int] = {}

        def gap() -> History:
            self._read_recorder(
                significant_states,
                entity_ids,
                units,
                start,
                math.inf,
                down,
                until=None,
                into=seeded,
                rows=rows,
            )
            return seeded

        try:
            older = await recorder.async_add_executor_job(gap)
        except Exception:  # the history is a convenience; never fail over it
            count_failed(self.hass, "history")
            _LOGGER.warning("Could not read the recorder since the history's copy", exc_info=True)
            return "the recorder could not be read since the copy's end"
        self._merge_older(older)
        self._read_rows = rows
        self._history_whole = True
        self._gap_from = start
        return None

    def _log_start_read(self, reason: str | None, seconds: float) -> None:
        """What the start-up read, once, at information level and for the diagnostics: whether
        the history's copy was used (and if not, why), the recorder's rows per entity — the
        rolling history's and the older days' —, the samples the history holds per series, and
        how long it took."""
        rows, older = dict(self._read_rows), dict(self._older_rows)
        samples = {
            name: len(series) for name, series in named_series(self.history).items() if len(series)
        }
        gap_from = None if reason is not None else self._gap_from
        self.start_read = {
            "copy_used": reason is None,
            "copy_not_used_because": reason,
            "recorder_read_from": gap_from,
            "rows": rows,
            "rows_total": sum(rows.values()),
            "older_days_rows": sum(older.values()),
            "samples": samples,
            "samples_total": sum(samples.values()),
            "seconds": round(seconds, 1),
        }
        how = (
            "from its copy, then the recorder since "
            f"{dt_util.utc_from_timestamp(gap_from).isoformat()}"
            if gap_from is not None
            else f"from the recorder (copy not used: {reason})"
        )
        _LOGGER.info(
            "The history at the start, %s, in %.1f s: %d recorder rows (%s), %d more for older "
            "days; %d samples kept (%s)",
            how,
            seconds,
            self.start_read["rows_total"],
            ", ".join(f"{entity} {count}" for entity, count in rows.items()) or "none",
            self.start_read["older_days_rows"],
            self.start_read["samples_total"],
            ", ".join(f"{name} {count}" for name, count in samples.items()) or "none",
        )

    async def _async_fill_days(self, now: float) -> None:
        """Day summaries from the recorder for the days before the rolling history, as far back
        as the recorder reaches — a week at a time, and at most a year: the diagnosis does not
        then depend on how long the recorder keeps its data. Where it reaches no further is
        kept: the days before it are not asked for again — a day without data is never kept, so
        the week where the recorder's data ends would be read at every start. A change of the
        settings key asks again: another flame entity may reach elsewhere."""
        if "recorder" not in self.hass.config.components:
            return
        try:
            recorder, significant_states = _recorder(self.hass), _significant_states()
        except ImportError:
            return
        # Whole local days only, up to the rolling history's first whole day, a week at a time
        # from the newest back.
        rolling = local_days(now - HISTORY_DAYS * DAY, now)
        fill_end = rolling[0][0] if rolling else now - HISTORY_DAYS * DAY
        reach = self._reach[0] if self._reach and self._reach[1] == self.settings_key else None
        windows = [
            window
            for window in local_days(now - KEEP_DAYS * DAY, fill_end)
            if reach is None or window[0] >= reach
        ]
        entity_ids = self._recorded_entities()
        units = self._units(entity_ids)
        down = list(self.down)
        flame = self.config.signals.get(Signal.FLAME)
        # I14.19: a day summarised under other settings is summarised again only within the
        # diagnosis's reach; an older day keeps the summary it has — a settings change no longer
        # reads a year back.
        again_from = now - RESUMMARISE_DAYS * DAY
        options = self.monitor_options()  # read here, on the event loop
        waters = self.waters  # W53: whose water the house has, for each day's water bands
        oldest: float | None = None  # the oldest day with data among the weeks walked
        while windows and flame is not None and not self._stopped:
            chunk, windows = windows[-7:], windows[:-7]
            missing = days_to_summarise(chunk, self.daily, self.settings_key, again_from)
            # A day kept, and not to be read again, is a day with data (``_keep_days``).
            kept = [day[0] for day in chunk if day not in missing and day[0] in self.daily]
            if kept:
                oldest = min(kept) if oldest is None else min(oldest, *kept)
            if not missing:
                continue
            # Twelve hours on each side: a burn across a midnight of the chunk is whole (P-83).
            start, end = chunk[0][0] - DAY_MARGIN_S, chunk[-1][1] + DAY_MARGIN_S

            def read(start: float = start, end: float = end, days: Any = missing) -> Any:
                history = self._read_recorder(
                    significant_states,
                    entity_ids,
                    units,
                    start,
                    end,
                    down,
                    until=end,
                    first=flame,
                    rows=self._older_rows,
                )
                if history is None:
                    return None  # the recorder reaches no further back
                return [
                    summarize_day(
                        history,
                        self.parameters,
                        a,
                        b,
                        options,
                        self.settings_key,
                        known_until=end,
                        waters=waters,
                    )
                    for a, b in days
                ]

            try:
                summaries = await recorder.async_add_executor_job(read)
            except Exception:  # the history is a convenience; never fail over it
                count_failed(self.hass, "history")
                _LOGGER.warning("Could not read older days from the recorder", exc_info=True)
                return
            if summaries is None:
                # Nothing of the flame before the newer weeks' first day with data: kept.
                self._reach = (fill_end if oldest is None else oldest, self.settings_key)
                self.schedule_save(SLOW_SAVE_DELAY_S)
                return
            found = [day for day in summaries if day.has_data]
            if found:
                first = min(day.start for day in found)
                oldest = first if oldest is None else min(oldest, first)
            self._keep_days(found, now)

    async def _async_backfill(self, now: float) -> None:
        """The rolling history read in full from the recorder, when it is loaded — gently, so
        Home Assistant and its database stay free: the newest day first, an entity at a time,
        put in place at once (control's outdoor mean, the alarms and the day's figures have it
        within seconds); then the whole window again, an entity-day at a time, a short pause
        after each, put in place exactly as one read of the recorder gives it — the newest day
        read twice, its pages in the database's cache by then. Every read and its turning into
        samples runs in the recorder's executor; control and the live samples never wait for
        it. Until it is done the older days are unknown, as without data: a judgement needing
        them stays unknown (``_history_back``)."""
        if "recorder" not in self.hass.config.components:
            return
        try:
            recorder, significant_states = _recorder(self.hass), _significant_states()
        except ImportError:
            return
        start = now - HISTORY_DAYS * DAY
        entity_ids = self._recorded_entities()
        units = self._units(entity_ids)
        down = list(self.down)
        rows: dict[str, int] = {}
        newest = self._empty_history()
        try:
            for entity_id in entity_ids:

                def recent(entity_id: str = entity_id) -> None:
                    self._read_recorder(
                        significant_states,
                        [entity_id],
                        units,
                        max(start, now - RECENT_S),
                        math.inf,
                        down,
                        until=None,
                        into=newest,
                        rows=rows,
                    )

                await recorder.async_add_executor_job(recent)
                await asyncio.sleep(const.HISTORY_READ_PAUSE_S)
                if self._stopped:
                    return
            self._merge_older(newest, final=False)
            older = self._empty_history()
            for entity_id in entity_ids:
                found: list[Any] = []
                for a, b in _pieces(start, now):

                    def piece(entity_id: str = entity_id, a: float = a, b: float = b) -> list[Any]:
                        return self._fetch(significant_states, entity_id, a, b, first=a == start)

                    found.extend(await recorder.async_add_executor_job(piece))
                    await asyncio.sleep(const.HISTORY_READ_PAUSE_S)
                    if self._stopped:
                        return
                rows[entity_id] = rows.get(entity_id, 0) + len(found)

                def rebuild(entity_id: str = entity_id, found: list[Any] = found) -> None:
                    # The downtime is marked up to now: the samples recorded live follow.
                    self._rebuild_entity(
                        older, entity_id, found, start, math.inf, down, units.get(entity_id)
                    )

                await recorder.async_add_executor_job(rebuild)
                del found  # this entity's rows go before the next is read
        except Exception:  # the history is a convenience; never fail over it
            count_failed(self.hass, "history")
            _LOGGER.warning("Could not read the recorder history", exc_info=True)
            self._read_rows = rows
            return
        self._merge_older(older)
        self._read_rows = rows
        self._history_whole = True

    def _fetch(
        self, significant_states: Any, entity_id: str, start: float, end: float, *, first: bool
    ) -> list[Any]:
        """One entity's recorded rows within ``[start, end)``, off the event loop — with its
        state at ``start`` where ``first`` (the window's first piece). The recorder gives the
        rows strictly after the moment asked from: a later piece asks from just before its
        start, and keeps the rows from its start on — a row at a piece's edge is read once."""
        found = significant_states(
            self.hass,
            dt_util.utc_from_timestamp(start if first else start - EDGE_S),
            end_time=None if math.isinf(end) else dt_util.utc_from_timestamp(end),
            entity_ids=[entity_id],
            include_start_time_state=first,
            significant_changes_only=False,  # every change, as the live history keeps
            minimal_response=False,
            no_attributes=entity_id not in (self.config.weather, self._held_entity),
        ).get(entity_id, [])
        low = -math.inf if first else start
        return [
            row
            for row in found
            if isinstance(row, State) and low <= row.last_updated.timestamp() < end
        ]

    def _history_entities(self) -> list[str]:
        """The entities whose states the history keeps: the signals', the circuits' requests
        (I12.18), the weather and the setpoint read-back — never VT's climates: the rooms are
        the plugin's own reads (I12.7b) — and the helper VT's central boiler switches, where
        one is set. Not the circuits' flow and need entities, which control and the alarms read
        live: the history keeps nothing of them, so the recorder is not asked for them."""
        config = self.config
        kept = {
            *config.signals.values(),
            *config.circuit_request_entities.values(),
            *filter(None, [config.weather, config.setpoint_read_back]),
        }
        entity_ids = [entity for entity in config.watched_entities if entity in kept]
        helper = config.vt_boiler_helper
        if helper is not None and helper not in entity_ids:
            entity_ids.append(helper)
        return entity_ids

    def _recorded_entities(self) -> list[str]:
        """What is read back from the recorder: the history's entities and, where there is one,
        the plugin's own control-state sensor (P-96) and its binary sensors "Outdoor cut-off"
        (W33-D14) and "Heating held" (W61) — as the registry names them now, so a rename is
        followed. Never VT's climates (I12.7b). Called in the event loop."""
        entity_ids = self._history_entities()
        registry = er.async_get(self.hass)
        entry_id = self.config_entry.entry_id
        self._control_entity = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry_id}_control_state"
        )
        if self._control_entity is not None:
            entity_ids.append(self._control_entity)
        self._cutoff_entity = registry.async_get_entity_id(
            "binary_sensor", DOMAIN, f"{entry_id}_outdoor_cutoff"
        )
        if self._cutoff_entity is not None:
            entity_ids.append(self._cutoff_entity)
        self._held_entity = registry.async_get_entity_id(
            "binary_sensor", DOMAIN, f"{entry_id}_heating_held"
        )
        if self._held_entity is not None:
            entity_ids.append(self._held_entity)
        return entity_ids

    def _units(self, entity_ids: Sequence[str]) -> dict[str, object]:
        """I14.19: each entity's unit as it states it now — what a recorded state read without
        its attributes is taken in. Called in the event loop."""
        units: dict[str, object] = {}
        for entity_id in entity_ids:
            state = self.hass.states.get(entity_id)
            if state is not None:
                units[entity_id] = state.attributes.get("unit_of_measurement")
        return units

    def _read_recorder(
        self,
        significant_states: Any,
        entity_ids: Sequence[str],
        units: Mapping[str, object],
        start: float,
        end: float,
        down: Sequence[tuple[float, float]],
        *,
        until: float | None,
        first: str | None = None,
        into: History | None = None,
        rows: dict[str, int] | None = None,
    ) -> History | None:
        """I14.19: the recorder's states over ``[start, until)`` as a history, off the event loop
        — one entity at a time, so only one entity's rows are ever held, and without their
        attributes but where they carry what is read (the weather's temperature, the reason of
        "Heating held"): a signal's unit is its entity's now (``units``). Rebuilt as ``_rebuild``
        does, with the plugin's downtime unknown up to ``end``. ``first``: read first; ``None``
        where the recorder has nothing of it — it reaches no further back. ``into``: appended to
        that history (the history's copy, its bands carrying on); ``rows``: each entity's rows
        counted there."""
        history = self._empty_history() if into is None else into
        ordered = [first, *(e for e in entity_ids if e != first)] if first else list(entity_ids)
        for entity_id in ordered:
            found = significant_states(
                self.hass,
                dt_util.utc_from_timestamp(start),
                end_time=None if until is None else dt_util.utc_from_timestamp(until),
                entity_ids=[entity_id],
                include_start_time_state=True,
                significant_changes_only=False,  # every change, as the live history keeps
                minimal_response=False,
                no_attributes=entity_id not in (self.config.weather, self._held_entity),
            ).get(entity_id, [])
            if rows is not None:
                rows[entity_id] = rows.get(entity_id, 0) + len(found)
            if entity_id == first and not found:
                return None
            self._rebuild_entity(history, entity_id, found, start, end, down, units.get(entity_id))
            del found  # this entity's rows go before the next is read
        return history

    def _rebuild_entity(
        self,
        history: History,
        entity_id: str,
        rows: Sequence[Any],
        start: float,
        end: float,
        down: Sequence[tuple[float, float]],
        unit: object,
    ) -> None:
        """One entity's recorded rows into ``history``, in time order, the plugin's downtime
        within ``[start, end)`` unknown (P-95); ``unit``: its unit where the rows lack it — the
        unit its live states stated at each row's moment where the plugin saw it, unknown where
        that is not known (I17.2, F29: Home Assistant switched to US customary units and back,
        its states of the meantime came back in °F taken as °C)."""
        timed = [(row.last_updated.timestamp(), row) for row in rows if isinstance(row, State)]
        # The zero rule's memory of the recorded states (M1): the last value the history holds
        # of the outdoor signal — none for a full read; the copy's for the gap after it.
        outdoor = GatewayOutdoor(self._outdoor_memory(history, entity_id))
        seen = self.units_seen.get(entity_id) if entity_id != self.config.weather else None
        for t, state in with_downtime(timed, down, start, end):
            if seen is None or not seen.changes or state is None:
                self._record(entity_id, state, t, history, outdoor, unit)
                continue
            then = seen.unit_at(t)
            self._record(entity_id, None if then is None else state, t, history, outdoor, then)

    def _merge_older(self, older: History, *, final: bool = True) -> None:
        """``older`` — read from the recorder, or the history's copy and the gap — put before
        what was recorded live since setup, as one read of the recorder gives it: each series of
        ``older`` up to the first live sample of what feeds it, then every state recorded live
        since setup once more, in order, through the same rules into it — its band carrying on
        from ``older``'s (I14.19), as the recorder's own rows of those states would. A live
        series begins with its entity's current state, which its band would keep whatever the
        last kept value; merged so, the history — and the copy written from it — is what a full
        read gives. ``final``: nothing more to merge, the live states are not kept further."""
        live = self._live or []
        first: dict[str, float] = {}
        for key, _value, t in live:
            first.setdefault(key, t)
        keys = self._series_keys()
        named = {}
        for name, series in named_series(older).items():
            at = first.get(keys.get(name, ""))
            named[name] = series if at is None else series.tail(-math.inf, at)
            if name in (OUTDOOR_CUTOFF, HOLDS) and len(named[name]):
                # W33-D14, W61: no recorder row marks the plugin's downtime in the control unit's
                # own series: what it held before a stop is not known to hold through it — unknown
                # from the downtime's start until this run records it again.
                named[name] = Series(
                    with_downtime(
                        [(s.t, s.value) for s in named[name]],
                        self.down,
                        -math.inf,
                        math.inf if at is None else at,
                    )
                )
        merged = history_from_named(named, self.config.signals)
        outdoor = self.config.signals.get(Signal.OUTDOOR)
        memory = GatewayOutdoor(None if outdoor is None else self._outdoor_memory(merged, outdoor))
        for key, value, t in live:
            if key == CONTROL_KEY:
                _append(merged.control_state, t, value)
            elif key == CUTOFF_KEY:
                _append(merged.outdoor_cutoff, t, value)
            elif key == HELD_KEY:
                self._append_hold(merged, t, value)
            else:
                self._record(key, value, t, merged, memory)
        if self.control is None and len(merged.held) and self._started_at is not None:
            # W61: control removed since: nothing tells on, and its last hold must not last.
            _append(merged.held, self._started_at, None)
        # Put in place series by series, the history's own objects kept.
        history = self.history
        for name, series in named_series(merged).items():
            if name.startswith("circuit."):
                entity = name.removeprefix("circuit.")
                history.circuits_asking.setdefault(entity, Series()).assign(series)
            elif name in (OUTDOOR_CUTOFF, HOLDS):
                continue  # below: named only where kept, so it may be missing from ``history``
            elif (kept := named_series(history).get(name)) is not None:
                kept.assign(series)
        history.outdoor_cutoff.assign(merged.outdoor_cutoff)
        history.held.assign(merged.held)
        if final:
            self._live = None

    def _series_keys(self) -> dict[str, str]:
        """What feeds each recorded series, by its name: its entity, or the control unit."""
        config = self.config
        keys = {f"signal.{signal.value}": entity for signal, entity in config.signals.items()}
        for name, entity in (
            ("weather", config.weather),
            ("vt_called", config.vt_boiler_helper),
            ("setpoint_read_back", config.setpoint_read_back),
        ):
            if entity:
                keys[name] = entity
        for entity in config.circuit_request_entities.values():
            keys[f"circuit.{entity}"] = entity
        keys["control_state"] = CONTROL_KEY
        keys[OUTDOOR_CUTOFF] = CUTOFF_KEY
        keys[HOLDS] = HELD_KEY
        return keys

    def _outdoor_memory(self, history: History, entity_id: str) -> float | None:
        """The outdoor signal's last value in ``history`` where ``entity_id`` feeds it."""
        if self.transport.signal_of(entity_id) is not Signal.OUTDOOR:
            return None
        last = history.signal(Signal.OUTDOOR).last
        return None if last is None or not isinstance(last.value, int | float) else last.value

    # --- the history's copy ---------------------------------------------------------------

    def _store_fingerprint(self) -> dict[str, Any]:
        """What each recorded series is read from and how, and the rules it was read under —
        a copy is used only under the same (``history_from_stored``): the plugin's version, the
        unit taken for a unitless temperature, and per series its source (PB-17: the registry
        entry, which a rename keeps), its entity's unit now, what it holds, the band it keeps a
        change past (I14.19) and whether it is the OpenTherm Gateway's (its zero rule). Call
        ``_recorded_entities`` first: it finds the control-state sensor."""
        config = self.config
        series: dict[str, dict[str, Any]] = {}
        for signal, entity in config.signals.items():
            binary = SIGNAL_SPECS[signal].kind is SignalKind.BINARY
            gateway = signal in self.transport.gateway
            series[f"signal.{signal.value}"] = self._source(
                entity,
                Kind.FLAG if binary else Kind.NUMBER,
                band=history_band(signal),
                read="gateway" if gateway else "entity",
            )
        if config.weather:
            series["weather"] = self._source(config.weather, Kind.NUMBER, weather=True)
        if config.vt_boiler_helper is not None:
            series["vt_called"] = self._source(config.vt_boiler_helper, Kind.FLAG)
        for entity in config.circuit_request_entities.values():
            series[f"circuit.{entity}"] = self._source(entity, Kind.FLAG)
        if config.setpoint_read_back:
            series["setpoint_read_back"] = self._source(config.setpoint_read_back, Kind.NUMBER)
        if self._control_entity is not None:
            series["control_state"] = self._source(self._control_entity, Kind.TEXT)
        # W33-D14, W61: the cut-off's and the holds' series, fed by the control unit alone — named
        # in every copy, so a change of mode never makes one unusable; a copy written before them
        # is still used (``_accepting_older_copy``).
        series[OUTDOOR_CUTOFF] = dict(CUTOFF_SOURCE)
        series[HOLDS] = dict(HELD_SOURCE)
        return {
            "format": HISTORY_FORMAT,
            "plugin": _plugin_version(self.hass),
            "unitless": unitless(self.hass),
            "series": series,
        }

    def _source(
        self,
        entity_id: str,
        kind: Kind,
        *,
        band: float = 0.0,
        read: str = "entity",
        weather: bool = False,
    ) -> dict[str, Any]:
        """One series' source: its entity's registry entry and its unit now — a weather
        entity's temperature unit, any other entity's unit of measurement."""
        state = self.hass.states.get(entity_id)
        if state is None:
            unit = None
        elif weather:
            unit = state.attributes.get("temperature_unit")
        else:
            unit = state.attributes.get("unit_of_measurement")
        return {
            "source": self._registry_source(entity_id),
            "unit": None if unit is None else str(unit),
            "kind": kind.value,
            "band": band,
            "read": read,
        }

    async def _async_history_tick(self, _now: datetime) -> None:
        await self._async_save_history()

    async def _async_save_history(self, *, at_stop: bool = False) -> None:
        """The history's copy written — once the history is whole, never a part of it: hourly,
        after a full read, at an unload (``at_stop``: after the stop began) and at Home
        Assistant's stop. Cut half a second before the last whole second, copied on the event
        loop (lists sliced), turned into text off it and written as JSON off it too (the samples
        to the millisecond). Too many samples, or a value that
        does not fit, write nothing: the copy left is still a valid one, read with a longer gap.
        A write that fails is logged; it costs a longer read at the next start."""
        if not self._history_whole or (self._stopped and not at_stop):
            return
        try:
            self._recorded_entities()
            fingerprint = self._store_fingerprint()
            # Half a second off the whole second: a row exactly at the gap's start is one the
            # recorder's read gives neither before nor after it. The samples are kept to the
            # millisecond, so none can reach the cut.
            cut = math.floor(dt_util.utcnow().timestamp()) - 0.5
            since = cut - HISTORY_DAYS * DAY
            named = {
                name: series.tail(since, cut)
                for name, series in named_series(self.history).items()
                if name in fingerprint["series"]
            }
            data = await self.hass.async_add_executor_job(
                history_to_stored, named, fingerprint, cut, HISTORY_STORE_MAX_SAMPLES
            )
            if data is None:
                if not self._history_too_big:
                    self._history_too_big = True
                    _LOGGER.info(
                        "The history's copy is not written: more than %d samples, or a value it "
                        "cannot keep; the recorder is read at the next start instead",
                        HISTORY_STORE_MAX_SAMPLES,
                    )
                return
            if self._stopped and not at_stop:
                return  # an unload came meanwhile and writes the newer copy
            await self._history_store.async_save(data)
        except Exception:  # a full disk, say: the copy is a convenience
            count_failed(self.hass, "history")
            _LOGGER.warning("Could not write the history's copy", exc_info=True)

    @callback
    def _record_control_state(self) -> None:
        """P-96: the control unit's state now, into the live history — and W33-D14: whether
        control holds heating off by the outdoor cut-off (``ControlStatus.cutoff_holds``), the
        series the analyses take VT's call less; W61: what the plugin held back (``_hold_of``)."""
        if self.control is not None:
            status = self.control.status
            mode = status.mode.value
            holds = status.cutoff_holds is True
            held = _hold_of(status)
            now = dt_util.utcnow().timestamp()
            if self._live is not None:
                self._live.append((CONTROL_KEY, mode, now))
                self._live.append((CUTOFF_KEY, holds, now))
                self._live.append((HELD_KEY, held, now))
            _append(self.history.control_state, now, mode)
            _append(self.history.outdoor_cutoff, now, holds)
            self._append_hold(self.history, now, held)
            self._keeps_heat_back(now)
            self._record_water(water_given(status.mode, status.water_source), now)

    def _append_hold(self, history: History, t: float, kind: HoldKind | None) -> None:
        """W61: a sample of what the plugin held back — kept where the limit of open valves, the
        outdoor cut-off, the least pause after heating (W4) or the last valves held open for the
        pump (W9) are on, or the history holds some already. Elsewhere it is empty, or holds only
        what "Heating held" showed in the recorder (off: none; unavailable: not known), and every
        analysis reads as without it."""
        if self.control is None:
            return
        control = self.control.options.loop.control
        own = (control.outdoor_cutoff, control.valve_guard, control.least_pause)
        on = control.hold_last_valves or any(hold is not None and hold.on for hold in own)
        if on or len(history.held):
            _append(history.held, t, kind)

    def _keeps_heat_back(self, now: float) -> bool:
        """W61: whether the plugin keeps wanted heat back now, for the long burn: in a hold, while
        a relay opens, and — VT's helper being off still — through VT's activation delay right
        after a hold (``NoHeat.gap``), ``HELD_BRIDGE_S`` between the two included. While control
        waits for data the last answer stands, its command standing too. ``False`` with control
        off, handed back or beside another controller."""
        if self.control is None:
            return False
        status = self.control.status
        if status.mode is ControlMode.WAITING_DATA:
            return self._heat_kept_at is not None
        in_gap = self._heat_kept_at is not None and status.no_heat.gap
        kept = _hold_of(status) in KEPT_BACK or (
            in_gap and Reason.ACTIVATION_DELAY.value in status.reasons
        )
        if kept or self._heat_kept:  # seen at the last look: it lasted until this one
            self._heat_kept_at = now
        self._heat_kept = kept
        at = self._heat_kept_at
        if at is not None and not kept:
            within = status.no_heat.gap and now - min(at, now) <= HELD_BRIDGE_S
            self._heat_kept_at = min(at, now) if within else None
        return self._heat_kept_at is not None

    def _record_water(self, given: tuple[str, ...] | None, now: float) -> None:
        """W32: whose water it is, into the rooms' history — only where the house has more than
        one; in a house that no longer has, what was kept says nothing of the hours from now on."""
        water = self.history.water
        before = water.last
        if self.waters.several:
            _append(water, now, given)
        elif before is not None:
            _append(water, now, None)
        if water.last != before:
            self._schedule_rooms_save()

    @property
    def waters(self) -> HouseWaters:
        """W32: whose water the house has by its settings — one without control."""
        control = self.config.control
        if self.control is None or not control.configured:
            return ONE_WATER
        return house_waters(control.loop.control)

    @callback
    def _handle_state_event(self, event: Event[EventStateChangedData]) -> None:
        """A followed entity changed — never VT's climates: the rooms are read through
        ``vtherm_api`` at each refresh and control step (I12.11)."""
        entity_id = event.data["entity_id"]
        state = event.data["new_state"]
        moment = state.last_updated.timestamp() if state is not None else event.time_fired
        if isinstance(moment, datetime):
            moment = moment.timestamp()
        self._record(entity_id, state, float(moment))
        self.config_entry.async_create_task(self.hass, self.async_request_refresh())

    # --- the rooms' history (I12.7b) ------------------------------------------------------

    async def _async_restore_rooms(self, now: float) -> None:
        """The rooms' history the last run kept: every room it kept — the rooms are VT's, known
        only once VT hands them over (I12.11) —, the last ``HISTORY_DAYS``, unknown from the
        store's last write on — put before anything recorded since. A store that cannot be read
        starts it empty."""
        raw = _mapping(await _async_try_load(self._rooms_store))
        saved_at = _timestamp(raw.get("saved_at"))
        if saved_at is not None:
            kept = raw.get("zones")
            rooms, damaged = rooms_from_stored(
                kept,
                kept.keys() if isinstance(kept, Mapping) else (),
                now - HISTORY_DAYS * DAY,
                saved_at,
            )
            if damaged:
                _LOGGER.warning("Ignoring %d unreadable series of the rooms' history", damaged)
            for zone_id in rooms:
                self.history.zones.setdefault(zone_id, ZoneSeries(zone_id))
            older = History(zones=rooms)
            if "water" in raw:  # W32: kept only where the house has more than one water
                water = water_from_stored(raw["water"], now - HISTORY_DAYS * DAY, saved_at)
                if water is None:
                    _LOGGER.warning("Ignoring whose water it was in the rooms' history: unreadable")
                else:
                    older.water = water
            self.history.prepend(older)
            # The rooms the last run knew are expected until VT hands them over (decision 3).
            self.link.expect(rooms)
        elif raw:
            _LOGGER.warning("Ignoring the rooms' history: it says not when it was written")
        self._rooms_read = True

    # --- I22.19: a restart of the boiler's interface ---------------------------------------

    def note_interface_restart(self, at: float) -> None:
        """The boiler's interface restarted at ``at``, as control's restart indicator showed it
        (``core.interface_restart``): kept for the breaks and the starts — as long as the rolling
        history, bounded — and written with the last-run record."""
        self.interface_restarts = kept_restarts(
            [*self.interface_restarts, at], at - HISTORY_DAYS * DAY, at
        )

    # --- W29: how often it restarted, for the user alone ------------------------------------

    def follow_restart_count(self, entity: str | None, now: float) -> None:
        """The control unit follows this restart indicator from ``now`` on: its count goes on,
        another's begins anew; ``None``: none is followed, and none is kept."""
        self.interface_watch = count_for(self.interface_watch, entity, now)

    def count_interface_restart(self, at: float) -> None:
        """The followed indicator showed a restart at ``at``; written with the last-run record."""
        if self.interface_watch is not None:
            self.interface_watch = count_restart(self.interface_watch, at)

    def drop_restart_count(self) -> None:
        """A restart could not be counted: a count that lacks one is not kept, here or after a
        reload — it begins anew when the indicator is followed again."""
        self.interface_watch = None

    def rename_interface_watch(self, old: str, new: str) -> None:
        """The indicator has another entity ID: the same one, its count goes on."""
        watch = self.interface_watch
        if watch is not None and watch.entity == old:
            self.interface_watch = replace(watch, entity=new)

    def _stored_interface_watch(self) -> dict[str, Any] | None:
        """The count for the stores, as it stands now. After an error — logged once per run of
        failures — nothing is kept of it, and everything beside it is saved as ever."""
        try:
            watch = self.interface_watch
            if watch is not None:
                watch = tidy_count(watch, dt_util.utcnow().timestamp())
            stored = count_to_stored(watch)
        except Exception:  # the record and the store go on without it
            count_failed(self.hass, "interface_restarts")
            if not self._interface_watch_unsaved:
                self._interface_watch_unsaved = True
                _LOGGER.exception("The count of the interface's restarts could not be stored")
            return None
        self.interface_watch = watch
        self._interface_watch_unsaved = False
        return stored

    @property
    def history_back(self) -> bool:
        """The recorder's history has been read (or cannot be): the rolling history holds
        whatever the recorder could give, so a judgement over its days is no longer made from a
        part (P-53; I26.2's hold of VT's "off")."""
        return self._history_back

    def journal_off_hold(self, at: float, hold: OffHold, previous_s: float) -> None:
        """I26.2: the journal's entry for the hold of VT's "off" moving to ``hold`` from
        ``previous_s``. A failure in the journal is logged and changes nothing else."""
        journal = self.journal
        if journal is None:
            return
        try:
            journal.off_hold_moved(at, hold.hold_s, previous_s, hold.source.value)
        except Exception:  # the journal never disturbs what it watches
            count_failed(self.hass, "journal")
            _LOGGER.exception("The journal could not note the hold of VT's off")

    def journal_valve_hold(self, event: HoldEvent) -> None:
        """W9 (R41): the journal's entry for a valve held open, or no longer, with the cause. A
        failure in the journal is logged and changes nothing else."""
        journal = self.journal
        if journal is None:
            return
        cause = None if event.cause is None else event.cause.value
        try:
            journal.valve_hold(event.at, event.room_id, begun=event.begun, cause=cause)
        except Exception:  # the journal never disturbs what it watches
            count_failed(self.hass, "journal")
            _LOGGER.exception("The journal could not note a valve held open")

    def journal_lowest_water(self, at: float, lowest: float | None, asked: float | None) -> None:
        """W32: the journal's entry for the boiler's own ``lowest`` water, found while control
        asks for ``asked`` (°C). A failure in the journal is logged and changes nothing else."""
        journal = self.journal
        if journal is None:
            return
        try:
            journal.lowest_water_found(at, lowest, asked)
        except Exception:  # the journal never disturbs what it watches
            count_failed(self.hass, "journal")
            _LOGGER.exception("The journal could not note the boiler's own lowest water")

    def journal_probe_not_followed(
        self, at: float, shown: float | None, asked: float | None
    ) -> None:
        """W32: the journal's entry for a boiler that showed ``shown`` and did not follow the
        warmer ``asked`` (°C). A failure in the journal is logged and changes nothing else."""
        journal = self.journal
        if journal is None:
            return
        try:
            journal.probe_not_followed(at, shown, asked)
        except Exception:  # the journal never disturbs what it watches
            count_failed(self.hass, "journal")
            _LOGGER.exception("The journal could not note a probe the boiler did not follow")

    def journal_interface_restart(self, at: float, duration: float | None) -> None:
        """The journal's entry for the interface's restart at ``at``: ``duration`` the seconds
        until control's commands went out again, ``None`` where they did not while it held the
        boiler. A failure in the journal is logged and changes nothing else."""
        journal = self.journal
        if journal is None:
            return
        try:
            journal.interface_restarted(at, duration)
        except Exception:  # the journal never disturbs what it watches
            count_failed(self.hass, "journal")
            _LOGGER.exception("The journal could not note the interface's restart")

    def record_rooms(self, zones: Iterable[ZoneState], now: float) -> None:
        """Rooms as just read through ``vtherm_api`` — at each refresh and control step — into
        the rolling history, changes only; the rooms' store is written a while after a change
        (I12.7b)."""
        changed = False
        for zone in zones:
            # A room VT hands over for the first time gets its series (I12.11).
            series = self.history.zones.setdefault(zone.zone_id, ZoneSeries(zone.zone_id))
            if series.record(zone, now):
                changed = True
        if changed:
            self._schedule_rooms_save()

    def _schedule_rooms_save(self) -> None:
        """One delayed write at a time: the store's own timer starts again with each call, which
        would put the write off for as long as the rooms change."""
        if self._stopped or not self._rooms_read or self._rooms_save_pending:
            return
        self._rooms_save_pending = True
        self._rooms_store.async_delay_save(self._stored_rooms, ROOMS_SAVE_DELAY_S)

    async def _async_save_rooms(self) -> None:
        """The rooms' store written now — at a clean stop, an unload or Home Assistant's —, once
        it was read; a write that fails is logged and costs only the rooms' last minutes."""
        if not self._rooms_read:
            return
        try:
            await self._rooms_store.async_save(self._stored_rooms())
        except Exception:  # a full disk, say: the stop goes on
            count_failed(self.hass, "stored_data")
            _LOGGER.warning("Could not write the rooms' history", exc_info=True)

    def _stored_rooms(self) -> dict[str, Any]:
        self._rooms_save_pending = False
        now = dt_util.utcnow().timestamp()
        since = now - HISTORY_DAYS * DAY
        stored: dict[str, Any] = {
            "saved_at": now,
            "zones": rooms_to_stored(self.history.zones, since, ROOMS_MAX_POINTS),
        }
        water = water_to_stored(self.history.water, since, ROOMS_MAX_POINTS)
        return stored if water is None else stored | {"water": water}

    def _registry_source(self, entity_id: str) -> str:
        """PB-17: what an entity is — its registry entry, which stays when its ID is renamed;
        the entity ID only for an entity outside the registry."""
        registered = er.async_get(self.hass).async_get(entity_id)
        return registered.id if registered is not None else entity_id

    def _empty_history(self) -> History:
        return History(
            signals={signal: Series() for signal in self.config.signals},
        )

    def _record(
        self,
        entity_id: str,
        state: State | None,
        t: float,
        history: History | None = None,
        outdoor: GatewayOutdoor | None = None,
        unit: object = None,
    ) -> None:
        """A state into the history (the live one, or one being rebuilt off the event loop with
        its own ``outdoor`` memory: nothing here writes to Home Assistant or changes the live
        readings). ``unit``: the unit of a recorded state read without its attributes (I14.19),
        as the entity states it now."""
        if history is None:
            history = self.history
            if self._live is not None:
                self._live.append((entity_id, state, t))
            self._note_unit(entity_id, state, t)
        signal = self.transport.signal_of(entity_id)
        if signal is not None:
            reading = self.transport.reading_of(signal, state, outdoor, unit)
            _append(history.signals[signal], t, reading.value, history_band(signal))
        if entity_id == self.config.vt_boiler_helper:
            # I12.7b: VT's call, as the helper its central boiler switches shows it.
            _append(history.vt_called, t, _vt_call(state))
        if entity_id in self.config.circuit_request_entities.values():
            # I12.18: a circuit run by other automation asking for heat, as control reads it.
            asking = None if state is None else parse_binary(state.state)
            _append(history.circuits_asking.setdefault(entity_id, Series()), t, asking)
        if entity_id == self.config.weather:
            _append(history.weather, t, weather_from_state(state).value)
        if entity_id == self.config.setpoint_read_back:
            # Read as the CH setpoint signal would be: the evidence's setpoint under control.
            value = reading_from_state(
                Signal.CH_SETPOINT, state, unitless=unitless(self.hass), unit=unit
            ).value
            _append(history.setpoint_read_back, t, value)
        if entity_id == self._control_entity:
            # P-96: the control state as its sensor showed it; unavailable is unknown.
            shown = None if state is None or state.state in UNAVAILABLE_STATES else state.state
            _append(history.control_state, t, shown)
        if entity_id == self._cutoff_entity:
            # W33-D14: whether control held heating off by the cut-off, as its binary sensor
            # showed it; anything but "on" or "off" (unavailable, unknown) is unknown.
            held = None if state is None else _CUTOFF_SHOWN.get(state.state)
            _append(history.outdoor_cutoff, t, held)
        if entity_id == self._held_entity:
            # W61: whether the plugin held heating back, as "Heating held" showed it; who wanted
            # heat is told by the other series (``History.hold_at``).
            _append(history.held, t, self._held_recorded(state))

    def _held_recorded(self, state: State | None) -> HoldKind | None:
        """W61: a recorded state of "Heating held" as the holds' series takes it; ``None``, not
        known, for anything but "on" and "off". W4: an "on" whose ``reason`` is the least pause is
        that, never the limit's hold; without a reason recorded, where the pause is on and the limit
        of open valves off. W9: one for valves held open alone is a hold nobody wanted heat in.
        W66: one for a room too small to heat alone is told apart."""
        kind = None if state is None else _HELD_SHOWN.get(state.state)
        if state is None or kind is not HoldKind.SHOWN:
            return kind
        reason = state.attributes.get("reason")
        if reason == HeldReason.ONLY_HELD_VALVES:
            return HoldKind.IDLE
        if reason == HeldReason.SMALL_ROOMS_WAIT:
            return HoldKind.SHOWN_SMALL
        if reason is None and self.control is not None:
            control = self.control.options.loop.control
            guard, pause = control.valve_guard, control.least_pause
            paused = pause is not None and pause.on and not (guard is not None and guard.on)
        else:
            paused = reason == HeldReason.LEAST_PAUSE
        return HoldKind.SHOWN_PAUSE if paused else kind

    def _note_unit(self, entity_id: str, state: State | None, t: float) -> None:
        """I17.2: the unit a live state states, where it is another than the last one seen —
        stored soon, so a reload or a restart reads the recorder by it. An entity's first one
        since this setup is taken as its unit since the last run saw it, a change in between
        leaving that time unknown (``UnitsSeen.resumed``): its integration may come up after
        the plugin's at a start. The weather is read back with its attributes; a state stating
        no unit changes nothing."""
        unit = _stated_unit(state)
        if unit is None or entity_id == self.config.weather:
            return
        seen = self.units_seen.get(entity_id)
        if entity_id in self._units_resumed:
            noted = (seen or UnitsSeen()).note(t, unit)
        else:
            self._units_resumed.add(entity_id)
            noted = (seen or UnitsSeen()).resumed(self._units_seen_at, t, unit)
        if noted is seen:
            return
        self.units_seen[entity_id] = noted
        if seen is not None:
            self.schedule_save()

    # --- quick path -----------------------------------------------------------------------

    async def _async_update_data(self) -> MonitorData:
        """The quick path. Any exception in it is logged once with its trace, and its end once;
        Home Assistant is told through ``UpdateFailed``, so the monitor's entities go unavailable
        while control's stay (P-02); and each refresh, failed or not, is counted for control."""
        now = dt_util.utcnow().timestamp()
        try:
            feature_manager.async_check(self.hass, self)
            self.check_rooms()
            data = self._compute(now)
        except Exception as err:
            self._job_failed(MONITOR_REFRESH)
            self._count_refresh(now, failed=True)
            raise UpdateFailed(
                translation_domain=DOMAIN, translation_key="monitor_refresh_failed"
            ) from err
        self._count_refresh(now, failed=False)
        self._job_works(MONITOR_REFRESH)
        return data

    def _count_refresh(self, now: float, failed: bool) -> None:
        self._refreshes = follow_outage(self._refreshes, now, failed)
        if not failed:
            self.monitor_failed_since = None
        elif self.monitor_failed_since is None or self.monitor_failed_since > now:
            self.monitor_failed_since = now

    @property
    def monitor_failing(self) -> bool:
        """The monitor's last refresh failed: its data, alarms included, is stale."""
        return self.monitor_failed_since is not None

    def monitor_lost(self, now: float) -> bool:
        """The monitor counts as failed at ``now``: its failed refreshes cover five minutes within
        ten, until it has worked for a minute without a failure (V6, the user's answer I)."""
        self._refreshes = follow_outage(self._refreshes, now)
        return self._refreshes.lost

    @property
    def monitor_lost_from(self) -> float | None:
        """While the monitor counts as failed: its first failure in the window then."""
        return self._refreshes.lost_from

    @property
    def monitor_works_since(self) -> float | None:
        """The first refresh of the current run of good ones; ``None`` after a failure."""
        return self._refreshes.good_since

    @property
    def system(self) -> str:
        """Home Assistant's temperature unit, °C or °F, for the messages (I14.13)."""
        return system_unit(self.hass.config.units.temperature_unit)

    def _degrees(self, value: float | None) -> str:
        return _degrees(value, self.system)

    def _relay_reachable(self) -> bool | None:
        """On the relay path: whether the relay shows a state (R4, R6); ``None`` without one."""
        control = self.config.control
        relay = control.relay.entity
        if control.write_path is not WritePath.RELAY or not relay:
            return None
        state = self.hass.states.get(relay)
        return state is not None and state.state not in ("unavailable", "unknown")

    def _max_age(self, signal: Signal) -> float | None:
        return self.max_age(signal)

    def max_age(self, signal: Signal) -> float | None:
        """The age limit a signal is judged by, for the monitor and control alike (one freshness
        rule, X2): the automatic one its source has earned by repeating an unchanged value (I6,
        decision 9), else none — availability only; up to 12 h for a diagnostic signal, which
        nothing that acts or warns ages (the owner's decision of 2026-12-06). The user sets none
        (I15.4, the owner's decision 4 of 2026-11-30)."""
        return signal_limit(signal, self._rhythms.get(signal.value, Rhythm()))

    def weather_max_age(self) -> float | None:
        """The weather entity's own age limit, as ``max_age`` — never the outdoor sensor's."""
        rhythm = self._rhythms.get(WEATHER_RHYTHM, Rhythm())
        return automatic_limit(rhythm, WEATHER_FLOOR_S, WEATHER_CAP_S)

    def _report_topics(self) -> dict[str, frozenset[Signal]]:
        """The boiler interface's own MQTT topics to listen to, for its MQTT entities (I6), as
        the connection's readings give them (T8): the OTGW firmware's per signal, EMS-ESP's
        boiler data for all; none on any other connection, or without the topics."""
        panel = self.config.panel
        topics = {
            "mqtt_top": panel.mqtt_top,
            "mqtt_node": panel.mqtt_node,
            "ems_esp_base": panel.ems_esp_base,
        }
        signals = mqtt_signals(self.hass, self.config.signals)
        return report_topics(self.readings, topics, signals)

    def freshness_limits(self) -> dict[Signal, float | None]:
        """Each mapped signal's age limit now."""
        return {signal: self.max_age(signal) for signal in self.config.signals}

    def _observe_rhythms(self, snapshot: BoilerSnapshot) -> None:
        """One look at every source's rhythm (I6): the mapped signals, and the weather entity."""
        for signal, reading in snapshot.readings.items():
            key = signal.value
            self._rhythms[key] = observe(
                self._rhythms.get(key, Rhythm()),
                reading.reported_at,
                reading.value,
                reading.changed_at,
            )
        if self.config.weather:
            weather = weather_from_state(self.hass.states.get(self.config.weather))
            self._rhythms[WEATHER_RHYTHM] = observe(
                self._rhythms.get(WEATHER_RHYTHM, Rhythm()),
                weather.reported_at,
                weather.value,
                weather.changed_at,
            )

    def _judged_water(self) -> str | None:
        """W32: whose water a long burn is judged by now, by the history's last word: ``None`` in a
        house with one water; nobody's (an empty ID) where nobody calls or it is not known. Where
        several groups set the water, the one judged so far, else the main curve's."""
        if not self.waters.several:
            return None
        last = self.history.water.last
        given = None if last is None else last.value
        if not given:
            return ""
        return next((g for g in (self.long_run.group, MAIN_GROUP) if g in given), given[0])

    def water_name(self, group: str | None) -> str | None:
        """W32: a group of water as an entity and an event's evidence name it: ``MAIN_CURVE``, a
        circuit's name, "<circuit>: underfloor" for the floor rooms of a straight circuit with
        water of their own; ``None`` for the device's water, or nobody's."""
        if not group or group == DEVICE_WATER:
            return None
        if group == MAIN_GROUP:
            return MAIN_CURVE
        path = f"component.{DOMAIN}.entity.binary_sensor.long_burn.state_attributes.water_of.state"
        for circuit_id, name in self.config.circuit_names.items():
            if group == circuit_group(circuit_id):
                return name
            if group == floor_group(circuit_id):
                return f"{name}: {self.texts.get(f'{path}.underfloor', 'underfloor')}"
        return group

    def _follow_long_run(
        self,
        snapshot: BoilerSnapshot,
        zones: Mapping[str, ZoneState],
        flame: bool | None,
        now: float,
        installation: Installation,
    ) -> None:
        """G11 E, a look at every refresh: the rooms counted — heating, known — against the flow,
        the setpoint (control's written one, else the boiler's CH setpoint) and the modulation.
        Information on its binary sensor; the power limit a warning repair issue too. The counts
        kept for 0.4's tuning, the correction's hours at its limit among them. A room whose
        temperature is not trusted is not judged (I12, decision 8). I16.1: a room VT holds off —
        for its window, say — is watched for its window only; an underfloor room as its circuit
        lists it; whether anything asks for heat — VT's call as its helper shows it, the setpoint —
        and whether the tank charges. I16.2: as a class comes on, its evidence is taken for the
        journal — I20.3: one class per run, changed only once another has held; I20.7: with the
        rooms whose thermometer is quiet. W32: with more than one water, only the rooms whose
        water the boiler gives now are judged, and the burn is of that water."""
        waters, group = self.waters, self._judged_water()

        def hers(zone_id: str) -> bool:
            return group is None or group == DEVICE_WATER or waters.has(group, zone_id)

        underfloor = {z.zone_id for z in installation.zones if z.emitter is EmitterType.UNDERFLOOR}
        # A room whose window hold runs is kept watched, though VT has not turned it back on yet.
        holding = {zone for zone, watch in self.long_run.watch if watch.window}
        rooms = [
            RoomLook(
                zone.zone_id,
                None if zone.room_sensor_lost else zone.temperature,
                zone.target,
                is_short(zone),
                window_open=zone.window_open,
                window_since=zone.window_since,
                underfloor=zone.zone_id in underfloor,
                judged=zone.heating_enabled is True
                and not zone.room_sensor_lost
                and hers(zone.zone_id),
                demand=zone.demand,
                humidity=zone.humidity,  # I20.4: for the why only
            )
            for zone in zones.values()
            if zone.is_known(now, ZONE_MAX_AGE_S)
            and (zone.heating_enabled is True or zone.window_open or zone.zone_id in holding)
        ]
        setpoint = self._water_setpoint(snapshot)
        helper = self.config.vt_boiler_helper
        asking = asks_for_heat(
            None if helper is None else _vt_call(self.hass.states.get(helper)),
            setpoint,
            [room.target for room in rooms],
        )
        before = self.long_run
        self.long_run = follow_long_run(
            before,
            now,
            flame,
            snapshot.number(Signal.FLOW, self._max_age(Signal.FLOW)),
            setpoint,
            snapshot.number(Signal.MODULATION, self._max_age(Signal.MODULATION)),
            rooms,
            asking,
            self.dhw_now(snapshot),
            group,
            held=self._keeps_heat_back(now),
        )
        step = 0.0 if self._long_run_at is None else min(max(0.0, now - self._long_run_at), 600.0)
        self._long_run_at = now
        found = self.long_run.found
        totals = tally(self.long_run_totals, before, self.long_run, step)
        if self._correction_at_limit():
            key = "correction_at_limit_hours"
            totals[key] = totals.get(key, 0.0) + step / 3600.0
        if totals != self.long_run_totals:
            self.long_run_totals = totals
            self.schedule_save(SLOW_SAVE_DELAY_S)
        if found is not before.found:
            if found is None:
                _LOGGER.info("The long burn without warming is over")
            else:
                _LOGGER.info(
                    "A long burn without warming: %s (%s)",
                    found.value,
                    ", ".join(self.link.zone_names(self.long_run.rooms_named)),
                )
            if found is None and flame is None and before.found is LongRunClass.POWER_LIMIT:
                # I24.1: the flame unknown ends the run, not its issue — kept until the flame
                # is known again, then going with its burn as a restored one does.
                self._power_limit_carried = True
            else:
                self._show_power_limit(found is LongRunClass.POWER_LIMIT)
            run = self.long_run
            # Of another water's rooms, only those whose window plays a part are told.
            windows = {zone for zone, watch in run.watch if watch.window}
            told = [room for room in rooms if hers(room.zone_id) or room.zone_id in windows]
            self._keep_why(
                "long_burn",
                lambda: long_run_why(
                    run,
                    told,
                    {room.zone_id: self.link.zone_name(room.zone_id) for room in told},
                    _emitters(installation),
                    self._outdoor_now(snapshot),
                    quiet_rooms(zones.values(), now),
                    self.water_name(group),
                ),
            )
        if self._power_limit_carried and found is None and flame is False:
            # I24.1: the burn the issue named is over — the flame known off, as a power limit
            # found in this run goes with the flame. An unknown flame changes nothing.
            self._show_power_limit(False)
        paused = self.long_run.paused_by
        if bool(paused) is not bool(before.paused_by):
            if paused:
                _LOGGER.info(
                    "The long burn's 'water too cool' paused for a window: %s",
                    ", ".join(self.link.zone_names(paused)),
                )
            else:
                _LOGGER.info("The long burn's 'water too cool' judged again")

    def _keep_why(self, subject: str, take: Callable[[], Why | None]) -> None:
        """I16.2: an event's evidence, taken as it comes on — or none as it goes — for the
        journal's entry; a failure to take it is logged and changes nothing else."""
        self.whys.pop(subject, None)
        try:
            why = take()
        except Exception:  # the why only tells: it never disturbs the monitor
            count_failed(self.hass, "why")
            _LOGGER.exception("The evidence of %s could not be taken", subject)
            return
        if why is not None:
            self.whys[subject] = why

    def _outdoor_now(self, snapshot: BoilerSnapshot) -> float | None:
        """The outdoor temperature now, for an event's evidence (I16.2): the boiler's outdoor
        sensor, else the weather entity's."""
        outdoor = snapshot.number(Signal.OUTDOOR, self._max_age(Signal.OUTDOOR))
        if outdoor is None and self.config.weather:
            outdoor = read_weather_temperature(self.hass, self.config.weather).value
        return outdoor

    # --- I16.4: frequent starts by their trigger -----------------------------------------

    def monitor_options(self) -> MonitorOptions:
        """The monitor's options with VT's activation delay as VT's settings give it now: where
        the rooms' call stands in for VT's helper, a heating start's "shortly before" reaches that
        much further (``core.starts``); and the rest that makes a stop as the last refresh found
        it (I20.2: the breaks' rests, as I20.1's stops). Read on the event loop."""
        stops = self.data.stops if self.data is not None else StopsLook()
        return replace(
            self.config.monitor.monitor,
            vt_delay_s=self.link.activation_delay(),
            vt_thresholds_decide=not zone_boiler_demand_set_up(self.hass),
            rest_s=stops.rest_s,
        )

    def _boiler_load(self, snapshot: BoilerSnapshot) -> BoilerLoad:
        """The boiler's lowest output against the house's load now (``core.starts``): the
        output, the outdoor temperature from which the house needs less (a trusted building
        model's), the outdoor now."""
        basis = LoadBasis.from_parameters(self.parameters)
        return BoilerLoad(basis.min_power_kw, basis.crossover, self._outdoor_now(snapshot))

    def _look_at_starts(
        self, alarm: Alarm, analysed: Analysis | None, snapshot: BoilerSnapshot, now: float
    ) -> StartsLook | None:
        """While frequent starts are raised, the starts of their window — the last hour for the
        alarm, the last 3 h for the warning — by trigger, as the last analysis classed them,
        with their likely cause; ``None`` otherwise."""
        window = alarm_window(alarm.level) if alarm.active else None
        if window is None or analysed is None:
            return None
        load = self._boiler_load(snapshot)
        short = self.config.monitor.monitor.short_burn_s
        look = look_at_starts(
            analysed.starts,
            now,
            window,
            load.minimum_above_load,
            short,
            self.history.water,
            self.waters,
        )
        if zone_boiler_demand_set_up(self.hass):
            look = replace(look, cause=without_thresholds(look.cause))
        return look

    def _follow_starts(self, before: Alarm | None, snapshot: BoilerSnapshot, now: float) -> None:
        """I16.4: as frequent starts come on or change their level, the evidence and the likely
        cause, for the journal's entry; as they clear, none. While they cannot be judged, what
        was kept stays, as the journal keeps the event."""
        key = f"alarm_{AlarmKind.FREQUENT_STARTS.value}"
        alarm = self._alarms.get(AlarmKind.FREQUENT_STARTS)
        if alarm is None or alarm.active is None:
            return
        if not alarm.active:
            self.whys.pop(key, None)
            self.findings.pop(key, None)
            return
        if before is not None and before.active and before.level is alarm.level:
            return
        look = self._starts_look
        self.findings.pop(key, None)
        if look is not None and look.cause is not None:
            self.findings[key] = look.cause.value
        self._keep_why(key, lambda: None if look is None else self._starts_why(look, snapshot, now))

    def _starts_why(self, look: StartsLook, snapshot: BoilerSnapshot, now: float) -> Why | None:
        """The evidence of frequent starts (``core.starts.starts_why``): VT's two thresholds as
        read from the entities the user picked — the owner's exception, for the analyses and
        the advice only (I16.3) — its activation delay, each room's load and answer. With Zone
        Boiler Demand set up the thresholds are not read, so no room is judged by them. W66: a
        room marked as too small to heat alone is told so in place of the thresholds' answer
        (``_answers_marked``)."""
        thresholds = VtThresholds()
        if not zone_boiler_demand_set_up(self.hass):
            picked = picked_vt_thresholds(self.config_entry.options) or {}
            thresholds = read_vt_thresholds(self.hass, picked.get("devices"), picked.get("power"))
        rooms = {
            load.zone_id: (load, zone_call(load, thresholds)) for load in self.link.zone_loads()
        }
        setup = VtSetup(thresholds, self.link.activation_delay(), rooms)
        zones = {room.zone_id for start in look.starts for room in start.rooms} | set(rooms)
        options = self.config.monitor.monitor
        why = starts_why(
            look.starts,
            look.window_s,
            setup=setup,
            load=self._boiler_load(snapshot),
            names={zone: self.link.zone_name(zone) for zone in sorted(zones)},
            link_s=options.start_link_s,
            short_s=options.short_burn_s,
            cause=look.cause,
        )
        return _answers_marked(why, self.small_rooms)

    def _follow_windows(self, zones: Mapping[str, ZoneState], now: float) -> set[str]:
        """I12.10: each room's readings kept and its window followed at every look (the critical
        zone's window rule, ``core.critical_zone``); the rooms it holds off now."""
        held: set[str] = set()
        for zone_id, zone in zones.items():
            readings = keep_readings(self._room_readings.get(zone_id, ()), now, zone.temperature)
            self._room_readings[zone_id] = readings
            hold = follow_window(
                self._windows.get(zone_id, WindowHold()),
                zone.window_open,
                now,
                readings,
                zone.temperature,
                zone.target,
            )
            self._windows[zone_id] = hold
            if hold.held:
                held.add(zone_id)
        return held

    def _water_setpoint(self, snapshot: BoilerSnapshot) -> float | None:
        """The setpoint the flow is judged against (G11 E): the one control wrote while it holds
        the boiler, else the boiler's CH setpoint signal."""
        control = self.control
        if control is not None and control.holding:
            written = control.status.requested
            if written is not None:
                return written
        return snapshot.number(Signal.CH_SETPOINT, self._max_age(Signal.CH_SETPOINT))

    def _correction_at_limit(self) -> bool:
        control = self.control
        if control is None or not control.options.configured:
            return False
        limit = control.options.loop.control.correction_max_k
        return control.status.correction >= limit - 1e-9 and control.status.correction > 0

    def _show_power_limit(self, shown: bool) -> None:
        """G11 E: the boiler at its power limit — a warning repair issue naming the rooms; it
        goes with the class. I24.1: advice, which lasts through a reload or a restart."""
        self._power_limit_carried = False
        if not shown:
            self.advice.drop(POWER_LIMIT_ISSUE)
            return
        named = self.long_run.rooms_named
        self.advice.show(
            Advice(
                POWER_LIMIT_ISSUE,
                POWER_LIMIT_ISSUE,
                {
                    "zones": ", ".join(self.link.zone_names(named)),
                    "entities": ", ".join(named),
                    # I14.13: how far below its setpoint the water stays, in Home Assistant's
                    # unit.
                    "gap": format_difference(HOLDING_K, self.system),
                },
            )
        )

    def _compute(self, now: float) -> MonitorData:
        config = self.config
        snapshot = self.transport.snapshot(now)
        self._observe_rhythms(snapshot)
        self._warn_stuck_draws(snapshot)
        self._warn_stuck_requests(now)
        health = check_signals(snapshot, self.freshness_limits())
        mapped = frozenset(config.signals)
        has_rates = self._has_rates()
        flow = snapshot.number(Signal.FLOW)
        flow_reading = snapshot.reading(Signal.FLOW)
        flow_fresh = flow_reading.is_fresh(now, self._max_age(Signal.FLOW))
        return_temp = snapshot.number(Signal.RETURN, self._max_age(Signal.RETURN))
        dhw = self.dhw_takes_heat(snapshot)

        # I12.11: the rooms VT hands over now, on their circuits as the options map them.
        rooms = self.link.rooms()
        installation = config.installation.with_rooms(rooms)
        zone_states = {room: self.link.zone(room) for room in rooms}
        self.record_rooms(zone_states.values(), now)
        flame = snapshot.flag(Signal.FLAME, self._max_age(Signal.FLAME))
        self._follow_long_run(snapshot, zone_states, flame, now, installation)
        heats: dict[str, list[Heat]] = {room: [] for room in rooms}
        circuits_of: dict[str, list[str]] = {room: [] for room in rooms}
        for zone in installation.zones:
            state = zone_states[zone.zone_id]
            circuit = installation.circuit(zone.circuit_id)
            assert circuit is not None  # the config was validated
            circuit_flow = None
            own_stale = False
            flow_entity = config.circuit_flow_entities.get(circuit.circuit_id)
            if flow_entity is not None:
                reading = read_temperature(self.hass, flow_entity)
                if reading.is_fresh(now, self._max_age(Signal.FLOW)):
                    circuit_flow = reading.value
                else:
                    own_stale = reading.value is not None  # a value, too old: not unknown
            supply = circuit_supply(
                circuit,
                flow,
                flow_fresh,
                circuit_flow,
                flow_mapped=Signal.FLOW in mapped,
                own_mapped=flow_entity is not None,
                own_stale=own_stale,
            )
            heat = heat_available(
                supply,
                flame,
                circuit_return(circuit, return_temp),  # a mixed circuit's is not the boiler's
                state.temperature,
                dhw,
                self._heat.get((zone.zone_id, zone.circuit_id)),
                flame_mapped=Signal.FLAME in mapped,
            )
            self._heat[zone.zone_id, zone.circuit_id] = heat.available
            heats[zone.zone_id].append(heat)
            circuits_of[zone.zone_id].append(zone.circuit_id)
        # A zone split between circuits takes heat through either (I8.8b); a room no circuit
        # lists, among several, cannot be told (I12.11).
        views = {}
        for zone_id, found in heats.items():
            heat = heat_through_any(found)
            views[zone_id] = ZoneView(
                zone_id,
                self.link.zone_name(zone_id),
                tuple(circuits_of[zone_id]),
                zone_states[zone_id],
                heat,
            )

        held = self._follow_windows(zone_states, now)
        for circuit in installation.circuits:
            members = [zone_states[z.zone_id] for z in installation.zones_in(circuit.circuit_id)]
            self._critical[circuit.circuit_id] = critical_zone(
                circuit.circuit_id,
                members,
                now,
                ZONE_MAX_AGE_S,
                self._critical.get(circuit.circuit_id),
                held=held,
            )

        known_zones = [z for z in zone_states.values() if z.is_fresh(now, ZONE_MAX_AGE_S)]
        # W62: whether every zone can tell its way for the water (a valve's opening, a relay) —
        # by its thermostat's kind and settings, not by what it reads at this moment: a valve
        # lost for a while does not switch the low-flow warning off.
        zone_valves = all(z.water_path_told for z in known_zones) if known_zones else None
        # The configuration's view — which entities exist — and what is known now (Y4).
        feature_states = self._features(mapped, config.weather is not None, has_rates, zone_valves)
        healthy = frozenset(s for s in mapped if health[s].status is SignalStatus.OK)
        features_now = self._features(
            healthy,
            self._weather_known(),
            has_rates,
            zone_valves,
            zone_data=bool(known_zones),
            read_back=self._read_back_serves(),
        )
        raised_before = self._alarms.get(AlarmKind.FREQUENT_STARTS)
        self._alarms = self._current_alarms(snapshot, now, list(zone_states.values()))
        self._follow_starts(raised_before, snapshot, now)
        # No zone known while Home Assistant starts is VT not started yet (PB-53).
        self._zone_watch = follow_zones(
            self._zone_watch,
            list(zone_states.values()),
            now,
            ZONE_MAX_AGE_S,
            starting=self.hass.state is not CoreState.running,
            outside=config.installation.outside_zones,
        )
        if self.control is None:
            # No control unit (monitor only, or one that only hands back): the monitor tells, with
            # the waits the control unit has.
            due = no_zone_issue_due(self._zone_watch, now)
            self.report_no_zone_known("monitor" if due else None)
            self.report_silent_rooms(silent_rooms(self._zone_watch, now))
        alarms = dict(self._alarms)
        alarms.update(self.trends(now))
        self._follow_notices(snapshot, alarms, now)
        wall = self._follow_wall_thermostat(snapshot, now)
        start = now - HISTORY_DAYS * DAY
        # I20.1: a stop is a rest longer than one room-control period — VT's longest cycle, 10
        # min, the boiler's anti-cycling time where the user gives it (``core.stops``).
        anti_cycling = config.monitor.alarms.anti_cycling_min
        anti_cycling_s = None if anti_cycling is None else max(0.0, anti_cycling) * MINUTE
        stops = look_at_stops(
            self.history,
            now,
            start,
            rest_period_s((zone.cycle_s for zone in zone_states.values()), anti_cycling_s),
        )
        before = self.data.stops if self.data is not None else StopsLook()
        if bool(stops.rooms_keep_calling) is not bool(before.rooms_keep_calling):
            self._keep_why(
                "rooms_keep_calling",
                lambda: keep_calling_why(
                    self.history,
                    stops,
                    now,
                    start,
                    zone_states,
                    {zone: self.link.zone_name(zone) for zone in stops.rooms_keep_calling},
                    _emitters(installation),
                    self._outdoor_now(snapshot),
                    snapshot.number(Signal.FLOW, self._max_age(Signal.FLOW)),
                    self._water_setpoint(snapshot),
                ),
            )
        return MonitorData(
            now=now,
            snapshot=snapshot,
            health=health,
            features=feature_states,
            connected=link_connected(health, self._relay_reachable()),
            zones=views,
            critical=dict(self._critical),
            alarms=alarms,
            analysis=self.analysis,
            monitoring_since=self.monitoring_since,
            forecast_snapshots=self.forecasts.store.count() if self.forecasts else 0,
            capabilities=self.link.capabilities(),
            parameters=self.parameters,
            lowest_water=self.lowest_water,
            wall_thermostat=wall,
            features_now=features_now,
            stops=stops,
            starts=self._starts_look,
            early=dict(self.early),
            resets=self.reset_looks(now),
        )

    def configured_features(self) -> dict[Feature, FeatureState]:
        """The feature table by the configuration alone — what entities are created from: the
        zones' valves, known only once they report, never keep an entity from being created."""
        return self._features(
            frozenset(self.config.signals), self.config.weather is not None, self._has_rates(), None
        )

    def _has_rates(self) -> bool:
        return all(
            self.parameters.value(key) is not None
            for key in (ParameterKey.GAS_AT_MIN_POWER, ParameterKey.GAS_AT_MAX_POWER)
        )

    def _features(
        self,
        mapped: frozenset[Signal],
        has_weather: bool,
        has_rates: bool,
        zone_valves: bool | None,
        *,
        zone_data: bool | None = None,
        read_back: bool | None = None,
    ) -> dict[Feature, FeatureState]:
        """The feature table (the missing-data rule, Y4) for ``mapped`` signals: by default
        what the options give — rooms, which are VT's and known only at run time (I12.11), taken
        as there; the control's read-back configured — or, given, what is known now."""
        config = self.config
        control = config.control
        kind: ControlKind | None = None
        if control.configured:
            kind = ControlKind.RELAY if control.write_path is WritePath.RELAY else ControlKind.WATER
        circuits = config.installation.circuits
        # SB-32: the too-hot alarm judges a circuit with a maximum by its own flow sensor, or by
        # the boiler's flow where the circuit is unmixed; a passive one with neither is not
        # measured.
        capped = [c for c in circuits if c.max_flow is not None]
        return features(
            mapped,
            has_weather,
            has_rates,
            add_water=config.monitor.alarms.add_water_below is not None,
            pressure_high=config.monitor.alarms.pressure_high is not None,
            bypass=config.installation.boiler.bypass,
            zone_valves=zone_valves,
            zone_data=True if zone_data is None else zone_data,
            gateway=self.transport.gated,
            has_dhw=config.monitor.monitor.has_dhw,
            condensing=config.installation.boiler.condensing,
            # I6 (decision 7): an electric boiler has no ignition to judge.
            burner=config.panel.heat_source is None or config.panel.heat_source.burns_fuel,
            gas_use=config.gas_use,  # I14.7
            control=kind,
            # The option as the user left it: a relay's correction is off for want of water
            # control, not by the option.
            comfort_correction=kind is not ControlKind.WATER
            or control.loop.control.comfort_correction,
            # I22: not offered in this version — told so, never as an option turned off.
            comfort_offered=comfort_correction_offered(),
            circuit_maximum=any(c.max_flow is not None for c in circuits),
            circuit_flow=bool(config.circuit_flow_entities),
            circuit_maximum_unmixed=not capped or any(c.unmixed for c in capped),
            circuit_maximum_flow=any(c.circuit_id in config.circuit_flow_entities for c in capped),
            wall_thermostat=wall_thermostat_applies(control),
            read_back=config.setpoint_read_back is not None if read_back is None else read_back,
            power_threshold=control.relay.heats_above_w is not None,
            shared=config.shared_signals,
        )

    def _weather_known(self) -> bool:
        """The weather entity configured and its state known now."""
        weather = self.config.weather
        state = self.hass.states.get(weather) if weather else None
        return state is not None and state.state not in UNAVAILABLE_STATES

    def _read_back_serves(self) -> bool:
        """Control's read-back stands for the CH setpoint now: while the plugin sets the water
        (X6)."""
        unit = self.control
        plugin = unit is not None and not unit.hand_back_only and unit.controlling
        return plugin and self.config.setpoint_read_back is not None

    def _follow_wall_thermostat(self, snapshot: BoilerSnapshot, now: float) -> WallFallback | None:
        """The wall thermostat on a gateway with an OpenTherm thermostat: what it keeps after a
        hand-back, from the optional signal; its repair issue once low or unknown for 30
        minutes, whether control is on or off — after a hand-back it heats the house anyway.
        ``None`` (and no issue) without such a thermostat."""
        if not wall_thermostat_applies(self.config.control):
            self._wall_since = None
            self._report_wall(None)
            return None
        fallback = wall_thermostat_fallback(
            snapshot.is_mapped(Signal.ROOM_SETPOINT),
            snapshot.number(Signal.ROOM_SETPOINT, self._max_age(Signal.ROOM_SETPOINT)),
        )
        self._wall_since = wall_warning_since(self._wall_since, fallback, now)
        self._report_wall(fallback if wall_issue_due(self._wall_since, now) else None)
        return fallback

    def _report_wall(self, fallback: WallFallback | None) -> None:
        """The wall thermostat's repair issue for ``fallback`` (low or unknown); ``None``
        deletes it. Raised anew when its kind changes."""
        wanted: tuple[str, dict[str, str]] | None = None
        if fallback is not None and fallback.warning is WallWarning.UNKNOWN:
            wanted = (f"{WALL_ISSUE}_unknown", {})
        elif (
            fallback is not None
            and fallback.warning is WallWarning.LOW
            and fallback.setpoint is not None
        ):
            wanted = (
                WALL_ISSUE,
                {
                    "value": format_temperature(fallback.setpoint, self.system),
                    "limit": format_temperature(WALL_THERMOSTAT_LOW, self.system),
                },
            )
        self._wall_issue = self._set_issue(WALL_ISSUE, self._wall_issue, wanted)

    def _set_issue(
        self,
        key: str,
        raised: tuple[str, dict[str, str]] | None,
        wanted: tuple[str, dict[str, str]] | None,
    ) -> tuple[str, dict[str, str]] | None:
        """A warning repair issue (not fixable) under ``key``: ``wanted`` — its translation
        key and placeholders — or deleted with ``None``; written only when it changes, and
        raised anew (deleted first) when its translation key does."""
        if wanted == raised:
            return raised
        issue_id = f"{key}_{self.config_entry.entry_id}"
        if wanted is None or (raised is not None and raised[0] != wanted[0]):
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        if wanted is not None:
            translation_key, placeholders = wanted
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                is_persistent=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=translation_key,
                translation_placeholders=placeholders,
            )
        return wanted

    @property
    def analysis_failing(self) -> bool:
        """The periodic analysis failed at its last run (PB-18): its results are getting old."""
        return ANALYSIS_JOB in self._failing

    def trends(self, now: float) -> dict[AlarmKind, Alarm]:
        """The trend alarms of the last analysis (PB-18). Once it is older than
        ``ANALYSIS_BURNS_MAX_AGE_S`` — it has stopped, or fails at every run — none is judged:
        each keeps its last state for ``UNKNOWN_HOLD_S`` after that analysis, then is unknown
        (S-16), never its last state for good."""
        analysed = self.analysis
        if analysed is None:
            return {}
        if now - analysed.at <= ANALYSIS_BURNS_MAX_AGE_S:
            return dict(analysed.trends)
        return {
            kind: settle(Alarm(kind, None, limit=trend.limit, reason=UNKNOWN_INPUT), trend, now)
            for kind, trend in analysed.trends.items()
        }

    def outdoor_check(self, now: float) -> OutdoorCheck | None:
        """The last analysis' outdoor-sensor check, kept for ``UNKNOWN_HOLD_S`` after that
        analysis, then unknown (PB-18): an analysis that stopped or keeps failing judges it no
        longer."""
        analysed = self.analysis
        if analysed is None or now - analysed.at >= UNKNOWN_HOLD_S:
            return None
        return analysed.outdoor

    def heating_starts(self, now: float) -> tuple[float, ...] | None:
        """The heating starts the comfort correction's rule 3 judges by (decision 11 of 0.2.3):
        the burns of the last analysis seen to begin within its window — hot-water draws left
        out, a burn of unknown kind counted. ``None`` before the first analysis or once it has
        stopped: the correction then does not rise. They lag by up to one analysis."""
        analysed = self.analysis
        if analysed is None or now - analysed.at > ANALYSIS_BURNS_MAX_AGE_S:
            return None
        return heating_starts(analysed.day.burns, now)

    def window_hold(self, zone_id: str) -> WindowHold:
        """VD5: a room's window as the critical zone's window rule saw it at the last look
        (I12.10): open, closed while the room warms back, or neither."""
        return self._windows.get(zone_id, WindowHold())

    def zones_call(
        self, picked: Mapping[str, str | None] | None, now: float
    ) -> tuple[VtThresholds, tuple[ZoneCallView, ...]]:
        """I16.3: VT's two thresholds as read from the entities ``picked`` (by
        ``VT_THRESHOLD_FIELDS``' names: "devices", "power"), and each room's answer — can it call
        the boiler by itself — with its wait at full demand over the day and the week, from the
        history kept, VT's activation delay left out of each wait (``vt_activation_delay``, 0
        where not known). Information only, worked out when asked (the page, the diagnostics).
        No room is judged where Zone Boiler Demand is set up: it, not VT's thresholds, decides
        which room calls."""
        picked = picked or {}
        thresholds = read_vt_thresholds(self.hass, picked.get("devices"), picked.get("power"))
        if zone_boiler_demand_set_up(self.hass):
            return thresholds, ()
        grace = self.link.activation_delay() or 0.0
        return thresholds, judge_zones(self.link.zone_loads(), thresholds, self.history, now, grace)

    def control_now(self) -> ControlOptions:
        """The control options as they apply now: the curve's outdoor mean (I13.8) from the rooms
        VT hands over (``with_rooms_curve``)."""
        config = self.config
        return with_rooms_curve(config.control, config.installation.with_rooms(self.link.rooms()))

    def dhw_takes_heat(self, snapshot: BoilerSnapshot) -> bool | None:
        """Hot water taking the heat from the rooms now: hot water running where it has
        priority (I6, decision 8) — a combi, a tank charged through a three-way valve. Without
        priority — a buffer, a tank charged in parallel — the rooms keep their heat: never."""
        if not self.config.panel.dhw_priority:
            return False
        return self.dhw_now(snapshot)

    def dhw_now(self, snapshot: BoilerSnapshot) -> bool | None:
        """DHW running now: its own signal, else flame on without heating demand from the CH
        signal; otherwise unknown. Each flag is read by its own age limit, for the monitor and
        control alike (one freshness rule, X2): a stale one is unknown. Control judges a draw by
        ``draw_now``."""
        return self._draw(snapshot, judged=False).dhw

    def draw_now(self, snapshot: BoilerSnapshot) -> bool | None:
        """I19.3: hot water now as control judges a draw — the guards, the hand-back's watch, "no
        sign the boiler heats" and the comfort correction: as ``dhw_now``, but a run read on for
        longer than ``STUCK_DRAW_S`` without a break is no draw (``core.stuck_draw``)."""
        return self._draw(snapshot, judged=True).dhw

    def _draw(self, snapshot: BoilerSnapshot, *, judged: bool) -> DrawSeen:
        """Hot water now (``core.stuck_draw.judge_draw``); ``judged``: with the history that
        tells a run too long to be a draw."""
        if not self.config.monitor.monitor.has_dhw:
            return DrawSeen(False)  # declared: the boiler heats no hot water
        history = self.history
        return judge_draw(
            snapshot.flag(Signal.DHW_ACTIVE, self._max_age(Signal.DHW_ACTIVE)),
            snapshot.flag(Signal.FLAME, self._max_age(Signal.FLAME)),
            snapshot.flag(Signal.CH_ACTIVE, self._max_age(Signal.CH_ACTIVE)),
            snapshot.t,
            DrawHistory(
                history.signal(Signal.DHW_ACTIVE),
                history.signal(Signal.FLAME),
                history.signal(Signal.CH_ACTIVE),
            )
            if judged
            else None,
        )

    def _warn_stuck_draws(self, snapshot: BoilerSnapshot) -> None:
        """I19.3: a warning naming "hot water active" read on, or "heating active" read off
        while the flame burns, for longer than ``STUCK_DRAW_S`` without a break — kept until
        the signal does the other thing once (``core.stuck_draw.still_warned``)."""
        seen = self._draw(snapshot, judged=True)
        hours = f"{STUCK_DRAW_S / HOUR:g}"
        for key, signal, stuck, clears_on in (
            (DHW_STUCK_ISSUE, Signal.DHW_ACTIVE, seen.signal_stuck, False),
            (HEATING_STUCK_ISSUE, Signal.CH_ACTIVE, seen.heating_stuck, True),
        ):
            entity = self.config.signals.get(signal)
            reading = snapshot.flag(signal, self._max_age(signal))
            warned = entity is not None and still_warned(
                self._stuck_warned.get(key, False), stuck, reading, clears_on
            )
            self._stuck_warned[key] = warned
            shown = {"entity": self._entity_name(entity), "hours": hours} if entity else None
            self._show_notice(key, warned, shown)

    def _warn_stuck_requests(self, now: float) -> None:
        """I19.5: one warning naming each circuit whose request entity has read on for longer
        than ``STUCK_REQUEST_S`` without a break, with its entity — each kept until its entity
        reads off once (``core.stuck_draw.still_warned``). The run's start comes from the
        history; control does not change (``core.stuck_request``)."""
        names = self.config.circuit_names
        stuck: list[str] = []
        for circuit, entity in self.config.circuit_request_entities.items():
            key = f"{REQUEST_STUCK_ISSUE}.{circuit}"
            reading = read_on_off(self.hass, entity)
            history = self.history.circuits_asking.get(entity, Series())
            warned = still_warned(
                self._stuck_warned.get(key, False),
                request_stuck(history, reading, now),
                reading,
                False,
            )
            self._stuck_warned[key] = warned
            if warned:
                stuck.append(f"{names.get(circuit, circuit)}: {self._entity_name(entity)}")
        shown = {"circuits": "; ".join(stuck), "hours": f"{STUCK_REQUEST_S / HOUR:g}"}
        self._show_notice(REQUEST_STUCK_ISSUE, bool(stuck), shown)

    def _current_alarms(
        self, snapshot: BoilerSnapshot, now: float, zones: list[ZoneState]
    ) -> dict[AlarmKind, Alarm]:
        """The monitor's current alarms, each from readings within their own age limits. What
        cannot be judged holds its state for an hour, then shows unknown (S-16)."""
        alarms: dict[AlarmKind, Alarm] = {}
        limits = self.config.monitor.alarms
        previous = self._alarms
        if snapshot.is_mapped(Signal.PRESSURE):
            pressure = snapshot.number(Signal.PRESSURE, self._max_age(Signal.PRESSURE))
            alarms.update(
                pressure_alarms(
                    pressure, limits.add_water_below, limits.pressure_high, previous, now
                )
            )
        if snapshot.is_mapped(Signal.FLUE_GAS) and self.config.installation.boiler.condensing:
            flue = snapshot.number(Signal.FLUE_GAS, self._max_age(Signal.FLUE_GAS))
            kind = AlarmKind.FLUE_GAS_HIGH
            alarms[kind] = banded_alarm(kind, flue, limits.flue_gas, previous.get(kind), now)
        # Heating burns only: a combi's short hot-water draws are no ignition problem, and a
        # burn of unknown kind is counted apart (P47). P-80: the burns of the last day as the
        # analysis classified them, every five minutes — not again at every refresh; they lag
        # by up to one analysis, which is enough for information. Before the first analysis,
        # or once it has stopped, there are none to judge by: unknown.
        options = self.config.monitor.monitor
        analysed = self.analysis
        if analysed is not None and now - analysed.at > ANALYSIS_BURNS_MAX_AGE_S:
            analysed = None  # the analysis has stopped: its burns are too old to judge by
        flame = self.history.signal(Signal.FLAME)
        burns = (
            [burn for burn in analysed.day.burns if burn.kind in CH_KINDS]
            if analysed is not None
            else []
        )
        kind = AlarmKind.FREQUENT_STARTS
        alarms[kind] = frequent_starts(
            burns,
            now,
            # The owner's decision of 2026-11-30: the boiler's anti-cycling time, where given.
            limit=starts_limit(limits.anti_cycling_min),
            previous=previous.get(kind),
            known_s=known_duration(flame, now - HOUR, now) if analysed is not None else 0.0,
            sustained_known_s=(
                known_duration(flame, now - SUSTAINED_S, now) if analysed is not None else 0.0
            ),
        )
        self._starts_look = self._look_at_starts(alarms[kind], analysed, snapshot, now)
        kind = AlarmKind.UNSTABLE_IGNITION
        alarms[kind] = unstable_ignition(
            burns,
            now,
            demand=self.history.zone_calling(now - DAY, now),
            # P-81: mapped, the burns the boiler's own hysteresis ends are left out.
            flow=self.history.signals.get(Signal.FLOW),
            setpoint=self.history.signals.get(Signal.CH_SETPOINT),
            previous=previous.get(kind),
            known_s=known_duration(flame, now - DAY, now) if analysed is not None else 0.0,
            # I14.14: the boiler's own counts, where mapped, judge it instead of short burns.
            counters=[
                self.history.signals[signal]
                for signal in (Signal.FAILED_IGNITIONS, Signal.FLAME_LOSSES)
                if signal in self.history.signals
            ],
            tries=limits.ignition_tries,  # the boiler's tries before a lockout, where given
            ended_by_hold=self.history.tells_ended(),  # W61: the plugin's own stops are none
        )
        too_hot = self._circuit_too_hot(snapshot, now)
        if too_hot is not None:
            alarms[AlarmKind.CIRCUIT_TOO_HOT] = too_hot
        if snapshot.is_mapped(Signal.PUMP_RUNNING) or snapshot.is_mapped(Signal.CH_ACTIVE):
            # Each flag by its own age limit (X2): a stale one is unknown.
            pump = snapshot.flag(Signal.PUMP_RUNNING, self._max_age(Signal.PUMP_RUNNING))
            if pump is None:
                pump = snapshot.flag(Signal.CH_ACTIVE, self._max_age(Signal.CH_ACTIVE))
            # I14.8: a zone outside the boiler on purpose — a radiator left open as the
            # circuit's bypass, say — is a path for the water: its valve or relay, where it can
            # be read, counts as a room's does (W62: ``water_path``, never VT's share); one that
            # cannot be read leaves the warning unjudged unless another way stands open.
            outside = [
                self.link.zone(zone) for zone in sorted(self.config.installation.outside_zones)
            ]
            alarms[AlarmKind.LOW_FLOW] = low_flow(
                [*zones, *outside],
                pump,
                now,
                ZONE_MAX_AGE_S,
                previous.get(AlarmKind.LOW_FLOW),
                self.dhw_now(snapshot),
                self.config.installation.boiler.bypass,
                has_dhw=options.has_dhw,
                # W61 (R14): a pump that only runs on after the burner gets longer.
                flame=snapshot.flag(Signal.FLAME, self._max_age(Signal.FLAME)),
                circuit_way=self._circuit_takes_water(),
            )
        alarms[AlarmKind.OUTDOOR_SILENT] = self._outdoor_silent(
            now, previous.get(AlarmKind.OUTDOOR_SILENT)
        )
        return alarms

    def _circuit_takes_water(self) -> bool:
        """Whether a circuit run by other automation takes the boiler's water its own way now, for
        the low-flow warning: ticked so, asking by its entity, and its way not read shut — by the
        rule the guard of open valves lets it pass with (``circuits_passing``), control off too. A
        request or a way that cannot be read is none."""
        config = self.config
        requests, ways = config.circuit_request_entities, config.circuit_way_entities
        circuits = [
            OtherAutomation(
                c.circuit_id,
                requests=c.circuit_id in requests,
                own_way=c.own_way,
                way_told=c.circuit_id in ways,
            )
            for c in config.installation.circuits
            if c.control is CircuitControl.SEPARATE
        ]
        found = circuits_passing(
            circuits,
            {circuit: read_on_off(self.hass, entity) for circuit, entity in requests.items()},
            {circuit: read_way_open(self.hass, entity) for circuit, entity in ways.items()},
        )
        return bool(found.passing)

    # --- W21: VT gets nothing new from its outdoor sensor ------------------------------

    def _outdoor_silent(self, now: float, previous: Alarm | None) -> Alarm:
        """W21: the alarm — a warning while VT has cut, or is about to cut, the heat of a room for
        the outdoor sensor's silence (``core.vt_safety``) — and its repair issue. Information only:
        nothing here reaches control. A failure of the look is logged once per run of failures
        and leaves the alarm unjudged (held an hour, then unknown, S-16); a failure of the notice
        is logged likewise, and no other alarm, the snapshot or control feels either."""
        silence: OutdoorSilence | None = None
        try:
            silence = self.link.outdoor_silence(now)
            alarm = outdoor_silent(silence, now, previous)
        except Exception:  # the monitor goes on without this one alarm
            self._job_failed(OUTDOOR_SILENT_JOB)
            silence = None
            alarm = outdoor_silent(None, now, previous)
        else:
            self._job_works(OUTDOOR_SILENT_JOB)
        if silence is not None and silence.judged:
            self.outdoor_finding = silence
        elif alarm.active is None:  # its hold is over: nothing of the last finding is shown
            self.outdoor_finding = None
        try:
            self._show_outdoor_silent(alarm, silence)
        except Exception:  # a notice that cannot be written never stops the monitor
            self._job_failed(OUTDOOR_SILENT_NOTICE_JOB)
        else:
            self._job_works(OUTDOOR_SILENT_NOTICE_JOB)
        return alarm

    def _show_outdoor_silent(self, alarm: Alarm, silence: OutdoorSilence | None) -> None:
        """W21: the alarm's repair issue — a warning, not fixable — while the alarm is on, written
        anew when what it says changes (the sensors, since when, the rooms cut so far), deleted
        the moment the alarm is off or unknown. Where the alarm is held through a look that could
        not judge, what it said stays."""
        issue_id = f"{VT_OUTDOOR_SILENT_ISSUE}_{self.config_entry.entry_id}"
        shown = self._outdoor_silent_shown
        if alarm.active is not True:
            if shown is not None:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
                self._outdoor_silent_shown = None
            return
        if silence is not None and silence.judged and silence.rooms:
            placeholders = {
                "entity": ", ".join(self._entity_name(s) for s in silence.sensors) or "–",
                "since": "–" if silence.since is None else _local_minute(silence.since),
                "rooms": ", ".join(self.link.zone_names(silence.held)) or "–",
            }
        elif shown is not None:
            return
        else:
            placeholders = dict(_OUTDOOR_SILENT_DEFAULTS)
        if placeholders == shown:
            return
        if shown is None:
            _LOGGER.warning(
                "Versatile Thermostat has had no new value from the outdoor sensor (%s): it cuts "
                "the heating of rooms that want much heat after its safety delay",
                placeholders["entity"],
            )
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=VT_OUTDOOR_SILENT_ISSUE,
            translation_placeholders=placeholders,
        )
        self._outdoor_silent_shown = placeholders

    def outdoor_silent_attributes(self) -> dict[str, Any]:
        """W21: what the alarm's entity shows beside its level: the sensors (entity IDs), since
        when the oldest outdoor clock among the rooms that count has stood (ISO time, local), and
        the rooms VT has cut so far, by name; empty while nothing counts or the alarm cannot be
        judged."""
        silence = self.outdoor_finding
        if silence is None:
            return {"sensors": [], "silent_since": None, "rooms_held": []}
        since = (
            None
            if silence.since is None
            else dt_util.as_local(dt_util.utc_from_timestamp(silence.since)).isoformat(
                timespec="seconds"
            )
        )
        return {
            "sensors": list(silence.sensors),
            "silent_since": since,
            "rooms_held": self.link.zone_names(silence.held),
        }

    # --- Y1: the boiler's own fault, and the notifications ------------------------------

    def fault_flags(self, snapshot: BoilerSnapshot) -> dict[Signal, bool]:
        """Whether each mapped fault signal of the boiler's counts now (boiler protection): a
        known "on" within its own age limit — on the OpenTherm Gateway only while the boiler's
        fault indication reads a known "on" too (Q3.9). Unknown, unavailable or stale counts as
        no fault. Control and the notification read it alike."""
        gate = snapshot.flag(Signal.FAULT_INDICATION, self._max_age(Signal.FAULT_INDICATION))
        return {
            signal: fault_counts(
                snapshot.flag(signal, self._max_age(signal)),
                gated=signal in self.transport.gated,
                gate=gate,
            )
            for signal in FAULT_SIGNALS
            if snapshot.is_mapped(signal)
        }

    def _restore_notices(self) -> None:
        """At a start: a notification the last run left open (a reload keeps them) goes on, to
        close by its rule; one whose cause this configuration no longer has goes."""
        registry = ir.async_get(self.hass)
        applies = self._notices_that_apply()
        for key in NOTICE_ISSUES:
            issue_id = f"{key}_{self.config_entry.entry_id}"
            found = registry.async_get_issue(DOMAIN, issue_id)
            if found is None or not found.active:
                continue
            if key not in applies:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
                continue
            self._notices[key] = Notice(open=True)
            self._notice_shown[key] = None  # shown, with what it said then

    def _notices_that_apply(self) -> set[str]:
        """The notifications this configuration can raise."""
        config = self.config
        found: set[str] = set()
        if Signal.PRESSURE in config.signals:
            high = config.monitor.alarms.pressure_high
            if high is not None and high.alarm is not None:  # decision 13: the user's limit
                found.add(PRESSURE_HIGH_ISSUE)
            if config.monitor.alarms.add_water_below is not None:
                found.add(ADD_WATER_ISSUE)
            if Signal.FLAME in config.signals and Signal.FLOW in config.signals:
                found.add(PRESSURE_FALLING_ISSUE)
        if Signal.FLUE_GAS in config.signals and config.installation.boiler.condensing:
            found.add(FLUE_GAS_HIGH_ISSUE)
        if any(signal in config.signals for signal in FAULT_SIGNALS):
            found.add(BOILER_FAULT_ISSUE)
        return found

    def _follow_notices(
        self, snapshot: BoilerSnapshot, alarms: dict[AlarmKind, Alarm], now: float
    ) -> None:
        """Y1's notifications. "Add water", high pressure and hot flue gas open at their alarm
        level — held five minutes of known readings, hot-water draws included — and close
        after an hour of known readings in the normal range: above the threshold + 0.1 bar;
        below the warning limit less its hysteresis, the alarm limit's without a warning; none
        opens without an alarm limit (decision 13). The trend's opens while it is exceeded and
        closes after an hour of it not. An unknown reading keeps an open one open. The boiler's
        fault opens once it has counted five minutes and closes when it no longer counts. Only
        information: none changes control."""
        limits = self.config.monitor.alarms
        applies = self._notices_that_apply()
        pressure = snapshot.number(Signal.PRESSURE, self._max_age(Signal.PRESSURE))
        flue = snapshot.number(Signal.FLUE_GAS, self._max_age(Signal.FLUE_GAS))
        threshold = limits.add_water_below
        high, gas = limits.pressure_high, limits.flue_gas

        def above(value: float | None, limit: float) -> bool | None:
            return None if value is None else value > limit

        def below(value: float | None, limit: float) -> bool | None:
            return None if value is None else value < limit

        banded: list[tuple[str, AlarmKind, bool | None, dict[str, str]]] = []
        if threshold is not None:
            banded.append(
                (
                    ADD_WATER_ISSUE,
                    AlarmKind.PRESSURE_LOW,
                    above(pressure, threshold + ADD_WATER_CLEAR_BAR),
                    {"value": _bar(pressure), "threshold": f"{threshold:.1f}"},
                )
            )
        for key, kind, band, value, shown in (
            (PRESSURE_HIGH_ISSUE, AlarmKind.PRESSURE_HIGH, high, pressure, _bar),
            (FLUE_GAS_HIGH_ISSUE, AlarmKind.FLUE_GAS_HIGH, gas, flue, self._degrees),
        ):
            if band is None or band.alarm is None:
                continue
            limit = f"{band.alarm:.1f}" if shown is _bar else shown(band.alarm)
            clears = band.alarm if band.warning is None else band.warning
            banded.append(
                (
                    key,
                    kind,
                    below(value, clears - band.hysteresis),
                    {"value": shown(value), "limit": limit},
                )
            )
        for key, kind, normal, placeholders in banded:
            if key not in applies:
                continue
            alarm = alarms.get(kind)
            raised = (
                alarm is not None
                and alarm.active is True
                and alarm.level is Level.ALARM
                and alarm.reason != HELD
            )
            self._follow_notice(key, raised, normal, now, placeholders)
        if PRESSURE_FALLING_ISSUE in applies:
            trend = alarms.get(AlarmKind.PRESSURE_FALLING)
            judged = trend is not None and trend.active is not None and trend.reason != HELD
            exceeded = judged and trend is not None and trend.active is True
            change = None if trend is None else trend.value
            self._follow_notice(
                PRESSURE_FALLING_ISSUE,
                exceeded,
                (not exceeded) if judged else None,
                now,
                {"change": "-" if change is None else f"{abs(change):.2f}"},
            )
        if BOILER_FAULT_ISSUE in applies:
            self._follow_fault_notice(snapshot, now)

    def _follow_notice(
        self,
        key: str,
        raised: bool,
        normal: bool | None,
        now: float,
        placeholders: dict[str, str],
    ) -> None:
        notice = follow_notice(self._notices.get(key, Notice()), raised, normal, now)
        self._notices[key] = notice
        # What it says is what raised it: kept while it counts down in the normal range.
        self._show_notice(key, notice.open, placeholders if raised else None)

    def _follow_fault_notice(self, snapshot: BoilerSnapshot, now: float) -> None:
        """The boiler's own fault (boiler protection): the notification once a fault has
        counted for five minutes, naming the fault signals that count; gone the moment none
        does — an unknown one counts as none. Without control configured it opens all the
        same; nothing is written then."""
        flags = self.fault_flags(snapshot)
        self._fault_since = {
            signal: follow_fault(self._fault_since.get(signal), on, now)
            for signal, on in flags.items()
        }
        counting = [signal for signal, on in flags.items() if on]
        held = any(fault_holds(since, now) for since in self._fault_since.values())
        notice = self._notices.get(BOILER_FAULT_ISSUE, Notice())
        open_ = held or (notice.open and bool(counting))
        self._notices[BOILER_FAULT_ISSUE] = Notice(open=open_)
        names = ", ".join(self._entity_name(self.config.signals[s]) for s in counting) or "-"
        self._show_notice(BOILER_FAULT_ISSUE, open_, {"entity": names} if counting else None)

    def _entity_name(self, entity_id: str) -> str:
        state = self.hass.states.get(entity_id)
        name = state.name if state is not None else None
        return f"{name} ({entity_id})" if name and name != entity_id else entity_id

    def _show_notice(self, key: str, open_: bool, placeholders: dict[str, str] | None) -> None:
        """The notification's repair issue: raised, updated when what it says changes, or
        deleted. ``placeholders`` ``None``: what it shows stays."""
        issue_id = f"{key}_{self.config_entry.entry_id}"
        shown = key in self._notice_shown
        if not open_:
            if shown:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
                del self._notice_shown[key]
            return
        if placeholders is None:
            if shown:
                return
            placeholders = _NOTICE_DEFAULTS[key]
        if shown and self._notice_shown[key] == placeholders:
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=key,
            translation_placeholders=placeholders,
        )
        self._notice_shown[key] = placeholders

    def _show_advice(
        self,
        key: str,
        open_: bool,
        placeholders: dict[str, str] | None,
        state: Mapping[str, Any] | None = None,
    ) -> None:
        """An advice issue of one per entry (I24.1): raised, brought up to date, or dropped —
        called with ``open_`` false only once its rule judges its cause gone, which deletes it
        whether this run raised it or not. ``placeholders`` ``None``: what it shows stays — the
        last run's, where it was restored."""
        if not open_:
            self.advice.drop(key)
            return
        if placeholders is None:
            if self.advice.get(key) is not None:
                return
            placeholders = _NOTICE_DEFAULTS[key]
        self.advice.show(Advice(key, key, placeholders, state=dict(state or {})))

    def _circuit_too_hot(self, snapshot: BoilerSnapshot, now: float) -> Alarm | None:
        """Decision 10: a circuit's water above its alarm temperature for its time — information
        only, for circuits with a maximum; ``None`` without one. The flow is the circuit's own
        sensor where mapped, else the boiler's for an unmixed circuit, each by the flow's age
        limit — not while hot water takes the boiler's heat; without it the alarm is inactive
        with its reason. With several such circuits, one
        in alarm is shown, else one that could be judged."""
        found: list[Alarm] = []
        boiler_flow = snapshot.number(Signal.FLOW, self._max_age(Signal.FLOW))
        hot_water = self.dhw_takes_heat(snapshot)
        for circuit in self.config.installation.circuits:
            if circuit.max_flow_alarm is None or circuit.max_flow_alarm_s is None:
                continue
            entity = self.config.circuit_flow_entities.get(circuit.circuit_id)
            own: float | None = None
            if entity is not None:
                reading = read_temperature(self.hass, entity)
                value = reading.value
                if reading.is_fresh(now, self._max_age(Signal.FLOW)) and isinstance(value, float):
                    own = value
            flow, reason = circuit_flow(
                circuit, boiler_flow, own, own_mapped=entity is not None, hot_water=hot_water
            )
            alarm = circuit_too_hot(
                flow,
                circuit.max_flow_alarm,
                circuit.max_flow_alarm_s,
                now,
                self._circuit_alarms.get(circuit.circuit_id),
                reason,
            )
            self._circuit_alarms[circuit.circuit_id] = alarm
            found.append(alarm)
        if not found:
            return None
        active = [alarm for alarm in found if alarm.active]
        judged = [alarm for alarm in found if alarm.reason is None]
        # SB-32: a circuit no reading can show never stands for the others as "OK".
        measured = [alarm for alarm in found if alarm.reason != CIRCUIT_NOT_MEASURED]
        return (active or judged or measured or found)[0]

    @property
    def circuits_too_hot(self) -> list[str] | None:
        """W32: the names of the circuits whose water is too hot now — all of them where it is
        more than one; ``None`` in a house with one circuit, which needs no name."""
        circuits = self.config.installation.circuits
        if len(circuits) < 2:
            return None
        names = self.config.circuit_names
        found = (c.circuit_id for c in circuits if c.circuit_id in self._circuit_alarms)
        return [names.get(cid, cid) for cid in found if self._circuit_alarms[cid].active]

    # --- analysis -------------------------------------------------------------------------

    async def _async_analysis_tick(self, _now: datetime) -> None:
        self.check_zone_cycles()
        self._check_repeats(dt_util.utcnow().timestamp())
        self.check_rooms_cannot_call(dt_util.utcnow().timestamp())  # I22.17
        await self.async_run_analysis()

    # --- I22.17: the rooms VT's central boiler can never call for alone ----------------------

    def check_rooms_cannot_call(self, now: float) -> None:
        """I22.17 (the owner, 2026-12-08): a warning repair issue for each room VT's central
        boiler can never call for on its own (I24.3: one per room, so "Ignore" holds for each),
        with the time it waited at full demand over the last week (VT's activation delay left
        out) and VT's thresholds against its power and devices — raised once it has waited
        ``CANNOT_CALL_WAIT_S``, gone once it can call, is unticked in VT or removed
        (``core.zone_call.rooms_cannot_call``). While VT's two thresholds are not both known the
        issues are left as they are; a room named that VT has not handed over yet keeps its
        issue as it is. Where Zone Boiler Demand is set up nothing is checked and the issues go
        (the owner, 2026-12-27). W66: a room the user marked as too small to heat alone is not
        checked while the limit of open valves holds heating, and its issue goes: it is not meant
        to start the boiler alone. Information only: the plugin changes nothing in VT, and control
        does not read it. A failure leaves the issues as they are and never stops the analysis."""
        from .repairs import room_labels

        try:
            if zone_boiler_demand_set_up(self.hass):
                self._report_cannot_call((), VtThresholds())
                self._job_works(CANNOT_CALL_JOB)
                return
            picked = picked_vt_thresholds(self.config_entry.options) or {}
            thresholds, views = self.zones_call(picked, now)
            marked = self.small_rooms
            loads = [load for load in self.link.zone_loads() if load.zone_id not in marked]
            for subject in self.advice.raised(ROOM_CANNOT_CALL):
                if subject is not None and room_of_key(self.hass, subject) in marked:
                    self.advice.drop(ROOM_CANNOT_CALL, subject)
            named = self._cannot_call_named()
            given = {load.zone_id for load in loads}
            # I24.4: a room named that the plugin does not know now — not handed over again yet
            # after a start — is not judged: kept as it was.
            away = [
                ZoneLoad(room.zone_id)
                for room in named
                if room.zone_id not in given and self._may_come_back(room.zone_id)
            ]
            not_judged = [
                ZoneCallView(load.zone_id, zone_call(load, thresholds), None, None) for load in away
            ]
            found = rooms_cannot_call(thresholds, [*loads, *away], [*views, *not_judged], named)
            if found is not None:
                handed_over = {load.zone_id for load in loads if load.known}
                self._cannot_call_names = room_labels(
                    self.link, found, handed_over, self._cannot_call_names
                )
                self._report_cannot_call(found, thresholds)
        except Exception:
            self._job_failed(CANNOT_CALL_JOB)
            return
        self._job_works(CANNOT_CALL_JOB)

    @property
    def small_rooms(self) -> frozenset[str]:
        """W66: the rooms the user marked as too small to heat alone, while the limit of open
        valves holds heating (``ControlUnit.small_rooms``); none without control."""
        return frozenset() if self.control is None else self.control.small_rooms

    def _cannot_call_named(self) -> list[CannotCallRoom]:
        """The rooms the issues name now, each under the entity its key names now (a renamed
        entity keeps its issue), with the figures it was last named with."""
        rooms: list[CannotCallRoom] = []
        for subject, advice in self.advice.raised(ROOM_CANNOT_CALL).items():
            zone = None if subject is None else room_of_key(self.hass, subject)
            room = None if zone is None else cannot_call_room(zone, advice.state)
            if room is not None:
                rooms.append(room)
        return rooms

    def _may_come_back(self, entity_id: str) -> bool:
        """A room the plugin does not know now that may still be one: VT holds no thermostat
        for it — not handed over yet, or VT reloading it — and Home Assistant's registry still
        lists it, enabled. One VT holds but does not count, or the registry dropped or lists
        disabled, is gone."""
        return self.link.role(entity_id) is ThermostatRole.UNKNOWN and in_registry(
            self.hass, entity_id
        )

    def _report_cannot_call(
        self, found: Sequence[CannotCallRoom], thresholds: VtThresholds
    ) -> None:
        """Each room's issue as ``found`` names it; a room no longer named loses its issue."""
        from .repairs import room_cannot_call_issue

        wanted = {}
        for room in found:
            key = room_key(self.hass, room.zone_id)
            name = self._cannot_call_names.get(room.zone_id, room.zone_id)
            wanted[key] = room_cannot_call_issue(room, thresholds, name, key)
        for subject in self.advice.raised(ROOM_CANNOT_CALL):
            if subject not in wanted:
                self.advice.drop(ROOM_CANNOT_CALL, subject)
        for advice in wanted.values():
            self.advice.show(advice)

    def _check_repeats(self, now: float) -> None:
        """I6 (decision 9): on ESPHome, a numeric sensor that has reported in this run but never
        repeated an unchanged value within its first six hours is named in a warning — without
        ``force_update`` on the ESP, Home Assistant writes only changes, and the plugin judges it
        by availability alone. T8: the platform and the wait are the connection's readings'
        (``readings.repeat_warning``); none on a connection without them."""
        platform = self.readings.repeat_platform
        after_s = self.readings.repeat_after_s
        if platform is None or after_s is None or self._started_at is None:
            return
        if now - self._started_at < after_s:
            return
        registry = er.async_get(self.hass)
        wanted: dict[str, Advice] = {}
        for signal, entity_id in self.config.signals.items():
            registered = registry.async_get(entity_id)
            if signal not in REPEATABLE_SIGNALS or registered is None:
                continue
            rhythm = self._rhythms.get(signal.value, Rhythm())
            if registered.platform == platform and rhythm.reported_at and not rhythm.heartbeats:
                wanted[registered.id] = Advice(
                    ESPHOME_REPEATS_ISSUE,
                    ESPHOME_REPEATS_ISSUE,
                    {"entity": self._entity_name(entity_id)},
                    subject=registered.id,
                    state={"entity": entity_id},
                )
        # Review of I24, finding 1: one issue per sensor, so "Ignore" holds for each and another
        # sensor found later gets its own; one that repeats, or is no longer mapped, loses it.
        for subject in self.advice.raised(ESPHOME_REPEATS_ISSUE):
            if subject is not None and subject not in wanted:
                self.advice.drop(ESPHOME_REPEATS_ISSUE, subject)
        for found in wanted.values():
            self.advice.show(found)

    async def _async_quick_tick(self, _now: datetime) -> None:
        """The monitor's quick path every ``TICK_SECONDS`` whatever listens, so its alarms and
        V6's failure window follow the clock, not only the boiler's state changes (PB-62)."""
        if not self._stopped:
            await self.async_refresh()

    async def _async_alive_at_stop(self) -> None:
        # Home Assistant is going through its shutdown jobs: removing this one from the list
        # now would make it skip the next job, so it stays.
        self._alive_stop_unsub = None
        if not self._stopped:
            await self._async_save_alive()
            await self._async_save_rooms()  # Home Assistant's stop unloads no entry (PB-57)
            # The history's copy: built and written off the event loop, beside control's
            # hand-back and heat now's return, each a job of its own; capped, so it never
            # reaches the 20 s Home Assistant gives the jobs together. Cut off, the copy left is
            # still a valid one: the next start reads the recorder from its end.
            try:
                async with asyncio.timeout(STOP_COPY_TIMEOUT_S):
                    await self._async_save_history()
            except TimeoutError:
                _LOGGER.warning(
                    "The history's copy was not written within %.0f s of Home Assistant's stop; "
                    "the next start reads the recorder since the copy before",
                    STOP_COPY_TIMEOUT_S,
                )

    async def _async_alive_tick(self, _now: datetime) -> None:
        if not self._stopped:
            await self._async_save_alive()

    async def _async_save_alive(self) -> None:
        """P-95: the last-run record — the plugin runs now, and its downtimes still within the
        rolling history — written to its own small store, every ``ALIVE_SAVE_S`` and at a clean
        stop; nothing before the stores were read (P-04). A write that fails is logged: the next
        start then counts the downtime from the last record, earlier — unknown, never less."""
        if not self._loaded:
            return
        now = dt_util.utcnow().timestamp()
        floor = now - HISTORY_DAYS * DAY
        self.down = [(since, until) for since, until in self.down if until >= floor]
        self.interface_restarts = kept_restarts(self.interface_restarts, floor, now)  # I22.19
        record = {
            "alive_at": now,
            "down": [[since, until] for since, until in self.down],
            "interface_restarts": list(self.interface_restarts),  # I22.19
            "interface_watch": self._stored_interface_watch(),  # W29
            "run": _run_token(self.hass),
        }
        try:
            await self._alive_store.async_save(record)
        except Exception:  # a full disk, say: the stop and the monitor go on
            count_failed(self.hass, "stored_data")
            _LOGGER.warning("Could not write when the plugin last ran", exc_info=True)

    def check_zone_cycles(self) -> None:
        """With control configured, warn about each room VT switches on and off in cycles under
        the shortest the boiler's fuel allows (K4; ``core.metrics.cycle_advice_for``): their gaps
        stop the burner. The warning names that cycle and VT's minimal activation to set. I24.3:
        one issue per room, so "Ignore" holds for each. A room whose thermostat VT holds no
        longer — VT reloading it — keeps its last answer (PB-47), and one VT has not handed over
        yet keeps its issue as it is, so an issue the user ignored is not deleted and raised
        anew; one that is no room any more — unticked in VT, or removed — goes (I12.11)."""
        control = self.config.control
        source = self.config.panel.heat_source
        advice = cycle_advice_for(None if source is None else source.value)
        rooms = self.link.rooms()
        for zone_id in [z for z in self._zone_algorithms if z not in rooms]:
            del self._zone_algorithms[zone_id]
        wanted: dict[str, Advice] = {}
        not_known: set[str] = set()
        for zone_id in rooms:
            algorithm = self.link.zone_algorithm(zone_id)
            if algorithm.known:
                self._zone_algorithms[zone_id] = algorithm
            elif (last := self._zone_algorithms.get(zone_id)) is not None:
                algorithm = last
            else:
                not_known.add(zone_id)
                continue
            if (
                control.configured
                and algorithm.switches_on_off
                and algorithm.cycle_min is not None
                and algorithm.cycle_min < advice.shortest_cycle_min
            ):
                key = room_key(self.hass, zone_id)
                wanted[key] = Advice(
                    ZONE_CYCLE_ISSUE,
                    ZONE_CYCLE_ISSUE,
                    {
                        "zone": self.link.zone_name(zone_id),
                        "entity": zone_id,
                        "cycle": f"{algorithm.cycle_min:g}",
                        "shortest": f"{advice.shortest_cycle_min:g}",
                        "min_on": f"{advice.min_on_s:g}",
                    },
                    subject=key,
                    state={"zone": zone_id},
                )
        for subject in self.advice.raised(ZONE_CYCLE_ISSUE):
            if subject in wanted or subject is None:
                continue
            zone = room_of_key(self.hass, subject)
            waiting = zone is not None and (
                zone in not_known or (zone not in rooms and self._may_come_back(zone))
            )
            if not (control.configured and waiting):
                self.advice.drop(ZONE_CYCLE_ISSUE, subject)
        for found in wanted.values():
            self.advice.show(found)

    def report_no_zone_known(self, kind: str | None) -> None:
        """Decision 3's repair issue: ``kind`` — "off", "handed_back" or "monitor" — while every
        configured zone has been unknown for ten minutes, or — "vt_off", "vt_handed_back" — while
        the zones are known but VT's decision has been unknown for as long (PB-03, I12); ``None``
        deletes it. An error where heating stops, else a warning (provisional, K4). Raised anew
        when its kind changes."""
        if kind == self._no_zone_issue:
            return
        issue_id = f"{NO_ZONE_KNOWN_ISSUE}_{self.config_entry.entry_id}"
        ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        self._no_zone_issue = kind
        if kind is None:
            return
        effects = {"off": "heating is off", "handed_back": "the boiler is handed back"}
        helper = self.config.control.vt_boiler_helper or "-"
        if kind.startswith("vt_"):
            effect = kind.removeprefix("vt_")
            _LOGGER.warning(
                "Versatile Thermostat's decision has been unknown for ten minutes: the helper %s "
                "is neither on nor off (%s)",
                helper,
                effects.get(effect, effect),
            )
            key = f"vt_decision_unknown_{effect}"
            placeholders = {"helper": helper}
        else:
            _LOGGER.warning(
                "No Versatile Thermostat zone has answered for ten minutes (%s)",
                effects.get(kind, "the monitor cannot judge them"),
            )
            zones = ", ".join(self.link.zone_names(self.link.rooms()))
            key, placeholders = f"{NO_ZONE_KNOWN_ISSUE}_{kind}", {"zones": zones or "-"}
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR
            if kind in ("off", "vt_off")
            else ir.IssueSeverity.WARNING,
            translation_key=key,
            translation_placeholders=placeholders,
        )

    def report_silent_rooms(self, rooms: Sequence[str]) -> None:
        """W32, Q1: one warning naming the rooms VT counts for its central boiler but gives
        nothing of, while another room is known (``core.zone_watch.silent_rooms``); an empty
        list deletes it. Raised anew, with the new names, when the list changes. For
        information only: control treats such a room as one that has stopped calling."""
        silent = tuple(rooms)
        if silent == self._silent_rooms_issue:
            return
        issue_id = f"{ROOMS_SILENT_ISSUE}_{self.config_entry.entry_id}"
        self._silent_rooms_issue = silent
        if not silent:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        names = ", ".join(self.link.zone_names(silent))
        _LOGGER.warning(
            "Versatile Thermostat has given nothing for ten minutes of the rooms %s: they count "
            "as rooms that do not call for heat",
            names,
        )
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ROOMS_SILENT_ISSUE,
            translation_placeholders={"rooms": names},
        )

    def check_rooms(self) -> None:
        """I12.11: an information issue for each thermostat VT hands over that its central
        boiler does not count — no room of the plugin's, nor counted by VT's decision whether to
        heat (a circuit that lists one included); it goes once VT counts it, it is marked
        outside the boiler, or it is removed. One per thermostat (review of I24, finding 1), its
        ID ending in the thermostat's registry key, so "Ignore" holds for each and a thermostat
        left out later gets its own. While VT holds no thermostat at all (it reloads them) they
        are left as they are; one VT does not hold now — not handed over again yet — keeps its
        issue (I24.4). Fixable: its repair flow, which reads the entry's ID and the thermostat's
        key from the issue's data, marks it left out on purpose (I14.8)."""
        if not holds_thermostats(self.hass):
            return
        outside = self.config.installation.outside_zones
        wanted: dict[str, Advice] = {}
        for entity in self.link.not_counted(outside):
            key = room_key(self.hass, entity)
            wanted[key] = Advice(
                NOT_COUNTED_ISSUE,
                NOT_COUNTED_ISSUE,
                {"zone": self.link.zone_name(entity), "entity": entity},
                subject=key,
                state={"thermostat": entity},
                fixable=True,
            )
        for subject in self.advice.raised(NOT_COUNTED_ISSUE):
            if subject is None or subject in wanted:
                continue
            named = room_of_key(self.hass, subject)
            if named is not None and named not in outside and self._may_come_back(named):
                continue  # not handed over again yet: kept as it is
            self.advice.drop(NOT_COUNTED_ISSUE, subject)
        for found in wanted.values():
            self.advice.show(found)

    def _bring_resets_to_now(self, now: float) -> None:
        """W34: a reset whose moment lies after ``now`` — the clock was set back — counts from
        now, its undo record following it: no day could count from a moment that has not come."""
        for key, at in list(self.fit_since.items()):
            if at <= now:
                continue
            self.fit_since[key] = now
            undo = self.fit_undo.get(key)
            if undo is not None and undo.at == at:
                before = None if undo.before is None else min(undo.before, now)
                self.fit_undo[key] = FitUndo(now, before)

    def _valid_undo(self, key: ParameterKey) -> FitUndo | None:
        """The record of the reset in force, where it is that reset's own (its moment is
        ``fit_since``'s): one that is not is ignored."""
        undo, at = self.fit_undo.get(key), self.fit_since.get(key)
        return undo if undo is not None and at is not None and undo.at == at else None

    def _reset_look(self, key: ParameterKey, now: float) -> ResetLook | None:
        """W34: the reset of ``key`` in force as it can be undone now — ``None`` where there is
        none, where it is over a year old, or where no earlier heating day is kept under the
        settings in force (a day under other settings does not count again). ``days_before``:
        the heating days from the moment before the reset (every one, for a reset an earlier
        version made) up to it; ``days_since``: those since."""
        at = self.fit_since.get(key)
        if at is None or not math.isfinite(at):
            return None
        at = min(at, now)
        if now - at > KEEP_DAYS * DAY:
            return None
        undo = self._valid_undo(key)
        earlier = -math.inf if undo is None or undo.before is None else undo.before
        threshold = self.parameters.value(ParameterKey.HEATING_THRESHOLD)
        if threshold is None:
            return None
        # The days the early value and the fit count, by the one filter (``heating_days``): the
        # numbers shown beside a reset agree with the page's "heating days".
        points = [
            point
            for day in self.daily.values()
            if day.settings == self.settings_key and (point := day.fit_point) is not None
        ]
        heating = [
            point.start for point in heating_days(points, threshold) if point.start is not None
        ]
        before = sum(1 for start in heating if earlier <= start < at)
        if before == 0:
            return None
        return ResetLook(at, before, sum(1 for start in heating if start >= at))

    def reset_looks(self, now: float) -> dict[ParameterKey, ResetLook]:
        """W34: each reset that can be undone now (``MonitorData.resets``)."""
        looks = {key: self._reset_look(key, now) for key in RESETTABLE}
        return {key: look for key, look in looks.items() if look is not None}

    def _forget_shown(self, key: ParameterKey) -> None:
        """A reset or an undo: the early value shown is of days no longer in force, so it goes at
        once, and an analysis that began before takes neither its fit nor its early value."""
        self.early.pop(key, None)
        self._fit_epoch[key] = self._fit_epoch.get(key, 0) + 1

    def _request_analysis(self) -> None:
        """An analysis now — after a reset or an undo; one that is running meanwhile has the old
        days in force, so another follows it at once."""
        if self._stopped:
            return
        if self._analysing:
            self._analysis_again = True
            return
        self.config_entry.async_create_background_task(
            self.hass, self.async_run_analysis(), f"{DOMAIN} analysis after a reset"
        )

    async def async_reset_measured(self, key: ParameterKey, user_id: str | None = None) -> None:
        """P-90 (review question 11): the user's reset of a measured building value — the heat
        loss or the heating threshold. Its measured estimate is forgotten, and it is fitted
        again from the days that start from now on only; the other value stays. Nothing
        else changes — no option, so no reload and no hand-back: control never reads the building
        model. Saved at once and shown at once; the analysis runs again so the diagnosis follows.

        W34: the early value shown goes with it, and the reset can be undone
        (``async_restore_measured``): beside its moment the record keeps the moment of the reset
        in force before it. A second reset before a value has counted keeps the first one's
        record — a double press loses nothing —; after one has counted, it makes a new one. The
        journal has it, with ``user_id`` — the Home Assistant user, ``None``: an automation."""
        if key not in RESETTABLE:
            raise ValueError(f"{key} is not a measured building value")
        if self._stopped:
            return
        now = dt_util.utcnow().timestamp()
        self._bring_resets_to_now(now)
        measured = self.parameters.get(key).estimate(Source.MEASURED)
        record = self._valid_undo(key)
        # The moment to go back to: the reset in force now — or, where this one follows a reset
        # that no value has counted since, that one's own.
        before = self.fit_since.get(key)
        if record is not None and not trusted(measured):
            before = record.before
        self.parameters = self.parameters.without(key, Source.MEASURED)
        self.fit_since[key] = now
        self.fit_undo[key] = FitUndo(now, None if before is None else min(before, now))
        self._forget_shown(key)
        _LOGGER.info("The measured %s was reset: it is fitted from new days only", key.value)
        self.journal_building_reset(now, key, None if measured is None else measured.value, user_id)
        await self.async_save_now()
        await self.async_refresh()
        self._request_analysis()

    async def async_restore_measured(self, key: ParameterKey, user_id: str | None = None) -> None:
        """W34: undo the reset of a measured building value: the days before it count again —
        only ``fit_since`` goes back (to the moment of the reset before it, or to none), never
        the forgotten value, which the analysis that follows at once fits again from the days
        that count now, under today's settings. Refused (``building_nothing_to_restore``, in
        the user's language) where no reset can be undone: none in force, over a year old, or
        no earlier heating day kept under these settings. Nothing is changed or journaled then."""
        if key not in RESETTABLE:
            raise ValueError(f"{key} is not a measured building value")
        if self._stopped:
            return
        now = dt_util.utcnow().timestamp()
        self._bring_resets_to_now(now)
        if self._reset_look(key, now) is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="building_nothing_to_restore"
            )
        record = self._valid_undo(key)
        before = None if record is None else record.before
        if before is None:
            self.fit_since.pop(key, None)
        else:
            self.fit_since[key] = before
        self.fit_undo.pop(key, None)
        self._forget_shown(key)
        _LOGGER.info("The reset of the measured %s was undone", key.value)
        self.journal_building_restored(now, key, user_id)
        await self.async_save_now()
        await self.async_refresh()
        self._request_analysis()

    def journal_building_reset(
        self, at: float, key: ParameterKey, value: float | None, user: str | None
    ) -> None:
        """W34: the journal's entry for a reset of ``key`` — ``value`` what it was —, by the
        Home Assistant user ``user`` or an automation. A failure in the journal is logged and
        changes nothing else."""
        journal = self.journal
        if journal is None:
            return
        try:
            journal.building_reset(at, key.value, value, user)
        except Exception:  # the journal never disturbs what it watches
            count_failed(self.hass, "journal")
            _LOGGER.exception("The journal could not note a reset of a measured value")

    def journal_building_restored(self, at: float, key: ParameterKey, user: str | None) -> None:
        """W34: the journal's entry for the undo of a reset of ``key``, by ``user``. A failure in
        the journal is logged and changes nothing else."""
        journal = self.journal
        if journal is None:
            return
        try:
            journal.building_restored(at, key.value, user)
        except Exception:  # the journal never disturbs what it watches
            count_failed(self.hass, "journal")
            _LOGGER.exception("The journal could not note the undo of a reset")

    def report_installation(self) -> None:
        """P-94: each warning of the installation — a circuit without zones, underfloor heating
        on an unmixed circuit without a maximum — as a warning repair issue naming its circuits;
        one the options no longer hold goes. Not fixable here: the options fix it. A circuit
        without zones has an issue of its own (review of I24, finding 1), its ID ending in the
        circuit's internal ID, so "Ignore" holds for each and a circuit added later gets its
        own; the one issue for all an earlier version raised goes."""
        found: dict[IssueCode, list[str]] = {}
        empty: dict[str, str] = {}
        names = self.config.circuit_names  # as the user knows them, never the internal IDs
        for issue in self.config.installation.issues():
            if issue.severity is Severity.WARNING:
                subject = issue.subject or "-"
                found.setdefault(issue.code, []).append(names.get(subject, subject))
                if issue.code is IssueCode.EMPTY_CIRCUIT:
                    empty[subject] = names.get(subject, subject)
        entry_id = self.config_entry.entry_id
        self._report_empty_circuits(empty)
        for code in INSTALLATION_WARNINGS:
            if code is IssueCode.EMPTY_CIRCUIT:
                continue
            issue_id = f"{INSTALLATION_ISSUE}_{code.value}_{entry_id}"
            circuits = found.get(code)
            if not circuits:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
                continue
            # I24.2, live state: control's blockers while the settings hold them, as before.
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                is_persistent=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=f"{INSTALLATION_ISSUE}_{code.value}",
                translation_placeholders={"circuits": ", ".join(circuits)},
            )
        self._report_setup_left()

    def _report_empty_circuits(self, empty: Mapping[str, str]) -> None:
        """I24.2, advice: one lasting issue per circuit without zones (``empty``: each internal
        ID with its name), raised again from the options at every setup — they are its list —
        and gone once they no longer hold it."""
        entry_id = self.config_entry.entry_id
        wanted = {
            empty_circuit_issue_id(entry_id, circuit): name for circuit, name in empty.items()
        }
        for issue_id in empty_circuit_issue_ids(self.hass, entry_id):
            if issue_id not in wanted:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        for issue_id, name in wanted.items():
            create_lasting_issue(
                self.hass,
                entry_id,
                issue_id,
                translation_key=EMPTY_CIRCUIT,
                placeholders={"circuit": name},
            )

    def _report_setup_left(self) -> None:
        """I14.4: the setup made the entry with sections left for later — a warning repair issue
        while any is left; the options' menu names them, and confirming them there ends it."""
        entry_id = self.config_entry.entry_id
        issue_id = f"{SETUP_LEFT_ISSUE}_{entry_id}"
        if not self.config_entry.options.get(SETUP_LEFT):
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        create_lasting_issue(self.hass, entry_id, issue_id, translation_key=SETUP_LEFT_ISSUE)

    async def async_run_analysis(self) -> None:
        """The periodic analysis, on a copy of the history in an executor thread."""
        if self._analysing:
            return
        self._analysing = True
        try:
            now = dt_util.utcnow().timestamp()
            self.history.drop_before(now - HISTORY_DAYS * DAY)
            # P-53: whether the recorder's history is back, read with the copy: a backfill that
            # ends while this analysis runs does not make its copy whole.
            back = self._history_back
            copy = self.history.copy_window(now - HISTORY_DAYS * DAY, now)
            # I22.19: the interface's restarts, for the breaks and the starts.
            copy.interface_restarts = tuple(
                kept_restarts(self.interface_restarts, now - HISTORY_DAYS * DAY, now)
            )
            days = local_days(now - HISTORY_DAYS * DAY, now)
            self._bring_resets_to_now(now)
            since = dict(self.fit_since)
            epochs = dict(self._fit_epoch)  # W34: a reset or an undo meanwhile changes them
            analysis = await self.hass.async_add_executor_job(
                analyse,
                copy,
                self.parameters,
                self.monitor_options(),
                now,
                days,
                tuple(self.daily.values()),
                self.settings_key,
                # A trend that cannot be judged now keeps its last state for an hour (S-16).
                None if self.analysis is None else dict(self.analysis.trends),
                since,
                # I20.2: the plugin's downtimes, the breaks' restarts.
                tuple(self.down),
                self.waters,
            )
            if self._stopped:
                return  # a reload came meanwhile: the new installation analyses for itself
            self.analysis = analysis
            if back:
                self._keep_days(analysis.new_days, now)
                # W53: the kept days of the history that have no water bands get them, now that
                # the history is read back whole.
                self._add_water_bands(analysis.water_bands)
            # W34: the early values, shown only — a value reset or restored while this analysis
            # ran keeps what it shows (nothing, after a reset): this analysis' days are not
            # the ones in force.
            for key in RESETTABLE:
                if self._fit_epoch.get(key) != epochs.get(key):
                    continue
                found = analysis.early.get(key)
                if found is None:
                    self.early.pop(key, None)
                else:
                    self.early[key] = found
            fit = self.analysis.fit
            if fit is not None:
                moved = False
                for key, estimate in (
                    (ParameterKey.LOSS_COEFFICIENT, fit.loss),
                    (ParameterKey.HEATING_THRESHOLD, fit.threshold),
                ):
                    if (
                        estimate is None
                        or self.fit_since.get(key) != since.get(key)
                        or self._fit_epoch.get(key) != epochs.get(key)
                    ):
                        continue  # not fitted, or reset or restored while this analysis ran
                    moved |= _moved(self.parameters.get(key).estimate(Source.MEASURED), estimate)
                    self.parameters = self.parameters.with_estimate(key, estimate)
                if moved:  # a fit that has not moved is not written again every five minutes
                    self.schedule_save()
            self._check_dhw_split()
            self._warn_plausibility(analysis)
            if back:
                # Its evidence spans a week: a history still being read — a day of it, the
                # older days unknown — would suggest from a part (the trends' own minimums keep
                # them unknown then; the days are not kept, P-53).
                await self._async_suggest_lowest_water(copy, now)
            # Published as of now, not as of the analysis' start: the quick path may have
            # moved on meanwhile (a reading gone stale), and must not be set back. Through the
            # refresh itself, so a failure of it is counted and logged there, once (V6).
            await self.async_refresh()
        except Exception:  # the monitor keeps its last results; the next run tries again
            self._job_failed(ANALYSIS_JOB)
        else:
            self._job_works(ANALYSIS_JOB)
        finally:
            self._analysing = False
            if self._analysis_again:
                # A reset or an undo came while this ran: its days were not the ones in force.
                self._analysis_again = False
                self._request_analysis()

    def _check_dhw_split(self) -> None:
        """I13.5: an information issue while the gas the plugin classes as hot water follows the
        outdoor temperature over the kept days — the hot-water/heating split looks wrong; it goes
        once it does not, or the days cannot tell. Nothing changes in control."""
        check = check_dhw_split(self.daily.values())
        if check is None or not check.suspect:
            self.advice.drop(DHW_SPLIT_ISSUE)
            return
        self.advice.show(
            Advice(
                DHW_SPLIT_ISSUE,
                DHW_SPLIT_ISSUE,
                {
                    # I14.13: per degree of Home Assistant's unit — per °F, five ninths of per °C.
                    "change": f"{to_shown(check.slope_share, '/K', self.system) * 100:+.1f}",
                    "days": str(check.days),
                },
            )
        )

    def _warn_plausibility(self, analysis: Analysis) -> None:
        """I19.11: the plausibility warnings from the analysis' last day — flow and return
        swapped, an indoor sensor picked as outdoor — each naming its entities and what to
        check. Warnings only: nothing changes in control (``core.plausibility``)."""
        signals = self.config.signals

        def named(signal: Signal) -> str:
            entity = signals.get(signal)
            return self._entity_name(entity) if entity else "-"

        swap = analysis.swap
        self._swap_warned = swap_warned(self._swap_warned, swap)
        swap_shown = None
        if swap is not None and swap.swapped:
            swap_shown = {
                "flow": named(Signal.FLOW),
                "return": named(Signal.RETURN),
                "margin": format_difference(SWAP_MARGIN_K, self.system, 0),
                "hours": f"{SWAP_STRETCH_S / HOUR:g}",
            }
        # I24.1: dropped only once the check judges the cause gone — a day that cannot tell
        # leaves an issue as it is, one an earlier version raised included.
        if self._swap_warned or swap_gone(swap):
            self._show_advice(FLOW_RETURN_SWAPPED_ISSUE, self._swap_warned, swap_shown)
        indoor = analysis.indoor
        kept = indoor_warned(self._indoor_issue is not None, indoor)
        key = self._indoor_issue if kept else None
        indoor_shown: dict[str, str] | None = None
        if indoor is not None and indoor.indoor is True:
            indoor_shown = {
                "entity": named(Signal.OUTDOOR),
                "hours": f"{INDOOR_WINDOW_S / HOUR:g}",
                "band": format_difference(ROOMS_BAND_K, self.system, 0),
                "mean": self._degrees(indoor.sensor_mean),
                "rooms": self._degrees(indoor.rooms_mean),
            }
            if indoor.by_weather:
                key = OUTDOOR_INDOOR_WEATHER_ISSUE
                weather = self.config.weather
                indoor_shown |= {
                    "weather": self._entity_name(weather) if weather else "-",
                    "weather_mean": self._degrees(indoor.weather_mean),
                    "deviation": format_difference(WEATHER_DEVIATION_K, self.system, 0),
                }
            else:
                key = OUTDOOR_INDOOR_ISSUE
                indoor_shown |= {
                    "called": f"{HEATING_CALL_S / HOUR:g}",
                    "base": format_temperature(HEATING_BASE_C, self.system),
                }
        self._indoor_issue = key
        for issue in (OUTDOOR_INDOOR_ISSUE, OUTDOOR_INDOOR_WEATHER_ISSUE):
            # The other wording goes while one is shown; with none shown, only once the check
            # judges the cause gone (I24.1).
            if issue == key or key is not None or indoor_gone(indoor):
                self._show_advice(issue, issue == key, indoor_shown if issue == key else None)

    async def _async_suggest_lowest_water(self, history: History, now: float) -> None:
        """X6 (decision 2), W53: the lowest water temperature judged on the water bands of the
        complete days kept under the settings in force — a day carries, per band of its setpoint,
        the burns counted and those short —, with the estimate from the boiler's minimum power
        beside it; shown, and told by a repair issue while it suggests a value — never applied,
        nothing written. A failure keeps the last result and never holds up the analysis.
        ``history``: the copy this analysis read, to see which signals are mapped."""
        try:
            source, context = self._lowest_water_context(now)
            days = tuple(
                sorted(
                    (day for day in self.daily.values() if day.settings == self.settings_key),
                    key=lambda day: day.start,
                )
            )
            suggestion = await self.hass.async_add_executor_job(
                suggest_lowest_water,
                days,
                source,
                self._lowest_water_missing(history, source),
                now,
                self.config.monitor.monitor,
                context,
            )
        except Exception:
            self._job_failed(LOWEST_WATER_JOB)
            return
        self._job_works(LOWEST_WATER_JOB)
        if self._stopped:
            return
        self.lowest_water = suggestion
        self._report_lowest_water(suggestion, context)

    def _sets_the_water(self) -> bool:
        """The plugin sets the water as the settings stand: control set up and switched on
        (``set_control``, the settings' switch). Not whether it holds the boiler this moment —
        a hand-back for a lost link, VT reloading or a blocker is for a while, and the lowest
        water temperature's suggestion stays the option's through it (review of I24, finding
        2)."""
        unit = self.control
        return unit is not None and not unit.hand_back_only and unit.enabled

    @staticmethod
    def _lowest_water_missing(history: History, source: SetpointSource | None) -> tuple[str, ...]:
        """The signals the evidence needs that are not mapped, by name: the flame, the flow and
        a setpoint to read — the CH setpoint signal, or under control the read-back."""
        setpoint = source is SetpointSource.READ_BACK or (
            source is SetpointSource.CH_SETPOINT and history.is_mapped(Signal.CH_SETPOINT)
        )
        return tuple(
            name
            for name, present in (
                (Signal.FLAME.value, history.is_mapped(Signal.FLAME)),
                (Signal.FLOW.value, history.is_mapped(Signal.FLOW)),
                (Signal.CH_SETPOINT.value, setpoint),
            )
            if not present
        )

    def _lowest_set_since(self, lowest: float | None, now: float) -> float | None:
        """W53: since when the lowest water temperature the plugin sets has been ``lowest``,
        moved (and stored) when it changes; ``None``: not known to have changed since monitoring
        began, or the plugin does not set the water. A band that holds it counts only the days
        begun since — the same water before came in colder weather."""
        if lowest is None or not math.isfinite(lowest):
            return None
        stored = self._lowest_since
        if stored is None:
            self._lowest_since = (lowest, None)
            self.schedule_save(SLOW_SAVE_DELAY_S)
            return None
        if abs(stored[0] - lowest) > 1e-9:
            self._lowest_since = (lowest, now)
            self.schedule_save(SLOW_SAVE_DELAY_S)
            return now
        return None if stored[1] is None else min(stored[1], now)

    def _lowest_water_context(self, now: float) -> tuple[SetpointSource | None, SuggestionContext]:
        """Who sets the water and what the evidence is judged against: with control switched
        on (``_sets_the_water``) the lowest water temperature set, with the CH setpoint signal
        or, without it, the control's read-back as the source; otherwise the boiler's own curve
        or its thermostat, with the CH setpoint signal only. The caps known, and whether nothing
        heats (a stand-alone gateway with control off)."""
        config = self.config
        control = config.control
        plugin = self._sets_the_water()
        if Signal.CH_SETPOINT in config.signals:
            source: SetpointSource | None = SetpointSource.CH_SETPOINT
        elif plugin and config.setpoint_read_back:
            source = SetpointSource.READ_BACK
        else:
            source = None
        limits = self.control_now().loop.control
        waters = self.waters
        if plugin and waters.several:
            # W32: of the circuits with water of their own, only one fed straight from the boiler
            # caps the main curve's water; behind a mixer it does not.
            caps = [direct_cap(limits.own_water)]
        else:
            caps = [c.max_flow for c in config.installation.circuits if c.max_flow]
        if control.configured:
            # The curve's own cap, and the circuit's — its default where it gives none (I8, F2).
            caps.append(limits.limits.hard_max)
            if limits.circuit_max is not None:
                caps.append(limits.circuit_max)
        boiler_max = self.parameters.value(ParameterKey.MAX_CH_SETPOINT)
        if boiler_max is not None:
            caps.append(boiler_max)
        curve = limits.curve if control.configured else None
        # W53: one estimate — the curve's own water, its shift included, where the diagnosis's
        # own model of the house (both building values counting) needs the boiler's lowest power.
        estimate = estimate_from_power(
            entered_min_power(self.parameters),
            trusted_load_model(self.parameters),
            curve,
            condensing=config.installation.boiler.condensing,
        )
        lowest = limits.limits.hard_min if plugin else None
        context = SuggestionContext(
            set_by=WaterSetBy.PLUGIN if plugin else WaterSetBy.DEVICE,
            lowest=lowest,
            caps=tuple(float(cap) for cap in caps if cap is not None),
            nothing_heats=control.topology is Topology.GATEWAY_STANDALONE and not plugin,
            estimate=estimate,
            waters=waters,
            lowest_since=self._lowest_set_since(lowest, now),
        )
        return source, context

    def _band_text(self, low: float, high: float | None) -> str:
        """A band of the water's setpoint as a text in Home Assistant's unit: "30–32 °C"."""
        if high is None:
            return format_temperature(low, self.system)
        edges = (number_text(to_shown(edge, "°C", self.system), 0) for edge in (low, high))
        return f"{'–'.join(edges)} {self.system}"

    def _report_lowest_water(
        self, suggestion: LowestWaterSuggestion, context: SuggestionContext
    ) -> None:
        """The suggestion's repair issue while it suggests a value: worded for the plugin's
        option where the plugin sets the water, else for the device that sets it. I24.1: one
        issue whatever its wording, changed in place, so "Ignore" holds; left as it is while
        nothing can be judged, dropped only for a lasting reason (``core.lowest_water.
        issue_outcome``)."""
        config = self.config
        # The control's own read-back is the only source, away while control is switched off.
        source_away = (
            Signal.CH_SETPOINT not in config.signals
            and config.setpoint_read_back is not None
            and self.control is not None
            and not self.control.hand_back_only
            and not self._sets_the_water()
        )
        outcome = issue_outcome(suggestion, context, source_away=source_away)
        if outcome is IssueOutcome.KEEP:
            return
        value, reference = suggestion.value, suggestion.reference
        if outcome is IssueOutcome.DROP or value is None or reference is None:
            self.advice.drop(LOWEST_WATER_ISSUE)
            return
        key = LOWEST_WATER_ISSUE
        if suggestion.set_by is WaterSetBy.DEVICE:
            key = f"{LOWEST_WATER_ISSUE}_boiler"
        elif suggestion.group is not None:
            key = LOWEST_WATER_MAIN_CURVE
        self.advice.show(
            Advice(
                LOWEST_WATER_ISSUE,
                key,
                {
                    "days": str(suggestion.window_days),
                    "short": str(suggestion.short),
                    "burns": str(suggestion.counted),
                    # W53: the judged band, "30–32 °C"; the days are the days used.
                    "reference": self._band_text(reference, suggestion.reference_to),
                    "limit": f"{suggestion.short_burn_s / 60.0:g}",
                    "value": format_temperature(value, self.system),
                },
            )
        )

    async def _async_forecast_tick(self, _now: datetime | None) -> None:
        if self.forecasts is None:
            return
        try:
            await self.forecasts.async_take(dt_util.utcnow().timestamp())
        except Exception:  # a missed snapshot only thins the forecast record
            self._job_failed(FORECAST_JOB)
        else:
            self._job_works(FORECAST_JOB)

    def _job_failed(self, job: str) -> None:
        count_failed(self.hass, JOB_PLACES[job])
        if job in self._failing:
            _LOGGER.debug("%s failed again", job, exc_info=True)
        else:
            _LOGGER.exception("%s failed; tried again at its next run", job)
            self._failing.add(job)

    def _job_works(self, job: str) -> None:
        read_worked(self.hass, JOB_PLACES[job])
        if job in self._failing:
            _LOGGER.info("%s works again", job)
            self._failing.discard(job)


def main_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """The entry's store: the monitor's data and a copy of the control state. Written atomically:
    a crash while writing leaves the old file whole."""
    return Store(hass, STORAGE_VERSION, main_store_key(entry_id), atomic_writes=True)


class ControlStore(Store[dict[str, Any]]):
    """The control store, whose writes are watched (PB-16). Home Assistant's store logs a write
    that fails — a full disk, a storage turned read-only — and goes on, so each write's outcome
    is noted here and told to ``noted``. Verified in Home Assistant 2026.9.3
    (``helpers/storage.py``): ``_async_handle_write_data`` calls ``_async_write_data`` inside the
    ``try`` that logs ``WriteError`` and ``SerializationError``; a write it defers (Home Assistant
    stopping) or skips tells nothing. A later version that no longer calls it leaves every
    outcome untold: nothing then counts as failed, as before (assumed, not seen)."""

    def __init__(
        self, hass: HomeAssistant, entry_id: str, noted: Callable[[bool], None] | None = None
    ) -> None:
        super().__init__(
            hass, CONTROL_STORE_VERSION, control_store_key(entry_id), atomic_writes=True
        )
        self._noted = noted

    async def _async_write_data(self, *args: Any, **kwargs: Any) -> None:
        # Whatever Home Assistant gives its private method is passed on as it is: an argument a
        # later version adds must not make every write of the control store fail (L2).
        try:
            await super()._async_write_data(*args, **kwargs)
        except Exception:
            self._note(False)
            raise
        self._note(True)

    def _note(self, ok: bool) -> None:
        if self._noted is not None:
            self._noted(ok)


def control_store(
    hass: HomeAssistant, entry_id: str, noted: Callable[[bool], None] | None = None
) -> ControlStore:
    """The control state alone, written at once and atomically on every change; ``noted`` is
    told whether each write went through (PB-16)."""
    return ControlStore(hass, entry_id, noted)


def alive_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """The last-run record (P-95): when the plugin last ran and its downtimes — small, written
    every ten minutes and at a clean stop, atomically."""
    return Store(hass, ALIVE_STORE_VERSION, alive_store_key(entry_id), atomic_writes=True)


def rooms_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """The rooms' history (I12.7b): each room as the plugin read it over the last
    ``HISTORY_DAYS``, each series one line of text; written half an hour after a change and at
    a clean stop, atomically."""
    return Store(hass, ROOMS_STORE_VERSION, rooms_store_key(entry_id), atomic_writes=True)


def history_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """The history's copy: the rolling history's recorded series as the plugin last held them
    (``core.history_store``) — written hourly and at a clean stop, atomically, its JSON built
    off the event loop (about 1 MB for 90,000 samples)."""
    return Store(
        hass,
        HISTORY_STORE_VERSION,
        history_store_key(entry_id),
        atomic_writes=True,
        serialize_in_event_loop=False,
    )


@dataclass(frozen=True, slots=True)
class ControlRead:
    """The control state as read, with the cautious answer to whether a hand-back is owed."""

    state: dict[str, Any]
    readable: bool  # read from the control store, or from a 0.2.1 entry store
    owed: bool
    main: object  # the entry's store as loaded: None when missing or unreadable
    rewrite: bool  # not from the control store: it (and the marker) are to be written


async def _async_try_load(store: Store[dict[str, Any]]) -> object:
    return (await _async_load(store))[0]


async def _async_load(store: Store[dict[str, Any]]) -> tuple[object, bool]:
    """What a store holds, and whether it could be read: an unsupported version or a read error
    gives nothing and ``False``."""
    try:
        return await store.async_load(), True
    except Exception:  # an unsupported version, a read error: it cannot be read
        count_failed(store.hass, "stored_data")
        _LOGGER.exception("Could not read the stored data of %s", store.key)
        return None, False


async def async_read_control_state(
    hass: HomeAssistant,
    entry_id: str,
    options: Any,
    *,
    main: Store[dict[str, Any]] | None = None,
    control: Store[dict[str, Any]] | None = None,
) -> ControlRead:
    """The control state of an entry, for setup, the options flow, removal, the repair release
    and a report of unreadable options alike:
    - the control store, when it holds a mapping;
    - otherwise, from an entry store without the marker (0.2.1's, or one 0.2.2 never saved),
      its ``control`` copy, or nothing owed without one. Such a store next to a control store
      was written by 0.2.1 after a downgrade: its copy is the newer one, and a hand-back either
      of them owes stays owed;
    - otherwise it cannot be read (missing, damaged, of another shape — Home Assistant renames a
      damaged file and returns nothing, as it does for a new entry). A hand-back is then owed
      when the options hold a control section or the entry store's copy owes one, and the state
      is that copy with the boiler held; otherwise nothing is owed — logged as information
      where neither store exists (a new entry's first start), as a warning where one does. An
      entry on its first start — made in the last half hour, with neither store there and
      nothing registered — owes nothing whatever its options hold (I6: control set up in the
      wizard has never held the boiler).
    """
    main = main_store(hass, entry_id) if main is None else main
    control = control_store(hass, entry_id) if control is None else control
    raw_control, control_read = await _async_load(control)
    raw_main, main_read = await _async_load(main)
    main_data = raw_main if isinstance(raw_main, dict) else None
    copy = main_data.get("control") if main_data is not None else None
    from_0_2_1 = main_data is not None and CONTROL_STORE_MARKER not in main_data
    if isinstance(raw_control, dict):
        if not (from_0_2_1 and isinstance(copy, dict)):
            return ControlRead(raw_control, True, owes_hand_back(raw_control), raw_main, False)
        _LOGGER.warning("The stored data was written by an earlier version; its copy is taken")
        state = dict(copy)
        if owes_hand_back(raw_control):
            state = assumed_owed_state(state)
        return ControlRead(state, True, owes_hand_back(state), raw_main, True)
    if from_0_2_1 and (copy is None or isinstance(copy, dict)):
        state = dict(copy or {})
        return ControlRead(state, True, owes_hand_back(state), raw_main, True)
    if raw_control is not None:
        _LOGGER.warning("Ignoring stored control data that is not a mapping")
    elif raw_main is None and control_read and main_read and _first_start(hass, entry_id):
        # I6 (decision 11): control set up in the wizard has never held the boiler.
        _LOGGER.info("A new entry: no control state stored yet, nothing held, so nothing is owed")
        return ControlRead({}, False, False, raw_main, True)
    if control_state_owed(copy, readable=False, has_control_section=has_control_section(options)):
        _LOGGER.error(
            "The stored control state cannot be read (missing or damaged); taken as holding the "
            "boiler: it is handed back first"
        )
        return ControlRead(assumed_owed_state(copy), False, True, raw_main, True)
    # F2: a new entry has neither store yet — its first start, the normal case — so that is
    # information; a store that should be there but is not stays a warning. With control
    # configured the loss is the error above.
    _LOGGER.log(
        logging.INFO if raw_control is None and raw_main is None else logging.WARNING,
        "No stored control state could be read; control is not configured, so nothing is owed",
    )
    return ControlRead({}, False, False, raw_main, True)


def _owed_flags(control: object) -> tuple[bool, bool] | None:
    if not isinstance(control, dict):
        return None
    return stored_flag(control.get("controlling")), stored_flag(control.get("hand_back_pending"))


def _mapping(value: object) -> dict[str, Any]:
    """Stored data as the mapping it should be: whatever the file holds, whatever its type
    says; nothing stored, or anything else, is empty."""
    if value is not None and not isinstance(value, dict):
        _LOGGER.warning("Ignoring stored data that is not a mapping")
    return value if isinstance(value, dict) else {}


def _vt_call(state: State | None) -> bool | None:
    """VT's call as its helper shows it: on, off, or not known."""
    return None if state is None else {"on": True, "off": False}.get(state.state)


def _emitters(installation: Installation) -> dict[str, str]:
    """Each room's emitter as its circuit lists it, for an event's evidence (I16.2)."""
    return {zone.zone_id: zone.emitter.value for zone in installation.zones}


def _answers_marked(why: Why | None, marked: Collection[str]) -> Why | None:
    """W66: the evidence of frequent starts with each ``marked`` room, too small to heat alone,
    told as starting the boiler only with others (``ANSWER_MARKED``) in place of what VT's
    thresholds give — yes, from or above its share, never —, and without that share. An answer not
    known stays; with no room marked, the evidence as it is."""
    if why is None or not marked:
        return why

    def told(row: Row) -> Row:
        answer = next((fact.value for fact in row.facts if fact.key == "answer"), None)
        if row.key not in marked or answer in (None, CallAnswer.UNKNOWN.value):
            return row
        shown: dict[str, str | None] = {"answer": ANSWER_MARKED, "from": None}
        facts = (
            replace(fact, value=shown[fact.key]) if fact.key in shown else fact
            for fact in row.facts
        )
        return replace(row, facts=tuple(facts))

    return replace(why, rows=tuple(told(row) for row in why.rows))


def _hold_of(status: ControlStatus) -> HoldKind | None:
    """W61: what the plugin held back at this control step, as the history keeps it: nothing with
    control off, handed back, beside another controller or under the boiler's own fault
    (``may_start``, ``held``); ``None``, not known, where "Heating held" is not. The least pause
    after heating (W4) to its end, also once "Heating held" no longer shows it — but for three kinds
    of steps, told as without the pause (``ControlStatus.without_pause``): the one that ended the
    burn, whose hold, the limit's say, is what ended it — with none ``IDLE`` where nobody wants
    heat, else ``NONE`` —, any while the outdoor cut-off holds, whose rules stand there, and any at
    which the limit keeps wanted heat back as well. W66: a hold of the limit for a room too small to
    heat alone is told apart (``small``)."""
    acts = status.may_start is not None and status.mode is not ControlMode.BOILER_FAULT
    opening = acts and status.guard is not None and status.guard.status is GuardStatus.OPENING
    small = acts and status.guard is not None and status.guard.status is GuardStatus.SMALL_ROOMS
    pausing = acts and status.pause_until is not None
    held = status.held is not None if status.held_known else None
    wanted = status.heat_wanted is True
    plain = status.without_pause if pausing and held is not None else None
    if plain is not None and (plain.began or status.cutoff_holds or (plain.held and plain.wanted)):
        kind = hold_kind(plain.held, plain.wanted, opening, small=small)
        if kind in KEPT_BACK or status.cutoff_holds:
            return kind
        return HoldKind.NONE if wanted else HoldKind.IDLE
    return hold_kind(held, wanted, opening, pausing, small)


def _accepting_older_copy(raw: object, fingerprint: dict[str, Any]) -> dict[str, Any]:
    """W33-D14, W61: the fingerprint a history's copy is checked against — without the cut-off's
    series, the holds' or both where the copy names none (written before they were kept): their
    absence is no change in what the other series are read from, and the copy reads as no cut-off
    and no hold told. Any other difference still makes the copy unusable
    (``history_from_stored``)."""
    stored = raw.get("fingerprint") if isinstance(raw, Mapping) else None
    kept = stored.get("series") if isinstance(stored, Mapping) else None
    if not isinstance(kept, Mapping):
        return fingerprint
    missing = {OUTDOOR_CUTOFF, HOLDS} - set(kept)
    series = {name: source for name, source in fingerprint["series"].items() if name not in missing}
    return {**fingerprint, "series": series}


def _append(series: Series[Any], t: float, value: object, band: float = 0.0) -> None:
    """A sample, never before the last; a number kept only past ``band`` (I14.19)."""
    last = series.last
    series.append_beyond(max(t, last.t) if last is not None else t, value, band)


def hand_over_wish(hass: HomeAssistant, entry_id: str, wish: bool) -> None:
    """O1 (I17.3): the next run of the entry starts with this wish, whatever its control store
    says (``WISH_HANDOVER_KEY``)."""
    hass.data.setdefault(WISH_HANDOVER_KEY, {})[entry_id] = wish


def _run_token(hass: HomeAssistant) -> str:
    """This Home Assistant run's token (PB-65): made at the first call in a run."""
    token = hass.data.get(RUN_KEY)
    if not isinstance(token, str):
        token = hass.data[RUN_KEY] = uuid.uuid4().hex
    return token


def _downtimes(
    record: object, main: object, now: float, created: float | None, run: str | None = None
) -> list[tuple[float, float]]:
    """P-95 (A11): the downtimes still within the rolling history, and the one that ends now.

    The last-run record says when the plugin last ran — its clean stop, or its last write before
    a crash — and keeps the earlier downtimes. Without a readable one (missing, damaged, of
    another shape) the downtime is never taken as none: the main store's copy of the downtimes
    is taken, and the one ending now is unknown back to the latest moment the main store shows
    the plugin running (``_last_seen``: a build that kept ``alive_at`` there is read once so).
    Without the main store either — a first run, or both lost — it counts from the entry's
    creation: a new entry marks only the moments since. Never further back than the rolling
    history (what the recorder gives back). A record written in this same Home Assistant run
    (``run``) adds none: the plugin was reloaded or set up again while Home Assistant — and its
    recorder — ran on (PB-65)."""
    floor = now - HISTORY_DAYS * DAY
    found = record if isinstance(record, dict) else None
    since = _timestamp(found.get("alive_at")) if found is not None else None
    kept: object = found.get("down") if found is not None else None
    stored = main if isinstance(main, dict) else None
    same_run = (
        since is not None and run is not None and found is not None and found.get("run") == run
    )
    if since is None:
        if record is not None:
            _LOGGER.warning("The record of when the plugin last ran cannot be read")
        kept = stored.get("down") if stored is not None else None
        seen = _last_seen(stored, now) if stored is not None else created
        since = floor if seen is None else max(seen, floor)
        _LOGGER.info(
            "No record of when the plugin last ran: the time since %s is taken as unknown",
            dt_util.utc_from_timestamp(since).isoformat(),
        )
    down: list[tuple[float, float]] = []
    for item in kept if isinstance(kept, list) else ():
        try:
            begin, end = (float(value) for value in item)
        except TypeError, ValueError:
            continue
        if math.isfinite(begin) and begin < end <= now and end >= floor:
            down.append((begin, end))
    if since < now and not same_run:
        down.append((since, now))
    return sorted(down)


def _interface_restarts(record: object, main: object, now: float) -> list[float]:
    """I22.19: the interface's restarts still within the rolling history, as the last-run
    record keeps them; where it keeps none it can read (missing, damaged, written before
    I22.19), the main store's copy; else none."""
    floor = now - HISTORY_DAYS * DAY
    for stored in (record, main):
        if isinstance(stored, dict):
            found = moments_from_stored(stored.get("interface_restarts"), floor, now)
            if found is not None:
                return found
    return []


def _interface_watch(
    hass: HomeAssistant, record: object, main: object, now: float
) -> RestartCount | None:
    """W29: the count of the interface's restarts as the last-run record keeps it; where that
    cannot be read (missing, damaged, of another shape), the main store's copy; else none, and it
    begins anew. A record that says ``null`` — no indicator was followed, or the count was dropped
    — is an answer: the copy, older, never comes back over it. An error is logged and gives none:
    the setup goes on."""
    try:
        for stored in (record, main):
            if not isinstance(stored, dict) or "interface_watch" not in stored:
                continue
            raw = stored["interface_watch"]
            if raw is None:
                return None
            found = count_from_stored(raw, now)
            if found is not None:
                return found
    except Exception:  # the count never stops the setup
        count_failed(hass, "interface_restarts")
        _LOGGER.exception("The count of the interface's restarts could not be read")
    return None


def _stated_unit(state: State | None) -> str | None:
    """The unit a state states, where it is a state with a value."""
    if state is None or state.state in UNAVAILABLE_STATES:
        return None
    unit = state.attributes.get("unit_of_measurement")
    return unit if isinstance(unit, str) else None


def _units_seen(raw: object) -> tuple[dict[str, UnitsSeen], float | None]:
    """I17.2: the units seen as the main store keeps them, and when they were last seen; an
    entity's that cannot be read is nothing seen."""
    if not isinstance(raw, dict):
        return {}, None
    entities = raw.get("entities")
    seen = {
        entity_id: UnitsSeen.from_stored(changes)
        for entity_id, changes in (entities.items() if isinstance(entities, dict) else ())
        if isinstance(entity_id, str)
    }
    return seen, _timestamp(raw.get("seen_at"))


def _timestamp(raw: object) -> float | None:
    """A stored moment, or ``None`` for anything that is not a finite number."""
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return None
    value = float(raw)
    return value if math.isfinite(value) else None


def _last_seen(stored: dict[str, Any], now: float) -> float | None:
    """The latest moment the entry's main store shows the plugin running: an ``alive_at`` a
    build kept there, the end of a day it summarised, an emitter factor (a build before I8.2) or
    a measured value it computed, its monitoring start; ``None`` without any. A moment after
    ``now`` (a clock set back) says nothing."""
    moments = [stored.get("alive_at"), stored.get("monitoring_since")]
    for key, field_name in (("daily", "end"), ("factors", "at"), ("measured", "at")):
        section = stored.get(key)
        for item in section.values() if isinstance(section, dict) else ():
            if isinstance(item, dict):
                moments.append(item.get(field_name))
    known = [t for t in map(_timestamp, moments) if t is not None and t <= now]
    return max(known, default=None)


# An entry this young with neither store may be on its first start (I6): long enough for a first
# setup that fails and is retried, short enough that a store lost later is never taken for it.
NEW_ENTRY_S = 30 * 60.0


def _first_start(hass: HomeAssistant, entry_id: str) -> bool:
    """Whether the entry, its stores not there, is on its first start: made in the last half
    hour, and none of its entities registered yet — an entry that ran keeps them, whatever
    became of its stores (a damaged file is renamed and reads as none)."""
    entry = hass.config_entries.async_get_entry(entry_id)
    created = None if entry is None else _created_at(entry)
    if created is None or dt_util.utcnow().timestamp() - created >= NEW_ENTRY_S:
        return False
    return not er.async_entries_for_config_entry(er.async_get(hass), entry_id)


def _totals(stored: object) -> dict[str, float]:
    """The long-run counts as stored (G11 E): numbers by name; anything else is dropped."""
    if not isinstance(stored, dict):
        return {}
    return {
        str(key): float(value)
        for key, value in stored.items()
        if isinstance(value, int | float) and not isinstance(value, bool) and value >= 0
    }


def _reach(raw: object) -> tuple[float, str] | None:
    """How far back the recorder reaches, as stored: its first day and the settings key it was
    found under; ``None`` for anything else — the recorder is then asked again."""
    if not isinstance(raw, dict):
        return None
    since, key = _timestamp(raw.get("since")), raw.get("settings")
    return None if since is None or not isinstance(key, str) else (since, key)


def _created_at(entry: ConfigEntry) -> float | None:
    """The entry's creation, ``None`` where it is not known (epoch 0: migrated from Home
    Assistant's old storage)."""
    created = getattr(entry, "created_at", None)
    try:
        at = created.timestamp() if isinstance(created, datetime) else 0.0
    except OverflowError, OSError, ValueError:
        return None
    return at if math.isfinite(at) and at > 0 else None


def _fit_since(raw: object, now: float) -> dict[ParameterKey, float]:
    """The stored moments of the user's resets (P-90). A reset whose moment cannot be read
    counts from ``now``: the days the user set aside are never fitted again, at the cost of
    waiting for new ones. A value that cannot be reset is ignored."""
    found: dict[ParameterKey, float] = {}
    for key, value in raw.items() if isinstance(raw, dict) else ():
        try:
            parameter = ParameterKey(key)
        except ValueError:
            parameter = None
        if parameter is None or parameter not in RESETTABLE:
            _LOGGER.warning("Ignoring a stored reset of %s, which cannot be reset", key)
            continue
        at = _timestamp(value)
        if at is None or at > now:
            _LOGGER.warning("An unreadable stored reset of %s: it counts from now", key)
            at = now
        found[parameter] = at
    return found


def _fit_undo(
    raw: object, raw_since: object, since: Mapping[ParameterKey, float], now: float
) -> dict[ParameterKey, FitUndo]:
    """W34: the stored records that let a reset be undone, read defensively. A record counts only
    where it is a mapping of a value that can be reset, its moment is the stored ``fit_since``'s
    own, and its earlier moment is none or a finite moment not after it nor after ``now``; any
    other is left out, each with one log line, and the reset can still be undone as one made by
    an earlier version (back to every day). ``since`` is ``fit_since`` as read, a moment in the
    future already brought to ``now``: the record follows it."""
    found: dict[ParameterKey, FitUndo] = {}
    if raw is None:
        return found
    if not isinstance(raw, dict):
        _LOGGER.warning("Ignoring the stored undo records of the resets: not a mapping")
        return found
    moments = raw_since if isinstance(raw_since, dict) else {}
    for key, record in raw.items():
        try:
            parameter: ParameterKey | None = ParameterKey(key)
        except ValueError:
            parameter = None
        problem = None
        before: float | None = None
        if parameter is None or parameter not in RESETTABLE:
            problem = "of a value that cannot be reset"
        elif parameter not in since:
            problem = "no reset of it is in force"
        elif not isinstance(record, dict):
            problem = "not a mapping"
        else:
            at = _timestamp(record.get("at"))
            before_raw = record.get("before")
            before = None if before_raw is None else _timestamp(before_raw)
            if at is None or at != _timestamp(moments.get(parameter.value)):
                problem = "its moment is not that of the reset in force"
            elif before_raw is not None and (before is None or before > min(at, now)):
                problem = "its earlier moment cannot be true"
        if problem is not None or parameter is None:
            _LOGGER.warning("Ignoring a stored undo record of %s: %s", key, problem)
            continue
        moved = since[parameter]
        found[parameter] = FitUndo(moved, None if before is None else min(before, moved))
    return found


def _lowest_since(raw: object, now: float) -> tuple[float, float | None] | None:
    """W53: the stored lowest water temperature the plugin set and since when (``None``: not
    known to have changed since monitoring began). A record that cannot be read is left out,
    with one log line; a moment in the future (a clock set back) counts from ``now``."""
    if raw is None:
        return None
    value = _timestamp(raw.get("value")) if isinstance(raw, dict) else None
    at_raw = raw.get("at") if isinstance(raw, dict) else None
    at = None if at_raw is None else _timestamp(at_raw)
    if value is None or (at_raw is not None and at is None):
        _LOGGER.warning("Ignoring the stored moment the lowest water temperature was last changed")
        return None
    return value, None if at is None else min(at, now)


FIT_MOVED = 0.01  # a relative change in a fitted value worth saving
FIT_CONFIDENCE_MOVED = 0.02


def _moved(before: Estimate | None, after: Estimate) -> bool:
    """Whether a measured value moved enough to be saved again."""
    if before is None:
        return True
    if (before.range_share is None) != (after.range_share is None):
        return True  # I13.4: a range found for a value kept without one, or lost
    shares = (before.range_share or 0.0, after.range_share or 0.0)
    return (
        abs(after.value - before.value) > FIT_MOVED * max(abs(before.value), 1e-9)
        or abs(after.confidence - before.confidence) > FIT_CONFIDENCE_MOVED
        or abs(shares[1] - shares[0]) > FIT_CONFIDENCE_MOVED
    )


# P-87: what a day's summary depends on. Any other option — the water volume, the pressure
# signal, the alarms, control — leaves the stored days as they are. The loss coefficient is not
# here either: the load share is computed from each day's outdoor temperatures with the model
# of now (P-91).
SUMMARY_PARAMETERS = (
    ParameterKey.BOILER_MIN_POWER,
    ParameterKey.BOILER_MAX_POWER,
    ParameterKey.GAS_AT_MIN_POWER,
    ParameterKey.GAS_AT_MAX_POWER,
    ParameterKey.MAX_CH_SETPOINT,
    ParameterKey.HEATING_THRESHOLD,
)
SUMMARY_SIGNALS = (
    Signal.FLAME,
    Signal.FLOW,
    Signal.RETURN,
    Signal.MODULATION,
    Signal.CH_SETPOINT,
    Signal.DHW_ACTIVE,
    Signal.CH_ACTIVE,
    Signal.GAS_METER,
    Signal.OUTDOOR,
)


def summary_settings(
    config: EntryConfig, source: Callable[[str], str] | None = None
) -> dict[str, Any]:
    """What shapes a day's summary, and only that (P-87): the monitor's options, the parameters
    it uses as the user entered them — the gas rates only without a gas meter, which decides
    the gas then — and what feeds the signals it reads and the weather. PB-17: an entity
    counts by ``source`` — its registry entry, which a rename keeps — so a rename the plugin
    follows (P-19) keeps the stored days. The zones are not here, though they shape one stored
    field, the water bands (W53): which rooms tell their opening, and whose water a burn was
    (``HouseWaters``). They are left out on purpose: a new key would set every kept day aside,
    the heat loss's with them (W34's plan, fact 4); a day's bands are counted as the rooms and
    waters were when it was summarised, and a day without them says nothing there."""
    options = config.monitor.monitor
    named = source if source is not None else str
    parameters = [
        key
        for key in SUMMARY_PARAMETERS
        if config.signals.get(Signal.GAS_METER) is None
        or key not in (ParameterKey.GAS_AT_MIN_POWER, ParameterKey.GAS_AT_MAX_POWER)
    ]
    return {
        "options": {
            "condensing_return": options.condensing_return,
            "short_burn_s": options.short_burn_s,
            "modulation_scale": options.modulation_scale.value,
            "has_dhw": options.has_dhw,
            "setpoint_margin": options.setpoint_margin,
        },
        "parameters": {key.value: config.parameters.value(key) for key in parameters},
        "signals": {
            signal.value: None if (entity := config.signals.get(signal)) is None else named(entity)
            for signal in SUMMARY_SIGNALS
        },
        "weather": named(config.weather) if config.weather else config.weather,
    }


def gas_source(config: EntryConfig) -> str:
    """W63: where the days' gas comes from, in the words the page uses: ``meter`` where a gas
    meter is mapped; else ``modulation`` where the modulation and both gas rates are (an
    estimate); else ``not_offered`` for an oil boiler, whose settings have no gas fields; else
    ``off`` where gas use is switched off, ``none`` where it is on and nothing feeds it."""
    if Signal.GAS_METER in config.signals:
        return "meter"
    rated = all(
        config.parameters.value(key) is not None
        for key in (ParameterKey.GAS_AT_MIN_POWER, ParameterKey.GAS_AT_MAX_POWER)
    )
    if Signal.MODULATION in config.signals and rated:
        return "modulation"
    if config.panel.heat_source is HeatSource.OIL:
        return "not_offered"
    return "none" if config.gas_use else "off"


def gas_key(config: EntryConfig, source: Callable[[str], str] | None = None) -> str:
    """W63: a short key for the gas source a day's gas is measured with, so days of two sources
    are never fitted in one line: for the meter, its registry source (``source``, as in
    ``summary_settings``: a rename keeps it) and whether the boiler heats hot water; for the
    modulation, both gas rates, its registry source, its scale and the hot water; ``""`` where
    there is no source. ``summary_settings`` does not change for it: a new key there would set
    every kept day aside."""
    named = source if source is not None else str
    kind = gas_source(config)
    options = config.monitor.monitor
    if kind == "meter":
        return settings_key(
            {
                "source": kind,
                "meter": named(config.signals[Signal.GAS_METER]),
                "has_dhw": options.has_dhw,
            }
        )
    if kind == "modulation":
        return settings_key(
            {
                "source": kind,
                "rates": [
                    config.parameters.value(ParameterKey.GAS_AT_MIN_POWER),
                    config.parameters.value(ParameterKey.GAS_AT_MAX_POWER),
                ],
                "modulation": named(config.signals[Signal.MODULATION]),
                "modulation_scale": options.modulation_scale.value,
                "has_dhw": options.has_dhw,
            }
        )
    return ""


def local_days(start: float, end: float) -> list[tuple[float, float]]:
    """Whole days in Home Assistant's time zone inside ``[start, end)``."""
    tz = dt_util.get_default_time_zone()
    day = datetime.fromtimestamp(start, tz).date()
    days: list[tuple[float, float]] = []
    while True:
        begin = datetime.combine(day, time(), tz).timestamp()
        if begin >= end:
            return days
        finish = datetime.combine(day + timedelta(days=1), time(), tz).timestamp()
        if begin >= start and finish <= end:
            days.append((begin, finish))
        day += timedelta(days=1)


def _pieces(start: float, now: float) -> list[tuple[float, float]]:
    """The full read's pieces: a day each from ``start``, the last open to now and beyond (rows
    keep coming while it runs)."""
    edges = [start + day * DAY for day in range(math.ceil((now - start) / DAY))]
    ends = [*edges[1:], math.inf]
    return list(zip(edges, ends, strict=True))


def _oldest_state(recorder: Any) -> float | None:
    """The recorder's oldest state (Home Assistant's own history reads it to know whether it
    has a state at a moment); ``None`` where it does not say."""
    oldest = getattr(getattr(recorder, "states_manager", None), "oldest_ts", None)
    if isinstance(oldest, bool) or not isinstance(oldest, int | float):
        return None
    return float(oldest)


def _plugin_version(hass: HomeAssistant) -> str | None:
    """The plugin's version, as its manifest gives it."""
    from homeassistant.loader import async_get_loaded_integration

    try:
        version = async_get_loaded_integration(hass, DOMAIN).version
    except Exception:  # not loaded as an integration: no version to tell
        return None
    return None if version is None else str(version)


def _recorder(hass: HomeAssistant) -> Any:
    from homeassistant.helpers.recorder import get_instance

    return get_instance(hass)


def _significant_states() -> Any:
    from homeassistant.components.recorder import history as recorder_history

    return recorder_history.get_significant_states
