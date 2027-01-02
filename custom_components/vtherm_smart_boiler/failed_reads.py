"""W68 (``docs/en/development/plans/plan-w68-failed-reads.md``): the failed reads of this Home
Assistant run, kept in ``hass.data`` so that a reload of the plugin does not forget them, and told
in the diagnostics file (``read_failures``) and by the assistants' tools (``incomplete``).

Called where an error is caught, so nothing here raises."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from types import TracebackType
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN
from .core.failed_reads import FailedReads

_KEY: HassKey[FailedReads] = HassKey(f"{DOMAIN}_failed_reads")
_PACKAGE = Path(__file__).parent
_LOGGER = logging.getLogger(__name__)


def failed_reads(hass: HomeAssistant) -> FailedReads:
    """This run's failed reads."""
    return hass.data.setdefault(_KEY, FailedReads())


def _where(trace: TracebackType | None) -> str | None:
    """The plugin's own file and line nearest to the error."""
    found = None
    while trace is not None:
        path = Path(trace.tb_frame.f_code.co_filename)
        if path.is_relative_to(_PACKAGE):
            found = f"{path.relative_to(_PACKAGE).as_posix()}:{trace.tb_lineno}"
        trace = trace.tb_next
    return found


def count_failed(hass: HomeAssistant, place: str, *, to_log: bool = False) -> bool:
    """Count the error being caught now at ``place``, for a caller with a rule of its own for the
    log. With ``to_log`` (``read_failed``): whether it is the first to be logged there since a read
    worked."""
    try:
        error = sys.exception()
        kind = "unknown" if error is None else type(error).__name__
        where = None if error is None else _where(error.__traceback__)
        return failed_reads(hass).failed(
            place, kind, where, dt_util.utcnow().timestamp(), to_log=to_log
        )
    except Exception:  # the count never adds an error to the one it counts
        _LOGGER.debug("A failed read could not be counted", exc_info=True)
        return True


def read_failed(
    hass: HomeAssistant, place: str, logger: logging.Logger, text: str, *values: object
) -> None:
    """Count the error being caught now at ``place`` and log it with its trace: as an error the
    first time since a read there worked, else for debugging."""
    level = logging.ERROR if count_failed(hass, place, to_log=True) else logging.DEBUG
    logger.log(level, text, *values, exc_info=True)


def read_worked(hass: HomeAssistant, place: str) -> None:
    """A read at ``place`` worked."""
    failed_reads(hass).worked(place)


def failures_told(hass: HomeAssistant) -> list[dict[str, Any]]:
    """The failed reads as the diagnostics file tells them, each time as ISO 8601."""
    return [
        row | {at: dt_util.utc_from_timestamp(row[at]).isoformat() for at in ("first", "last")}
        for row in failed_reads(hass).told()
    ]
