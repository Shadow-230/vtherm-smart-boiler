"""W61.8 (``plan-w61-enough-flow.md``, "Smart Boiler as VT's decider", R21 to R26): the decider
where the parts it stands on fail. Written from the plan and ``vtherm_api``'s contract, not from
the code: whatever is missing or raises, the plugin never crashes, registers nothing it cannot take
away, never asks VT a thing it cannot ask, and leaves VT to decide by its own thresholds — its
state says which of the causes it is (``not_supported``, ``other``, ...).
"""

# The ``vt`` and ``fresh_api`` fixtures are imported by name, as the decider's own tests do.
# ruff: noqa: F811
from __future__ import annotations

import logging
from typing import Any

import pytest
import vtherm_api
from homeassistant.core import HomeAssistant

from custom_components.vtherm_smart_boiler import boiler_decider
from custom_components.vtherm_smart_boiler.boiler_decider import (
    BoilerDecider,
    DeciderState,
    vt_asks_decider,
)

from .test_boiler_decider import (
    LOGGER,
    NOW,
    VtApi,
    asked,
    fresh_api,  # noqa: F401
    make,
    other_decider,
    vt,  # noqa: F401
    warned,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ERRORS = (
    "CentralBoilerDeciderNotConfiguredError",
    "CentralBoilerDeciderNotSupportedError",
)


class Boom(RuntimeError):
    """A part of VT or of ``vtherm_api`` that fails as nobody meant."""


def _boom(*_args: Any, **_kwargs: Any) -> Any:
    raise Boom("no")


# --- a ``vtherm_api`` that has the request but not the errors it names -------------------------


@pytest.mark.parametrize("missing", ERRORS)
async def test_a_package_without_the_deciders_errors_is_not_one_that_asks_a_decider(
    hass: HomeAssistant, vt: VtApi, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    """The question "does VT ask a decider?" is put by a request only a package that has the
    decider's errors can answer: with them missing it is "no", quietly — never a crash."""
    assert vt_asks_decider(hass) in (True, False)  # the package as it is: an answer
    monkeypatch.delattr(vtherm_api, missing, raising=True)
    assert vt_asks_decider(hass) is False


async def test_an_api_object_that_raises_on_the_request_is_no_decider_asker(
    hass: HomeAssistant, vt: VtApi
) -> None:
    vt.request_error = Boom("VT's own error")
    assert vt_asks_decider(hass) is False


async def test_without_vt_nobody_asks_a_decider(hass: HomeAssistant) -> None:
    assert vt_asks_decider(hass) is False


# --- a registration the package cannot describe -----------------------------------------------


async def test_a_package_without_the_already_registered_error_takes_nothing_and_says_so(
    hass: HomeAssistant,
    vt: VtApi,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The plugin cannot tell a refusal from a taken place without the package's errors: it
    registers nothing, leaves VT to decide by its thresholds and says "not supported"."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    monkeypatch.delattr(vtherm_api, "CentralBoilerDeciderAlreadyRegisteredError")
    decider = make(hass, vt_heat=lambda: True)
    decider.start()
    decider.follow(True, NOW)
    assert decider.state is DeciderState.NOT_SUPPORTED
    assert vt.get_central_boiler_decider() is None  # nothing registered
    assert vt.plugin_requests == 0  # VT asked nothing
    assert decider.would_call is True  # VT's own helper tells what its thresholds do
    assert warned(caplog) == []


async def test_a_package_without_the_errors_never_answers_no_from_a_place_it_does_not_hold(
    hass: HomeAssistant, vt: VtApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With nothing registered VT asks nobody: the plugin's answer, if it is ever asked, holds
    no heat back that VT then obeys — VT decides by its thresholds."""
    monkeypatch.delattr(vtherm_api, "CentralBoilerDeciderAlreadyRegisteredError")
    decider = make(hass)
    decider.start()
    decider.follow(True, NOW)
    assert vt.core is not None
    assert vt.get_central_boiler_decider() is None
    vt.core.decide()
    assert vt.core.heat is vt.core.threshold  # the thresholds decided


# --- the holder of the place cannot be read ---------------------------------------------------


async def test_a_holder_that_cannot_be_read_leaves_the_decider_where_it_was_and_raises_nothing(
    hass: HomeAssistant,
    vt: VtApi,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Another plugin holds the place; then VT's API fails when asked who holds it. Each step
    keeps the state it had, warns once, and the rooms' call is not taken for VT's."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    vt.register_central_boiler_decider(other_decider())
    decider = make(hass)
    decider.start()
    assert decider.state is DeciderState.OTHER
    await hass.async_block_till_done()  # VT's own pending decision is over first
    monkeypatch.setattr(vt, "get_central_boiler_decider", _boom)
    for step in range(3):
        decider.follow(True, NOW + step)
    assert decider.state is DeciderState.OTHER
    assert decider.rooms_decide is False  # cannot be told: the helper alone tells
    assert len(warned(caplog)) == 1  # a warning once, then only for debugging
    assert vt.plugin_requests == 0


async def test_a_holder_that_cannot_be_read_does_not_stop_the_decider_from_being_stopped(
    hass: HomeAssistant, vt: VtApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    vt.register_central_boiler_decider(other_decider())
    decider = make(hass)
    decider.start()
    await hass.async_block_till_done()
    monkeypatch.setattr(vt, "get_central_boiler_decider", _boom)
    decider.follow(False, NOW)
    decider.stop()
    assert decider.state is DeciderState.OFF
    assert decider.rooms_decide is False


# --- the look at Zone Boiler Demand fails while the plugin holds the place ---------------------


async def test_a_look_that_fails_while_the_plugin_holds_the_place_keeps_its_hold_and_its_answer(
    hass: HomeAssistant,
    vt: VtApi,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Looking at Zone Boiler Demand's entries raises in a step. No crash, one warning, the
    plugin still holds the place, and what it holds back it keeps answering "no" to: the hold of
    heating is never left hanging because a look at the neighbours failed."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    decider = make(hass)
    decider.start()
    assert decider.state is DeciderState.US
    await hass.async_block_till_done()
    monkeypatch.setattr(boiler_decider, "zone_boiler_demand_set_up", _boom)
    for step in range(3):
        decider.follow(True, NOW + step)
    assert decider.state is DeciderState.US
    assert vt.get_central_boiler_decider() is decider
    assert decider.decide_central_boiler(asked(True)) is False
    assert len(warned(caplog)) == 1
    decider.stop()
    assert decider.state is DeciderState.OFF
    assert vt.get_central_boiler_decider() is None  # taken away as it stops


# --- rooms never decide without the decider ---------------------------------------------------


@pytest.mark.parametrize("held", [True, False, None])
async def test_without_vt_no_step_of_the_decider_crashes_whatever_is_held(
    hass: HomeAssistant, held: bool | None
) -> None:
    decider: BoilerDecider = make(hass)
    decider.start()
    decider.follow(held, NOW)
    assert decider.state is DeciderState.WAITING
    assert decider.would_call is None
    assert decider.rooms_decide is False
    decider.stop()
