"""W68 (``docs/en/development/plans/plan-w68-failed-reads.md``, "The places"): the codes the plugin
counts failed reads under are the codes of the plan's table, and the table holds no other.

It reads the plan and the plugin's code, so it names a document: it belongs to the documents' tests
(``DOCUMENT_TESTS`` in ``scripts/ci_select.py``), else a change to the plan alone would run
without it. A code in the table that nothing uses, or one used that the table lacks, fails.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "custom_components" / "vtherm_smart_boiler"
PLAN = ROOT / "docs" / "en" / "development" / "plans" / "plan-w68-failed-reads.md"
# The functions that take a place, and which of their arguments it is.
PLACE_ARGUMENT = {
    "count_failed": 1,
    "_count_failed": 1,
    "read_failed": 1,
    "read_worked": 1,
    "_texts": 2,
}
# The functions that pass the place on as a name: the one line in each that is not a literal.
PASSES_ON = {
    ("__init__.py", "_count_failed"),
    ("failed_reads.py", "read_failed"),
    ("llm.py", "_texts"),  # its place is the third argument of each call of it
    ("llm.py", "async_call"),  # the tool's own ``tool_`` and its name
    ("coordinator.py", "_job_failed"),  # by ``JOB_PLACES``, read above
    ("coordinator.py", "_job_works"),
}
TOOL_ROW = "tool_<name>"


def plan_places() -> set[str]:
    """The codes of the table under "The places", one cell of codes to a row."""
    text = PLAN.read_text(encoding="utf-8")
    section = text.split("## The places", 1)[1].split("\n## ", 1)[0]
    found: set[str] = set()
    for line in section.splitlines():
        if not line.startswith("| `"):
            continue  # the heading row, the dashes, the text around
        cell = line.split("|")[1]
        found |= set(re.findall(r"`([^`]+)`", cell))
    return found


def _constants() -> dict[str, set[str]]:
    """Every module-level name the plugin gives a text, with the texts it is given."""
    found: dict[str, set[str]] = {}
    for path in sorted(PLUGIN.rglob("*.py")):
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            target: ast.expr | None = None
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                target = node.targets[0]
            elif isinstance(node, ast.AnnAssign):
                target = node.target
            value = getattr(node, "value", None)
            # ``A = "a"`` and ``A, B = "a", "b"``
            pairs = (
                list(zip(target.elts, value.elts, strict=False))
                if isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple)
                else [(target, value)]
            )
            for name, text in pairs:
                if (
                    isinstance(name, ast.Name)
                    and isinstance(text, ast.Constant)
                    and isinstance(text.value, str)
                ):
                    found.setdefault(name.id, set()).add(text.value)
    return found


def code_places() -> tuple[set[str], list[str]]:
    """The places the plugin counts under, and what it could not resolve to a text, each as
    ``file:function``: the codes in the calls, the constants they name, the coordinator's table of
    jobs, and the tools' own ``tool_`` and the name of the tool."""
    constants = _constants()
    found: set[str] = set()
    unresolved: list[str] = []
    for path in sorted(PLUGIN.rglob("*.py")):
        relative = path.relative_to(PLUGIN).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        holder: dict[int, str] = {}
        for function in ast.walk(tree):
            if isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
                for inner in ast.walk(function):
                    holder[id(inner)] = function.name
        for node in ast.walk(tree):
            if isinstance(node, ast.JoinedStr) and any(
                isinstance(part, ast.Constant) and str(part.value).startswith("tool_")
                for part in node.values
            ):
                found.add(TOOL_ROW)
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "JOB_PLACES"
                for target in node.targets
            ):
                assert isinstance(node.value, ast.Dict)
                found |= {
                    value.value
                    for value in node.value.values
                    if isinstance(value, ast.Constant) and isinstance(value.value, str)
                }
                found |= {
                    place
                    for value in node.value.values
                    if isinstance(value, ast.Name)
                    for place in constants.get(value.id, set())
                }
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
            index = PLACE_ARGUMENT.get(str(name))
            if index is None or len(node.args) <= index:
                continue
            argument = node.args[index]
            if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                found.add(argument.value)
            elif isinstance(argument, ast.Name) and argument.id in constants:
                found |= constants[argument.id]
            elif (relative, holder.get(id(node), "")) not in PASSES_ON:
                unresolved.append(f"{relative}:{holder.get(id(node), '<module>')}")
    return found, sorted(set(unresolved))


def test_every_place_the_plugin_counts_under_is_in_the_plans_table_and_the_other_way_round() -> (
    None
):
    planned, (used, _unresolved) = plan_places(), code_places()
    assert used - planned == set(), "used in the plugin, not in the plan's table"
    assert planned - used == set(), "in the plan's table, used by nothing"


def test_the_tools_own_row_stands_for_the_nine_tools() -> None:
    assert TOOL_ROW in plan_places()
    tree = ast.parse((PLUGIN / "llm.py").read_text(encoding="utf-8"))
    tools = [
        node.name
        for node in tree.body
        if isinstance(node, ast.ClassDef)
        and any(isinstance(base, ast.Name) and base.id == "ReadTool" for base in node.bases)
    ]
    assert len(tools) == 9, tools


def test_the_search_sees_the_places_and_leaves_none_of_them_to_a_name_it_cannot_read() -> None:
    used, unresolved = code_places()
    assert len(used) > 40
    assert {"journal", "history", "repairs", "held_valves", "tool_<name>", "page"} <= used
    # A place passed as a name the search could not resolve would escape the table's check.
    assert unresolved == [], unresolved


def test_the_plans_table_is_read_whole() -> None:
    planned = plan_places()
    assert len(planned) > 40
    assert all(re.fullmatch(r"[a-z_]+|tool_<name>", code) for code in planned), planned
    assert {"settings_texts", "repairs_texts", "entity_texts", "vt_thresholds"} <= planned
