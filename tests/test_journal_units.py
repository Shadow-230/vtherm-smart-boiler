"""The Journal tab's units measured in kelvin (``frontend/src/journal.ts`` ``IN_KELVIN``) are the
plugin's own (``custom_components/vtherm_smart_boiler/units.py`` ``_IN_KELVIN``): the same units,
the same forms (``{u}`` there, ``{unit}`` here, for °C or °F) and the same power of the kelvin.
The page cannot import the Python, so each side's text is read by a small parser; a unit added
to one side only makes the test fail."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
UNITS_PY = ROOT / "custom_components" / "vtherm_smart_boiler" / "units.py"
JOURNAL_TS = ROOT / "frontend" / "src" / "journal.ts"

Units = dict[str, tuple[str, int]]

_TS_BLOCK = re.compile(r"const IN_KELVIN\b[^=]*=\s*\{(?P<body>.*?)^\};", re.DOTALL | re.MULTILINE)
_TS_ROW = re.compile(
    r"""^\s*(?:"(?P<quoted>[^"]+)"|(?P<bare>[A-Za-z_]\w*))\s*:\s*\[\s*"(?P<form>[^"]*)"\s*,\s*(?P<power>-?\d+)\s*\]\s*,?\s*(?://.*)?$""",
    re.MULTILINE,
)


def python_units(text: str) -> Units:
    """``_IN_KELVIN`` of ``units.py``'s text: unit → (form with ``{u}``, power)."""
    for node in ast.parse(text).body:
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "_IN_KELVIN"
            and node.value is not None
        ):
            table = ast.literal_eval(node.value)
            return {
                unit: (form.replace("{unit}", "{u}"), power)
                for unit, (form, power) in table.items()
            }
    raise AssertionError("_IN_KELVIN not found in units.py")


def page_units(text: str) -> Units:
    """``IN_KELVIN`` of ``journal.ts``'s text: unit → (form with ``{u}``, power)."""
    block = _TS_BLOCK.search(text)
    assert block, "IN_KELVIN not found in journal.ts"
    units: Units = {}
    for row in _TS_ROW.finditer(block.group("body")):
        unit = row.group("quoted") or row.group("bare")
        assert unit not in units, f"{unit} twice in IN_KELVIN"
        units[unit] = (row.group("form"), int(row.group("power")))
    return units


def test_the_page_s_units_measured_in_kelvin_are_the_plugin_s() -> None:
    python = python_units(UNITS_PY.read_text(encoding="utf-8"))
    page = page_units(JOURNAL_TS.read_text(encoding="utf-8"))
    assert python, "the plugin lists no unit measured in kelvin"
    assert page == python


def test_every_row_of_the_page_s_table_was_read() -> None:
    """The parser reads each row of the block: its rows are as many as the block's lines with a
    unit, so a row it cannot read is not skipped without notice."""
    text = JOURNAL_TS.read_text(encoding="utf-8")
    block = _TS_BLOCK.search(text)
    assert block
    lines = [line for line in block.group("body").splitlines() if line.strip()]
    assert len(page_units(text)) == len(lines)


PAGE = """const IN_KELVIN: Record<string, [form: string, power: 1 | -1]> = {
  K: ["{u}", 1],
  "kW/K": ["kW/{u}", -1],
};
"""
PYTHON = """_IN_KELVIN: dict[str, tuple[str, int]] = {
    "K": ("{unit}", 1),
    "kW/K": ("kW/{unit}", -1),
}
"""


def test_the_parsers_read_both_tables() -> None:
    assert page_units(PAGE) == {"K": ("{u}", 1), "kW/K": ("kW/{u}", -1)}
    assert python_units(PYTHON) == page_units(PAGE)


@pytest.mark.parametrize(
    ("page", "python"),
    [
        # A unit on one side only.
        (PAGE.replace("};", '  "/K": ["/{u}", -1],\n};'), PYTHON),
        (PAGE, PYTHON.replace("}\n", '    "/K": ("/{unit}", -1),\n}\n')),
        # The same unit with another form, or another power.
        (PAGE.replace('"kW/{u}"', '"kW/K"'), PYTHON),
        (PAGE.replace('"kW/{u}", -1', '"kW/{u}", 1'), PYTHON),
        (PAGE, PYTHON.replace('("{unit}", 1)', '("{unit}", -1)')),
        # Another name for the same row.
        (PAGE.replace('"kW/K"', '"kW/°C"'), PYTHON),
    ],
)
def test_a_unit_on_one_side_only_or_changed_makes_them_differ(page: str, python: str) -> None:
    assert page_units(page) != python_units(python)
