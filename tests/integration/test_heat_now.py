"""I14.21: the built-in "heat now" — a run raises the hot-water setpoint through the user's own
entity, waits for the charge, and puts the setpoint back; it is refused with its reason; at most
5 runs in 24 hours, 30 minutes apart; and the setpoint surely goes back — after the run, at the
next start, at Home Assistant's stop, at an unload or a removal — tried at most 3 times, 3
minutes apart, then nothing more is written and the repair issue names the value."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import pytest
from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.heat_now import (
    ISSUE,
    REMOVAL_ISSUE,
    Control,
    Pending,
    Phase,
    Stored,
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
    ended_at: float | None = None,
) -> None:
    data: dict[str, Any] = {"runs": runs or [], "pending": pending}
    if ended_at is not None:
        data["ended_at"] = ended_at
    hass_storage[store_key(entry)] = {"version": 1, "key": store_key(entry), "data": data}


def hhmm(at: float) -> str:
    """``at`` as Home Assistant's own clock shows it."""
    return dt_util.as_local(dt_util.utc_from_timestamp(at)).strftime("%H:%M")


def issue_of(hass: HomeAssistant, entry: MockConfigEntry) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{ISSUE}_{entry.entry_id}")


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
        "seen_back": False,
        "original": 55.0,
        "unit": "°C",
    }
    # One try put it back; the next run waits 30 minutes from the run's end.
    assert stored(hass_storage, entry)["ended_at"] == runner.outcome.at
    assert view["refusal"] == "cooldown"
    assert view["possible_at"] == runner.outcome.at + 1800.0
    assert set(calls) <= {"number", DOMAIN}  # nothing else written: not hot water's on/off


@pytest.mark.parametrize(
    ("confirmed", "raised"),
    [(55.05, 61.0), (55.5, 61.0), (55.6, 62.0)],
    ids=["jitter", "at_the_tolerance", "beyond_it"],
)
async def test_the_raise_counts_from_the_entity_where_the_boiler_agrees(
    hass: HomeAssistant, tank: Tank, confirmed: float, raised: float
) -> None:
    """J4 (2026-11-30): the boiler confirming 55.05 for the entity's 55 — a reading's jitter —
    the raise counts from the entity's 55: 61, not 62 on its 1 K grid. Beyond the 0.5 K
    tolerance the confirmed setpoint stays the base (and the run waits for the two to agree)."""
    tank.set(CONFIRMED, confirmed)
    entry = tank_entry(tank)
    await set_up(hass, entry)
    view = entry.runtime_data.heat_now.view(START.timestamp())
    assert view["plan"] == {"original": 55.0, "raised": raised, "unit": "°C"}
    assert view["refusal"] == (None if raised == 61.0 else "not_confirmed")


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
    # Possible again once the oldest of the five is 24 hours old, on Home Assistant's clock.
    assert raised.value.translation_placeholders == {"limit": "5", "time": hhmm(now + 19 * 3600)}
    assert runner.view(now)["possible_at"] == now + 19 * 3600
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


