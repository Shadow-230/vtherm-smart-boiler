"""Constants shared by the integration. No Home Assistant imports."""

from __future__ import annotations

from collections.abc import Mapping

DOMAIN = "vtherm_smart_boiler"
# Fired when the boiler's call for heat changes, and when VT's central boiler begins to wait its
# activation delay (2026-10-14, I12).
BOILER_CALL_EVENT = f"{DOMAIN}_boiler_call"
# Fired at every end of a hot-water request, once: the charge started, no charge at the limit,
# not known, or cut short by a stop — also one a start finds left on after a crash (I25.1).
HOT_WATER_REQUEST_ENDED_EVENT = f"{DOMAIN}_hot_water_request_ended"
# Fired once at the start and once at the end of the lock's alarm: the limit of open valves keeps
# heating off because a valve cannot be read (W61, R11).
VALVE_LOCK_EVENT = f"{DOMAIN}_valve_lock"
VT_DOMAIN = "versatile_thermostat"
# The integrations the gateway paths write through: Home Assistant's OpenTherm Gateway, and MQTT
# for the OTGW firmware's commands.
OPENTHERM_GW_DOMAIN = "opentherm_gw"
MQTT_DOMAIN = "mqtt"
STORAGE_VERSION = 1  # the entry's store, ``<DOMAIN>.<entry_id>``
# The control store, ``<DOMAIN>.<entry_id>.control``: the control state alone, written at once.
CONTROL_STORE_VERSION = 1
# The last-run record, ``<DOMAIN>.<entry_id>.alive``: when the plugin last ran and its downtimes
# (P-95), small and written often, so the entry's store is not.
ALIVE_STORE_VERSION = 1
# The journal, ``<DOMAIN>.<entry_id>.journal``: what the plugin decided and why, for the Boiler
# page (I10.6) — kept apart, so the entry's store and its version stay as they are.
JOURNAL_STORE_VERSION = 1
# The rooms' history, ``<DOMAIN>.<entry_id>.rooms``: what the plugin read of each room through
# ``vtherm_api`` over the last ``HISTORY_DAYS`` (I12.7b), kept apart from the entry's store.
ROOMS_STORE_VERSION = 1
# The built-in "heat now" (I14.21), ``<DOMAIN>.<entry_id>.heat_now``: the runs of the last 24 hours
# and the hot-water setpoint a run must put back, written before its raise.
HEAT_NOW_STORE_VERSION = 1
# The history's copy, ``<DOMAIN>.<entry_id>.history``: the rolling history's recorded series as
# the plugin last held them — a cache, so a start reads the recorder only since it was written.
HISTORY_STORE_VERSION = 1
# The advice issues raised (I24.1), ``<DOMAIN>.<entry_id>.advice``: each with what its text and its
# rule need, so a start creates them again before any analysis runs.
ADVICE_STORE_VERSION = 1
# In the entry's store: the control state lives in its own store (0.2.2 on). Without it, the
# entry's store is 0.2.1's, whose "control" copy is the state.
CONTROL_STORE_MARKER = "control_store"
# The repair issue of a control state that could not be read (a notice, not fixable). I24.2, live
# state: a hand-back owed.
UNREADABLE_ISSUE = "control_state_unreadable"
# The entry's one latch issue (V7; decision 7, Y1): every latch, whatever its cause — another
# controller (naming the target and the value seen), an ignored write set to hand back, heating
# off ignored from the start — its text naming the cause. Fixable: its button restores control.
LATCHED_ISSUE = "control_latched"
# W61 (R11), what the limit of open valves has to tell, ``<this>_<entry>``, live state: heating
# locked as a valve cannot be read — fixable, its button switches the limit off —, with a text of
# its own while a room is near freezing; a valve or relay not readable for ten minutes; and rooms
# held for an hour.
VALVES_NOT_KNOWN_ISSUE = "valves_not_known"
VALVES_NOT_KNOWN_FROST = "valves_not_known_frost"
VALVE_OPENING_LOST_ISSUE = "valve_opening_lost"
ROOMS_HELD_LONG_ISSUE = "rooms_held_long"
# W9 (R38a, R39), what the valves held open until the pump stops have to tell, ``<this>_<entry>``,
# live state too: one that did not close in time, and one a late command of the plugin's shut after
# VT had opened it.
VALVE_NOT_CLOSED_ISSUE = "valve_not_closed"
VALVE_SHUT_LATE_ISSUE = "valve_shut_late"
# W18 (W18-D2 b): the control store says a modulation cap 0.2.3-beta.1 set may still be in force,
# which this version no longer removes — a persistent warning, ``<this>_<entry>``, raised once at
# the start that reads it. Its text by the route that may hold the cap: the gateway's (this key),
# or any other device's (``CAP_NOT_RELEASED_DEVICE``).
CAP_NOT_RELEASED_ISSUE = "modulation_cap_not_released"
CAP_NOT_RELEASED_DEVICE = "modulation_cap_not_released_device"

