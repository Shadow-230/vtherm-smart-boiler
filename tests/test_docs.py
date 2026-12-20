"""The documents' guards (DC5, ``docs/en/development/plans/plan-docs-corrections.md``).

Plain file reads, no Home Assistant, a few seconds long. Every check is a function that takes a
root folder and returns findings (file, line, message), so the same check runs on the real
repository (DC5.1) and on made-up document trees that hold the fault it looks for (DC5.2).

The checks:

1. every internal link and anchor of every tracked Markdown file resolves;
2. which documents are current is read from the maps' status column; every current document has
   its Polish twin, with the same headings by count, level and number;
3. the map lists every document under ``docs/<language>/``; the board links every plan in exactly
   one row; the reviews' index lists every review;
4. every entity name and repair title of the translations stands in the user guide as the guide
   marks names (in bold, or as a table's first cell);
5. no current document says "before the first release" or "not released", nor the Polish for
   each.
"""

from __future__ import annotations

import json
import posixpath
import re
import subprocess
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import unquote

import pytest

REPO = Path(__file__).resolve().parents[1]

LANGUAGES = ("en", "pl")
TRANSLATIONS = "custom_components/vtherm_smart_boiler/translations"
BOARD = "docs/en/development/plan.md"
PLANS_DIR = "docs/en/development/plans"
REVIEWS_DIR = "docs/en/development/reviews"

# Links that leave a tracked file pointing at what the repository does not hold, each with its
# reason: (the file that links, the path it links, resolved from the repository's root).
LINK_ALLOW_LIST: Mapping[tuple[str, str], str] = {
    ("CLAUDE.md", "home-assessment.md"): (
        "the author's own assessment: private and git-ignored on purpose; the file says so"
    ),
}

# Current documents with no Polish twin, each with its reason (path under docs/en/).
ENGLISH_ONLY_CURRENT: Mapping[str, str] = {
    "testing/reports/unreleased.md": (
        "every test report is English only, the one in work too (the owner, 2026-12-20, DC-D3)"
    ),
}

# Documents outside docs/ that are current too (the maps' text says so: "the other files at the
# top of the repository"). CLAUDE.md and the changelog are not among them.
TOP_LEVEL_CURRENT = ("README.md", "README.pl.md", "CONTRIBUTING.md")

# Entities and repair issues the guide leaves out on purpose, each with its reason. The key is
# the translation's path (entity.<platform>.<key>, issues.<key>). The comfort correction is not
# offered (the owner's decision of 2026-12-08, scope.md), so its entities are not described.
GUIDE_LEFT_OUT: Mapping[str, str] = {
    "entity.binary_sensor.alarm_correction_at_limit": "the comfort correction is not offered",
    "entity.button.reset_comfort_correction": "the comfort correction is not offered",
}

_STATUSES = {
    "current": "current",
    "aktualny": "current",
    "history": "history",
    "historia": "history",
}

# What a current document must not say, per language.
_FORBIDDEN: tuple[tuple[str, str], ...] = (
    ("en", r"before\s+the\s+first\s+release"),
    ("en", r"not\s+released"),
    ("pl", r"przed\s+pierwszym\s+wydaniem"),
    # "niewydane", "nie wydano", "nie jest wydany"; not "włącznie wydane" nor the noun "nie
    # wydanie" ("not the release").
    (
        "pl",
        r"\bnie(?:\s+(?:jest|są|został\w*))?(?:\s+jeszcze)?\s*"
        r"(?:wydano\b|wydan(?:y|a|e|i|o|ych|ymi)\b)",
    ),
)


@dataclass(frozen=True)
class Finding:
    """One thing a check found: the file, the line (1-based) and what is wrong."""

    file: str
    line: int
    message: str
    key: str = ""  # what the finding is about, where a list of known gaps names it

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {self.message}"


def _show(findings: list[Finding]) -> str:
    return "\n".join(str(f) for f in findings)


# ---------------------------------------------------------------------------------------------
# The tree: which files a root holds, and how Markdown is read
# ---------------------------------------------------------------------------------------------


class Tree:
    """The files of a root, as paths relative to it, written with ``/``.

    A real repository (it has ``.git``) holds what git tracks, so a file that exists only on this
    machine cannot make a link pass; a made-up tree holds every file in it.
    """

    def __init__(self, root: Path) -> None:
        self.root = root
        if (root / ".git").exists():
            out = subprocess.run(
                ["git", "-C", str(root), "ls-files", "-z"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
            names = [n for n in out.split("\0") if n and (root / n).is_file()]
        else:
            names = [
                p.relative_to(root).as_posix()
                for p in root.rglob("*")
                if p.is_file() and ".git" not in p.relative_to(root).parts
            ]
        self.files: list[str] = sorted(names)
        self.file_set = set(self.files)
        self.dirs: set[str] = {"."}
        for name in self.files:
            parent = posixpath.dirname(name)
            while parent:
                self.dirs.add(parent)
                parent = posixpath.dirname(parent)
        self._text: dict[str, str] = {}
        self._anchors: dict[str, set[str]] = {}

    def text(self, rel: str) -> str:
        if rel not in self._text:
            self._text[rel] = (self.root / rel).read_text(encoding="utf-8")
        return self._text[rel]

    def exists(self, rel: str) -> bool:
        return rel in self.file_set or rel in self.dirs

    def markdown(self) -> list[str]:
        return [f for f in self.files if f.endswith(".md")]

    def under(self, prefix: str) -> list[str]:
        return [f for f in self.files if f.startswith(prefix.rstrip("/") + "/")]

    def children(self, folder: str) -> list[str]:
        return [f for f in self.under(folder) if "/" not in f[len(folder) + 1 :]]

    def anchors(self, rel: str) -> set[str]:
        """The anchors GitHub gives a Markdown file: heading slugs and explicit ids."""
        if rel not in self._anchors:
            self._anchors[rel] = heading_anchors(self.text(rel))
        return self._anchors[rel]


_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)((?:(?!\n[ \t]*\n).)+?)(?<!`)\1(?!`)", re.DOTALL)
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def _blank(match: re.Match[str]) -> str:
    return re.sub(r"[^\n]", " ", match.group(0))


def mask_fences(text: str) -> str:
    """The text with the lines of fenced code blocks emptied; the line count is kept."""
    out: list[str] = []
    fence = ""
    for line in text.split("\n"):
        m = _FENCE.match(line)
        if not fence:
            if m:
                fence = m.group(1)
                out.append("")
            else:
                out.append(line)
        else:
            out.append("")
            if (
                m is not None
                and m.group(1)[0] == fence[0]
                and len(m.group(1)) >= len(fence)
                and line.strip() == m.group(1)
            ):
                fence = ""
    return "\n".join(out)


def mask_code(text: str) -> str:
    """The text with fenced code, inline code and HTML comments blanked, newlines kept."""
    text = mask_fences(text)
    text = _HTML_COMMENT.sub(_blank, text)
    return _INLINE_CODE.sub(_blank, text)


_INLINE_LINK = re.compile(
    r"""!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*"""
    r"""(<[^>\n]*>|[^()\s]*(?:\([^()\s]*\)[^()\s]*)*)"""
    r"""(?:\s+(?:"[^"]*"|'[^']*'))?\s*\)"""
)
_REFERENCE_DEFINITION = re.compile(r"^ {0,3}\[[^\]\n]+\]:[ \t]*(<[^>\n]*>|\S+)", re.MULTILINE)
_SCHEME = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.\-]*:|//)")


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def link_targets(text: str) -> list[tuple[int, str]]:
    """Every link target of a Markdown text with its line: inline links, images and reference
    definitions. Code is not searched."""
    masked = mask_code(text)
    found: list[tuple[int, str]] = []
    for pattern in (_INLINE_LINK, _REFERENCE_DEFINITION):
        for m in pattern.finditer(masked):
            raw = m.group(1)
            if raw.startswith("<") and raw.endswith(">"):
                raw = raw[1:-1]
            found.append((_line_of(masked, m.start(1)), raw))
    found.sort()
    return found


