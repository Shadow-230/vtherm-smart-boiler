"""Defaults the evidence changed: an entry from before that kept the old default gets the new
one; a value its user chose is kept, and the user is asked to review it (the owner's decision of
2026-11-30: "force a review of the configuration, or overwrite it where someone uses the
default").

Each ``ChangedDefault`` names a stored option, its old default and its new one; another changed
default is one more of them in ``CHANGED_DEFAULTS``, with its issue's texts. At the entry's
migration (``migrate``) a stored value equal to the old default is dropped, so the new default
applies — as "restore defaults" does — where the other stored values allow it (``fits``). Any
other stored value stays, marked for review under ``REVIEWS``. While the stored value is still
the one marked, not kept, and the option judges something (``applies``), a repair issue asks the
user to review it (``pending``): "keep my value" records it as kept for good (``keep``); "use the
new default" drops it (``use_default``). A value changed in the options ends its review. No Home
Assistant imports.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .const import BOILER, MONITOR, SIGNALS
from .core.alarms import (
    FLUE_GAS_CONDENSING_BAND,
    FLUE_GAS_DATASHEET_MARGIN_K,
    FLUE_GAS_WARNING_C,
)

# The options' record of each review, by its key: the value under review, and whether the user
# kept it.
REVIEWS = "reviews"
VALUE = "value"
KEPT = "kept"
# Each review's repair issue: ``changed_default_<key>_<entry id>``, its texts under
# ``changed_default_<key>``.
ISSUE = "changed_default"


def _always(_options: Mapping[str, Any]) -> bool:
    return True


@dataclass(frozen=True, slots=True)
class ChangedDefault:
    """A default the evidence changed: the option ``option`` of the options section ``section``,
    its ``old`` and its ``new`` default, in ``unit`` ("°C" a temperature, "K" a difference).
    ``texts``: the issue's other values by placeholder, each with its unit. ``applies``: whether
    the option judges anything in these options — only then is the user asked. ``fits``: whether
    the new default may apply beside the other stored values."""

    key: str
    section: str
    option: str
    old: float
    new: float
    unit: str = "°C"
    texts: Mapping[str, tuple[str, float]] = field(default_factory=dict)
    applies: Callable[[Mapping[str, Any]], bool] = _always
    fits: Callable[[Mapping[str, Any]], bool] = _always

    @property
    def translation_key(self) -> str:
        return f"{ISSUE}_{self.key}"

    def issue_id(self, entry_id: str) -> str:
        return f"{ISSUE}_{self.key}_{entry_id}"


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _number(value: Any) -> float | None:
    """A stored number; anything else — none, a flag, text — ``None`` (the reader names it)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) else None


def _flue_gas_judged(options: Mapping[str, Any]) -> bool:
    """The flue-gas limits judge something: a condensing boiler's (or one never declared
    otherwise) with a flue-gas sensor mapped."""
    condensing = _mapping(options.get(BOILER)).get("condensing") is not False
    return condensing and bool(_mapping(options.get(SIGNALS)).get("flue_gas"))


def _flue_gas_default_fits(options: Mapping[str, Any]) -> bool:
    """The new warning stays below the alarm limit — the stored one, else its default."""
    stored = _mapping(options.get(MONITOR)).get("flue_gas_alarm")
    alarm = FLUE_GAS_CONDENSING_BAND.alarm if stored in (None, "") else _number(stored)
    return alarm is not None and FLUE_GAS_WARNING_C < alarm


