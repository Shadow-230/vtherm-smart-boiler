"""VT's central boiler decider (W61): whether the running VT asks one at all (the settings offer
the guard of open valves only there), and the plugin as that decider (R21 to R26), which tells VT
"no heat" while the plugin holds heating back, so that VT's Auto-TPI does not learn from cold
cycles. Nothing that protects the boiler rests on that answer: the plugin holds the boiler itself.

VT takes one decider at a time. Zone Boiler Demand comes first: where it is set up the plugin never
registers, and it leaves the place at Home Assistant's announcement of its entry, before that
plugin's own setup looks for it. Everything goes through ``vtherm_api``'s public interface (I12);
an older one without a decider is found by its missing methods, never at import. No error of the
plugin's ever reaches VT, and none of VT's reaches control."""

from __future__ import annotations

import logging
from collections.abc import Callable
from enum import StrEnum
from typing import Any

from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .failed_reads import count_failed
from .feature_manager import existing_api
from .vtherm_link import ZONE_BOILER_DEMAND_DOMAINS, zone_boiler_demand_set_up

_LOGGER = logging.getLogger(__name__)


def vt_asks_decider(hass: HomeAssistant) -> bool:
    """Whether the running VT asks a central boiler decider. The one call that tells it is the
    request for a decision: a VT that asks none refuses it as "not supported"; one that does but
    has no central boiler loaded now (a reload, the boiler off) refuses it as "not configured",
    which says it asks; otherwise the request goes through, which is harmless — VT decides once
    more. An older ``vtherm_api``, no VT, or anything unexpected: no. Never raises."""
    api = existing_api(hass)
    request = getattr(api, "request_central_boiler_decision", None)
    if not callable(request):
        return False
    try:
        from vtherm_api import (
            CentralBoilerDeciderNotConfiguredError,
            CentralBoilerDeciderNotSupportedError,
        )
    except ImportError:
        return False
    try:
        request()
    except CentralBoilerDeciderNotSupportedError:
        return False
    except CentralBoilerDeciderNotConfiguredError:
        return True
    except Exception:
        count_failed(hass, "vt_decider")
        _LOGGER.debug("VT's central boiler decider could not be asked about", exc_info=True)
        return False
    return True


class DeciderState(StrEnum):
    """Who tells VT whether its boiler may heat."""

    OFF = "off"  # the plugin has nothing to tell, or does not run
    US = "smart_boiler"
    ZONE_BOILER_DEMAND = "zone_boiler_demand"  # set up, or still holding the place
    OTHER = "other"  # another plugin holds the place
    NOT_SUPPORTED = "not_supported"  # this VT, or its API, asks nobody
    WAITING = "waiting"  # VT or its API is not there yet, or the registration failed


_SAID = {
    DeciderState.US: "Smart Boiler now tells Versatile Thermostat when it holds heating back",
    DeciderState.ZONE_BOILER_DEMAND: (
        "Zone Boiler Demand is there: it tells Versatile Thermostat whether the boiler may heat, "
        "not Smart Boiler"
    ),
    DeciderState.OTHER: (
        "Another plugin (%s) already decides on Versatile Thermostat's boiler: Smart Boiler holds "
        "heating back without telling Versatile Thermostat"
    ),
    DeciderState.NOT_SUPPORTED: (
        "This Versatile Thermostat asks no plugin about its boiler: Smart Boiler holds heating "
        "back without telling it"
    ),
}