_ATX = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
_EXPLICIT_ID = re.compile(
    r"""<(?:\w+)\s[^>]*?\bid\s*=\s*["']([^"']+)["']|<a\s[^>]*?\bname\s*=\s*["']([^"']+)["']"""
)


@dataclass(frozen=True)
class Heading:
    line: int
    level: int
    text: str

    @property
    def number(self) -> str:
        """The heading's leading number: "4.1" of "4.1 Monitoring", "7" of "7. Alarms"."""
        m = re.match(r"(\d+(?:\.\d+)*)\.?(?:\s|$)", self.text)
        return m.group(1) if m else ""


def headings(text: str) -> list[Heading]:
    """ATX headings outside code fences."""
    found: list[Heading] = []
    for number, line in enumerate(mask_fences(text).split("\n"), start=1):
        m = _ATX.match(line)
        if m:
            found.append(Heading(number, len(m.group(1)), m.group(2).strip()))
    return found


def slug(heading_text: str) -> str:
    """GitHub's anchor of a heading: lower case, punctuation (emoji, dashes, dots) dropped, spaces
    turned into hyphens; letters of any language stay."""
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading_text)
    t = re.sub(r"<[^>]+>", "", t)
    t = t.replace("`", "")
    t = re.sub(r"(?<!\w)_|_(?!\w)", "", t)
    t = t.lower()
    t = re.sub(r"[^\w\- ]", "", t)
    return t.replace(" ", "-")


def heading_anchors(text: str) -> set[str]:
    anchors: set[str] = set()
    seen: dict[str, int] = {}
    for h in headings(text):
        base = slug(h.text)
        n = seen.get(base, 0)
        seen[base] = n + 1
        anchors.add(base if n == 0 else f"{base}-{n}")
    for m in _EXPLICIT_ID.finditer(mask_fences(text)):
        anchors.add(m.group(1) or m.group(2))
    return anchors


def split_cells(line: str) -> list[str]:
    """The cells of a table row; a ``|`` inside code or escaped stays in its cell."""
    body = line.strip()
    body = (
        body.removeprefix("|").removesuffix("|") if body.endswith("|") else body.removeprefix("|")
    )
    cells: list[str] = []
    cur: list[str] = []
    in_code = False
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body):
            cur.append(body[i : i + 2])
            i += 2
            continue
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    cells.append("".join(cur).strip())
    return cells


_SEPARATOR_ROW = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")


@dataclass(frozen=True)
class Row:
    line: int
    cells: list[str]


@dataclass(frozen=True)
class Table:
    """A table of a Markdown text: its header's line, the header cells and the body rows."""

    line: int
    header: list[str]
    rows: list[Row]


def tables(text: str) -> list[Table]:
    out: list[Table] = []
    block: list[tuple[int, str]] = []

    def flush() -> None:
        if len(block) >= 2 and _SEPARATOR_ROW.match(block[1][1]):
            out.append(
                Table(
                    block[0][0],
                    split_cells(block[0][1]),
                    [Row(n, split_cells(t)) for n, t in block[2:]],
                )
            )
        block.clear()

    for number, line in enumerate(mask_fences(text).split("\n"), start=1):
        if line.lstrip().startswith("|"):
            block.append((number, line))
        else:
            flush()
    flush()
    return out


def first_link(cell: str) -> str | None:
    m = _INLINE_LINK.search(mask_code(cell))
    if not m:
        return None
    raw = m.group(1)
    return raw[1:-1] if raw.startswith("<") and raw.endswith(">") else raw


def resolve(source: str, target: str) -> str | None:
    """A link's path as a path from the root, or None where it leaves the root. ``target`` has no
    scheme and no anchor."""
    if target.startswith("/"):
        joined = target.lstrip("/")
    else:
        joined = posixpath.join(posixpath.dirname(source), target)
    norm = posixpath.normpath(joined)
    if norm == ".." or norm.startswith("../"):
        return None
    return norm


# ---------------------------------------------------------------------------------------------
# Check 1: links and anchors
# ---------------------------------------------------------------------------------------------


def check_links(root: Path) -> list[Finding]:
    tree = Tree(root)
    findings: list[Finding] = []
    for source in tree.markdown():
        for line, raw in link_targets(tree.text(source)):
            path_part, _, anchor = raw.partition("#")
            if not raw or _SCHEME.match(raw):
                continue
            path_part, anchor = unquote(path_part), unquote(anchor)
            target = source if not path_part else resolve(source, path_part)
            if target is None:
                findings.append(Finding(source, line, f"the link '{raw}' leaves the repository"))
                continue
            if (source, target) in LINK_ALLOW_LIST:
                continue
            if not tree.exists(target):
                findings.append(Finding(source, line, f"the link '{raw}' points to no file"))
                continue
            is_markdown = target in tree.file_set and target.endswith(".md")
            if anchor and is_markdown and anchor not in tree.anchors(target):
                findings.append(
                    Finding(
                        source,
                        line,
                        f"the anchor '#{anchor}' of the link '{raw}' matches no heading "
                        f"or id of {target}",
                    )
                )
    return findings


# ---------------------------------------------------------------------------------------------
# The maps (docs/<language>/README.md): their status column
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class MapRow:
    line: int
    target: str  # the document's path from the root, no trailing slash
    status: str  # "current" or "history"


@dataclass(frozen=True)
class DocMap:
    path: str
    line: int  # the line of the documents table's header
    rows: list[MapRow]


def read_map(tree: Tree, lang: str) -> tuple[DocMap | None, list[Finding]]:
    """The map's table of documents: the one whose second column is headed "Status"."""
    path = f"docs/{lang}/README.md"
    if path not in tree.file_set:
        return None, [Finding(path, 1, "the map of the documents is missing")]
    findings: list[Finding] = []
    for table in tables(tree.text(path)):
        if len(table.header) < 2 or table.header[1].strip().lower() != "status":
            continue
        rows: list[MapRow] = []
        for row in table.rows:
            status = _STATUSES.get(row.cells[1].strip().lower()) if len(row.cells) > 1 else None
            if status is None:
                findings.append(
                    Finding(
                        path, row.line, f"unknown status '{row.cells[1:2]}': current or history"
                    )
                )
                continue
            raw = first_link(row.cells[0])
            target = resolve(path, unquote(raw.partition("#")[0])) if raw else None
            if target is None:
                findings.append(
                    Finding(path, row.line, "the row links no document of the repository")
                )
                continue
            rows.append(MapRow(row.line, target, status))
        return DocMap(path, table.line, rows), findings
    return None, [*findings, Finding(path, 1, "no table of documents with a Status column")]


# ---------------------------------------------------------------------------------------------
# Check 2: the Polish twins
# ---------------------------------------------------------------------------------------------


