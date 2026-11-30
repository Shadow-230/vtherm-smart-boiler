"""I14.21: the built-in "heat now" — a run raises the hot-water setpoint through the user's own
entity, waits for the charge, and puts the setpoint back; it is refused with its reason; at most
5 runs in 24 hours; and the setpoint surely goes back — after the run, at the next start, at
Home Assistant's stop, at an unload or a removal, retried every minute when it fails."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import pytest
from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.heat_now import (
    ISSUE,
    REMOVAL_ISSUE,
    Control,
    Pending,
    Phase,
    async_write,
    read_control,
    read_stored,
)
from custom_components.vtherm_smart_boiler.transport.writers import WriteError

from .harness import FakeBoiler
from .test_setup import entry_for

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

START = datetime(2026, 2, 1, 6, 0, tzinfo=UTC)
TANK = "sensor.tank"
CONFIRMED = "sensor.tank_setpoint"
CONTROL = "number.dhw_setpoint"
ENABLED = "binary_sensor.dhw_enabled"
HYSTERESIS = "sensor.dhw_hysteresis"
CELSIUS = {"unit_of_measurement": "°C", "device_class": "temperature"}


class Tank:
    """The boiler's hot water as a test drives it. The user's setpoint number takes
    ``number.set_value`` as an optimistic MQTT number does, and the boiler confirms the value
    (``CONFIRMED``) unless ``confirm`` is off; ``fail`` makes the action fail."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.written: list[float] = []
        self.fail = False
        self.confirm = True
        self.boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.DHW_ACTIVE))
        self.boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0, Signal.DHW_ACTIVE: False})
        hass.services.async_register("number", "set_value", self._set_value)
        self.set_control(55.0)
        self.set(CONFIRMED, 55.0)
        self.set(TANK, 50.0)
        hass.states.async_set(ENABLED, "on")

    async def _set_value(self, call: ServiceCall) -> None:
        value = float(call.data["value"])
        self.written.append(value)
        if self.fail:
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

    def charge(self, on: bool) -> None:
        self.boiler.set(Signal.DHW_ACTIVE, on)


def tank_entry(tank: Tank, dhw: str = "storage", **signals: str) -> MockConfigEntry:
    entry = entry_for(tank.boiler)
    mapped = {
        "dhw_temperature": TANK,
        "dhw_setpoint": CONFIRMED,
        "dhw_setpoint_control": CONTROL,
        "dhw_enabled": ENABLED,
        **signals,
    }
    options = {
        **entry.options,
        "boiler": {"dhw": dhw},
        "signals": {**entry.options["signals"], **{k: v for k, v in mapped.items() if v}},
    }
    return MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)


async def settle(hass: HomeAssistant) -> None:
    """Let the run's background task go on: it waits on the boiler's changes and the clock."""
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


async def ask(hass: HomeAssistant, entry: MockConfigEntry, **context: Any) -> None:
    await hass.services.async_call(
        DOMAIN,
        "heat_hot_water_now",
        {"config_entry_id": entry.entry_id},
        blocking=True,
        context=Context(**context),
    )
    await settle(hass)


def store_key(entry: MockConfigEntry) -> str:
    return f"{DOMAIN}.{entry.entry_id}.heat_now"


def stored(hass_storage: dict[str, Any], entry: MockConfigEntry) -> dict[str, Any]:
    return hass_storage[store_key(entry)]["data"]


def seed(
    hass_storage: dict[str, Any],
    entry: MockConfigEntry,
    *,
    runs: list[float] | None = None,
    pending: dict[str, Any] | None = None,
) -> None:
    hass_storage[store_key(entry)] = {
        "version": 1,
        "key": store_key(entry),
        "data": {"runs": runs or [], "pending": pending},
    }


RAISED_RECORD = {
    "entity_id": CONTROL,
    "original": 55.0,
    "raised": 61.0,
    "original_c": 55.0,
    "raised_c": 61.0,
    "unit": "°C",
    "started_at": START.timestamp() - 60.0,
}


@pytest.fixture
def tank(hass: HomeAssistant, freezer: Any) -> Tank:
    freezer.move_to(START)
    return Tank(hass)