class BoilerDecider:
    """What VT asks before its boiler's command (R21 to R26). It answers from memory: ``False``
    while the plugin holds heating back, else ``None`` — VT's own thresholds decide —, never
    ``True``, which VT would obey even in "Stopped" (R23)."""

    def __init__(
        self, hass: HomeAssistant, *, wanted: bool, vt_heat: Callable[[], bool | None]
    ) -> None:
        """``wanted``: control is set up, and the guard, the cut-off or the least pause after
        heating (W4) can hold heating back; ``vt_heat``: VT's helper as it reads now."""
        self._hass = hass
        self._wanted = wanted
        self._vt_heat = vt_heat
        self.state = DeciderState.OFF
        self._started = False
        self._stopped = False
        self._no_heat = False  # the answer: "no heat" (``False``), or VT's thresholds (``None``)
        self._tell = False  # the answer changed, and VT was not asked to decide anew yet
        self._would_call: bool | None = None  # VT's thresholds, as its last question gave them
        self._api: Any | None = None  # the API object last seen, where the registration is
        self._remove: CALLBACK_TYPE | None = None  # takes the registration away
        self._unsub_entries: CALLBACK_TYPE | None = None
        self._told: set[tuple[DeciderState, str]] = set()  # what the log already says
        self._failure_told = False

    def start(self) -> CALLBACK_TYPE:
        """Registers where the place is free, and follows Zone Boiler Demand's entries — last in
        the setup, once nothing can fail. Returns what takes it all away. Never raises."""
        if self._wanted and not self._started and not self._stopped:
            self._started = True
            self._unsub_entries = async_dispatcher_connect(
                self._hass, SIGNAL_CONFIG_ENTRY_CHANGED, self._on_entry_changed
            )
            self._check()
        return self.stop

    @callback
    def stop(self) -> None:
        """Leaves VT's thresholds to decide and follows nothing any more; a second call does
        nothing. Never raises."""
        self._stopped = True
        self._no_heat = self._tell = False  # first: VT is never left with a "no" nobody ends
        if self._unsub_entries is not None:
            self._unsub_entries()
            self._unsub_entries = None
        self._leave()
        self._api = None
        self.state = DeciderState.OFF

    @callback
    def _on_entry_changed(self, _change: ConfigEntryChange, entry: ConfigEntry) -> None:
        """Zone Boiler Demand added or switched on: Home Assistant says so before it sets the
        entry up, and the place is free by then. Removed: registered at once. Switched off: said
        before its unload, so the next steps find the place free."""
        if entry.domain in ZONE_BOILER_DEMAND_DOMAINS and not self._stopped:
            self._check()

    def follow(self, held: bool | None, now: float) -> None:
        """After each step of control (``now``): ``held``, whether the plugin holds heating back;
        ``None``, it does not know. Looks whether the place is still the plugin's and asks VT to
        decide anew where the answer changed (R24). Before ``start`` it is only remembered. Never
        raises."""
        if not self._wanted or self._stopped:
            return
        no_heat = held is True
        if no_heat is not self._no_heat:
            self._no_heat = no_heat
            self._tell = True
        if not self._started:
            return
        self._check()
        if self._tell and self.state is DeciderState.US:
            self._ask_anew()

    @property
    def would_call(self) -> bool | None:
        """R18: whether VT would call the boiler if the plugin held nothing back — what VT's
        thresholds said at its last question; its helper where VT asks nobody; else not known."""
        if self.state is DeciderState.US:
            return self._would_call
        if self.state is DeciderState.NOT_SUPPORTED:
            try:
                return self._vt_heat()
            except Exception:
                self._log_failure("VT's helper could not be read")
        return None

    @property
    def rooms_decide(self) -> bool:
        """R18: whether a room that calls stands for VT's call, as VT asks a decider and what its
        thresholds say is not known: the plugin is the decider and VT has told it nothing yet, or
        another plugin holds the place now. Everywhere else VT's helper alone tells — also beside
        Zone Boiler Demand that decides nothing: not loaded, or a VT that asks nobody. Never
        raises."""
        if self.state is DeciderState.US:
            return self._would_call is None
        if self.state not in (DeciderState.ZONE_BOILER_DEMAND, DeciderState.OTHER):
            return False
        try:
            holder = getattr(existing_api(self._hass), "get_central_boiler_decider", None)
            current = holder() if callable(holder) else None
        except Exception:
            self._log_failure("Could not look at VT's boiler decider")
            return False
        return current is not None and current is not self

    def decide_central_boiler(self, request: Any) -> bool | None:
        """VT's question. Answered from memory; only what VT's thresholds say is kept (R18).
        Never raises, and asks VT nothing (``vtherm_api``'s contract)."""
        try:
            said = request.threshold_decision
        except Exception:  # never into VT
            said = None
        self._would_call = said if isinstance(said, bool) else None
        return False if self._no_heat else None

    def _check(self) -> None:
        """The place in VT as it is now: taken, kept, given up or tried again. Never raises."""
        try:
            self._follow_place()
        except Exception:
            self._log_failure("Could not look at VT's boiler decider")

    def _follow_place(self) -> None:
        api = existing_api(self._hass)
        if api is not None and api is not self._api:
            self._leave()  # VT made a new API: the old one's registration is worth nothing
            self._api = api
        register = getattr(api, "register_central_boiler_decider", None)
        holder = getattr(api, "get_central_boiler_decider", None)
        unable = api is not None and not (callable(register) and callable(holder))
        if zone_boiler_demand_set_up(self._hass):
            self._leave()
            self._set_state(
                DeciderState.NOT_SUPPORTED if unable else DeciderState.ZONE_BOILER_DEMAND
            )
            return
        if unable:
            self._set_state(DeciderState.NOT_SUPPORTED)
            return
        if register is None or holder is None:  # no API now; a registration is kept with it
            self._set_state(DeciderState.WAITING)
            return
        current = holder()
        if current is self and self._remove is not None:
            self._set_state(DeciderState.US)
            return
        self._remove = None  # lost: it would take away nothing, or a later registration
        self._would_call = None
        if current is not None:
            self._set_taken(current)
            return
        self._register(register, holder)

    def _register(self, register: Callable[[Any], Any], holder: Callable[[], Any]) -> None:
        """Takes the free place. VT decides anew by itself then, and may ask within the call."""
        try:
            from vtherm_api import (
                CentralBoilerDeciderAlreadyRegisteredError,
                CentralBoilerDeciderNotSupportedError,
            )
        except ImportError:
            self._set_state(DeciderState.NOT_SUPPORTED)
            return
        try:
            self._remove = register(self)
        except CentralBoilerDeciderNotSupportedError:
            self._set_state(DeciderState.NOT_SUPPORTED)
        except CentralBoilerDeciderAlreadyRegisteredError:
            self._set_taken(holder())
        except Exception:
            self._set_state(DeciderState.WAITING)  # tried again at the next step
            self._log_failure("Could not register as VT's boiler decider")
        else:
            self._tell = False
            self._set_state(DeciderState.US)

    def _leave(self) -> None:
        """Takes the registration away, where there is one; VT then decides by its thresholds.
        ``vtherm_api`` leaves another plugin's later registration alone."""
        remove, self._remove = self._remove, None
        self._would_call = None
        if remove is None:
            return
        try:
            remove()
        except Exception:
            self._log_failure("Could not leave VT's boiler decider")

    def _ask_anew(self) -> None:
        """VT decides again, after this call or within it: the answer is already in place, and
        answering asks nothing. Refused while VT has no boiler to command — a reload, no commands
        —: VT asks by itself once it has one. Anything else is tried again at the next step."""
        from vtherm_api import (
            CentralBoilerDeciderNotConfiguredError,
            CentralBoilerDeciderNotSupportedError,
        )

        self._tell = False
        if self._api is None:
            return
        try:
            self._api.request_central_boiler_decision()
        except CentralBoilerDeciderNotConfiguredError, CentralBoilerDeciderNotSupportedError:
            _LOGGER.debug("VT decides on its boiler once it can")
        except Exception:
            self._tell = True
            self._log_failure("Could not ask VT to decide on its boiler")

    def _set_taken(self, decider: object) -> None:
        """Another decider holds the place: Zone Boiler Demand's, switched off but not unloaded
        yet, or another plugin's. Told by its class's module, as VT's log names it."""
        kind = type(decider)
        if any(part in ZONE_BOILER_DEMAND_DOMAINS for part in kind.__module__.split(".")):
            self._set_state(DeciderState.ZONE_BOILER_DEMAND)
        else:
            self._set_state(DeciderState.OTHER, f"{kind.__module__}.{kind.__qualname__}")

    def _set_state(self, state: DeciderState, who: str = "") -> None:
        """Each state, and each other plugin, is logged once in a run, not at every step."""
        self.state = state
        text = _SAID.get(state)
        if text is None or (state, who) in self._told:
            return
        self._told.add((state, who))
        if who:
            _LOGGER.info(text, who)
        else:
            _LOGGER.info(text)

    def _log_failure(self, what: str) -> None:
        """An unexpected error, with its trace: a warning the first time, then for debugging."""
        count_failed(self._hass, "vt_decider")  # W68
        log = _LOGGER.debug if self._failure_told else _LOGGER.warning
        self._failure_told = True
        log(what, exc_info=True)