# The flue-gas warning, 85 °C to 90 °C: a healthy condensing boiler's flue gas reaches 77–86 °C
# at full power with 80/60 °C water (Vaillant ecoTEC plus technical data); the user's value is
# checked against the boiler's datasheet at full power with 80/60 °C water, plus 5 K.
FLUE_GAS_WARNING = ChangedDefault(
    key="flue_gas_warning",
    section=MONITOR,
    option="flue_gas_warning",
    old=85.0,
    new=FLUE_GAS_WARNING_C,
    texts={
        "healthy_low": ("°C", 77.0),
        "healthy_high": ("°C", 86.0),
        "datasheet_flow": ("°C", 80.0),
        "datasheet_return": ("°C", 60.0),
        "margin": ("K", FLUE_GAS_DATASHEET_MARGIN_K),
    },
    applies=_flue_gas_judged,
    fits=_flue_gas_default_fits,
)
CHANGED_DEFAULTS: tuple[ChangedDefault, ...] = (FLUE_GAS_WARNING,)


def by_key(key: Any) -> ChangedDefault | None:
    return next((change for change in CHANGED_DEFAULTS if change.key == key), None)


def _stored(options: Mapping[str, Any], change: ChangedDefault) -> float | None:
    return _number(_mapping(options.get(change.section)).get(change.option))


def _without(options: Mapping[str, Any], change: ChangedDefault) -> dict[str, Any]:
    """The options with the stored value dropped, so the default applies; a section left empty
    goes too, as "restore defaults" leaves it."""
    result = dict(options)
    section = {k: v for k, v in _mapping(options.get(change.section)).items() if k != change.option}
    if section:
        result[change.section] = section
    else:
        result.pop(change.section, None)
    return result


def _with_review(
    options: Mapping[str, Any], key: str, record: Mapping[str, Any] | None
) -> dict[str, Any]:
    """The options with the review ``key`` recorded as ``record``, or forgotten (``None``)."""
    reviews = {k: v for k, v in _mapping(options.get(REVIEWS)).items() if k != key}
    if record is not None:
        reviews[key] = dict(record)
    result = dict(options)
    if reviews:
        result[REVIEWS] = reviews
    else:
        result.pop(REVIEWS, None)
    return result


def migrate(options: Mapping[str, Any]) -> dict[str, Any]:
    """Each changed default at the entry's migration: a stored value equal to the old default is
    dropped where the new one fits; any other stored value stays, marked for review. Nothing
    stored, or not a number: nothing changes."""
    result = dict(options)
    for change in CHANGED_DEFAULTS:
        value = _stored(result, change)
        if value is None:
            continue
        if value == change.old and change.fits(result):
            result = _without(result, change)
        else:
            result = _with_review(result, change.key, {VALUE: value, KEPT: False})
    return result


def pending(options: Mapping[str, Any]) -> list[tuple[ChangedDefault, float]]:
    """The reviews waiting for the user, each with the value under review: marked, not kept,
    the stored value still the one marked, and the option judging something."""
    found: list[tuple[ChangedDefault, float]] = []
    reviews = _mapping(options.get(REVIEWS))
    for change in CHANGED_DEFAULTS:
        record = _mapping(reviews.get(change.key))
        value = _stored(options, change)
        if (
            record.get(KEPT) is False
            and value is not None
            and value == _number(record.get(VALUE))
            and change.applies(options)
        ):
            found.append((change, value))
    return found


def keep(options: Mapping[str, Any], change: ChangedDefault) -> dict[str, Any]:
    """ "Keep my value": the stored value recorded as kept, for good."""
    value = _stored(options, change)
    return _with_review(options, change.key, {VALUE: value, KEPT: True})


def use_default(options: Mapping[str, Any], change: ChangedDefault) -> dict[str, Any] | None:
    """ "Use the new default": the stored value dropped and its review forgotten; ``None`` where
    the new default does not fit beside the other stored values."""
    if not change.fits(options):
        return None
    return _with_review(_without(options, change), change.key, None)


def placeholders(
    change: ChangedDefault, value: float, shown: Callable[[str, float], str]
) -> dict[str, str]:
    """The issue's values as texts, each by ``shown(unit, value)`` in Home Assistant's unit."""
    return {
        "value": shown(change.unit, value),
        "old": shown(change.unit, change.old),
        "new": shown(change.unit, change.new),
        **{name: shown(unit, number) for name, (unit, number) in change.texts.items()},
    }