def _compare_headings(en_path: str, en_text: str, pl_path: str, pl_text: str) -> list[Finding]:
    en = headings(en_text)
    pl = headings(pl_text)
    key_en = [(h.level, h.number) for h in en]
    key_pl = [(h.level, h.number) for h in pl]
    findings: list[Finding] = []
    matcher = SequenceMatcher(a=key_en, b=key_pl, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        for h in en[i1:i2]:
            findings.append(
                Finding(
                    en_path,
                    h.line,
                    f"the heading '{'#' * h.level} {h.text}' has no counterpart (same level and "
                    f"number) in {pl_path}",
                )
            )
        for h in pl[j1:j2]:
            findings.append(
                Finding(
                    pl_path,
                    h.line,
                    f"the heading '{'#' * h.level} {h.text}' has no counterpart (same level and "
                    f"number) in {en_path}",
                )
            )
    if len(en) != len(pl) and not findings:  # pragma: no cover - the opcodes cover a count gap
        findings.append(Finding(en_path, 1, f"{len(en)} headings against {len(pl)} in {pl_path}"))
    return findings


def check_twins(root: Path) -> list[Finding]:
    tree = Tree(root)
    en_map, findings = read_map(tree, "en")
    pl_map, pl_findings = read_map(tree, "pl")
    findings = [*findings, *pl_findings]
    if en_map is None:
        return findings
    pl_status = {r.target: r for r in pl_map.rows} if pl_map else {}
    pairs: list[tuple[str, str, str, int]] = [
        ("docs/en/README.md", "docs/pl/README.md", "docs/en/README.md", 1)
    ]
    for row in en_map.rows:
        if row.status != "current":
            continue
        if not row.target.startswith("docs/en/"):
            findings.append(
                Finding(en_map.path, row.line, f"the current {row.target} is not under docs/en/")
            )
            continue
        rel = row.target[len("docs/en/") :]
        if rel in ENGLISH_ONLY_CURRENT:
            continue
        pairs.append((row.target, f"docs/pl/{rel}", en_map.path, row.line))
    for en_path, pl_path, map_path, map_line in pairs:
        if not tree.exists(en_path):
            continue  # check 1 and 3 name a link to nothing
        if not tree.exists(pl_path):
            findings.append(
                Finding(
                    map_path,
                    map_line,
                    f"the current document {en_path} has no Polish twin at {pl_path}",
                )
            )
            continue
        twin_row = pl_status.get(pl_path)
        if twin_row is not None and twin_row.status != "current":
            findings.append(
                Finding(
                    pl_map.path if pl_map else map_path,
                    twin_row.line,
                    f"the Polish map calls {pl_path} history while the English map calls "
                    f"{en_path} current",
                )
            )
        if en_path.endswith(".md") and pl_path.endswith(".md"):
            findings.extend(
                _compare_headings(en_path, tree.text(en_path), pl_path, tree.text(pl_path))
            )
    return findings


# ---------------------------------------------------------------------------------------------
# Check 3: the map, the board and the reviews' index list everything
# ---------------------------------------------------------------------------------------------


def check_map_lists_every_document(root: Path) -> list[Finding]:
    tree = Tree(root)
    findings: list[Finding] = []
    for lang in LANGUAGES:
        doc_map, problems = read_map(tree, lang)
        findings.extend(problems)
        if doc_map is None:
            continue
        listed = {r.target for r in doc_map.rows}
        for doc in tree.under(f"docs/{lang}"):
            if doc == doc_map.path:
                continue
            covered = any(doc == t or (t in tree.dirs and doc.startswith(t + "/")) for t in listed)
            if not covered:
                findings.append(
                    Finding(doc_map.path, doc_map.line, f"{doc} is not listed in the map")
                )
    return findings


def _row_links(source: str, line_text: str) -> set[str]:
    """The files a table row links, anchors dropped."""
    found: set[str] = set()
    masked = mask_code(line_text)
    for m in _INLINE_LINK.finditer(masked):
        raw = m.group(1)
        if _SCHEME.match(raw):
            continue
        target = resolve(source, unquote(raw.partition("#")[0]))
        if target is not None:
            found.add(target)
    return found


def check_board_rows(root: Path) -> list[Finding]:
    """The board links every file of the plans' folder in exactly one table row."""
    tree = Tree(root)
    if BOARD not in tree.file_set:
        return [Finding(BOARD, 1, "the board is missing")]
    rows_of: dict[str, list[int]] = {}
    for table in tables(tree.text(BOARD)):
        for row in table.rows:
            line_text = tree.text(BOARD).split("\n")[row.line - 1]
            for target in _row_links(BOARD, line_text):
                rows_of.setdefault(target, []).append(row.line)
    findings: list[Finding] = []
    for plan in tree.children(PLANS_DIR):
        lines = rows_of.get(plan, [])
        if not lines:
            findings.append(Finding(BOARD, 1, f"{plan} has no row on the board"))
        elif len(lines) > 1:
            findings.append(
                Finding(
                    BOARD,
                    lines[1],
                    f"{plan} has {len(lines)} rows on the board (lines "
                    f"{', '.join(map(str, lines))}): one",
                )
            )
    return findings


def check_reviews_index(root: Path) -> list[Finding]:
    tree = Tree(root)
    index = f"{REVIEWS_DIR}/README.md"
    if index not in tree.file_set:
        return [Finding(index, 1, "the reviews' index is missing")]
    listed: set[str] = set()
    lines = tree.text(index).split("\n")
    for table in tables(tree.text(index)):
        for row in table.rows:
            listed |= _row_links(index, lines[row.line - 1])
    return [
        Finding(index, 1, f"{review} is not listed in the reviews' index")
        for review in tree.children(REVIEWS_DIR)
        if review != index and review not in listed
    ]


# ---------------------------------------------------------------------------------------------
# Check 4: the guide names every entity and repair issue
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Name:
    key: str  # the translation's path
    kind: str  # "entity" or "repair issue"
    text: str
    line: int  # its line in the translation file


def translation_names(raw: str) -> list[Name]:
    """The names of the entities and the titles of the repair issues, with their lines."""
    data = json.loads(raw)
    lines = raw.split("\n")

    def line_of(field: str, value: str) -> int:
        needle = f'"{field}": {json.dumps(value, ensure_ascii=False)}'
        for number, line in enumerate(lines, start=1):
            if line.strip().startswith(needle):
                return number
        return 1

    names: list[Name] = []
    for platform, items in data.get("entity", {}).items():
        for key, body in items.items():
            if isinstance(body, dict) and isinstance(body.get("name"), str):
                names.append(
                    Name(
                        f"entity.{platform}.{key}",
                        "entity",
                        body["name"],
                        line_of("name", body["name"]),
                    )
                )
    for key, body in data.get("issues", {}).items():
        if isinstance(body, dict) and isinstance(body.get("title"), str):
            names.append(
                Name(
                    f"issues.{key}",
                    "repair issue",
                    body["title"],
                    line_of("title", body["title"]),
                )
            )
    return names


_PLACEHOLDER = re.compile(r"(\{[A-Za-z_0-9]+\})")
# What may follow a name in a cell or a bold span: italic marks (*hidden*) and a note in
# parentheses ((3 variants)).
_NAME_TAIL = r"(?:\s+\*[^*]+\*|\s+\([^)]*\))*"


_QUOTES = str.maketrans({"“": '"', "”": '"', "„": '"', "‟": '"', "‘": "'", "’": "'"})  # noqa: RUF001
_VARIANTS_NOTE = r"\s+\([^)]*(?:variants?|wariant\w*)[^)]*\)"


def straight(text: str) -> str:
    """Typographic quotes as plain ones: the translations use one kind, the guide may use the
    other."""
    return text.translate(_QUOTES)


def _regex_of(name: str) -> str:
    return "".join(
        ".+?" if _PLACEHOLDER.fullmatch(part) else re.escape(part)
        for part in _PLACEHOLDER.split(name)
        if part
    )


def name_pattern(name: str, *, title: bool = False) -> re.Pattern[str]:
    """A name as the guide may write it: whole, or one of a list separated by commas, a title's
    placeholders matching any words. A repair title of the form "Base: what happened" that has
    variants may also stand as its base with a note that says so: "Base (3 variants)"."""
    name = straight(name)
    alternatives = [f"{_regex_of(name)}{_NAME_TAIL}"]
    if title and ": " in name:
        alternatives.append(f"{_regex_of(name.split(': ', 1)[0])}{_VARIANTS_NOTE}{_NAME_TAIL}")
    return re.compile(rf"(?:^|, )(?:{'|'.join(alternatives)})(?:$|, )")


_BOLD = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)


