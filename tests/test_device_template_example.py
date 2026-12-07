"""The annotated device template (``docs/en/specification/device-template.yaml`` and its Polish
twin), an example for whoever adds a device, kept from going stale: both files pass the plugin's
own read and check, as a file in ``device_templates/`` would; every field the format has is in
them — the fields are read from the loader's schema, so a field added there fails here until the
example describes it —; the two hold the same keys and values, line for line, and differ in their
comments only; and a comment sits above every field. The plugin never loads the example as a
device: it lives under ``docs/``, and no file in the loader's folder is named like it.

The one-file read the example needs (``load_template_file``) is the folder's own: the same
template for each shipped file, the same refusals."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import probatio as vol
import pytest
import yaml

from custom_components.vtherm_smart_boiler import device_template_loader as loader

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = {
    language: ROOT / "docs" / language / "specification" / "device-template.yaml"
    for language in ("en", "pl")
}
LANGUAGES = sorted(EXAMPLES)
# A mapping's own key — a signal, a form's field, a topology —, not a field of the format.
OWN_KEY = "*"


def _fields(node: Any, path: tuple[str, ...] = ()) -> set[tuple[str, ...]]:
    """Every field the loader's schema names, by its path; a mapping's own keys stand as
    ``OWN_KEY``. Read from the schema itself: a field added there is a field here."""
    if isinstance(node, vol.Schema):
        return _fields(node.schema, path)
    found: set[tuple[str, ...]] = set()
    if isinstance(node, Mapping):
        for key, value in node.items():
            named = isinstance(key, vol.Marker) and isinstance(key.schema, str)
            child = (*path, str(key.schema) if named else OWN_KEY)
            if named:
                found.add(child)
            found |= _fields(value, child)
    elif isinstance(node, list | tuple):
        for item in node:
            found |= _fields(item, path)
    elif isinstance(node, vol.All | vol.Any):
        for item in node.validators:
            found |= _fields(item, path)
    return found


FIELDS = frozenset(_fields(loader.TEMPLATE_SCHEMA))


def _text(language: str) -> str:
    return EXAMPLES[language].read_text(encoding="utf-8")


def _data(language: str) -> dict[str, Any]:
    data = yaml.safe_load(_text(language))
    assert isinstance(data, dict)
    return data


def _folder_name(language: str) -> str:
    """The name the example would have in the loader's folder: its ``id``'s."""
    return f"{_data(language)['id']}{loader.SUFFIX}"


def _present(node: Any, path: tuple[str, ...]) -> bool:
    """Whether ``node`` holds the field at ``path``: in any item of a list, under any of a
    mapping's own keys."""
    if not path:
        return True
    if isinstance(node, list):
        return any(_present(item, path) for item in node)
    if not isinstance(node, Mapping):
        return False
    head, rest = path[0], path[1:]
    if head == OWN_KEY:
        return any(_present(value, rest) for value in node.values())
    return head in node and _present(node[head], rest)


def _field_lines(text: str) -> Iterator[tuple[int, str]]:
    """Each key in ``text`` that is a field of the format, as its line (from 0) and its path; a
    mapping's own keys are not fields, the fields under them are."""
    todo: list[tuple[Any, tuple[str, ...]]] = [(yaml.compose(text, Loader=yaml.SafeLoader), ())]
    while todo:
        node, path = todo.pop()
        if isinstance(node, yaml.MappingNode):
            for key, value in node.value:
                named = (*path, str(key.value))
                if named in FIELDS:
                    yield int(key.start_mark.line), ".".join(named)
                    todo.append((value, named))
                else:
                    todo.append((value, (*path, OWN_KEY)))
        elif isinstance(node, yaml.SequenceNode):
            todo.extend((item, path) for item in node.value)


def _comment(line: str) -> bool:
    return line.lstrip().startswith("#")


# --- The example --------------------------------------------------------------------------------


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_example_passes_the_plugins_own_check(language: str) -> None:
    """Read and checked as the folder's files are — Home Assistant's YAML loader, no key given
    twice, its fields, the rules, each known limit's English text —, under the name it would
    have there. Its routes are new: no shipped file gives one."""
    template = loader.load_template_file(EXAMPLES[language], _folder_name(language))
    assert template.id == _data(language)["id"]
    shipped = {route for each in loader.load_templates().templates for route in each.route_ids}
    assert template.route_ids
    assert not shipped & set(template.route_ids)


