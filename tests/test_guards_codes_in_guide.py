"""W68 guard: every code the plugin can give for the limit of open valves, the least pause and the
held valves is described in the user guide, in both languages.

A code the plugin shows and the guide does not name sends the user to a search (a test run found
the hold's causes missing from the guide). The test walks the code's own lists, so a value added
later is covered the day it is added:

- ``valve_hold.Cause``: why a closing is not put off or a hold ends. The code itself, in
  backticks, is required: the journal's texts are short and the causes are what an assistant's
  tool and the diagnostics say;
- ``valve_guard.GuardStatus``, ``journal.ValvesCause``, the reasons control shows while a hold keeps
  the rooms' heat back (``controller.HeldReason`` and the valves' opening), the states of
  ``boiler_decider.DeciderState``, the ``cannot_act_because`` and ``alarm_cannot_come_because``
  codes of the status tool (read from the tool's source, so one more ``append`` is seen), and the
  repair issues of these features.

A code counts as described where the code itself stands in the guide in backticks, or where its
text in that language does (a translated text of the code, or, for the tool's own codes, the words
this file names for it). Each code also has its text in both languages' translation files where it
has one. Plain file reads: no Home Assistant. The guide is read, so the lane guard wants this file
in ``DOCUMENT_TESTS`` of ``scripts/ci_select.py``.
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.controller import HeldReason, Reason
from custom_components.vtherm_smart_boiler.core.journal import ValvesCause
from custom_components.vtherm_smart_boiler.core.valve_guard import GuardStatus
from custom_components.vtherm_smart_boiler.core.valve_hold import Cause

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "custom_components/vtherm_smart_boiler"
LANGUAGES = ("en", "pl")

# The repairs of these features, by their key in ``issues``; a repair whose key names a valve, the
# least pause or a held thing must be here or in ``OLDER_REPAIRS`` (the test after them says so).
REPAIRS = (
    "valve_guard_invalid",
    "least_pause_invalid",
    "valves_not_known",
    "valves_not_known_frost",
    "valves_never_told",
    "valves_never_told_frost",
    "valve_opening_lost",
    "rooms_held_long",
    "valve_not_closed",
    "valve_shut_late",
    "held_valve_left",
)
# Repairs whose key says "valve" or "held" but that belong to an older feature.
OLDER_REPAIRS = {
    "mixing_left_valve": "the mixing valve's controller, older",
    "outdoor_lost_held": "the outdoor sensor's loss, older",
    "outdoor_lost_held_left_out": "the outdoor sensor's loss, older",
}
REPAIR_KEY = re.compile(r"valve|least_pause|held|hold")

# The words by which the guide tells a code that has no translated text of its own: the tool's
# codes and the guard's states. Lower case, as the guide stands after ``normal`` (one line, no
# bold marks). A code with no entry here must stand in backticks.
WORDS = {
    "en": {
        "vt_older_than_14": "vt older than 14",
        "bypass": "a bypass",
        "no_flame_signal": "no flame signal",
        "no_fitting_valve": "no valve that fits",
        "no_pump_signal": "no pump signal",
        "rooms_never_tell": "never tell their opening",
        "no_hot_water_signal": "no hot-water signal",
        "guard_status": "free, opening, held, locked, small_rooms, invalid or off",
    },
    "pl": {
        "vt_older_than_14": "vt starszy niż 14",
        "bypass": "bypass",
        "no_flame_signal": "brak sygnału płomienia",
        "no_fitting_valve": "brak pasującego zaworu",
        "no_pump_signal": "brak sygnału pompy",
        "rooms_never_tell": "nigdy nie podają otwarcia",
        "no_hot_water_signal": "brak sygnału ciepłej wody",
        "guard_status": "free, opening, held, locked, small_rooms, invalid albo off",
    },
}
# The journal's three reasons of the limit are the control state's reasons, told in the past: the
# guide may say either (``journal.ValvesCause``'s docstring: ``HeldReason``'s three reasons).
SAME_AS_REASON = {
    "too_closed": "valves_too_closed",
    "small_rooms": "small_rooms_wait",
    "not_known": "valves_not_known",
}


def normal(text: str) -> str:
    """Text as the guide is compared: lower case, one line, straight quotes, no bold marks."""
    for curly, plain in ((chr(0x201C), '"'), (chr(0x201D), '"'), (chr(0x2019), "'"), ("**", "")):
        text = text.replace(curly, plain)
    return re.sub(r"\s+", " ", text).strip().lower()


def trimmed(text: str) -> str:
    return normal(text).rstrip(".:")


_guides: dict[str, str] = {}


def guide(lang: str) -> str:
    """The user guide of a language, as it stands in the repository (read once)."""
    if lang not in _guides:
        _guides[lang] = (ROOT / f"docs/{lang}/user-guide/user-guide.md").read_text("utf-8")
    return _guides[lang]


def technical(lang: str) -> str:
    """The technical notes of a language: where what only the diagnostics file holds is told."""
    key = f"technical-{lang}"
    if key not in _guides:
        _guides[key] = (ROOT / f"docs/{lang}/technical/technical.md").read_text("utf-8")
    return _guides[key]


def ticked(code: str, text: str) -> bool:
    """Whether the code stands inside a span of backticks, alone or among other words of it."""
    word = re.compile(r"(?<!\w)" + re.escape(code) + r"(?!\w)")
    return any(word.search(span) for span in re.findall(r"`([^`\n]+)`", text))


def worded(phrase: str, text: str) -> bool:
    return trimmed(phrase) in normal(text)


def described(
    code: str, text: str, *, texts: tuple[str, ...] = (), must_tick: bool = False
) -> bool:
    """Whether a guide says a code: in backticks, else (unless ``must_tick``) by a text."""
    if ticked(code, text):
        return True
    if must_tick:
        return False
    return any(worded(phrase, text) for phrase in texts if trimmed(phrase))


def translation(lang: str, *path: str, plugin: bool = True) -> Any:
    """A value of a translation file by its path; ``None`` where a step is missing."""
    name = f"translations/{lang}.json" if plugin else f"frontend/translations/{lang}.json"
    node: Any = json.loads((PLUGIN / name).read_text("utf-8"))
    for step in path:
        if not isinstance(node, dict) or step not in node:
            return None
        node = node[step]
    return node


def page_text(lang: str, key: str) -> str | None:
    """A text of the page's journal (``frontend/translations``), the value of ``journal.<key>``."""
    value = translation(lang, "journal", key, plugin=False)
    return value if isinstance(value, str) and value.strip() else None


