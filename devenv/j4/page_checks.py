"""J4: what the Boiler page reads from the plugin, checked as the page depends on it — the
installation, the curve with a draft, the days, the burns — the last 24 h and the Burner tab's
windows (I18, L46) —, the hot-water charges, the hot-water request (I22) and the boiler
diagnosis's method and spans (I22.10, I22.12, I22.14) — scenario P2 in ``run.py`` —, and "Boiler
now"'s three states with the Overview's status beside it (W46, V11 in ``vt_boiler.py``). Pure, so that
the in-process test (``tests/integration/test_j4_page.py``) holds these checks against the
plugin's real commands. Each function returns what is wrong, in words; nothing means all is well.
"""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Iterable, Mapping, Sequence
from itertools import pairwise
from typing import Any
from zoneinfo import ZoneInfo

BURN_KINDS = frozenset({"ch", "dhw", "unknown"})
WEEKS_SHOWN = 12
WEEK_KEYS = frozenset({"start", "end", "days", "gas", "degree_days", "per_degree_day"})
SIGNATURE_KEYS = frozenset(
    {"days", "observing", "control", "comparison", "min_days", "min_spread_k"}
)


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def installation_problems(answer: Mapping[str, Any], zones: Iterable[str]) -> list[str]:
    """The entry as the page draws it: its circuits with these zones, the flame and flow it
    reads, its own entities — control the state shown, a binary sensor since I11.3 — the
    curve's settings with what the page may change of them, and VT's two thresholds for its
    tile (I14.12)."""
    problems: list[str] = []
    circuits = answer.get("circuits") or []
    if not circuits:
        problems.append("no circuit")
    shown = {zone.get("entity_id") for circuit in circuits for zone in circuit.get("zones", [])}
    if shown != set(zones):
        problems.append(f"zones {sorted(str(z) for z in shown)}")
    signals = answer.get("signals") or {}
    problems += [f"no signal {name}" for name in ("flame", "flow") if not signals.get(name)]
    entities = answer.get("entities") or {}
    if not str(entities.get("control", "")).startswith("binary_sensor."):
        problems.append(f"control is {entities.get('control')!r}")
    if not str(entities.get("control_state", "")).startswith("sensor."):
        problems.append(f"control state is {entities.get('control_state')!r}")
    curve = answer.get("curve")
    if not isinstance(curve, Mapping) or not _number(curve.get("slope")):
        problems.append(f"no curve: {curve!r}")
    else:
        # I14.12: what the page may change, each with the settings' bounds and step.
        page = curve.get("page") or {}
        for key in ("slope", "shift"):
            bounds = page.get(key) or {}
            if not all(_number(bounds.get(name)) for name in ("min", "max", "step")):
                problems.append(f"the page cannot change {key}: {bounds!r}")
    # I14.12 (N30): VT's two thresholds as picked, for the page's tile — names or none.
    thresholds = answer.get("vt_thresholds")
    if not isinstance(thresholds, Mapping) or set(thresholds) != {"devices", "power"}:
        problems.append(f"VT's thresholds are {thresholds!r}")
    # I22.9: the return below which the flue gas condenses, the heat source's — the page draws
    # it, never a fixed 55 °C.
    condensing = (answer.get("boiler") or {}).get("condensing_return")
    if not (_number(condensing) and 30.0 <= condensing <= 60.0):
        problems.append(f"the condensing return is {condensing!r}")
    return problems


def curve_problems(answer: Mapping[str, Any]) -> list[str]:
    """The curve's points: outdoor rising, the water never rising with it, no problem named."""
    points = answer.get("points") or []
    if len(points) < 2:
        return [f"{len(points)} points"]
    if not all(len(p) == 2 and _number(p[0]) and _number(p[1]) for p in points):
        return ["a point is not (outdoor, water)"]
    problems: list[str] = []
    pairs = list(pairwise(points))
    if not all(a[0] < b[0] for a, b in pairs):
        problems.append("the outdoor temperature does not rise")
    if not all(b[1] <= a[1] for a, b in pairs):
        problems.append("the water rises with the outdoor temperature")
    if answer.get("problems"):
        problems.append(f"problems named: {answer['problems']}")
    return problems