# Control options removed in 0.2.1: VT decides whether to heat (anti-cycling and the summer
# switch went), and nothing is written to the boiler's memory (the daily cap went).
# ``summer_threshold`` stays removed: W33's outdoor cut-off (the owner's decisions of 2026-12-18)
# has keys of its own (``control_config.CUTOFF_KEYS``), so a stray ``summer_threshold`` is never
# read as its threshold.
REMOVED_CONTROL_OPTIONS = (
    "min_change",
    "min_burn_min",
    "min_off_min",
    "min_on_min",
    "min_pause_min",
    "max_starts_per_hour",
    "max_switches_per_hour",
    "daily_cap",
    "cap_reaction",
    "summer_threshold",
)

# Keys of the config entry's options.
LEVEL = "level"
LEVEL_SIMPLE = "simple"
LEVEL_ADVANCED = "advanced"
SIGNALS = "signals"
WEATHER = "weather"
BOILER = "boiler"
PARAMETERS = "parameters"
CIRCUITS = "circuits"
ZONES = "zones"
BUILDING = "building"
# I14.4: the sections the setup left for later, kept in the options until confirmed there.
SETUP_LEFT = "setup_left"
# I14.22's Boiler page sidebar settings, gone with I15.4 (the owner's decision 7): the migration
# to minor version 31 drops what is stored.
SIDEBAR = "sidebar"
# The Boiler page in Home Assistant's sidebar, for every user: a setting of "General", on by
# default (the owner, 2026-12-05; its switch before). Its cards stay whatever it says.
SIDEBAR_PAGE = "sidebar_page"
# What a save changes without reloading the entry: the level of detail, which changes only what
# the settings show, and the Boiler page in the sidebar, shown or hidden at once.
NOT_RELOADED = frozenset({LEVEL, SIDEBAR_PAGE})
# O1 (I17.3): switching control on refused because its run is ending — a reload or a stop under
# way — and the wish could not reach the next run. Only a refusal, never a blocker.
CONTROL_RESTARTING = "control_restarting"
REFERENCE_ROOM = "reference_room"  # removed in I8.1; the migration drops what is stored
MONITOR = "monitor"
# The freshness limits the user set, gone with I15.4 (the owner's decision 4): the plugin's
# automatic limits judge every signal; the migration to minor version 31 drops what is stored.
FRESHNESS = "freshness"
CONTROL = "control"
# I8 (decision D4): a relay asks whether the boiler is read through another integration too;
# the answer is stored with the connection.
RELAY_READS = "relay_reads_boiler"
# What a relay without another integration can read: the boiler's water through sensors of its
# own, its electric power, the gas meter and the outdoor temperature (the weather apart).
RELAY_SIGNALS = ("flame", "flow", "return", "boiler_power", "gas_meter", "outdoor")
# I8.5b (decision D3): the read-backs are boiler signals — the setpoint the boiler received (the
# "CH setpoint" signal) and heating on/off as it gets it, a field of its own that no monitor
# feature reads — and control takes them from there, under its options' own names.
CH_ENABLED = "ch_enabled"
READ_BACK_SIGNALS: Mapping[str, str] = {
    "ch_setpoint": "confirmed_entity",
    CH_ENABLED: "ch_confirmed_entity",
}
# I14.20: the user's own hot-water controls, picked with the signals: the Boiler page shows them
# and lets an administrator use them through Home Assistant's own actions — the hot-water
# setpoint's writable entity, hot water's on/off, and a "heat now" script or button. The plugin
# writes to hot water only in its built-in "heat now" (I14.21), through the setpoint's entity,
# and puts the value back; hot water's on/off it never writes.
DHW_SETPOINT_CONTROL = "dhw_setpoint_control"
DHW_ENABLE_CONTROL = "dhw_enable_control"
HOT_WATER_CONTROLS = (DHW_SETPOINT_CONTROL, DHW_ENABLE_CONTROL)
# The signals section's fields that are no boiler signal: nothing the monitor reads.
NOT_SIGNALS = frozenset({CH_ENABLED, *HOT_WATER_CONTROLS})