REASON_PATH = ("entity", "sensor", "control_state", "state_attributes", "reasons", "state")


def reason_text(lang: str, code: str) -> str | None:
    value = translation(lang, *REASON_PATH, code)
    return value if isinstance(value, str) and value.strip() else None


def strings_of(tree: ast.AST) -> set[str]:
    """The codes a function of the tool gives: the string of each ``because.append("...")`` and of
    each list a ``return`` gives back."""
    found: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "append"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            found.add(node.args[0].value)
        if isinstance(node, ast.Return) and isinstance(node.value, ast.List):
            found |= {
                item.value
                for item in node.value.elts
                if isinstance(item, ast.Constant) and isinstance(item.value, str)
            }
    return found


def functions(path: Path, *names: str) -> ast.Module:
    """A module holding only the functions of the source file that are named."""
    tree = ast.parse(path.read_text("utf-8"))
    kept = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name in names
    ]
    assert {node.name for node in kept} == set(names), f"{path.name}: {names} not all found"
    return ast.Module(body=kept, type_ignores=[])


def enum_values(path: Path, name: str) -> list[str]:
    """The values of an enum class by its source, so a module that needs Home Assistant is read
    without importing it."""
    for node in ast.parse(path.read_text("utf-8")).body:
        if isinstance(node, ast.ClassDef) and node.name == name:
            return [
                stmt.value.value
                for stmt in node.body
                if isinstance(stmt, ast.Assign)
                and isinstance(stmt.value, ast.Constant)
                and isinstance(stmt.value.value, str)
            ]
    raise AssertionError(f"{name} not found in {path.name}")


