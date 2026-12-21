"""I22.10, I22.12, I22.14: the boiler diagnosis's sensor says which method its starts were judged
by, why it is provisional, the days each figure covers and the days read back from the recorder
before monitoring began (``docs/en/development/plans/plan-i22-heat-now.md``, part 2)."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.diagnosis import (
    Diagnosis,
    DiagnosisResult,
    ProvisionalCause,
    Reason,
    ReasonCode,
    ReasonKind,
    StartsMethod,
)
from custom_components.vtherm_smart_boiler.core.starts import StartSplit

from .harness import analyse_now
from .test_control import Rig, rig, start  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DAY = 86400.0


async def _shown(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, found: DiagnosisResult
) -> tuple[Any, Any]:
    """The coordinator, and the diagnosis sensor's attributes with ``found`` as the last
    analysis' diagnosis."""
    await start(rig)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    await rig.hass.async_block_till_done(wait_background_tasks=True)  # the first analysis
    await analyse_now(coordinator)
    analysis = coordinator.analysis
    assert analysis is not None

    async def no_analysis(*_args: Any) -> None:
        return None  # the monitor's own analysis would replace the diagnosis meanwhile

    monkeypatch.setattr(coordinator, "async_run_analysis", no_analysis)
    coordinator.analysis = replace(analysis, diagnosis=found)
    await coordinator.async_refresh()
    await rig.hass.async_block_till_done()
    return coordinator, rig.state("sensor", "verdict").attributes


async def test_the_diagnosis_says_its_method_its_cause_and_each_span(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Weighed to the season, provisional for the season not seen; the starts by trigger over 4
    days, the mean return over 6; of 4 kept days, the 2 that ended before monitoring began were
    read back — a day that ends after it counts as monitored."""
    reasons = (
        Reason(
            ReasonCode.SOME_STARTS,
            ReasonKind.INFO,
            2.0,
            1.5,
            upper=3.0,
            triggers=StartSplit(call=60),
            triggers_days=4,
        ),
        Reason(
            ReasonCode.GOOD_CONDENSING,
            ReasonKind.FINE,
            0.95,
            0.9,
            mean_return=41.04,
            condensing_return=55.0,
            mean_return_days=6,
        ),
    )
    found = DiagnosisResult(
        Diagnosis.FINE,
        reasons,
        provisional=True,
        starts_method=StartsMethod.SEASON,
        provisional_cause=ProvisionalCause.SEASON_NOT_SEEN,
    )
    coordinator, _ = await _shown(rig, monkeypatch, found)
    since = coordinator.monitoring_since
    ends = (since - 2 * DAY, since - DAY, since + DAY / 2, since + 1.5 * DAY)
    coordinator.analysis = replace(
        coordinator.analysis, diagnosis=replace(found, kept_day_ends=ends)
    )
    await coordinator.async_refresh()
    await rig.hass.async_block_till_done()
    attributes = rig.state("sensor", "verdict").attributes
    assert attributes["starts_method"] == "season"
    assert (attributes["provisional"], attributes["provisional_cause"]) == (True, "season_not_seen")
    assert attributes["days_read_back"] == 2
    starts, condensing = attributes["reasons"]
    assert (starts["triggers"]["call"], starts["triggers_days"]) == (60, 4)
    assert (condensing["mean_return"], condensing["mean_return_days"]) == (41.0, 6)


async def test_a_plain_firm_diagnosis_names_no_cause_and_nothing_read_back(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Judged as measured, firm: no cause; no kept day before monitoring began: none read back;
    no split and no mean return kept: no span beside them."""
    reasons = (Reason(ReasonCode.FEW_STARTS, ReasonKind.FINE, 1.0, 1.5),)
    found = DiagnosisResult(Diagnosis.FINE, reasons, starts_method=StartsMethod.PLAIN)
    _coordinator, attributes = await _shown(rig, monkeypatch, found)
    assert (attributes["starts_method"], attributes["provisional_cause"]) == ("plain", None)
    assert attributes["days_read_back"] == 0
    assert "triggers_days" not in attributes["reasons"][0]
    assert "mean_return_days" not in attributes["reasons"][0]


async def test_without_a_diagnosis_or_a_flame_signal_nothing_is_told(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing input: no flame signal — no method, no cause; no analysis yet — every one of them
    unknown, no crash."""
    blind = DiagnosisResult(
        Diagnosis.NOT_ENOUGH_DATA, (Reason(ReasonCode.NO_BURNER_SIGNAL, ReasonKind.DATA),)
    )
    coordinator, attributes = await _shown(rig, monkeypatch, blind)
    assert (attributes["starts_method"], attributes["provisional_cause"]) == (None, None)
    assert attributes["days_read_back"] == 0
    coordinator.analysis = None
    await coordinator.async_refresh()
    await rig.hass.async_block_till_done()
    attributes = rig.state("sensor", "verdict").attributes
    assert (attributes["starts_method"], attributes["provisional_cause"]) == (None, None)
    assert attributes["days_read_back"] is None
