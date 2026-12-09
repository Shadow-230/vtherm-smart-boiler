"""I22: "heat hot water now" as a request. A press — the page, the button, the action — turns the
request on; the user's automation acts on the binary sensor; the plugin turns it off once "hot
water active" turns on, or after 5 minutes, journals both, and never turns it on again after a
restart. Refused, with its reason, where the boiler heats no hot water, a request is on, or the
boiler already charges; an administrator's or an automation's only. Nothing is written to the
boiler: every test checks that no action outside the plugin's own was called."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import probatio as vol
import pytest
from homeassistant.const import EVENT_CALL_SERVICE
from homeassistant.core import Context, Event, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.vtherm_smart_boiler import hot_water_request as runner_module
from custom_components.vtherm_smart_boiler.const import DOMAIN, HOT_WATER_REQUEST_ENDED_EVENT
from custom_components.vtherm_smart_boiler.core.hot_water_request import LIMIT_S
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.core.stuck_draw import STUCK_DRAW_S

from .harness import FakeBoiler
from .test_setup import entry_for

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

START = datetime(2026, 2, 1, 6, 0, tzinfo=UTC)
T0 = START.timestamp()
TANK = "sensor.tank"
CONFIRMED = "sensor.tank_setpoint"
CONTROL = "number.dhw_setpoint"
CELSIUS = {"unit_of_measurement": "°C", "device_class": "temperature"}


class Tank:
    """The boiler's hot water as a test drives it, and every action called that is not the
    plugin's own (``foreign``): the request must call none. The user's setpoint number takes
    ``number.set_value`` as an optimistic MQTT number does, confirmed by the boiler
    (``CONFIRMED``) unless ``confirm`` is off; ``fail`` makes the action fail."""

    def __init__(self, hass: HomeAssistant, signals: tuple[Signal, ...] | None = None) -> None:
        self.hass = hass
        self.written: list[float] = []
        self.fail = False
        self.confirm = True
        self.foreign: list[str] = []
        mapped = signals or (Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE)
        self.boiler = FakeBoiler(hass, mapped)
        values: dict[Signal, float | bool | None] = {Signal.FLAME: False, Signal.FLOW: 30.0}
        if Signal.DHW_ACTIVE in mapped:
            values[Signal.DHW_ACTIVE] = False
        self.boiler.set_many(values)
        hass.services.async_register("number", "set_value", self._set_value)
        self.set_control(55.0)
        self.set(CONFIRMED, 55.0)
        self.set(TANK, 50.0)

        @callback
        def called(event: Event) -> None:
            domain = event.data.get("domain")
            if domain not in (DOMAIN, "button"):
                self.foreign.append(f"{domain}.{event.data.get('service')}")

        hass.bus.async_listen(EVENT_CALL_SERVICE, called)

    async def _set_value(self, call: Any) -> None:
        value = float(call.data["value"])
        self.written.append(value)
        if self.fail:
            from homeassistant.exceptions import HomeAssistantError

            raise HomeAssistantError("the gateway did not answer")
        self.set_control(value)
        if self.confirm:
            self.set(CONFIRMED, value)

    def set(self, entity: str, value: float | None) -> None:
        state = "unavailable" if value is None else str(value)
        self.hass.states.async_set(entity, state, CELSIUS)

    def set_control(self, value: float | str, **attributes: Any) -> None:
        shown = {"min": 40, "max": 65, "step": 1, "unit_of_measurement": "°C", **attributes}
        self.hass.states.async_set(CONTROL, str(value), shown)

    def charge(self, on: bool | None) -> None:
        self.boiler.set(Signal.DHW_ACTIVE, on)


def tank_entry(tank: Tank, dhw: str = "storage", **signals: str) -> MockConfigEntry:
    entry = entry_for(tank.boiler)
    mapped = {
        "dhw_temperature": TANK,
        "dhw_setpoint": CONFIRMED,
        "dhw_setpoint_control": CONTROL,
        **signals,
    }
    options = {
        **entry.options,
        "boiler": {"dhw": dhw},
        "signals": {**entry.options["signals"], **{k: v for k, v in mapped.items() if v}},
    }
    return MockConfigEntry(
        domain=DOMAIN, title="Boiler", data={}, options=options, minor_version=33
    )


async def settle(hass: HomeAssistant) -> None:
    for _ in range(3):
        await hass.async_block_till_done()
        await asyncio.sleep(0)


async def advance(hass: HomeAssistant, freezer: Any, seconds: float, step: float = 5.0) -> None:
    elapsed = 0.0
    while elapsed < seconds:
        freezer.tick(step)
        elapsed += step
        async_fire_time_changed(hass)
        await settle(hass)


async def set_up(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)


async def ask(hass: HomeAssistant, **context: Any) -> None:
    await hass.services.async_call(
        DOMAIN, "heat_hot_water_now", {}, blocking=True, context=Context(**context)
    )
    await settle(hass)


def store_key(entry: MockConfigEntry) -> str:
    return f"{DOMAIN}.{entry.entry_id}.hot_water_request"


def entity(hass: HomeAssistant, entry: MockConfigEntry, domain: str, key: str) -> str | None:
    return er.async_get(hass).async_get_entity_id(domain, DOMAIN, f"{entry.entry_id}_{key}")


def sensor_state(hass: HomeAssistant, entry: MockConfigEntry) -> Any:
    found = entity(hass, entry, "binary_sensor", "hot_water_request")
    assert found is not None
    return hass.states.get(found)


def journal(entry: MockConfigEntry) -> list[dict[str, Any]]:
    from custom_components.vtherm_smart_boiler.core.journal import entry_to_stored

    found = entry.runtime_data.journal.entries
    return [entry_to_stored(e) for e in found if e.kind.value.startswith("hot_water_request")]


def moment(t: float | None) -> str | None:
    return None if t is None else datetime.fromtimestamp(t, UTC).isoformat()


class Ends:
    """I25.1: the event ``vtherm_smart_boiler_hot_water_request_ended`` as an automation gets it,
    each with the request's sensor as it stood then — off already, so an automation's condition
    "no request on" holds."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.events: list[dict[str, Any]] = []
        self.sensor_then: list[str | None] = []
        hass.bus.async_listen(HOT_WATER_REQUEST_ENDED_EVENT, self._ended)

    @callback
    def _ended(self, event: Event) -> None:
        self.events.append(dict(event.data))
        registry = er.async_get(self.hass)
        found = [
            e.entity_id
            for e in registry.entities.values()
            if e.platform == DOMAIN and e.unique_id.endswith("_hot_water_request")
        ]
        state = self.hass.states.get(found[0]) if found else None
        self.sensor_then.append(None if state is None else state.state)

    @staticmethod
    def told(
        outcome: str, asked: float, ended: float, charge: float | None = None
    ) -> dict[str, Any]:
        """The event's data, exactly: these four keys and no other."""
        return {
            "outcome": outcome,
            "asked_at": moment(asked),
            "ended_at": moment(ended),
            "charge_at": moment(charge),
        }