# Clocks.
TICK_SECONDS = 30
# Control runs more often than its 30 s keep-alive, so a late tick never lets an override that
# must be repeated within a minute lapse.
CONTROL_TICK_SECONDS = 10
SUMMARY_SECONDS = 300
FORECAST_SECONDS = 30 * 60
HISTORY_DAYS = 8
# The full read of the recorder pauses this long after each piece it reads, so Home Assistant's
# database executor and start-up stay free meanwhile (provisional, K4).
HISTORY_READ_PAUSE_S = 0.25
REFRESH_COOLDOWN_SECONDS = 10


def main_store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}"


def control_store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.control"


def alive_store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.alive"


def journal_store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.journal"


def rooms_store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.rooms"


def heat_now_store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.heat_now"


def history_store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.history"


def advice_store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.advice"


# -- I22 (agent A): the hot-water request ------------------------------------------------------
# ``<DOMAIN>.<entry_id>.hot_water_request``: the request on and the last one's outcome, so a
# request a run left on comes back off, cut short by a stop (``core.hot_water_request``). The
# built-in "heat now"'s store above (``heat_now_store_key``) is only read: the first start of
# I22 finishes what it owes, then it goes (``heat_now_return``).
HOT_WATER_REQUEST_STORE_VERSION = 1


def hot_water_request_store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.hot_water_request"


# -- end of I22's hot-water request --------------------------------------------------------------


def stored_flag(raw: object) -> bool:
    """A stored flag; anything that is not a clear "no" counts as set (the cautious side)."""
    return raw is not False and raw is not None and raw != 0


def owes_hand_back(stored_control: object) -> bool:
    """Whether the control part of an entry's store says the boiler may hold a value of ours or
    a hand-back is still owed. A flag that cannot be read counts as set."""
    return isinstance(stored_control, Mapping) and (
        stored_flag(stored_control.get("hand_back_pending"))
        or stored_flag(stored_control.get("controlling"))
    )


def sidebar_page_on(options: Mapping[str, object]) -> bool:
    """Whether the options put the Boiler page in the sidebar: on unless set off."""
    return options.get(SIDEBAR_PAGE, True) is not False


def reloaded_options(options: Mapping[str, object]) -> dict[str, object]:
    """The options a save reloads the entry for: all but ``NOT_RELOADED``. Two sets of options
    equal here run the entry the same."""
    return {key: value for key, value in options.items() if key not in NOT_RELOADED}


def has_control_section(options: object) -> bool:
    """Whether the options hold a control section: a ``control`` mapping naming a write path,
    whether or not it can be parsed. Such an entry may have held the boiler — unless it is on its
    first start, as one whose control was set up in the wizard (I6; ``coordinator``)."""
    if not isinstance(options, Mapping):
        return False
    control = options.get(CONTROL)
    return isinstance(control, Mapping) and control.get("write_path") not in (None, "")


def control_state_owed(state: object, *, readable: bool, has_control_section: bool) -> bool:
    """Whether a hand-back is owed, the same answer in setup, the options flow, removal and a
    report of unreadable options. A state that was read owes one when its flags say so. One that
    could not be read — a store missing, damaged or of another shape — owes one whenever control
    is configured, or when what is left of it (the entry store's copy) says so: a lost memory
    counts as "the plugin held the boiler"."""
    if owes_hand_back(state):
        return True
    return not readable and has_control_section


def assumed_owed_state(copy: object) -> dict[str, object]:
    """The state taken when it could not be read but a hand-back is owed: what the entry store's
    copy still holds (the options that took the boiler, the latches), with the boiler held and
    its hand-back owed."""
    kept = dict(copy) if isinstance(copy, Mapping) else {}
    return {**kept, "controlling": True, "hand_back_pending": True}
