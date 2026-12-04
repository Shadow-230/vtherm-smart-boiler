"""J4: the history's copy at a start (I14.23), checked by B1, B3, B5 and B6 — J4 on qas 478f7da
left it to a reader of ``docker logs``. What the start read comes from the plugin's diagnostics
(``history_start``, the same as its one log line "The history at the start"); the Boiler page's
days and burns are read before the stop and after the start, and must be the same where both
cover them — the bench found them identical by hand —, a burn's ends within a second: the copy
keeps whole seconds (F28).

The checks are pure, so the in-process test (``tests/integration/test_j4_history.py``) holds them
against the plugin's real diagnostics and commands across a real reload; the readers take the
runner's ``rest`` and ``ws_cmd``. Each check returns what is wrong, in words; nothing means all is
well."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

Rest = Callable[..., Awaitable[tuple[int, Any]]]
WsCmd = Callable[[dict[str, Any]], Awaitable[Any]]

COMMAND = "vtherm_smart_boiler"
DIAGNOSTICS = "/api/diagnostics/config_entry/{entry_id}"
# A start's read ends once Home Assistant has started and the copy and the gap are read: tried
# every READ_WAIT_S for READ_TRIES (5 min), as after a restart the entry starts late.
READ_TRIES = 60
READ_WAIT_S = 5.0
DAY_S = 86400.0
# The burns compared: those in the last day of both analyses (the page's burns are the monitor's
# last 24 h), less a quarter of an hour at the window's old end, and ended two minutes before the
# stop — the last ones may be cut off by it (a kill loses the recorder's last second).
WINDOW_SLACK_S = 15 * 60.0
STOP_SLACK_S = 120.0
# A burn's two ends compared within a second (F28, the owner's decision of 2026-11-30): the copy
# keeps each sample's time in whole seconds (``core/history_store.py``, ``math.floor``), the
# live analysis its fractions, so a burn read from the copy may start and end up to a second
# earlier than before the stop.
BURN_SLACK_S = 1.0
# The plugin's log line at each start (``coordinator._log_start_read``), and its words for a
# start that used the copy.
LOG_LINE = "The history at the start"
FROM_COPY = "from its copy"


async def history_start(rest: Rest, entry_id: str, *, tries: int = READ_TRIES) -> Any:
    """What the entry's last start read (the diagnostics' ``history_start``), once it is done —
    ``None`` until then; tried again while the entry is not running or the read not done."""
    found: Any = None
    for attempt in range(tries):
        status, answer = await rest("GET", DIAGNOSTICS.format(entry_id=entry_id))
        data = answer.get("data") if status == 200 and isinstance(answer, Mapping) else None
        found = data.get("history_start") if isinstance(data, Mapping) else None
        if found is not None or attempt == tries - 1:
            break
        await asyncio.sleep(READ_WAIT_S)
    return found


async def page_record(
    ws_cmd: WsCmd, *, after: float | None = None, tries: int = READ_TRIES
) -> dict[str, Any]:
    """The Boiler page's days and burns; with ``after``, once the monitor has analysed again
    since then (a start analyses once its history is read) — read as found after ``tries``."""
    burns: Any = {}
    for attempt in range(tries):
        try:
            burns = await ws_cmd({"type": f"{COMMAND}/burns"})
        except RuntimeError as err:  # the entry not running yet
            if "not_running" not in str(err) or attempt == tries - 1:
                raise
            await asyncio.sleep(READ_WAIT_S)
            continue
        at = burns.get("at") if isinstance(burns, Mapping) else None
        if after is None or (isinstance(at, int | float) and at >= after) or attempt == tries - 1:
            break
        await asyncio.sleep(READ_WAIT_S)
    days = await ws_cmd({"type": f"{COMMAND}/days"})
    return {"days": days.get("days"), "burns": burns}


def start_problems(start: Any) -> list[str]:
    """The start read the history's copy, then the recorder only since the copy's end — not the
    recorder in full (I14.23)."""
    if not isinstance(start, Mapping):
        return [f"no start read: {start!r}"]
    problems: list[str] = []
    if start.get("copy_used") is not True:
        problems.append(f"the copy not used: {start.get('copy_not_used_because')!r}")
    if not isinstance(start.get("recorder_read_from"), int | float):
        problems.append(f"the recorder read from {start.get('recorder_read_from')!r}")
    if not isinstance(start.get("samples_total"), int) or start["samples_total"] <= 0:
        problems.append(f"{start.get('samples_total')!r} samples kept")
    return problems


def _day_key(day: Any) -> Any:
    return day.get("start") if isinstance(day, Mapping) else None


def days_problems(before: Sequence[Any], after: Sequence[Any]) -> list[str]:
    """Every day kept before the stop is there after the start, unchanged; a day kept since is
    newer than all of them (midnight passed meanwhile)."""
    problems: list[str] = []
    after_by_start = {_day_key(day): day for day in after}
    for day in before:
        found = after_by_start.get(_day_key(day))
        if found is None:
            problems.append(f"the day of {_day_key(day)} is gone")
        elif found != day:
            problems.append(f"the day of {_day_key(day)} changed")
    newest = max((_day_key(day) for day in before), default=None)
    known = {_day_key(day) for day in before}
    problems += [
        f"a day of {_day_key(day)} appeared among the older ones"
        for day in after
        if _day_key(day) not in known and newest is not None and _day_key(day) < newest
    ]
    return problems


def _burns(burns: Any) -> list[Mapping[str, Any]]:
    """The burns with both times, in order."""
    return sorted(
        (
            b
            for b in burns or []
            if isinstance(b, Mapping)
            and isinstance(b.get("start"), int | float)
            and isinstance(b.get("end"), int | float)
        ),
        key=lambda b: (b["start"], b["end"]),
    )


def same_burn(one: Mapping[str, Any], other: Mapping[str, Any]) -> bool:
    """The same burn: its kind and whether its edges were seen alike, both its ends within
    ``BURN_SLACK_S`` (F28)."""
    return (
        all(one.get(key) == other.get(key) for key in ("kind", "start_seen", "end_seen"))
        and abs(one["start"] - other["start"]) <= BURN_SLACK_S
        and abs(one["end"] - other["end"]) <= BURN_SLACK_S
    )


def _unmatched(
    these: Sequence[Mapping[str, Any]], others: Sequence[Mapping[str, Any]]
) -> list[Mapping[str, Any]]:
    """Those of ``these`` with no burn of their own among ``others``, each of ``others`` matched
    once: a burn kept twice is one too many."""
    left = list(others)
    missing: list[Mapping[str, Any]] = []
    for burn in these:
        found = next((i for i, other in enumerate(left) if same_burn(burn, other)), None)
        if found is None:
            missing.append(burn)
        else:
            del left[found]
    return missing


def _shown(burns: Sequence[Mapping[str, Any]]) -> list[tuple[Any, ...]]:
    """Burns as a problem names them: their times to a tenth of a second, kind and edges."""
    return [
        (
            round(b["start"], 1),
            round(b["end"], 1),
            b.get("kind"),
            b.get("start_seen"),
            b.get("end_seen"),
        )
        for b in burns
    ]


def burns_problems(
    before: Mapping[str, Any], after: Mapping[str, Any], stopped: float
) -> list[str]:
    """The burns both analyses cover are the same, burn for burn, each end within
    ``BURN_SLACK_S`` (F28): from the later one's day back, less ``WINDOW_SLACK_S``, to
    ``STOP_SLACK_S`` before the earlier of the first analysis and the stop at ``stopped`` — a
    burn running at either is cut there, and not compared. A burn in the window on one side is
    looked for among all the other side's, so one the second's shift moves across the window's
    edge is still found."""
    at_before, at_after = before.get("at"), after.get("at")
    if not isinstance(at_before, int | float) or not isinstance(at_after, int | float):
        return [f"not analysed: before {at_before!r}, after {at_after!r}"]
    since = max(at_before, at_after) - DAY_S + WINDOW_SLACK_S
    until = min(at_before, stopped) - STOP_SLACK_S
    old, new = _burns(before.get("burns")), _burns(after.get("burns"))

    def covered(burns: list[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
        return [b for b in burns if b["start"] >= since and b["end"] <= until]

    gone, extra = _unmatched(covered(old), new), _unmatched(covered(new), old)
    if not gone and not extra:
        return []
    return [f"burns before {_shown(gone)}, after {_shown(extra)}"]


def kept_problems(before: Mapping[str, Any], after: Mapping[str, Any], stopped: float) -> list[str]:
    """The page's days and burns across a stop at ``stopped`` and the start after it."""
    return days_problems(before.get("days") or [], after.get("days") or []) + burns_problems(
        before.get("burns") or {}, after.get("burns") or {}, stopped
    )