@pytest.fixture
def tank(hass: HomeAssistant, freezer: Any) -> Tank:
    freezer.move_to(START)
    return Tank(hass)


async def test_a_press_asks_and_the_charge_turns_the_request_off(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """The press turns the binary sensor on at once, for an automation to act on; "hot water
    active" turning on turns it off, the charge's start told and journaled with the time to it.
    Nothing is written to the boiler."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    ends = Ends(hass)
    seen: list[str] = []
    sensor = entity(hass, entry, "binary_sensor", "hot_water_request")
    assert sensor is not None
    hass.bus.async_listen("state_changed", _collect(seen, sensor))
    assert sensor_state(hass, entry).state == "off"
    await ask(hass)
    state = sensor_state(hass, entry)
    assert state.state == "on"
    assert state.attributes["asked_at"] == START.isoformat()
    assert state.attributes["until"] == datetime.fromtimestamp(T0 + LIMIT_S, UTC).isoformat()
    assert state.attributes["last_outcome"] is None
    assert hass_storage[store_key(entry)]["data"]["asked_at"] == T0
    await advance(hass, freezer, 70)
    tank.charge(True)
    await settle(hass)
    state = sensor_state(hass, entry)
    assert state.state == "off"
    assert state.attributes["last_outcome"] == "charge_started"
    assert state.attributes["last_charge_at"] == datetime.fromtimestamp(T0 + 70, UTC).isoformat()
    view = entry.runtime_data.hot_water_request.view(T0 + 70)
    assert view["last"] == {
        "asked_at": T0,
        "ended_at": T0 + 70,
        "outcome": "charge_started",
        "charge_at": T0 + 70,
    }
    assert view["refusal"] == "charging"  # the boiler charges now
    assert seen == ["on", "off"]
    assert journal(entry) == [
        {"at": T0, "kind": "hot_water_request"},
        {
            "at": T0 + 70,
            "kind": "hot_water_request_end",
            "cause": "charge_started",
            "since": T0,
            "duration": 70,
        },
    ]
    assert hass_storage[store_key(entry)]["data"]["asked_at"] is None
    # I25.1: the end told once, the sensor off already.
    assert ends.events == [ends.told("charge_started", T0, T0 + 70, T0 + 70)]
    assert ends.sensor_then == ["off"]
    await advance(hass, freezer, LIMIT_S)
    assert sensor_state(hass, entry).state == "off"  # the limit's clock is gone with it
    assert len(journal(entry)) == 2
    # Ended twice: the limit's look and the stop find it off, and tell nothing more.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass)
    assert len(ends.events) == 1
    assert tank.foreign == []
    assert tank.written == []


def _collect(seen: list[str], entity_id: str) -> Any:
    @callback
    def changed(event: Event) -> None:
        if event.data["entity_id"] == entity_id and event.data["new_state"] is not None:
            state = event.data["new_state"].state
            if not seen or seen[-1] != state:
                seen.append(state)

    return changed


@pytest.mark.parametrize(
    ("signals", "reading", "outcome"),
    [
        ((Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE), False, "no_charge"),
        # Without a hot-water signal: off at the limit, the outcome not known.
        ((Signal.FLAME, Signal.FLOW), None, "unknown"),
        # Picked but unavailable at the end: not known either.
        ((Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE), None, "unknown"),
    ],
    ids=["read_off", "no_signal", "unavailable"],
)
async def test_the_limit_turns_the_request_off(
    hass: HomeAssistant,
    freezer: Any,
    signals: tuple[Signal, ...],
    reading: bool | None,
    outcome: str,
) -> None:
    freezer.move_to(START)
    tank = Tank(hass, signals)
    entry = tank_entry(tank)
    await set_up(hass, entry)
    ends = Ends(hass)
    await ask(hass)
    if Signal.DHW_ACTIVE in signals:
        tank.charge(reading)
    await advance(hass, freezer, LIMIT_S - 10)
    assert sensor_state(hass, entry).state == "on"
    await advance(hass, freezer, 10)
    state = sensor_state(hass, entry)
    assert state.state == "off"
    assert state.attributes["last_outcome"] == outcome
    assert state.attributes["last_charge_at"] is None
    assert journal(entry)[-1] == {
        "at": T0 + LIMIT_S,
        "kind": "hot_water_request_end",
        "cause": outcome,
        "since": T0,
    }
    assert ends.events == [ends.told(outcome, T0, T0 + LIMIT_S)]
    assert ends.sensor_then == ["off"]
    assert tank.foreign == []


async def test_a_press_is_refused_with_its_reason(hass: HomeAssistant, tank: Tank) -> None:
    """A second press while one is on, and a press while the boiler charges: refused in the
    user's words; the first request goes on from its own moment."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    tank.charge(True)
    await settle(hass)
    with pytest.raises(ServiceValidationError) as raised:
        await ask(hass)
    assert (raised.value.translation_domain, raised.value.translation_key) == (
        DOMAIN,
        "hot_water_request_charging",
    )
    assert sensor_state(hass, entry).state == "off"
    tank.charge(False)
    await ask(hass)
    with pytest.raises(ServiceValidationError) as raised:
        await ask(hass)
    assert raised.value.translation_key == "hot_water_request_already_on"
    assert entry.runtime_data.hot_water_request.state.asked_at == T0
    assert [e["kind"] for e in journal(entry)] == ["hot_water_request"]
    assert tank.foreign == []


@pytest.mark.parametrize("missing", [False, True], ids=["unavailable", "removed"])
async def test_a_press_with_the_signal_not_known_is_taken_and_told_unknown(
    hass: HomeAssistant, freezer: Any, tank: Tank, missing: bool
) -> None:
    """ "Hot water active" unavailable, or its entity removed, is no reason to refuse: the
    request is taken, and its outcome is not known at the limit where it stays so."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    if missing:
        hass.states.async_remove(tank.boiler.entity(Signal.DHW_ACTIVE))
    else:
        tank.charge(None)
    await settle(hass)
    await ask(hass)
    assert sensor_state(hass, entry).state == "on"
    await advance(hass, freezer, LIMIT_S)
    assert sensor_state(hass, entry).attributes["last_outcome"] == "unknown"
    assert tank.foreign == []


async def test_a_signal_stuck_on_is_no_charge(
    hass: HomeAssistant, freezer: Any, tank: Tank
) -> None:
    """ "Hot water active" read on for longer than its 2-hour rule is stuck, not a charge: the
    press is taken, and the request ends at the limit, its outcome not known."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    tank.charge(True)
    await settle(hass)
    coordinator = entry.runtime_data
    with pytest.raises(ServiceValidationError):
        await ask(hass)  # within its 2 hours: a charge
    await advance(hass, freezer, STUCK_DRAW_S + 60, step=600)
    await coordinator.async_refresh()
    await settle(hass)
    assert coordinator.hot_water_request.charging(T0 + STUCK_DRAW_S + 60) is None
    await ask(hass)
    await advance(hass, freezer, LIMIT_S)
    assert sensor_state(hass, entry).attributes["last_outcome"] == "unknown"
    assert tank.foreign == []


async def test_no_request_where_the_boiler_heats_no_hot_water(
    hass: HomeAssistant, tank: Tank, hass_ws_client: Any
) -> None:
    """A single-function boiler without a tank: no binary sensor, no button, no action; the
    page's start says why."""
    from .test_websocket import Client

    entry = tank_entry(tank, dhw="none")
    await set_up(hass, entry)
    assert entity(hass, entry, "binary_sensor", "hot_water_request") is None
    assert entity(hass, entry, "button", "heat_hot_water_now") is None
    assert not hass.services.has_service(DOMAIN, "heat_hot_water_now")
    assert await async_setup_component(hass, "websocket_api", {})
    admin = Client(await hass_ws_client(hass))
    answer = (await admin.ask("hot_water_request/start"))["result"]
    assert (answer["refused"], answer["available"], answer["on"]) == ("no_hot_water", False, False)
    assert answer["refusal"] == "no_hot_water"
    assert tank.foreign == []


async def test_a_combi_heats_hot_water_and_has_the_request(hass: HomeAssistant, tank: Tank) -> None:
    entry = tank_entry(tank, dhw="combi")
    await set_up(hass, entry)
    assert entity(hass, entry, "binary_sensor", "hot_water_request") is not None
    assert entity(hass, entry, "button", "heat_hot_water_now") is not None
    assert hass.services.has_service(DOMAIN, "heat_hot_water_now")


async def test_the_button_makes_a_request_for_an_administrator_only(
    hass: HomeAssistant, tank: Tank, hass_read_only_user: Any, hass_admin_user: Any
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    button = entity(hass, entry, "button", "heat_hot_water_now")
    assert button is not None
    press = {"entity_id": button}
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            "button", "press", press, blocking=True, context=Context(user_id=hass_read_only_user.id)
        )
    assert sensor_state(hass, entry).state == "off"
    await hass.services.async_call(
        "button", "press", press, blocking=True, context=Context(user_id=hass_admin_user.id)
    )
    await settle(hass)
    assert sensor_state(hass, entry).state == "on"
    with pytest.raises(ServiceValidationError) as raised:
        await hass.services.async_call("button", "press", press, blocking=True)  # automation
    assert raised.value.translation_key == "hot_water_request_already_on"
    assert tank.foreign == []


async def test_the_button_refuses_a_user_who_may_control_entities_but_is_no_administrator(
    hass: HomeAssistant, tank: Tank, hass_admin_user: Any
) -> None:
    """A user of Home Assistant's "Users" group may press any button — Home Assistant lets the
    press through —, but the request is an administrator's: the button refuses it itself, as
    the action does. No request, nothing journaled, nothing written."""
    from homeassistant.auth.const import GROUP_ID_USER
    from pytest_homeassistant.common import MockUser

    user = MockUser(groups=[await hass.auth.async_get_group(GROUP_ID_USER)]).add_to_hass(hass)
    assert not user.is_admin
    entry = tank_entry(tank)
    await set_up(hass, entry)
    button = entity(hass, entry, "button", "heat_hot_water_now")
    assert button is not None
    press = {"entity_id": button}
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            "button", "press", press, blocking=True, context=Context(user_id=user.id)
        )
    await settle(hass)
    assert sensor_state(hass, entry).state == "off"
    assert entry.runtime_data.hot_water_request.state.asked_at is None
    assert journal(entry) == []
    assert tank.foreign == []


