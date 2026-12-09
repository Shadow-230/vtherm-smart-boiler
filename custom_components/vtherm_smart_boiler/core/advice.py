"""I24 (the owner's decisions of 2026-12-08): the advice repair issues that last.

An issue that is advice — from an analysis, or from a check of the settings — lasts through
reloads, settings saves and restarts, and the user's "Ignore" holds: Home Assistant keeps it for
an issue the plugin creates again under the same ID, and drops it with a delete. Each such issue
is listed in the entry's advice store with what its text needs (its translation key and
placeholders) and what its rule needs to go on (``state``); the start creates them again from that
list, before any analysis runs. One goes only when its rule judges its cause gone, when the input
it rests on is no longer picked in the settings, or with the entry. Where one issue would name
several rooms or circuits, each has its own (``AdviceKind.subjects``), so "Ignore" holds for each.

This module reads and writes that list. What is read back is checked, record by record: one of a
kind not known, with a text not of its kind, with a subject where its kind has none (or none where
it has one), or with a placeholder that is not text, is left out; the others are kept. A store that
is not a list of records gives none, and the analyses decide again. No Home Assistant imports.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

# Records read back at most: far more than an entry raises (one per room at most for a kind).
MAX_ADVICE = 200
# Characters of one placeholder or subject at most: a room's name, a list of entities.
MAX_TEXT = 2000


@dataclass(frozen=True, slots=True)
class AdviceKind:
    """An advice kind (the start of its issues' IDs): the texts it may show — its translation
    keys —, whether it has one issue per room or circuit (``subjects``), and whether its issue
    has a fix flow (``fixable``)."""

    texts: frozenset[str]
    subjects: bool = False
    fixable: bool = False


@dataclass(frozen=True, slots=True)
class Advice:
    """One advice issue raised: its kind (``key``), its text (``translation_key``,
    ``placeholders``), the room or circuit it names where its kind has one issue each
    (``subject``: a stable key, never a display name), what its rule needs to go on (``state``),
    and whether it has a fix flow."""

    key: str
    translation_key: str
    placeholders: Mapping[str, str] = field(default_factory=dict)
    subject: str | None = None
    state: Mapping[str, Any] = field(default_factory=dict)
    fixable: bool = False

    def issue_id(self, entry_id: str) -> str:
        return advice_issue_id(self.key, entry_id, self.subject)

    def shown(self) -> tuple[str, dict[str, str], bool]:
        """What Home Assistant shows of it: its text and whether it can be fixed."""
        return self.translation_key, dict(self.placeholders), self.fixable


def advice_issue_id(key: str, entry_id: str, subject: str | None = None) -> str:
    """``<kind>_<entry>``, and ``_<subject>`` for an issue per room or circuit."""
    base = f"{key}_{entry_id}"
    return base if subject is None else f"{base}_{subject}"


def advice_key_of(issue_id: str, entry_id: str, keys: Iterable[str]) -> str | None:
    """The advice kind of one of this entry's issue IDs (``advice_issue_id``), else ``None`` —
    the longest kind first, so a kind that begins another's name is not taken for it."""
    for key in sorted(keys, key=len, reverse=True):
        base = f"{key}_{entry_id}"
        if issue_id == base or issue_id.startswith(f"{base}_"):
            return key
    return None


def retired_issue_ids(
    entry_id: str, kinds: Mapping[str, AdviceKind], old_keys: Iterable[str] = ()
) -> set[str]:
    """I24.3: the IDs no version raises any more — a kind now raised per room or circuit had
    one issue for all, under its ID without a subject; and the kinds renamed (``old_keys``)."""
    found = {advice_issue_id(key, entry_id) for key, kind in kinds.items() if kind.subjects}
    return found | {advice_issue_id(key, entry_id) for key in old_keys}


def read_advice(data: object, kinds: Mapping[str, AdviceKind]) -> tuple[Advice, ...]:
    """The records ``data`` holds — the advice store as loaded —, each checked against its
    kind in ``kinds``; one that fails is left out, and of two with one kind and subject the first
    is kept. At most ``MAX_ADVICE``. Anything but a mapping with a list of records gives none."""
    if not isinstance(data, Mapping):
        return ()
    records = data.get("issues")
    if not isinstance(records, list):
        return ()
    found: dict[tuple[str, str | None], Advice] = {}
    for item in records:
        if len(found) >= MAX_ADVICE:
            break
        advice = _advice(item, kinds)
        if advice is not None:
            found.setdefault((advice.key, advice.subject), advice)
    return tuple(found.values())


def _text(value: object, *, empty: bool) -> bool:
    return isinstance(value, str) and (empty or bool(value)) and len(value) <= MAX_TEXT


def _advice(item: object, kinds: Mapping[str, AdviceKind]) -> Advice | None:
    if not isinstance(item, Mapping):
        return None
    key, text = item.get("key"), item.get("translation_key")
    if not isinstance(key, str):
        return None
    kind = kinds.get(key)
    if kind is None or not isinstance(text, str) or text not in kind.texts:
        return None
    subject = item.get("subject")
    if kind.subjects != (subject is not None):
        return None
    if subject is not None and not _text(subject, empty=False):
        return None
    placeholders = item.get("placeholders", {})
    if not isinstance(placeholders, Mapping) or not all(
        _text(name, empty=False) and _text(value, empty=True)
        for name, value in placeholders.items()
    ):
        return None
    state = item.get("state", {})
    if not isinstance(state, Mapping) or not all(isinstance(name, str) for name in state):
        return None
    if not isinstance(item.get("fixable", False), bool):
        return None
    return Advice(key, text, dict(placeholders), subject, dict(state), kind.fixable)


def stored_advice(found: Iterable[Advice]) -> dict[str, Any]:
    """The advice store's content for ``found``, in order."""
    return {
        "issues": [
            {
                "key": advice.key,
                "subject": advice.subject,
                "translation_key": advice.translation_key,
                "placeholders": dict(advice.placeholders),
                "state": dict(advice.state),
                "fixable": advice.fixable,
            }
            for advice in found
        ]
    }