async def test_a_run_raises_waits_for_the_charge_and_puts_the_setpoint_back(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """The owner's script: setpoint + 5 K (no difference known yet) + 1 K, the charge awaited,
    15 s more, the setpoint back — stored before the raise, forgotten once the boiler confirms
    it back. Two writes, through the user's entity only."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    view = runner.view(START.timestamp())
    assert view["refusal"] is None
    assert view["plan"] == {"original": 55.0, "raised": 61.0, "unit": "°C"}
    assert view["difference"] == {"kelvin": 5.0, "source": "default"}
    assert view["runs_left"] == 5
    calls: list[str] = []
    hass.bus.async_listen("call_service", lambda event: calls.append(event.data["domain"]))

    await ask(hass, entry)
    assert tank.written == [61.0]
    assert runner.phase is Phase.WAITING
    record = stored(hass_storage, entry)
    assert record["pending"]["original"] == 55.0
    assert record["pending"]["raised"] == 61.0
    assert record["runs"] == [START.timestamp()]
    await advance(hass, freezer, 30)
    assert tank.written == [61.0]  # still waiting for the charge

    tank.charge(True)
    await settle(hass)
    assert runner.phase is Phase.STARTED
    await advance(hass, freezer, 10)
    assert tank.written == [61.0]  # 15 s after the start, not before
    await advance(hass, freezer, 10)
    assert tank.written == [61.0, 55.0]
    assert runner.phase is Phase.DONE
    assert runner.outcome is not None
    assert (runner.outcome.started, runner.outcome.raise_confirmed) == (True, True)
    assert runner.outcome.left is False
    assert stored(hass_storage, entry)["pending"] is None
    view = runner.view(START.timestamp() + 60)
    assert view["runs_left"] == 4
    assert view["outcome"] == {
        "at": pytest.approx(START.timestamp() + 50, abs=10),
        "started": True,
        "raise_confirmed": True,
        "left": False,
        "recovered": False,
        "original": 55.0,
        "unit": "°C",
    }
    assert set(calls) <= {"number", DOMAIN}  # nothing else written: not hot water's on/off


async def test_no_charge_within_3_minutes_puts_the_setpoint_back_all_the_same(
    hass: HomeAssistant, freezer: Any, tank: Tank
) -> None:
    entry = tank_entry(tank, dhw_hysteresis=HYSTERESIS)
    tank.set(HYSTERESIS, -3.0)  # EMS-ESP's sign: 3 K below the setpoint
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    assert runner.view(START.timestamp())["difference"] == {"kelvin": 3.0, "source": "entity"}
    tank.confirm = False  # the boiler does not take the raise
    await ask(hass, entry)
    assert tank.written == [59.0]  # 55 + 3 K + 1 K
    await advance(hass, freezer, 175)
    assert tank.written == [59.0]
    tank.confirm = True
    await advance(hass, freezer, 10)
    assert tank.written == [59.0, 55.0]
    assert runner.phase is Phase.DONE
    assert runner.outcome is not None
    assert (runner.outcome.started, runner.outcome.raise_confirmed) == (False, False)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda t: t.set(TANK, 55.0), "tank_warm"),
        (lambda t: t.charge(True), "charging"),
        (lambda t: t.hass.states.async_set(ENABLED, "off"), "hot_water_off"),
        (lambda t: t.hass.states.async_set(ENABLED, "unavailable"), "enabled_unknown"),
        (lambda t: t.set(TANK, None), "temperature_unknown"),
        (lambda t: t.set(CONFIRMED, None), "setpoint_unknown"),
        (lambda t: t.boiler.set(Signal.DHW_ACTIVE, None), "charge_unknown"),
        (lambda t: t.set_control(50.0), "not_confirmed"),
        (lambda t: t.set_control("unavailable"), "control_unavailable"),
        # Its maximum 56 °C: 56 - 5 K is no colder than the tank — the boiler would not start.
        (lambda t: (t.set_control(55.0, max=56), t.set(TANK, 51.0)), "no_room"),
    ],
)
async def test_a_run_is_refused_and_says_why(
    hass: HomeAssistant, tank: Tank, change: Any, reason: str
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    change(tank)
    await settle(hass)
    with pytest.raises(ServiceValidationError) as raised:
        await ask(hass, entry)
    assert raised.value.translation_key == f"heat_now_{reason}"
    assert tank.written == []
    assert entry.runtime_data.heat_now.view(START.timestamp())["refusal"] == reason


async def test_no_built_in_run_without_a_tank_or_the_users_entity(
    hass: HomeAssistant, tank: Tank
) -> None:
    entry = tank_entry(tank, dhw="combi")
    await set_up(hass, entry)
    view = entry.runtime_data.heat_now.view(START.timestamp())
    assert (view["available"], view["refusal"]) == (False, "no_tank")
    assert await hass.config_entries.async_unload(entry.entry_id)
    entry = tank_entry(tank, dhw_setpoint_control="")
    await set_up(hass, entry)
    view = entry.runtime_data.heat_now.view(START.timestamp())
    assert (view["available"], view["refusal"], view["plan"]) == (False, "no_control", None)
    with pytest.raises(ServiceValidationError) as raised:
        await ask(hass, entry)
    assert raised.value.translation_key == "heat_now_no_control"


async def test_at_most_5_runs_in_24_hours_counted_through_a_restart(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    now = START.timestamp()
    entry = tank_entry(tank)
    seed(hass_storage, entry, runs=[now - 25 * 3600.0, *(now - k * 3600.0 for k in range(1, 6))])
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    assert runner.view(now)["runs_left"] == 0
    with pytest.raises(ServiceValidationError) as raised:
        await ask(hass, entry)
    assert raised.value.translation_key == "heat_now_limit"
    assert raised.value.translation_placeholders == {"limit": "5"}
    freezer.tick(3600.0 * 19 + 1)  # the oldest of the five is 24 h old
    assert runner.view(now + 3600.0 * 19 + 1)["runs_left"] == 1
    await ask(hass, entry)
    assert tank.written == [61.0]
    # The run counts, written before the raise; the run 25 hours ago is dropped.
    assert len(stored(hass_storage, entry)["runs"]) == 5


async def test_two_runs_never_at_once(hass: HomeAssistant, tank: Tank) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    await ask(hass, entry)
    with pytest.raises(ServiceValidationError) as raised:
        await ask(hass, entry)
    assert raised.value.translation_key == "heat_now_busy"
    assert tank.written == [61.0]


async def test_the_action_is_an_administrators_and_needs_a_running_entry(
    hass: HomeAssistant, tank: Tank, hass_read_only_user: Any
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    with pytest.raises(Unauthorized):
        await ask(hass, entry, user_id=hass_read_only_user.id)
    assert tank.written == []
    with pytest.raises(ServiceValidationError) as raised:
        await hass.services.async_call(
            DOMAIN, "heat_hot_water_now", {"config_entry_id": "other"}, blocking=True
        )
    assert raised.value.translation_key == "heat_now_not_running"
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert not hass.services.has_service(DOMAIN, "heat_hot_water_now")


async def test_a_failed_raise_is_put_back_all_the_same(hass: HomeAssistant, tank: Tank) -> None:
    """The raise may reach the gateway even where its action fails: the original goes back."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    original = tank._set_value
    attempts = 0

    async def first_fails(call: ServiceCall) -> None:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            tank.written.append(float(call.data["value"]))
            raise HomeAssistantError("timeout")
        await original(call)

    hass.services.async_register("number", "set_value", first_fails)
    await ask(hass, entry)
    assert tank.written == [61.0, 55.0]
    runner = entry.runtime_data.heat_now
    assert runner.phase is Phase.DONE
    assert runner.pending is None


async def test_a_failed_return_is_retried_every_minute_and_an_issue_raised_after_5(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    await ask(hass, entry)
    tank.charge(True)
    await settle(hass)
    tank.fail = True
    await advance(hass, freezer, 20)
    assert tank.written == [61.0, 55.0]
    assert runner.phase is Phase.RETRYING
    issues = ir.async_get(hass)
    issue_id = f"{ISSUE}_{entry.entry_id}"
    await advance(hass, freezer, 60)
    assert tank.written == [61.0, 55.0, 55.0]  # a minute later
    assert issues.async_get_issue(DOMAIN, issue_id) is None
    await advance(hass, freezer, 240)
    assert len(tank.written) == 7
    issue = issues.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders == {"entity": "dhw setpoint", "value": "55 °C"}
    assert stored(hass_storage, entry)["pending"]["original"] == 55.0
    tank.fail = False
    await advance(hass, freezer, 60)
    assert runner.phase is Phase.DONE
    assert issues.async_get_issue(DOMAIN, issue_id) is None
    assert stored(hass_storage, entry)["pending"] is None


async def test_a_return_the_boiler_does_not_confirm_is_written_again(
    hass: HomeAssistant, freezer: Any, tank: Tank
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    await ask(hass, entry)
    tank.charge(True)
    await settle(hass)
    tank.confirm = False  # the boiler keeps showing the raise
    await advance(hass, freezer, 20)
    assert tank.written == [61.0, 55.0]
    assert runner.phase is Phase.RETURNING
    await advance(hass, freezer, 120)  # two minutes without the boiler's confirmation
    assert runner.phase is Phase.RETRYING
    tank.confirm = True
    await advance(hass, freezer, 60)
    assert tank.written == [61.0, 55.0, 55.0]
    assert runner.phase is Phase.DONE


async def test_a_setpoint_the_user_changed_during_the_run_is_left_as_set(
    hass: HomeAssistant, freezer: Any, tank: Tank
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    await ask(hass, entry)
    tank.set_control(48.0)  # set by hand meanwhile
    await advance(hass, freezer, 185)
    assert tank.written == [61.0]
    runner = entry.runtime_data.heat_now
    assert runner.outcome is not None
    assert runner.outcome.left is True


@pytest.mark.parametrize(
    ("shown", "confirmed", "written"),
    [
        (61.0, 61.0, [55.0]),  # still raised: put back
        (48.0, 61.0, []),  # changed by the user since: left as it is
        (55.0, 55.0, []),  # already back
    ],
)
async def test_a_run_cut_short_is_put_back_at_the_next_start_only_where_still_raised(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    shown: float,
    confirmed: float,
    written: list[float],
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, runs=[START.timestamp() - 60.0], pending=RAISED_RECORD)
    tank.set_control(shown)
    tank.set(CONFIRMED, confirmed)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    assert tank.written == written
    assert runner.phase is Phase.DONE
    assert runner.outcome is not None
    assert runner.outcome.recovered is True
    assert runner.outcome.left is (shown == 48.0)
    assert stored(hass_storage, entry)["pending"] is None
    assert runner.view(START.timestamp())["runs_left"] == 4


async def test_a_run_cut_short_waits_for_the_entity_to_come_back(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, pending=RAISED_RECORD)
    tank.set_control("unavailable")
    tank.set(CONFIRMED, None)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    assert runner.phase is Phase.RETRYING
    await advance(hass, freezer, 300)
    assert tank.written == []
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"{ISSUE}_{entry.entry_id}") is not None
    tank.set_control(61.0)
    await advance(hass, freezer, 60)
    assert tank.written == [55.0]
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"{ISSUE}_{entry.entry_id}") is None


async def test_home_assistants_stop_puts_the_setpoint_back(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    await ask(hass, entry)
    jobs = [j for j in hass._shutdown_jobs if j.job.name == f"{DOMAIN} heat-now return"]
    assert len(jobs) == 1
    await jobs[0].job.target()
    assert tank.written == [61.0, 55.0]
    # The record stays for the next start, which sees the value back and forgets it.
    assert stored(hass_storage, entry)["pending"]["original"] == 55.0
    assert [j for j in hass._shutdown_jobs if j.job.name == f"{DOMAIN} heat-now return"] == jobs


async def test_an_unload_puts_the_setpoint_back_and_the_next_start_checks_it(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    await ask(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert tank.written == [61.0, 55.0]
    assert not [j for j in hass._shutdown_jobs if j.job.name == f"{DOMAIN} heat-now return"]
    assert stored(hass_storage, entry)["pending"] is not None
    assert await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)
    assert tank.written == [61.0, 55.0]  # back already: nothing more written
    assert stored(hass_storage, entry)["pending"] is None


async def test_a_return_that_fails_at_the_unload_raises_the_issue_at_once(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    await ask(hass, entry)
    tank.fail = True
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert tank.written == [61.0, 55.0]
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"{ISSUE}_{entry.entry_id}") is not None
    assert stored(hass_storage, entry)["pending"]["raised"] == 61.0


@pytest.mark.parametrize(("fail", "issue"), [(False, False), (True, True)])
async def test_a_removal_puts_the_setpoint_back_or_says_which_value_to_set(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any], fail: bool, issue: bool
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, pending=RAISED_RECORD)
    tank.fail = True  # the start's and the unload's returns fail
    tank.set_control(61.0)
    await set_up(hass, entry)
    tank.fail = fail
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert tank.written[-1] == 55.0
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, f"{ISSUE}_{entry.entry_id}") is None
    left = issues.async_get_issue(DOMAIN, f"{REMOVAL_ISSUE}_{entry.entry_id}")
    assert (left is not None) is issue
    assert store_key(entry) not in hass_storage


async def test_the_page_reads_and_an_administrator_starts_a_run(
    hass: HomeAssistant, tank: Tank, hass_ws_client: Any, hass_read_only_access_token: str
) -> None:
    from .test_websocket import Client

    entry = tank_entry(tank)
    await set_up(hass, entry)
    assert await async_setup_component(hass, "websocket_api", {})
    reader = Client(await hass_ws_client(hass, hass_read_only_access_token))
    view = (await reader.ask("heat_now"))["result"]
    assert (view["available"], view["refusal"], view["phase"]) == (True, None, "idle")
    assert (view["runs_left"], view["runs_max"], view["wait_s"], view["pause_s"]) == (
        5,
        5,
        180.0,
        15.0,
    )
    refused = await reader.ask("heat_now/start")
    assert refused["success"] is False
    assert refused["error"]["code"] == "unauthorized"

    admin = Client(await hass_ws_client(hass))
    started = (await admin.ask("heat_now/start"))["result"]
    await settle(hass)
    assert started["refused"] is None
    assert started["run"] == {
        "original": 55.0,
        "raised": 61.0,
        "unit": "°C",
        "started_at": START.timestamp(),
    }
    assert started["refusal"] == "busy"
    again = (await admin.ask("heat_now/start"))["result"]
    assert again["refused"] == "busy"
    assert tank.written == [61.0]
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert (await reader.ask("heat_now"))["error"]["code"] == "not_running"
    assert (await admin.ask("heat_now/start"))["error"]["code"] == "not_running"


async def test_the_users_entity_read_in_its_own_unit(hass: HomeAssistant) -> None:
    """A number in °F, a climate in Home Assistant's own unit with its step, a water heater
    without a target temperature: what a run reads and the value it writes."""
    hass.states.async_set(
        "number.f", "131", {"min": 104, "max": 149, "step": 1, "unit_of_measurement": "°F"}
    )
    control = read_control(hass, "number.f")
    assert control is not None
    assert control.value == pytest.approx(55.0)
    assert control.raised(61.0) == 142.0  # 141.8 °F up to the grid
    hass.states.async_set(
        "climate.dhw",
        "auto",
        {"supported_features": 1, "temperature": 50, "min_temp": 40, "max_temp": 60},
    )
    climate = read_control(hass, "climate.dhw")
    assert climate == Control("climate.dhw", "°C", 50.0, 40.0, 60.0, 0.0)
    assert climate.raised(62.0) == 60.0  # never past its maximum
    hass.states.async_set("water_heater.boiler", "eco", {"supported_features": 0})
    assert read_control(hass, "water_heater.boiler") is None
    hass.states.async_set("switch.dhw", "on")
    assert read_control(hass, "switch.dhw") is None
    hass.states.async_set("number.no_bounds", "55", {"unit_of_measurement": "°C"})
    assert read_control(hass, "number.no_bounds").raised(61.0) is None  # type: ignore[union-attr]


async def test_the_write_goes_through_the_entitys_own_action(hass: HomeAssistant) -> None:
    seen: list[tuple[str, dict[str, Any]]] = []

    async def record(call: ServiceCall) -> None:
        seen.append((f"{call.domain}.{call.service}", dict(call.data)))

    hass.services.async_register("climate", "set_temperature", record)
    hass.states.async_set("climate.dhw", "auto", {"supported_features": 1, "temperature": 50})
    await async_write(hass, "climate.dhw", 56.0)
    assert seen == [("climate.set_temperature", {"entity_id": "climate.dhw", "temperature": 56.0})]
    with pytest.raises(WriteError):
        await async_write(hass, "number.missing", 55.0)
    hass.states.async_set("switch.dhw", "on")
    with pytest.raises(WriteError):
        await async_write(hass, "switch.dhw", 55.0)


def test_a_stored_record_that_cannot_be_read_is_nothing_stored() -> None:
    assert read_stored(None) == ([], None)
    assert read_stored({"runs": [1.0, "x", None, 2.0], "pending": None}) == ([1.0, 2.0], None)
    assert read_stored({"runs": "x", "pending": {"entity_id": CONTROL}}) == ([], None)
    found = read_stored({"pending": {**RAISED_RECORD, "unit": 3}})[1]
    assert found is not None
    assert found.unit is None
    # The entity's unit changed since: the original converted, not written as stored.
    pending = Pending.from_stored(RAISED_RECORD)
    assert pending is not None
    fahrenheit = Control(CONTROL, "°F", 141.8, 104.0, 149.0, 1.0)
    assert pending.value_for(fahrenheit) == 131.0
    assert pending.value_for(None) == 55.0


async def test_the_difference_the_last_charges_show_is_used_without_the_boilers_own(
    hass: HomeAssistant, tank: Tank
) -> None:
    """I14.20's start difference — the median of the last charges, here 4 K — sets the raise
    where no switch-on difference is picked."""
    from custom_components.vtherm_smart_boiler.core.series import Series

    entry = tank_entry(tank)
    await set_up(hass, entry)
    now = START.timestamp()
    history = entry.runtime_data.history
    active: list[tuple[float, bool | None]] = []
    temperature: list[tuple[float, float | None]] = []
    for k in range(3):
        begun = now - (3 - k) * 6 * 3600.0
        active += [(begun - 60.0, False), (begun, True), (begun + 1200.0, False)]
        temperature += [(begun - 120.0, 51.0), (begun + 1260.0, 55.0)]
    history.signals[Signal.DHW_ACTIVE] = Series(active)
    history.signals[Signal.DHW_TEMPERATURE] = Series(temperature)
    history.signals[Signal.DHW_SETPOINT] = Series([(now - 2 * 86400.0, 55.0)])
    view = entry.runtime_data.heat_now.view(now)
    assert view["difference"] == {"kelvin": 4.0, "source": "observed"}
    assert view["plan"]["raised"] == 60.0


async def test_no_run_without_its_record_stored_first(
    hass: HomeAssistant, tank: Tank, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now

    async def broken(_data: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(runner._store, "async_save", broken)
    with pytest.raises(ServiceValidationError) as raised:
        await ask(hass, entry)
    assert raised.value.translation_key == "heat_now_not_saved"
    assert tank.written == []
    assert runner.pending is None
    assert runner.view(START.timestamp())["runs_left"] == 5


async def test_a_store_that_cannot_be_read_counts_no_run_and_owes_no_return(
    hass: HomeAssistant, tank: Tank, monkeypatch: pytest.MonkeyPatch
) -> None:
    from homeassistant.helpers.storage import Store

    entry = tank_entry(tank)
    original = Store.async_load

    async def load(store: Any) -> Any:
        if store.key == store_key(entry):
            raise ValueError("damaged")
        return await original(store)

    monkeypatch.setattr(Store, "async_load", load)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    assert (runner.pending, runner.view(START.timestamp())["runs_left"]) == (None, 5)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert tank.written == []


async def test_an_unload_right_after_the_return_writes_nothing_more(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """The return was written moments ago and the boiler has not confirmed it yet: the unload
    writes it no second time; the next start finds the boiler still raised and puts it back."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    await ask(hass, entry)
    tank.charge(True)
    await settle(hass)
    tank.confirm = False
    await advance(hass, freezer, 20)
    assert tank.written == [61.0, 55.0]
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert tank.written == [61.0, 55.0]
    assert stored(hass_storage, entry)["pending"] is not None
    tank.confirm = True
    assert await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)
    assert tank.written == [61.0, 55.0, 55.0]
    assert stored(hass_storage, entry)["pending"] is None


async def test_a_value_the_user_set_before_the_unload_is_left(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    await ask(hass, entry)
    tank.set_control(48.0)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert tank.written == [61.0]
    assert stored(hass_storage, entry)["pending"] is None


async def test_a_stop_while_a_start_stores_its_record_raises_nothing(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    original = runner._store.async_save
    saving = asyncio.Event()
    go_on = asyncio.Event()

    async def slow(data: Any) -> None:
        saving.set()
        await go_on.wait()
        await original(data)

    monkeypatch.setattr(runner._store, "async_save", slow)
    request = asyncio.ensure_future(runner.async_request())
    await saving.wait()
    stop = asyncio.ensure_future(runner.async_stop())
    await asyncio.sleep(0)
    monkeypatch.setattr(runner._store, "async_save", original)
    go_on.set()
    assert await request is None
    await stop
    assert tank.written == []  # nothing raised; the record forgotten, the value never left
    assert stored(hass_storage, entry)["pending"] is None


async def test_a_service_cancelled_inside_is_a_failed_write(hass: HomeAssistant) -> None:
    async def cancelled(_call: ServiceCall) -> None:
        raise asyncio.CancelledError

    hass.services.async_register("number", "set_value", cancelled)
    hass.states.async_set(CONTROL, "55", {"min": 40, "max": 65})
    with pytest.raises(WriteError):
        await async_write(hass, CONTROL, 61.0)
