"""O10 (J4 finding): the Boiler page's drawing tells a user with no pump signal to pick one in
"Pump running" — a field a relay-driven boiler that reads nothing else is never shown. The
settings' answer, ``pump_signal_offered``, and the installation view's ``pump_offered`` that
carries it to the page. Written from the contract, not from the code: the function says what
``signal_shown`` says of the pump signal at the advanced level, whatever the options hold."""

from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.websocket_api import installation_view

from .harness import FakeBoiler
from .test_setup import entry_for, setup

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

PUMP = "pump_running"
RELAY_ONLY = {"flame": "binary_sensor.f", "flow": "sensor.w", "outdoor": "sensor.o"}


def offered(options: dict[str, Any]) -> bool:
    from custom_components.vtherm_smart_boiler.config_flow import pump_signal_offered

    return pump_signal_offered(options)


def shown_at_advanced(options: dict[str, Any]) -> bool:
    """What the settings do for the pump signal at the advanced level."""
    from custom_components.vtherm_smart_boiler.config_flow import SIGNAL_FIELDS, signal_shown

    return signal_shown({**options, "level": "advanced"}, PUMP, SIGNAL_FIELDS[PUMP][1])


def relay(answer: Any = ..., signals: Any = ...) -> dict[str, Any]:
    boiler: dict[str, Any] = {"connection": "relay"}
    if answer is not ...:
        boiler["relay_reads_boiler"] = answer
    result: dict[str, Any] = {"boiler": boiler}
    if signals is not ...:
        result["signals"] = signals
    return result


@pytest.mark.parametrize(
    "connection", ["opentherm_gw", "otgw_mqtt", "esphome", "ems_esp", "other_entity"]
)
def test_a_boiler_not_driven_by_a_relay_is_offered_the_pump_signal(connection: str) -> None:
    options = {"boiler": {"connection": connection}, "signals": dict(RELAY_ONLY)}
    assert offered(options) is True
    assert shown_at_advanced(options) is True


def test_a_relay_that_also_reads_the_boiler_is_offered_it() -> None:
    options = relay(True, RELAY_ONLY)
    assert offered(options) is True
    assert shown_at_advanced(options) is True
    # The answer holds with no signal mapped at all.
    assert offered(relay(True)) is True


def test_a_relay_that_reads_nothing_else_is_not_offered_it() -> None:
    for options in (relay(False, RELAY_ONLY), relay(False), relay(False, {})):
        assert offered(options) is False
        assert shown_at_advanced(options) is False
    # A stored No stays, whatever else is mapped: the answer is the user's.
    options = relay(False, RELAY_ONLY | {"pressure": "sensor.p"})
    assert offered(options) is False
    assert shown_at_advanced(options) is False


def test_a_relay_with_no_stored_answer_follows_its_signals() -> None:
    # Only what a relay reads: the default, No.
    for options in (relay(signals=RELAY_ONLY), relay(), relay(signals={})):
        assert offered(options) is False
        assert shown_at_advanced(options) is False
    # A signal beyond the relay's own mapped: Yes, as relay_reads_boiler derives it.
    for key in (PUMP, "modulation", "pressure"):
        options = relay(signals=RELAY_ONLY | {key: "sensor.x"})
        assert offered(options) is True, key
        assert shown_at_advanced(options) is True, key


@pytest.mark.parametrize("stored", ["yes", "True", "false", "", 1, 0, 2.5, None, [], {}, ["x"]])
def test_a_stored_answer_of_the_wrong_type_falls_back_as_the_relay_question_does(
    stored: Any,
) -> None:
    from custom_components.vtherm_smart_boiler.config_flow import relay_reads_boiler

    for signals in (RELAY_ONLY, RELAY_ONLY | {"modulation": "sensor.m"}):
        options = relay(stored, signals)
        assert relay_reads_boiler(options) is ("modulation" in signals)  # not taken as given
        assert offered(options) is ("modulation" in signals), (stored, signals)
        assert shown_at_advanced(options) is offered(options)


