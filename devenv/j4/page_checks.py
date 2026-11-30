"""J4: what the Boiler page reads from the plugin, checked as the page depends on it — the
installation, the curve with a draft, the days, the burns and the hot-water charges (scenario P2 in
``run.py``). Pure, so
that the in-process test (``tests/integration/test_j4_page.py``) holds these checks against the
plugin's real commands. Each function returns what is wrong, in words; nothing means all is well.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from itertools import pairwise
from typing import Any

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


HEAT_NOW_PHASES = frozenset(
    {"idle", "raising", "waiting", "started", "returning", "retrying", "not_returned", "done"}
)
HEAT_NOW_SOURCES = frozenset({"entity", "observed", "default"})


def heat_now_problems(answer: Mapping[str, Any]) -> list[str]:
    """I14.21: the built-in "heat now" as the tile reads it — whether it applies, why a run
    cannot start (a reason wherever it does not apply), where a run stands, the runs left within
    the day's limit, the switch-on difference with its source, and the raise or the run, each
    with its two values. Read only: a run is never started here."""
    problems: list[str] = []
    available, refusal = answer.get("available"), answer.get("refusal")
    if not isinstance(available, bool):
        problems.append(f"available: {available!r}")
    if refusal is not None and not isinstance(refusal, str):
        problems.append(f"refusal: {refusal!r}")
    if available is False and not refusal:
        problems.append("not available, and no reason given")
    if answer.get("phase") not in HEAT_NOW_PHASES:
        problems.append(f"phase: {answer.get('phase')!r}")
    left, limit = answer.get("runs_left"), answer.get("runs_max")
    if not (isinstance(left, int) and isinstance(limit, int) and 0 <= left <= limit):
        problems.append(f"runs left: {left!r} of {limit!r}")
    difference = answer.get("difference")
    if not (
        isinstance(difference, Mapping)
        and _number(difference.get("kelvin"))
        and difference.get("source") in HEAT_NOW_SOURCES
    ):
        problems.append(f"difference: {difference!r}")
    for key in ("plan", "run"):
        part = answer.get(key)
        if part is not None and not (
            isinstance(part, Mapping)
            and _number(part.get("original"))
            and _number(part.get("raised"))
        ):
            problems.append(f"{key}: {part!r}")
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