async def test_a_failed_return_is_tried_3_times_3_minutes_apart_then_left_to_the_user(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """Each try counted and stored before its write; after the third, nothing more is written,
    the issue names the value to set by hand, and no run starts until it is seen back."""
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
    assert stored(hass_storage, entry)["pending"]["tries"] == 1
    view = runner.view(dt_util.utcnow().timestamp())
    assert view["run"]["tries"] == 1
    assert view["next_try_at"] == pytest.approx(dt_util.utcnow().timestamp() + 180.0, abs=10)
    assert view["refusal"] == "busy"
    await advance(hass, freezer, 170)
    assert tank.written == [61.0, 55.0]  # not before 3 minutes
    assert issue_of(hass, entry) is None
    await advance(hass, freezer, 10)
    assert tank.written == [61.0, 55.0, 55.0]
    assert stored(hass_storage, entry)["pending"]["tries"] == 2
    await advance(hass, freezer, 180)
    assert tank.written == [61.0, 55.0, 55.0, 55.0]
    issue = issue_of(hass, entry)
    assert issue is not None
    assert issue.translation_placeholders == {"entity": "dhw setpoint", "value": "55 °C"}
    assert runner.phase is Phase.NOT_RETURNED
    assert stored(hass_storage, entry)["pending"]["tries"] == 3
    await advance(hass, freezer, 3600, step=300)
    assert len(tank.written) == 4  # nothing more, an hour on
    view = runner.view(dt_util.utcnow().timestamp())
    assert (view["phase"], view["refusal"]) == ("not_returned", "not_back")
    assert view["next_try_at"] is None
    with pytest.raises(ServiceValidationError) as raised:
        await ask(hass, entry)
    assert raised.value.translation_key == "heat_now_not_back"
    # The user sets the value back: seen back, the issue goes, the run has ended.
    tank.set_control(55.0)
    tank.set(CONFIRMED, 55.0)
    await settle(hass)
    assert runner.phase is Phase.DONE
    assert issue_of(hass, entry) is None
    assert runner.outcome is not None
    assert (runner.outcome.seen_back, runner.outcome.left) == (True, False)
    assert stored(hass_storage, entry)["pending"] is None
    assert len(tank.written) == 4
    view = runner.view(dt_util.utcnow().timestamp())
    assert view["outcome"]["seen_back"] is True
    assert view["refusal"] == "cooldown"


async def test_a_value_the_user_set_otherwise_after_the_last_try_ends_the_run(
    hass: HomeAssistant, freezer: Any, tank: Tank
) -> None:
    entry = tank_entry(tank)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    await ask(hass, entry)
    tank.fail = True
    await advance(hass, freezer, 180 + 360 + 20, step=10)
    assert runner.phase is Phase.NOT_RETURNED
    tank.hass.states.async_set(ENABLED, "off")  # not watched: nothing happens
    await settle(hass)
    assert runner.phase is Phase.NOT_RETURNED
    tank.set_control(50.0)
    await settle(hass)
    assert runner.phase is Phase.DONE
    assert runner.outcome is not None
    assert runner.outcome.left is True
    assert issue_of(hass, entry) is None


async def test_a_confirmation_later_than_2_minutes_is_no_failure(
    hass: HomeAssistant, freezer: Any, tank: Tank
) -> None:
    """The boiler confirms the original 2.5 minutes after it was written: the next try, at 3
    minutes, sees it back and writes nothing."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    await ask(hass, entry)
    tank.charge(True)
    await settle(hass)
    tank.confirm = False
    await advance(hass, freezer, 20)
    assert tank.written == [61.0, 55.0]
    await advance(hass, freezer, 130)
    assert runner.phase is Phase.RETRYING
    tank.set(CONFIRMED, 55.0)  # late
    await advance(hass, freezer, 50)
    assert runner.phase is Phase.DONE
    assert tank.written == [61.0, 55.0]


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
    await advance(hass, freezer, 60)  # 3 minutes after the first try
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
    # The start's try counts among the three, stored before its write.
    assert stored(hass_storage, entry)["ended_at"] == START.timestamp()


@pytest.mark.parametrize(
    ("tries", "written", "phase"),
    [
        (2, [55.0], Phase.NOT_RETURNED),  # the third and last try, at the start
        (3, [], Phase.NOT_RETURNED),  # none left: a restart gives none back
    ],
)
async def test_a_restart_gives_no_try_back(
    hass: HomeAssistant,
    freezer: Any,
    tank: Tank,
    hass_storage: dict[str, Any],
    tries: int,
    written: list[float],
    phase: Phase,
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, pending={**RAISED_RECORD, "tries": tries})
    tank.set_control(61.0)
    tank.set(CONFIRMED, 61.0)
    tank.fail = True
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    assert tank.written == written
    assert runner.phase is phase
    assert issue_of(hass, entry) is not None
    assert stored(hass_storage, entry)["pending"]["tries"] == 3
    await advance(hass, freezer, 900, step=60)
    assert tank.written == written
    # A later start that finds the value back clears the issue.
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert tank.written == written  # the unload writes nothing either
    tank.set_control(55.0)
    tank.set(CONFIRMED, 55.0)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await settle(hass)
    runner = entry.runtime_data.heat_now
    assert runner.phase is Phase.DONE
    assert runner.outcome is not None
    assert (runner.outcome.seen_back, runner.outcome.recovered) == (True, True)
    assert issue_of(hass, entry) is None
    assert stored(hass_storage, entry)["pending"] is None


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
    await advance(hass, freezer, 370)  # looked at every 3 minutes: no try without a value
    assert tank.written == []
    assert issue_of(hass, entry) is not None  # after 5 minutes
    assert stored(hass_storage, entry)["pending"].get("tries", 0) == 0
    tank.set_control(61.0)
    await advance(hass, freezer, 180)
    assert tank.written == [55.0]
    assert issue_of(hass, entry) is None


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
    # The record stays for the next start, which sees the value back and forgets it; the stop's
    # write is a try.
    assert stored(hass_storage, entry)["pending"]["original"] == 55.0
    assert stored(hass_storage, entry)["pending"]["tries"] == 1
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


@pytest.mark.parametrize(
    ("fail", "issue", "written"),
    [
        # The unload's try puts it back: the removal sees it back and writes nothing.
        (False, False, [55.0, 55.0]),
        # The start's and the unload's tries fail; the removal makes the third, the last.
        (True, True, [55.0, 55.0, 55.0]),
    ],
)
async def test_a_removal_puts_the_setpoint_back_or_says_which_value_to_set(
    hass: HomeAssistant,
    tank: Tank,
    hass_storage: dict[str, Any],
    fail: bool,
    issue: bool,
    written: list[float],
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, pending=RAISED_RECORD)
    tank.fail = True  # the start's try fails
    tank.set_control(61.0)
    await set_up(hass, entry)
    tank.fail = fail
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert tank.written == written
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, f"{ISSUE}_{entry.entry_id}") is None
    left = issues.async_get_issue(DOMAIN, f"{REMOVAL_ISSUE}_{entry.entry_id}")
    assert (left is not None) is issue
    assert store_key(entry) not in hass_storage


async def test_a_removal_after_the_last_try_writes_nothing_and_names_the_value(
    hass: HomeAssistant, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    entry = tank_entry(tank)
    seed(hass_storage, entry, pending={**RAISED_RECORD, "tries": 3})
    tank.set_control(61.0)
    await set_up(hass, entry)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert tank.written == []
    left = ir.async_get(hass).async_get_issue(DOMAIN, f"{REMOVAL_ISSUE}_{entry.entry_id}")
    assert left is not None
    assert left.translation_placeholders == {"entity": "dhw setpoint", "value": "55 °C"}


async def test_30_minutes_between_runs_counted_through_a_restart(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    now = START.timestamp()
    entry = tank_entry(tank)
    seed(hass_storage, entry, runs=[now - 600.0], ended_at=now - 300.0)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    view = runner.view(now)
    assert (view["refusal"], view["possible_at"], view["cooldown_s"]) == (
        "cooldown",
        now + 1500.0,
        1800.0,
    )
    with pytest.raises(ServiceValidationError) as raised:
        await ask(hass, entry)
    assert raised.value.translation_key == "heat_now_cooldown"
    assert raised.value.translation_placeholders == {"minutes": "30", "time": hhmm(now + 1500)}
    assert tank.written == []
    freezer.tick(1500.0)
    assert runner.view(now + 1500.0)["refusal"] is None
    await ask(hass, entry)
    assert tank.written == [61.0]


async def test_a_run_whose_raise_and_return_fail_waits_30_minutes_all_the_same(
    hass: HomeAssistant, freezer: Any, tank: Tank
) -> None:
    """However a run ends: here its tries spent — the raise may have reached the gateway, so
    each was written all the same —, the boiler showing the original all along: seen back at
    the last try, no issue left, and the next run waits."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    tank.fail = True
    await ask(hass, entry)
    await advance(hass, freezer, 400, step=10)
    assert len(tank.written) == 4  # the raise and three tries
    assert runner.phase is Phase.DONE
    assert runner.outcome is not None
    assert runner.outcome.seen_back is True
    assert issue_of(hass, entry) is None
    view = runner.view(dt_util.utcnow().timestamp())
    assert view["refusal"] == "cooldown"
    await advance(hass, freezer, 900, step=300)
    assert len(tank.written) == 4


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
        "tries": 0,
    }
    assert (started["tries_max"], started["retry_s"], started["possible_at"]) == (3, 180.0, None)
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
    now = START.timestamp()
    assert read_stored(None, now) == Stored([], None, None)
    assert read_stored({"runs": [1.0, "x", None, 2.0], "pending": None}, now) == Stored(
        [1.0, 2.0], None, None
    )
    assert read_stored({"runs": [float("nan"), float("inf"), "1e400", True]}, now).runs == []
    assert read_stored({"runs": "x", "pending": {"entity_id": CONTROL}}, now) == Stored(
        [], None, None
    )
    assert read_stored({"ended_at": "x"}, now).ended_at is None
    assert read_stored({"ended_at": float("nan")}, now).ended_at is None
    assert read_stored({"ended_at": 5.0}, now).ended_at == 5.0
    found = read_stored({"pending": {**RAISED_RECORD, "unit": 3}}, now).pending
    assert found is not None
    assert found.unit is None
    # 0.2.3-beta.2's record has no count of tries; one that cannot be read counts none.
    assert found.tries == 0
    for tries, expected in ((2, 2), (2.7, 2), (-1, 0), ("x", 0), (float("inf"), 0)):
        record = Pending.from_stored({**RAISED_RECORD, "tries": tries})
        assert record is not None
        assert record.tries == expected, tries
    # The entity's unit changed since: the original converted, not written as stored.
    pending = Pending.from_stored(RAISED_RECORD)
    assert pending is not None
    fahrenheit = Control(CONTROL, "°F", 141.8, 104.0, 149.0, 1.0)
    assert pending.value_for(fahrenheit) == 131.0
    assert pending.value_for(None) == 55.0


