"""VT's central boiler decider, as far as the settings need it (W61): whether the running VT asks
a decider at all. The guard of open valves is offered only there, as its "no" can reach VT
through no other way. Read through ``vtherm_api``'s public interface only (I12); the decider's own
registration is another step."""

from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant

from .feature_manager import existing_api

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
        _LOGGER.debug("VT's central boiler decider could not be asked about", exc_info=True)
        return False
    return True