async def test_the_button_refuses_a_press_by_a_user_not_known(
    hass: HomeAssistant, tank: Tank, hass_admin_user: Any
) -> None:
    """A press whose user Home Assistant does not know — one removed since: Home Assistant's
    own press refuses it before the button sees it, and the button, pressed with that context
    all the same, refuses it too. No request, nothing journaled, nothing written."""
    from homeassistant.exceptions import UnknownUser
    from homeassistant.helpers.entity_component import DATA_INSTANCES

    entry = tank_entry(tank)
    await set_up(hass, entry)
    button = entity(hass, entry, "button", "heat_hot_water_now")
    assert button is not None
    stranger = Context(user_id="a-user-not-known")
    with pytest.raises(UnknownUser):
        await hass.services.async_call(
            "button", "press", {"entity_id": button}, blocking=True, context=stranger
        )
    pressed = hass.data[DATA_INSTANCES]["button"].get_entity(button)
    assert pressed is not None
    pressed.async_set_context(stranger)
    with pytest.raises(UnknownUser):
        await pressed.async_press()
    await settle(hass)
    assert sensor_state(hass, entry).state == "off"
    assert entry.runtime_data.hot_water_request.state.asked_at is None
    assert journal(entry) == []
    assert tank.foreign == []


async def test_the_action_is_an_administrators_or_an_automations(
    hass: HomeAssistant, tank: Tank, hass_read_only_user: Any
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    with pytest.raises(Unauthorized):
        await ask(hass, user_id=hass_read_only_user.id)
    assert sensor_state(hass, entry).state == "off"
    await ask(hass)  # an automation: no user
    assert sensor_state(hass, entry).state == "on"
    assert tank.foreign == []


@pytest.mark.parametrize(
    "data",
    [
        {"config_entry_id": "x"},  # an earlier version's field
        {"minutes": 5},
        {"enabled": True},
    ],
    ids=["old_field", "unknown_field", "another_actions_field"],
)
async def test_the_action_with_arguments_is_refused(
    hass: HomeAssistant, tank: Tank, data: dict[str, Any]
) -> None:
    """The action takes no field: one given is refused by its schema; no request, nothing
    written."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    with pytest.raises(vol.Invalid):
        await hass.services.async_call(DOMAIN, "heat_hot_water_now", data, blocking=True)
    assert sensor_state(hass, entry).state == "off"
    assert tank.foreign == []


async def test_the_page_reads_and_an_administrator_asks(
    hass: HomeAssistant, tank: Tank, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    from .test_websocket import Client

    entry = tank_entry(tank)
    await set_up(hass, entry)
    assert await async_setup_component(hass, "websocket_api", {})
    reader = Client(await hass_ws_client(hass, hass_read_only_access_token))
    view = (await reader.ask("hot_water_request"))["result"]
    assert view == {
        "available": True,
        "on": False,
        "asked_at": None,
        "until": None,
        "limit_s": LIMIT_S,
        "refusal": None,
        "last": None,
    }
    refused = await reader.ask("hot_water_request/start")
    assert refused["success"] is False
    assert refused["error"]["code"] == "unauthorized"
    admin = Client(await hass_ws_client(hass))
    started = (await admin.ask("hot_water_request/start"))["result"]
    await settle(hass)
    assert started["refused"] is None
    assert (started["on"], started["asked_at"], started["until"]) == (True, T0, T0 + LIMIT_S)
    assert started["refusal"] == "already_on"
    again = (await admin.ask("hot_water_request/start"))["result"]
    assert again["refused"] == "already_on"
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert (await reader.ask("hot_water_request"))["error"]["code"] == "not_running"
    assert (await admin.ask("hot_water_request/start"))["error"]["code"] == "not_running"
    assert tank.foreign == []


async def test_a_restart_during_a_request_brings_it_back_off(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """Home Assistant cut off during a request (the store still says on): the next start
    never turns it on again — it comes back off, cut short by a stop, journaled after the
    start."""
    entry = tank_entry(tank)
    hass_storage[store_key(entry)] = {
        "version": 1,
        "key": store_key(entry),
        "data": {"asked_at": T0 - 3600.0, "last": None},
    }
    ends = Ends(hass)
    await set_up(hass, entry)
    state = sensor_state(hass, entry)
    assert state.state == "off"
    assert state.attributes["last_outcome"] == "cut_by_stop"
    # I25.1 (J4's L51): told as any other end — Home Assistant runs, so at once.
    assert ends.events == [ends.told("cut_by_stop", T0 - 3600.0, T0 - 3600.0 + LIMIT_S)]
    assert ends.sensor_then == ["off"]
    # Ended by the limit at the latest; journaled at the start that found it, after its entry.
    last = entry.runtime_data.hot_water_request.state.last
    assert (last.asked_at, last.ended_at) == (T0 - 3600.0, T0 - 3600.0 + LIMIT_S)
    assert journal(entry) == [
        {
            "at": T0,
            "kind": "hot_water_request_end",
            "cause": "cut_by_stop",
            "since": T0 - 3600.0,
        }
    ]
    kinds = [e.kind.value for e in entry.runtime_data.journal.entries]
    assert kinds.index("started") < kinds.index("hot_water_request_end")
    assert hass_storage[store_key(entry)]["data"]["asked_at"] is None
    # The next start finds it off: nothing more to tell.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass)
    assert len(ends.events) == 1
    assert tank.foreign == []


async def test_a_reload_during_a_request_cuts_it_short_before_the_stop(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    ends = Ends(hass)
    await ask(hass)
    await advance(hass, freezer, 30)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass)
    state = sensor_state(hass, entry)
    assert state.state == "off"
    assert state.attributes["last_outcome"] == "cut_by_stop"
    # I25.1: an end while the entry unloads, told once, the sensor off already.
    assert ends.events == [ends.told("cut_by_stop", T0, T0 + 30)]
    assert ends.sensor_then == ["off"]
    kinds = [e.kind.value for e in entry.runtime_data.journal.entries]
    end = kinds.index("hot_water_request_end")
    assert kinds[end + 1 :].count("stopped") == 1
    assert hass_storage[store_key(entry)]["data"]["last"]["outcome"] == "cut_by_stop"
    await advance(hass, freezer, LIMIT_S)
    assert sensor_state(hass, entry).state == "off"
    assert len(ends.events) == 1
    assert tank.foreign == []


async def test_home_assistants_stop_cuts_the_request_short(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    ends = Ends(hass)
    await ask(hass)
    jobs = [j for j in hass._shutdown_jobs if j.job.name == runner_module.STOP_JOB]
    assert len(jobs) == 1
    await jobs[0].job.target()
    assert ends.events == [ends.told("cut_by_stop", T0, T0)]
    assert ends.sensor_then == ["off"]
    runner = entry.runtime_data.hot_water_request
    assert runner.state.last is not None
    assert runner.state.last.outcome.value == "cut_by_stop"
    assert hass_storage[store_key(entry)]["data"]["asked_at"] is None
    # The job stays in Home Assistant's list while it runs them.
    assert [j for j in hass._shutdown_jobs if j.job.name == runner_module.STOP_JOB] == jobs
    with pytest.raises(ServiceValidationError) as raised:
        await ask(hass)
    assert raised.value.translation_key == "hot_water_request_not_running"
    # The entry's unload after the stop: ended once, told once.
    assert await hass.config_entries.async_unload(entry.entry_id)
    await settle(hass)
    assert len(ends.events) == 1
    assert tank.foreign == []


async def test_the_clock_moving_back_during_a_request(
    hass: HomeAssistant, freezer: Any, tank: Tank, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Home Assistant's wall clock set back an hour during a request: it still ends after 5
    minutes, and neither its end nor the time to the charge falls before the press."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    ends = Ends(hass)
    await ask(hass)
    monkeypatch.setattr(runner_module, "_now", lambda: T0 - 3600.0)
    await advance(hass, freezer, LIMIT_S - 10)
    assert sensor_state(hass, entry).state == "on"
    await advance(hass, freezer, 10)
    last = entry.runtime_data.hot_water_request.state.last
    assert last is not None
    assert (last.asked_at, last.ended_at, last.outcome.value) == (T0, T0, "no_charge")
    await ask(hass)  # the next press, at the clock set back
    tank.charge(True)
    await settle(hass)
    last = entry.runtime_data.hot_water_request.state.last
    assert last is not None
    assert (last.asked_at, last.charge_at) == (T0 - 3600.0, T0 - 3600.0)
    assert journal(entry)[-1]["duration"] == 0
    # I25.1: told with the same moments — no end or charge before its press.
    assert ends.events == [
        ends.told("no_charge", T0, T0),
        ends.told("charge_started", T0 - 3600.0, T0 - 3600.0, T0 - 3600.0),
    ]
    assert tank.foreign == []


@pytest.mark.parametrize(
    "stored",
    [
        "on",
        {"asked_at": "soon"},
        {"asked_at": True},
        {"asked_at": None, "last": {"outcome": "boiled"}},
    ],
    ids=["text", "time_text", "time_flag", "unknown_outcome"],
)
async def test_a_damaged_store_turns_nothing_on(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any], stored: object
) -> None:
    entry = tank_entry(tank)
    hass_storage[store_key(entry)] = {"version": 1, "key": store_key(entry), "data": stored}
    ends = Ends(hass)
    await set_up(hass, entry)
    state = sensor_state(hass, entry)
    assert state.state == "off"
    assert state.attributes["last_outcome"] is None
    assert journal(entry) == []
    assert ends.events == []  # I25.1: no end told from a damaged store
    await ask(hass)
    assert sensor_state(hass, entry).state == "on"


async def test_a_store_of_a_newer_version_turns_nothing_on(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any], caplog: Any
) -> None:
    entry = tank_entry(tank)
    hass_storage[store_key(entry)] = {
        "version": 2,
        "key": store_key(entry),
        "data": {"asked_at": T0 - 30.0},
    }
    ends = Ends(hass)
    await set_up(hass, entry)
    assert sensor_state(hass, entry).state == "off"
    assert "hot-water request's store cannot be read" in caplog.text
    assert journal(entry) == []
    assert ends.events == []  # I25.1: no end told from a store not read


async def test_the_removal_takes_the_store(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    await ask(hass)
    assert store_key(entry) in hass_storage
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert store_key(entry) not in hass_storage


# -- I25.1: every end told by an event, for the user's put-back ------------------------------------

TOLD = "input_text.request_ended"


async def told_to_an_automation(hass: HomeAssistant) -> None:
    """An automation on the event, as the user guide's put-back has it: it writes the outcome it
    got into a helper."""
    assert await async_setup_component(
        hass, "input_text", {"input_text": {"request_ended": {"initial": "nothing"}}}
    )
    automation = {
        "id": "put_back",
        "alias": "put back",
        "triggers": [{"trigger": "event", "event_type": HOT_WATER_REQUEST_ENDED_EVENT}],
        "actions": [
            {
                "action": "input_text.set_value",
                "target": {"entity_id": TOLD},
                "data": {"value": "{{ trigger.event.data.outcome }}"},
            }
        ],
    }
    assert await async_setup_component(hass, "automation", {"automation": [automation]})
    await settle(hass)


async def test_the_end_at_home_assistants_stop_reaches_an_automation(
    hass: HomeAssistant, tank: Tank
) -> None:
    """Home Assistant's stop ends the request in a shutdown job, while automations still run —
    before its stop event: an automation on the event acts on it."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    await told_to_an_automation(hass)
    ends = Ends(hass)
    await ask(hass)
    await hass.async_stop()
    assert ends.events == [ends.told("cut_by_stop", T0, T0)]
    state = hass.states.get(TOLD)
    assert state is not None
    assert state.state == "cut_by_stop"
    assert tank.written == []


@pytest.mark.parametrize("unloaded", [False, True], ids=["started", "unloaded_first"])
async def test_a_start_after_a_crash_tells_the_end_once_home_assistant_has_started(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any], unloaded: bool
) -> None:
    """Automations arm their triggers only as Home Assistant finishes starting, after the
    plugin's entry has started: the end a start finds is told once Home Assistant has started,
    so the user's automation gets it — or at the entry's stop where it unloads before that.
    Journaled at the start either way; told once."""
    from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
    from homeassistant.core import CoreState

    hass.set_state(CoreState.starting)
    await told_to_an_automation(hass)
    entry = tank_entry(tank)
    hass_storage[store_key(entry)] = {
        "version": 1,
        "key": store_key(entry),
        "data": {"asked_at": T0 - 60.0, "last": None},
    }
    ends = Ends(hass)
    await set_up(hass, entry)
    assert sensor_state(hass, entry).state == "off"
    assert [e["cause"] for e in journal(entry)] == ["cut_by_stop"]
    assert hass_storage[store_key(entry)]["data"]["asked_at"] is None
    assert ends.events == []  # not yet: Home Assistant starts
    told = ends.told("cut_by_stop", T0 - 60.0, T0)
    if unloaded:
        assert await hass.config_entries.async_unload(entry.entry_id)
        await settle(hass)
        assert ends.events == [told]
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await settle(hass)
    assert ends.events == [told]
    assert ends.sensor_then == ["off"]
    state = hass.states.get(TOLD)
    assert state is not None
    assert state.state == "cut_by_stop"
    assert tank.written == []


