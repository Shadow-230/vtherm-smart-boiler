"""The plugin's own copy of the history's recorded series: a pure cache — whatever is in doubt is
not used, and the recorder is read as before."""

from __future__ import annotations

import copy
import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.history import History
from custom_components.vtherm_smart_boiler.core.history_store import (
    FORMAT,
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
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.signals import Signal

HOUR = 3600.0
DAY = 86400.0
NOW = 1_800_000_000.0
CUT = int(NOW) - 600  # saved ten minutes ago


def _source(kind: Kind, **extra: Any) -> dict[str, Any]:
    source = {"source": "registry-id", "unit": None, "kind": kind.value, "band": 0.0}
    return source | {"read": "entity"} | extra


FINGERPRINT: dict[str, Any] = {
    "format": FORMAT,
    "plugin": "0.2.3",
    "unitless": "°C",
    "series": {
        "signal.flame": _source(Kind.FLAG),
        "signal.flow": _source(Kind.NUMBER, unit="°C", band=0.1),
        "weather": _source(Kind.NUMBER, unit="°C"),
        "vt_called": _source(Kind.FLAG),
        "outdoor_cutoff": _source(Kind.FLAG),  # W33: the cut-off's spans, beside VT's call
        "circuit.binary_sensor.floor_asks": _source(Kind.FLAG),
        "setpoint_read_back": _source(Kind.NUMBER),
        "control_state": _source(Kind.TEXT),
    },
}


def _history() -> History:
    start = NOW - 3 * DAY
    history = History(
        signals={
            Signal.FLAME: Series([(start, False), (start + 600, True), (start + 1200.0, None)]),
            Signal.FLOW: Series([(start, 35.25), (start + 600, 45.125), (start + 7200, 0.1)]),
        },
        weather=Series([(start, -3.5), (start + HOUR, -4.0)]),
        vt_called=Series([(start, True), (start + 900, False)]),
        outdoor_cutoff=Series([(start, False), (start + 300, True), (start + 800, False)]),
        circuits_asking={"binary_sensor.floor_asks": Series([(start + 60, False)])},
        setpoint_read_back=Series([(start, 50.0)]),
        control_state=Series(
            [(start, "heating"), (start + 1800, "off"), (start + 3600, "heating")]
        ),
    )
    return history


def _samples(series: Series[Any]) -> list[tuple[float, Any]]:
    return [(s.t, s.value) for s in series]


def _stored(history: History | None = None) -> dict[str, Any]:
    named = named_series(_history() if history is None else history)
    stored = history_to_stored(named, FINGERPRINT, CUT, 1_000)
    assert stored is not None
    return stored


def test_named_series_round_trip_every_recorded_series() -> None:
    history = _history()
    named = named_series(history)
    assert set(named) == set(FINGERPRINT["series"])
    back = history_from_named(named, [Signal.FLAME, Signal.FLOW, Signal.PRESSURE])
    assert set(back.signals) == {Signal.FLAME, Signal.FLOW, Signal.PRESSURE}
    assert len(back.signals[Signal.PRESSURE]) == 0  # mapped, nothing stored: empty
    assert _samples(back.control_state) == _samples(history.control_state)
    assert _samples(back.outdoor_cutoff) == _samples(history.outdoor_cutoff)
    assert _samples(back.outdoor_cutoff) == [
        (NOW - 3 * DAY, False),
        (NOW - 3 * DAY + 300, True),
        (NOW - 3 * DAY + 800, False),
    ]
    assert _samples(back.circuits_asking["binary_sensor.floor_asks"]) == [
        (NOW - 3 * DAY + 60, False)
    ]
    assert back.zones == {}  # the rooms are in a store of their own


def test_names_that_are_not_the_historys_are_left_out() -> None:
    """A name of no signal, of a signal not mapped now, or of nothing the history holds."""
    named = {"signal.steam": Series([(1.0, 2.0)]), "signal.pressure": Series([(1.0, 1.5)])}
    named["something"] = Series([(1.0, True)])
    history = history_from_named(named, [Signal.FLAME])
    assert set(history.signals) == {Signal.FLAME}
    assert len(history.signals[Signal.FLAME]) == 0


def test_a_fingerprint_without_its_series_writes_nothing() -> None:
    assert history_to_stored(named_series(_history()), {"format": FORMAT}, CUT, 1_000) is None


def test_what_is_written_reads_back_the_same() -> None:
    """Whole seconds and numbers exactly as kept: what is read back equals what was written."""
    stored = _stored()
    assert stored["format"] == FORMAT
    assert stored["cut"] == CUT
    assert stored["codes"] == {"control_state": ["heating", "off"]}
    read = history_from_stored(stored, FINGERPRINT, NOW, NOW - 8 * DAY)
    assert read.reason is None
    assert read.cut == CUT
    history = _history()
    for name, series in named_series(history).items():
        assert _samples(read.series[name]) == _samples(series), name
    # As text the store would hold it: a JSON round trip changes nothing.
    import json

    again = history_from_stored(json.loads(json.dumps(stored)), FINGERPRINT, NOW, NOW - 8 * DAY)
    assert again.reason is None
    assert _samples(again.series["signal.flow"]) == _samples(history.signals[Signal.FLOW])


def test_fractions_of_a_second_are_dropped_and_two_samples_in_one_second_merge() -> None:
    history = History(
        signals={Signal.FLOW: Series([(1000.2, 30.0), (1000.7, 31.0), (1002.9, 32.0)])}
    )
    fingerprint = {**FINGERPRINT, "series": {"signal.flow": FINGERPRINT["series"]["signal.flow"]}}
    stored = history_to_stored(named_series(history), fingerprint, 2000, 100)
    assert stored is not None
    read = history_from_stored(stored, fingerprint, 2500.0, 0.0)
    assert _samples(read.series["signal.flow"]) == [(1000.0, 31.0), (1002.0, 32.0)]


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("signal.flame", 1.0),  # a number in a flag series
        ("signal.flow", True),  # a flag in a number series
        ("signal.flow", math.inf),
        ("signal.flow", "45"),
        ("control_state", 3.0),
        ("outdoor_cutoff", 1.0),  # a number in the cut-off's flag series
        ("outdoor_cutoff", "yes"),
        ("outdoor_cutoff", math.nan),
    ],
)
def test_a_value_that_does_not_fit_its_series_writes_nothing(name: str, value: object) -> None:
    history = _history()
    named = named_series(history)
    named[name].append(NOW - HOUR, value)  # type: ignore[arg-type]
    assert history_to_stored(named, FINGERPRINT, CUT, 1_000) is None