def draft_problems(saved: Mapping[str, Any], draft: Mapping[str, Any]) -> list[str]:
    """A draft with a warmer design point: warmer water somewhere, cooler nowhere."""
    before, after = saved.get("points") or [], draft.get("points") or []
    if len(before) != len(after) or not before:
        return [f"{len(before)} points against {len(after)}"]
    if any(b[1] < a[1] for a, b in zip(before, after, strict=True)):
        return ["the draft's water is cooler somewhere"]
    if not any(b[1] > a[1] for a, b in zip(before, after, strict=True)):
        return ["the draft changes nothing"]
    return []


def days_problems(answer: Mapping[str, Any]) -> list[str]:
    """The days oldest first, at most 12 weeks with their fields, and the signature's parts."""
    problems: list[str] = []
    starts = [day.get("start") for day in answer.get("days", [])]
    if not all(_number(start) for start in starts) or starts != sorted(starts):
        problems.append("the days are not oldest first")
    weeks = answer.get("weeks")
    if not isinstance(weeks, list) or len(weeks) > WEEKS_SHOWN:
        problems.append(f"weeks: {weeks!r}")
    else:
        problems += [
            f"a week lacks {sorted(WEEK_KEYS - set(week))}"
            for week in weeks
            if not WEEK_KEYS <= set(week)
        ]
    signature = answer.get("signature")
    if not isinstance(signature, Mapping) or not SIGNATURE_KEYS <= set(signature):
        problems.append("the signature lacks its parts")
    if "gas_unit" not in answer:
        problems.append("no gas unit")
    return problems


def hot_water_problems(answer: Mapping[str, Any]) -> list[str]:
    """I14.20: the boiler's hot-water charges — whether "hot water active" is mapped, the last
    charge ended and the one running (each with its times), today's count and time, and the
    start difference (a size and its charges) or none."""
    if not isinstance(answer.get("mapped"), bool):
        return [f"mapped: {answer.get('mapped')!r}"]
    problems: list[str] = []
    for key, ended in (("last", True), ("ongoing", False)):
        charge = answer.get(key)
        if charge is None:
            continue
        if not isinstance(charge, Mapping) or not _number(charge.get("start")):
            problems.append(f"{key}: {charge!r}")
        elif ended != _number(charge.get("end")):
            problems.append(f"{key}'s end: {charge.get('end')!r}")
    if not (isinstance(answer.get("count"), int) and _number(answer.get("seconds"))):
        problems.append(f"today: {answer.get('count')!r}, {answer.get('seconds')!r}")
    difference = answer.get("start_difference")
    if difference is not None and not (
        isinstance(difference, Mapping)
        and _number(difference.get("kelvin"))
        and isinstance(difference.get("charges"), int)
    ):
        problems.append(f"start difference: {difference!r}")
    return problems


# I22.1: why a press is refused, and how a request ended (``core.hot_water_request``).
REQUEST_REFUSALS = frozenset({"no_hot_water", "already_on", "charging"})
REQUEST_OUTCOMES = frozenset({"charge_started", "no_charge", "unknown", "cut_by_stop"})