def _marked_names(text: str, lang: str) -> list[str]:
    """The spans the guide uses to name things. English: every bold span and every table's first
    cell. Polish bends names in running text, so only the first cells of the tables of the
    alarms (7) and the entities (9) are read, where the names stand unbent."""
    spans: list[str] = []
    if lang == "en":
        spans.extend(" ".join(m.group(1).split()) for m in _BOLD.finditer(mask_code(text)))
        for table in tables(text):
            spans.extend(r.cells[0] for r in table.rows if r.cells)
        return spans
    all_headings = headings(text)
    for table in tables(text):
        section = ""
        for h in all_headings:
            if h.line > table.line:
                break
            if h.level == 2:
                section = h.number
        if section in {"7", "9"}:
            spans.extend(r.cells[0] for r in table.rows if r.cells)
    return spans


def check_guide_names(root: Path, left_out: Mapping[str, str] = GUIDE_LEFT_OUT) -> list[Finding]:
    tree = Tree(root)
    findings: list[Finding] = []
    for lang in LANGUAGES:
        guide = f"docs/{lang}/user-guide/user-guide.md"
        translation = f"{TRANSLATIONS}/{lang}.json"
        if guide not in tree.file_set or translation not in tree.file_set:
            findings.append(Finding(guide, 1, f"the guide or {translation} is missing"))
            continue
        spans = _marked_names(tree.text(guide), lang)
        for name in translation_names(tree.text(translation)):
            if name.key in left_out:
                continue
            pattern = name_pattern(name.text, title=name.kind == "repair issue")
            if not any(pattern.search(straight(span)) for span in spans):
                where = (
                    "in bold or as a table's first cell"
                    if lang == "en"
                    else ("as the first cell of a table of sections 7 or 9")
                )
                findings.append(
                    Finding(
                        translation,
                        name.line,
                        f"the {name.kind} '{name.text}' ({name.key}) is not named {where} in "
                        f"{guide}",
                        name.key,
                    )
                )
    return findings


# ---------------------------------------------------------------------------------------------
# Check 5: what a current document must not say
# ---------------------------------------------------------------------------------------------


def current_documents(tree: Tree) -> list[str]:
    """The files the maps call current, their Polish twins, the maps and the top-level documents."""
    docs: set[str] = set()
    for lang in LANGUAGES:
        doc_map, _ = read_map(tree, lang)
        if doc_map is None:
            continue
        docs.add(doc_map.path)
        docs.update(r.target for r in doc_map.rows if r.status == "current")
    docs.update(f for f in TOP_LEVEL_CURRENT if f in tree.file_set)
    return sorted(d for d in docs if d in tree.file_set)


def check_forbidden_phrases(root: Path) -> list[Finding]:
    """No current document says "before the first release" or "not released", nor the Polish. A
    table cell that holds only such a phrase is a label (a board's "Release" column), not a
    sentence."""
    tree = Tree(root)
    findings: list[Finding] = []
    for doc in current_documents(tree):
        text = tree.text(doc)
        lines = text.split("\n")
        for _lang, phrase in _FORBIDDEN:
            for m in re.finditer(phrase, text, re.IGNORECASE):
                number = _line_of(text, m.start())
                said = " ".join(m.group(0).split())
                line_text = lines[number - 1]
                if line_text.lstrip().startswith("|") and any(
                    " ".join(cell.split()).lower() == said.lower()
                    for cell in split_cells(line_text)
                ):
                    continue
                findings.append(
                    Finding(
                        doc,
                        number,
                        f"a current document says '{said}': it is released",
                        said.lower(),
                    )
                )
    return findings


# ---------------------------------------------------------------------------------------------
# DC5.1: the checks on the real repository
# ---------------------------------------------------------------------------------------------

# A real finding the documents still hold is listed here with what is wrong, not hidden, and the
# check does not weaken: it still fails on every other finding, and it fails on a gap listed here
# that is gone (so the entry goes the day the document is put right). Key: (file, finding's key).
KNOWN_GAPS: Mapping[tuple[str, str], str] = {
    **{
        (f"{TRANSLATIONS}/{lang}.json", key): reason
        for lang in LANGUAGES
        for key, reason in {
            "issues.control_latched_relay_heating_off_ignored": (
                'the guide names the "off" and the "on" titles in one row'
            ),
            "issues.control_latched_relay_heating_on_ignored": (
                'the guide names the "off" and the "on" titles in one row'
            ),
            "issues.curve_too_low": "the guide does not name this repair issue",
            "issues.room_short_at_limit": "the guide does not name this repair issue",
            "issues.outdoor_lost_average_24h": (
                "the guide names the three outdoor-temperature titles in one row"
            ),
            "issues.outdoor_lost_cold_day": (
                "the guide names the three outdoor-temperature titles in one row"
            ),
        }.items()
    },
    ("docs/en/development/plan.md", "before the first release"): (
        "the closing note names the history's old section 'before the first release'"
    ),
    ("docs/pl/development/plan.md", "przed pierwszym wydaniem"): "the same note, in Polish",
    ("docs/pl/specification/scope.md", "nie wydany"): (
        "'I14.18, nigdy nie wydany' (never released), a history reference in a current document"
    ),
}


def _assert_none(findings: list[Finding]) -> None:
    """No finding that is not a known gap, and no known gap that is no longer found."""
    unknown = [f for f in findings if (f.file, f.key) not in KNOWN_GAPS]
    assert not unknown, "\n" + _show(unknown)


def _assert_known_gaps_are_real(findings: list[Finding], scope: set[str]) -> None:
    found = {(f.file, f.key) for f in findings}
    stale = sorted(g for g in KNOWN_GAPS if g[0] in scope and g not in found)
    assert not stale, f"documents are put right, drop these from KNOWN_GAPS: {stale}"


def test_every_internal_link_and_anchor_resolves() -> None:
    _assert_none(check_links(REPO))


def test_every_current_document_has_its_polish_twin_with_the_same_headings() -> None:
    _assert_none(check_twins(REPO))


def test_the_map_lists_every_document() -> None:
    _assert_none(check_map_lists_every_document(REPO))


def test_the_board_has_one_row_for_every_plan() -> None:
    _assert_none(check_board_rows(REPO))


def test_the_reviews_index_lists_every_review() -> None:
    _assert_none(check_reviews_index(REPO))


def test_the_guide_names_every_entity_and_repair_issue() -> None:
    findings = check_guide_names(REPO)
    _assert_none(findings)
    _assert_known_gaps_are_real(findings, {f"{TRANSLATIONS}/{lang}.json" for lang in LANGUAGES})


def test_no_current_document_says_it_is_not_released() -> None:
    findings = check_forbidden_phrases(REPO)
    _assert_none(findings)
    tree = Tree(REPO)
    _assert_known_gaps_are_real(findings, set(current_documents(tree)))


