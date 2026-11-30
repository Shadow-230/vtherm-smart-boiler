"""The release of a modulation cap an earlier version may have left (I13.7, removed in I14.3).

The owner removed the cap for good (2026-11-29, plan I14 decision 4). A version from before may
have left one in the boiler or its gateway; the control store says so (``in_force``). Control
releases it at its first start — through the cap's own writer (``transport.writers.CapWriter``),
apart from the setpoint's guards: nothing here holds heating back, and a write that fails is
shown, and sent again a minute later. A release is done once its write went through and, where
the cap's number entity holds its value (ESPHome), once the entity shows it. One whose value
lapses (EMS-ESP's ``selburnpow``, within about a minute) is released by one write, which goes
whatever comes of it. The gateways read nothing back: their ``MM=`` cleared passes the
thermostat's own value on, or 100 % stand-alone. A release not done within ``READ_BACK_WAIT_S``
raises a repair issue, deleted once it is done.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN
from .control_config import ControlOptions, WritePath
from .core.guards import WriteType
from .core.modulation_cap import READ_BACK_WAIT_S, read_back_shows
from .transport.writers import CapWriter, WriteError, make_cap_writer
from .units import parse_number

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

# What control's state shows while a release is owed: its write failing, or a read-back that
# does not show it.
CAP_WRITE_FAILED = "write_failed"
CAP_NOT_SHOWN = "not_shown"
# A write that failed, or a release its read-back does not show yet, is sent again this often.
CAP_RETRY_S = 60.0
# A repair issue, ``<this>_<entry>``, while a release is not done after ``READ_BACK_WAIT_S``.
NOT_RELEASED_ISSUE = "modulation_cap_not_released"

type CapWriterFactory = Callable[[HomeAssistant, ControlOptions], CapWriter | None]


@dataclass(frozen=True, slots=True)
class CapStatus:
    """What control's state shows of a release still owed (``None``: none owed, or one going
    as it should)."""

    state: str | None = None


def _since(moment: float | None, now: float) -> float | None:
    """How long ago ``moment`` was; ``None`` where never, or ahead of ``now`` (a clock set
    back)."""
    if moment is None or moment > now:
        return None
    return now - moment


class CapUnit:
    """The release for one control unit. ``in_force``: the boiler may hold a cap an earlier
    version left — read from control's store, and released at the next start."""

    def __init__(
        self,
        hass: HomeAssistant,
        options: ControlOptions,
        entry_id: str,
        factory: CapWriterFactory = make_cap_writer,
    ) -> None:
        self._hass = hass
        self._options = options
        self._issue_id = f"{NOT_RELEASED_ISSUE}_{entry_id}"
        self._factory = factory
        self._writer: CapWriter | None = None
        self._built = False
        self.in_force = False
        self._owed_since: float | None = None  # the first release tried in this run
        self._released_at: float | None = None  # a release written, its read-back awaited
        self._failed_at: float | None = None
        self._expected: float | None = None  # what the read-back must show
        self._issue = False
        self.status = CapStatus()
        self._warned = False
        # A number entity whose values lapse (declared as the setpoint entity): its cap goes by
        # itself within about a minute once it is no longer written.
        self._lapses = (
            options.write_path is WritePath.ENTITY and options.write_type is WriteType.EXPIRING
        )

    def _target(self) -> CapWriter | None:
        if not self._built:
            self._built = True
            self._writer = self._factory(self._hass, self._options)
        return self._writer

    async def async_follow(self, now: float) -> None:
        """One control step: a cap still owed is released, and shown while it is not done."""
        await self.async_release(now)
        self.status = self._shown(now)
        self._follow_issue(now)

    def _shown(self, now: float) -> CapStatus:
        if not self.in_force:
            return CapStatus()
        if self._failed_at is not None:
            return CapStatus(CAP_WRITE_FAILED)
        waited = _since(self._owed_since, now)
        if self._read_back() is False and waited is not None and waited >= READ_BACK_WAIT_S:
            return CapStatus(CAP_NOT_SHOWN)
        return CapStatus()

    def _follow_issue(self, now: float) -> None:
        """The repair issue while a release is not done ``READ_BACK_WAIT_S`` after the first
        try; deleted once it is."""
        if not self.in_force:
            if self._issue:
                self._issue = False
                ir.async_delete_issue(self._hass, DOMAIN, self._issue_id)
            return
        waited = _since(self._owed_since, now)
        if self._issue or waited is None or waited < READ_BACK_WAIT_S:
            return
        self._issue = True
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            self._issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=NOT_RELEASED_ISSUE,
        )

    async def async_release(self, now: float, timeout_s: float | None = None) -> None:
        """The device's own maximum again, where the boiler may hold a cap of ours. Never
        raises: a hand-back must not stop on it."""
        if not self.in_force:
            return
        if self._owed_since is None:
            self._owed_since = now
        writer = self._target()
        if writer is None:
            _LOGGER.warning(
                "A modulation cap of the plugin's may still be in force, and nothing is set up "
                "to release it: check the boiler's maximum modulation"
            )
            self._forget()
            return
        if self._released_at is not None:
            if self._read_back() is not False:
                self._forget()
                return
            waited = _since(self._released_at, now)
            if waited is not None and waited < CAP_RETRY_S:
                return
        if self._retry_wait(now):
            return
        try:
            shown = await writer.release(timeout_s)
        except WriteError as err:
            self._failed(now, str(err))
            self._lapse()
            return
        except Exception:  # a bug must not stop a hand-back: tried again a minute later
            _LOGGER.exception("Releasing the modulation cap failed")
            self._failed_at = now
            self._lapse()
            return
        if self._lapses:
            self._forget()  # one write: the value lapses by itself anyway
            return
        self._released_at = now
        self._wrote(shown)
        if self._read_back() is not False:
            self._forget()

    def _lapse(self) -> None:
        """A release that failed on an entity whose values lapse: never sent again — the cap
        goes by itself within about a minute."""
        if self._lapses:
            self._forget()

    def _retry_wait(self, now: float) -> bool:
        """A write failed less than ``CAP_RETRY_S`` ago: wait."""
        waited = _since(self._failed_at, now)
        return waited is not None and waited < CAP_RETRY_S

    def _wrote(self, shown: float | None) -> None:
        if self._warned:
            _LOGGER.info("The modulation cap's release works again")
        self._failed_at = None
        self._warned = False
        self._expected = shown

    def _failed(self, now: float, message: str) -> None:
        self._failed_at = now
        if self._warned:
            _LOGGER.debug("The modulation cap's release failed again: %s", message)
            return
        _LOGGER.warning("The modulation cap's release failed; sent again in a minute: %s", message)
        self._warned = True

    def _read_back(self) -> bool | None:
        """Whether the cap's read-back shows the release; ``None``: nothing to judge — no
        read-back, or none reported."""
        entity = None if self._writer is None else self._writer.read_back
        if entity is None or self._expected is None:
            return None
        state = self._hass.states.get(entity)
        return read_back_shows(None if state is None else parse_number(state.state), self._expected)

    def _forget(self) -> None:
        self.in_force = False
        self._owed_since = None
        self._released_at = None
        self._expected = None
