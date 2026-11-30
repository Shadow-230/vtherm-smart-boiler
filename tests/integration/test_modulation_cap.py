"""The release of a modulation cap an earlier version may have left (I13.7, removed in I14.3),
with a writer of the test's own: the release at the next start, a failing write, a read-back,
a value that lapses, a release with nothing to release it through, the repair issue."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control_config import ControlOptions, parse_control
from custom_components.vtherm_smart_boiler.core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    Installation,
)
from custom_components.vtherm_smart_boiler.core.modulation_cap import READ_BACK_WAIT_S
from custom_components.vtherm_smart_boiler.modulation_cap import (
    CAP_NOT_SHOWN,
    CAP_RETRY_S,
    CAP_WRITE_FAILED,
    NOT_RELEASED_ISSUE,
    CapStatus,
    CapUnit,
)
from custom_components.vtherm_smart_boiler.transport.writers import CapWriter, WriteError

INSTALLATION = Installation(Boiler(BoilerClass.FLOW_SETPOINT), (Circuit("main"),))
GATEWAY = {"write_path": "opentherm_gw", "gateway_id": "gw"}
# EMS-ESP's ``selburnpow``: its values lapse, as the setpoint entity is declared.
LAPSING = {
    "write_path": "entity",
    "setpoint_entity": "number.flow",
    "write_type": "expiring",
    "modulation_cap_entity": "number.cap",
}
ENTRY = "entry"
T = 1_000_000.0


@dataclass
class Writer:
    """A release writer that records its releases; ``fail`` makes the next ones fail with it."""

    read_back: str | None = None
    fail: BaseException | None = None
    calls: list[Any] = field(default_factory=list)

    @property
    def services(self) -> frozenset[tuple[str, str]]:
        return frozenset()

    async def release(self, timeout_s: float | None = None) -> float | None:
        self.calls.append("release")
        if self.fail is not None:
            raise self.fail
        return 100.0 if self.read_back else None


def unit(
    hass: HomeAssistant, writer: Writer | None, section: dict[str, Any] | None = None
) -> CapUnit:
    """A unit whose store says the boiler may hold a cap of ours."""
    options = parse_control(section or GATEWAY, INSTALLATION, None)
    assert isinstance(options, ControlOptions)

    def factory(_hass: HomeAssistant, _options: ControlOptions) -> CapWriter | None:
        return writer

    found = CapUnit(hass, options, ENTRY, factory)
    found.in_force = True
    return found


def issue(hass: HomeAssistant) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{NOT_RELEASED_ISSUE}_{ENTRY}")


async def test_a_cap_left_is_released_at_the_first_step(hass: HomeAssistant) -> None:
    """I14.3: the store says a cap may be in force: released at once; a gateway reads nothing
    back, so the release is done with its write, and nothing more is written."""
    writer = Writer()
    cap = unit(hass, writer)
    await cap.async_follow(T)
    assert writer.calls == ["release"]
    assert not cap.in_force
    assert cap.status == CapStatus()
    await cap.async_follow(T + 600)
    assert writer.calls == ["release"]
    assert issue(hass) is None


async def test_nothing_is_written_without_a_cap_left(hass: HomeAssistant) -> None:
    writer = Writer()
    cap = unit(hass, writer)
    cap.in_force = False
    await cap.async_follow(T)
    assert writer.calls == []
    assert cap.status == CapStatus()


async def test_a_failing_release_is_sent_again_a_minute_later_then_raises_an_issue(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """A release that fails is shown, logged once, sent again a minute later, and after
    ``READ_BACK_WAIT_S`` a repair issue says so; once it goes through, the issue goes."""
    writer = Writer(fail=WriteError("gateway away"))
    cap = unit(hass, writer)
    with caplog.at_level(logging.WARNING):
        await cap.async_follow(T)
        await cap.async_follow(T + 30)
        await cap.async_follow(T + CAP_RETRY_S)
    assert writer.calls == ["release", "release"]
    assert cap.status == CapStatus(CAP_WRITE_FAILED)
    assert caplog.text.count("release failed") == 1
    assert issue(hass) is None
    await cap.async_follow(T + READ_BACK_WAIT_S)
    found = issue(hass)
    assert found is not None
    assert found.severity is ir.IssueSeverity.WARNING
    writer.fail = None
    await cap.async_follow(T + READ_BACK_WAIT_S + CAP_RETRY_S)
    assert not cap.in_force
    assert issue(hass) is None


async def test_a_release_the_entity_does_not_show_is_sent_again_and_named(
    hass: HomeAssistant,
) -> None:
    """A held number entity (ESPHome) must show the release: until it does, the release goes
    again every minute, is named after ``READ_BACK_WAIT_S`` and raises the issue; once the
    entity shows it, the release is done without writing again."""
    hass.states.async_set("number.cap", "70")
    writer = Writer(read_back="number.cap")
    cap = unit(hass, writer)
    await cap.async_follow(T)
    await cap.async_follow(T + CAP_RETRY_S)
    assert writer.calls == ["release", "release"]
    await cap.async_follow(T + READ_BACK_WAIT_S)
    assert cap.status == CapStatus(CAP_NOT_SHOWN)
    assert issue(hass) is not None
    hass.states.async_set("number.cap", "100")
    await cap.async_follow(T + READ_BACK_WAIT_S + 1)
    assert len(writer.calls) == 3
    assert not cap.in_force
    assert issue(hass) is None


async def test_a_lapsing_cap_is_released_by_one_write_whatever_comes_of_it(
    hass: HomeAssistant,
) -> None:
    """EMS-ESP's ``selburnpow`` lapses within about a minute: one release, failed or not, and
    nothing written again."""
    writer = Writer(fail=WriteError("away"))
    cap = unit(hass, writer, LAPSING)
    await cap.async_follow(T)
    await cap.async_follow(T + 10 * CAP_RETRY_S)
    assert writer.calls == ["release"]
    assert not cap.in_force


async def test_a_release_with_nothing_to_release_it_through(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """No target left (on the entity path no number entity): told in the log, then forgotten —
    nothing can be done from here."""
    cap = unit(hass, None)
    with caplog.at_level(logging.WARNING):
        await cap.async_follow(T)
    assert not cap.in_force
    assert "check the boiler's maximum modulation" in caplog.text


async def test_a_bug_in_a_release_never_stops_a_hand_back(hass: HomeAssistant) -> None:
    """Not a write error, a bug: logged, never raised, sent again a minute later."""
    writer = Writer(fail=RuntimeError("bug"))
    cap = unit(hass, writer)
    await cap.async_release(T)
    assert cap.in_force
    await cap.async_release(T + 30)
    await cap.async_release(T + CAP_RETRY_S)
    assert writer.calls == ["release", "release"]
