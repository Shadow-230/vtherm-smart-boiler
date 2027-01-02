"""W68 (``docs/en/development/plans/plan-w68-failed-reads.md``, W68.1, W68.2): the plugin keeps a
list of the reads that failed in this Home Assistant run, and logs an error with its trace once.

Written from the plan, not from the code. What is tested: the log has one error with its trace,
then the debug log, then an error again after the read has worked; the list survives the plugin's
reload in the same run; a row holds no name, no entity ID and no text of the error, whatever the
text of the error holds; ``where`` is the plugin's own file, also where the error came from deeper
inside Home Assistant, and null where no file of the plugin is in the trace; a count made outside
an ``except`` or one that itself fails raises nothing.

The rule's guard reads the plugin's code: every handler of ``Exception`` (or a bare ``except``)
that logs with a trace also counts the failed read, but for a short list with its reasons.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import ast
import json
import logging
from collections.abc import Callable, Iterator, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar

import pytest
from homeassistant.core import HomeAssistant

from custom_components.vtherm_smart_boiler import failed_reads as plugin_failed_reads
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics
from custom_components.vtherm_smart_boiler.failed_reads import (
    count_failed,
    failed_reads,
    failures_told,
    read_failed,
    read_worked,
)

from .test_control import Rig, rig, start  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

PACKAGE = Path(plugin_failed_reads.__file__).parent
LOG = logging.getLogger("custom_components.vtherm_smart_boiler.test_failed_reads")
ROW_KEYS = {"place", "error", "where", "count", "first", "last"}
# What only the entity's or the house's own text could hold, put into the errors below.
SECRETS = ("sensor.fake_secret_boiler", "Fake Secret Living", "climate.fake_secret_room", "hunter2")
HOME_ASSISTANT_FILE = "/usr/lib/python3/site-packages/homeassistant/helpers/entity.py"


# --- frames made to order ----------------------------------------------------------------------


def chain(files: list[str], error: BaseException) -> Callable[[], None]:
    """A call through one frame for each file named, in order, the last raising ``error``. Each
    frame's code belongs to its file as far as a traceback tells; its ``call`` is on line 3, its
    ``raise`` on line 4."""
    source = (
        "def run(inner, error):\n    if inner is not None:\n        return inner()\n"
        "    raise error\n"
    )

    def build(index: int) -> Callable[[], None]:
        names: dict[str, Any] = {}
        exec(compile(source, files[index], "exec"), names)
        inner = build(index + 1) if index + 1 < len(files) else None
        return lambda: names["run"](inner, error)  # type: ignore[no-any-return]

    return build(0)


def caught(hass: HomeAssistant, place: str, run: Callable[[], None]) -> bool:
    """``run`` fails and its error is counted where it is caught, for the log as ``read_failed``
    does; whether it was the first the log is to tell."""
    try:
        run()
    except Exception:
        return count_failed(hass, place, to_log=True)
    raise AssertionError("it did not fail")


def plugin_file(*parts: str) -> str:
    return str(PACKAGE.joinpath(*parts))


def rows(hass: HomeAssistant, place: str | None = None) -> list[dict[str, Any]]:
    told = failures_told(hass)
    return [row for row in told if place in (None, row["place"])]


# --- W68.1: what a row holds -------------------------------------------------------------------


def test_nothing_failed_the_list_is_empty(hass: HomeAssistant) -> None:
    assert failures_told(hass) == []


def test_a_row_holds_the_place_the_class_the_plugins_line_the_count_and_the_times(
    hass: HomeAssistant, freezer: Any
) -> None:
    freezer.move_to("2027-01-02 10:00:00+00:00")
    run = chain([plugin_file("journal.py")], KeyError("a key"))
    assert caught(hass, "journal", run) is True
    freezer.move_to("2027-01-02 10:05:00+00:00")
    assert caught(hass, "journal", run) is False
    [row] = rows(hass)
    assert set(row) == ROW_KEYS
    assert (row["place"], row["error"], row["where"], row["count"]) == (
        "journal",
        "KeyError",
        "journal.py:4",  # the frame that raises itself: its ``raise``
        2,
    )
    assert datetime.fromisoformat(row["first"]) == datetime.fromisoformat(
        "2027-01-02T10:00:00+00:00"
    )
    assert datetime.fromisoformat(row["last"]) == datetime.fromisoformat(
        "2027-01-02T10:05:00+00:00"
    )
    json.dumps(failures_told(hass), allow_nan=False)  # the file's own encoder takes it


@pytest.mark.parametrize("secret", SECRETS)
def test_no_row_holds_the_text_of_an_error_a_name_or_an_entity_id(
    hass: HomeAssistant, secret: str
) -> None:
    """The error's text may hold the entity, the room's name or a password: none of it is kept."""
    files = [plugin_file("control.py"), HOME_ASSISTANT_FILE]
    caught(hass, "journal", chain(files, ValueError(f"cannot read {secret}: {secret!r}")))
    caught(hass, "history", chain(files, OSError(secret, secret)))

    class Named(Exception):  # an error whose class says nothing of the house
        def __str__(self) -> str:
            return secret

    caught(hass, "advice", chain(files, Named(secret)))
    told = failures_told(hass)
    assert {row["place"] for row in told} == {"journal", "history", "advice"}
    for row in told:
        assert set(row) == ROW_KEYS
        assert secret not in json.dumps(row)
    assert secret not in json.dumps(told)
    assert {row["error"] for row in told} == {"ValueError", "OSError", "Named"}


def test_a_chain_of_errors_tells_only_the_last_errors_class(hass: HomeAssistant) -> None:
    def fails() -> None:
        try:
            raise KeyError("sensor.fake_secret_boiler")
        except KeyError as err:
            raise RuntimeError("Fake Secret Living") from err

    caught(hass, "journal", fails)
    [row] = rows(hass)
    assert row["error"] == "RuntimeError"
    assert "Fake Secret" not in json.dumps(row)
    assert "sensor." not in json.dumps(row)


# --- where ------------------------------------------------------------------------------------


def test_where_names_the_plugins_file_also_where_the_error_came_from_inside_home_assistant(
    hass: HomeAssistant,
) -> None:
    files = [plugin_file("journal.py"), HOME_ASSISTANT_FILE, "/usr/lib/python3/json/decoder.py"]
    caught(hass, "journal", chain(files, ValueError("deep down")))
    [row] = rows(hass)
    assert row["where"] == "journal.py:3"


def test_where_is_the_plugin_frame_nearest_to_the_error(hass: HomeAssistant) -> None:
    files = [
        plugin_file("control.py"),
        HOME_ASSISTANT_FILE,
        plugin_file("core", "journal.py"),
        HOME_ASSISTANT_FILE,
    ]
    caught(hass, "journal", chain(files, ValueError("x")))
    [row] = rows(hass)
    assert row["where"] == "core/journal.py:3"


def test_where_is_null_where_no_file_of_the_plugin_is_in_the_trace(hass: HomeAssistant) -> None:
    caught(hass, "journal", chain([HOME_ASSISTANT_FILE], ValueError("x")))
    [row] = rows(hass)
    assert row["where"] is None
    assert row["error"] == "ValueError"


def test_a_file_that_only_looks_like_the_plugins_is_not_its_own(hass: HomeAssistant) -> None:
    """``vtherm_smart_boiler_other`` or a copy elsewhere is no file of the plugin."""
    elsewhere = str(PACKAGE.parent / "vtherm_smart_boiler_other" / "journal.py")
    caught(hass, "journal", chain([elsewhere, "/tmp/vtherm_smart_boiler/journal.py"], OSError()))
    [row] = rows(hass)
    assert row["where"] is None


def test_the_same_error_from_two_lines_of_the_plugin_is_two_rows(hass: HomeAssistant) -> None:
    caught(hass, "journal", chain([plugin_file("journal.py")], OSError("a")))
    caught(
        hass, "journal", chain([plugin_file("journal.py"), plugin_file("store.py")], OSError("b"))
    )
    # The second's nearest frame of the plugin is the inner one, ``store.py``, where it raised.
    assert sorted(row["where"] for row in rows(hass, "journal")) == ["journal.py:4", "store.py:4"]


# --- what is never a crash --------------------------------------------------------------------


def test_a_count_outside_an_except_does_not_crash_and_is_told_as_an_unknown_error(
    hass: HomeAssistant,
) -> None:
    assert count_failed(hass, "journal") is True
    [row] = rows(hass)
    assert row["error"] == "unknown"
    assert row["where"] is None
    assert row["count"] == 1


def test_a_read_failed_outside_an_except_logs_and_does_not_crash(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    read_failed(hass, "journal", LOG, "Nothing is being handled here")
    assert [r.levelno for r in caplog.records if r.name == LOG.name] == [logging.ERROR]
    assert rows(hass, "journal")[0]["count"] == 1


@pytest.mark.parametrize("what", ["the list", "the clock", "the row", "the wrong object"])
def test_a_count_that_itself_fails_raises_nothing(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, what: str
) -> None:
    def broken(*_args: object, **_kwargs: object) -> Any:
        raise RuntimeError("the count broke")

    if what == "the list":
        monkeypatch.setattr(plugin_failed_reads, "failed_reads", broken)
    elif what == "the clock":
        monkeypatch.setattr(plugin_failed_reads.dt_util, "utcnow", broken)
    elif what == "the row":
        monkeypatch.setattr(type(failed_reads(hass)), "failed", broken)
    else:  # something else stored under the list's key
        hass.data[plugin_failed_reads._KEY] = "not a list of failed reads"
    try:
        raise OSError("the original error")
    except OSError:
        assert count_failed(hass, "journal") is True  # told as an error: better loud than lost
        read_failed(hass, "journal", LOG, "The journal failed")  # nor does the log's one


def test_a_count_that_fails_does_not_hide_the_error_being_caught(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken(*_args: object, **_kwargs: object) -> Any:
        raise RuntimeError("the count broke")

    monkeypatch.setattr(plugin_failed_reads, "failed_reads", broken)
    caplog.set_level(logging.DEBUG)
    try:
        raise OSError("the original error")
    except OSError:
        read_failed(hass, "journal", LOG, "The journal failed")
    ours = [record for record in caplog.records if record.name == LOG.name]
    assert len(ours) == 1
    assert ours[0].exc_info is not None
    assert ours[0].exc_info[0] is OSError  # the error of the read, not the count's


# --- W68.2: the log ---------------------------------------------------------------------------


def fails_and_logs(hass: HomeAssistant, place: str = "journal") -> None:
    try:
        raise ValueError("it failed")
    except ValueError:
        read_failed(hass, place, LOG, "The read at %s failed", place)


def test_an_error_is_logged_with_its_trace_once_then_only_for_debugging(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    for _ in range(4):
        fails_and_logs(hass)
    ours = [record for record in caplog.records if record.name == LOG.name]
    assert [record.levelno for record in ours] == [
        logging.ERROR,
        logging.DEBUG,
        logging.DEBUG,
        logging.DEBUG,
    ]
    assert all(record.exc_info is not None for record in ours)  # each with its trace
    assert ours[0].exc_info is not None
    assert ours[0].exc_info[0] is ValueError
    assert "The read at journal failed" in ours[0].getMessage()
    assert "Traceback" in caplog.text
    assert rows(hass, "journal")[0]["count"] == 4  # every one counts, the log is told once


def test_an_error_is_logged_again_once_the_read_has_worked(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    fails_and_logs(hass)
    fails_and_logs(hass)
    read_worked(hass, "journal")
    fails_and_logs(hass)
    fails_and_logs(hass)
    read_worked(hass, "journal")
    read_worked(hass, "journal")  # twice changes nothing
    fails_and_logs(hass)
    ours = [record for record in caplog.records if record.name == LOG.name]
    assert [record.levelno for record in ours] == [
        logging.ERROR,
        logging.DEBUG,
        logging.ERROR,
        logging.DEBUG,
        logging.ERROR,
    ]
    assert rows(hass, "journal")[0]["count"] == 5


def test_a_place_that_failed_does_not_keep_another_from_its_error(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    fails_and_logs(hass, "journal")
    fails_and_logs(hass, "advice")
    fails_and_logs(hass, "journal")
    ours = [
        (record.levelno, record.getMessage())
        for record in caplog.records
        if record.name == LOG.name
    ]
    assert ours == [
        (logging.ERROR, "The read at journal failed"),
        (logging.ERROR, "The read at advice failed"),
        (logging.DEBUG, "The read at journal failed"),
    ]


def test_a_place_with_a_rule_of_its_own_for_the_log_counts_and_logs_nothing(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """``count_failed`` only counts: the place's own code says what goes to the log."""
    caplog.set_level(logging.DEBUG)
    caught(hass, "journal", chain([plugin_file("journal.py")], OSError("x")))
    assert [r for r in caplog.records if "failed_reads" in r.name] == []
    assert rows(hass, "journal")[0]["count"] == 1