async def test_a_failed_start_tells_nothing_and_leaves_the_end_for_the_next(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The entry's setup fails after the request's store was read: nothing is told or stored,
    so the next start ends the request left on — journaled and told there, once."""
    from custom_components.vtherm_smart_boiler.coordinator import SmartBoilerCoordinator

    entry = tank_entry(tank)
    hass_storage[store_key(entry)] = {
        "version": 1,
        "key": store_key(entry),
        "data": {"asked_at": T0 - 60.0, "last": None},
    }
    ends = Ends(hass)
    start = SmartBoilerCoordinator.async_start

    async def broken(self: SmartBoilerCoordinator) -> None:
        raise RuntimeError("the monitor could not start")

    monkeypatch.setattr(SmartBoilerCoordinator, "async_start", broken)
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)
    assert ends.events == []
    assert hass_storage[store_key(entry)]["data"]["asked_at"] == T0 - 60.0
    monkeypatch.setattr(SmartBoilerCoordinator, "async_start", start)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass)
    assert ends.events == [ends.told("cut_by_stop", T0 - 60.0, T0)]


async def test_a_request_ended_twice_is_told_once(
    hass: HomeAssistant, freezer: Any, tank: Tank
) -> None:
    """The charge ends the request; a late look of the limit, and the charge seen again, end
    nothing more: one event, one journal entry, one write of the store's end."""
    from custom_components.vtherm_smart_boiler.core import hot_water_request as law

    entry = tank_entry(tank)
    await set_up(hass, entry)
    ends = Ends(hass)
    await ask(hass)
    await advance(hass, freezer, 20)
    tank.charge(True)
    await settle(hass)
    runner = entry.runtime_data.hot_water_request
    off = runner.state
    runner._end(law.at_limit(off, T0 + LIMIT_S, charging=False, mapped=True))
    runner._end(law.charge_seen(off, T0 + 40))
    await settle(hass)
    assert runner.state is off
    assert ends.events == [ends.told("charge_started", T0, T0 + 20, T0 + 20)]
    assert [e["kind"] for e in journal(entry)] == ["hot_water_request", "hot_water_request_end"]
