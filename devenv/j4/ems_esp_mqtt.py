"""J4's N11 (L48): EMS-ESP's boiler data heard on the bench's own MQTT broker, on the entity
instance — what #369 (I19.4) changed, shown on a real Home Assistant with a real broker.

Home Assistant writes an MQTT entity only when its value changes, so the plugin listens to the
device's own topics and takes a message's time as a signal's report — only where the message holds
the signal's value (``transport/mqtt_reports.py``, ``core/freshness.py``): on EMS-ESP's boiler
data, a JSON object holding the signal's field. An empty, an unreadable or a field-less message
reports nothing, so a device that keeps sending without the value lets the value's age run, and
past the limit its repeats earned the signal goes stale.

The bench: compose.yaml's ``mqtt`` service (Eclipse Mosquitto, started with its profile), Home
Assistant's MQTT entry on it (``setup_instance.py mqtt``), and the entity instance's MQTT sensor
for the return temperature from EMS-ESP's nested ``ems-esp/boiler_data`` (``rettemp``, the field
the plugin's ``device_templates/ems_esp.yaml`` names; ``devenv/config/entity.yaml``), which
ignores a message without its field. N11 sets the entry up as EMS-ESP — its base topic the form's
default, ``ems-esp`` —, maps the return to that sensor, and sends the messages itself through Home
Assistant's ``mqtt.publish``, as EMS-ESP does every 10 s by default. It puts the return's mapping
and the entity instance's base back at its end. Without the broker's entry or the sensor it is not
run, and says what is missing (devenv/README.md).

Usage: HA_INSTANCE=7 scripts/env.sh python devenv/j4/ems_esp_mqtt.py N11
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from collections.abc import Awaitable, Callable, Sequence

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from paths import EMS_ESP_FILE, _back_to_base, _connected_as, _device_file, options_walk
from run import SCENARIOS, NotRun, Run, main
from walk import save_options

PLUGIN = "vtherm_smart_boiler"
MQTT = "mqtt"
# EMS-ESP's base topic as the "Boiler interface" form suggests it, and its nested boiler data.
TOPIC = "ems-esp/boiler_data"
SIGNAL = "return"  # the plugin's signal, in its "Heating" panel
FIELD = "rettemp"  # its field in EMS-ESP's boiler data (ems_esp.yaml)
SENSOR_ID = "j4_ems_esp_rettemp"  # entity.yaml's MQTT sensor, by its unique ID
RETURN_C = 35.0
EVERY_S = 10.0  # EMS-ESP's default publish interval
# The plugin's own numbers (``core/freshness.py``, ``const.TICK_SECONDS``; tests/test_j4_config.py
# holds them equal): a source earns its limit after HEARTBEATS_NEEDED unchanged repeats seen at its
# looks, at least every LOOK_S, and the limit is never under the floor.
HEARTBEATS_NEEDED = 4
LOOK_S = 30.0
FRESHNESS_FLOOR_S = 600.0
# Valid messages first, for twice the looks the plugin needs to see the heartbeats; then the
# messages without the value, until the return goes stale — past the floor, a few looks more;
# then a valid one, until it is fresh again.
VALID_FOR_S = 2 * (HEARTBEATS_NEEDED + 1) * LOOK_S
STALE_WITHIN_S = FRESHNESS_FLOOR_S + 6 * LOOK_S
FRESH_WITHIN_S = 4 * LOOK_S


def valid() -> str:
    """EMS-ESP's boiler data, as it publishes them, with the return's field."""
    return json.dumps({"burngas": "off", "curflowtemp": 40.5, FIELD: RETURN_C, "syspress": 1.5})


# The messages that hold no return: an empty one, an unreadable one (cut off) and one with the
# boiler's other values but not the return's.
WITHOUT = (
    "",
    '{"burngas": "off", "curflowtemp": 40.5, "rettemp": 35',
    json.dumps({"burngas": "off", "curflowtemp": 40.5, "syspress": 1.5}),
)


async def publish(r: Run, payload: str) -> None:
    await r.ha.call(MQTT, "publish", topic=TOPIC, payload=payload)


async def return_status(r: Run) -> str | None:
    """The return's health as the plugin shows it: "ok", "stale", "unavailable" … (the "signal
    problems" sensor's ``signals``)."""
    return ((await r.attr("signal_problems", "signals")) or {}).get(SIGNAL)


async def sensor(r: Run) -> str | None:
    """The entity instance's MQTT sensor for the return, from the entity registry."""
    registry = await r.ha.ws_cmd({"type": "config/entity_registry/list"})
    return next(
        (
            e["entity_id"]
            for e in registry
            if e.get("platform") == MQTT and e.get("unique_id") == SENSOR_ID
        ),
        None,
    )