def request_problems(answer: Mapping[str, Any]) -> list[str]:
    """I22: the hot-water request as the tile reads it — whether the boiler type has it, whether
    it is on, when it was asked and until when (the limit after the press), why a press would be
    refused (always "no hot water" where it is not there, "already on" while on), and how the last
    one ended, a charge's start only with the outcome "charge started". Read only: never pressed
    here."""
    problems: list[str] = []
    available, on, refusal = answer.get("available"), answer.get("on"), answer.get("refusal")
    if not isinstance(available, bool):
        problems.append(f"available: {available!r}")
    if not isinstance(on, bool):
        problems.append(f"on: {on!r}")
    if refusal is not None and refusal not in REQUEST_REFUSALS:
        problems.append(f"refusal: {refusal!r}")
    if available is False and refusal != "no_hot_water":
        problems.append(f"not available, and the refusal is {refusal!r}")
    if available is True and on is True and refusal != "already_on":
        problems.append(f"on, and the refusal is {refusal!r}")
    limit = answer.get("limit_s")
    if not (_number(limit) and limit > 0):
        problems.append(f"limit: {limit!r}")
    asked, until = answer.get("asked_at"), answer.get("until")
    if on is True:
        if not (_number(asked) and _number(until) and _number(limit)):
            problems.append(f"on, asked at {asked!r} until {until!r}")
        elif abs(until - asked - limit) > 1.0:
            problems.append(f"until {until!r}: not the limit after the press {asked!r}")
    elif asked is not None or until is not None:
        problems.append(f"off, yet asked at {asked!r} until {until!r}")
    problems += _last_request_problems(answer.get("last"))
    return problems


def restarts_problems(answer: Any, restarts: int) -> list[str]:
    """W29: the page's ``gateway`` answer once the indicator showed ``restarts`` restarts since it
    was picked: the group's five keys, its state "ok", the counts of a day and of seven days,
    fewer than kept at most, the last one's moment where there was one, and since when it is
    followed, not after the last restart."""
    group = answer.get("gateway") if isinstance(answer, Mapping) else None
    if not isinstance(group, Mapping):
        return [f"no group: {answer!r}"]
    problems = [
        f"no {key!r}"
        for key in ("state", "readings", "facts", "lists", "notes")
        if key not in group
    ]
    if group.get("state") != "ok":
        problems.append(f"state: {group.get('state')!r}")
    facts = group.get("facts")
    if not isinstance(facts, Mapping):
        return [*problems, f"facts: {facts!r}"]
    problems += [
        f"{key}: {facts.get(key)!r}, not {restarts}"
        for key in ("restarts_24h", "restarts_7d")
        if isinstance(facts.get(key), bool) or facts.get(key) != restarts
    ]
    if facts.get("more") is not False:
        problems.append(f"more: {facts.get('more')!r}")
    last, since = facts.get("last_restart"), facts.get("since")
    if not _number(since):
        problems.append(f"since: {since!r}")
    if restarts == 0:
        if last is not None:
            problems.append(f"no restart, yet the last at {last!r}")
    elif not _number(last):
        problems.append(f"last restart: {last!r}")
    elif _number(since) and last < since:
        problems.append(f"the last restart {last!r} before the count began {since!r}")
    return problems


def ignition_problems(
    answer: Any, rises: Mapping[str, int], counts: Mapping[str, int]
) -> list[str]:
    """W29.8: the page's ``gateway`` answer on the boiler's own counts, by signal
    (``failed_ignitions``, ``flame_losses``): each read well and at ``counts``, risen by ``rises`` in
    the last 24 hours, and by no less in the 7 days."""
    group = answer.get("ignition") if isinstance(answer, Mapping) else None
    if not isinstance(group, Mapping):
        return [f"no group: {answer!r}"]
    facts = group.get("facts")
    if not isinstance(facts, Mapping):
        return [f"facts: {facts!r}"]
    found = group.get("readings")
    readings = {
        reading.get("signal"): reading
        for reading in (found if isinstance(found, list) else [])
        if isinstance(reading, Mapping)
    }
    problems: list[str] = []
    for signal, count in counts.items():
        reading = readings.get(signal, {})
        if (reading.get("state"), reading.get("value")) != ("ok", count):
            problems.append(f"{signal}: {reading!r}, not {count}")
    for signal, rise in rises.items():
        day, week = facts.get(f"{signal}_24h"), facts.get(f"{signal}_7d")
        if isinstance(day, bool) or day != rise:
            problems.append(f"{signal} in 24 h: {day!r}, not {rise}")
        if not _number(week) or week < rise:
            problems.append(f"{signal} in 7 days: {week!r}, less than {rise}")
    return problems