def test_stored_times_more_than_a_day_ahead_are_dropped_with_one_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """I19.9: a run's start or the last run's end stored more than a day after now — a clock
    that ran ahead and came back — is dropped, with one warning naming them; up to a day ahead
    is a clock set back, kept and counted. The setpoint to put back is kept as stored, its start
    included: it must go back whatever the clock says."""
    now, hour, day = START.timestamp(), 3600.0, 86400.0
    far = now + 30 * day
    pending = {**RAISED_RECORD, "started_at": far}
    data = {
        "runs": [now - hour, now + 2 * hour, now + day, now + day + 1, now + 400 * day],
        "pending": pending,
        "ended_at": far,
    }
    with caplog.at_level("WARNING"):
        found = read_stored(data, now)
    assert found.runs == [now - hour, now + 2 * hour, now + day]
    assert found.ended_at is None
    assert found.pending == Pending.from_stored(pending)
    warnings = [r for r in caplog.records if "a clock that ran ahead" in r.getMessage()]
    assert len(warnings) == 1
    message = warnings[0].getMessage()
    for at in (now + day + 1, now + 400 * day, far):
        assert str(at) in message
    assert str(now + day) not in message
    # Within a day ahead: kept, and nothing is said.
    caplog.clear()
    with caplog.at_level("WARNING"):
        kept = read_stored({"runs": [now + 2 * hour], "ended_at": now + 2 * hour}, now)
    assert (kept.runs, kept.ended_at) == ([now + 2 * hour], now + 2 * hour)
    assert not caplog.records