@dataclass(frozen=True)
class Code:
    """One code the plugin can give, and how the guide may say it."""

    kind: str
    code: str
    must_tick: bool = False
    # The texts of the code by language, told by the translation files (may be empty).
    texts: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # The key of the code in ``WORDS``, where the guide tells it in plain words.
    words: str = ""
    # A reason of control that says the same as this code: its text describes the code too.
    alike: str = ""

    @property
    def ident(self) -> str:
        return f"{self.kind}:{self.code}"

    def phrases(self, lang: str) -> tuple[str, ...]:
        found = list(self.texts.get(lang, ()))
        if self.alike and (same := reason_text(lang, self.alike)):
            found.append(same)
        if self.words and self.words in WORDS[lang]:
            found.append(WORDS[lang][self.words])
        return tuple(found)


def both(maker: Any) -> dict[str, tuple[str, ...]]:
    """The texts of a code in each language, ``maker(lang)`` giving a text or ``None``."""
    return {lang: tuple(t for t in (maker(lang),) if t) for lang in LANGUAGES}


def the_codes() -> list[Code]:
    codes: list[Code] = []
    for cause in Cause:
        codes.append(
            Code(
                "hold_cause",
                cause.value,
                must_tick=True,
                texts=both(
                    lambda lang, c=cause.value: (
                        page_text(lang, f"valve_not_held_{c}")
                        or page_text(lang, f"valve_hold_end_{c}")
                    )
                ),
            )
        )
    for status in GuardStatus:
        codes.append(Code("guard_status", status.value, words="guard_status"))
    for cause in ValvesCause:
        codes.append(
            Code(
                "valves_cause",
                cause.value,
                texts=both(lambda lang, c=cause.value: page_text(lang, f"valves_held_{c}")),
                alike=SAME_AS_REASON.get(cause.value, ""),
            )
        )
    shown = {reason.value for reason in HeldReason} | {Reason.VALVES_OPENING.value}
    for reason in sorted(shown):
        codes.append(
            Code(
                "control_reason",
                reason,
                texts=both(lambda lang, c=reason: reason_text(lang, c)),
            )
        )
    for state in enum_values(PLUGIN / "boiler_decider.py", "DeciderState"):
        codes.append(Code("decider_state", state, must_tick=True))
    llm = PLUGIN / "llm.py"
    for code in sorted(strings_of(functions(llm, "_hold_last_valves_now"))):
        codes.append(Code("cannot_act_because", code, words=code))
    for code in sorted(strings_of(functions(llm, "_alarm_cannot_come"))):
        codes.append(Code("alarm_cannot_come_because", code, words=code))
    return codes


CODES = the_codes()
BY_LANGUAGE = [
    pytest.param(lang, code, id=f"{lang}-{code.ident}") for lang in LANGUAGES for code in CODES
]


# --- The helpers themselves: a code the guide lacks is found lacking ------------------------------


def test_a_code_in_backticks_is_described_and_a_bare_word_is_not_enough_where_ticks_are_needed():
    assert described("pump_stopped", "the reason is `pump_stopped` here", must_tick=True)
    assert described("pump_stopped", "`time_up`, `pump_stopped` and more", must_tick=True)
    assert not described("pump_stopped", "the reason is pump_stopped here", must_tick=True)
    assert not described("pump_stopped", "the reason is `pump_stopped_late` here", must_tick=True)
    assert not described("pump_stopped", "the reason is `not_pump_stopped` here", must_tick=True)
    assert not described("pump_stopped", "", must_tick=True)
    # The words between two spans of backticks are no span.
    assert not described(
        "pump_stopped", "`time_up` then pump_stopped then `vt_opened`", must_tick=True
    )


def test_a_text_describes_a_code_across_a_line_break_and_bold_marks_but_not_a_missing_one():
    text = "says **Too few\nvalves open** (and more)"
    assert described("x", text, texts=("Too few valves open.",))
    assert not described("x", text, texts=("A valve cannot be read: heating locked",))
    assert not described("x", text, texts=("",))
    # A code that must be ticked is not described by its text.
    assert not described("x", text, texts=("Too few valves open.",), must_tick=True)


def test_the_tools_own_codes_are_read_from_its_source():
    source = ast.parse(
        "def f(ask):\n"
        "    because = []\n"
        "    if a:\n"
        "        because.append('one')\n"
        "    if b:\n"
        "        return ['two']\n"
        "    because.append('three')\n"
        "    return because\n"
    )
    assert strings_of(source) == {"one", "two", "three"}


