"""W46 in Home Assistant (``docs/en/development/plans/plan-w46-vt-off-hold-reason.md``, "Tests",
"The Home Assistant layer"): while VT's "off" is held, Control state says ``vt_off_held`` where it
said ``demand``, in the user's language; the Heat call stays on and "Gives no heat" off; the
journal, the diagnostics download and the AI tools follow; nothing written to the boiler changes.

The rig — the gateway, VT's zones and the boiler signals as fakes — is the control tests'.
"""

# The control tests' fixtures are imported by name: each test's parameter of that name is the
# fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.journal import Kind

from .test_control import (  # noqa: F401
    VT_DELAY,
    FakeRelay,
    Rig,
    calling,
    heating_on,
    relay,
    rig,
    start,
    start_relay,
    vt_waits,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

TRANSLATIONS = (
    Path(__file__).resolve().parents[2]
    / "custom_components"
    / "vtherm_smart_boiler"
    / "translations"
)
HOLD_S = 120.0  # the default hold in force


def reason_text(language: str, code: str) -> str:
    texts = json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))
    return texts["entity"]["sensor"]["control_state"]["state_attributes"]["reasons"]["state"][code]


def reasons(rig: Rig) -> list[str]:
    return list(rig.state("sensor", "control_state").attributes["reasons"])


async def into_the_hold(rig: Rig, seconds: float = 40) -> None:
    """Control on, heating on VT's call with the burner burning; then every room satisfied and
    VT's helper off, ``seconds`` into the hold of its "off"."""
    rig.flame = True
    rig.zones.set_helper("on")
    await rig.switch(True)
    await rig.advance(30)
    assert "demand" in reasons(rig)
    calling(rig, False)
    rig.zones.set_helper("off")
    await rig.advance(seconds)


@pytest.mark.parametrize("language", ["en", "pl"])
async def test_the_hold_of_vts_off_says_vt_off_held_in_the_users_language(
    rig: Rig, language: str
) -> None:
    """Control state: ``heating``, the reasons with ``vt_off_held`` and not ``demand``, their text
    in Home Assistant's language; the Heat call on, "Gives no heat" off, no room calling."""
    rig.hass.config.language = language
    await start(rig)
    await into_the_hold(rig)
    state = rig.state("sensor", "control_state")
    assert state.state == "heating"
    assert "vt_off_held" in state.attributes["reasons"]
    assert "demand" not in state.attributes["reasons"]
    assert "activation_delay_held" not in state.attributes["reasons"]
    text = reason_text(language, "vt_off_held")
    assert text
    assert text != reason_text("en" if language == "pl" else "pl", "vt_off_held")
    assert text != reason_text(language, "demand")
    assert text in state.attributes["reasons_text"]
    assert state.attributes["reasons_text"] == ", ".join(
        reason_text(language, code) for code in state.attributes["reasons"]
    )
    assert "vt_off_held" not in state.attributes["reasons_text"]  # never the raw code
    if language == "en":
        assert text == (
            "VT's central boiler stopped asking for heat: heating goes on for the hold of its "
            '"off"'
        )
    assert state.attributes["vt_off_hold_s"] == HOLD_S  # the length stays one level down
    assert heating_on(rig) is True
    assert rig.state("binary_sensor", "boiler_called").state == "on"
    assert rig.state("binary_sensor", "no_heat").state == "off"
    count = rig.state("sensor", "demand_count")
    assert count.state == "0"
    assert count.attributes["calling_zones"] == []
    assert ("ch", False) not in rig.gateway.calls  # nothing "off" written during the hold


async def test_the_hold_ends_with_no_demand_and_one_off_written(rig: Rig) -> None:
    """Past the hold: ``no_demand``, no ``vt_off_held``, the Heat call off, one "off" written."""
    await start(rig)
    await into_the_hold(rig)
    await rig.advance(100)
    state = rig.state("sensor", "control_state")
    assert state.state == "idle"
    assert "no_demand" in state.attributes["reasons"]
    assert "vt_off_held" not in state.attributes["reasons"]
    assert rig.state("binary_sensor", "boiler_called").state == "off"
    assert heating_on(rig) is False
    assert rig.gateway.calls.count(("ch", False)) == 1


async def test_vts_on_within_the_hold_says_demand_at_once(rig: Rig) -> None:
    await start(rig)
    await into_the_hold(rig, 40)
    calling(rig, True)
    rig.zones.set_helper("on")
    await rig.advance(10)
    assert "demand" in reasons(rig)
    assert "vt_off_held" not in reasons(rig)
    assert ("ch", False) not in rig.gateway.calls


async def test_the_relay_path_says_vt_off_held_and_writes_what_it_did_before(
    rig: Rig, relay: FakeRelay
) -> None:
    """The same hold on the relay path: the relay stays on through it, the reason as on the
    water path, no write beside the first "on" and the final "off"."""
    await start_relay(rig)
    rig.flame = True
    rig.zones.set_helper("on")
    await rig.switch(True)
    await rig.advance(30)
    assert relay.calls == [True]
    calling(rig, False)
    rig.zones.set_helper("off")
    await rig.advance(60)
    assert "vt_off_held" in reasons(rig)
    assert "demand" not in reasons(rig)
    assert heating_on(rig) is True
    assert relay.calls == [True]
    await rig.advance(80)
    assert "vt_off_held" not in reasons(rig)
    assert "no_demand" in reasons(rig)
    assert relay.calls == [True, False]


