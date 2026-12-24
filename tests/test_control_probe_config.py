"""W32 (Q2 point 9): which connection may probe the boiler's setpoint.

A steady warmer read-back is probed — read-back + 2 °C asked for once — only where the read-back
is the boiler's own report: EMS-ESP, the boiler's own module and an entity the user picks, each
with a read-back of its own. Never over ESPHome, the OpenTherm gateway (through ``opentherm_gw``
or the firmware's MQTT) or a relay, whose read-back repeats what was sent; never for a connection
the code does not know, for an entry that stored none, or without a read-back.
"""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.control_config import (
    Connection,
    WritePath,
    parse_control,
    probe_allowed,
)

from .test_control_config import (
    EMS_ESP,
    ENTITY,
    OTGW,
    RADIATORS,
    RELAY,
)

SEPARATE = {"confirmed_entity": "sensor.boiler_report"}  # a read-back that is not the entity


def probe_of(data: dict[str, Any], connection: str | None) -> bool:
    return parse_control(data, RADIATORS, None, connection=connection).loop.setpoint_guard.probe


@pytest.mark.parametrize(
    ("data", "connection", "allowed"),
    [
        # Where the entity written to is itself the boiler's report.
        (EMS_ESP, Connection.EMS_ESP, True),
        (EMS_ESP | {"confirmed_entity": "sensor.ems_report"}, Connection.EMS_ESP, True),
        # The boiler's own module and another entity: with a read-back of their own.
        (ENTITY | SEPARATE, Connection.OTHER_ENTITY, True),
        (ENTITY | SEPARATE, "boiler_module", True),
        # ... and not where the read-back is the entity written to, which shows what it was given.
        (ENTITY | {"confirmed_entity": ENTITY["setpoint_entity"]}, Connection.OTHER_ENTITY, False),
        (ENTITY | {"confirmed_entity": ENTITY["setpoint_entity"]}, "boiler_module", False),
        # No read-back, or an empty one.
        (EMS_ESP | {"confirmed_entity": None}, Connection.EMS_ESP, False),
        (EMS_ESP | {"confirmed_entity": ""}, Connection.EMS_ESP, False),
        (ENTITY | {"confirmed_entity": None}, Connection.OTHER_ENTITY, False),
        # Never: ESPHome, the gateway through either path, a relay, read only.
        (ENTITY | SEPARATE | {"esphome_safe_start": True}, Connection.ESPHOME, False),
        (OTGW, Connection.OPENTHERM_GW, False),
        (
            OTGW | {"write_path": "otgw_mqtt", "mqtt_top": "OTGW", "mqtt_node": "otgw"},
            Connection.OTGW_MQTT,
            False,
        ),
        (RELAY, Connection.RELAY, False),
        (ENTITY | SEPARATE, Connection.READ_ONLY, False),
        # An entry stored before the connection question, a connection added later, nonsense.
        (EMS_ESP | SEPARATE, None, False),
        (ENTITY | SEPARATE, "diyless", False),
        (ENTITY | SEPARATE, "", False),
        (ENTITY | SEPARATE, "OTHER_ENTITY", False),
    ],
)
def test_only_a_read_back_that_is_the_boilers_own_report_is_probed(
    data: dict[str, Any], connection: str | None, allowed: bool
) -> None:
    assert probe_of(data, connection) is allowed


@pytest.mark.parametrize(
    "path", [WritePath.OPENTHERM_GW, WritePath.OTGW_MQTT, WritePath.RELAY], ids=lambda p: p.value
)
@pytest.mark.parametrize(
    "connection", [Connection.EMS_ESP, Connection.OTHER_ENTITY, "boiler_module"]
)
def test_a_gateway_or_a_relay_path_never_probes_whatever_connection_is_stored(
    path: WritePath, connection: str
) -> None:
    """The write path is what writes: a contradicting connection stored beside it (a hand edit,
    an older save) does not make the gateway's echo a boiler's report."""
    assert (
        probe_allowed(
            connection, path, {"confirmed_entity": "sensor.x", "setpoint_entity": "number.y"}
        )
        is False
    )


@pytest.mark.parametrize("bad", [None, "", [], {}, 0, False])
@pytest.mark.parametrize("connection", [Connection.EMS_ESP, Connection.OTHER_ENTITY])
def test_a_read_back_that_is_empty_never_probes(bad: Any, connection: str) -> None:
    """Nothing where the read-back's entity belongs (none picked, an empty text, an empty or zero
    value a hand edit left): no crash, and nothing to probe through."""
    data = ENTITY | {"confirmed_entity": bad}
    options = parse_control(data, RADIATORS, None, connection=connection)
    assert options.loop.setpoint_guard.probe is False


def test_the_probe_is_off_in_the_options_nothing_was_stored_for() -> None:
    """Not configured, or an entry with no control section at all: the guard probes nothing."""
    options = parse_control({}, RADIATORS, None)
    assert options.loop.setpoint_guard.probe is False