def _last_request_problems(last: Any) -> list[str]:
    if last is None:
        return []
    if not isinstance(last, Mapping):
        return [f"last: {last!r}"]
    asked, ended = last.get("asked_at"), last.get("ended_at")
    outcome, charge = last.get("outcome"), last.get("charge_at")
    problems: list[str] = []
    if not (_number(asked) and _number(ended)) or ended < asked:
        problems.append(f"last asked at {asked!r}, ended at {ended!r}")
    if outcome not in REQUEST_OUTCOMES:
        problems.append(f"last outcome: {outcome!r}")
    if outcome == "charge_started":
        if not (_number(charge) and _number(asked) and charge >= asked):
            problems.append(f"last charge at {charge!r}")
    elif charge is not None:
        problems.append(f"a charge at {charge!r} beside the outcome {outcome!r}")
    return problems


# I22.10, I22.14: how the diagnosis judged the starts, and why it is provisional.
STARTS_METHODS = frozenset({"plain", "season"})
PROVISIONAL_CAUSES = frozenset({"too_few_days", "days_without_bands", "season_not_seen"})


def diagnosis_problems(attributes: Mapping[str, Any]) -> list[str]:
    """I22.10, I22.12, I22.14: the boiler diagnosis's attributes the page reads — the method
    the starts were judged by, the cause of "provisional" exactly where it is provisional, the
    days read back before monitoring began, and each reason's spans in whole days. All are
    empty before a diagnosis."""
    problems: list[str] = []
    method = attributes.get("starts_method")
    if method is not None and method not in STARTS_METHODS:
        problems.append(f"starts method: {method!r}")
    provisional, cause = attributes.get("provisional"), attributes.get("provisional_cause")
    if cause is not None and cause not in PROVISIONAL_CAUSES:
        problems.append(f"provisional cause: {cause!r}")
    if provisional is not None and bool(provisional) != (cause is not None):
        problems.append(f"provisional {provisional!r} with the cause {cause!r}")
    read_back = attributes.get("days_read_back")
    if read_back is not None and not (isinstance(read_back, int) and read_back >= 0):
        problems.append(f"days read back: {read_back!r}")
    for reason in attributes.get("reasons") or []:
        for key in ("mean_return_days", "triggers_days", "window_days", "season_days"):
            days = reason.get(key) if isinstance(reason, Mapping) else None
            if days is not None and not (_number(days) and days >= 0 and days == int(days)):
                problems.append(f"{reason.get('code')}'s {key}: {days!r}")
    return problems


def burns_problems(answer: Mapping[str, Any]) -> list[str]:
    """The monitor's burns: none before its first analysis, each with its times and kind."""
    burns = answer.get("burns")
    if not isinstance(burns, list):
        return [f"burns: {burns!r}"]
    at = answer.get("at")
    if at is None:
        return [f"{len(burns)} burns before any analysis"] if burns else []
    problems: list[str] = [] if _number(at) else [f"analysed at {at!r}"]
    for burn in burns:
        if not (_number(burn.get("start")) and _number(burn.get("end"))):
            problems.append(f"a burn's times: {burn}")
        elif burn["end"] < burn["start"]:
            problems.append(f"a burn ends before it starts: {burn}")
        if burn.get("kind") not in BURN_KINDS:
            problems.append(f"a burn's kind: {burn.get('kind')!r}")
        if not (
            isinstance(burn.get("start_seen"), bool) and isinstance(burn.get("end_seen"), bool)
        ):
            problems.append(f"a burn's edges: {burn}")
    return problems


# --- L46: the Burner tab's windows (I18) -------------------------------------------------------

HEATING_COUNTS = ("starts", "complete_burns", "short_burns", "very_short_burns")
# The windows P2 asks, in its order: the page's today, yesterday and 7 days, and the 7 days' part
# before yesterday, which makes the three add up to the 7 days whatever the history holds.
WINDOWS = ("today", "yesterday", "earlier", "days_7")


