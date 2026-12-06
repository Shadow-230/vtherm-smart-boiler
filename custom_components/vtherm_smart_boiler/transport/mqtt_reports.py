"""Reports heard on the boiler interface's own MQTT topics (I6, decision 9). Read only.

Home Assistant's MQTT entities write a state only when it changes, so a steady value keeps an old
``last_reported`` though its device repeats it. The OTGW firmware repeats every value it reads on
the boiler's line at least every 60 s, each on its own topic under ``<top>/value/<node>/`` — and
only while the boiler's data reach it (its ESP's own statistics live deeper, under
``otgw-firmware/``, and are not listened to). EMS-ESP publishes the boiler's values together, as
``<base>/boiler_data`` (and ``<base>/boiler_data_dhw`` in its single-topic format), every 10 s by
default — or only on a change, where its publish time is 0. The plugin subscribes to those topics
itself and takes the time of the last message that holds a signal's value as that signal's report
time, for the signals whose entity is an MQTT entity: one of another integration is not this
device's. A message holds a value (I19.4, ``core.freshness.signals_reported``): on the firmware's
topics, where it is not empty; on EMS-ESP's boiler data, a JSON object, where it holds the
signal's field. An empty, unreadable or field-less message reports nothing, so a device that
keeps sending without a value lets that value's age run.

The topics and fields come from the connection's device file (T8 of the device templates:
``readings.listen`` under ``readings.listen_prefix``; I19.4: ``readings.fields``), or, where no
checked file gives the connection, from the code's own list
(``control_config.CONNECTION_READINGS``). Topic names: the OTGW firmware 1.7.5
(``research/diy/otgw-firmware/v1.7.5/OTGW-Core.h`` and ``OTGW-Core.ino``: the OpenTherm labels and
the status bits); EMS-ESP's documentation ("Configuring": the nested and single-topic formats).
What the plugin does with the times — a limit only for a source seen repeating an unchanged value
— is ``core.freshness``'s.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Mapping
from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from ..core.device_template import heard_on
from ..core.freshness import signals_reported
from ..core.signals import Signal

if TYPE_CHECKING:
    from homeassistant.components.mqtt import ReceiveMessage
    from homeassistant.core import HomeAssistant

    from ..control_config import ConnectionReadings

_LOGGER = logging.getLogger(__name__)


def report_topics(
    readings: ConnectionReadings,
    setup: Mapping[str, str | None],
    signals: Iterable[Signal],
) -> dict[str, frozenset[Signal]]:
    """Each topic to listen to, with the signals a message on it may report, as the connection's
    readings give them (T8): the OTGW firmware's, one per signal; EMS-ESP's boiler data, each
    signal that has a field there (I19.4). ``setup``: the topics the entry stores, a field
    without a value left out; none where the prefix names one the entry lacks."""
    given = {key: value for key, value in setup.items() if value}
    heard = heard_on(
        readings.listen_prefix,
        readings.listen,
        given,
        (signal.value for signal in signals),
        dict(readings.fields),
    )
    return {topic: frozenset(Signal(s) for s in found) for topic, found in heard.items()}


def mqtt_signals(hass: HomeAssistant, mapping: Mapping[Signal, str]) -> frozenset[Signal]:
    """The mapped signals whose entity Home Assistant's MQTT integration registered: only those
    can be the device's own topics'."""
    registry = er.async_get(hass)
    found = set()
    for signal, entity_id in mapping.items():
        registered = registry.async_get(entity_id)
        if registered is not None and registered.platform == "mqtt":
            found.add(signal)
    return frozenset(found)


class MqttReports:
    """The last message heard holding each signal's value, by wall-clock time; nothing until
    started."""

    def __init__(self) -> None:
        self.heard: dict[Signal, float] = {}
        self._unsubscribe: list[Callable[[], None]] = []

    async def async_start(
        self,
        hass: HomeAssistant,
        topics: Mapping[str, frozenset[Signal]],
        fields: Mapping[str, str] | None = None,
    ) -> bool:
        """Subscribe to each topic; ``False`` where MQTT cannot be used — the report times stay
        Home Assistant's own, availability only. ``fields``: each signal's field where the topics
        are JSON (``ConnectionReadings.message_fields``); ``None`` where each carries one value.
        Payloads come as bytes: whether one is UTF-8 is judged with the rest of it."""
        if not topics:
            return False
        from homeassistant.components import mqtt
        from homeassistant.exceptions import HomeAssistantError

        for topic, signals in topics.items():
            try:
                unsubscribe = await mqtt.async_subscribe(
                    hass, topic, self._heard(signals, fields), qos=0, encoding=None
                )
            except HomeAssistantError as err:  # MQTT not set up or disabled: availability only
                _LOGGER.warning("Could not listen to %s for report times: %s", topic, err)
                self.stop()
                return False
            self._unsubscribe.append(unsubscribe)
        return True

    def _heard(
        self, signals: frozenset[Signal], fields: Mapping[str, str] | None
    ) -> Callable[[ReceiveMessage], None]:
        @callback
        def heard(message: ReceiveMessage) -> None:
            found = signals_reported(message.payload, (s.value for s in signals), fields)
            if not found:
                return
            now = dt_util.utcnow().timestamp()
            for signal in signals:
                if signal.value in found:
                    self.heard[signal] = now

        return heard

    def stop(self) -> None:
        for unsubscribe in self._unsubscribe:
            unsubscribe()
        self._unsubscribe = []