async def test_the_hold_then_vts_wait_says_each_reason_never_both(rig: Rig) -> None:
    """I23 meets W46: VT's "off" held says ``vt_off_held``; once VT announces its wait the hold
    through it says ``activation_delay_held`` — never both at one look."""
    await start(rig)
    rig.zones.stand_in.entry_infos[VT_DELAY] = 120
    rig.flame = True
    rig.zones.set_helper("on")
    await rig.switch(True)
    await rig.advance(30)
    rig.zones.set_helper("off")
    await rig.advance(30)
    assert "vt_off_held" in reasons(rig)
    assert "activation_delay_held" not in reasons(rig)
    await vt_waits(rig)
    for _ in range(6):
        await rig.advance(10)
        seen = reasons(rig)
        assert "activation_delay_held" in seen
        assert "vt_off_held" not in seen
        assert "demand" not in seen
    assert heating_on(rig) is True


# --- negative: what ends the hold says its own reason -----------------------------------------


async def test_the_flame_going_out_during_the_hold_says_no_demand(rig: Rig) -> None:
    await start(rig)
    await into_the_hold(rig)
    assert "vt_off_held" in reasons(rig)
    count = len(rig.gateway.calls)
    rig.flame = False
    await rig.advance(10)
    assert "vt_off_held" not in reasons(rig)
    assert "no_demand" in reasons(rig)
    assert heating_on(rig) is False
    assert ("ch", False) in rig.gateway.calls[count:]
    rig.flame = True  # burning again: no hold starts again
    await rig.advance(30)
    assert "vt_off_held" not in reasons(rig)
    assert ("ch", True) not in rig.gateway.calls[count:]


async def test_hot_water_during_the_hold_says_no_demand(rig: Rig) -> None:
    await start(rig)
    await into_the_hold(rig)
    rig.dhw = True
    await rig.advance(10)
    assert "vt_off_held" not in reasons(rig)
    assert "no_demand" in reasons(rig)
    assert heating_on(rig) is False


@pytest.mark.parametrize("shown", ["unavailable", "unknown"])
async def test_vts_helper_not_known_during_the_hold_says_the_unknown(rig: Rig, shown: str) -> None:
    """VT's helper unavailable or unknown: decision 3's end state — ``vt_decision_unknown``, never
    ``vt_off_held``, no heating "on" written."""
    await start(rig)
    await into_the_hold(rig)
    rig.zones.set_helper(shown)
    await rig.advance(10)
    assert "vt_off_held" not in reasons(rig)
    assert "vt_decision_unknown" in reasons(rig)
    assert rig.state("sensor", "control_state").state != "heating"
    assert heating_on(rig) is not True
    assert rig.gateway.calls[-1] != ("ch", True)  # nothing "on" written after it


async def test_control_off_during_the_hold_says_control_off(rig: Rig) -> None:
    await start(rig)
    await into_the_hold(rig)
    await rig.switch(False)
    await rig.advance(10)
    assert "vt_off_held" not in reasons(rig)
    assert rig.state("sensor", "control_state").state != "heating"


async def test_a_reload_mid_hold_never_says_demand_while_vts_helper_is_off(rig: Rig) -> None:
    """The hold is not stored: after a reload of the plugin in the hold, with VT's helper still
    off, no step says ``demand`` ("VT asks"), whatever else it says."""
    await start(rig)
    await into_the_hold(rig, 60)
    assert rig.entry is not None
    assert await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    for _ in range(20):
        await rig.advance(10)
        assert "demand" not in reasons(rig)


# --- the journal, the diagnostics download -----------------------------------------------------


async def test_the_journal_has_no_entry_for_the_hold_and_its_water_entries_carry_the_reason(
    rig: Rig,
) -> None:
    """No new entry kind, no ``delay_hold`` and no call-off while VT's "off" is held; a water
    entry written in it carries ``vt_off_held``; the call-off at its end says ``no_demand``."""
    await start(rig, decision_interval_min=1.0, ramp_k_per_min=10.0)
    await into_the_hold(rig, 20)
    assert rig.entry is not None
    before = len(rig.entry.runtime_data.journal.entries)
    rig.outdoor = -15.0  # colder: the next decision moves the water by far more than 1 K
    await rig.advance(70)
    assert "vt_off_held" in reasons(rig)
    during = rig.entry.runtime_data.journal.entries[before:]
    assert not [e for e in during if e.kind is Kind.DELAY_HOLD]
    assert not [e for e in during if e.kind in (Kind.CALL_OFF, Kind.CALL_ON)]
    water = [e for e in during if e.kind is Kind.WATER]
    assert water, "the water was not moved in the hold: the test proves nothing"
    assert all("vt_off_held" in e.reasons and "demand" not in e.reasons for e in water)
    await rig.advance(60)
    ended = [e for e in rig.entry.runtime_data.journal.entries if e.kind is Kind.CALL_OFF]
    assert ended
    assert tuple(ended[-1].reasons) == ("no_demand",)


async def test_the_diagnostics_download_holds_the_reason(rig: Rig) -> None:
    from custom_components.vtherm_smart_boiler.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    await start(rig)
    await into_the_hold(rig)
    assert rig.entry is not None
    result = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    status_reasons: list[Any] = list(result["control"]["status"]["reasons"])
    assert "vt_off_held" in status_reasons
    assert "demand" not in status_reasons
    assert result["control"]["vt_off_hold"]  # the hold's working-out, as before
