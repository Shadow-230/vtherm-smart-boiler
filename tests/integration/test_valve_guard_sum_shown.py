"""W61.13 (``plan-w61-enough-flow.md``, fixes of the entities, point 7): the sum of the openings is
shown as whole percent points, always rounded down, so a sum short of the start sum never reads as
if it had reached it — the same on the sensor's attribute, in the lock's repair and its event. A
sum a hair below a whole number by its floating point is that number.

The assistants' tools and the journal are told the same way in ``test_valve_guard_assistants.py``
and ``test_valve_guard_journal.py``. Written from the plan and the fixes' list, not from the code.
"""

# The control tests' fixtures are imported by name: each test's parameter of that name is the
# fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import pytest

from .test_control import FakeRelay, Rig, relay, rig  # noqa: F401
from .valve_guard_house import (
    LOCK_ISSUE,
    MINUTE,
    PATHS,
    open_house,
    valve_room,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

both_paths = pytest.mark.parametrize("path", PATHS)

# (a valve's reading, what is shown of it): short of 50 is never 50, a hair below a whole is it.
READINGS = [
    ("49.6", 49),
    ("49.99999", 49),
    ("49.9999999", 50),
    ("49.4", 49),
    ("30", 30),
    ("12.4", 12),
    ("19.9999999", 20),
]


@both_paths
@pytest.mark.parametrize(("reading", "shown"), READINGS, ids=repr)
async def test_the_sensor_tells_the_sum_rounded_down(
    rig: Rig, relay: FakeRelay, path: str, reading: str, shown: int
) -> None:
    valve_room(rig, "living", reading)
    house = await open_house(rig, path, relay)
    await house.run(2 * MINUTE)
    told = house.told("openings_sum")
    assert told == shown
    assert isinstance(told, int)  # a whole number of points, as a sensor shows it


@both_paths
async def test_a_sum_short_of_the_start_sum_is_shown_short_of_it_and_the_boiler_stays_off(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """49.6 against a start sum of 50: shown 49, the limit still holds; 50.0 is the start."""
    valve_room(rig, "living", "49.6")
    house = await open_house(rig, path, relay)
    await house.run(2 * MINUTE)
    assert house.told("openings_sum") == 49
    assert not house.lit()
    rig.zones.set_valve("living", "50")
    await house.run(30)
    assert house.told("openings_sum") == 50
    assert house.heats()


@both_paths
@pytest.mark.parametrize(("reading", "shown"), [("49.6", "49"), ("49.9999999", "50")], ids=repr)
async def test_the_locks_repair_and_event_tell_the_sum_rounded_down(
    rig: Rig, relay: FakeRelay, path: str, reading: str, shown: str
) -> None:
    """A valve that cannot be read beside one open a hair short of the start: the lock's repair
    has the sum in its words and the event in its figures, both as the sensor shows it."""
    valve_room(rig, "living", "unavailable")
    valve_room(rig, "bath", reading)
    house = await open_house(rig, path, relay, settle=True)
    await house.run(3 * MINUTE)
    found = house.issue(LOCK_ISSUE)
    assert found is not None
    placeholders = found.translation_placeholders or {}
    assert placeholders["sum"] == shown
    assert placeholders["limit"] == "50"
    assert house.told("openings_sum") == int(shown)
    starts = [event for event in house.events if event["type"] == "start"]
    assert starts
    assert starts[0]["sum"] == int(shown)