def test_the_codes_found_are_all_of_them_not_a_part():
    """A guard of the walk itself: each list holds what its enum or function holds now."""
    by_kind: dict[str, set[str]] = {}
    for code in CODES:
        by_kind.setdefault(code.kind, set()).add(code.code)
    assert by_kind["hold_cause"] == {c.value for c in Cause}
    assert len(by_kind["hold_cause"]) >= 28
    assert by_kind["guard_status"] == {s.value for s in GuardStatus}
    assert by_kind["valves_cause"] == {c.value for c in ValvesCause}
    assert {"least_pause", "valves_too_closed", "small_rooms_wait", "valves_not_known"} <= by_kind[
        "control_reason"
    ]
    assert {"smart_boiler", "zone_boiler_demand", "other", "not_supported"} <= by_kind[
        "decider_state"
    ]
    assert {"vt_older_than_14", "bypass", "no_flame_signal", "no_fitting_valve"} <= by_kind[
        "cannot_act_because"
    ]
    assert {"bypass", "no_pump_signal", "rooms_never_tell", "no_hot_water_signal"} <= by_kind[
        "alarm_cannot_come_because"
    ]


# --- The guide says each code ---------------------------------------------------------------------


@pytest.mark.parametrize(("lang", "code"), BY_LANGUAGE)
def test_the_documents_describe_the_code(lang: str, code: Code) -> None:
    # Who answers VT is in the diagnostics file alone, for whoever reads that file.
    for_users = code.kind != "decider_state"
    text = guide(lang) if for_users else technical(lang)
    where = "user-guide/user-guide.md" if for_users else "technical/technical.md"
    assert described(code.code, text, texts=code.phrases(lang), must_tick=code.must_tick), (
        f"docs/{lang}/{where} does not describe the {code.kind} `{code.code}`: "
        + (
            "the code itself must stand in backticks"
            if code.must_tick
            else f"neither the code in backticks nor one of {code.phrases(lang)!r}"
        )
    )


# --- Each code has its text in both languages' translation files ----------------------------------


# The tool and the diagnostics tell these codes as they are: they have no translated text.
NO_TEXT_KINDS = {"guard_status", "decider_state", "cannot_act_because", "alarm_cannot_come_because"}
WITH_TEXT = [
    pytest.param(lang, code, id=f"{lang}-{code.ident}")
    for lang in LANGUAGES
    for code in CODES
    if code.kind not in NO_TEXT_KINDS
]


@pytest.mark.parametrize(("lang", "code"), WITH_TEXT)
def test_the_code_has_its_text_in_the_translation_file(lang: str, code: Code) -> None:
    assert code.texts.get(lang), f"{lang}: no text for the {code.kind} `{code.code}`"


def test_the_reasons_and_causes_have_the_same_texts_in_both_languages_or_neither():
    for code in CODES:
        en, pl = bool(code.texts.get("en")), bool(code.texts.get("pl"))
        assert en == pl, f"{code.ident}: the text exists in one language only"


# --- The repairs of these features ----------------------------------------------------------------


def issues(lang: str) -> dict[str, Any]:
    found = translation(lang, "issues")
    assert isinstance(found, dict)
    return found


def test_every_repair_of_these_features_is_in_the_list_above():
    known = set(REPAIRS) | set(OLDER_REPAIRS)
    missing = sorted(k for k in issues("en") if REPAIR_KEY.search(k) and k not in known)
    assert not missing, (
        f"a repair of a valve, a hold or the least pause is not listed here: {missing}"
    )


@pytest.mark.parametrize("key", REPAIRS)
def test_a_listed_repair_exists_with_a_title_in_both_languages(key: str) -> None:
    for lang in LANGUAGES:
        title = (issues(lang).get(key) or {}).get("title")
        assert isinstance(title, str), f"{lang}: issues.{key} has no title"
        assert title.strip(), f"{lang}: issues.{key} has an empty title"


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("key", REPAIRS)
def test_the_guide_names_the_repair(lang: str, key: str) -> None:
    title = issues(lang)[key]["title"]
    # The guide names a repair with variants by what they share, before the colon (the variant
    # "... and a room is near freezing: a valve cannot be read" is told as "... near freezing").
    base = title.split(":")[0]
    assert described(key, guide(lang), texts=(title, base)), (
        f"docs/{lang}/user-guide/user-guide.md names neither the repair {title!r} nor `{key}`"
    )