async def check_kept(
    r: Any,
    entry_id: str,
    before: Mapping[str, Any],
    stopped: float,
    *,
    starts: int = 1,
    log: Callable[[], Awaitable[str]] | None = None,
) -> None:
    """A scenario's checks after a stop at ``stopped`` and ``starts`` starts (``r`` the
    runner's ``Run``): the last start read the copy, the page's days and burns are those
    ``before`` held, and — where ``log`` reads the instance's log — one start line per start,
    each from the copy. A log that cannot be read is noted, not failed: the diagnostics say the
    same."""
    start = await history_start(r.ha.rest, entry_id)
    found = start_problems(start)
    shown = start if found else {k: start.get(k) for k in ("recorder_read_from", "rows_total")}
    r.check(not found, f"the history at the start from its copy (I14.23): {found or shown}")
    after = await page_record(r.ha.ws_cmd, after=stopped)
    found = kept_problems(before, after, stopped)
    counts = (len(after.get("days") or []), len((after.get("burns") or {}).get("burns") or []))
    r.check(not found, f"the page's days and burns kept across it: {found or 'the same'} {counts}")
    if log is None:
        return
    try:
        text = await log()
    except Exception as err:
        r.note(f"the start's log line not read: {err}")
        return
    found = log_problems(text, starts)
    lines = [line[-200:] for line in text.splitlines() if LOG_LINE in line]
    r.check(not found, f"the start's log line: {found or lines[-1:]}")


def log_command(since: str, container: str) -> str:
    """The plugin's start lines in the instance's log since ``since`` (ISO, UTC)."""
    return (
        f"docker logs --since {since} {container} 2>&1 | grep -a vtherm_smart_boiler "
        f"| grep -a '{LOG_LINE}' | cut -c1-400"
    )


def log_problems(text: str, starts: int) -> list[str]:
    """One start line per start, each saying the copy was used."""
    lines = [line for line in text.splitlines() if LOG_LINE in line]
    problems = [] if len(lines) == starts else [f"{len(lines)} start lines, {starts} starts"]
    problems += [f"not from the copy: {line[-160:]}" for line in lines if FROM_COPY not in line]
    return problems