def counts_only(hass: HomeAssistant, place: str) -> None:
    """A caller with its own rule for the log: it counts the error and logs nothing."""
    try:
        raise OSError("a count, not a line of the log")
    except OSError:
        count_failed(hass, place)


def test_a_count_by_a_caller_with_its_own_rule_keeps_no_other_error_out_of_the_log(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    counts_only(hass, "journal")
    assert reads_failing(hass, "journal") is True
    fails_and_logs(hass, "journal")  # the first the log is to tell
    fails_and_logs(hass, "journal")
    ours = [record for record in caplog.records if record.name == LOG.name]
    assert [record.levelno for record in ours] == [logging.ERROR, logging.DEBUG]
    assert ours[0].exc_info is not None
    assert ours[0].exc_info[0] is ValueError  # with its own trace, not the counted one
    assert sum(row["count"] for row in rows(hass, "journal")) == 3  # every one counted


def test_several_counts_before_a_logged_error_still_leave_it_an_error(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    for _ in range(3):
        counts_only(hass, "journal")
    fails_and_logs(hass, "journal")
    ours = [record for record in caplog.records if record.name == LOG.name]
    assert [record.levelno for record in ours] == [logging.ERROR]


def test_a_read_that_worked_after_a_count_resets_the_log_too(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    counts_only(hass, "journal")
    fails_and_logs(hass, "journal")  # ERROR
    read_worked(hass, "journal")
    assert reads_failing(hass, "journal") is False
    fails_and_logs(hass, "journal")  # ERROR again
    fails_and_logs(hass, "journal")  # DEBUG
    read_worked(hass, "journal")
    counts_only(hass, "journal")
    fails_and_logs(hass, "journal")  # ERROR: the count before told nothing
    ours = [record for record in caplog.records if record.name == LOG.name]
    assert [record.levelno for record in ours] == [
        logging.ERROR,
        logging.ERROR,
        logging.DEBUG,
        logging.ERROR,
    ]


def test_a_count_of_one_place_does_not_touch_the_log_of_another(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    counts_only(hass, "journal")
    fails_and_logs(hass, "advice")
    fails_and_logs(hass, "advice")
    ours = [record.levelno for record in caplog.records if record.name == LOG.name]
    assert ours == [logging.ERROR, logging.DEBUG]


def test_a_count_told_to_the_log_is_the_first_only_once(hass: HomeAssistant) -> None:
    firsts: list[bool] = []
    for _ in range(3):
        try:
            raise ValueError("x")
        except ValueError:
            firsts.append(count_failed(hass, "journal", to_log=True))
    assert firsts == [True, False, False]


def test_the_boiler_interface_view_failing_for_the_first_time_logs_an_error_after_a_count(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """The real case: the coordinator counts ``interface_restarts`` (its own rule for the log),
    then the view of the boiler's interface fails at its place for the first time."""
    from types import SimpleNamespace

    from custom_components.vtherm_smart_boiler.gateway_health import gateway_view

    class Coordinator:
        @property
        def interface_watch(self) -> object:
            raise RuntimeError("the watch cannot be read")

        down: ClassVar[list[tuple[float, float]]] = []

    unit = SimpleNamespace(
        hand_back_only=False,
        options=SimpleNamespace(restart_entity="binary_sensor.restart_indicator"),
        restart_count_failing=False,
    )
    coordinator = Coordinator()
    coordinator.control = unit  # type: ignore[attr-defined]
    caplog.set_level(logging.DEBUG)
    counts_only(hass, "interface_restarts")
    group = gateway_view(hass, coordinator, 1000.0)  # type: ignore[arg-type]
    assert group is not None
    assert group["state"] is None  # not known, never made up
    assert group["facts"] is None
    errors = [
        record
        for record in caplog.records
        if record.levelno == logging.ERROR
        and "interface could not be put together" in record.message
    ]
    assert len(errors) == 1
    assert errors[0].exc_info is not None
    assert errors[0].exc_info[0] is RuntimeError
    gateway_view(hass, coordinator, 1060.0)  # the next is for debugging only
    errors = [
        r
        for r in caplog.records
        if r.levelno == logging.ERROR and "interface could not be put together" in r.message
    ]
    assert len(errors) == 1
    assert sum(r["count"] for r in rows(hass, "interface_restarts")) == 3


def reads_failing(hass: HomeAssistant, place: str) -> bool:
    return failed_reads(hass).failing(place)


# --- a reload of the plugin -------------------------------------------------------------------


async def test_the_list_survives_the_plugins_reload_in_the_same_run(rig: Rig) -> None:
    await start(rig)
    hass = rig.hass
    assert rig.entry is not None
    caught(hass, "journal", chain([plugin_file("journal.py")], OSError("once")))
    before = rows(hass)
    assert await hass.config_entries.async_reload(rig.entry.entry_id)
    await hass.async_block_till_done()
    assert rig.entry.runtime_data is not None
    after = {row["place"]: row for row in rows(hass)}
    assert after["journal"] == before[0]  # the same row, not counted anew
    diagnostics = await async_get_config_entry_diagnostics(hass, rig.entry)
    assert [row for row in diagnostics["read_failures"] if row["place"] == "journal"] == [
        after["journal"]
    ]
    # And the same again, after a second one: it keeps counting, and keeps what was there.
    caught(hass, "journal", chain([plugin_file("journal.py")], OSError("twice")))
    assert rows(hass, "journal")[0]["count"] == 2


async def test_the_list_is_one_for_the_whole_run_not_one_for_each_entry_object(
    hass: HomeAssistant,
) -> None:
    assert failed_reads(hass) is failed_reads(hass)


# --- the rule's guard: every unexpected error that is logged with its trace is counted --------

COUNTERS = frozenset(
    {
        "count_failed",
        "_count_failed",
        "read_failed",
        "_job_failed",
        "_failed",
        "_log_failure",
        "_watch_failed",
    }
)
# The handlers that log with a trace and are not counted, each with its reason: (the module, the
# function that holds the handler).
EXCUSED: dict[tuple[str, str], str] = {
    (
        "failed_reads.py",
        "count_failed",
    ): "the count itself: counting what fails in it would be counting without an end",
    (
        "vtherm_link.py",
        "vt_version",
    ): "VT's version as its manifest tells it: another shape is 'not known', not a fault",
}


def _broad(handler: ast.ExceptHandler) -> bool:
    """``except Exception``, ``except BaseException``, either in a tuple, or a bare ``except``."""
    caught = handler.type
    if caught is None:
        return True
    names = caught.elts if isinstance(caught, ast.Tuple) else [caught]
    return any(isinstance(n, ast.Name) and n.id in ("Exception", "BaseException") for n in names)


def _own_nodes(body: list[ast.stmt]) -> Iterator[ast.AST]:
    """The nodes of a handler's body, but not those of a handler inside it: that one is judged on
    its own."""
    stack: list[ast.AST] = list(body)
    while stack:
        node = stack.pop()
        yield node
        stack.extend(c for c in ast.iter_child_nodes(node) if not isinstance(c, ast.ExceptHandler))


def _logs_a_trace(handler: ast.ExceptHandler) -> bool:
    for node in _own_nodes(handler.body):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Attribute) and node.func.attr == "exception":
            return True
        for keyword in node.keywords:
            if keyword.arg == "exc_info" and not (
                isinstance(keyword.value, ast.Constant) and keyword.value.value in (False, None)
            ):
                return True
    return False


def _counts(handler: ast.ExceptHandler) -> bool:
    for node in _own_nodes(handler.body):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
            if name in COUNTERS:
                return True
    return False


def _handlers(source: str) -> Iterator[tuple[str, ast.ExceptHandler]]:
    """Every handler with the function that holds it (its qualified name; ``<module>`` outside)."""

    def visit(node: ast.AST, scope: list[str]) -> Iterator[tuple[str, ast.ExceptHandler]]:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                yield from visit(child, [*scope, child.name])
            else:
                if isinstance(child, ast.ExceptHandler):
                    yield ".".join(scope) or "<module>", child
                yield from visit(child, scope)

    yield from visit(ast.parse(source), [])


def uncounted(sources: Mapping[str, str], excused: Mapping[tuple[str, str], str]) -> list[str]:
    """What the rule is broken by, in the sources (module name to text): each handler of
    ``Exception`` that logs with a trace and counts nothing, unless excused; each excuse without a
    reason, or for a handler that is not there (or counts by now)."""
    found: list[str] = []
    seen: set[tuple[str, str]] = set()
    for module, source in sources.items():
        for scope, handler in _handlers(source):
            if not (_broad(handler) and _logs_a_trace(handler)):
                continue
            # A function's name alone excuses it: the name is the last part of its qualified name.
            key = (module, scope.rsplit(".", 1)[-1])
            if _counts(handler):
                continue
            if key in excused:
                seen.add(key)
                continue
            found.append(f"{module}:{handler.lineno} in {scope}: logs a trace and counts nothing")
    for key, reason in excused.items():
        if not reason.strip():
            found.append(f"{key}: excused with no reason")
        elif key not in seen:
            found.append(f"{key}: excused, and there is no such handler that counts nothing")
    return found


def plugin_sources() -> dict[str, str]:
    return {
        path.relative_to(PACKAGE).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(PACKAGE.rglob("*.py"))
        if "__pycache__" not in path.parts
    }


def test_every_unexpected_error_the_plugin_logs_with_its_trace_is_counted() -> None:
    sources = plugin_sources()
    # The excuses are named by the module's file as its path from the plugin's folder gives it.
    assert uncounted(sources, EXCUSED) == []


def test_the_guard_reads_the_whole_plugin_and_finds_handlers_that_count() -> None:
    sources = plugin_sources()
    assert len(sources) > 40
    assert {"failed_reads.py", "llm.py", "valve_writer.py", "core/failed_reads.py"} <= set(sources)
    traced = [
        (module, handler)
        for module, source in sources.items()
        for _scope, handler in _handlers(source)
        if _broad(handler) and _logs_a_trace(handler)
    ]
    assert len(traced) > 50  # it sees the handlers, not an empty set
    assert sum(1 for _module, handler in traced if _counts(handler)) > 40


def test_the_excuses_are_each_real_and_each_has_a_reason() -> None:
    for (module, function), reason in EXCUSED.items():
        assert len(reason.split()) >= 4, (module, function)
        assert (PACKAGE / module).is_file(), module
        assert any(
            scope.rsplit(".", 1)[-1] == function for scope, _ in _handlers(plugin_sources()[module])
        ), (module, function)


GUARDED = """
import logging
_LOGGER = logging.getLogger(__name__)

def counted(hass):
    try:
        work()
    except Exception:
        count_failed(hass, "journal")
        _LOGGER.exception("failed")

def counted_by_a_method(self):
    try:
        work()
    except Exception:
        self._failed("reading")
        _LOGGER.error("failed", exc_info=True)

def counted_as_it_logs(hass):
    try:
        work()
    except Exception:
        read_failed(hass, "journal", _LOGGER, "failed")

def expected(hass):
    try:
        work()
    except (ValueError, KeyError):
        _LOGGER.exception("an error that is expected")

def no_trace(hass):
    try:
        work()
    except Exception:
        _LOGGER.debug("no trace here")
"""

NOT_COUNTED = """
import logging
_LOGGER = logging.getLogger(__name__)

class Thing:
    async def reads(self):
        try:
            work()
        except Exception:
            _LOGGER.exception("failed")

def reads_bare():
    try:
        work()
    except:
        _LOGGER.error("failed", exc_info=True)

def reads_in_a_tuple():
    try:
        work()
    except (OSError, Exception):
        _LOGGER.warning("failed", exc_info=True)
"""


def test_the_guard_finds_each_handler_that_logs_a_trace_and_does_not_count() -> None:
    found = uncounted({"thing.py": NOT_COUNTED}, {})
    assert len(found) == 3
    assert any("Thing.reads" in line for line in found)
    assert any("reads_bare" in line for line in found)
    assert any("reads_in_a_tuple" in line for line in found)


def test_the_guard_finds_nothing_where_every_handler_counts_or_is_not_broad_or_has_no_trace() -> (
    None
):
    assert uncounted({"thing.py": GUARDED}, {}) == []


def test_a_handler_that_counts_only_in_a_handler_inside_it_is_not_counted() -> None:
    source = """
def outer(hass):
    try:
        work()
    except Exception:
        try:
            more()
        except Exception:
            count_failed(hass, "journal")
            _LOGGER.exception("the inner one")
        _LOGGER.exception("the outer one")
"""
    found = uncounted({"thing.py": source}, {})
    assert len(found) == 1
    assert "outer" in found[0]


def test_an_excused_handler_is_let_go_with_its_reason() -> None:
    excused = {("thing.py", "reads_bare"): "the reason for it"}
    found = uncounted({"thing.py": NOT_COUNTED}, excused)
    assert len(found) == 2
    assert not any("reads_bare" in line for line in found)


def test_an_excuse_for_a_name_that_no_longer_exists_fails() -> None:
    found = uncounted({"thing.py": GUARDED}, {("thing.py", "gone_long_ago"): "it was needed once"})
    assert len(found) == 1
    assert "gone_long_ago" in found[0]


def test_an_excuse_for_a_handler_that_counts_by_now_fails() -> None:
    found = uncounted({"thing.py": GUARDED}, {("thing.py", "counted"): "it did not count once"})
    assert len(found) == 1
    assert "counted" in found[0]


def test_an_excuse_in_a_module_that_is_gone_fails() -> None:
    found = uncounted({"thing.py": GUARDED}, {("other.py", "counted"): "it was in another file"})
    assert len(found) == 1


def test_an_excuse_with_no_reason_fails() -> None:
    found = uncounted({"thing.py": NOT_COUNTED}, {("thing.py", "reads_bare"): "  "})
    assert any("no reason" in line for line in found)


def test_a_source_that_does_not_parse_is_no_silent_pass() -> None:
    with pytest.raises(SyntaxError):
        uncounted({"thing.py": "def broken(:\n    pass\n"}, {})