async def ready(r: Run) -> str:
    """The MQTT sensor, once Home Assistant's MQTT entry runs; not run otherwise."""
    _status, entries = await r.ha.rest("GET", "/api/config/config_entries/entry")
    loaded = [e for e in entries if e["domain"] == MQTT and e.get("state") == "loaded"]
    if not loaded:
        raise NotRun(
            "no MQTT entry running: start the broker and run setup_instance.py mqtt "
            "(devenv/README.md, L48)"
        )
    found = await sensor(r)
    if found is None:
        raise NotRun(
            f"no MQTT sensor {SENSOR_ID}: deploy the instance with this commit's entity.yaml"
        )
    return found


async def sending(
    r: Run,
    payloads: Sequence[str],
    seconds: float,
    until: Callable[[], Awaitable[bool]] | None = None,
) -> float | None:
    """``payloads`` in turn, one every ``EVERY_S``, for ``seconds``; with ``until``, only until it
    holds: when it did (from the first message), else ``None``."""
    start = time.time()
    k = 0
    while time.time() - start < seconds:
        await publish(r, payloads[k % len(payloads)])
        k += 1
        if until is not None and await until():
            return time.time() - start
        await r.ha.wait(EVERY_S)
    return None


async def _shows(r: Run, entity_id: str, value: float) -> bool:
    try:
        return abs(float(await r.s(entity_id)) - value) < 0.05
    except TypeError, ValueError:
        return False


async def N11(r: Run):
    """EMS-ESP's boiler data over MQTT (L48, #369): the entry set up as EMS-ESP, the return read
    from an MQTT sensor on the bench's broker; valid messages every 10 s report it — repeated
    unchanged, they earn its limit —, then empty, unreadable and field-less ones every 10 s
    report nothing: the return goes stale past the limit though messages keep coming, and Home
    Assistant's sensor keeps its value; a valid one makes it fresh again"""
    entity = await ready(r)
    entry_id = (await r.ha.entry(PLUGIN))["entry_id"]
    shown = await save_options(r.ha.rest, entry_id, {}, ("heating",))
    before = (shown.get("seen") or {}).get("heating", {}).get(SIGNAL)
    try:
        await _device_file(r, EMS_ESP_FILE)
        await publish(r, valid())  # the sensor has its value before it is mapped
        got = await r.ha.until(lambda: _shows(r, entity, RETURN_C), 30, 2)
        r.check(got is not None, f"Home Assistant hears the broker: {entity} {await r.s(entity)}")
        await _connected_as(r, "ems_esp", {"ch_entity": None, "hand_back": "timeout"})
        await options_walk(r, {"heating": {SIGNAL: entity}})
        await sending(r, [valid()], VALID_FOR_S)
        status = await return_status(r)
        r.check(status == "ok", f"valid messages: the return reported, {status}")
        # The last valid message, the others at once after it: their time counts from it.
        await publish(r, valid())
        stale = await sending(r, WITHOUT, STALE_WITHIN_S, lambda: _status_is(r, "stale"))
        r.check(
            stale is not None and stale >= FRESHNESS_FLOOR_S - EVERY_S,
            f"empty, unreadable and field-less messages report nothing: the return stale "
            f"{'never' if stale is None else f'{round(stale)} s'} after the last valid one "
            f"(the limit at least {FRESHNESS_FLOOR_S:g} s), {await return_status(r)}",
        )
        r.check(
            await _shows(r, entity, RETURN_C),
            f"Home Assistant's sensor kept its value through them: {await r.s(entity)}",
        )
        fresh = await sending(r, [valid()], FRESH_WITHIN_S, lambda: _status_is(r, "ok"))
        r.check(
            fresh is not None,
            f"a valid message reports it again: {await return_status(r)} "
            f"({'not within ' + str(round(FRESH_WITHIN_S)) if fresh is None else round(fresh)} s)",
        )
    finally:
        try:
            await options_walk(r, {"heating": {SIGNAL: before}})
        finally:
            await _back_to_base(r)


async def _status_is(r: Run, status: str) -> bool:
    return await return_status(r) == status


def _register() -> None:
    new = {f.__name__: f for f in (N11,)}
    taken = sorted(set(new) & set(SCENARIOS))
    if taken:  # another module's scenario of the same name would be replaced without a word
        raise RuntimeError(f"scenario names taken twice: {taken}")
    SCENARIOS.update(new)


_register()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