def burn_windows(now: float, zone: str) -> dict[str, tuple[float, float]]:
    """The Burner tab's windows at ``now`` as the page builds them (``frontend/src/range.ts``,
    ``windowOf``), by Home Assistant's local days in ``zone``: today and the 7 days — today and
    the six days before — up to now, yesterday the whole day before today (23 or 25 hours at a
    change of the clocks), and ``earlier``, the 7 days' part before yesterday. The last 24 h are
    the monitor's own analysis, asked with no window."""
    tz = ZoneInfo(zone)
    today = dt.datetime.fromtimestamp(now, tz).date()

    def midnight(days_back: int) -> float:
        day = today - dt.timedelta(days=days_back)
        return dt.datetime.combine(day, dt.time(), tzinfo=tz).timestamp()

    return {
        "today": (midnight(0), now),
        "yesterday": (midnight(1), midnight(0)),
        "earlier": (midnight(6), midnight(1)),
        "days_7": (midnight(6), now),
    }


def _heating(answer: Mapping[str, Any]) -> Mapping[str, Any] | None:
    heating = answer.get("heating")
    if not isinstance(heating, Mapping):
        return None
    if not all(isinstance(heating.get(key), int) for key in HEATING_COUNTS):
        return None
    return heating if _number(heating.get("burn_s")) else None


def window_problems(answer: Mapping[str, Any], asked: tuple[float, float]) -> list[str]:
    """A window's burns as the Burner tab reads them (I18.1): the burns, each with its times
    and kind; the window used within the one asked — cut to the history, never past now —, each
    burn reaching into it (one across an edge is listed whole); the heating counts and the
    tiles."""
    problems = burns_problems(answer)
    start, end = answer.get("start"), answer.get("end")
    if not (_number(start) and _number(end)):
        problems.append(f"the window used: {start!r}, {end!r}")
    elif not asked[0] <= start < end <= asked[1]:
        problems.append(f"the window used {start}–{end} outside the one asked {asked}")
    else:
        problems += [
            f"a burn outside the window: {burn}"
            for burn in answer.get("burns") or []
            if _number(burn.get("start"))
            and _number(burn.get("end"))
            and not (burn["end"] > start and burn["start"] < end)
        ]
    if _heating(answer) is None:
        problems.append(f"the heating counts: {answer.get('heating')!r}")
    if not isinstance(answer.get("metrics"), Mapping):
        problems.append(f"the tiles: {answer.get('metrics')!r}")
    return problems


def _started(answer: Mapping[str, Any]) -> int:
    """The burns that start in the window used: one across an edge counts where it starts."""
    start, end = answer["start"], answer["end"]
    return sum(1 for burn in answer["burns"] if start <= burn["start"] < end)


def sum_problems(
    parts: Sequence[Mapping[str, Any]], whole: Mapping[str, Any], slack_s: float
) -> list[str]:
    """Windows that cut ``whole`` into ``parts`` add up to it — as today's and yesterday's
    burns, starts and burning time made the 7 days' by hand on qas 69ece67 (L46): the heating
    starts and the burns counted where they start, exactly; the burning time within
    ``slack_s``, the seconds between the asks, as a burn running then grows."""
    answers = [*parts, whole]
    if any(_heating(a) is None or window_problems(a, (a["start"], a["end"])) for a in answers):
        return ["the windows cannot be added up: one of them is not as the page needs it"]
    heating = [_heating(a) or {} for a in answers]
    problems: list[str] = []
    starts = [h["starts"] for h in heating]
    if sum(starts[:-1]) != starts[-1]:
        problems.append(f"heating starts {starts[:-1]} against {starts[-1]}")
    burns = [_started(a) for a in answers]
    if sum(burns[:-1]) != burns[-1]:
        problems.append(f"burns {burns[:-1]} against {burns[-1]}")
    burn_s = [float(h["burn_s"]) for h in heating]
    if abs(sum(burn_s[:-1]) - burn_s[-1]) > slack_s:
        problems.append(f"burning time {burn_s[:-1]} s against {burn_s[-1]} s")
    return problems