@pytest.mark.parametrize(
    "options",
    [
        {},
        {"signals": dict(RELAY_ONLY)},
        {"boiler": {}},
        {"boiler": None},
        {"boiler": "relay"},
        {"boiler": ["connection", "relay"]},
        {"boiler": 7, "signals": "garbage"},
        {"boiler": {"connection": None}},
        {"boiler": {"connection": ""}},
        {"boiler": {"connection": 42}},
        {"boiler": {"connection": ["relay"]}},
        {"boiler": {"connection": "Relay"}},  # not a route's id: none stored
        {"boiler": {"connection": " relay"}},
        {"boiler": {"connection": "no such route!"}},
        {"boiler": {"connection": "no_such_route"}},  # a route's form, but no relay
        {"boiler": {"connection": "no_such_route", "relay_reads_boiler": False}},
    ],
)
def test_options_missing_or_holding_no_known_connection_do_not_crash_and_offer_it(
    options: dict[str, Any],
) -> None:
    before = copy.deepcopy(options)
    assert offered(options) is True  # not a relay: the field is there to pick
    assert shown_at_advanced(options) is True
    assert options == before  # read only


@pytest.mark.parametrize("signals", ["garbage", None, 5, ["flame"], {}])
def test_a_signals_section_of_another_shape_reads_as_no_signals(signals: Any) -> None:
    # A relay with no stored answer and nothing mapped: the default, No.
    options = relay(signals=signals)
    assert offered(options) is False
    assert shown_at_advanced(options) is False
    assert offered(relay(True, signals)) is True


def test_the_answer_is_the_advanced_levels_whatever_the_level_stored() -> None:
    # The pump signal is an advanced field; the page asks whether it could be picked at all.
    for level in ("simple", "advanced", None, "garbage", 3):
        for options, expected in (
            ({"boiler": {"connection": "opentherm_gw"}}, True),
            (relay(False, RELAY_ONLY), False),
            (relay(True, RELAY_ONLY), True),
        ):
            with_level = {**options, "level": level}
            assert offered(with_level) is expected, (level, options)
    simple = {"boiler": {"connection": "opentherm_gw"}, "level": "simple"}
    assert offered(simple) is True


def test_the_answer_agrees_with_the_settings_over_every_combination() -> None:
    connections = (None, "relay", "opentherm_gw", "esphome", "nonsense", 3)
    answers = (..., True, False, "yes", None)
    signal_sets = (..., {}, RELAY_ONLY, RELAY_ONLY | {"pressure": "sensor.p"}, "garbage")
    for connection in connections:
        for answer in answers:
            for signals in signal_sets:
                boiler: dict[str, Any] = {}
                if connection is not None:
                    boiler["connection"] = connection
                if answer is not ...:
                    boiler["relay_reads_boiler"] = answer
                options: dict[str, Any] = {"boiler": boiler}
                if signals is not ...:
                    options["signals"] = signals
                assert offered(options) is shown_at_advanced(options), options


# ------------------------------------------------------------------ the installation view


async def view_of(
    hass: HomeAssistant, boiler_section: dict[str, Any] | None = None
) -> dict[str, Any]:
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler)
    if boiler_section is not None:
        entry = MockConfigEntry(
            domain=DOMAIN,
            title="Boiler",
            data={},
            options={**entry.options, "boiler": boiler_section},
        )
    await setup(hass, entry)
    return installation_view(hass, entry.runtime_data)


async def test_the_view_says_a_pump_signal_is_offered_where_there_is_no_relay(
    hass: HomeAssistant,
) -> None:
    found = await view_of(hass)  # no connection stored
    assert found["pump_offered"] is True


async def test_the_view_says_a_pump_signal_is_offered_to_a_gateway(hass: HomeAssistant) -> None:
    found = await view_of(hass, {"connection": "opentherm_gw"})
    assert found["pump_offered"] is True


async def test_the_view_says_a_relay_that_reads_nothing_else_is_not_offered_one(
    hass: HomeAssistant,
) -> None:
    found = await view_of(hass, {"connection": "relay", "relay_reads_boiler": False})
    assert found["pump_offered"] is False


async def test_the_view_says_a_relay_that_also_reads_the_boiler_is_offered_one(
    hass: HomeAssistant,
) -> None:
    found = await view_of(hass, {"connection": "relay", "relay_reads_boiler": True})
    assert found["pump_offered"] is True


async def test_the_view_of_a_relay_with_no_stored_answer_follows_its_signals(
    hass: HomeAssistant,
) -> None:
    # Only a relay's own signals mapped (the entry's flame and flow): the default, No.
    found = await view_of(hass, {"connection": "relay"})
    assert found["pump_offered"] is False
