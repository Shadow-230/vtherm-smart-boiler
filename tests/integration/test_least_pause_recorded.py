"""W4, a hold read back from the recorder (``research/2026-12-31-plan-w61/fixes-6-pause.md``, point
6; ``fixes-7-pause.md``, point 3's last paragraph): the sensor "Heating held" as it was shown when
the plugin was not running, with and without the ``reason`` the recorder kept.

Point 6: a pause read back from the recorder — with the limit of open valves off it is a pause,
never the limit's hold; with both on it follows the sensor's recorded reason if there is one, else
it is "shown". The pure kind ``shown_pause`` (``History.hold_at``) is in
``tests/core/test_pause_look3.py``.

Written from those texts, not from the code. The recorder is the small stand-in of
``test_history_copy``.
"""

# The control tests' ``rig`` fixture and the copy tests' ``recorded`` are imported by name: each
# test's parameter of that name is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

from typing import Any

import pytest

from custom_components.vtherm_smart_boiler.core.history import HoldKind

from .test_control import Rig, rig  # noqa: F401
from .test_history_copy import Recorder
from .test_valve_guard_history import history, now
from .test_valve_guard_history_copy import (  # noqa: F401
    HOUR,
    again,
    plain,
    recorded,
    registered,
    row,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

PAUSE_ON = {"guard": False, "least_pause": True, "least_pause_min": 5}
BOTH_ON = {"guard": True, "least_pause": True, "least_pause_min": 5}
LIMIT_ONLY = {"guard": True}
PAUSE_OFF = {"guard": True, "least_pause": False}


@pytest.mark.parametrize(
    ("settings", "attributes", "kind"),
    [
        # The limit off, the pause on: a hold can only have been the pause's.
        (PAUSE_ON, {}, "shown_pause"),
        (PAUSE_ON, {"reason": None}, "shown_pause"),
        (PAUSE_ON, {"reason": "least_pause"}, "shown_pause"),
        # Both on: the recorded reason tells; with none, it is "shown".
        (BOTH_ON, {}, "shown"),
        (BOTH_ON, {"reason": None}, "shown"),
        (BOTH_ON, {"reason": "least_pause"}, "shown_pause"),
        (BOTH_ON, {"reason": "valves_too_closed"}, "shown"),
        (BOTH_ON, {"reason": "valves_not_known"}, "shown"),
        (BOTH_ON, {"reason": "no_such_reason"}, "shown"),
        (BOTH_ON, {"reason": 7}, "shown"),
        # The pause off: never the pause where no reason says so; a recorded reason is the
        # evidence of what held then, whatever the option is now.
        (LIMIT_ONLY, {}, "shown"),
        (PAUSE_OFF, {}, "shown"),
        (PAUSE_OFF, {"reason": "least_pause"}, "shown_pause"),
    ],
    ids=[
        "pause_only_no_reason",
        "pause_only_reason_none",
        "pause_only_reason_pause",
        "both_no_reason",
        "both_reason_none",
        "both_reason_pause",
        "both_reason_limit",
        "both_reason_lock",
        "both_reason_unknown",
        "both_reason_number",
        "limit_only_no_reason",
        "pause_off_no_reason",
        "pause_off_reason_pause",
    ],
)
async def test_a_hold_read_back_is_the_pause_only_where_the_pause_can_have_made_it(
    rig: Rig,
    recorded: Recorder,
    settings: dict[str, Any],
    attributes: dict[str, Any],
    kind: str,
) -> None:
    """Point 6: the state ("on") is what was recorded; which hold it was comes from the reason, or
    — where none is recorded — from which of the two options was on."""
    entity = await registered(rig, **settings)
    t0 = now()
    row(recorded, entity, t0 - 4 * HOUR, "on", attributes)
    row(recorded, entity, t0 - 2 * HOUR, "off", attributes)
    await again(rig, copy=False)
    found = [(t, v) for t, v in plain(rig) if t < t0 - 60]
    assert [v for _t, v in found] == [kind, "none"]
    assert history(rig).held_back(t0 - 3 * HOUR)
    assert not history(rig).held_back(t0 - HOUR)


@pytest.mark.parametrize("reason", ["no_such_reason", 7, "outdoor_cutoff", ""])
async def test_a_reason_no_word_of_the_pause_with_the_limit_off_is_a_hold_read_back_all_the_same(
    rig: Rig, recorded: Recorder, reason: Any
) -> None:
    """The texts say a hold read back with the limit off is a pause where no reason is recorded;
    for a reason recorded that is no word of the pause's they say nothing. The safe outcome only:
    it is a hold, either kind of "shown", never a lost hold and never the limit's ("held")."""
    entity = await registered(rig, **PAUSE_ON)
    t0 = now()
    row(recorded, entity, t0 - 4 * HOUR, "on", {"reason": reason})
    row(recorded, entity, t0 - 2 * HOUR, "off")
    await again(rig, copy=False)
    found = [v for t, v in plain(rig) if t < t0 - 60]
    assert found[0] in {"shown", "shown_pause"}
    assert found[1:] == ["none"]
    assert history(rig).held_back(t0 - 3 * HOUR)


async def test_a_pause_read_back_is_a_pause_where_a_room_wanted_heat_and_idle_where_none_did(
    rig: Rig, recorded: Recorder
) -> None:
    """With the limit off and no reason recorded, the history still tells who wanted heat from the
    helper and the rooms: a pause that kept wanted heat back, or one that kept none."""
    entity = await registered(rig, **PAUSE_ON)
    helper = rig.zones.helper
    t0 = now()
    row(recorded, entity, t0 - 6 * HOUR, "off")
    row(recorded, helper, t0 - 6 * HOUR, "off")
    row(recorded, entity, t0 - 5 * HOUR, "on")  # held, VT's helper off: nobody wanted heat
    row(recorded, entity, t0 - 4 * HOUR, "off")
    row(recorded, helper, t0 - 3 * HOUR, "on")
    row(recorded, entity, t0 - 3 * HOUR + 60, "on")  # held, VT's helper on: a pause that waited
    row(recorded, entity, t0 - 2 * HOUR, "off")
    await again(rig, copy=False)
    found = history(rig)
    assert found.hold_at(t0 - 5 * HOUR + 600) is HoldKind.IDLE
    assert found.hold_at(t0 - 3 * HOUR + 600) is HoldKind.PAUSE
    assert found.hold_at(t0 - 4 * HOUR + 600) is HoldKind.NONE
    assert found.hold_at(t0 - 2 * HOUR + 600) is HoldKind.NONE
    assert found.held_back(t0 - 5 * HOUR + 600)
    assert found.held_wanted_s(t0 - 6 * HOUR, t0 - HOUR) == 0.0  # a pause takes no minutes of heat


async def test_a_limits_hold_read_back_beside_the_pause_still_takes_its_wanted_minutes(
    rig: Rig, recorded: Recorder
) -> None:
    """Both on, the reason recorded as the limit's: its hour with VT's helper on counts as wanted
    heat held, as without the pause option."""
    entity = await registered(rig, **BOTH_ON)
    helper = rig.zones.helper
    t0 = now()
    row(recorded, entity, t0 - 6 * HOUR, "off")
    row(recorded, helper, t0 - 6 * HOUR, "on")
    row(recorded, entity, t0 - 3 * HOUR, "on", {"reason": "valves_too_closed"})
    row(recorded, entity, t0 - 2 * HOUR, "off")
    await again(rig, copy=False)
    found = history(rig)
    assert found.hold_at(t0 - 3 * HOUR + 600) is HoldKind.HELD
    assert found.held_wanted_s(t0 - 6 * HOUR, t0 - HOUR) == pytest.approx(HOUR, abs=5)


async def test_the_recorders_attributes_of_a_state_that_is_not_on_tell_nothing_of_the_pause(
    rig: Rig, recorded: Recorder
) -> None:
    """Negative: a reason on an "off", "unavailable" or unknown row is no pause: none, not known,
    not known."""
    entity = await registered(rig, **BOTH_ON)
    t0 = now()
    row(recorded, entity, t0 - 6 * HOUR, "off", {"reason": "least_pause"})
    row(recorded, entity, t0 - 5 * HOUR, "unavailable", {"reason": "least_pause"})
    row(recorded, entity, t0 - 4 * HOUR, "unknown", {"reason": "least_pause"})
    row(recorded, entity, t0 - 3 * HOUR, "on", {"reason": "least_pause"})
    await again(rig, copy=False)
    found = [(t, v) for t, v in plain(rig) if t < t0 - 60]
    assert [v for _t, v in found] == ["none", None, "shown_pause"]