def refusal_problems(refused: str | None, code: str) -> list[str]:
    """A window the history cannot hold, refused with its code (``history_window``):
    ``refused`` is the command's error as the runner raised it, ``None`` where it answered."""
    if refused is None:
        return [f"not refused (expected {code})"]
    if code not in refused:
        return [f"refused otherwise: {refused}"]
    return []


# W46 (J4's notes on qas 4d5c1657): "Boiler now"'s three states and the Overview's status beside
# it — VT calling, the hold of VT's "off" (the drawing's "burning · no room calls", the status the
# hold's own reason) and nothing calling — as V11 (``vt_boiler.py``) reads them. The drawing reads
# Calling for heat, its two lists, Control state's ``unknown_zones`` and VT's helper
# (``boiler-now.ts``); the status reads the reasons (``live.ts``).
NOW_PHASES = ("calls", "held", "none")
NOW_LISTS = ("calling_zones", "calling_circuits", "unknown_zones")


def _count(value: Any) -> float | None:
    """Calling for heat's state as a number — Home Assistant gives a string —, ``None`` where it
    is none (missing, ``unavailable``, ``unknown``, a truth value, not finite)."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except TypeError, ValueError:
        return None
    return number if math.isfinite(number) else None


def now_problems(phase: str, shown: Mapping[str, Any]) -> list[str]:
    """What is wrong with the readings ``shown`` for ``phase`` (``NOW_PHASES``): ``calls`` — VT's
    helper on, heating, the reason ``demand``; ``held`` — VT's helper off, heating for the hold
    of its "off" (the reason ``vt_off_held``, neither ``demand`` nor ``activation_delay_held``),
    Calling for heat 0 and the three lists empty, as the drawing's "burning · no room calls"
    reads them; ``none`` — VT's helper off, idle for ``no_demand``, the Heat call off. ``shown``'s
    keys: ``helper``, ``state``, ``reasons``, ``unknown_zones``, ``call_reason`` (Control
    state's), ``called`` (the Heat call), ``count``, ``calling_zones``, ``calling_circuits``
    (Calling for heat's). Another phase is the runner's fault, not a reading: ``ValueError``."""
    if phase not in NOW_PHASES:
        raise ValueError(f"no such phase: {phase!r}")
    problems: list[str] = []
    helper, state, called = shown.get("helper"), shown.get("state"), shown.get("called")
    want_helper = "on" if phase == "calls" else "off"
    if helper != want_helper:
        problems.append(f"VT's helper {helper!r}, not {want_helper}")
    want_state = "idle" if phase == "none" else "heating"
    if state != want_state:
        problems.append(f"Control state {state!r}, not {want_state}")
    want_called = "off" if phase == "none" else "on"
    if called != want_called:
        problems.append(f"the Heat call {called!r}, not {want_called}")
    reasons = shown.get("reasons")
    if not isinstance(reasons, list):
        problems.append(f"the reasons are {reasons!r}, not a list")
        reasons = []
    wanted, barred = {
        "calls": ("demand", ("vt_off_held",)),
        "held": ("vt_off_held", ("demand", "activation_delay_held")),
        "none": ("no_demand", ("vt_off_held", "demand")),
    }[phase]
    if isinstance(shown.get("reasons"), list) and wanted not in reasons:
        problems.append(f"the reasons {reasons} without {wanted}")
    problems += [f"the reasons {reasons} with {code}" for code in barred if code in reasons]
    if phase == "none" and shown.get("call_reason") != "no_demand":
        problems.append(f"the call's reason {shown.get('call_reason')!r}, not no_demand")
    count = _count(shown.get("count"))
    if count is None:
        problems.append(f"Calling for heat {shown.get('count')!r}, not a number")
    elif phase == "calls" and not count > 0:
        problems.append(f"Calling for heat {count:g} while VT calls")
    elif phase != "calls" and count != 0:
        problems.append(f"Calling for heat {count:g}, not 0")
    if phase != "calls":
        for name in NOW_LISTS:
            value = shown.get(name)
            if value != []:
                problems.append(f"{name} {value!r}, not an empty list")
    return problems