def test_the_checks_read_the_real_repository_and_do_not_pass_for_want_of_input() -> None:
    tree = Tree(REPO)
    assert len(tree.markdown()) > 80
    assert sum(len(link_targets(tree.text(f))) for f in tree.markdown()) > 500
    for lang in LANGUAGES:
        doc_map, problems = read_map(tree, lang)
        assert not problems
        assert doc_map is not None
        assert len([r for r in doc_map.rows if r.status == "current"]) >= 8
        assert len(translation_names(tree.text(f"{TRANSLATIONS}/{lang}.json"))) > 100
    assert "docs/en/user-guide/user-guide.md" in current_documents(tree)
    assert "docs/pl/user-guide/user-guide.md" in current_documents(tree)
    assert len(tree.children(PLANS_DIR)) > 40
    assert len(tree.children(REVIEWS_DIR)) > 3


def test_the_private_assessment_is_the_one_link_to_a_file_the_repository_does_not_hold() -> None:
    assert set(LINK_ALLOW_LIST) == {("CLAUDE.md", "home-assessment.md")}
    assert not (Tree(REPO).exists("home-assessment.md"))


# ---------------------------------------------------------------------------------------------
# DC5.2: each check on a made-up tree that holds the fault it looks for
# ---------------------------------------------------------------------------------------------

EN_MAP = "docs/en/README.md"
PL_MAP = "docs/pl/README.md"
GUIDE_EN = "docs/en/user-guide/user-guide.md"
GUIDE_PL = "docs/pl/user-guide/user-guide.md"
BOARD_PL = "docs/pl/development/plan.md"
EN_JSON = f"{TRANSLATIONS}/en.json"
PL_JSON = f"{TRANSLATIONS}/pl.json"
PLAN_A = f"{PLANS_DIR}/plan-a.md"
PLAN_C = f"{PLANS_DIR}/plan-c.md"
REVIEW_1 = f"{REVIEWS_DIR}/review-1.md"
REVIEW_2 = f"{REVIEWS_DIR}/review-2.md"
REVIEWS_INDEX = f"{REVIEWS_DIR}/README.md"

_FILES: dict[str, str] = {
    EN_MAP: """# Documentation

## The documents

| Document | Status | Polish |
|---|---|---|
| [User guide](user-guide/user-guide.md) | current | [yes](../pl/user-guide/user-guide.md) |
| [Development plan](development/plan.md) | current | [yes](../pl/development/plan.md) |
| [Release plans](development/plans/) | history | no |
| [Code reviews](development/reviews/) | history | no |
""",
    PL_MAP: """# Dokumentacja

## Dokumenty

| Dokument | Status | Wersja angielska |
|---|---|---|
| [Przewodnik](user-guide/user-guide.md) | aktualny | [tak](../en/user-guide/user-guide.md) |
| [Plan rozwoju](development/plan.md) | aktualny | [tak](../en/development/plan.md) |
| [Plany wydań](../en/development/plans/) | historia | tylko po angielsku |
""",
    GUIDE_EN: """# User guide

## 1. Start

See [the alarms](#7-alarms) and [the plan](../development/plan.md).

## 7. Alarms

| Alarm | Meaning |
|---|---|
| Water pressure low | too low |

| Repair issue | Meaning and what to do |
|---|---|
| Circuit … has no rooms | no room is on it |

## 9. Entities

| Entity | What it shows |
|---|---|
| Diagnosis | a verdict |
""",
    GUIDE_PL: """# Przewodnik

## 1. Start

Zobacz [alarmy](#7-alarmy) i [plan](../development/plan.md).

## 7. Alarmy

| Alarm | Znaczenie |
|---|---|
| Niskie ciśnienie wody | za niskie |

| Zgłoszenie | Znaczenie i co robić |
|---|---|
| Obwód … nie ma pokoi | żaden pokój nie jest na nim |

## 9. Encje

| Encja | Co pokazuje |
|---|---|
| Diagnoza | werdykt |
""",
    "docs/en/development/plan.md": """# Development plan

## In work

| Code | What | Plan |
|---|---|---|
| A | the first | [`plan-a.md`](plans/plan-a.md) |
| B | the second | [`plan-b.md`](plans/plan-b.md) |
""",
    BOARD_PL: """# Plan rozwoju

## W pracy

| Kod | Co | Plan |
|---|---|---|
| A | pierwszy | [`plan-a.md`](../../en/development/plans/plan-a.md) |
| B | drugi | [`plan-b.md`](../../en/development/plans/plan-b.md) |
""",
    PLAN_A: "# Plan A\n",
    f"{PLANS_DIR}/plan-b.md": "# Plan B\n",
    REVIEWS_INDEX: """# Code reviews

| Date | Review |
|---|---|
| 2026-01-01 | [`review-1.md`](review-1.md) |
""",
    REVIEW_1: "# Review 1\n",
    EN_JSON: json.dumps(
        {
            "entity": {
                "sensor": {"diagnosis": {"name": "Diagnosis"}},
                "binary_sensor": {"pressure_low": {"name": "Water pressure low"}},
            },
            "issues": {"circuit_empty": {"title": "Circuit {circuit} has no rooms"}},
        },
        indent=2,
        ensure_ascii=False,
    ),
    PL_JSON: json.dumps(
        {
            "entity": {
                "sensor": {"diagnosis": {"name": "Diagnoza"}},
                "binary_sensor": {"pressure_low": {"name": "Niskie ciśnienie wody"}},
            },
            "issues": {"circuit_empty": {"title": "Obwód {circuit} nie ma pokoi"}},
        },
        indent=2,
        ensure_ascii=False,
    ),
}

_ALL_CHECKS = [
    check_links,
    check_twins,
    check_map_lists_every_document,
    check_board_rows,
    check_reviews_index,
    check_guide_names,
    check_forbidden_phrases,
]