async def test_a_far_future_end_from_a_clock_that_jumped_refuses_no_run(
    hass: HomeAssistant, freezer: Any, tank: Tank, hass_storage: dict[str, Any]
) -> None:
    """I19.9: a clock that jumped a month ahead, ran a run, and came back left five runs and an
    end a month away: they are dropped at load, so "heat now" is not refused until then."""
    now = START.timestamp()
    far = now + 30 * 86400.0
    entry = tank_entry(tank)
    seed(hass_storage, entry, runs=[far] * 5, ended_at=far)
    await set_up(hass, entry)
    view = entry.runtime_data.heat_now.view(now)
    assert (view["refusal"], view["runs_left"], view["possible_at"]) == (None, 5, None)
    await ask(hass, entry)
    assert tank.written == [61.0]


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


async def test_a_try_goes_out_even_where_its_count_cannot_be_stored(
    hass: HomeAssistant, freezer: Any, tank: Tank, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The count is kept in memory: the setpoint goes back all the same, and the cap holds."""
    entry = tank_entry(tank)
    await set_up(hass, entry)
    runner = entry.runtime_data.heat_now
    await ask(hass, entry)

    async def broken(_data: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(runner._store, "async_save", broken)
    tank.fail = True
    tank.charge(True)
    await settle(hass)
    await advance(hass, freezer, 400, step=10)
    assert tank.written == [61.0, 55.0, 55.0, 55.0]
    assert runner.phase is Phase.NOT_RETURNED
    assert runner.pending is not None
    assert runner.pending.tries == 3
    tank.fail = False
    tank.set_control(55.0)
    tank.set(CONFIRMED, 55.0)
    await settle(hass)
    assert runner.phase is Phase.DONE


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