def test_too_many_samples_or_one_after_the_cut_write_nothing() -> None:
    named = named_series(_history())
    total = sum(len(series) for series in named.values())
    assert history_to_stored(named, FINGERPRINT, CUT, total) is not None
    assert history_to_stored(named, FINGERPRINT, CUT, total - 1) is None
    named["weather"].append(CUT + 1, 2.0)
    assert history_to_stored(named, FINGERPRINT, CUT, 1_000) is None


def test_a_series_without_samples_is_written_empty() -> None:
    history = _history()
    history.setpoint_read_back = Series()
    read = history_from_stored(_stored(history), FINGERPRINT, NOW, NOW - 8 * DAY)
    assert read.reason is None
    assert len(read.series["setpoint_read_back"]) == 0


def _mutated(path: tuple[Any, ...], value: object) -> dict[str, Any]:
    stored = copy.deepcopy(_stored())
    target: Any = stored
    for key in path[:-1]:
        target = target[key]
    if value is _DELETE:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return stored


_DELETE = object()


@pytest.mark.parametrize(
    ("path", "value", "reason"),
    [
        (("format",), 0, "format"),
        (("format",), _DELETE, "format"),
        (("fingerprint", "plugin"), "0.2.2", "plugin"),
        (("fingerprint", "unitless"), "°F", "unitless"),
        (("fingerprint", "series", "signal.flow", "unit"), "°F", "unit of signal.flow"),
        (("fingerprint", "series", "signal.flow", "source"), "other", "source of signal.flow"),
        (("fingerprint", "series", "signal.flow", "read"), "gateway", "read of signal.flow"),
        (("fingerprint", "series", "signal.flow", "band"), _DELETE, "band of signal.flow"),
        (("fingerprint", "series", "signal.flow"), "flow", "source of signal.flow"),
        (("fingerprint", "series", "signal.pressure"), _source(Kind.NUMBER), "series"),
        (("fingerprint", "series", "weather"), _DELETE, "series"),
        (("fingerprint",), "nothing", "fingerprint"),
        (("cut",), "soon", "cut"),
        (("cut",), math.nan, "cut"),
        (("cut",), True, "cut"),
        (("cut",), NOW + 60, "after now"),
        (("cut",), NOW - 8 * DAY - 1, "before the window"),
        (("series", "signal.flow"), "1:2,x:3", "signal.flow"),
        (("series", "signal.flow"), "100:2,-5:3", "signal.flow"),
        (("series", "signal.flow"), "100:2,5", "signal.flow"),
        (("series", "signal.flow"), f"{CUT}:2.0", "signal.flow"),  # at the cut: not before it
        (("series", "signal.flame"), "100:2", "signal.flame"),
        (("series", "signal.flow"), "100:nan", "signal.flow"),
        (("series", "signal.flow"), "100:warm", "signal.flow"),
        (("fingerprint", "extra"), 1, "fingerprint"),
        (("series", "signal.flow"), 17, "signal.flow"),
        (("series", "control_state"), "100:7", "control_state"),  # no such code
        (("series", "control_state"), "100:x", "control_state"),
        (("codes", "control_state"), "heating", "control_state"),
        (("codes", "control_state"), [1, 2], "control_state"),
        (("codes",), _DELETE, "control_state"),
        (("series", "vt_called"), _DELETE, "vt_called"),
        # W33: the cut-off's series, read as defensively as the others.
        (("series", "outdoor_cutoff"), _DELETE, "outdoor_cutoff"),
        (("series", "outdoor_cutoff"), "100:2", "outdoor_cutoff"),
        (("series", "outdoor_cutoff"), "100:1,-5:0", "outdoor_cutoff"),
        (("series", "outdoor_cutoff"), "100:nan", "outdoor_cutoff"),
        (("series", "outdoor_cutoff"), "x:1", "outdoor_cutoff"),
        (("series", "outdoor_cutoff"), 17, "outdoor_cutoff"),
        (("series", "outdoor_cutoff"), f"{CUT}:1", "outdoor_cutoff"),  # at the cut
        (("fingerprint", "series", "outdoor_cutoff"), _DELETE, "series"),  # a store from before
        (("series",), [], "series"),
    ],
)
def test_anything_in_doubt_is_not_used(path: tuple[Any, ...], value: object, reason: str) -> None:
    """A store of another format or plugin version, other entities, units or reading rules,
    saved before the window or after now, or a series that does not parse — not used, and why
    is said."""
    read = history_from_stored(_mutated(path, value), FINGERPRINT, NOW, NOW - 8 * DAY)
    assert read.series is None
    assert read.cut is None
    assert read.reason is not None
    assert reason in read.reason