def put(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def edit(root: Path, rel: str, old: str, new: str) -> None:
    text = (root / rel).read_text(encoding="utf-8")
    assert old in text, f"{old!r} is not in {rel}"
    (root / rel).write_text(text.replace(old, new, 1), encoding="utf-8")


def line_of(root: Path, rel: str, needle: str) -> int:
    for number, line in enumerate((root / rel).read_text(encoding="utf-8").split("\n"), start=1):
        if needle in line:
            return number
    raise AssertionError(f"{needle!r} is not in {rel}")


def build(tmp_path: Path) -> Path:
    for rel, text in _FILES.items():
        put(tmp_path, rel, text)
    return tmp_path


def _where(findings: list[Finding]) -> list[tuple[str, int]]:
    return [(f.file, f.line) for f in findings]


def _only(findings: list[Finding]) -> Finding:
    assert len(findings) == 1, "\n" + _show(findings)
    finding = findings[0]
    assert str(finding).startswith(f"{finding.file}:{finding.line}: ")
    return finding


@pytest.mark.parametrize("check", _ALL_CHECKS, ids=lambda c: c.__name__)
def test_the_made_up_good_tree_passes_every_check(
    tmp_path: Path, check: Callable[[Path], list[Finding]]
) -> None:
    assert check(build(tmp_path)) == []


# --- check 1: links and anchors ---------------------------------------------------------------


def test_a_link_to_no_file_fails_with_its_file_and_line(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, GUIDE_EN, "## 7. Alarms", "A [broken](gone.md) link.\n\n## 7. Alarms")
    finding = _only(check_links(root))
    assert (finding.file, finding.line) == (GUIDE_EN, line_of(root, GUIDE_EN, "broken"))
    assert "gone.md" in finding.message


def test_a_link_to_a_folder_with_files_resolves_and_an_empty_one_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(
        root,
        GUIDE_EN,
        "## 7. Alarms",
        "[plans](../development/plans/) [no](../nothing/)\n\n## 7. Alarms",
    )
    finding = _only(check_links(root))
    assert "../nothing/" in finding.message


def test_an_anchor_to_no_heading_fails_in_the_same_file_and_in_another(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(
        root,
        GUIDE_EN,
        "## 7. Alarms",
        "[a](#no-such) [b](../development/plan.md#no-such-either) "
        "[c](../development/plan.md#in-work)\n\n## 7. Alarms",
    )
    findings = check_links(root)
    line = line_of(root, GUIDE_EN, "no-such")
    assert _where(findings) == [(GUIDE_EN, line), (GUIDE_EN, line)]
    assert "#no-such" in findings[0].message
    assert "#no-such-either" in findings[1].message


def test_anchors_with_polish_letters_resolve_as_written_and_percent_encoded(
    tmp_path: Path,
) -> None:
    root = build(tmp_path)
    edit(
        root,
        GUIDE_PL,
        "## 7. Alarmy",
        "### Ściąga: łódź i żaba\n\n[a](#ściąga-łódź-i-żaba) "
        "[b](#%C5%9Bci%C4%85ga-%C5%82%C3%B3d%C5%BA-i-%C5%BCaba) [c](#sciaga-lodz-i-zaba)"
        "\n\n## 7. Alarmy",
    )
    finding = _only(check_links(root))
    assert (finding.file, finding.line) == (GUIDE_PL, line_of(root, GUIDE_PL, "[c]"))
    assert "#sciaga-lodz-i-zaba" in finding.message


def test_anchors_of_repeated_headings_and_explicit_ids(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(
        root,
        GUIDE_EN,
        "## 7. Alarms",
        '## Same\n\n## Same\n\n<a id="my-id"></a>\n\n'
        "[ok](#same) [ok](#same-1) [ok](#my-id) [bad](#same-2)\n\n## 7. Alarms",
    )
    finding = _only(check_links(root))
    assert "#same-2" in finding.message


def test_a_heading_with_emoji_dash_and_code_gets_githubs_anchor() -> None:
    assert slug("7. Alarms and repair issues") == "7-alarms-and-repair-issues"
    assert slug("🔒 Step — the `core` part") == "-step--the-core-part"
    assert slug("Ściąga: łódź i żaba") == "ściąga-łódź-i-żaba"
    assert slug("A [link](x.md) and _emphasis_") == "a-link-and-emphasis"


def test_code_fences_inline_code_and_comments_are_not_links_or_headings(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(
        root,
        GUIDE_EN,
        "## 7. Alarms",
        "```\n[x](gone.md)\n# Not a heading\n```\n\n"
        "Inline `[y](gone.md)` and ``[z](gone.md)`` and <!-- [w](gone.md) --> are not links.\n\n"
        "[to the fenced one](#not-a-heading)\n\n## 7. Alarms",
    )
    finding = _only(check_links(root))
    assert "#not-a-heading" in finding.message


def test_a_reference_style_definition_is_a_link(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(
        root,
        GUIDE_EN,
        "## 7. Alarms",
        '[good]: ../development/plan.md\n[ref]: gone.md "Title"\n\n## 7. Alarms',
    )
    finding = _only(check_links(root))
    assert (finding.file, finding.line) == (GUIDE_EN, line_of(root, GUIDE_EN, "[ref]:"))


def test_a_link_text_wrapped_over_lines_is_still_read(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, GUIDE_EN, "## 7. Alarms", "A [long\ntext](gone.md) here.\n\n## 7. Alarms")
    finding = _only(check_links(root))
    assert (finding.file, finding.line) == (GUIDE_EN, line_of(root, GUIDE_EN, "text](gone.md)"))


def test_web_and_mail_links_are_not_followed(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(
        root,
        GUIDE_EN,
        "## 7. Alarms",
        "[a](https://example.invalid/x#y) [b](mailto:someone@example.invalid) "
        "[c](http://example.invalid)\n\n## 7. Alarms",
    )
    assert check_links(root) == []


def test_the_private_assessment_link_passes_only_from_claude_md(tmp_path: Path) -> None:
    root = build(tmp_path)
    put(root, "CLAUDE.md", "# Rules\n\n[private](home-assessment.md)\n")
    assert check_links(root) == []
    put(root, "CLAUDE.md", "# Rules\n\n[private](home-assessment.md) [other](missing.md)\n")
    assert "missing.md" in _only(check_links(root)).message
    put(root, "CLAUDE.md", "# Rules\n")
    edit(root, GUIDE_EN, "## 7. Alarms", "[p](../../../home-assessment.md)\n\n## 7. Alarms")
    assert "home-assessment.md" in _only(check_links(root)).message


def test_a_link_out_of_the_repository_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, GUIDE_EN, "## 7. Alarms", "[up](../../../../outside.md)\n\n## 7. Alarms")
    assert "leaves the repository" in _only(check_links(root)).message


def test_a_link_to_a_file_only_this_machine_holds_fails_in_a_git_tree(tmp_path: Path) -> None:
    root = build(tmp_path)
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    put(root, "untracked.md", "# Only here\n")
    edit(root, GUIDE_EN, "## 7. Alarms", "[u](../../../untracked.md)\n\n## 7. Alarms")
    subprocess.run(["git", "-C", str(root), "add", GUIDE_EN], check=True)
    assert "untracked.md" in _only(check_links(root)).message


# --- check 2: the Polish twins ----------------------------------------------------------------


def test_a_current_document_with_no_twin_fails_at_its_map_row(tmp_path: Path) -> None:
    root = build(tmp_path)
    put(root, "docs/en/extra.md", "# Extra\n")
    edit(
        root, EN_MAP, "| [Release plans]", "| [Extra](extra.md) | current | no |\n| [Release plans]"
    )
    finding = _only(check_twins(root))
    assert (finding.file, finding.line) == (EN_MAP, line_of(root, EN_MAP, "[Extra]"))
    assert "docs/pl/extra.md" in finding.message


def test_only_the_listed_english_only_document_may_lack_a_twin(tmp_path: Path) -> None:
    root = build(tmp_path)
    put(root, "docs/en/testing/reports/unreleased.md", "# In work\n")
    edit(
        root,
        EN_MAP,
        "| [Release plans]",
        "| [In work](testing/reports/unreleased.md) | current | no |\n| [Release plans]",
    )
    assert check_twins(root) == []
    put(root, "docs/en/testing/reports/other.md", "# Other\n")
    edit(
        root,
        EN_MAP,
        "| [Release plans]",
        "| [Other](testing/reports/other.md) | current | no |\n| [Release plans]",
    )
    assert "docs/pl/testing/reports/other.md" in _only(check_twins(root)).message


def test_which_documents_are_current_is_read_from_the_map_not_from_the_folder(
    tmp_path: Path,
) -> None:
    root = build(tmp_path)
    (root / GUIDE_PL).unlink()
    edit(root, EN_MAP, "user-guide.md) | current |", "user-guide.md) | history |")
    edit(
        root,
        PL_MAP,
        "| [Przewodnik](user-guide/user-guide.md) | aktualny |"
        " [tak](../en/user-guide/user-guide.md) |\n",
        "",
    )
    assert check_twins(root) == []


def test_a_twin_with_a_heading_missing_fails_at_the_english_heading(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, GUIDE_PL, "## 9. Encje\n\n", "")
    finding = _only(check_twins(root))
    assert (finding.file, finding.line) == (GUIDE_EN, line_of(root, GUIDE_EN, "## 9. Entities"))
    assert GUIDE_PL in finding.message


def test_a_heading_only_the_twin_has_fails_at_the_twins_line(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, GUIDE_PL, "## 9. Encje", "### 7.1 Dodatek\n\n## 9. Encje")
    finding = _only(check_twins(root))
    assert (finding.file, finding.line) == (GUIDE_PL, line_of(root, GUIDE_PL, "### 7.1 Dodatek"))
    assert GUIDE_EN in finding.message


def test_a_twin_heading_of_another_level_or_number_fails_both_ways(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, GUIDE_PL, "## 9. Encje", "### 9. Encje")
    assert _where(check_twins(root)) == [
        (GUIDE_EN, line_of(root, GUIDE_EN, "## 9. Entities")),
        (GUIDE_PL, line_of(root, GUIDE_PL, "### 9. Encje")),
    ]
    edit(root, GUIDE_PL, "### 9. Encje", "## 8. Encje")
    assert _where(check_twins(root)) == [
        (GUIDE_EN, line_of(root, GUIDE_EN, "## 9. Entities")),
        (GUIDE_PL, line_of(root, GUIDE_PL, "## 8. Encje")),
    ]


def test_a_heading_inside_a_code_fence_is_not_counted(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, GUIDE_EN, "## 9. Entities", "```\n# a comment\n```\n\n## 9. Entities")
    assert check_twins(root) == []


def test_a_map_row_with_an_unknown_status_or_no_link_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, EN_MAP, "user-guide.md) | current |", "user-guide.md) | curent |")
    finding = _only(check_twins(root))
    assert (finding.file, finding.line) == (EN_MAP, line_of(root, EN_MAP, "curent"))
    root2 = build(tmp_path / "second")
    edit(root2, EN_MAP, "| [Release plans](development/plans/) |", "| Release plans |")
    assert "links no document" in _only(check_twins(root2)).message


def test_the_polish_map_calling_a_twin_history_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(
        root,
        PL_MAP,
        "| [Przewodnik](user-guide/user-guide.md) | aktualny",
        "| [Przewodnik](user-guide/user-guide.md) | historia",
    )
    finding = _only(check_twins(root))
    assert (finding.file, finding.line) == (PL_MAP, line_of(root, PL_MAP, "Przewodnik"))


def test_the_maps_own_headings_must_match_too(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, PL_MAP, "## Dokumenty\n\n", "")
    finding = _only(check_twins(root))
    assert (finding.file, finding.line) == (EN_MAP, line_of(root, EN_MAP, "## The documents"))


def test_a_missing_map_fails_instead_of_passing_for_want_of_input(tmp_path: Path) -> None:
    root = build(tmp_path)
    (root / EN_MAP).unlink()
    findings = check_twins(root)
    assert findings
    assert findings[0].file == EN_MAP


# --- check 3: the map, the board, the reviews' index -------------------------------------------


def test_a_document_the_map_does_not_list_fails_in_each_language(tmp_path: Path) -> None:
    root = build(tmp_path)
    put(root, "docs/en/stray.md", "# Stray\n")
    put(root, "docs/pl/zabłąkany.md", "# Zabłąkany\n")
    findings = check_map_lists_every_document(root)
    assert _where(findings) == [
        (EN_MAP, line_of(root, EN_MAP, "| Document |")),
        (PL_MAP, line_of(root, PL_MAP, "| Dokument |")),
    ]
    assert "docs/en/stray.md" in findings[0].message
    assert "docs/pl/zabłąkany.md" in findings[1].message


def test_a_file_in_a_listed_folder_is_listed_with_it_but_not_one_beside_it(
    tmp_path: Path,
) -> None:
    root = build(tmp_path)
    put(root, f"{PLANS_DIR}/plan-new.md", "# New\n")
    assert check_map_lists_every_document(root) == []
    put(root, "docs/en/development/plans-extra/x.md", "# X\n")
    assert "plans-extra/x.md" in _only(check_map_lists_every_document(root)).message


def test_a_plan_not_on_the_board_fails_naming_the_plan(tmp_path: Path) -> None:
    root = build(tmp_path)
    put(root, PLAN_C, "# Plan C\n")
    finding = _only(check_board_rows(root))
    assert finding.file == "docs/en/development/plan.md"
    assert PLAN_C in finding.message


def test_a_plan_in_two_rows_fails_at_the_second_row(tmp_path: Path) -> None:
    root = build(tmp_path)
    board = "docs/en/development/plan.md"
    edit(
        root,
        board,
        "| B | the second",
        "| A2 | again | [`plan-a.md`](plans/plan-a.md#x) |\n| B | the second",
    )
    finding = _only(check_board_rows(root))
    assert (finding.file, finding.line) == (board, line_of(root, board, "| A2 |"))
    assert PLAN_A in finding.message
    assert "2 rows" in finding.message


def test_a_plan_named_only_in_prose_or_twice_in_one_row_is_counted_as_it_stands(
    tmp_path: Path,
) -> None:
    root = build(tmp_path)
    board = "docs/en/development/plan.md"
    put(root, PLAN_C, "# Plan C\n")
    edit(
        root,
        board,
        "## In work",
        "Also see [`plan-c.md`](plans/plan-c.md) in the text.\n\n## In work",
    )
    assert PLAN_C in _only(check_board_rows(root)).message
    edit(
        root,
        board,
        "| B | the second",
        "| C | third | [`plan-c.md`](plans/plan-c.md) and [again](plans/plan-c.md#x) |\n"
        "| B | the second",
    )
    assert check_board_rows(root) == []


def test_a_missing_board_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    (root / "docs/en/development/plan.md").unlink()
    assert "board is missing" in _only(check_board_rows(root)).message


def test_a_review_the_index_does_not_list_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    put(root, REVIEW_2, "# Review 2\n")
    edit(
        root,
        REVIEWS_INDEX,
        "# Code reviews",
        "# Code reviews\n\nSee also [`review-2.md`](review-2.md).",
    )
    finding = _only(check_reviews_index(root))
    assert finding.file == REVIEWS_INDEX
    assert REVIEW_2 in finding.message


# --- check 4: the guide names every entity and repair issue -----------------------------------


def _json_line(root: Path, rel: str, needle: str) -> int:
    return line_of(root, rel, needle)


def test_an_entity_named_only_inside_another_name_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, GUIDE_EN, "| Diagnosis | a verdict |", "| Boiler Diagnosis | a verdict |")
    finding = _only(check_guide_names(root))
    assert (finding.file, finding.line) == (
        EN_JSON,
        _json_line(root, EN_JSON, '"name": "Diagnosis"'),
    )
    assert "'Diagnosis'" in finding.message
    assert GUIDE_EN in finding.message


def test_an_entity_named_only_in_a_sentence_fails_and_in_bold_passes(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(
        root,
        GUIDE_EN,
        "| Diagnosis | a verdict |",
        "| Boiler Diagnosis | a verdict |\n\nThe Diagnosis tells all.",
    )
    assert "'Diagnosis'" in _only(check_guide_names(root)).message
    edit(root, GUIDE_EN, "The Diagnosis tells all.", "The **Diagnosis** tells all.")
    assert check_guide_names(root) == []


def test_a_repair_title_with_a_placeholder_must_stand_whole_around_it(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, GUIDE_EN, "| Circuit … has no rooms |", "| Circuit has no rooms |")
    finding = _only(check_guide_names(root))
    assert (finding.file, finding.line) == (
        EN_JSON,
        _json_line(root, EN_JSON, '"title": "Circuit {circuit} has no rooms"'),
    )
    assert "Circuit {circuit} has no rooms" in finding.message
    edit(root, GUIDE_EN, "| Circuit has no rooms |", "| Circuit 2 has no rooms |")
    assert check_guide_names(root) == []


def test_a_repair_title_in_a_sentence_only_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(
        root,
        GUIDE_EN,
        "| Circuit … has no rooms | no room is on it |",
        "| Something else | Circuit 3 has no rooms, it says. |",
    )
    assert "has no rooms" in _only(check_guide_names(root)).message


def test_a_name_may_stand_in_a_list_with_marks_and_a_note(tmp_path: Path) -> None:
    pattern = name_pattern("Diagnosis")
    assert pattern.search("Diagnosis")
    assert pattern.search("Diagnosis *hidden*")
    assert pattern.search("Signals, Diagnosis *hidden*")
    assert pattern.search("Diagnosis (24 h), Signals")
    assert not pattern.search("Boiler Diagnosis")
    assert not pattern.search("Diagnosis and more")
    assert not pattern.search("diagnosis")
    assert name_pattern("Zone {zone} is cold").search("Zone … is cold")
    assert not name_pattern("Zone {zone} is cold").search("Zone is cold")


def test_a_repair_title_with_variants_may_stand_as_its_base_with_a_note_that_says_so() -> None:
    title = "The relay failed: the house is cold"
    assert name_pattern(title, title=True).search("The relay failed (2 variants)")
    assert name_pattern(title, title=True).search("The relay failed (dwa warianty)")
    assert not name_pattern(title, title=True).search("The relay failed")
    assert not name_pattern(title, title=True).search("The relay failed (hot water)")
    assert not name_pattern(title).search("The relay failed (2 variants)")


def test_typographic_quotes_equal_plain_ones(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, EN_JSON, "Water pressure low", "Water “pressure” low")
    assert "pressure" in _only(check_guide_names(root)).message
    edit(root, GUIDE_EN, "| Water pressure low |", '| Water "pressure" low |')
    assert check_guide_names(root) == []


def test_polish_names_are_searched_only_in_the_tables_of_the_alarms_and_the_entities(
    tmp_path: Path,
) -> None:
    root = build(tmp_path)
    # In bold in running text, and as a first cell of a table in another section: neither counts.
    edit(root, GUIDE_PL, "| Diagnoza | werdykt |", "| Inna | werdykt |")
    edit(
        root,
        GUIDE_PL,
        "## 1. Start",
        "## 1. Start\n\nTo jest **Diagnoza** w tekście.\n\n"
        "| Nazwa | Opis |\n|---|---|\n| Diagnoza | x |",
    )
    finding = _only(check_guide_names(root))
    assert (finding.file, finding.line) == (
        PL_JSON,
        _json_line(root, PL_JSON, '"name": "Diagnoza"'),
    )
    edit(root, GUIDE_PL, "| Inna | werdykt |", "| Diagnoza | werdykt |")
    assert check_guide_names(root) == []


def test_english_first_cells_count_in_every_section(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, GUIDE_EN, "| Diagnosis | a verdict |", "| Other | a verdict |")
    edit(
        root,
        GUIDE_EN,
        "## 1. Start",
        "## 1. Start\n\n| Name | What |\n|---|---|\n| Diagnosis | in another section |",
    )
    assert check_guide_names(root) == []


def test_a_name_on_the_left_out_list_is_not_asked_for_and_the_list_names_a_reason(
    tmp_path: Path,
) -> None:
    root = build(tmp_path)
    edit(root, GUIDE_EN, "| Diagnosis | a verdict |", "| Other | a verdict |")
    assert _only(check_guide_names(root)).key == "entity.sensor.diagnosis"
    assert check_guide_names(root, {"entity.sensor.diagnosis": "left out"}) == []
    assert GUIDE_LEFT_OUT
    assert all(reason.strip() for reason in GUIDE_LEFT_OUT.values())
    assert all(reason.strip() for reason in KNOWN_GAPS.values())


def test_a_missing_guide_or_translation_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    (root / GUIDE_PL).unlink()
    assert _where(check_guide_names(root)) == [(GUIDE_PL, 1)]
    root2 = build(tmp_path / "second")
    (root2 / EN_JSON).unlink()
    assert _where(check_guide_names(root2)) == [(GUIDE_EN, 1)]


def test_a_translation_file_that_is_not_json_raises_instead_of_passing(tmp_path: Path) -> None:
    root = build(tmp_path)
    put(root, EN_JSON, "{ not json")
    with pytest.raises(json.JSONDecodeError):
        check_guide_names(root)


# --- check 5: what a current document must not say --------------------------------------------


def test_a_current_english_document_saying_before_the_first_release_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(
        root,
        GUIDE_EN,
        "## 7. Alarms",
        "Values may change before the\nfirst release of it.\n\n## 7. Alarms",
    )
    finding = _only(check_forbidden_phrases(root))
    assert (finding.file, finding.line) == (GUIDE_EN, line_of(root, GUIDE_EN, "before the"))
    assert "before the first release" in finding.message


def test_a_current_english_document_saying_not_released_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    put(root, "README.md", "# Plugin\n\nThe plugin is not released yet.\n")
    finding = _only(check_forbidden_phrases(root))
    assert (finding.file, finding.line) == ("README.md", 3)
    assert "not released" in finding.message


def test_a_current_polish_document_saying_it_is_not_released_fails(tmp_path: Path) -> None:
    root = build(tmp_path)
    for text in (
        "Wtyczka nie została jeszcze wydana.",
        "Wtyczka jest niewydana.",
        "Wersja nie jest wydana.",
        "Nic jeszcze nie wydano.",
        "To zmieni się przed pierwszym\nwydaniem wtyczki.",
    ):
        put(root, GUIDE_PL, _FILES[GUIDE_PL] + f"\n{text}\n")
        finding = _only(check_forbidden_phrases(root))
        assert finding.file == GUIDE_PL
        assert finding.line == line_of(root, GUIDE_PL, text.split("\n", maxsplit=1)[0])


def test_polish_words_that_only_look_like_it_pass(tmp_path: Path) -> None:
    root = build(tmp_path)
    put(
        root,
        GUIDE_PL,
        _FILES[GUIDE_PL]
        + "\nWersje do 0.2.3 włącznie zostały wydane. To nie wydanie, lecz plan.\n",
    )
    assert check_forbidden_phrases(root) == []


def test_history_and_rule_documents_are_not_searched(tmp_path: Path) -> None:
    root = build(tmp_path)
    text = (
        "The plugin is not released; before the first release; "
        "nie wydano; przed pierwszym wydaniem.\n"
    )
    put(root, "CLAUDE.md", text)
    put(root, "CHANGELOG.md", text)
    put(root, f"{PLANS_DIR}/plan-b.md", text)
    put(root, "docs/en/history.md", text)
    edit(
        root, EN_MAP, "| [Release plans]", "| [Old](history.md) | history | no |\n| [Release plans]"
    )
    assert check_forbidden_phrases(root) == []


def test_a_label_cell_is_not_a_sentence_but_a_longer_cell_is(tmp_path: Path) -> None:
    root = build(tmp_path)
    board = "docs/en/development/plan.md"
    edit(root, board, "| A | the first |", "| Not released | the first |")
    assert check_forbidden_phrases(root) == []
    edit(root, board, "| Not released | the first |", "| Is not released | the first |")
    finding = _only(check_forbidden_phrases(root))
    assert (finding.file, finding.line) == (board, line_of(root, board, "Is not released"))


def test_the_maps_are_current_documents_and_are_searched(tmp_path: Path) -> None:
    root = build(tmp_path)
    edit(root, PL_MAP, "# Dokumentacja", "# Dokumentacja\n\nNiewydane jeszcze.")
    finding = _only(check_forbidden_phrases(root))
    assert (finding.file, finding.line) == (PL_MAP, 3)


def test_a_finding_prints_its_file_and_line() -> None:
    assert str(Finding("a/b.md", 12, "something")) == "a/b.md:12: something"
