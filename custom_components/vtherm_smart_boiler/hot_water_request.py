""" "Heat hot water now" as a request, on the Home Assistant side (I22, the owner's decisions of
2026-12-08).

A press — the Boiler page's tile, the button ``heat_hot_water_now`` or the action
``vtherm_smart_boiler.heat_hot_water_now`` — turns the request on; the user's own automation acts
on it (the binary sensor ``hot_water_request``); the plugin clears it once "hot water active"
turns on, or after ``core.hot_water_request.LIMIT_S``, and says how it ended. The rules are
``core.hot_water_request``'s. Nothing here writes to the boiler.

The request and the last outcome are kept in a store of their own, so one the last run left on —
Home Assistant cut off — comes back off at the next start, cut short by a stop. An unload, a
reload or Home Assistant's stop ends one on the same way, journaled before the stop. The limit is
counted on Home Assistant's monotonic clock: a clock set back neither shortens nor stretches it.
Each press and each end goes into the journal.

Every end fires ``HOT_WATER_REQUEST_ENDED_EVENT`` once (I25.1, J4's L51), after the sensor shows
the request off, so the user's put-back needs one trigger whatever ended it. Home Assistant's
stop ends a request in a shutdown job, while automations still run. The end a start finds after
a crash is told once Home Assistant has started — automations arm their triggers only then —, or
at the entry's stop where it unloads before.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HassJob,
    HomeAssistant,
    callback,
)
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    HOT_WATER_REQUEST_ENDED_EVENT,
    HOT_WATER_REQUEST_STORE_VERSION,
    hot_water_request_store_key,
)
from .core import hot_water_request as law
from .core.hot_water_request import Last, Refusal, RequestState
from .core.installation import DhwType
from .core.signals import Signal
from .core.stuck_draw import run_start, signal_on
from .failed_reads import count_failed

if TYPE_CHECKING:
    from datetime import datetime

    from .coordinator import SmartBoilerCoordinator

_LOGGER = logging.getLogger(__name__)

SERVICE = "heat_hot_water_now"
# A press while the entry stops: as the page's commands answer without a running entry.
NOT_RUNNING = "not_running"
STOP_JOB = f"{DOMAIN} hot-water request stop"


def _now() -> float:
    """Home Assistant's wall clock, Unix seconds: the moments the request names. Its limit runs
    on the monotonic clock (``async_call_later``)."""
    return dt_util.utcnow().timestamp()


def _moment(t: float | None) -> str | None:
    """A moment as the plugin's events and the sensor's attributes give it: ISO 8601, UTC."""
    return None if t is None else dt_util.utc_from_timestamp(t).isoformat()


def ended_event_data(last: Last) -> dict[str, Any]:
    """The event's data (I25.1): how the request ended, when it was asked, when it ended and
    when the charge started — ``None`` without a charge."""
    return {
        "outcome": last.outcome.value,
        "asked_at": _moment(last.asked_at),
        "ended_at": _moment(last.ended_at),
        "charge_at": _moment(last.charge_at),
    }


def request_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(
        hass,
        HOT_WATER_REQUEST_STORE_VERSION,
        hot_water_request_store_key(entry_id),
        atomic_writes=True,
    )


def heats_hot_water(coordinator: SmartBoilerCoordinator) -> bool:
    """Whether the boiler type heats hot water — a tank or a combi, as the settings resolve it:
    the request, its entities and its action exist only there."""
    return coordinator.config.installation.boiler.dhw is not DhwType.NONE


class HotWaterRequest:
    """The hot-water request of one entry."""

    def __init__(self, hass: HomeAssistant, coordinator: SmartBoilerCoordinator) -> None:
        self._hass = hass
        self._coordinator = coordinator
        self._store = request_store(hass, coordinator.config_entry.entry_id)
        self._state = RequestState()
        self._found: Last | None = None  # the end of a request the store held on
        self._untold: Last | None = None  # that end, journaled, until it is told
        self._untold_unsub: CALLBACK_TYPE | None = None
        self._listeners: list[Callable[[], None]] = []
        self._limit_unsub: CALLBACK_TYPE | None = None
        self._watch_unsubs: list[CALLBACK_TYPE] = []
        self._stop_unsub: CALLBACK_TYPE | None = None
        self._stopped = False

    @property
    def state(self) -> RequestState:
        return self._state

    @property
    def available(self) -> bool:
        return heats_hot_water(self._coordinator)

    async def async_load(self) -> None:
        """What the last run left: the last outcome, and a request still on — Home Assistant
        cut off —, which comes back off, cut short by a stop."""
        try:
            data = await self._store.async_load()
        except Exception:  # a damaged or newer store: nothing on, no outcome
            count_failed(self._hass, "hot_water_request")
            _LOGGER.warning("The hot-water request's store cannot be read", exc_info=True)
            data = None
        stored = law.state_from_stored(data)
        self._state = law.restored(stored, _now())
        self._found = law.ended(stored, self._state)

    @callback
    def async_start(self) -> None:
        """Follow Home Assistant's stop; journal a request the last run left on as cut short,
        and tell its end once Home Assistant has started. A setup that fails before this stores
        nothing: the next start finds the request on again, and ends it there."""
        self._stop_unsub = self._hass.async_add_shutdown_job(HassJob(self._async_at_stop, STOP_JOB))
        found, self._found = self._found, None
        if found is not None:
            self._journal_end(found, at=_now())  # after the start's own entry
            self._hass.async_create_task(self._async_save(), eager_start=True)
            self._untold = found
            unsub = async_at_started(self._hass, self._tell_untold)  # at once where it runs
            if self._untold is not None:  # Home Assistant has not started yet
                self._untold_unsub = unsub

    @callback
    def _tell_untold(self, _hass: HomeAssistant | None = None) -> None:
        """The end the start found, told once: when Home Assistant has started, or at the stop
        of an entry that unloads before."""
        self._untold_unsub = None
        untold, self._untold = self._untold, None
        if untold is not None:
            self._fire(untold)

    # -- what the press is judged by ------------------------------------------------------------

    def _mapped(self) -> bool:
        return Signal.DHW_ACTIVE in self._coordinator.config.signals

    def charging(self, now: float) -> bool | None:
        """ "Hot water active" now, fresh and within its 2-hour rule; ``None`` where it is not
        picked, not known, stale or stuck — or where the boiler heats no hot water at all."""
        coordinator = self._coordinator
        if not self._mapped() or not coordinator.config.monitor.monitor.has_dhw:
            return None
        snapshot = coordinator.transport.snapshot(now)
        reading = snapshot.flag(Signal.DHW_ACTIVE, coordinator.max_age(Signal.DHW_ACTIVE))
        start = (
            run_start((coordinator.history.signal(Signal.DHW_ACTIVE),), signal_on, now)
            if reading is True
            else None
        )
        return law.signal_now(reading, start, now)

    def refusal(self, now: float) -> Refusal | None:
        """Why a press would be refused now; ``None``: it would be taken."""
        return law.refusal(
            heats_hot_water=self.available, on=self._state.on, charging=self.charging(now)
        )

    def view(self, now: float) -> dict[str, Any]:
        """What the Boiler page's tile and the AI assistants' tool read (I22's shared shape)."""
        state = self._state
        refused = self.refusal(now)
        return {
            "available": self.available,
            "on": state.on,
            "asked_at": state.asked_at,
            "until": law.until(state),
            "limit_s": law.LIMIT_S,
            "refusal": None if refused is None else refused.value,
            "last": None if state.last is None else state.last.view(),
        }

    # -- the request ----------------------------------------------------------------------------

    async def async_request(self) -> str | None:
        """A press: the request on, or the refusal's code — ``NOT_RUNNING`` once the entry is
        stopping. Nothing is written to the boiler."""
        now = _now()
        if self._stopped:
            return NOT_RUNNING
        state, refused = law.press(
            self._state, now=now, heats_hot_water=self.available, charging=self.charging(now)
        )
        if refused is not None:
            return refused.value
        self._state = state
        _LOGGER.info("Hot water: heat-now request on, until %s at the latest", law.until(state))
        journal = self._coordinator.journal
        if journal is not None:
            journal.hot_water_requested(now)
        self._follow()
        self._notify()
        await self._async_save()
        return None

    def _follow(self) -> None:
        """Watch "hot water active" and the clock while the request is on."""
        self._unfollow()

        @callback
        def expire(_at: datetime) -> None:
            self._limit_unsub = None
            now = _now()
            charging = self.charging(now)
            self._end(law.at_limit(self._state, now, charging=charging, mapped=self._mapped()))

        self._limit_unsub = async_call_later(self._hass, law.LIMIT_S, expire)

        @callback
        def look() -> None:
            if not self._state.on:
                return
            now = _now()
            if self.charging(now) is True:
                self._end(law.charge_seen(self._state, now))

        entity = self._coordinator.config.signals.get(Signal.DHW_ACTIVE)
        if entity is not None:
            self._watch_unsubs.append(
                async_track_state_change_event(self._hass, [entity], self._event(look))
            )
        # A reading that turns fresh without a state change is caught at the monitor's refresh.
        self._watch_unsubs.append(self._coordinator.async_add_listener(look))

    @staticmethod
    def _event(
        look: Callable[[], None],
    ) -> Callable[[Event[EventStateChangedData]], None]:
        @callback
        def changed(_event: Event[EventStateChangedData]) -> None:
            look()

        return changed

    def _unfollow(self) -> None:
        if self._limit_unsub is not None:
            self._limit_unsub()
            self._limit_unsub = None
        for unsub in self._watch_unsubs:
            unsub()
        self._watch_unsubs = []

    @callback
    def _end(self, state: RequestState) -> None:
        """The request off with its outcome: journaled, shown, told, stored — once."""
        last = law.ended(self._state, state)
        if last is None:
            return
        self._unfollow()
        self._state = state
        _LOGGER.info("Hot water: heat-now request off (%s)", last.outcome.value)
        self._journal_end(last)
        self._notify()
        self._fire(last)
        self._hass.async_create_task(self._async_save(), eager_start=True)

    def _journal_end(self, last: Last, at: float | None = None) -> None:
        journal = self._coordinator.journal
        if journal is not None:
            journal.hot_water_request_ended(last, at)

    def _fire(self, last: Last) -> None:
        """The end told to automations (I25.1): after the sensor shows the request off, so a
        condition "no request on" holds."""
        self._hass.bus.async_fire(HOT_WATER_REQUEST_ENDED_EVENT, ended_event_data(last))

    # -- listeners and the store ----------------------------------------------------------------

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        """Call ``listener`` at each change of the request: the binary sensor writes its state
        at once, so an automation triggers on the press itself."""
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove

    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    async def _async_save(self) -> None:
        try:
            await self._store.async_save(law.state_to_stored(self._state))
        except Exception:  # the request goes on: only a restart's "cut short" depends on it
            count_failed(self._hass, "hot_water_request")
            _LOGGER.exception("The hot-water request's store cannot be written")

    # -- the stop -------------------------------------------------------------------------------

    async def _async_at_stop(self) -> None:
        # Home Assistant is going through its list of shutdown jobs: removing this one from it
        # now would make it skip the next job, so it stays.
        self._stop_unsub = None
        await self.async_stop()

    async def async_stop(self) -> None:
        """The entry unloads, or Home Assistant stops: a request on ends, cut short by the stop,
        journaled before the journal's own stop. Never raises."""
        if self._stopped:
            return
        self._stopped = True
        try:
            self._unfollow()
            if self._untold_unsub is not None:  # Home Assistant had not started yet
                self._untold_unsub()
            self._tell_untold()
            before = self._state
            self._state = law.cut_by_stop(before, _now())
            last = law.ended(before, self._state)
            if last is not None:
                self._journal_end(last)
                self._notify()
                self._fire(last)
                await self._async_save()
        except Exception:
            count_failed(self._hass, "hot_water_request")
            _LOGGER.exception("The hot-water request could not be ended at the stop")
        if self._stop_unsub is not None:  # not from the shutdown job itself, which keeps it
            self._stop_unsub()
            self._stop_unsub = None
