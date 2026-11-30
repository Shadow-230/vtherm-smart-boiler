"""Defaults the evidence changed (the owner's decision of 2026-11-30): the old default stored
moves to the new one; a value the user chose stays and is reviewed."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.changed_defaults import (
    CHANGED_DEFAULTS,
    FLUE_GAS_WARNING,
    REVIEWS,
    ChangedDefault,
    by_key,
    keep,
    migrate,
    pending,
    placeholders,
    use_default,
)
from custom_components.vtherm_smart_boiler.config import EntryConfig

FLUE = {"signals": {"flue_gas": "sensor.flue"}}


def flue(**monitor: Any) -> dict[str, Any]:
    """Options with a flue-gas sensor and the monitor section ``monitor``."""
    return {**FLUE, "monitor": dict(monitor)}


def test_the_flue_gas_warning_moved_from_85_to_90() -> None:
    assert (FLUE_GAS_WARNING.old, FLUE_GAS_WARNING.new) == (85.0, 90.0)
    assert by_key("flue_gas_warning") is FLUE_GAS_WARNING
    assert by_key("nothing") is None
    assert FLUE_GAS_WARNING in CHANGED_DEFAULTS
    assert FLUE_GAS_WARNING.issue_id("abc") == "changed_default_flue_gas_warning_abc"


def test_another_changed_default_is_one_more_entry() -> None:
    """Reusable: a changed default needs only its option and its two defaults — it judges
    something and its new default fits unless told otherwise; its issue is named after it."""
    later = ChangedDefault(key="later", section="control", option="later", old=1.0, new=2.0)
    assert (later.applies({}), later.fits({})) == (True, True)
    assert (later.unit, later.texts) == ("°C", {})
    assert later.translation_key == "changed_default_later"


def test_the_old_default_stored_is_dropped_so_the_new_one_applies() -> None:
    """As "restore defaults" does: the stored 85 goes, the other limits stay; a section left
    empty goes too. No review: the user never chose 85."""
    moved = migrate(flue(flue_gas_warning=85.0, flue_gas_alarm=100.0, add_water_below=0.8))
    assert moved["monitor"] == {"flue_gas_alarm": 100.0, "add_water_below": 0.8}
    assert REVIEWS not in moved
    assert EntryConfig.from_options(moved).monitor.alarms.flue_gas.warning == 90.0
    alone = migrate(flue(flue_gas_warning=85))
    assert "monitor" not in alone
    assert pending(alone) == []


def test_a_value_the_user_chose_stays_and_is_reviewed() -> None:
    """Any other stored value stays, marked for review: the issue asks while it judges
    something — a condensing boiler with a flue-gas sensor."""
    kept = migrate(flue(flue_gas_warning=87.0, flue_gas_alarm=100.0))
    assert kept["monitor"]["flue_gas_warning"] == 87.0
    assert kept[REVIEWS] == {"flue_gas_warning": {"value": 87.0, "kept": False}}
    assert pending(kept) == [(FLUE_GAS_WARNING, 87.0)]
    no_sensor = {**kept, "signals": {}}
    assert pending(no_sensor) == []  # marked, but it judges nothing: no issue
    not_condensing = {**kept, "boiler": {"condensing": False}}
    assert pending(not_condensing) == []


@pytest.mark.parametrize(
    "monitor",
    [{}, {"flue_gas_alarm": 100.0}, {"flue_gas_warning": "warm"}, {"flue_gas_warning": True}],
    ids=["nothing", "alarm_only", "text", "flag"],
)
def test_nothing_stored_changes_nothing(monitor: dict[str, Any]) -> None:
    """No value stored, or none that is a number (the reader names it): nothing changes."""
    options = flue(**monitor)
    assert migrate(options) == options
    assert migrate({}) == {}


def test_the_old_default_beside_an_alarm_not_above_the_new_one_is_reviewed() -> None:
    """85 with an alarm limit of 88: 90 would lie above the alarm, so 85 stays and is
    reviewed; its "use the new default" is refused."""
    options = migrate(flue(flue_gas_warning=85.0, flue_gas_alarm=88.0))
    assert options["monitor"]["flue_gas_warning"] == 85.0
    assert pending(options) == [(FLUE_GAS_WARNING, 85.0)]
    assert use_default(options, FLUE_GAS_WARNING) is None
    broken = migrate(flue(flue_gas_warning=85.0, flue_gas_alarm="hot"))
    assert pending(broken) == [(FLUE_GAS_WARNING, 85.0)]


def test_keep_my_value_ends_the_review_for_good() -> None:
    options = keep(migrate(flue(flue_gas_warning=95.0)), FLUE_GAS_WARNING)
    assert options[REVIEWS] == {"flue_gas_warning": {"value": 95.0, "kept": True}}
    assert options["monitor"]["flue_gas_warning"] == 95.0
    assert pending(options) == []


def test_use_the_new_default_drops_the_value_and_its_review() -> None:
    options = use_default(
        migrate(flue(flue_gas_warning=95.0, flue_gas_alarm=110.0)), FLUE_GAS_WARNING
    )
    assert options is not None
    assert options["monitor"] == {"flue_gas_alarm": 110.0}
    assert REVIEWS not in options
    assert pending(options) == []


def test_a_value_changed_in_the_options_ends_the_review() -> None:
    """The user changed it (or restored the defaults): no longer the value marked — no issue."""
    marked = migrate(flue(flue_gas_warning=87.0))
    changed = {**marked, "monitor": {"flue_gas_warning": 88.0}}
    assert pending(changed) == []
    restored = {**marked, "monitor": {}}
    assert pending(restored) == []
    other = {**marked, REVIEWS: {**marked[REVIEWS], "later": {"value": 1.0, "kept": False}}}
    assert use_default(other, FLUE_GAS_WARNING) == {
        **FLUE,
        REVIEWS: {"later": other[REVIEWS]["later"]},
    }


def test_the_issue_names_its_values_in_their_units() -> None:
    shown = placeholders(FLUE_GAS_WARNING, 87.0, lambda unit, value: f"{value:g} {unit}")
    assert shown == {
        "value": "87 °C",
        "old": "85 °C",
        "new": "90 °C",
        "healthy_low": "77 °C",
        "healthy_high": "86 °C",
        "datasheet_flow": "80 °C",
        "datasheet_return": "60 °C",
        "margin": "5 K",
    }