@pytest.mark.parametrize("raw", [None, [], "text", {"format": FORMAT}])
def test_a_store_that_is_not_one_is_not_used(raw: object) -> None:
    read = history_from_stored(raw, FINGERPRINT, NOW, NOW - 8 * DAY)
    assert read.series is None
    assert read.reason


def test_the_gap_is_read_from_the_cut_or_the_start_of_a_downtime_across_it() -> None:
    """P-95: what the store kept within a downtime that holds its cut — a crash after the last
    sign of life, the store written meanwhile — is not known to hold: the recorder is read from
    where the downtime began, as a full read marks it."""
    assert gap_start(1000.0, []) == 1000.0
    assert gap_start(1000.0, [(100.0, 200.0), (1000.0, 1500.0)]) == 1000.0  # begins at the cut
    assert gap_start(1000.0, [(400.0, 1000.0)]) == 1000.0  # ended at the cut
    assert gap_start(1000.0, [(900.0, 1100.0)]) == 900.0
    assert gap_start(1000.0, [(800.0, 950.0), (900.0, 1100.0)]) == 800.0  # one downtime


def test_the_recorder_must_reach_back_to_the_gap() -> None:
    """Its purge passed the gap's start: the store would carry a value over time the recorder no
    longer knows. Without an oldest state known, it is not known to reach."""
    assert recorder_covers(900.0, 1000.0)
    assert not recorder_covers(1000.0, 1000.0)
    assert not recorder_covers(1100.0, 1000.0)
    assert not recorder_covers(None, 1000.0)


def test_the_seeded_history_ends_before_the_gap_and_starts_with_the_window() -> None:
    stored = _stored()
    read = history_from_stored(stored, FINGERPRINT, NOW, NOW - 8 * DAY)
    start = NOW - 3 * DAY + 1000
    window = NOW - 3 * DAY + 300
    seeded = seeded_history(read, [Signal.FLAME, Signal.FLOW, Signal.PRESSURE], start, window)
    flame = seeded.signals[Signal.FLAME]
    assert _samples(flame) == [(NOW - 3 * DAY, False), (NOW - 3 * DAY + 600, True)]
    assert seeded.signals[Signal.FLOW].last.t < start
    assert len(seeded.signals[Signal.PRESSURE]) == 0
    assert _samples(seeded.weather) == [(NOW - 3 * DAY, -3.5)]  # the value at the window's start
    assert _samples(seeded.control_state) == [(NOW - 3 * DAY, "heating")]
    # The cut-off held at the window's start: its value there stays, until it ended.
    assert _samples(seeded.outdoor_cutoff) == [
        (NOW - 3 * DAY + 300, True),
        (NOW - 3 * DAY + 800, False),
    ]
    assert seeded.outdoor_cutoff.last.t < start


def test_a_state_written_within_the_downtime_counts_from_the_setup() -> None:
    """PB-65: Home Assistant writes every state at its start, before the plugin's setup; the
    recorder's read-back has it known again from the setup, and so does the live history now —
    so what the store keeps of it is what a full read gives."""
    down = [(100.0, 200.0), (500.0, 900.0)]
    assert known_again_from(50.0, down) == 50.0
    assert known_again_from(100.0, down) == 200.0
    assert known_again_from(650.0, down) == 900.0
    assert known_again_from(900.0, down) == 900.0
    assert known_again_from(950.0, down) == 950.0