def test_the_fields_are_the_schemas() -> None:
    """The field list is read from the loader's schema, not written here: it holds the top
    level, each layer's nested fields and those under a mapping's own keys, and never such a key
    itself."""
    assert {
        ("schema_version",),
        ("behaviour", "dhw", "setpoint_control_stored"),
        ("access", "transport", "payloads", "ch_on"),
        ("access", "suggest", "keys", OWN_KEY, "domain"),
        ("access", "readings", "repeat_warning", "after_s"),
    } <= FIELDS
    assert all(path[-1] != OWN_KEY for path in FIELDS)


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_field_the_format_has_is_in_the_example(language: str) -> None:
    """A field the format gains fails here until the example shows it, with its note."""
    data = _data(language)
    assert sorted(".".join(path) for path in FIELDS if not _present(data, path)) == []


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_comment_sits_above_every_field(language: str) -> None:
    """Every line that holds a field has its note right above it."""
    lines = _text(language).splitlines()
    found = list(_field_lines(_text(language)))
    assert {field for _line, field in found} == {".".join(path) for path in FIELDS}
    bare = sorted(
        f"line {line + 1}: {field}"
        for line, field in found
        if line == 0 or not _comment(lines[line - 1])
    )
    assert bare == []


def test_the_polish_example_is_the_english_one() -> None:
    """The same keys and values, line for line: only the comments differ, and they do."""
    assert _data("pl") == _data("en")
    code = {
        language: [line for line in _text(language).splitlines() if not _comment(line)]
        for language in LANGUAGES
    }
    assert code["pl"] == code["en"]
    comments = {
        language: [line for line in _text(language).splitlines() if _comment(line)]
        for language in LANGUAGES
    }
    assert comments["pl"] != comments["en"]


def test_the_plugin_never_loads_the_example() -> None:
    """It lives under ``docs/``: no file in the loader's folder has its name, or the name its
    ``id`` gives, and the folder's read gives none of its routes (above)."""
    names = {path.name for path in loader.FOLDER.iterdir()}
    for language in LANGUAGES:
        assert loader.FOLDER not in EXAMPLES[language].parents
        assert EXAMPLES[language].name not in names
        assert _folder_name(language) not in names


# --- One file, read as the folder's are -----------------------------------------------------------


def test_one_file_is_read_as_the_folder_reads_it() -> None:
    """Each shipped file, read alone under its own name, gives the template the folder's read
    gives."""
    loaded = loader.load_templates()
    assert loaded.templates
    for template in loaded.templates:
        path = loader.FOLDER / f"{template.id}{loader.SUFFIX}"
        assert loader.load_template_file(path) == template


def test_one_file_is_refused_as_in_the_folder(tmp_path: Path) -> None:
    """Under a name its ``id`` does not give, unless the folder's name is given; with a key
    given twice; with a known limit the English texts lack."""
    otgw = (loader.FOLDER / "otgw.yaml").read_text(encoding="utf-8")
    renamed = tmp_path / "otgw_copy.yaml"
    renamed.write_text(otgw, encoding="utf-8")
    with pytest.raises(loader.TemplateError, match=loader.ID_NOT_FILE_NAME):
        loader.load_template_file(renamed)
    assert loader.load_template_file(renamed, "otgw.yaml").id == "otgw"
    twice = tmp_path / "otgw.yaml"
    twice.write_text(otgw.replace("id: otgw\n", "id: otgw\nid: otgw\n"), encoding="utf-8")
    with pytest.raises(loader.TemplateError, match=loader.KEY_TWICE):
        loader.load_template_file(twice)
    texts = tmp_path / "en.json"
    texts.write_text("{}", encoding="utf-8")
    with pytest.raises(loader.TemplateError, match=loader.LIMIT_WITHOUT_TEXT):
        loader.load_template_file(renamed, "otgw.yaml", texts)
